# Reverse Edge Representation and Incoming Vertices for Directed Graphs

In a directed graph, edge \(u \to v\) indicates that we can move from u to v. The standard adjacency list of u stores vertices **leaving** u. Yet many problems need to know which vertices have edges **entering** v: predecessor vertices, sources sending to v, or vertices that can step directly into v.

We can additionally store an **incoming adjacency list**. For each vertex v, this structure stores every u such that \(u \to v\) is an edge. This is precisely the adjacency list of v in the **transpose/reverse graph**. This representation enables traversing dependency relationships backward, finding all vertices that can reach a target, running algorithms on the transpose graph, and processing directed graphs efficiently.

This lesson uses the convention that edge \(u \to v\) goes from u to v. We will distinguish out-neighbors from in-neighbors, construct the transpose graph, compare adjacency lists with matrices and CSR/CSC, analyze storage and update costs, and implement it in Python.

After this lesson, you will be able to:

1. Distinguish outgoing neighbors, incoming neighbors, out-degree, and in-degree.
2. Construct an incoming adjacency list from an edge list or outgoing adjacency list.
3. Explain the relationship between the original graph G and the transpose graph \(G^R\).
4. Choose among one-way storage, two-way storage, adjacency matrix, or CSR/CSC.
5. Analyze memory costs and operations for querying predecessor vertices.
6. Apply reverse traversal to reachability, paths to a target, and Kosaraju's algorithm.
7. Implement a directed graph supporting both outgoing and incoming edge queries.

## 1. Outgoing Edges and Incoming Edges

A directed graph is represented by:

\[
G=(V,E)
\]

where V is the vertex set and E is the set of ordered edges. An edge \((u,v)\) represents direction \(u \to v\); in other words, u is the source and v is the target of the edge.

For a vertex v, define:

- **Out-neighbors** \(N^+(v)\): vertices w such that \(v \to w\).
- **In-neighbors** \(N^-(v)\): vertices u such that \(u \to v\).
- **Out-degree** \(deg^+(v)\): number of edges leaving v.
- **In-degree** \(deg^-(v)\): number of edges entering v.

Example:

~~~text
       A ─────▶ B ─────▶ D
       │        ▲
       ▼        │
       C ───────┘
       │
       └──────────────▶ D
~~~

The edges are:

\[
E=\{A\to B,\ A\to C,\ C\to B,\ B\to D,\ C\to D\}.
\]

For vertex B:

- Out-neighbors: \(N^+(B)=\{D\}\).
- In-neighbors: \(N^-(B)=\{A,C\}\).
- Out-degree: \(deg^+(B)=1\).
- In-degree: \(deg^-(B)=2\).

The outgoing adjacency list answers "Where does B go?". The incoming adjacency list answers "Which vertices go to B?".

### Two Equal Degree Sums

Each edge has exactly one source end and one target end. Therefore, summing out-degree over all vertices counts each edge exactly once; the same holds for in-degree:

\[
\sum_{v\in V}deg^+(v)=|E|
\]

\[
\sum_{v\in V}deg^-(v)=|E|.
\]

Hence:

\[
\sum_{v\in V}deg^+(v)=\sum_{v\in V}deg^-(v)=|E|.
\]

This is a useful sanity check when constructing bidirectional adjacency.

## 2. Outgoing Adjacency List

The most common representation for sparse graphs is the outgoing adjacency list. Each vertex u stores the list of vertices v to which u has edges:

~~~text
A: [B, C]
B: [D]
C: [B, D]
D: []
~~~

In Python, you can use list-of-lists or dictionary-of-lists. If vertices are numbered consecutively from 0 to V−1, list-of-lists is typically compact and fast.

With an outgoing adjacency list:

- List vertices u goes to: O(\(deg^+(u)\)).
- Iterate all edges: O(V+E).
- Check if edge u→v exists by scanning u's list: O(\(deg^+(u)\)).
- BFS/DFS from a vertex: O(V+E) when traversing the reachable portion of the graph.

However, if you need to list all vertices entering v, having only out-adjacency forces scanning all edges to find those with target v, costing O(V+E). An incoming adjacency list solves this query directly.

