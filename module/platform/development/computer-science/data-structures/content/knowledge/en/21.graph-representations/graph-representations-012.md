# Visited Markers, Parent Pointers, and Distances During Graph Traversal

When traversing a graph using **BFS** (*Breadth-First Search*) or **DFS** (*Depth-First Search*), an algorithm needs more than knowing which vertices were visited. We often also store **parent**, **distance**, **discovery time**, and **finish time** to describe the traversal process, construct a traversal tree, reconstruct paths, and analyze graph structure.

These fields answer different questions:

- **visited/color**: whether a vertex has been discovered or what processing state it is in.
- **parent**: which vertex first discovered this vertex in the traversal tree.
- **distance**: the minimum number of edges needed to reach this vertex from the source in an unweighted graph.
- **discovery/finish time**: when DFS enters and exits a vertex.

Do not conflate these meanings into a single field. In particular, **BFS parents form a shortest-path tree by edge count**, whereas **DFS parents only describe a traversal tree**; DFS depth is not shortest distance.

This lesson belongs to the **Graph Representations** chapter of the data structures module. We will formalize these metadata fields and their update invariants, implement BFS/DFS in Python, reconstruct paths, and contrast results on connected, disconnected, directed, and weighted graphs.

## Learning Objectives

After this lesson, you will be able to:

- Explain the roles of `visited` and white/gray/black colors in graph traversal.
- Build a `parent` array representing a BFS tree or DFS forest.
- Compute edge-count distances with BFS and understand when results are shortest paths.
- Distinguish BFS distance from DFS depth.
- Explain discovery time and finish time in DFS.
- Reconstruct a path from source to target using the `parent` array.
- Extend single-source traversal to full-graph traversal via a traversal forest.
- Distinguish DFS trees, connected components, and strongly connected components.
- Analyze O(V+E) time and O(V) space for traversal metadata.
- Select different algorithms when graphs are weighted.

## 1. Why Do We Need Metadata During Graph Traversal?

A graph may contain cycles, multiple paths to the same vertex, and disconnected components. If an algorithm merely follows edges without recording state, it can loop infinitely or process a vertex repeatedly.

Undirected graph example:

~~~text
    0
   / \
  1---2
   \ /
    3 --- 4

    5
~~~

From vertex 0 there are multiple paths to 3: 0–1–3 and 0–2–3. Vertex 5 is isolated from the rest.

During traversal, we need to know:

- Which vertices have been discovered so they are not re-added to the queue/stack.
- Which vertex was used to discover another vertex.
- Which path the algorithm took to reach a target.
- Which vertices are unreachable from the source.
- In DFS, whether a branch has finished or still sits on the recursion stack.

### Common Metadata Fields

| Field | Meaning | Commonly used in |
|---|---|---|
| `visited` or `color` | Discovery/processing state | BFS, DFS |
| `parent[v]` | Parent of v in traversal tree | BFS, DFS |
| `dist[v]` | Fewest edges from source to v | BFS on unweighted graphs |
| `tin[v]` | DFS discovery time of v | DFS |
| `tout[v]` | DFS finish time of v | DFS |
| `component[v]` | Assigned traversal tree/component ID | Full-graph traversal |

Not every algorithm needs all fields. BFS typically uses `visited`, `parent`, and `distance`; DFS typically uses `color`, `parent`, and entry/exit timestamps.

## 2. `visited`: Marking Discovered Vertices

The simplest form is a Boolean array:

~~~python
visited = [False] * n
~~~

Initially all vertices are undiscovered. When the algorithm first sees vertex v, set:

~~~python
visited[v] = True
~~~

Thereafter, encountering v again along another edge will not add v to the queue or stack as a new vertex.

### When to Mark?

In BFS, mark **immediately upon enqueueing**, rather than waiting until dequeueing. This guarantees each vertex is enqueued at most once.

Marking only when dequeueing allows multiple parents to enqueue the same unmarked vertex; the queue will hold duplicates and `parent`/`distance` can be overwritten.

