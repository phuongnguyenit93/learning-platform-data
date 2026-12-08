# Shortest Paths on Directed Acyclic Graphs

A **Directed Acyclic Graph** (**DAG**) allows solving the single-source shortest-path problem to all vertices in **O(V+E)** by **topologically sorting first and then relaxing each edge once**. This is a very powerful special case: edge weights **are allowed to be negative**, provided the graph genuinely **has no directed cycles** and arithmetic operations do not overflow.

This lesson belongs to the **Shortest Paths** group of Computer Science Algorithms. The focus is on: why topological order replaces a priority queue, how to implement correctly with negative edges and unreachable vertices, how to reconstruct paths, correctness proof, traps involving cycles and arithmetic, and a standalone Java 17 program.

## 1. Problem Statement and Input Contract

Given a directed graph `G=(V,E)` with `n` vertices numbered from `0` to `n−1`. Each edge `u→v` has weight `w(u,v)`, which is an integer that may be positive, zero, or negative. Given a valid source vertex `s`.

**Requirement:** for each vertex `v`, find the minimum cost of a directed path from `s` to `v`:

\[
d[v]=\min_{\text{directed path }s\leadsto v}
\sum_{e\text{ on path}}w(e).
\]

If there is no path from `s` to `v`, record `INF` or “unreachable”, and **never** assign 0 because 0 can be a valid distance.

The length-0 path from `s` to itself has total weight **0**, so `d[s]=0`. In a DAG, a path cannot repeat vertices: repeating a vertex would mean the segment between the two occurrences forms a directed cycle, contradicting the assumption.

### Applicability Conditions

- The graph is **directed** and **contains no directed cycles** across **the entire graph** per the program contract.
- Source vertex `s` is in `0..n−1`. A graph with `n=0` is still a DAG, but **has no valid source** for querying paths.
- Edge weights can be negative, positive, or zero; nonnegativity of individual edges is not required.
- For programs using `long`, **every candidate addition evaluated** must lie within the 64-bit signed range. If data can exceed this range, use `BigInteger` or a safer arithmetic model.
- Parallel edges in the same direction may exist; each edge is then an independent candidate. Unreachable vertices from `s` may exist.
- Any **self-loop** `u→u` is a cycle, so it cannot belong to a valid DAG.

**Distinction:** a **negative edge** is not a **negative cycle**. A DAG has no cycles whatsoever; hence it cannot have a negative cycle, yet it can still have many negative-weight edges.

## 2. Background: Paths and DAGs

For a path:

~~~text
s = v0 -> v1 -> ... -> vk = t
~~~

the weight of the path is the sum of **edge** weights, not the number of vertices. A path of 5 vertices has 4 edges; its weight can be negative even when many edges are positive.

### Topological Order

A **topological order** is a list containing all `n` vertices, each exactly once, such that for every edge `u→v`, `u` appears **before** `v`. Example:

~~~text
0 → 2 → 1 → 3
    \       \
     → 5     → 4
~~~

A graph may have multiple topological orders; the order does not need to follow vertex label numbers.

Key property:

\[
G \text{ is a DAG}\quad\Longleftrightarrow\quad
\text{a topological order of all vertices exists}.
\]

If there is a cycle `a→b→c→a`, an order would have to place `a` before `b`, `b` before `c`, and `c` before `a` — which is impossible.

### Why Is Topological Order Especially Useful for Shortest Paths?

If `u→v` is an edge, **u is always processed before v** in topological order. Therefore, by the time we reach `v`, **every vertex with an edge directly into v** has already been processed. All options for reaching `v` through any predecessor have already been considered.

This holds **regardless of whether weights are negative or positive**. In a graph with cycles, a vertex can depend back on itself through a chain of edges, breaking single-pass vertex processing. A DAG breaks that circular dependency.

## 3. Algorithm: Topological Sort Then Edge Relaxation

Use these arrays:

- `reachable[v]`: whether **at least one valid path** from `s` to `v` has been found.
- `dist[v]`: best known total weight, **meaningful only when `reachable[v]=true`**.
- `parent[v]`: the vertex immediately before `v` on the currently chosen path achieving `dist[v]`; the source has `parent = −1`.

Initialization:

~~~text
reachable[*] = false
dist[*] = 0          // value at unreachable vertices is only a placeholder
parent[*] = -1
reachable[s] = true
dist[s] = 0
~~~

Using a separate boolean array avoids confusing an actual distance equal to `Long.MAX_VALUE` with the `INF` symbol. Never use `dist[v]=0` at an unreachable slot as an available distance.

### Relaxation

Consider edge `u→v` with weight `w`. Only when **u is reachable** do we have a valid way to reach `v` via `u`:

\[
candidate=dist[u]+w(u,v).
\]

If `v` is not yet reachable or `candidate<dist[v]`:

~~~text
reachable[v] = true
dist[v] = candidate
parent[v] = u
~~~

If `candidate` equals `dist[v]`, we can keep the old `parent`; this does not make the distance wrong, though it affects the **specific path** printed. This lesson and the Java code use **strict** `<` comparison: on ties, keep the previously found path.

### Complete Algorithm

~~~text
DAG-Shortest-Paths(graph, source):
    topo = topologicalSort(graph)
    if topo does not contain all n vertices:
        reject because graph is not a DAG

    reachable[*] = false
    dist[*] = 0
    parent[*] = -1
    reachable[source] = true
    dist[source] = 0

    for u in topo:
        if not reachable[u]:
            continue
        for every directed edge (u,v,w):
            candidate = dist[u] + w
            if not reachable[v] or candidate < dist[v]:
                reachable[v] = true
                dist[v] = candidate
                parent[v] = u

    return reachable, dist, parent, topo