## 3. Incoming Adjacency List

An incoming adjacency list stores edges indexed by **target**. For each edge \(u \to v\), add u to v's incoming list:

~~~text
Outgoing adjacency:       Incoming adjacency:

A: [B, C]                 A: []
B: [D]                    B: [A, C]
C: [B, D]                 C: [A]
D: []                     D: [B, C]
~~~

Reading the incoming column:

- Vertices entering A: none.
- Vertices entering B: A and C.
- Vertices entering C: A.
- Vertices entering D: B and C.

With incoming adjacency:

- List vertices entering v: O(\(deg^-(v)\)).
- Iterate all edges in reverse: O(V+E).
- Reverse BFS/DFS from a target: O(V+E) across the visited portion of the graph.
- Without incoming adjacency, a query for all direct predecessors can require an O(V+E) scan.

### How to Construct

Given out-adjacency, iterate each edge u→v and append u to `incoming[v]`:

~~~text
for each vertex u:
    for each v in outgoing[u]:
        incoming[v].append(u)
~~~

Construction time is O(V+E); extra memory is O(V+E), with O(V) for the initial empty lists and O(E) for edge entries.

### Be Careful with Edge Direction

For edge \(u \to v\):

- `outgoing[u]` contains v.
- `incoming[v]` contains u.

Do not add v to `incoming[u]`; that still indexes by source rather than reversing direction.

## 4. Transpose Graph

The transpose (reverse) graph of G, denoted \(G^R\) or \(G^T\), keeps the same vertex set and reverses the direction of every edge:

\[
G^R=(V,E^R),\qquad
E^R=\{(v,u)\mid (u,v)\in E\}.
\]

An edge \(u \to v\) in G becomes \(v \to u\) in \(G^R\).

Therefore:

\[
N^+_{G^R}(v)=N^-_G(v)
\]

and:

\[
deg^+_{G^R}(v)=deg^-_G(v).
\]

In other words, **the outgoing adjacency of the transpose graph is the incoming adjacency of the original graph**.

Example:

~~~text
Original graph G:          Transpose graph G^R:

A ─────▶ B                 A ◀───── B
│         ▲                ▲         │
▼         │                │         ▼
C ────────┘                C ◀───────┘
~~~

With original edges A→B, A→C, and C→B, the transpose graph has B→A, C→A, and B→C.

### Reversing Edges Does Not Change Vertex Names

Transposing only flips edge directions. It does not alter vertex IDs, labels, coordinates, or attributes. If edges have weights or metadata, reversed edges usually retain the same weights and metadata, unless the problem model defines a different transformation.

### Undirected Graphs

In undirected graphs, each edge is often represented as two symmetric arcs u→v and v→u in adjacency lists. Reversing directions does not change the graph; incoming and outgoing neighbors of any vertex coincide under this model.

## 5. Storing Both Directions in One Structure

If an application frequently asks both "where does it go?" and "who comes here?", we can maintain simultaneously:

- `outgoing[u]`: vertices v such that u→v.
- `incoming[v]`: vertices u such that u→v.

Each edge is stored twice across two lists. This trades memory for fast queries in both directions.

~~~text
             edge u → v
                  │
          ┌───────┴────────┐
          ▼                ▼
 outgoing[u]          incoming[v]
   add v                add u
~~~

### Invariants When Storing Both Directions

For every edge u→v:

1. v appears once in `outgoing[u]` (if simple graph).
2. u appears once in `incoming[v]` (if simple graph).
3. Total entries across all `outgoing` equal E.
4. Total entries across all `incoming` equal E.
5. Both total out-degree and total in-degree equal E.

When adding or removing an edge, both lists must be updated. Updating only one direction leaves the structure inconsistent.

### Simple Graphs and Multigraphs

In a **simple graph**, at most one edge exists for any ordered pair `(u,v)`. Sets can be used to prevent duplicates.

In a **multigraph**, multiple parallel edges can run from u to v. Each edge or its corresponding edge ID must be stored in both `outgoing` and `incoming`. Do not switch arbitrarily to sets when edge counts, weights, or individual edge identities must be preserved.

