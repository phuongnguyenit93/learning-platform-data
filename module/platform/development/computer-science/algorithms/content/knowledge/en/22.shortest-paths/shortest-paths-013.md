# Longest Path on Directed Acyclic Graphs

**Longest Path in a Directed Acyclic Graph (DAG)** is the problem of finding a path with the **maximum total edge weight** in a directed graph containing no cycles. Thanks to the DAG structure, **topological order + dynamic programming + max-relaxation** solves it in **O(V+E)** time.

This lesson belongs to **Shortest Paths** because it uses the same graph representation, edge relaxation, and path reconstruction framework, while switching the objective from **min** to **max**. The DAG condition matters more than weight signs: edges can be negative, zero, or positive. If a problem simply asks for the **path with the most edges** in an unweighted DAG, setting every edge weight to 1 reduces directly to this model.

Three requirements must be distinguished:
- **From source `s` to every vertex `v`:** `best[v]` is meaningful only when `v` is reachable from `s`. Unreachable vertices are `−INF`/“no path,” not 0.
- **Entire DAG, requiring at least one edge:** find the longest path starting and ending anywhere, even when the answer is negative.
- **Entire DAG, allowing zero-edge paths:** a single-vertex path has weight 0; for graphs with at least one vertex, the global result cannot be less than 0.

This lesson explains the topological invariant, builds both single-source and global algorithms, proves correctness, handles negative weights/unreachable vertices/ties, reconstructs witness paths, and gives a complete Java 17 program with a test oracle.

## 1. Definition and Applicability Conditions

Given a directed graph `G=(V,E)`, each edge `u→v` has weight `w(u,v)`. A directed path:

\[
P=v_0\to v_1\to\cdots\to v_k
\]

has **`k` edges**, **`k+1` vertices**, and total weight:

\[
W(P)=\sum_{i=0}^{k-1}w(v_i,v_{i+1}).
\]

Given source `s`, find:

\[
L_s(v)=\max_{P:s\leadsto v}W(P).
\]

If there is no path from `s` to `v`, no finite answer exists; denote `−∞` in analysis. The path `s` with **0 edges** has weight 0, so `L_s(s)=0`.

A **DAG** (*Directed Acyclic Graph*) contains no directed cycles whatsoever:
- A self-loop `u→u` is a cycle and is disallowed.
- A pair `u→v, v→u` forms a two-edge cycle and is disallowed.
- Two parallel edges **in the same direction** `u→v` do not by themselves create a cycle; each edge can have a different weight.
- Multiple disconnected components, isolated vertices, negative edges, and zero edges may exist.
- A graph with `n=0` is acyclic yet **has no valid source** for the single-source problem.

### Why Are Negative Weights Still Valid?

In a DAG, you cannot loop around a cycle to increase total weight without bound. Every directed path visits distinct vertices and has at most `V−1` edges. A negative edge can lie on an optimal path when large positive edges follow it.

Conversely, a general graph with a **positive cycle** allowing repeated vertices can have path weights unbounded above. Restricting to simple paths in general graphs makes the longest-path problem much harder (NP-hard in general). Therefore **never run DAG-DP on cyclic graphs**, regardless of whether cycle weights are positive or negative.

### Different Interpretations of “Longest”

If a problem asks for **most edges**, set `w=1` for all edges. If it asks for **most vertices**, a `k`-edge path has `k+1` vertices. If it asks for **maximum total weight**, sum the given edge weights; never conflate edge count with weight when weights differ.

If a problem asks for a global path without clarifying **whether at least one edge is mandatory**, the two answers can differ on graphs where all edges are negative. This lesson presents and implements the **at-least-one-edge mandatory** variant.

## 2. Topological Order — The Decisive Structure

A **topological order** is a permutation of all vertices such that for every edge `u→v`, `u` appears **before** `v`. A finite directed graph **has a topological order if and only if it is a DAG**.

For example, with edges `0→1, 0→2, 2→1`, `[0,1,2]` is **invalid** because of `2→1`; `[0,2,1]` is valid.

Key property: when processing vertex `v` in topological order, **every vertex with an incoming edge into `v` has already been processed**. Thus every candidate path to `v` has already had a chance to update. No edge from a later vertex points back to `v`.

If vertices are traversed by label `0,1,2...` when that is not a topological order, outgoing edges from `v` can be processed **before `best[v]` is improved by another vertex**; without revisiting `v`, the result is wrong.

### Building Topological Order with Kahn's Algorithm

1. Count `indegree[v]` as the number of **edges entering `v`**, including parallel edges.
2. Enqueue all vertices with indegree 0.
3. Pop a vertex `u` and append it to `order`.
4. For each edge `u→v`, decrement `indegree[v]`; when it reaches 0, push `v` into the queue.
5. If `order.size()<V`, the graph **contains a cycle** and must be rejected. If equal to `V`, `order` is a valid topological order.

Each vertex enters the queue once and each edge decrements an indegree once: **`O(V+E)`** time and `O(V)` auxiliary memory.

**Do not check only the component reachable from the source.** If `s`'s component is acyclic yet another part has a cycle, the whole graph is not a DAG. Under the contract of the program below, Kahn **rejects the entire graph** before computing paths.

For example, `0→1` and `2→3→2`: even though 2 is unreachable from source 0, a global topological order still **does not exist**.

## 3. Max-Relax: Edge Relaxation via Maximum

Given edge `u→v` of weight `w`. If a path from source `s` to `u` with maximum known sum `best[u]` already exists, appending the edge produces candidate:

\[
candidate=best[u]+w(u,v).
\]

If `v` has no path yet or `candidate` is larger than `best[v]`, update:

~~~text
reachable[v] = true
best[v] = candidate
parent[v] = u
~~~

For **shortest** paths, compare `candidate<dist[v]`. For **longest** paths, compare `candidate>best[v]`.

### Standard State for a Single Source

- `reachable[v]`: whether a directed path from `s` to `v` exists.
- `best[v]`: maximum weight of known paths, meaningful only when `reachable[v]` is true.
- `parent[v]`: vertex preceding `v` on the chosen path.
- `order`: validated topological order.

