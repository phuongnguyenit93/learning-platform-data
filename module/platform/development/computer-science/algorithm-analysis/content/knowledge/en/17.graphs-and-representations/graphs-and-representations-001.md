# Expressing costs in terms of vertices V and edges E

When analyzing algorithms on graphs, using only a single variable \(n\) to describe input size is often not enough. A graph can have very many vertices but only a few edges, or have a number of edges close to the maximum. Two graphs with the same number of vertices \(V\) but different numbers of edges \(E\) can cause the same algorithm to perform very different numbers of operations.

Therefore, the complexity of a graph algorithm is usually expressed in terms of both \(V\) and \(E\), where \(V\) is the number of vertices and \(E\) is the number of edges. With an adjacency list representation, traversing the entire graph usually costs \(O(V+E)\). With an adjacency matrix, scanning the neighbors of a vertex takes \(O(V)\), so traversing the entire graph is usually \(O(V^2)\). This difference stems from the representation and how the algorithm accesses data.

In the **COMPUTER_SCIENCE_ALGORITHM_ANALYSIS** module, the goal is to analyze time and memory based on input scale, operation model, and data organization. This lesson defines \(V\) and \(E\), counts costs under adjacency list, adjacency matrix, and edge list representations, analyzes BFS/DFS, distinguishes sparse and dense graphs, and shows how to write tight bounds for graph algorithms.

## 1. Two size parameters of a graph

A graph is usually denoted:

\[
G=(V,E),
\]

where:

- \(V\) is the vertex set; the number of vertices is \(|V|\).
- \(E\) is the edge set; the number of edges is \(|E|\).

In complexity analysis, for brevity, we often write \(V\) instead of \(|V|\) and \(E\) instead of \(|E|\). When we need to avoid confusing sets with counts, we can write \(n_V=|V|\) and \(m_E=|E|\).

For example, a network with 1,000 devices and 1,500 links has:

\[
V=1000,\qquad E=1500.
\]

Another network with the same 1,000 devices but where almost every pair of devices is connected will have a much larger number of edges. The same number of vertices does not mean the same amount of edge data.

In a directed graph, an edge is an ordered pair \((u,v)\). In an undirected graph, an edge connects two vertices without distinguishing direction. This difference affects how edges are stored and the constants when counting, but general bounds are still usually written in terms of \(V\) and \(E\).

## 2. Upper bound on the number of edges in terms of vertices

For a simple graph, with no self-loops and no parallel edges:

- An undirected graph has at most:

\[
E_{\max}=\frac{V(V-1)}{2}.
\]

- A directed graph has at most:

\[
E_{\max}=V(V-1).
\]

If self-loops are allowed, the bound changes. If parallel edges are allowed, the number of edges can be larger than any fixed quadratic function of \(V\), because the number of edges also depends on the multiplicity of edges in the data.

For a simple graph, we always have:

\[
E=O(V^2).
\]

This is useful when comparing \(O(V+E)\) with \(O(V^2)\). However, one should not automatically replace \(O(V+E)\) with \(O(V^2)\) if one wants to show the advantage on sparse graphs. The expression \(O(V+E)\) preserves the information that the algorithm only scales with the actual representation size.

## 3. Sparse graphs and dense graphs

A **sparse** graph has a small number of edges compared to \(V^2\). Many applications have \(E=O(V)\), such as road networks, trees, or graphs with a bounded average degree.

A **dense** graph has a number of edges approaching \(V^2\). In that case, many pairs of vertices have an edge connecting them.

Examples:

| Graph type | Number of vertices | Illustrative edge count | Characteristics |
|---|---:|---:|---|
| Connected tree | \(V\) | \(V-1\) | Very sparse |
| Graph with constant average degree | \(V\) | \(O(V)\) | Sparse |
| Nearly complete undirected graph | \(V\) | \(\Theta(V^2)\) | Dense |
| Complete simple undirected graph | \(V\) | \(V(V-1)/2\) | Densest |

