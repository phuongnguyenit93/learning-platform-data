# Sparse Graphs, Dense Graphs, and Choosing a Storage Representation

A road map may contain millions of intersections, yet each intersection connects to only a handful of roads. Conversely, in a small interaction network or a graph describing near-complete relationships, most pairs of vertices may be connected. Both are graphs, yet their structures differ sharply. Choosing the right storage representation saves memory, accelerates neighbor traversal, and simplifies common operations.

A **sparse graph** has few edges compared to the total number of possible vertex pairs; a **dense graph** has edges covering a substantial fraction of those pairs. There is no single fixed percentage threshold applicable to every application. We must consider vertex count, edge count, graph type, primary operations, and memory limits together. Common representations include **adjacency lists**, **adjacency matrices**, **edge lists**, and **CSR (Compressed Sparse Row)**.

This lesson belongs to the **Graph Representations** chapter of the **COMPUTER_SCIENCE_DATA_STRUCTURES** module. The module builds foundations across **arrays, linked lists, stacks, queues, hash tables, trees, heaps, and graphs**, focusing on invariants, operations, and time/space complexity to select appropriate structures. This lesson explains how to identify sparse/dense graphs, compare costs across representations, and pick a structure matching real workloads.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Model a graph using vertex set V and edge set E.
2. Distinguish directed, undirected, weighted, multigraph, and simple graphs.
3. Define graph density and identify sparse versus dense cases.
4. Explain how to store a graph using an adjacency list, adjacency matrix, edge list, and CSR.
5. Compare space and time costs for edge checks, neighbor traversal, and edge addition/removal.
6. Understand why BFS/DFS on an adjacency list generally costs O(V+E), while a matrix typically requires O(V²).
7. Choose suitable representations for Dijkstra, Prim, Kruskal, and other graph algorithms.
8. Implement basic representations in Python and convert between them.
9. Properly handle zero weights, self-loops, parallel edges, and directed edges.
10. Make decisions grounded in numbers, workloads, and memory limits rather than merely labels of sparse/dense.

## 2. Graph Models and Edge Counts

### 2.1. What Is a Graph?

A graph is modeled as:

\[
G=(V,E)
\]

Where:

- V is the set of vertices, each representing an entity.
- E is the set of edges, each representing a relationship between vertices.

Road network example:

- Vertices are intersections.
- Edges are roads connecting two intersections.
- Edge weights can be distance, travel time, or cost.

Let V denote vertex count and E denote edge count. When analyzing complexity, clarify what conventions the algorithm uses for V and E. Throughout this lesson, V and E are the vertex count and edge count of the input graph.

### 2.2. Simple Undirected Graphs

In an undirected graph, an edge connecting u and v has no direction; (u,v) and (v,u) represent the same edge.

For a simple graph:

- No self-loops (edges from a vertex to itself).
- No parallel edges between the same pair of vertices.

The maximum number of edges is:

\[
E_{\max}=\frac{V(V-1)}{2}.
\]

For example, with 5 vertices, there are at most 10 edges.

### 2.3. Simple Directed Graphs

In a directed graph, edge u → v differs from v → u. Without self-loops, the maximum number of edges is:

\[
E_{\max}=V(V-1).
\]

If self-loops are allowed, the edge count can reach V².

### 2.4. Weighted Graphs

Each edge can carry a weight:

\[
w(u,v).
\]

Weights can be integers, floating-point numbers, times, distances, or costs. When stored in an adjacency list, we typically store `(v, weight)` pairs. In a matrix, cell `(u,v)` stores the weight if the edge exists.

Choose a value indicating "no edge" that cannot be confused with any valid weight. If weight 0 is meaningful, do not use 0 as the sentinel for missing edges.

### 2.5. Multigraphs and Self-Loops

Multigraphs allow multiple edges between the same pair of vertices. Then:

- Adjacency lists can store multiple entries for the same neighbor.
- Edge lists store each edge separately, preserving per-edge IDs and attributes.
- A simple matrix has only one cell for `(u,v)`; preserving multiple edges requires storing a list or auxiliary structure in each cell.

Self-loops can be stored in adjacency lists. For undirected graphs, the entry-count convention for self-loops must stay consistent: here it often stores one entry at that vertex rather than adding two copies like edges between two distinct vertices.

