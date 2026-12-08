# Cycle Detection in Undirected Graphs

When **traversing a graph**, detecting a **cycle** is a fundamental operation: checking whether a graph is a tree/forest, verifying whether adding an edge creates a loop, or analyzing connected structures in a network. A major pitfall in **undirected graphs** is that when moving from u to v along an edge, v's adjacency list always contains the return arc back to u for that exact same edge. Seeing an already-visited vertex is **not yet** proof of a cycle if that arc simply steps back along the edge just traversed.

This lesson belongs to the **Graph Traversal** topic of Computer Science Algorithms, focusing on **Cycle Detection in Undirected Graphs**. It explains DFS, BFS, and Disjoint Set Union (DSU/Union-Find), proves correctness, distinguishes simple graphs from multigraphs with parallel edges and self-loops, analyzes O(V+E), and shows how to return a **concrete cycle witness**. The Java 17+ program below verifies all three algorithms against an independent oracle across **3,060 graphs**.

## 1. Exact Definition of a Cycle

Let G=(V,E) be an undirected graph with n=|V| vertices numbered 0 through n−1 and m=|E| **physical edges**. An undirected edge (u,v) does not distinguish connecting u to v from v to u. A path is a sequence of consecutive vertices joined by edges. In this lesson, a cycle is a **closed walk** returning to its starting vertex without repeating any **physical edge** and without repeating internal vertices.

For **simple graphs** (no self-loops, no parallel edges), a cycle has at least 3 edges. For **multigraphs**, we also account for:

- Self-loop (u,u): one edge forming a **1-edge** cycle, represented as vertex sequence `[u,u]`.
- Two **distinct** edges connecting u,v: forming a **2-edge** cycle, going from u to v via the first edge and returning via the second.
- Traversing a single edge (u,v) and immediately returning along **that same edge** is not a cycle under this definition.

Each input edge has a **unique ID**, equal to its index in the edge list. If two input entries share the same endpoints, they are still **two distinct physical edges**.

Examples:

~~~text
A: edges = [(0,1),(1,2),(2,0)]
   Has cycle 0 -> 1 -> 2 -> 0.

B: edges = [(0,1),(1,2),(1,3)]
   No cycle: this is a tree.

C: edges = [(0,1),(0,1)]
   Has cycle 0 -> 1 -> 0, using ID 0 and ID 1.

D: edges = [(0,0)]
   Has a self-loop, which is a length-1 cycle.
~~~

**Empty graph:** `n=0, m=0` is valid per the demo API and returns `false`. With `n>0` and no edges, the graph consists of isolated vertices and also has no cycles.

## 2. Trees, Forests, and the Role of Cycles

An undirected graph **containing no cycles** is called a **forest**. Each connected component of a forest is a tree; if the entire graph is connected and has at least one vertex, that forest is a **tree**.

Common applications include checking whether a network already contains loops, detecting duplicate edge data, maintaining a forest while adding edges in Kruskal's algorithm, or outputting a closed path certifying that a structure is not a forest. Merely confirming a cycle exists differs from **finding a shortest cycle**: the first cycle discovered by DFS is not guaranteed to be shortest.

If a graph has multiple connected components, **one component containing a cycle** suffices to return `true`. This is why DFS/BFS must run from **every unvisited vertex**, not only from vertex 0.

## 3. Adjacency Lists and Edge IDs

For a physical edge with ID e connecting u and v, the undirected graph's adjacency list adds two arcs:

~~~text
adj[u].add((to=v, edgeId=e))
adj[v].add((to=u, edgeId=e))
~~~

Both arcs represent **one physical edge** and must share the **same ID**. If two parallel edges connect u-v, they have distinct IDs and each produces two arcs.

For a self-loop `(u,u)`, the snippet adds two entries to **the same `adj[u]`**, sharing one ID. We do not miscount those two entries as two physical edges. The structure uses O(n+m) memory: n lists and 2m adjacency entries.

**Clear distinction:**

- `Edge(u,v)` is one physical edge appearing once in the input list.
- `Arc(to,id)` is one traversal direction of that edge, appearing twice per edge.
- `parentEdge[v]` is the ID of the **edge that discovered v**, not merely the vertex label that discovered v.

Keeping `parentEdge` makes this lesson's DFS/BFS work accurately even on multigraphs.

## 4. DFS with Parent Edge: Three Cases When Inspecting an Arc

Depth-First Search (DFS) marks `visited` on first vertex discovery. Each non-root vertex enters the DFS tree across an edge with ID `parentEdge[v]`. At v, inspect adjacent arc `(v,w,e)`:

1. If `e == parentEdge[v]`, this is the **return arc along the exact tree edge** used to reach v. Skip it; do not report a cycle.
2. If `e != parentEdge[v]` and w is unvisited, use e to discover w, set `parent[w]=v`, `parentEdge[w]=e`, and continue DFS.
3. If `e != parentEdge[v]` and w is already visited, a **non-tree DFS edge** connects v to an already-discovered vertex, forming a cycle. Stop and return `true` or reconstruct a witness cycle.