When the data is sparse, an \(O(V+E)\) algorithm can be nearly linear in \(V\). When the data is dense with \(E=\Theta(V^2)\), this bound becomes \(O(V^2)\). Two-parameter analysis makes both regimes clear.

## 4. Representing a graph with an adjacency list

An adjacency list stores, for each vertex \(u\), the list of vertices adjacent to \(u\). For a directed graph, the list usually contains the vertices \(v\) such that there is an edge \(u\to v\). For an undirected graph, each edge \(\{u,v\}\) is stored in the lists of both \(u\) and \(v\).

Example undirected graph:

~~~text
0 -- 1
|    |
2 -- 3
~~~

Adjacency list:

~~~text
adj[0] = [1, 2]
adj[1] = [0, 3]
adj[2] = [0, 3]
adj[3] = [1, 2]
~~~

Each vertex has a list, so creating an empty structure for all vertices takes \(O(V)\) operations. Each undirected edge is recorded twice, while each directed edge is recorded once. Therefore, the total number of entries across all adjacency lists is:

- Undirected graph: \(2E\).
- Directed graph: \(E\).

Total memory for the adjacency list is \(O(V+E)\), not counting the fixed overhead of list objects or pointers in a specific language.

## 5. Representing with an adjacency matrix

An adjacency matrix is a two-dimensional array \(A\) of size \(V\times V\). For an unweighted graph:

\[
A[u][v]=
\begin{cases}
1,&\text{if there is an edge }u\to v,\\
0,&\text{if there is no edge.}
\end{cases}
\]

For an undirected graph, the matrix is symmetric:

\[
A[u][v]=A[v][u].
\]

The matrix always has \(V^2\) cells, even when the graph has very few edges. Hence the memory is:

\[
S_{\mathrm{matrix}}(V)=O(V^2).
\]

Checking whether there is an edge from \(u\) to \(v\) only requires reading one cell, so the time is \(O(1)\). However, listing all neighbors of \(u\) must scan the entire row of \(V\) cells, taking \(O(V)\), even when \(u\) has only one neighbor.

## 6. Representing with an edge list

An edge list stores each edge directly, for example each record contains the two endpoints \((u,v)\), and possibly a weight \(w\).

~~~text
edges = [
    (0, 1),
    (0, 2),
    (1, 3),
    (2, 3)
]
~~~

If only the edges are stored, the memory is \(O(E)\). If additional information is needed for every vertex such as labels, visited status, or distances, \(O(V)\) must be added, making \(O(V+E)\).

An edge list is convenient when an algorithm processes edges one by one, for example sorting edges by weight in Kruskal's algorithm. However, if all neighbors of a vertex need to be found, one must scan the edge list or build an additional index; a full scan of the list takes \(O(E)\).

## 7. Cost comparison of the three representations

| Operation | Adjacency list | Adjacency matrix | Edge list |
|---|---:|---:|---:|
| Memory | \(O(V+E)\) | \(O(V^2)\) | \(O(E)\), or \(O(V+E)\) if vertex data is included |
| Check edge \(u\to v\) | \(O(\deg(u))\) if linear search | \(O(1)\) | \(O(E)\) if scanning |
| List neighbors of \(u\) | \(O(\deg(u))\) | \(O(V)\) | \(O(E)\) if scanning |
| Traverse all edges | \(O(V+E)\) when scanning all lists | \(O(V^2)\) | \(O(E)\) |
| Add an edge | Usually \(O(1)\) if appending to the end | \(O(1)\) to write one cell | \(O(1)\) if appending to the end |

Here \(\deg(u)\) is the degree of vertex \(u\); with a list of outgoing edges in a directed graph, that is the out-degree. If the adjacency list must ensure no duplicate edges, insertion may have to check whether the edge already exists, increasing the cost. If the list needs to stay ordered, insertion may take extra time.

No single representation is best for every operation. One should choose according to frequent query types, edge density, and memory requirements.