~~~

**There is no `n−1`-pass relaxation loop like Bellman–Ford.** Each edge is examined **once** when its tail vertex `u` is reached in topological order. Because there are no cycles, once `u` is processed, the distance to `u` is already optimal.

## 4. Generating Topological Order with Kahn's Algorithm

For a clean implementation, first use **Kahn's algorithm**:

1. Compute `indegree[v]` as the number of **incoming edges** to `v`.
2. Enqueue all vertices with `indegree==0`.
3. Dequeue `u`, append `u` to the topological result.
4. For **each edge `u→v`**, decrement `indegree[v]` once; if it just became 0, enqueue `v`.
5. If exactly `n` vertices are dequeued, we have a topological order. If fewer than `n`, the graph has a cycle and **must not run** the DAG path algorithm as if it were a DAG.

### Why Must the Entire Graph Be Checked?

Example:

~~~text
Source s=0:      0 → 1

Another part:    2 → 3 → 2
~~~

The part reachable from `s` may be acyclic, yet the whole graph **is not a DAG**. Under this problem's contract, we must **reject** rather than checking only the reachable part from the source.

Another problem might ask only for paths on the subgraph reachable from `s`; in that case, assumptions and verification must be redefined. Never silently change scope when a program promises the input is a DAG.

### Parallel Edges in Kahn's Algorithm

If `adj[0]` contains two distinct edges both going to 1, `indegree[1]` must be incremented by 2 and decremented by 2 when popping 0. A duplicate edge **is not** a cycle; only when a directed path leads back to an already visited starting vertex is there a cycle.

### Cost of the Topological Sort Step

Kahn's algorithm computes indegrees and inspects each edge once, enqueuing each vertex at most once:

\[
T_{\text{topo}}=O(V+E),\qquad M_{\text{aux}}=O(V).
\]

A DFS-based topological sort can also be used, provided it detects edges to vertices currently marked GRAY. For path problems, using Kahn's algorithm clarifies **DAG validation before relaxation** and avoids recursion-stack dependence.

## 5. Tracing a DAG with Negative Edges

Consider 6 vertices and edges:

| Edge | Weight |
| --- | ---: |
| 0→1 | 4 |
| 0→2 | 2 |
| 2→1 | −5 |
| 1→3 | 3 |
| 2→3 | 10 |
| 1→4 | 6 |
| 3→4 | 1 |
| 2→5 | 12 |
| 4→5 | −2 |

Source vertex `s=0`. This is a DAG; note that edge `2→1` forces **2 before 1**, even though label 2 is larger than label 1.

Kahn's algorithm with initial vertex order `0..5` and table edge order yields:

~~~text
indegree = [0,2,1,2,2,2]
topo = [0,2,1,3,4,5]
~~~

Initial distances: only `d[0]=0` is reachable; other vertices have no path yet.

### Step-by-Step Relaxation

**Process 0:**
- 0→1 (4): `d[1]=4`, `parent[1]=0`.
- 0→2 (2): `d[2]=2`, `parent[2]=0`.

**Process 2:**
- 2→1 (−5): `candidate = 2−5=−3`, improves `d[1]` from 4 to **−3**; `parent[1]=2`.
- 2→3 (10): `d[3]=12`; `parent[3]=2`.
- 2→5 (12): `d[5]=14`; `parent[5]=2`.

**Process 1:** `d[1]` is already settled at −3.
- 1→3 (3): `candidate = −3+3=0`, improves `d[3]` from 12 to **0**; `parent[3]=1`.
- 1→4 (6): `d[4]=3`; `parent[4]=1`.

**Process 3:**
- 3→4 (1): `candidate = 0+1=1`, improves `d[4]` from 3 to **1**; `parent[4]=3`.

**Process 4:**
- 4→5 (−2): `candidate = 1−2=−1`, improves `d[5]` from 14 to **−1**; `parent[5]=4`.

**Process 5:** no outgoing edges.

Result:

| Vertex `v` | `dist[v]` | `parent[v]` | A shortest path from 0 |
| ---: | ---: | ---: | --- |
| 0 | 0 | −1 | 0 |
| 1 | −3 | 2 | 0→2→1 |
| 2 | 2 | 0 | 0→2 |
| 3 | 0 | 1 | 0→2→1→3 |
| 4 | 1 | 3 | 0→2→1→3→4 |
| 5 | −1 | 4 | 0→2→1→3→4→5 |

The path to 5 has total:

\[
2+(-5)+3+1+(-2)=\boxed{-1}.
\]

There is no negative cycle; negative distances arise from **negative edges** along paths from the source.

### What Cannot Be Done

If vertices are processed by label `0,1,2,3,4,5`, vertex 1 could be processed **before** edge `2→1` lowers `d[1]` to −3. Outgoing edges from 1 would then be relaxed using the **stale** value, and the single-pass algorithm could return wrong answers. The topological order `0,2,1,3,4,5` is decisive.

## 6. Unreachable Vertices and Tied Solutions

### Unreachable Differs from Distance 0

Consider four vertices:

~~~text
0 --(3)--> 1       2 --(-4)--> 3
s=0
~~~

The graph has two disconnected parts. Result from 0:

~~~text
reachable = [true,true,false,false]
displayed dist = [0,3,INF,INF]
path to 3 = none
~~~

The negative edge `2→3` does not make the distance from 0 to 3 equal to −4; because **there is no path from 0 to 2**, relaxation must not start from 2. When reaching an unreachable `u` in topological order, the algorithm **skips all outgoing edges of `u`**.

