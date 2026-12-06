# Shortest paths and edge-weight assumptions

In the **Computer Science Mathematical Foundations** module, graphs model transportation networks, computer networks, dependency relations, and many systems with traversal choices. The shortest path problem finds a walk from a source vertex to a destination vertex such that the total cost is minimized. The appropriate algorithm depends directly on the assumptions about edge weights: unweighted graphs, non-negative weights, negative weights without negative cycles, or negative cycles that can affect the destination.

## 1. Weighted graphs

A weighted graph is described by:

```text
G = (V, E, w)
```

Where `V` is the set of vertices, `E` is the set of edges or arcs, and `w` assigns a real number to each edge/arc. For a directed edge `(u,v)`, the weight is written `w(u,v)`. For an undirected graph, the weight of edge `{u,v}` does not depend on the direction of traversal.

Weights can represent:

- Geographic distance or travel time.
- Monetary cost, energy, or resource consumption.
- Data transmission latency between network nodes.
- A quantity to be minimized in the model.

Weights are not always physical distances. When building a model, the meaning and unit of `w` must be clearly stated so that summing weights is meaningful.

## 2. Paths, walks, and cost

A walk from `s` to `t` is a sequence of vertices:

```text
P = (v₀, v₁, ..., vₖ)
v₀ = s, vₖ = t
```

in which each consecutive pair is connected by a valid edge or arc. If the walk does not repeat vertices, it is usually called a simple path. When repeating vertices or edges is allowed, it may pass through cycles and is usually called a walk.

The **edge-count length** of the walk is `k`. The **weighted cost** is the sum of weights of the traversed edges:

```text
w(P) = Σᵢ₌₁ᵏ w(vᵢ₋₁, vᵢ)
```

In an unweighted graph, each edge is considered to have cost `1`, so the cost equals the number of edges. In a weighted graph, the walk with the fewest edges does not necessarily have the smallest total cost.

Example:

```text
s → a → t: 2 cạnh, chi phí 4 + 7 = 11
s → b → c → t: 3 cạnh, chi phí 2 + 1 + 2 = 5
```

The second walk is longer in edge count but cheaper in weight. Therefore, the quantity to be minimized must be determined before choosing an algorithm.

## 3. The shortest path problem

Given a weighted graph `G`, source `s`, and destination `t`. We want to find a walk `P` from `s` to `t` such that `w(P)` is minimized.

The shortest distance is denoted:

```text
δ(s,t) = min { w(P) | P là hành trình từ s đến t }
```

If no walk exists from `s` to `t`, we set `δ(s,t)=∞`.

In a finite graph with no negative cycle that can lie on a walk from `s` to `t`, if a walk exists, then a shortest walk exists. If there is a negative cycle reachable from `s` and from which `t` is reachable, one can repeat the cycle to reduce the cost without bound; in that case, no finite minimum exists.

### 3.1. Single-source and all-pairs problems

- **Single-source, single-destination:** find `δ(s,t)` for one pair `s,t`.
- **Single-source, all-destinations:** find `δ(s,v)` for all `v∈V`.
- **All-pairs:** find `δ(u,v)` for all pairs `u,v∈V`.

Algorithms and computational costs differ depending on the required scope. If only a single source is needed, running a single-source algorithm is usually more efficient than solving all pairs separately.

## 4. Weight assumptions determine the algorithm

There is no single shortest path algorithm suitable for all types of weights. The following table summarizes common choices:

| Graph condition | Commonly used algorithm | Typical time |
|---|---|---:|
| Unweighted or all edges have the same positive cost | BFS | `O(V+E)` |
| Non-negative weights | Dijkstra | `O((V+E) log V)` with binary heap and adjacency list |
| Negative weights allowed, no negative cycle reachable from source | Bellman–Ford | `O(VE)` |
| Directed acyclic graph (DAG), weights can be negative | Topological sort combined with edge relaxation | `O(V+E)` |
| All pairs, moderate-sized graph | Floyd–Warshall | `O(V³)` |