## 8. Counting total elements when traversing an adjacency list

Consider the loop:

~~~text
for u = 0 to V - 1:
    for v in adj[u]:
        process(u, v)
~~~

The outer loop runs \(V\) times. The inner loop runs \(\deg(u)\) times for each vertex \(u\). The total number of processing steps is:

\[
\sum_{u\in V}\deg(u).
\]

For a directed graph, the sum of out-degrees equals the number of edges:

\[
\sum_{u\in V}\deg^+(u)=E.
\]

For an undirected graph, each edge contributes 1 to the degree of each endpoint, so:

\[
\sum_{u\in V}\deg(u)=2E.
\]

Therefore, the total number of times the inner loop runs is \(E\) for a directed graph or \(2E\) for an undirected graph. Both are \(O(E)\). Adding the \(O(V)\) outer loop, we get:

\[
T(V,E)=O(V+E).
\]

This is the fundamental counting argument behind many graph traversal algorithms.

## 9. Handshaking lemma and sum of degrees

For an undirected graph, the sum of degrees of all vertices equals twice the number of edges:

\[
\sum_{v\in V}\deg(v)=2E.
\]

Reason: each edge has exactly two endpoints and contributes one unit of degree to each endpoint. If there are self-loops, the standard convention counts a self-loop as contributing two to the degree of that vertex, so the identity still holds.

For a directed graph:

\[
\sum_{v\in V}\deg^+(v)=E,\qquad
\sum_{v\in V}\deg^-(v)=E.
\]

Each edge has one source endpoint and one target endpoint. Therefore, both the sum of out-degrees and the sum of in-degrees equal the number of edges.

These identities help verify implementations:

- For an undirected graph, the total length of all adjacency lists must equal \(2E\).
- For a directed graph, the total length of all outgoing adjacency lists must equal \(E\).
- If the counts do not match, an edge may have been missed, duplicated, or stored in the wrong direction.

## 10. BFS with an adjacency list

Breadth-First Search (BFS) starts from a source vertex, pushes the vertex into a queue, and then visits unvisited neighbors in turn.

~~~text
BFS(adj, source):
    for u = 0 to V - 1:
        visited[u] = false

    visited[source] = true
    queue.push(source)

    while queue is not empty:
        u = queue.pop_front()

        for v in adj[u]:
            if not visited[v]:
                visited[v] = true
                queue.push(v)
~~~

We count the costs:

1. Initializing the visited array: \(O(V)\).
2. Each vertex is marked and pushed into the queue at most once: total \(O(V)\).
3. When popping a vertex \(u\), the algorithm scans the adjacency list of \(u\).
4. If running BFS over the entire visited connected component, the total number of adjacency list entries scanned is \(O(E)\) for a directed graph or \(O(2E)\) for an undirected graph.

Therefore:

\[
T_{\mathrm{BFS}}(V,E)=O(V+E).
\]

Auxiliary memory consists of the visited array and the queue, at most \(O(V)\), in addition to the memory storing the graph.

## 11. Single-source BFS and full-graph BFS

If BFS starts from a single source, the algorithm only visits vertices reachable from the source. Let \(V_r\) be the number of visited vertices and \(E_r\) be the number of edge entries scanned from those vertices. The actual cost can be described as:

\[
O(V+V_r+E_r)
\]

if the visited array is still initialized for all \(V\) vertices. If a generation-based marking structure or a lazy initialization mechanism is used, the initialization part can change, but the cost of that mechanism must be accounted for.

For an undirected graph, to find all connected components, we run BFS from each unvisited vertex:

~~~text
for u = 0 to V - 1:
    if not visited[u]:
        BFS_FROM(u)
~~~

Each vertex becomes a source only once and each adjacency list is scanned once. The total time is still \(O(V+E)\). The \(V\)-iteration outer loop does not introduce a factor of \(V\) per BFS, because subsequent BFS calls skip already visited vertices. For a directed graph, this scan produces a reachability traversal forest; it does not automatically find strongly connected components. Finding strongly connected components requires an appropriate algorithm such as Kosaraju or Tarjan.