In standard DFS on an undirected graph, the non-tree edge examined in case 3 connects v to an **ancestor still on the DFS path**, or to v itself for a self-loop. Thus the DFS-tree path from that ancestor to v, plus the non-tree edge, forms a valid closed walk.

**Why not check `visited[w]` alone?** In a tree with just edge `0–1`, moving from 0 to 1 means return arc `1→0` definitely sees 0 already visited. Reporting a cycle there would falsely mark every tree with edges as cyclic.

## 5. Counterexample: Checking Parent Vertex Fails on Parallel Edges

For **simple** graphs, people often write the skip condition as `w == parentVertex[v]`. With at most one edge between any pair of vertices, that works under that assumption.

However, in a multigraph:

~~~text
Edge ID0: 0 ----- 1
Edge ID1: 0 ----- 1

DFS goes 0 -> 1 via ID0.
At 1:
  - arc 1 -> 0 with ID0: must skip, it is the tree edge;
  - arc 1 -> 0 with ID1: is a DIFFERENT edge and forms a cycle.
~~~

Skipping every arc pointing back to **parent vertex 0** skips both ID0 and ID1 and returns `false`: wrong. Skipping only the arc whose **ID equals `parentEdge[1]`** is right.

Similarly, arbitrarily using a `Set` to drop edges with identical endpoints erases two-edge cycles in a multigraph. Only deduplicate duplicate edges if the **problem defines the graph as simple** and specifies input sanitization.

## 6. Cycle-Detection DFS Pseudocode

The recursive version can be written concisely:

~~~text
dfs(v, incomingEdge):
    visited[v] = true

    for (w, edgeId) in adj[v]:
        if edgeId == incomingEdge:
            continue

        if not visited[w]:
            if dfs(w, edgeId):
                return true
        else:
            return true

    return false

hasCycle:
    for root = 0 .. n-1:
        if not visited[root] and dfs(root, -1):
            return true
    return false
~~~

Roots use `incomingEdge=−1`, never colliding with real edge IDs `0..m−1`. The outer loop covers **all connected components**, so cycles in other components are never missed just because traversal started elsewhere.

With recursive DFS on a very long path, Java's call stack can reach O(n) depth and throw `StackOverflowError`. The complete code uses **iterative DFS with `ArrayDeque`**, keeping the same logic while explicitly managing the stack and adjacency scan indices.

## 7. Iterative DFS and Stack Invariants

A proper iterative DFS maintains:

~~~text
stack         vertices on the active DFS path;
nextArc[v]    index of the next unprocessed adjacency entry at v;
visited[v]    whether v has been discovered;
parent[v]     vertex that discovered v, or -1 if root;
parentEdge[v] ID of the edge that discovered v, or -1 if root.
~~~

At each step, inspect `stack.peek()`:

- If no adjacency entries remain at v, pop v from the active path.
- Otherwise, read the entry at `nextArc[v]` and increment the pointer.
- Skip specifically the entry whose ID equals `parentEdge[v]`.
- If w is undiscovered, mark immediately, record parent metadata, and push w; do not pop v yet.
- If w is already discovered across another edge, a cycle witness is found.

**Invariants:** each vertex is marked once, pushed once, and each adjacency entry is read at most once. Keeping the parent vertex on the stack until all its entries finish ensures non-tree edges in an undirected graph connect to active ancestors.

If a stack simply pushes **all neighbors** at once, parent relations may no longer match recursive DFS. A boolean-only algorithm could still be crafted correctly another way, yet **reconstructing a cycle along ancestor chains** relies on the proper DFS invariant.

## 8. Cycle Reconstruction: Vertices and Edge IDs

When a non-tree edge connects v to ancestor w, save `closingEdge` as that edge's ID. Walk backward through `parent[v]`, `parent[parent[v]]`, ... up to w, collecting `parentEdge` IDs along the tree path; then reverse and append `closingEdge`.

~~~text
Tree path: w -> ... -> v
Non-tree edge: v -> w

Cycle:
vertices = [w, ..., v, w]
edgeIds  = [tree edge IDs, closingEdge]
~~~

Triangle example with `ID0=(0,1), ID1=(1,2), ID2=(2,0)`:

~~~text
vertices = [0, 1, 2, 0]
edgeIds  = [0, 1, 2]
~~~

For a self-loop: `vertices=[u,u]`, `edgeIds=[idOfLoop]`.

For two parallel edges: `vertices=[u,v,u]`, `edgeIds=[id0,id1]`, two **distinct** IDs.

Recording vertices alone is insufficient for multigraphs: `[u,v,u]` could represent going out and back along **the exact same single edge** unless IDs are checked; that case is **not a valid cycle**.

## 9. How to Verify a Cycle Witness

If an algorithm returns a witness with L edges, check:

1. `L≥1`; `vertices` has length `L+1` and `edgeIds` has length `L`.
2. Start vertex equals end vertex.
3. Every edge ID is in `[0,m−1]` and every vertex is in `[0,n−1]`.
4. The actual edge at `edgeIds[i]` connects `vertices[i]` and `vertices[i+1]`, regardless of direction.
5. No edge ID is reused inside the cycle.
6. No internal vertex repeats, except for the required repetition of the start vertex at the end.

