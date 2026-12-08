# Representing Graphs as Adjacency Lists or Adjacency Matrices

A *graph* models a **set of vertices** and a **set of edges**. In problems such as pathfinding, network traversal, task dependencies, social connections, or scheduling, an algorithm must determine **which vertices connect to which**. Two standard storage representations are the **adjacency list** and the **adjacency matrix**.

This lesson focuses on **graph representation as a supporting data structure**: how to build it, query edges, insert/delete edges, traverse neighbors, how it affects BFS/DFS, memory costs, and choosing based on data characteristics. No single representation is optimal for every workload.

## 1. First, standardize the graph model

Notation:

- **V** (or `n`): number of vertices. In Java examples, vertices are numbered `0` to `V - 1`.
- **E** (or `m`): number of edges. In a simple undirected graph, an edge `{u, v}` has no direction; in a directed graph, an edge `(u, v)` goes from `u` to `v`.
- **`deg(u)`**: number of edges incident to `u` in a simple undirected graph without self-loops. In a directed graph, distinguish **out-degree** (outgoing edges) from **in-degree** (incoming edges).
- **Sparse graph**: `E` is relatively small compared to `V²`; for instance, a tree has `E = V - 1` when `V ≥ 1`.
- **Dense graph**: `E` approaches `V²`. A simple undirected graph without self-loops has at most `V(V - 1)/2` edges.

Graph properties directly impact storage choice:

| Property | Storage implication |
| --- | --- |
| Undirected | Must store both `u → v` and `v → u` for traversal convenience, even though they represent one logical edge |
| Directed | Stores only `u → v`; the reverse direction is a separate edge if present |
| Unweighted | Only needs to record whether an edge exists |
| Weighted | Must also store cost/length/weight per edge |
| Simple | No parallel edges, typically no self-loops `u → u` |
| Multigraph | Multiple edges may connect the same vertex pair; must store individual edges or multiplicities |
| Labeled vertices | May need to map arbitrary labels (strings, IDs) to indices `0..V - 1` |

When stating "adjacency list `O(V + E)`" or "adjacency matrix `O(V²)`," we refer to the baseline representation. Concrete container types, duplicate-edge policies, dynamic vertex counts, and weights can alter constant factors substantially.

## 2. Comparing on the same graph

Consider a **simple, unweighted undirected graph** with 5 vertices `{0, 1, 2, 3, 4}` and 4 edges:

- `{0, 1}`
- `{0, 2}`
- `{1, 3}`
- `{2, 3}`

Vertex `4` is **isolated**: it has no incident edges. The graph is **disconnected** because vertex `4` cannot be reached from vertex `0`.

Visualizing the connections:

```text
    0
   / \
  1   2     4 (isolated)
   \ /
    3
```

We use this exact graph to compare both representations.

## 3. Adjacency list

**Idea:** Every vertex `u` owns a collection or list of vertices `v` directly connected to `u`. With contiguous integer vertices, you can use `List<List<Integer>>`, where `adj.get(u)` is `u`'s neighbor list.

Adjacency list for our example (in edge-insertion order):

```text
0 -> [1, 2]
1 -> [0, 3]
2 -> [0, 3]
3 -> [1, 2]
4 -> []
```

Edge `{0, 1}` is recorded **twice across neighbor lists**: `1` appears in `0`'s list, and `0` appears in `1`'s list. In a simple undirected graph without self-loops, total adjacency entries equal **`2E`** (here `8`), not `E`. Vertex `4` must still have an empty list so it does not "disappear."

### Java layout

```java
List<List<Integer>> adj = new ArrayList<>();
for (int u = 0; u < 5; u++) {
    adj.add(new ArrayList<>());
}
adj.get(0).add(1);
adj.get(1).add(0); // Undirected edge {0,1}: record both directions
```

This is an **illustrative snippet** requiring `java.util.*` or specific imports; the complete Java program appears in Section 8.

**Costs and characteristics:**