## 3. Sparse Graphs and Dense Graphs

### 3.1. Graph Density

For a simple undirected graph, density is:

\[
\rho=\frac{E}{V(V-1)/2}
=\frac{2E}{V(V-1)}
\]

when V > 1.

For a simple loopless directed graph:

\[
\rho=\frac{E}{V(V-1)}.
\]

Density lies between 0 and 1. Closer to 0 means sparser; closer to 1 means denser.

### 3.2. Sparse Graphs

A sparse graph has an edge count growing more slowly than V². A common form:

\[
E=O(V)
\]

or more broadly \(E\ll V^2\).

Examples:

- Road networks: each intersection usually connects to only a few other intersections.
- Social networks: an account's friend count is usually vastly smaller than total accounts.
- Package dependency graphs: each package depends on a modest number of other packages.
- 2D grid graphs: with V vertices, edge count is roughly a constant times V.

With V = 100,000 and E = 300,000, an adjacency matrix has 10 billion cells whereas an adjacency list stores only a few hundred thousand edge entries.

### 3.3. Dense Graphs

A dense graph has an edge count on the same order as V²:

\[
E=\Theta(V^2).
\]

Examples:

- Small networks where nearly all participants interact directly.
- Similarity matrices between objects after connecting all pairs above a threshold.
- Problem models with relationships between almost every pair of vertices.

With V = 1,000, a simple undirected graph has at most 499,500 edges. With 400,000 edges, density is roughly 0.80, and an adjacency matrix can be a reasonable choice.

### 3.4. No Universal Sparse/Dense Threshold

A graph at 10% density might be treated as dense in an algorithm checking millions of pairs continuously, yet still fit an adjacency list if memory is tight and algorithms mainly traverse existing neighbors.

Consider:

- Absolute V and E.
- Density \(\rho\).
- Per-entry memory footprint in the implementation language.
- Frequency of edge existence checks.
- Frequency of full neighbor iteration.
- Dynamic updates versus static data.
- Access structures required by downstream algorithms.

## 4. Adjacency List

### 4.1. Concept

An adjacency list stores the neighbors of each vertex. For each vertex u, we maintain a list of vertices v such that edge u → v exists.

Undirected graph example:

~~~text
0 --- 1
|     |
2 --- 3

Adjacency list:
0: [1, 2]
1: [0, 3]
2: [0, 3]
3: [1, 2]
~~~

For weighted graphs, each entry is typically `(v, weight)`.

### 4.2. Python Implementation

~~~python
def build_adjacency_list(n, edges, directed=False, weighted=False):
    graph = [[] for _ in range(n)]

    for edge in edges:
        if weighted:
            u, v, weight = edge
            graph[u].append((v, weight))
            if not directed and u != v:
                graph[v].append((u, weight))
        else:
            u, v = edge
            graph[u].append(v)
            if not directed and u != v:
                graph[v].append(u)

    return graph
~~~

Example:

~~~python
edges = [(0, 1), (0, 2), (1, 3), (2, 3)]
graph = build_adjacency_list(4, edges)

assert graph == [[1, 2], [0, 3], [0, 3], [1, 2]]
~~~

### 4.3. Memory

An adjacency list needs:

- O(V) lists or headers for vertices.
- O(E) entries for directed graphs.
- O(2E) entries for undirected graphs when each non-loop edge is stored at both ends.

Ignoring constants, space complexity is:

\[
O(V+E).
\]

This is why adjacency lists are typically preferred for sparse graphs.

### 4.4. Operation Time

Let deg(u) be u's neighbor count:

| Operation | Adjacency list |
| --- | --- |
| Iterate neighbors of u | O(deg(u)) |
| Check if u connects to v | O(deg(u)) with list |
| Append edge to end of list | O(1) amortized |
| Remove edge given endpoints | O(deg(u)) directed; O(deg(u)+deg(v)) undirected with list |
| Traverse whole graph | O(V+E) |

If each neighbor list is a set, edge check and edge removal can be expected O(1), though using more memory and not naturally preserving parallel edges. For weighted graphs or multigraphs, specify how individual edges are identified.

### 4.5. Advantages and Limitations

**Advantages:**

