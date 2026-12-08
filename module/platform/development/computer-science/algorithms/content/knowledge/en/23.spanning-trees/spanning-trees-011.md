# Choosing an Algorithm by Graph Density and Memory

In the **Minimum Spanning Tree (MST)** problem, simply knowing how to write Kruskal or Prim is not enough: a graph might have hundreds of thousands of vertices and very few edges, or only a few thousand vertices yet nearly every vertex pair connected. In such settings, **graph density**, **input format**, **memory limits**, **sorting cost**, and **heap-management overhead** directly govern algorithm selection.

Three practical choices must be distinguished:

- **Kruskal + DSU:** processes an edge list in ascending weight order. Often ideal for **sparse graphs** or when an edge list is already given.
- **Prim + adjacency list + priority queue:** grows a tree from chosen vertices, using a heap to prioritize light outgoing edges. Fits **sparse to medium** graphs, especially when represented as adjacency lists.
- **Prim + adjacency matrix + linear scan:** selects the vertex with minimum connection cost each step by scanning unselected vertices. Takes **`O(n²)`** time and fits **dense** graphs when `n` is small enough for an `n×n` table to fit in RAM.

This lesson also clarifies **disconnected graphs**: when no single MST covers all vertices, the algorithms can return a **Minimum Spanning Forest (MSF)** consisting of an MST for each connected component.

The goal is not to crown one algorithm universally faster than the other two. The goal is to **estimate edge count, memory, data structures, and actual work** to choose the right approach for the problem's constraints.

## 1. Review of MST and MSF

Consider an **undirected** graph with `n` vertices and `m` edges. Each edge `e` joins two vertices `u,v` with weight `w(e)`, which may be negative, zero, or positive.

A **spanning tree** of a connected graph is a set of `n−1` edges that:

1. Connects **all `n` vertices**.
2. **Contains no cycles**.
3. Has total edge count `n−1`.

A **minimum spanning tree (MST)** is a spanning tree with the **smallest** total weight among all spanning trees of the graph.

If the graph is **disconnected**, no single spanning tree covers all `n` vertices. Instead, we find an **MSF**: within each connected component, choose one minimum spanning tree. The MSF total weight is the sum of the component trees' weights.

Let `c` be the number of connected components of the entire graph, including isolated vertices. An MSF has:

**`n−c` edges**.

For example, six vertices split into three components yield a spanning forest of six minus three equals **three edges**.

### Three Concepts to Distinguish

- **MST:** exists for any connected undirected graph with at least one vertex; for `n=1`, the MST is the empty edge set of weight 0.
- **MSF:** always well-defined component-by-component for finite `n`; for empty graph `n=0`, conventionally an empty forest of weight 0.
- **Shortest path tree:** optimizes distances from **one source** to all vertices; not an MST. Shortest-path trees and minimum spanning trees can differ.

An MST **does not require** paths from a fixed vertex to others to be shortest. It solely minimizes **the total weight of edges in the tree**.

## 2. Sparse vs. Dense Graphs: Counting `n`, `m`, and Density

For a **simple undirected graph with no self-loops or parallel edges**, the maximum edge count is:

**`m_max = n(n−1)/2`**.

Density can be defined as:

**`density = m / m_max = 2m / [n(n−1)]`**,

for `n≥2`. Density lies in `[0,1]`:

- **Sparse:** `m` is small compared to `n²`, e.g., `m=O(n)`, or only a few edges per vertex.
- **Dense:** `m` is on the order of `n²`, e.g., complete or nearly complete graphs.
- **Medium:** in between; consider `n`, `m`, input format, and resources together.

No fixed density threshold such as `0.3` or `0.5` guarantees the fastest algorithm across all environments.

### Graphs with Parallel Edges

If the graph is a **multigraph**, `m` can exceed `n(n−1)/2` due to multiple edges between the same two vertices. The density formula above can exceed 1 and is no longer a simple-graph ratio.

To estimate algorithm cost:

- Use **actual `m`** when estimating edges to scan or sort.
- Use **number of distinct adjacent vertex pairs** if measuring geometric graph density after collapsing parallel edges.
- For MST, among parallel edges sharing a vertex pair, **only the lightest edge** is ever needed to build an MST; heavier ones cannot improve optimal weight.

**Self-loops** connect no additional vertices and can always be ignored when finding an MST/MSF, even with very negative weights.

### Two Contrasting Scenarios

**Sparse scenario:** `n=100,000, m=200,000`. An adjacency list or edge list has size on the order of `n+m`. An `n×n` matrix requires **10 billion entries**, impractical under typical RAM limits.

**Dense scenario:** `n=2,000`, nearly complete graph. Edge count may approach **2 million**. An `n×n` matrix has 4 million entries, feasible if RAM permits. Matrix Prim performs roughly `O(n²)` scanning steps without sorting millions of weighted edges.

That is why you must check **`n`, `m`, and memory limits** before picking an implementation.

## 3. Data Representation Governs Baseline Memory

Three common representations:

| Representation | Main memory | Suits |
| --- | --- | --- |
| Edge list: `(u,v,w)` | `O(m)` | Kruskal and `m`-edge inputs |
| Adjacency list | `O(n+m)` | Heap Prim and most sparse graphs |
| Adjacency matrix | `O(n²)` | Matrix Prim and moderate-`n` dense graphs |

### Edge List

Each edge needs only one record with two endpoints and weight. In Kruskal, we sort those records and scan ascending.

If parallel edges exist, each record remains a separate edge. If the graph is directed, **never** run undirected MST as if nothing differed; directed spanning trees are a different problem.

### Adjacency List

Each vertex stores its incident edges. For a non-loop undirected edge, typically two adjacency entries are stored: `u→v` and `v→u`, with weight and edge ID. Total entries are `O(m)`.

Heap Prim easily expands from a newly chosen vertex by scanning its adjacency list.

### Adjacency Matrix

