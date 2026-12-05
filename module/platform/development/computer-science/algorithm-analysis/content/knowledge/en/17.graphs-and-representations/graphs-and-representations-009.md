# Bellman-Ford and edge relaxation passes

## Learning objectives

After this lesson, you will be able to:

- Describe the Bellman–Ford algorithm and the edge relaxation operation.
- Explain why at most \(V-1\) edge relaxation passes suffice to find single-source shortest paths when there are no reachable negative cycles.
- Distinguish an edge relaxation pass, a relaxation attempt, and a successful distance update.
- Count the edges examined in the full-pass case, early stopping, and negative-cycle check.
- Explain why edge listing order can affect the actual number of passes of the in-place update version.
- Distinguish in-place Bellman–Ford from the two-distance-array variant.
- Detect negative cycles reachable from the source and understand the limits of the resulting distances.
- Analyze \(O(VE)\) time, \(O(V)\) memory, and graph representation costs.
- Choose Bellman–Ford or another algorithm based on edge weight signs and problem requirements.

## 1. Shortest path problem with negative edges

Given a directed graph \(G=(V,E)\), where each edge \((u,v)\) has weight \(w(u,v)\), and a source vertex \(s\). The goal is to find the minimum distance from \(s\) to each reachable vertex.

Unlike Dijkstra's algorithm, Bellman–Ford allows edges with negative weights. This is important when modeling:

- Cost changes that can be negative, such as refunds or bonuses.
- Differences in temperature, profit, or balance that can carry negative signs.
- An edge representing a benefit or a cost reduction.
- State networks with transitions that decrease accumulated values.

Negative edges do not automatically make the problem meaningless. The problem arises when there is a negative cycle reachable from the source. In that case, one can go around the cycle repeatedly to make the total weight decrease indefinitely, so no finite minimum distance exists to vertices on or reachable from that cycle.

Bellman–Ford both computes shortest paths when the results are finite and can detect negative cycles reachable from the source.

## 2. Edge relaxation as the core operation

Let \(dist[v]\) be the best currently known distance from source \(s\) to vertex \(v\). For a directed edge \(u\to v\) with weight \(w(u,v)\), if a path to \(u\) is already known, we can form a path to \(v\) by appending that edge.

The new candidate has length:

\[
candidate=dist[u]+w(u,v).
\]

If the candidate is smaller than the current distance, update:

\[
dist[v]\leftarrow dist[u]+w(u,v).
\]

This operation is called **edge relaxation**.

~~~text
relax(u, v, w):
    if dist[u] != INF:
        candidate = dist[u] + w
        if candidate < dist[v]:
            dist[v] = candidate
            parent[v] = u
            return true
    return false
~~~

The condition \(dist[u]\ne INF\) is very important. If \(u\) is not yet reachable from the source, one must not add the edge weight to infinity or a sentinel value in a way that could cause overflow.

The parent array stores the preceding vertex on the best currently known path. When a relaxation succeeds, the parent of \(v\) is updated to \(u\).

## 3. Initialization and the Bellman–Ford algorithm

Initially, only the source has distance 0:

\[
dist[s]=0.
\]

All other vertices are not yet known to be reachable:

\[
dist[v]=\infty,\qquad v\ne s.
\]

Then, the algorithm scans the entire edge list for multiple passes. Each pass attempts to relax every edge once.

~~~text
bellmanFord(V, edges, source):
    for each vertex v:
        dist[v] = INF
        parent[v] = NONE

    dist[source] = 0

    for pass = 1 to |V| - 1:
        changed = false

        for each edge (u, v, w) in edges:
            if dist[u] != INF:
                candidate = dist[u] + w
                if candidate < dist[v]:
                    dist[v] = candidate
                    parent[v] = u
                    changed = true

        if changed == false:
            return dist, parent

    for each edge (u, v, w) in edges:
        if dist[u] != INF and dist[u] + w < dist[v]:
            report reachable negative cycle

    return dist, parent