~~~text
Avoid:
u sees v -> enqueue(v)
x also sees v -> enqueue(v)
v can enter the queue twice

Prefer:
u sees v -> visited[v] = True -> enqueue(v)
x sees v -> sees visited[v] is True -> skip
~~~

In recursive DFS, mark v immediately upon entering `visit(v)`, before iterating outgoing edges.

## 3. Three Colors in DFS: White, Gray, Black

DFS frequently uses three states to track progress:

- **WHITE**: undiscovered.
- **GRAY**: discovered and still active; the vertex's DFS call remains on the stack.
- **BLACK**: finished processing all outgoing edges.

~~~text
WHITE --discover--> GRAY --finish--> BLACK
~~~

Three colors carry finer detail than a Boolean `visited` array. If you only need to avoid revisiting, Boolean suffices; if you need to detect back edges or classify DFS edges, gray/black states are very useful.

### Color Invariants

- A vertex transitions from white to gray exactly once.
- A vertex transitions from gray to black exactly once.
- A black vertex never returns to gray or white.
- While processing u, all other gray vertices lie on the current ancestor path in recursive DFS.

The gray state detects edges leading from an active vertex to an active ancestor. In directed graphs, that signals a back edge and a directed cycle.

## 4. `parent`: Traversal Trees and Forests

When vertex v is first discovered from u, record:

\[
parent[v]=u.
\]

This states that the algorithm stepped from u to v to discover v. Parent edges form a **traversal tree** when run from a single source across its reachable portion.

The root source has no parent:

\[
parent[source]=None.
\]

For vertices unreachable from the source, `parent` is also typically `None`. Use `visited` or `distance` alongside it to distinguish the source from unreached vertices.

BFS tree example:

~~~text
        0
      /   \
     1     2
     |     |
     3     4

parent[0] = None
parent[1] = 0
parent[2] = 0
parent[3] = 1
parent[4] = 2
~~~

### Parent Need Not Be Unique

If multiple shortest paths exist to the same vertex, BFS picks a parent depending on neighbor inspection order in the adjacency list. Different parent trees can still be valid and yield the same optimal distances.

`parent` stores **one** path chosen by the algorithm, not all possible paths.

### Parent Is Not a Business-Domain Parent

`parent` here is a temporary relation created by a single traversal run. It does not mean u is a true parent of v in the business model, nor necessarily the lowest-weight edge.

## 5. `distance` in BFS: Fewest Edges from Source

For BFS on an unweighted graph, set:

\[
dist[source]=0.
\]

When discovering an unvisited vertex v from u:

\[
dist[v]=dist[u]+1.
\]

When v has not yet been discovered, assign `parent` and `distance` together:

~~~python
parent[v] = u
dist[v] = dist[u] + 1
visited[v] = True
queue.append(v)
~~~

BFS processes vertices in non-decreasing distance layers:

- Layer 0: source.
- Layer 1: vertices one edge from source.
- Layer 2: vertices two edges from source.
- ...

Because the queue is FIFO, every vertex in layer k is processed before any vertex in layer k+1 is dequeued. Hence, the first discovery of v yields a path with the fewest edges.

### Example

~~~text
       1
      / \
     0---2
      \ /
       3 --- 4

Source: 0

dist[0] = 0
dist[1] = 1
dist[2] = 1
dist[3] = 1
dist[4] = 2
~~~

If 0's adjacency list inspects 1, 2, 3, the parent of all three can be 0. Vertex 4 is discovered from 3, so `parent[4]=3`. If the graph had another edge connecting 1 to 4, neighbor ordering could change `parent[4]`, yet `dist[4]` remains 2.

### Unreachable Vertices

You can initialize:

~~~python
dist = [None] * n
~~~

`None` denotes no path yet from the source. After BFS, `dist[v]` stays `None` if v is unreachable from the source along edge directions.

If using integers, infinity can be used as the initial value, provided addition and comparisons stay consistent.

## 6. BFS Invariants

When BFS starts from source s, the following must always hold:

1. If v has been discovered, `visited[v]` is `True`.
2. If v=s, `dist[v]=0` and `parent[v]=None`.
3. For every discovered vertex v != s, `parent[v]` is an adjacent vertex with edge `parent[v] → v` (or the corresponding undirected edge).
4. For every discovered vertex v != s, `dist[v]=dist[parent[v]]+1`.
5. Each vertex is enqueued at most once when marked upon enqueueing.
6. Vertices in the queue appear in non-decreasing `distance` order.

Invariants 3 and 4 show that `parent` traces a path from s to v with exactly `dist[v]` edges. BFS's layered property guarantees no path uses fewer edges.

### Why Assign `parent` Upon Discovery?

Waiting until dequeue to assign `parent` allows multiple vertices to enqueue the same vertex. You would have to arbitrate which parent wins and risk overwriting a shorter path. Assigning `parent` at the exact moment `visited` turns `True` gives each vertex a stable parent in the BFS tree.

## 7. Reconstructing a Path Using `parent`

After BFS, if target t is reachable, trace `parent` backward from t to source s:

1. Start at t.
2. Append current vertex to a list.
3. Move to its `parent`.
4. Stop upon reaching `None`.
5. Reverse the list.

~~~python
def reconstruct_path(parent, dist, target):
    if dist[target] is None:
        return None

    path = []
    current = target

    while current is not None:
        path.append(current)
        current = parent[current]

    path.reverse()
    return path
~~~

Example:

~~~text
parent[4] = 3
parent[3] = 0
parent[0] = None

Backtrack: 4 <- 3 <- 0
Reverse:   0 -> 3 -> 4
~~~

Reconstruction complexity is O(L_path), where L_path is the path's edge count. This is the necessary cost to output the full path.

If only distance is needed, reading `dist[t]` is O(1) after BFS finishes.

## 8. Implementing BFS Storing `visited`, `parent`, and `distance`

Example using an adjacency list with vertices numbered 0 to n−1:

~~~python
from collections import deque


def bfs_metadata(adj, source):
    n = len(adj)
    if not 0 <= source < n:
        raise IndexError("source out of range")

    visited = [False] * n
    parent = [None] * n
    dist = [None] * n
    order = []

    queue = deque([source])
    visited[source] = True
    dist[source] = 0

    while queue:
        u = queue.popleft()
        order.append(u)

        for v in adj[u]:
            if not visited[v]:
                visited[v] = True
                parent[v] = u
                dist[v] = dist[u] + 1
                queue.append(v)

    return {
        "visited": visited,
        "parent": parent,
        "dist": dist,
        "order": order,
    }


adj = [
    [1, 2, 3],  # 0
    [0, 4],     # 1
    [0, 4],     # 2
    [0, 4],     # 3
    [1, 2, 3],  # 4
    [],         # 5: isolated
]

result = bfs_metadata(adj, 0)

assert result["dist"] == [0, 1, 1, 1, 2, None]
assert result["parent"][0] is None
assert result["parent"][4] in (1, 2, 3)
assert result["visited"][5] is False
assert reconstruct_path(
    result["parent"], result["dist"], 4
)[0] == 0
~~~

The function also returns `order`, the dequeue order of vertices. This order can change when neighbor order in the adjacency list changes; shortest distances remain accurate.

### Multi-Source BFS

With multiple simultaneous sources, set `dist` of all sources to 0 and enqueue all of them before starting the loop. Then `dist[v]` is the shortest distance to the **nearest source** in the source set. Each vertex's `parent` leads back to whichever source discovered it.

## 9. DFS: `parent` and Depth in the DFS Tree

DFS goes deep along a branch before backtracking. When discovering v for the first time from u, record `parent[v]=u` just like BFS. These parents form a DFS tree.

However, **DFS depth is not shortest distance**. DFS can follow a long detour before exploring a shorter edge.

Example:

~~~text
0 --- 1 --- 2 --- 3
|               /
+---------------+

Edge 0 -> 3 has length 1.
DFS may visit 0 -> 1 -> 2 -> 3 first,
so depth_DFS[3] = 3.
The shortest distance from 0 to 3 is still 1.
~~~

