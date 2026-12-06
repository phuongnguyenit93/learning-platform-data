# Edge insertion, deletion, and lookup cost by storage structure

## Edge insertion, deletion, and lookup cost by storage structure

A graph can be stored using many different data structures. The same operation, such as inserting an edge, deleting an edge, or checking whether two vertices are connected, can take constant time, time depending on vertex degree, or time depending on the total number of edges. No single representation is optimal for every operation.

This lesson analyzes edge update and query costs across five common storage methods: adjacency matrix, adjacency list, hash-table-based adjacency set, sorted adjacency vector, and edge list. We will separate the cost of locating an edge from the cost of modifying the structure, examine directed and undirected graphs separately, and account for duplicate-edge checking, weight updates, and maintaining consistency.

This lesson belongs to the **Graphs and Representations** chapter of the COMPUTER_SCIENCE_ALGORITHM_ANALYSIS module. The module studies the correctness, time, and memory of algorithms using asymptotic notation, loops, recurrence relations, amortized analysis, and probability; it also incorporates lower bounds, computational hardness, parallel algorithms, I/O cost, and empirical measurement. When evaluating graph storage structures, we need to model the number of vertices, number of edges, vertex degrees, and the types of operations the application performs frequently.

After this lesson, the learner can:

- Identify the quantities V, E, and vertex degree used in graph analysis.
- Distinguish directed, undirected, simple, and multigraphs when updating edges.
- Analyze the cost of inserting, deleting, checking, and updating the weight of an edge.
- Compare adjacency matrices, adjacency lists, hashed adjacency sets, sorted adjacency vectors, and edge lists.
- Explain why the cost of an adjacency list depends on vertex degree.
- Distinguish the expected cost of a hash table from worst-case bounds.
- Calculate the cost when an undirected edge is stored at both endpoints.
- Maintain the invariants of a graph representation after update operations.
- Choose an appropriate structure based on graph density, update frequency, and memory limits.
- Evaluate the impact of allocation, cache, memory access, and batch updates.

## 1. Graph model and notation

A graph is represented by:

\[
G=(V,E)
\]

where V is the vertex set and E is the edge set. To avoid confusing the vertex set with the number of vertices, in this lesson we use:

- \(N=|V|\): number of vertices.
- \(M=|E|\): number of edges.
- \(deg(v)\): degree of vertex v in an undirected graph.
- \(outdeg(v)\): number of outgoing edges from v in a directed graph.
- \(indeg(v)\): number of incoming edges to v in a directed graph.

Some texts use n and m instead of N and M. Both notations are common; what matters is stating the meaning clearly before analyzing.

### 1.1. Undirected graphs

In an undirected graph, an edge between u and v has no direction. We write:

\[
\{u,v\}
\]

If there is an edge between u and v, then u is adjacent to v and v is adjacent to u. In a simple undirected graph, there are no self-loops and no multiple duplicate edges between the same pair of vertices.

The sum of vertex degrees satisfies the handshaking lemma:

\[
\sum_{v\in V}deg(v)=2M
\]

Each edge contributes one unit of degree to each endpoint.

### 1.2. Directed graphs

In a directed graph, an edge from u to v is denoted:

\[
(u,v)
\]

The edge (u,v) does not imply the edge (v,u). The sums of in-degrees and out-degrees satisfy:

\[
\sum_{v\in V}indeg(v)=M
\]

\[
\sum_{v\in V}outdeg(v)=M
\]

If an application frequently queries both outgoing and incoming edges, an adjacency list storing only outgoing edges may be insufficient; an additional incoming-edge list may be needed.

### 1.3. Simple graphs and multigraphs

In a simple graph, a pair of vertices has at most one edge in the corresponding direction. For a simple undirected graph, a pair {u,v} cannot appear twice.

In a multigraph, multiple edges can connect the same pair of vertices. Each edge may have its own identifier and its own weight. In that case, the question "is there an edge from u to v?" differs from "how many edges are there from u to v?" or "which edge among the parallel edges should be deleted?".

Analyses in this lesson will explicitly state whether a simple graph or a multigraph is assumed. Some structures need storage adjustments if duplicate edges are allowed.

## 2. Operations to analyze

Consider four basic operations:

- **Checking for an edge:** determine whether an edge connects u and v.
- **Inserting an edge:** add a new edge into the representation.
- **Deleting an edge:** remove an existing edge.
- **Updating weight:** change an edge attribute without changing its two endpoints.

The cost may consist of multiple steps:

1. Validate vertices u and v.
2. Locate the edge or the corresponding storage slot.
3. Check whether the edge already exists.
4. Modify the data structure.
5. Update metadata such as edge count, vertex degrees, or secondary indices.

When analyzing an operation, one should not count only the final data write step. If a list must be scanned to find an edge before deleting it, the entire operation still incurs the cost of that scan.

### 2.1. Search cost and modification cost

For example, inserting an element at the head of a linked list can be O(1). However, if a simple graph is required and we must check whether the edge already exists to avoid duplicate insertion, we must search for v in u's adjacency list first. Then the edge insertion cost is O(deg(u)) for an unindexed list.

Similarly, deleting an edge from a vector may only require removing the element after its position is found. But if the remaining elements must be shifted to preserve order, the modification cost also depends on the number of elements in the vector.

### 2.2. Average, expected, and worst-case cost

The following three descriptions cannot be substituted arbitrarily:

- **Worst-case bound:** a limit holding over all valid inputs.
- **Average-case:** averaged over an explicitly specified input distribution.
- **Expected:** averaged over randomness, such as a hash function or random choices.

When saying hash table lookup is O(1), it must usually be stated that this is expected or amortized time under assumptions of an appropriate load factor and hash function. One should not turn an expected result into a worst-case guarantee.

## 3. Adjacency matrix

An adjacency matrix is a two-dimensional table A of size N × N. For an unweighted simple graph:

\[
A[u][v]=
\begin{cases}
1 & \text{if there is an edge from u to v}\\
0 & \text{if there is no edge}
\end{cases}
\]