## 12. DFS with an adjacency list

Depth-First Search (DFS) explores deeply through unvisited neighbors before backtracking:

~~~text
DFS(u):
    visited[u] = true
    for v in adj[u]:
        if not visited[v]:
            DFS(v)

for u = 0 to V - 1:
    if not visited[u]:
        DFS(u)
~~~

Each vertex is visited at most once. Each adjacency list is scanned once when the corresponding vertex is processed. Therefore:

\[
T_{\mathrm{DFS}}(V,E)=O(V+E).
\]

Auxiliary memory includes the visited array \(O(V)\), along with the recursion stack. Recursion depth can reach \(O(V)\) in the case where the graph is a path. If iterative DFS with an explicit stack is used, stack memory can also be \(O(V)\).

For an undirected graph, a vertex must be marked before recursing to neighbors to avoid bouncing infinitely between the two endpoints of the same edge.

## 13. Why is BFS/DFS on an adjacency matrix \(O(V^2)\)?

In an adjacency matrix, to find the neighbors of a vertex \(u\), we must check the entire row:

~~~text
for v = 0 to V - 1:
    if matrix[u][v] == 1:
        process(v)
~~~

Each vertex is popped from the queue or stack at most once. However, each time a vertex is processed, the algorithm scans \(V\) cells. The total number of processed vertices is at most \(V\), so:

\[
T(V)=O(V\cdot V)=O(V^2).
\]

This cost does not depend directly on the number of edges. Even when the graph has only one edge, the algorithm may still scan \(V\) cells for each visited vertex.

For a dense simple graph, \(E=\Theta(V^2)\), so \(O(V^2)\) and \(O(V+E)\) are of the same order. For a sparse graph, \(E=O(V)\), an adjacency list can help reduce from \(O(V^2)\) down to \(O(V)\).

## 14. Counting costs by component

A graph algorithm usually consists of multiple parts:

| Component | Common cost |
|---|---:|
| Initializing lists for \(V\) vertices | \(O(V)\) |
| Reading \(E\) edges and adding to adjacency lists | \(O(E)\) if appending at the end is constant |
| Initializing visited or distance array | \(O(V)\) |
| Scanning all adjacency list entries | \(O(E)\) or \(O(2E)\) |
| Processing each vertex a constant amount of work | \(O(V)\) |
| Processing each edge a constant amount of work | \(O(E)\) |

If the parts are executed sequentially, the total time is the sum of the components:

\[
O(V)+O(E)+O(V)+O(E)=O(V+E).
\]

One should not multiply sequential parts together. Only use multiplication when a piece of work is repeated for each element of an outer loop or for each corresponding state.

For example, if for each vertex we scan the entire edge list, the cost is \(O(VE)\). But if we only scan that vertex's own adjacency list, the sum over all vertices is \(O(E)\), not \(O(VE)\).

## 15. Counting costs in terms of V and E in other algorithms

Many graph algorithms have natural bounds in terms of two parameters:

| Algorithm or operation | Commonly used structure | Typical time |
|---|---|---:|
| BFS/DFS | Adjacency list | \(O(V+E)\) |
| Checking all pairs of vertices | Matrix or two loops | \(O(V^2)\) |
| Dijkstra with binary heap supporting decrease-key and adjacency list | Adjacency list + heap | \(O((V+E)\log V)\) |
| Bellman–Ford | Edge list | \(O(VE)\) |
| Kruskal | Edge list + DSU structure | \(O(V+E\log E)\), including DSU initialization and edge sorting |
| Floyd–Warshall | Distance matrix | \(O(V^3)\) |

The bounds depend on assumptions about data structures, implementation, and input conditions. Dijkstra using a binary heap with decrease-key and element positions typically has bound \(O((V+E)\log V)\); an approach using a heap that allows duplicate entries can have a different bound, often written in terms of \(\log E\) for the number of pushed entries. Kruskal also needs \(O(V)\) to initialize the DSU, in addition to edge sorting and union operations.

