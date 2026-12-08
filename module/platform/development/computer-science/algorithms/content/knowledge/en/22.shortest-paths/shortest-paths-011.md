# Multi-Source, Multi-Target, and All-Pairs Queries

The **shortest path** problem is usually taught first as: “Given a vertex `s`, find the shortest distance from `s` to every other vertex.” Yet in real applications, datasets may need to answer **thousands of source–target pairs**, find the **nearest point among multiple sources**, or compute **distances between all pairs of vertices**. These requirements are related yet **not equivalent**, so algorithm choice and preprocessing depend on the exact query pattern.

This lesson belongs to **Shortest Paths** in Computer Science Algorithms, focusing on **“Multi-Source, Multi-Target, and All-Pairs Queries”**. We will distinguish query types; consider directedness, nonnegative/negative edges, unreachable vertices, and negative cycles; apply **BFS, Dijkstra, Bellman–Ford, Floyd–Warshall, and Johnson** under valid assumptions; leverage **edge reversal** for many-sources–one-target; use **simultaneous multi-source initialization** when only distance to the nearest source is needed; and choose query-batching strategies by distinct source/target counts.

The standalone Java 17+ code at the end implements four approaches: **Floyd–Warshall**, **Johnson**, **multi-source Dijkstra**, and **grouping queries by source or by target on the reversed graph**. The code includes Floyd–Warshall path reconstruction and an independent verification suite over **4,113 exhaustive small graphs** and **700 seeded graphs**.

## 1. Graph Model and Questions to Answer

Let `G=(V,E)` be a graph with `n=|V|` vertices and `m=|E|` edges. Each edge `(u,v,w)` has weight `w`; when the **graph is directed**, one can only traverse from `u` to `v`. A path from `s` to `t` has total weight equal to the sum of `w` along its edges.

Denote `d(s,t)` as the **minimum cost** among paths from `s` to `t`:

- If `s=t` and no negative cycle affects it, `d(s,s)=0` (empty path).
- If no path exists from `s` to `t`, `d(s,t)=INF` (unreachable).
- If one can go from `s` to a **negative cycle**, loop around it arbitrarily, and still reach `t`, no finite minimum distance exists; theoretically the value drops unboundedly toward `−∞`.

**Before coding**, distinguish at least five query types:

| Query Type | Typical Input | Result |
| --- | --- | --- |
| Single source, many targets (SSSP) | `s`, all `V` or select targets | `d(s,v)` per `v` |
| Many sources, **nearest source** | Set `S` | `min` over `s` in `S` of `d(s,v)` for each `v` |
| Many sources, one fixed target | Multiple `s`, one `t` | `d(s,t)` per `s` |
| Many arbitrary pairs | `Q` pairs `(s_i,t_i)` | `Q` values `d(s_i,t_i)` in query order |
| All pairs (APSP) | All `s,t` in `V` | Matrix `D[s][t]=d(s,t)` of size `n×n` |

**Major trap:** multi-source Dijkstra with all sources initialized to 0 gives **a single minimum distance** to the nearest source; it **does not** return separate `d(s,v)` for each `s`. If a problem asks for a distance matrix of `k` sources, you usually must run SSSP separately per source or compute APSP.

## 2. Weight Types Dictate the Algorithm

| Scenario | Natural Tool | Conditions and Remarks |
| --- | --- | --- |
| All edges share equal cost, typically 1 | BFS | `O(n+m)`, no heap needed |
| Weights only 0 or 1 | 0–1 BFS | Uses deque, `O(n+m)` |
| Arbitrary **nonnegative** weights | Dijkstra + priority queue | `O((n+m)log n)` in simple heap bound |
| **Negative** edges, no relevant negative cycles | Bellman–Ford | `O(nm)` per source, handles negative edges |
| APSP, relatively small or dense graph | Floyd–Warshall | `O(n³)`, `O(n²)`, accepts negative edges without negative cycles |
| APSP, sparse graph, negative edges possible | Johnson | Bellman–Ford for potentials, then `n` Dijkstra runs |
| Very many queries from few sources | Cache SSSP runs | Recompute only when a new source appears |
| Very many sources to few targets | Reverse edges and SSSP from each target | Exploits `d_G(s,t)=d_reverse(t,s)` |

Never run Dijkstra directly when negative weights exist. If an undirected graph has a **negative edge** and traversing an edge in both directions is allowed, going `u→v→u` totals `2w<0`, creating a negative cycle in walk semantics, so general shortest-walk distances may lack finite bounds. The Java demo handles **directed graphs**; to represent an undirected edge, add **two directed edges**, while heeding the negative-edge warning above.

## 3. One Source → Many Targets: Reusing One SSSP Run

If queries are `(s,t1),(s,t2),...` from **the same `s`**, do not re-run Dijkstra from `s` for each target. Run **once** and keep array:

~~~text
dist[v] = d(s,v).

Each query (s,t):
    return dist[t] in O(1).
~~~

On a nonnegative-weight graph, Dijkstra with a binary heap and adjacency lists achieves `O((n+m)log n)` for one pass in the simple upper-bound analysis. For `Q` queries sharing a source, total time is `O((n+m)log n + Q)`, instead of repeating nearly identical work `Q` times.

With negative edges and no negative cycles from the source, use Bellman–Ford or a suitable method rather than “trying to patch Dijkstra.” Note that **a negative cycle only matters for pairs that can pass through it**; a finite APSP requirement typically checks the whole graph and rejects if a negative cycle exists in any component.

## 4. Many Sources → Nearest Source: Simultaneous Initialization

Given set `S={s1,s2,...,sk}`; the requirement is:

~~~text
nearest[v] = min_{s in S} d(s,v).
~~~

For nonnegative weights, **multi-source Dijkstra** differs from the single-source version only at initialization:

~~~text
dist[v] = INF for every v.

for s in S:
    dist[s] = 0
    push (distance=0, vertex=s) into priority queue.

while queue is not empty:
    pop vertex u with smallest distance
    relax every edge u -> v as in standard Dijkstra.
~~~

The exact interpretation is adding a **virtual super-source `q`** with weight-0 edges `q→s` for every `s` in `S`, then running Dijkstra from `q`. Every `q→v` path must start via some source in `S`, so `d(q,v)=min_s d(s,v)`. To avoid allocating an extra vertex/edges, push all sources into the heap at distance 0 upfront.

**Example:**

~~~text
Chosen sources S = {0,2}.
From 0, d(0,4)=7.
From 2, d(2,4)=6.

nearest[4] = min(7,6) = 6.
~~~

