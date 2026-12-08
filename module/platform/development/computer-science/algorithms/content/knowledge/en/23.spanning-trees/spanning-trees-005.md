# Prim's Algorithm with Edge Selection Variants

**Prim** is a greedy algorithm for finding a **minimum spanning tree (MST)** of a **connected, weighted, undirected graph**. Rather than inspecting all possible trees, Prim starts from one vertex, maintains a set `S` of vertices already in the tree, and repeatedly selects the **lightest edge connecting `S` to a vertex outside `S`**. Each step adds exactly one vertex and one edge to the tree. Once `S` contains all `V` vertices, the result has `V−1` edges, is connected, and has the minimum total weight.

There are several ways to implement this exact same edge-selection rule:

1. **Matrix / vertex-key scan**: find the smallest candidate by scanning vertices in a loop; simple and suited to dense graphs.
2. **Lazy Prim with a priority queue of edges**: push candidate edges into a min-heap; upon popping, **skip stale edges** whose destination vertex is already in the tree.
3. **Eager Prim with the best key per vertex**: for each unselected vertex `v`, maintain the minimum weight of an edge connecting `v` to `S` and its corresponding parent vertex; use an indexed min-heap or a standard min-heap with stale entries (*lazy decrease-key*).

All three rely on the **cut property** and are all correct provided state, edge direction, selection conditions, and weight ties are handled consistently. They have **different time and memory costs**, without changing the MST definition.

This lesson covers the correctness proof, edge-selection trace, handling disconnected graphs as a **minimum spanning forest (MSF)**, comparing the three selection variants, and a complete **Java 17+** program. Examples include negative weights, parallel edges, self-loops, and isolated vertices to highlight common pitfalls.

## 1. Spanning Tree and Total Weight

Given a weighted undirected graph \(G=(V,E,w)\). A **spanning tree** is an edge set:

- Containing all `V` vertices.
- Connected: every vertex is reachable from every other vertex.
- Acyclic.
- Having exactly \(V-1\) edges when \(V\ge1\).

An **MST** is a spanning tree with minimum total edge weight:

\[
w(T)=\sum_{e\in T}w(e),\qquad
T_{\min}\in\arg\min_{\text{spanning tree }T} w(T).
\]

An MST optimizes **the total weight of the whole tree**, not necessarily minimizing the path length from a root to each vertex. Do not confuse an MST with a **shortest-path tree** from Dijkstra or Bellman–Ford.

If the graph is **disconnected**, no spanning tree exists for **the entire graph**. We can change the goal to a **minimum spanning forest (MSF)**: for each connected component, choose an MST of that component; the union of those trees is the MSF.

Edges with **negative** weights are completely allowed in an MST. Prim only compares crossing-edge weights and does not require non-negative weights. Dijkstra's "no negative edges" restriction does not transfer to Prim.

### The Graph Must Be Undirected

If edge \(\{u,v\}\) exists, traversing from `u` to `v` or vice versa is allowed. A practical adjacency list typically stores **two arcs** to represent **one undirected edge**: `u→v` and `v→u`. This does not turn the problem into a directed MST.

Choosing a rooted directed tree with incoming arcs to each vertex (minimum arborescence) is a **different** problem; you cannot run standard Prim and claim the output is optimal for a directed graph.

## 2. The Cut Property: Basis for Greedy Edge Selection

A **cut** partitions the vertex set into two parts `S` and \(V\setminus S\). An edge **crosses the cut** when it has exactly one endpoint in `S` and the other outside `S`.

While Prim builds a tree, `S` is the set of vertices **already selected**. A valid candidate must satisfy:

\[
u\in S,\quad v\notin S,\quad e=\{u,v\}\in E.
\]

Prim picks:

\[
e^*\in\arg\min\{w(e):e\text{ crosses }(S,V\setminus S)\}.
\]

**It does not pick the globally lightest edge in the graph**, nor does it only pick the lightest edge incident to the most recently added vertex. The edge can leave **any already-selected vertex** toward outside `S`.

### Proof by Exchange Argument

Suppose `A` is the edge set Prim has selected so far, and `A` lies inside at least one MST `T`. Consider an edge `e` of minimum weight crossing the cut between `S` and the outside, where `S` contains the current vertices of tree `A`.

- If \(e\in T\), adding `e` remains compatible with MST `T`.
- If \(e\notin T\), adding `e` to `T` creates exactly one cycle.
- Since `e` crosses the cut `S–`\(V\setminus S\), the cycle must contain at least one other edge `f` that also crosses the cut.
- Since `e` is a lightest edge crossing the cut, \(w(e)\le w(f)\).
- Replacing `f` with `e` yields spanning tree \(T'=T-f+e\) with \(w(T')\le w(T)\). Since `T` is an MST, `T'` is also an MST.
- Because `f` is not in `A` (edges in `A` connect inside `S`), `T'` still contains `A` as well as `e`.

Thus after every Prim step, **the selected edge set can still be extended to an MST**. Once `V−1` edges are chosen, that edge set itself is an MST.

The argument holds even with **negative weights or tied edges**. If two edges tie for lightest across the cut, either is a safe choice; a graph can have **multiple distinct MSTs with the same optimal total weight**.

### Why Not Select Internal Edges?

If both endpoints `u,v` are already in `S`, edge `u–v` **adds no new vertex**. Adding it to the connected tree on `S` would create a cycle. Even if very light or negative, it is **not a valid crossing candidate** at that time.

Therefore, "having the smallest weight currently in the heap" is only **half** the rule: before accepting an edge, verify it **actually connects the selected set to an unselected vertex**.

## 3. Running Example: Three Components and Special Weights

Consider an undirected graph with **9 vertices** `0..8`. Edges in input order:

| Edge | Weight | Notes |
|---|---:|---|
| 0–1 | 4 | First link from 0 |
| 0–2 | 3 | Lighter than 0–1 |
| 1–2 | 1 | Very light edge between 1 and 2 |
| 1–3 | 2 | Expands to 3 |
| 2–3 | 4 | Alternative edge |
| 2–4 | 5 | Alternative edge |
| 3–4 | 2 | Expands to 4 |
| 3–5 | 3 | One candidate to reach 5 |
| 4–5 | 3 | Tied weight for path to 5 |
| 6–7 | **−2** | Second component, negative edge |
| 1–1 | **−20** | **Self-loop:** cannot belong to a tree |
| 0–2 | 6 | **Parallel edge:** worse than edge 0–2 of weight 3 |
| Vertex 8 | — | Isolated |

The graph has three **connected components**:

~~~text
Component A: {0,1,2,3,4,5}
Component B: {6,7}
Component C: {8}
~~~

There is no **single MST for the whole 9-vertex graph**, because no edges connect A to B and C. However, an **MSF** exists, consisting of an MST of A, edge `6–7`, and single-vertex tree `8`.

### Tracing Prim from Vertex 0

Initially \(S=\{0\}\), selected edge set empty.

| Step | `S` before selection | Lightest edge **crossing cut** | `S` after selection | Component A total |
|---:|---|---|---|---:|
| 1 | {0} | 0–2 (3) | {0,2} | 3 |
| 2 | {0,2} | 1–2 (1) | {0,1,2} | 4 |
| 3 | {0,1,2} | 1–3 (2) | {0,1,2,3} | 6 |
| 4 | {0,1,2,3} | 3–4 (2) | {0,1,2,3,4} | 8 |
| 5 | {0,1,2,3,4} | 3–5 (3) | {0,1,2,3,4,5} | **11** |

The MST sum of component A is \(3+1+2+2+3=11\).

At step 2, edge `1–2 (1)` is chosen **even though the newest vertex is 2**. Prim inspects all edges crossing `S`: edges leaving 0 or 2 are both candidates.

After choosing `1–2`, that edge becomes an **internal edge of `S`**. It cannot be selected again despite weighing 1. At step 5, `3–5` and `4–5` both have weight 3; the example picks **`3–5`** under the stated tie-breaking rule, though picking `4–5` also gives a valid MST with the same sum.

Component B has just edge `6–7` of weight −2. Component C has only vertex 8, needing no edges. MSF total:

\[
\boxed{11+(-2)+0=9},
\]

and the number of selected edges is \(5+1+0=6=9-3\), matching **`V − component count`**.

**Self-loop `1–1` of weight −20 is not selected** despite being very negative, because it connects no two distinct vertices and forms a length-1 cycle. Parallel edge `0–2` of weight 6 also cannot improve the MST.

## 4. Prim's Invariant

Within a connected component being processed, maintain:

1. **`S`** contains exactly the vertices already added to the tree.
2. The selected edge set `A` forms **a tree** on `S`: acyclic, connected, and having \(|S|-1\) edges when `S` is non-empty.
3. `A` is a **safe edge set**: at least one MST of the current component contains all of `A`.
4. Next candidates come from edges **crossing the cut** between `S` and unselected vertices.
5. Once no edges cross the cut, the **entire connected component** containing that root is complete.

**Base case:** starting with a single root vertex, `A` is empty. One vertex is a valid tree and `A` lies in every MST of the component.

**Inductive step:** picking a lightest edge crossing the cut connects a new vertex into `S`. It cannot create a cycle because the new vertex was not in `S`. The cut property preserves the safety of `A`.

**Termination:** if the connected component has `k` vertices, after `k−1` steps `S` holds all `k` vertices and `A` has `k−1` edges. Since `A` is safe and is already a spanning tree of the component, `A` is an MST.

**Disconnected:** when crossing edges run out while other vertices remain unselected, the algorithm **must not assume the whole graph has an MST**; it can start a new tree and return an **MSF**.

## 5. Variant 1: Prim Scanning Vertex Keys in a Matrix

Given weight matrix `weight[u][v]`, we can maintain:

~~~text
inTree[v] = already in S?
key[v] = lightest known weight to connect v from S
parent[v] = endpoint in S of the edge with weight key[v]
~~~

Start a component at root `r`; mark `r` as in `S` and update keys for unselected neighbors. Then repeat:

1. **Scan all vertices not yet in the tree**, pick `v` with minimum `key[v]`.
2. Add edge `parent[v]–v`, bringing `v` into `S`.
3. Scan row `weight[v][*]`; if edge `v–u` is lighter than current `key[u]`, update `key[u]` and `parent[u]=v`.
4. If no unselected vertex has a finite key, the current component is done; for an MSF, move to another unselected root.

**Crucial point:** `key[v]` is **the weight of a single edge connecting `v` to `S`**, not the total path length from the root to `v`. Accumulating path length instead of a single edge weight changes the objective and breaks Prim.

### Edges with Very Large Weights

In simple implementations, many people initialize `key[v]=INF`. If `INF` is a finite number like `Long.MAX_VALUE`, an edge whose weight literally equals that value could be mistaken for "no edge." The Java example below uses **`Long[][]` with `null` meaning no edge** and `Long[] best` with `null` meaning no connecting edge found yet, avoiding sentinel collisions with valid weights.

### Complexity

Building the matrix from an edge list takes `O(V²+E)` time to allocate/fill and `O(V²)` memory. Each vertex selection scans `V` vertices, at most `V` times; each selection may scan an entire matrix row of `V` entries. Total time for Prim is:

\[
\boxed{O(V^2)}.
\]

This variant is easy to follow, needs no priority queue, and fits **dense** graphs (\(E\) near \(V^2\)) or when an adjacency matrix is already provided. For very large sparse graphs, `O(V²)` memory may be impractical.

## 6. Variant 2: Lazy Prim — Min-Heap Storing Edges

Instead of keeping one best key per vertex, **lazy Prim** pushes **candidate edges** into a min-heap ordered by weight.

Pseudocode for one component:

~~~text
mark root as inTree
push every edge (root, v, weight) with v not inTree

while heap not empty:
    edge = heap.popMin()

    if edge.to already inTree:
        continue      // stale edge, no new vertex

    add edge.from -- edge.to to result
    mark edge.to as inTree

    for every edge (edge.to, next):
        if next not inTree:
            heap.push(edge.to, next, weight)