The common point is that an algorithm must perform an amount of work per vertex, per edge, or per pair/triple of vertices. Choosing appropriate size variables helps count more accurately.

## 16. Bellman–Ford: why does the product VE appear?

Bellman–Ford finds shortest paths from a source in a weighted graph, allowing negative edges. After at most \(V-1\) relaxation rounds, we can scan one more time to check whether any edge can still be relaxed; if so, a reachable negative cycle is affecting the result.

~~~text
dist[source] = 0
dist[other vertices] = infinity

repeat V - 1 times:
    for each edge (u, v, w):
        if dist[u] + w < dist[v]:
            dist[v] = dist[u] + w
~~~

Each round scans \(E\) edges, and there are at most \(V-1\) rounds. Therefore:

\[
T(V,E)=O(VE).
\]

Stopping early when a round has no updates can make many inputs run faster, but the worst-case is still \(O(VE)\). The distance array uses \(O(V)\) memory; the edge list uses \(O(E)\), so total memory is usually \(O(V+E)\).

This is a classic example of an algorithm whose cost is not just \(O(V+E)\): each edge can be processed repeatedly across multiple rounds.

## 17. Floyd–Warshall: cost in terms of vertex triples

Floyd–Warshall computes shortest distances between all pairs of vertices. Update formula:

\[
d[i][j]=\min(d[i][j],d[i][k]+d[k][j])
\]

for each intermediate vertex \(k\).

Pseudocode:

~~~text
for k = 0 to V - 1:
    for i = 0 to V - 1:
        for j = 0 to V - 1:
            d[i][j] = min(d[i][j], d[i][k] + d[k][j])
~~~

All three loops run \(V\) times, so the time is:

\[
T(V)=O(V^3).
\]

The distance matrix stores \(V^2\) values, so memory is \(O(V^2)\). The initial number of edges \(E\) affects how the matrix is initialized, but the main triple-loop part still depends on \(V^3\), even when the initial graph is sparse.

## 18. When can O(V+E) be written as O(V) or O(V²)?

For a sparse graph with \(E=O(V)\):

\[
O(V+E)=O(V).
\]

For example, a tree has \(E=V-1\), so BFS or DFS on an adjacency list runs in \(O(V)\).

For a dense simple graph with \(E=\Theta(V^2)\):

\[
O(V+E)=O(V^2).
\]

In that case, the adjacency list still takes \(O(V^2)\) space, the same order as a matrix. However, a matrix can be more convenient if the algorithm frequently checks for an edge between two arbitrary vertices.

When writing a general result, one should keep \(O(V+E)\). Only replace with \(O(V)\) when the assumption \(E=O(V)\) is explicitly stated; only replace with \(O(V^2)\) when the simple-graph assumption or a corresponding bound on the number of edges is established.

## 19. Undirected graphs and the factor of two in adjacency lists

For an undirected graph, each edge \(\{u,v\}\) is usually stored as:

~~~text
adj[u].append(v)
adj[v].append(u)
~~~

Therefore, the total number of entries in the adjacency lists is \(2E\). If an algorithm scans all lists, each edge is seen twice. However:

\[
O(V+2E)=O(V+E).
\]

The factor of two is dropped in asymptotic notation, yet remains useful when estimating actual memory and operation counts.

Some algorithms can process an undirected edge once by storing an edge ID or only processing when \(u<v\). In that case, one must ensure no edges are missed and properly handle self-loops or parallel edges if the model allows them.

## 20. Directed graphs and in-degree, out-degree

In a directed graph, the adjacency list usually stores outgoing edges from a vertex:

\[
adj[u]=\{v:(u,v)\in E\}.
\]

The total length of the lists equals \(E\). If incoming edges to a vertex need to be traversed, an additional reverse adjacency list can be built; storing both directions then takes about \(2E\) entries.