These rules accept 1-edge loops (self-loops) and 2-edge parallel cycles, while rejecting reusing **the same edge** twice. `checkWitness` in the Java program runs these checks whenever DFS returns `true`.

If DFS returns `false`, both witness arrays must be empty. This clarifies via the API that no closed walk was detected.

## 10. Proof That DFS Cycle Detection Is Correct

**Soundness (no false positives):** the algorithm skips the exact tree edge used to enter v. When meeting another arc from v to an already-visited w, undirected DFS properties guarantee w is an ancestor of v or v itself. The tree path from w to v repeats no vertices; the non-tree arc is a physical edge distinct in ID from the skipped tree edge. Together they form a cycle. For a self-loop, the tree path has length 0 and the loop edge itself forms the cycle.

**Completeness (no missed cycles):** suppose the graph has a cycle yet DFS traverses all components without seeing a non-tree edge. Then every graph edge is a DFS tree edge; the DFS tree-edge set is a **forest** and thus acyclic. Contradiction. Because the outer loop visits every unvisited root, cycles in other components are also checked.

The iterative version using `nextArc` replicates the exact dependency order of recursive DFS, so the ancestor invariant and proof carry over unchanged.

## 11. BFS Detects Cycles Similarly, Yet Reconstructs Differently

Breadth-First Search (BFS) uses a queue. Required arrays are `visited[v]` and `parentEdge[v]`:

~~~text
For each unvisited root:
    visited[root] = true
    queue.add(root)

    while queue not empty:
        v = queue.remove()
        for each arc (v,w,e):
            if e == parentEdge[v]:
                continue
            if not visited[w]:
                visited[w] = true
                parentEdge[w] = e
                queue.add(w)
            else:
                return true
~~~

Just like DFS, checking by edge ID handles self-loops and parallel edges properly. In BFS, a non-tree arc connecting two vertices in the same BFS tree component forms a loop; the algorithm never mistakes the return arc of the **parent edge itself**.

**Difference from DFS:** when BFS sees an already-visited neighbor, that neighbor is not necessarily an ancestor on a single active stack path. Thus DFS's parent-walk reconstruction cannot be copied verbatim to BFS. To print a cycle from BFS, trace paths from both endpoints of the non-tree edge up to their **lowest common ancestor**, then join those two paths with the non-tree edge.

BFS repeats from every unvisited root for disconnected graphs; with adjacency lists it runs in **O(n+m) time** and O(n+m) total space including graph storage.

## 12. DSU/Union-Find: An Edge-Addition Perspective

When input is an edge list, DSU fits very well. Initially every vertex is its own set. When reading edge `(u,v)`:

- If `find(u)` differs from `find(v)`, u and v lie in different components. Union the two sets; this edge creates no cycle.
- If `find(u)` equals `find(v)`, a path between u and v already exists through earlier edges; adding this new edge creates a cycle. Return `true`.

~~~text
DSU starts with n singleton sets

for each physical edge (u,v):
    if find(u) == find(v):
        return true
    union(u,v)

return false
~~~

**Self-loop:** `u=v`, so `find` matches immediately on that edge. **Parallel edges:** the first edge merges the endpoints; the second edge sees both already in the same set and reports a cycle. **Multiple components:** DSU handles them naturally without needing DFS/BFS root loops.

The code uses **path compression** and **union by size**, giving O(n+mα(n)) total time and O(n) auxiliary space, where α is the extremely slow-growing inverse Ackermann function. No adjacency list needs to be built if an edge list is already given.

**Limitation:** standard DSU excels at **edge insertions**; it does not support arbitrary edge deletions to maintain partitions. Nor does it directly store paths to print a concrete cycle.

## 13. Proof of DSU's Cycle Condition

Invariant before each edge: DSU sets match the exact **connected components of the graph formed by edges added so far**, and if no cycle has been reported yet, those edges form a forest.

If endpoints u,v lie in different components, no path existed between them previously; joining them with one edge creates a larger tree without cycles.

If they already share a component, a simple path from u to v already exists in the forest; adding the new physical edge closes a cycle. When `u=v`, the loop edge itself is the cycle.

Therefore, DSU returns `true` **exactly when** an added edge connects two already-connected vertices; if all edges are processed without triggering this, every edge connected distinct components, forming a forest with no cycles.

This proof also highlights why **physical edge IDs** matter. Both arcs of one undirected edge must never be unioned twice as if they were two edges: DSU's input must process **each physical edge exactly once**.

## 14. Comparing the Three Algorithms

| Criterion | Parent-Edge DFS | Parent-Edge BFS | DSU |
| --- | --- | --- | --- |
| Convenient input | Adjacency list | Adjacency list | Edge list |
| Detects cycles? | Yes | Yes | Yes |
| Produces cycle witness | Easy via `parent`/stack | Must join two parent paths | Needs extra structure |
| Disconnected graphs | Loop all roots | Loop all roots | Natural |
| Self-loops / parallel edges | Handled via edge ID | Handled via edge ID | Handled per physical edge |
| Incremental edge additions | Usually needs re-traversal | Similar | Very well suited |
| Online edge deletions | No direct support | No direct support | Not supported in standard DSU |
| Time | O(n+m) | O(n+m) | O(n+mα(n)) |
| Space beyond input list | O(n+m) if building adjacency | O(n+m) if building adjacency | O(n) |