Initialization:

~~~text
reachable[*] = false
best[*] = 0       // placeholder only; do not read best if unreachable
parent[*] = -1
reachable[s] = true
best[s] = 0
~~~

The mathematical notation `−INF` need not be stored as a numeric sentinel. **Do not use `Long.MIN_VALUE` and add unconditionally**, as addition can fabricate fake values for unreachable vertices, overflow `long`, or collide with a valid sum equal to `Long.MIN_VALUE`.

### Keeping `parent` on Ties

If `candidate` **equals** `best[v]`, multiple paths tie for longest. The sample program updates only when **strictly greater**, preserving the `parent` of the earlier-found option. If a problem asks for the fewest-edge or lexicographically smallest co-optimal path, add tie-breaking criteria.

## 4. Single-Source Longest Path Algorithm

~~~text
longestFrom(graph, source):
    order = topoOrThrow(graph)  // reject if not a DAG
    reachable[*] = false
    best[*] = 0
    parent[*] = -1
    reachable[source] = true
    best[source] = 0

    for u in order:
        if not reachable[u]:
            continue

        for (u,v,w) in adjacency[u]:
            candidate = best[u] + w
            if not reachable[v] or candidate > best[v]:
                reachable[v] = true
                best[v] = candidate
                parent[v] = u

    return order, reachable, best, parent
~~~

Here **each edge relaxes only once**, because topological order guarantees all predecessors of `u` have completed by the time `u` is processed.

### Why Skip Unreachable Vertices?

If `u` is unreachable, there is no path from `s` to `u`. Even if edge `u→v` has weight `+1000`, it **cannot form a path from `s` to `v`**, so `best[u]+1000` must not be treated as a candidate.

Marking all vertices initially reachable with `best=0` turns the **single-source** problem into one allowing starts at **any vertex**—a different problem.

### Reconstructing the Path

When `best[v]` improves via edge `u→v`, set `parent[v]=u`. For a reachable target `t`:
1. Start at `t`, follow `parent` down to `−1`.
2. Reverse the vertex sequence to get the path from `s` to `t`.
3. Verify the first vertex is `s` and every consecutive pair has a properly oriented edge.

The path to `s` itself is `[s]` totaling 0. If `t` is unreachable, return `none` without chasing `parent`.

In a DAG, `parent` always points to an earlier vertex in topological order, so the `parent` chain **cannot cycle**. The code still enforces a max length of `n` to catch accidental corruption.

## 5. Trace with Negative Weights

Given a 7-vertex DAG, source `s=0`, edges:

| Edge | Weight |
| --- | ---: |
| 0→1 | 3 |
| 0→2 | 2 |
| 1→3 | 4 |
| 2→3 | 6 |
| 1→4 | −5 |
| 3→4 | −2 |
| 3→5 | 2 |
| 4→5 | 7 |
| 2→6 | −3 |
| 5→6 | 1 |

Kahn's algorithm with edge order as tabled gives:

~~~text
initial indegree = [0,1,1,2,2,2,2]
topo = [0,1,2,3,4,5,6]
~~~

Max-relaxation trace:

**Process vertex 0:** `best[1]=3`, `best[2]=2`.

**Process vertex 1:** via `1→3` (4), `best[3]=7`; via `1→4` (−5), `best[4]=−2`. Value `−2` is still a **valid** path.

**Process vertex 2:** via `2→3` (6), improves `best[3]` from 7 to **8**; via `2→6` (−3), `best[6]=−1`.

**Process vertex 3:** via `3→4` (−2), improves `best[4]` to `8−2=6`; via `3→5` (2), `best[5]=10`.

**Process vertex 4:** via `4→5` (7), improves `best[5]` to `6+7=13`.

**Process vertex 5:** via `5→6` (1), improves `best[6]` to `13+1=14`.

**Vertex 6:** no outgoing edges.

| Vertex `v` | `best[v]` | `parent[v]` | Chosen path from source 0 |
| ---: | ---: | ---: | --- |
| 0 | 0 | −1 | 0 |
| 1 | 3 | 0 | 0→1 |
| 2 | 2 | 0 | 0→2 |
| 3 | 8 | 2 | 0→2→3 |
| 4 | 6 | 3 | 0→2→3→4 |
| 5 | 13 | 4 | 0→2→3→4→5 |
| 6 | **14** | 5 | **0→2→3→4→5→6** |

Total weight:

\[
2+6+(-2)+7+1=\boxed{14}.
\]

Negative edge **`3→4 = −2`** still lies on the longest path to 6; greedily discarding all negative edges can lose the true solution.

### Longest Path Does Not Mean Picking the Best Immediate Edge

At vertex 3, edge `3→5` of weight `+2` looks better than `3→4` of weight `−2`. Yet taking `3→4` and then `4→5` (`+7`) yields a net gain of **+5**, beating `3→5` (`+2`). Thus you must consider the **entire route**, not individual edges in isolation.

## 6. Unreachable Vertices and Multiple Components

Consider:

~~~text
0 --(-3)--> 1         2 --(8)--> 3
s=0
~~~

From source `s=0`:
- `best[0]=0`.
- `best[1]=−3`.
- 2 and 3 have **no path from `s`**, so print `−INF` or `none`.
- Edge `2→3`, though very rewarding, **must not** update `best[3]` for source 0.

Result:

~~~text
source=[0, -3, -INF, -INF]
pathTo3=none
~~~

If asking for the **longest path anywhere in the graph with at least one edge**, the answer is **`2→3`** of weight 8. That is valid because the global problem allows starting at 2 without being tied to source 0.

### Zero and Negative Values Are Both Valid

A path from `s` to `v` can sum to **0** or **negative**. Never use `best[v]==0` to infer unreachable. A separate `reachable[]` array completely prevents confusing **no path** with **zero/negative-weight paths**.

## 7. Global Variant Requiring At Least One Edge

