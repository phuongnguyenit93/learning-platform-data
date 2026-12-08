# Traversal Trees, Parents, and Path Reconstruction

When **BFS** (*Breadth-First Search*) or **DFS** (*Depth-First Search*) explores a graph's vertices, we learn more than just which vertices were visited. If we record the **parent / predecessor** at the **first** discovery of each vertex, those parent–child edges form a **traversal tree** (*search tree*). Using this tree, we can **reconstruct a real path** from the starting vertex to a target vertex by following parent pointers backward to the root.

This is a foundational idea across graph algorithms: maze pathfinding, tracing a sequence of states, determining how to reach a vertex, outputting a certificate of reachability, or reconstructing a solution after traversal. However, several distinctions must be crystal clear:

- **A traversal tree is the subset of edges chosen when first discovering vertices, not necessarily the whole graph.**
- **DFS** provides one path along its exploration tree; it **does not guarantee minimum edges**.
- **BFS** on an **unweighted / equal-cost graph** yields a shortest-path tree **by edge count** from the source.
- **A disconnected graph can produce a traversal forest** when starting multiple BFS/DFS runs; specifically in directed graphs, a traversal forest is not by default a strongly connected component partition.
- Both the **source vertex** and **unreachable vertices** may have `parent=-1`, yet carry completely different meanings. You need `visited` or `distance/depth` to tell them apart.

This lesson builds from definitions to invariants, correctness proofs, pseudocode, a runnable Java 17+ program, test cases, and common pitfalls. The goal is not merely to "print a path," but to understand **why the reconstructed path is valid** and **when it is optimal**.

## 1. Concepts to Keep Separate

Given a graph \(G=(V,E)\) with vertices numbered 0 through \(V-1\).

A **path** from s to t is a sequence of vertices:

\[
s=v_0,v_1,\ldots,v_k=t,
\]

where each consecutive pair \(v_{i-1}\to v_i\) is a valid edge respecting the graph's **direction**. The number of edges on this path is **k**, while the number of vertices in the sequence is **k+1**.

In an **undirected graph**, an edge \(\{u,v\}\) allows moving in both directions. In a **directed graph**, an edge \(u\to v\) does not automatically allow moving from v back to u.

A **traversal tree from source s** is the set of edges used to **first discover** vertices reachable from s. Vertex s is the **root** and has no parent; every discovered vertex other than s has **exactly one parent**, the vertex from which the algorithm first reached it.

A **traversal forest** is the collection of multiple traversal trees created when the algorithm starts fresh passes at remaining unvisited vertices across the whole graph.

**A traversal tree does not necessarily contain all graph edges.** For instance, edges closing cycles or connecting two already-visited vertices still belong to the original graph, yet do not become parent–child edges in the traversal tree.

### Zero-Length Path Convention

A path from s to s itself has **0 edges**, represented by the list **`[s]`**. When `source==target`, a proper path-reconstruction function returns `[source]` immediately provided the source is valid. The **empty list `[]`** is reserved to indicate **no path exists** from source to target.

Agree on this convention before writing code, because many test bugs come from confusing **0 edges** with **no path**.

## 2. Graph Representation: Adjacency Lists and Edge Direction

Consider a **directed** graph of 8 vertices `0..7`, with edges **in exact insertion order**:

| Edge | Meaning |
|---|---|
| 0 → 1 | First choice from source 0 |
| 0 → 4 | Direct edge to 4 |
| 1 → 2 | Deep branch from 1 |
| 1 → 5 | Another branch from 1 |
| 2 → 3 | Continuing the deep branch |
| 3 → 4 | Reaching 4 via a detour |
| 5 → 6 | Leading to 6 |
| Vertex 7 | Isolated, no incoming/outgoing edges |

Adjacency list:

~~~text
adj[0] = [1, 4]
adj[1] = [2, 5]
adj[2] = [3]
adj[3] = [4]
adj[4] = []
adj[5] = [6]
adj[6] = []
adj[7] = []
~~~

Two notable paths from 0 to 4 exist:

~~~text
0 -> 4                   (1 edge)
0 -> 1 -> 2 -> 3 -> 4     (4 edges)
~~~

Both are valid. Yet if a **minimum-edge** path is needed, only the direct edge is optimal. If **any valid path** suffices, the algorithm may return either.

**Vertex 7** is in V even though it appears in no edges. Building a graph solely from endpoints present in the edge list while forgetting total vertex count V drops isolated vertices and breaks full-graph traversal.

## 3. Parent Vertex: Record on Discovery, Not on Every Edge Encounter

Use the array:

~~~text
parent[v] = the vertex that first led the algorithm to v
~~~

Common initialization rule:

~~~text
parent[*] = -1
visited[*] = false

visited[source] = true
parent[source] = -1
~~~

When inspecting edge \(u\to v\):

~~~text
if not visited[v]:
    visited[v] = true
    parent[v] = u
    schedule v in BFS/DFS
~~~

**The key rule is assigning `parent[v]` only when v is first discovered.** Repeatedly overwriting the parent of an already-visited vertex corrupts the original search tree; worse, parent pointers can form cycles and make path reconstruction loop infinitely.

In the example with `0→4` and `3→4`, if DFS goes through `0→1→2→3→4` first, it sets `parent[4]=3`. Later, when backtracking to 0 and checking `0→4`, v=4 is already visited, so it **does not** change the parent to 0. Reconstruction from the DFS tree still yields the detour path.

Meanwhile, BFS discovers vertex 4 **immediately while processing outgoing edges of 0** and sets `parent[4]=0`. When seeing `3→4` later, it leaves `parent[4]` unchanged as well.