Complexity also depends on data structures, graph representation, and output requirements. The assumptions in the table are important conditions for the algorithm to return correct results.

## 5. Unweighted graphs: BFS

When every edge has the same positive cost, minimizing total cost is equivalent to minimizing the number of edges. **Breadth-First Search (BFS)** explores the graph layer by layer of distance:

- Layer `0`: source `s`.
- Layer `1`: vertices one edge away from `s`.
- Layer `2`: vertices whose shortest path consists of two edges.
- Continue in increasing order of edge count.

Because the queue processes vertices in the order they are discovered, the first time BFS visits a vertex is via a path with the minimum number of edges.

### 5.1. BFS pseudocode

```text
BFS(G, s):
    for each vertex v:
        dist[v] = ∞
        parent[v] = NIL

    dist[s] = 0
    queue = [s]

    while queue is not empty:
        u = queue.pop_front()
        for each neighbor v of u:
            if dist[v] == ∞:
                dist[v] = dist[u] + 1
                parent[v] = u
                queue.push_back(v)
```

`parent` stores the predecessor vertex on the BFS tree. One can backtrack from the destination to the source to reconstruct a shortest path.

With an adjacency list, BFS runs in `O(V+E)` time and `O(V)` auxiliary memory. In an undirected graph, each edge is examined at most twice.

## 6. Non-negative weights: Dijkstra's algorithm

**Dijkstra's** algorithm solves the single-source shortest path problem when all edge weights are non-negative:

```text
w(e) ≥ 0 với mọi cạnh e
```

The idea is to always pick the unfinalized vertex with the smallest tentative distance label. When selecting vertex `u`, the algorithm finalizes `u`'s distance, then attempts to improve distances to adjacent vertices by going through `u`.

### 6.1. Initialization

```text
dist[s] = 0
dist[v] = ∞ với v ≠ s
parent[v] = NIL
```

`dist[v]` is the best known cost from the source to `v`; `parent[v]` records the vertex preceding `v` on the currently chosen path.

### 6.2. Edge relaxation

For edge `(u,v)` with weight `w(u,v)`, **relaxation** checks whether going through `u` improves the distance to `v`:

```text
if dist[u] + w(u,v) < dist[v]:
    dist[v] = dist[u] + w(u,v)
    parent[v] = u
```

Relaxation updates only when a strictly smaller cost is found. If two walks have the same cost, one can keep any path or store multiple predecessors if all shortest paths need to be listed.

### 6.3. Dijkstra pseudocode

```text
DIJKSTRA(G, s):
    for each vertex v:
        dist[v] = ∞
        parent[v] = NIL
    dist[s] = 0

    priority_queue = {(0, s)}

    while priority_queue is not empty:
        (d, u) = extract_min(priority_queue)
        if d != dist[u]:
            continue

        for each edge (u, v) with weight w:
            if dist[u] + w < dist[v]:
                dist[v] = dist[u] + w
                parent[v] = u
                insert(priority_queue, (dist[v], v))
```

In an implementation using a priority queue that may contain multiple entries for the same vertex, the condition `d != dist[u]` skips outdated entries. Another implementation uses a decrease-key operation.

With an adjacency list and a binary heap, the complexity is typically `O((V+E) log V)`. Using a simple array to find the minimum vertex can lead to `O(V²+E)`.

### 6.4. Why does Dijkstra require non-negative weights?

When Dijkstra selects the unfinalized vertex `u` with the smallest label, the algorithm relies on the property: continuing along non-negative edges cannot decrease the cost below the current label in a way that lets a detour through unfinalized vertices improve `u`.

If there is a negative edge, a walk passing through an unfinalized vertex can return to `u` with a lower total cost. In that case, finalizing `u` too early can be wrong.

Example:

```text
s → a : 2
s → b : 5
b → a : -10
a → t : 2
```

Dijkstra may finalize `a` with cost `2`, then finalize `t` with cost `4`. However, the walk:

```text
s → b → a → t
```