A common pattern initializes `best[v]=0` for **every `v`** and max-relaxes in topological order. That finds the best path when **zero-edge paths are allowed**: each vertex alone is a path of weight 0.

If **at least one edge is mandatory**, such initialization returns the wrong answer when all edges are negative: 0 is not the weight of any valid path containing an edge.

### Dynamic Programming by Endpoint

Define:
- `hasEdge[v]`: whether a path with at least one edge ending at `v` exists.
- `globalBest[v]`: maximum weight among such paths.
- `globalParent[v]`: vertex before `v` on the chosen path.
- `globalStart[v]`: starting vertex of the chosen path.

For **each edge `u→v` of weight `w`**, there are exactly two candidate forms:

**1. Start fresh at `u`** — single-edge path:

\[
candidate_1=w(u,v).
\]

If better than the value at `v`, set:

~~~text
hasEdge[v] = true
globalBest[v] = w
globalParent[v] = u
globalStart[v] = u
~~~

**2. Extend the best at-least-one-edge path ending at `u`**, only when `hasEdge[u]` is true:

\[
candidate_2=globalBest[u]+w(u,v).
\]

If better at `v`, set:

~~~text
globalBest[v] = candidate_2
globalParent[v] = u
globalStart[v] = globalStart[u]
~~~

Iterate vertices `u` in topological order. Finally, pick `end` maximizing `globalBest[end]` among vertices with `hasEdge`. If **no vertex has `hasEdge`**, the graph has no edges and the result is **`none`**.

### Why Store `globalStart`?

Suppose the best option ending at `v` **starts fresh** with edge `u→v`. Vertex `u` itself might have another longest path ending at `u`, yet **that path does not belong to the fresh-start option**.

If you trace `parent` from `v` all the way to `−1`, you could accidentally attach `u`'s prefix, producing a witness whose **weight fails to match `globalBest[v]`**.

Store `globalStart[end]` and trace `parent` **from `end` back to that exact `start`**, then stop and reverse. Any `parent`s before `start`, if any, do not belong to the chosen path.

### Distinguishing Cases When All Edges Are Negative

~~~text
0→1 (-5)
0→2 (-2)
1→2 (-4)
~~~

- From source 0: `best=[0,-5,-2]`.
- Global **requiring at least one edge**: path **`0→2`**, sum **−2**.
- Global **allowing zero-edge paths**, with at least one vertex: pick a single vertex and traverse no edges, sum **0**.
- **Edgeless** graph: the mandatory-edge variant returns **`none`**, never printing 0 on its own.

When zero-edge paths are allowed on graphs with at least one vertex, the global answer is `max(0, global-with-edge if any)`. For an empty graph `n=0`, not even a single vertex exists for a zero-edge path; handle separately per specification.

## 8. Correctness Proofs via Topological Order

### Theorem for Single Source `s`

**Invariant:** just before processing vertex `v` in topological order, every vertex before `v` already holds its exact longest distance from `s` (or is confirmed unreachable); all outgoing edges from them have been relaxed.

**Base case:** the path consisting solely of `s` has weight 0. A directed path from `s` back to `s` using edges would form a cycle, so no other option to `s` exists. Vertices before `s` in topological order cannot be reachable from `s` because directed paths always advance forward in topological order.

**Inductive step:** any path from `s` to `v` with at least one edge has a final edge `u→v`, with `u` preceding `v`. The best weight of paths ending with this edge is `best[u]+w(u,v)` when `u` is reachable. By induction, `best[u]` was already optimal when `u` was processed. The algorithm examined **all incoming edges to `v`** from `u` before `v`, thus taking the max over all candidates. No predecessor exists after `v` to improve the value. If no reachable `u` enters `v`, `v` is unreachable.

Thus when `v`'s turn arrives, `best[v]` is already exact. Induction across the whole topological order proves **exact results for all vertices**. Negative weights do not break the argument because what is needed is **every edge pointing to a later vertex**.

### Theorem for Global Path with At Least One Edge

Any path with at least one edge ending at `v` has final edge `u→v`. The part before the final edge either:
- has no edges: the path is just `u→v`, weight `w`;
- has at least one edge to `u`: maximum weight is `globalBest[u]`, extending gives `globalBest[u]+w`.

Those are precisely the two candidates evaluated when scanning edge `u→v`. Every `u` precedes `v` in topological order, so `globalBest[u]` is already optimal. Maximizing per `v` and then across all `v` yields the exact global path.

Recording `parent` and `start` does not affect optimal values; it merely ensures the witness is built accurately from the chosen start vertex.

### Theorem for Kahn's Algorithm

Every nonempty finite DAG has at least one vertex with `indegree=0`. If every vertex had an incoming edge, walking backward along incoming edges in a finite set would repeat a vertex and form a cycle, contradicting DAG. Removing an `indegree=0` vertex leaves the remainder a DAG, so Kahn eliminates all vertices.

If a cycle exists, the **first vertex on the cycle** to be removed could never be removed: it still receives an edge from its predecessor on the cycle, so its indegree cannot hit 0. Thus Kahn cannot pop all `V` vertices, accurately rejecting non-DAGs.

## 9. Cost and Practicality

Let `n=|V|`, `m=|E|`. With adjacency lists:

| Stage | Time | Auxiliary Memory |
| --- | --- | --- |
| Build adjacency lists from `m` edges | `O(n+m)` | `O(n+m)` to store graph |
| Kahn DAG check + topological sort | `O(n+m)` | `O(n)` |
| Single-source DP via max-relax | `O(n+m)` | `O(n)` |
| Global at-least-one-edge DP | `O(n+m)` | `O(n)` |
| Trace one `parent` path | `O(n)` worst case | `O(n)` |

**Total per task: `O(V+E)`** time and `O(V)` **auxiliary memory beyond adjacency lists**. Printing many paths also depends on total vertices printed; storing all paths is unnecessary to obtain the DP table.

### Overflow and `long` Type