For a self-loop u→u, vertex u appears in both `outgoing[u]` and `incoming[u]`. In a simple graph, each list holds one entry; in a multigraph with multiple self-loops, entry counts reflect those edge counts.

## 6. Adjacency Matrix and Matrix Transpose

For adjacency matrix A under the row-source, column-target convention:

\[
A[u][v]=
\begin{cases}
1 & \text{if edge }u\to v \text{ exists}\\
0 & \text{if no edge exists}
\end{cases}
\]

Then:

- Row u represents edges leaving u.
- Column v represents edges entering v.
- The transpose graph's matrix is the matrix transpose:

\[
A^R[v][u]=A[u][v],\qquad A^R=A^\mathsf{T}.
\]

Example:

~~~text
Vertex order: A B C D

Matrix A (row = source, column = target):
    A B C D
A [ 0 1 1 0 ]
B [ 0 0 0 1 ]
C [ 0 1 0 1 ]
D [ 0 0 0 0 ]

Transpose matrix A^T:
    A B C D
A [ 0 0 0 0 ]
B [ 1 0 1 0 ]
C [ 1 0 0 0 ]
D [ 0 1 1 0 ]
~~~

Matrix transposition turns columns of A into rows of \(A^\mathsf{T}\), so row v in \(A^\mathsf{T}\) gives the vertices entering v in G.

### Matrix Costs

- Space: O(V²), even when the graph is very sparse.
- Check edge u→v: O(1).
- List out-neighbors of u: O(V) by scanning the row.
- List in-neighbors of v: O(V) by scanning the column.
- Build transpose matrix: O(V²) time and O(V²) space if creating a copy.

Matrices are convenient for dense graphs or when edge checks are very frequent. For sparse graphs, adjacency lists are usually more economical.

## 7. Edge List and CSR/CSC

### Edge List

An edge list stores every edge as a pair `(u,v)`, optionally with weight:

~~~text
[(A, B), (A, C), (B, D), (C, B), (C, D)]
~~~

Edge lists are compact, easy to read/write, and convenient for algorithms iterating over all edges. However, finding all edges entering vertex v typically scans all E edges: O(E).

Incoming adjacency can be built in a single pass from an edge list in O(V+E).

### CSR: Compressed Sparse Row

CSR stores adjacency rows contiguously in arrays:

- `row_ptr`: starting positions of each vertex's list.
- `col_idx`: outgoing adjacent vertices.
- `values` (optional): edge weights or attributes.

CSR fits outgoing adjacency when fast outgoing-edge scans are needed. For efficient incoming adjacency access, the corresponding structure is **CSC (Compressed Sparse Column)**, where each column stores sources entering that vertex.

For adjacency matrix A:

- CSR of A stores rows, i.e., outgoing neighbors.
- CSC of A stores columns, i.e., incoming neighbors.
- CSR of \(A^\mathsf{T}\) has the same data layout as CSC of A (possibly differing in sorting/metadata details).

### General Cost Summary

With V vertices and E edges:

| Representation | Space | List outgoing of u | List incoming of v |
| --- | --- | --- | --- |
| Out-adjacency list | O(V+E) | O(deg⁺(u)) | O(V+E) via full-graph scan |
| Incoming list | O(V+E) | O(V+E) via full-graph scan | O(deg⁻(v)) |
| Store both lists | O(V+E) with ~2E edge entries | O(deg⁺(u)) | O(deg⁻(v)) |
| Adjacency matrix | O(V²) | O(V) | O(V) |
| Edge list | O(V+E) | O(E) filtering by source | O(E) filtering by target |
| CSR of A | O(V+E) | O(deg⁺(u)) | Not direct; requires scan/transpose |
| CSC of A | O(V+E) | Not direct; requires scan/transpose | O(deg⁻(v)) |

Upper bounds assume lists/CSR/CSC are already built and omit sorting costs if specific neighbor order is required.

## 8. Building a Reverse Graph from an Edge List

This is the simplest and most common method. For each edge u→v, add v to `outgoing[u]` and u to `incoming[v]`.

