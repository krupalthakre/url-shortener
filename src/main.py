import logging
import os
import random
import string
from contextlib import asynccontextmanager
from urllib.parse import urlparse

import asyncpg
from fastapi import FastAPI, Request
from fastapi.responses import RedirectResponse
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates
from pydantic import BaseModel

import src.database.caching as caching
from src.database.caching import redis
from src.database.postgres import Database
import validators

postgres = Database(dsn=os.getenv('DB_CONNECTION_STRING'))

logger = logging.getLogger("uvicorn.access")


@asynccontextmanager
async def lifespan(app: FastAPI):
    """
    Creating connection to databases at startup and their closing at turning off
    :param app:
    """
    await redis.create_connection()
    await postgres.connect()
    yield
    await redis.close_connection()
    await postgres.disconnect()


app = FastAPI(lifespan=lifespan)

static_dir = os.path.join(os.path.dirname(__file__), "static")
app.mount("/src/static", StaticFiles(directory=static_dir, html=True), name="static")

templates = Jinja2Templates(directory='src/static')


class Item(BaseModel):
    original_url: str


def create_url(request: Request, endpoint: str) -> str:
    """
    Function for creating URL string with taking into account hostname and protocol

    :param request:
    :param endpoint:
    :return: URL string
    """
    protocol = {
        True: 'https://',
        False: 'http://'
    }
    return f'{protocol[request.url.is_secure]}{request.url.hostname}/{endpoint}/'


def generate_endpoint() -> str:
    return ''.join(random.choices(string.ascii_letters, k=20))


def normalize_redirect_target(url: str) -> str:
    """
    Only appends a trailing slash to bare origin URLs (no path/query/fragment).
    Appending unconditionally corrupts URLs that carry a query string or fragment.
    """
    parsed = urlparse(url)
    if parsed.path in ('', '/') and not parsed.query and not parsed.fragment:
        return url if url.endswith('/') else f'{url}/'
    return url


@app.get('/')
async def main_page(request: Request):
    return templates.TemplateResponse('hello.html', {'request': request})


@app.post('/')
async def url_handler(item: Item, request: Request):
    if not validators.url(item.original_url):
        return {'error': 'Invalid URL'}
    pool = await postgres.get_connection()
    endpoint = generate_endpoint()
    # INSERT .. ON CONFLICT is atomic: it closes the check-then-insert race where two
    # concurrent requests for the same original_url (or a colliding random endpoint)
    # could otherwise both pass a SELECT before either INSERT lands.
    while True:
        try:
            async with pool.acquire() as connection:
                row = await connection.fetchrow(
                    '''
                    INSERT INTO links (original, modified) VALUES ($1, $2)
                    ON CONFLICT (original) DO NOTHING
                    RETURNING modified
                    ''',
                    item.original_url, endpoint)
        except asyncpg.UniqueViolationError:
            # the generated endpoint collided with an existing one; retry with a new one
            endpoint = generate_endpoint()
            continue
        if row is not None:
            await caching.record_in_cache(endpoint, item.original_url)
            return {'endpoint': f'{create_url(request, endpoint)}'}
        async with pool.acquire() as connection:
            existing = await connection.fetchrow('SELECT modified FROM links WHERE original = $1',
                                                  item.original_url)
        return {'endpoint': f'{create_url(request, existing["modified"])}'}


@app.get('/{endpoint}')
async def redirect_url(endpoint: str):
    if await caching.in_cache(endpoint):
        original_url = await caching.get_from_cache(endpoint)
        return RedirectResponse(normalize_redirect_target(original_url))
    pool = await postgres.get_connection()
    async with pool.acquire() as connection:
        response = await connection.fetchrow('SELECT * FROM links WHERE modified = $1', endpoint)
    if response is None:
        return RedirectResponse('/')
    original_url = dict(response)['original']
    await caching.record_in_cache(endpoint, original_url)
    return RedirectResponse(normalize_redirect_target(original_url))