If `Long.MAX_VALUE` is used as `INF` and a negative weight is added to `INF`, it can create a huge yet finite “distance” for an unreachable vertex. Adding a positive weight can even overflow. Using a separate `boolean[] reachable` avoids both pitfalls.

### Multiple Paths with the Same Minimum Value

With edges:

~~~text
0→1 (1), 0→2 (1), 1→3 (1), 2→3 (1)
~~~

There are two shortest paths to 3, both of weight 2:
- 0→1→3.
- 0→2→3.

If the topological and edge order causes 1 to be examined before 2 and the code only updates when `candidate<dist[v]`, `parent[3]` remains 1, and the returned path is `0→1→3`. The value **2** is always right regardless of tie-breaking.

If the problem asks for the **lexicographically smallest path**, **fewest edges on equal weight**, or **counting shortest paths**, additional state and tie-breaking rules must be designed; these requirements cannot be inferred from the `dist` array alone.

## 7. How Does DAG Shortest Path Differ from BFS, Dijkstra, and Bellman–Ford?

| Method | Graph/Weight Class | Typical Time | Notes |
| --- | --- | --- | --- |
| **BFS** | Equal edge costs, conventionally 1 | O(V+E) | Fewest **edges**, does not minimize arbitrary total weight |
| **Dijkstra** | **Nonnegative** edge weights | O((V+E) log V) with standard heap | Not guaranteed correct with negative edges |
| **Bellman–Ford** | General graphs, edges may be negative | O(VE) | Can detect negative cycles reachable from source |
| **DAG shortest paths** | Directed **acyclic** graphs, edges may be negative | **O(V+E)** | Topological order first, each edge relaxed once |

The complexities above assume O(1) weight addition/comparison and adjacency lists. When a graph has no edges, O(V+E) corresponds to O(V).

### Counterexample for Dijkstra with Negative Edges

Consider another DAG:

~~~text
0→1 (2)
0→2 (5)
2→1 (-10)
1→3 (1)
~~~

From source 0, the best path to 1 is `0→2→1` with value **−5**; to 3 is `0→2→1→3` with value **−4**.

A standard Dijkstra implementation **settles vertex 1 when tentatively seeing distance 2** before processing 2 (distance 5). It may process edge `1→3` with cost `2+1=3` and never re-examine that edge when `2→1` later improves `d[1]` to −5. The result `d[3]=3` is then **wrong**; the answer is −4.

Because it is a DAG, topological order forces 2 before 1: `[0,2,1,3]`. Relaxing in topological order computes accurately despite the −10 edge.

**Negative edges do not automatically require Bellman–Ford.** First check the DAG property. If it is a DAG, the topological approach is usually faster and simpler. If there are cycles, the single-pass DAG formula must not be used; choose a general algorithm suited to the weights and objective, while considering negative-cycle risks.

### When Is BFS Still Correct?

If every edge has the same weight 1, the fewest steps is also the smallest total weight; BFS solves it accurately. But if edges have costs 2, 5, −10, or differing values, BFS only minimizes edge count, not total weight.

### Negative Cycles Are a Separate Issue

In a general graph, if a negative cycle is **reachable from the source** and leads to the target, repeating the cycle can decrease the cost to the target without bound; then no finite minimum distance exists for that target. A DAG contains no cycles at all, so **this situation cannot occur**.

## 8. Why Does the Topological-Relaxation Algorithm Work? Proof

**Invariant before processing `u` in topological order:** for every vertex `x` preceding `u` in topological order, if `x` is reachable from `s` then `dist[x]` is the true shortest distance from `s` to `x`; otherwise `reachable[x]=false`. Outgoing edges from already processed vertices have been examined exactly once.

### Base Case

Vertex `s` has the empty path of weight 0. In a DAG, there cannot be a path from `s` back to `s` with at least one edge, as that would form a cycle. Therefore `d[s]=0`.

If a vertex precedes `s` in topological order, it **cannot be reached from `s`**: every edge on any path from `s` to it must move **forward in topological position**. Hence all vertices preceding `s` in topological order remain marked unreachable from `s`.

### Inductive Step

Consider vertex `v` in topological order. Every incoming edge to `v` has the form `u→v` with **u preceding v**. By the inductive hypothesis, the distance at `u` (if reachable) is already optimal when `u` is processed.

Every path from `s` to `v` with at least one edge ends with **some edge `u→v`**. The optimal value of such paths is:

\[
d[v]=\min_{(u,v)\in E,\ u\text{ reachable}}
(d[u]+w(u,v)).
\]

The algorithm has examined **every edge entering `v`** while processing each `u` before `v`. It has compared all candidates via relaxation, so when `v`'s turn arrives, `dist[v]` equals this minimum. If no reachable `u` enters `v`, there is no path from `s` to `v` and `reachable[v]` remains false.

Edges `v→x` only go to vertices `x` **after `v`**, so when processing `v`, outgoing edges can be relaxed once without ever returning to `v`.

### Conclusion

By induction along the topological order, all distances are computed accurately. **Negative weights do not break the proof:** the key requirement is that edges always go from an earlier vertex to a later vertex in topological order, not that edge weights are nonnegative.

If topological order is replaced by vertex label order or any order that does not respect all edges, the assumption “all predecessors have been processed” no longer holds.

## 9. Time, Memory, and Scalability Analysis

Let `n=|V|` and `m=|E|`.

- **Building adjacency list:** O(n+m) time/memory given `m` edges as input.
- **Kahn's algorithm:** computing indegrees O(n+m), queue and decrementing indegrees O(n+m).
- **Topological relaxation:** each vertex visited once, each edge checked once for a candidate: O(n+m).
- **Reconstructing a path:** tracing `parent` at most `n` vertices in a DAG, O(n) time per path query.
- **Total:** \(\boxed{O(n+m)}\) for all distances from **a single source**.