- Space scales with actual vertices and edges present.
- Neighbor iteration is very efficient.
- Adding edges is convenient.
- Well suited for BFS, DFS, and many sparse-graph algorithms.
- Naturally supports weighted graphs and multigraphs.

**Limitations:**

- Checking a specific edge with a list requires scanning the neighbor list.
- Deleting an edge with a list requires locating the entry.
- In very dense graphs, entry counts still approach O(V²).
- Python list-of-lists carries substantial object overhead compared to contiguous integer arrays.

## 5. Adjacency Matrix

### 5.1. Concept

An adjacency matrix is a V × V matrix. The cell at row u, column v indicates whether edge u → v exists.

For undirected graphs, the matrix is symmetric:

\[
A[u][v]=A[v][u].
\]

Example:

~~~text
Graph:
0 --- 1
|     |
2 --- 3

Matrix:
    0 1 2 3
0 [ 0 1 1 0 ]
1 [ 1 0 0 1 ]
2 [ 1 0 0 1 ]
3 [ 0 1 1 0 ]
~~~

In a boolean matrix, `True` means an edge exists and `False` means no edge exists.

### 5.2. Python Implementation for Unweighted Graphs

~~~python
def build_adjacency_matrix(n, edges, directed=False):
    matrix = [[False] * n for _ in range(n)]

    for u, v in edges:
        matrix[u][v] = True
        if not directed:
            matrix[v][u] = True

    return matrix
~~~

Checking an edge:

~~~python
matrix = build_adjacency_matrix(
    4,
    [(0, 1), (0, 2), (1, 3), (2, 3)],
)

assert matrix[0][1] is True
assert matrix[1][0] is True
assert matrix[0][3] is False
~~~

### 5.3. Weighted Matrix

For weighted graphs, use a sentinel like `None` to indicate no edge:

~~~python
def build_weight_matrix(n, edges, directed=False):
    matrix = [[None] * n for _ in range(n)]

    for u, v, weight in edges:
        matrix[u][v] = weight
        if not directed:
            matrix[v][u] = weight

    return matrix
~~~

An edge with weight 0 is still represented accurately:

~~~python
weighted = build_weight_matrix(
    3,
    [(0, 1, 0), (1, 2, 7)],
)

assert weighted[0][1] == 0
assert weighted[0][2] is None
~~~

If the problem permits multiple parallel edges with different weights, a single cell can store only one value. You must specify whether to keep the minimum/maximum edge, aggregate weights, or store a list of edges inside each cell if individual IDs must be retained.

### 5.4. Memory and Operations

A matrix always allocates V² cells, even when most vertex pairs have no edges:

\[
O(V^2).
\]

| Operation | Adjacency matrix |
| --- | --- |
| Check if u connects to v | O(1) |
| Add edge | O(1) |
| Remove edge | O(1) |
| Iterate neighbors of u | O(V) |
| Traverse whole graph | O(V²) |

### 5.5. Advantages and Limitations

**Advantages:**

- Fast O(1) edge checks.
- Simple edge addition/removal.
- Easy-to-understand and easy-to-implement structure.
- Contiguous matrix access can exploit locality.
- Suits dense graphs or problems repeatedly querying vertex-pair relationships.
- Bitset matrices can process many parallel relationships via bitwise operations.

**Limitations:**

- O(V²) memory even when the graph is very sparse.
- Iterating neighbors of a vertex requires scanning the whole row.
- Growing V may require allocating a larger matrix.
- With Python list-of-lists, actual memory footprint far exceeds one bit per pair.

## 6. Edge List

### 6.1. Concept

An edge list stores each edge once as a pair `(u,v)` or triple `(u,v,w)`.

~~~text
Edges:
(0, 1)
(0, 2)
(1, 3)
(2, 3)
~~~

For undirected graphs, each edge is normally stored once. For directed graphs, endpoint order expresses direction.

### 6.2. Python Implementation

~~~python
def build_edge_list(edges, weighted=False):
    if weighted:
        return [(u, v, weight) for u, v, weight in edges]

    return [(u, v) for u, v in edges]
~~~

### 6.3. Memory and Operations

An edge list uses O(E) space. To learn which neighbors a vertex has, we must scan edges or build an auxiliary index.