- Space is **`O(V + E)`** for one list per vertex plus one entry per directed edge (or two entries per undirected edge). With Java `List<Integer>`, `Integer` wrapper objects, backing arrays, and list objects can take more memory than the theoretical entry count.
- Iterating over all neighbors of `u` takes **`Θ(deg(u))`** in a simple undirected graph; directed graphs use `out-degree(u)`.
- Checking if edge `u → v` exists with `ArrayList.contains(v)` takes **`O(deg(u))`** worst-case because it scans the list.
- Appending an edge via `add(v)` to `ArrayList` runs in **amortized `O(1)`** per direction (assuming no duplicate check and ignoring backing-array growth). Enforcing a **simple graph** via `contains` before insertion makes addition **`O(deg(u))`**.
- Deleting an edge in an `ArrayList`-backed neighbor list requires locating and shifting elements: `O(deg(u))` worst-case per direction.
- Replacing each neighbor list with a `HashSet<Integer>` makes edge checks, insertions, and deletions expected near `O(1)` per operation, at the cost of extra memory and losing deterministic iteration order. Distinguish **the adjacency list model** from **the concrete container chosen for each list**.

Sparse graphs have many vertex pairs **without edges**. Adjacency lists store only existing edges, saving memory and fitting BFS, DFS, connected components, and edge enumeration naturally.

## 4. Adjacency matrix

**Idea:** Allocate a 2D **`V × V`** table. Entry `matrix[u][v]` indicates whether edge `u → v` exists. For unweighted graphs, use `boolean[][]` where `true` = edge exists and `false` = no edge.

Matrix for the example graph, columns ordered `0, 1, 2, 3, 4`:

```text
        v=0 1 2 3 4
u=0       0 1 1 0 0
u=1       1 0 0 1 0
u=2       1 0 0 1 0
u=3       0 1 1 0 0
u=4       0 0 0 0 0
```

Above, `1` represents `true` and `0` represents `false`. The main diagonal is `0` because the example graph has **no self-loops**. The matrix is symmetric across the diagonal because the graph is **undirected**: `matrix[u][v] == matrix[v][u]`.

### Java layout

```java
boolean[][] matrix = new boolean[5][5];
matrix[0][1] = true;
matrix[1][0] = true; // Same undirected edge {0,1}
```

- Space is **`Θ(V²)`** cells regardless of edge count. A 1,000-vertex matrix holds 1,000,000 cells even if the graph has only a few edges. Java's `boolean[][]` also incurs per-row array object overhead; exact footprint depends on the JVM.
- Checking whether edge `u → v` exists takes **`O(1)`** via direct indexed lookup.
- Adding or deleting an edge between existing vertices takes **`O(1)`** by setting one cell (two cells for undirected graphs).
- Listing neighbors of `u` requires scanning all **`V` columns** to see which cells are `true`, taking **`Θ(V)`** even when `u` has only one edge.
- Computing vertex degree by scanning a row takes `O(V)`, unless separate degree counters are maintained.
- Adding a new vertex can require reallocating a `(V + 1)²` matrix and copying data, typically `O(V²)` for fixed 2D arrays.

Adjacency matrices suit relatively dense graphs, fixed vertex counts, or algorithms that **frequently query "are `u` and `v` directly connected?"**.

## 5. Complexity comparison table

Let `n = V`, `m = E`, and `d(u)` = number of neighbors of `u`. The table applies to basic representations: adjacency list using **`ArrayList<Integer>` per vertex**, matrix using `boolean[][]`, with no auxiliary indices.

| Operation | Adjacency list | Adjacency matrix |
| --- | --- | --- |
| Storage | **`O(V + E)`** | **`O(V²)`** |
| Enumerate neighbors of `u` | **`Θ(d(u))`** | **`Θ(V)`** |
| Check edge `u → v` | **`O(d(u))`** with `contains` | **`O(1)`** |
| Add a known-new edge | **Amortized `O(1)`** appending to list(s) | **`O(1)`** |
| Add edge rejecting duplicates | **`O(d(u))`** to check, then insert; update both ends if undirected | **`O(1)`** |
| Delete an edge | **`O(d(u))`** to find and remove; undirected also updates `v` | **`O(1)`** |
| BFS/DFS over entire graph | **`O(V + E)`** | **`O(V²)`** scanning full rows per vertex |
| Build from edge list for `V` vertices | **`O(V + E)`** if appending without duplicate check | **`O(V² + E)`** initializing matrix then setting edges |

