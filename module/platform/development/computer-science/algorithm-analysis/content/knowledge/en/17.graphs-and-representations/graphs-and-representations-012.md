# Prim and the impact of graph representation and priority queue

Prim's algorithm is a greedy algorithm for finding a **minimum spanning tree** (MST) of a connected, weighted, undirected graph. At each step, the algorithm expands the current tree with the lightest edge connecting a vertex already in the tree to a vertex not yet in the tree. This rule sounds simple, but its running cost depends heavily on how the graph is stored and how the vertex with the minimum key is extracted. The exact same idea of Prim can run in \(O(V^2)\) with an adjacency matrix, or around \(O((V+E)\log V)\) with an adjacency list and a binary heap.

An important point when analyzing Prim is separating three parts: the number of edge scans, the cost of updating candidates for each vertex, and the cost of extracting the minimum candidate from the priority queue. Simply saying "Prim uses a priority queue so it is \(O(E\log V)\)" without specifying the graph representation or the decrease-key operation can miss factors that determine both complexity and memory.

This lesson belongs to the chapter **Graphs and Representations** of the **COMPUTER_SCIENCE_ALGORITHM_ANALYSIS** module. The module studies correctness, time, and space using asymptotic notation, loops, recurrence relations, amortized analysis, and probability; it also examines lower bounds, hardness, parallel algorithms, I/O cost, and empirical measurement. In this lesson, we use Prim to clearly see how graph representation and priority queue structure directly affect time, memory, and scalability.

## Learning Objectives

After this lesson, you can:

- State the minimum spanning tree problem and the conditions for applying Prim.
- Explain the invariant of the tree under construction and the safe-edge argument using the cut property.
- Describe the roles of key, parent, and the selected vertex set.
- Analyze Prim with an adjacency matrix and an adjacency list.
- Explain why a binary heap, a Fibonacci heap, and a lazy priority queue yield different time bounds.
- Compute time and space complexity in terms of V, E, and the number of queue operations.
- Choose a Prim variant suited to sparse graphs, dense graphs, and available priority queue libraries.

## 1. The Minimum Spanning Tree Problem

Given a weighted undirected graph:

\[
G=(V,E,w)
\]

where V is the vertex set, E is the edge set, and \(w(u,v)\) is the weight of the edge connecting u to v. A **spanning tree** is a subgraph containing all vertices that is connected and acyclic. If a graph has V vertices, every spanning tree has exactly \(V-1\) edges.

A minimum spanning tree is a spanning tree with the smallest total edge weight:

\[
MST=\arg\min_{T\text{ is a spanning tree}}
\sum_{e\in T}w(e)
\]

Prim builds a minimum spanning tree by starting from an arbitrary vertex and gradually adding the remaining vertices. The algorithm applies to weighted undirected graphs, and connected ones when a single spanning tree is required.

### Distinguishing MST from Shortest Paths

An MST minimizes the **total weight of the entire tree**. It does not guarantee that paths between every pair of vertices are shortest in the original graph.

A single-source shortest path algorithm, such as Dijkstra, minimizes the distance from a source vertex to each vertex. Dijkstra selects the vertex with the smallest tentative distance and updates path distances; Prim selects the lightest edge connecting the current tree to an outside vertex. Both algorithms can use a priority queue and very similar data structures, but their keys and invariants are different.

### Intuitive Example

Suppose cities are vertices and roads with construction costs are edge weights. We want to connect all cities so that the total construction cost is minimized without needing redundant loops. This is the MST problem. Prim expands the already-built network using the cheapest road leading to an unconnected city.

## 2. Greedy Idea of Prim

Choose a starting vertex s. Let S be the set of vertices already included in the current tree. Initially:

\[
S=\{s\}
\]

At each step:

1. Examine edges with one endpoint in S and the other outside S.
2. Select the edge with the smallest weight among those edges.
3. Add the edge and the outside vertex to the tree.
4. Update the edges that can connect unselected vertices to the tree.

