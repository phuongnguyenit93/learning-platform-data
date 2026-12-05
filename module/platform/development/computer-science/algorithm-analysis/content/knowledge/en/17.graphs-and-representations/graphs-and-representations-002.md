# Adjacency list versus adjacency matrix for neighbor iteration

In the COMPUTER_SCIENCE_ALGORITHM_ANALYSIS module, we analyze the correctness, time, and memory of algorithms using asymptotic notation, loops, recurrence relations, amortized analysis, and probability. The content also covers lower bounds, complexity, parallel algorithms, I/O cost, and empirical measurement to evaluate solutions by input scale.

This lesson belongs to the **Graphs and Representations** chapter. When implementing BFS, DFS, or any algorithm that needs to inspect adjacent vertices, the way the graph is stored directly determines the cost of the inner traversal loop. Two common representations are the **adjacency list** and the **adjacency matrix**.

An adjacency list stores the exact existing neighbors of each vertex. An adjacency matrix stores one cell for every pair of vertices, indicating whether there is an edge between two vertices or what the edge weight is. Therefore, when listing the neighbors of a vertex in a sparse graph, an adjacency list typically iterates only over edges that actually exist; an adjacency matrix typically has to scan an entire row of V cells.

This difference leads to familiar bounds: BFS/DFS on an adjacency list usually takes \(O(V+E)\) time, whereas traversal on an adjacency matrix usually takes \(O(V^2)\) time. However, an adjacency matrix has the advantage of direct \(O(1)\) edge lookup and can be suitable for dense graphs or problems requiring constant queries of whether an edge exists.

## 1. Graphs and operations to support

A graph can be denoted:

\[
G=(V,E)
\]

Where:

- V is the vertex set; the number of vertices is \(|V|=V\) when using V as the count notation.
- E is the edge set; the number of edges is \(|E|=E\).
- A directed graph has edges \(u\to v\).
- An undirected graph has edges \(\{u,v\}\), considered bidirectional links.
- A weighted graph attaches a value to each edge.

When designing a representation, identify which operations the algorithm will perform frequently:

1. List all outgoing neighbors of a vertex.
2. Check whether there is an edge from u to v.
3. Traverse all edges.
4. Add or remove an edge.
5. Get the in-degree, out-degree, or degree of a vertex.
6. Run BFS, DFS, or an algorithm that traverses edges.
7. Access the weight of an edge.
8. Store a sparse graph, a dense graph, or a graph that changes over time.

No single representation is best for all operations. Choose the data structure according to the operations that dominate the workload and memory limits.

### 1.1. Degree of a vertex

For an undirected graph, the degree of vertex u is the number of edges incident to u, denoted \(\deg(u)\). For a directed graph:

- \(\deg^+(u)\) is the out-degree: the number of edges leaving u.
- \(\deg^-(u)\) is the in-degree: the number of edges entering u.

If an undirected graph has no self-loops, the sum of degrees equals twice the number of edges:

\[
\sum_{u\in V}\deg(u)=2E
\]

For a directed graph:

\[
\sum_{u\in V}\deg^+(u)=E,\qquad
\sum_{u\in V}\deg^-(u)=E
\]

These identities are very useful when summing the cost of traversing neighbor lists of all vertices.

### 1.2. Sparse graphs and dense graphs

A sparse graph has a small number of edges compared to \(V^2\), such as \(E=O(V)\) or \(E=O(V\log V)\). A dense graph has a number of edges on the same order as the number of connectable vertex pairs, i.e., \(E=\Theta(V^2)\).

For a simple undirected graph without self-loops:

\[
0\leq E\leq \frac{V(V-1)}2
\]

For a simple directed graph without self-loops:

\[
0\leq E\leq V(V-1)
\]

When E is near the upper bound, an adjacency matrix can be a natural representation. When E is much smaller than V², an adjacency list avoids storing most of the cells that have no edge.

## 2. Adjacency list

An adjacency list stores a list of neighbors for each vertex. For a directed graph, the list of u usually contains the vertices v such that there is an edge \(u\to v\). For an undirected graph, each edge \(\{u,v\}\) is recorded in the lists of both u and v.

Example undirected graph with edges:

\[
E=\{\{0,1\},\{0,2\},\{1,3\},\{2,3\}\}
\]

Adjacency list:

| Vertex | Neighbor list |
|---|---|
| 0 | 1, 2 |
| 1 | 0, 3 |
| 2 | 0, 3 |
| 3 | 1, 2 |

Pseudocode representation:

~~~text
adj = array of V empty lists

add_undirected_edge(u, v):
    adj[u].append(v)
    adj[v].append(u)
~~~

For a directed graph, only append v to adj[u]. If incoming edges also need to be traversed, an additional incoming edge list can be maintained or a reversed representation can be built.

### 2.1. Memory cost

The outer array has V lists, and each list stores endpoints of incident edges. For an undirected graph, each edge appears twice; for a directed graph, each edge usually appears once in the outgoing list.

Therefore:

\[
S_{\mathrm{adj}}=O(V+E)
\]

Storage constants depend on implementation: each list can be a dynamic array, vector, linked list, or another structure. A dynamic array may have spare capacity; a linked list has extra pointers and node allocation overhead.

### 2.2. Neighbor listing cost

To traverse all outgoing neighbors of u, we simply iterate through the elements in adj[u]:

~~~text
for each v in adj[u]:
    process(v)
~~~

The number of elements traversed is \(\deg^+(u)\) for a directed graph, or \(\deg(u)\) for an undirected graph. Thus:

\[
T_{\mathrm{neighbors}}(u)=\Theta(\deg(u))
\]

If u has no neighbors, the loop executes zero times. The algorithm does not have to inspect vertices unrelated to u.

### 2.3. Advantages and limitations

Advantages:

- Memory is proportional to the actual number of vertices and edges.
- Neighbor iteration only takes time proportional to the vertex degree.
- Traversing all edges can be done in \(O(V+E)\).
- Suitable for BFS, DFS, and many algorithms on sparse graphs.
- Easy to store edge weights or edge attributes in each list element.

Limitations:

- Checking whether a specific edge \(u\to v\) exists requires searching for v in adj[u], usually taking \(O(\deg(u))\).
- Removing an edge requires finding the element in the list, unless the structure has an auxiliary index.
- List data may be scattered in memory depending on allocation.
- On a dense graph, the number of stored entries is still Θ(V²), sometimes with larger overhead than a contiguous matrix.

## 3. Adjacency matrix

An adjacency matrix is a V × V square matrix. The cell at row u, column v represents the edge relation from u to v.

For an unweighted graph:

\[
A[u][v]=
\begin{cases}
1,&\text{if there is an edge }u\to v\\
0,&\text{if there is no edge }u\to v
\end{cases}
\]

For an undirected graph, the matrix is symmetric:

\[
A[u][v]=A[v][u]
\]

Example using the same undirected graph from the previous section:

| A | 0 | 1 | 2 | 3 |
|---|---:|---:|---:|---:|
| **0** | 0 | 1 | 1 | 0 |
| **1** | 1 | 0 | 0 | 1 |
| **2** | 1 | 0 | 0 | 1 |
| **3** | 0 | 1 | 1 | 0 |

Pseudocode:

~~~text
matrix = V by V array filled with 0

add_undirected_edge(u, v):
    matrix[u][v] = 1
    matrix[v][u] = 1
~~~

For a directed graph, only assign matrix[u][v] = 1. Do not automatically assign the reverse direction.

### 3.1. Memory cost

The matrix always has V² cells, even when the graph has no edges:

\[
S_{\mathrm{matrix}}=\Theta(V^2)
\]

If each cell uses one bit, the theoretical data portion is V² bits; typical implementations may use bytes or integers per cell and need extra array metadata. Regardless of storage type, the number of cells is still Θ(V²).

For sparse graphs, most cells have value 0. These cells still occupy space in a dense matrix.

### 3.2. Neighbor listing cost

To find all vertices v adjacent to u, the entire row u must be scanned:

~~~text
for v = 0 to V - 1:
    if matrix[u][v] != 0:
        process(v)
~~~

The loop checks V cells, even if u has only one or two neighbors. Therefore:

\[
T_{\mathrm{neighbors}}(u)=\Theta(V)
\]

This cost differs from an adjacency list, which is Θ(deg(u)).

