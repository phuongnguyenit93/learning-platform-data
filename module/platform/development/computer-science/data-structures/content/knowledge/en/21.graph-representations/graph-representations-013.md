# Impact of Graph Representation on BFS, DFS, and Neighbor Traversal

**BFS** (*Breadth-First Search*) and **DFS** (*Depth-First Search*) are two foundational graph traversal algorithms. Both must iterate over the adjacent vertices of the current vertex, yet the cost of that step depends directly on **how the graph is stored**. With an adjacency list, we inspect only edges that actually exist; with an adjacency matrix, we must scan an entire row of V cells; with a plain edge list without an auxiliary index, we may have to scan all E edges every time neighbors are needed.

This lesson belongs to the **Graph Representations** chapter of the **COMPUTER_SCIENCE_DATA_STRUCTURES** module. We will use the same graph to compare adjacency lists, adjacency matrices, edge lists, and CSR; analyze neighbor traversal, BFS, and DFS costs in terms of V, E, and the visited portion of the graph; implement Python versions; and examine how neighbor ordering, edge direction, duplicate edges, and graph density affect results and performance. The key insight is that **BFS/DFS do not change their objective, yet the number of cells or edges inspected can vary drastically across representations**.

## 1. Graphs and Notation Used in Analysis

A graph is described by:

\[
G=(V,E)
\]

- V: number of vertices.
- E: number of edges.
- `deg(u)`: number of neighbors of u in an undirected graph; in directed graphs distinguish in-degree and out-degree.
- V_r: number of vertices visited from start vertex r.
- E_r: number of edges inspected in the portion of the graph reached by traversal.

When stating that BFS/DFS runs in O(V + E) time, we usually refer to traversing the whole graph or a connected component using a representation that enumerates neighbors in proportion to edge count. When starting from a single vertex, V_r and E_r describe the portion actually visited.

Example:

~~~text
0 ----- 1 ----- 3
|       |
|       |
2 ----- 4       5

V = {0, 1, 2, 3, 4, 5}
E = {(0,1), (0,2), (1,3), (1,4), (2,4)}
~~~

Vertex 5 is isolated. If BFS starts at 0, it visits vertices 0, 1, 2, 3, 4; vertex 5 is unreachable from 0.

## 2. The Common Step in BFS and DFS: Neighbor Traversal

In both BFS and DFS, after popping vertex u from the queue or stack, the algorithm needs all vertices v having an edge from u to v (or undirected edge u—v).

~~~text
             process vertex u
                    |
                    v
           find neighbors of u
                    |
           +--------+--------+
           |                 |
       v visited?       v unvisited
           |                 |
         skip            mark / add
                             |
                      queue or stack
~~~

Thus, the critical question for any graph representation is:

**Given u, how much work is required to retrieve all neighbors of u?**

- Adjacency list: O(deg(u)).
- Adjacency matrix: O(V), since row u must be scanned completely.
- Plain edge list: O(E), since every edge must be checked for touching u.
- CSR: O(deg(u)), since u's neighbors sit contiguously in an array slice.

This step dictates the total cost of BFS/DFS.

## 3. Adjacency List: Storing Only Existing Edges

An **adjacency list** keeps one neighbor list per vertex:

~~~text
0: [1, 2]
1: [0, 3, 4]
2: [0, 4]
3: [1]
4: [1, 2]
5: []
~~~

Undirected graphs store each edge in two lists: edge 0—1 appears in both 0's list and 1's list. Directed graphs store targets only in the source's list: edge u → v is recorded in `adj[u]`.

Adjacency lists store O(V + E) elements in total (undirected graphs store roughly 2E neighbor entries). When iterating u's neighbors, we loop directly over `adj[u]`, costing O(deg(u)).

This is the standard representation for sparse graphs and edge-traversal algorithms.

## 4. Adjacency Matrix: Scanning the Entire Row

An **adjacency matrix** has V rows and V columns. Cell `A[u][v]` indicates whether edge u → v exists:

~~~text
       0  1  2  3  4  5
0      0  1  1  0  0  0
1      1  0  0  1  1  0
2      1  0  0  0  1  0
3      0  1  0  0  0  0
4      0  1  1  0  0  0
5      0  0  0  0  0  0
~~~

When processing vertex u, we must inspect:

~~~python
for v in range(V):
    if matrix[u][v]:
        # v is a neighbor of u
        ...
~~~

Even when u has only one neighbor, the loop still checks V cells. Therefore:

\[
T_{\text{neighbors}}(u)=O(V).
\]

In exchange, checking a specific edge `matrix[u][v]` accesses a single cell in O(1). Matrices fit dense graphs or programs constantly testing specific edge existence.

## 5. Edge List: Compact, Yet Finding Neighbors Requires Scanning

An **edge list** stores only endpoint pairs:

~~~text
[(0, 1), (0, 2), (1, 3), (1, 4), (2, 4)]
~~~

Its advantage is simplicity and O(E) memory for edges (plus O(V) if the vertex set is also stored). Edge lists suit algorithms processing edges individually, like Kruskal.

However, finding all neighbors of u requires scanning the list:

~~~python
def neighbors_from_edge_list(edges, u, directed=False):
    result = []
    for a, b in edges:
        if a == u:
            result.append(b)
        elif not directed and b == u:
            result.append(a)
    return result
~~~

Each call checks up to E edges, taking O(E). If BFS/DFS calls this per visited vertex, total cost reaches O(V_r · E), or O(VE) for a full-graph traversal.

An edge list can still serve well as input. We commonly convert it once into an adjacency list in O(V + E), then run BFS/DFS on the new structure.

## 6. CSR: Compressed Adjacency Lists in Contiguous Arrays

**Compressed Sparse Row (CSR)** stores an adjacency list using two primary arrays:

- `offset`: V + 1 elements; neighbors of u lie in slice `neighbors[offset[u]:offset[u+1]]`.
- `neighbors`: holds adjacent vertex indices back-to-back.

Example:

~~~text
adjacency list:
0: [1, 2]
1: [0, 3, 4]
2: [0, 4]
3: [1]
4: [1, 2]
5: []

offset    = [0, 2, 5, 7, 8, 10, 10]
neighbors = [1, 2, 0, 3, 4, 0, 4, 1, 1, 2]

Neighbors of vertex 1:
neighbors[offset[1]:offset[2]]
= neighbors[2:5]
= [0, 3, 4]
~~~

CSR still iterates neighbors in O(deg(u)) and runs BFS/DFS in O(V + E). The practical difference is that data resides in contiguous arrays, reducing separate objects and pointers, typically improving cache locality and saving memory.

CSR fits large, sparse, rarely changing graphs. Dynamic edge insertions/deletions are harder than in ordinary adjacency lists because array slices must be shifted or rebuilt.

## 7. Comparing Neighbor Traversal Costs

For a single vertex u:

| Representation | How neighbors are found | Time |
| --- | --- | --- |
| Adjacency list | Iterate elements in `adj[u]` | O(deg(u)) |
| Adjacency matrix | Scan every column in row u | O(V) |
| Edge list | Scan all edges, filter edges touching u | O(E) |
| CSR | Iterate slice from `offset[u]` to `offset[u+1]` | O(deg(u)) |

The difference is not whether BFS/DFS knows what neighbors are; it lies in **how many entries must be examined to find those neighbors**.

## 8. How Does BFS Work?

BFS traverses layer by layer in distance from the start vertex. It uses a **FIFO queue**:

1. Push the start vertex onto the queue and mark it visited.
2. Pop the front vertex from the queue to process.
3. Iterate through all unvisited neighbors.
4. Mark each neighbor immediately when pushing onto the queue.
5. Repeat until the queue is empty.

~~~text
Start at 0:

        0
       / \
      1   2
     / \   \
    3   4   ...

BFS layers:
Layer 0: [0]
Layer 1: [1, 2]
Layer 2: [3, 4]
~~~

Marking upon enqueueing prevents a vertex from being added to the queue multiple times by different parents. In undirected graphs, it also prevents stepping backward across the edge just traversed.

## 9. BFS with an Adjacency List

~~~python
from collections import deque


def bfs_adjacency_list(adj, start):
    visited = {start}
    order = []
    queue = deque([start])

    while queue:
        u = queue.popleft()
        order.append(u)

        for v in adj[u]:
            if v not in visited:
                visited.add(v)       # Mark upon enqueueing.
                queue.append(v)

    return order


adj = [
    [1, 2],       # 0
    [0, 3, 4],    # 1
    [0, 4],       # 2
    [1],          # 3
    [1, 2],       # 4
    [],           # 5
]

