# State Initialization and Traversing All Components

When learning **graph traversal**, beginners often write a `BFS(start)` or `DFS(start)` function and assume they have "traversed the entire graph." That is only true if every vertex to be considered is reachable from `start`. In a **disconnected undirected graph**, a single traversal visits only **one connected component**. Vertices in other components, including **isolated vertices**, remain unprocessed.

The general solution requires two layers:

1. **Initialize a unified state set** for all `n` vertices, such as `visited` or `componentId=-1`.
2. **Iterate over all vertices**; whenever an unvisited vertex is encountered, start a BFS/DFS from that vertex to visit the entire new component.

The key learning point is not just adding a `for` loop: we need to understand **when to mark a vertex as visited**, how to keep state consistent, why each vertex belongs to exactly one component, how to manage `parent` and `distance`, and especially **not to equate undirected connected components with concepts on directed graphs**.

This lesson belongs to the **Graph Traversal** topic. The content uses Java 17+ and a sample graph containing a large component, small components, a self-loop, parallel edges, and an isolated vertex. At the end of the lesson, there is a standalone runnable program verified for correctness against **Disjoint Set Union (DSU)** and **Floyd–Warshall** across all 1,100 simple undirected graphs with up to five vertices.

## 1. What is a Connected Component?

Consider an undirected graph `G=(V,E)`, with `V={0,1,...,n−1}`. Two vertices `u` and `v` are said to be **connected** if there exists a path from `u` to `v`.

A **connected component** is a maximal set of vertices such that every pair of vertices in the set is connected by a path. "Maximal" means you cannot add an outside vertex to the set while preserving the connectivity property.

In an undirected graph, the "has a connecting path" relation has three properties:

- **Reflexive:** from `u` to `u` itself there is a path of length 0.
- **Symmetric:** if there is a path from `u` to `v`, reversing the path yields a path from `v` to `u`.
- **Transitive:** if there is a path `u→v` and a path `v→w`, concatenating them yields a path `u→w`.

Therefore, the components form a **partition of the vertex set**: each vertex lies in **exactly one** component, different components are **disjoint**, and their union is the entire `V`.

### Example of a Disconnected Graph

Suppose `n=11`, with the following undirected edges:

```text
(0,1), (0,2), (1,3), (2,3)
(4,5), (5,6)
(7,7)                    // self-loop at 7
(8,9)
(0,1)                    // parallel, duplicate edge
                           // vertex 10 has no edges
```

Ignoring duplicate edges when considering connectivity, the five components are:

```text
C0 = {0,1,2,3}
C1 = {4,5,6}
C2 = {7}
C3 = {8,9}
C4 = {10}
```

**There are 5 components**, not 4. Both `7` and `10` form single-vertex components: the self-loop `(7,7)` does not connect `7` to any other vertex, and vertex `10` is completely isolated.

A single `BFS(0)` or `DFS(0)` only visits `{0,1,2,3}`. To find all components, we must continue checking the remaining vertices after this traversal finishes.

### Duplicate Edges and Self-Loops Do Not Duplicate Vertices

An adjacency list may contain multiple copies of an edge, or a vertex may have an edge to itself. BFS/DFS must use the visited state to avoid pushing the same vertex onto the queue/stack multiple times. The sample program keeps parallel edges and self-loops in the adjacency list to demonstrate that the algorithm still works correctly.

## 2. Defining Data and State Before Traversal

By convention, vertices are numbered from `0` to `n−1`. The graph uses an **adjacency list**:

```text
adj[u] = list of vertices v that have an edge u--v
```

For an undirected edge `(u,v)` with `u!=v`, add:

```text
adj[u].add(v)
adj[v].add(u)
```

For a self-loop `(u,u)`, we can add one entry `u` to `adj[u]`. Some multigraph representations store a self-loop twice; this **does not change the traversal result**, as long as the visited logic is correct.

### Important State Arrays

| State | Meaning | Initial Value |
| --- | --- | --- |
| `visited[v]` | Has vertex `v` been discovered? | `false` for all v |
| `componentId[v]` | Index of the component containing `v` | `−1`: unvisited |
| `parent[v]` | Parent of `v` in the BFS/DFS tree | `−1`: no parent |
| `depth[v]` | Number of edges on the path from the traversal root to `v` in the **traversal tree** | `−1`: unknown |
| `components` | List of discovered groups | Empty list |
| `queue/stack` | Vertices waiting to be processed | Empty before each traversal |

It is not necessary to keep **both `visited[]` and `componentId[]`**. If `componentId[v]==−1` is used consistently as the "undiscovered" marker, it can completely replace `visited[]`.

Java example:

```java
int[] componentId = new int[n];
int[] parent = new int[n];
int[] depth = new int[n];

Arrays.fill(componentId, -1);
Arrays.fill(parent, -1);
Arrays.fill(depth, -1);
```

Initializing `componentId` to `−1` is mandatory if that value is the sentinel. A Java `int[]` array defaults to all zeros; if we check `componentId[v] == 0` to detect "unvisited", it will collide with **the component having ID 0**.

For `n=0`, the arrays are empty and the number of components is **0**. For `n>0` with no edges, there are **`n` components**, each consisting of a single vertex.

### What to Maintain per Traversal?

A solution that only needs the **number of components** can use `visited[]` and a `count` variable. If the problem requires printing components, store `componentId[]` or a `components` list. If reconstructing a path from the root to a vertex is needed, store `parent[]`. If the **shortest distance by edge count** from the root in an unweighted graph is needed, use **BFS** and `depth[]`; DFS depth is **not** the shortest distance.

That is a design principle: only keep state fields that serve the goal, but every field kept must have a **well-defined meaning**.

## 3. The Outer Loop: Key to Traversing All Components

General template:

```text
initialize visited[v] = false for all v
components = []

for root = 0 .. n-1:
    if root is visited:
        continue

    start a new group
    run BFS or DFS from root
    each newly discovered vertex is assigned to the new group
    finish one traversal -> complete one component
```

**Invariant after each BFS/DFS from an unvisited root:** All vertices belonging to `root`'s connected component have been discovered and assigned the same `componentId`. No vertex from another component is misassigned, because there is no undirected edge connecting two different components.

**After the outer loop:** If vertex `v` did not belong to any previously processed component, when `root=v` is reached it will start a new traversal; therefore no vertex is missed.

### Why Must the Root Check Be Outside BFS/DFS?

A very common mistake:

```text
BFS(0)
print result
```

This only works when the problem **guarantees a connected graph** or only asks for vertices reachable from 0. If the problem asks to "traverse all", "count connected groups", or "find all components", there must be a loop over all vertices.

### Why Not Re-initialize `visited` Inside Each Traversal?

Wrong:

```text
for root = 0 .. n-1:
    visited = all false
    BFS(root)
```

In this approach, every traversal forgets what was already processed; the same component is counted repeatedly. The right approach is to **initialize once before the outer loop** and only reset when starting to solve a completely new graph/input.

### Should a Separate Queue/Stack Be Created for Each Root?

You can create a new `ArrayDeque` each time an unvisited root is encountered, or reuse a deque that is already empty from the previous run. Either way, **starting a new component must not carry over pending elements from an old component**. The sample code creates a new queue/stack in each pass for clarity.

## 4. BFS per Component: Marking Upon Enqueue

**Breadth-First Search (BFS)** uses a FIFO queue. When a new vertex is discovered, mark it visited **right at enqueue time**. When popped from the queue, process its adjacent vertices.

Pseudocode for an undirected graph:

```text
componentId[0..n-1] = -1
parent[0..n-1] = -1
depth[0..n-1] = -1
components = []

for root = 0..n-1:
    if componentId[root] != -1:
        continue

    cid = components.size
    order = []
    queue = new FIFO

    componentId[root] = cid
    parent[root] = -1
    depth[root] = 0
    queue.pushBack(root)

    while queue not empty:
        u = queue.popFront()
        order.append(u)

        for v in adj[u]:
            if componentId[v] != -1:
                continue

            componentId[v] = cid
            parent[v] = u
            depth[v] = depth[u] + 1
            queue.pushBack(v)

    components.append(order)
```

### Why Must `visited` Be Set on Enqueue?

Suppose there is a triangle or cycle `0–1–3–2–0`. If you only mark on **dequeue**, the same vertex can be pushed into the queue by multiple neighbors before it is popped. With parallel edges, duplicate insertions happen even more easily.

Marking **at discovery time** ensures:

- Each vertex is enqueued **at most once**;
- `parent[v]` and `depth[v]` are fixed right when the first path in BFS is found;
- No need to process multiple copies of the same vertex in the queue;
- Traversal complexity stays `O(n+m)` with an adjacency list.

### BFS Distance

In an **unweighted undirected graph**, when starting from `root`:

```text
depth[root] = 0
depth[v] = minimum number of edges from root to v
```

BFS visits vertices in distance layers 0, 1, 2, ... because of the FIFO queue. When `v` is first discovered from `u`, `depth[v]=depth[u]+1` is the smallest possible distance.

**An important detail:** `depth[]` in the example stores the **distance from the root of each component**, not from a single global root of the whole graph. Every new component has its own root and `depth[root]=0`. You cannot compare `depth` across two components as a distance between vertices: **no path exists** connecting them.

If the graph has positive/non-negative edge weights and the goal is minimum total weight, plain BFS is usually **incorrect**; you need an algorithm like Dijkstra (for non-negative weights) or another suitable algorithm. BFS only minimizes **edge count** when every edge is treated as having equal cost.

## 5. Full-Graph DFS: Understanding the Stack and Discovery Order

**Depth-First Search (DFS)** goes deep along one branch before backtracking. It can be written recursively:

```text
dfs(u,cid):
    visited[u] = true
    componentId[u] = cid
    for v in adj[u]:
        if not visited[v]:
            parent[v] = u
            dfs(v,cid)

for root = 0..n-1:
    if not visited[root]:
        start new component
        dfs(root,new componentId)
```

However, on very large graphs such as a path of hundreds of thousands of vertices, recursive DFS in Java can cause a **`StackOverflowError`**. An **iterative DFS** version uses an `ArrayDeque` to manage the stack on the heap, avoiding reliance on Java's call stack depth.

### Two Types of Iterative DFS Do Not Have Identical Order

**Style A — Vertex stack:** When visiting `u`, push unvisited neighbors onto the stack and mark them visited immediately. This still visits the entire component, but the discovery order can differ from recursive DFS because **multiple siblings are marked at once**.

**Style B — Frame stack storing the next neighbor index:** Each frame stores `(vertex, nextNeighborIndex)`. It explores **only one unvisited neighbor** and pushes the child frame onto the stack; only when the child frame finishes does it continue to the parent frame's next neighbor. This mimics the exact discovery order of recursive DFS when the adjacency list is traversed in the same order.

The Java program uses **Style B**, because it makes the DFS tree easy to interpret and keeps `parent/depth` consistent:

```text
DFS iterative from root:
    mark root, depth[root]=0
    stack.push(Frame(root,nextIndex=0))

    while stack not empty:
        f = stack.peek()
        if f has checked all neighbors:
            stack.pop()
            continue

        v = next neighbor of f.vertex
        increment f.nextIndex

        if v is visited:
            continue

        componentId[v] = cid
        parent[v] = f.vertex
        depth[v] = depth[f.vertex] + 1
        record v into discovery order
        stack.push(Frame(v,0))
```