If `S` is empty, there is no source to start from: per the demo code's convention, every `nearest[v]` stays `INF`. Duplicate sources do not alter the result. If you also need **which source is nearest**, propagate an `origin` label on each relaxation and specify tie-breaking when sources tie.

**Do not use for per-source queries:** distance to the nearest source discards the remaining values. For instance, `nearest[4]=6` **does not** tell you `d(0,4)=7` if only `nearest` is stored.

## 5. Many Sources to One Fixed Target: Reversing Edges

In a **directed** graph, suppose many queries ask for `d(s,t)` with **fixed `t`** and varying `s`. Rather than running SSSP for every `s`, build the reversed graph `G^R` by flipping **each edge**:

~~~text
G:   (u -> v, weight w)
G^R: (v -> u, weight w)
~~~

Every path `s→...→t` in `G` corresponds one-to-one with a reversed path `t→...→s` in `G^R`, with the **same total weight**. Hence:

~~~text
d_G(s,t) = d_(G^R)(t,s).
~~~

With **one Dijkstra run from `t` on `G^R`** when weights are nonnegative, we obtain distances from all `s` to `t` in `G`.

Remember to reverse **edges**, not merely swap source/target arguments on the original graph. In directed graphs `d(s,t)` generally differs from `d(t,s)`; one direction may have a path while the other has none. For undirected graphs, `G^R` is essentially `G` itself if both directions carry equal weight.

If weights are negative, path correspondence under edge reversal still holds, yet SSSP on the reversed graph still requires Bellman–Ford or an appropriate method; **reversing edges does not make negative edges nonnegative**.

## 6. `Q` Queries `(s,t)`: Grouping by Source or by Target

Suppose there are `Q` query pairs, yet only **`S` distinct sources** and **`T` distinct targets**. With nonnegative weights, two simple strategies exist:

**A. Cache by source:**

~~~text
Each time a source s appears for the first time:
    run Dijkstra from s on G -> distFrom[s].

Answer query(s,t) with distFrom[s][t].
~~~

Time is roughly `O(S·(n+m)log n + Q)`, cache memory `O(Sn)` distances.

**B. Cache by target:**

~~~text
Reverse G into G^R once.
Each time a target t appears for the first time:
    run Dijkstra from t on G^R -> distTo[t].

Answer query(s,t) with distTo[t][s].
~~~

Time is `O(n+m + T·(n+m)log n + Q)`; cache `O(Tn)`.

If `S≤T`, caching by source is usually cheaper; if `T<S`, caching by target is usually cheaper. The Java program applies **that exact selection rule based on distinct source/target counts**, producing answers in the original query order. It does not handle negative-edge queries via Dijkstra.

**Takeaway:** `Q` can be huge while `S` or `T` is small. Processing time then scales not with `Q` graph runs, but with the number of **distinct endpoints** grouped. When `Q` is small, a few direct SSSP runs suffice; there is no need to spend `O(n²)` memory building a full APSP matrix.

## 7. When Should All Pairs Be Computed?

**All-Pairs Shortest Paths (APSP)** asks for `n×n` distances:

~~~text
D[i][j] = d(i,j).
~~~

The result has `n²` entries, so storing the full dense matrix requires **at least `Ω(n²)` memory**. Even with a very fast algorithm, **outputting all `n²` values** takes `Ω(n²)` time for output alone.

Three standard choices:

1. **SSSP from every vertex:** if weights are nonnegative, `n` Dijkstra runs; suited to sparse graphs where heaps perform well.
2. **Floyd–Warshall:** three-loop dynamic programming, `O(n³)` time, `O(n²)` memory; convenient when `n` is moderate, the graph is dense, or negative edges exist (with no negative cycles).
3. **Johnson:** run Bellman–Ford once to reweight edges nonnegative, then run Dijkstra `n` times; useful for sparse graphs with negative edges and **no negative cycles**.

If only a small subset of pairs is queried, computing all pairs can be wasteful. If millions of all-pair queries follow preprocessing and `n` is moderate, an APSP matrix answers `d(s,t)` in **`O(1)` per query**, trading preprocessing time and memory for lookup speed.

## 8. Floyd–Warshall: Dynamic Programming State

Number vertices `0` to `n−1`. Let `D^(k)[i][j]` be the minimum path cost from `i` to `j` whose **intermediate** vertices are drawn from `{0,...,k}`; endpoints are not constrained by that set.

Initialization before allowing intermediates:

~~~text
dist[i][i] = 0.
dist[u][v] = min(weights of direct edges u->v).
dist[i][j] = INF if no edge and i!=j.
~~~

If multiple parallel edges `u→v` exist, keep the **minimum weight** as the best direct edge; do not let a later edge overwrite a cheaper one.

At step `k`, a best path either:

- **Does not pass through `k` as an intermediate**: keeps old `dist[i][j]`.
- **Passes through `k`**: splits into paths `i→k` and `k→j`, giving candidate `dist[i][k]+dist[k][j]`.

Hence the recurrence:

~~~text
dist[i][j] = min(dist[i][j],
                 dist[i][k] + dist[k][j]).

for k = 0..n-1:
    for i = 0..n-1:
        for j = 0..n-1:
            if both dist[i][k] and dist[k][j] are not INF:
                relax dist[i][j].
~~~

Loop **`k` must be outermost** to preserve the invariant “allowing one more intermediate vertex `k`.” Moving `k` innermost breaks direct application of the standard DP proof, and some loop orders return wrong results.

In the in-place implementation, updating with fixed `k` is valid when there are no negative cycles, because best paths need not repeat intermediate `k`; states `D^(k−1)` and `D^(k)` remain consistent through the invariant.

## 9. Proof of Floyd–Warshall by Induction

**Base case:** before `k=0`, valid paths with zero intermediates are the empty path `i=j` or a direct edge `i→j`. Initializing `0` on the diagonal, min weight among parallel edges, and `INF` for absent edges is exact.

**Inductive step:** assume `dist` stores optimal answers with intermediates in `{0,...,k−1}`. Consider an optimal path with the set extended by `k`:

- If `k` is not used in the middle, the cost is no smaller than the prior state and equals candidate `dist[i][j]`.
- If `k` is used, without negative cycles there exists a shortest path not repeating `k` as an intermediate; split it at `k` into `i→k` and `k→j`, each half needing only earlier intermediates. Total cost equals candidate `dist[i][k]+dist[k][j]` by the inductive hypothesis.

Taking the min over **two exhaustive cases** yields the optimal result after `k`. After `k=n−1`, every vertex is allowed as an intermediate; we obtain `d(i,j)` for all pairs if no negative cycles exist.