Java `long` ranges over \([-2^{63},2^{63}-1]\). Use `Math.addExact(a,b)` to throw when **an evaluated candidate** overflows. The code can error even if the final optimal path fits in `long`, because it still evaluates other candidates. To support sums larger than 64 bits, use `BigInteger` (where each arithmetic operation is no longer `O(1)` regardless of bit length).

`Long.MIN_VALUE` can be a real sum, so keep separate `reachable`/`hasEdge` flags rather than using it as the sole sentinel.

### Multiple Sources

The topological order of a fixed DAG can be **computed once and reused**. For each new source, reinitialize `reachable`, `best`, and `parent`, then max-relax in topological order. Reusing stale state from a previous source changes problem semantics.

### Can BFS or Dijkstra Be Used?

- Unweighted BFS finds **fewest edges**, not **most edges** or **maximum total weight**.
- Dijkstra finds **shortest** paths with nonnegative weights; negating weights and running Dijkstra is **not generally valid** because negated weights can be negative.
- Bellman–Ford solves **shortest** paths with negative edges (subject to negative-cycle rules), yet there is no need for an `O(VE)` algorithm when topo-DP solves DAG longest path in `O(V+E)`.
- Brute-force DFS over all paths can validate small inputs, yet path counts on a DAG can **grow exponentially**, making brute force unusable for large inputs.

## 10. Complete Java 17 Program

The program implements both **single-source longest path** and **global longest path requiring at least one edge**. It also includes an independent oracle for tiny graphs verifying results over every simple directed graph from 0 to 4 vertices.

Interface:
- `graph` builds adjacency lists and checks endpoints; preserves parallel edges.
- `topoOrThrow` verifies **global** DAG via Kahn's algorithm.
- `longestFrom` returns `reachable[]`, `best[]`, `parent[]`.
- `longestNonEmpty` returns the global result with `hasEdge[]`, `starts[]`, and `end`.
- `pathFrom` and `pathGlobal` trace paths, stopping before `parent` of `start` in global paths.
- `oracleCycle` checks cycles via reachability closure, `oracleFrom`/`oracleGlobal` brute-force all paths on small DAGs.
- `verifySmallGraphs` checks 66,067 graph configurations (573 DAGs, 2,254 source selections).

~~~java
import java.util.ArrayDeque;
import java.util.ArrayList;
import java.util.Arrays;
import java.util.Collections;
import java.util.List;
import java.util.StringJoiner;

public class DagLongestPathsDemo {
    record Edge(int to, long weight) {}
    record FromResult(int source, List<Integer> order,
            boolean[] reachable, long[] best, int[] parent) {}
    record GlobalResult(List<Integer> order, boolean[] hasEdge,
            long[] best, int[] parent, int[] starts, int end) {}
    record OracleFrom(boolean[] reachable, long[] best) {}
    record GlobalOracle(boolean exists, long best) {}
    record Counts(int graphs, int dags, int sources) {}

    static List<List<Edge>> graph(int n, long[][] edges) {
        if (n < 0 || edges == null) {
            throw new IllegalArgumentException("Invalid graph");
        }
        List<List<Edge>> g = new ArrayList<>();
        for (int u = 0; u < n; u++) g.add(new ArrayList<>());
        for (long[] e : edges) {
            if (e == null || e.length != 3
                    || e[0] < 0 || e[0] >= n
                    || e[1] < 0 || e[1] >= n) {
                throw new IllegalArgumentException("Invalid edge");
            }
            g.get((int) e[0]).add(
                    new Edge((int) e[1], e[2]));
        }
        return g;
    }

    // Kahn: confirm ENTIRE graph has no cycles.
    static List<Integer> topoOrThrow(List<List<Edge>> g) {
        int n = g.size();
        int[] indegree = new int[n];
        for (int u = 0; u < n; u++) {
            for (Edge e : g.get(u)) indegree[e.to()]++;
        }
        ArrayDeque<Integer> queue = new ArrayDeque<>();
        for (int u = 0; u < n; u++) {
            if (indegree[u] == 0) queue.addLast(u);
        }
        List<Integer> order = new ArrayList<>();
        while (!queue.isEmpty()) {
            int u = queue.removeFirst();
            order.add(u);
            for (Edge e : g.get(u)) {
                int v = e.to();
                indegree[v]--;
                if (indegree[v] == 0) queue.addLast(v);
            }
        }
        if (order.size() != n) {
            throw new IllegalArgumentException("Graph is not a DAG");
        }
        return List.copyOf(order);
    }

    static FromResult longestFrom(
            List<List<Edge>> g, int source) {
        if (source < 0 || source >= g.size()) {
            throw new IllegalArgumentException("Invalid source");
        }
        List<Integer> order = topoOrThrow(g);
        int n = g.size();
        boolean[] reached = new boolean[n];
        long[] best = new long[n];
        int[] parent = new int[n];
        Arrays.fill(parent, -1);
        reached[source] = true;
        best[source] = 0;

        for (int u : order) {
            if (!reached[u]) continue;
            for (Edge e : g.get(u)) {
                int v = e.to();
                long candidate =
                        Math.addExact(best[u], e.weight());
                if (!reached[v] || candidate > best[v]) {
                    reached[v] = true;
                    best[v] = candidate;
                    parent[v] = u;
                }
            }
        }
        return new FromResult(
                source, order, reached, best, parent);
    }

    // Longest path ANYWHERE, MUST have >=1 edge.
    static GlobalResult longestNonEmpty(List<List<Edge>> g) {
        List<Integer> order = topoOrThrow(g);
        int n = g.size();
        boolean[] hasEdge = new boolean[n];
        long[] best = new long[n];
        int[] parent = new int[n];
        int[] starts = new int[n];
        Arrays.fill(parent, -1);
        Arrays.fill(starts, -1);

        for (int u : order) {
            for (Edge e : g.get(u)) {
                int v = e.to();
                long w = e.weight();

                // Candidate starting fresh with edge u->v.
                if (!hasEdge[v] || w > best[v]) {
                    hasEdge[v] = true;
                    best[v] = w;
                    parent[v] = u;
                    starts[v] = u;
                }

                // Candidate extending existing >=1-edge path to u.
                if (hasEdge[u]) {
                    long candidate = Math.addExact(best[u], w);
                    if (candidate > best[v]) {
                        hasEdge[v] = true;
                        best[v] = candidate;
                        parent[v] = u;
                        starts[v] = starts[u];
                    }
                }
            }
        }

        int end = -1;
        for (int v = 0; v < n; v++) {
            if (hasEdge[v]
                    && (end == -1 || best[v] > best[end])) {
                end = v;
            }
        }
        return new GlobalResult(
                order, hasEdge, best, parent, starts, end);
    }