Maintain a table `weight[u][v]` for the cost between `u` and `v`. When no edge exists, you must distinguish **no edge** from **a valid weight**.

In code, use:

- **`boolean[][] hasEdge`**: whether the vertex pair has an edge.
- **`long[][] minWeight`**: smallest weight between the two vertices, if an edge exists.

This avoids confusing an edge of weight `Long.MAX_VALUE` with a "no edge" sentinel. For MST, parallel edges collapse to the minimum weight per pair.

**Matrix memory is always `O(n²)`** even with only `m=5` edges. That is its main drawback on sparse graphs.

## 4. Kruskal: Sort Edges and Connect with DSU

**Kruskal** starts with `n` disjoint components and an empty result edge set.

1. Sort all `m` edges in **ascending** weight order.
2. Scan each edge `e=(u,v,w)` in that order.
3. If `u` and `v` currently lie in **two different components** of the forest, pick `e` and merge both components.
4. If `u,v` already share a component, skip `e` because adding it forms a cycle.
5. Finish after scanning all edges, or after picking `n−1` edges if the graph is known connected.

**DSU / Union-Find** supports finding set representatives and merging sets in nearly constant amortized time: `O(α(n))` per operation with path compression and union by size/rank.

Pseudocode:

~~~text
sort edges by weight increasing
make n singleton DSU sets
total = 0
chosen = 0

for (u,v,w) in sorted edges:
    if find(u) != find(v):
        union(u,v)
        total += w
        chosen++

return total, chosen, numberOfComponents
~~~

### Kruskal Complexity

- Sorting: **`O(m log m)`** for `m≥2`; commonly written `O(m log m)`.
- DSU: **`O(m α(n)+n)`**.
- Total: **`O(m log m + m α(n)+n)`**.
- Working memory: **`O(n+m)`** counting the `m` edges; DSU alone needs `O(n)`. Sorting in-place on an existing edge array can reduce extra overhead beyond `O(m)`, though actual data layout still matters.

For simple graphs with `m≤n(n−1)/2`, `log m=O(log n)`, so it is often stated concisely as **`O(m log n)`** when `m` is sufficiently large.

### Why Does It Fit Sparse Graphs?

When `m=O(n)`, sorting `m` edges takes roughly `O(n log n)` and storage is `O(n)`. No `n×n` matrix is needed.

Kruskal is particularly attractive when input is already an **edge list** and only MST weight, edge list, or chosen edges are needed.

### Drawbacks

On dense graphs with `m≈n²`, Kruskal typically must **sort `O(n²)` edges**: `O(n² log n)` time plus memory pressure from many edge objects and sorting arrays.

Kruskal is not always slow on dense graphs; pre-sorted inputs or special graph structures can change actual runtime. Still, on general dense graphs, matrix Prim often holds an asymptotic advantage.

## 5. Prim with Heap and Adjacency List

**Prim** maintains a set of vertices **already in the tree**. At each step, pick a **lightest** edge connecting a vertex in the tree to one not yet in the tree.

For disconnected graphs, Prim can restart from each unvisited vertex to build an **MSF**.

A simple implementation uses a **priority queue of candidate edges**:

~~~text
adj = adjacency lists
visited[*] = false
total = 0
components = 0

for root = 1..n:
    if visited[root]:
        continue
    components++
    visited[root] = true
    push all edges (root -> notVisited) into heap

    while heap not empty:
        e = pop minimum-weight edge
        if visited[e.to]:
            continue

        visited[e.to] = true
        total += e.weight
        push all edges (e.to -> notVisited) into heap
~~~

**Edges in the heap can become stale**: since being pushed, the target endpoint may have been reached via another edge. When popping an already-visited target, skip that candidate.

### Complexity of Lazy Edge-Heap Prim

In an undirected graph with `m` edges, each real edge enters the heap at most once when one endpoint is first picked and the other is unvisited (self-loops skipped). There are `O(m)` offers/polls.

- Build adjacency lists: `O(n+m)`.
- Up to `O(m)` heap operations, each `O(log(m+1))`.
- Total **`O(n+m log(m+1))`**.
- Space **`O(n+m)`**, covering adjacency lists, `visited`, and a heap holding up to `O(m)` candidates.

In simple graphs, `m≤O(n²)`, so `log(m+1)=O(log(n+1))`. Hence heap Prim is commonly described as **`O((n+m) log n)`** on simple graphs with an appropriate variant.

Another variant tracks `best[v]` and stores vertex keys in the heap, reducing heap items at some moments yet still needing stale-entry filtering with Java's `PriorityQueue`, which lacks direct decrease-key.

### Why Does It Fit Sparse or Medium Graphs?

When `m` is near `n`, both adjacency data and heap hold `O(n)` items. Prim avoids allocating an `n×n` matrix.

Moreover, it shines if the graph is already stored as an adjacency list. Avoid converting to a matrix just to run Prim when `n` is huge and `m` is small.

## 6. Matrix Prim: `O(n²)` Without a Heap

**Dense Prim** uses no priority queue. It maintains:

- **`used[v]`**: whether vertex `v` is already in the tree.
- **`best[v]`**: lightest known edge weight connecting `v` to a selected vertex in the current component.
- **`parent[v]`**: vertex connecting `v` to the tree, if edge recovery is needed.
- **`hasEdge[u][v]`** and **`minWeight[u][v]`**: matrix data.

Each vertex-selection iteration:

1. Scan all `n` vertices to pick unselected `v` with smallest `best`.
2. Add `v` to the tree; add `best[v]` unless `v` is a component root.
3. Scan all `n` vertices to relax neighbors' `best`.
4. Repeat until no unselected vertex in the component has a finite `best`.
5. Pick another root if unvisited vertices remain, producing an MSF.

Pseudocode:

~~~text
for each unvisited root:
    components++
    best[root] = 0
    known[root] = true
    parent[root] = none

    loop:
        u = unvisited vertex with known best smallest
        if no such u:
            break

        visited[u] = true
        if parent[u] exists:
            total += best[u]

        for v = 1..n:
            if not visited[v] and edge(u,v) exists:
                if best[v] unknown or w(u,v) < best[v]:
                    best[v] = w(u,v)
                    known[v] = true
                    parent[v] = u
