# Low-Link Values in Finding Articulation Points and Bridges

## 1. Two Critical Element Types in Graph Structure

In an **undirected graph**, certain vertices and edges play a special structural role in connectivity. Removing them can split components apart:

- An **articulation point (cut vertex)** is a **vertex** whose removal along with all incident edges **increases the number of connected components**.
- A **bridge (cut edge)** is a **specific edge** whose removal alone **increases the number of connected components**.

Example of a simple path:

~~~text
0 -- 1 -- 2 -- 3
~~~

Vertices 1 and 2 are articulation points: deleting vertex 1 splits the remainder into {0} and {2,3}; similarly for vertex 2. All three edges are bridges: deleting any one edge splits the path into two components.

Conversely, on a cycle:

~~~text
0 -- 1
|    |
3 -- 2
~~~

No vertex is an articulation point and no edge is a bridge. Deleting any cycle edge leaves an alternate path around the cycle; deleting any vertex leaves the remaining three vertices connected along a path.

**Low-link values** combined with DFS discovery times find **all articulation points and bridges in just O(V+E)**, instead of deleting each vertex/edge one by one and repeatedly rechecking connectivity.

In this lesson:
- V is the number of vertices, and E is the number of **undirected edges with distinct IDs**.
- Vertices are numbered **0 through V−1**.
- The graph may be **disconnected**.
- **Parallel edges** between two vertices and **self-loops** (an edge joining a vertex to itself) may exist.
- Articulation points and bridges follow the **undirected connectivity definition**; do not apply these formulas directly to directed graphs.

## 2. Why Does DFS Reveal Where Connectivity Can Break?

**Depth-first search (DFS)** picks a root vertex, explores deeply into unvisited vertices, and backtracks. Vertex discoveries form a **DFS tree** within each connected component; if the graph is disconnected, the collection of trees forms a **DFS forest**.

Two edge types play key roles:
1. **Tree edge**: first brings an unvisited vertex v into DFS from u; u is the parent of v.
2. **Back edge**: an edge encountered during DFS pointing back to a **previously discovered ancestor** in the DFS tree.

In an undirected graph, when traversing DFS vertices and skipping only the exact tree edge back to the parent, remaining edges to already-visited vertices can be handled using that vertex's discovery time. In undirected DFS, there are no cross edges between two completely separate branches under standard classification; any edge to an already-visited vertex lies within an ancestor–descendant relationship (self-loops are a special case that does not affect the bound).

A back edge from **v's subtree** to an ancestor of u means: even if the tree edge from u down to v is deleted, subtree v still has an **alternate path** back up above u.

If subtree v has **no alternate connection** reaching u or an ancestor of u, then tree edge (u,v) is a **bridge**.

If subtree v **cannot reach any ancestor strictly above u**, deleting vertex u disconnects subtree v from the side containing u's parent, making u a candidate **articulation point**.

To answer these questions in O(1) after finishing DFS on a branch, we use **`tin`** and **`low`**.

## 3. The Two Values `tin[u]` and `low[u]`

### 3.1. Discovery Time `tin[u]`

Each time DFS visits a vertex u for the first time, increment a timer and store:

\[
tin[u]=\text{the discovery timestamp of }u\text{ in DFS}.
\]

Counting can start at 0. Over a full DFS forest traversal, different vertices receive distinct `tin` values.

**`tin` is not a shortest distance.** It merely reflects **DFS order**; changing the order of edges in adjacency lists can change `tin` values, while the set of articulation points and bridges remains invariant.

### 3.2. Definition of `low[u]`

The value:

\[
low[u]=\text{smallest }tin\text{ of a vertex reachable from }u
\]

along paths allowed to:
1. Descend **0 or more DFS tree edges** within the subtree rooted at u;
2. And then use **at most one back edge** from a vertex in that subtree to an ancestor (or discovered vertex itself).

Put simply: **what is the earliest DFS timestamp that u's subtree can "climb back up to" without traversing the tree edge connecting u to its parent?**

Vertex u itself is always reachable from u via the empty path, so initially:

\[
low[u]=tin[u].
\]

During DFS, `low[u]` is lowered whenever a back edge to an earlier ancestor is found, or when a child subtree can reach an earlier ancestor.

### 3.3. Update Formulas

Upon entering u:

\[
tin[u]=low[u]=timer,\qquad timer\leftarrow timer+1.
\]

Inspect each undirected edge with ID `e` from u to v:

- If `e` is the **exact tree edge that brought DFS from parent to u**, skip `e` in the reverse direction; this is not an alternate path.
- If v **has already been visited** via another edge, update:

\[
\boxed{low[u]=\min(low[u],tin[v]).}
\]

- If v **is unvisited**, `(u,v)` is a tree edge. After finishing `DFS(v)`, update:

\[
\boxed{low[u]=\min(low[u],low[v]).}
\]

**Keep these two lines distinct:**
- For an **already-visited vertex** reached by a non-parent edge, use **`tin[v]`**, never blindly `low[v]`.
- For a **new child** just finished by DFS, use **`low[v]`** to propagate the entire subtree's upward reach back to u.