~~~

Every edge pushed into the heap had **`from` already in `S` at push time**, while `to` was outside `S` then. Later `to` might enter `S` via another path, making the entry **stale**; we must recheck upon popping.

### Why Must Stale Entries Be Skipped?

From vertex 0 we might push edges `0–1(4)` and `0–2(3)`. After picking `0–2(3)`, we discover `1–2(1)`. Once `1–2(1)` is picked, vertex 1 enters the tree; `0–1(4)` remains in the heap, yet now **both endpoints are in `S`**. Adding `0–1(4)` would form cycle `0–2–1–0`, violating the MST property.

Hence in the lazy variant, **`popMin` does not automatically mean the edge is selected**. The acceptance rule is: the popped edge genuinely brings a **new vertex** into the tree.

### Complexity Implications

Each undirected edge is seen from both endpoints via the adjacency list, yet when pushing only toward unselected vertices, each edge is pushed at most once when an endpoint first enters `S`. On graphs with many parallel edges, heap entries can reach `O(E)`.

Time:

\[
O((V+E)\log(E+1))
\]

is a clean upper bound with a binary heap, including building the adjacency list. For simple graphs \(E\le O(V^2)\), this is often written **`O(E log V)`** for the edge part when `E` is not tiny. Auxiliary space for the heap is **`O(E)`**, plus `O(V)` for `visited` and `O(V+E)` for the graph.

Lazy Prim is usually simple to implement, though it can use **more memory than** eager Prim if heaps accumulate many stale candidates.

## 7. Variant 3: Eager Prim — Minimum Key per Vertex

**Eager Prim** views the problem from the perspective of **unselected vertices**:

\[
key[v]=\min\{w(u,v): u\in S,\{u,v\}\in E\}.
\]

When adding vertex `u` to `S`, inspect neighbors `v` outside `S` and **improve their key** if edge `u–v` is lighter.

Pseudocode:

~~~text
for each v:
    best[v] = undefined
    parent[v] = -1

mark root inTree
relax every edge from root

while exists outside vertex with defined best:
    v = outside vertex with minimum best[v]
    add (parent[v], v, best[v]) to result
    mark v inTree

    for each neighbor x of v:
        if not inTree[x] and weight(v,x) < best[x]:
            best[x] = weight(v,x)
            parent[x] = v
~~~

Unlike lazy Prim, which stores many **edges** to the same vertex `v`, eager Prim logically needs only **one best candidate for `v`**.

### Two Types of Priority Queue

**Indexed min-heap with decrease-key:** each unselected vertex has at most one entry. When a key decreases, update `v`'s position in the heap. With an index-mapped binary heap, time is typically **`O((V+E)log V)`** with `O(V)` heap space and `O(V+E)` graph space.

**Standard Java `PriorityQueue`:** lacks an indexed decrease-key operation. We can **push a new key entry** whenever a better edge is found; old entries are skipped upon popping if they no longer match `best[v]`/`parent`. This is **eager in tracking keys** yet **lazy in discarding stale heap entries**.

The Java code below uses this second approach to stay concise. The `best[v]` array logically maintains **one best edge**, yet the queue can contain `O(E)` entries, so **do not claim `O(V)` heap memory for this specific version**. Heap cost here is closer to `O(E log(E+1))`; to get true `O(V)` heap space, use an indexed heap or proper decrease-key structure.

### Edge-Selection Difference Between Lazy and Eager

- **Lazy:** picks the **lightest valid edge entry** crossing the cut.
- **Eager:** picks the **out-of-tree vertex with the best key**, corresponding to the lightest edge currently joining that vertex to `S`.
- Both solve the exact same minimization over crossing edges, since:
  \[
  \min_{e\text{ crossing cut}}w(e)
  =\min_{v\notin S,\;key[v]\text{ defined}}key[v].
  \]
- Under equal-weight edges, **tie-breaking rules** may cause the two implementations to pick different edges while achieving the same optimal MST total.

## 8. Tie-Breaking Rules and Multiple MSTs

When multiple edges crossing the cut share the same minimum weight, the cut property guarantees **any lightest choice is safe**. Thus Prim need not return **a single unique edge list** when the graph has equal weights.

For reproducible tests and stdout, secondary ordering can be defined:

- For **lazy edge**, compare by `(weight, min(u,v), max(u,v), edgeId)`.
- For **eager vertex key**, compare by `(key, vertexId)`, and when `v` sees two edges of equal weight, prefer the smaller `parent` ID, then `edgeId`.
- For **matrix scan**, on equal keys pick the smaller `vertex` ID; on equal key updates prefer the smaller `parent` ID.

These secondary rules are **not required for MST correctness**; they merely produce stable output.

In the running example, edges **`3–5(3)`** and **`4–5(3)`** tie in weight. We prefer the smaller parent ID and pick **`3–5(3)`**. If another implementation picks `4–5(3)`, the result is still completely valid. When comparing MST implementations on graphs with ties, verify **total weight**, **edge count**, **connectivity**, **acyclicity**, and validity, rather than demanding element-by-element identical edge lists.

## 9. Disconnected Graphs: MST vs. MSF

In a multi-component graph, at some point the heap/keys for the current component have no remaining edges leading outside. This is not an algorithm bug; it simply means **the current connected component is complete**.

If the specification demands an **MST of the whole graph** and the graph is disconnected, report **does not exist**. If the specification allows an **MSF**, loop over all remaining unselected vertices and use each as the **root of the next tree**.

With `V` vertices and `c` connected components, an MSF has:

\[
\boxed{V-c\text{ edges}}
\]

and consists of exactly `c` trees. An isolated vertex contributes **a single-vertex tree with zero edges**, rather than being omitted from the result.

The Java code below returns an **MSF** along with **`components`**, enabling callers to distinguish:

- `components==1` with `V>=1`: a graph-wide MST exists.
- `components>1`: graph is disconnected; the result is an MSF.
- `V==0`: empty forest, `components=0`, total weight 0 per demo convention.

### Must Prim Start at Vertex 0?