When a negative cycle exists, the notion of “finite shortest length” can fail, and the formula must not be used to claim finite values for affected pairs. The code **rejects the entire APSP task** if any vertex `v` has `dist[v][v]<0` afterward.

## 10. Floyd–Warshall: Path Reconstruction with `next`

If only distances are needed, `dist` suffices. When printing an optimal path is needed, maintain **`next[i][j]`**, the next vertex to visit when starting from `i` toward `j` along the currently known shortest path.

Initialization:

~~~text
next[i][i] = i.
Cheapest direct edge i->j: next[i][j] = j.
No path: next[i][j] = -1.
~~~

When a path through `k` **strictly improves** `dist[i][j]`, update:

~~~text
dist[i][j] = dist[i][k] + dist[k][j].
next[i][j] = next[i][k].
~~~

To reconstruct the path from `s` to `t`, start at `s` and repeatedly follow `next[current][t]` until `t`. If `d(s,t)=INF`, return an empty list. If `s=t` and there is no negative cycle, the empty path can be represented as the single-vertex list `[s]`.

Example:

~~~text
Edges:
0->1 weight 2; 0->2 weight 9;
1->2 weight -3; 1->3 weight 4;
2->3 weight 2; 3->4 weight 1;
0->4 weight 20.

Shortest path 0->4:
0 -> 1 -> 2 -> 3 -> 4
Total = 2 + (-3) + 2 + 1 = 2.
~~~

The `next` table is meaningful only after confirming no negative cycles per the demo's contract. In code, `path` caps backtracking steps; if a logic bug creates a reconstruction loop, it throws `AssertionError` instead of looping infinitely.

## 11. `INF`, Unreachable Pairs, and Negative Cycles

Three concepts **must not be mixed**:

- **Finite distance:** a best path exists with a well-defined total weight.
- **Unreachable (`INF`):** no path exists from `s` to `t`.
- **Relevant negative cycle (`−∞`):** a path exists from `s` to a negative-weight cycle and from the cycle to `t`, allowing repeated loops to decrease the total unboundedly.

**`INF` is not an edge with a very large weight.** It is the “no path” status. Thus in Floyd–Warshall, skip addition if either term is `INF`; `INF+w` can overflow or yield nonsense.

To find negative cycles with Floyd, inspect diagonal entries afterward: if any `dist[v][v]<0`, a negative closed walk involving `v` exists. Finite APSP for **all** pairs does not exist in the usual sense; the demo program throws `IllegalArgumentException` for the whole APSP result.

In individual `s,t` queries, a negative cycle in a component unreachable from `s` or unable to reach `t` **need not affect** `d(s,t)`. Those cases need per-source/target impact checks rather than forcing every API to reject all pairs. The policy in this lesson's code is the clear policy of **global APSP**.

## 12. Johnson: Reweighting to Use Dijkstra

Johnson solves APSP on graphs that may have negative edges **yet no negative cycles**.

Step 1: add a **super-source `q`** with weight-0 edges `q→v` for every `v`, then run Bellman–Ford from `q`. Set `h[v]=d(q,v)`. Because `q` connects to every vertex, all `h[v]` are finite; if Bellman–Ford detects a negative cycle, Johnson cannot proceed.

Step 2: for each edge `u→v` of weight `w`, define new weight:

~~~text
w'(u,v) = w(u,v) + h[u] - h[v].
~~~

From the shortest-path inequality:

~~~text
h[v] <= h[u] + w(u,v)
=> w(u,v) + h[u] - h[v] >= 0.
~~~

Hence **every new weight is nonnegative**, the condition Dijkstra requires.

Step 3: run Dijkstra on the reweighted graph from **every source `s`**. If the new distance is `d'(s,t)`, restore the original distance via:

~~~text
d(s,t) = d'(s,t) - h[s] + h[t].
~~~

If `t` is unreachable from `s`, still return `INF`. Reweighting neither creates nor destroys paths; it only changes individual edge weights.

**Java implementation:** rather than constructing vertex `q`, initialize `h[v]=0` for all `v`. This is equivalent to Bellman–Ford from a super-source `q` with weight-0 edges to all vertices, since every vertex starts at distance 0. Then run `dijkstraCore` on weights adjusted by potentials.

## 13. Proof That Johnson Preserves Shortest Paths

Consider path `P: s=v0→v1→...→vk=t`. Its redefined total weight:

~~~text
w'(P)
= Σ [w(vi,vi+1) + h[vi] - h[vi+1]]
= Σ w(vi,vi+1) + h[s] - h[t]
= w(P) + h[s] - h[t].
~~~

Potentials at internal vertices **cancel pairwise**. For fixed `s,t`, the difference `h[s]−h[t]` is a **constant across all paths** from `s` to `t`. Thus whichever path is smallest under `w` is also smallest under `w'`, and vice versa.

Since all `w'` are nonnegative, Dijkstra computes `d'(s,t)` accurately. Inverting the shift yields `d(s,t)`. Bellman–Ford from the super-source ensures `h` is valid and detects global negative cycles before running Dijkstra.

**If you forget to restore `h`:** the returned results are distances on the reweighted graph, not original distances. **If you skip Bellman–Ford:** negative `w'` can remain, stripping Dijkstra of its correctness guarantee.

## 14. Time Analysis of Floyd, Johnson, and Repeated Dijkstra

| Approach | Full Preprocessing Time | Memory to Store All Results |
| --- | --- | --- |
| Floyd–Warshall | `O(n³)` | `O(n²)` |
| `n` Dijkstra runs, `w≥0` | `O(n(n+m)log n)` with binary heap | `O(n²)` |
| Johnson, no negative cycles | `O(nm + n(n+m)log n)` | `O(n²)` |
| SSSP from `S` distinct sources | `O(S(n+m)log n)` if `w≥0` | `O(Sn)` if caching rows |
| Reversed SSSP from `T` distinct targets | `O(n+m + T(n+m)log n)` if `w≥0` | `O(Tn)` if caching |
| Multi-source nearest, `w≥0` | `O((n+m)log n)` single pass | `O(n+m)` including graph and result |

Time formulas with Dijkstra assume binary-heap implementations that may hold multiple records per vertex and discard stale records; `O((n+m)log n)` suffices for choosing strategies within typical `n,m` bounds.

**Choosing by density:** on dense graphs with `m≈n²` and moderate `n`, Floyd `O(n³)` is often more attractive than Johnson running Dijkstra `n` times with log factors. On sparse graphs `m≈n` needing APSP with negative edges, Johnson leverages heaps after a single Bellman–Ford run. When `Q` is small, running directly or grouping queries rarely requires the full matrix.