Never lower `low[u]` by stepping back along **the parent tree edge itself**: that would make every tree edge appear to have an alternate path and miss every bridge.

### 3.4. Invariant of `low`

After `DFS(u)` finishes, `low[u]` is the minimum of:
- `tin[u]`;
- `tin` of visited vertices connected to u or vertices in u's subtree via valid back edges;
- `low` of all direct DFS children of u.

This invariant expresses articulation-point and bridge conditions as **a single comparison** between `low[v]` and `tin[u]` on each tree edge `(u,v)`.

## 4. Bridges: The Condition `low[v] > tin[u]`

Consider a tree edge from u down to **DFS child v**. Edge `(u,v)` is a **bridge** if and only if:

\[
\boxed{low[v]>tin[u].}
\]

**Why strict greater-than?**

- If `low[v]>tin[u]`, no back edge from v's subtree reaches **u or any ancestor of u**. The sole link between v's subtree and the rest of the connected component is tree edge `(u,v)`. Deleting it splits the two sides → **bridge**.
- If `low[v]≤tin[u]`, v's subtree has a path back to **u or an ancestor of u** via another edge. An alternate path bypasses `(u,v)`, so deleting it **does not** increase the component count → **not a bridge**.

**Example of `low[v]==tin[u]`:** tree edge `6--7` has a **second parallel edge** joining 6 and 7. When DFS moves from 6 to 7 along the first edge, the remaining parallel edge provides a path back to 6. Then `low[7]=tin[6]`; the **`>`** check is false, so neither `6--7` edge is a **bridge**.

Using **`>=`** for bridges would falsely classify an edge with a parallel or return path back to u itself as a bridge.

**Note:** the bridge comparison applies only to **DFS tree edges `(u,v)`**, after `dfs(v)` finishes computing `low[v]`. A non-tree back edge can never be a bridge because it forms a cycle with the tree path joining its endpoints.

## 5. Articulation Points: Different Rules for Root vs. Non-Root Vertices

### 5.1. Non-Root DFS Vertices

For a vertex u **that has a parent in the DFS tree**, u is an articulation point if there exists **at least one DFS child v** satisfying:

\[
\boxed{low[v]\ge tin[u].}
\]

Reason: once vertex u is removed, v's subtree has no back edge reaching **any ancestor strictly above u**. It may reach u when `low[v]==tin[u]`, yet **u itself has been deleted**, so that connection cannot save connectivity.

When u is not the root, the side containing u's parent still has vertices outside v's subtree. Therefore v's subtree disconnects from the parent side whenever `low[v]≥tin[u]`, increasing the component count.

Conversely, if **every child** satisfies `low[v]<tin[u]`, every child subtree has an alternate path to a proper ancestor of u. Even after deleting u, all child subtrees stay connected to the ancestor side, so the component does not split.

**Comparison distinction:**

| Conclusion | Condition on tree edge `(u,v)` |
|---|---|
| Edge `(u,v)` is a bridge | **`low[v] > tin[u]`** |
| Non-root `u` is an articulation point | **`low[v] >= tin[u]`** |

They differ only by equality, for a clear reason: **deleting an edge** leaves `u` intact so reaching `u` suffices; **deleting vertex `u`** destroys `u` itself, so reaching only `u` does not preserve connectivity.

### 5.2. DFS Root Vertex

A root `r` **has no parent and no ancestors above `r`**, so `low[child]≥tin[r]` cannot mark articulation points the same way. For a root, the exact condition is:

\[
\boxed{r\ \text{is an articulation point}\iff
r\text{ has at least two direct children in the DFS tree}.}
\]

Why? In an undirected graph, once DFS finishes exploring one child branch of the root, there is no edge from that subtree to another unvisited child subtree. If such an edge existed, DFS from the first branch would have discovered the second, so the second **would not be a direct child** of the root.

Hence two distinct direct child subtrees of the root connect solely through the root. Deleting the root separates them.

If the root has **0 children** (isolated vertex) or **1 child** in the DFS tree, deleting the root **does not increase** the number of connected components. For instance, the root of a cycle may have only one DFS child even when its degree is two or more.

**Count DFS children, not incident neighbors/edges.** A root with three incident edges does not necessarily have three DFS children, because those neighbors may all be discovered inside a single child branch.

### 5.3. Articulation Point Does Not Imply Incident Bridges

A vertex can be an articulation point even with **no incident bridges**. For example, two cycles sharing a single vertex u: deleting u separates the two halves, yet every edge in both cycles still lies on a cycle, so none is a bridge.

Conversely, an endpoint of a bridge might **not** be an articulation point, as in a graph with just two vertices `0--1`: that edge is a bridge, yet deleting either endpoint leaves one vertex, not **increasing** the number of components.

Therefore, never derive articulation points merely as endpoints of bridges, or vice versa.

## 6. Disconnected Graphs and Component-Count Definition

If the original graph has C connected components:
- Delete vertex u and count the new number of components C'. u is an articulation point **iff `C'>C`**.
- Delete edge e and count C'. e is a bridge **iff `C'>C`**.

This global definition does not require the initial graph to be connected.

**Running low-link:** iterate over all vertices:

~~~text
for u = 0 .. V-1:
    if tin[u] == -1:
        dfs(u, parentEdgeId=-1)
~~~

Each component gets its own root, so apply the **DFS root child-count rule** to every root in the DFS forest.

**Isolated vertices are not articulation points.** Deleting an isolated vertex actually decreases the component count by one, rather than increasing it.

**Empty graph:** has no articulation points or bridges. **Single-vertex graph:** has no articulation points. **Self-loop:** deleting it never increases component count; never a bridge.

## 7. Very Easy Bug: Graphs with Parallel Edges

### 7.1. Why Skipping Only "Parent Vertex" Is Not Enough

Many simple snippets write:

~~~java
if (v == parent) {
    continue;
}
~~~

This snippet is **only safe on simple graphs** with no parallel edges. If there are **two distinct edges** between u and its parent p, when u looks back at p:
- The first edge is the **tree edge** used to reach u, which must be skipped.
- The second edge is a **genuinely different edge**, providing an alternate path; it must be processed as a back edge to lower `low[u]` to `tin[p]`.

Skipping **all edges with `v==parent`** ignores the second edge too, leaving `low[u]` too high and falsely flagging `p--u` as a bridge.

### 7.2. Track Edge ID Instead of Only Parent Vertex ID

Assign each input undirected edge a **unique `edgeId`**. In the adjacency list, store two entries:
- `(u→v, edgeId)`
- `(v→u, same edgeId)`

When DFS moves from p to u via edge `e`, pass **`parentEdgeId=e`**. At u, skip **only that exact `edgeId`**, not every arc pointing to p:

~~~java
if (edge.id() == parentEdgeId) {
    continue;       // Skip only the tree edge back to parent
}
~~~

A parallel edge carries a different `edgeId`, so it is still inspected and lowers `low` properly. This is the **correct implementation for undirected multigraphs**.

**Two-vertex example with two parallel edges:**

~~~text
0 == 1     (two parallel edges 0--1)
~~~

`DFS(0)` walks edge `ID=0` to 1. At 1, it skips the arc with `ID=0`, yet sees the arc with `ID=1` to already-visited vertex 0, setting `low[1]=tin[0]`. Because `low[1]` is not greater than `tin[0]`, edge `ID=0` is not a bridge. Edge `ID=1` is not a bridge either. Deleting either edge still leaves the other connecting the two vertices.

### 7.3. Self-Loops and Duplicate Input Edges

A self-loop `u--u` has identical endpoints. In this undirected setup, it enters u's adjacency list twice with the same ID; when DFS encounters it, u is already visited and `min(low[u],tin[u])` does not change. A self-loop can never be a bridge.

**Duplicate edges in input are not necessarily data errors:** they may represent **independent parallel edges**. If a specification mandates a simple graph, deduplicate beforehand; if multigraphs are allowed, deduplicating alters the problem and can create false bridges. Always verify the graph contract.

## 8. Comprehensive Example: Cycles, Bridges, Multiedges, Self-Loop, Isolated Vertex

Consider an undirected graph with **10 vertices** (`0..9`) and edges entered in this order:

~~~text
(0,1), (1,2), (2,0),       // Cycle 0-1-2-0
(1,3),                     // Bridge linking left and middle clusters
(3,4), (4,5), (5,3),       // Cycle 3-4-5-3
(3,6),                     // Bridge to right cluster
(6,7), (6,7),              // TWO parallel edges
(7,8),                     // Bridge to leaf vertex 8
(5,5)                      // Self-loop at 5
// Vertex 9 isolated
~~~

Vertices 0,1,2 form one cycle; 3,4,5 form a second cycle. Both clusters link via `1--3`. To the right lie `3--6`, parallel edges `6==7`, and `7--8`. Vertex 9 has no neighbors.

Starting DFS from the smallest unvisited vertex, preserving **input edge order** in adjacency lists, with timestamps starting at 0, the DFS tree looks broadly like:

~~~text
0
└── 1
    ├── 2      (back edge 2--0)
    └── 3
        ├── 4
        │   └── 5   (back edge 5--3, self-loop 5--5)
        └── 6
            └── 7   (second parallel edge 7--6)
                └── 8

9 (root of isolated component)
~~~

### 8.1. Table of `tin` and `low`

Following the **exact traversal order above**, the results are:

| Vertex u | tin[u] | low[u] | Reason for low |
|---:|---:|---:|---|
| 0 | 0 | 0 | Root of main component |
| 1 | 1 | 0 | Subtree 2 reaches back to 0 |
| 2 | 2 | 0 | Back edge 2--0 |
| 3 | 3 | 3 | No path from cluster 3..8 back to 0/1 |
| 4 | 4 | 3 | Subtree 5 reaches back to 3 |
| 5 | 5 | 3 | Back edge 5--3 |
| 6 | 6 | 6 | Subtree 7 has parallel edge back to 6 |
| 7 | 7 | 6 | Second parallel edge 7--6 |
| 8 | 8 | 8 | Leaf, no back edge |
| 9 | 9 | 9 | Isolated root |

Summary:

~~~text
tin = [0, 1, 2, 3, 4, 5, 6, 7, 8, 9]
low = [0, 0, 0, 3, 3, 3, 6, 6, 8, 9]
~~~