Graph storage takes O(n+m); arrays `topo`/`indegree`/`queue`/`reachable`/`dist`/`parent` take O(n), so **auxiliary memory is O(n)** beyond the graph representation. In Java, list objects and `Edge` records add constant overhead without changing Big-O.

**Multiple query sources:** the topological order of the same DAG can be computed once and reused. However, `dist`, `reachable`, and `parent` must be reinitialized for each source; never reuse old `dist` values from another source. With `S` sources each needing all distances, the cost is typically O(n+m+S(n+m)) when reusing the existing topological order.

**Overflow:** `Math.addExact(dist[u],weight)` throws `ArithmeticException` if an evaluated candidate addition exceeds `long` range. This ensures we **do not silently produce wrong numbers**, though it also means the program may error even if another optimal path fits in `long`. Ensure **all evaluated candidates** can be represented accurately, or switch the whole algorithm to `BigInteger`. With `BigInteger`, the number of relaxations stays O(n+m), though each arithmetic operation's time also depends on bit length.

## 10. Java 17: Standalone Program with DAG Validation

The program below:
1. Builds adjacency lists for a directed graph, allowing negative weights and parallel edges.
2. Uses Kahn's algorithm for topological order; if a cycle is detected **in any component**, throws `IllegalArgumentException` before computing distances.
3. Uses a separate `boolean[] reachable`, avoiding `Long.MAX_VALUE` as an `INF` added dangerously.
4. Relaxes each edge exactly once in topological order, using `Math.addExact` for weights and `parent` for path reconstruction.
5. Demonstrates a DAG with negative edges, unreachable vertices, an example where Dijkstra fails, tied paths, cycles, and self-loops.
6. Cross-checks using an independent oracle over **66,067 small directed graphs**, with **2,254 source runs** on DAGs.

Arrays inside the result record are treated as **read-only by example contract**; Java records do not deep-copy arrays automatically. If exposing an API in a public library and wanting to prevent callers from mutating results, return defensive copies or use immutable data types.

~~~java
import java.util.ArrayDeque;
import java.util.ArrayList;
import java.util.Arrays;
import java.util.Collections;
import java.util.List;
import java.util.StringJoiner;

public class DagShortestPathsDemo {
    record Arc(int to, long weight) {}

    record Answer(
            int source, List<Integer> topo,
            boolean[] reachable, long[] dist, int[] parent) {}

    record Oracle(boolean[] reachable, long[] dist) {}
    record Counts(int graphs, int sources) {}

    static List<List<Arc>> graph(int n, long[][] edges) {
        if (n < 0 || edges == null) {
            throw new IllegalArgumentException("Invalid graph");
        }

        List<List<Arc>> g = new ArrayList<>();
        for (int u = 0; u < n; u++) {
            g.add(new ArrayList<>());
        }

        for (long[] edge : edges) {
            if (edge == null || edge.length != 3
                    || edge[0] < 0 || edge[0] >= n
                    || edge[1] < 0 || edge[1] >= n) {
                throw new IllegalArgumentException("Invalid edge");
            }
            int from = (int) edge[0];
            int to = (int) edge[1];
            g.get(from).add(new Arc(to, edge[2]));
        }
        return g;
    }

    // Kahn: check DAG across the ENTIRE graph.
    static List<Integer> topoOrder(List<List<Arc>> g) {
        int n = g.size();
        int[] indegree = new int[n];

        for (int u = 0; u < n; u++) {
            for (Arc e : g.get(u)) {
                indegree[e.to()]++;
            }
        }

        ArrayDeque<Integer> queue = new ArrayDeque<>();
        for (int u = 0; u < n; u++) {
            if (indegree[u] == 0) {
                queue.addLast(u);
            }
        }

        List<Integer> order = new ArrayList<>();
        while (!queue.isEmpty()) {
            int u = queue.removeFirst();
            order.add(u);
            for (Arc e : g.get(u)) {
                int v = e.to();
                indegree[v]--;
                if (indegree[v] == 0) {
                    queue.addLast(v);
                }
            }
        }

        if (order.size() != n) {
            throw new IllegalArgumentException("Graph is not a DAG");
        }
        return List.copyOf(order);
    }

    // O(V+E) time, O(V) auxiliary memory.
    static Answer shortestPaths(
            List<List<Arc>> g, int source) {
        if (source < 0 || source >= g.size()) {
            throw new IllegalArgumentException("Invalid source");
        }

        // Reject cycles in any component.
        List<Integer> topo = topoOrder(g);
        int n = g.size();
        boolean[] reached = new boolean[n];
        long[] dist = new long[n];
        int[] parent = new int[n];
        Arrays.fill(parent, -1);

        reached[source] = true;
        dist[source] = 0;

        for (int u : topo) {
            if (!reached[u]) continue;

            for (Arc e : g.get(u)) {
                int v = e.to();
                long candidate =
                        Math.addExact(dist[u], e.weight());

                if (!reached[v] || candidate < dist[v]) {
                    reached[v] = true;
                    dist[v] = candidate;
                    parent[v] = u;
                }
            }
        }
        return new Answer(source, topo, reached, dist, parent);
    }

    static List<Integer> pathTo(Answer a, int target) {
        if (target < 0 || target >= a.dist().length) {
            throw new IllegalArgumentException("Invalid target");
        }
        if (!a.reachable()[target]) return List.of();

        List<Integer> reversed = new ArrayList<>();
        int n = a.parent().length;
        for (int v = target; v != -1; v = a.parent()[v]) {
            reversed.add(v);
            if (reversed.size() > n) {
                throw new IllegalStateException("Broken parent");
            }
        }

        Collections.reverse(reversed);
        if (reversed.get(0) != a.source()) {
            throw new IllegalStateException("Wrong source");
        }
        return List.copyOf(reversed);
    }