    static List<Integer> pathFrom(
            FromResult result, int target) {
        if (target < 0 || target >= result.best().length) {
            throw new IllegalArgumentException("Invalid target");
        }
        if (!result.reachable()[target]) return List.of();

        List<Integer> reversed = new ArrayList<>();
        int n = result.parent().length;
        for (int v = target; v != -1; v = result.parent()[v]) {
            reversed.add(v);
            if (reversed.size() > n) {
                throw new IllegalStateException("Bad source parent");
            }
        }
        Collections.reverse(reversed);
        if (reversed.get(0) != result.source()) {
            throw new IllegalStateException("Wrong source");
        }
        return List.copyOf(reversed);
    }

    static List<Integer> pathGlobal(GlobalResult result) {
        if (result.end() == -1) return List.of();
        int start = result.starts()[result.end()];
        int v = result.end();
        List<Integer> reversed = new ArrayList<>();

        while (true) {
            if (v < 0 || reversed.size() > result.parent().length) {
                throw new IllegalStateException("Bad global parent");
            }
            reversed.add(v);
            if (v == start) break;
            v = result.parent()[v];
        }
        Collections.reverse(reversed);
        return List.copyOf(reversed);
    }

    static String showPath(List<Integer> path) {
        if (path.isEmpty()) return "none";
        StringJoiner out = new StringJoiner("->");
        for (int v : path) out.add(Integer.toString(v));
        return out.toString();
    }

    static String showFrom(FromResult result) {
        StringJoiner out = new StringJoiner(", ", "[", "]");
        for (int v = 0; v < result.best().length; v++) {
            out.add(result.reachable()[v]
                    ? Long.toString(result.best()[v]) : "-INF");
        }
        return out.toString();
    }

    static String showGlobal(GlobalResult result) {
        return result.end() == -1 ? "none"
                : Long.toString(result.best()[result.end()]);
    }

    // Independent cycle oracle: Warshall reachability closure.
    static boolean oracleCycle(List<List<Edge>> g) {
        int n = g.size();
        boolean[][] reach = new boolean[n][n];
        for (int u = 0; u < n; u++) {
            for (Edge e : g.get(u)) reach[u][e.to()] = true;
        }
        // Do not default reach[u][u] = true.
        for (int k = 0; k < n; k++) {
            for (int i = 0; i < n; i++) {
                for (int j = 0; j < n; j++) {
                    if (reach[i][k] && reach[k][j]) {
                        reach[i][j] = true;
                    }
                }
            }
        }
        for (int v = 0; v < n; v++) {
            if (reach[v][v]) return true;
        }
        return false;
    }

    // Oracle enumerating all paths on small DAGs, without topo.
    static void walkFrom(List<List<Edge>> g, int u, long sum,
            boolean[] reached, long[] best) {
        if (!reached[u] || sum > best[u]) {
            reached[u] = true;
            best[u] = sum;
        }
        for (Edge e : g.get(u)) {
            walkFrom(g, e.to(),
                    Math.addExact(sum, e.weight()), reached, best);
        }
    }

    static OracleFrom oracleFrom(
            List<List<Edge>> g, int source) {
        boolean[] reached = new boolean[g.size()];
        long[] best = new long[g.size()];
        walkFrom(g, source, 0, reached, best);
        return new OracleFrom(reached, best);
    }

    static final class Holder {
        boolean exists;
        long best;
    }

    static void walkGlobal(List<List<Edge>> g, int u,
            long sum, int usedEdges, Holder holder) {
        if (usedEdges > 0
                && (!holder.exists || sum > holder.best)) {
            holder.exists = true;
            holder.best = sum;
        }
        for (Edge e : g.get(u)) {
            walkGlobal(g, e.to(),
                    Math.addExact(sum, e.weight()),
                    usedEdges + 1, holder);
        }
    }

    static GlobalOracle oracleGlobal(List<List<Edge>> g) {
        Holder holder = new Holder();
        for (int s = 0; s < g.size(); s++) {
            walkGlobal(g, s, 0, 0, holder);
        }
        return new GlobalOracle(holder.exists, holder.best);
    }

    static boolean validTopo(
            List<List<Edge>> g, List<Integer> order) {
        int n = g.size();
        if (order.size() != n) return false;
        int[] pos = new int[n];
        Arrays.fill(pos, -1);
        for (int i = 0; i < n; i++) {
            int v = order.get(i);
            if (v < 0 || v >= n || pos[v] != -1) return false;
            pos[v] = i;
        }
        for (int u = 0; u < n; u++) {
            for (Edge e : g.get(u)) {
                if (pos[u] >= pos[e.to()]) return false;
            }
        }
        return true;
    }

    static boolean validFromPath(
            List<List<Edge>> g, FromResult a, int target) {
        List<Integer> path = pathFrom(a, target);
        if (!a.reachable()[target]) return path.isEmpty();
        if (path.isEmpty() || path.get(0) != a.source()
                || path.get(path.size() - 1) != target) {
            return false;
        }
        boolean[] seen = new boolean[g.size()];
        long sum = 0;
        for (int i = 0; i < path.size(); i++) {
            int v = path.get(i);
            if (seen[v]) return false;
            seen[v] = true;
            if (i == 0) continue;
            int u = path.get(i - 1);
            if (a.parent()[v] != u) return false;
            boolean found = false;
            for (Edge e : g.get(u)) {
                if (e.to() == v && Math.addExact(
                        a.best()[u], e.weight()) == a.best()[v]) {
                    sum = Math.addExact(sum, e.weight());
                    found = true;
                    break;
                }
            }
            if (!found) return false;
        }
        return sum == a.best()[target];
    }