When the graph is connected, after \(V-1\) edge additions, all vertices have been selected and we have a minimum spanning tree.

### Key of a Vertex

Prim usually does not store every edge crossing the cut directly in the queue. Instead, for each unselected vertex v, we store:

\[
key[v]=\min_{u\in S,\ (u,v)\in E}w(u,v)
\]

This is the smallest weight of an edge connecting v to the current tree. If no edge connects v to S yet, we set key[v] to infinity.

The parent array stores the endpoint inside the tree that yields the best key:

\[
parent[v]=u
\quad\text{when edge }(u,v)\text{ achieves }key[v]
\]

When v is extracted from the priority queue, we add the edge \((parent[v],v)\) to the MST. The root vertex s has key 0 and no parent.

### Invariant

Throughout the algorithm:

- The vertices in S form a connected tree.
- For each unselected vertex v reachable from S, key[v] is the weight of the lightest currently known edge connecting v to S.
- parent[v] identifies the edge achieving that key.
- The priority queue stores the unselected vertices along with their current keys or corresponding candidate records.

Maintaining this invariant accurately is the basis for proving Prim and analyzing its update operations.

## 3. Why Is Selecting the Lightest Edge Safe?

The correctness argument relies on the **cut property** of minimum spanning trees.

A cut partitions the vertex set into two parts A and \(V\setminus A\). An edge crossing the cut has one endpoint on each side. If e is a lightest edge crossing a cut, then there exists an MST containing e. Therefore, e is called a safe edge for a minimum spanning tree.

In Prim, the cut at each step is:

\[
(S,\ V\setminus S)
\]

The priority queue selects the vertex v with the smallest key among unselected vertices. The edge \((parent[v],v)\) is precisely the lightest edge crossing the current cut. By the cut property, adding this edge does not prevent completion into an MST.

Repeating this argument until S contains all vertices yields a minimum spanning tree.

### Exchange Argument for the Cut Property

Suppose T is an MST that does not yet contain a lightest edge e crossing the cut. Adding e to T creates exactly one cycle. Along that cycle there must be another edge f that also crosses the cut, because the cycle goes from one side of the cut to the other and comes back. Since e is a lightest edge crossing the cut, \(w(e)\leq w(f)\).

Removing f from the cycle after adding e produces a new spanning tree:

- The tree remains connected because the cycle provides an alternate path for f.
- The tree has no cycles because one edge on the newly created cycle was removed.
- The total weight does not increase because \(w(e)\leq w(f)\).

Since T was already a minimum spanning tree, the new tree is also an MST. The new tree contains e, proving that e is a safe edge. If multiple edges share the minimum weight, the exchange argument still holds with equality.

### Case of Multiple Equal-Weight Edges

If multiple edges achieve the minimum weight, any of them can be chosen while preserving safety. A graph can have multiple distinct MSTs with the same total weight. Prim still returns an MST, though not necessarily the same tree across all tie-breaking rules.

### Negative Weights and Parallel Edges

Prim remains correct when there are negative-weight edges. The cut proof does not require non-negative weights; the essential condition is choosing a lightest edge crossing the cut.

The graph can have multiple parallel edges between the same pair of vertices. When updating key[v], the algorithm only needs to keep the edge of smallest weight connecting v to S. Self-loops (edges connecting a vertex to itself) cannot bring a new vertex into the tree and can be ignored.

## 4. Prim Using an Adjacency Matrix and Linear Scan

An adjacency matrix stores weights between every pair of vertices. With V vertices, the matrix has \(V\times V\) cells. If there is no edge between u and v, the corresponding cell stores a value indicating no edge.

### Implementation

No priority queue is needed. We maintain key, parent, and an array marking selected vertices. Each iteration scans all unselected vertices to find the one with the minimum key, then scans the corresponding row in the matrix to update adjacent vertices.