**DFS depth is not shortest distance.** For the graph `0–1, 0–2, 1–3, 2–3`, if neighbors are traversed in ascending order:

- BFS from 0 discovers 2 directly, `depth_BFS[2]=1`.
- DFS can go `0→1→3→2`, so `depth_DFS[2]=3`.

Both visit the **exact same set of vertices**. The difference in `parent/depth` is not a bug; they are two different traversal trees.

## 6. Complete Example: One Graph, Five Components

Using the edge list from Section 1 and **sorting adjacency lists in ascending order** so the traversal order is deterministic. A parallel edge `(0,1)` causes 1 to appear twice in `adj[0]`, but the visited check still accepts it only once.

### BFS Across All Vertices

```text
Component 0: [0, 1, 2, 3]
Component 1: [4, 5, 6]
Component 2: [7]
Component 3: [8, 9]
Component 4: [10]
```

The `componentId` array:

```text
vertex:        0  1  2  3  4  5  6  7  8  9 10
componentId:   0  0  0  0  1  1  1  2  3  3  4
parent BFS:   -1  0  0  1 -1  4  5 -1 -1  8 -1
depth BFS:     0  1  1  2  0  1  2  0  0  1  0
```

When a vertex has `parent[v]=-1` but `componentId[v]!=-1`, it is the **root of the component's BFS tree**. In this sample, the roots are `0,4,7,8,10`.

To find the path in the BFS tree from the component root to vertex `v`, follow `parent[v]` backward to `−1` and reverse it. For `v=3`: `3→1→0` backward, so the path from the root is `0→1→3` with 2 edges.

### Iterative DFS Mimicking Recursion

Discovery order within each component:

```text
[0, 1, 3, 2]
[4, 5, 6]
[7]
[8, 9]
[10]
```

DFS's `componentId` array matches BFS because **connected components are a property of the graph, independent of the algorithm or traversal order**. However, DFS's `parent/depth` differ:

```text
parent DFS:   -1  0  3  1 -1  4  5 -1 -1  8 -1
depth DFS:     0  1  3  2  0  1  2  0  0  1  0
```

Node 2 has DFS depth 3 even though its shortest distance from 0 is only 1. Therefore, never use DFS tree depth as shortest distance by edge count.

### Component Sizes

The sizes are `[4,3,1,2,1]`; sum `4+3+1+2+1=11=n`. This is a **quick sanity-check invariant**: each vertex is counted exactly once, so the sum of sizes of all components must equal the number of vertices.

If a program returns a total size different from `n`, it usually missed isolated vertices, double-counted a vertex due to broken visited logic, or initialized/reset state inconsistently.

## 7. Proof of Correctness for All-Components Traversal

### Proposition 1 — BFS/DFS Never Misses a Vertex Reachable from the Root

Suppose vertex `v` lies in the same component as `root`. There exists a path:

```text
root = v0 -- v1 -- v2 -- ... -- vk = v
```

When processing `v0`, the algorithm inspects all neighbors and discovers `v1` if not yet discovered. By induction on the path length, every `vi` is discovered and then processed; hence `v` is discovered.

BFS uses a queue and DFS uses a stack, but both **inspect every incident edge of every discovered vertex** before ending the traversal pass.

### Proposition 2 — One Pass Never Strays into Another Component

Every new discovery step crosses an edge `(u,v)` from a vertex `u` already in `root`'s component. Then `v` also has a path from `root` through `u` to `v`. Thus `v` cannot belong to a different connected component.

Self-loops or parallel edges do not invalidate this argument: they still only connect vertices that already have a path, and `visited` prevents duplicate discovery.

### Proposition 3 — The Outer Loop Produces Each Component Exactly Once

After the traversal from `root` finishes, by Propositions 1 and 2, the **entire** component of the root is marked. When the outer loop reaches another vertex of that component, it is already visited and skipped. If an unvisited vertex is reached, it **does not belong** to any already-processed component, so it starts a new component.

Since the outer loop checks every vertex `0..n−1`, no vertex remains unvisited at the end. The groups form an exact partition of the graph.

### Proposition 4 — BFS Yields Minimum-Edge Distances

BFS processes vertices in non-decreasing depth layers due to the FIFO queue. If `v` is first discovered via `u` at layer `d`, a path to `v` shorter than `d+1` would require its predecessor to lie in an earlier layer already processed earlier, contradicting that `v` was undiscovered. Thus `depth[v]=depth[u]+1` equals the shortest path length from the component's root.

This argument **does not apply to DFS depth**, because DFS prioritizes going deep rather than layer by layer.

### Termination

Each vertex transitions from unvisited to visited **at most once**. Each visited vertex is pushed onto the queue or stack **once** in the sample implementations; every traversal examines a finite number of adjacency list entries. The outer loop performs `n` root checks. Thus the algorithm terminates.

## 8. Directed Graphs: Do Not Call the Search Forest Strong/Weak Components

In a **directed graph**, the relation "there is a directed path from `u` to `v`" is **not necessarily symmetric**. Running:

```text
for root = 0 .. n-1:
    if root is unvisited:
        BFS/DFS following directed edges from root
```

is still a valid way to **discover all vertices** and build a **root-ordered search forest**, but the groups in this forest are **not necessarily** weakly or strongly connected components.

### Weakly Connected Components

Ignore the direction of all edges and evaluate connectivity under the undirected definition. You can:

1. From directed edges `u→v`, build the adjacency list of an undirected graph by adding both directions;
2. Run the BFS/DFS outer loop from this lesson.

The result is the **weakly connected components**. Do not mistakenly call them strongly connected components.

### Strongly Connected Components (SCC)

Two vertices `u,v` are in the same SCC when:

```text
there is a directed path from u to v
AND
there is a directed path from v to u
```