    static String showPath(List<Integer> path) {
        if (path.isEmpty()) return "none";
        StringJoiner out = new StringJoiner("->");
        for (int v : path) {
            out.add(Integer.toString(v));
        }
        return out.toString();
    }

    static String showDistances(Answer a) {
        StringJoiner out = new StringJoiner(", ", "[", "]");
        for (int v = 0; v < a.dist().length; v++) {
            out.add(a.reachable()[v]
                    ? Long.toString(a.dist()[v]) : "INF");
        }
        return out.toString();
    }

    // Separate oracle: check cycles via reachability closure.
    // Do not initialize reach[i][i] = true.
    static boolean oracleCycle(List<List<Arc>> g) {
        int n = g.size();
        boolean[][] reach = new boolean[n][n];

        for (int u = 0; u < n; u++) {
            for (Arc e : g.get(u)) {
                reach[u][e.to()] = true;
            }
        }
        for (int k = 0; k < n; k++) {
            for (int i = 0; i < n; i++) {
                for (int j = 0; j < n; j++) {
                    if (reach[i][k] && reach[k][j]) {
                        reach[i][j] = true;
                    }
                }
            }
        }
        for (int u = 0; u < n; u++) {
            if (reach[u][u]) return true;
        }
        return false;
    }

    // Path oracle: independent Bellman-Ford on small DAGs.
    static Oracle oracleBellman(
            List<List<Arc>> g, int source) {
        int n = g.size();
        boolean[] reached = new boolean[n];
        long[] dist = new long[n];
        reached[source] = true;

        for (int pass = 1; pass < n; pass++) {
            boolean changed = false;
            for (int u = 0; u < n; u++) {
                if (!reached[u]) continue;

                for (Arc e : g.get(u)) {
                    int v = e.to();
                    long candidate =
                            Math.addExact(dist[u], e.weight());
                    if (!reached[v] || candidate < dist[v]) {
                        reached[v] = true;
                        dist[v] = candidate;
                        changed = true;
                    }
                }
            }
            if (!changed) break;
        }
        return new Oracle(reached, dist);
    }

    static boolean validTopo(
            List<List<Arc>> g, List<Integer> topo) {
        int n = g.size();
        if (topo.size() != n) return false;

        int[] pos = new int[n];
        Arrays.fill(pos, -1);
        for (int i = 0; i < n; i++) {
            int v = topo.get(i);
            if (v < 0 || v >= n || pos[v] != -1) return false;
            pos[v] = i;
        }

        for (int u = 0; u < n; u++) {
            for (Arc e : g.get(u)) {
                if (pos[u] >= pos[e.to()]) return false;
            }
        }
        return true;
    }

    // Verify parent path uses properly oriented edges,
    // and each step's sum matches the child's dist.
    static boolean validPath(
            List<List<Arc>> g, Answer a, int target) {
        List<Integer> path = pathTo(a, target);
        if (!a.reachable()[target]) return path.isEmpty();

        if (path.isEmpty() || path.get(0) != a.source()
                || path.get(path.size() - 1) != target) {
            return false;
        }

        boolean[] seen = new boolean[g.size()];
        for (int i = 0; i < path.size(); i++) {
            int v = path.get(i);
            if (seen[v]) return false;
            seen[v] = true;

            if (i > 0) {
                int u = path.get(i - 1);
                if (a.parent()[v] != u) return false;

                boolean edgeMatches = false;
                for (Arc e : g.get(u)) {
                    if (e.to() == v
                            && Math.addExact(
                                    a.dist()[u], e.weight())
                               == a.dist()[v]) {
                        edgeMatches = true;
                        break;
                    }
                }
                if (!edgeMatches) return false;
            }
        }
        return true;
    }

    // Every simple directed graph n=0..4, including self-loops.
    // On DAGs: test every source and compare against Bellman-Ford.
    static Counts verifySmallGraphs() {
        int checkedGraphs = 0;
        int checkedSources = 0;

        for (int n = 0; n <= 4; n++) {
            int total = 1 << (n * n);

            for (int mask = 0; mask < total; mask++) {
                List<List<Arc>> g = new ArrayList<>();
                for (int u = 0; u < n; u++) {
                    g.add(new ArrayList<>());
                }
                for (int u = 0; u < n; u++) {
                    for (int v = 0; v < n; v++) {
                        if ((mask & (1 << (u * n + v))) != 0) {
                            long weight =
                                    (u * 7 + v * 3) % 7 - 3;
                            g.get(u).add(new Arc(v, weight));
                        }
                    }
                }

                boolean cycle = oracleCycle(g);
                List<Integer> topo = null;
                boolean rejected = false;
                try {
                    topo = topoOrder(g);
                } catch (IllegalArgumentException e) {
                    rejected = true;
                }

                if (rejected != cycle
                        || (!cycle && !validTopo(g, topo))) {
                    throw new AssertionError(
                            "Cycle mismatch n=" + n
                            + " mask=" + mask);
                }

                if (!cycle) {
                    for (int source = 0; source < n; source++) {
                        Answer actual = shortestPaths(g, source);
                        Oracle oracle = oracleBellman(g, source);

                        for (int v = 0; v < n; v++) {
                            if (actual.reachable()[v]
                                    != oracle.reachable()[v]
                                    || (actual.reachable()[v]
                                        && actual.dist()[v]
                                           != oracle.dist()[v])
                                    || !validPath(g, actual, v)) {
                                throw new AssertionError(
                                        "Distance mismatch n=" + n
                                        + " mask=" + mask
                                        + " source=" + source
                                        + " target=" + v);
                            }
                        }
                        checkedSources++;
                    }
                }
                checkedGraphs++;
            }
        }
        return new Counts(checkedGraphs, checkedSources);
    }