### Why Must Parents Not Be Changed Arbitrarily?

Every link \(parent[v]=u\) is created at the moment u is already in the tree and v is freshly added to the tree. Thus parent edges always attach a new vertex to an existing structure. A vertex can never become its own ancestor along parent chains built under this **first discovery** rule.

Changing parents after discovery without an algorithm that updates a well-defined invariant breaks that property. Weighted shortest-path algorithms like Dijkstra or Bellman–Ford **can update predecessors when a better distance is found**, but they follow their own algorithm invariants; that is distinct from BFS/DFS trees that assign each parent once.

## 4. Depth Array and Unreachable State

To describe tree paths, we can store:

\[
depth[source]=0,
\]

\[
depth[v]=depth[u]+1
\quad\text{when v is first discovered from u}.
\]

For unreachable vertices, use:

\[
depth[v]=-1.
\]

Then:

- `depth[v]>=0` means v was discovered and has a tree path from the source to v.
- `depth[source]=0`, `parent[source]=-1` means a valid source with a 0-edge path.
- `depth[v]=-1`, `parent[v]=-1` means unreachable from the source in this traversal.
- For discovered v other than source: `parent[v]>=0` and `depth[parent[v]]=depth[v]-1`.

**Checking `parent[v]==-1` alone is insufficient** to conclude unreachable: the source also has no parent. Therefore, the Java example uses `depth=-1` to represent undiscovered; `parent` is strictly for tracing paths.

Do not confuse **depth in a DFS tree** with **graph shortest distance**. In DFS, `depth[4]=4` in our example, even though edge 0→4 exists so the minimum-edge distance is 1. Only in BFS on unweighted graphs does `depth` equal the minimum-edge shortest distance.

## 5. BFS Traversal Tree and Minimum-Edge Property

**BFS** uses a FIFO queue, exploring vertices by edge-count layers from the source.

~~~text
BFS(source):
    for every v:
        parent[v] = -1
        distance[v] = -1

    distance[source] = 0
    queue.addLast(source)

    while queue not empty:
        u = queue.removeFirst()
        for v in adj[u]:
            if distance[v] != -1:
                continue
            distance[v] = distance[u] + 1
            parent[v] = u
            queue.addLast(v)
~~~

**Mark immediately when adding v to the queue**, without waiting until v is popped. If v has multiple incoming edges, early marking ensures v is enqueued once and `parent[v]` is not overwritten by other edges.

### Tracing BFS on the Example Graph

Starting at 0:

| Dequeue Step | Vertex u | Newly Discovered Vertices | Queue After Processing |
|---:|---:|---|---|
| Init | — | 0 | `[0]` |
| 1 | 0 | 1, 4 | `[1,4]` |
| 2 | 1 | 2, 5 | `[4,2,5]` |
| 3 | 4 | None | `[2,5]` |
| 4 | 2 | 3 | `[5,3]` |
| 5 | 5 | 6 | `[3,6]` |
| 6 | 3 | None; 4 already visited | `[6]` |
| 7 | 6 | None | `[]` |

Discovery order:

~~~text
[0, 1, 4, 2, 5, 3, 6]
~~~

Result table:

| v | BFS parent | BFS distance from 0 | Reconstructed Path |
|---:|---:|---:|---|
| 0 | -1 | 0 | `[0]` |
| 1 | 0 | 1 | `[0,1]` |
| 2 | 1 | 2 | `[0,1,2]` |
| 3 | 2 | 3 | `[0,1,2,3]` |
| 4 | 0 | **1** | **`[0,4]`** |
| 5 | 1 | 2 | `[0,1,5]` |
| 6 | 5 | 3 | `[0,1,5,6]` |
| 7 | -1 | -1 | `[]` |

BFS tree (parent edges only):

~~~text
         0
        / \
       1   4
      / \
     2   5
     |   |
     3   6

7 is not in the tree from source 0
~~~

Original edge `3→4` does not appear in the BFS tree because 4 was already discovered from 0 before 3 was processed.

### Why Does BFS Give Minimum Edges?

BFS pushes vertices into the queue by layers: source has distance 0; when processing u at layer d, newly discovered vertices via edge u→v receive layer d+1. Because the queue is FIFO, **all vertices at layer d are processed before vertices at layer d+1**. When first meeting v, there cannot exist an unprocessed path shorter than `distance[v]` edges, because if a shorter path existed, its predecessor in an earlier layer would have been processed earlier and already discovered v.

By induction on layers, `distance[v]` is the **minimum number of edges** from source to v. Since `parent[v]` is assigned from a vertex at distance one less, tracing parents yields a path of exactly `distance[v]` edges.

**Applicability condition:** edges are unweighted or have **uniform single-step cost**; the goal is **fewest edges**, not minimum total weight with varying edge costs. When weights vary, plain BFS generally fails weighted shortest-path problems.

## 6. DFS Traversal Tree and Differences from BFS

**DFS** descends along the first unvisited neighbor and backtracks when a branch cannot go further.

~~~text
DFS(u):
    mark u visited
    record u

    for v in adj[u]:
        if not visited[v]:
            parent[v] = u
            depth[v] = depth[u] + 1
            DFS(v)
~~~

With the example's adjacency list starting at 0:

~~~text
0 -> 1 -> 2 -> 3 -> 4
          backtrack to 1 -> 5 -> 6
backtrack to 0: edge 0 -> 4 already visited
~~~

DFS order:

~~~text
[0, 1, 2, 3, 4, 5, 6]
~~~

