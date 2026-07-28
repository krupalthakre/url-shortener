// Optimizing Salesforce Instances
//
// Determine the minimum number of workload-management-tool executions needed
// to offload every remaining instance, after manually offloading at most k
// instances of choice.
//
// Approach:
//   Sort loads descending and greedily replay the tool: each run takes the
//   current maximum H and clears every instance with load > H/2, forming a
//   contiguous "group" in the sorted order. Repeating this over the whole
//   array partitions it into groups g_1..g_m; running the tool once per
//   group (m times total) is exactly what happens with no manual offloads.
//
//   Manually offloading an entire group removes the need for that group's
//   run without affecting any other group's leader/threshold, since a
//   group's max only depends on which elements of *that* group remain.
//   Partially offloading a group never saves a run (its leader survives, so
//   the run still fires), so the optimal use of the k-budget is to fully
//   remove as many groups as possible, cheapest first.
#include <algorithm>
#include <iostream>
#include <vector>

using namespace std;

int getMinToolRuns(vector<int> instanceLoad, int k) {
    int n = static_cast<int>(instanceLoad.size());
    sort(instanceLoad.rbegin(), instanceLoad.rend());

    vector<int> groupSizes;
    int i = 0;
    while (i < n) {
        long long H = instanceLoad[i];
        int j = i;
        while (j < n && 2LL * instanceLoad[j] > H) {
            j++;
        }
        groupSizes.push_back(j - i);
        i = j;
    }

    sort(groupSizes.begin(), groupSizes.end());
    int budget = k;
    int groupsRemoved = 0;
    for (int size : groupSizes) {
        if (size > budget) {
            break;
        }
        budget -= size;
        groupsRemoved++;
    }

    return static_cast<int>(groupSizes.size()) - groupsRemoved;
}

int main() {
    int n;
    if (!(cin >> n)) return 0;

    vector<int> instanceLoad(n);
    for (int i = 0; i < n; i++) {
        cin >> instanceLoad[i];
    }

    int k;
    cin >> k;

    cout << getMinToolRuns(instanceLoad, k) << endl;
    return 0;
}
