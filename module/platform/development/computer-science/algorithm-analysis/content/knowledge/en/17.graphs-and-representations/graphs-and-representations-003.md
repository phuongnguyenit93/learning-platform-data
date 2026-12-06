# BFS and DFS complexity by graph representation

Breadth-First Search (BFS) and Depth-First Search (DFS) are two fundamental traversal methods on graphs. Both mark visited vertices to avoid infinite repeated processing when the graph contains cycles. However, their running time depends strongly on the graph representation. With an adjacency list, a full-graph traversal usually takes \(\Theta(V+E)\); with an adjacency matrix, the algorithm usually has to scan an entire row for each vertex and takes \(\Theta(V^2)\). Auxiliary memory must also be separated from the memory storing the graph: BFS uses a queue, DFS uses a stack or recursion call stack, and both usually require a vertex-marking structure.

This lesson belongs to the **Graphs and Representations** chapter of the course on analyzing correctness, time, and memory of algorithms. The course uses asymptotic notation, loop analysis, recurrence relations, amortized analysis, and probability, while also considering lower bounds, hardness, parallel algorithms, I/O cost, and empirical measurement. The lesson focuses on analyzing BFS and DFS by graph representation, rather than merely memorizing a single general time bound. After the lesson, learners can:

- Describe the queue mechanism of BFS and the stack mechanism of DFS.
- Analyze the number of vertex visits and edge checks in each representation.
- Distinguish the cost on one connected component from the cost of traversing the entire graph.
- Calculate time and memory of adjacency list, adjacency matrix, edge list, and CSR.
- Explain why the same algorithm can have a bound of \(O(V+E)\) or \(O(V^2)\).
- Use BFS to find shortest distances in unweighted graphs and use DFS for structural tasks.
- Recognize the impact of neighbor ordering, directed graphs, cycles, and marking-array initialization.

## 1. Graph model and notation

A graph is denoted:

\[
G=(V,E)
\]

Where:

- \(V\) is the vertex set, with \(|V|\) vertices.
- \(E\) is the edge set, with \(|E|\) edges.
- An undirected graph has edges connecting two vertices without distinguishing direction.
- A directed graph has edges from a source vertex to a target vertex.

For an undirected graph, the sum of degrees of all vertices equals \(2|E|\), because each edge contributes one unit of degree at each end. For a directed graph, the sum of out-degrees equals \(|E|\), and the sum of in-degrees also equals \(|E|\).

In this lesson, \(V\) and \(E\) are used as the counts of vertices and edges. When needing to avoid confusion with sets, we explicitly write \(|V|\) and \(|E|\).

A traversal can start from a source vertex \(s\), in which case only vertices reachable from \(s\) are visited. To traverse an entire disconnected graph, a new search must be started from each unvisited vertex.

## 2. Shared state of BFS and DFS

Both BFS and DFS maintain at least:

- A set or array marking visited vertices.
- A structure storing vertices waiting to be processed.
- Possibly a parent array to record the search tree.
- Possibly a distance array or discovery/finish timestamps.

A vertex must be marked immediately when placed into the waiting structure, not when removed for processing. This prevents the same vertex from being pushed into the queue or stack multiple times from different edges.

Skeleton pseudocode:

~~~text
visited = all false
mark source as visited
put source into work structure

while work structure is not empty:
    u = remove next vertex
    for each neighbor v of u:
        if v is not visited:
            mark v as visited
            record parent[v] = u
            put v into work structure
~~~

The main difference is how the next vertex is taken:

- BFS uses a FIFO queue: first in, first out.
- DFS uses a LIFO stack or recursive calls: last in, processed first.

The order of taking vertices changes the discovery order, search tree, and meaning of the result. Yet with a representation whose neighbor listing has total cost linear in the number of edges, both can traverse in \(O(V+E)\).

## 3. BFS: breadth-first search

BFS processes vertices layer by layer in distance from the source. First it visits the source, then vertices one edge away from the source, then vertices two edges away, and so on.

Pseudocode:

~~~text
BFS(G, source):
    for each vertex v:
        visited[v] = false
        distance[v] = infinity
        parent[v] = NONE

    visited[source] = true
    distance[source] = 0
    queue = empty FIFO queue
    queue.push_back(source)

    while queue is not empty:
        u = queue.pop_front()
        for each v in neighbors(u):
            if not visited[v]:
                visited[v] = true
                distance[v] = distance[u] + 1
                parent[v] = u
                queue.push_back(v)
~~~

### 3.1. Why does BFS find the path with fewest edges?

The FIFO queue ensures every vertex at distance \(d\) is dequeued before any vertex at distance \(d+1\) is dequeued. When BFS first discovers vertex \(v\) from \(u\), we assign:

\[
dist[v]=dist[u]+1
\]

Because layers are processed in increasing order, the path recorded via the parent array has the minimum number of edges from the source to \(v\). This property holds for unweighted graphs, or when all edges have the same positive weight.

BFS does not automatically solve the shortest-path problem with arbitrary edge weights. When weights differ, an appropriate algorithm is needed, such as Dijkstra if weights are non-negative, or another algorithm depending on conditions.

### 3.2. Invariants and correctness

When a vertex is pushed into the queue:

- It has already been marked visited.
- Its distance has already been assigned.
- It was discovered from a vertex whose distance is smaller by exactly one unit.

The queue maintains non-decreasing order by distance. Therefore, when \(u\) is popped, every vertex with distance less than or equal to \(dist[u]\) has already been processed or enqueued ahead of larger layers. No shorter path can discover \(u\) after that point.

## 4. DFS: depth-first search

DFS explores deeply along an unvisited branch until it can go no further, then backtracks to try another branch.

Recursive version:

~~~text
DFS(G, u):
    visited[u] = true
    process(u)

    for each v in neighbors(u):
        if not visited[v]:
            parent[v] = u
            DFS(G, v)
~~~

To simulate the exact recursive order, an explicit stack needs to keep the next-neighbor position of each vertex as well:

~~~text
DFSIterative(G, source):
    visited[source] = true
    process(source)
    stack.push(frame(source, first_neighbor_position(source)))

    while stack is not empty:
        (u, position) = stack.top()
        if position has another neighbor v:
            advance top frame to next neighbor
            if not visited[v]:
                visited[v] = true
                parent[v] = u
                process(v)
                stack.push(frame(v, first_neighbor_position(v)))
        else:
            stack.pop()
~~~

Each frame records the current vertex and the position to resume scanning its adjacency list. While neighbors remain, the algorithm processes one neighbor and can immediately go deeper; when out of neighbors, it pops the frame from the stack to backtrack. This simulates the discovery order of recursive DFS with the same neighbor ordering. Each vertex is pushed onto the stack once and each adjacency entry is examined a constant number of times.

### 4.1. What is DFS used for?

DFS is commonly used to:

- Find connected components in undirected graphs.
- Detect cycles.
- Produce finish order for topological sorting on directed acyclic graphs.
- Find strongly connected components using DFS-based algorithms.
- Analyze bridges, articulation points, and connectivity structures.
- Traverse trees or state spaces with backtracking capability.

DFS does not guarantee the path with the fewest edges. The first path it finds depends on neighbor ordering and may be longer than the shortest path.

## 5. Adjacency list

An adjacency list stores for each vertex \(u\) a list of vertices adjacent to \(u\). For a directed graph, the list usually contains vertices at the outgoing end from \(u\). For an undirected graph, each edge \(\{u,v\}\) is stored in the lists of both \(u\) and \(v\).

Example undirected graph with edges:

\[
E=\{\{0,1\},\{0,2\},\{1,3\},\{2,3\},\{3,4\}\}
\]

Adjacency list:

| Vertex | Adjacent vertices |
|---:|---|
| 0 | 1, 2 |
| 1 | 0, 3 |
| 2 | 0, 3 |
| 3 | 1, 2, 4 |
| 4 | 3 |

A typical structure is an array of \(V\) lists. Total number of entries in the adjacency lists:

- Undirected graph: \(2|E|\) entries.
- Directed graph: \(|E|\) entries.

Therefore, representation memory is:

\[
M_{\text{adj}}=\Theta(V+E)
\]

### 5.1. BFS on an adjacency list

When BFS dequeues vertex \(u\), it traverses the adjacency list of \(u\). Each vertex is enqueued at most once because it is marked upon discovery. Each edge entry in the adjacency list is checked exactly once during the traversal.

For an undirected graph, the total number of edge entries examined is \(2|E|\); for a directed graph it is \(|E|\). Thus, if initializing visited and result arrays in \(O(V)\):

\[
T_{\text{BFS,adj}}=\Theta(V+E)
\]

for a full-graph traversal. If only traversing the part reachable from the source and visited is already prepared, the cost of examining the visited part is \(O(V_r+E_r)\), where \(V_r,E_r\) are the numbers of vertices and edges in the reachable part. If arrays of size \(V\) still must be initialized, total cost also includes \(O(V)\).

### 5.2. DFS on an adjacency list

DFS also traverses the adjacency list of each visited vertex. Each vertex is discovered at most once and each edge entry is examined a constant number of times:

\[
T_{\text{DFS,adj}}=\Theta(V+E)
\]

for a full-graph traversal, including visited initialization. The recursion stack or explicit stack can contain up to \(O(V)\) vertices in the worst case.

### 5.3. When is an adjacency list advantageous?

An adjacency list is especially suitable for sparse graphs, meaning \(E\) is much smaller than \(V^2\). In that case, it stores only edges that actually exist and the algorithm scans only real neighbors.

If the graph is dense, with edge count close to \(V^2\), memory and \(O(V+E)\) time can also approach \(O(V^2)\). The adjacency list can still be useful, but its space advantage decreases.

## 6. Adjacency matrix

An adjacency matrix is a two-dimensional array \(A\) of size \(V\times V\):

\[
A[u][v]=
\begin{cases}
1,&\text{if there is an edge from }u\text{ to }v\\
0,&\text{if there is no edge}
\end{cases}
\]

For an undirected graph, the matrix is symmetric. For a directed graph, \(A[u][v]\) and \(A[v][u]\) can differ.

Matrix memory:

\[
M_{\text{matrix}}=\Theta(V^2)
\]

Checking whether there is an edge between two specific vertices is \(O(1)\), but finding all neighbors of \(u\) requires scanning the entire row of \(V\) cells:

\[
T_{\text{neighbors}}(u)=\Theta(V)
\]

### 6.1. BFS on an adjacency matrix

When BFS dequeues a vertex \(u\), the algorithm scans \(A[u][0],A[u][1],\ldots,A[u][V-1]\) to find unvisited adjacent vertices. Each vertex is dequeued at most once, but each time it scans \(V\) cells.

If traversing the entire graph:

\[
T_{\text{BFS,matrix}}=\Theta(V^2)
\]

Even when the graph has only \(O(V)\) edges, the matrix still needs to scan cells with no edge. The cost does not decrease with \(E\).

If only \(V_r\) vertices are reachable from the source, BFS only scans the rows of those vertices, taking \(O(V\cdot V_r)\) for the neighbor-listing step, plus visited initialization cost if needed. In the worst case \(V_r=V\), we obtain \(\Theta(V^2)\).

### 6.2. DFS on an adjacency matrix

DFS has the same issue. Whenever discovering a vertex \(u\), the algorithm must scan the entire row to find neighbors. Therefore, full-graph traversal has time:

\[
T_{\text{DFS,matrix}}=\Theta(V^2)
\]

The DFS stack still has at most \(O(V)\) vertices, while the matrix is the main representation memory \(O(V^2)\).

### 6.3. When is an adjacency matrix advantageous?

A matrix is suitable when:

- The graph is dense.
- Frequent checks for edge existence between two vertices are needed.
- The number of vertices is relatively small and \(V^2\) memory is acceptable.
- Algebraic matrix operations or parallel row/column processing are helpful.

A matrix is usually poorly suited for very sparse graphs if the goal is fast neighbor iteration and saving memory.

## 7. Edge list

An edge list stores endpoint pairs directly:

\[
[(u_1,v_1),(u_2,v_2),\ldots,(u_E,v_E)]
\]