| Operation | Plain edge list |
| --- | --- |
| List all edges | O(E) |
| Check if u connects to v | O(E) |
| Find edges incident to u | O(E) |
| Append edge to end of list | O(1) amortized |
| Remove edge by ID or content | O(E) with linear search |

### 6.4. When Is an Edge List a Good Choice?

- Input data is already an edge list.
- The algorithm needs to sort or iterate all edges.
- Kruskal needs to sort edges by weight.
- Per-edge IDs, types, or metadata must be stored.
- Compact graph storage is desired before frequent neighbor queries are needed.

If BFS/DFS must run repeatedly, convert to an adjacency list or build a per-vertex index to avoid scanning all E edges at every step.

## 7. CSR: Compressed Sparse Row

### 7.1. Concept

CSR stores an adjacency list using contiguous arrays, very common in graph libraries and high-performance computing.

CSR uses two main arrays:

- `offset`: V+1 elements, marking each vertex's neighbor slice.
- `to`: contains target vertices consecutively.

Neighbors of u lie in:

\[
to[offset[u]\,..\,offset[u+1]).
\]

Example:

~~~text
Adjacency list:
0: [1, 2]
1: [0, 3]
2: [0, 3]
3: [1, 2]

CSR:
offset = [0, 2, 4, 6, 8]
to     = [1, 2, 0, 3, 0, 3, 1, 2]

Neighbors of vertex 2:
to[offset[2]:offset[3]] = to[4:6] = [0, 3]
~~~

### 7.2. Building CSR from an Edge List

~~~python
def build_csr(n, edges, directed=False):
    adjacency = [[] for _ in range(n)]

    for u, v in edges:
        adjacency[u].append(v)
        if not directed and u != v:
            adjacency[v].append(u)

    offset = [0] * (n + 1)
    to = []

    for u in range(n):
        to.extend(adjacency[u])
        offset[u + 1] = len(to)

    return offset, to
~~~

Retrieving neighbors:

~~~python
offset, to = build_csr(
    4,
    [(0, 1), (0, 2), (1, 3), (2, 3)],
)

neighbors_of_2 = to[offset[2]:offset[3]]
assert neighbors_of_2 == [0, 3]
~~~

In high-performance applications, avoid creating a new slice on every iteration; loop by index from `offset[u]` to `offset[u+1]`.

### 7.3. Complexity and Trade-offs

- Space: O(V+E).
- Iterate neighbors of u: O(deg(u)).
- Traverse whole graph: O(V+E).
- Edge check: O(deg(u)) if scanning the slice; O(log deg(u)) if the slice is sorted and binary-searched.
- Dynamic edge add/remove: inconvenient because slices in contiguous arrays must be shifted or rebuilt.

CSR suits large static graphs, especially when repeated traversals are needed and contiguous, low-overhead data is desired. Adjacency lists are more flexible when the graph changes frequently.

## 8. Comparing the Four Representations

### 8.1. Summary Table

Let `deg(u)` denote the degree of vertex u. For undirected graphs, one edge typically creates two adjacency entries.

| Criterion | Adjacency list | Adjacency matrix | Edge list | CSR |
| --- | --- | --- | --- | --- |
| Space | O(V+E) | O(V²) | O(E) | O(V+E) |
| Iterate neighbors of u | O(deg(u)) | O(V) | O(E) | O(deg(u)) |
| Check edge u-v | O(deg(u)) with list | O(1) | O(E) | O(deg(u)) or O(log deg) |
| Add edge | O(1) amortized | O(1) | O(1) amortized | Usually requires rebuild |
| Remove edge | O(deg(u)) | O(1) | O(E) | Usually requires rebuild |
| Iterate all edges | O(V+E) | O(V²) | O(E) | O(V+E) |
| Best suited for | Sparse graphs, updates | Dense graphs, many edge checks | Sorting/processing edges | Large static graphs |

Bounds assume operations on the corresponding structure and omit allocation or resizing costs. An adjacency list using sets has expected O(1) membership, unlike plain lists.

### 8.2. Same-Graph Example

Consider an undirected graph with 4 vertices and 4 edges:

~~~text
0 --- 1
|     |
2 --- 3
~~~

Adjacency list:

~~~python
[
    [1, 2],
    [0, 3],
    [0, 3],
    [1, 2],
]
~~~

Adjacency matrix:

~~~python
[
    [False, True,  True,  False],
    [True,  False, False, True ],
    [True,  False, False, True ],
    [False, True,  True,  False],
]
~~~

Edge list:

~~~python
[(0, 1), (0, 2), (1, 3), (2, 3)]
~~~

CSR:

~~~python
offset = [0, 2, 4, 6, 8]
to = [1, 2, 0, 3, 0, 3, 1, 2]
~~~

All represent the same graph relationship, yet optimize for different operations.

## 9. Impact on BFS and DFS

### 9.1. BFS/DFS with an Adjacency List

BFS or DFS must iterate edges incident to each visited vertex. The illustrative functions below assume an unweighted graph, vertices numbered consecutively from 0 to V−1, and traversal limited to the component containing `start`. With an adjacency list:

- Each vertex is pushed onto the queue/stack at most a constant number of times.
- Each adjacency entry is inspected once.
- Total time is O(V+E).

~~~python
from collections import deque


def bfs_list(graph, start):
    visited = [False] * len(graph)
    order = []

    visited[start] = True
    queue = deque([start])

    while queue:
        u = queue.popleft()
        order.append(u)

        for v in graph[u]:
            if not visited[v]:
                visited[v] = True
                queue.append(v)

    return order
~~~

Iterative DFS:

~~~python
def dfs_list(graph, start):
    visited = [False] * len(graph)
    order = []
    stack = [start]

    while stack:
        u = stack.pop()

        if visited[u]:
            continue

        visited[u] = True
        order.append(u)

        for v in reversed(graph[u]):
            if not visited[v]:
                stack.append(v)

    return order
~~~

### 9.2. BFS/DFS with an Adjacency Matrix

With a matrix, to find neighbors of u, we must scan V cells in row u. When traversing all vertices, total time is typically O(V²), even if the actual edge count is very small.

~~~python
def bfs_matrix(matrix, start):
    n = len(matrix)
    visited = [False] * n
    order = []

    visited[start] = True
    queue = deque([start])

    while queue:
        u = queue.popleft()
        order.append(u)

        for v in range(n):
            if matrix[u][v] and not visited[v]:
                visited[v] = True
                queue.append(v)

    return order
~~~

For dense graphs, E = Θ(V²), so O(V²) is the same asymptotic order as O(V+E). For sparse graphs, adjacency lists usually save both time and memory.

### 9.3. Traversing Disconnected Graphs

The BFS/DFS functions above visit only the component containing `start`. To traverse the entire graph, loop over all unvisited vertices and start a new traversal. With an adjacency list, total cost remains O(V+E).

## 10. Choosing a Representation by Algorithm

### 10.1. Dijkstra

With an adjacency list and binary heap, Dijkstra typically has bound:

\[
O((V+E)\log V)
\]

in standard analyses (ignoring constant factors and decrease-key vs. lazy-entry details).

With a matrix and linear scan to pick the next unprocessed vertex with minimum distance, Dijkstra runs in O(V²). When the graph is dense, E = Θ(V²), this can be a competitive and simpler choice than a heap.

### 10.2. Prim

Prim's algorithm has two common implementations:

- Adjacency list + priority queue: fits sparse graphs.
- Adjacency matrix + linear scan: O(V²), fits dense graphs.

This does not mean a matrix is always better on dense graphs; memory and access costs still matter.

### 10.3. Kruskal

Kruskal needs to sort all edges by weight:

\[
O(E\log E).
\]

An edge list is the natural input representation. DSU is used to check whether the two edge endpoints are in different components. After sorting, building an adjacency matrix is unnecessary.

### 10.4. Floyd–Warshall

Floyd–Warshall updates all-pairs shortest distances in O(V³) time and typically uses an O(V²) distance matrix. Because the problem requires all-pairs info, a matrix is natural even if the initial graph is sparse.

### 10.5. Choosing by Workload