has cost `5 - 10 + 2 = -3`, which is smaller than `4`. The negative edge invalidates Dijkstra's vertex-finalization assumption.

Therefore, Dijkstra must not be used on graphs with negative edges just because the graph has no negative cycle. When negative edges exist, choose an algorithm with matching assumptions such as Bellman–Ford or topological processing on a DAG.

## 7. Negative weights: Bellman–Ford

**Bellman–Ford** computes single-source shortest paths in graphs that may contain negative edges. The algorithm requires no negative cycle reachable from the source if finite distances are desired for affected vertices.

The algorithm repeatedly relaxes all edges. After at most `|V|−1` passes, every simple path from the source can be accounted for, because a simple path in a graph with `|V|` vertices cannot contain more than `|V|−1` edges.

### 7.1. Bellman–Ford pseudocode

```text
BELLMAN_FORD(G, s):
    for each vertex v:
        dist[v] = ∞
        parent[v] = NIL
    dist[s] = 0

    repeat |V| - 1 times:
        changed = false
        for each edge (u, v) with weight w:
            if dist[u] != ∞ and dist[u] + w < dist[v]:
                dist[v] = dist[u] + w
                parent[v] = u
                changed = true
        if not changed:
            break

    for each edge (u, v) with weight w:
        if dist[u] != ∞ and dist[u] + w < dist[v]:
            report reachable negative cycle
```

The condition `dist[u] != ∞` ensures we do not relax from a vertex not yet reachable from the source. If an edge can still be improved after `|V|−1` passes, there exists a negative cycle reachable from the source that can affect distances.

The complexity is `O(VE)` time and `O(V)` memory for the distance and predecessor arrays (excluding graph storage). Stopping early when no updates occur can handle some practical inputs faster.

### 7.2. Negative cycle example

Consider:

```text
s → a : 1
a → b : 1
b → a : -3
b → t : 1
```

The cycle `a → b → a` has total weight `1 + (-3) = -2`. We can go from `s` to the cycle, repeat the cycle as many times as desired, and then go to `t`. Each loop reduces the total cost by `2`, so there is no finite minimum for a walk from `s` to `t`.

Not every negative cycle in a graph affects every destination. For a specific source-destination pair, a negative cycle causes trouble if it is reachable from the source and the destination is reachable from the cycle.

## 8. Directed acyclic graphs: topological processing

A directed acyclic graph (DAG) contains no directed cycles. In a DAG, we can arrange the vertices in a **topological order** so that every arc goes from an earlier vertex to a later vertex.

This allows computing shortest paths via dynamic programming along topological order, even when negative weights exist:

1. Compute a topological order of the vertices.
2. Initialize `dist[s]=0`, and all other vertices to `∞`.
3. Iterate through each vertex `u` in topological order.
4. Relax every outgoing arc from `u`.

Because every arc only goes forward in topological order, when processing `u`, all predecessors that can lead to `u` have already been processed. There are no cycles, so repeated relaxation passes are unnecessary.

```text
DAG_SHORTEST_PATH(G, s):
    order = topological_sort(G)
    dist[s] = 0; dist[v] = ∞ for v ≠ s

    for u in order:
        if dist[u] != ∞:
            for each edge (u, v) with weight w:
                dist[v] = min(dist[v], dist[u] + w)
```

The time is `O(V+E)` with an adjacency list and a linear-time topological sort algorithm. This is a good choice when the problem naturally has precedence relations such as job scheduling, task dependencies, or compilation pipelines.

## 9. All pairs: Floyd–Warshall

The **Floyd–Warshall** algorithm computes shortest distances between all pairs of vertices. It uses dynamic programming over the set of allowed intermediate vertices.

Let `D⁽ᵏ⁾[i][j]` be the shortest cost from `i` to `j` using only vertices in `{1,...,k}` as intermediate vertices. When vertex `k` is newly allowed, the best path either:

- Does not pass through `k`, keeping cost `D⁽ᵏ⁻¹⁾[i][j]`.
- Passes through `k`, having cost `D⁽ᵏ⁻¹⁾[i][k] + D⁽ᵏ⁻¹⁾[k][j]`.