    public static void main(String[] args) {
        List<List<Arc>> main = graph(6, new long[][]{
            {0,1,4}, {0,2,2}, {2,1,-5},
            {1,3,3}, {2,3,10}, {1,4,6},
            {3,4,1}, {2,5,12}, {4,5,-2}
        });
        Answer a = shortestPaths(main, 0);
        System.out.println("mainTopo=" + a.topo());
        System.out.println("mainDist=" + showDistances(a));
        System.out.println("mainPath5="
                + showPath(pathTo(a, 5)));
        System.out.println("mainPath0="
                + showPath(pathTo(a, 0)));

        List<List<Arc>> disconnected = graph(4,
                new long[][]{{0,1,3}, {2,3,-4}});
        Answer b = shortestPaths(disconnected, 0);
        System.out.println("unreachableDist="
                + showDistances(b));
        System.out.println("unreachablePath3="
                + showPath(pathTo(b, 3)));

        List<List<Arc>> negative = graph(4,
                new long[][]{
                    {0,1,2}, {0,2,5}, {2,1,-10}, {1,3,1}
                });
        Answer c = shortestPaths(negative, 0);
        System.out.println("negativeTopo=" + c.topo());
        System.out.println("negativeDist=" + showDistances(c));
        System.out.println("negativePath3="
                + showPath(pathTo(c, 3)));

        List<List<Arc>> tie = graph(4,
                new long[][]{
                    {0,1,1}, {0,2,1}, {1,3,1}, {2,3,1}
                });
        Answer d = shortestPaths(tie, 0);
        System.out.println("tiePath3="
                + showPath(pathTo(d, 3)));

        try {
            shortestPaths(graph(3,
                    new long[][]{{0,1,1},{1,2,1},{2,0,1}}), 0);
            throw new AssertionError("Cycle not rejected");
        } catch (IllegalArgumentException e) {
            System.out.println("cycleRejected=" + e.getMessage());
        }

        try {
            shortestPaths(graph(1,
                    new long[][]{{0,0,-5}}), 0);
            throw new AssertionError("Self-loop not rejected");
        } catch (IllegalArgumentException e) {
            System.out.println(
                    "selfLoopRejected=" + e.getMessage());
        }

        System.out.println("emptyTopo="
                + topoOrder(graph(0, new long[0][0])));

        Counts checks = verifySmallGraphs();
        System.out.println("verifiedGraphs=" + checks.graphs());
        System.out.println("verifiedSources=" + checks.sources());
    }
}
~~~

Save as **DagShortestPathsDemo.java** and run with **JDK 17 or later**:

~~~bash
javac DagShortestPathsDemo.java
java DagShortestPathsDemo
~~~

**Exact output:**

~~~text
mainTopo=[0, 2, 1, 3, 4, 5]
mainDist=[0, -3, 2, 0, 1, -1]
mainPath5=0->2->1->3->4->5
mainPath0=0
unreachableDist=[0, 3, INF, INF]
unreachablePath3=none
negativeTopo=[0, 2, 1, 3]
negativeDist=[0, -5, 5, -4]
negativePath3=0->2->1->3
tiePath3=0->1->3
cycleRejected=Graph is not a DAG
selfLoopRejected=Graph is not a DAG
emptyTopo=[]
verifiedGraphs=66067
verifiedSources=2254
~~~

### Result Policy Explanation

**Result for unreachable vertices:** `reachable[v]==false`. The `dist` array still holds default `long` 0 values, yet **only `showDistances`** decides to print `INF`; never use `dist[v]` for computation or comparison while unreachable.

**Path reconstruction:** start at `t` and follow `parent[t]`, `parent[parent[t]]` until reaching `−1`. Reverse the list to get the path from `s` to `t`. Because a DAG is acyclic and `parent` is only set along edges pointing forward in topological order, the `parent` chain is guaranteed to terminate. The code also checks length to catch a corrupted parent chain if data was modified externally.

**Tie-breaking:** compares `candidate` **strictly less** rather than less than or equal. When two paths share the same total weight, the one encountered earlier by topological/edge order remains the result.

**DAG check before relaxation:** `shortestPaths` calls `topoOrder` and rejects cycles **even in components unreachable from the source**. That matches the contract promising a **global DAG** input.

**Arithmetic error:** `Math.addExact` can throw `ArithmeticException`. This is intentional behavior to detect inputs outside the solution's integer range, rather than silently clamping to MAX or wrapping around.

## 11. Explaining the 66,067-Graph Test Oracle

The test suite generates **all simple directed graphs** with `n` from 0 to 4. With `n` vertices, each ordered pair `(u,v)` including `u=v` may either have or lack an edge; thus the number of graphs is `2^(n²)`.

| Vertices | Graphs |
| ---: | ---: |
| n=0 | 1 |
| n=1 | 2 |
| n=2 | 16 |
| n=3 | 512 |
| n=4 | 65,536 |
| **Total** | **66,067** |

Weights for present edges are assigned **deterministically** by:

\[
w(u,v)=((7u+3v)\bmod 7)-3,
\]

producing small integer values that can be negative. Testing selects at most one edge per pair `u→v`; **parallel edges** are explained algorithmically, though not part of this exhaustive domain.

### First Check: Does a Graph Have a Cycle?