~~~text
prim_matrix(W, start):
    for v in vertices:
        key[v] = infinity
        parent[v] = NIL
        used[v] = false

    key[start] = 0

    repeat V times:
        u = unused vertex with minimum key
        if key[u] == infinity:
            break

        used[u] = true

        for v from 0 to V - 1:
            if not used[v] and W[u][v] exists:
                if W[u][v] < key[v]:
                    key[v] = W[u][v]
                    parent[v] = u

    return parent
~~~

### Time Analysis

Each iteration selects the vertex with the minimum key by scanning up to V vertices, taking \(O(V)\). There are at most V iterations, so the total vertex-selection part takes \(O(V^2)\).

After selecting u, the algorithm scans the entire row u of the matrix to check and update up to V vertices, also taking \(O(V)\) per iteration. Over V iterations, this is \(O(V^2)\).

Therefore:

\[
T_{\mathrm{matrix}}(V)=O(V^2)
\]

Initializing the adjacency matrix requires \(O(V^2)\) memory. The key, parent, and used arrays require only \(O(V)\) auxiliary memory. If the matrix is already allocated as input, its memory remains \(O(V^2)\).

### Why Does a Matrix Suit Dense Graphs?

A simple undirected graph has at most \(V(V-1)/2\) edges. When E is close to \(V^2\), scanning an entire matrix row does not waste much work compared to the actual number of edges. Matrix Prim runs in \(O(V^2)\) time, avoiding heap and list-node overhead.

For sparse graphs, \(E=O(V)\), a matrix still has to allocate and scan \(V^2\) cells even though there are few edges. In that case, an adjacency list and a priority queue are usually more economical.

## 5. Prim with an Adjacency List and a Binary Heap

An adjacency list stores the edges incident to each vertex. For an undirected graph, each edge typically appears twice: once in the list of each endpoint. The total number of adjacency entries is \(2E\).

### Implementation

A binary min-heap supports extracting the vertex with the minimum key. When a better edge is found connecting an unselected vertex v to the tree, we decrease key[v] and update the position of v in the heap.

~~~text
prim_heap(G, start):
    for v in vertices:
        key[v] = infinity
        parent[v] = NIL
        in_tree[v] = false

    key[start] = 0
    pq.insert(start, 0)

    while pq is not empty:
        u = pq.extract_min()
        if in_tree[u]:
            continue

        in_tree[u] = true

        for each edge (u, v, weight) in adj[u]:
            if not in_tree[v] and weight < key[v]:
                key[v] = weight
                parent[v] = u
                if pq.contains(v):
                    pq.decrease_key(v, weight)
                else:
                    pq.insert(v, weight)

    return parent
~~~

This pseudocode uses an **indexed heap**: the heap stores each unselected vertex at most once and maintains a position table to locate vertex v in the heap when decrease-key is needed. Hence, checking contains and updating keys can be done efficiently.

### Operation Counting

For a connected graph:

- Each vertex is extracted from the heap at most once: V extract-min calls.
- Each adjacency list is scanned when its corresponding vertex is selected. The total number of adjacency entries is \(2E\), so edge scanning takes \(O(E)\).
- Each edge can lead to one key update attempt. The number of successful decrease-key calls does not exceed the number of edge scans, i.e., \(O(E)\).
- The heap holds at most V vertices, so insert, extract-min, and decrease-key each take \(O(\log V)\) with a binary heap.

Total time:

\[
T_{\mathrm{binary}}(V,E)
=O(V\log V+E\log V+E)
=O((V+E)\log V)
\]

For a connected graph, \(E\geq V-1\), so it is often written concisely as \(O(E\log V)\). Writing \(O((V+E)\log V)\) explicitly shows both initialization and per-vertex operations.

The adjacency list requires \(O(V+E)\) memory. The key, parent, in_tree arrays and indexed heap require an extra \(O(V)\), so total memory is:

\[
S_{\mathrm{adj+heap}}=O(V+E)
\]

## 6. Lazy Priority Queue: Without decrease-key