Update formula:

```text
D[i][j] = min(D[i][j], D[i][k] + D[k][j])
```

Initialize `D[i][i]=0`, `D[i][j]=w(i,j)` if there is a direct edge, and `∞` if there is no edge. For parallel edges, keep the smallest weight.

```text
for k = 1..|V|:
    for i = 1..|V|:
        for j = 1..|V|:
            D[i][j] = min(D[i][j], D[i][k] + D[k][j])
```

Floyd–Warshall runs in `O(V³)` time and `O(V²)` memory. The algorithm supports negative edges, but to have finite distances for all relevant pairs, the graph must not contain negative cycles. After running, if `D[v][v] < 0` for some vertex `v`, the graph contains a negative cycle.

## 10. Example of choosing an algorithm by model

Consider a transportation network:

- Each intersection is a vertex.
- Each road segment is an edge or arc.
- The weight is the expected travel time.

If all road segments are treated as having the same travel time, BFS finds a walk using the fewest segments. If each segment has a different but non-negative time, Dijkstra is suitable. If the model allows some edges to have negative weights (for example representing benefits or rewards with a negative sign), one must verify the model's meaning and use an algorithm that handles negative edges.

In a task dependency network:

- Vertices represent tasks.
- Arc `u→v` means `u` must finish before `v`.
- Weights can represent duration or cost.

If the dependency relations have no cycles, the graph is a DAG. Topological order can be used to compute earliest times or the longest path in a DAG; if the objective is changed to shortest path cost, the same topological structure allows using the corresponding recurrence.

## 11. Reconstructing a shortest path

Algorithms typically store `parent[v]` when updating `dist[v]`. To reconstruct the path from `s` to `t`:

1. If `dist[t]=∞`, there is no path.
2. Start from `t`, follow `parent[t]`, then `parent[parent[t]]`, until reaching `s`.
3. Reverse the resulting sequence to get the order from source to destination.

For example, if:

```text
parent[t] = c
parent[c] = b
parent[b] = s
```

then the reconstructed path is `s → b → c → t`.

When multiple paths have the same minimum cost, a single `parent` array usually retains only one path. To list all of them, one must store the set of predecessors satisfying `dist[u]+w(u,v)=dist[v]`; note that zero-weight edges can create cycles in the predecessor graph if there are zero-cost cycles.

## 12. Shortest paths and cycles

The weight of a cycle is the sum of the weights of the edges on the cycle. One must distinguish:

- **Positive cycle:** repeating the cycle increases the cost; usually not useful when finding shortest paths.
- **Non-negative cycle:** repeating does not decrease the cost. If a shortest walk repeats such a cycle, the cycle can be removed to obtain a walk no more expensive.
- **Negative cycle:** repeating decreases the cost. If the cycle lies on a walk from source to destination, the cost can decrease without bound.

In an undirected graph, if a walk is allowed to traverse back and forth on the same edge, a negative edge can be traversed repeatedly to form a negative walk. Therefore, standard undirected shortest path models usually assume non-negative weights.

For a finite graph without negative cycles affecting the source-destination pair, an optimal walk can be chosen without repeating vertices: if there is a cycle on the walk, that cycle has non-negative weight and can be removed without increasing the cost.

## 13. Brief proof of Dijkstra's correctness

Assume all edges have non-negative weights. Dijkstra maintains a set `S` of finalized vertices and labels `dist` for vertices.

**Invariant:** for all `u∈S`, `dist[u]=δ(s,u)`.

Initially `S` is empty, so the invariant holds. At each step, choose vertex `u` outside `S` with the smallest `dist[u]`. Suppose for contradiction that there exists a path from `s` to `u` with cost strictly less than `dist[u]`. Along that optimal path, consider the first vertex `y` not in `S` and its immediate predecessor `x∈S`.

Because `x` is already finalized, by the invariant `dist[x]=δ(s,x)`. When `x` was processed, edge `(x,y)` was relaxed, so:

```text
dist[y] ≤ δ(s,x) + w(x,y)
```

Since all edges are non-negative, the remainder of the optimal path from `y` to `u` cannot decrease the total cost. Thus `dist[y]` is no greater than the optimal path cost to `u`, which is strictly less than `dist[u]`. This contradicts `u` being the unfinalized vertex with the smallest label. Therefore `dist[u]` is the optimal distance and the invariant continues to hold.

The non-negativity assumption is used in comparing the remainder of the path. If there are negative edges, this argument is no longer valid.

## 14. Common mistakes

1. **Confusing edge count with total weight:** a path with fewer edges can be more expensive.
2. **Using BFS for differing weights:** BFS optimizes only edge count, unless all edges have the same cost.
3. **Using Dijkstra with negative edges:** vertex finalization can be wrong.
4. **Assuming no negative cycles is enough for Dijkstra:** Dijkstra still requires all weights to be non-negative.
5. **Ignoring negative cycles:** if a negative cycle is reachable from the source and can reach the destination, the distance has no finite lower bound.
6. **Relaxing from an unreachable vertex:** must check that `dist[u]` is finite before adding weight.
7. **Forgetting the base condition:** always initialize `dist[s]=0` and all other vertices to `∞`.
8. **Confusing directed and undirected graphs:** arc `u→v` does not implicitly allow going `v→u`.
9. **Storing only distances without predecessors:** if the walk needs to be output, `parent` must be stored and reconstructed.
10. **Not distinguishing one path from all optimal paths:** a single predecessor per vertex usually reconstructs only one solution.
11. **Using an all-pairs algorithm when only single-source is needed:** can waste time and memory.
12. **Not defining the meaning of weights:** total weight is only meaningful when units and addition align with the modeling objective.

## 15. Procedure for selecting and checking an algorithm

1. Identify source vertex, destination vertex, and whether the graph is directed or undirected.
2. Identify what weight represents and whether it can be `0`, negative, or only positive.
3. Check whether the graph is unweighted, is a DAG, or contains cycles.
4. Choose BFS if optimizing edge count with equal edge costs.
5. Choose Dijkstra if all weights are non-negative.
6. Choose Bellman–Ford if negative weights exist and reachable negative cycles need to be detected.
7. Choose topological processing if the graph is a DAG; this approach also supports negative weights.
8. Choose Floyd–Warshall if all pairs are needed and the graph size is suitable.
9. Check unreachable vertices, negative cycles, and cases with multiple paths of equal cost.
10. If the path must be output, store predecessors and verify that the total weight of the reconstructed path equals the computed distance.

## 16. Self-check

1. How is the cost of a weighted walk computed? Answer: sum the weights of all edges/arcs on the walk.
2. In an unweighted graph, which algorithm finds the path with the fewest edges? BFS.
3. What weight condition guarantees Dijkstra's correctness? All edge weights are non-negative.
4. Why can negative edges cause Dijkstra to fail? A path through unfinalized vertices can return and improve an already finalized vertex.
5. Which algorithm supports negative edges and detects negative cycles reachable from the source? Bellman–Ford.
6. How many relaxation passes are sufficient for Bellman–Ford if there is no reachable negative cycle? At most `|V|−1` passes.
7. Can a DAG have negative edges? Yes; topological order still allows computing shortest paths in `O(V+E)`.
8. When does a negative cycle make the distance from `s` to `t` non-finite? When the cycle is reachable from `s` and `t` is reachable from the cycle.
9. What problem does Floyd–Warshall solve? All-pairs shortest paths.
10. What is the `parent` array used for? Reconstructing a path corresponding to the computed distance.

Shortest paths depend on how cost is defined and on edge-weight assumptions. BFS suits equal-cost edges; Dijkstra requires non-negative weights; Bellman–Ford handles negative edges and detects negative cycles reachable from the source; DAGs allow topological processing even when negative edges exist. Before choosing an algorithm, check the weight model and the possibility of negative cycles to ensure meaningful results.