~~~python
def build_directed_graph(vertex_count, edges):
    outgoing = [[] for _ in range(vertex_count)]
    incoming = [[] for _ in range(vertex_count)]

    for source, target in edges:
        if not (0 <= source < vertex_count):
            raise ValueError("source out of vertex range")
        if not (0 <= target < vertex_count):
            raise ValueError("target out of vertex range")

        outgoing[source].append(target)
        incoming[target].append(source)

    return outgoing, incoming


edges = [
    (0, 1),  # A -> B
    (0, 2),  # A -> C
    (1, 3),  # B -> D
    (2, 1),  # C -> B
    (2, 3),  # C -> D
]

outgoing, incoming = build_directed_graph(4, edges)

assert outgoing[0] == [1, 2]
assert incoming[1] == [0, 2]
assert outgoing[3] == []
assert incoming[3] == [1, 2]
~~~

Each edge is processed once, so time is O(V+E) including initializing V lists. The two structures hold 2E edge reference entries in total.

### Building Only the Reverse Graph

If only the transpose graph is needed, you do not need to keep both `out` and `in` simultaneously:

~~~python
def reverse_graph(vertex_count, outgoing):
    reversed_outgoing = [[] for _ in range(vertex_count)]

    for source, neighbors in enumerate(outgoing):
        for target in neighbors:
            reversed_outgoing[target].append(source)

    return reversed_outgoing
~~~

The result `reversed_outgoing[v]` is the incoming neighbors of v in the original graph. Time is O(V+E), space O(V+E) for the transpose graph.

## 9. Reverse Traversal from a Target

A direct application of incoming adjacency is finding every vertex that can reach a target t. Instead of starting from every vertex and searching for t, start at t and traverse incoming edges backward.

If t has incoming neighbors A and C, we can step backward from t to A and C. Continuing to expand incoming neighbors of those vertices discovers all ancestors with paths to t in the original graph.

~~~text
Original graph:

A ─────▶ B ─────▶ T
│                 ▲
└─────▶ C ────────┘

Reverse traversal starting from T:

T ─────▶ B ─────▶ A
│
└──────▶ C ─────▶ A

Discovered vertices: T, B, C, A
~~~

BFS example on incoming adjacency:

~~~python
from collections import deque


def vertices_that_can_reach(target, incoming):
    visited = {target}
    queue = deque([target])

    while queue:
        vertex = queue.popleft()
        for predecessor in incoming[vertex]:
            if predecessor not in visited:
                visited.add(predecessor)
                queue.append(predecessor)

    return visited
~~~

Each vertex is enqueued at most once and each edge entering a visited vertex is examined at most once. Complexity is O(V+E) time and O(V) auxiliary space.

### Reverse Traversal Does Not Mean Forward Paths Are Reversed Results

If BFS from t on incoming adjacency discovers u, that means a path from u to t exists in the original graph. The traversal order and parent pointers in reverse BFS describe a path from t to u along reversed edges; to output the forward path from u to t, reverse the vertex sequence or store/interpret predecessors accordingly.

## 10. Applications in Algorithms

### Finding All Vertices That Can Reach a Target

Running DFS/BFS from the target on the reverse graph finds vertices that have paths to the target in the original graph. This is useful for control-flow analysis, service dependencies, and reachability to terminal states.

### Shortest Paths to a Single Target

For a graph with non-negative weights, to compute distances from all vertices to target t:

1. Reverse all edges while preserving weights.
2. Run Dijkstra from t on the transpose graph.
3. The distance from t to u in the transpose graph equals the distance from u to t in the original graph.

Do not negate weights. Flip edge directions while keeping each edge's original weight; Dijkstra still requires non-negative weights.

### Kosaraju's Algorithm for Strongly Connected Components

Kosaraju's algorithm uses both G and \(G^R\):

1. DFS on G to record finishing order.
2. Reverse edges or use incoming adjacency to traverse \(G^R\).
3. Process vertices in decreasing finishing order; each DFS in the transpose graph discovers one strongly connected component.

Incoming adjacency supports the second step without building a separate copy if the structure already stores both directions.

### Kahn's Topological Sort and In-Degree