**Note:** changing adjacency list order changes `tin` and potentially `low` values according to DFS numbering. The sets of articulation points and bridges must remain identical.

### 8.2. Checking the Bridges

Examine representative tree edges:
- **`1--3`:** `low[3]=3 > tin[1]=1` → **bridge**.
- **`3--6`:** `low[6]=6 > tin[3]=3` → **bridge**.
- **`7--8`:** `low[8]=8 > tin[7]=7` → **bridge**.
- **`6--7`:** `low[7]=6 == tin[6]=6` → **not a bridge**, due to the alternate parallel edge.
- **`0--1`:** `low[1]=0 == tin[0]=0` → not a bridge due to cycle `0-1-2-0`.
- **`3--4`:** `low[4]=3 == tin[3]=3` → not a bridge due to cycle `3-4-5-3`.

Set of **bridges** (written with ascending endpoints):

~~~text
[1-3, 3-6, 7-8]
~~~

### 8.3. Checking the Articulation Points

- **`u=1`:** child `v=3` has `low[3]=3≥tin[1]=1` → **articulation point**. Deleting 1 separates {0,2} from {3..8}.
- **`u=3`:** child `v=6` has `low[6]=6≥tin[3]=3`; also subtree 4 only reaches back to 3 → **articulation point**.
- **`u=6`:** child `v=7` has `low[7]=6==tin[6]=6`. **6 is still an articulation point** even though edge `6--7` is **not a bridge**. Deleting 6 completely cuts `{7,8}` off from `{0..5}`.
- **`u=7`:** child `v=8` has `low[8]=8≥tin[7]=7` → **articulation point**.
- **`u=0`:** DFS root has only **one** direct child (vertex 1), so it is not an articulation point, even though 0 has two neighbors 1 and 2.
- **`u=9`:** isolated root with zero DFS children, so not an articulation point.

Set of **articulation points**:

~~~text
[1, 3, 6, 7]
~~~

**Key takeaway from the example:** `low[7]==tin[6]` marks **an articulation point at 6** while **not marking a bridge on `6--7`**. This is the shortest example for remembering **`>=`** versus **`>`**.

## 9. Complete Java 17+ Program Supporting Multiedges and Multiple Components

The program below:
- Reads an edge array, assigning **IDs by array position**.
- Builds undirected adjacency lists with two entries sharing the same `edgeId`.
- Runs DFS from every unvisited vertex to handle **disconnected graphs**.
- Computes `tin[u]` and `low[u]`, marking articulation points and recording bridges.
- Applies the **separate rule for DFS roots**.
- Returns articulation points in ascending order and bridges normalized with ascending endpoints and **sorted** for deterministic output.
- Demonstrates cycles, stars, parallel edges, single edges, self-loops, and an empty graph.

Save as **`LowLinkArticulationBridgeDemo.java`**:

~~~java
import java.util.ArrayList;
import java.util.Arrays;
import java.util.Comparator;
import java.util.List;

public final class LowLinkArticulationBridgeDemo {
    private LowLinkArticulationBridgeDemo() {
    }

    record Edge(int to, int id) {
    }

    record Bridge(int a, int b) {
    }

    public record Result(
            List<Integer> articulationPoints,
            List<String> bridges,
            int[] tin,
            int[] low) {
    }

    private static final class Solver {
        private final List<List<Edge>> graph;
        private final int[] tin;
        private final int[] low;
        private final boolean[] isCut;
        private final List<Bridge> bridgeList = new ArrayList<>();
        private int timer = 0;

        Solver(int n, int[][] edges) {
            if (n < 0 || edges == null) {
                throw new IllegalArgumentException("Invalid graph");
            }

            graph = new ArrayList<>();
            for (int i = 0; i < n; i++) {
                graph.add(new ArrayList<>());
            }

            for (int id = 0; id < edges.length; id++) {
                int[] edge = edges[id];
                if (edge == null || edge.length != 2) {
                    throw new IllegalArgumentException("Invalid edge");
                }

                int u = edge[0];
                int v = edge[1];
                if (u < 0 || u >= n || v < 0 || v >= n) {
                    throw new IllegalArgumentException(
                            "Vertex out of range");
                }

                // Both arcs of the same undirected edge share the same ID.
                graph.get(u).add(new Edge(v, id));
                graph.get(v).add(new Edge(u, id));
            }

            tin = new int[n];
            low = new int[n];
            isCut = new boolean[n];
            Arrays.fill(tin, -1);
        }

