# Optimizing Salesforce Instances

`getMinToolRuns(instanceLoad, k)` computes the minimum number of times the
Salesforce workload management tool must run so that all instance task loads
are offloaded, given that the administrator may manually offload up to `k`
instances first (for free, no tool run required).

## Tool semantics

Each tool run:
1. Finds `H`, the highest load among the instances still present.
2. Offloads every instance with load strictly greater than `H / 2`.

Manual offloads and tool runs may be interleaved in any order; only the
total count of manually-offloaded instances (`<= k`) and the total count of
tool runs matter.

## Algorithm

Sort loads descending and simulate the tool with no manual offloads: each
run consumes a contiguous prefix of the (remaining) sorted sequence, since
"load > H/2" is a threshold test and the array is sorted. This partitions
all `n` instances into groups `g_1, g_2, ..., g_m`, one per run, so the
baseline answer (k = 0) is `m`.

A group's run is triggered purely by the presence of its own leader (its
max), so manually offloading an *entire* group removes exactly one run
without changing how any other group forms. Removing only part of a group
never saves a run, since the group's leader (and therefore its threshold)
survives, so the run still fires anyway.

The optimal use of the budget `k` is therefore to fully remove as many
groups as possible, cheapest (smallest) groups first:

1. Compute group sizes via the greedy sorted-descending simulation — O(n).
2. Sort group sizes ascending — O(n log n).
3. Greedily remove groups while their cumulative size stays `<= k`.
4. Answer = `m - (number of groups removed)`.

Overall complexity: `O(n log n)`.

## Build & run

```bash
g++ -O2 -std=c++17 -o solution solution.cpp
./solution < input.txt
```

Input format matches the problem's custom-testing format: `n`, then `n`
lines of `instanceLoad[i]`, then `k` on the final line.