Kahn's algorithm begins with vertices of in-degree 0. When removing vertex u, we iterate `outgoing[u]` to decrement in-degree of target vertices. Here we need to store or compute in-degree; incoming adjacency is also useful if querying direct dependencies feeding into a vertex.

### Dependency Analysis

In a task graph, edge u→v may mean v depends on u. When asking "which tasks feed data into v?", incoming adjacency answers directly. When finding tasks potentially impacted by u, outgoing adjacency is better suited.

## 11. Dynamic Updates: Adding and Removing Edges

When storing both directions, adding edge u→v must update:

~~~python
outgoing[u].append(v)
incoming[v].append(u)
~~~

For simple graphs, before inserting you may need to check whether the edge already exists. Using sets gives expected O(1) membership checks, though iteration order is not guaranteed by insertion. You can combine sets and lists if both fast checks and stable ordering are needed, at the cost of keeping two structures synchronized.

### Removing an Edge

With plain lists, removing an entry via `remove` can take O(deg⁺(u)) in `outgoing[u]` and O(deg⁻(v)) in `incoming[v]` due to searching and shifting. In a multigraph with multiple u→v edges, specify whether to delete one specific edge or all parallel edges.

With sets, removing an edge is typically expected O(1) in each direction. With structures storing edge IDs, the exact matching edge can be deleted while preserving metadata.

### Update Invariants

After every operation:

- If u→v exists in `outgoing[u]`, the matching entry must exist in `incoming[v]`.
- If u→v is removed from one direction, it must be removed from the other.
- In-degree and out-degree must reflect current edge counts.
- In multigraphs, copy counts or edge IDs must match in both directions.

One way to reduce errors is encapsulating both lists inside a class and permitting updates only through `add_edge`/`remove_edge`, preventing callers from mutating individual lists directly.

## 12. Python Implementation: Directed Graph Storing Both Directions

The class below uses list-of-lists and permits parallel edges. Each call to `add_edge(u, v)` creates a new edge; for a simple graph, check duplicates or replace lists with sets as required.

~~~python
from collections import deque


class DirectedGraph:
    def __init__(self, vertex_count):
        if vertex_count < 0:
            raise ValueError("vertex_count cannot be negative")

        self.vertex_count = vertex_count
        self.outgoing = [[] for _ in range(vertex_count)]
        self.incoming = [[] for _ in range(vertex_count)]
        self.out_degree = [0] * vertex_count
        self.in_degree = [0] * vertex_count
        self.edge_count = 0

    def _check_vertex(self, vertex):
        if not 0 <= vertex < self.vertex_count:
            raise IndexError("vertex out of graph range")

    def add_edge(self, source, target):
        self._check_vertex(source)
        self._check_vertex(target)

        self.outgoing[source].append(target)
        self.incoming[target].append(source)
        self.out_degree[source] += 1
        self.in_degree[target] += 1
        self.edge_count += 1

    def predecessors(self, vertex):
        self._check_vertex(vertex)
        return list(self.incoming[vertex])

    def successors(self, vertex):
        self._check_vertex(vertex)
        return list(self.outgoing[vertex])

    def reverse(self):
        reversed_graph = DirectedGraph(self.vertex_count)
        for source, neighbors in enumerate(self.outgoing):
            for target in neighbors:
                reversed_graph.add_edge(target, source)
        return reversed_graph

    def vertices_that_can_reach(self, target):
        self._check_vertex(target)
        visited = {target}
        queue = deque([target])

        while queue:
            vertex = queue.popleft()
            for predecessor in self.incoming[vertex]:
                if predecessor not in visited:
                    visited.add(predecessor)
                    queue.append(predecessor)

        return visited

    def validate(self):
        if sum(self.out_degree) != self.edge_count:
            return False
        if sum(self.in_degree) != self.edge_count:
            return False

        for source, neighbors in enumerate(self.outgoing):
            if len(neighbors) != self.out_degree[source]:
                return False
            for target in neighbors:
                if source not in self.incoming[target]:
                    return False

        for target, neighbors in enumerate(self.incoming):
            if len(neighbors) != self.in_degree[target]:
                return False
            for source in neighbors:
                if target not in self.outgoing[source]:
                    return False

        return True