Do not overlook **`O(n²)` memory**: even if an algorithm processes sparse edges efficiently, a **full APSP matrix** still has `n²` values. If only a few pairs are needed, caching just the needed rows is far more economical.

## 15. Two Examples to Avoid Confusing Source and Target

**Example A — negative edges without negative cycles**:

~~~text
0 -> 1:  2
0 -> 2:  9
1 -> 2: -3
1 -> 3:  4
2 -> 3:  2
3 -> 4:  1
0 -> 4: 20
~~~

This directed graph is acyclic. Floyd–Warshall and Johnson both produce row 0:

~~~text
d(0,*) = [0, 2, -1, 1, 2].
Path 0->4: [0,1,2,3,4], total weight 2.
Path from 4 back to 0 does not exist => INF.
~~~

Having edge `1→2` of weight `−3` **does not invalidate a negative path**; only **negative cycles** prevent finite minima. Direct Dijkstra must not be used here because of the negative edge.

**Example B — all nonnegative weights**, edges:

~~~text
0->1:4, 0->2:1, 2->1:2,
1->3:1, 2->3:7, 3->4:3, 2->4:20.
~~~

From source 0, the cheapest path to 4 is `0→2→1→3→4` totaling `1+2+1+3=7`. From source 2 to 4 it is `2→1→3→4`, totaling `2+1+3=6`.

If source set `S={0,2}`, multi-source nearest gives:

~~~text
nearest(*) = [0, 2, 0, 3, 6].
~~~

If many queries ask to the same target 4, running Dijkstra from 4 on the **reversed graph** gives:

~~~text
d(*,4) = [7, 4, 6, 3, 0].
~~~

The two arrays have **completely different meanings**. In particular `nearest[1]=2` while `d(1,4)=4`; never use the first array to answer the second question.

## 16. Java 17+: Four Strategies in One Complete Program

Save the code below in **ManyShortestPaths.java**. The program implements:

- **`floydWarshall(Graph)`:** distance matrix and `next` table to reconstruct one path.
- **`johnson(Graph)`:** computes potentials via super-source-style Bellman–Ford, reweights, and runs Dijkstra from all vertices.
- **`multiSourceNearest(Graph,int[])`:** pushes multiple sources into the heap with `dist=0`, returning min from any source.
- **`distancesToTarget(Graph,int)`:** reverses edges and runs Dijkstra from the target.
- **`answerQueries(Graph,List<Query>)`:** counts distinct sources and targets; caches along the smaller side.
- **`verify()`:** cross-checks many small graphs against per-source Bellman–Ford, tests Floyd and Johnson on negative cycles, verifies reconstructed paths, and checks queries.

**Code scope:** **directed** graphs, up to 500 vertices, integer weights in `[−1,000,000, 1,000,000]` so intermediate calculations stay far from `long` limits and sentinel `INF=Long.MAX_VALUE/4`. Inputs outside the contract are rejected. In production code without similar numeric bounds, carefully bound all paths or use wider arithmetic; **never treat `Long.MAX_VALUE` itself as mathematical infinity**.

The Dijkstra and source/target query APIs **reject negative edges**, even when negative edges do not lie on queried paths, as a simple and clear contract for the demo. Floyd and Johnson accept negative edges if no negative cycle exists; both reject upon detecting any negative cycle.

~~~java
import java.util.ArrayList;
import java.util.Arrays;
import java.util.Comparator;
import java.util.List;
import java.util.PriorityQueue;
import java.util.Random;
import java.util.StringJoiner;

public final class ManyShortestPaths {
    private static final long INF = Long.MAX_VALUE / 4;

    public record Edge(int from, int to, long weight) { }
    public record Query(int from, int to) { }
    private record State(int vertex, long distance) { }

    public static final class Graph {
        private final int n;
        private final List<Edge> edges;
        private final List<List<Edge>> adj;

        public Graph(int n, List<Edge> input) {
            if (n < 0 || n > 500 || input == null) {
                throw new IllegalArgumentException("demo requires 0<=n<=500");
            }
            for (Edge e : input) {
                if (e == null || e.from() < 0 || e.from() >= n
                        || e.to() < 0 || e.to() >= n
                        || e.weight() < -1_000_000L
                        || e.weight() > 1_000_000L) {
                    throw new IllegalArgumentException("invalid edge");
                }
            }
            this.n = n;
            this.edges = List.copyOf(input);
            adj = new ArrayList<>(n);
            for (int i = 0; i < n; i++) {
                adj.add(new ArrayList<>());
            }
            for (Edge e : edges) {
                adj.get(e.from()).add(e);
            }
        }

        public int vertexCount() {
            return n;
        }

        public boolean hasNegativeEdge() {
            for (Edge e : edges) {
                if (e.weight() < 0) {
                    return true;
                }
            }
            return false;
        }

        public Graph reverse() {
            List<Edge> reversed = new ArrayList<>();
            for (Edge e : edges) {
                reversed.add(new Edge(e.to(), e.from(), e.weight()));
            }
            return new Graph(n, reversed);
        }
    }

    public static final class FloydResult {
        private final long[][] dist;
        private final int[][] next;

        private FloydResult(long[][] dist, int[][] next) {
            this.dist = dist;
            this.next = next;
        }

        public long distance(int from, int to) {
            if (from < 0 || from >= dist.length
                    || to < 0 || to >= dist.length) {
                throw new IllegalArgumentException("invalid vertex");
            }
            return dist[from][to];
        }

        public long[] row(int source) {
            if (source < 0 || source >= dist.length) {
                throw new IllegalArgumentException("invalid source");
            }
            return dist[source].clone();
        }

        public List<Integer> path(int from, int to) {
            if (distance(from, to) == INF) {
                return List.of();
            }
            List<Integer> result = new ArrayList<>();
            result.add(from);
            int cursor = from;
            for (int hops = 0; cursor != to && hops < dist.length; hops++) {
                cursor = next[cursor][to];
                if (cursor < 0) {
                    throw new AssertionError("broken successor matrix");
                }
                result.add(cursor);
            }
            if (cursor != to) {
                throw new AssertionError("successor loop");
            }
            return List.copyOf(result);
        }
    }

    private ManyShortestPaths() { }