DFS parents are useful for:

- Reconstructing paths inside the DFS tree.
- Analyzing traversal structure and detecting cycles.
- Building a DFS forest for disconnected graphs.
- Determining ancestor/descendant relationships in the DFS tree.

Never substitute DFS depth for BFS `dist` when the problem asks for fewest edges.

## 10. Discovery Time and Finish Time

In DFS, each vertex receives two timestamps:

- **tin[v]** (*discovery/entry time*): when v is first entered.
- **tout[v]** (*finish/exit time*): when all outgoing edges of v have been explored and DFS leaves v.

A counter incremented at each recorded event works:

~~~text
visit(u):
    tin[u] = ++timer
    process edges and recurse into children
    tout[u] = ++timer
~~~

For every visited vertex:

\[
tin[v] < tout[v].
\]

Nested intervals reflect ancestor relationships in the DFS tree. If u is a proper ancestor of v in the DFS tree, then:

\[
tin[u] < tin[v] < tout[v] < tout[u].
\]

If two intervals are disjoint, the two vertices lie in independently completed DFS branches in the traversal tree or forest.

### Intuition Example

~~~text
DFS enters A       tin[A] = 1
  DFS enters B     tin[B] = 2
    DFS enters D   tin[D] = 3
    exits D        tout[D] = 4
  exits B          tout[B] = 5
  DFS enters C     tin[C] = 6
  exits C          tout[C] = 7
exits A            tout[A] = 8

B's interval lies completely inside A's interval.
~~~

Timestamps are event sequence numbers, not wall-clock time or edge distance from the source.

## 11. Implementing DFS with `parent`, Colors, and Timestamps

The recursive implementation below builds a **DFS forest** over all vertices, even if the graph is disconnected:

~~~python
def dfs_metadata(adj):
    n = len(adj)
    WHITE, GRAY, BLACK = 0, 1, 2

    color = [WHITE] * n
    parent = [None] * n
    tin = [None] * n
    tout = [None] * n
    component = [None] * n
    order = []
    timer = 0
    component_id = 0

    def visit(u, cid):
        nonlocal timer

        color[u] = GRAY
        timer += 1
        tin[u] = timer
        component[u] = cid
        order.append(u)

        for v in adj[u]:
            if color[v] == WHITE:
                parent[v] = u
                visit(v, cid)

        color[u] = BLACK
        timer += 1
        tout[u] = timer

    for root in range(n):
        if color[root] == WHITE:
            visit(root, component_id)
            component_id += 1

    return {
        "color": color,
        "parent": parent,
        "tin": tin,
        "tout": tout,
        "component": component,
        "order": order,
        "component_count": component_id,
    }
~~~

### Meaning of `component` in DFS Results

For undirected graphs, each tree in the DFS forest corresponds to exactly one connected component.

For directed graphs, `component` in the snippet is merely the DFS tree ID by starting order; it is **not** a *strongly connected component*. Finding SCCs requires dedicated algorithms such as Kosaraju or Tarjan.

### Recursion Limits

Recursive DFS is clean to write, yet a path-like graph can produce O(V) recursion depth. On very large graphs, Python's recursion limit can be exceeded. Use iterative DFS with an explicit stack instead; if exact `tin`/`tout` matching recursive DFS are needed, each stack frame must also store the next edge index for that vertex.

## 12. Iterative DFS and Stack Frames

A simple iterative DFS can store `visited` and `parent`:

~~~python
def dfs_iterative(adj, source):
    n = len(adj)
    if not 0 <= source < n:
        raise IndexError("source out of range")

    visited = [False] * n
    parent = [None] * n
    order = []

    stack = [source]
    visited[source] = True

    while stack:
        u = stack.pop()
        order.append(u)
        for v in reversed(adj[u]):
            if not visited[v]:
                visited[v] = True
                parent[v] = u
                stack.append(v)

    return visited, parent, order
~~~