graph = DirectedGraph(5)
for source, target in [
    (0, 1),
    (0, 2),
    (1, 3),
    (2, 1),
    (2, 3),
]:
    graph.add_edge(source, target)

assert graph.predecessors(1) == [0, 2]
assert graph.successors(0) == [1, 2]
assert graph.in_degree[3] == 2
assert graph.out_degree[0] == 2
assert graph.edge_count == 5
assert graph.validate()

can_reach_3 = graph.vertices_that_can_reach(3)
assert can_reach_3 == {0, 1, 2, 3}

reversed_graph = graph.reverse()
assert reversed_graph.successors(3) == [1, 2]
assert reversed_graph.validate()
~~~

### Class Costs

- `add_edge`: O(1) time and adds one entry to each direction.
- `predecessors(v)`: O(deg⁻(v)) to copy the returned list; returning the internal list directly would be O(1) but lets callers break invariants.
- `successors(v)`: O(deg⁺(v)) to copy.
- `reverse()`: O(V+E).
- `vertices_that_can_reach(t)`: O(V+E) worst-case.
- `validate()`: this illustrative version uses list membership, so it can exceed O(V+E) on high-degree vertices; use only for small validation data or replace with counters/multisets for efficient checks.

The class allows parallel edges; `validate()` checks membership rather than matching occurrence counts, making it suitable for catching basic bugs though not a complete multigraph validator. In systems needing strict verification, attach edge IDs or compare frequencies per directed pair.

## 13. Should You Store Incoming Adjacency?

Not every application needs two-way storage.

| Need | Suitable choice |
| --- | --- |
| Traverse only forward from sources | Out-adjacency list or CSR |
| Frequently ask who points to a vertex | Incoming adjacency or CSC |
| Frequently traverse both forward and backward | Store both directions |
| Need very fast u→v edge checks on dense graph | Adjacency matrix |
| Mainly sort/process all edges | Edge list |
| Large sparse graph, batch processing | CSR for outgoing, CSC for incoming |
| Need reversed edges once to run an algorithm | Build transpose in O(V+E), then free if unneeded |

### Memory Cost of Two-Way Storage

Storing both outgoing and incoming in two lists gives each edge two reference entries instead of one. Memory complexity remains O(V+E), though the edge-storage constant roughly doubles. For very large graphs, this difference can be substantial.

Consider:

- Frequency of incoming queries versus outgoing queries.
- Acceptable cost to build a transpose on demand.
- Memory limits and compact CSR/CSC storage.
- Whether the graph updates continuously or is mostly read-only.

If incoming queries are rare, build the transpose graph on demand and discard it afterward. If bidirectional queries happen constantly, parallel storage is usually simpler and faster.

## 14. Common Mistakes

| Mistake | Consequence | How to avoid |
| --- | --- | --- |
| Confusing `incoming[v]` with `outgoing[v]` | Traverses edges in wrong direction | For u→v, add v to `out[u]` and u to `in[v]` |
| Swapping source/target names when building transpose | Wrong reverse graph | For u→v in G, add v→u in G^R |
| Updating only one direction | Out and in adjacency fall out of sync | Encapsulate add/remove in one API |
| Assuming `incoming[v]` holds all vertices reaching v | Misses multi-hop ancestors | Incoming holds only direct predecessors; run reverse BFS/DFS for all reaching vertices |
| Ignoring parallel edges | Loses counts or edge metadata | Use lists/edge IDs for multigraphs |
| Treating self-loops as two distinct opposite edges | Counts degrees wrongly | For u→u, increment both in-degree and out-degree of u once |
| Using a matrix for a very sparse graph | Wastes O(V²) memory | Use adjacency list or CSR/CSC |
| Thinking CSR of A directly gives fast incoming neighbors | Requires scanning entire matrix/edges | Use CSC of A or CSR of transpose |
| Negating weights in Dijkstra on transpose graph | Wrong results or violated assumptions | Reverse directions, keep weights; run Dijkstra only if weights are non-negative |
| Interpreting reverse BFS path as forward order | Returns reversed vertex sequence | Reverse output sequence or store parents in output order |
| Computing in-degree from wrong-direction lists | Kahn's topological sort malfunctions | Check total in-degree = E and small examples |