DFS tree:

~~~text
0
|
1
|\
2 5
| |
3 6
|
4
~~~

DFS parent table for discovered vertices:

| v | DFS parent | DFS depth |
|---:|---:|---:|
| 0 | -1 | 0 |
| 1 | 0 | 1 |
| 2 | 1 | 2 |
| 3 | 2 | 3 |
| 4 | **3** | **4** |
| 5 | 1 | 2 |
| 6 | 5 | 3 |
| 7 | -1 | -1 |

DFS returns the path to 4 as:

~~~text
[0,1,2,3,4]   (4 edges)
~~~

BFS returns:

~~~text
[0,4]         (1 edge)
~~~

**Both paths exist in the graph**, yet only the BFS tree certifies minimum edges in this unweighted setting. A problem asking only to **find any path** may use BFS or DFS; if it asks for the **shortest path by edge count**, choose BFS.

### Does Neighbor Order Affect `parent`?

Yes. If `adj[0]` listed vertex 4 before vertex 1, even DFS would discover 4 directly from 0 and set `parent[4]=0`. In graphs with multiple paths, **DFS and BFS trees are not necessarily unique**. What is guaranteed is:

- DFS/BFS trees have properly directed edges and no parent cycles.
- BFS preserves **minimum-edge shortest path length**, even though the specific tie-broken path may differ when multiple shortest paths exist.
- DFS does not preserve minimum length; neighbor ordering can heavily alter the path found.

For reproducible results, specify neighbor ordering, such as input order or ascending ID order.

## 7. Path Reconstruction Algorithm from the Parent Array

Suppose BFS/DFS has run from `source`, producing `parent[]` and `visited[]` or `depth[]`.

Tracing procedure:

1. Check that `target` is within the valid vertex range.
2. If `target` is **undiscovered**, return **`[]`** (no path from source).
3. If reachable, start from `target` and step backward via `parent[target]`, `parent[parent[target]]`, ... until reaching `source`.
4. The collected list is in **target → source** order, so **reverse** it.
5. Return the **source → target** list including both endpoints.

Pseudocode:

~~~text
restorePath(source, target, parent, depth):
    if target out of range:
        error

    if depth[target] == -1:
        return []            // unreachable

    backwards = []
    v = target

    while v != -1:
        backwards.add(v)
        if v == source:
            break
        v = parent[v]

    if backwards.last != source:
        report invalid parent tree data

    reverse(backwards)
    return backwards
~~~

Example with the DFS tree:

~~~text
target = 4
4 -> parent[4]=3
3 -> parent[3]=2
2 -> parent[2]=1
1 -> parent[1]=0
0 = source

backwards = [4,3,2,1,0]
reverse    = [0,1,2,3,4]
~~~

### Three Return Cases to Distinguish

| Situation | Valid Return Value | Reason |
|---|---|---|
| `source == target` | `[source]` | A 0-edge path |
| Target reachable, different from source | Sequence of at least 2 vertices | Each parent step corresponds to a discovery edge |
| Target unreachable | `[]` | No path in the traversal from source |

Functions should clarify they accept a **search tree from a specific source**. Taking `parent` from a BFS rooted at 0 and trying to reconstruct a path from source 5 is invalid—those parent pointers are not a tree rooted at 5. To query from a new source, run a new traversal or use a multi-query data structure.

### Avoiding Loops When Parent Data Is Corrupted

In a valid parent tree built by BFS/DFS, each step up to `parent` decreases `depth` by exactly one, so the loop **must terminate** at the source. If the parent array is tampered with, cycles like `parent[2]=3, parent[3]=2` can occur. Code handling untrusted external data should validate conditions and cap steps at V to avoid infinite loops.

In the Java example, `SearchTree` is constructed solely by internal BFS/DFS; `restorePath` still bounds the step count and verifies the parent chain ends at `source` to catch invalid states.

## 8. Proof That the Traversal Tree Is a Tree and Reconstructed Paths Are Valid

Suppose BFS/DFS from source s discovers vertex set \(R\).

### 8.1. Every Non-Root Vertex Has Exactly One Parent

Source s is marked before traversal with `parent[s]=-1`. When a vertex v other than s is **first discovered**, it is added across an actual graph edge \(u\to v\); we set `parent[v]=u`. Since `visited[v]` never reverts to false during the same pass, `parent[v]` is **never assigned a second time**.

Thus every vertex in \(R\setminus\{s\}\) has **exactly one parent**; s has no parent.

### 8.2. No Cycles in the Parent Relation

At the instant `parent[v]=u` is assigned, u is **already discovered**, whereas v was **not**. Each parent edge therefore connects a new vertex to the already-discovered set. You cannot create a cycle by attaching a completely new vertex as a child of an old vertex.

Equivalently, `depth[v]=depth[u]+1`. Stepping backward from v through parents decreases `depth` by one per step, so it can never return to v since depth cannot decrease and return to its starting value along parent edges.

### 8.3. Connectivity Back to the Root Along Parent Edges

Source s has a 0-length path to itself. Each non-source vertex v was discovered from some u already in the tree, so the parent path from s to u followed by edge \(u\to v\) forms a valid path to v. By induction on discovery time, every vertex in R connects back to s.

The parent-edge set has exactly \(|R|-1\) edges, is acyclic, and connects every vertex in R to one root; hence it forms a **traversal tree rooted at s**. In directed graphs, parent edges point away from s; this structure is called an **out-arborescence** on the reachable set.

### 8.4. Why Reversing the Parent Chain Yields a Valid Path