This approach avoids pushing the same vertex multiple times by marking upon push. If multiple branches push a vertex before it is popped, `parent` can differ from the recursive DFS tree. When exact discovery/finish times must be simulated, use stack frames storing the vertex and next neighbor index.

The code below mirrors recursive DFS closely: each frame remembers the next neighbor index, so a child finishes completely before the parent moves to its next edge. It produces `parent`, colors, and `tin`/`tout` without using Python's call stack:

~~~python
def dfs_iterative_metadata(adj):
    n = len(adj)
    WHITE, GRAY, BLACK = 0, 1, 2
    color = [WHITE] * n
    parent = [None] * n
    tin = [None] * n
    tout = [None] * n
    component = [None] * n
    order = []
    timer = 0
    component_id = 0

    for root in range(n):
        if color[root] != WHITE:
            continue

        color[root] = GRAY
        timer += 1
        tin[root] = timer
        component[root] = component_id
        order.append(root)
        stack = [(root, 0)]

        while stack:
            u, next_index = stack[-1]

            if next_index < len(adj[u]):
                v = adj[u][next_index]
                stack[-1] = (u, next_index + 1)

                if color[v] == WHITE:
                    parent[v] = u
                    color[v] = GRAY
                    timer += 1
                    tin[v] = timer
                    component[v] = component_id
                    order.append(v)
                    stack.append((v, 0))
            else:
                stack.pop()
                color[u] = BLACK
                timer += 1
                tout[u] = timer

        component_id += 1

    return parent, color, tin, tout, component, order
~~~

Given the same adjacency list order, the stack-frame version and recursive version produce identical discovery order, `parent`, and `tin`/`tout`. Explicit stack memory is at most O(V).

## 13. Classifying Edges Using DFS Colors and Timestamps

In a directed graph, DFS classifies edges into:

- **Tree edge**: goes from the current gray vertex to a white vertex, discovering it.
- **Back edge**: goes to a gray vertex that is currently an ancestor on the DFS stack.
- **Forward edge**: goes to a black vertex that is a descendant in the DFS tree, but not a tree edge.
- **Cross edge**: goes between branches with no ancestor/descendant relationship.

u is an ancestor of v in the DFS tree if u's entry time precedes v's entry time while v's finish time precedes u's finish time.

In a directed graph, encountering a back edge indicates a directed cycle. Conversely, if DFS finds no back edge, the directed graph is a DAG.

In undirected graphs, because each edge is stored in both directions, the edge leading back to `parent` must be skipped when detecting cycles. Forward/cross edges as classified in directed DFS do not appear in standard undirected DFS; non-tree edges are normally back edges to ancestors.

If the undirected graph is a multigraph, skip only the exact **tree edge** used to move from parent to child. Store `edge_id` in stack/parent metadata; skipping every edge targeting `parent` would skip parallel edges and miss length-2 cycles. A self-loop is also a cycle and is recognized when an edge loops back to the currently gray vertex.

## 14. Full-Graph Traversal and Components

One BFS/DFS run from source s visits only vertices reachable from s. If the graph is disconnected, other vertices remain unvisited.

To traverse the entire graph, loop over all vertices:

~~~python
def bfs_forest(adj):
    from collections import deque

    n = len(adj)
    visited = [False] * n
    parent = [None] * n
    dist = [None] * n
    component = [None] * n
    component_id = 0

    for root in range(n):
        if visited[root]:
            continue

        queue = deque([root])
        visited[root] = True
        dist[root] = 0
        component[root] = component_id

        while queue:
            u = queue.popleft()

            for v in adj[u]:
                if not visited[v]:
                    visited[v] = True
                    parent[v] = u
                    dist[v] = dist[u] + 1
                    component[v] = component_id
                    queue.append(v)

        component_id += 1

    return parent, dist, component, component_id
~~~

For undirected graphs, each `component_id` identifies one connected component, and `dist` measures distance from that component's chosen root. Each tree's root has `parent` `None` and `dist` 0.

For directed graphs, the output is a forest shaped by traversal rules and starting vertex order; do not call it an SCC partition. Reachability in directed graphs is not symmetric.