When only a **boolean** is needed from an edge list, DSU can be the cleanest. If asked to return **an actual cycle**, DFS with `parentEdge` reconstructs it easily. BFS is helpful if shortest edge distances from a source are also needed, though the demo uses BFS solely for boolean cycle detection.

**Do not apply directly to directed graphs:** seeing a visited non-parent or DSU connecting two undirectedly-connected vertices is not the criterion for directed cycles. Directed graphs require checking edges back to an active DFS stack state (gray), or topological sorting.

## 15. Forest Theorem and Edge Count

For an undirected graph with n vertices, m physical edges, and c connected components, acyclicity is equivalent to:

~~~text
G has no cycles  <=>  m = n - c.
~~~

In a forest, each component with k vertices is a tree with `k−1` edges; summing across all components gives `m=Σ(k−1)=n−c`. Conversely, connecting k vertices in a component requires at least `k−1` edges. If the whole graph has total `n−c`, no component can have extra edges, so every component is a tree.

**Careful:** knowing `m=n−1` is **not sufficient** to conclude a graph is a tree unless connectivity is also known. A triangle on `{0,1,2}` plus an isolated vertex 3 has `n=4, m=3=n−1`, yet contains a cycle.

The theorem still holds for multigraphs if m counts **physical edges**: self-loops raise m without increasing connectivity, and parallel edges also add surplus edges, indicating a cycle.

For `n≥1`, a **connected** graph with `m=n−1` is a tree. For `n=0`, keep the empty-graph convention `c=0` so `m=n−c` remains consistent.

## 16. Complete Java 17+ Program

Save as **UndirectedCycleDetection.java**. The program provides three public methods:

- `dfsCycle(n,edges)`: iterative DFS using `nextArc` and `parentEdge`, returning `CycleResult` with cycle boolean and **vertex/edge-ID** arrays for a cycle if one exists.
- `bfsHasCycle(n,edges)`: BFS using `parentEdge`, returning a boolean.
- `dsuHasCycle(n,edges)`: DSU with path compression and union by size, returning a boolean.

It also includes **`oracleByRemovingEdge`** dedicated to verification, and **`checkWitness`** verifying that any returned cycle uses distinct edge IDs, is closed, and repeats no internal vertices.

Input contract: `n≥0`, non-null edge list, non-null edges, endpoints in `0..n−1`; **self-loops and parallel edges allowed**. Does not mutate input lists. When `n=0` with an empty list, returns `false`. The record defensively clones arrays in both constructor and accessors so external callers cannot mutate internal state.

~~~java
import java.util.ArrayDeque;
import java.util.ArrayList;
import java.util.Arrays;
import java.util.Collections;
import java.util.List;
import java.util.Random;

public final class UndirectedCycleDetection {
    public record Edge(int u, int v) { }
    private record Arc(int to, int edgeId) { }

    public record CycleResult(boolean hasCycle, int[] vertices, int[] edgeIds) {
        public CycleResult {
            vertices = vertices.clone();
            edgeIds = edgeIds.clone();
        }
        @Override
        public int[] vertices() {
            return vertices.clone();
        }
        @Override
        public int[] edgeIds() {
            return edgeIds.clone();
        }
    }

    private UndirectedCycleDetection() { }

    private static void validate(int n, List<Edge> edges) {
        if (n < 0 || edges == null) {
            throw new IllegalArgumentException("n >= 0 and nonnull edges required");
        }
        for (Edge edge : edges) {
            if (edge == null || edge.u() < 0 || edge.u() >= n
                    || edge.v() < 0 || edge.v() >= n) {
                throw new IllegalArgumentException("invalid vertex endpoint");
            }
        }
    }

    private static List<List<Arc>> adjacency(int n, List<Edge> edges) {
        List<List<Arc>> adj = new ArrayList<>();
        for (int v = 0; v < n; v++) {
            adj.add(new ArrayList<>());
        }
        for (int id = 0; id < edges.size(); id++) {
            Edge e = edges.get(id);
            adj.get(e.u()).add(new Arc(e.v(), id));
            adj.get(e.v()).add(new Arc(e.u(), id));
        }
        return adj;
    }

    public static CycleResult dfsCycle(int n, List<Edge> edges) {
        validate(n, edges);
        List<List<Arc>> adj = adjacency(n, edges);
        boolean[] seen = new boolean[n];
        int[] parent = new int[n];
        int[] parentEdge = new int[n];
        int[] nextArc = new int[n];
        Arrays.fill(parent, -1);
        Arrays.fill(parentEdge, -1);
        ArrayDeque<Integer> stack = new ArrayDeque<>();

        for (int root = 0; root < n; root++) {
            if (seen[root]) {
                continue;
            }
            seen[root] = true;
            stack.push(root);
            while (!stack.isEmpty()) {
                int v = stack.peek();
                if (nextArc[v] == adj.get(v).size()) {
                    stack.pop();
                    continue;
                }
                Arc arc = adj.get(v).get(nextArc[v]++);
                if (arc.edgeId() == parentEdge[v]) {
                    continue;
                }
                int w = arc.to();
                if (!seen[w]) {
                    seen[w] = true;
                    parent[w] = v;
                    parentEdge[w] = arc.edgeId();
                    stack.push(w);
                } else {
                    return reconstruct(v, w, arc.edgeId(), parent, parentEdge);
                }
            }
        }
        return new CycleResult(false, new int[0], new int[0]);
    }