~~~

### Complexity

- If input is an edge list, building the matrix takes `O(n²+m)` time to allocate/initialize and fill.
- Each vertex is picked at most once; each pick scans `n` entries and relaxes `n` entries.
- Total MST/MSF search: **`O(n²)`**.
- Matrix memory: **`O(n²)`**; auxiliary arrays `O(n)`.

**If an `Edge[]` of length `m` also remains in RAM alongside the matrix**, peak memory of the demo is **`O(n²+m)`**. When input arrives directly as a matrix or streams directly into the matrix, holding both simultaneously can be avoided.

### When Is It Worth Using?

If `m≈n²` and `n` is small enough for the matrix to fit in RAM, matrix Prim runs in **`O(n²)`** instead of sorting `m` edges in Kruskal or handling `m` heap candidates.

Yet if `n` is too large for memory, **`O(n²)` is a fatal flaw**, regardless of how fast it looks asymptotically on very dense graphs.

### Never Use a Collidable Sentinel

A matrix using `Long.MAX_VALUE` to mean "no edge" fails if the input allows a valid edge weighing `Long.MAX_VALUE`. The Java code uses a separate **`boolean hasEdge[][]`**, cleanly distinguishing both cases.

## 7. Complete Comparison of All Three Approaches

| Criterion | Kruskal + DSU | Heap Prim + Adjacency | Matrix Prim |
| --- | --- | --- | --- |
| Natural input | Edge list | Adjacency list | Matrix |
| Main operation | Sort edges then union | Heap of lightest crossing edge | Scan `best` and matrix row |
| Typical time | `O(m log m + mα(n)+n)` | `O(n+m log(m+1))` with lazy edge heap | `O(n²+m)` if built from edge list |
| Graph + main structure memory | `O(n+m)` | `O(n+m)` | `O(n²)`, plus `Edge[]` if retained |
| Very sparse graph | Great fit | Great fit | Usually poor fit |
| Very dense graph, moderate `n` | Sorting can be costly | Heavy heap activity | Often worth considering |
| Disconnected graph | Returns MSF naturally | Restarts from roots | Restarts from roots |
| Negative edges | Supported | Supported | Supported |
| Self-loops | DSU skips | Skipped as already visited | Skipped when building matrix |
| Parallel edges | Inspects each edge | Inspects each edge | Keeps min weight per pair |
| Primary memory risk | `m` edge objects / sort | Adjacency + `O(m)` heap | `n×n` tables |
| Recovering edge list | Easy to save successful unions | Easy to save accepted candidates | Use `parent[v]` |

This table is a design guide, **not an absolute ranking**. Specific implementations and data distributions can make an algorithm slower on a seemingly favorable graph.

## 8. Choose Based on `n` and `m`, Not Just Density

A practical decision flow:

1. Read **`n`**, **`m`**, graph type, weight range, and RAM limit.
2. Verify the graph is **undirected**; for directed MST/arborescence, none of these three applies unmodified.
3. Check whether **`n²` entries** can be safely allocated.
4. If a matrix is infeasible, consider only **Kruskal** or **heap/adjacency Prim**.
5. If the graph is very dense and a matrix fits, try **`O(n²)` matrix Prim**.
6. If sparse, pick Kruskal when an edge list is given and sorting is cheap; pick heap Prim when adjacency lists exist or growing from a root is preferred.
7. If disconnected, check whether the problem demands **NO MST** or allows **MSF**.
8. With multiple test cases, account for **allocation and re-initialization overhead**.

### Illustrating Matrix Memory

In Java, a `long[n][n]` table holds `n²` 8-byte values; `boolean[n][n]` holds roughly `n²` booleans. Ignoring object headers and alignment, raw array data totals roughly **`9n²` bytes**.

| `n` | `n²` entries | Approximate raw `long` + `boolean` |
| ---: | ---: | ---: |
| 1,000 | 1,000,000 | ~9 MB |
| 5,000 | 25,000,000 | ~225 MB |
| 10,000 | 100,000,000 | ~900 MB |
| 100,000 | 10,000,000,000 | ~90 GB |

**These are lower-bound estimates for raw array payloads**, excluding row-array headers, Java objects, input edge lists, DSU, heaps, JVM, and OS overhead. So at `n=10,000`, a dual `long+boolean` matrix can already exceed common contest RAM limits.

Never claim `n≤5,000` is always safe: under a 128 MB memory limit, ~225 MB of raw data already overflows.

### Problems Given as Matrix Input

If `n=1,500` and the problem gives an `n×n` weight matrix, matrix Prim processes it directly without creating `m≈n²/2` `Edge` objects just to sort them. When input starts as a matrix, this saves both conversion time and peak memory.

## 9. Density Is Not the Only Factor

Also weigh:

- **RAM limits:** matrices are viable only when `n²` entries fit in memory.
- **Input format:** edge list, adjacency list, or matrix.
- **Parallel edges / loops:** `m` can be huge even when distinct vertex pairs are few.
- **Weight magnitudes:** MST total can exceed `int` or `long`; verify numeric bounds.
- **Required output:** total weight only, edge list, component count, or existence check.
- **Connectivity status:** sparse graphs with `m<n−1` certainly lack a graph-wide MST, yet still have an MSF.
- **Multiple test cases:** allocating matrices repeatedly adds time and GC pressure.
- **Implementation constants:** object-heavy heaps, boxing, primitive arrays, sorting speed, cache locality.
- **Streaming constraints:** if reading edges once, Kruskal needs storage/sorting or a streaming variant; matrix Prim can fold edges directly into the table when `n` is small.
- **Equal weights:** multiple MSTs are valid; never treat differing edge lists as errors when totals match and structure is valid.

### When Else Is Borůvka Chosen?