        private void dfs(int u, int parentEdgeId) {
            tin[u] = low[u] = timer++;
            int childCount = 0;

            for (Edge edge : graph.get(u)) {
                int v = edge.to();

                // Skip ONLY the tree edge to parent, NOT
                // all parallel edges to the same parent vertex.
                if (edge.id() == parentEdgeId) {
                    continue;
                }

                if (tin[v] != -1) {
                    // Edge to an already-seen vertex: use tin[v].
                    low[u] = Math.min(low[u], tin[v]);
                } else {
                    // Tree edge: DFS into a new child.
                    childCount++;
                    dfs(v, edge.id());

                    low[u] = Math.min(low[u], low[v]);

                    // Articulation point rule for non-root u.
                    if (parentEdgeId != -1
                            && low[v] >= tin[u]) {
                        isCut[u] = true;
                    }

                    // Bridge rule: STRICT > comparison.
                    if (low[v] > tin[u]) {
                        bridgeList.add(new Bridge(
                                Math.min(u, v),
                                Math.max(u, v)));
                    }
                }
            }

            // DFS root: articulation point iff more than one DFS child.
            if (parentEdgeId == -1 && childCount > 1) {
                isCut[u] = true;
            }
        }

        Result run() {
            for (int u = 0; u < graph.size(); u++) {
                if (tin[u] == -1) {
                    dfs(u, -1);
                }
            }

            List<Integer> points = new ArrayList<>();
            for (int u = 0; u < isCut.length; u++) {
                if (isCut[u]) {
                    points.add(u);
                }
            }

            bridgeList.sort(
                    Comparator.comparingInt(Bridge::a)
                            .thenComparingInt(Bridge::b));

            List<String> bridges = new ArrayList<>();
            for (Bridge bridge : bridgeList) {
                bridges.add(bridge.a() + "-" + bridge.b());
            }

            return new Result(
                    List.copyOf(points),
                    List.copyOf(bridges),
                    tin.clone(),
                    low.clone());
        }
    }

    public static Result analyze(int vertexCount, int[][] edges) {
        return new Solver(vertexCount, edges).run();
    }

    private static void show(String label, Result result) {
        System.out.println(label
                + ": articulation=" + result.articulationPoints()
                + ", bridges=" + result.bridges());
    }

    public static void main(String[] args) {
        int[][] mainEdges = {
                {0, 1}, {1, 2}, {2, 0},
                {1, 3},
                {3, 4}, {4, 5}, {5, 3},
                {3, 6},
                {6, 7}, {6, 7},
                {7, 8},
                {5, 5}
        };

        Result main = analyze(10, mainEdges);
        System.out.println("Main articulation: "
                + main.articulationPoints());
        System.out.println("Main bridges: " + main.bridges());
        System.out.println("Main tin: "
                + Arrays.toString(main.tin()));
        System.out.println("Main low: "
                + Arrays.toString(main.low()));

        show("Star", analyze(4, new int[][] {
                {0, 1}, {0, 2}, {0, 3}
        }));

        show("Cycle", analyze(4, new int[][] {
                {0, 1}, {1, 2}, {2, 3}, {3, 0}
        }));

        show("Parallel edges", analyze(2, new int[][] {
                {0, 1}, {0, 1}
        }));

        show("Single edge", analyze(2, new int[][] {
                {0, 1}
        }));

        show("Only self-loop", analyze(1, new int[][] {
                {0, 0}
        }));

        show("Empty graph", analyze(0, new int[][] {}));
    }
}
~~~

### 9.1. Compiling and Running

Use **JDK 17 or later**:

~~~bash
javac -encoding UTF-8 LowLinkArticulationBridgeDemo.java
java LowLinkArticulationBridgeDemo
~~~

**Exact expected stdout with the edge order in the code:**

~~~text
Main articulation: [1, 3, 6, 7]
Main bridges: [1-3, 3-6, 7-8]
Main tin: [0, 1, 2, 3, 4, 5, 6, 7, 8, 9]
Main low: [0, 0, 0, 3, 3, 3, 6, 6, 8, 9]
Star: articulation=[0], bridges=[0-1, 0-2, 0-3]
Cycle: articulation=[], bridges=[]
Parallel edges: articulation=[], bridges=[]
Single edge: articulation=[], bridges=[0-1]
Only self-loop: articulation=[], bridges=[]
Empty graph: articulation=[], bridges=[]
~~~

### 9.2. Explaining Each Printed Case

**Main:** has two cycles protecting internal edges, three bridges `[1-3,3-6,7-8]`, four articulation points `[1,3,6,7]`; two parallel `6--7` edges prevent a bridge there; vertex 9 is isolated.

**Star:** edges `0--1`, `0--2`, `0--3` form three direct branches from root 0. Removing 0 separates the three leaves; 0 is an articulation point. Every edge is a bridge.

**Cycle:** four edges close a cycle, so deleting any edge or vertex never disconnects the remainder; no bridges or articulation points.

**Parallel edges:** two independent edges connect 0 and 1. Deleting one leaves the other, so no bridge and no articulation points.

**Single edge:** edge `0--1` is a bridge, yet deleting either endpoint leaves one vertex and does not increase components, so no articulation points exist.

**Only self-loop:** edge `0--0` does not connect distinct vertices; deleting it does not affect component count. A lone vertex is also not an articulation point.

**Empty graph:** no vertices or edges, so both sets are empty.

### 9.3. Engineering Choices in Java