### 3.3. Advantages and limitations

Advantages:

- Direct edge check \(u\to v\) in \(O(1)\).
- Simple structure, cell access by two indices.
- Suitable for dense graphs when most pairs of vertices have edges.
- Easy to represent weighted graphs by storing weights in cells.
- Certain algebraic matrix operations can be applied in specialized problems.

Limitations:

- Always requires Θ(V²) memory.
- Neighbor iteration of a vertex always scans V cells in the standard implementation.
- Traversing all edges by scanning the matrix takes Θ(V²).
- Adding a vertex usually requires expanding multiple rows and columns; a new matrix may have to be allocated.
- For sparse graphs, many empty cells create unnecessary work and memory usage.

## 4. Direct comparison in neighbor iteration

The most important difference of this lesson lies in the neighbor-processing loop.

Suppose a graph has V vertices and vertex u has d neighbors.

**Adjacency list:**

~~~text
for each v in adj[u]:
    process(v)
~~~

The number of iterations is d, so the time is Θ(d).

**Adjacency matrix:**

~~~text
for v = 0 to V - 1:
    if matrix[u][v] == 1:
        process(v)
~~~

The number of checks is always V, so the time is Θ(V).

If d is very small compared to V, the adjacency list saves substantial work. If d is close to V, both approaches have the same order of iterations, though the matrix may have better memory locality and direct edge checking.

### 4.1. Sparse graph example

Suppose V = 1,000,000 and a vertex u has 3 neighbors.

- The adjacency list checks 3 elements.
- The adjacency matrix checks 1,000,000 cells.

The difference is huge. The matrix also requires about \(10^{12}\) cells, exceeding ordinary storage capacity if each cell uses at least one byte.

### 4.2. Dense graph example

Suppose V = 1,000 and each vertex has nearly 900 neighbors.

- The adjacency list iterates over about 900 elements.
- The adjacency matrix scans 1,000 cells.

Both costs are of the same order Θ(V). A matrix may benefit from contiguous memory layout, whereas an adjacency list stores only existing edges. The practical decision also depends on data types, CPU cache, and other operations the application needs.

### 4.3. Operation comparison table

| Operation | Adjacency list | Adjacency matrix |
|---|---|---|
| Memory | \(O(V+E)\) | \(\Theta(V^2)\) |
| Iterate neighbors of u | \(\Theta(\deg(u))\) | \(\Theta(V)\) |
| Check edge u → v | \(O(\deg(u))\) when searching in list | \(O(1)\) |
| Traverse all edges | \(O(V+E)\) | \(\Theta(V^2)\) |
| Get out-degree of u | \(O(\deg(u))\) or O(1) if stored | \(\Theta(V)\) when counting row |
| Add edge with existing lists | Usually O(1) amortized on append | O(1) when both indices exist |
| Remove edge | Usually must find element | O(1) to clear cell |
| Expand by adding vertex | Add new list, usually cheap | Must add row and column |

The adjacency list bounds for removing or checking an edge assume searching within u's list. If an auxiliary structure such as a hash set per vertex is present, costs can change, but memory and overhead also increase.

### 4.4. In-degree in directed graphs

If the adjacency list only stores outgoing edges, getting the in-degree of v requires inspecting other lists, unless an incoming edge list is also stored.

A matrix can obtain in-degree by scanning column v in Θ(V), and out-degree by scanning row v in Θ(V).

If an algorithm frequently needs both directions, two lists can be maintained: outAdj[u] and inAdj[v]. Memory is then still O(V+E), with each edge stored in two index structures.

## 5. BFS on both representations

BFS (Breadth-First Search) traverses a graph level by level in distance from a source vertex. Whenever a vertex u is dequeued, the algorithm inspects u's neighbors and enqueues unvisited vertices.

### 5.1. BFS with an adjacency list

~~~text
BFS-ADJ-LIST(adj, source):
    for each vertex v:
        visited[v] = false
        distance[v] = INF

    visited[source] = true
    distance[source] = 0
    queue.push(source)

    while queue is not empty:
        u = queue.pop_front()

        for each v in adj[u]:
            if not visited[v]:
                visited[v] = true
                distance[v] = distance[u] + 1
                queue.push_back(v)
~~~