**Borůvka** proceeds in phases: each current component picks a cheapest outgoing edge, components merge, and the loop repeats until no cross-component edges remain. Component counts drop rapidly per phase; with DSU and edge scans, standard time is **`O(m log n)`**.

Borůvka shines in parallel/distributed settings and hybrid designs, though it is rarely the simplest single-machine choice for standard inputs. Do not force Borůvka merely because a graph is dense; base the decision on implementation and resources.

## 10. MST/MSF Calculation Examples

### Example A: Sparse Connected Graph

~~~text
n=5
(1,2,4) (1,3,2) (2,3,1)
(2,4,5) (3,4,8) (3,5,10) (4,5,2)
~~~

Kruskal in ascending weight order picks:

1. `(2,3,1)`.
2. `(1,3,2)`.
3. `(4,5,2)`.
4. `(2,4,5)` to join the two components.

Total: **1+2+2+5=10**. **4 edges**, **1 component**, so a graph-wide MST exists.

Heap Prim and matrix Prim may pick edges in different orders yet achieve the same total 10.

### Example B: Dense 4-Vertex Graph

~~~text
(1,2,3) (1,3,1) (1,4,4)
(2,3,2) (2,4,7) (3,4,5)
~~~

Optimal tree picks edges weighing **1,2,4**, total **7**, with 3 edges and 1 component.

When `n` is a few thousand and the graph is nearly complete, matrix Prim is well worth considering to avoid sorting all edges.

### Example C: Disconnected, Negative Weights, Parallel Edges, and Loop

~~~text
n=6
(1,2,-4) (2,3,2) (1,3,3)
(4,5,5) (4,5,1)
(6,6,-9)
~~~

Connected components:

- `{1,2,3}`: picks `−4` and `2`, total `−2`.
- `{4,5}`: picks the lighter parallel edge, weight `1`.
- `{6}`: isolated from other vertices; self-loop `(6,6,−9)` is not chosen.

The MSF has **3 edges**, total **`−1`**, and **3 components**. The graph has **no MST spanning all 6 vertices**, though it has a valid MSF.

Note: a weight-`−9` self-loop is still skipped because choosing it connects no new vertices and immediately forms a cycle.

### Example D: Boundary Cases

- `n=0, m=0`: by convention an empty forest with total 0, 0 edges, 0 components.
- `n=1`, one negative loop: single-vertex MST/MSF has 0 edges, total 0, 1 component.
- `n=4`, no edges: 4 isolated components, MSF has 0 edges, total 0.
- `n=2`, parallel edges `8` and `−2`, plus loop `−100`: MST picks `−2`, total `−2`.

## 11. Brief Proof via the Cut Property

The **cut property** guarantees both Kruskal and Prim are safe.

Consider a **cut** partitioning vertices into `S` and `V\S`. A crossing edge has one endpoint in `S` and the other in `V\S`.

A minimum-weight edge crossing the cut is a **safe edge**: there exists an MST containing it (in the context of a compatible already-selected forest). When multiple edges tie for lowest weight, any one of them can be picked.

### Why Is Kruskal Safe?

When picking `e=(u,v)`, `u` and `v` lie in two distinct DSU components. Consider the cut separating `u`'s component in the current forest from the rest. Because edges are scanned ascending by weight, `e` is a lightest valid edge crossing that cut. Selecting `e` creates no cycle and fits into an MST.

If `u,v` already share a component, `e` would form a cycle and is rightly skipped.

### Why Is Prim Safe?

At each step, `S` holds the vertices in the growing tree. Prim picks a lightest edge from `S` to `V\S`. By the cut property, adding that edge is safe. Repeat until the component is fully connected.

If the graph is disconnected, once no edges leave `S`, the current component is done; starting a new root builds the next component's tree.

**Negative weights do not break the cut property.** The proof compares edge weights without requiring non-negativity. Hence both Kruskal and Prim support negative edges.

## 12. Java 17+: Same Input, Running Three Algorithms

The program below implements:

1. **Kruskal** with DSU (path compression and union by size).
2. **PrimHeap** with adjacency lists and a `PriorityQueue` of candidate edges.
3. **PrimDense** with `long[][]` + `boolean[][]` matrices and linear scanning for `best`.

The input is an undirected graph with vertices numbered **`1..n`**. Each edge is created via **`new Edge(u,v,weight)`**. Parallel edges are valid, and self-loops are accepted in input yet excluded from the spanning forest. Disconnected graphs return an **MSF** and component count.

To prevent total weight overflow, sums use **`BigInteger`**, even though individual edges have `long` weights. If a problem proves sums stay within `long`, `long` can be used for speed.

~~~java
import java.math.BigInteger;
import java.util.ArrayList;
import java.util.Arrays;
import java.util.Comparator;
import java.util.List;
import java.util.Objects;
import java.util.PriorityQueue;

public class MstDensityMemoryDemo {

    record Edge(int u, int v, long weight) {}
    record Arc(int to, long weight, int id) {}
    record Candidate(int to, long weight, int id) {}

    record Result(BigInteger totalWeight,
                  int edgesUsed, int components) {}

    static void validate(int n, Edge[] edges) {
        if (n < 0) {
            throw new IllegalArgumentException("n must be >= 0");
        }
        Objects.requireNonNull(edges, "edges");
        for (Edge e : edges) {
            Objects.requireNonNull(e, "edge");
            if (e.u() < 1 || e.u() > n
                    || e.v() < 1 || e.v() > n) {
                throw new IllegalArgumentException(
                        "Endpoint must lie in 1..n");
            }
        }
    }

    static final class DSU {
        final int[] parent;
        final int[] size;
        int components;

        DSU(int n) {
            parent = new int[n];
            size = new int[n];
            components = n;
            for (int i = 0; i < n; i++) {
                parent[i] = i;
                size[i] = 1;
            }
        }

        int find(int x) {
            while (parent[x] != x) {
                parent[x] = parent[parent[x]];
                x = parent[x];
            }
            return x;
        }

