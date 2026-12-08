# Biconnected Components

**Biconnected components** describe regions of an undirected graph whose connectivity is "resilient" against losing **one vertex** or losing **one edge**. They are fundamental for analyzing **articulation points**, **bridges**, constructing a **block-cut tree/forest**, finding redundant regions in networks, and compressing graphs for downstream problems.

Immediately distinguish two concepts often loosely called "biconnected":

1. **Vertex-biconnected components (V-BCCs, blocks):** decompose a graph into **maximal blocks containing no internal articulation point**. Blocks may **share an articulation point**, yet **share no edges**. Under standard block decomposition conventions, a bridge forms a **two-vertex block K₂**, and an isolated vertex forms a **single-vertex block**.
2. **Edge-biconnected components (E-BCCs or 2-edge-connected components):** vertex groups that remain connected after **removing all bridges**. Every vertex belongs to **exactly one** group; the groups are the connected components of the graph obtained after deleting all bridges.

This lesson focuses on **V-BCCs using Tarjan's DFS algorithm with an edge stack**, while also computing articulation points, bridges, and E-BCCs to prevent confusion. It covers definitions, `tin/low` proofs, hand-traced examples, a runnable **Java 17+** program, disconnected graphs, K₂, isolated vertices, O(V+E) analysis, and block-cut forest applications.

## 1. Distinguishing Connectivity, Articulation Points, and Bridges

Given an undirected graph `G=(V,E)`, an edge `{u,v}` can be traversed in both directions. A **connected component** is a maximal set of vertices such that every pair in the set is joined by a path.

An **articulation point** is a vertex `x` such that **deleting `x` and all its incident edges** **increases** the number of connected components. Path example:

~~~text
0 -- 1 -- 2
~~~

Vertex 1 is an articulation point: deleting 1 disconnects 0 and 2. Endpoints 0 and 2 are not articulation points: deleting an endpoint does not increase component count.

A **bridge** is an edge `e` such that **deleting `e`** **increases** the number of connected components. In path `0–1–2`, both edges are bridges. Conversely, edges of a simple cycle are **not bridges**, because deleting one edge leaves an alternate path joining its endpoints.

~~~text
0 -- 1
|    |
3 -- 2
~~~

None of the four edges of this cycle is a bridge; nor are there any articulation points, because deleting any one vertex leaves the other three connected as a path.

### Distinguishing "Vertex-Resilient" from "Edge-Resilient"

If a network stays connected after losing **any single edge**, it has no bridges. That **does not guarantee** it stays connected after losing any single vertex. Example of two triangles sharing only vertex 0:

~~~text
Left triangle:  0-1, 1-2, 2-0
Right triangle: 0-3, 3-4, 4-0
~~~

No edge is a bridge, since every edge lies on a cycle. Yet **0 is an articulation point**: removing 0 separates `{1,2}` from `{3,4}`.

Consequently, V-BCC decomposition yields **two blocks** `{0,1,2}` and `{0,3,4}`, whereas E-BCC decomposition yields **one single group** `{0,1,2,3,4}`. This is the most important counterexample whenever someone says "biconnected" without specifying vertex-biconnected vs. edge-biconnected.

## 2. Definition of Vertex-Biconnected Blocks

A **block** of an undirected graph is a **maximal connected subgraph** containing no **articulation point of that subgraph itself**. Under block decomposition conventions:

- A cycle and additional chords in the same vertex-resilient region belong to one larger block.
- **Each bridge** forms a block consisting solely of its **two endpoints and that edge**.
- An **isolated vertex** forms a singleton block containing just that vertex.
- Different blocks may share an **articulation point of the original graph**, yet cannot share an edge or two distinct vertices in an ordinary simple graph.

In a sufficiently large connected component, blocks with at least 3 vertices correspond to **2-vertex-connected** regions: removing any one vertex inside the block leaves the rest connected. Note, however, **convention differences**:

- Some textbooks define a graph as "2-vertex-connected" only if it has **at least 3 vertices** and **two internally vertex-disjoint paths** between every pair of vertices.
- **K₂** (two vertices joined by one edge) fails the strict "at least 3 vertices" rule, yet remains a **valid block** in block decomposition.
- Isolated single vertices are also kept as special blocks to cover disconnected graphs completely; some problems list only blocks containing at least one edge and therefore omit isolated vertices.

**Always check the problem's output convention.** In this lesson and the Java program below, we **include both K₂ and isolated vertices**, omitting no part of the graph.

### Edge Partition vs. Vertex Partition

In V-BCC decomposition, **every edge belongs to exactly one block**. However, an **articulation point** can appear in **multiple blocks**.

For the two triangles sharing vertex 0:

~~~text
Block A: {0,1,2}
Block B: {0,3,4}
~~~

Vertex 0 appears in both blocks—not a duplicate-counting bug. The two blocks share no edges. If a problem asks for the vertex list of each V-BCC, never remove vertex 0 from one of the two lists.

In E-BCC decomposition, we delete all bridges and take connected components: vertex groups are **disjoint**, and each vertex belongs to a unique group. This difference dictates the return data structures.

## 3. An Example with Cycles, Bridges, and an Isolated Vertex

Consider an 8-vertex graph `0..7` with edges:

~~~text
Triangle A: (0,1), (1,2), (2,0)
Link bridge: (1,3)
Triangle B: (3,4), (4,5), (5,3)
Pendant bridge: (4,6)
Vertex 7: no edges
~~~

The graph has two triangles linked by edge `1–3`; vertex 6 hangs off 4, and vertex 7 is isolated.

**Vertex blocks (V-BCCs)**, with vertex lists sorted ascending:

~~~text
[0,1,2]   // Triangle A.
[1,3]     // Bridge 1-3 counted as a K₂ block.
[3,4,5]   // Triangle B.
[4,6]     // Bridge 4-6 counted as a K₂ block.
[7]       // Isolated vertex as a singleton block.
~~~

**Articulation points:** `[1,3,4]`. Removing 1 separates triangle A from the rest of its component; removing 3 separates the bridge link from triangle B; removing 4 detaches vertex 6.

**Bridges:** `[(1,3),(4,6)]`. All edges inside the two triangles have alternate cycle paths and are not bridges.

**E-BCC groups**, after deleting the two bridges:

~~~text
[0,1,2]
[3,4,5]
[6]
[7]
~~~