To decompose into SCCs, use a dedicated algorithm such as **Kosaraju** or **Tarjan**, not simply running an outer-loop BFS/DFS along the original edge directions.

### A Three-Vertex Counterexample

Directed edges:

```text
0 -> 1
2 -> 1
```

If roots are scanned in ascending order and edges are followed in their directed orientation, the groups of the BFS forest are:

```text
[0,1]
[2]
```

However, ignoring edge directions, `0,1,2` are all connected through vertex 1, so there is **one weak component `{0,1,2}`**. The actual SCCs are **`{0}`, `{1}`, `{2}`**, because there is no directed cycle connecting any two distinct vertices in reverse.

**Warning:** Changing the root scan order can change how a directed search forest groups vertices, so that group count cannot substitute for either the SCC count or the weak component count.

A directed graph in which every edge has a symmetric reverse edge can be treated as undirected for component partitioning; however, that is a **specific assumption about the input**, not a general property of directed graphs.

## 9. Complexity and Graph Representations

Let `n=|V|` and `m=|E|` (for an undirected graph, each edge may be stored twice in the adjacency list):

- **Full-graph BFS/DFS with an adjacency list:** `O(n+m)` time, since each vertex is discovered at most once and each edge entry is inspected a constant number of times.
- **`visited/componentId/parent/depth` state:** `O(n)` space.
- **Queue/stack:** at most `O(n)` vertices/frames.
- **Component list:** `O(n)` vertex elements stored, in addition to the adjacency list structure.
- **Adjacency list:** `O(n+m)` space including stored edge entries.
- **Adjacency matrix:** `O(n²)` space; if processing each vertex scans all `n` columns, traversing the whole graph takes `O(n²)` time even when the graph is very sparse.

The sample Java code **sorts adjacency lists for deterministic discovery order**, so the initial build/sort step adds extra cost:

```text
O(n + m) to build the adjacency list,
O(sum_v degree(v) * log(max(1,degree(v)))) to sort,
then O(n + m) to traverse.
```

A simple upper bound for the sort is **`O(n+m log m)`** when `m>1`, though in practice the input order can be preserved if the problem does not require a specific traversal order. BFS/DFS **does not need sorting** to get the right vertex sets/components; sorting is only needed to control visit or output order.

### Parallel Edges and Self-Loops

In a multigraph, `m` counts parallel edges as well. The `O(n+m)` time bound still holds in terms of **the number of adjacency entries traversed**. Duplicate edges increase the cost of reading edges, but do not increase the number of vertex discoveries since each vertex is marked once.

A vertex with a self-loop is still one vertex; a self-loop creates no path to another vertex. **Do not turn each self-loop into a new component**, because components are defined on **vertices**, not edges.

### When the Graph Is Very Large

Use **iterative DFS** to avoid relying on Java's call stack. Use `ArrayDeque<Integer>` for BFS instead of `LinkedList` when you only need a queue, avoiding per-node linked allocations. If storing millions of edges, watch out for `ArrayList<Integer>` and `Integer` boxing overhead; array-based `head/to/next` or CSR (*compressed sparse row*) structures can be much more memory-efficient.

If the input has a large set of vertices labeled with strings, map labels to indices `0..n−1` first; never assume arbitrary numeric labels are contiguous array indices.

## 10. Choosing the Right Structure and Variant for the Goal

| Goal | Core State Information | Approach |
| --- | --- | --- |
| Only check if an undirected graph is connected | `visited` + one BFS/DFS pass | From any vertex if `n>0`, check whether all `n` vertices are visited |
| Count components | `visited`, `count` | Outer loop; increment `count` for each unvisited root |
| List vertices by component | `componentId` + `components` | Each traversal pass records a new group |
| Find component sizes | `componentId` or group and size | Count vertices discovered in each pass |
| Check if two vertices are connected | `componentId` | Compare IDs after decomposition (undirected graph) |
| Shortest path by **edge count** from root | BFS `distance` + `parent` | Each component has its own root during full-graph traversal |
| Deep traversal, cycle check, edge classification | DFS + `visited` + extra state | Cycle-detection rules differ between undirected and directed graphs |
| Many edge-addition operations and connectivity queries | DSU/Union-Find | Useful for **edge-insertion-only** undirected graphs; does not natively support edge deletion |
| Find weak components of a directed graph | Undirect edges, then BFS/DFS | Each edge `u→v` allows traversal in both directions |
| Find strong components of a directed graph | Kosaraju/Tarjan | Requires mutual directed reachability within the same SCC |

### How Does DSU Differ from BFS/DFS?

DSU (*Disjoint Set Union*, *Union-Find*) builds connectivity via `union(u,v)` operations for all undirected edges. Afterward, two vertices are connected if `find(u)==find(v)`.

**Strengths:** DSU is often very concise for connectivity queries after **edge insertions** and serves well as an **independent oracle** to verify BFS/DFS.

**Limitations:** DSU does not directly provide a traversal order, a BFS parent tree, or shortest distances. On a directed graph, running DSU on edges `u→v` gives **weak** connectivity by ignoring direction, not SCCs.

The Java lesson uses DSU to cross-check the component **partition**; BFS distances are checked with another algorithm, rather than using DSU to infer distances.

## 11. Java 17+ — All-Components BFS/DFS and Verification

The program **GraphComponentsDemo.java** includes:

1. A builder creating an undirected/directed graph from an `int[][]` edge list, validating `n` and endpoints while allowing self-loops and parallel edges.
2. `bfsAll`: outer loop over all roots, assigning `componentOf/parent/depth` and recording groups in dequeue order.
3. `dfsAll`: uses stack frames storing the next neighbor index to match recursive DFS without recursion.
4. An **11-vertex, 5-component** example printing exact orders, parents, and depths.
5. A **directed graph** counterexample distinguishing a directed search forest from weak components.
6. An independent verification suite **`verifyAllSmallGraphs`**: iterates over all simple undirected graphs for `n=0..5`, compares BFS/DFS partitions with DSU, verifies BFS depths against Floyd–Warshall, and checks that each parent is a valid edge and child depth equals parent depth + 1.
7. Additional checks on the sample graph containing a self-loop and parallel edges.

### Complete Source Code: GraphComponentsDemo.java

```java
import java.util.ArrayDeque;
import java.util.ArrayList;
import java.util.Arrays;
import java.util.Collections;
import java.util.List;

public class GraphComponentsDemo {
    record Graph(int n, List<List<Integer>> adjacent) {}

    record Walk(int[] componentOf, int[] parent, int[] depth,
                List<List<Integer>> components) {}

    // directed=false: bidirectional edges; directed=true: keep direction.
    // Does not mutate caller's edge array.
    static Graph fromEdges(int n, int[][] edges, boolean directed) {
        if (n < 0 || edges == null) {
            throw new IllegalArgumentException("bad graph size/edges");
        }

        List<List<Integer>> a = new ArrayList<>(n);
        for (int i = 0; i < n; i++) {
            a.add(new ArrayList<>());
        }

        for (int[] edge : edges) {
            if (edge == null || edge.length != 2) {
                throw new IllegalArgumentException("edge needs u,v");
            }
            int u = edge[0], v = edge[1];
            if (u < 0 || v < 0 || u >= n || v >= n) {
                throw new IllegalArgumentException(
                    "edge endpoint outside [0,n)");
            }

            a.get(u).add(v);
            if (!directed && u != v) {
                a.get(v).add(u);
            }
        }

        // Fix neighbor order so BFS/DFS output is deterministic.
        for (int u = 0; u < n; u++) {
            Collections.sort(a.get(u));
            a.set(u, List.copyOf(a.get(u)));
        }
        return new Graph(n, List.copyOf(a));
    }

    static Walk bfsAll(Graph g) {
        int n = g.n();
        int[] id = new int[n];
        int[] parent = new int[n];
        int[] depth = new int[n];
        Arrays.fill(id, -1);
        Arrays.fill(parent, -1);
        Arrays.fill(depth, -1);

        List<List<Integer>> components = new ArrayList<>();

        for (int root = 0; root < n; root++) {
            if (id[root] != -1) {
                continue;
            }

            int cid = components.size();
            List<Integer> order = new ArrayList<>();
            ArrayDeque<Integer> queue = new ArrayDeque<>();
            id[root] = cid;
            depth[root] = 0;
            queue.addLast(root);

            while (!queue.isEmpty()) {
                int u = queue.removeFirst();
                order.add(u);

                for (int v : g.adjacent().get(u)) {
                    if (id[v] != -1) {
                        continue;
                    }
                    // Mark immediately on enqueue.
                    id[v] = cid;
                    parent[v] = u;
                    depth[v] = depth[u] + 1;
                    queue.addLast(v);
                }
            }
            components.add(List.copyOf(order));
        }

        return new Walk(id, parent, depth, List.copyOf(components));
    }

    static final class Frame {
        final int vertex;
        int nextNeighbor;

        Frame(int vertex) {
            this.vertex = vertex;
        }
    }

    // Stack frame mimics exact recursive DFS discovery order.
    static Walk dfsAll(Graph g) {
        int n = g.n();
        int[] id = new int[n];
        int[] parent = new int[n];
        int[] depth = new int[n];
        Arrays.fill(id, -1);
        Arrays.fill(parent, -1);
        Arrays.fill(depth, -1);

        List<List<Integer>> components = new ArrayList<>();

        for (int root = 0; root < n; root++) {
            if (id[root] != -1) {
                continue;
            }

            int cid = components.size();
            List<Integer> order = new ArrayList<>();
            ArrayDeque<Frame> stack = new ArrayDeque<>();
            id[root] = cid;
            depth[root] = 0;
            order.add(root);
            stack.push(new Frame(root));

            while (!stack.isEmpty()) {
                Frame top = stack.peek();
                List<Integer> neighbors =
                    g.adjacent().get(top.vertex);

                if (top.nextNeighbor == neighbors.size()) {
                    stack.pop();
                    continue;
                }

                int v = neighbors.get(top.nextNeighbor++);
                if (id[v] != -1) {
                    continue;
                }

                id[v] = cid;
                parent[v] = top.vertex;
                depth[v] = depth[top.vertex] + 1;
                order.add(v);
                stack.push(new Frame(v));
            }

            components.add(List.copyOf(order));
        }

        return new Walk(id, parent, depth, List.copyOf(components));
    }

    static final class DSU {
        private final int[] leader;

        DSU(int n) {
            leader = new int[n];
            for (int i = 0; i < n; i++) {
                leader[i] = i;
            }
        }

        int find(int x) {
            while (leader[x] != x) {
                leader[x] = leader[leader[x]];
                x = leader[x];
            }
            return x;
        }

        void unite(int a, int b) {
            int ra = find(a), rb = find(b);
            if (ra != rb) {
                leader[ra] = rb;
            }
        }
    }

    // Independent oracle for distances in small graphs.
    // Self-loops must not overwrite d[i][i] = 0.
    static int[][] floydShortest(Graph g) {
        int n = g.n();
        int inf = 1_000_000;
        int[][] d = new int[n][n];

        for (int i = 0; i < n; i++) {
            Arrays.fill(d[i], inf);
            d[i][i] = 0;
            for (int v : g.adjacent().get(i)) {
                d[i][v] = Math.min(d[i][v], 1);
            }
        }

        for (int k = 0; k < n; k++) {
            for (int i = 0; i < n; i++) {
                for (int j = 0; j < n; j++) {
                    d[i][j] = Math.min(
                        d[i][j], d[i][k] + d[k][j]);
                }
            }
        }
        return d;
    }

    // For undirected graphs: compare with DSU and Floyd,
    // and check both BFS and DFS parent trees.
    static void verifyUndirected(Graph g, int[][] edges) {
        Walk bfs = bfsAll(g);
        Walk dfs = dfsAll(g);
        int n = g.n();

        DSU dsu = new DSU(n);
        for (int[] edge : edges) {
            dsu.unite(edge[0], edge[1]);
        }
        int[][] shortest = floydShortest(g);

        if (bfs.components().size() != dfs.components().size()) {
            throw new AssertionError("different component count");
        }

        for (int v = 0; v < n; v++) {
            int rootBfs =
                bfs.components().get(bfs.componentOf()[v]).get(0);
            int rootDfs =
                dfs.components().get(dfs.componentOf()[v]).get(0);

            // In BFS, depth is the minimum-edge distance from root.
            if (bfs.depth()[v] != shortest[rootBfs][v]) {
                throw new AssertionError("BFS shortest path");
            }

            for (Walk walk : new Walk[]{bfs, dfs}) {
                int root = walk == bfs ? rootBfs : rootDfs;
                int p = walk.parent()[v];

                if (v == root) {
                    if (p != -1 || walk.depth()[v] != 0) {
                        throw new AssertionError("root metadata");
                    }
                } else {
                    if (p < 0
                            || !g.adjacent().get(p).contains(v)
                            || walk.componentOf()[p]
                               != walk.componentOf()[v]
                            || walk.depth()[v]
                               != walk.depth()[p] + 1) {
                        throw new AssertionError("tree parent/depth");
                    }
                }
            }

            for (int u = 0; u < n; u++) {
                boolean expected = dsu.find(u) == dsu.find(v);
                boolean sameBfs = bfs.componentOf()[u]
                                  == bfs.componentOf()[v];
                boolean sameDfs = dfs.componentOf()[u]
                                  == dfs.componentOf()[v];

                if (sameBfs != expected || sameDfs != expected) {
                    throw new AssertionError("wrong partition");
                }
            }
        }
    }

    // All simple undirected graphs n=0..5:
    // 1+1+2+8+64+1024 = 1100 graphs.
    static int verifyAllSmallGraphs() {
        int checked = 0;

        for (int n = 0; n <= 5; n++) {
            List<int[]> possible = new ArrayList<>();
            for (int u = 0; u < n; u++) {
                for (int v = u + 1; v < n; v++) {
                    possible.add(new int[]{u, v});
                }
            }

            int graphs = 1 << possible.size();
            for (int bits = 0; bits < graphs; bits++) {
                List<int[]> chosen = new ArrayList<>();
                for (int e = 0; e < possible.size(); e++) {
                    if ((bits & (1 << e)) != 0) {
                        chosen.add(possible.get(e));
                    }
                }
                int[][] edges =
                    chosen.toArray(new int[0][]);
                Graph g = fromEdges(n, edges, false);
                verifyUndirected(g, edges);
                checked++;
            }
        }
        return checked;
    }

    public static void main(String[] args) {
        int[][] edges = {
            {0,1}, {0,2}, {1,3}, {2,3},
            {4,5}, {5,6}, {7,7}, {8,9}, {0,1}
        };
        Graph g = fromEdges(11, edges, false);
        Walk bfs = bfsAll(g);
        Walk dfs = dfsAll(g);

        List<Integer> sizes = new ArrayList<>();
        for (List<Integer> group : bfs.components()) {
            sizes.add(group.size());
        }

        System.out.println("BFS components: "
                           + bfs.components());
        System.out.println("Component sizes: " + sizes);
        System.out.println("BFS componentId: "
                           + Arrays.toString(bfs.componentOf()));
        System.out.println("BFS parent: "
                           + Arrays.toString(bfs.parent()));
        System.out.println("BFS depth: "
                           + Arrays.toString(bfs.depth()));

        System.out.println("DFS components: "
                           + dfs.components());
        System.out.println("DFS parent: "
                           + Arrays.toString(dfs.parent()));
        System.out.println("DFS depth: "
                           + Arrays.toString(dfs.depth()));

        int[][] directedEdges = {{0,1}, {2,1}};
        Graph directed = fromEdges(3, directedEdges, true);
        Graph undirectedView =
            fromEdges(3, directedEdges, false);

        System.out.println("Directed search forest: "
                           + bfsAll(directed).components());
        System.out.println("Weak components: "
                           + bfsAll(undirectedView).components());

        verifyUndirected(g, edges);
        System.out.println("Exhaustive undirected graphs n<=5: "
                           + verifyAllSmallGraphs() + " OK");
    }
}
```