    public static FloydResult floydWarshall(Graph g) {
        int n = g.n;
        long[][] dist = new long[n][n];
        int[][] next = new int[n][n];
        for (int i = 0; i < n; i++) {
            Arrays.fill(dist[i], INF);
            Arrays.fill(next[i], -1);
            dist[i][i] = 0;
            next[i][i] = i;
        }
        for (Edge e : g.edges) {
            if (e.weight() < dist[e.from()][e.to()]) {
                dist[e.from()][e.to()] = e.weight();
                next[e.from()][e.to()] = e.to();
            }
        }
        for (int k = 0; k < n; k++) {
            for (int i = 0; i < n; i++) {
                if (dist[i][k] == INF) {
                    continue;
                }
                for (int j = 0; j < n; j++) {
                    if (dist[k][j] == INF) {
                        continue;
                    }
                    long candidate = Math.addExact(dist[i][k], dist[k][j]);
                    if (candidate < dist[i][j]) {
                        dist[i][j] = candidate;
                        next[i][j] = next[i][k];
                    }
                }
            }
        }
        for (int v = 0; v < n; v++) {
            if (dist[v][v] < 0) {
                throw new IllegalArgumentException("negative cycle");
            }
        }
        return new FloydResult(dist, next);
    }

    private static long[] dijkstraCore(Graph g, int[] sources,
                                        long[] potential) {
        long[] dist = new long[g.n];
        Arrays.fill(dist, INF);
        PriorityQueue<State> queue =
                new PriorityQueue<>(Comparator.comparingLong(State::distance));
        for (int source : sources) {
            checkVertex(g, source);
            if (dist[source] != 0) {
                dist[source] = 0;
                queue.add(new State(source, 0));
            }
        }
        while (!queue.isEmpty()) {
            State current = queue.remove();
            int u = current.vertex();
            if (current.distance() != dist[u]) {
                continue;
            }
            for (Edge e : g.adj.get(u)) {
                long weight = e.weight();
                if (potential != null) {
                    weight = Math.subtractExact(
                            Math.addExact(weight, potential[u]),
                            potential[e.to()]);
                }
                if (weight < 0) {
                    throw new IllegalArgumentException(
                            "Dijkstra requires nonnegative edges");
                }
                long candidate = Math.addExact(dist[u], weight);
                if (candidate < dist[e.to()]) {
                    dist[e.to()] = candidate;
                    queue.add(new State(e.to(), candidate));
                }
            }
        }
        return dist;
    }

    private static void checkVertex(Graph g, int vertex) {
        if (vertex < 0 || vertex >= g.n) {
            throw new IllegalArgumentException("invalid vertex");
        }
    }

    private static void requireNonnegative(Graph g) {
        if (g.hasNegativeEdge()) {
            throw new IllegalArgumentException("negative edge not allowed");
        }
    }

    public static long[] dijkstra(Graph g, int source) {
        requireNonnegative(g);
        return dijkstraCore(g, new int[] {source}, null);
    }

    public static long[] multiSourceNearest(Graph g, int[] sources) {
        if (sources == null) {
            throw new IllegalArgumentException("null sources");
        }
        requireNonnegative(g);
        return dijkstraCore(g, sources, null);
    }

    public static long[] distancesToTarget(Graph g, int target) {
        requireNonnegative(g);
        checkVertex(g, target);
        return dijkstra(g.reverse(), target);
    }

    public static long[] answerQueries(Graph g, List<Query> queries) {
        if (queries == null) {
            throw new IllegalArgumentException("null queries");
        }
        requireNonnegative(g);
        boolean[] sourceUsed = new boolean[g.n];
        boolean[] targetUsed = new boolean[g.n];
        int sourceCount = 0, targetCount = 0;
        for (Query q : queries) {
            if (q == null) {
                throw new IllegalArgumentException("null query");
            }
            checkVertex(g, q.from());
            checkVertex(g, q.to());
            if (!sourceUsed[q.from()]) {
                sourceUsed[q.from()] = true;
                sourceCount++;
            }
            if (!targetUsed[q.to()]) {
                targetUsed[q.to()] = true;
                targetCount++;
            }
        }

        long[] answers = new long[queries.size()];
        long[][] cache = new long[g.n][];
        if (sourceCount <= targetCount) {
            for (int k = 0; k < queries.size(); k++) {
                Query q = queries.get(k);
                if (cache[q.from()] == null) {
                    cache[q.from()] = dijkstra(g, q.from());
                }
                answers[k] = cache[q.from()][q.to()];
            }
        } else {
            Graph reversed = g.reverse();
            for (int k = 0; k < queries.size(); k++) {
                Query q = queries.get(k);
                if (cache[q.to()] == null) {
                    cache[q.to()] = dijkstra(reversed, q.to());
                }
                answers[k] = cache[q.to()][q.from()];
            }
        }
        return answers;
    }

    public static long[][] johnson(Graph g) {
        int n = g.n;
        long[] potential = new long[n];
        for (int iteration = 0; iteration < n; iteration++) {
            boolean changed = false;
            for (Edge e : g.edges) {
                long candidate = Math.addExact(
                        potential[e.from()], e.weight());
                if (candidate < potential[e.to()]) {
                    potential[e.to()] = candidate;
                    changed = true;
                }
            }
            if (!changed) {
                break;
            }
            if (iteration == n - 1) {
                throw new IllegalArgumentException("negative cycle");
            }
        }
        long[][] result = new long[n][n];
        for (int source = 0; source < n; source++) {
            long[] reweighted = dijkstraCore(g,
                    new int[] {source}, potential);
            for (int target = 0; target < n; target++) {
                if (reweighted[target] == INF) {
                    result[source][target] = INF;
                } else {
                    result[source][target] = Math.addExact(
                            Math.subtractExact(reweighted[target],
                                    potential[source]),
                            potential[target]);
                }
            }
        }
        return result;
    }

    private static long[] bellmanFordReference(Graph g, int source) {
        long[] dist = new long[g.n];
        Arrays.fill(dist, INF);
        dist[source] = 0;
        for (int iteration = 1; iteration < g.n; iteration++) {
            boolean changed = false;
            for (Edge e : g.edges) {
                if (dist[e.from()] == INF) {
                    continue;
                }
                long candidate = Math.addExact(
                        dist[e.from()], e.weight());
                if (candidate < dist[e.to()]) {
                    dist[e.to()] = candidate;
                    changed = true;
                }
            }
            if (!changed) {
                break;
            }
        }
        return dist;
    }

    private static boolean hasNegativeCycleReference(Graph g) {
        long[] dist = new long[g.n];
        for (int iteration = 0; iteration < g.n; iteration++) {
            boolean changed = false;
            for (Edge e : g.edges) {
                long candidate = Math.addExact(
                        dist[e.from()], e.weight());
                if (candidate < dist[e.to()]) {
                    dist[e.to()] = candidate;
                    changed = true;
                }
            }
            if (!changed) {
                return false;
            }
            if (iteration == g.n - 1) {
                return true;
            }
        }
        return false;
    }