Each vertex is enqueued at most once. Each neighbor list is scanned when the corresponding vertex is dequeued. In a single BFS from a source, if R is the number of reachable vertices and E_R is the number of outgoing edges from expanded vertices, the time is:

\[
O(V+E_R)
\]

The O(V) term includes initializing visited and distance for all vertices. If lazily initialized only for encountered vertices, initialization can be proportional to R, though array implementations typically initialize V elements.

When traversing the entire graph by running BFS from each unvisited vertex, each vertex is processed once and each edge is examined a constant number of times (once for a directed graph via outgoing lists, twice for an undirected graph). Total time:

\[
O(V+E)
\]

### 5.2. BFS with an adjacency matrix

~~~text
BFS-ADJ-MATRIX(matrix, source):
    for each vertex v:
        visited[v] = false
        distance[v] = INF

    visited[source] = true
    distance[source] = 0
    queue.push(source)

    while queue is not empty:
        u = queue.pop_front()

        for v = 0 to V - 1:
            if matrix[u][v] != 0 and not visited[v]:
                visited[v] = true
                distance[v] = distance[u] + 1
                queue.push_back(v)
~~~

Each time a vertex u is expanded, the algorithm scans V cells of row u. If BFS expands R vertices, matrix scanning takes Θ(RV). For a full-graph BFS, R can be V, so:

\[
T_{\mathrm{BFS,matrix}}(V)=\Theta(V^2)
\]

For a directed graph, row u represents outgoing edges from u. To traverse incoming edges to u, one must scan column u or use the transpose matrix.

### 5.3. Example on the same graph

For a graph with 5 vertices but only 4 edges, an adjacency list scans only a total number of elements equal to about twice the number of edges if undirected. An adjacency matrix scans 5 cells for every expanded vertex.

The BFS result is the same because both structures represent the same edge set. The difference lies in the number of cells or entries that must be checked to find neighbors.

## 6. DFS on both representations

DFS (Depth-First Search) explores deeply along one branch before backtracking. DFS can be implemented recursively or with an explicit stack. The neighbor-iteration loop structure has the same difference as BFS.

### 6.1. DFS with an adjacency list

~~~text
DFS-LIST(adj, u):
    visited[u] = true

    for each v in adj[u]:
        if not visited[v]:
            DFS-LIST(adj, v)
~~~

Each vertex is visited at most once. Each adjacency list of a visited vertex is scanned once. If running DFS over the whole graph:

\[
T_{\mathrm{DFS,list}}=O(V+E)
\]

Auxiliary memory includes the visited array O(V) and the recursion stack. Stack depth can be O(V) when the graph forms a long path.

### 6.2. DFS with an adjacency matrix

~~~text
DFS-MATRIX(matrix, u):
    visited[u] = true

    for v = 0 to V - 1:
        if matrix[u][v] != 0 and not visited[v]:
            DFS-MATRIX(matrix, v)
~~~

Each vertex is visited once and each visit scans V cells. Over the whole graph:

\[
T_{\mathrm{DFS,matrix}}=\Theta(V^2)
\]

The matrix does not change DFS logic; it increases the number of checks needed to list neighbors when the graph is sparse.

### 6.3. Disconnected graphs

If BFS or DFS is called from only one source, the algorithm only visits the connected component containing the source. To traverse all components, an outer loop is required:

~~~text
for each vertex v:
    if not visited[v]:
        DFS(v)
~~~

With an adjacency list, total time is still O(V+E). With an adjacency matrix, the loop expanding vertices scans the corresponding rows, taking Θ(V²) total time when traversing all V vertices.

## 7. Weighted graphs and edge storage

For a weighted graph, an adjacency list stores (adjacent vertex, weight) pairs:

~~~text
adj[u].append((v, weight))
~~~

When traversing:

~~~text
for each (v, w) in adj[u]:
    process(v, w)
~~~

The cost remains proportional to the number of outgoing edges of u, provided processing the weight takes constant time.

In a weight matrix, cell matrix[u][v] stores the weight of edge u → v. One must distinguish "no edge" from "edge with weight 0".

Do not use 0 as a marker for no edge if the graph allows 0-weight edges. One can use:

- A sentinel value that cannot be a valid weight, if the domain permits.
- A separate presence matrix to mark edges.
- An optional data type with two states: edge present and edge absent.

For example:

~~~text
hasEdge[u][v] = true
weight[u][v] = 0
~~~

represents an edge of weight 0 without confusing it with an empty cell.

### 7.1. Parallel edges

In a multigraph, there can be multiple edges connecting u and v.

- An adjacency list can store multiple (v, weight) entries, each corresponding to one edge.
- A Boolean matrix only represents the presence or absence of at least one edge, thus losing edge count information.
- A single-cell weight matrix can only hold one value; if there are multiple edges, a merging rule such as minimum weight, maximum weight, or storing a list in the cell is needed.

The representation must preserve the exact semantics of the problem. If the algorithm needs to examine each parallel edge individually, they cannot be merged arbitrarily.

### 7.2. Self-loops and undirected graphs

A self-loop is an edge connecting a vertex to itself. In an adjacency list, a self-loop may appear once or twice depending on implementation conventions; consistency is needed when computing degrees.

In a matrix, a self-loop is represented at diagonal cell A[u][u]. For an undirected graph, the matrix remains symmetric.

If using the identity that sum of degrees equals 2E, a consistent self-loop counting convention must be applied: a self-loop contributes two to the vertex's degree in the standard undirected graph definition.

## 8. Sparse and dense graphs: which representation to choose?

A practical rule of thumb:

- Sparse graph, frequent neighbor iteration: prefer adjacency list.
- Dense graph, frequent arbitrary edge checks: adjacency matrix may be suitable.
- Graph with frequently changing vertex count: adjacency list is usually easier to extend.
- Problem needing constant edge-weight queries: matrix can provide direct access, if V² cells fit in memory limits.

### 8.1. Memory comparison by density

For a simple undirected graph, E is at most V(V−1)/2. If E = O(V), an adjacency list uses O(V) memory, whereas a matrix still uses Θ(V²).

If E = Θ(V²), both adjacency list and matrix use Θ(V²) memory asymptotically. However, constants differ:

- An adjacency list stores endpoints and may have pointers or metadata per edge.
- A matrix stores one cell per vertex pair; if using a bitset, it can be stored very compactly.
- A contiguous matrix array can have better locality when scanning rows.
- An adjacency list avoids storing cells without edges.

There is no single density threshold applying to all systems. The crossover point depends on storage type, size V, RAM limits, allocation cost, and dominant operations.

### 8.2. Memory estimation example

Suppose V = 100,000 and E = 300,000 in an undirected graph:

- An adjacency list stores about 600,000 neighbor entries, plus V lists.
- A matrix has \(10^{10}\) cells.

Even if each matrix cell uses only one byte, the matrix alone requires about 10 GB in decimal units. A 4-byte integer array per cell requires about 40 GB. An adjacency list is far more suitable for this sparse graph.

Conversely, if V is only a few thousand and most pairs of vertices have edges, a matrix can fit in memory and make edge queries simpler.

### 8.3. Bit matrices and compact representations

If only edge existence needs to be known, a bitset can be used: each cell is one bit. Theoretical memory drops to \(V^2\) bits, equivalent to \(O(V^2/w)\) machine words with word size w.

When scanning a bitset row, multiple potential edges can be processed in a single machine-word operation and a find-set-bit operation can be used to list neighbors. Practical bounds can be better than a byte-per-cell Boolean matrix, though cost depends on bit operations, alignment, and how set bits are enumerated.

A bitset still has quadratic space in V; it does not turn a matrix into a sparse O(V+E) representation.

## 9. Impact on other graph algorithms

The choice of representation affects many algorithms beyond BFS and DFS.

### 9.1. Edge checking and algorithms needing direct queries

If an algorithm frequently asks "is there an edge u → v?", an adjacency matrix has an \(O(1)\) advantage. With an adjacency list, one must search for v in adj[u], usually O(deg(u)).

For example, an algorithm checking all pairs of vertices can perform V² queries. If using an adjacency list and each query must search linearly, the cost can grow very large. In that case, a matrix or a hash set per vertex may be more suitable.

### 9.2. Traversing all edges