No. Within a connected component, Prim can start at **any vertex**; all valid runs return the optimal MST total weight. The **specific edge list** may vary when multiple MSTs exist. The code scans roots in ascending order `0..V-1` for reproducibility, not because vertex 0 is mathematically special.

## 10. Java 17+: Three Selection Variants in One Program

The program demonstrates three solvers:

- **`primLazy`**: adjacency list + min-heap of edges; checks `inTree[to]` before accepting.
- **`primEager`**: adjacency list + `best[v]`/parent arrays + heap of update entries; skips stale entries.
- **`primDense`**: minimum-weight matrix between vertex pairs; scans all vertices for the min key, then scans the matrix row to update.

All three return an **MSF** to handle disconnected graphs uniformly. Output edges are normalized `u<v` for printing, while each algorithm still knows the **endpoint in `S`** and **new endpoint** during selection.

**Input:**

- `InputEdge(u,v,weight)` is an **undirected edge**. The graph builder inserts both arcs into the adjacency list, excluding self-loops.
- Allows **negative weights**, **parallel edges**, **equal weights**, and **isolated vertices**.
- **Skips self-loops** since they cannot belong to a tree.
- Uses `Math.addExact` when summing weights so `long` overflow fails loudly instead of silently wrapping.
- Uses nullable `Long` for missing keys and missing matrix edges, preventing sentinel collisions with valid weights.
- Avoids subtracting weights in comparators because the difference of two `long`s can overflow; uses `Comparator.comparingLong`.

Save as **`PrimEdgeSelectionDemo.java`**:

~~~java
import java.util.ArrayDeque;
import java.util.ArrayList;
import java.util.Arrays;
import java.util.Comparator;
import java.util.List;
import java.util.Objects;
import java.util.PriorityQueue;

public class PrimEdgeSelectionDemo {
    record InputEdge(int u, int v, long weight) {}
    record Arc(int to, long weight, int id) {}
    record Candidate(int from, int to, long weight, int id) {}
    record KeyEntry(int vertex, long weight, int parent, int id) {}

    record TreeEdge(int u, int v, long weight) {
        @Override
        public String toString() {
            return u + "-" + v + "(" + weight + ")";
        }
    }

    record Forest(long totalWeight, int components, List<TreeEdge> edges) {}

    static TreeEdge edge(int u, int v, long weight) {
        return new TreeEdge(Math.min(u, v), Math.max(u, v), weight);
    }

    static void validate(int vertices, List<InputEdge> edges) {
        Objects.requireNonNull(edges, "edges");
        if (vertices < 0) {
            throw new IllegalArgumentException("negative vertex count");
        }
        for (InputEdge e : edges) {
            if (e == null || e.u() < 0 || e.u() >= vertices
                    || e.v() < 0 || e.v() >= vertices) {
                throw new IllegalArgumentException("invalid edge endpoint");
            }
        }
    }

    static List<List<Arc>> adjacency(int n, List<InputEdge> edges) {
        validate(n, edges);
        List<List<Arc>> graph = new ArrayList<>();
        for (int u = 0; u < n; u++) {
            graph.add(new ArrayList<>());
        }
        for (int i = 0; i < edges.size(); i++) {
            InputEdge e = edges.get(i);
            if (e.u() == e.v()) {
                continue; // A self-loop cannot belong to a spanning tree.
            }
            graph.get(e.u()).add(new Arc(e.v(), e.weight(), i));
            graph.get(e.v()).add(new Arc(e.u(), e.weight(), i));
        }
        return graph;
    }

    static final Comparator<Candidate> EDGE_ORDER =
        Comparator.comparingLong(Candidate::weight)
                  .thenComparingInt(c -> Math.min(c.from(), c.to()))
                  .thenComparingInt(c -> Math.max(c.from(), c.to()))
                  .thenComparingInt(Candidate::id);

    // Lazy Prim: heap stores edges, possibly obsolete edges.
    static Forest primLazy(int n, List<InputEdge> edges) {
        List<List<Arc>> graph = adjacency(n, edges);
        boolean[] inTree = new boolean[n];
        List<TreeEdge> chosen = new ArrayList<>();
        long total = 0L;
        int components = 0;

        PriorityQueue<Candidate> pq =
            new PriorityQueue<>(EDGE_ORDER);

        for (int root = 0; root < n; root++) {
            if (inTree[root]) {
                continue;
            }
            components++;
            inTree[root] = true;
            for (Arc a : graph.get(root)) {
                if (!inTree[a.to()]) {
                    pq.add(new Candidate(root, a.to(),
                        a.weight(), a.id()));
                }
            }

            while (!pq.isEmpty()) {
                Candidate c = pq.poll();
                if (inTree[c.to()]) {
                    continue; // Edge is no longer crossing the cut.
                }
                chosen.add(edge(c.from(), c.to(), c.weight()));
                total = Math.addExact(total, c.weight());
                inTree[c.to()] = true;

                for (Arc a : graph.get(c.to())) {
                    if (!inTree[a.to()]) {
                        pq.add(new Candidate(c.to(), a.to(),
                            a.weight(), a.id()));
                    }
                }
            }
        }
        return new Forest(total, components, List.copyOf(chosen));
    }

    static final Comparator<KeyEntry> KEY_ORDER =
        Comparator.comparingLong(KeyEntry::weight)
                  .thenComparingInt(KeyEntry::vertex)
                  .thenComparingInt(KeyEntry::parent)
                  .thenComparingInt(KeyEntry::id);