    private static CycleResult reconstruct(int from, int ancestor,
                                           int closingEdge, int[] parent,
                                           int[] parentEdge) {
        List<Integer> vertices = new ArrayList<>();
        List<Integer> edgeIds = new ArrayList<>();
        int at = from;
        vertices.add(at);
        while (at != ancestor) {
            if (at < 0 || parentEdge[at] < 0) {
                throw new AssertionError("DFS neighbor was not an ancestor");
            }
            edgeIds.add(parentEdge[at]);
            at = parent[at];
            vertices.add(at);
        }
        Collections.reverse(vertices);
        Collections.reverse(edgeIds);
        vertices.add(ancestor);
        edgeIds.add(closingEdge);
        return new CycleResult(true,
                vertices.stream().mapToInt(Integer::intValue).toArray(),
                edgeIds.stream().mapToInt(Integer::intValue).toArray());
    }

    public static boolean bfsHasCycle(int n, List<Edge> edges) {
        validate(n, edges);
        List<List<Arc>> adj = adjacency(n, edges);
        boolean[] seen = new boolean[n];
        int[] parentEdge = new int[n];
        Arrays.fill(parentEdge, -1);
        ArrayDeque<Integer> queue = new ArrayDeque<>();

        for (int root = 0; root < n; root++) {
            if (seen[root]) {
                continue;
            }
            seen[root] = true;
            queue.add(root);
            while (!queue.isEmpty()) {
                int v = queue.remove();
                for (Arc arc : adj.get(v)) {
                    if (arc.edgeId() == parentEdge[v]) {
                        continue;
                    }
                    int w = arc.to();
                    if (!seen[w]) {
                        seen[w] = true;
                        parentEdge[w] = arc.edgeId();
                        queue.add(w);
                    } else {
                        return true;
                    }
                }
            }
        }
        return false;
    }

    private static final class DSU {
        private final int[] parent;
        private final int[] size;

        DSU(int n) {
            parent = new int[n];
            size = new int[n];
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
            int rootA = find(a);
            int rootB = find(b);
            if (rootA == rootB) {
                return false;
            }
            if (size[rootA] < size[rootB]) {
                int tmp = rootA;
                rootA = rootB;
                rootB = tmp;
            }
            parent[rootB] = rootA;
            size[rootA] += size[rootB];
            return true;
        }
    }

    public static boolean dsuHasCycle(int n, List<Edge> edges) {
        validate(n, edges);
        DSU dsu = new DSU(n);
        for (Edge edge : edges) {
            if (!dsu.union(edge.u(), edge.v())) {
                return true;
            }
        }
        return false;
    }

    private static boolean oracleByRemovingEdge(int n, List<Edge> edges) {
        for (int removed = 0; removed < edges.size(); removed++) {
            Edge targetEdge = edges.get(removed);
            if (targetEdge.u() == targetEdge.v()) {
                return true;
            }
            boolean[] seen = new boolean[n];
            ArrayDeque<Integer> queue = new ArrayDeque<>();
            seen[targetEdge.u()] = true;
            queue.add(targetEdge.u());
            while (!queue.isEmpty()) {
                int vertex = queue.remove();
                for (int id = 0; id < edges.size(); id++) {
                    if (id == removed) {
                        continue;
                    }
                    Edge e = edges.get(id);
                    int neighbor = -1;
                    if (e.u() == vertex) {
                        neighbor = e.v();
                    } else if (e.v() == vertex) {
                        neighbor = e.u();
                    }
                    if (neighbor >= 0 && !seen[neighbor]) {
                        seen[neighbor] = true;
                        queue.add(neighbor);
                    }
                }
            }
            if (seen[targetEdge.v()]) {
                return true;
            }
        }
        return false;
    }

    private static void checkWitness(int n, List<Edge> edges,
                                     CycleResult result) {
        int[] vertices = result.vertices();
        int[] ids = result.edgeIds();
        if (!result.hasCycle()) {
            if (vertices.length != 0 || ids.length != 0) {
                throw new AssertionError("cycle absent but witness nonempty");
            }
            return;
        }
        if (ids.length < 1 || vertices.length != ids.length + 1
                || vertices[0] != vertices[vertices.length - 1]) {
            throw new AssertionError("malformed closed cycle");
        }
        boolean[] usedEdge = new boolean[edges.size()];
        boolean[] usedVertex = new boolean[n];
        for (int i = 0; i < ids.length; i++) {
            int u = vertices[i], v = vertices[i + 1], id = ids[i];
            if (u < 0 || u >= n || v < 0 || v >= n
                    || id < 0 || id >= edges.size()
                    || usedEdge[id] || usedVertex[u]) {
                throw new AssertionError("repeated or invalid cycle member");
            }
            Edge edge = edges.get(id);
            if (!((edge.u() == u && edge.v() == v)
                    || (edge.u() == v && edge.v() == u))) {
                throw new AssertionError("witness edge does not connect vertices");
            }
            usedEdge[id] = true;
            usedVertex[u] = true;
        }
    }