~~~

The algorithm has three parts:

1. Initialize distances and predecessor tracking info.
2. Iterate at most \(V-1\) passes, each pass scanning all \(E\) edges.
3. If after \(V-1\) passes updates still occurred, scan one additional pass to check for negative cycles.

An implementation may omit the negative-cycle check if the problem guarantees there are no negative cycles or does not need to detect them. When detection is needed, the extra check pass must be counted in the number of edge scans.

## 4. Why is the limit \(V-1\) passes?

A simple path is a path that does not repeat vertices. In a graph with \(V\) vertices, a simple path has at most \(V-1\) edges.

If there are no negative cycles reachable from the source, a shortest path can be chosen to be a simple path:

- If a path repeats a vertex, the segment between the two occurrences is a cycle.
- If the cycle has positive weight, removing the cycle makes the path shorter.
- If the cycle has weight 0, removing the cycle does not increase the length.
- A reachable negative cycle causes distances to have no finite lower bound; this case is detected separately by the algorithm.

Therefore, when the problem has finite shortest distances, there always exists a shortest path using no more than \(V-1\) edges.

Each pass of Bellman–Ford guarantees that paths with at least one more edge are considered. Thus, \(V-1\) passes suffice to propagate information about every simple path that could be a shortest path.

## 5. Invariant after each pass

To understand the pass limit, consider an easily verifiable statement:

**After \(k\) full passes, the distance of each vertex is no greater than the length of any path from the source to that vertex having at most \(k\) edges.**

Here, “no greater than” means that the algorithm has found a path whose length does not exceed the length of the path under consideration.

### Base case

Before the first pass, \(dist[s]=0\), so the empty path from \(s\) to itself is already represented. All other vertices have no path with 0 edges, so the infinite value is appropriate.

### Inductive step

Suppose after \(k-1\) passes, the algorithm already has an appropriate bound for all paths of at most \(k-1\) edges.

Consider a path with \(k\) edges:

\[
s=v_0\to v_1\to\cdots\to v_{k-1}\to v_k.
\]

By the inductive hypothesis, before the \(k\)-th pass, the distance of \(v_{k-1}\) is already no greater than the length of the prefix consisting of \(k-1\) edges. When the \(k\)-th pass scans edge \((v_{k-1},v_k)\), the relaxation operation will consider the path extended by the last edge. Therefore, after that pass, the distance of \(v_k\) is no greater than the length of the path under consideration.

With in-place updates, if edges are scanned in a favorable order, information can propagate through multiple edges within the same pass. This only makes the algorithm faster; the argument above still guarantees at least one additional edge is processed after each pass.

When \(k=V-1\), every simple path has been examined. If there are no negative cycles reachable from the source, the finite shortest distances have been found.

## 6. What does one edge pass do?

A full pass is one traversal through the edge list:

~~~text
for each edge (u, v, w) in edges:
    try to relax edge (u, v, w)
~~~

If the graph has \(E\) directed edges, one pass examines \(E\) edges.

Three concepts must be distinguished:

| Concept | Meaning | Maximum count in one pass |
|---|---|---:|
| Edge scanned | Edge read and examined in the list | \(E\) |
| Relaxation attempt | Checking the condition to update distance | At most \(E\) |
| Successful update | Target distance actually decreases | At most \(E\) |

An edge is still counted as scanned even when \(dist[u]=\infty\) and the algorithm skips the addition. Thus, the number of scanned edges is usually easier to count than the number of successful updates.

If one pass goes through the entire edge list, the loop cost is \(O(E)\), plus constant cost per edge examination in the model of fixed-size weights and additions.

## 7. Counting passes in the full-run case

If the algorithm runs all \(V-1\) passes to find distances and then scans one extra pass to check for negative cycles, the number of full passes is:

\[
(V-1)+1=V.
\]

Each pass examines \(E\) edges, so the total number of edge examinations is:

\[
S=VE.
\]

If checking for negative cycles is not needed, the maximum number of edges scanned in the path-finding part is:

\[
S=(V-1)E.
\]

The two formulas differ by the additional check pass. When reporting complexity, one must clarify whether the negative-cycle detection step is included.

Since:

\[
VE=O(VE),
\]

the worst-case time of Bellman–Ford is:

\[
\boxed{O(VE)}.
\]

## 8. Example of counting edges per pass

Consider a graph with:

- \(V=5\) vertices.
- \(E=7\) directed edges.
- Source \(s\).

If running all 4 path-finding passes, each pass scans 7 edges:

| Pass | Edges examined | Cumulative total |
|---:|---:|---:|
| 1 | 7 | 7 |
| 2 | 7 | 14 |
| 3 | 7 | 21 |
| 4 | 7 | 28 |
| Negative-cycle check | 7 | 35 |

In total there are 5 passes, i.e.:

\[
5\cdot7=35=VE.
\]

If negative-cycle detection is not needed, only 28 edge examinations are counted across the 4 path-finding passes.

This is the scan count in the full-run scenario. A specific input may stop early and use fewer passes.

## 9. Early stopping when no updates remain

After a pass, if no edge reduced any distance, the algorithm can stop:

~~~text
for pass = 1 to V - 1:
    changed = false

    for each edge (u, v, w):
        if relax(u, v, w):
            changed = true

    if not changed:
        break
~~~

If there are no updates in a full pass, every edge satisfies the condition:

\[
dist[v]\leq dist[u]+w(u,v)
\]

for edges whose source \(u\) is reachable.

This means no edge can improve the current distances anymore. Because the pass just run has examined every edge with a reachable source, it also confirms there is no negative cycle reachable from the source. Therefore, if stopping because there were no updates, the separate negative-cycle check pass can be omitted. If the algorithm runs all \(V-1\) passes and updates still occurred, one additional pass must be scanned to detect negative cycles.

Let \(p\) be the actual number of passes of the relaxation loop, including the final pass with no updates if the algorithm stops using the changed flag. In general:

\[
0\leq p\leq V-1
\]

If \(V\geq2\), the loop starts and \(p\geq1\). In the case \(V=1\), there are no relaxation passes.

In an implementation that always runs a separate negative-cycle check step after \(p\) relaxation passes, if this step scans the entire edge list, the total number of scanned edges is:

\[
S=E(p+1).
\]

If the check step stops immediately upon finding an edge that can still be relaxed, the actual number of edges may be less than \(E(p+1)\), but does not exceed this bound.

If stopping early right after a pass with no updates and using that pass as proof of no reachable negative cycles, the separate check pass can be omitted; then the total number of scanned edges is \(Ep\).

If no separate check step is performed:

\[
S=Ep.
\]

Early stopping improves running time on some inputs, but the worst case can still require \(V-1\) passes.

## 10. Edge order affects the actual number of passes

In the in-place update implementation, each successful relaxation immediately updates the dist array. Edges scanned later in the same pass can use the newly updated distances.

Therefore, edge ordering can change the number of passes needed to reach the final result.

### Favorable order

Consider the path:

\[
v_0\to v_1\to v_2\to v_3.
\]

If the edge list is ordered as:

\[
(v_0,v_1), (v_1,v_2), (v_2,v_3),
\]

and the source is \(v_0\), a single pass can:

1. Update \(dist[v_1]\).
2. Use the new value to update \(dist[v_2]\).
3. Use the new value to update \(dist[v_3]\).

The entire three-edge path can be propagated in one pass.

### Unfavorable order

If the edge list is ordered in reverse:

\[
(v_2,v_3), (v_1,v_2), (v_0,v_1),
\]

then in the first pass, the first two edges cannot yet use finite distances at their starting vertices. Only the last edge updates \(v_1\).