| Primary workload | Usually suitable representation |
| --- | --- |
| BFS/DFS on sparse graphs | Adjacency list or CSR |
| Repeated traversal on very large static graphs | CSR |
| Continuous u-v edge checks | Adjacency matrix or adjacency sets |
| Dynamic edge add/remove, moderate V | Adjacency list/set |
| Sort edges by weight | Edge list |
| All-pairs algorithms | Adjacency/distance matrix |
| Dense graphs, algorithms scanning whole rows | Adjacency matrix or bitset matrix |

## 11. Real-World Memory Costs

### 11.1. Big-O Omits Overhead

Two structures both having O(V+E) can still use markedly different amounts of memory.

In Python:

- Lists store object references rather than raw integer arrays.
- Every integer and tuple carries object overhead.
- List-of-lists adds overhead per inner list.
- Sets usually take more memory than lists while offering fast membership.
- A list-of-lists matrix stores V² references; boolean objects may be shared, yet all references must still be stored.

Therefore, do not translate O(V²) into "one byte per cell" without knowing the actual storage layout. NumPy boolean arrays, packed bitsets, and Python list-of-lists have vastly different footprints.

### 11.2. Bitset Matrix

If each cell is a single bit, the matrix takes roughly:

\[
\frac{V^2}{8}\text{ bytes}
\]

excluding overhead and padding. For large V, even a bitset matrix has quadratic cost.

Bitsets support fast edge checks and machine-word neighbor set intersections/unions. This is useful for dense graphs with moderate V or algorithms exploiting bit operations.

### 11.3. Estimate Before Allocating

For a matrix holding V² cells, compute the cell count first and estimate bytes/cell for the data type. For example, V = 50,000 creates 2.5 billion cells; even one bit per cell needs about 312.5 MB before overhead. Standard Python matrices can far exceed that.

A sparse graph with the same V and only a few hundred thousand edges is far better served by an adjacency list or CSR.

## 12. Modeling Details That Commonly Cause Bugs

### 12.1. Directed Graphs

Vertex u's adjacency list stores only out-neighbors when built along edges u → v. If incoming-neighbors must be listed, you must:

- Build an additional reverse adjacency list; or
- Scan all vertices/edges, which is usually slower.

In a matrix, `A[u][v]` and `A[v][u]` are two independent cells; they are not automatically symmetric.

### 12.2. Undirected Edges Must Be Stored in Both Directions in Adjacency Lists

For an undirected edge `(u,v)`, add v to u's list and u to v's list. Forgetting one direction can break BFS/DFS or effectively turn the representation into a directed graph.

### 12.3. Weight 0 Does Not Mean No Edge

If a weighted matrix uses 0 to denote "no edge", an edge with weight 0 gets lost. Use `None`, a sentinel outside valid weights, or a separate boolean matrix.

### 12.4. Parallel Edges

Adjacency lists and edge lists can retain multiple parallel edges. A boolean matrix only tells whether at least one edge exists. A single-cell weighted matrix needs an aggregation rule, such as keeping the minimum weight for shortest paths or storing a list of edges if individual IDs must be retained.

### 12.5. Self-Loops

In an undirected graph, a self-loop u—u has only one pair of endpoints. When counting degrees, many conventions count a self-loop as contributing 2 to u's degree; when storing adjacency lists, keep entry conventions consistent with the algorithms used.

### 12.6. Neighbor Order

An adjacency list may preserve input order or be sorted. This order can change the visit sequence returned by BFS/DFS even though the set of visited vertices remains unchanged. If deterministic results are required, sort neighbors or standardize construction order.

## 13. Converting Between Representations

### 13.1. Adjacency List to Edge List

For directed graphs, emit every entry. For undirected graphs, emit only when `u < v` to avoid storing duplicates:

~~~python
def adjacency_list_to_edges(graph, directed=False):
    edges = []

    for u, neighbors in enumerate(graph):
        for v in neighbors:
            if directed or u < v:
                edges.append((u, v))

    return edges
~~~

This function assumes the undirected graph has no self-loops or handles self-loops separately. For multigraphs, filtering by `u < v` still retains parallel entries if they appear symmetrically on both sides; keep edge IDs to pair matching copies accurately.

### 13.2. Edge List to Adjacency Matrix

~~~python
def edge_list_to_matrix(n, edges, directed=False):
    matrix = [[False] * n for _ in range(n)]

    for u, v in edges:
        matrix[u][v] = True
        if not directed:
            matrix[v][u] = True

    return matrix