    private static void compare(int n, List<Edge> edges) {
        boolean expected = oracleByRemovingEdge(n, edges);
        CycleResult dfs = dfsCycle(n, edges);
        boolean bfs = bfsHasCycle(n, edges);
        boolean dsu = dsuHasCycle(n, edges);
        if (dfs.hasCycle() != expected || bfs != expected || dsu != expected) {
            throw new AssertionError("cycle mismatch: n=" + n
                    + " edges=" + edges);
        }
        checkWitness(n, edges, dfs);
    }

    private static void verify() {
        int simpleCases = 0;
        for (int n = 0; n <= 5; n++) {
            List<Edge> possible = new ArrayList<>();
            for (int a = 0; a < n; a++) {
                for (int b = a + 1; b < n; b++) {
                    possible.add(new Edge(a, b));
                }
            }
            int selections = 1 << possible.size();
            for (int mask = 0; mask < selections; mask++) {
                List<Edge> edges = new ArrayList<>();
                for (int id = 0; id < possible.size(); id++) {
                    if ((mask & (1 << id)) != 0) {
                        edges.add(possible.get(id));
                    }
                }
                compare(n, edges);
                simpleCases++;
            }
        }

        int multiCases = 0;
        for (int n = 0; n <= 3; n++) {
            List<Edge> possible = new ArrayList<>();
            for (int a = 0; a < n; a++) {
                for (int b = a; b < n; b++) {
                    possible.add(new Edge(a, b));
                }
            }
            int selections = 1;
            for (int i = 0; i < possible.size(); i++) {
                selections *= 3;
            }
            for (int code = 0; code < selections; code++) {
                List<Edge> edges = new ArrayList<>();
                int value = code;
                for (Edge edge : possible) {
                    int copies = value % 3;
                    value /= 3;
                    for (int count = 0; count < copies; count++) {
                        edges.add(edge);
                    }
                }
                compare(n, edges);
                multiCases++;
            }
        }

        int randomCases = 0;
        Random random = new Random(2682026L);
        for (int n = 4; n <= 9; n++) {
            for (int trial = 0; trial < 200; trial++) {
                int m = random.nextInt(2 * n + 4);
                List<Edge> edges = new ArrayList<>();
                for (int id = 0; id < m; id++) {
                    edges.add(new Edge(random.nextInt(n), random.nextInt(n)));
                }
                compare(n, edges);
                randomCases++;
            }
        }

        try {
            dfsCycle(-1, List.of());
            throw new AssertionError("negative vertex count accepted");
        } catch (IllegalArgumentException expected) {
        }
        try {
            bfsHasCycle(2, List.of(new Edge(0, 2)));
            throw new AssertionError("out-of-range endpoint accepted");
        } catch (IllegalArgumentException expected) {
        }
        try {
            dsuHasCycle(1, null);
            throw new AssertionError("null edge list accepted");
        } catch (IllegalArgumentException expected) {
        }
        if (dfsCycle(3, List.of(new Edge(0, 1))).hasCycle()
                || !dfsCycle(1, List.of(new Edge(0, 0))).hasCycle()
                || !dfsCycle(2, List.of(
                        new Edge(0, 1), new Edge(0, 1))).hasCycle()) {
            throw new AssertionError("basic forest/loop/parallel case failed");
        }

        System.out.println("Verified " + simpleCases
                + " simple graphs: PASS");
        System.out.println("Verified " + multiCases
                + " small multigraphs: PASS");
        System.out.println("Verified " + randomCases
                + " seeded multigraphs: PASS");
        System.out.println("Boundary and cycle-witness checks: PASS");
    }

    public static void main(String[] args) {
        List<Edge> triangle = List.of(
                new Edge(0, 1), new Edge(1, 2), new Edge(2, 0),
                new Edge(3, 4), new Edge(4, 5));
        CycleResult found = dfsCycle(6, triangle);
        System.out.println("Triangle DFS cycle: " + found.hasCycle());
        System.out.println("Triangle DFS vertices: "
                + Arrays.toString(found.vertices()));
        System.out.println("Triangle DFS edge IDs: "
                + Arrays.toString(found.edgeIds()));
        System.out.println("Triangle BFS cycle: "
                + bfsHasCycle(6, triangle));
        System.out.println("Triangle DSU cycle: "
                + dsuHasCycle(6, triangle));

        List<Edge> tree = List.of(new Edge(0, 1),
                new Edge(1, 2), new Edge(1, 3));
        System.out.println("Tree DFS/BFS/DSU: "
                + dfsCycle(4, tree).hasCycle() + "/"
                + bfsHasCycle(4, tree) + "/"
                + dsuHasCycle(4, tree));

        CycleResult parallel = dfsCycle(2, List.of(
                new Edge(0, 1), new Edge(0, 1)));
        System.out.println("Parallel edges cycle: " + parallel.hasCycle()
                + ", vertices=" + Arrays.toString(parallel.vertices())
                + ", edgeIds=" + Arrays.toString(parallel.edgeIds()));

        CycleResult loop = dfsCycle(1, List.of(new Edge(0, 0)));
        System.out.println("Self-loop cycle: " + loop.hasCycle()
                + ", vertices=" + Arrays.toString(loop.vertices())
                + ", edgeIds=" + Arrays.toString(loop.edgeIds()));
        System.out.println("Empty graph cycle: "
                + dfsCycle(0, List.of()).hasCycle());

        verify();
    }
}
~~~