### Compile and Run

Save with the exact name **GraphComponentsDemo.java**, then run with **JDK 17 or newer**:

```bash
javac -encoding UTF-8 GraphComponentsDemo.java
java GraphComponentsDemo
```

**Expected Stdout** (deterministic order because adjacency lists are sorted in ascending order):

```text
BFS components: [[0, 1, 2, 3], [4, 5, 6], [7], [8, 9], [10]]
Component sizes: [4, 3, 1, 2, 1]
BFS componentId: [0, 0, 0, 0, 1, 1, 1, 2, 3, 3, 4]
BFS parent: [-1, 0, 0, 1, -1, 4, 5, -1, -1, 8, -1]
BFS depth: [0, 1, 1, 2, 0, 1, 2, 0, 0, 1, 0]
DFS components: [[0, 1, 3, 2], [4, 5, 6], [7], [8, 9], [10]]
DFS parent: [-1, 0, 3, 1, -1, 4, 5, -1, -1, 8, -1]
DFS depth: [0, 1, 3, 2, 0, 1, 2, 0, 0, 1, 0]
Directed search forest: [[0, 1], [2]]
Weak components: [[0, 1, 2]]
Exhaustive undirected graphs n<=5: 1100 OK
```

### Why Do the Numbers Match?

- **BFS components** consists of five groups, including `[7]` with a self-loop and isolated `[10]`.
- **Component sizes** sum to `11`.
- **BFS parent/depth** shows the path from 0 to 2 has length 1 edge, and from 0 to 3 has length 2 edges.
- **DFS components** has the same vertex set in each group, though the order of the first group is `[0,1,3,2]`. DFS depth of 2 is 3 because the DFS tree goes through `0→1→3→2`.
- **Directed search forest** is simply the result of "scanning roots in order and following directed edges." The two groups `[0,1]` and `[2]` are not the weak/strong component partition of the directed graph.
- **Weak components** is obtained by ignoring edge direction, so all three vertices belong to the same group.
- **Exhaustive 1100**: all simple undirected graphs with 0..5 vertices. Each graph is checked by both traversal algorithms and DSU, along with comparing **BFS distances against Floyd–Warshall**. The sample graph with a self-loop and parallel edges is checked separately because the "simple" graphs in the exhaustive set do not contain those two edge types.