    // Eager logical keys, but a normal Java heap with stale entries.
    static Forest primEager(int n, List<InputEdge> edges) {
        List<List<Arc>> graph = adjacency(n, edges);
        boolean[] inTree = new boolean[n];
        Long[] best = new Long[n];
        int[] parent = new int[n];
        int[] edgeId = new int[n];
        Arrays.fill(parent, -1);
        Arrays.fill(edgeId, -1);

        List<TreeEdge> chosen = new ArrayList<>();
        long total = 0L;
        int components = 0;
        PriorityQueue<KeyEntry> pq =
            new PriorityQueue<>(KEY_ORDER);

        for (int root = 0; root < n; root++) {
            if (inTree[root]) {
                continue;
            }
            components++;
            inTree[root] = true;
            relax(root, graph, inTree, best, parent, edgeId, pq);

            while (!pq.isEmpty()) {
                KeyEntry entry = pq.poll();
                int v = entry.vertex();
                if (inTree[v] || best[v] == null
                        || entry.weight() != best[v]
                        || entry.parent() != parent[v]
                        || entry.id() != edgeId[v]) {
                    continue; // Stale key entry.
                }
                chosen.add(edge(parent[v], v, best[v]));
                total = Math.addExact(total, best[v]);
                inTree[v] = true;
                relax(v, graph, inTree, best, parent, edgeId, pq);
            }
        }
        return new Forest(total, components, List.copyOf(chosen));
    }

    private static void relax(
        int u, List<List<Arc>> graph, boolean[] inTree,
        Long[] best, int[] parent, int[] edgeId,
        PriorityQueue<KeyEntry> pq
    ) {
        for (Arc a : graph.get(u)) {
            int v = a.to();
            if (inTree[v]) {
                continue;
            }
            boolean improve = best[v] == null
                || a.weight() < best[v]
                || (a.weight() == best[v]
                    && (u < parent[v]
                        || (u == parent[v] && a.id() < edgeId[v])));
            if (improve) {
                best[v] = a.weight();
                parent[v] = u;
                edgeId[v] = a.id();
                pq.add(new KeyEntry(v, a.weight(), u, a.id()));
            }
        }
    }

    // Dense Prim: scan all vertices for the minimum key.
    static Forest primDense(int n, List<InputEdge> edges) {
        validate(n, edges);
        Long[][] weight = new Long[n][n];
        for (InputEdge e : edges) {
            if (e.u() == e.v()) {
                continue;
            }
            Long old = weight[e.u()][e.v()];
            if (old == null || e.weight() < old) {
                weight[e.u()][e.v()] = e.weight();
                weight[e.v()][e.u()] = e.weight();
            }
        }

        boolean[] inTree = new boolean[n];
        Long[] key = new Long[n];
        int[] parent = new int[n];
        Arrays.fill(parent, -1);
        List<TreeEdge> chosen = new ArrayList<>();
        long total = 0L;
        int components = 0;

        for (int root = 0; root < n; root++) {
            if (inTree[root]) {
                continue;
            }
            components++;
            inTree[root] = true;
            updateRow(root, weight, inTree, key, parent);

            while (true) {
                int v = -1;
                for (int u = 0; u < n; u++) {
                    if (!inTree[u] && key[u] != null
                            && (v == -1 || key[u] < key[v]
                                || (key[u].equals(key[v]) && u < v))) {
                        v = u;
                    }
                }
                if (v == -1) {
                    break;
                }
                chosen.add(edge(parent[v], v, key[v]));
                total = Math.addExact(total, key[v]);
                inTree[v] = true;
                updateRow(v, weight, inTree, key, parent);
            }
        }
        return new Forest(total, components, List.copyOf(chosen));
    }

    private static void updateRow(
        int u, Long[][] weight, boolean[] inTree,
        Long[] key, int[] parent
    ) {
        for (int v = 0; v < weight.length; v++) {
            Long w = weight[u][v];
            if (inTree[v] || w == null) {
                continue;
            }
            if (key[v] == null || w < key[v]
                    || (w.equals(key[v]) && u < parent[v])) {
                key[v] = w;
                parent[v] = u;
            }
        }
    }

    public static void main(String[] args) {
        List<InputEdge> edges = List.of(
            new InputEdge(0, 1, 4),
            new InputEdge(0, 2, 3),
            new InputEdge(1, 2, 1),
            new InputEdge(1, 3, 2),
            new InputEdge(2, 3, 4),
            new InputEdge(2, 4, 5),
            new InputEdge(3, 4, 2),
            new InputEdge(3, 5, 3),
            new InputEdge(4, 5, 3),
            new InputEdge(6, 7, -2),
            new InputEdge(1, 1, -20), // ignored self-loop
            new InputEdge(0, 2, 6)    // worse parallel edge
        );

        Forest lazy = primLazy(9, edges);
        Forest eager = primEager(9, edges);
        Forest dense = primDense(9, edges);
        System.out.println("Lazy weight: " + lazy.totalWeight());
        System.out.println("Lazy components: " + lazy.components());
        System.out.println("Lazy edges: " + lazy.edges());
        System.out.println("Eager weight: " + eager.totalWeight());
        System.out.println("Eager components: " + eager.components());
        System.out.println("Eager edges: " + eager.edges());
        System.out.println("Dense weight: " + dense.totalWeight());
        System.out.println("Dense components: " + dense.components());
        System.out.println("Dense edges: " + dense.edges());

        List<InputEdge> connected = edges.subList(0, 9);
        System.out.println("Connected MST weight: "
            + primLazy(6, connected).totalWeight());
        System.out.println("Empty graph components: "
            + primEager(0, List.of()).components());
        System.out.println("Only isolated vertices: "
            + primDense(3, List.of()).components());

        try {
            primLazy(2, List.of(new InputEdge(0, 2, 1)));
        } catch (IllegalArgumentException ex) {
            System.out.println("Invalid edge rejected: " + ex.getMessage());
        }
    }
}
~~~

Compile and run with **JDK 17 or higher**:

~~~bash
javac PrimEdgeSelectionDemo.java
java PrimEdgeSelectionDemo
~~~

**Exact stdout of the program:**

~~~text
Lazy weight: 9
Lazy components: 3
Lazy edges: [0-2(3), 1-2(1), 1-3(2), 3-4(2), 3-5(3), 6-7(-2)]
Eager weight: 9
Eager components: 3
Eager edges: [0-2(3), 1-2(1), 1-3(2), 3-4(2), 3-5(3), 6-7(-2)]
Dense weight: 9
Dense components: 3
Dense edges: [0-2(3), 1-2(1), 1-3(2), 3-4(2), 3-5(3), 6-7(-2)]
Connected MST weight: 11
Empty graph components: 0
Only isolated vertices: 3
Invalid edge rejected: invalid edge endpoint
~~~