Memory to store the edge list is \(O(E)\), or \(O(V+E)\) if an additional vertex mapping structure is needed.

However, if wanting to find all neighbors of a vertex \(u\) by scanning the entire edge list, processing one vertex can take \(O(E)\). Doing so for \(V\) vertices:

\[
T_{\text{traversal,edge-list}}=O(VE)
\]

in a naive implementation.

We can convert an edge list into an adjacency list in \(O(V+E)\), after which BFS/DFS runs in \(O(V+E)\). If multiple traversals are needed, this preprocessing cost is usually worthwhile. If only direct per-edge processing is needed without finding neighbors by vertex, an edge list can be a suitable representation.

Key point to remember: the cost of BFS/DFS does not depend only on the algorithm name; it depends on the representation's ability to list neighbors.

## 8. CSR: contiguously stored adjacency list

Compressed Sparse Row (CSR) stores a graph using two main arrays:

- offset has \(V+1\) elements, defining the neighbor slice of each vertex.
- neighbors stores all adjacent endpoints contiguously, totaling \(E\) entries for a directed graph or \(2E\) for an undirected graph.

The neighbors of vertex \(u\) lie in the range:

\[
neighbors[offset[u]\ldots offset[u+1])
\]

Total memory is \(\Theta(V+E)\). Listing neighbors of \(u\) takes \(O(\deg(u))\), the same asymptotic time as an adjacency list. Full-graph BFS/DFS is still \(O(V+E)\).

The advantage of CSR is that neighbor entries sit contiguously, reducing pointer overhead and often improving memory locality. In return, inserting or removing individual edges can be harder and costlier than with dynamic list structures; CSR is suitable for graphs that change rarely after construction.

## 9. Comparing BFS/DFS time by representation

Suppose the algorithm traverses the entire graph, initializes visited in \(O(V)\), and processes each vertex/edge in constant time:

| Representation | List neighbors of \(u\) | Full-graph BFS | Full-graph DFS |
|---|---:|---:|---:|
| Adjacency list | \(O(\deg(u))\) | \(\Theta(V+E)\) | \(\Theta(V+E)\) |
| CSR | \(O(\deg(u))\) | \(\Theta(V+E)\) | \(\Theta(V+E)\) |
| Adjacency matrix | \(\Theta(V)\) | \(\Theta(V^2)\) | \(\Theta(V^2)\) |
| Edge list scanned directly | \(O(E)\) | \(O(VE)\) naive | \(O(VE)\) naive |

For a simple undirected graph, \(E\leq V(V-1)/2\). Thus, \(O(V+E)\) is no larger than \(O(V^2)\), and the two bounds can be of the same order when the graph is dense. However, for sparse graphs, \(E=O(V)\), an adjacency list gives \(O(V)\) while a matrix remains \(O(V^2)\).

### 9.1. Quantitative example

Suppose \(V=10\,000\).

- Sparse graph with \(E=20\,000\): an adjacency list traverses on the order of \(O(30\,000)\) vertex/edge operations; a matrix needs to scan about \(10^8\) cells if traversing fully.
- Dense graph with \(E\) near \(V^2/2\): both adjacency list and matrix have costs of order \(O(V^2)\), though constants and memory layouts differ.

These numbers illustrate the count of entries to examine, not actual runtime in seconds. Actual time also depends on cache, data types, allocation, neighbor order, and runtime environment.

## 10. Auxiliary memory of BFS and DFS

Graph representation memory should not be lumped together with algorithm auxiliary memory.

For both BFS and DFS, if using a marking array:

\[
M_{\text{visited}}=\Theta(V)
\]

If storing parent and distance arrays:

\[
M_{\text{parent}}=O(V),\qquad M_{\text{distance}}=O(V)
\]

BFS uses a queue that can hold up to \(O(V)\) vertices:

\[
M_{\text{BFS-extra}}=O(V)
\]

DFS uses an explicit stack or call stack that can hold up to \(O(V)\) vertices in the worst case:

\[
M_{\text{DFS-extra}}=O(V)
\]