Some libraries provide a priority queue with insert and extract-min but do not support decrease-key or finding the position of an element inside the heap. One can use **lazy deletion**: whenever a better key is found for v, we insert a new record \((key[v],v)\) into the heap. The old record remains, but will be skipped when popped if it no longer matches the current key or the vertex has already been selected.

### Pseudocode

~~~text
prim_lazy(G, start):
    for v in vertices:
        key[v] = infinity
        parent[v] = NIL
        in_tree[v] = false

    key[start] = 0
    pq.push((0, start))

    while pq is not empty:
        (candidate, u) = pq.pop_min()

        if in_tree[u] or candidate != key[u]:
            continue

        in_tree[u] = true

        for each edge (u, v, weight) in adj[u]:
            if not in_tree[v] and weight < key[v]:
                key[v] = weight
                parent[v] = u
                pq.push((weight, v))

    return parent
~~~

Checking candidate != key[u] discards stale heap entries. Checking in_tree prevents a vertex already added to the tree from being processed again.

### Cost

Each edge scan can create at most one new record, so the number of push calls is \(O(E)\). The number of records simultaneously in the heap can also reach \(O(E)\), no longer bounded by V as in an indexed heap. Each push/pop takes \(O(\log E)\), so a straightforward bound is:

\[
T_{\mathrm{lazy}}=O(E\log E+V)
\]

Heap memory can be \(O(E)\); together with the adjacency list and per-vertex arrays, total space remains \(O(V+E)\).

For a simple graph, \(E\leq V(V-1)/2\), so \(\log E=O(\log V)\) and one can write \(O(E\log V)\). For multigraphs with very many parallel edges, keeping \(\log E\) reflects the heap size.

A lazy heap is easy to implement and often suitable when the library lacks decrease-key. In return, the heap may contain many stale records, incurring extra operations and memory compared to an indexed heap.

## 7. Fibonacci Heap and the Impact of decrease-key

A Fibonacci heap is a priority queue structure with amortized bounds:

- insert: \(O(1)\) amortized.
- decrease-key: \(O(1)\) amortized.
- extract-min: \(O(\log V)\) amortized.

Prim performs V extract-min calls and at most O(E) decrease-key calls. Therefore:

\[
T_{\mathrm{Fibonacci}}
=O(V\log V+E)
\]

This is an amortized bound, not a worst-case bound for each individual operation. The structure has higher implementation complexity than a binary heap, pointer overhead, and typically poorer locality. In many practical programs, a binary heap can still be faster thanks to simplicity, compactness, and contiguous memory usage.

### Why Does Improving decrease-key Help?

In Prim, a vertex v can be discovered via many different edges before being selected. Whenever a lighter edge is found, key[v] decreases. With a binary heap, each key decrease takes \(O(\log V)\). With a Fibonacci heap, decrease-key has \(O(1)\) amortized cost, reducing the total edge-update part from \(O(E\log V)\) to \(O(E)\).

The benefit stands out when the graph is sparse to medium-dense and has many decrease-key operations. For very dense graphs, E is large and the practical overhead of a Fibonacci heap can make the theoretical advantage less attractive.

## 8. Running Prim Example and Tracing the Queue

Consider an undirected graph with vertices A, B, C, D, E, F and edges:

| Edge | Weight |
| --- | ---: |
| A-B | 4 |
| A-C | 2 |
| B-C | 1 |
| B-D | 5 |
| C-D | 8 |
| C-E | 10 |
| D-E | 2 |
| D-F | 6 |
| E-F | 3 |

Start from A. Initially key[A]=0, and all other keys are infinity. Every vertex's parent is undefined.

### Steps

| Extracted vertex | New key updates | Recorded edges |
| --- | --- | --- |
| A (0) | B: 4, C: 2 | A-B (4), A-C (2) |
| C (2) | B: 1, D: 8, E: 10 | C-B (1), C-D (8), C-E (10) |
| B (1) | D: 5 | B-D (5) replacing C-D (8) |
| D (5) | E: 2, F: 6 | D-E (2) replacing C-E (10), D-F (6) |
| E (2) | F: 3 | E-F (3) replacing D-F (6) |
| F (3) | No updates | Done |