assert bfs_adjacency_list(adj, 0) == [0, 1, 2, 3, 4]
~~~

With `visited` as a set, each vertex is added to the queue at most once. Each visited vertex's neighbor list is scanned once. Thus time on the reachable portion is O(V_r + E_r), assuming expected O(1) set lookups.

With an array `visited = [False] * V`, initializing the array takes O(V), so total time from one source is O(V + E_r). Traversing the whole graph as a BFS forest runs BFS from each unvisited vertex, totaling O(V + E).

## 10. BFS with an Adjacency Matrix

BFS keeps the same queue and `visited` rules; only neighbor retrieval changes:

~~~python
from collections import deque


def bfs_adjacency_matrix(matrix, start):
    n = len(matrix)
    visited = [False] * n
    visited[start] = True
    order = []
    queue = deque([start])

    while queue:
        u = queue.popleft()
        order.append(u)

        for v in range(n):
            if matrix[u][v] and not visited[v]:
                visited[v] = True
                queue.append(v)

    return order


matrix = [
    [0, 1, 1, 0, 0, 0],
    [1, 0, 0, 1, 1, 0],
    [1, 0, 0, 0, 1, 0],
    [0, 1, 0, 0, 0, 0],
    [0, 1, 1, 0, 0, 0],
    [0, 0, 0, 0, 0, 0],
]

assert bfs_adjacency_matrix(matrix, 0) == [0, 1, 2, 3, 4]
~~~

For each dequeued vertex, the loop scans `n = V` columns. If BFS visits V_r vertices, time is O(V · V_r), plus O(V) to initialize `visited`. In the worst case V_r = V, giving O(V²).

Even an isolated vertex forces scanning an entire V-cell row before learning it has no neighbors.

## 11. How Does DFS Work?

DFS goes deep down one branch before backtracking. It can be implemented recursively (call stack) or with an explicit stack.

~~~text
One DFS walk from 0:

0 -> 1 -> 3
     |
     +-> 4 -> 2

When a branch dead-ends, backtrack to try remaining branches.
~~~

DFS and BFS can visit the same set of reachable vertices in different orders. DFS is useful for:

- Finding connected components.
- Checking cycles.
- Finding topological order on a DAG.
- Analyzing entry/exit timestamps and graph edge structure.
- Finding any path.

Specific traversal order depends on the neighbor order returned by the representation.

## 12. Recursive DFS with an Adjacency List

~~~python
def dfs_recursive(adj, start):
    visited = set()
    order = []

    def visit(u):
        visited.add(u)
        order.append(u)

        for v in adj[u]:
            if v not in visited:
                visit(v)

    visit(start)
    return order


assert dfs_recursive(adj, 0) == [0, 1, 3, 4, 2]
~~~

`visit` is called once per vertex. Each neighbor list is scanned once, taking O(V_r + E_r) time. Call stack depth can reach O(V_r); on very long path-like graphs, language recursion limits can become an issue.

## 13. Iterative DFS with Stack Frames

A naive iterative DFS pushes all neighbors onto a stack. However, marking `visited` when pushing all neighbors can yield a different DFS tree order than recursive DFS when cross edges exist. To mirror recursive DFS faithfully while keeping one entry per vertex on the active path, store **frames containing the current vertex and a neighbor iterator**:

~~~python
def dfs_iterative(adj, start):
    visited = {start}
    order = [start]
    stack = [(start, iter(adj[start]))]

    while stack:
        u, neighbors = stack[-1]

        try:
            v = next(neighbors)
        except StopIteration:
            stack.pop()
            continue

        if v in visited:
            continue

        visited.add(v)
        order.append(v)
        stack.append((v, iter(adj[v])))

    return order


assert dfs_iterative(adj, 0) == dfs_recursive(adj, 0)
~~~

A frame advances to the next neighbor only after the previous neighbor's subtree completes. Hence visit order matches recursive DFS for the same adjacency list order. The stack holds at most O(V_r) frames; each edge is inspected once per adjacency list entry.

## 14. DFS with an Adjacency Matrix

With a matrix, each vertex still requires scanning all V columns. A `(u, next_column)` frame mirrors recursive DFS order without allocating separate iterators:

~~~python
def dfs_adjacency_matrix(matrix, start):
    n = len(matrix)
    visited = [False] * n
    visited[start] = True
    order = [start]
    stack = [(start, 0)]

    while stack:
        u, column = stack[-1]

        while column < n and (
            not matrix[u][column] or visited[column]
        ):
            column += 1

        if column == n:
            stack.pop()
            continue

        # Save the next column before descending into the new vertex.
        stack[-1] = (u, column + 1)
        visited[column] = True
        order.append(column)
        stack.append((column, 0))

    return order


assert dfs_adjacency_matrix(matrix, 0) == [0, 1, 3, 4, 2]
~~~

Each frame inspects at most V columns; at most V_r frames are opened. Time is therefore O(V · V_r), worst-case O(V²), and stack/`visited` use O(V) auxiliary space.

## 15. Comparing BFS and DFS Across Representations

For a single starting source, let V_r and E_r describe the visited portion:

| Representation | Iterate neighbors of u | BFS | DFS |
| --- | --- | --- | --- |
| Adjacency list | O(deg(u)) | O(V_r + E_r) | O(V_r + E_r) |
| Adjacency matrix | O(V) | O(V · V_r), worst O(V²) | O(V · V_r), worst O(V²) |
| Plain edge list | O(E) | O(V_r · E), worst O(VE) | O(V_r · E), worst O(VE) |
| CSR | O(deg(u)) | O(V_r + E_r) | O(V_r + E_r) |

These formulas assume:

- Adjacency list/CSR scans only edges attached to the active vertex.
- Matrix scans the entire row.
- Edge list has no auxiliary index, filtering the whole list per vertex.
- Appropriate `visited` set/array prevents processing a vertex multiple times.

When traversing the whole graph via a BFS/DFS forest, adjacency list and CSR cost O(V + E), matrix costs O(V²), and plain edge list can cost O(VE).

## 16. Same Algorithm, Different Visit Order

BFS/DFS determine the set of reachable vertices and discovery relationships, yet tie-breaking order among same-level neighbors or DFS branches depends on storage order:

- Adjacency list: element order in `adj[u]`.
- Adjacency matrix: column scan order, usually 0 to V − 1.
- Edge list: edge order appearing in the file/list.
- CSR: order inside vertex u's array slice.

For example, if `adj[0] = [2, 1]`, BFS can visit 2 before 1. If a matrix scans ascending indices, it inspects 1 before 2.

BFS distances in unweighted graphs do not depend on neighbor ordering, yet visit order and the resulting BFS tree can change. If deterministic output is required, sort neighbor lists or construct the representation in a fixed order; sorting adds preprocessing cost.

## 17. Directed, Undirected Graphs, and Parallel Edges

### Undirected Graphs

Each edge u—v normally appears twice in an adjacency list: v in `adj[u]` and u in `adj[v]`. During BFS/DFS, `visited` prevents bouncing back and forth endlessly.

### Directed Graphs

List `adj[u]` holds only vertices v with edge u → v. BFS/DFS from u follows outgoing edges; the result is vertices reachable along edge directions, not vertices that can reach u.

To traverse along incoming edges, store a reverse adjacency list or use a representation supporting incoming neighbor queries.

### Parallel Edges and Self-Loops

Adjacency lists can hold the same neighbor multiple times when parallel edges exist. Boolean matrices collapse them into one cell; count matrices or list matrices preserve per-edge multiplicity/IDs.

A self-loop u → u or u—u makes u a neighbor of itself. Because u is already marked `visited`, BFS/DFS skips revisiting it. The edge still exists in data and may need special attention if the algorithm cares about edge types or degrees.

## 18. Traversing Connected Components and Disconnected Graphs

BFS/DFS from a single source visits only the reachable component. To visit all vertices, including isolated ones, build a **traversal forest**:

~~~python
from collections import deque


def connected_components_by_bfs(adj):
    visited = set()
    components = []

    for start in range(len(adj)):
        if start in visited:
            continue

        component = []
        queue = deque([start])
        visited.add(start)

        while queue:
            u = queue.popleft()
            component.append(u)

            for v in adj[u]:
                if v not in visited:
                    visited.add(v)
                    queue.append(v)

        components.append(component)

    return components


assert connected_components_by_bfs(adj) == [
    [0, 1, 2, 3, 4], [5]
]
~~~