- **Independent edge IDs** are the key to handling parallel edges properly. Both arcs of one undirected edge share an ID; parallel edges get **distinct IDs**.
- Set `tin[u]=low[u]=timer++` on first discovery, using sentinel `tin=-1` for unvisited vertices. Never use `low=-1` as the unvisited sentinel.
- Use **`tin[v]`** for edges to already-seen vertices; use **`low[v]`** after descending into a DFS child.
- Mark articulation points for **non-root vertices** during child updates. Only after inspecting all children, apply the root rule **`childCount>1`**.
- Bridges are normalized with `Math.min/Math.max` endpoints and sorted so DFS traversal direction does not affect printing.
- Never mutates the input edge array. `Result` clones `tin/low` via `clone()`; note that **arrays inside a record can still be mutated via the getter reference** if a caller intentionally mutates them. If a production API needs deep immutability, return defensive copies on every access.
- Rejects negative `n`, null edge array, wrong edge length, or vertex IDs outside `[0,n)`. Parallel edges and self-loops **are permitted**.
- Recursive DFS uses up to O(V) call stack depth. On very deep graphs (long paths), Java may throw `StackOverflowError`; for large `V`, switch to **iterative DFS with explicit state frames** while preserving the exact timing of `low` updates after child returns.

## 10. Correctness Proof of the Low-Link Algorithm

### 10.1. Correctness of `low` After `DFS(u)`

Consider the DFS tree from u. Upon entering u, only the empty path is known, so `low[u]=tin[u]`.

For each edge other than the parent tree edge:
- If it goes to an already-discovered vertex, `tin[v]` is a candidate ancestor timestamp reachable by a valid back edge. Updating `min` with `tin[v]` never misses a shorter return path.
- If it goes to an undiscovered vertex v, `DFS(v)` explores v's entire subtree before returning. By inductive hypothesis, `low[v]` holds the earliest timestamp v's subtree can reach back to. Combining tree edge `u→v` with that path yields a valid walk from u's subtree, so updating `min` with `low[v]` is valid.

No unexamined edges remain in u's adjacency list or subtree after `dfs(u)` finishes. Thus `low[u]` equals the earliest reachable timestamp by definition. This argument applies to every tree in the DFS forest and holds with parallel edges because only **the exact parent tree edge** is skipped.

### 10.2. Correctness of Bridge Detection

Consider tree edge `e=(u,v)`. If `low[v]>tin[u]`, any path escaping v's subtree via another edge would require a back edge to u or an ancestor of u, pulling `low[v]` down to at most `tin[u]`; no such path exists, so `e` is the sole connection and deleting `e` splits the component.

Conversely, if `low[v]≤tin[u]`, a path exists from v's subtree via another edge back to u or an ancestor, forming an alternate route avoiding `e`. Deleting `e` does not disconnect the two sides. Any non-tree edge lies on a cycle with tree edges, so it can never be a bridge.

Thus **`low[v]>tin[u]`** accurately detects all and only bridges.

### 10.3. Correctness of Non-Root Articulation Points

For u with a parent, if some child v satisfies `low[v]≥tin[u]`, v's subtree has no path to any ancestor of u **that bypasses u**. Deleting u separates v's subtree from at least the side containing u's parent, increasing component count, so u is an articulation point.

If every child v satisfies `low[v]<tin[u]`, every child subtree has an alternate path up to a proper ancestor of u. Deleting u leaves all child subtrees connected to the ancestor portion via those alternate paths; nothing becomes isolated by deleting u. Hence u is not an articulation point.

### 10.4. Correctness of Root Articulation Points

A root `r` has no parent side, so the non-root condition does not apply. If the root has two or more DFS children, those child subtrees have no edge joining them in the undirected graph that avoids `r`; otherwise DFS from the first child would have reached the other. Deleting `r` places them in separate components.

If the root has at most one DFS child, deleting `r` cannot split the original component into two non-empty parts. Clearly an isolated root is not an articulation point either. Hence **direct DFS child count > 1** is the exact criterion.

### 10.5. No Connected Component Is Missed

The outer loop launches DFS from every vertex with `tin=-1`; each run processes an entire connected component. Every vertex and edge is therefore examined. Bridge and articulation conditions depend only on connectivity within that edge/vertex's own component, accurately reflecting global component-count increases upon deletion.

**Conclusion:** the algorithm returns the exact sets of articulation points and bridges of an undirected graph under the component-count-increase definition.

## 11. Complexity Analysis

For V vertices and E undirected edges:
- Building adjacency lists: O(V+E) time and memory. Each undirected edge creates **two entries**; for a self-loop, both entries sit in the same list.
- Each vertex is visited by DFS **once**, since `tin[u]` is set upon first discovery.
- Each adjacency entry is inspected at most once in its corresponding DFS call. Total entries equal 2E.
- Each `tin/low` update and articulation/bridge check takes O(1).

Therefore the **structural detection phase** takes:

\[
\boxed{O(V+E)\ \text{time},\quad O(V+E)\ \text{total space}.}
\]

Auxiliary memory for `tin`, `low`, `isCut`, `timer`, and the recursion stack is O(V). The articulation list holds at most V vertices and bridges hold at most E edges.

**Detail regarding the Java version:** the code **sorts the bridge list before printing**. With B bridges, sorting adds O(B log B) time. Hence the full Java method as written runs in:

\[
O(V+E+B\log B),
\]