In the next pass, \(v_1\to v_2\) can then update \(v_2\), and subsequent passes continue propagating one edge at a time.

With this order, a long path may need nearly \(V-1\) passes.

Important points:

- Edge order can improve the actual number of passes.
- One must not use a favorable order of an example to conclude a better worst case.
- The worst-case bound of \(V-1\) passes remains true for every edge order.

## 11. Trace table for an edge-order example

Consider a path with 4 vertices and all edge weights equal to 1:

\[
v_0\to v_1\to v_2\to v_3.
\]

The source is \(v_0\), and initial distances are:

\[
[0,\infty,\infty,\infty].
\]

**Forward scan:** edges are examined from left to right.

| Point in time | Distances |
|---|---|
| Initial | \([0,\infty,\infty,\infty]\) |
| After \(v_0\to v_1\) | \([0,1,\infty,\infty]\) |
| After \(v_1\to v_2\) | \([0,1,2,\infty]\) |
| After \(v_2\to v_3\) | \([0,1,2,3]\) |

One pass propagated the distances to all three remaining vertices.

**Backward scan:** edges are examined from right to left.

| Pass | State after pass |
|---:|---|
| Initial | \([0,\infty,\infty,\infty]\) |
| 1 | \([0,1,\infty,\infty]\) |
| 2 | \([0,1,2,\infty]\) |
| 3 | \([0,1,2,3]\) |

This is why the actual number of passes depends not only on \(V\) and \(E\), but also on scan order and path structure.

## 12. In-place update variant and two-array variant

There are two ways to organize distance updates.

### In-place update

In each pass, the algorithm modifies the dist array directly. An edge scanned later can use the value just updated by an earlier edge.

Advantages:

- Simple implementation.
- Can propagate across multiple edges in one pass.
- Easy to use a changed flag for early stopping.

Limitations:

- The number of vertices improved in one pass depends on edge order.
- It is harder to interpret one pass as exactly one maximum edge count of a path without stating the invariant clearly.

### Using two arrays

One can define \(D_k(v)\) as the shortest path length from the source to \(v\) using at most \(k\) edges. The dynamic programming recurrence is:

\[
D_k(v)=
\min\left(
D_{k-1}(v),
\min_{(u,v)\in E}\left[D_{k-1}(u)+w(u,v)\right]
\right).
\]

Each pass uses the old array to compute the new array:

~~~text
next = copy(dist)

for each edge (u, v, w):
    if dist[u] != INF:
        next[v] = min(next[v], dist[u] + w)

dist = next
~~~

Here, all updates in a pass are based on values from the previous pass. Therefore, a new pass only allows adding at most one edge to the considered paths.

Both approaches have the same \(O(VE)\) time bound, but the interpretation of a pass differs. When presenting Bellman–Ford, clarify which version is being used.

## 13. Negative-cycle check

After at most \(V-1\) relaxation passes, if there still exists an edge \((u,v,w)\) satisfying:

\[
dist[u]\ne\infty
\quad\text{and}\quad
dist[u]+w<dist[v],
\]

then there is a negative cycle reachable from the source.

The reason is that if there is no reachable negative cycle, finite shortest distances can already be represented by simple paths of at most \(V-1\) edges. Then, every edge must satisfy the shortest-path triangle inequality. An edge that can still be relaxed shows that distance can still be reduced by a longer path, which can only happen if there is a negative cycle in the reachable region.

The detection step only needs one edge scan, without running another \(V-1\) passes:

~~~text
for each edge (u, v, w):
    if dist[u] != INF and dist[u] + w < dist[v]:
        negativeCycle = true
        break
~~~

In the worst case, this step examines \(E\) additional edges.

### Detecting only negative cycles reachable from the source

The condition \(dist[u]\ne\infty\) is crucial. If a graph component contains a negative cycle but has no path from the source to that component, the cycle does not affect the single-source path problem and should not be reported as a negative cycle reachable from the source.

If one needs to detect a negative cycle anywhere in the graph, one can:

- Add a super-source connected to all vertices by weight-0 edges and run Bellman–Ford.
- Or initialize all distances to 0 and perform the relaxation passes.

Then, all components are treated as reachable from the dummy source.

## 14. How do negative cycles affect the results?

Suppose there is a cycle:

\[
a\to b\to c\to a
\]

with negative total weight. If the source has a path to \(a\), we can:

1. Go from the source to the cycle.
2. Go around the cycle once to reduce the total weight.
3. Go around many more times to keep reducing it.
4. Then go to vertices reachable from the cycle.

For affected vertices, no finite shortest distance exists. The value can decrease without bound.

A negative cycle not reachable from the source does not change distances from the source to other vertices.

When a negative cycle is detected, one should not present all dist values as if they were valid shortest-path results. Vertices on or reachable from the negative cycle may have undefined distances in the problem sense. If exact classification of affected vertices is needed, one can mark the vertices improved by the check pass and traverse along edges to propagate the affected mark.

## 15. Example with negative edges but no negative cycle

Consider a graph with edges:

| Edge | Weight |
|---|---:|
| \(s\to a\) | 4 |
| \(s\to b\) | 5 |
| \(a\to b\) | -2 |
| \(a\to c\) | 6 |
| \(b\to c\) | 3 |

Notable paths:

- To \(a\): \(s\to a\), cost 4.
- To \(b\): directly from \(s\) costs 5, via \(a\) costs \(4-2=2\).
- To \(c\): via \(s\to a\to b\to c\) costs \(4-2+3=5\).

Result:

| Vertex | Shortest distance | Path |
|---|---:|---|
| \(s\) | 0 | \(s\) |
| \(a\) | 4 | \(s\to a\) |
| \(b\) | 2 | \(s\to a\to b\) |
| \(c\) | 5 | \(s\to a\to b\to c\) |

The negative edge \(a\to b\) does not form a negative cycle. Bellman–Ford handles this graph, whereas Dijkstra has no general correctness guarantee when negative edges are allowed.

## 16. Example with a reachable negative cycle

Consider the edges:

| Edge | Weight |
|---|---:|
| \(s\to a\) | 2 |
| \(a\to b\) | -4 |
| \(b\to a\) | 1 |
| \(b\to c\) | 3 |

The cycle \(a\to b\to a\) has total weight:

\[
-4+1=-3.
\]

Source \(s\) can reach \(a\), so this negative cycle is reachable from the source.

Each time going around the cycle, the total cost decreases by another 3. Therefore, there is no finite minimum distance to \(a\), \(b\), and \(c\) because \(c\) is reachable from the cycle.

After \(V-1\) passes, the extra check step still finds an edge that can be relaxed and reports a negative cycle.

## 17. Number of scans and number of updates are not the same

One pass can always read \(E\) edges, but the number of successful updates can be much smaller.

For example:

- An edge with an unreachable starting vertex: scanned, but no distance addition is attempted.
- An edge whose candidate is greater than or equal to the current distance: scanned and checked, but not updated.
- An edge whose candidate is smaller: scanned and updated.

Hence, there are three distinct performance metrics:

1. **Edge scans:** number of times an edge is read/examined.
2. **Relaxation attempts:** number of times the relaxation condition is executed on an edge with a finite starting vertex.
3. **Successful relaxations:** number of times a distance actually decreases.

The worst-case complexity \(O(VE)\) is based on the number of passes and edges examined, not assuming every edge updates successfully.

When measuring empirically, record these metrics separately. A graph with many edges unreachable from the source may still take \(O(VE)\) scans in a full edge-list traversal implementation, even though actual additions and updates are lower.

## 18. Counting edges when using adjacency lists or adjacency matrices

Bellman–Ford is commonly implemented with an edge list:

- The edge list stores each edge once.
- Each pass traverses exactly \(E\) items.
- The cost per pass is \(O(E)\).