Compile and run with JDK 17 or newer:

~~~bash
javac UndirectedCycleDetection.java
java UndirectedCycleDetection
~~~

Exact stdout from running `main`, verified:

~~~text
Triangle DFS cycle: true
Triangle DFS vertices: [0, 1, 2, 0]
Triangle DFS edge IDs: [0, 1, 2]
Triangle BFS cycle: true
Triangle DSU cycle: true
Tree DFS/BFS/DSU: false/false/false
Parallel edges cycle: true, vertices=[0, 1, 0], edgeIds=[0, 1]
Self-loop cycle: true, vertices=[0, 0], edgeIds=[0]
Empty graph cycle: false
Verified 1100 simple graphs: PASS
Verified 760 small multigraphs: PASS
Verified 1200 seeded multigraphs: PASS
Boundary and cycle-witness checks: PASS
~~~

In the example, the triangle edges are ID0=(0,1), ID1=(1,2), ID2=(2,0), so DFS reports `[0,1,2,0]` and IDs `[0,1,2]`. Changing edge order in the list still gives a correct answer, though the **first witness** may differ. DSU and BFS only report `true/false`, not printing a cycle directly.

## 17. Independent Oracle: Removing One Edge and Checking Connectivity

A physical edge `e=(u,v)` belongs to a cycle **if and only if** deleting edge e leaves endpoints u,v **still connected** via the remaining edges.

**Proof:** if e lies on a cycle, the rest of the cycle is a path connecting u-v without e. Conversely, if a path connects u-v without e, adding e creates a closed walk without repeating edges; take a simple path if needed. For a self-loop `u=v`, that edge itself is a cycle; for two parallel edges, removing one still leaves the other directly connecting u-v.

The oracle tries each edge in the list, skips **that exact edge ID**, and uses a queue to check whether a path remains from the first endpoint to the second. This test **does not depend on DFS/BFS parent-edge rules or on DSU**.

The oracle is intentionally slow: each queue pop scans the entire list of m edges, repeated across m candidate deletions. Its coarse **O(nm²)** bound in the demo suffices to show why it is unsuitable for large graphs. It serves strictly to verify small n,m; real algorithms should use O(n+m) DFS/BFS or near-linear DSU.

## 18. Exhaustive Testing on 1,100 Simple Graphs

For an n-vertex simple undirected graph, there are `n(n−1)/2` possible edges, each either present or absent. Thus total labeled graphs for n from 0 to 5:

~~~text
n = 0: 2^0  =    1
n = 1: 2^0  =    1
n = 2: 2^1  =    2
n = 3: 2^3  =    8
n = 4: 2^6  =   64
n = 5: 2^10 = 1024

Total: 1+1+2+8+64+1024 = 1100 graphs.
~~~

For each graph, `verify` compares DFS, BFS, and DSU against the edge-removal oracle. When DFS reports `true`, `checkWitness` validates the cycle's edges and vertices. When DFS reports `false`, both witness arrays are verified empty.

This suite includes the empty graph, isolated vertices, forests, trees, triangles, multiple cycles, and disconnected components. **It does not yet cover** self-loops or parallel edges, because those are simple graphs; hence the lesson also includes a multigraph test suite.

## 19. Exhaustive Testing on 760 Small Multigraphs

For `n=0..3`, consider all unordered endpoint pairs `a≤b`, including `a=b` for self-loops. Each edge type has **0, 1, or 2 physical copies**. There are `n(n+1)/2` edge types, yielding:

~~~text
n = 0: 3^0 =   1
n = 1: 3^1 =   3
n = 2: 3^3 =  27
n = 3: 3^6 = 729

Total: 1+3+27+729 = 760 multigraphs.
~~~

This suite directly catches bugs from comparing **`parentVertex` instead of `parentEdge`**, or dropping IDs when reading two parallel edges. It also tests single-vertex self-loops, double self-loops on one vertex, parallel edges across multiple components, and mixed configurations.

In every case, the program compares all three algorithms with the edge-removal oracle and validates DFS witnesses. The comparison covers **760 configurations**, not 760 isolated function calls.

## 20. Seeded Testing on 1,200 Additional Multigraphs

The test suite further generates **200 graphs for each `n=4..9`**, totaling `6×200=1,200` configurations, using `Random` with fixed seed `2682026`.