Therefore, the general auxiliary memory of each algorithm is \(O(V)\), excluding the input graph. If storing parent, distance, color, and timestamp, each array is still \(O(V)\), so the total remains \(O(V)\) for a constant number of arrays.

Total whole-program memory must also add the representation:

- Adjacency list/CSR: \(O(V+E)\).
- Adjacency matrix: \(O(V^2)\).
- Edge list: \(O(E)\), plus auxiliary structures if any.

## 11. Traversing one component or the entire graph?

BFS(G, source) or DFS(G, source) only visits vertices that have a path from source following edge directions. For an undirected graph, that is the connected component containing source. For a directed graph, that is the set of vertices reachable along directed edges.

To traverse the entire graph:

~~~text
visited = all false

for each vertex v:
    if not visited[v]:
        BFS_or_DFS_from(v)
~~~

The outer loop examines each vertex once. Each unvisited vertex becomes the root of a new search tree. Every vertex ends up marked exactly once; every edge is examined a constant number of times according to the representation.

With an adjacency list:

\[
T_{\text{full}}=\Theta(V+E)
\]

With an adjacency matrix:

\[
T_{\text{full}}=\Theta(V^2)
\]

If only one component is needed and a visited array of size \(V\) is initialized upfront, the initialization cost is still \(O(V)\), even when the reachable component is very small. Using a sparse marking structure or timestamp technique to avoid clearing the entire array can reduce initialization cost in some situations, but the cost of maintaining that structure must be counted.

## 12. Directed and undirected graphs

In the adjacency list of a directed graph, each edge \(u\rightarrow v\) appears in the list of \(u\). BFS/DFS following outgoing edges only reaches vertices reachable along edge directions.

In an undirected graph, each edge \(\{u,v\}\) is usually stored twice: \(v\) in the list of \(u\), and \(u\) in the list of \(v\). Therefore, when traversing, an edge can be examined from both ends, though the number of times is still bounded by \(2E\).

The adjacency matrix of an undirected graph is symmetric; that of a directed graph is not necessarily symmetric. Row scanning time in both cases remains \(O(V)\) per vertex.

If there is a self-loop, an adjacency list may contain the vertex itself. Because the vertex is already marked visited before processing neighbors, a self-loop does not cause infinite repeated calls. Parallel edges may appear multiple times in the list; the algorithm may inspect each edge entry, yet the endpoint vertex is still pushed into the waiting structure only once.

## 13. Neighbor ordering and determinism

BFS and DFS do not necessarily produce the same visit order across all storage layouts. If an adjacency list keeps neighbors in insertion order, the algorithm follows that order. If the list is sorted in ascending order, the visit order may differ.

Neighbor ordering usually does not change the \(O(V+E)\) bound, but it can change:

- The generated BFS or DFS tree.
- The parent array and reconstructed paths.
- The topological order produced by DFS.
- Which vertex is discovered first in different components or branches.
- Reproducibility of results across runs.

If deterministic results are required, neighbor ordering must be specified. Sorting adjacency lists before traversal can add cost; for example, the total cost of sorting the lists is:

\[
O\left(\sum_{u\in V}\deg(u)\log\deg(u)\right)
\]

with standard comparison sorting. One should not omit this preprocessing cost when reporting total time.

## 14. BFS and DFS with an adjacency matrix: step-by-step example

Consider the undirected graph:

\[
0-1,\quad 0-2,\quad 1-3,\quad 2-3,\quad 3-4
\]

Adjacency matrix:

| \(u\backslash v\) | 0 | 1 | 2 | 3 | 4 |
|---:|---:|---:|---:|---:|---:|
| 0 | 0 | 1 | 1 | 0 | 0 |
| 1 | 1 | 0 | 0 | 1 | 0 |
| 2 | 1 | 0 | 0 | 1 | 0 |
| 3 | 0 | 1 | 1 | 0 | 1 |
| 4 | 0 | 0 | 0 | 1 | 0 |

BFS starting from 0:

1. Push 0 into the queue.
2. Pop 0, scan all of row 0, and discover 1, 2.
3. Pop 1, scan row 1, and discover 3.
4. Pop 2, scan row 2; 3 is already marked.
5. Pop 3, scan row 3, and discover 4.
6. Pop 4, scan row 4; no new vertices.

The BFS order is \(0,1,2,3,4\) when scanning indices in ascending order. There are 5 vertices, 5 cells per row scanned, totaling 25 cells.

DFS starting from 0 and examining neighbors in ascending index order can follow:

\[
0\rightarrow1\rightarrow3\rightarrow2
\]

then backtrack and visit 4 depending on how stack or recursion order is managed. Each vertex is discovered once, yet when using a matrix, each popped vertex still leads to scanning the entire 5-cell row.

This small example shows that for the same edge set and same number of vertices, BFS/DFS have different orders while the matrix scanning cost remains proportional to \(V^2\).

## 15. Optimizing memory and marking state

A common implementation uses a Boolean visited array of size \(V\). Initializing the entire array is \(O(V)\). If performing multiple searches on the same graph, clearing the array between runs can also take \(O(V)\) each time.

Timestamp technique replacing Boolean:

- Array seenAt[v] stores the number of the most recent search run that visited vertex \(v\).
- Each run increments currentRun.
- A vertex is considered visited in the current run when seenAt[v] == currentRun.
- When discovering, set seenAt[v] = currentRun.

This technique avoids clearing the entire array between runs and keeps the check operation \(O(1)\), though it still requires allocating \(O(V)\) initial memory. One must handle the case where the run counter overflows or wraps around to previously used values.

If the graph has vertices numbered very large while only a small subset appears, a hash set can be used to store visited vertices. Then the check cost is expected \(O(1)\) under hash table assumptions, adding hashing cost and memory proportional to the number of vertices actually visited.

## 16. Recursive DFS and large-depth risk

In a graph with \(V\) vertices, recursive DFS can create a call depth up to \(O(V)\), such as when the graph is a long path. This can exceed the runtime environment's stack limit.

Iterative DFS using an explicit stack moves path state storage to heap memory or a program-managed structure. The memory bound is still \(O(V)\), yet it can avoid system stack limits and provide better control.

If DFS entry/exit timestamps are needed, a stack containing only vertices may not suffice to simulate recursion accurately. One can store pairs consisting of the vertex and the next-neighbor index, so each return resumes from the exact position where it paused.

Choosing recursion or iteration usually does not change asymptotic bounds, but it can change operational limits, memory constants, and how state is represented.

## 17. Empirical measurement by representation

To compare BFS/DFS on an adjacency list and an adjacency matrix, create graphs with the same vertex and edge sets, then measure separately:

- Representation construction time.
- Initialization time for visited, parent, and distance.
- BFS or DFS running time.
- Number of vertices discovered.
- Number of edge entries or matrix cells inspected.
- Representation memory and auxiliary memory.

Multiple densities should be tested:

- Sparse graph: \(E=O(V)\).
- Medium-density graph.
- Dense graph: \(E=\Theta(V^2)\).

If measuring only BFS time without counting the time to convert an edge list to an adjacency list, results may not reflect full-pipeline cost. Conversely, if the graph is traversed many times, conversion cost can be amortized across many runs.

A matrix can have good memory locality when scanning rows consecutively; an adjacency list saves entry count on sparse graphs but may need to allocate many lists or pointers. CSR often combines edge-count-proportional traversal with contiguous data.

## 18. Procedure for analyzing BFS/DFS

When given a graph traversal problem, follow this sequence:

1. Determine whether the graph is directed or undirected, and whether it has self-loops or parallel edges.
2. Identify \(V\), \(E\), graph density, and the reachable vertex subset.
3. Specify the representation: adjacency list, matrix, edge list, or CSR.
4. Determine the cost of listing neighbors of one vertex.
5. Count how many times each vertex is pushed onto the queue/stack and processed.
6. Count the total number of edge entries or representation cells inspected.
7. Add the initialization cost of visited, parent, distance, and the waiting structure.
8. Distinguish single-component traversal from full-graph traversal.
9. Calculate representation memory separately from algorithm auxiliary memory.
10. If there is preprocessing or empirical measurement, add conversion and structure-building costs.