For an undirected graph, the matrix is symmetric:

\[
A[u][v]=A[v][u]
\]

For a directed graph, in general A[u][v] does not necessarily equal A[v][u].

### 3.1. Checking for an edge

To check whether there is an edge from u to v, read a single cell directly:

    has_edge(u, v):
        return A[u][v] == 1

Assuming two-dimensional array access takes constant time, the operation is:

\[
T_{\mathrm{check}}=O(1)
\]

This is a clear advantage of an adjacency matrix, especially when an application performs very frequent edge-check queries.

### 3.2. Inserting an edge

For a simple directed graph:

    add_edge(u, v):
        if A[u][v] == 1:
            return ALREADY_EXISTS

        A[u][v] = 1
        edge_count = edge_count + 1
        return ADDED

Both checking and writing a cell are O(1), so inserting an edge is O(1).

For a simple undirected graph, both cells must be updated:

    add_undirected_edge(u, v):
        if A[u][v] == 1:
            return ALREADY_EXISTS

        A[u][v] = 1
        A[v][u] = 1
        edge_count = edge_count + 1
        return ADDED

Two writes are still a constant number of operations, so the time is O(1).

If self-loops u = v are allowed, updating the two cells is actually updating the same cell. The implementation should avoid redundant counting or writing. If self-loops are disallowed, we need to check u != v according to the problem rules.

### 3.3. Deleting an edge

For a directed graph, check A[u][v], then set it to 0. For an undirected graph, set both A[u][v] and A[v][u] to 0.

Both reading and writing are O(1), so deleting an edge is O(1).

If the edge does not exist, the operation also terminates after one check. Maintaining edge_count requires decrementing it exactly once when an edge is actually deleted.

### 3.4. Updating weight

If the matrix stores weights and has a special value indicating "no edge", updating the weight A[u][v] is O(1). For an undirected graph, both symmetric cells must be updated.

Do not use weight 0 as a marker for no edge if weight 0 is valid. One can use a sentinel value outside the valid weight domain, or store a separate edge-presence matrix.

### 3.5. Memory and initialization cost

The matrix has N² cells:

\[
S_{\mathrm{matrix}}=\Theta(N^2)
\]

Even when there are very few edges, the matrix still reserves space for every pair of vertices. Initializing the entire matrix also takes Θ(N²) time in standard implementations.

A matrix suits dense graphs, where the number of edges is on the same order as N², or when edge queries are extremely frequent and memory permits.

### 3.6. Limitation when adding vertices

If the matrix is allocated with a fixed size, inserting edges between existing vertices is O(1). However, adding a new vertex may require creating a larger matrix and copying the old data.

If growing from N to N+1 vertices by allocating a new matrix, the number of new cells is:

\[
(N+1)^2-N^2=2N+1
\]

Expanding and copying can take Θ(N²). This is the cost of managing the vertex set, distinct from the cost of inserting an edge between two existing vertices.

## 4. Unsorted adjacency list

An adjacency list stores the neighbors of each vertex. For a directed graph, u's list typically contains the vertices v such that there is an edge (u,v). For an undirected graph, each edge {u,v} is represented in both u's list and v's list.

For example, if there are undirected edges {0,1}, {0,2}, {1,2}, the adjacency lists can be:

    0: 1 -> 2
    1: 0 -> 2
    2: 0 -> 1

The order of neighbors in the list carries no meaning if the application does not require a specific order.

### 4.1. Checking for an edge

To check whether there is an edge (u,v), traverse u's adjacency list until v is found or the end of the list is reached.

    has_edge(u, v):
        for x in adjacency[u]:
            if x == v:
                return true
        return false

If the list has d neighbors, the time is O(d). For a directed graph, d = outdeg(u). For an undirected graph, d = deg(u).

Worst-case bound:

\[
T_{\mathrm{check}}(u,v)=O(deg(u))
\]

In the case where the entire list must be scanned, the time is Θ(deg(u)).

### 4.2. Inserting an edge by prepending to the list

If the list is a linked list and we do not need to preserve neighbor order, an element can be inserted at the head of the list in O(1):

    add_neighbor(u, v):
        new_node = Node(v)
        new_node.next = adjacency[u]
        adjacency[u] = new_node

However, this snippet does not check for duplicate edges. If the graph is simple and the operation must reject an already-existing edge, has_edge must be called first:

    add_edge(u, v):
        if has_edge(u, v):
            return ALREADY_EXISTS

        add_neighbor(u, v)

        if graph is undirected:
            add_neighbor(v, u)

        edge_count = edge_count + 1
        return ADDED

For a directed graph, the checking cost is O(outdeg(u)) and prepending to the list is O(1). For an undirected graph, two copies must be checked and added; the bound is:

\[
O(deg(u)+deg(v))
\]

If parallel edges are allowed and every insertion always creates a new edge, no duplicate check is needed. Then prepending to the list is O(1) for a directed graph and two O(1) operations for an undirected graph.

### 4.3. Deleting an edge

To delete an edge from a singly linked list, we must find the node containing v and its preceding node to relink the list. Searching takes O(deg(u)).

For an undirected graph, we must remove u from v's list and remove v from u's list. Total cost:

\[
O(deg(u)+deg(v))
\]

If one of the two copies is not found, the representation may have become inconsistent. The implementation should handle this error deliberately rather than silently updating only one side.

If a direct pointer to the edge node is already available and the structure supports O(1) deletion, the node-removal step can be O(1). However, finding that pointer may still cost O(deg(u)); the search cost must not be omitted in the total analysis.

### 4.4. Updating weight

If each neighbor node stores both v and weight w, updating the weight requires finding the right edge node first. With an unsorted list, the cost is O(deg(u)).

For an undirected graph, the weights of both copies must be updated consistently. If only one side is updated, the two lists will represent different weights for the same undirected edge.

### 4.5. Memory

An adjacency list stores one entry for each occurrence of an edge in the structure.