Notes for interpreting the table accurately:

1. For undirected graphs, updating both endpoints adds a factor of 2 without changing Big-O bounds. Self-loops (`u = v`) need special handling because both endpoints coincide.
2. Using `HashSet<Integer>` per neighbor list gives **expected** near-`O(1)` edge check, insertion, and deletion—not strict worst-case `O(1)`. That changes **the neighbor container**, not the adjacency-list model itself.
3. When vertices are numbered `0` to `V - 1`, indexing into lists is `O(1)`. If vertices have string names, an extra `Map<String, Integer>` may be needed to map names to indices.
4. For single-source BFS/DFS, only **reachable** vertices are traversed. `O(V + E)` and `O(V²)` in the table are **worst-case bounds for the full graph**; with a matrix from one source, up to `V` columns are scanned per visited vertex.
5. Actual memory footprint depends on element types. A `boolean[][]` may consume fewer bytes per cell than `Integer` objects in lists; never compare RAM solely by `O(V + E)` vs. `O(V²)`.

### Sparse vs. dense graph examples

- **`V = 1,000, E = 999`** (a tree): an undirected adjacency list holds `1,998` neighbor entries across `1,000` lists; a matrix holds `1,000,000` cells, nearly all `false`. Adjacency lists win clearly in memory and neighbor traversal.
- **`V = 1,000, E = 499,500`** (complete simple undirected graph): `999,000` neighbor entries; the matrix still has `1,000,000` cells. Here the matrix excels at `O(1)` edge lookups, while actual RAM depends on concrete representation.

**There is no universal edge-density percentage cutoff** where a matrix always beats a list: it depends on query mix, updates, vertex count, peak scale, and memory layout.

## 6. Edge direction, weights, parallel edges, and self-loops

### Directed graphs

If edge **`0 → 2`** exists without **`2 → 0`**:

- Adjacency list: add `2` to `0`'s outgoing neighbors only; do not add `0` to `2`'s list.
- Adjacency matrix: set `matrix[0][2] = true`, keep `matrix[2][0] = false`.

Hence a directed graph's matrix is **not necessarily symmetric**. If the problem requires fast **incoming-edge** queries for a vertex, store an inverse adjacency list or scan the matrix column. A standard outgoing adjacency list does not immediately expose vertices pointing into `u`.

### Weighted graphs

Distinguish **absent edge** from **existing edge with weight 0**:

- In an adjacency list, store objects like `Edge(to, weight)` per edge, or `Map<Neighbor, Weight>` when at most one weight exists per pair. Storage remains proportional to edge count.
- In a matrix, use `Integer[][] weight` with `null` for absent edges, or pair a weight matrix with a `boolean[][] exists` matrix. **Never treat weight `0` as "no edge"** if zero-weight edges are valid.
- For negative weights, shortest-path algorithms like Dijkstra also impose their own preconditions; changing graph representation alone does not fix algorithmic correctness.

Weighted adjacency list snippet (illustrative concept, not a standalone program):

```java
record Edge(int to, int weight) {}
List<List<Edge>> weightedAdj = new ArrayList<>();
// Each edge stores both destination vertex and weight, e.g. new Edge(2, 7).
```

### Parallel edges (multigraphs)

If **two distinct edges** connect `u` to `v`, a `boolean[u][v]` matrix only records "at least one edge," **losing edge multiplicity and individual edge identity**. You can store counts or edge lists inside matrix cells, though it is no longer a basic boolean matrix. Adjacency lists naturally store multiple neighbor entries along with edge IDs if needed.

### Self-loops

An edge `u → u` sets `matrix[u][u] = true`. In standard undirected graph theory, a self-loop contributes **`2` to vertex degree**; a single `u` entry inside `u`'s adjacency list does not automatically reflect that factor of two. Lock down conventions when computing degrees or counting edges. The Java example below **explicitly forbids self-loops and duplicate edges** to model a clean simple undirected graph.