where `B≤E`. This is **ordered output formatting cost**, not core Tarjan low-link cost. If sorted bridge output is not needed, keeping discovery order maintains O(V+E) for detection and collection combined.

Worst-case recursive DFS stack memory is O(V) when the DFS tree is a long path. On large graphs, call stack limits can matter more than array memory.

## 12. Slow Brute-Force Deletion Oracle: A Reliable Reference

When implementing low-link yourself, the best independent verification is **brute-forcing component counts** on small inputs.

First compute:

\[
C_0=\text{number of connected components in the original graph}.
\]

For each vertex u:
1. Temporarily remove u and all edges incident to u.
2. Run standard BFS/DFS to count components on the remaining vertices, denoted `C_u`.
3. If `C_u>C_0`, u is an articulation point.

For each **edge by ID `e`**:
1. Temporarily remove **only edge ID `e`** (do not remove parallel edges sharing its endpoints).
2. Count components `C_e`.
3. If `C_e>C_0`, `e` is a bridge.

Pseudocode:

~~~text
base = countComponents(G)

for vertex u:
    if countComponents(G without vertex u) > base:
        articulation.add(u)

for edgeId e:
    if countComponents(G without edgeId e) > base:
        bridges.add(e)
~~~

In multigraphs, delete **by edge ID**, never by endpoint pair. Deleting both `6--7` edges simultaneously breaks connectivity and falsely labels each individual edge as a bridge.

This brute-force oracle runs repeated BFS/DFS passes in roughly **O((V+E)(V+E))** in a simple rebuild/traverse implementation; unsuitable for large inputs, yet excellent for **testing**.

### Cross-Checking Sample Cases

| Sample graph | Articulation points | Bridges |
|---|---|---|
| Main graph V=10 | [1,3,6,7] | [1-3,3-6,7-8] |
| Star 0--{1,2,3} | [0] | [0-1,0-2,0-3] |
| Cycle 0--1--2--3--0 | [] | [] |
| Two parallel edges 0==1 | [] | [] |
| Single edge 0--1 | [] | [0-1] |
| One vertex with self-loop | [] | [] |
| Empty graph | [] | [] |

Low-link outputs in Section 9 match vertex/edge deletion counts across all of these cases.

### Randomized Testing on Small `n`

For say `V≤7`, randomly generate edges, including:
- Multiple connected components.
- Self-loops and parallel edges.
- Trees, cycles, and near-complete graphs.

Run both low-link and brute force on each graph, comparing the **vertex sets** and reported **edge IDs** (or normalized bridge endpoints when parallel bridges are absent). Also verify:
- Every reported bridge actually exists in the input.
- Every articulation point lies in `[0,V)`.
- Reordering input edges **never changes the articulation/bridge sets**, even though `tin` and `low` change.

This reference oracle catches `>` / `>=` bugs, root handling errors, and parallel-edge skipping mistakes without guessing from a handful of traces.

## 13. Common Mistakes

1. **Equating `tin[u]` and `low[u]`.** `tin` is discovery time; `low` aggregates upward return paths from the entire subtree.
2. **Setting `low[u]` blindly to the minimum `tin` of all neighbors.** You must distinguish tree edges, visited edges, and skip only the parent tree edge.
3. **Using `low[v]` instead of `tin[v]` when encountering an already-visited `v`.** The standard back-edge rule uses **`tin[v]`**, whereas `low[v]` propagates upward after a new child's DFS finishes.
4. **Forgetting to update `low[u]` after `DFS(v)`.** Loses back-edge information from descendants and reports false bridges.
5. **Skipping all edges to parent via `v==parent` in a multigraph.** Misses parallel alternate paths and reports false bridges.
6. **Using `>=` to detect bridges.** When `low[v]==tin[u]`, an alternate path back to `u` exists, so the edge is not a bridge.
7. **Using `>` instead of `>=` for non-root articulation points.** Misses cases where `low[v]==tin[u]` yet removing `u` still disconnects the subtree.
8. **Applying the non-root articulation formula to the root.** A root with one DFS child gets falsely marked.
9. **Counting the root's degree instead of its direct DFS children.** A cycle root has multiple neighbors yet only one DFS child.
10. **Running DFS only from vertex 0.** Misses other components and their bridges/articulation points.
11. **Treating an isolated vertex as an articulation point.** Removing an isolated vertex decreases component count rather than increasing it.
12. **Assuming every bridge endpoint is an articulation point.** A single isolated edge is a bridge whose endpoints are not articulation points by definition.
13. **Assuming every edge incident to an articulation point is a bridge.** Two cycles meeting at one vertex create an articulation point with zero bridges inside the cycles.
14. **Using this undirected low-link algorithm on directed graphs.** Strong articulation points / strong bridges / SCCs require different definitions and algorithms.
15. **Mixing up low-link for bridges/articulation points with low-link in Tarjan SCC.** Directed SCCs need `onStack` and a component stack; sharing the name `low` does not mean identical rules.
16. **Forgetting parallel edges are independent edges.** Deleting one edge must not accidentally delete duplicate-endpoint edges.
17. **Counting a self-loop as a bridge.** A self-loop never connects distinct vertices.
18. **Not fixing adjacency order when comparing `tin/low` to stdout.** Reordering edges alters DFS timestamps.
19. **Storing state in globals and re-running without resetting.** Old `tin/low`/bridges leak into new runs.
20. **Wrong unvisited sentinel.** Java `int[]` defaults to 0; starting `timer` at 0 and checking `tin==0` fails to distinguish unvisited vertices from the first discovered vertex.
21. **Treating array fields in a Java record as deeply immutable.** Records do not freeze contents of `int[]`.
22. **Forgetting output sorting cost.** Detection is O(V+E), while sorting B bridges takes O(B log B).
23. **Ignoring recursion stack limits.** Long paths can trigger `StackOverflowError` in Java.
24. **Confusing articulation points with high-degree vertices.** High degree never proves deleting a vertex increases components.