- Directed graph storing only outgoing edges: M edge entries.
- Undirected graph storing each edge at both ends: 2M entries.
- Array or vector of list heads has N positions.

Therefore, memory is:

\[
S_{\mathrm{list}}=O(N+M)
\]

The constant factor for the edge part depends on whether the graph is directed or undirected and on the metadata per entry.

## 5. Hash-table adjacency set

Instead of a linear list, each vertex can own a set or hash table containing its neighbors. For a vertex u, this set quickly answers whether v is among u's neighbors.

### 5.1. Checking for an edge

    has_edge(u, v):
        return adjacency_set[u].contains(v)

Hash table lookup typically takes O(1) expected time, assuming the hash function distributes well and the load factor is controlled.

For an undirected graph, checking one side is sufficient if the two-way invariant is always maintained. Both sides can be checked in a consistency-check mode, which is two O(1) expected lookups.

### 5.2. Inserting an edge

For a simple directed graph:

    add_edge(u, v):
        if adjacency_set[u].contains(v):
            return ALREADY_EXISTS

        adjacency_set[u].insert(v)
        edge_count = edge_count + 1
        return ADDED

Both lookup and insertion are O(1) expected. Thus, edge insertion is O(1) expected.

For an undirected graph, v must be inserted into u's set and u into v's set. Two hash table operations still cost O(1) expected. Total expected time remains O(1).

However, two insertions do not automatically form an atomic transaction. If the first succeeds and the second fails due to an allocation error, the data may be updated on only one side. The implementation needs a way to roll back or guarantee consistent updates.

### 5.3. Deleting an edge

Deleting a key from a hash table takes O(1) expected time under similar assumptions. For an undirected graph, delete from both adjacency sets; total remains O(1) expected.

If the hash structure uses tombstone-marked deletion, many deletions can degrade lookup performance if there is no cleanup or rehashing mechanism. Amortized analysis and table maintenance policies may be needed in applications with continuous updates.

### 5.4. Worst-case bound

If many keys collide or the hash function is chosen adversarially, lookups can degrade. In a simple model, one operation can take O(deg(u)) on u's neighbor set.

Therefore, the accurate way to state this is:

- Checking for an edge: O(1) expected, O(deg(u)) in the worst case of a simple hash table.
- Inserting an edge: O(1) expected, plus rehashing cost if considering a single individual operation.
- Deleting an edge: O(1) expected, with worst-case bound depending on implementation.

If the hash table automatically resizes based on load factor, insertions usually have O(1) amortized cost. A single individual rehash can take O(deg(u)) to redistribute all neighbors.

### 5.5. Memory

Hashed adjacency sets store only neighbors that actually exist, so the number of entries is O(M), or O(2M) for an undirected graph. Adding N adjacency sets:

\[
S_{\mathrm{hash-adj}}=O(N+M)
\]

In practice, each hash table has spare capacity, buckets, metadata, and possibly per-object overhead. For very sparse graphs, creating a separate hash table for every vertex, including isolated vertices, can consume significant memory.

## 6. Sorted adjacency vector

Each vertex stores its neighbor list in a vector sorted by vertex ID. The structure is contiguous in memory and can be searched using binary search.

Suppose u's adjacency list has d elements.

### 6.1. Checking for an edge

Use binary search to find v:

    has_edge(u, v):
        return binary_search(adjacency[u], v)

Time:

\[
O(\log(d+1))
\]

If d = 0, the operation still takes constant time to determine the list is empty. Writing log(d+1) avoids the expression log 0.

### 6.2. Inserting an edge

To insert an edge and preserve sorted order:

1. Find the insertion position using binary search.
2. If v already exists, reject or update according to policy.
3. If not present, insert v at the appropriate position.

Finding the position takes O(log(d+1)), but shifting trailing elements can take O(d). Therefore:

\[
T_{\mathrm{insert}}=O(d)
\]

in the worst case of a sorted dynamic vector.

If the vector still has spare capacity, the operation does not need reallocation; however, shifting can still be O(d). When the vector runs out of capacity, resizing may copy O(d) elements. Appending at the end of a vector can be O(1) amortized, but inserting in the middle still requires shifting.

### 6.3. Deleting an edge

Find v with binary search in O(log(d+1)), then shift trailing elements to the left. The shifting cost is O(d), so the total is O(d).

If order does not need to be preserved, the deleted element can be replaced with the last element and the size decremented. After finding the position, replacing and shrinking are O(1). However, finding the position is still O(log(d+1)); if the structure becomes unsorted, subsequent searches must use linear search or a secondary index.

### 6.4. Updating weight

If the vector stores pairs (v,w) sorted by v, find v via binary search in O(log(d+1)); then update w at the found position in O(1).

For an undirected graph, both records (v,w) in u's list and (u,w) in v's list must be located and updated. The total bound is:

\[
O(\log(deg(u)+1)+\log(deg(v)+1))
\]

if only the weight is updated without changing the list order.

### 6.5. When is a sorted vector suitable?

- Graphs with few updates and many queries.
- Vertex degrees are typically small or moderate.
- Need to traverse neighbors in a deterministic order.
- Want to exploit contiguous memory and cache.
- Want a deterministic O(log d) lookup bound, not relying on hash table expectations.

Vectors can run fast in practice despite O(d) insertion/deletion, because operations on contiguous memory typically have low constant factors. However, benchmarks must accurately reflect the read-to-update ratio.

## 7. Edge list

An edge list directly stores edge records. Each record may contain:

- Start vertex u.
- End vertex v.
- Weight w if the graph is weighted.
- Edge identifier if parallel edges need to be distinguished.

Example:

    edges:
        (0, 1, 5)
        (0, 3, 2)
        (2, 3, 7)

An edge list is convenient when the algorithm needs to iterate over all edges, such as sorting edges by weight or running certain minimum spanning tree algorithms.

### 7.1. Checking for an edge