    private static void checkPaths(Graph g, FloydResult f) {
        for (int source = 0; source < g.n; source++) {
            for (int target = 0; target < g.n; target++) {
                List<Integer> path = f.path(source, target);
                if (f.distance(source, target) == INF) {
                    if (!path.isEmpty()) {
                        throw new AssertionError("unreachable path is nonempty");
                    }
                    continue;
                }
                if (path.size() == 0 || path.size() > g.n + 1
                        || path.get(0) != source
                        || path.get(path.size() - 1) != target) {
                    throw new AssertionError("invalid path endpoints/size");
                }
                long weight = 0;
                for (int i = 0; i + 1 < path.size(); i++) {
                    int u = path.get(i), v = path.get(i + 1);
                    long minimum = INF;
                    for (Edge e : g.edges) {
                        if (e.from() == u && e.to() == v) {
                            minimum = Math.min(minimum, e.weight());
                        }
                    }
                    if (minimum == INF) {
                        throw new AssertionError("path uses absent arc");
                    }
                    weight += minimum;
                }
                if (weight != f.distance(source, target)) {
                    throw new AssertionError("path cost mismatch");
                }
            }
        }
    }

    private static void compare(Graph g) {
        boolean negativeCycle = hasNegativeCycleReference(g);
        FloydResult floyd = null;
        long[][] johnson = null;
        boolean floydRejected = false, johnsonRejected = false;
        try {
            floyd = floydWarshall(g);
        } catch (IllegalArgumentException expected) {
            floydRejected = true;
        }
        try {
            johnson = johnson(g);
        } catch (IllegalArgumentException expected) {
            johnsonRejected = true;
        }
        if (negativeCycle) {
            if (!floydRejected || !johnsonRejected) {
                throw new AssertionError("negative cycle not rejected");
            }
            return;
        }
        if (floydRejected || johnsonRejected) {
            throw new AssertionError("false negative-cycle rejection");
        }
        checkPaths(g, floyd);
        for (int source = 0; source < g.n; source++) {
            long[] baseline = bellmanFordReference(g, source);
            if (!Arrays.equals(baseline, floyd.row(source))
                    || !Arrays.equals(baseline, johnson[source])) {
                throw new AssertionError("APSP mismatch");
            }
        }
        if (!g.hasNegativeEdge() && g.n > 0) {
            for (int source = 0; source < g.n; source++) {
                if (!Arrays.equals(dijkstra(g, source), floyd.row(source))) {
                    throw new AssertionError("Dijkstra mismatch");
                }
            }
            int[] sources = {0, g.n - 1, 0};
            long[] nearest = multiSourceNearest(g, sources);
            for (int target = 0; target < g.n; target++) {
                long expected = Math.min(floyd.distance(0, target),
                        floyd.distance(g.n - 1, target));
                if (nearest[target] != expected) {
                    throw new AssertionError("multi-source mismatch");
                }
            }
            long[] toLast = distancesToTarget(g, g.n - 1);
            for (int source = 0; source < g.n; source++) {
                if (toLast[source] != floyd.distance(source, g.n - 1)) {
                    throw new AssertionError("reverse-graph mismatch");
                }
            }
            List<Query> oneSource = new ArrayList<>();
            List<Query> oneTarget = new ArrayList<>();
            for (int vertex = 0; vertex < g.n; vertex++) {
                oneSource.add(new Query(0, vertex));
                oneTarget.add(new Query(vertex, g.n - 1));
            }
            long[] sourceResults = answerQueries(g, oneSource);
            long[] targetResults = answerQueries(g, oneTarget);
            for (int i = 0; i < g.n; i++) {
                if (sourceResults[i] != floyd.distance(0, i)
                        || targetResults[i] != floyd.distance(i, g.n - 1)) {
                    throw new AssertionError("batched-query mismatch");
                }
            }
        }
    }

    private static void verify() {
        int exhaustiveCases = 0;
        long[] choices = {-2, 0, 3};
        for (int n = 1; n <= 3; n++) {
            List<int[]> candidateArcs = new ArrayList<>();
            for (int u = 0; u < n; u++) {
                for (int v = 0; v < n; v++) {
                    if (u != v) {
                        candidateArcs.add(new int[] {u, v});
                    }
                }
            }
            int combinations = 1;
            for (int i = 0; i < candidateArcs.size(); i++) {
                combinations *= 4;
            }
            for (int code = 0; code < combinations; code++) {
                int rest = code;
                List<Edge> edges = new ArrayList<>();
                for (int[] arc : candidateArcs) {
                    int choice = rest % 4;
                    rest /= 4;
                    if (choice > 0) {
                        edges.add(new Edge(arc[0], arc[1],
                                choices[choice - 1]));
                    }
                }
                compare(new Graph(n, edges));
                exhaustiveCases++;
            }
        }

        Random random = new Random(2962026L);
        int seededCases = 0;
        for (int n = 2; n <= 8; n++) {
            for (int trial = 0; trial < 100; trial++) {
                List<Edge> edges = new ArrayList<>();
                int m = random.nextInt(2 * n + 3);
                for (int i = 0; i < m; i++) {
                    edges.add(new Edge(random.nextInt(n),
                            random.nextInt(n), random.nextInt(9) - 3));
                }
                compare(new Graph(n, edges));
                seededCases++;
            }
        }
        compare(new Graph(0, List.of()));

        try {
            floydWarshall(new Graph(2, List.of(
                    new Edge(0, 1, -2), new Edge(1, 0, 1))));
            throw new AssertionError("negative cycle accepted");
        } catch (IllegalArgumentException expected) {
        }
        try {
            multiSourceNearest(new Graph(2, List.of(
                    new Edge(0, 1, -1))), new int[] {0});
            throw new AssertionError("negative edge accepted by Dijkstra");
        } catch (IllegalArgumentException expected) {
        }
        try {
            dijkstra(new Graph(2, List.of()), 2);
            throw new AssertionError("invalid source accepted");
        } catch (IllegalArgumentException expected) {
        }

        System.out.println("Verified " + exhaustiveCases
                + " exhaustive small directed graphs: PASS");
        System.out.println("Verified " + seededCases
                + " seeded directed graphs: PASS");
        System.out.println("Path, multi-source and query checks: PASS");
    }

    private static String format(long[] distances) {
        StringJoiner joiner = new StringJoiner(", ", "[", "]");
        for (long distance : distances) {
            joiner.add(distance == INF ? "INF" : Long.toString(distance));
        }
        return joiner.toString();
    }