Notice articulation point 1 belongs to both triangle A's block and the `(1,3)` edge block, whereas in E-BCCs it belongs strictly to `[0,1,2]`.

### Blocks Are Not Simply Individual Cycles

If two cycles **share an edge** or have extra connecting paths leaving no internal articulation point, they belong to the **same block**. It is false that "each cycle is a component." Conversely, two cycles meeting at **a single articulation point** form two distinct blocks.

For example, two triangular cycles sharing edge `1–2` or linked with additional chords can merge into one block rather than splitting by cycle count.

## 4. DFS and Discovery Time `tin`

We use DFS (depth-first search). Each vertex `u` is assigned:

- `tin[u]` or `disc[u]`: the timestamp when DFS **first discovers** `u`, distinct per vertex.
- `low[u]`: the smallest discovery timestamp of an ancestor reachable from `u`'s subtree using downward DFS tree edges and **at most one upward back edge**.
- `parentEdge`: ID of the DFS tree edge used to reach `u`; skip this exact edge when scanning `u`'s incident edges.

In undirected DFS, encountering an already-visited vertex `v` via a non-parent edge leads either to an **ancestor** (back edge) or to an already-processed descendant; we only need to update `low` and push the edge when `tin[v]<tin[u]`, meaning `v` is an ancestor of `u` in the DFS tree.

Formula:

~~~text
low[u] = min(
    tin[u],
    tin[v]     for all back edges u-v to ancestor v,
    low[child] for all DFS tree children child of u
)
~~~

**Do not confuse `low` with shortest distance.** `tin` is discovery sequence order, not path length; `low` captures upward ancestor reachability to detect vertex/edge dependencies.

### Triangle Example

DFS walks `0→1→2` on triangle `0–1–2–0`. Assignments:

~~~text
tin[0]=1, tin[1]=2, tin[2]=3

Back edge 2-0:
low[2]=min(tin[2],tin[0])=1
low[1]=min(tin[1],low[2])=1
low[0]=min(tin[0],low[1])=1
~~~

Tree edge `0–1` is not a bridge because `low[1]=1` is **not greater than** `tin[0]=1`: subtree 1 has a path back to 0 via `2–0`. Likewise `1–2` is not a bridge since `low[2]=1<tin[1]=2`.

## 5. Two Key Inequalities: Articulation Points and Bridges

Suppose DFS traverses **tree edge** `u→v`, where `u` is parent and `v` is child.

### Bridge: Strict Condition

`(u,v)` is a **bridge** when:

`low[v] > tin[u]`

Why? No back edge from `v`'s subtree reaches `u` or any ancestor of `u` to "bypass" tree edge `(u,v)`. Deleting this edge disconnects `v`'s subtree from the rest.

If `low[v]==tin[u]`, the subtree still reaches **`u` itself** via a back edge, so the tree edge is not a bridge. The **strict greater-than** sign is essential.

### Non-Root Articulation Point

For `u` **not a DFS root**, if there exists a child `v` such that:

`low[v] >= tin[u]`

then `u` is an **articulation point**. Subtree `v` has no return path to **any proper ancestor of `u`** avoiding `u`. Deleting `u` prevents `v`'s subtree from connecting upward via any other edge.

Here the comparison is **greater-than or equal**. If `low[v]==tin[u]`, the subtree connects back to `u` yet **cannot bypass `u`** to reach a proper ancestor; once `u` is deleted, that connection disappears. Thus `u` is still an articulation point.

### DFS Root: Exception Handled Separately

A **root `r`** of a DFS tree has no parent. A root is an **articulation point if and only if it has at least two direct children in the DFS tree**.

- If the root has only one child, deleting the root does not separate independent DFS branches within that component.
- If it has two direct children, those subtrees have no cross/back edges linking them in undirected DFS; deleting the root splits them.

**Never apply `low[child] >= tin[root]` to mark the root as an articulation point.** Even a simple cycle satisfies that inequality at its root, yet the root of a cycle is not an articulation point.

### Comparing the Three Conditions

| Purpose | Condition | Meaning |
| --- | --- | --- |
| Bridge `(u,v)` | `low[v] > tin[u]` | Subtree `v` cannot return even to `u` or an ancestor of `u`. |
| Non-root articulation point `u` | Some child `v`: `low[v] >= tin[u]` | Subtree `v` cannot bypass `u` to reach a proper ancestor of `u`. |
| DFS root articulation point `r` | At least **2 DFS children** | The root's subtrees disconnect when `r` is deleted. |

All three conditions derive from the same `low` array, yet **their inequality signs and root exception must never be swapped**.

## 6. Why Do We Need an EDGE Stack to Find V-BCCs?

Computing `tin/low` alone identifies articulation points and bridges. However, to **output the blocks**, we need to know **which edges belong together in the same block**. The standard technique maintains an **edge ID stack** during DFS.

Rules:

1. When DFS takes a **tree edge `u–v`** to unvisited `v`, **push that edge** onto the stack before recursing.
2. When encountering a **back edge `u–v` to ancestor `v`** with `tin[v]<tin[u]`, also **push that edge** onto the stack and update `low[u]`.
3. After finishing child `v`, update `low[u]` with `low[v]`.
4. Whenever `low[v]>=tin[u]`, the edges of **one block** are complete: **pop continuously from the stack** down to and including tree edge `u–v`.
5. Collect all endpoints of the popped edges as the block's vertex set.

**Note:** the **block-closing** condition `low[v]>=tin[u]` applies **even when `u` is a DFS root with just one child**. It does **not** automatically make `u` an articulation point; root articulation still checks child count. This distinction is easy to confuse: closing a block and marking a root articulation point are **not the same condition**.

### Stack Trace on the 8-Vertex Example

Suppose edges are added in order:

~~~text
e0=(0,1), e1=(1,2), e2=(2,0), e3=(1,3)
e4=(3,4), e5=(4,5), e6=(5,3), e7=(4,6)
~~~

DFS traverses from 0:

~~~text
0 -> 1 -> 2, sees back edge 2-0
1 -> 3 -> 4 -> 5, sees back edge 5-3
4 -> 6
~~~

With discovery order `0,1,2,3,4,5,6,7`:

~~~text
tin: [1,2,3,4,5,6,7,8]
low: [1,1,1,4,4,4,7,8]
~~~