### Implementation Details to Note

**Do not mutate input:** `fromEdges` only reads `int[][] edges`; it creates new adjacency lists and sorts those lists. It does not sort or modify elements in the caller's edge array.

**Outer loop shares state:** `componentOf[]` is initialized to `−1` **once** before traversing the entire graph. After finishing one component, the assigned values remain intact for subsequent passes.

**BFS visited on enqueue:** `id[v]=cid` is assigned before `queue.addLast(v)`. This prevents duplicate queueing from cycles or parallel edges.

**Iterative DFS with frames:** `Frame.nextNeighbor` remembers the next neighbor index to inspect once the child branch completes. Thus discovery order matches recursive DFS rules when neighbors are sorted ascending, without using Java recursion.

**Independent test suite:** DSU does not use BFS/DFS; Floyd–Warshall does not use BFS's queue order either. If both BFS and DFS shared the same partitioning bug, comparing against DSU would still catch it. If both miscalculated depths, the Floyd and parent-edge checks would catch it.

**Limitations of testing:** Exhaustively checking 1,100 small graphs does not replace a proof for arbitrary `n,m`; in real systems, add large random tests, long path graphs, graphs with many parallel edges, and inputs approaching memory limits.

## 12. Handling Edge Cases

### Empty Graph

`n=0`, empty edge list. The outer loop does not run, `components` is empty, and the component count is **0**. Never synthesize an empty component and print `count=1`.

### No Edges, Only Vertices

`n=4`, `edges=[]`. Result:

```text
[[0], [1], [2], [3]]
```

All vertices are isolated; each vertex is its own component.

### Connected Graph

`n=4`, edges `(0,1),(1,2),(2,3)`. Starting from root 0 visits all four vertices, so roots 1, 2, 3 are skipped. There is **1 component**.

### Vertex with a Self-Loop

`n=2`, only edge `(0,0)`. The two components are `[0]` and `[1]`. The self-loop at 0 creates no link to 1, and does not cause BFS/DFS to loop infinitely because 0 is already visited.

### Parallel Edges

`n=2`, two edges `(0,1),(0,1)`. There is only **1 component `{0,1}`**, not 2. When scanning the adjacency list, neighbor 1 may appear twice, but `componentOf[1]` was already set upon the first discovery.

### Out-of-Range Vertex

`n=3`, edge `(0,3)` is invalid data because valid indices are 0, 1, 2. The code throws `IllegalArgumentException`; never silently drop an edge unless a contract explicitly permits it.

### Two Different Query Sources

If you need shortest paths from a single source `s`, run BFS from `s` and keep unreachable vertices at `distance=-1` or `INF`. When running BFS over **all components**, each component gets its **own root** and depth resets to 0 at the new root. Do not use a forest's `depth` to report "distance from `s`" for vertices in other components.

### Interface with String Vertex Labels

Labels such as `"Hanoi"` or `"Danang"` are not directly array indices. Use a `Map<String,Integer>` to map each label to an integer `0..n−1`, build the graph on indices, and map results back when printing. Be careful to choose root traversal order as required by the specification: input order, alphabetical order, or assigned ID order.

## 13. Common Mistakes to Avoid

**1. Calling only `BFS(0)` and treating traversal as complete.** The graph may be disconnected; you need an outer loop over all vertices when the goal is all components.

**2. Resetting `visited` on each root iteration.** The same component will be traversed and counted repeatedly. Initialize once per graph/problem.

**3. Forgetting to initialize `componentId[]=-1`.** Java arrays default to 0, colliding with the first component ID. Use a sentinel that does not conflict with valid IDs.

**4. Marking `visited` too late in BFS.** If marked only on dequeue, other neighbors may enqueue the same vertex multiple times. Mark on **enqueue**.

**5. Missing isolated vertices.** Iterating only over the edge list and creating state only for endpoints misses vertices with no edges. Take `n` from the problem input and create state for all `0..n−1`.

**6. Forgetting the reverse direction of undirected edges.** For `(u,v)`, allow going from `u` to `v` and from `v` to `u`. Adding only one direction yields wrong connectivity partitions.

**7. Confusing DFS depth with shortest path.** DFS goes deep first, so DFS tree depth is not guaranteed to be minimum; use BFS for unweighted graphs.

**8. Using recursive DFS on very long paths without checking stack limits.** This can throw `StackOverflowError` in Java. An iterative version with `ArrayDeque` is safer regarding the call stack.