        boolean union(int a, int b) {
            a = find(a);
            b = find(b);
            if (a == b) {
                return false;
            }
            if (size[a] < size[b]) {
                int temp = a;
                a = b;
                b = temp;
            }
            parent[b] = a;
            size[a] += size[b];
            components--;
            return true;
        }
    }

    static Result kruskal(int n, Edge[] edges) {
        validate(n, edges);

        Edge[] sorted = edges.clone();
        Arrays.sort(sorted,
                Comparator.comparingLong(Edge::weight)
                        .thenComparingInt(Edge::u)
                        .thenComparingInt(Edge::v));

        DSU dsu = new DSU(n);
        BigInteger total = BigInteger.ZERO;
        int chosen = 0;

        for (Edge e : sorted) {
            if (dsu.union(e.u() - 1, e.v() - 1)) {
                total = total.add(
                        BigInteger.valueOf(e.weight()));
                chosen++;
            }
        }

        return new Result(total, chosen, dsu.components);
    }

    static List<List<Arc>> adjacency(int n, Edge[] edges) {
        List<List<Arc>> adj = new ArrayList<>(n);
        for (int v = 0; v < n; v++) {
            adj.add(new ArrayList<>());
        }

        for (int id = 0; id < edges.length; id++) {
            Edge e = edges[id];
            int u = e.u() - 1;
            int v = e.v() - 1;

            if (u == v) {
                continue; // self-loop cannot enter an MST
            }
            adj.get(u).add(new Arc(v, e.weight(), id));
            adj.get(v).add(new Arc(u, e.weight(), id));
        }
        return adj;
    }

    static void pushFrontier(
            int u, List<List<Arc>> adj, boolean[] visited,
            PriorityQueue<Candidate> pq) {
        for (Arc arc : adj.get(u)) {
            if (!visited[arc.to()]) {
                pq.add(new Candidate(
                        arc.to(), arc.weight(), arc.id()));
            }
        }
    }

    static Result primHeap(int n, Edge[] edges) {
        validate(n, edges);
        List<List<Arc>> adj = adjacency(n, edges);
        boolean[] visited = new boolean[n];

        PriorityQueue<Candidate> pq =
                new PriorityQueue<>(
                    Comparator.comparingLong(Candidate::weight)
                            .thenComparingInt(Candidate::id));

        BigInteger total = BigInteger.ZERO;
        int chosen = 0;
        int components = 0;

        for (int root = 0; root < n; root++) {
            if (visited[root]) {
                continue;
            }

            components++;
            visited[root] = true;
            pushFrontier(root, adj, visited, pq);

            while (!pq.isEmpty()) {
                Candidate c = pq.poll();
                if (visited[c.to()]) {
                    continue; // stale frontier edge
                }

                visited[c.to()] = true;
                chosen++;
                total = total.add(
                        BigInteger.valueOf(c.weight()));
                pushFrontier(c.to(), adj, visited, pq);
            }
        }

        return new Result(total, chosen, components);
    }

    static Result primDense(int n, Edge[] edges) {
        validate(n, edges);

        long[][] minWeight = new long[n][n];
        boolean[][] hasEdge = new boolean[n][n];

        for (Edge e : edges) {
            int u = e.u() - 1;
            int v = e.v() - 1;

            if (u == v) {
                continue;
            }

            if (!hasEdge[u][v]
                    || e.weight() < minWeight[u][v]) {
                hasEdge[u][v] = true;
                hasEdge[v][u] = true;
                minWeight[u][v] = e.weight();
                minWeight[v][u] = e.weight();
            }
        }

        boolean[] visited = new boolean[n];
        boolean[] known = new boolean[n];
        long[] best = new long[n];
        int[] parent = new int[n];
        Arrays.fill(parent, -1);

        BigInteger total = BigInteger.ZERO;
        int chosen = 0;
        int components = 0;

        for (int root = 0; root < n; root++) {
            if (visited[root]) {
                continue;
            }

            components++;
            known[root] = true;
            best[root] = 0;
            parent[root] = -1;

            while (true) {
                int u = -1;
                for (int v = 0; v < n; v++) {
                    if (visited[v] || !known[v]) {
                        continue;
                    }
                    if (u == -1 || best[v] < best[u]
                            || (best[v] == best[u] && v < u)) {
                        u = v;
                    }
                }

                if (u == -1) {
                    break;
                }

                visited[u] = true;
                if (parent[u] != -1) {
                    chosen++;
                    total = total.add(
                            BigInteger.valueOf(best[u]));
                }

                for (int v = 0; v < n; v++) {
                    if (!visited[v] && hasEdge[u][v]
                            && (!known[v]
                            || minWeight[u][v] < best[v])) {
                        known[v] = true;
                        best[v] = minWeight[u][v];
                        parent[v] = u;
                    }
                }
            }
        }

        return new Result(total, chosen, components);
    }

    static void compare(String name, int n, Edge... edges) {
        Result k = kruskal(n, edges);
        Result h = primHeap(n, edges);
        Result d = primDense(n, edges);

        if (!k.equals(h) || !k.equals(d)) {
            throw new AssertionError("MST algorithms disagree");
        }

        System.out.println(name + ": K=" + k
                + "; PH=" + h + "; PM=" + d);
    }

    public static void main(String[] args) {
        compare("Sparse connected", 5,
                new Edge(1, 2, 4),
                new Edge(1, 3, 2),
                new Edge(2, 3, 1),
                new Edge(2, 4, 5),
                new Edge(3, 4, 8),
                new Edge(3, 5, 10),
                new Edge(4, 5, 2));

        compare("Dense connected", 4,
                new Edge(1, 2, 3),
                new Edge(1, 3, 1),
                new Edge(1, 4, 4),
                new Edge(2, 3, 2),
                new Edge(2, 4, 7),
                new Edge(3, 4, 5));

        compare("Disconnected", 6,
                new Edge(1, 2, -4),
                new Edge(2, 3, 2),
                new Edge(1, 3, 3),
                new Edge(4, 5, 5),
                new Edge(4, 5, 1),
                new Edge(6, 6, -9));

        compare("Parallel and loop", 2,
                new Edge(1, 2, 8),
                new Edge(1, 2, -2),
                new Edge(1, 1, -100));

        compare("Isolated", 4);

        compare("Single vertex", 1,
                new Edge(1, 1, -7));

        compare("Empty", 0);
    }
}
~~~