Algorithms such as Kruskal's need to process an edge list. From an adjacency list, an edge list can be built in O(V+E), though for undirected graphs one must avoid recording each edge twice, for instance by taking only u < v.

From a matrix, one must scan O(V²) cells to find edges. For dense graphs, this is of the same order as the edge count; for sparse graphs, this is wasteful.

### 9.3. Dijkstra

With an adjacency list, Dijkstra usually iterates over outgoing edges from the vertex just extracted from a priority queue. A common bound with a binary heap is:

\[
O((V+E)\log V)
\]

or a tighter expression depending on the heap operation model.

With an adjacency matrix and selecting the minimum-distance vertex by linear scan, Dijkstra can run in O(V²). On dense graphs with E = Θ(V²), this can be a reasonable choice; on sparse graphs, an adjacency list with a heap is usually more economical.

One cannot look solely at the algorithm name and ignore the data structure: the same Dijkstra idea can have different time bounds depending on the representation and priority queue.

### 9.4. Prim

Prim can be implemented with an adjacency matrix using O(V) vertex selection per step, giving O(V²) total. With an adjacency list and a heap, a common bound is O(E log V). Therefore, a matrix can be competitive on dense graphs, while an adjacency list is usually better suited for sparse graphs.

### 9.5. Path queries and adjacency matrix powers

Some problems use matrix multiplication to count the number of paths of a fixed length or study algebraic properties of a graph. In that case, the matrix has its own mathematical meaning, not just a way to store edges. However, matrix multiplication has substantial cost and is only suitable for problems with matching structure.

## 10. Correctness when iterating over neighbors

Whether using a list or a matrix, BFS/DFS must maintain the following principles:

1. Each vertex is marked visited at the right time.
2. Only edges that actually exist are examined.
3. For directed graphs, traverse in the required direction.
4. For undirected graphs, understand that each edge appears from both ends in an adjacency list.
5. Do not enqueue a vertex multiple times if the algorithm uses visited to ensure each vertex is expanded only once.
6. Handle disconnected components if full-graph traversal is required.

### 10.1. Marking upon enqueueing

In BFS, visited should be marked immediately when enqueueing v, without waiting until v is dequeued. If marked too late, multiple predecessors may enqueue v together, creating duplicates and increasing memory or processing count.

Standard pseudocode:

~~~text
if not visited[v]:
    visited[v] = true
    parent[v] = u
    distance[v] = distance[u] + 1
    queue.push_back(v)
~~~

### 10.2. Matrix symmetry does not mean traversing twice

In an undirected graph, A[u][v] = A[v][u]. When BFS expands u, the algorithm scans row u; when it later expands v, it scans row v. The edge is checked in both directions, similar to an adjacency list storing two entries for an undirected edge.

This does not make BFS incorrect because visited prevents revisiting an already discovered vertex. However, when counting edge inspections, one must specify whether counting each undirected edge once or each adjacent direction once.

## 11. General complexity of neighbor iteration

Let \(N(u)\) be the set of neighbors of vertex u that the algorithm needs to examine.

With an adjacency list, the cost of expanding u is:

\[
\Theta(|N(u)|)
\]

With an adjacency matrix, the cost of expanding u via row scanning is:

\[
\Theta(V)
\]

If the algorithm expands vertex set R, the total neighbor-scanning cost is:

**Adjacency list:**

\[
O\left(\sum_{u\in R}\deg(u)\right)
\]

**Adjacency matrix:**

\[
\Theta(RV)
\]

Add the initialization cost of V-element arrays if needed:

\[
T_{\mathrm{list}}=O(V+E_R),\qquad
T_{\mathrm{matrix}}=\Theta(V+RV)
\]

If traversing the entire graph, R = V:

\[
T_{\mathrm{list}}=O(V+E)
\]

\[
T_{\mathrm{matrix}}=\Theta(V^2)
\]

The formulas above assume each edge check and neighbor processing step takes O(1). If handling large weights, external-memory data, or auxiliary computation takes D, then D must be multiplied or added into the model.

### 11.1. Why is O(V+E) a natural tight bound for an adjacency list?

In a full-graph traversal, each vertex is marked and processed a constant number of times, forming O(V). Each neighbor entry is scanned a constant number of times, with total entries O(E) for a directed graph or 2E for an undirected graph.