Each graph picks edge count in `[0,2n+3]` with endpoints sampled independently from `[0,n−1]`. This naturally generates duplicate edges, self-loops, isolated vertices, and random connected structures.

In total:

~~~text
1,100 simple graphs
  760 exhaustive small multigraphs
1,200 seeded multigraphs
----------------------------------
3,060 graphs cross-checked.
~~~

The program also tests negative n, out-of-range edge endpoints, null lists, trees, self-loops, and parallel edges. PASS lines confirm the executed test cases and **do not replace a general proof** of DFS/BFS/DSU.

## 21. Time and Space Analysis

| Approach | Data Required | Time | Auxiliary Space |
| --- | --- | --- | --- |
| Iterative DFS with adjacency list | n vertices, m physical edges | O(n+m) | O(n+m) including adjacency list |
| BFS with adjacency list | n vertices, m physical edges | O(n+m) | O(n+m) including adjacency list |
| DSU on edge list | n vertices, m physical edges | O(n+mα(n)) | O(n) |
| Edge-removal oracle scanning list per step | small n,m | Coarse O(nm²) | O(n) per reachability run |

DFS/BFS visits each vertex at most once and scans each adjacent arc once; m physical edges give 2m arcs, hence O(n+m). Iterative DFS keeps stack, `parent`, and `nextArc` in O(n), plus O(n+m) for adjacency lists.

DSU uses `parent` and `size` arrays in O(n). With path compression and union by size, amortized cost per `find/union` is O(α(n)) over a sequence of operations, where α grows extraordinarily slowly. DFS/BFS is natural when an adjacency list already exists and a cycle witness is needed; DSU fits best when only cycle detection is needed while **adding edges**.

If asked to **return all cycles** or the **shortest cycle**, complexity differs; never generalize the O(n+m) bound of detecting one cycle to harder output requirements.

## 22. Common Mistakes and Practice Exercises

**Common mistakes:**

1. Reporting a cycle immediately upon seeing a visited neighbor without skipping the return arc along the tree edge.
2. Skipping all arcs pointing to the **parent vertex**, missing parallel-edge cycles.
3. Treating both undirected arcs of one edge as two independent physical edges.
4. Deduplicating edges when the problem permits multigraphs.
5. Forgetting self-loops or failing to reject out-of-range endpoints.
6. Traversing only the component of vertex 0, missing cycles in other components.
7. Using BFS `parent` like a DFS ancestor when building a witness without computing LCA.
8. Printing a closed vertex sequence without checking distinct physical edge IDs.
9. Dropping the DFS stack when mimicking recursion, breaking the ancestor invariant.
10. Treating `m=n−1` as enough to conclude a graph is a tree even when disconnected.
11. Using DSU for **edge deletions** as if `union` had a direct inverse.
12. Applying undirected cycle logic to directed graphs.
13. Assuming DFS finds the shortest cycle instead of an arbitrary cycle.
14. Ignoring call stack depth if using recursive DFS for large n.
15. Testing only cyclic graphs, neglecting trees/forests and boundary cases.

**Exercise 1 — Parent Edge:** build the adjacency list for tree `0–1–2`. Trace DFS from 0, recording `visited` and `parentEdge` at each vertex; explain why the arc returning to the parent does not create a cycle.

**Exercise 2 — Parallel Edges:** given `n=2` and edges `ID0=(0,1), ID1=(0,1)`. Trace ID-based DFS and verify it finds cycle `[0,1,0]`; then try replacing `parentEdge` with `parentVertex` and pinpoint where it fails.

**Exercise 3 — Multiple Components:** one component `0–1–2` is a tree, the other `3–4–5–3`. Trace BFS/DFS over roots and confirm the cycle in the second component.

**Exercise 4 — Union-Find:** with edges `(0,1),(1,2),(3,4),(2,0)`, trace DSU components after each edge and identify the exact edge that causes a cycle.

**Exercise 5 — Self-Reconstruction:** extend BFS to return a cycle witness by finding the LCA of the two endpoints of a non-tree edge and verifying edge IDs are distinct.

**Exercise 6 — Forest Theorem:** construct a disconnected graph with `n=4, m=3` containing a cycle. Compute c and explain how `m=n−c` distinguishes forests from that graph.

**Exercise 7 — Oracle:** for `n≤4`, iterate over all edge combinations and compare the three algorithms against removing one edge and checking whether its endpoints remain connected.

**Exercise 8 — Constraints:** for very large n and `m≈n`, compare iterative vs. recursive DFS for `StackOverflowError` risk. When input is only an edge list and a boolean is needed, evaluate DSU.

**Summary:** to detect cycles in **undirected graphs**, you must distinguish returning along the **tree edge itself** from another physical edge connecting to an already-discovered vertex. **DFS and BFS** solve this using `parentEdge`; **DSU** detects when an added edge joins two already-connected vertices. Tracking distinct edge IDs makes the algorithms accurate for both self-loops and parallel edges. Analyzing traversal trees, component invariants, witness validation, and an edge-removal oracle yields a rock-solid solution—far beyond a few lines checking `visited`.