## 15. Weighted Graphs: `distance` Is No Longer Edge Count

BFS produces shortest distances by **edge count**. When edges have differing weights, the fewest-edge path may not have the smallest total weight.

Example:

~~~text
A --2--> B --2--> D
A -------1-------> D

Path A -> D: 1 edge, total weight 1
Path A -> B -> D: 2 edges, total weight 4
~~~

Here BFS picks the fewest-edge path; in this example both criteria happen to pick A→D. However, if the direct edge had weight 10 and the two edges through B each had weight 4, BFS would still pick the one-edge path despite total cost 10 exceeding 8.

For weighted graphs:

- Dijkstra uses `dist` as best known total weight, updated via relaxation.
- Bellman–Ford applies when negative edges exist and no negative cycle affects results.
- Whenever relaxation improves `dist[v]`, `parent[v]` must also update to the edge that lowered the distance.
- If negative weights exist, BFS does not solve the shortest weighted path problem.

Thus the field name `dist` does not specify its meaning on its own. Document whether it means edge count or total weight.

## 16. Time and Space Complexity

With an adjacency list, BFS and DFS visit each vertex and edge a constant number of times:

| Operation | Time | Auxiliary space |
|---|---|---|
| Single-source BFS | O(V+E) | O(V) for queue and metadata |
| Single-source DFS | O(V+E) | O(V) for stack/recursion and metadata |
| Full-forest BFS/DFS | O(V+E) | O(V) |
| Reconstruct path | O(L_path) | O(L_path) |
| Allocate visited/parent/dist | O(V) | O(V) |
| Store tin/tout/color/component | O(V) | O(V) |

With an adjacency matrix, iterating a vertex's neighbors scans V cells; BFS/DFS usually costs O(V²) time, even when the graph is sparse.

Storing `visited`, `parent`, `dist`, `tin`, `tout`, and `component` gives O(V) elements per array; total metadata remains O(V), increasing only constant space factors.

## 17. Common Mistakes

1. **Marking `visited` too late in BFS:** can enqueue the same vertex multiple times.
2. **Assigning `parent` after dequeue:** multiple parents can race and overwrite results.
3. **Forgetting the source's `parent`:** traversal tree roots normally have `parent` `None`.
4. **Confusing `parent` with real domain hierarchy:** `parent` belongs solely to one traversal run.
5. **Assuming `parent` is unique:** multiple valid shortest paths can produce different BFS trees.
6. **Using DFS depth as shortest distance:** DFS does not guarantee fewest-edge paths.
7. **Using BFS for arbitrary weighted shortest paths:** BFS optimizes edge count, not differing total weights.
8. **Not checking for `None` `dist`:** unreachable vertices have no path to reconstruct.
9. **Forgetting termination condition during reconstruction:** stop at root where `parent` is `None`.
10. **Confusing `tin` with distance:** `tin` is DFS event sequence order, not edge count from source.
11. **Assigning `tout` right upon entering DFS:** `tout` is recorded only after all outgoing edges finish.
12. **Confusing gray with black:** gray is still on the stack; black has finished processing.
13. **Calling a directed DFS tree an SCC:** a DFS forest does not automatically compute strongly connected components.
14. **Running from only one source when full-graph traversal is needed:** loop over unvisited vertices.
15. **Assuming simple iterative DFS matches recursive `tin`/`tout`:** stack frames are needed to mirror entry/exit events.
16. **Ignoring parallel edges or self-loops:** they affect cycle detection and scanned edge counts.
17. **Overlooking adjacency list ordering:** parent and traversal order can shift while correctness stays intact.
18. **Using an adjacency matrix yet claiming O(V+E) for BFS/DFS:** scanning matrix rows pushes cost to O(V²).

## 18. Self-Check Exercises

Use this undirected graph for Questions 1–6:

~~~text
Edges: 0-1, 0-2, 1-2, 1-3, 2-3, 3-4
Vertex 5 is isolated.
BFS source: 0
~~~

**Question 1.** What is the source's `dist`? Which vertices are exactly one edge from the source?