Save as **`MstDensityMemoryDemo.java`**, compile and run with JDK 17 or newer:

~~~bash
javac -encoding UTF-8 MstDensityMemoryDemo.java
java MstDensityMemoryDemo
~~~

**Exact output:**

~~~text
Sparse connected: K=Result[totalWeight=10, edgesUsed=4, components=1]; PH=Result[totalWeight=10, edgesUsed=4, components=1]; PM=Result[totalWeight=10, edgesUsed=4, components=1]
Dense connected: K=Result[totalWeight=7, edgesUsed=3, components=1]; PH=Result[totalWeight=7, edgesUsed=3, components=1]; PM=Result[totalWeight=7, edgesUsed=3, components=1]
Disconnected: K=Result[totalWeight=-1, edgesUsed=3, components=3]; PH=Result[totalWeight=-1, edgesUsed=3, components=3]; PM=Result[totalWeight=-1, edgesUsed=3, components=3]
Parallel and loop: K=Result[totalWeight=-2, edgesUsed=1, components=1]; PH=Result[totalWeight=-2, edgesUsed=1, components=1]; PM=Result[totalWeight=-2, edgesUsed=1, components=1]
Isolated: K=Result[totalWeight=0, edgesUsed=0, components=4]; PH=Result[totalWeight=0, edgesUsed=0, components=4]; PM=Result[totalWeight=0, edgesUsed=0, components=4]
Single vertex: K=Result[totalWeight=0, edgesUsed=0, components=1]; PH=Result[totalWeight=0, edgesUsed=0, components=1]; PM=Result[totalWeight=0, edgesUsed=0, components=1]
Empty: K=Result[totalWeight=0, edgesUsed=0, components=0]; PH=Result[totalWeight=0, edgesUsed=0, components=0]; PM=Result[totalWeight=0, edgesUsed=0, components=0]
~~~

### Why Do All Variants Always Match in Total?

Kruskal selects safe edges across cuts and excludes cycles via DSU. Prim selects lightest edges crossing the current tree's cut. Both optimize each connected component and therefore produce **the exact same MSF total** and **the exact same edge count `n−c`**, even though they may select **different specific edges** under ties.

### Why Not Run `PrimDense` for Huge `n`?

The program invokes all three algorithms for **comparison on small examples**. In real problems, invoke only your chosen algorithm, avoiding allocating an `n×n` matrix when `n` exceeds the RAM budget.

If benchmarking all three in one process, account for the **whole program's** peak memory, not just one algorithm's formula in isolation.

### Recovering the MST Edge List

- **Kruskal:** save each inspected edge whenever `DSU.union` succeeds.
- **PrimHeap:** each accepted `Candidate` connects a new vertex into the forest; save its source endpoint or edge ID as well.
- **PrimDense:** when picking `u` with `parent[u]` not `-1`, save edge `parent[u]→u` of weight `best[u]`.

The demo prints only total, edge count, and component count; that suffices to illustrate choosing an algorithm by density and memory.

## 13. Self-Testing Algorithm Selection at Different Scales

### Case 1: `n=100,000, m=150,000`

Very sparse graph, typically provided as an edge list. A `100,000×100,000` matrix cannot fit in ordinary RAM. Both Kruskal + DSU and heap Prim + adjacency list fit the resource order.

If only MST total is needed and input is already an edge list, **Kruskal** is usually the simplest starting point. If adjacency lists already exist and growing per component from roots is preferred, **heap Prim** is well worth considering.

### Case 2: `n=2,000`, `m` near `2,000,000`

Nearly complete graph. A `2,000×2,000` matrix has 4 million entries; with sufficient RAM, **`O(n²)` matrix Prim** competes very well against sorting nearly 2 million edges.

Yet with only 64 MB RAM while still retaining input `Edge` objects and two matrices, calculate carefully. A matrix is not automatically cheaper than every alternative.

### Case 3: `n=100,000, m=0`

The graph has 100,000 isolated components; MSF has 0 edges and total weight 0. No MST covers all vertices.

Kruskal merely initializes `O(n)` DSU, and heap Prim simply loops over `O(n)` roots. Matrix Prim would wastefully allocate `O(n²)` cells.

### Case 4: `n=5,000, m=5,000,000` with Many Parallel Edges

A large `m` does not necessarily mean a dense graph by **distinct vertex pairs**. If edges cluster heavily on a few pairs:

- You can **collapse each pair** to its lightest edge before running MST.
- Effective edge count drops sharply, lightening both Kruskal and heap Prim.
- When `n` is still large, an `n²` matrix may still be heavier than keeping the deduplicated edge set.

Account for map/sort time and memory when collapsing; never apply this if a problem requires distinguishing edge IDs for another task.

## 14. Proper Verification: MSF and Disconnected Graphs

Never compare just totals between two methods while forgetting the **spanning** requirement.

With `n` vertices and `c` connected components:

- A spanning forest must be **acyclic**.
- It must have **`n−c` edges**.
- Within each original component, vertices must be connected by the corresponding tree.
- Total weight must be minimum among all spanning forests meeting these conditions.

In code, `Result` returns **`components`**:

- If `n≥1` and `components=1`: the MSF is also an MST of the whole graph.
- If `components>1`: an MSF exists, yet **no single MST spans all vertices**.
- If `n=0`: no vertices, empty-forest convention; never call it an `(n−1)`-edge spanning tree.

A common bug is **selecting `n−1` edges in Kruskal and assuming connectivity**. When disconnected, the algorithm can pick only `n−c` edges, fewer than `n−1` whenever `c>1`.