Thus total work is O(V+E). In cases where the entire representation must be read and there are V vertices and E edges, this is also the natural bound in terms of input size.

### 11.2. Sparse and dense graphs change the meaning of the bound

If E = O(V), adjacency list time is O(V), while matrix time remains O(V²). If E = Θ(V²), both representations can lead to Θ(V²) time when traversing the entire graph.

That does not mean the two representations are always equivalent on dense graphs: a matrix still provides O(1) edge checks, whereas an adjacency list may have per-edge storage overhead. But regarding full neighbor iteration, the number of elements to process is of order V² in both when the graph is dense.

## 12. Graph updates and choosing auxiliary structures

If a graph changes continuously, one must account for the cost of adding/removing edges and updating indices.

### 12.1. Adding an edge

With an adjacency list using dynamic vectors, adding an outgoing edge from u is usually O(1) amortized on append, though there can be O(deg(u)) reallocations. For an undirected graph, two entries must be added.

With a matrix, if vertices are already indexed and the matrix is allocated, setting a cell is O(1). However, if adding a new vertex, rows and columns must be expanded; with a dense array, a new larger matrix may need to be created.

### 12.2. Removing an edge

With a matrix, removing an edge is setting the cell to the no-edge state, O(1). With an adjacency list, the corresponding entry must be found and deleted; if using a vector, deleting from the middle requires shifting subsequent elements, or swapping with the last element if order does not need to be preserved.

If both fast edge updates and fast neighbor iteration are required, an adjacency list can be combined with a hash set or indexing structure. The auxiliary structure increases memory but reduces query time.

### 12.3. Maintaining both list and matrix

Some applications can store both representations:

- An adjacency list to quickly iterate over existing edges.
- A matrix or hash table for fast edge existence checks.

This approach can be useful when both operations occur frequently, but every edge update must synchronize both structures. If one side is updated while the other is forgotten, the algorithm may read two inconsistent versions of the graph.

Only maintain two representations when query benefits outweigh memory and update costs.

## 13. Common mistakes

**Assuming adjacency lists are always O(V+E) for every operation.** Full-graph traversal has that bound; checking a specific edge in a linear list can take O(deg(u)).

**Assuming an adjacency matrix only takes O(E).** A matrix has V² cells even if there are only a few edges.

**Using a matrix but analyzing neighbor iteration as O(deg(u)).** If scanning the entire row, the algorithm performs V checks, not just the number of existing edges.

**Using an adjacency list but calculating BFS as O(V²) without reason.** If only existing edge entries are traversed, standard total time is O(V+E).

**Forgetting that undirected edges are stored twice in lists.** This affects stored entry count and scan count, even though the asymptotic order remains O(V+E).

**Forgetting edge direction in directed graphs.** Outgoing lists do not automatically contain incoming edges; a matrix requires selecting the right row or column.

**Using 0 to mark no edge in a weight matrix when 0-weight edges exist.** A separate sentinel or presence matrix is needed.

**Merging parallel edges without checking problem requirements.** A single matrix cell cannot store all parallel edges if the algorithm needs to examine each edge separately.

**Concluding a matrix is always better because edge checks are O(1).** If the algorithm mainly iterates over neighbors in a sparse graph, the cost of scanning V cells can dominate.

**Concluding an adjacency list is always better because it saves memory.** For dense graphs or frequent random edge queries, a matrix may be more suitable.

**Ignoring initialization and locality when benchmarking.** Matrix initialization takes Θ(V²); contiguous row scanning has good locality. Both construction and query phases should be measured under the workload.

**Maintaining two structures but updating asynchronously.** The list and matrix can describe two different graphs if an edge addition/removal updates only one side.

## 14. Procedure for choosing and analyzing a representation

When solving a graph problem, follow this sequence:

1. **Determine the graph type:** directed or undirected, weighted or unweighted, with parallel edges or self-loops or not.
2. **Count the scale:** number of vertices V, number of edges E, and relative density compared to V².
3. **List dominant operations:** neighbor iteration, edge checking, edge addition/removal, or traversing all edges.
4. **Estimate memory:** list O(V+E), matrix Θ(V²), accounting for implementation overhead.
5. **Analyze the traversal loop:** list runs according to deg(u); matrix scans V cells for each expanded vertex.
6. **Compute algorithm complexity:** sum the vertices, edges, or matrix cells actually inspected.
7. **Check semantics:** edge direction, 0 weight, parallel edges, self-loops, and degree conventions.
8. **Consider auxiliary structures:** hash sets, incoming/outgoing lists, or bitsets if the workload demands.
9. **Evaluate updates:** edge mutation rate, synchronization cost, and reallocation.
10. **Benchmark on real data:** sparse/dense graphs, degree distribution, size, and edge-query ratio.
11. **Report both time and memory:** do not conclude from a single measurement alone.
12. **State assumptions clearly:** RAM model, O(1) edge operations, weight storage method, and undirected edge counting.

## 15. Self-check exercises

**Exercise 1.** A graph has V vertices and E edges. Why does an adjacency list require O(V+E) memory, while an adjacency matrix requires Θ(V²)?

**Exercise 2.** Vertex u has degree 5 in a graph with 10,000 vertices. What is the neighbor-iteration cost of u under an adjacency list and an adjacency matrix in terms of entries to check?

**Exercise 3.** Why does BFS using an adjacency list take O(V+E) time when traversing the entire graph?

**Exercise 4.** Why does BFS using an adjacency matrix usually take Θ(V²) time?

**Exercise 5.** In a directed graph, if adj[u] stores outgoing edges, how can incoming edges to v be obtained efficiently?

**Exercise 6.** Why should 0 not be used to mark "no edge" in a weight matrix if edges can have weight 0?

**Exercise 7.** An undirected graph has E edges. How many neighbor entries does an adjacency list store if there are no self-loops and each edge is stored at both ends?

**Exercise 8.** When can an adjacency matrix be more suitable than an adjacency list despite requiring Θ(V²) memory?

**Exercise 9.** If an algorithm expands only R vertices using an adjacency matrix, what is the row-scanning cost?

**Exercise 10.** Why does O(1) edge checking in a matrix not mean BFS on a matrix is O(V+E)?

**Exercise 11.** A graph has V = 100,000, E = 300,000. Which representation should be preferred and why?

**Exercise 12.** If an application maintains both an adjacency list and a matrix, what update condition must be guaranteed?

### Suggested answers

1. An adjacency list stores V lists and a total of O(E) edge entries; a matrix allocates one cell for every pair of vertices, so it has V² cells.
2. Adjacency list checks 5 entries. Matrix scans 10,000 cells of row u.
3. Each vertex is processed O(1) times and each edge entry is scanned O(1) times; the total is O(V+E).
4. Each expanded vertex scans V cells. There are V vertices, so the total is Θ(V²).
5. Store an additional incoming edge list inAdj[v], or use a matrix to scan the column; an incoming list gives time proportional to in-degree.
6. An edge with weight 0 would be confused with a cell having no edge. Use an invalid sentinel or a separate presence matrix.
7. 2E entries, because each edge appears in the lists of both endpoints.
8. Dense graphs, needing continuous edge checks, sufficiently small V, or needing direct matrix access.
9. Θ(RV), plus O(V) if initializing state arrays across all vertices.
10. BFS must also list all neighbors of each vertex. A matrix scans V cells on every expansion, so the total is Θ(V²) when traversing the entire graph.
11. Adjacency list, because E is small compared to V²; a matrix requires 10¹⁰ cells.
12. Every edge addition, removal, or weight change must update both structures consistently.

## Conclusion

An adjacency list and an adjacency matrix represent the same graph but have very different costs when listing neighbors. An adjacency list iterates only over existing edges, so the cost for one vertex is Θ(deg(u)) and full-graph BFS/DFS is usually O(V+E). An adjacency matrix scans V cells for every expanded vertex, so full-graph BFS/DFS is usually Θ(V²), in exchange for direct O(1) edge checks.

Choose the representation based on graph density, dominant operations, memory limits, and query patterns. For sparse graphs and algorithms that frequently iterate over neighbors, an adjacency list usually saves both memory and time. For dense graphs or many edge-existence queries, a matrix may be suitable. When analyzing, always count the exact entries or cells the loop actually checks, while keeping assumptions about edge direction, weights, parallel edges, and data initialization clear.