**Question 2.** If 3 is discovered from 1, what is `parent[3]` and what is `dist[3]`?

**Question 3.** Why can `parent[3]` be 1 or 2 depending on adjacency list order while `dist[3]` remains right?

**Question 4.** How should `dist[5]` be represented after BFS from 0? Why?

**Question 5.** If 4's parent is 3 and 3's parent is 1, reconstruct the path from 0 to 4 given `parent[1]=0`.

**Question 6.** If DFS follows 0→1→3→4 before backtracking, what is the DFS depth of 4? Does that prove the shortest distance is 3?

**Question 7.** Distinguish WHITE, GRAY, and BLACK states.

**Question 8.** Vertex v has `tin[v]=4` and `tout[v]=11`. What inequality must a descendant u's interval satisfy relative to these two timestamps?

**Question 9.** Why does an edge in recursive DFS from the current vertex to a GRAY vertex signal a directed cycle?

**Question 10.** Does a DFS forest on a directed graph automatically reveal strongly connected components?

**Question 11.** When running BFS on a graph with weights 2, 5, and 9, what quantity does the computed `dist` represent?

**Question 12.** If Dijkstra finds a better path to v via u, which metadata fields must be updated?

**Question 13.** Why is adjacency-list BFS/DFS O(V+E), whereas adjacency-matrix BFS/DFS is typically O(V²)?

**Question 14.** When is iterative DFS with stack frames needed instead of a vertex-only stack?

### Answer Hints

1. `dist[0]=0`; vertices 1 and 2 are directly adjacent to 0 so `dist=1`.
2. `parent[3]=1`; path 0→1→3 has two edges so `dist[3]=2`.
3. BFS can find any one of multiple shortest paths; neighbor ordering decides which path is discovered first without changing minimum edge count.
4. `dist[5]=None` (or infinity by convention) because 5 is unreachable from 0.
5. Backtrack 4←3←1←0, reverse to get 0→1→3→4.
6. DFS depth of 4 is 3. In this graph, the shortest path to 4 also has 3 edges; however, that must be verified via BFS or graph reasoning, not inferred solely from DFS depth. Another graph could have a shorter path that DFS did not take first.
7. WHITE is undiscovered; GRAY is discovered and active; BLACK has finished all outgoing edges.
8. If v is a proper ancestor of u, then `tin[v] < tin[u] < tout[u] < tout[v]`.
9. A GRAY vertex still lies on the active recursion path; an edge to an active ancestor closes a directed cycle.
10. No. You need an SCC algorithm like Kosaraju or Tarjan.
11. BFS computes edge count, treating each edge as one step; it does not optimize differing total weights.
12. Update `dist[v]` and `parent[v]=u` when relaxation succeeds; if using a priority queue, update/push the corresponding state.
13. Adjacency lists inspect only existing edges, totaling O(V+E); matrices scan V cells per vertex, giving O(V²).
14. When exact discovery/finish times and backtracking order of recursive DFS must be simulated without the call stack; each frame tracks the next neighbor index.

## Key Takeaways

During graph traversal, **visited/color** prevents repeated processing; **parent** records which vertex discovered a node and builds a traversal tree or forest. In BFS, initialize `dist[source]=0`, and when discovering v from u set `parent[v]=u`, `dist[v]=dist[u]+1`, and mark `visited` before enqueueing. On unweighted graphs, `dist` is the minimum edge count; `parent` enables reconstructing a shortest path.

In DFS, `parent` describes the DFS tree, while `tin`/`tout` record entry and exit times of a vertex. WHITE means unvisited, GRAY means in progress, BLACK means finished. Nested `tin`/`tout` intervals express ancestor/descendant relationships; DFS depth does not replace shortest distance. Nor does a DFS forest on a directed graph equal SCCs.

BFS/DFS on an adjacency list runs in O(V+E) time and O(V) metadata space. If a graph has differing edge weights, use an appropriate shortest-path algorithm and update `dist`/`parent` via relaxation. Always keep field meanings distinct, mark at the proper time, and handle unreachable vertices explicitly.