At every step backtracking from v to `u=parent[v]`, edge \(u\to v\) was definitely used to discover v. Reversing the parent chain yields a sequence going **from source along stored edges** to target. Because parents form no cycles and always step toward the source, the path is valid and repeats no vertices.

**Scope note:** this proof guarantees **existence and validity** of the reconstructed path. The **minimum-edge** property requires the additional BFS layer argument from Section 5; it does not follow merely from `parent` forming a tree.

## 9. Traversal Forests and Multiple Components

When analyzing **all vertices**, traversal algorithms typically use an outer loop:

~~~text
visited[*] = false
for s = 0 .. V-1:
    if not visited[s]:
        start a new traversal tree rooted at s
~~~

Each unvisited vertex becomes the root of a new tree with `parent[s]=-1`. With multiple roots, the resulting structure is no longer a single tree, but a **traversal forest**.

### Undirected Graph Example

Given 7 vertices with edges:

~~~text
0 -- 2 -- 3      1 -- 4 -- 5      6
~~~

Connected components:

~~~text
[0,2,3]
[1,4,5]
[6]
~~~

Traversing vertices in order `0..6`, BFS creates a forest of three trees rooted at:

~~~text
roots = [0,1,6]

Tree 0: 0 -> 2 -> 3
Tree 1: 1 -> 4 -> 5
Tree 6: vertex 6 only
~~~

In an undirected graph, each time BFS/DFS starts at an unvisited vertex, it reaches the **entire connected component** of that vertex; hence the number of trees in the forest equals the number of undirected connected components.

### Why a Directed Traversal Forest Is Not SCCs

Consider a directed graph with only edge `0→1`:

- From 0 you can reach 1.
- From 1 there is **no** path to 0.

If the full-graph loop starts at 0, DFS creates **one tree containing 0 and 1**. Yet those two vertices **do not belong to the same strongly connected component (SCC)**, because there is no path 1→0.

Therefore, never call the tree count of a **directed** traversal forest "the number of strongly connected components." SCCs require algorithms like **Tarjan** or **Kosaraju**, not simply traversing and grouping by arbitrary roots. In a directed graph, a traversal forest is still valid as a **forest of discovery edges**, though its trees depend on start order and are not an SCC partition.

### Parents Across Multiple Roots

If using one `parent[]` array for the entire forest, **every tree root** has `parent=-1`. To know which tree vertex v belongs to, also store `rootOf[v]` or `componentId[v]`. For the undirected forest above, `componentId` could be:

~~~text
v:             0  1  2  3  4  5  6
componentId:   0  1  0  0  1  1  2
~~~

`parent` alone is inconvenient for answering many "are two vertices in the same tree?" queries quickly. You could walk parents to the root (O(depth)) or store root/component metadata during traversal.

## 10. Java 17+: BFS, DFS, Path Reconstruction, and Traversal Forest

The standalone program below analyzes the same graph with both **BFS** and **DFS** to highlight differing parents. It also builds a traversal forest for an **undirected** graph, demonstrating isolated vertices, edge direction, and cyclic graphs.

**Program conventions:**

- Vertices are integers `0..vertices-1`.
- Edges are traversed in **insertion order**, without automatic sorting.
- `depth[v]=-1` means unreachable from the source.
- `parent[source]=-1` means the source has no parent.
- `restorePath` returns `[]` if unreachable, `[source]` if source equals target, or a list from source to target.
- BFS/DFS finds paths following edge direction; specifically `undirectedForest` only carries the connected-component contract when the **input was built undirected**.

Save as **TraversalTreeDemo.java**:

~~~java
import java.util.ArrayDeque;
import java.util.ArrayList;
import java.util.Arrays;
import java.util.Collections;
import java.util.List;
import java.util.Objects;

public class TraversalTreeDemo {
    record SearchTree(
        int source, List<Integer> order, int[] parent, int[] depth
    ) {}

    record Forest(
        List<Integer> roots, List<List<Integer>> components,
        int[] parent, int[] componentId
    ) {}

    static List<List<Integer>> buildGraph(
        int vertices, int[][] edges, boolean directed
    ) {
        Objects.requireNonNull(edges, "edges");
        if (vertices < 0) {
            throw new IllegalArgumentException("negative vertex count");
        }
        List<List<Integer>> graph = new ArrayList<>();
        for (int v = 0; v < vertices; v++) {
            graph.add(new ArrayList<>());
        }
        for (int[] edge : edges) {
            if (edge == null || edge.length != 2
                    || edge[0] < 0 || edge[0] >= vertices
                    || edge[1] < 0 || edge[1] >= vertices) {
                throw new IllegalArgumentException("invalid edge");
            }
            int u = edge[0];
            int v = edge[1];
            graph.get(u).add(v);
            if (!directed && u != v) {
                graph.get(v).add(u);
            }
        }
        return graph;
    }

    static void checkSource(List<List<Integer>> graph, int source) {
        Objects.requireNonNull(graph, "graph");
        if (source < 0 || source >= graph.size()) {
            throw new IllegalArgumentException("invalid source");
        }
    }

    static SearchTree bfs(List<List<Integer>> graph, int source) {
        checkSource(graph, source);
        int n = graph.size();
        int[] parent = new int[n];
        int[] depth = new int[n];
        Arrays.fill(parent, -1);
        Arrays.fill(depth, -1);

        List<Integer> order = new ArrayList<>();
        ArrayDeque<Integer> queue = new ArrayDeque<>();
        depth[source] = 0;
        queue.addLast(source);

        while (!queue.isEmpty()) {
            int u = queue.removeFirst();
            order.add(u);

            for (int v : graph.get(u)) {
                if (depth[v] != -1) {
                    continue; // Already discovered.
                }
                depth[v] = depth[u] + 1;
                parent[v] = u; // Set only on first discovery.
                queue.addLast(v);
            }
        }
        return new SearchTree(
            source, List.copyOf(order), parent, depth
        );
    }