Note that vertex extraction order follows the current smallest key, not alphabetical order. After extracting A, C has key 2 so it is extracted before B with key 4. After extracting C, B decreases to 1 and becomes the smallest candidate.

### Resulting Spanning Tree

The selected edges are:

\[
\{A\!-\!C,\ C\!-\!B,\ B\!-\!D,\ D\!-\!E,\ E\!-\!F\}
\]

Total weight:

\[
2+1+5+2+3=13
\]

The tree has six vertices and five edges, is connected, and has no cycles. By Prim's safe-edge argument, this is an MST.

### Interpreting Heap Contents

After processing A, the heap contains candidates B with key 4 and C with key 2. After processing C, B's key decreases to 1; D and E have keys 8 and 10, respectively. An indexed heap modifies B's key directly at B's position. A lazy heap pushes record (1,B), while the old record (4,B) stays and is skipped if popped later.

This example shows that the two implementations make the same MST choices while differing in the number of heap records and update costs.

## 9. Comparison by Graph Representation and Priority Queue

| Representation and structure | Typical time | Space | Characteristics |
| --- | --- | --- | --- |
| Adjacency matrix + linear scan | \(O(V^2)\) | \(O(V^2)\) | No heap needed; suitable for dense graphs |
| Adjacency list + binary heap with decrease-key | \(O((V+E)\log V)\) | \(O(V+E)\) | Heap holds at most V vertices; predictable bound |
| Adjacency list + lazy binary heap | \(O(E\log E+V)\) | \(O(V+E)\) | Easy with libraries lacking decrease-key; has stale entries |
| Adjacency list + Fibonacci heap | \(O(E+V\log V)\) amortized | \(O(V+E)\) | Reduces decrease-key cost; complex structure |

The bounds assume a connected graph and the corresponding implementation. For simple graphs, lazy heap can be simplified to \(O(E\log V)\) since \(E=O(V^2)\). For multigraphs, \(O(E\log E)\) describes the heap size more safely and directly.

### Sparse Graphs

Sparse graphs have \(E=O(V)\) or E small relative to \(V^2\). An adjacency list stores only existing edges, using \(O(V+E)\) memory. Combined with a binary heap, it runs in nearly \(O(V\log V)\) time when \(E=O(V)\).

An adjacency matrix must store \(V^2\) cells and scan \(V^2\) entries, which can consume substantially more memory and time.

### Dense Graphs

Dense graphs have E close to \(V^2\). Matrix Prim runs in \(O(V^2)\), whereas a binary heap has a bound of \(O(E\log V)=O(V^2\log V)\) on dense simple graphs. Therefore, a matrix with linear scan is often the more reasonable asymptotic choice.

A Fibonacci heap has bound \(O(E+V\log V)\), but when E is \(\Theta(V^2)\), the dominant term is still \(\Theta(V^2)\); its asymptotic advantage over a matrix disappears. Implementation overhead and constants can make a matrix faster in practice.

## 10. Disconnected Graphs and Minimum Spanning Forests

Prim starting from a vertex s only visits the connected component containing s. If the graph is disconnected, no spanning tree covers all vertices.

If the goal is a **minimum spanning forest**, we re-run Prim from an unvisited vertex until every vertex belongs to a processed component:

~~~text
minimum_spanning_forest(G):
    mark every vertex unvisited
    forest = empty set

    for each vertex s:
        if s is unvisited:
            run Prim starting at s
            add the resulting component tree to forest

    return forest
~~~

With an adjacency list and binary heap, each component can be processed while each vertex and edge is examined a constant number of times. Total complexity over the whole graph still follows the corresponding bounds, \(O((V+E)\log V)\) with a binary heap, plus initialization cost. When starting a new component, set the root's key to 0; do not try to extract vertices with infinite key from a previous component's heap.

## 11. Implementation Details Affecting Correctness