A BFS from a source following edge directions only visits vertices reachable in that direction. For a directed graph that is not strongly connected, some vertices may not be visited. If all vertices must be processed, we must loop through all \(V\) vertices and start a search from each unvisited vertex.

## 21. Parallel edges, self-loops, and weights

Assumptions about the graph affect counting:

- **Parallel edges:** multiple edges having the same pair of endpoints. An edge list stores each edge; an adjacency list can store the same neighbor multiple times. When traversing, the algorithm may process each edge record.
- **Self-loops:** an edge connecting a vertex to itself. In an adjacency list, a self-loop may appear once or twice depending on the storage convention for undirected graphs; consistency is required when counting degrees.
- **Weights:** each edge has an extra weight field. The number of edge entries does not change, but the memory size per entry increases.

If unlimited parallel edges are allowed, \(E=O(V^2)\) cannot be deduced from \(V\) alone. In that case, \(E\) must be treated as an independent parameter. With a simple graph, the quadratic bound applies.

## 22. Cost of reading input data

If the input lists \(V\) vertices and \(E\) edges, reading the edge list requires at least \(O(V+E)\) time in terms of record count. Building an adjacency list by adding each edge to one or two lists also takes \(O(V+E)\), assuming appending to the end has amortized constant cost.

If each vertex has a string label or each edge has a multi-digit weight, the reading cost also depends on the total length of the input data. The \(O(V+E)\) model assumes each record has fixed size or each field can be read in constant time.

If arbitrary vertex labels need to be compressed into indices \(0,\ldots,V-1\), building a mapping table can take extra time and memory. This step should not be ignored if it is part of the processing the application must perform.

## 23. Cost of initializing arrays and marking

Many graph algorithms require arrays:

- visited to mark visited vertices.
- parent to store parents in the search tree.
- dist to store distances.
- indegree to store in-degrees.

Initializing an array of \(V\) elements usually takes \(O(V)\) time and \(O(V)\) memory. If an algorithm only processes a small component but still sets all of visited to false, the \(O(V)\) initialization cost still exists.

A technique using generation labels (timestamps) can avoid clearing the whole array between multiple queries: store the most recent run number in which the vertex was marked. In that case, one must account for initial setup cost, updating labels, and handling counter overflow. One cannot automatically drop \(O(V)\) if the implementation still allocates or clears the array for each query.

## 24. Overall memory of a graph algorithm

When calculating memory, separate:

1. **Graph representation:** adjacency list \(O(V+E)\), matrix \(O(V^2)\), or edge list \(O(E)\).
2. **Per-vertex auxiliary arrays:** visited, parent, distance, color, or indegree are usually \(O(V)\).
3. **Per-edge auxiliary structures:** heaps, sorted edge lists, or extra edge data can be \(O(E)\).
4. **Stack or queue:** BFS/DFS can store up to \(O(V)\) vertices.
5. **Output:** BFS tree, component lists, paths, or distance tables have their own size.

Example of BFS using an adjacency list:

\[
S(V,E)=O(V+E)+O(V)+O(V)=O(V+E).
\]

If using an adjacency matrix, total memory is still dominated by \(O(V^2)\):

\[
S(V,E)=O(V^2)+O(V)=O(V^2).
\]

One should not report only the auxiliary memory of the queue and forget to include the graph representation if the question asks for total program memory.

## 25. Choosing a representation by workload

Consider which operations occur frequently:

- If neighbors are frequently traversed and the graph is sparse, an adjacency list is usually economical.
- If checking whether an edge exists between any two vertices is frequent and the graph is dense, an adjacency matrix may be suitable.
- If the algorithm mainly sorts or scans edges, an edge list is usually simple.
- If both neighbor queries and edge processing are needed, multiple representations can be maintained, but memory and synchronization update costs must be counted.