    // Do not trace parent past starts[end].
    static boolean validGlobalPath(
            List<List<Edge>> g, GlobalResult a) {
        List<Integer> path = pathGlobal(a);
        if (a.end() == -1) {
            if (!path.isEmpty()) return false;
            for (List<Edge> es : g) {
                if (!es.isEmpty()) return false;
            }
            return true;
        }
        if (path.size() < 2
                || path.get(0) != a.starts()[a.end()]
                || path.get(path.size() - 1) != a.end()) {
            return false;
        }

        boolean[] seen = new boolean[g.size()];
        long sum = 0;
        for (int i = 0; i < path.size(); i++) {
            int v = path.get(i);
            if (seen[v]) return false;
            seen[v] = true;
            if (i == 0) continue;
            int u = path.get(i - 1);
            if (a.parent()[v] != u) return false;
            boolean found = false;
            for (Edge e : g.get(u)) {
                if (e.to() != v) continue;
                long candidate = i == 1 ? e.weight()
                        : Math.addExact(a.best()[u], e.weight());
                if (candidate == a.best()[v]) {
                    sum = Math.addExact(sum, e.weight());
                    found = true;
                    break;
                }
            }
            if (!found) return false;
        }
        return sum == a.best()[a.end()];
    }

    static Counts verifySmallGraphs() {
        int graphs = 0, dags = 0, sources = 0;
        for (int n = 0; n <= 4; n++) {
            int total = 1 << (n * n);
            for (int mask = 0; mask < total; mask++) {
                List<List<Edge>> g = new ArrayList<>();
                for (int u = 0; u < n; u++) {
                    g.add(new ArrayList<>());
                }
                for (int u = 0; u < n; u++) {
                    for (int v = 0; v < n; v++) {
                        if ((mask & (1 << (u * n + v))) != 0) {
                            long w = (u * 5 + v * 3 + 2) % 9 - 4;
                            g.get(u).add(new Edge(v, w));
                        }
                    }
                }

                boolean cyc = oracleCycle(g);
                List<Integer> order = null;
                boolean rejected = false;
                try {
                    order = topoOrThrow(g);
                } catch (IllegalArgumentException ex) {
                    rejected = true;
                }
                if (cyc != rejected
                        || (!cyc && !validTopo(g, order))) {
                    throw new AssertionError(
                            "Cycle/topo n=" + n + " mask=" + mask);
                }

                if (!cyc) {
                    dags++;
                    GlobalResult glob = longestNonEmpty(g);
                    GlobalOracle refG = oracleGlobal(g);
                    if ((glob.end() != -1) != refG.exists()
                            || (refG.exists()
                                && glob.best()[glob.end()]
                                   != refG.best())
                            || !validGlobalPath(g, glob)) {
                        throw new AssertionError(
                                "Global n=" + n + " mask=" + mask);
                    }

                    for (int s = 0; s < n; s++) {
                        FromResult actual = longestFrom(g, s);
                        OracleFrom ref = oracleFrom(g, s);
                        for (int v = 0; v < n; v++) {
                            if (actual.reachable()[v]
                                    != ref.reachable()[v]
                                    || (actual.reachable()[v]
                                        && actual.best()[v]
                                           != ref.best()[v])
                                    || !validFromPath(g, actual, v)) {
                                throw new AssertionError(
                                        "Source n=" + n
                                        + " mask=" + mask
                                        + " s=" + s + " v=" + v);
                            }
                        }
                        sources++;
                    }
                }
                graphs++;
            }
        }
        return new Counts(graphs, dags, sources);
    }

    public static void main(String[] args) {
        List<List<Edge>> main = graph(7, new long[][]{
            {0,1,3}, {0,2,2}, {1,3,4}, {2,3,6},
            {1,4,-5}, {3,4,-2}, {3,5,2}, {4,5,7},
            {2,6,-3}, {5,6,1}
        });
        FromResult s = longestFrom(main, 0);
        GlobalResult glob = longestNonEmpty(main);
        System.out.println("sourceTopo=" + s.order());
        System.out.println("sourceDistances=" + showFrom(s));
        System.out.println("sourcePath6="
                + showPath(pathFrom(s, 6)));
        System.out.println("sourcePath0="
                + showPath(pathFrom(s, 0)));
        System.out.println("globalWeight=" + showGlobal(glob));
        System.out.println("globalPath="
                + showPath(pathGlobal(glob)));

        List<List<Edge>> disconnected = graph(4,
                new long[][]{{0,1,-3}, {2,3,8}});
        FromResult d = longestFrom(disconnected, 0);
        GlobalResult dg = longestNonEmpty(disconnected);
        System.out.println("unreachableDistances=" + showFrom(d));
        System.out.println("unreachablePath3="
                + showPath(pathFrom(d, 3)));
        System.out.println("unreachableGlobalWeight="
                + showGlobal(dg));
        System.out.println("unreachableGlobalPath="
                + showPath(pathGlobal(dg)));

        List<List<Edge>> negative = graph(3,
                new long[][]{{0,1,-5}, {0,2,-2}, {1,2,-4}});
        FromResult neg = longestFrom(negative, 0);
        GlobalResult ng = longestNonEmpty(negative);
        System.out.println("negativeSourceDistances="
                + showFrom(neg));
        System.out.println("negativeGlobalWeight="
                + showGlobal(ng));
        System.out.println("negativeGlobalPath="
                + showPath(pathGlobal(ng)));

        List<List<Edge>> tie = graph(4,
                new long[][]{
                    {0,1,2}, {0,2,1}, {1,3,0}, {2,3,1}
                });
        System.out.println("tieSourcePath3="
                + showPath(pathFrom(longestFrom(tie, 0), 3)));

        List<List<Edge>> parallel = graph(3,
                new long[][]{{0,1,3}, {0,1,8}, {1,2,2}});
        System.out.println("parallelDistances="
                + showFrom(longestFrom(parallel, 0)));

        try {
            longestFrom(graph(3,
                    new long[][]{{0,1,1}, {1,2,2}, {2,0,-3}}), 0);
            throw new AssertionError("Cycle accepted");
        } catch (IllegalArgumentException ex) {
            System.out.println("cycleRejected=" + ex.getMessage());
        }

        try {
            longestNonEmpty(graph(1,
                    new long[][]{{0,0,-5}}));
            throw new AssertionError("Self-loop accepted");
        } catch (IllegalArgumentException ex) {
            System.out.println("selfLoopRejected=" + ex.getMessage());
        }

        List<List<Edge>> empty = graph(0, new long[0][0]);
        System.out.println("emptyTopo=" + topoOrThrow(empty));
        System.out.println("emptyGlobalWeight="
                + showGlobal(longestNonEmpty(empty)));

        Counts checks = verifySmallGraphs();
        System.out.println("graphsChecked=" + checks.graphs());
        System.out.println("dagsChecked=" + checks.dags());
        System.out.println("sourcesChecked=" + checks.sources());
    }
}
~~~