### Post-Construction Checklist for Bidirectional Graphs

1. For each edge u→v, v is in `outgoing[u]`.
2. For each edge u→v, u is in `incoming[v]`.
3. Total length of `outgoing` equals E.
4. Total length of `incoming` equals E.
5. Both total out-degree and total in-degree equal E.
6. Transpose graph preserves the vertex set and reverses every edge.
7. Weights/edge IDs are preserved properly when reversing edges.
8. Parallel-edge and self-loop policies are clearly defined.

## 15. Self-Check Exercises

### Exercise 1 — Distinguish in-neighbor and out-neighbor

Given edges A→B, A→C, C→B, B→D. What are the in-neighbors of B? What are the out-neighbors of B?

**Answer:** In-neighbors of B are {A, C}; out-neighbors of B are {D}.

### Exercise 2 — Computing Degrees

For the same graph as Exercise 1, what are the in-degree and out-degree of B?

**Answer:** In-degree(B)=2; out-degree(B)=1.

### Exercise 3 — Checking Degree Sums

A graph with 7 edges has what total out-degree? What total in-degree?

**Answer:** Both equal 7 because each edge has exactly one source and one target.

### Exercise 4 — Building Incoming Adjacency

An edge list contains (0,1), (0,2), (2,1), (1,3). What is vertex 1's incoming adjacency?

**Answer:** [0, 2], because edges 0→1 and 2→1 exist.

### Exercise 5 — Reversing Edges

If G has edge 4→7, what is the corresponding edge in \(G^R\)?

**Answer:** 7→4. The vertex set is unchanged.

### Exercise 6 — Matrix Transpose

If matrix A stores `A[u][v]=1` when u→v exists, which position in \(A^\mathsf{T}\) represents the reversed edge v→u?

**Answer:** \(A^\mathsf{T}[v][u]=A[u][v]=1\).

### Exercise 7 — Predecessor Query

Only outgoing adjacency is stored. How much does a simple scan take to find all vertices with edges directly entering v?

**Answer:** O(V+E), because edges must be inspected to find targets equal to v. With incoming adjacency, cost is O(deg⁻(v)).

### Exercise 8 — Finding Vertices That Can Reach a Target

To find all vertices with paths to t in the original graph, where should traversal start and which edges should it follow?

**Answer:** Start at t and follow incoming adjacency (equivalent to outgoing adjacency of the transpose graph).

### Exercise 9 — Shortest Paths to a Target

To compute distances from all vertices to t using Dijkstra, what should be done with edges and weights?

**Answer:** Reverse all edge directions, keep weights unchanged, and run Dijkstra from t on the transpose graph; non-negative weight constraints still apply.

### Exercise 10 — Bidirectional Storage

A graph has E=1,000 edges and stores both outgoing and incoming using lists. How many total edge entries are stored?

**Answer:** 2E=2,000 edge reference entries, excluding the V lists and overhead.

### Exercise 11 — CSR or CSC

Which query is CSR of adjacency matrix A suited for? Which query is CSC of A suited for?

**Answer:** CSR stores by row so it suits listing outgoing neighbors; CSC stores by column so it suits listing incoming neighbors.

### Exercise 12 — Parallel Edges

In a multigraph with two distinct edges in the same direction u→v, when storing both directions using lists, how many matching entries must each list contain?

**Answer:** `outgoing[u]` has two entries of v and `incoming[v]` has two entries of u; if individual edges must be distinguished, store the same edge ID in both directions.

---

**Key Takeaway:** For edge \(u\to v\), `outgoing[u]` holds v while `incoming[v]` holds u. The incoming adjacency of G is the outgoing adjacency of the transpose graph \(G^R\). Storing both directions costs roughly two reference entries per edge yet enables direct predecessor queries in O(deg⁻(v)); if only one direction is needed, the transpose can be built on demand in O(V+E). The transpose matrix is \(A^\mathsf{T}\); CSR fits outgoing and CSC fits incoming. Always keep both lists synchronized on updates and explicitly define how parallel edges, self-loops, and weights are handled.