~~~

Matrix construction costs O(V² + E) because V² cells must be allocated regardless of how few edges exist.

### 13.3. Adjacency Matrix to Edge List

~~~python
def matrix_to_edges(matrix, directed=False):
    n = len(matrix)
    edges = []

    for u in range(n):
        start = 0 if directed else u + 1

        for v in range(start, n):
            if matrix[u][v]:
                edges.append((u, v))

    return edges
~~~

For simple loopless undirected graphs, starting `v` at `u+1` ensures each edge appears once. If self-loops must be preserved, handle the diagonal separately.

## 14. Decision Example: Same V and E, Different Workloads

Suppose two graphs both have V = 2,000 and E = 100,000.

**Application A** runs BFS/DFS thousands of times, typically needing only to iterate existing neighbors. Adjacency list or CSR wins because each traversal inspects about O(V+E) entries.

**Application B** repeatedly asks millions of times whether u directly connects to v, and V is small enough for a matrix to fit in memory. An adjacency matrix makes sense because each query reads one cell in O(1). With a plain list, each query might scan up to `deg(u)` entries.

**Application C** needs to sort all edges by weight once. An edge list is more natural because building an adjacency structure just to scan edges is unnecessary.

The pair `(V,E)` alone is not enough to pick a representation. Workload is the deciding factor.

## 15. Common Mistakes

**Mistake 1 — Calling any graph with few edges sparse without checking V.** Compare E against the maximum possible vertex pairs, not merely absolute E.

**Mistake 2 — Thinking dense graphs always require a matrix.** Matrices help membership and pair access; adjacency lists can still fit if the workload mainly iterates neighbors or memory is constrained.

**Mistake 3 — Using a matrix for a very sparse graph with large V.** O(V²) memory can overwhelm capacity even with few edges.

**Mistake 4 — Thinking an adjacency list always checks edges in O(1).** Plain lists take O(deg(u)); only sets/dictionaries offer expected O(1).

**Mistake 5 — Forgetting to store undirected edges at both ends.** This breaks symmetry during traversal.

**Mistake 6 — Using 0 as the sentinel for a weighted matrix.** Weight-0 edges are valid in many problems.

**Mistake 7 — Thinking a raw edge list suits direct BFS/DFS.** Scanning all E edges per vertex can push cost to O(VE); build an adjacency index instead.

**Mistake 8 — Treating CSR as a dynamic update structure.** CSR optimizes static data; adding/removing edges usually requires rebuilding or another structure.

**Mistake 9 — Using a plain matrix for a multigraph without defining a merge rule.** Parallel edges can overwrite or lose IDs.

**Mistake 10 — Confusing out-degree with in-degree in directed graphs.** Standard adjacency lists store outgoing neighbors; querying incoming neighbors needs a reverse index.

**Mistake 11 — Assuming O(V²) is always too slow.** On dense graphs where E = Θ(V²), scanning a matrix can match the asymptotic order of inspecting all edges.

**Mistake 12 — Looking only at Big-O while ignoring real memory footprint.** Python lists, sets, NumPy arrays, and bitsets carry different overheads.

**Mistake 13 — Leaving self-loop and parallel-edge conventions undefined.** This can corrupt degrees, edge counts, and algorithm results.

**Mistake 14 — Failing to test empty graphs or isolated vertices.** Adjacency lists still need an empty list per vertex; matrices still allocate V² cells.

## 16. Applied Exercises with Answers

Use this simple undirected graph:

~~~text
V = {0, 1, 2, 3}
E = {(0,1), (0,2), (1,3), (2,3)}
~~~

### Exercise 1 — Maximum Edges

At most how many edges can a simple undirected graph with 4 vertices have?

**Answer:** 4 × 3 / 2 = 6 edges.

### Exercise 2 — Density

What is the density of the graph above?

**Answer:** 4/6 = 2/3.

### Exercise 3 — Adjacency List

What is the neighbor list of vertex 2?

**Answer:** [0, 3].

### Exercise 4 — Symmetric Matrix

In the adjacency matrix of an undirected graph, if `matrix[0][1]` is `True`, what must `matrix[1][0]` be?

**Answer:** `True`.