Returning from 6 to 4: `low[6]=7>=tin[4]=5`. Pop edge `e7=(4,6)`, forming block `{4,6}`. Since `low[6]>tin[4]`, `e7` is also a **bridge**.

Returning from 4 to 3: `low[4]=4>=tin[3]=4`. Pop edges off the stack top down to `e4=(3,4)`, forming block `{3,4,5}`. Because `low[4]==tin[3]`, **`e4` is not a bridge**: `5–3` leads back to 3.

Returning from 3 to 1: `low[3]=4>=tin[1]=2`. Pop `e3=(1,3)` into block `{1,3}`; this is a bridge.

Returning from 1 to root 0: `low[1]=1>=tin[0]=1`. Pop the remaining edges of triangle A, yielding `{0,1,2}`. Root 0 has only **one DFS child**, so it is **not an articulation point**.

Vertex 7 has no edges; record singleton block `{7}` per lesson convention.

### Why Track Edge IDs Instead of Only Vertices?

Blocks partition **edges**. Using only a vertex stack with mismatched pop conditions easily drops bridge edges or merges blocks sharing an articulation point. Edge IDs let us "pop down to exact tree edge `u–v`" and prevent ambiguity when extending to **parallel edges**.

The Java program below accepts only **simple undirected graphs**: no self-loops and no parallel edges, keeping specification and output clean. Even so, it uses edge IDs and `parentEdge`—a design that also serves as a solid base for multigraphs once self-loop and parallel-edge rules are explicitly handled.

## 7. Tarjan Pseudocode for Articulation Points, Bridges, and Blocks

~~~text
ALGORITHM FIND_VERTEX_BICONNECTED_BLOCKS(G)
    REQUIRE G is a simple undirected graph

    tin[u] <- 0 for every vertex u  // 0 means unvisited
    low[u] <- 0
    isArticulation[u] <- false
    isBridge[edgeId] <- false
    edgeStack <- empty
    timer <- 0
    blocks <- empty

    PROCEDURE DFS(u, parentEdgeId)
        timer <- timer + 1
        tin[u] <- low[u] <- timer
        childCount <- 0

        FOR EACH incident edge id from u DO
            IF id = parentEdgeId THEN CONTINUE END IF
            v <- other endpoint of edge id

            IF tin[v] = 0 THEN
                childCount <- childCount + 1
                PUSH(edgeStack, id)
                DFS(v, id)
                low[u] <- min(low[u], low[v])

                IF low[v] >= tin[u] THEN
                    IF parentEdgeId != NONE THEN
                        isArticulation[u] <- true
                    END IF
                    POP_EDGES_THROUGH(id) AS NEW BLOCK
                END IF

                IF low[v] > tin[u] THEN
                    isBridge[id] <- true
                END IF

            ELSE IF tin[v] < tin[u] THEN
                low[u] <- min(low[u], tin[v])
                PUSH(edgeStack, id)   // Back edge to ancestor.
            END IF
        END FOR

        IF parentEdgeId = NONE AND childCount > 1 THEN
            isArticulation[u] <- true
        END IF
    END PROCEDURE

    FOR u FROM 0 TO V-1 DO
        IF tin[u] = 0 THEN
            DFS(u, NONE)
            IF u is isolated THEN
                ADD singleton block {u}
            END IF
        END IF
    END FOR

    RETURN blocks, articulation vertices, bridge edges
END ALGORITHM
~~~

Each pop removes at least one edge and collects its endpoints into a vertex set. **Never** pop an arbitrary subset; always pop down to the **exact tree edge ID** that opened that DFS branch.

If the graph has multiple connected components, the outer loop starts a fresh DFS at each unvisited vertex. Isolated vertices push no edges onto the stack, so handle singletons explicitly when the output includes them.

### Implementation Invariants

- `tin[u]!=0` holds iff `u` has been discovered; each vertex receives `tin` once.
- For every completed `u`, `low[u]` equals the earliest discovery timestamp reachable from `u`'s subtree by definition.
- Every **tree edge** is pushed right upon discovering the child; every **back edge to an ancestor** is pushed once from the deeper endpoint.
- Popped edges belong to one complete block and **never appear in another block**.
- After DFS finishes a connected component, the edge stack must be empty for simple graphs under this block-popping scheme.

### Proof Sketch of Block Extraction Correctness

In an undirected DFS tree, if `low[v]<tin[u]`, subtree `v` has a back edge bypassing `u` to a proper ancestor of `u`; tree edge `u–v` cannot yet close a separate block at `u` because it shares a cycle with edges higher on the stack.

Conversely, when `low[v]>=tin[u]`, all edges currently on the stack belonging to `v`'s DFS region rely on `u` as the boundary connecting upward. No back edge leaves `v`'s subtree to a proper ancestor of `u`. The edges pushed from entering branch `u–v` until returning form **a maximal block** ready to pop at that moment. Tree edge `u–v` acts as the exact boundary marker so edges from above `u` are never swept in.

Applying this at every tree edge, combined with pushing each back edge once, ensures every edge belongs to exactly one block. Endpoint vertices may appear across multiple blocks (specifically articulation points), matching the V-BCC definition.

## 8. E-BCC: Removing Bridges and Taking Connected Components

If **edge-biconnected components** are needed, the implementation is direct once `isBridge[e]` is known:

1. Mark all bridges via `low[v]>tin[u]` on every DFS tree edge.
2. Re-traverse the graph with DFS or BFS, **refusing to cross edges marked as bridges**.
3. The vertices reached in each traversal form one **E-BCC**.

~~~text
visited[u] <- false for every vertex

FOR each vertex s DO
    IF visited[s] THEN CONTINUE END IF
    component <- empty
    queue <- [s]
    visited[s] <- true

    WHILE queue not empty DO
        u <- popFront(queue)
        add u to component

        FOR EACH edge id incident to u DO
            IF isBridge[id] THEN CONTINUE END IF
            v <- other endpoint of id
            IF not visited[v] THEN
                visited[v] <- true
                pushBack(queue,v)
            END IF
        END FOR
    END WHILE

    OUTPUT component
END FOR
~~~

**Why is this correct?** If an edge is a bridge, any path connecting its two sides must cross that bridge, so its endpoints cannot share a bridgeless region. Deleting all bridges leaves maximal groups of vertices connected by bridge-free paths. These groups **partition the vertex set**.