If the list has no secondary index, checking (u,v) requires scanning at most M records:

    has_edge(u, v):
        for edge in edges:
            if edge.from == u and edge.to == v:
                return true
        return false

The worst-case bound is:

\[
O(M)
\]

For an undirected graph, both endpoint orders must be checked, or the pair (min(u,v), max(u,v)) must be normalized when stored.

### 7.2. Inserting an edge

If duplicate-edge detection is not needed and the list is a dynamic vector, appending a record to the end takes O(1) amortized time. A capacity expansion may copy O(M) elements, but the total cost over many appends amortizes to O(1) per append.

If the graph is simple and duplicate edges must be checked, the list must be scanned first. Then the total insertion time is O(M), even though the final append is only O(1) amortized.

### 7.3. Deleting an edge

Without an index, finding the edge to delete takes O(M). If the list order must be preserved, deleting an element in a vector also requires shifting trailing elements, which is also O(M).

If order does not need to be preserved and the position has been found, the element to delete can be replaced with the last element and the size decremented in O(1). Total cost remains O(M) due to the search step.

### 7.4. Updating weight

Find the edge to update in O(M), then modify the weight field in O(1). Total time is O(M) without an index.

### 7.5. Edge list with a secondary index

An edge list can be combined with a hash table mapping endpoint pairs or edge IDs to positions in the vector.

Then:

- Checking for an edge can be O(1) expected.
- Finding a position to update can be O(1) expected.
- Deleting via swap-delete can be O(1) after finding the position.
- Appending an edge can be O(1) amortized.

However, the index must be updated whenever an element moves. If the last element is swapped into the deleted slot, the position of the moved edge must be updated in the hash table. Skipping this step leaves the index pointing to the old position and creates a logic bug.

Additional memory is O(M) for the index. This is a trade-off between query speed and storage space.

## 8. Operation cost comparison table

The table below assumes a simple graph, existing vertices, an unsorted adjacency list with no secondary index, and a hash table under appropriate distribution assumptions.

| Representation | Checking edge u→v | Inserting new edge | Deleting edge | Memory |
|---|---:|---:|---:|---:|
| Adjacency matrix | O(1) | O(1) | O(1) | O(N²) |
| Unsorted adjacency list | O(deg(u)) | O(deg(u)) | O(deg(u)) directed; O(deg(u)+deg(v)) undirected | O(N+M) |
| Hashed adjacency set | O(1) expected | O(1) expected | O(1) expected | O(N+M), hash overhead |
| Sorted adjacency vector | O(log(deg(u)+1)) | O(deg(u)) | O(deg(u)) | O(N+M) |
| Edge list | O(M) | O(M) if duplicate check required; O(1) amortized if not | O(M) | O(N+M) |

The columns show the cost of one operation on a specified edge. For undirected graphs, adjacency list and adjacency set representations usually must update two lists or two sets. The number of updates doubles, which does not change the asymptotic order if each side has the same bound.

### 8.1. Why does the table not give a single answer?

Costs depend on conditions:

- Simple graph or multigraph.
- Whether duplicate edges must be rejected.
- Whether neighbor order must be preserved.
- Whether incoming edges are stored separately.
- Whether a secondary index exists.
- Whether reallocation cost is counted or only amortized cost.
- Whether weight updates must happen simultaneously at both ends.

A useful complexity table must state these assumptions explicitly.

## 9. Undirected graphs: two-sided updates

With an adjacency list or adjacency set, an undirected edge {u,v} is typically stored twice:

- v is in u's adjacency list.
- u is in v's adjacency list.

Therefore, inserting an edge requires updating both endpoints. Deleting an edge must also remove both copies.

### 9.1. Symmetry invariant

The key invariant is:

\[
v\in Adj[u]\iff u\in Adj[v]
\]

If one side exists while the other does not, the structure no longer accurately represents an undirected graph.

For an adjacency matrix, the corresponding invariant is:

\[
A[u][v]=A[v][u]
\]

### 9.2. Atomic updates

In environments with allocation failures or multiple threads, two updates may fail to succeed together. For example, adding v to u's list succeeds, but allocating a node for v's list fails.

Handling strategies:

- Pre-allocate both entries before attaching them to the structure.
- If the second-side update fails, roll back the first side.
- Use synchronization locks or transactions if multiple threads perform updates.
- Check invariants after critical operations in debug mode.

Asymptotic complexity does not automatically guarantee consistency. Operation design must specify whether intermediate states can be observed.

### 9.3. Updating vertex degrees

When inserting edge {u,v}:

\[
deg(u)\leftarrow deg(u)+1
\]

\[
deg(v)\leftarrow deg(v)+1
\]

When deleting an edge, decrement the degrees of both endpoints. If a separate degree array is maintained, both updates are O(1).

For a self-loop {u,u}, the degree convention typically counts a self-loop twice in an undirected graph. The convention must be agreed upon and handled separately so degrees are not updated incorrectly.

## 10. Directed graphs: outgoing and incoming lists

An adjacency list stores only outgoing neighbors of u:

\[
AdjOut[u]=\{v:(u,v)\in E\}
\]

Checking edge (u,v) only needs to search for v in AdjOut[u]. If listing incoming edges to u is needed, all outgoing lists may have to be scanned, costing O(N+M).

To support both query directions, one can additionally store:

\[
AdjIn[v]=\{u:(u,v)\in E\}
\]

When inserting edge (u,v), update AdjOut[u] and AdjIn[v]. When deleting, remove from both.

### 10.1. Cost of updating two indices

If both sides are unsorted lists, insertion can be O(1) without duplicate checking; deletion requires searching in both lists, costing O(outdeg(u)+indeg(v)).

If both are hash sets, insert/delete operations take O(1) expected time on each side.

If only AdjOut is stored, insertion and deletion update only one structure, but querying incoming edges or traversing predecessors becomes more expensive.

### 10.2. Choosing indices by query workload

Do not store both incoming and outgoing lists mechanically. Look at what the higher-level algorithms need:

- BFS/DFS traversal along outgoing edges: AdjOut is sufficient.
- Finding predecessors or algorithms on the reversed graph: AdjIn is useful.
- Both query types needed frequently: store both and accept double update cost.
- Nearly immutable data: a secondary index can be built after loading the graph.

## 11. Duplicate edges, self-loops, and multigraphs

The duplicate-edge policy changes insertion and deletion operations.

### 11.1. Simple graphs

In a simple graph, inserting an already-existing edge must have deterministic behavior: reject, return an unchanged status, or update weight according to a chosen rule.

If the representation does not inherently prevent duplicates, a check is needed before inserting. This is why O(1) list-head insertion can become O(deg(u)) when full simple-graph semantics are considered.

### 11.2. Multigraphs

In a multigraph, each insertion of a parallel edge can create a new record. If only a neighbor set is stored, that set is insufficient to distinguish the number of parallel edges. A list or multiset is needed, or a map from vertex pairs to lists of edge IDs.

Deleting an edge must specify which edge is deleted:

- Delete any edge between u and v.
- Delete an edge with a specific identifier.
- Delete all edges between u and v.

These operations have different costs. If there is a list of q parallel edges, deleting a specific edge requires finding the edge ID in that group; deleting all requires processing q records.

### 11.3. Self-loops

A self-loop is an edge from a vertex to itself. In a directed graph, it is (u,u). In an undirected graph, it may be stored once or according to a special convention, depending on the representation.

An adjacency matrix has one diagonal cell. An adjacency list needs to decide whether to add one entry or two entries. A self-loop in an undirected graph typically contributes two to the degree. Conventions must be stated explicitly so degree and edge-count updates remain consistent.

## 12. Updating edge weights and attributes

In a weighted graph, an edge typically stores a triple (u,v,w). Edge checking and searching operations still rely on the two endpoints, while weight updating modifies w.

### 12.1. Weight matrix

If using a matrix W and a present matrix, checking an edge reads present[u][v], while updating weight writes W[u][v]. Each operation is O(1).

If using a sentinel for "no edge", one must ensure the sentinel cannot be a valid weight. If weights can be negative or 0, choosing an arbitrary sentinel value can cause data loss.

### 12.2. Adjacency list

With an unsorted list, finding the right neighbor takes O(deg(u)); then updating the weight is O(1). With a sorted vector, binary search takes O(log(deg(u)+1)) and modifying the weight takes O(1). With a hash map mapping v to w, updating can be O(1) expected.

### 12.3. Multiple attributes

If an edge contains timestamps, capacity, labels, status, or many other fields, the cost of locating the edge does not change, but the cost of copying and writing the record can depend on the attribute size.

The RAM model usually assumes records have fixed size. If the payload is large or stored out of memory, payload read/write and I/O costs must be added.

## 13. Example of calculating cost by vertex degree

Suppose an undirected graph has N = 6 vertices and M = 5 edges:

\[
E=\{\{0,1\},\{0,2\},\{0,3\},\{2,4\},\{2,5\}\}
\]

Vertex degrees:

| Vertex | Neighbors | Degree |
|---:|---|---:|
| 0 | 1, 2, 3 | 3 |
| 1 | 0 | 1 |
| 2 | 0, 4, 5 | 3 |
| 3 | 0 | 1 |
| 4 | 2 | 1 |
| 5 | 2 | 1 |

### 13.1. Checking edge (0,3)

- Adjacency matrix: read A[0][3], O(1).
- Unsorted adjacency list: scan at most 3 neighbors, O(deg(0)).
- Hashed adjacency set: O(1) expected.
- Sorted adjacency vector: O(log(3+1)).
- Edge list: scan at most 5 edges, O(M).

### 13.2. Deleting edge {0,3}

- Adjacency matrix: set A[0][3] and A[3][0] to 0, O(1).
- Adjacency list: find 3 in list 0 and find 0 in list 3; cost O(deg(0)+deg(3)).
- Hashed adjacency set: delete two keys in two sets, O(1) expected.
- Adjacency vector: search and shift elements in two vectors; bound O(deg(0)+deg(3)).
- Edge list: find the edge among M records then delete; O(M) without an index.

After deletion, the degrees of 0 and 3 each decrease by one; the edge count decreases by one. This metadata must be updated in the same operation.

### 13.3. Inserting edge {1,4}

If the graph is simple:

- Adjacency matrix: check two symmetric cells, then write two cells, O(1).
- Adjacency list: check the lists of 1 and 4 then insert two entries; O(deg(1)+deg(4)).
- Hash set: lookup and insert on both sides, O(1) expected.
- Adjacency vector: find position and insert into both vectors, O(deg(1)+deg(4)) due to shifting.
- Edge list: check the entire list to avoid duplicates, O(M), then append in O(1) amortized.

If parallel edges are allowed, the duplicate check can be skipped; the costs of the adjacency list and edge list decrease accordingly.

## 14. Graph density and choosing a representation

The density of a simple undirected graph can be measured by the ratio of the number of edges to the maximum possible number of edges:

\[
\rho=\frac{2M}{N(N-1)}
\]

for N greater than 1. For a simple directed graph without self-loops, the maximum number of edges is N(N-1), so:

\[
\rho=\frac{M}{N(N-1)}
\]

Density does not strictly dictate the representation, but it is an important signal.

### 14.1. Sparse graphs

Sparse graphs have M much smaller than N². Adjacency lists, adjacency sets, or edge lists usually save more memory than a matrix.

For example, a graph with millions of vertices where each vertex has only a few neighbors may not fit an N × N matrix.

### 14.2. Dense graphs

If M is on the same order as N², an adjacency matrix may be suitable. A matrix provides O(1) edge checks and allows traversing all neighbors of a vertex by scanning a row in O(N).

An adjacency list can also store many edges, yet neighbor traversal remains O(deg(u)); when degrees are close to N, the two approaches can have the same asymptotic time order while differing in cache behavior and overhead.

### 14.3. Frequently changing graphs