    static SearchTree dfs(List<List<Integer>> graph, int source) {
        checkSource(graph, source);
        int n = graph.size();
        int[] parent = new int[n];
        int[] depth = new int[n];
        Arrays.fill(parent, -1);
        Arrays.fill(depth, -1);

        List<Integer> order = new ArrayList<>();
        depth[source] = 0;
        dfsVisit(source, graph, parent, depth, order);
        return new SearchTree(
            source, List.copyOf(order), parent, depth
        );
    }

    private static void dfsVisit(
        int u, List<List<Integer>> graph, int[] parent,
        int[] depth, List<Integer> order
    ) {
        order.add(u);
        for (int v : graph.get(u)) {
            if (depth[v] == -1) {
                parent[v] = u;
                depth[v] = depth[u] + 1;
                dfsVisit(v, graph, parent, depth, order);
            }
        }
    }

    static List<Integer> restorePath(SearchTree tree, int target) {
        Objects.requireNonNull(tree, "tree");
        if (target < 0 || target >= tree.parent().length) {
            throw new IllegalArgumentException("invalid target");
        }
        if (tree.depth()[target] < 0) {
            return List.of(); // Unreachable from tree.source().
        }

        List<Integer> reversed = new ArrayList<>();
        int v = target;
        for (int steps = 0; v != -1
                && steps < tree.parent().length; steps++) {
            reversed.add(v);
            if (v == tree.source()) {
                break;
            }
            v = tree.parent()[v];
        }

        if (reversed.isEmpty()
                || reversed.get(reversed.size() - 1) != tree.source()) {
            throw new IllegalStateException("invalid parent chain");
        }
        Collections.reverse(reversed);
        return List.copyOf(reversed);
    }

    // Run on an UNDIRECTED adjacency list when asking for
    // connected components.
    static Forest undirectedForest(List<List<Integer>> graph) {
        Objects.requireNonNull(graph, "graph");
        int n = graph.size();
        int[] parent = new int[n];
        int[] componentId = new int[n];
        Arrays.fill(parent, -1);
        Arrays.fill(componentId, -1);

        List<Integer> roots = new ArrayList<>();
        List<List<Integer>> components = new ArrayList<>();

        for (int start = 0; start < n; start++) {
            if (componentId[start] != -1) {
                continue;
            }
            int id = components.size();
            roots.add(start);

            ArrayDeque<Integer> queue = new ArrayDeque<>();
            List<Integer> vertices = new ArrayList<>();
            componentId[start] = id;
            queue.addLast(start);

            while (!queue.isEmpty()) {
                int u = queue.removeFirst();
                vertices.add(u);

                for (int v : graph.get(u)) {
                    if (componentId[v] != -1) {
                        continue;
                    }
                    componentId[v] = id;
                    parent[v] = u;
                    queue.addLast(v);
                }
            }
            components.add(List.copyOf(vertices));
        }

        return new Forest(
            List.copyOf(roots), List.copyOf(components),
            parent, componentId
        );
    }

    public static void main(String[] args) {
        int[][] directedEdges = {
            {0, 1}, {0, 4}, {1, 2}, {1, 5},
            {2, 3}, {3, 4}, {5, 6}
        };
        List<List<Integer>> directed =
            buildGraph(8, directedEdges, true);
        SearchTree fromBfs = bfs(directed, 0);
        SearchTree fromDfs = dfs(directed, 0);

        System.out.println("BFS order: " + fromBfs.order());
        System.out.println("DFS order: " + fromDfs.order());
        System.out.println("BFS path 0 to 4: "
            + restorePath(fromBfs, 4));
        System.out.println("DFS path 0 to 4: "
            + restorePath(fromDfs, 4));
        System.out.println("BFS edges to 4: " + fromBfs.depth()[4]);
        System.out.println("DFS tree depth of 4: "
            + fromDfs.depth()[4]);
        System.out.println("BFS path 0 to 6: "
            + restorePath(fromBfs, 6));
        System.out.println("BFS path 0 to 7: "
            + restorePath(fromBfs, 7));
        System.out.println("BFS self path: "
            + restorePath(fromBfs, 0));

        List<List<Integer>> undirected = buildGraph(
            7, new int[][] {
                {0, 2}, {2, 3}, {1, 4}, {4, 5}
            }, false
        );
        Forest forest = undirectedForest(undirected);
        System.out.println("Forest roots: " + forest.roots());
        System.out.println("Forest components: " + forest.components());
        System.out.println("Forest parent of 3: " + forest.parent()[3]);

        List<List<Integer>> oneWay = buildGraph(
            2, new int[][] {{0, 1}}, true
        );
        System.out.println("Reverse-directed path 1 to 0: "
            + restorePath(bfs(oneWay, 1), 0));

        List<List<Integer>> cyclic = buildGraph(
            3, new int[][] {{0, 1}, {1, 2}, {2, 0}}, true
        );
        System.out.println("Cyclic graph BFS: "
            + bfs(cyclic, 0).order());
        System.out.println("Cyclic graph path 0 to 2: "
            + restorePath(bfs(cyclic, 0), 2));
    }
}
~~~

Compile and run with **JDK 17 or newer**:

~~~bash
javac TraversalTreeDemo.java
java TraversalTreeDemo
~~~

**Exact Stdout:**

~~~text
BFS order: [0, 1, 4, 2, 5, 3, 6]
DFS order: [0, 1, 2, 3, 4, 5, 6]
BFS path 0 to 4: [0, 4]
DFS path 0 to 4: [0, 1, 2, 3, 4]
BFS edges to 4: 1
DFS tree depth of 4: 4
BFS path 0 to 6: [0, 1, 5, 6]
BFS path 0 to 7: []
BFS self path: [0]
Forest roots: [0, 1, 6]
Forest components: [[0, 2, 3], [1, 4, 5], [6]]
Forest parent of 3: 2
Reverse-directed path 1 to 0: []
Cyclic graph BFS: [0, 1, 2]
Cyclic graph path 0 to 2: [0, 1, 2]
~~~

### Key Design Choices in the Code

**Consistency of `parent` and `depth`:** both BFS and DFS initialize all `parent=-1` and `depth=-1`. The source has depth 0. A vertex discovered via edge u→v gets parent u and depth u's depth plus one. Parents are never altered after first discovery.

**BFS uses a FIFO queue:** processes vertices layer by layer and marks immediately on enqueue. Hence BFS parents preserve minimum-edge paths in unweighted graphs.

**DFS uses recursion:** with input neighbor order, it descends 0→1→2→3→4 before checking 0→4, so DFS's parent of 4 is 3. This visually demonstrates that DFS does not automatically yield edge-optimal paths.

**`SearchTree` holds arrays:** Java `record` generates `parent()` and `depth()` accessors but **does not defensively copy** arrays. The example only reads them after solving. If exposed as a public API where callers might mutate arrays, copy defensively on construction/access or use an immutable design so parent chains cannot be corrupted.

**Validated path reconstruction:** `restorePath` never reads `parent` for an unreachable target. For visited targets, it walks backward at most V steps and confirms ending at `source`; inconsistent parents trigger an exception rather than an infinite loop. It returns a copied source-to-target list, not an internal mutable list.

**Undirected forest:** `undirectedForest` starts from every vertex not yet assigned a component, storing `componentId`, `parent`, vertex groups, and roots simultaneously. Isolated vertex 6 is included; every root has `parent=-1`.

**One-way directed graph:** traversing from 1 on `0→1` returns `[]` for target 0; the algorithm never invents edge 1→0.

**Cycles in the original graph:** `0→1→2→0` is a cycle, yet BFS marks each vertex once and the parent tree contains only edges `0→1, 1→2`; **the traversal tree is acyclic**. Cycles in the original graph do not make parent reconstruction loop infinitely when parents are assigned properly.

### Limitations to State Clearly

- Recursive `dfs` can hit `StackOverflowError` on very long paths; for large V, use explicit-stack DFS storing next-neighbor frames, or BFS if suitable.
- Traversal functions assume a validly built adjacency list. `buildGraph` validates input edges; if an external mutated adjacency list is passed, add validation as required.
- `undirectedForest` **does not validate symmetry** of adjacency lists, so callers must pass an undirected graph representation when expecting groups to be undirected connected components.
- `SearchTree.order()` and `Forest.components()` are immutable copies via `List.copyOf`; `parent/depth/componentId` arrays remain mutable via accessors as noted.
- Vertex indices are contiguous `int` values `0..V-1`. If data uses labels such as city names or UUIDs, map them to numeric IDs or use a corresponding `Map` structure.
- Duplicate edges are allowed; BFS/DFS still marks each vertex on first discovery, never creating multiple parents for one vertex.

## 11. Single Source vs. Multiple Source–Target Queries?

Three scenarios must be distinguished.

### 11.1. One Fixed Source, Multiple Targets

If multiple queries ask for paths from the **same s** to various targets t, run **one BFS(s)** and keep `parent[]`, `depth[]`. Each query only walks parents to reconstruct the path, taking time proportional to path length:

\[
O(L),
\]

where L is the number of output vertices (up to V). The upfront investment for BFS is **O(V+E)**; there is no need to rerun BFS per target when graph and source do not change.

### 11.2. Multiple Different Sources

A parent array generated from source s does not automatically apply to a different source s'. You can:

- Rerun BFS/DFS for each source when the number of sources is small.
- Precompute from multiple sources if query volume is large enough and memory permits.
- On graphs with special structure (undirected trees, DAGs, heavy tree querying), use specialized algorithms/preprocessing.

You cannot simply edit the `source` field of an old `SearchTree` and expect `parent` to correspond to the new source.

### 11.3. Finding Paths from a Set of Multiple Sources

If the question asks for the **nearest path from any source** in set `S`, **multi-source** BFS can seed all sources into the queue initially with `distance=0`, `parent=-1`. Each vertex v is associated with the source that discovered it first; store `rootOf[v]` as well so you know which source the reconstructed path starts from.

In multi-source BFS, do not assume a single root for all parent chains. Returned paths start from **one source in S**, typically a nearest source by edge count when edges are unweighted.

## 12. Traversal Trees Are Not Minimum Spanning Trees

A **traversal tree** keeps only the edges used to discover vertices. Other structures are also trees yet optimize different objectives:

| Structure | Objective / Invariant |
|---|---|
| **DFS tree** | Captures parent relation from depth-first descent; root-to-v paths are valid but not shortest in general |
| **BFS tree** | Every path from source to a reachable vertex has **minimum edges** on unweighted graphs |
| **Weighted shortest-path tree** | Each root→v path has **minimum total weight** under algorithm preconditions (e.g., Dijkstra) |
| **Minimum Spanning Tree (MST)** | On weighted undirected graphs, minimizes **total edge weight of the entire tree**, not individual root-to-v path costs |
| **Traversal forest** | Set of trees from full-graph traversal; in undirected graphs, each tree corresponds to a connected component |

Do not swap algorithms just because both output "a tree." For example, MST and shortest-path tree have different objectives: **small total tree edge weight** does not guarantee each root→v path is shortest.

A BFS tree on a directed graph still has edges directed outward along discovery from the source and optimizes edge count to reachable vertices, yet it is **not** an undirected spanning tree of the entire graph if vertices are unreachable.

## 13. Time and Space Complexity

Assume adjacency lists are used with V vertices and E edges.

| Step | Time | Auxiliary Space |
|---|---:|---:|
| Build adjacency list | **O(V+E)** | **O(V+E)** to store graph |
| Single-source BFS | **O(V+E)** upper bound | O(V) queue, parent, depth, order |
| Single-source recursive DFS | **O(V+E)** upper bound | O(V) parent, depth, order + O(V) call stack |
| Full-graph undirected forest traversal | **O(V+E)** | O(V) visited/componentId, queue, parent, output |
| Reconstruct path to one target | **O(L)** | O(L) path list, with L≤V |
| Multiple targets, single precomputed BFS | O(L) per query | O(L) output per query |

**Reason:** each vertex is discovered at most once and has its neighbors scanned at most once; total adjacency list size is E for directed graphs and 2E for undirected graphs, both O(E). The queue or call stack holds at most O(V) vertices; each vertex has one `parent` and one `depth` slot.

When only vertices in reachable set R are traversed, post-initialization work can be stated as **O(|R| + edges leaving R)**. However, the Java code allocates `parent/depth` arrays of size V, so total time includes **O(V)** initialization, and the O(V+E) bound always holds.

**Reconstruction:** if a returned path has k edges, it writes k+1 vertices and reverses the list, taking **O(k+1)** time and space. You cannot output a full long path in o(k) time; output length is a practical lower bound.

**Adjacency matrix:** with a V×V matrix, each neighbor check may scan V columns. Full-graph traversal typically takes **O(V²)**; thus whenever stating O(V+E), assume **adjacency lists**.

**Java recursion:** DFS tree depth can reach V, causing `StackOverflowError` in the JVM. BFS uses an explicit queue without deep recursion; when deep DFS traversal is needed, use an explicit frame stack.

## 14. Easily Confused Edge Cases

| Case | Correct Handling |
|---|---|
| `source==target` | Return **`[source]`**, 0-edge path |
| Unvisited target | Return `[]`, do not trace `parent` |
| Source has `parent=-1` | **Normal**; use `depth=0` to distinguish from unreachable |
| Non-source isolated vertex | Unreachable; becomes its own tree root in full-graph traversal |
| Graph with cycles | BFS/DFS uses `visited`, discovering each vertex once; parent tree stays acyclic |
| Graph with multiple equal-length paths | BFS picks **one** shortest path based on neighbor order |
| Direct edge `source→target` exists, DFS goes another way first | DFS may return a longer path; do not label it shortest |
| Only edge `u→v` exists | Does not imply path from v to u |
| Parallel edges `u→v` | Do not produce multiple parents; `parent` is set only on first discovery |
| Undirected graph with self-loop | `visited` prevents self-loop from becoming a self-parent edge |
| Zero-vertex graph | No valid source exists; `buildGraph(0,...)` creates an empty adjacency list |
| Out-of-bounds target | Throw index error rather than building a bogus path |
| Multiple sources, same target | Needs per-source trees or a proper multi-source solution |
| Externally corrupted `parent` | Check loop bounds / source termination or use immutable API |
| Very deep DFS | Use explicit stack if Java call stack overflow is a risk |

## 15. Common Mistakes

1. **Assigning `parent` before checking whether v is newly visited**, overwriting parents of already-discovered vertices.
2. **Reading only `parent=-1` to conclude "no path"**, confusing the source with unreachable vertices.
3. **Not marking on enqueue/push**, letting a vertex be added multiple times and given multiple parents.
4. **Omitting `visited/depth`**, risking infinite loops on cyclic graphs.
5. **Forgetting to reverse the traced list**, printing `target→source` instead of `source→target`.
6. **Dropping source or target** from the output path, mismatching vertex count with edge count.
7. **Assuming DFS `depth` is minimum-edge distance**, failing when shortcut edges exist.
8. **Using unweighted BFS to minimize arbitrary total weights**, failing when edge costs differ.
9. **Reconstructing paths from a source different from the stored tree's source**, where parents no longer pertain to that query.
10. **Not checking reachability of target** before walking parents from a default value.
11. **Setting `parent[source]=source` and writing `while(parent[v]!=-1)`**, causing an infinite loop without a separate stop check.
12. **Not preserving neighbor order while expecting deterministic stdout**, producing unexpected parents and paths.
13. **Traversing only from 0 and missing isolated vertices** when a forest / full graph is required.
14. **Treating a directed graph's forest as SCCs**, wrong because one-way reachability is not strong connectivity.
15. **Thinking a traversal tree contains all graph edges**, confusing discovery edges with cross/back edges.
16. **Not respecting directed edge orientation**, accidentally adding reverse edges when input forbids them.
17. **Mixing BFS distances with DFS depths** in a shared array across two independent passes.
18. **Keeping `visited` from a previous call** when changing sources, leaving vertices falsely marked "visited" for the new query.
19. **Not defensively protecting `parent/depth` arrays exposed via an API**, allowing callers to break invariants.
20. **Assuming a minimum spanning tree also gives shortest paths from the root**, conflating two distinct goals.
21. **Ignoring `StackOverflowError` risk in recursive DFS** on graphs with extremely deep paths.
22. **Reporting O(V+E) for an adjacency matrix without counting row scan cost**, wrong for that representation.