If using an adjacency list, one can loop through all vertices and then through outgoing edges. The total number of edges traversed in one pass is still \(E\), so complexity remains \(O(E)\) per pass.

If using a \(V\times V\) adjacency matrix, one pass may have to check \(V^2\) cells, including cells with no edge. Then:

\[
T=O(V\cdot V^2)=O(V^3).
\]

In dense graphs, \(E=\Theta(V^2)\), so \(O(VE)=O(V^3)\) is of the same order. In sparse graphs, an adjacency matrix can increase work because it still scans many non-edge cells.

When counting scans, specify whether the scanned unit is an actual edge or a matrix cell.

## 19. Undirected graphs and edge representation

Bellman–Ford is usually described on directed graphs. An undirected edge \(\{u,v\}\) is commonly represented as two directed arcs:

\[
u\to v,\qquad v\to u
\]

with the same weight.

Therefore, if an undirected graph has \(M\) edges, the arc list may have \(E=2M\) entries. Each pass examines both directions of each edge.

An important note: if an undirected edge has negative weight, the bidirectional representation creates a cycle:

\[
u\to v\to u
\]

with total weight \(2w<0\). Thus, merely reaching a negative undirected edge already creates a negative cycle under the path model that allows traversing that edge back and forth.

One should not directly apply the directed-edge counting formula to an undirected graph while forgetting the factor of two in stored arcs.

## 20. Time complexity

Let \(V\) be the number of vertices and \(E\) be the number of directed edges.

| Component | Passes | Cost per pass | Total |
|---|---:|---:|---:|
| Initialize dist and parent | 1 | \(O(V)\) | \(O(V)\) |
| Relaxation | At most \(V-1\) | \(O(E)\) | \(O(VE)\) |
| Negative-cycle check | 1 | \(O(E)\) | \(O(E)\) |
| Reconstruct one path | After computation | At most \(O(V)\) | \(O(V)\) |

Total worst-case time:

\[
O(V)+O((V-1)E)+O(E)+O(V)=O(VE)
\]

for graphs with at least one edge and typical quantities.

If the graph is sparse, \(E=O(V)\), the time is \(O(V^2)\).

If the graph is dense, \(E=\Theta(V^2)\), the time is \(O(V^3)\).

If the relaxation loop stops early after \(p\) passes, the actual time of the main part is \(O(pE)\), plus the negative-cycle check step if present. However, one must not replace the worst-case bound \(O(VE)\) with \(O(pE)\) unless \(p\) is better bounded across all inputs.

## 21. Memory complexity

If storing an edge list, the graph memory is \(O(V+E)\). The algorithm arrays require:

- \(O(V)\) for dist.
- \(O(V)\) for parent.
- A few control variables with \(O(1)\) memory.

Thus, the auxiliary memory of the algorithm outside the graph structure is:

\[
O(V).
\]

Total memory including the edge list is:

\[
O(V+E).
\]

If using two distance arrays for the synchronous variant, an extra \(O(V)\) array is needed, so the memory order remains \(O(V)\).

If storing an additional list of vertices affected by negative cycles or a queue to propagate markings, auxiliary memory still does not exceed \(O(V)\) outside the graph structure.

## 22. Path reconstruction using parent

When an edge \(u\to v\) decreases dist[v], update:

\[
parent[v]=u.
\]

After the algorithm finishes and no negative cycle affects the target, one can trace backward from the target to the source:

~~~text
reconstructPath(target):
    path = empty list
    current = target

    while current != NONE:
        append current to path
        current = parent[current]

    reverse(path)
    return path
~~~

If target is unreachable from the source, dist[target] remains infinity and there is no valid path to reconstruct.

For graphs without reachable negative cycles, parent typically represents a shortest-path tree. Updating only on a strict less-than condition avoids updating parent merely because two paths have equal weight; this also helps prevent some unnecessary parent loops caused by 0-weight edges.