A general way to write this:

\[
T_{\text{search}}
=T_{\text{init}}
+T_{\text{vertices}}
+T_{\text{neighbor enumeration}}
+T_{\text{edge checks}}
\]

With an adjacency list, total neighbor-enumeration cost is proportional to \(E\). With a matrix, it is proportional to \(V^2\) when traversing the whole graph. This is the decisive step to derive the overall bound.

## 19. Common mistakes

- **Stating BFS/DFS is always \(O(V+E)\).** This bound assumes a representation that allows listing neighbors in \(O(E)\) total cost, such as an adjacency list or CSR.
- **Using a matrix but still counting in terms of edge count.** Each vertex must scan \(V\) cells, so the whole graph is \(O(V^2)\).
- **Forgetting visited initialization.** If using a Boolean array, initialization can cost \(O(V)\) even when visiting only a few vertices.
- **Marking too late.** If only marking when popping from the queue, the same vertex can be enqueued multiple times.
- **Confusing BFS with shortest paths for arbitrary weights.** BFS guarantees the fewest edges only in unweighted or equal-weight graphs.
- **Assuming DFS finds the shortest path.** DFS order depends on neighbor ordering and does not guarantee a minimum-edge path.
- **Traversing from one source yet concluding the whole graph was visited.** The graph may be disconnected or have vertices unreachable along edge directions.
- **Ignoring parallel edges and self-loops.** They increase the number of edge entries to examine, though they do not cause vertices to be discovered repeatedly if visited is handled properly.
- **Not counting neighbor-order preprocessing.** Sorting adjacency lists for deterministic ordering adds extra cost.
- **Ignoring recursive DFS depth.** The system stack may not suffice for a path of length \(O(V)\).
- **Comparing representations without counting conversion.** Building an adjacency list from an edge list also takes time and memory.

## 20. Practice exercises

**Exercise 1.** An undirected graph has \(V=5\,000\), \(E=8\,000\). Give the time bound for full-graph BFS using an adjacency list and using an adjacency matrix.

**Suggested answer:** An adjacency list takes \(\Theta(V+E)=\Theta(13\,000)\), which is linear in graph size. An adjacency matrix takes \(\Theta(V^2)\), because each vertex scans a row of \(V\) cells, about 25 million cells in this example.

**Exercise 2.** A BFS starting from a source reaches only \(V_r\) vertices and \(E_r\) edges. With an adjacency list, what is the cost of examining the reachable part? What must be added if visited is an array that must be initialized from scratch?

**Suggested answer:** The traversal part is \(O(V_r+E_r)\). If a visited array of full size \(V\) must be initialized, the total adds \(O(V)\), so the bound is \(O(V+V_r+E_r)\), which simplifies to \(O(V+E_r)\) because \(V_r\leq V\).

**Exercise 3.** Why can BFS using an adjacency matrix take \(\Theta(V^2)\) even when the graph is just a single path through all vertices?

**Suggested answer:** Each dequeued vertex requires scanning all \(V\) columns of the corresponding row to find neighbors. There are \(V\) vertices processed, so \(V^2\) cells are checked, even though most cells are 0.

**Exercise 4.** Recursive DFS runs on a graph that is a straight path of \(V\) vertices. What can the call depth and stack memory be? State an alternative.

**Suggested answer:** The call depth can be \(\Theta(V)\), so the stack also needs \(\Theta(V)\) frames in this case. Iterative DFS with an explicit stack can be used to control memory and avoid system stack limits.

## Conclusion

Both BFS and DFS discover each vertex at most once if marked at the right time, but the cost of examining neighbors depends on the graph representation. Adjacency lists and CSR give full-graph traversal time \(\Theta(V+E)\); adjacency matrices usually require \(\Theta(V^2)\); scanning an edge list separately for each vertex can take \(O(VE)\). BFS uses a queue and finds paths with the fewest edges in unweighted graphs; DFS uses a stack or recursion and supports many structural analyses. When reporting complexity, clearly state the representation, traversal scope, initialization cost, auxiliary memory, and any preprocessing steps.