### Negative Weights and Negative Self-Loops

A self-loop weighing `−100` cannot enter an MST: it connects no two components and forms a cycle by itself. Spanning trees are **acyclic** by definition, so "pick every negative edge" is wrong.

Conversely, a negative edge joining two distinct components can be selected completely legally. Kruskal and Prim never assume non-negative weights.

## 15. Java Memory: Big-O vs. Actual Footprint

Big-O reads `O(n+m)` or `O(n²)`, yet in Java several factors add up:

- **`Edge` records** are objects with headers, array references, and alignment.
- **`ArrayList`** holds a backing reference array, typically with spare capacity.
- **`PriorityQueue`** holds references to `Candidate` objects; dense graphs can allocate many `Candidate` instances.
- **`long[][]`** and **`boolean[][]`** are arrays of arrays, incurring per-row array overhead.
- **`DSU`** holds `int[n]` `parent` and `size` arrays.
- **`BigInteger`** allocates objects and digit arrays when sums grow large.

Hence the ~`9n²` bytes estimate for dual matrices is **a lower bound on raw payload data**, not total process memory or a guarantee of fitting within a given RAM limit.

### Reducing Memory When Necessary

- If Kruskal already has an `Edge[]` and preserving input order is unnecessary, **sort it in-place** to avoid cloning.
- When `n` and `m` are huge, use **parallel primitive arrays** `u[], v[], w[]` or compact structs to avoid one heap object per edge.
- In heap Prim, store only essential fields in `Candidate`; avoid storing full paths or parent chains unnecessarily.
- On dense graphs with matrix input, run Prim directly on the matrix instead of allocating an `Edge` object per pair simultaneously.
- For simple graphs of relatively low density, adjacency lists save huge memory over matrices.
- If only checking whether an MST exists (just **connectivity**), BFS/DFS/DSU runs in `O(n+m)` without needing to optimize weights.

Note that manual primitive-array packing hurts readability; prioritize it only when data limits and RAM genuinely demand it.

## 16. Complexity Varies Across Prim Implementations

Saying "Prim" alone does not fix Big-O. Ask **Prim with which data structure**:

- **Prim + matrix + linear scan:** `O(n²)` time, `O(n²)` matrix space.
- **Prim + adjacency list + binary heap** (lazy edge): `O(n+m log(m+1))` time, `O(n+m)` space.
- **Prim + Fibonacci heap / decrease-key** in the appropriate theoretical model: `O(m+n log n)` amortized time, at far higher implementation complexity.

Standard Java `PriorityQueue` provides no in-place **decrease-key** that mutates a heap element's key and re-heapifies. To track best keys per vertex, the common idiom pushes a **new entry** and skips stale entries on pop; entry count and memory must be analyzed accordingly.

Never state "Prim is always `O(n²)`" or "Prim is always `O(m log n)`" without naming the data structure.

### Calculating the Crossover

When `m` is near `n`, Kruskal / heap Prim perform roughly `n log n` operations, whereas matrix Prim scans `n²` entries.

When `m` approaches `n²`, Kruskal or heaps may perform `n² log n` operations over edges, whereas matrix Prim scans `n²` entries.

Still, actual runtime depends on **cache locality, object allocation, comparator cost, GC, and input overhead**, so the crossover point must be measured on the target machine and workload. No universal density formula settles every case.

## 17. Independent Testing: Brute-Forcing Spanning Forests on Small Graphs

To QA all three algorithms, use an oracle **independent of Kruskal and Prim** for small `n` and `m`.

1. Use original graph connectivity to compute component count `c`.
2. Iterate all edge subsets via bitmask from `0` to `2^m−1`.
3. For each subset, verify **acyclicity**. If a cycle appears, reject the subset.
4. Check the subset has exactly **`n−c` edges**. An acyclic forest with `n−c` edges spans every original component.
5. Sum edge weights and take the minimum.

With `m≤11`, at most 2,048 subsets exist, letting you test hundreds of small graphs with parallel edges, self-loops, and negative weights.

Verify all three match:

- **`totalWeight`** equals the oracle.
- **`edgesUsed`** equals `n−c`.
- **`components`** equals `c`.
- If an edge list is returned, verify every edge is in the input, no duplicate IDs, acyclic, and spans components properly.

### Why Not Only Compare Kruskal Against Prim?