### Exercise 5 — Adjacency List Memory

For a loopless undirected graph with E edges, roughly how many adjacency entries does an adjacency list store?

**Answer:** 2E entries, because each edge appears in the lists of both endpoints.

### Exercise 6 — Matrix Memory

If V = 10,000, how many cells does an adjacency matrix have?

**Answer:** 100,000,000 cells.

### Exercise 7 — Edge Check

Which basic structure checks edge u-v in O(1)?

**Answer:** Adjacency matrix.

### Exercise 8 — Neighbor Iteration

If vertex u has degree 4 in an adjacency list, how many entries are scanned to list u's neighbors?

**Answer:** 4 entries, i.e., O(deg(u)).

### Exercise 9 — BFS on Sparse Graphs

Why does an adjacency list allow BFS to run in O(V+E)?

**Answer:** Each vertex is processed finitely many times and each adjacency entry is inspected once; there is no need to scan V cells per vertex.

### Exercise 10 — Edge List and Kruskal

Why is an edge list the natural input for Kruskal's algorithm?

**Answer:** Kruskal needs to sort all edges by weight; an edge list stores each edge as an independent record.

### Exercise 11 — CSR

If `offset[2] = 4` and `offset[3] = 6`, which slice of array `to` holds vertex 2's neighbors?

**Answer:** `to[4:6]`.

### Exercise 12 — Weight 0

An edge has weight 0. Should 0 be used to represent "no edge" in a weighted matrix?

**Answer:** No. Use `None` or a sentinel outside the valid weight domain.

### Exercise 13 — Directed Graph

An adjacency list stores edges u → v. To list vertices with edges entering u, can you use that exact same list directly?

**Answer:** No. You need a reverse adjacency list or an edge scan.

### Exercise 14 — Choosing a Representation

A very large, static, sparse graph needs BFS run repeatedly. Which structure should be considered?

**Answer:** CSR if data is stable and high-performance traversal is needed; adjacency list if update flexibility is required.

## 17. Storage Selection Workflow

Before choosing a structure, answer:

1. **Size:** How many vertices V and edges E? Does V² fit in memory limits?
2. **Density:** Is E equal to O(V), much smaller than V², or Θ(V²)?
3. **Edge type:** Directed or undirected, weighted, self-loops, or parallel edges?
4. **Queries:** Mostly pair checks or full neighbor iteration?
5. **Updates:** Static graph or continuous edge additions/removals?
6. **Algorithms:** BFS/DFS, Dijkstra, Prim, Kruskal, or all-pairs algorithms?
7. **Actual memory:** Python objects, integer arrays, NumPy, or bitsets?
8. **Edge identity:** Do individual IDs or metadata need to be preserved for parallel edges?
9. **Ordering:** Does traversal output require deterministic neighbor ordering?
10. **Conversions:** Do multiple representations need to be maintained concurrently for different workloads?

Practical guidelines:

- Choose **adjacency list** for sparse graphs, frequent neighbor iteration, and relatively flexible updates.
- Choose **adjacency matrix** when V is moderate, the graph is dense, or pairwise edge checks are the primary operation.
- Choose **edge list** when storing/sorting/processing all edges.
- Choose **CSR** for large, static, sparse graphs needing repeated traversals over contiguous data.
- Consider **bitset matrix** when the graph is dense and word-level neighbor set operations help.

## 18. Summary

Sparse graphs have E much smaller than V²; dense graphs have E = Θ(V²). Density helps describe connectivity, yet practical selection thresholds also depend on vertex count, memory, query types, and algorithms.

The four primary representations have distinct profiles:

- **Adjacency list:** O(V+E) memory, O(deg(u)) neighbor iteration; suits sparse graphs and updates.
- **Adjacency matrix:** O(V²) memory, O(1) edge checks; useful for dense graphs and pairwise queries.
- **Edge list:** O(E) memory; convenient for processing or sorting all edges.
- **CSR:** O(V+E) memory with contiguous arrays; suits large static graphs and high-performance traversal.

Do not pick a structure solely because a graph is called sparse or dense. Identify which operations dominate execution time, estimate memory in terms of V and E, and select the representation matching that workload. A sound representation must preserve the problem's edge semantics, weights, direction, and parallel edges.