**9. Calling a FIFO queue DFS, or a LIFO stack BFS.** The two produce different discovery orders and depth semantics.

**10. Forgetting to handle duplicate edges and self-loops via `visited`.** Each vertex should be discovered once even if adjacency lists contain duplicate entries.

**11. Comparing print order of two algorithms and assuming the partition is wrong.** BFS and DFS may print vertices in different orders, yet the vertex sets of components must match. When testing, compare **same-component equivalence**, not necessarily traversal order.

**12. Calling BFS groups on a directed graph SCCs.** Directed reachability is asymmetric; use Tarjan/Kosaraju for SCCs, or ignore edge direction for weak components.

**13. Confusing a BFS forest with single-source BFS.** Each new root's depth is 0; different components have no finite distance between vertices.

**14. Using `Integer` boxing and allocating huge lists without estimating RAM.** For massive graphs, use more memory-efficient adjacency representations.

**15. Not validating endpoint indices.** An edge `(u,v)` with `u/v` outside `0..n−1` must be caught before adding to adjacency lists.

**16. Failing to specify whether input is a simple graph or multigraph.** Parallel edges increase adjacency entry counts; do not infer edge count from degree sums without knowing how self-loops are stored.

**17. Thinking sorting adjacency lists is required for BFS/DFS correctness.** Sorting only affects visit **order**, not the correctness of vertex sets. When order is unspecified, input order can be kept.

**18. Using DSU to obtain distances.** DSU only tracks connected groups and does not give shortest paths; use BFS for edge-count distances.

## 14. Practice Exercises

**Exercise 1 — Edge-less Graph.** Given `n=6` and `E=∅`, how many components are there? Write `componentId` and `depth` if roots are scanned in ascending order from 0.

**Exercise 2 — Five Groups.** Using the 11-vertex graph from Section 1, trace BFS manually per group. Why are `[7]` and `[10]` separate components even though one has a self-loop and one is isolated?

**Exercise 3 — BFS Layers.** Given edges `(0,1),(0,2),(1,3),(2,3)`, compute `parent` and `depth` for BFS from 0. Why is `depth[3]=2`?

**Exercise 4 — DFS Tree.** With the same graph and adjacency lists sorted ascending, write the recursive DFS discovery order from 0. Why is `depth_DFS[2]=3` still a valid DFS result despite the direct edge `0–2`?

**Exercise 5 — Visited at Enqueue.** Build a triangle graph and trace BFS marking only on dequeue. Compare how many times a vertex can appear in the queue versus marking on enqueue.

**Exercise 6 — Parallel Edges.** Create `n=3`, edge `(0,1)` appearing three times, vertex 2 isolated. Predict the adjacency lists and component count; add the visited check so each vertex is enqueued once.

**Exercise 7 — Directed Graph.** Given edges `0→1,2→1`, run outer-loop BFS following directed edges. Then undirect the edges and run again. Explain why the directed forest is not an SCC partition.

**Exercise 8 — Cross-Checking with DSU.** Given 5 vertices and edges `(0,1),(1,2),(3,4)`, union all edges and compare with BFS/DFS. Can DSU give the shortest distance between 0 and 2?

**Exercise 9 — Root of Each Group.** When roots are scanned in ascending order and each component is fully traversed, prove that the root of each component is the **minimum-ID vertex in that component**.

**Exercise 10 — Large Path Graph.** Create `n=100000`, edges `(i,i+1)` for `i=0..n−2`. Compare call stack limits of recursive DFS versus an iterative frame stack in Java.

**Exercise 11 — Multiple Pair Queries.** After one component decomposition, how do you use `componentId[]` to answer 100,000 queries "are `u` and `v` connected?" If edge insertions are interleaved with queries, when is DSU more suitable?

**Exercise 12 — Exhaustive Testing.** Enumerate all simple undirected graphs with `n≤4`; cross-check BFS, DFS, and DSU. Why is the number of graphs for `n=4` equal to `2^6=64`? Extend testing to `n=5`.

## 15. Pre-Submission Checklist

1. **Know the graph type:** Undirected or directed? If directed, is the goal a search forest, weak components, or SCCs?
2. **All `n` vertices included:** Including isolated vertices not appearing in any edge?
3. **Initialized properly:** `visited=false` or `componentId=-1` once before the entire root loop?
4. **Complete outer loop:** Scanned roots from 0 to `n−1` and started traversal only when unvisited?
5. **Immediate marking:** BFS marks visited on enqueue; DFS marks on push/entry?
6. **Consistent state:** `parent`, `depth`, `componentId` of every vertex assigned on first discovery?
7. **Edges built properly:** Undirected graphs have both directions, and self-loops/parallel edges do not duplicate vertices?
8. **Valid grouping:** Groups are disjoint, their union equals the whole vertex set, and total size equals `n`?
9. **Correct distance meaning:** BFS depth is minimum edges from **its own component's root**; DFS depth is not necessarily shortest?
10. **Reasonable resources:** `O(n+m)` traversal time with adjacency list, `O(n+m)` total space; avoid overly deep recursive DFS?
11. **Is print order specified:** If ascending order is required, are adjacency lists sorted and roots scanned ascending?
12. **Tested edge cases:** `n=0`, no edges, one component, multiple components, self-loops, duplicate edges, isolated vertices, and directed example?
13. **Independently verified:** When appropriate, cross-checked partitioning with DSU and BFS distances with another oracle?

**Completion Criteria:** You can properly initialize traversal state, write an **outer loop over all vertices**, implement BFS/DFS to obtain all components of an **undirected graph** without skipping isolated vertices or double-counting, distinguish `parent/depth` between BFS and DFS, understand the boundaries of directed graphs, and verify a Java 17+ program using an independent method.