If edges are inserted and deleted continuously, the structure needs to support fast updates. Hashed adjacency sets are often attractive when fast pair-based lookups and updates are needed. Matrices also update quickly, though they carry high memory cost and expanding the vertex set is harder.

If the graph is mostly immutable after loading, sorted adjacency vectors can provide fast queries, deterministic order, and compact memory layout.

## 15. Time bounds by operation and structure

Let \(d_u=deg(u)\) for an undirected graph, or \(d_u=outdeg(u)\) for the outgoing list of a directed graph.

| Structure | Edge check | Insert, no duplicate check | Insert, with duplicate check | Delete |
|---|---:|---:|---:|---:|
| Adjacency matrix | O(1) | O(1) | O(1) | O(1) |
| Linked list | O(d_u) | O(1) | O(d_u) | O(d_u) |
| Hash set | O(1) expected | O(1) expected | O(1) expected | O(1) expected |
| Unsorted vector | O(d_u) | O(1) amortized at end | O(d_u) | O(d_u), or O(1) once position is known with swap-delete |
| Sorted vector | O(log(d_u+1)) | O(d_u) | O(d_u) | O(d_u) |
| Edge list | O(M) | O(1) amortized | O(M) | O(M), or O(1) once indexed |

This table focuses on one endpoint's list of a directed edge. For an undirected edge stored on both sides, the costs of both endpoints must be added. For an edge list, a scan can stop early if found, but the worst-case bound remains O(M).

### 15.1. Unsorted vector and swap-delete

An unsorted vector can delete an element at position i by:

1. Overwriting element i with the last element.
2. Decrementing the vector size.

Once i is known, the operation is O(1). However, without an index, finding i is still O(d_u). If a hash table maps neighbors to positions, lookup can be O(1) expected; however, each swap must update the index of the moved element.

### 15.2. Amortized cost when a vector grows

Dynamic vectors usually grow capacity exponentially. A normal append is O(1); an append requiring expansion may copy O(d) elements. Over many appends, the total number of elements copied can be bounded by a constant times the total number of insertions.

Therefore, append has O(1) amortized cost. However, this conclusion applies only to appending at the end of the vector; inserting in the middle of a sorted vector still requires shifting elements.

## 16. Detailed memory cost

Memory complexity is usually described in terms of the number of vertices and edges, but actual constant factors depend on the representation.

| Representation | Main cells or entries | Asymptotic memory |
|---|---|---:|
| Adjacency matrix | N × N cells | Θ(N²) |
| Directed adjacency list | N lists, M edge entries | Θ(N+M) |
| Undirected adjacency list | N lists, 2M edge entries | Θ(N+M) |
| Hashed adjacency set | N sets, roughly M or 2M entries | Θ(N+M), higher overhead |
| Edge list | M edge records and N vertex metadata if needed | Θ(N+M) |
| Edge list + hash index | M records, O(M) index | Θ(N+M) |

### 16.1. Spare memory capacity

Hash tables usually keep capacity larger than the current number of elements to maintain the load factor. Vectors may also have capacity larger than size.

Therefore, O(N+M) does not tell the exact byte count. When RAM limits matter, one must measure actual allocated memory, including:

- Pointers and metadata.
- Bucket capacity.
- Empty space from capacity.
- Allocator overhead and alignment.
- Secondary indices.
- Weight or payload records.

### 16.2. Isolated vertices

An adjacency list usually has one container per vertex, including vertices with no edges. Thus the N term is still needed when M = 0.

A matrix still requires N² cells. An edge list may just have an empty array if vertex metadata is not needed, yet other algorithms still need to know the vertex set and vertex labels.

## 17. Maintaining invariants during updates

A correct representation must satisfy the following invariants.

### 17.1. Edge count

If edge_count is stored separately:

- Increment only when edge insertion actually succeeds.
- Decrement only when the deleted edge actually existed.
- Do not increment when insertion is rejected due to a duplicate edge.
- For an undirected edge stored as two copies, edge_count still increments by one, not two.

### 17.2. Vertex degree

Undirected graph:

- Insert {u,v}: increment degree of u and v.
- Delete {u,v}: decrement degree of u and v.
- Self-loop: apply the model's degree convention.

Directed graph:

- Insert (u,v): increment outdeg(u), increment indeg(v).
- Delete (u,v): decrement outdeg(u), decrement indeg(v).

### 17.3. Symmetry and secondary indices

- An undirected matrix must be symmetric.
- An undirected adjacency list must have two copies.
- An undirected adjacency set must contain both directions.
- An edge index must point to the right record after deletion or movement.
- Weights of the two copies of an undirected edge must match.

An update operation should be considered complete only when all related structures have been updated consistently.

## 18. Implementing update operations by contract

A clear interface helps different representations share the same semantics. For example, add_edge can return one of the following statuses:

- ADDED: the new edge was added.
- ALREADY_EXISTS: the edge already existed, no change.
- INVALID_VERTEX: an endpoint is invalid.
- REJECTED: the operation violates graph rules.

General pseudocode:

    add_edge(u, v, weight):
        if u or v is not a valid vertex:
            return INVALID_VERTEX

        if graph is simple and has_edge(u, v):
            return ALREADY_EXISTS

        update the selected representation
        update degree metadata
        update edge_count
        return ADDED

Deleting an edge:

    remove_edge(u, v):
        if u or v is not a valid vertex:
            return INVALID_VERTEX

        if not has_edge(u, v):
            return NOT_FOUND

        remove edge from every required index or endpoint list
        update degree metadata
        update edge_count
        return REMOVED

In practice, the order of operations may need adjustment to avoid inconsistent intermediate states. For example, allocate new nodes before modifying old links, or record necessary information to roll back if a step fails.

### 18.1. Updating weight

If the edge already exists:

    set_weight(u, v, new_weight):
        locate edge (u, v)
        if edge does not exist:
            return NOT_FOUND

        update stored weight
        if undirected:
            update mirrored record
        return UPDATED