This procedure **does not produce V-BCCs**. Two triangles sharing a vertex have no bridges, so E-BCC puts both triangles in one group, whereas V-BCC splits them into two blocks at the articulation point.

## 9. Java 17+: Decomposing Both Component Types, Articulation Points, and Bridges

The complete program uses **Java 17 records** for edges and reports. Input takes vertex count `n>=0` and a list of undirected edges `{u,v}`.

**API scope:** **simple, undirected** graphs—no self-loops `u=u`, no duplicate edges `{u,v}`. If a self-loop or duplicate edge is seen, the program throws `IllegalArgumentException` instead of silently applying out-of-spec behavior. `n=0` with an empty edge list is allowed and returns empty lists.

For stable output, the program **sorts vertices inside each block** and sorts the list of blocks lexicographically. Core Tarjan DFS runs in linear O(V+E) time; **sorting results for deterministic printing is extra overhead**, so do not claim the entire normalized program is strictly O(V+E) in all respects.

Create **`BiconnectedComponentsDemo.java`**:

~~~java
import java.util.ArrayDeque;
import java.util.ArrayList;
import java.util.Arrays;
import java.util.Collections;
import java.util.Deque;
import java.util.HashSet;
import java.util.List;
import java.util.Objects;
import java.util.Random;
import java.util.Set;
import java.util.TreeSet;

public class BiconnectedComponentsDemo {
    record Edge(int u, int v) {
        int other(int x) {
            return x == u ? v : u;
        }
    }

    record Report(
            List<List<Integer>> blocks,
            List<Integer> articulations,
            List<List<Integer>> bridges,
            List<List<Integer>> edgeComponents) {}

    static final class Graph {
        final int n;
        final List<Edge> edges = new ArrayList<>();
        final List<List<Integer>> adjacency = new ArrayList<>();

        Graph(int n, int[][] inputEdges) {
            Objects.requireNonNull(inputEdges, "inputEdges");
            if (n < 0) {
                throw new IllegalArgumentException("Negative n");
            }
            this.n = n;
            for (int u = 0; u < n; u++) {
                adjacency.add(new ArrayList<>());
            }

            Set<Long> seen = new HashSet<>();
            for (int[] pair : inputEdges) {
                if (pair == null || pair.length != 2) {
                    throw new IllegalArgumentException("Invalid edge");
                }
                int u = pair[0];
                int v = pair[1];
                if (u < 0 || v < 0 || u >= n || v >= n || u == v) {
                    throw new IllegalArgumentException(
                            "Endpoint out of range or self-loop");
                }

                int a = Math.min(u, v);
                int b = Math.max(u, v);
                long key = ((long) a << 32) | (b & 0xffffffffL);
                if (!seen.add(key)) {
                    throw new IllegalArgumentException(
                            "Parallel edge not supported");
                }

                int id = edges.size();
                edges.add(new Edge(u, v));
                adjacency.get(u).add(id);
                adjacency.get(v).add(id);
            }
        }
    }

    private static int compareIntLists(
            List<Integer> a, List<Integer> b) {
        int limit = Math.min(a.size(), b.size());
        for (int i = 0; i < limit; i++) {
            int cmp = Integer.compare(a.get(i), b.get(i));
            if (cmp != 0) {
                return cmp;
            }
        }
        return Integer.compare(a.size(), b.size());
    }

    private static void normalize(List<List<Integer>> comps) {
        for (List<Integer> comp : comps) {
            Collections.sort(comp);
        }
        comps.sort(BiconnectedComponentsDemo::compareIntLists);
    }

    static final class Analyzer {
        final Graph g;
        final int[] tin;
        final int[] low;
        final boolean[] isArticulation;
        final boolean[] isBridge;
        final Deque<Integer> edgeStack = new ArrayDeque<>();
        final List<List<Integer>> vertexBlocks = new ArrayList<>();
        int timer = 0;

        Analyzer(Graph g) {
            this.g = g;
            tin = new int[g.n];
            low = new int[g.n];
            isArticulation = new boolean[g.n];
            isBridge = new boolean[g.edges.size()];
        }

        private void popBlock(int stopEdgeId) {
            TreeSet<Integer> vertices = new TreeSet<>();
            while (true) {
                int id = edgeStack.pop();
                Edge e = g.edges.get(id);
                vertices.add(e.u());
                vertices.add(e.v());
                if (id == stopEdgeId) {
                    break;
                }
            }
            vertexBlocks.add(new ArrayList<>(vertices));
        }

        private void dfs(int u, int parentEdge) {
            tin[u] = low[u] = ++timer;
            int children = 0;

            for (int edgeId : g.adjacency.get(u)) {
                if (edgeId == parentEdge) {
                    continue;
                }
                Edge edge = g.edges.get(edgeId);
                int v = edge.other(u);

                if (tin[v] == 0) {
                    children++;
                    edgeStack.push(edgeId);
                    dfs(v, edgeId);
                    low[u] = Math.min(low[u], low[v]);

                    if (low[v] >= tin[u]) {
                        if (parentEdge != -1) {
                            isArticulation[u] = true;
                        }
                        popBlock(edgeId);
                    }

                    if (low[v] > tin[u]) {
                        isBridge[edgeId] = true;
                    }
                } else if (tin[v] < tin[u]) {
                    low[u] = Math.min(low[u], tin[v]);
                    edgeStack.push(edgeId);
                }
            }

            // DFS root is an articulation point iff >= 2 children.
            if (parentEdge == -1 && children > 1) {
                isArticulation[u] = true;
            }
        }

        private List<List<Integer>> edgeComponents() {
            boolean[] visited = new boolean[g.n];
            List<List<Integer>> result = new ArrayList<>();

            for (int start = 0; start < g.n; start++) {
                if (visited[start]) {
                    continue;
                }
                List<Integer> component = new ArrayList<>();
                ArrayDeque<Integer> queue = new ArrayDeque<>();
                queue.addLast(start);
                visited[start] = true;

                while (!queue.isEmpty()) {
                    int u = queue.removeFirst();
                    component.add(u);
                    for (int id : g.adjacency.get(u)) {
                        if (isBridge[id]) {
                            continue;
                        }
                        int v = g.edges.get(id).other(u);
                        if (!visited[v]) {
                            visited[v] = true;
                            queue.addLast(v);
                        }
                    }
                }
                result.add(component);
            }
            normalize(result);
            return result;
        }