For example, a system has \(V=10^6\) vertices and \(E=3\cdot10^6\) edges. An adjacency list needs a number of entries proportional to a few million edges, whereas a matrix needs \(10^{12}\) cells. This difference can determine whether the algorithm can run within memory limits.

Conversely, with \(V=2,000\) and a nearly complete graph, a matrix can provide fast edge checks and convenient sequential access. The decision must be based on \(V\), \(E\), operations, and system constraints.

## 26. Writing more accurate time bounds

When analyzing an algorithm, one should start by counting operations instead of immediately simplifying:

\[
T(V,E)=aV+bE+c
\]

where \(a,b,c\) are non-negative constants in an appropriate cost model. As \(V\) and \(E\) both grow, we have:

\[
T(V,E)=O(V+E).
\]

If the algorithm genuinely must initialize every vertex and scan every edge, in the general model it has a tight bound:

\[
T(V,E)=\Theta(V+E).
\]

However, an algorithm that only starts from one source and stops when a target is found may not visit every vertex or edge. Then the bound in terms of the full graph size is usually \(O(V+E)\), while the actual time depends on the visited portion. One should not claim \(\Theta(V+E)\) without proving the algorithm always processes an amount of data proportional to both parameters.

## 27. When V and E grow at different rates

A two-parameter expression helps avoid false assumptions about the relationship between the number of vertices and the number of edges.

Examples:

- If \(E=V-1\), then \(V+E=\Theta(V)\).
- If \(E=V\log V\), then \(V+E=\Theta(V\log V)\).
- If \(E=V^{3/2}\), then \(V+E=\Theta(V^{3/2})\).
- If \(E=\Theta(V^2)\), then \(V+E=\Theta(V^2)\).

When a problem states that the graph is a tree, a graph with constant maximum degree, or a complete simple graph, we can use that relationship to simplify. Without assumptions, keep both \(V\) and \(E\).

## 28. How to avoid counting edges multiple times

When traversing the adjacency list of an undirected graph, each edge appears in two lists. If we only need to count the number of neighbor inspections, the total is \(2E\). If we want to process each edge exactly once, we can use:

~~~text
for u = 0 to V - 1:
    for v in adj[u]:
        if u < v:
            processUndirectedEdge(u, v)
~~~

The condition \(u<v\) selects exactly one representation direction for each edge between two distinct vertices. For self-loops, an edge has \(u=v\), so a separate handling convention must be decided. For parallel edges, the condition still keeps each record if the adjacency list stores each edge separately.

Another approach is to assign an ID to each edge and use a boolean array to mark processed edges. That approach adds \(O(E)\) memory and marking cost. When analyzing, it should be stated clearly whether the algorithm processes each adjacency entry or each logical edge.

## 29. Complete example: BFS on two graphs with the same V

Suppose two graphs both have \(V=100,000\) vertices:

- Graph A has \(E=150,000\) edges.
- Graph B has \(E=6,000,000,000\) edges under a data model that allows large edge counts.

With BFS using an adjacency list, the number of operations is proportional to:

\[
O(V+E).
\]

Graph A has a work scale of \(V+E=250,000\). Graph B has a much larger number of edge entries and BFS must scan the corresponding edges if traversing the entire graph.

If the graph is simple undirected, case B cannot have such a large number of edges with \(V=100,000\), because the maximum number of edges is \(V(V-1)/2=4,999,950,000\). This example emphasizes that parallel-edge assumptions must be checked. In a simple graph, we can use the quadratic bound; in a multigraph, \(E\) is an independent parameter.

## 30. Common mistakes