## 7. Choosing a structure by dominant operation

| Scenario | Reasonable starting choice | Reason |
| --- | --- | --- |
| Large transport network, each node connects to few others | Adjacency list | Few edges, fast neighbor iteration, avoids `V²` cells |
| BFS/DFS, connected components on sparse graphs | Adjacency list | Traverses existing edges in `O(V + E)` |
| Dense graph with frequent `u–v` edge checks | Adjacency matrix | Direct `O(1)` pair lookup |
| Small/fixed vertex count, all-pairs algorithms | Adjacency matrix | Clean representation for pairwise relations and matrix algorithms |
| Frequent vertex additions/deletions or unknown `V` | Adjacency list / ID-indexed map | Avoids reallocating a `V × V` matrix as `V` grows |
| Weighted multigraph needing distinct edge identities | List of edge objects | Preserves each edge's ID and weight |
| Need both fast edge checks and fast neighbor traversal | Adjacency list backed by hash sets or hybrid structure | Trades extra memory to satisfy both operations |

**Decision workflow:** (1) clarify directedness, weights, self-loops, and parallel edges; (2) estimate `V` and `E`; (3) identify whether the hottest operation is **enumerating neighbors** or **querying a vertex pair**; (4) check vertex/edge mutations and RAM limits; (5) select and benchmark at scale if needed.

## 8. Complete Java 17+ example: one graph, two representations

The program stores **the same 5 vertices and 4 edges** in both an adjacency list and an adjacency matrix, then runs **BFS from vertex 0**. Both classes use only JDK standard library classes; duplicate edges are ignored and self-loops are rejected. To make BFS order predictable in the demo, edges are inserted in the given order; the adjacency list preserves insertion order, while the matrix scans vertices in ascending index order.

Save as **`GraphRepresentations.java`**:

```java
import java.util.ArrayDeque;
import java.util.ArrayList;
import java.util.List;

public class GraphRepresentations {
    static final class ListGraph {
        private final List<List<Integer>> neighbors;

        ListGraph(int vertices) {
            if (vertices < 0) {
                throw new IllegalArgumentException("vertices must be >= 0");
            }
            neighbors = new ArrayList<>(vertices);
            for (int u = 0; u < vertices; u++) {
                neighbors.add(new ArrayList<>());
            }
        }

        private void checkVertex(int v) {
            if (v < 0 || v >= neighbors.size()) {
                throw new IndexOutOfBoundsException("vertex " + v);
            }
        }

        void addUndirectedEdge(int u, int v) {
            checkVertex(u);
            checkVertex(v);
            if (u == v) {
                throw new IllegalArgumentException("self-loop is not allowed");
            }
            if (!neighbors.get(u).contains(v)) {
                neighbors.get(u).add(v);
                neighbors.get(v).add(u);
            }
        }

        boolean hasEdge(int u, int v) {
            checkVertex(u);
            checkVertex(v);
            return neighbors.get(u).contains(v);
        }

        List<Integer> bfs(int start) {
            checkVertex(start);
            boolean[] seen = new boolean[neighbors.size()];
            ArrayDeque<Integer> queue = new ArrayDeque<>();
            List<Integer> order = new ArrayList<>();
            seen[start] = true;
            queue.add(start);

            while (!queue.isEmpty()) {
                int u = queue.remove();
                order.add(u);
                for (int v : neighbors.get(u)) {
                    if (!seen[v]) {
                        seen[v] = true;
                        queue.add(v);
                    }
                }
            }
            return order;
        }

        String describe() {
            return neighbors.toString();
        }
    }

    static final class MatrixGraph {
        private final boolean[][] connected;

        MatrixGraph(int vertices) {
            if (vertices < 0) {
                throw new IllegalArgumentException("vertices must be >= 0");
            }
            connected = new boolean[vertices][vertices];
        }

        private void checkVertex(int v) {
            if (v < 0 || v >= connected.length) {
                throw new IndexOutOfBoundsException("vertex " + v);
            }
        }

        void addUndirectedEdge(int u, int v) {
            checkVertex(u);
            checkVertex(v);
            if (u == v) {
                throw new IllegalArgumentException("self-loop is not allowed");
            }
            connected[u][v] = true;
            connected[v][u] = true;
        }

        boolean hasEdge(int u, int v) {
            checkVertex(u);
            checkVertex(v);
            return connected[u][v];
        }

        List<Integer> bfs(int start) {
            checkVertex(start);
            boolean[] seen = new boolean[connected.length];
            ArrayDeque<Integer> queue = new ArrayDeque<>();
            List<Integer> order = new ArrayList<>();
            seen[start] = true;
            queue.add(start);

            while (!queue.isEmpty()) {
                int u = queue.remove();
                order.add(u);
                for (int v = 0; v < connected.length; v++) {
                    if (connected[u][v] && !seen[v]) {
                        seen[v] = true;
                        queue.add(v);
                    }
                }
            }
            return order;
        }
    }

    public static void main(String[] args) {
        int vertices = 5;
        int[][] edges = {
            {0, 1}, {0, 2}, {1, 3}, {2, 3}
        };

        ListGraph list = new ListGraph(vertices);
        MatrixGraph matrix = new MatrixGraph(vertices);
        for (int[] edge : edges) {
            list.addUndirectedEdge(edge[0], edge[1]);
            matrix.addUndirectedEdge(edge[0], edge[1]);
        }

        System.out.println("Vertices: " + vertices);
        System.out.println("Edges: " + edges.length);
        System.out.println("Adjacency list: " + list.describe());
        System.out.println("List has 0-2: " + list.hasEdge(0, 2));
        System.out.println("Matrix has 0-2: " + matrix.hasEdge(0, 2));
        System.out.println("List has 0-4: " + list.hasEdge(0, 4));
        System.out.println("BFS list from 0: " + list.bfs(0));
        System.out.println("BFS matrix from 0: " + matrix.bfs(0));
        System.out.println("Isolated vertex 4: "
                + !matrix.hasEdge(0, 4));
    }
}
```