### Do Not Update Vertices Already in the Tree

When u is extracted from the queue and added to S, key[u] is finalized. Edges from vertices selected later must not change parent[u] or key[u]. Therefore, the update condition must always check that v is not yet in the tree.

If this check is omitted, an already-selected vertex could be assigned a new parent, causing the parent structure to no longer reflect the tree construction order and potentially creating cycles in the reconstructed result.

### Skipping Stale Records in a Lazy Heap

Suppose a vertex v is successively pushed into the heap with keys 12, 9, and 4. Only key 4 is current. When record (9,v) or (12,v) is popped, the algorithm must skip it because candidate != key[v] or v is already in the tree.

Without checking for stale records, the algorithm could process v multiple times, re-scan its adjacency list, and add wrong edges to the result. This affects both correctness and running time.

### Parallel Edges and Self-Loops

With multiple edges connecting the same u and v, the algorithm can scan all edges. Each edge with weight smaller than key[v] updates the candidate. Eventually parent[v] points to the lightest edge found from the current tree. One can preprocess to keep only the lightest edge between each pair, though preprocessing cost must also be counted.

A self-loop (u,u) does not cross a cut and cannot bring a new vertex into the tree. The condition that v is not yet in the tree automatically eliminates self-loops.

### Equal Weights

The update condition can use strict less-than or an explicit tie-breaking rule. Using \(w<key[v]\) keeps the first candidate on ties; using \(w\leq key[v]\) can replace parent when encountering an equal-weight edge. Both still yield an MST as long as they do not alter the safe-edge selection condition. If deterministic repeatable results are needed, specify a stable tie-breaker, such as comparing vertex IDs or edge IDs as well.

### Infinity and Numeric Types

The value representing infinity must lie outside the valid weight range. Prim only compares edge weights and updates keys without accumulating path distances like Dijkstra; nevertheless, a data type large enough to hold all valid weights and a safe way to represent the no-edge state are still needed. If weights can reach the maximum value of the numeric type, use a separate flag instead of relying on a sentinel number that might collide with data.

## 12. Total Cost Analysis by Structure

To derive complexity yourself rather than memorizing formulas, tabulate the call counts for each operation:

| Component | Maximum count | Cost per call with binary heap |
| --- | ---: | ---: |
| Initialize per-vertex arrays | V | \(O(1)\) per element |
| Insert root | At most number of components, no more than V | \(O(\log V)\) |
| Extract-min | At most V | \(O(\log V)\) |
| Scan adjacency entries | Total \(2E\) for undirected graph | \(O(1)\) per entry, excluding heap updates |
| Successful decrease-key | At most \(O(E)\) | \(O(\log V)\) |
| Add edge to result | V-1 for connected graph | \(O(1)\) per edge |

Total time takes the form:

\[
O(V)+O(V\log V)+O(E)+O(E\log V)
=O((V+E)\log V)
\]

This counting explains why merely knowing that a heap has \(O(\log V)\) extract-min is insufficient. One must count both key-decrease calls and edge-scanning cost.

### When the Heap Does Not Support contains in O(1)

The indexed heap pseudocode assumes a position array to know where a vertex sits in the heap. If implemented by scanning the heap to check membership, each update can take \(O(V)\), breaking the \(O((V+E)\log V)\) bound.

If the library only provides push and pop, use a lazy heap to avoid position lookup and decrease-key. If an indexed heap is desired, maintain a mapping from vertex to heap index and update the mapping after every swap of two elements.

### Matrix vs. Adjacency List Representation

| Characteristic | Adjacency matrix | Adjacency list |
| --- | --- | --- |
| Space | \(O(V^2)\) | \(O(V+E)\) |
| Check if edge u-v exists | \(O(1)\) | \(O(\deg(u))\) if searching in u's list |
| Scan all neighbors of u | \(O(V)\) | \(O(\deg(u))\) |
| Best suited for | Dense graphs, frequent edge queries | Sparse graphs, scanning existing edges |
| Typical Prim | Scan keys and matrix row: \(O(V^2)\) | Heap and edge scan: depends on heap |