        Report run() {
            for (int start = 0; start < g.n; start++) {
                if (tin[start] != 0) {
                    continue;
                }
                dfs(start, -1);

                // Convention: isolated vertex forms a singleton block.
                if (g.adjacency.get(start).isEmpty()) {
                    vertexBlocks.add(
                            new ArrayList<>(List.of(start)));
                }

                if (!edgeStack.isEmpty()) {
                    throw new IllegalStateException(
                            "Unclosed edge stack");
                }
            }

            normalize(vertexBlocks);

            List<Integer> articulations = new ArrayList<>();
            for (int u = 0; u < g.n; u++) {
                if (isArticulation[u]) {
                    articulations.add(u);
                }
            }

            List<List<Integer>> bridges = new ArrayList<>();
            for (int id = 0; id < g.edges.size(); id++) {
                if (isBridge[id]) {
                    Edge e = g.edges.get(id);
                    bridges.add(new ArrayList<>(
                            List.of(e.u(), e.v())));
                }
            }
            normalize(bridges);

            return new Report(
                    List.copyOf(vertexBlocks),
                    List.copyOf(articulations),
                    List.copyOf(bridges),
                    List.copyOf(edgeComponents()));
        }
    }

    private static int componentCount(
            Graph g, int removedVertex, int removedEdge) {
        boolean[] visited = new boolean[g.n];
        int count = 0;

        for (int start = 0; start < g.n; start++) {
            if (start == removedVertex || visited[start]) {
                continue;
            }
            count++;
            ArrayDeque<Integer> queue = new ArrayDeque<>();
            queue.add(start);
            visited[start] = true;

            while (!queue.isEmpty()) {
                int u = queue.removeFirst();
                for (int id : g.adjacency.get(u)) {
                    if (id == removedEdge) {
                        continue;
                    }
                    int v = g.edges.get(id).other(u);
                    if (v == removedVertex || visited[v]) {
                        continue;
                    }
                    visited[v] = true;
                    queue.addLast(v);
                }
            }
        }
        return count;
    }

    // Independent oracle for articulation/bridges on small graphs:
    // delete each vertex/edge and recount components.
    private static void verify(Graph g, Report result) {
        int base = componentCount(g, -1, -1);

        List<Integer> expectedArticulations = new ArrayList<>();
        for (int v = 0; v < g.n; v++) {
            if (componentCount(g, v, -1) > base) {
                expectedArticulations.add(v);
            }
        }

        List<List<Integer>> expectedBridges = new ArrayList<>();
        for (int id = 0; id < g.edges.size(); id++) {
            if (componentCount(g, -1, id) > base) {
                Edge edge = g.edges.get(id);
                expectedBridges.add(new ArrayList<>(
                        List.of(edge.u(), edge.v())));
            }
        }
        normalize(expectedBridges);

        if (!expectedArticulations.equals(result.articulations())
                || !expectedBridges.equals(result.bridges())) {
            throw new AssertionError(
                    "Articulation or bridge mismatch");
        }

        // Each edge of a simple graph lies in exactly one vertex block.
        for (Edge edge : g.edges) {
            int matched = 0;
            for (List<Integer> block : result.blocks()) {
                if (block.contains(edge.u())
                        && block.contains(edge.v())) {
                    matched++;
                }
            }
            if (matched != 1) {
                throw new AssertionError(
                        "Edge must belong to one block");
            }
        }
    }

    private static void show(String name, Graph graph) {
        Report r = new Analyzer(graph).run();
        verify(graph, r);
        System.out.println(name + ".blocks=" + r.blocks());
        System.out.println(name + ".articulations=" +
                r.articulations());
        System.out.println(name + ".bridges=" + r.bridges());
        System.out.println(name + ".edgeComponents=" +
                r.edgeComponents());
    }

    private static void crossCheck() {
        Random random = new Random(2026L);
        for (int test = 0; test < 200; test++) {
            int n = 1 + random.nextInt(8);
            List<int[]> pairs = new ArrayList<>();
            for (int u = 0; u < n; u++) {
                for (int v = u + 1; v < n; v++) {
                    if (random.nextInt(4) == 0) {
                        pairs.add(new int[]{u, v});
                    }
                }
            }
            Graph g = new Graph(n, pairs.toArray(new int[0][]));
            verify(g, new Analyzer(g).run());
        }
        System.out.println("crossCheck=PASS (200 graphs)");
    }

    public static void main(String[] args) {
        show("main", new Graph(8, new int[][]{
            {0,1}, {1,2}, {2,0}, {1,3},
            {3,4}, {4,5}, {5,3}, {4,6}
        }));

        show("bowtie", new Graph(5, new int[][]{
            {0,1}, {1,2}, {2,0},
            {0,3}, {3,4}, {4,0}
        }));

        show("chain", new Graph(4, new int[][]{
            {0,1}, {1,2}, {2,3}
        }));

        show("single", new Graph(2, new int[][]{
            {0,1}
        }));

        show("empty", new Graph(0, new int[0][2]));
        crossCheck();
    }
}
~~~

Compile and run command (JDK 17 or later):

~~~bash
javac BiconnectedComponentsDemo.java
java BiconnectedComponentsDemo
~~~