Compile and run:

```bash
javac GraphRepresentations.java
java GraphRepresentations
```

Program stdout:

```text
Vertices: 5
Edges: 4
Adjacency list: [[1, 2], [0, 3], [0, 3], [1, 2], []]
List has 0-2: true
Matrix has 0-2: true
List has 0-4: false
BFS list from 0: [0, 1, 2, 3]
BFS matrix from 0: [0, 1, 2, 3]
Isolated vertex 4: true
```

**Reading the output:**

- The adjacency list prints as an array of neighbor lists; index `4` is empty.
- `hasEdge(0, 2)` returns `true` for both; `hasEdge(0, 4)` returns `false`.
- BFS marks `seen` **when enqueueing**, avoiding duplicate queue entries.
- Both BFS runs return `[0, 1, 2, 3]`; `4` is absent because it is unreachable from `0`. To traverse an **entire disconnected graph**, launch BFS/DFS from every unvisited vertex.
- BFS visit order is **not unique**: it depends on neighbor iteration order. This demo arranges edges so both yield the same sequence, yet the two structures can emit different BFS orders while both remaining valid for shortest edge-count distances.
- The last print line checks only edge `0–4` given this demo's topology. To verify whether **a vertex is truly isolated in an arbitrary graph**, check all neighbors/edges incident to that vertex, not just a single pair.

**Why do their BFS costs differ?** In `ListGraph.bfs`, `for (int v : neighbors.get(u))` iterates only over actual neighbors, totaling `O(V + E)` across the graph. In `MatrixGraph.bfs`, `for (int v = 0; v < connected.length; v++)` scans all `V` columns for each visited vertex, taking `O(V²)` worst-case. Both find the identical reachable set while doing different amounts of work.

### Checking boundary cases

For a **0-vertex** graph, both constructors build a valid empty structure; calling `bfs(0)` or `hasEdge(0, 0)` throws `IndexOutOfBoundsException` since vertex `0` does not exist. For a **1-vertex** graph, BFS from `0` returns `[0]` with no edges. Both classes reject negative indices, indices `≥ V`, and self-loops; the adjacency list skips duplicate edges via `contains`, while the matrix overwrites `true`, preventing parallel edges in both.