## 14. Applications and Extensions

**Network reliability analysis:** bridge routers or bridge links represent single points of failure capable of partitioning the network. Articulation points correspond to critical nodes; bridges correspond to critical links.

**Road/transportation maps:** in unweighted undirected models, bridges are road segments whose closure leaves two regions without an alternate route; articulation points are intersections whose closure splits the network.

**Designing redundant infrastructure:** eliminating bridges requires adding backup paths for links currently on unique paths. However, a **bridgeless** graph is not guaranteed to be free of articulation points: two cycles can still meet at a single vertex.

**2-edge-connected decomposition:** deleting all bridges leaves maximal components that cannot be split by removing a single edge. Contracting each component into a node yields a bridge tree for each original connected component—a direct downstream application of finding bridges.

**Biconnected block decomposition:** articulation points form the basis of the **block-cut tree** representing relationships between biconnected blocks and cut vertices. Listing blocks requires an edge/component stack; `tin`, `low`, and articulation flags alone **do not automatically list all blocks**.

**Directed graphs:** vertices or edges whose removal increases the number of strongly connected components have different definitions. Never transfer \(\mathrm{low}[v]>\mathrm{tin}[u]\) directly to directed graphs.

## 15. Self-Check Exercises

**Q1.** What do `tin[u]` and `low[u]` measure respectively?

**Answer:** `tin[u]` is the timestamp when DFS first discovers u. `low[u]` is the earliest timestamp reachable from u's subtree by descending tree edges and using at most one valid back edge, without using the parent tree edge as an alternate path.

**Q2.** What is the condition for tree edge `(u,v)` to be a bridge?

**Answer:** **`low[v]>tin[u]`**, strict greater-than. When equal, an alternate path returns to u, so the edge is not a bridge.

**Q3.** What is the condition for a non-root vertex u to be an articulation point?

**Answer:** There exists a DFS child v with **`low[v]>=tin[u]`**. Removing u prevents v's subtree from reaching any proper ancestor of u bypassing u.

**Q4.** How does the DFS root condition differ?

**Answer:** A root is an articulation point **if and only if it has at least two direct children in the DFS tree**. Do not use the non-root formula or count neighbor degree as child count.

**Q5.** Why are two parallel edges `0--1` not bridges?

**Answer:** Removing one leaves the other connecting both vertices; the child's `low` reaches back to parent via the alternate edge ID. Code that skips all edges with `v==parent` fails here.

**Q6.** In the main example, why is 6 an articulation point while edge `6--7` is not a bridge?

**Answer:** `low[7]=tin[6]=6`. Non-root articulation uses **`>=`**, marking 6; bridge detection uses **`>`**, which is false on equality because a parallel edge connects 6 and 7.

**Q7.** Is an isolated vertex an articulation point?

**Answer:** No. Deleting it does not increase component count; it decreases component count by one.

**Q8.** In the `V=10` example, what are the articulation points and bridges?

**Answer:** Articulation points **`[1,3,6,7]`**; bridges **`[1-3,3-6,7-8]`**. Isolated vertex 9 and self-loop `5--5` create no bridges or articulation points.

**Q9.** Why must DFS run from every unvisited vertex?

**Answer:** Because the graph may have multiple connected components; each component needs its own DFS root to identify bridges and articulation points across the entire graph.

**Q10.** Why is a high-degree vertex not guaranteed to be an articulation point?

**Answer:** Its neighbors may remain connected through cycles; deleting that vertex still leaves the component count unchanged.

**Q11.** What is the complexity of low-link detection?

**Answer:** O(V+E) time and O(V+E) memory including adjacency lists; auxiliary arrays and stack take O(V). Sorting B bridges for printing adds O(B log B) time.

**Q12.** When testing low-link on small graphs, what independent oracle is reliable?

**Answer:** Count original connected components, then **remove each vertex or each exact edge by ID** and recount. Any vertex/edge whose removal **increases** the component count is an articulation point/bridge.

**Key takeaway:** In DFS on **undirected graphs**, **`tin`** timestamps and **`low-link`** values determine whether a subtree has a path back to ancestors. **Bridge:** `low[child]` **`>`** `tin[parent]`. **Non-root articulation point:** `low[child]` **`>=`** `tin[parent]`. **DFS root:** requires **more than one direct child**. On multigraphs, always skip only the **ID of the exact parent tree edge**, never all edges to the parent vertex.