If a simple graph has a rule where add_edge updates the weight when the edge exists, clear naming and contract are needed. An "add" operation should not sometimes create an edge and sometimes silently overwrite a weight without notice.

## 19. Batch updates and graph construction

If M edges must be added from a file or data stream, the graph can be built in batches instead of calling individual update operations suboptimally.

### 19.1. Loading a matrix

Requires initializing N² cells, then reading M edges and setting the corresponding cells. Time is typically O(N²+M). If N is large and the graph is sparse, matrix initialization is already a major cost.

### 19.2. Loading an adjacency list

Initialize N lists, then insert each edge. If duplicate edges are allowed or the input is guaranteed duplicate-free, prepending to the list can be O(1) per side, totaling O(N+M).

If duplicates must be eliminated by linear search in the existing list, the total cost depends on vertex degrees and can increase substantially. A temporary hash table or sorting edge pairs can be used to deduplicate in batch.

### 19.3. Sorting edges by endpoints

One strategy is:

1. Read edges into a vector.
2. Normalize endpoint pairs if the graph is undirected.
3. Sort by (u,v).
4. Deduplicate or merge duplicate edges according to policy.
5. Build contiguous neighbor ranges.

The sorting step is typically O(M log M) by comparison. After sorting, a sorted adjacency vector can be built in O(N+M) if a suitable grouping method is used.

This illustrates that single updates and batch construction can have different optimal strategies.

## 20. Cache effects and I/O cost

Two structures with the same asymptotic complexity can differ significantly in actual runtime.

### 20.1. Contiguous access

Adjacency vectors and edge lists store elements contiguously or nearly contiguously. Traversing them typically uses cache well, reducing scattered memory accesses.

Linked lists may have to follow pointers to many different memory regions. Each step depends on the address from the previous step, making sequential access difficult to leverage.

### 20.2. Matrices and locality

A matrix can have good locality when scanning a row or a block. However, random edge checks may access distant locations. Total N² memory can cause the working set to exceed cache and RAM.

### 20.3. Hash tables

Hash tables reduce expected search steps, yet may access non-contiguous buckets and memory regions. For small graphs or low degrees, hashing cost and cache misses can make them slower than linear vectors despite better asymptotic bounds.

### 20.4. Graphs larger than RAM

If a graph does not fit entirely in RAM, I/O cost can dominate. An O(1) edge check in the RAM model is not necessarily a single simple disk read if the matrix or hash table resides in external memory.

Considerations include:

- Number of blocks that must be read to locate an edge.
- How data is ordered by vertex.
- Ability to batch multiple queries into one block.
- Random versus sequential updates.
- Cost of rewriting indices after updates.

When a graph is larger than RAM, a structure optimal in the RAM model may no longer be optimal for I/O.

## 21. Examples of selection by application type

### 21.1. Road networks

Vertices are intersections, edges are road segments. The graph is usually sparse relative to the possible pairs of intersections. Weighted adjacency lists are typically suitable for traversing roads leaving an intersection.

If data is loaded in batches and rarely changes, contiguous adjacency vectors can be effective. If the system needs to update road closures/openings frequently and query edges continuously, hashed adjacency sets or secondary indices can be useful.

### 21.2. Social networks

Vertices are accounts, edges are relationships. The graph can be very large and sparse, yet some vertices have extremely high degrees.

Adjacency lists save overall memory. Hash sets support fast expected relationship checks, though hash tables for low-degree vertices can incur overhead. A hybrid structure can use small vectors for low-degree vertices and hash tables for high-degree vertices.

### 21.3. Small grids or dense graphs

If the number of vertices is moderate and most pairs of vertices have edges, an adjacency matrix provides O(1) edge checks, a simple structure, and can take advantage of array access.

### 21.4. Algorithms processing all edges

If the application frequently sorts edges by weight or scans all edges, an edge list can be the primary representation. If fast edge lookup is also needed simultaneously, add a secondary index keyed by endpoint pairs.

### 21.5. Graphs with frequent updates and few neighbor-traversal queries

Hashed adjacency sets can be suitable because edge insertion, deletion, and lookup have constant expected time. If the application mainly traverses all neighbors in sorted order, adjacency vectors can be more convenient.

## 22. Common analysis mistakes

1. **Saying inserting an edge into an adjacency list is always O(1).** Only true when duplicate checking is not required or an appropriate index exists.
2. **Ignoring the second endpoint of an undirected edge.** An adjacency list must update both sides.
3. **Confusing the number of edge copies with the number of edges in the graph.** An undirected edge usually has two entries in lists yet is only one logical edge.
4. **Writing O(1) for a hash table without stating expected.** The worst-case bound can degrade under collisions.
5. **Assuming a sorted vector inserts in O(log d).** Finding the position is O(log d), but shifting elements can be O(d).
6. **Assuming deleting from a linked list is always O(1).** The node—and usually its predecessor—must be located.
7. **Forgetting the cost of duplicate-edge checking.** Simple-graph semantics can make insertion more expensive.
8. **Using a matrix for a very sparse graph without accounting for N² cells.** Memory can far exceed the actual number of edges.
9. **Not distinguishing edge insertion from vertex insertion.** Expanding a matrix when adding a vertex can cost Θ(N²).
10. **Deleting only one side of an undirected edge.** This breaks the symmetry invariant.
11. **Not updating degrees and edge_count.** Stale metadata causes subsequent algorithms to produce wrong results.
12. **Using weight 0 as a no-edge marker when 0 is valid.** A safe sentinel or separate presence flag is needed.
13. **Not defining a parallel-edge policy.** A single neighbor set cannot represent multiple edges between the same vertex pair.
14. **Not maintaining the index after swap-delete.** The mapping table may point to the wrong record.
15. **Ignoring rehashing or vector resizing costs.** One-off cost and amortized cost must be distinguished.
16. **Relying solely on big-O notation to choose a structure.** Cache, allocation, locality, and I/O can determine real-world performance.