This is a cross-check **independent of Kahn's algorithm**. It uses a boolean matrix `reach[u][v]`, initially marking only actually present edges (not defaulting `reach[u][u]=true`). Then it applies Warshall-style path closure to find positive-length paths.

If there exists `u` with `reach[u][u]=true`, the graph has a directed path from `u` back to itself of at least one edge: **it has a cycle**. Kahn's algorithm must **reject** exactly those graphs; for DAGs, the returned topological order must include all vertices and every edge must go from earlier to later.

### Second Check: Are the Distances Truly Shortest?

For each DAG and each valid source `s`, compute reference values using **Bellman–Ford**, relaxing all edges across multiple passes (at most `n−1` passes suffice for simple paths of at most `n−1` edges). Then compare:
- Each vertex's `reachable` flag.
- Numerical distances of all reachable vertices.
- The returned `parent` path has matching source/target, no repeated vertices, traverses actual directed edges, and its cumulative length matches `dist`.

Across all **66,067** graphs, there are **573 DAGs** including `n=0`; trying every source `s` in each DAG yields **2,254 source runs**. These numbers can be verified by another independent program; the Java code prints `verifiedGraphs=66067` and `verifiedSources=2254`.

This test is very effective at catching topological ordering bugs, skipping unreachable vertices, negative-edge relaxation, self-loops, and `parent` reconstruction. It **does not replace** induction proof over topological order; large problem instances still rely on the proof and input contract.

### Why Not Use the Oracle for Large Graphs?

Warshall takes O(n³) time and O(n²) memory; Bellman–Ford takes O(VE) in general. They are used on very small graphs as an **independent reference**, not to replace the O(V+E) DAG algorithm in production.

## 12. Edge Cases to Handle

| Case | Correct Interpretation |
| --- | --- |
| n=0 | Empty DAG, empty topo; **no valid source `s`** |
| n=1, no edges | `d[s]=0`; `pathTo(s)=[s]` |
| n=1, self-loop | Not a DAG, must reject |
| Only negative edges in a DAG | Valid, `d[v]` can be negative |
| Negative edge from unreachable component | Does not make that vertex reachable |
| Cycle in unreachable component | Under global DAG contract, **reject** |
| Two parallel edges same direction, differing weights | Relax both; pick smaller candidate |
| Two paths of equal cost | Distances equal; `parent` depends on tie-breaking rule |
| Path of exact cost 0 to `v≠s` | `reachable[v]=true` and `dist[v]=0`, not INF |
| Path summing to exact `Long.MAX_VALUE` | Still a valid distance with separate `reachable` |
| Candidate addition exceeds `long` range | `Math.addExact` throws error; wider integer type needed |
| Multiple isolated vertices, no edges | Only source is reachable; others are INF |
| Vertex labels not in topological order | Must use true topological order, not arbitrary `0..n−1` |
| Problem asks shortest path to one target | Can compute all then trace, O(V+E) |
| Problem asks for all shortest paths | Needs extra logic storing co-optimal parents / counting paths |

### Parallel Edges and Self-Loops

Parallel edges `u→v` can carry different weights. They all appear in adjacency lists, all increment `v`'s indegree, and are relaxed as independent edges. Self-loops `u→u` are disallowed because they form cycles. Never delete self-loops just to force a graph to be valid without explicit instruction from the problem.

### INF Values and Very Large Sums

For a general correct solution, distinguish **no path** from **a path with a very large sum**. Using `Long.MAX_VALUE` as a sentinel and comparing or adding unconditionally can fail when the true distance equals `MAX`, or when `INF` is added to a negative weight. The `reachable[]` and `dist[]` pair in Java prevents state bugs, while `Math.addExact` handles overflow control.

## 13. Common Mistakes and Fixes

1. **Not verifying the graph is a DAG**, then relaxing once in an arbitrary order: returns wrong results when cycles exist.
2. **Iterating labels `0..n−1` instead of topological order**: edge `2→1` may require processing vertex 2 before 1.
3. **Applying Dijkstra to negative edges** just for speed: no guarantee of optimal total weight.
4. **Using BFS when weights vary**: BFS optimizes edge count, not total cost.
5. **Using `Long.MAX_VALUE` as INF and adding directly**: fails on negative edges or overflows.
6. **Treating default `dist` 0 of an unreachable vertex as a valid distance**: invents nonexistent paths.
7. **Not checking `reachable[u]` before relaxing**: wrongly expands from a vertex with no path from the source.
8. **Not saving `parent` when `dist` improves**: cannot reconstruct the actual path.
9. **Updating `parent` on ties without a clear policy**: returned path lacks determinism, even if the value is right.
10. **Confusing edge direction**: `u→v` is not equivalent to `v→u`.
11. **Counting parallel edges one way yet decrementing indegree another way**: Kahn's topological sort can get stuck wrongly.
12. **Not inspecting all vertices in Kahn's algorithm**: misses cycles in other components.
13. **Checking for cycles only in the reachable part when the API requires a global DAG**: violates data contract.
14. **Not handling self-loops**: the graph already actually contains a cycle.
15. **Treating positive-weight cycles as a DAG**: a DAG forbids **all** cycles, regardless of sign.
16. **Confusing simple paths with paths that repeat vertices**: in a DAG, repeating a vertex inevitably creates a cycle, so valid directed paths do not repeat.
17. **Assuming only one topological order exists**: multiple may exist, and all yield the same correct distances.
18. **Claiming O(V) for the whole graph while forgetting E**: every edge must be processed, so time is O(V+E).
19. **Ignoring stack depth** when using recursive DFS topological sort instead of Kahn: can exceed Java's stack limit.
20. **Assuming negative-cycle detection is part of the DAG algorithm**: a DAG has no cycles at all; cyclic data must use an appropriate general algorithm.