For undirected graphs, the output is the connected components. For directed graphs, the same snippet finds only reachable sets under the starting scan order, **not** strongly connected components; SCCs require dedicated algorithms such as Kosaraju or Tarjan.

With an adjacency list, the outer loop checks V vertices and each edge is scanned a constant number of times, totaling O(V + E). With a matrix, despite isolated vertices, each row still scans V columns, totaling O(V²).

## 19. When to Choose Which Representation?

| Situation | Usually suitable representation | Reason |
| --- | --- | --- |
| Sparse graph, frequent BFS/DFS | Adjacency list | Traverses only existing edges |
| Very large, static, sparse graph | CSR | Contiguous arrays, low overhead, strong locality |
| Dense graph, constant edge checks | Adjacency matrix | O(1) edge check, row scans waste little |
| Input is an edge list, per-edge processing | Edge list | Simple edge storage/iteration |
| Need BFS/DFS after receiving edge list | Convert to adjacency list/CSR | Avoids scanning E edges per vertex |
| Vertex count changes continuously | Adjacency list usually more flexible | No need to resize an entire V × V matrix |
| Must retain multiple parallel edges | Adjacency list or multigraph structure | Boolean matrix loses duplicate edge info |

### Graph Density

For a simple loopless undirected graph:

\[
E_{\max}=\frac{V(V-1)}2.
\]

Density is commonly computed as \(\rho=E/E_{\max}\). When E is much smaller than V², adjacency lists/CSR avoid scanning empty cells. When E approaches E_max, a matrix can be a good choice, especially if O(1) edge queries are needed.

No single density threshold works for every application. Factor in data types, cache behavior, update frequency, edge query frequency, and real memory costs.

## 20. Selection Workflow and Self-Check Questions

When a problem requires BFS, DFS, or neighbor traversal:

1. **Determine V and E:** is the graph sparse or dense; how many isolated vertices exist?
2. **Determine edge direction:** traverse outgoing edges or query incoming edges?
3. **Identify frequent operations:** list neighbors, check single edge, add/remove edges, or scan all edges?
4. **Pick representation:** adjacency list/CSR for sparse traversal; matrix for dense graphs and edge queries; edge list for edge processing or input format.
5. **Pick algorithm:** BFS uses a queue; DFS uses recursion or stack/frames.
6. **Set `visited` at the right time:** BFS marks on enqueue; DFS marks on discovery to prevent loops.
7. **Specify neighbor order:** decide whether deterministic visit order is required.
8. **Analyze cost properly:** use O(V_r + E_r), O(V · V_r), or O(V_r · E) according to how neighbors are fetched.
9. **Test edge-case graphs:** empty, isolated vertices, multiple components, self-loops, parallel edges, and directed edges.

### Self-Check Questions

1. Why do BFS/DFS always need a way to list neighbors of the current vertex?
2. How does an adjacency list iterate u's neighbors in O(deg(u))?
3. Why must an adjacency matrix scan V cells even when u has only one neighbor?
4. With a plain edge list, why does one neighbor lookup cost O(E)?
5. How does CSR locate u's neighbor slice using `offset`?
6. Which `visited` invariant keeps adjacency-list BFS at O(V + E)?
7. Why does adjacency-matrix BFS have worst-case O(V²)?
8. Why can iterative DFS with iterator frames match recursive DFS order?
9. How does neighbor order affect BFS/DFS and what stays unchanged?
10. Why can't BFS from one vertex reach an isolated vertex in another component?
11. How do you traverse all components using a BFS forest?
12. For directed graphs, in which vertex's list does an adjacency list store an edge?
13. Why can't a Boolean matrix retain information about parallel edges?
14. When should an edge list be converted to an adjacency list before running BFS/DFS?
15. Why does CSR fit large, static, sparse graphs?

**Key Takeaway:** BFS/DFS cost depends on **the cost of listing neighbors**. Adjacency lists and CSR iterate in O(deg(u)), so full traversal costs **O(V + E)**; adjacency matrices scan O(V) cells per visited vertex, costing **O(V · V_r)** and **O(V²)** worst-case; plain edge lists scan O(E) per vertex, potentially costing **O(VE)**. BFS uses a queue and DFS uses a stack/recursion; both preserve their meaning even when visit order shifts with neighbor ordering. Choose a representation based on graph density, query patterns, and how data mutates.