### How to Read the Output

Each variant adds one new vertex via a lightest crossing edge. All three use the same sample graph and stable tie-breaking rules, so here they return **the exact same six edges**, total 9. This is just a property of the example and chosen tie-breakers; on other graphs, two valid MSTs may select different edges with the same total.

**Why isn't the total dominated by the negative self-loop?** Edge `1–1 (−20)` brings no new vertex into `S`, so the builder skips it. A naive algorithm that just picks the globally lightest edge would wrongly select this self-loop.

**Why isn't `0–2(6)` selected?** `0–2(3)` connects the same vertex pair with smaller weight, so the weight-6 edge can never help form an optimal MST. Lazy/eager still read the parallel edge; dense keeps the minimum weight per pair when constructing the matrix.

**Why 3 components yet only 6 edges?** The first component has 6 vertices and 5 tree edges, `6–7` has 2 vertices and 1 edge, and isolated vertex 8 has 0 edges. Total edges equal \(V-c=9-3=6\).

### Two Safety Points in the Code

**Never use an integer sentinel for missing edges.** `Long[] best` and `Long[][] weight` distinguish `null` from a real weight, even `Long.MAX_VALUE`. The sum uses `Math.addExact`, so an overflow throws clearly instead of wrapping silently.

**Never use stale heap entries to attach the wrong parent.** The eager variant tracks `best[v]`, `parent[v]`, and `edgeId[v]` together. When popping, it compares the entry's fields against current state; stale entries are skipped. Comparing only weight without checking tie/parent can produce unpredictable results and inconsistent records under ties.

## 11. Proving All Three Variants Are Optimal

Prim's essence does not depend on heaps or matrices. For each variant, prove two things:

**Validity:** before adding an edge, one endpoint is already in `S` and the other is not. Adding it cannot create a cycle; after `k` steps, the tree has `k+1` vertices and `k` edges. Each component finishes when no crossing edges remain.

**Optimality:** the selected edge has the **minimum weight across the entire cut**. By the cut property, that edge is safe, preserving extensibility to an MST. When no unselected vertices remain in the component, the resulting tree is an MST of that component.

We specifically need to confirm each selection structure returns the true minimum across the cut.

### 11.1. Matrix / Key Scan

For every `v` outside `S`, `key[v]` always equals the minimum weight seen so far among edges from **some vertex in `S`** to `v` (and `parent` points to that endpoint `u` in `S`).

All crossing edges have one endpoint in `S`, so whenever `S` expands, scanning the newly added vertex `u`'s row examines all newly appearing crossing edges. Scanning all `v` outside `S` for the minimum key finds the minimum over **all crossing edges**.

### 11.2. Lazy Edge Heap

Whenever a vertex `u` enters `S`, all edges `u–v` with `v` not in `S` are pushed to the heap. Since each endpoint `u` is processed upon entering `S`, every current crossing edge either already has a valid entry in the heap or was just pushed when its inside endpoint entered `S`.

The heap may also contain **stale entries**, yet the pop loop skips entries whose destination is already in `S`. The first still-valid entry has the minimum weight among true crossing candidates, hence is safe.

### 11.3. Eager Key Heap

For each `v` not yet in `S`, `best[v]` is the minimum weight of an edge joining `v` to `S`. When `S` expands via `u`, relaxing all edges `u–v` preserves this invariant.

The priority queue returns an entry with minimum `best[v]` among current candidates after discarding stale records. That is the global minimum crossing edge. The stored `parent` is already in `S`, so the chosen edge genuinely connects a new vertex into the tree.

**When two edges have equal weight:** picking either minimum remains safe. The code adds tie-breaking for convenient comparison without altering the mathematical argument.

## 12. Complexity Analysis by Edge-Selection Variant

Let `V` be the number of vertices and `E` be the number of original undirected edges, including parallel edges in the input.

| Variant | Time | Auxiliary space beyond input | Best suited for |
|---|---|---|---|
| Matrix + min-key scan | **`O(V²+E)`** including matrix build | **`O(V²)`** | Dense graphs, moderate `V` |
| Lazy edge min-heap | **`O((V+E)log(E+1))`** | **`O(V+E)`** incl. adjacency and `O(E)` heap | Sparse graphs, easy to code |
| Eager key + indexed binary heap | **`O((V+E)log V)`** for `V≥2` | **`O(V+E)`** incl. graph, `O(V)` heap | Keeping one entry per vertex |
| Eager key + Java `PriorityQueue` pushing new entries | **`O((V+E)log(E+1))`** | **`O(V+E)`**, heap can be `O(E)` | Simple code without decrease-key |

For **simple graphs**, \(E=O(V^2)\), so many textbooks write heap Prim as **`O(E log V)`** for connected graphs with `E≥V−1`. When there are many **parallel edges**, `E` can exceed \(V^2\); writing **`log(E+1)`** better reflects the lazy heap size. When `E=0` and `V` is large, singleton components still loop over all `V` vertices, so keep the **`O(V)`** term.

The **output MST/MSF** has at most \(V-c\) edges, needing `O(V)` output storage. For the matrix version, `O(V²)` memory is usually the limiting factor. For both adjacency-list versions, graph and heap fit in `O(V+E)`.

### Can We Improve Edge Selection and Still Have Prim?

Yes. Faster data structures or ways to find the min crossing the cut can be chosen:

- **Linear scan** with matrix: no heap needed, `O(V²)`.
- **Binary heap** with indexed decrease-key: `O((V+E)log V)`.
- **Fibonacci heap** (theoretical model): `O(E+V log V)` for Prim with amortized decrease-key.
- Other heap structures trade off constants, memory, and implementation complexity.

What never changes is **the rule of picking a lightest edge crossing the cut**, not the data structure name. Choosing a variant requires weighing `V`, `E`, duplicate edges, memory, and output requirements.

## 13. Comparing Prim with Kruskal and Other Algorithms

**Prim:** grows a tree vertex by vertex from a root, always taking a lightest edge **crossing the cut of set `S`**. On disconnected graphs, it must restart for each component to form an MSF.