If there is a negative cycle, parent may contain cycles. One should not use the normal reconstruction procedure without bounding step count or checking for cycles.

## 23. Overflow and infinity values

Practical implementations often use a large value to represent infinity. One must ensure additions do not overflow:

\[
dist[u]+w(u,v).
\]

Measures:

- Only add when \(dist[u]\ne INF\).
- Use a numeric type wide enough for path weight sums.
- Choose INF far from data type limits and check before adding.
- Avoid using a sentinel value where adding positive or negative weights could overflow.
- For floating-point weights, specify how to handle NaN, infinity, and comparison errors.

If weights are 64-bit integers but paths can sum many edges, the sum can exceed the representable range even when each individual weight is valid. Algorithm analysis must state assumptions on weight range or use checked arithmetic.

## 24. Bellman–Ford versus Dijkstra

| Criterion | Bellman–Ford | Dijkstra |
|---|---|---|
| Negative edges | Supported | No general correctness guarantee |
| Detect reachable negative cycles | Yes | No |
| Main approach | Scan all edges for multiple passes | Pick vertex with smallest tentative distance |
| Typical running time | \(O(VE)\) | \(O((V+E)\log V)\) with binary heap and adjacency list |
| Suitability | Has negative edges or needs negative-cycle detection | Non-negative weights and needs better performance |

If all weights are non-negative, Dijkstra is usually the more efficient choice. If there are negative weights, Bellman–Ford is the common option when single-source shortest paths are needed.

One should not choose Dijkstra merely because the graph has few edges. The edge-weight sign condition matters more for correctness than the number of edges.

## 25. Optimizations and variants to understand properly

Some implementations can improve practical performance:

- Stop early when a pass has no updates.
- Order edges favorably for propagation, if sorting cost and order stability are weighed.
- Only scan edges in the reachable region if the data structure allows.
- Use a queue to place newly improved vertices into a processing list in SPFA-style variants.

These optimizations do not automatically improve the worst-case bound of Bellman–Ford. In particular, the SPFA variant can be fast on some graphs but still has a very bad worst case; one must not attribute a better worst-case guarantee to it solely from empirical results.

When reporting pass counts, specify which variant was used and whether the negative-cycle check pass was counted.

## 26. Empirically measuring edge scan counts

To evaluate Bellman–Ford, one can measure:

- Number of vertices \(V\).
- Number of edges \(E\).
- Actual number of relaxation passes \(p\).
- Number of scanned edges \(pE\).
- Number of edges with a finite starting vertex.
- Number of successful relaxations.
- Whether a negative-cycle check pass is present.
- Separate times for initialization, relaxation, and checking.

Multiple structures should be tested:

1. Long path with favorable edge order.
2. Long path with unfavorable edge order.
3. Sparse graph.
4. Dense graph.
5. Graph with many vertices unreachable from the source.
6. Graph with negative edges but no negative cycle.
7. Graph with a negative cycle reachable from the source.
8. Graph with a negative cycle not reachable from the source.

Measuring only one edge order can yield misleading results. Shuffle or deliberately vary the edge order to observe the effect of in-place updates.

Measured timing does not replace the \(V-1\) pass proof. It helps observe actual pass counts, allocation overhead, cache behavior, and the impact of graph representation.

## 27. Common mistakes