- **Using only \(V\) to describe all graphs.** Two graphs with the same number of vertices can differ greatly in edges.
- **Writing adjacency-list BFS as \(O(V^2)\).** If scanning the adjacency lists properly, total processed entries are \(O(E)\), so the bound is \(O(V+E)\).
- **Writing matrix BFS as \(O(V+E)\) without a way to skip 0 cells.** Scanning each row still costs \(V\) cells per processed vertex.
- **Forgetting per-vertex array initialization.** The visited or distance array can add \(O(V)\) time and memory.
- **Multiplying \(V\) by \(E\) when traversing the total adjacency lists only once.** The total list length is \(E\) or \(2E\), not \(VE\).
- **Forgetting the factor of two in undirected graphs.** Each edge is usually stored in two lists, even though the asymptotic order does not change.
- **Assuming \(E=O(V^2)\) for all graph types.** This holds for simple graphs, not if unlimited parallel edges are allowed.
- **Confusing total visited vertices with allocated vertices.** Single-source BFS may visit a small component yet still initialize global arrays.
- **Not distinguishing time and memory.** An adjacency list can take \(O(V+E)\) memory and a matrix \(O(V^2)\), even though both represent the same graph.
- **Ignoring the cost of edge processing.** If each edge performs a sort or an operation more expensive than constant time, the corresponding cost must be added.
- **Claiming a tight bound when the algorithm can stop early.** \(O(V+E)\) is a general upper bound; \(\Theta(V+E)\) requires proving a corresponding minimum amount of work.

## 31. Procedure for analyzing a graph algorithm

For a graph algorithm, perform the following steps in order:

1. Determine whether the graph is directed or undirected.
2. Determine whether self-loops, parallel edges, and weights are allowed.
3. Let \(V\) be the number of vertices and \(E\) be the number of edges; state the relationship between them if any.
4. Identify the representation: adjacency list, adjacency matrix, or edge list.
5. Count the initialization cost of per-vertex data.
6. Count how many times each vertex is visited or processed.
7. Count the total number of edge entries scanned; for undirected graphs, check the factor of two.
8. Determine whether each edge is processed once or repeated across multiple rounds.
9. Account for the cost of queues, stacks, heaps, or auxiliary arrays.
10. Add sequential parts and multiply nested repeated parts properly.
11. Write the bound in terms of \(V,E\) first; simplify only when assumptions are clear.
12. Distinguish general upper bounds, tight bounds, and actual cost on the visited portion of the graph.

## 32. Self-check

**Question 1.** Why do we need both \(V\) and \(E\) to describe graph size?

**Answer:** The number of vertices indicates the number of entities, while the number of edges indicates the number of relationships. Two graphs with the same \(V\) can have very different edge densities, leading to different amounts of data and work.

**Question 2.** What is the total length of the adjacency lists of an undirected graph?

**Answer:** \(2E\), because each edge has two endpoints and is stored in the adjacency list of both ends.

**Question 3.** Why does BFS with an adjacency list take \(O(V+E)\) time?

**Answer:** Each vertex is pushed into the queue at most once, creating \(O(V)\) work; the total number of adjacency entries scanned is \(O(E)\) or \(O(2E)\).

**Question 4.** Why does BFS with an adjacency matrix usually take \(O(V^2)\) time?

**Answer:** Each processed vertex must scan a row of \(V\) cells to find neighbors; at most \(V\) vertices are processed.

**Question 5.** When can \(O(V+E)\) be simplified to \(O(V)\)?

**Answer:** When there is an assumption \(E=O(V)\), such as a graph with average degree bounded by a constant or a tree.

**Question 6.** Why does Bellman–Ford have an \(O(VE)\) bound?

**Answer:** The algorithm scans all \(E\) edges in at most \(V-1\) rounds, so the number of edge processing steps is \(O(VE)\).

---

When analyzing graph algorithms, keep the number of vertices \(V\) and the number of edges \(E\) separate until assumptions about density or graph type are clearly known. Adjacency lists allow scanning exact edges so BFS and DFS usually run in \(O(V+E)\) time; adjacency matrices must scan \(V\) cells per vertex so traversals are usually \(O(V^2)\). Memory also depends on the representation: adjacency list \(O(V+E)\), matrix \(O(V^2)\), edge list \(O(E)\) in addition to per-vertex data. Count initialization, vertex processing, edge processing, and auxiliary structures separately to give bounds faithful to the algorithm model.