**Deterministic output** (list spacing follows Java's default `List.toString()` format):

~~~text
main.blocks=[[0, 1, 2], [1, 3], [3, 4, 5], [4, 6], [7]]
main.articulations=[1, 3, 4]
main.bridges=[[1, 3], [4, 6]]
main.edgeComponents=[[0, 1, 2], [3, 4, 5], [6], [7]]
bowtie.blocks=[[0, 1, 2], [0, 3, 4]]
bowtie.articulations=[0]
bowtie.bridges=[]
bowtie.edgeComponents=[[0, 1, 2, 3, 4]]
chain.blocks=[[0, 1], [1, 2], [2, 3]]
chain.articulations=[1, 2]
chain.bridges=[[0, 1], [1, 2], [2, 3]]
chain.edgeComponents=[[0], [1], [2], [3]]
single.blocks=[[0, 1]]
single.articulations=[]
single.bridges=[[0, 1]]
single.edgeComponents=[[0], [1]]
empty.blocks=[]
empty.articulations=[]
empty.bridges=[]
empty.edgeComponents=[]
crossCheck=PASS (200 graphs)
~~~

### Explaining the Test Suite

- **`main`:** combines two triangles, two bridges, three articulation points, and an isolated vertex to test multiple block types in one graph.
- **`bowtie`:** two triangles sharing vertex 0. `bowtie.articulations=[0]` yet `bowtie.bridges=[]`; hence `bowtie.blocks` has two blocks while `bowtie.edgeComponents` has only one group.
- **`chain`:** path `0–1–2–3`. Every edge is a bridge and a K₂ block; middle vertices 1 and 2 are articulation points; removing bridges leaves each vertex as its own E-BCC.
- **`single`:** a single edge `0–1`. That edge is a bridge, yet neither endpoint is an articulation point under the component-count-increase definition. Block `{0,1}` still appears.
- **`empty`:** `n=0` graph has no blocks, articulation points, bridges, or E-BCCs.
- **`crossCheck`:** 200 fixed-seed simple undirected graphs, including possibly disconnected ones, confirming DFS articulation/bridge results match **explicit vertex/edge deletion and BFS component counting**. The checker also confirms each original edge lies in **exactly one block by endpoint set**. Any mismatch throws `AssertionError` instead of printing PASS.

**Testing limitations:** cross-checking catches logic errors yet never replaces a correctness proof. The deletion-based `verify` routine is for testing small graphs, never as the primary algorithm on large inputs.

## 10. Block-Cut Tree / Forest: Representing Block Structure

Given **V-BCC** decomposition, we can build a bipartite **block-cut graph**:

- One node type representing **each block** (B-node).
- One node type representing **each articulation point** (A-node).
- Connect vertex `x`'s A-node to the B-node of every block **containing `x`**.

For each original connected component, the resulting bipartite graph is a **tree** (if there are no articulation points, just a single block node). If the original graph is disconnected, we obtain a **block-cut forest**.

The `main` example has blocks:

~~~text
B0 = {0,1,2}
B1 = {1,3}
B2 = {3,4,5}
B3 = {4,6}
B4 = {7}
~~~

Articulation points 1,3,4 yield A-nodes `A1,A3,A4`. Bipartite edges are:

~~~text
B0 -- A1 -- B1 -- A3 -- B2 -- A4 -- B3

B4 (lone node for isolated vertex 7)
~~~

The chain above is **a path** in the example's block-cut forest, though other graphs produce multi-branch trees.

### What Is a Block-Cut Tree Used For?

- Finding **network cut vulnerabilities**: A-nodes correspond directly to articulation points.
- Modeling **structural dependencies between resilient regions**: paths from one block to another must pass through the articulation points lying between them in the tree.
- Answering connectivity queries after **deleting a vertex**: tree data structures on the block-cut tree can answer many queries faster than running BFS per query.
- Serving as a substrate for **tree DP**, where each block is a unit and articulation points are interface nodes.

**Do not confuse with the bridge tree:** deleting bridges, contracting each E-BCC into a node, and connecting nodes via bridges produces the **bridge forest/tree**. That structure is **edge-based**, distinct from the **vertex-based** block-cut tree. On `bowtie`, the bridge forest has **one node**, whereas the block-cut tree has **two block nodes and one articulation node**.

## 11. Complexity and Implementation Limits

Let V be vertex count and E be edge count.

**Core Tarjan DFS algorithm:**

- Each vertex is discovered once by DFS: **O(V)**.
- Each undirected edge is seen from both ends in adjacency lists: **O(E)**.
- Each edge is pushed onto the stack at most once and popped at most once: **O(E)** total stack operations.
- Building E-BCCs after removing bridges via one BFS/DFS pass: **O(V+E)**.
- Conclusion: **O(V+E)** time for finding articulation points, bridges, block decomposition, and E-BCCs when collecting results in amortized O(1) structures.

**Core memory:** adjacency list O(V+E), `tin/low` and flag arrays O(V+E), DFS recursion stack O(V), edge stack O(E), block lists O(V+E) summed over endpoints/vertices across blocks. Total **O(V+E)**.

**Output normalization cost in Java:** `TreeSet` in `popBlock` and `Collections.sort` in `normalize` sort vertices/lists. These steps add up to **O((V+E) log(V+E))** under a coarse bound. If only edge groups or block IDs are needed without sorting, drop sorting to retain linear total time.

**Recursion stack:** on a long path graph of V vertices, DFS reaches depth O(V). Java may throw `StackOverflowError` for very large V even though the algorithm is correct. Switch to **iterative DFS** with explicit stack frames tracking edge cursors and post-child actions, or raise JVM stack limits if permitted. Never work around it by removing post-recursion `low` updates.

**Timestamp index:** code uses `int timer`; within practical Java array vertex limits, `tin` assignments total V, fitting cleanly in `int`. For unusual streaming or partitioned scales, verify index bounds.

### Comparison Against Slow Vertex/Edge Deletion

Articulation points can be found by deleting each vertex and running BFS/DFS to count components, and bridges by deleting each edge likewise. One BFS/DFS takes O(V+E), so:

- Testing all V vertices: **O(V(V+E))**.
- Testing all E edges: **O(E(V+E))**.
- Combined oracle bound: **O((V+E)(V+E))** loosely.

This is easy to understand and great as a **small-graph test oracle**, yet impractical as the main algorithm on large graphs. Low-link DFS finds all cuts and bridges in a single linear pass.

## 12. Edge Cases and Definition Boundaries

### 12.1. Disconnected Graphs

Do not run DFS only from vertex 0. An outer loop must inspect **every unvisited vertex**, because each connected component has its own blocks and articulation points. Each DFS tree has its own **root** and root child count.

### 12.2. Isolated Vertices

No edges push onto the stack, so edge-popping alone creates no block. Under the singleton-block convention, add `{u}` explicitly for each isolated vertex. A problem asking only for "edge-containing biconnected components" may omit singletons, so state the convention clearly.

### 12.3. Single-Edge Graph

In `K₂` with vertices 0,1, neither vertex is an articulation point, since deleting one leaves one vertex—component count **does not increase**. Yet edge `0–1` is a **bridge**. V-BCC returns block `{0,1}`, while E-BCC returns `{0}` and `{1}`. Thus having a bridge **does not imply** its endpoints are articulation points.

### 12.4. Simple Cycle

A cycle of length at least 3 has no bridges or articulation points, so the whole cycle is **one** V-BCC as well as **one** E-BCC. For example, cycle `0–1–2–3–0` yields `{0,1,2,3}` in both.

### 12.5. Star Graph

For a star with center 0 joined to leaves 1,2,3,4:

- Center 0 is an articulation point; leaves are not.
- All four edges are bridges.
- V-BCCs are the K₂ blocks: `{0,1}`, `{0,2}`, `{0,3}`, `{0,4}`.
- E-BCCs are five singletons: every vertex stands alone once bridges are removed.

### 12.6. Parallel Edges

In a **multigraph**, two parallel edges `u–v` provide an alternate path if **one** edge is removed, so neither is a bridge. If DFS checks only `v==parent[u]` and skips **all** edges to the parent, it **misses the parallel back edge** and miscomputes `low`.

You must distinguish by **parent edge ID**, skipping only the exact tree edge traversed; remaining parallel edges act as back edges. However, to avoid ambiguity over self-loop block conventions, **the demo Java program rejects multigraphs** rather than claiming full multigraph handling.

### 12.7. Self-Loops

A self-loop `u–u` never connects distinct vertices and is never a bridge, yet how a self-loop is assigned to blocks varies by multigraph block definition. Without strict rules, self-loops are easily left on the edge stack or assigned to wrong blocks. The demo rejects self-loops at graph construction.

### 12.8. Directed Graphs

V-BCC/E-BCC decomposition here applies strictly to **undirected graphs**. Directed graphs have **strongly connected components (SCCs)**, **strong articulation points / strong bridges**, and **2-vertex/2-edge strong connectivity**, whose criteria and algorithms cannot be copied from undirected low-link. With one-way arcs, first confirm which component definition is required.

### 12.9. Real-World Networks

Articulation points can model routers/switches/intersections; bridges can model single-link bottlenecks. In real networks, however, links may carry backups, varying capacities, or routing policies. Topological Tarjan assesses graph connectivity strictly by vertices and edges, **not** bandwidth or routing preferences. Structural "redundancy" does not automatically guarantee throughput.

## 13. Common Mistakes

1. **Conflating the two types of BCC.** Bowtie has two V-BCCs yet one E-BCC.
2. **Treating V-BCCs as a vertex partition.** Articulation points belong to multiple blocks.
3. **Forgetting that a bridge is still a K₂ block** under block decomposition.
4. **Omitting isolated vertices** when singleton blocks are expected.
5. **Using `low[v]>tin[u]` to pop V-BCCs.** The right condition is `low[v]>=tin[u]`; strict `>` is for bridges.
6. **Applying the non-root articulation check to the DFS root**, falsely marking a single-child root.
7. **Forgetting to count direct DFS children separately for each root** in disconnected graphs.
8. **Marking a root as an articulation point merely because it closes a block**, even when it does not split the graph.
9. **Forgetting to push tree edges before recursing**, dropping edges from blocks.
10. **Not pushing back edges to ancestors onto the edge stack**, splitting cycles improperly.
11. **Pushing edges to already-processed descendants**, duplicating edges and corrupting blocks.
12. **Popping until a vertex instead of exact tree edge ID**, grabbing wrong block boundaries.
13. **Forgetting `low[u]=min(low[u],low[v])` after returning from a child.**
14. **Forgetting to update `low[u]` on back edges**, treating cycles as containing bridges.
15. **Skipping all edges to parent in a multigraph**, losing parallel edges.
16. **Running DFS from a single vertex**, missing other connected components.
17. **Using `tin` as shortest distance**, when it is only DFS discovery order.
18. **Equating one cycle with one block** when multiple cycles share a 2-connected region without articulation points.
19. **Concluding two triangles sharing one vertex form one V-BCC** because there are no bridges.
20. **Deleting articulation points from all blocks except one**, leaving blocks missing edges.
21. **Assuming bridge endpoints are always articulation points**; K₂ is the counterexample.
22. **Claiming the entire program is O(V+E) while sorting outputs**, ignoring normalization overhead.
23. **Using recursive DFS on very long paths without considering `StackOverflowError`.**
24. **Applying undirected Tarjan rules to directed graphs**, confusing them with SCCs.
25. **Testing only connected cyclic graphs**, skipping chains, stars, singletons, and disconnected graphs.
26. **Confusing the block-cut tree with the bridge tree**, breaking reductions when articulation points exist without bridges.

## 14. Testing and Counterexamples

A strong test suite distinguishes all phenomena:

| Case | V-BCCs | Articulation points | Bridges | E-BCCs |
| --- | --- | --- | --- | --- |
| No vertices | Empty | Empty | Empty | Empty |
| One isolated vertex | One singleton | None | None | One singleton |
| Single edge K₂ | One K₂ block | None | One bridge | Two singletons |
| 4-vertex path | Three K₂ blocks | Two middle vertices | Three bridges | Four singletons |
| 4-vertex cycle | One 4-vertex block | None | None | One 4-vertex group |
| 5-vertex star | Four K₂ blocks | Star center | Four bridges | Five singletons |
| Two triangles sharing a vertex | Two blocks sharing center | Center | None | One 5-vertex group |
| Two triangles joined by a bridge | Two triangle blocks + bridge block | Bridge endpoints | Connecting bridge | Two triangle groups |

**Independent verification:** on small graphs, count initial connected components `k`; for each vertex `v`, remove `v` and incident edges and recount `k_v`; `v` is an articulation point iff `k_v>k`. Similarly, remove each edge `e`; `e` is a bridge iff `k_e>k`. Simple BFS counts components without relying on `low`.

**Verifying blocks:** every original edge must belong to **exactly one** V-BCC. Any edge missing from all blocks or appearing in two blocks points to a stack push/pop bug. Still, this check **does not prove maximality by itself**; pair it with DFS invariants and reference graphs featuring articulation points and cycles.

**Verifying E-BCCs:** after deleting all bridges, every pair in the same group must have a bridge-free path; distinct groups have none. Isolated vertices and bridge endpoints standing alone are valid results.

## 15. Exercises with Answers

**Exercise 1.** What is an articulation point? **Answer:** a vertex whose deletion along with all incident edges increases the number of connected components.

**Exercise 2.** What is a bridge? **Answer:** an edge whose deletion increases the number of connected components.

**Exercise 3.** In path `0–1–2`, which vertices are articulation points? **Answer:** only `1`. Both edges are bridges.

**Exercise 4.** How many V-BCCs does triangle `0–1–2–0` have? **Answer:** one block `{0,1,2}`, with no bridges or articulation points.

**Exercise 5.** Two triangles share only vertex `0`. How many V-BCCs and E-BCCs exist? **Answer:** two V-BCCs `{0,1,2}` and `{0,3,4}`; one E-BCC `{0,1,2,3,4}`.

**Exercise 6.** In the two-triangle example, why is `0` an articulation point despite having no bridges? **Answer:** deleting `0` disconnects the remaining two groups; deleting any single triangle edge still leaves an alternate path around the triangle.

**Exercise 7.** Given tree edge `u→v` with `tin[u]=4` and `low[v]=5`, is it a bridge? **Answer:** yes, since `5>4`. If `u` is not the root, `u` is also an articulation point because `5>=4`, under the stated DFS context.

**Exercise 8.** If `tin[u]=4` and `low[v]=4`, is tree edge `u–v` a bridge? **Answer:** no, because bridges require strict `>`. If `u` is not the root, `u` is still an articulation point since `>=` holds.

**Exercise 9.** A DFS root has exactly one child `v` and `low[v]>=tin[root]`. Is the root an articulation point? **Answer:** no, the root condition requires at least two DFS children; however, it still closes a block when `low[v]>=tin[root]`.

**Exercise 10.** In a graph consisting of one edge `0–1`, are either endpoints articulation points? **Answer:** no. The edge is a bridge and forms a K₂ block.

**Exercise 11.** Why can V-BCCs share a vertex yet never share an edge? **Answer:** an articulation point can join multiple blocks, whereas each edge belongs to a unique maximal block.

**Exercise 12.** When do we pop the edge stack into a block? **Answer:** after finishing DFS on a child `v` of `u` when `low[v]>=tin[u]`, pop down to and including tree edge `u–v`.

**Exercise 13.** Why push a back edge from `u` to an ancestor? **Answer:** it represents a cycle linking the subtree to the ancestor and must enter the block upon popping, while also updating `low`.

**Exercise 14.** In path `0–1–2–3`, list the blocks. **Answer:** `{0,1}`, `{1,2}`, `{2,3}`; articulation points `{1,2}`; all three edges are bridges.

**Exercise 15.** In a 4-vertex cycle, how many bridges and articulation points exist? **Answer:** both 0; every edge has an alternate cycle path, and removing any vertex leaves a path connecting the other three.

**Exercise 16.** Are isolated vertices recorded as V-BCCs? **Answer:** under this lesson's convention, yes, as singletons. Some problems list only edge-containing blocks, so check the expected format.

**Exercise 17.** Once the bridge list is found, how do we find E-BCCs? **Answer:** run BFS/DFS over the graph skipping all bridge edges; each connected set visited is an E-BCC.

**Exercise 18.** What two node types does a block-cut graph connect? **Answer:** block nodes and articulation-point nodes; an edge connects them whenever the articulation point belongs to that block.

**Exercise 19.** If the original graph is disconnected, is the block-cut graph a tree or a forest? **Answer:** a forest; each original component yields its own structural tree.

**Exercise 20.** Two parallel edges both join `u` and `v`. Should each edge be considered a bridge? **Answer:** no. Deleting one leaves the other connecting `u` and `v`. The Java code in this lesson deliberately rejects parallel-edge input.

**Exercise 21.** What is the complexity of core Tarjan low-link? **Answer:** O(V+E) time and O(V+E) space for adjacency lists, stack, results, and state arrays (excluding sorting normalization).

**Exercise 22.** Why track `parentEdge` by edge ID in DFS? **Answer:** to skip only the exact tree edge traversed, rather than mistakenly skipping parallel edges to the parent in multigraphs.

**Exercise 23.** A star graph has center 0 and four leaves. How many E-BCCs exist? **Answer:** five singleton groups, since all four edges are bridges.

**Exercise 24.** If you must answer many queries asking "which network parts separate if vertex `x` is removed?", what structure should you build after finding blocks? **Answer:** the block-cut tree/forest, paired with appropriate tree query preprocessing.

## 16. Checklist for Solving Biconnected Components Problems

1. **Does the problem ask for V-BCC or E-BCC?** If it only says "biconnected," confirm vertex- vs. edge-biconnectivity from the definition or sample output.
2. **Directed or undirected?** Low-link Tarjan here is for undirected graphs.
3. **Self-loops or parallel edges present?** If so, use multigraph-safe definitions/algorithms rather than simple-graph-only code.
4. **What is the convention for K₂ blocks and isolated vertices?** Match output format to the problem.
5. **Do all vertices have `tin` and `low`?** Initialize unvisited markers cleanly.
6. **Are all connected components covered** via an outer DFS loop?
7. **Is `parentEdge` tracked by edge ID instead of parent vertex ID** to avoid filtering wrong edges?
8. **Are tree edges and ancestor back edges pushed onto the stack exactly once?**
9. **After child `v`, is `low[u]` updated from `low[v]`?**
10. **Did you separate block closing `low[v]>=tin[u]` from bridge detection `low[v]>tin[u]`?**
11. **Do non-root vertices and DFS roots have distinct articulation rules?**
12. **When closing a block, do you pop down to exact tree edge `u–v` and collect all endpoints?**
13. **Can articulation points appear in multiple V-BCCs while each edge lies in exactly one?**
14. **If E-BCCs are needed, do you ignore all bridges and partition via BFS/DFS?**
15. **Did you distinguish the vertex-based block-cut tree from the edge-based bridge tree?**
16. **Have you tested paths, stars, cycles, bowties, K₂, isolated vertices, and disconnected graphs?**
17. **Did you account for O(V) recursion stack depth and Java output sorting costs?**

**Key takeaway:** the hardest part of biconnected components is not just running DFS, but **picking the right definition**. V-BCCs decompose into blocks that may share **articulation points**, while E-BCCs are vertex groups remaining after removing **bridges**. DFS with `tin/low` provides bridge and articulation criteria, and pairing it with an **edge stack** closes each block at the `low[child]>=tin[parent]` boundary.