**Kruskal:** sorts all graph edges ascending by weight, examines each edge, and picks it if it joins **two distinct DSU components**. Kruskal can pick an edge in any component first, needing no root. DSU prevents cycles.

Both produce optimal MST/MSFs yet **choose edges in different orders**; under tied weights, the resulting edge lists may differ.

**Dijkstra:** also uses `key` and a priority queue, yet `dist[v]` is **total path weight from the source**. In Prim, `key[v]` is merely **the weight of a single edge joining `v` to the tree**. Confusing the two updates:

~~~text
Prim:     key[v] = min(key[v], weight(u,v))
Dijkstra: dist[v] = min(dist[v], dist[u] + weight(u,v))
~~~

solves the wrong problem. Standard Dijkstra requires non-negative weights; Prim **does not**.

**Borůvka:** also an MST algorithm based on lightest crossing edges, yet each phase picks a lightest outgoing edge for **every component** and merges multiple components simultaneously. Do not confuse a single Prim step on one set `S` with Borůvka expanding multiple components concurrently.

## 14. Edge Cases and Data Validation

| Case | Correct handling |
|---|---|
| `V=0` | Per demo: empty forest, `components=0`, `total=0` |
| `V=1`, no edges | One single-vertex tree, `components=1`, `total=0` |
| Multiple isolated vertices | Each vertex is one tree in the MSF |
| Negative edge `u–v` | Can be selected; Prim does not require non-negative weights |
| Negative self-loop | Not in MST/MSF because it creates a cycle and adds no vertex |
| Two parallel edges with different weights | Lighter edge is a better candidate; keep both or min-collapse if IDs aren't needed |
| Two equal-weight edges | Multiple MSTs may exist; tie-breaking is just for stability |
| Graph with cycles | Completely normal; only the resulting tree must be acyclic |
| Disconnected graph | No graph-wide MST; return MSF or report impossible per contract |
| Directed graph | Do not run undirected Prim directly; directed spanning trees have other algorithms |
| Edge weighing `Long.MAX_VALUE` | Never use this number as an `INF` sentinel for missing edges |
| Total weight exceeding `long` | Throw overflow or use wider arithmetic; never trust wrapped sums |
| Equal weights and distinct parents | Apply consistent tie-breaking for stable stdout |
| Root other than 0 | Still finds an optimal MST on the component; specific edges may differ |
| Edge indices outside `0..V-1` | Reject or remap labels before building the graph |

### Very Negative Weights Are Not "Negative Cycles" in the Shortest-Path Sense

In an MST, a negative edge can be selected completely legally. For instance, edge `6–7` of weight `-2` appears in the MSF and lowers the total. There is no need to run Bellman–Ford to check for negative cycles in Prim.

Shortest paths with negative cycles are a different issue: traversing a cycle repeatedly can reduce path sum indefinitely. Spanning trees **have no cycles**, so "looping a negative cycle infinitely" cannot happen in spanning-tree solutions.

## 15. Common Pitfalls When Selecting Edges in Prim

1. Selecting the **globally lightest edge in the graph** without checking whether it crosses the cut of `S`.
2. Looking only at edges adjacent to the **most recently added vertex**, missing a better edge leaving an older vertex in `S`.
3. With lazy heap, popping an edge with both endpoints already in `S` and **still adding it**, creating a cycle.
4. With eager Prim, storing `key[v]` as the **path sum from root to `v`**, confusing with Dijkstra.
5. With eager Prim, updating `key` yet **forgetting to update `parent`** accordingly.
6. Using `parent` from a **stale** heap entry after a key decreased, causing mismatched edges and weights.
7. Assuming Java's `PriorityQueue` has built-in `decreaseKey(v)` and holds one entry per vertex while pushing duplicates.
8. Setting `INF=Long.MAX_VALUE` without handling edges whose weight literally equals `Long.MAX_VALUE`.
9. Comparing weights via `(int)(a.weight-b.weight)`, risking overflow.
10. Skipping overflow checks on the edge sum, especially with large positive/negative weights.
11. Believing Prim forbids negative edges due to remembering Dijkstra's condition.
12. Selecting a very cheap self-loop as an MST edge even though it **expands the vertex set by zero**.
13. Ignoring isolated vertices and reporting fewer components than actually exist.
14. Trying to return a **graph-wide MST** when disconnected without signaling MSF.
15. Building an undirected adjacency list with only `u→v`, missing the reverse direction.
16. Running Prim directly on a directed graph and calling the result a minimum arborescence.
17. Inconsistent tie-breaking when tests expect deterministic edge ordering.
18. Setting `visited[v]=true` **immediately upon pushing a candidate edge to `v`**, blocking a better edge before `v` is actually picked.
19. In lazy Prim, letting candidates have `from` outside `S` via sloppy state management; push only from vertices already in the tree.
20. Forgetting to relax neighbors' keys after adding a new vertex.
21. Reusing stale keys from an already-finished component when starting a new component without ensuring clean state invariants.
22. Claiming `O(V²)` for a heap version while ignoring heap operations, or claiming `O(V)` heap size for Java duplicate-push code.
23. Assuming an MST guarantees **shortest paths from the root**, confusing MST with shortest-path tree.
24. Checking only total weight without verifying the resulting edges are **acyclic and span all components**, potentially accepting a structurally invalid set with the same sum.
25. Sorting edges by casting `long` weights to `int`, losing ordering accuracy.
26. Treating edge count `V−1` alone as proof of an MST without checking **connectivity, acyclicity, and optimality**.

## 16. Testing and Cross-Checking with an Oracle

On small graphs, **Kruskal + DSU** can serve as an independent oracle:

1. Sort original edges ascending by weight.
2. Skip self-loops.
3. Select an edge if its endpoints lie in **two distinct DSU components**, then union them.
4. Kruskal's total weight must equal Prim's total on the same undirected graph under the same MSF convention.

When multiple MSTs exist due to ties, **do not demand identical edge lists**. Also check:

- Every selected edge exists in the input with matching weight.
- Every selected edge joins two distinct vertices.
- No cycles appear in the result (verifiable via DSU).
- Within each original graph component, all vertices are connected by the chosen edges.
- Edge count equals \(V-c\), where `c` is the original component count.
- Total weight matches the Kruskal oracle, including negative edges.
- On the exact lesson example, all three variants print the same edges/sum per the stated tie-breaking rules.

Special test cases: edgeless graphs, single vertex, all weights equal, negative weights, negative self-loops, parallel edges, isolated vertices, multi-edge cycles, unequal component sizes, weights beyond 32-bit integers, and totals risking 64-bit overflow.

### A Useful Counterexample for Testing Lazy Code

Triangle graph:

~~~text
0 --(2)-- 1
|         /
(1)     (1)
|      /
2 ----
~~~

If Prim starts at 0, it picks `0–2(1)` then `2–1(1)`. Edge `0–1(2)` remains in the heap from processing vertex 0. The algorithm **must skip `0–1(2)`** upon popping because `1` is already in `S`; otherwise it returns 3 edges on a 3-vertex graph and creates a cycle.

## 17. Self-Check Exercises

**Exercise 1 — Candidate definition.** When `S={0,2}` and edges are `0–1(4)`, `2–1(1)`, `0–2(3)`, which edge should Prim select next and why?

*Answer:* **`2–1(1)`**. It crosses the cut between `S` and outside and is lighter than `0–1(4)`. Edge `0–2(3)` lies wholly inside `S`, so it is not an expansion candidate.

**Exercise 2 — Negative edge.** Can edge `6–7` of weight `-2` be chosen for the MST of component `{6,7}`?

*Answer:* **Yes**. Negative edges are valid in an MST, and it is the only edge connecting the two vertices of this component.

**Exercise 3 — Negative self-loop.** Why is self-loop `1–1` of weight `-20` not selected?

*Answer:* Because it adds no new vertex and itself forms a cycle of length 1. A spanning tree's edge set cannot contain self-loops.

**Exercise 4 — MSF.** The sample graph has `V=9` and 3 components. How many edges must the MSF have?

*Answer:* **\(9-3=6\)** edges: 5 in component A, 1 in B, and 0 for isolated vertex 8.

**Exercise 5 — Total weight.** The five edges of component A's MST have weights `3,1,2,2,3`. What is the sum? What happens after adding edge `6–7(-2)`?

*Answer:* Component A sums to **11**; the entire MSF sums to **9**.

**Exercise 6 — Tied weights.** Both `3–5` and `4–5` have weight 3. Is Prim forced to pick the same one on every run?

*Answer:* **No.** When both are lightest crossing the cut at the relevant moment, picking either yields an optimal MST. Tie-breaking decides the specific output.

**Exercise 7 — Lazy heap.** Why must an edge popped from the heap recheck destination `inTree[to]`?

*Answer:* Because while waiting in the heap, the destination vertex may have entered the tree via a lighter edge. The old edge becomes internal and adding it would create a cycle.

**Exercise 8 — Eager key.** In Prim, does `key[v]` represent total path distance from root to `v` or the lightest edge weight joining `v` to `S`?

*Answer:* **The weight of a single lightest edge from `S` to `v`**. Do not add `key[u]` when relaxing; adding like Dijkstra breaks the problem.

**Exercise 9 — Three structures.** If a graph is dense with moderate `V`, which variant is simple to implement and often worth considering?

*Answer:* **Matrix scan** `O(V²)` can be sensible and straightforward. For sparse graphs, prefer an adjacency list and heap.

**Exercise 10 — Java `PriorityQueue`.** If eager Prim updates keys by pushing a new `KeyEntry` into `PriorityQueue` without removing old entries, is the heap guaranteed `O(V)` size?

*Answer:* **No.** Multiple entries may exist for the same vertex, totaling `O(E)` entries. For an `O(V)` heap, an indexed decrease-key or equivalent structure is required.

**Exercise 11 — Ties and correctness.** If lazy and dense pick different edge sets on a graph with many equal weights, what is the primary criterion to verify both are right?

*Answer:* Verify tree/forest validity, edge count \(V-c\), acyclicity, proper spanning of components, and **optimal total weight**. Edge lists need not match.

**Exercise 12 — Cut property.** Why is a lightest edge from `S` to outside safe?

*Answer:* By the exchange argument: in any MST already containing the chosen edges, if lightest edge `e` is absent, adding `e` forms a cycle; replacing another crossing edge `f` with `e` does not increase the total, yielding an MST containing `e`.

**Exercise 13 — Comparison with Kruskal.** Do Prim and Kruskal select edges in the same global graph order?

*Answer:* **No.** Prim only chooses a lightest edge crossing the cut of **the growing tree**, whereas Kruskal inspects edges globally by weight and uses DSU to avoid cycles.

**Exercise 14 — Undirected vs. directed.** Can you insert edges in one direction into an adjacency list and treat Prim's output as an undirected MST?

*Answer:* **No**, if the input graph is truly undirected and the reverse direction is missing. Undirected MST requires representing connectivity in both directions. Directed spanning trees have different definitions and algorithms.

**Exercise 15 — Empty graph.** Per the Java example's convention, how many components and what total weight does a 0-vertex graph have?

*Answer:* **0 components**, total **0**, and no edges.

**Exercise 16 — Multiple isolated vertices.** How many components and edges are in the MSF of a 3-vertex edgeless graph?

*Answer:* **3 single-vertex trees**, 0 edges, total 0.

**Summary:** Prim builds an MST by growing a vertex set `S`, **each time choosing a minimum-weight edge crossing the cut between `S` and the outside**. Selecting via **matrix scan**, **lazy edge min-heap**, or **eager vertex keys** are all valid provided this invariant holds. Stale heap entries must be discarded once they no longer reach a new vertex; Prim's key is **a single edge's weight**, not root distance as in Dijkstra. Negative edges are permitted, self-loops are excluded, and equal weights may produce multiple MSTs; for disconnected graphs, repeat from unselected roots to obtain an **MSF** and report clearly that no single graph-wide MST exists.