Save as **DagLongestPathsDemo.java**, run with **JDK 17 or later**:

~~~bash
javac DagLongestPathsDemo.java
java DagLongestPathsDemo
~~~

**Expected output:**

~~~text
sourceTopo=[0, 1, 2, 3, 4, 5, 6]
sourceDistances=[0, 3, 2, 8, 6, 13, 14]
sourcePath6=0->2->3->4->5->6
sourcePath0=0
globalWeight=14
globalPath=0->2->3->4->5->6
unreachableDistances=[0, -3, -INF, -INF]
unreachablePath3=none
unreachableGlobalWeight=8
unreachableGlobalPath=2->3
negativeSourceDistances=[0, -5, -2]
negativeGlobalWeight=-2
negativeGlobalPath=0->2
tieSourcePath3=0->1->3
parallelDistances=[0, 8, 10]
cycleRejected=Graph is not a DAG
selfLoopRejected=Graph is not a DAG
emptyTopo=[]
emptyGlobalWeight=none
graphsChecked=66067
dagsChecked=573
sourcesChecked=2254
~~~

### Result Explanation

**Source 0 in main:** longest distance to 6 is 14, along `0→2→3→4→5→6`. Negative edge `3→4` does not spoil the path; total across the route decides.

**Global in main:** longest with a mandatory edge also equals 14, happening to start at 0. In the disconnected graph, source 0 cannot reach 3, yet global path `2→3` sums to 8.

**All edges negative:** global with at least one edge yields weight `−2` along `0→2`; if 0-edge paths are allowed, a single-vertex path gives a better value of 0.

**Tied weights:** paths `0→1→3` and `0→2→3` both total 2. The code updates only when strictly greater, so it keeps the earlier discovered path `0→1→3`.

**Parallel edges:** two `0→1` edges cost 3 and 8; picks 8, extends `1→2` costing 2, giving `best[2]=10`. To print exact edge lists with parallel edges, also store the chosen edge ID, not just the vertex `parent` array.

**Cycles:** Kahn rejects both 3-vertex cycles and self-loops; the sign of a cycle's weight sum does not change the fact that the graph is not a DAG.

**Empty graph:** `n=0` has an empty topological order, yet no valid source; the global mandatory-edge variant returns `none`.

## 11. 66,067-Small-Graph Test Oracle

The program brute-forces all **simple directed** graphs `n=0..4`. With `n` vertices, each ordered pair `u→v` (including `u=v`) has two choices: edge present or absent. Thus total graphs equal `2^(n²)`.

| `n` | Graphs | DAGs |
| ---: | ---: | ---: |
| 0 | 1 | 1 |
| 1 | 2 | 1 |
| 2 | 16 | 3 |
| 3 | 512 | 25 |
| 4 | 65,536 | 543 |
| **Total** | **66,067** | **573** |

For each present edge, assign deterministic weight `w(u,v)=((5u+3v+2) mod 9)−4`, covering negative, zero, and positive values. The exhaustive suite omits two parallel edges for the same `(u,v)`; the `parallel` case in `main` tests duplicate edges separately.

### Independent DAG Check

Uses a Warshall-style path-closure oracle. Initially `reach[u][v]` is true only when edge `u→v` exists, **without defaulting `reach[u][u]=true`**. Once intermediate vertices are allowed, if a positive-length path returns from `u` back to `u`, `reach[u][u]` becomes true, meaning a cycle exists. Kahn must **reject exactly** the graphs where the oracle reports a cycle.

For DAGs, it also confirms `order` contains each vertex once and every edge `u→v` has `u` positioned before `v`.

### Independent Longest-Value Check

Instead of DP, the oracle **enumerates all paths**:
- For each source `s` of a DAG, traverses all directed edge chains starting from `s` and records the maximum weight to each `v`.
- For the global variant, tries all starting vertices; records a path only if **at least one edge** was used.
- Compares `reachable` flags, `best` values, and checks every `parent` along returned paths matches a real edge and the right sum.
- For global, checks path reconstruction actually stops at `starts[end]` without accidentally attaching another prefix.

Across 573 DAGs, the total number of valid source choices is **2,254**. The program prints `graphsChecked=66067`, `dagsChecked=573`, `sourcesChecked=2254` once checks pass.

Oracles using `O(n³)` closure and path enumeration should be used only for **small graphs**. Passing tests does not replace proofs; general correctness rests on the topological invariant and the two cases for paths ending with edge `u→v`.

## 12. Boundary Cases and Common Mistakes