- **Scanning only one pass.** One pass is insufficient for paths with multiple edges if edge order is unfavorable.
- **Running \(V\) relaxation passes without explanation.** The path-finding limit is \(V-1\); the next pass is used to detect negative cycles.
- **Forgetting the negative-cycle check pass.** If detection is needed, up to \(E\) extra edges must be scanned.
- **Confusing scanned edges with successful updates.** An edge can be examined without changing dist.
- **Skipping check on edges with infinite source.** Can cause errors due to sentinel values or overflow.
- **Assuming edge order does not affect practical runtime.** In-place updates can propagate across many edges in one pass if order is favorable.
- **Assuming edge order changes the worst-case bound.** The \(V-1\) pass limit still holds.
- **Reporting a negative cycle unreachable from the source.** Must check that dist[u] is finite in the detection pass.
- **Using Dijkstra with negative edges.** The algorithm has no general correctness guarantee.
- **Not handling negative undirected edges.** Both directions of the edge form a negative cycle of length two.
- **Not distinguishing edge lists from adjacency matrices.** One pass of a matrix scan can examine \(V^2\) cells.
- **Not protecting addition against overflow.** Distances can exceed the data type range.
- **Reconstructing parent when there is a negative cycle.** The parent array can contain cycles.
- **Treating early stopping as a new worst-case bound.** Early stopping improves some inputs, but the worst case remains \(O(VE)\).

## 28. Procedure for analyzing edge relaxation passes

When reading or designing a Bellman–Ford implementation, follow this sequence:

1. Identify \(V\), \(E\), and the edge representation.
2. Determine whether the graph is directed or undirected; for undirected graphs, count the actual stored arcs.
3. Determine the update method: in-place or using two arrays.
4. Determine the maximum number of relaxation passes: \(V-1\).
5. Determine whether there is a changed flag for early stopping.
6. Determine whether there is a separate scan pass to detect negative cycles.
7. Calculate scanned edges: \(E\) times the number of full passes.
8. Separate edges scanned, relaxation attempts, and successful updates.
9. Inspect edge order to explain actual pass count, while keeping the general worst-case bound.
10. Account for initialization, memory, path reconstruction, and overflow checks.
11. Compare against Dijkstra if all weights are non-negative.
12. When measuring empirically, test favorable and unfavorable edge orders across multiple graph types.

A good report clearly states the number of relaxation passes, negative-cycle check passes, and total edges examined, rather than reporting only a single timing number.

## 29. Self-check

### Question 1

Why does Bellman–Ford need at most \(V-1\) edge scan passes to find shortest paths when there are no reachable negative cycles?

**Answer:** When there are no reachable negative cycles, a simple shortest path exists, having at most \(V-1\) edges. Each pass guarantees considering at least one additional edge of paths, so \(V-1\) passes suffice.

### Question 2

A graph has \(V=8\), \(E=12\). If running all \(V-1\) passes plus one negative-cycle check pass, at most how many edge examinations occur?

**Answer:** There are \(8-1+1=8\) scan passes, each with 12 edges. The total is \(8\cdot12=96\) edge examinations.

### Question 3

Why can edge ordering allow a long path to propagate in a single pass?

**Answer:** The in-place update version writes the new dist immediately. If a subsequent edge uses the vertex just updated, information can travel across multiple edges in the same pass.

### Question 4

If a relaxation pass has no updates, can we stop early?

**Answer:** Yes. A full pass with no updates has examined every edge with a reachable source and confirmed no edge can be relaxed anymore. This pass simultaneously rules out reachable negative cycles from the source, so the result can be returned immediately without scanning another separate check pass.

### Question 5

Does Bellman–Ford report a negative cycle located in a component unreachable from the source?

**Answer:** No, if using the finite dist[u] condition when checking edges. To detect negative cycles in all components, one must add a super-source connected to all vertices or initialize all vertex distances to 0.

## Conclusion

Bellman–Ford finds single-source shortest paths by relaxing edges over at most \(V-1\) scan passes. This bound comes from the fact that finite shortest paths can be chosen as simple paths, containing no more than \(V-1\) edges. Each pass examines \(E\) edges, so the relaxation part has worst case \(O(VE)\). If negative-cycle detection is needed, the algorithm scans one more pass of \(E\) edges; the total remains \(O(VE)\). With the in-place update version, edge order can help propagate across multiple edges in a single pass and reduce the actual number of passes, without changing the worst-case bound. When analyzing, separate the number of passes, edges scanned, update counts, and negative-cycle detection pass to accurately describe the algorithm's cost.