## 23. Self-check exercises

### Exercise 1: Adjacency matrix

A graph has 2,000 vertices. How many cells does an unweighted adjacency matrix require?

**Answer:**

The matrix has \(N^2=2,000^2=4,000,000\) cells. The number of edges does not change the number of allocated cells.

### Exercise 2: Undirected adjacency list

An undirected graph has M = 12,000 edges. If each edge is stored in the adjacency lists of both endpoints, how many edge entries are there?

**Answer:**

There are \(2M=24,000\) neighbor entries, not counting the N list heads and metadata.

### Exercise 3: Checking via adjacency list

Vertex u has 80 neighbors. What is the worst-case bound to check whether v is adjacent to u using an unsorted list?

**Answer:**

At most 80 entries must be scanned, so it is O(deg(u)) = O(80), which is O(deg(u)) in terms of the input variable.

### Exercise 4: Edge insertion with duplicate check

Why can inserting an edge at the head of a linked list be O(deg(u)) instead of O(1)?

**Answer:**

Prepending to the list is O(1), but if the graph is simple, we must check whether v is already in u's list. The linear check takes O(deg(u)), and that cost dominates the overall operation.

### Exercise 5: Undirected graph with hash sets

What needs to be updated when inserting edge {u,v} using two hashed adjacency sets, and what is the expected time?

**Answer:**

Insert v into u's set and u into v's set. Each operation takes O(1) expected time, so the total expected time is O(1), provided both-side updates succeed and preserve the symmetry invariant.

### Exercise 6: Sorted adjacency vector

A vertex has d = 1,024 neighbors. What is the bound for finding a neighbor using binary search? What is the bound for inserting into the middle of the vector?

**Answer:**

Searching is O(log d), approximately 10 comparison steps. Insertion may have to shift up to O(d) elements, so it is O(d).

### Exercise 7: Edge list

An edge list has M = 50,000 records and no index. What is the worst-case bound to check for an edge?

**Answer:**

At most 50,000 records must be scanned, so it is O(M).

### Exercise 8: Degree updates

In an undirected graph, how does inserting a new edge {u,v} with u different from v change the degrees of the two vertices?

**Answer:**

Increment deg(u) and deg(v) by one each. The logical edge count increases by one.

### Exercise 9: Directed graph

If only outgoing edge lists are stored, what is the simple bound to find all vertices with incoming edges to v?

**Answer:**

All N lists and M edge entries may have to be scanned, so O(N+M). Additionally storing incoming edge lists enables queries in terms of indeg(v).

### Exercise 10: Hash tables and worst-case bounds

A hashed adjacency set has O(1) expected edge-check time. Can one claim the worst-case bound is always O(1)?

**Answer:**

No. Severe collisions can make lookup depend on the number of entries in the set, such as O(deg(u)) under simple collision handling. O(1) is an expected bound under suitable assumptions.

### Exercise 11: Matrices and sparse graphs

Why can an adjacency matrix waste memory when N is large but M is very small?

**Answer:**

A matrix always allocates N² cells, even for pairs without edges. An adjacency list stores only N list heads and a number of edge entries proportional to M, so it typically needs O(N+M) memory.

### Exercise 12: Secondary index and swap-delete

An edge at position i in a vector is deleted by moving the last element into i. Why must the hash table mapping edges to positions be updated?

**Answer:**

The last element has moved to position i, so its old index is no longer valid. Without updating it, a subsequent query or deletion may access the wrong element.

## 24. Procedure for choosing a representation and analyzing operations

When designing a dynamic graph, follow these steps:

1. Determine whether the graph is directed or undirected.
2. Determine whether self-loops or parallel edges are allowed.
3. Record the number of vertices N, number of edges M, and vertex degree distribution.
4. List frequent operations: check, insert, delete, weight update, or iterate over all edges.
5. Determine whether predecessor and successor queries are needed.
6. Choose a matrix if the graph is sufficiently dense or O(1) edge lookup is a priority and memory allows.
7. Choose an adjacency list if the graph is sparse and neighbor traversal is needed.
8. Choose hashed adjacency sets if fast expected edge updates and lookups are needed.
9. Choose sorted adjacency vectors if queries are frequent, updates are rare, and deterministic order is needed.
10. Choose an edge list if all edges are processed together frequently; add an index if lookups by vertex pair are needed.
11. Separately account for the cost of duplicate checking before inserting an edge.
12. For undirected graphs, add the cost of updating both endpoints.
13. For directed graphs, decide whether both outgoing and incoming lists need to be stored.
14. Maintain edge_count, vertex degrees, weights, and secondary indices consistently.
15. Evaluate resizing, rehashing, and shifting costs in amortized terms where appropriate.
16. Measure memory, cache misses, update time, and query time on data close to the real application.

## 25. Conclusion on edge insertion, deletion, and lookup costs

Edge update cost depends on how the graph is stored. An adjacency matrix provides O(1) edge lookup, insertion, and deletion, at the cost of O(N²) memory and potentially large vertex-set expansion cost. An adjacency list saves memory at O(N+M), but finding or deleting a neighbor generally depends on vertex degree. Hashed adjacency sets support O(1) expected lookup, insertion, and deletion; sorted vectors provide O(log d) search while insertion and deletion can be O(d); edge lists are convenient for iterating over all edges, though finding a single edge is generally O(M) without an index.

Analysis must account for operation semantics. Prepending to a list can be O(1), yet inserting into a simple graph requires duplicate checking. Undirected edges are typically stored at both ends, so both sides must be updated and the symmetry invariant preserved. Directed graphs may require both outgoing and incoming lists. Weights, parallel edges, self-loops, and secondary indices also affect how updates work.

When choosing, combine graph density, degree distribution, query-to-update ratio, memory, cache, and I/O. Asymptotic notation describes growth trends in terms of N, M, and vertex degrees; empirical measurement reveals allocation and memory access costs in real environments. A good representation is one that meets the application's key operations at an appropriate total cost.