    public static void main(String[] args) {
        Graph negativeEdges = new Graph(5, List.of(
                new Edge(0, 1, 2), new Edge(0, 2, 9),
                new Edge(1, 2, -3), new Edge(1, 3, 4),
                new Edge(2, 3, 2), new Edge(3, 4, 1),
                new Edge(0, 4, 20)));
        FloydResult floyd = floydWarshall(negativeEdges);
        long[][] johnson = johnson(negativeEdges);
        System.out.println("Negative-edge Floyd row 0: "
                + format(floyd.row(0)));
        System.out.println("Negative-edge Johnson row 0: "
                + format(johnson[0]));
        System.out.println("Floyd path 0 to 4: " + floyd.path(0, 4));
        System.out.println("Unreachable 4 to 0: "
                + format(new long[] {floyd.distance(4, 0)}));

        Graph nonnegative = new Graph(5, List.of(
                new Edge(0, 1, 4), new Edge(0, 2, 1),
                new Edge(2, 1, 2), new Edge(1, 3, 1),
                new Edge(2, 3, 7), new Edge(3, 4, 3),
                new Edge(2, 4, 20)));
        System.out.println("Multi-source {0,2}: "
                + format(multiSourceNearest(nonnegative,
                        new int[] {0, 2})));
        System.out.println("Distances to target 4: "
                + format(distancesToTarget(nonnegative, 4)));
        long[] answer = answerQueries(nonnegative, List.of(
                new Query(0, 4), new Query(2, 3),
                new Query(1, 4), new Query(4, 0),
                new Query(0, 3), new Query(2, 1)));
        System.out.println("Query answers: " + format(answer));

        boolean negativeCycleRejected = false;
        try {
            johnson(new Graph(2, List.of(
                    new Edge(0, 1, -2), new Edge(1, 0, 1))));
        } catch (IllegalArgumentException expected) {
            negativeCycleRejected = true;
        }
        System.out.println("Negative cycle rejected: "
                + negativeCycleRejected);
        verify();
    }
}
~~~

Compile and run:

~~~bash
javac ManyShortestPaths.java
java ManyShortestPaths
~~~

**Exact stdout** of the program:

~~~text
Negative-edge Floyd row 0: [0, 2, -1, 1, 2]
Negative-edge Johnson row 0: [0, 2, -1, 1, 2]
Floyd path 0 to 4: [0, 1, 2, 3, 4]
Unreachable 4 to 0: [INF]
Multi-source {0,2}: [0, 2, 0, 3, 6]
Distances to target 4: [7, 4, 6, 3, 0]
Query answers: [7, 3, 4, INF, 4, 2]
Negative cycle rejected: true
Verified 4113 exhaustive small directed graphs: PASS
Verified 700 seeded directed graphs: PASS
Path, multi-source and query checks: PASS
~~~

The output clearly shows an unreachable pair query (`INF`), concrete path `0→4`, multi-source nearest, distances-to-target, and a mixed query list. If edge ordering among equal-weight edges changes, the **reconstructed path** may differ while shortest distances must stay invariant.

## 17. Independent Cross-Check Against Per-Source Bellman–Ford

To verify Floyd and Johnson, the code does not merely compare them against **each other**. When a graph **has no negative cycles**, the program also computes a reference array per source using Bellman–Ford:

~~~text
dist[s] = 0; dist[v != s] = INF.
Repeat up to n-1 passes:
    for each edge u->v weight w:
        if dist[u] finite:
            dist[v] = min(dist[v], dist[u]+w).
~~~

Without negative cycles, every reachable pair has a simple shortest path using at most `n−1` edges. After `n−1` relaxation rounds, Bellman–Ford recovers exact values; compare **element by element** with the corresponding rows of Floyd and Johnson.

To detect negative cycles in **any component**, the test suite also runs a Bellman–Ford pass with all `dist[v]=0` (equivalent to a super-source connected to all vertices). If the `n`-th pass still relaxes an edge, the graph has a negative cycle; it then verifies **both Floyd and Johnson reject**, rather than forcing them to return a wrong finite matrix.

Specific path verification checks whether **every path reconstructed via `next`** starts and ends at the right vertices, uses actual edges, sums to `dist`, and avoids spurious loops. This tests **actual witnesses**, not merely a numeric distance.

## 18. Exhaustive Testing on 4,113 Small Directed Graphs

The test suite generates graphs with `n=1,2,3`; for each directed arc `u→v`, `u≠v`, there are **4 choices**:

~~~text
0: no edge.
1: edge of weight -2.
2: edge of weight 0.
3: edge of weight 3.
~~~

There are `n(n−1)` ordered pairs `u≠v`, so the number of configurations per `n` is:

~~~text
n=1: 4^0 =    1
n=2: 4^2 =   16
n=3: 4^6 = 4096

Total = 1+16+4096 = 4113 graphs.
~~~

Cases include negative edges, weight-0 edges, disconnected components, negative cycles, and multiple equal-cost paths. For each graph:

1. Check negative-cycle existence using the super-source Bellman–Ford oracle.
2. If a negative cycle exists: both Floyd and Johnson must reject.
3. If no negative cycle exists: compare **every `d(s,t)`** across Floyd, Johnson, and per-source Bellman–Ford.
4. Check validity and cost of paths returned by Floyd.
5. If all edges are nonnegative: additionally compare Dijkstra, multi-source nearest, and both query-caching directions.

Thus the code is checked across all **small graph combinations**, not just a few clean examples.

## 19. Seeded Random Testing on 700 Graphs

After exhaustive testing, the program generates 100 graphs for each size `n` from 2 to 8, totaling:

~~~text
7 sizes x 100 trials = 700 directed graphs.
~~~

With seed `Random(2962026L)`, edge count is chosen in `[0,2n+2]`, endpoints are independent vertices (thus producing **self-loops and parallel edges**), and integer weights range from `−3` to `5`. Negative cycles are detected and rejected by Floyd/Johnson; graphs without negative cycles are compared against Bellman–Ford.

The suite also checks an empty graph `n=0`, a negative cycle `0→1` weight `−2` and `1→0` weight `+1`, Dijkstra rejecting negative edges, and rejecting source index exceeding `n−1`.

**Scope note:** `4,113+700=4,813` configurations are generated across the two suites, besides boundary cases. Passing tests does not replace proofs of Floyd, Johnson, or edge reversal; they help catch implementation bugs, off-by-one errors, sentinels, missing `INF` handling, or wrong `next` updates.