### Complexity note on the code itself

`ListGraph.addUndirectedEdge` calls `contains(v)` to reject duplicates, so adding one edge can take `O(deg(u))`. Appending blindly without checking lowers amortized insertion cost, requiring duplicate prevention or handling elsewhere. `MatrixGraph.addUndirectedEdge` writes two cells in `O(1)`.

## 9. Common pitfalls

1. **Forgetting the reverse direction in undirected graphs:** putting `v` in `u`'s list or setting `matrix[u][v]` alone breaks representation consistency.
2. **Assuming matrices are always faster:** single-edge checks are `O(1)`, yet scanning neighbors or running BFS on sparse graphs performs far more work.
3. **Omitting isolated vertices in adjacency lists:** creating lists only when edges appear loses vertex count and breaks traversals.
4. **Confusing adjacency entry count with undirected edge count:** in simple undirected graphs without self-loops, total entries equal `2E`.
5. **Failing to prevent duplicate edges:** repeated `List<Integer>` insertions create duplicate neighbor entries, skewing degree, edge count, and traversals.
6. **Treating weight `0` as "no edge" in a weighted matrix:** when zero-weight edges are valid, use a distinct sentinel or a separate `exists` table.
7. **Equating "adjacency list" with `LinkedList`:** an adjacency list just assigns each vertex a neighbor collection; that collection can be `ArrayList`, `HashSet`, an array, or another structure.
8. **Forgetting single-source BFS/DFS misses disconnected components:** covering all components requires looping over unvisited vertices.
9. **Comparing Big-O while ignoring concrete containers:** "`O(1)` edge check in an adjacency list" only holds in expectation with a hash set per vertex; with `ArrayList.contains`, it is `O(deg(u))`.
10. **Changing storage without updating the traversal loop:** list-based BFS iterates neighbors; matrix-based BFS scans row cells.

## 10. Self-check

**Question 1.** Given `V = 10,000` vertices and `E = 9,999` edges forming a tree, which of the two basic representations should you prefer for BFS?

**Answer:** Adjacency list, because storage and BFS are `O(V + E)`, whereas a matrix uses `O(V²)` cells and scans `O(V)` columns per visited vertex.

**Question 2.** You must answer millions of "is there an edge from `u` to `v`?" queries on a dense graph with a small, fixed vertex count. How does a matrix help?

**Answer:** Direct `matrix[u][v]` lookup runs in `O(1)` per query at the cost of `O(V²)` memory. With heavy pair queries and small `V`, this trade-off pays off.

**Question 3.** An undirected graph has edges `{0, 1}` and `{1, 2}`. What should its adjacency list store?

**Answer:** `0: [1]`, `1: [0, 2]`, `2: [1]`. Four total neighbor entries corresponding to `2E` for `E = 2`.

**Question 4.** A directed graph has only edge `(2, 3)`. Which matrix entry must be `true`?

**Answer:** `matrix[2][3]`; `matrix[3][2]` must remain `false` since there is no reverse edge.

**Question 5.** A graph has an edge `(u, v)` of weight `0`. Why shouldn't `weight[u][v] == 0` mean "no edge"?

**Answer:** It makes a valid weight-`0` edge indistinguishable from a missing edge. Use `exists[][]` or a sentinel outside valid weights.

**Question 6.** Why might the two BFS methods in our demo produce different traversal orders while both being correct?

**Answer:** BFS visits neighbors in the order exposed by the representation. An adjacency list may follow insertion order while a matrix scans columns in ascending order; both visit all reachable vertices and preserve shortest edge-count distances in unweighted graphs.

## Takeaway

An **adjacency list** prioritizes storing and traversing **existing edges**: `O(V + E)` memory, ideal for sparse graphs and BFS/DFS. An **adjacency matrix** prioritizes **pairwise edge lookups**: `O(1)` cell access at the cost of `O(V²)` space and `O(V)` neighbor scans. Choose based on **`V`, `E`, graph type, dominant operations, update patterns, and memory budget**, while preserving edge semantics, direction, and weights.