## 16. Workflow for Path-Output Problems

1. **Confirm graph properties:** directed or undirected, weighted or unweighted, does vertex count include isolated vertices?
2. **Confirm objective:** need **any valid path**, **minimum-edge path**, or **minimum total weight**?
3. **Choose algorithm:** DFS/BFS for reachability; BFS for minimum edges unweighted; another algorithm for weights.
4. **Initialize state arrays:** `parent=-1`, `visited=false` or `depth=-1`; mark source.
5. **Assign `parent` only on first discovery:** for each edge `u→v`, check v before scheduling.
6. **Do not change `parent` afterward** unless using a distance-relaxation algorithm with its own invariant.
7. **After traversal, check whether `target` was reached.**
8. **Trace `target→source` and reverse**; for `target==source` return `[source]`.
9. **Verify validity:** every consecutive pair in the returned path is a properly directed edge in the graph.
10. **Verify length:** for BFS, the path edge count equals `depth[target]` and is layer-minimal.
11. **If multiple queries share a source:** reuse the search tree for all targets; if source changes, recompute or use suitable preprocessing.
12. **If full graph is needed:** traverse a forest; store `componentId/rootOf` to distinguish trees.

A basic validation check is: for every visited non-source vertex v, verify `parent[v]` is a valid vertex, edge `parent[v]→v` exists, and `depth[v]=depth[parent[v]]+1`. Then reconstruct each path and confirm its edge count equals `depth`. For BFS, cross-check on small graphs against an independent distance solver.

## 17. Self-Check Exercises

**Exercise 1 — BFS vs. DFS Difference.** In Section 2's graph there is a direct edge `0→4`. Why can DFS return `[0,1,2,3,4]`, while BFS returns `[0,4]`?

*Answer:* DFS descends into neighbor 1 first before checking the direct edge, discovering 4 via 3. BFS explores 0's neighbors at layer 1, including 4, finding the minimum-edge path.

**Exercise 2 — Source or Unreachable?** Both `parent[0]` and `parent[7]` equal -1 in the example. How do we tell them apart?

*Answer:* `depth[0]=0` because 0 is the source; `depth[7]=-1` because 7 is unreachable. Never infer reachability from `parent=-1` alone.

**Exercise 3 — Path Tracing.** If `parent[6]=5`, `parent[5]=1`, `parent[1]=0`, `parent[0]=-1`, what is the path from 0 to 6?

*Answer:* Backtracking gives `[6,5,1,0]`, reversed to **`[0,1,5,6]`**.

**Exercise 4 — Initialization.** When changing the source from 0 to 5, can we keep `parent[]` and `depth[]` from the BFS starting at 0?

*Answer:* **No**. The parent tree was computed relative to source 0. To get paths from source 5, re-run the query or use a structure/algorithm supporting multiple sources.

**Exercise 5 — Cross Edge.** If BFS already set `parent[4]=0`, then encounters edge `3→4`, should it update `parent[4]=3`?

*Answer:* **No**. Vertex 4 is already discovered; `parent` is assigned only on first discovery. Changing it breaks the BFS tree invariant and can make the path longer.

**Exercise 6 — Undirected Components.** Given edges `0—2`, `2—3`, `1—4`, `4—5` and isolated vertex 6, how many trees are in the traversal forest if traversing all vertices?

*Answer:* **3** trees corresponding to components `{0,2,3}`, `{1,4,5}`, `{6}`. With ascending start order, the roots are 0, 1, 6.

**Exercise 7 — Directed Graph.** With a single edge `0→1`, DFS from 0 visits both vertices. Are they guaranteed to be in the same SCC?

*Answer:* **No**; there is no directed path from 1 to 0. A DFS forest is not an SCC algorithm.

**Exercise 8 — Original Cycle.** A graph has cycle `0→1→2→0`, yet BFS parents from 0 are `parent[1]=0`, `parent[2]=1`. Is there a cycle in the parent tree?

*Answer:* **No**. Edge `2→0` does not become a parent edge because 0 is already visited; the parent chain still ends at the source.

**Exercise 9 — Correctness.** Why is every parent edge `parent[v]→v` guaranteed to actually exist in the graph?

*Answer:* Because `parent[v]` is assigned from u only while the algorithm is inspecting the **actual edge `u→v`** at the moment v is discovered.

**Exercise 10 — Complexity.** If paths from the same source to 100 targets are needed, should BFS be run 100 times?

*Answer:* **No**, when graph and source stay fixed. Run BFS once in O(V+E) to get `parent` and `depth`; each target takes O(output path length) to reconstruct.

**Summary:** A **traversal tree** consists of edges that **first** discover each vertex; every reachable non-source vertex has one **parent**, and every parent chain leads back to the root. **Path reconstruction** walks parents backward from the target and reverses the sequence; you must verify **reachability** and distinguish the source from unreachable vertices. **BFS** yields minimum-edge paths on unweighted graphs, whereas **DFS** yields a valid path not necessarily shortest. Traversing from multiple roots produces a **traversal forest**; in undirected graphs it captures connected components, whereas in directed graphs it does not replace SCC algorithms.