In a symmetric matrix of an undirected graph, both cells W[u][v] and W[v][u] can be stored. This storage simplifies row access but uses nearly twice as many cells as storing only half the matrix. Adjacency lists usually store each edge twice for scanning from both endpoints.

## 13. Common Mistakes When Analyzing Prim

- **Confusing key with distance from the root:** key[v] is the lightest edge connecting v to the current tree, not the total path weight from s to v.
- **Applying Prim to directed graphs:** MST is defined for undirected graphs; the corresponding problem on directed graphs is a different problem.
- **Ignoring the connectivity condition:** a single run of Prim only covers the component containing the starting vertex.
- **Using a matrix while stating \(O(E\log V)\) time:** a matrix with linear scan has an \(O(V^2)\) bound.
- **Using an adjacency list while still scanning all vertices for the min:** vertex selection can take \(O(V^2)\), losing the heap advantage.
- **Omitting decrease-key:** there are up to O(E) key decreases, each taking \(O(\log V)\) with a binary heap.
- **Assuming every priority queue has decrease-key:** many libraries only support push/pop; in that case, lazy deletion or a structure with element handles is needed.
- **Forgetting to skip stale records:** a lazy heap can reprocess vertices and produce wrong results if the current key and selected state are not checked.
- **Writing \(O(E\log V)\) for every lazy-heap multigraph:** the heap can hold O(E) entries, so \(O(E\log E)\) is the direct expression; for simple graphs it simplifies to \(O(E\log V)\).
- **Comparing solely by Big-O:** a matrix can be fast on dense graphs; a binary heap is often simpler and has better locality than a Fibonacci heap.
- **Forgetting structural memory:** a matrix uses \(O(V^2)\), an adjacency list \(O(V+E)\), and a lazy heap can hold \(O(E)\) entries.

## 14. Procedure for Choosing a Prim Implementation

When implementing Prim for a specific problem, follow these steps:

1. Confirm the graph is undirected, weighted, and whether an MST or a minimum spanning forest is required.
2. Identify V, E, and whether the graph is sparse or dense.
3. Choose an adjacency matrix if the graph is dense or frequent edge checks are needed; choose an adjacency list if the graph is sparse and existing edges need to be scanned.
4. Check whether the priority queue supports decrease-key and element position lookup.
5. Use an indexed binary heap if the heap must be bounded at O(V); use a lazy heap if the API only provides push/pop and stale records are acceptable.
6. Consider a Fibonacci heap only when the number of decrease-key calls is large and the theoretical benefit matters enough to offset implementation complexity.
7. Maintain key, parent, and in_tree state consistently.
8. Test cases with equal-weight edges, negative weights, parallel edges, self-loops, and disconnected graphs.
9. Count edge scans, extract-min, decrease-key, push, and pop separately.
10. Benchmark empirically on inputs with representative density and weight distribution; record time, memory, and stale heap entry counts.

## Conclusion

Prim expands the current tree with the lightest edge crossing the cut between selected and unselected vertices. The cut property guarantees that the selected edge is safe, so the algorithm constructs a minimum spanning tree. In implementation, key[v] stores the best edge connecting v to the tree, and parent[v] stores the endpoint forming that edge.

Graph representation and the priority queue determine the cost. An adjacency matrix combined with linear scan gives \(O(V^2)\), suitable for dense graphs. An adjacency list combined with an indexed binary heap gives \(O((V+E)\log V)\); a lazy heap is easy to use but may hold \(O(E)\) records and cost \(O(E\log E)\); a Fibonacci heap achieves \(O(E+V\log V)\) in amortized analysis due to cheaper decrease-key.

When analyzing or implementing, one must explicitly state assumptions about connectivity, heap type, decrease-key support, graph representation, and edge density. The same Prim algorithm can have substantially different time and space bounds purely from data structure choices.