If both share a bug in handling self-loops (e.g., adding a negative loop's weight without selecting it), they could fail identically. An independent oracle checks **the optimality of an actual edge subset** and acyclicity, catching mistakes that comparing two heuristics might miss.

### Important QA Cases

| Case | Expected result |
| --- | --- |
| `n=0, m=0` | Empty MSF, sum 0, `c=0` |
| `n=1`, negative self-loop | Sum 0, `c=1` |
| `n=4`, no edges | Sum 0, `c=4` |
| `n=2`, parallel edges `8` and `−2` | Selects `−2` edge |
| Two disjoint triangles | MSF exists, no shared MST |
| Sparse graph forming a path | All path edges must be selected |
| Complete graph with many equal weights | Multiple MSTs possible, totals must match |
| Graph with negative and zero weights | Never reject edges merely for being negative |
| Input edge weighing `Long.MAX_VALUE` | Never confuse with missing edge |
| MST sum exceeding `long` | `BigInteger` preserves exact sum |
| One component isolated from others | MSF still includes each component's tree |

**Testing does not replace the cut-property proof.** Combining small-graph testing with cut-property proofs gives high confidence.

## 18. Common Mistakes to Avoid

1. **Choosing an algorithm by `m` while ignoring `n`**, failing to check whether `n²` fits in RAM.
2. **Allocating an `n×n` matrix for huge sparse `n`**, causing out-of-memory crashes.
3. **Claiming Prim is always `O(n²)`** or always `O(m log n)` without specifying implementation.
4. **Computing `density=2m/[n(n−1)]` on a multigraph and assuming it stays in `[0,1]`**.
5. **Using an adjacency matrix while needlessly keeping all `Edge` objects in RAM**.
6. **Writing a comparator by subtracting `long` weights cast to `int`**, risking overflow and broken sorting.
7. **Using a `Long.MAX_VALUE` sentinel in the matrix**, confusing a valid edge of that weight with no edge.
8. **Failing to skip self-loops**, even though they connect no new vertices.
9. **Collapsing parallel edges by average weight or last edge**, instead of minimum weight for optimization.
10. **Using `visited[vertex]` to filter edges in Kruskal**, instead of DSU to detect cycles.
11. **Adding an edge in Prim when both endpoints are already visited**, forming cycles.
12. **Failing to skip stale heap entries**, processing a vertex multiple times.
13. **Not restarting Prim for new components**, returning an incomplete forest.
14. **Treating an MSF of a disconnected graph as a graph-wide MST**, violating connected spanning.
15. **Confusing MST with shortest-path tree**, optimizing the wrong objective.
16. **Believing negative edges are disallowed in MST**, despite the cut property holding.
17. **Selecting every negative edge**, including self-loops or cycle-forming edges.
18. **Using `int` or unchecked `long` sums**, risking overflow with many large edges.
19. **Checking only total weight in QA**, ignoring edge count `n−c` and connectivity/acyclicity checks.
20. **Ignoring input and auxiliary structures when estimating RAM**, misjudging safety limits.
21. **Putting a directed graph into a matrix and treating it as undirected MST**, when directed arborescence is a separate problem.
22. **Stopping Kruskal after `n−1` edges** on disconnected graphs without knowing true `c`.
23. **Mutating keys of objects already inside a `PriorityQueue`**, corrupting heap order.
24. **Claiming dense graphs always mean matrix Prim**, even when `n²` cannot be allocated.
25. **Not distinguishing simple graphs from multigraphs when bounding max edges**.
26. **Not reading the problem's exact MST/MSF output format**, causing WA despite the right weight.

## 19. Self-Check Questions

**Question 1.** `n=100,000, m=200,000`, RAM limit 256 MB. Should you build an `n×n` matrix?  
**Answer:** No. The matrix has 10 billion entries, far exceeding RAM. Prefer Kruskal or heap Prim on sparse structures.

**Question 2.** At most how many edges can a simple undirected graph on `n` vertices have?  
**Answer:** `n(n−1)/2`, with no self-loops and no parallel edges.

**Question 3.** Does a disconnected graph have an MST spanning all vertices?  
**Answer:** No. You can find an MSF across each component instead.

**Question 4.** How many edges does an MSF of an `n`-vertex graph with `c` components have?  
**Answer:** `n−c` edges.

**Question 5.** What check does Kruskal rely on to avoid cycles?  
**Answer:** DSU checks that both endpoints belong to different components before unioning.

**Question 6.** How should lazy heap Prim handle stale entries?  
**Answer:** If the target endpoint is already visited when popped from the heap, discard the entry.

**Question 7.** What advantage does `O(n²)` matrix Prim have on nearly complete graphs?  
**Answer:** It avoids sorting or heap-managing nearly `n²` edges; it only scans `n²` keys/matrix entries.

**Question 8.** If a self-loop weighs `−100`, does the MST select it?  
**Answer:** No. Self-loops connect no distinct vertices and form cycles.

**Question 9.** Multiple edges between the same two vertices have weights `5, 2, 9`. Which suffices for MST?  
**Answer:** The weight-2 edge; heavier parallel edges cannot improve the total.

**Question 10.** In a simple graph with `m≈n`, pick Kruskal or matrix Prim?  
**Answer:** Typically Kruskal/heap Prim due to `O(n+m)` memory; `O(n²)` matrix Prim is wasteful.

**Question 11.** What does matrix Prim need to distinguish no edge from an edge weighing `Long.MAX_VALUE`?  
**Answer:** A `hasEdge` flag or separate existence representation, never a sentinel colliding with valid weights.

**Question 12.** Can two MSTs have different edge sets yet identical total?  
**Answer:** Yes, when equal-weight edges or multiple optimal choices exist.

**Question 13.** Can undirected Kruskal/Prim be applied directly to directed graphs?  
**Answer:** No. Directed spanning trees have their own models and algorithms.

**Question 14.** Why is `BigInteger` helpful when total weight is large?  
**Answer:** Prevents overflow when summing across many edges, even when individual weights fit in `long`.

**Question 15.** What independent oracle tests all three algorithms on small `n,m`?  
**Answer:** Enumerate all subsets of `m` edges, keep only acyclic subsets with `n−c` edges, and take the minimum total.

## 20. Summary

**Density and memory are the two primary axes when choosing an MST algorithm**:

- **Sparse graphs (`m` near `n`):** Kruskal + DSU or Prim + adjacency list + heap. Avoid `n²` matrices.
- **Dense graphs (`m` near `n²`) with `n` fitting RAM:** matrix Prim offers an `O(n²)` time advantage.
- **Edge-list input:** Kruskal is usually convenient; heap Prim must construct adjacency lists.
- **Matrix input:** matrix Prim runs directly without allocating and sorting all edges.
- **Disconnected graphs:** all three can return an MSF; if a problem requires a graph-wide MST, report nonexistent when `components>1`.
- **Negative edges, parallel edges, self-loops:** all can occur in input; negative edges are valid, parallel edges must be kept/collapsed properly, and self-loops never belong to a spanning forest.
- **Specific complexities:** Kruskal depends on sorting `m` edges, heap Prim on heap operations, matrix Prim on `n²`.
- **Big-O is only part of the picture:** in Java, object overhead, queues, 2D arrays, and raw input consume significant RAM too.

**Rule of thumb:** estimate **`n`, `m`, `m/n²`, RAM, and input format** first, then select the matching representation and algorithm. Never choose solely because an algorithm name is familiar or because density crosses an arbitrary threshold.