| Case | Exact Result |
| --- | --- |
| `n=0` | Empty DAG; `topo=[]`, no valid source `s`, global nonempty=`none` |
| Single vertex, no edges | From source `best[s]=0`; global nonempty=`none` |
| Single vertex with self-loop | Rejected due to cycle |
| All edges negative | Path from `s` to `s` stays 0; global nonempty can be negative |
| Multiple components | Single-source considers only reachable; global checks whole graph |
| Cycle in another component | Rejected because contract requires global DAG |
| Path weighing exact 0 | `reachable=true`, not unreachable |
| Parallel edges with differing weights | Relax both, pick larger result |
| Two co-optimal paths | Identical value, `parent` follows tie-breaking rule |
| `Long.MIN_VALUE` is an actual value | Use separate `reachable` to avoid sentinel collision |
| Sum overflows `long` | `Math.addExact` throws, wider arithmetic needed |
| No edges, `n>0` | From source only `s` reachable, global nonempty=`none` |
| Problem asks for most edges | Set every edge weight `=1` |
| Problem allows 0-edge paths | Global max is at least 0 when `n>0` |

Mistakes to avoid:

1. Running single-pass max-relaxation when the graph **has cycles**.
2. Iterating vertex labels ascending without checking **topological order**.
3. Setting `best[v]=0` for all vertices in a **single-source** problem, fabricating paths from other sources.
4. Using `Long.MIN_VALUE` as `−INF` and adding directly, causing fake paths or overflow.
5. Skipping negative edges out of thinking longest paths never use negative edges.
6. Applying a **greedy “pick largest next edge”** algorithm.
7. Confusing “most edges” with “maximum total weight.”
8. Not distinguishing **global with at least one edge** from allowing 0 edges.
9. Tracing global `parent` down to `−1`, past `globalStart[end]`.
10. Not updating `parent`/`start` when `best` improves.
11. Forgetting a deterministic tie-breaking policy when values match.
12. Ignoring parallel edges when computing indegrees or relaxing.
13. Omitting self-loops or cycles in disconnected components.
14. Using brute-force DFS on large DAGs instead of `O(V+E)` DP.
15. Not checking overflow in weight additions.
16. Forgetting that `parent` identifies **vertices**, not **edges**, in multigraphs.
17. Running Dijkstra after negating weights without checking the negative-edge assumption.
18. Reporting `best=0` instead of unreachable when no path exists from source.
19. Thinking “a path to `s` exists” means a path with edges returning to `s`, which is forbidden in a DAG.
20. Stating complexity as only `O(V)` while ignoring edge count `E`.

## 13. Exercises with Answers

**Exercise 1 — max-relax.** `0→1 (3),0→2 (2),1→3 (4),2→3 (6)`. Source 0, what is `best[3]`?

*Answer:* `max(3+4,2+6)=8`, path `0→2→3`.

**Exercise 2 — negative edges.** `0→1 (−7),1→2 (15),0→2 (4)`. Longest path from 0 to 2?

*Answer:* `0→1→2` totals 8, better than the direct edge of weight 4.

**Exercise 3 — disconnected components.** `0→1 (−3),2→3 (8)`, `s=0`. Answer to 3 and global answer with edges?

*Answer:* From source 0: 3 is unreachable. Global with edges: `2→3` of weight 8.

**Exercise 4 — two global definitions.** DAG `0→1 (−5),0→2 (−2)`. If at least one edge is required, what is the longest? If 0 edges are allowed?

*Answer:* Mandatory edge: `−2`. Allowing 0 edges: `0`.

**Exercise 5 — topological order.** Edge `2→1` exists; is order `[0,1,2]` valid?

*Answer:* No, because 2 must appear before 1. `[0,2,1]` is valid if no other constraints exist.

**Exercise 6 — self-loop.** Vertex 0 has edge `0→0 (−100)`. Is it a DAG?

*Answer:* No. Even with negative weight, it is a single-edge cycle.

**Exercise 7 — isolated source.** If `s` has no outgoing edges, what is `best[s]`?

*Answer:* `0`, corresponding to the 0-edge path consisting solely of `s`.

**Exercise 8 — parallel.** `0→1 (3),0→1 (8),1→2 (2)`. From 0, `best[2]`?

*Answer:* `10`, picking edge `0→1` weight 8 and `1→2` weight 2.

**Exercise 9 — ties.** `0→1 (2),0→2 (1),1→3 (0),2→3 (1)`. If 1 is processed before 2 and updates occur only when `candidate>best`, what is `parent[3]`?

*Answer:* `1`, path `0→1→3` of weight 2. Path `0→2→3` also weighs 2.

**Exercise 10 — reason for correctness.** Why is every `best[v]` already exact when `v`'s turn arrives in topological order?

*Answer:* Every incoming edge into `v` comes from a `u` preceding `v`, so every candidate through predecessor `u` was already relaxed when `best[u]` was optimal.

**Exercise 11 — global witness.** Why must `parent` tracing stop at `start` of the chosen path?

*Answer:* An optimal path may start fresh with an edge from `u`, even if `u` has a `parent` from another path. Tracing past `u` includes a prefix not belonging to the optimal sum.

**Exercise 12 — multiple sources.** Given a fixed DAG, can topological order be reused across 100 sources?

*Answer:* Yes. Compute topological order once, then reinitialize `reachable`/`best`/`parent` and max-relax for each source.

**Exercise 13 — positive cycle.** If repeating vertices is allowed and from `s` one can reach a positive loop and then `t`, does the longest path have a finite value?

*Answer:* No; one can repeat the positive loop arbitrarily to increase the sum without bound. That is not a DAG problem.

**Exercise 14 — edge count.** How many edges and how many vertices does path `0→2→3→4` have?

*Answer:* 3 edges and 4 vertices. If every edge has weight 1, total weight is 3.

## Conclusion

**Longest paths in a DAG are solvable in `O(V+E)`** because topological order guarantees every predecessor of a vertex is processed before it. Simply replace **min** relaxation with **max**, use a `reachable` flag to distinguish negative/0 paths from no path, and record `parent` upon improvements.

When a problem asks for **longest path anywhere**, clarify whether **0-edge paths** are allowed; if an edge is mandatory, DP must evaluate both “starting fresh at an edge” and “extending a path that already has edges,” while storing the starting point to reconstruct witnesses accurately. Negative weights do not hinder the algorithm; **directed cycles are the barrier that must be checked first**.