## 14. Guided Self-Practice Exercises

**Exercise 1 — Topological order.** Given edges `0→1, 0→2, 2→1`, is order `[0,1,2]` valid? Give a valid order.

*Answer:* No, because edge `2→1` requires 2 before 1. A valid order is `[0,2,1]`.

**Exercise 2 — Negative edge.** A DAG has `0→1 (4), 0→2 (2), 2→1 (−5)`. Shortest distance from 0 to 1?

*Answer:* `min(4,2−5)=−3`, along `0→2→1`.

**Exercise 3 — Cycle.** Edges `0→1 (1),1→2 (1),2→0 (10)` have a positive cycle sum. Can DAG shortest paths be used?

*Answer:* No. A DAG forbids every directed cycle, whether total weight is positive, negative, or zero.

**Exercise 4 — Unreachable vertex.** Given `0→1 (3)` and `2→3 (−4)`, source 0. Value at vertex 3?

*Answer:* INF/unreachable. Edge `2→3` does not help because there is no path from 0 to 2.

**Exercise 5 — Two tied paths.** Given `0→1 (1), 0→2 (1),1→3 (1),2→3 (1)`. What are `d[3]` and `parent[3]` if 1 is processed before 2 and updates occur only when `candidate` is strictly smaller?

*Answer:* `d[3]=2`; `parent[3]=1`, path `0→1→3`. Path `0→2→3` is also optimal.

**Exercise 6 — Why topological order is needed?** If `u` is processed before a directed edge `v→u` is relaxed, what can go wrong?

*Answer:* Distance at `u` may not yet be optimal when edges `u→x` are processed. Later `u` improves, yet `x` never receives the update, yielding wrong values.

**Exercise 7 — Dijkstra.** Given `0→1 (2),0→2 (5),2→1 (−10),1→3 (1)`, what is the true value of `d[3]`?

*Answer:* `−4`, via `0→2→1→3`. Dijkstra has no guarantee because of the negative edge.

**Exercise 8 — Source value.** What is the shortest distance from `s` to `s` itself in a DAG?

*Answer:* 0, the empty-edge path. Since a DAG has no cycles, there is no other path from `s` back to `s` using at least one edge.

**Exercise 9 — Kahn and multiple components.** If the part reachable from the source is a DAG but another component has a cycle, how does the program in this lesson behave?

*Answer:* `topoOrder` checks the whole graph, sees fewer than `n` vertices, and throws “Graph is not a DAG”. It does not silently accept.

**Exercise 10 — Complexity.** Why is total time not O(VE) like Bellman–Ford?

*Answer:* Topological order guarantees every predecessor of a vertex is processed beforehand, so each edge relaxes **only once**, totaling O(V+E).

**Exercise 11 — Path reconstruction.** Given `parent[5]=4, parent[4]=3, parent[3]=1, parent[1]=2, parent[2]=0, parent[0]=−1`, path from 0 to 5?

*Answer:* Following `parent` from 5 gives `[5,4,3,1,2,0]`; reversing yields `[0,2,1,3,4,5]`.

**Exercise 12 — INF check.** Vertex `v` has a path of exact weight 0 from `s`. Can it be treated as unreachable because `dist[v]==0`?

*Answer:* No. You must use `reachable[v]` to distinguish; zero can be a real distance.

**Exercise 13 — Large numbers.** If a candidate `long` addition overflows, can we silently let Java wrap around and keep comparing?

*Answer:* No. Overflowed results can flip sign and pick the wrong path. Use `Math.addExact` to detect or `BigInteger` to handle when data range demands it.

**Exercise 14 — Multi-source optimization.** Given a fixed DAG, shortest paths from multiple sources must be solved. Do we have to recompute topological order for every source?

*Answer:* Not required. Topological order can be stored once, then `reachable`/`dist`/`parent` reinitialized and relaxed along that same topological order for each source.

## 15. Exam and Production Implementation Workflow

1. **Identify the exact model:** directed or undirected, weights on edges or vertices, sizes of `n` and `m`, valid source/target.
2. **Verify global DAG** using Kahn or three-color DFS. If a cycle exists, the single-pass topological method **does not apply**.
3. **Build weighted adjacency lists**, preserving edge direction; handle parallel edges per input.
4. **Compute a topological order**, never substituting vertex label order.
5. **Initialize source and unreachable states cleanly**; use a `reachable` array to avoid arithmetic INF.
6. **Relax in topological order**: skip unreachable vertices, add weights safely, update `parent` on strict improvement.
7. **Reconstruct paths if needed** using `parent` from target back to source, then reverse.
8. **Verify the witness**: each edge on the path genuinely exists in the right direction and total weight equals `dist[target]`.
9. **Cross-check against a slower algorithm** on small DAGs, including negative edges, ties, invalid self-loops, unreachable components, source vertex, and `n=0`.
10. **Analyze resources** in terms of `V+E` and weight range; if big integers are needed, `BigInteger` costs change accordingly.

## Conclusion

**Shortest paths on a DAG** are solved with a simple yet effective idea: **topologically sort first, then relax each edge once from left to right in that order**. Because every edge points to a vertex appearing later, when a vertex is processed all incoming options have already been considered; this remains true even when edge weights are negative.

The critical guarantee is not “nonnegative weights”, but **absence of directed cycles**. With Kahn's algorithm to verify the DAG, a `reachable` array to avoid spurious INF values, checked addition, and `parent` for witness reconstruction, we obtain an **O(V+E)** solution that is both correct and independently testable.