## 20. Choosing an Algorithm for Real Problems

A concise selection workflow:

1. **Determine edge orientation:** directed or undirected; must both directions be added?
2. **Determine weight domain:** 1, `{0,1}`, nonnegative, negative possible, negative cycles possible?
3. **Determine output:** single pair; single source; nearest of many sources; per-source arrays; single target; many pairs; or APSP?
4. **Count distinct sources/targets** in `Q` queries.
5. If only min to a set of sources is needed and `w≥0`, run **multi-source Dijkstra once**.
6. If many sources lead to one target and `w≥0`, run **Dijkstra on the reversed graph**.
7. If queries have few distinct sources, cache SSSP rows; if few distinct targets, cache on the reversed graph.
8. If all `n²` pairs are needed, pick **`n` SSSP runs**, **Floyd**, or **Johnson** based on sparsity, weights, and memory.
9. If negative edges exist, **never run Dijkstra directly**; if an affecting negative cycle exists, establish clear policy for `−∞` or APSP rejection.
10. If paths must be output, store **`parent`/`predecessor`** in SSSP or **`next`** in Floyd; distances alone cannot reconstruct paths.
11. Test **unreachable** cases, parallel edges, weight-0 paths, self-loops, and overflow.
12. Use small oracles to cross-check query modes before optimizing run counts.

**Do not optimize the wrong problem:** asking “from the nearest warehouse to every location” needs only the min across warehouses, whereas asking “from each warehouse to every location” requires preserving each warehouse's labels. Initializing multiple sources at 0 solves only the first question.

## 21. Common Mistakes

| Mistake | Why It Is Wrong | Fix |
| --- | --- | --- |
| Running multi-source Dijkstra and treating it as per-source rows | Taking the min discards source identity | Run SSSP per source or APSP |
| Swapping source and target without reversing edges | In directed graphs, `d(s,t)` usually differs from `d(t,s)` | Build reversed graph `G^R` |
| Using Dijkstra with negative edges | Vertex-settling condition fails | Bellman–Ford / Johnson / Floyd |
| Running Johnson without computing potentials | Reweighted edges may still be negative | Bellman–Ford from super-source |
| Forgetting to restore `d'` back to `d` after Dijkstra | Returns costs on the reweighted graph | `d = d' - h[s] + h[t]` |
| Swapping Floyd loop order arbitrarily | Breaks intermediate-vertex invariant | Keep `k` outermost |
| Not initializing `dist[i][i]=0` | Breaks empty walks | Fill `0` on the diagonal |
| Not taking min across parallel edges | May retain a more expensive direct edge | Take min when ingesting edges |
| Adding `INF` like a regular number | Overflow/spurious results | Add only when both parts are finite |
| Skipping negative-cycle check | No finite `d` exists for affected pairs | Check `dist[v][v]<0` or Bellman–Ford |
| Caching per individual query | Repeats work for the same source/target | Group by distinct endpoints |
| Not storing `next`/`parent` yet needing paths | Leaves only distance numbers | Record backtracking metadata |
| Underestimating cost of returning `n²` APSP entries | Output itself has `n²` numbers | Budget `Ω(n²)` memory/time |
| Confusing directed with undirected | Missing or extra reverse edges | Model accurately per specification |
| Assuming graphs with negative edges are always invalid | Negative edges do not imply negative cycles | Use algorithms supporting negative edges |
| Not testing `n=0`, isolated vertices, 0-edges | Index or `INF` bugs | Verify contracts and boundary cases |

## 22. Practice Exercises

**Exercise 1 — Distinguishing two multi-source meanings:** on directed graph `0→1:4`, `0→2:1`, `2→1:2`, `1→3:1`, `2→3:7`, `3→4:3`, `2→4:20`, compute `d(0,*)` and `d(2,*)`. Then compute `nearest(*)` with `S={0,2}`. Explain why `nearest` alone cannot answer every query from source 0.

**Exercise 2 — Fixed target:** using Exercise 1's graph, construct all edges of `G^R` and run Dijkstra from 4. Verify `d_G(0,4)=7`, `d_G(1,4)=4`, `d_G(2,4)=6`.

**Exercise 3 — Caching decision:** given 20,000 queries with only 7 distinct sources and 600 distinct targets. Write the time expression for source caching; swap the assumption to 600 sources and 7 targets, and prove why reversing edges is usually better when `w≥0`.

**Exercise 4 — Floyd step by `k`:** with three vertices and edges `0→1:2`, `1→2:−3`, `0→2:9`, initialize `dist`; trace loops `k=0,1,2`; record changes to `dist[0][2]` and reconstruct path `[0,1,2]`.

**Exercise 5 — Johnson reweighting:** on a graph with negative edges and no negative cycles, compute `h` via super-source, compute each `w'`, and verify `w'≥0`. Compute `d'(s,t)` and convert back via `d=d'−h[s]+h[t]`.

**Exercise 6 — Negative cycles and `INF`:** build a graph with a negative cycle in a component disconnected from `s`. Distinguish individual `d(s,t)` queries from a finite APSP requirement for all pairs; explain the code's global rejection policy.

**Exercise 7 — Path reconstruction:** add `predecessor` during Dijkstra, build a path from `s` to `t`, verify the sum of edge weights along the path equals `dist[t]`. If multiple paths tie, define a deterministic selection rule.

**Exercise 8 — Undirected graphs:** convert Exercise 1 to undirected by adding two directed edges per physical edge. Check whether the `d(s,t)` matrix can still be asymmetric. Try introducing one negative edge and explain why it can form a negative cycle via two-way traversal.

**Exercise 9 — Benchmark:** generate sparse graphs `m≈n` and dense graphs `m≈n²` for moderate `n`. Measure Floyd, `n` Dijkstra runs, and Johnson (when acyclic of negative cycles). Do not omit graph-building time and `n²` APSP memory.

**Exercise 10 — Boundary cases:** test an edgeless graph; two parallel edges in the same direction with differing weights; a 0-weight self-loop; an empty path `s=t`; an empty source list; and an unreachable query. Each case must have its expected result determined before running code.

**Conclusion:** solving **multi-source, multi-target, and all-pairs** queries is not an unconditional loop around Dijkstra. If only the nearest source is needed, initialize multiple sources; if many sources go to one target, reverse edges; if many pairs are queried, cache by distinct sources/targets; if APSP is needed, weigh Floyd–Warshall, `n` Dijkstra runs, or Johnson by density and weights. **Nonnegativity**, **negative cycles**, **`INF`**, `n²` memory, and **path reconstruction** determine which algorithm matches the specification and behaves reliably.
