# Self-Loops, Parallel Edges, and Multigraph Representation Requirements

A simple graph allows at most one edge between a pair of vertices and forbids self-loops. However, many real-world problems need to represent multiple distinct relationships between the same two vertices, or a relationship connecting a vertex to itself. For instance, two cities may be linked by multiple distinct train routes; a server may have multiple independent connections to itself; a transportation network may have multiple routes sharing the same endpoints but differing in cost or operator.

A data structure that only stores a set of adjacent vertices loses this information. If neighbors are stored in a set or a boolean matrix, parallel edges get collapsed into a single relationship. To properly represent a **multigraph**, we must decide whether each edge has a distinct identifier, how self-loops contribute to degree, and how each representation preserves multiplicity.

This lesson belongs to the **Graph Representations** chapter of the **COMPUTER_SCIENCE_DATA_STRUCTURES** module. The module builds data structure foundations across arrays, linked lists, stacks, queues, hash tables, trees, heaps, and graphs, emphasizing **invariants, operations, and time/space complexity**. This lesson contrasts simple graphs and multigraphs, defines self-loops and parallel edges, analyzes vertex degrees, compares edge lists, adjacency lists, adjacency matrices, and incidence matrices, and explains how to design an API that preserves individual edges.

## 1. Simple Graphs and Multigraphs

A graph has a vertex set V and an edge set E. Each edge links one or two endpoints depending on whether the graph is directed or undirected.

A **simple graph** has two restrictions:

- No self-loops.
- No more than one edge between any two vertices.

In an undirected graph, an edge connecting u and v is an unordered pair {u,v}. Thus {u,v} and {v,u} are the same edge.

In a directed graph, an edge is an ordered arc (u,v), going from u to v. Arcs (u,v) and (v,u) are two different arcs; a simple directed graph still disallows duplicate identical arcs and disallows self-loops under the common simple digraph definition.

A **multigraph** allows multiple edges connecting the same pair of endpoints. Some texts reserve the term *pseudograph* for graphs that also allow self-loops; naming conventions vary. In this lesson, the model explicitly needs to support both:

- **Parallel edges:** multiple distinct edges sharing the same pair of endpoints.
- **Self-loops:** an edge whose two endpoints are the same vertex.

Because terminology varies across textbooks, when designing an API, document directly which of the two capabilities the model supports rather than relying solely on the name multigraph.

### 1.1. Parallel Edges Example

Two vertices A and B have three distinct edges:

~~~text
       e1
   A ======== B
    \--------/
       e2
    \--------/
       e3
~~~

The three edges share the same endpoints but can differ in identifier, weight, label, time, or transmission capacity. If we only store that A is adjacent to B, we cannot tell there are three edges.

### 1.2. Self-Loop Example

A self-loop at vertex A:

~~~text
       .----.
      /      \
     (   A    )
      \______/
~~~

A self-loop is still an edge. In an undirected graph, its two endpoints coincide, and it contributes two to the degree of A under standard degree conventions.

### 1.3. When Is a Multigraph Needed?

- Transportation networks: multiple flights or train lines between the same two places.
- Computer networks: multiple independent physical links between two devices.
- Social networks: two people having multiple types of relationships.
- Transaction history: multiple separate transactions between the same two accounts.
- Dependency models: multiple arcs sharing the same source/target pair but representing different event types.
- Electrical networks: multiple parallel lines or self-connected elements in circuit models.

If a problem only cares whether two vertices are connected, a simple graph may suffice. If you need to count, distinguish, delete, or compute weights for individual edges, multiplicity or edge identity must be preserved.

## 2. Self-Loops and Parallel Edges Are Distinct Concepts

Parallel edges have two distinct endpoints (usually) that coincide as an endpoint pair with another edge. A self-loop has two coinciding endpoints.

| Property | Parallel edges | Self-loop |
| --- | --- | --- |
| Two endpoints | u and v, usually u != v | The same vertex u |
| Another edge with same endpoints? | Yes, at least two edges | Not required |
| Allowed in simple graph? | No | No |
| Separate edge ID? | Should have | Should have |
| Degree in undirected graph | Each edge contributes 1 to each endpoint | Each loop contributes 2 to the vertex |

A pair of vertices can have both parallel edges and a self-loop at one end. For instance, A-B has two edges while A has one self-loop. These are three distinct edges in E.

## 3. Vertex Degree with Self-Loops and Parallel Edges

Vertex degree must count **edges**, not merely the number of distinct neighbors.

### 3.1. Undirected Graph

For vertex v:

- Each ordinary edge connecting v to another vertex contributes 1 to degree(v).
- Each parallel edge is counted separately.
- Each self-loop at v contributes 2 to degree(v).

Therefore:

\[
degree(v)=\text{number of non-loop edges incident to } v + 2\cdot \text{number of self-loops at } v.
\]

Example where A has two parallel edges to A-B, one edge A-C, and one self-loop at A:

~~~text
       e1
   A ======== B
    \ e2
     \
      \ e3
       C
    (loop at A)
~~~

Computing degree(A):

- e1 contributes 1.
- e2 contributes 1.
- e3 contributes 1.
- Self-loop contributes 2.

Thus degree(A) = 5. How many distinct neighbors does A have? Actually, the distinct neighbors are A (via the loop), B, and C, which is 3; that number is not the degree.

### 3.2. Handshaking Lemma

For an undirected graph with self-loops and parallel edges, when each self-loop counts as two toward degree:

\[
\sum_{v\in V} degree(v)=2|E|.
\]

Each non-loop edge contributes one at each endpoint, summing to 2. Each self-loop contributes 2 at the same vertex, still summing to 2. Parallel edges are counted as separate edges, so the formula remains unchanged.

This theorem is a great sanity check for an implementation: the sum of degrees of all vertices must equal twice the edge count.

### 3.3. Directed Graph

For arc u -> v:

- Increments out-degree(u) by 1.
- Increments in-degree(v) by 1.
- If u = v, it is a directed self-loop; it increments both in-degree(u) and out-degree(u) by 1.

Therefore:

\[
\sum_v indegree(v)=|E|,\qquad
\sum_v outdegree(v)=|E|.
\]

A directed self-loop contributes 1 to each quantity at the same vertex. If total degree is defined as in-degree + out-degree, a loop contributes 2.

## 4. Why Storing Neighbors in a Set Can Lose Edges

Suppose A's adjacency is stored in a set:

~~~python
adj = {
    "A": {"B"},
    "B": {"A"},
}
~~~

Even if the input data has three A-B edges, the set keeps only one entry `"B"` in A's neighbor set. Multiplicity is lost.

If only reachability checks are needed, losing multiplicity might not affect the answer. However, it breaks tasks requiring edge-level information:

- Counting edges between A and B.
- Deleting a specific one of the three edges.
- Computing degree including parallel edges.
- Summing or aggregating edge weights.
- Finding bridges in a multigraph.
- Listing all individual routes or transactions.

Using a set is appropriate only when intentionally constructing a **simplified graph** or when only distinct adjacency relationships matter.

### 4.1. A One-Neighbor–One-Weight Dictionary Is Also Insufficient

Storing:

~~~python
adj["A"]["B"] = 12
~~~

can hold only a single weight for the pair A-B. Adding a second edge with weight 7 can overwrite the old value. To keep multiple edges, you need a list of edges per pair or an incidence list with edge IDs.

## 5. Edge List: The Most Natural Representation for Distinct Edges

An edge list stores each edge as a separate record:

~~~text
id   source   target   weight
0      A        B        12
1      A        B         7
2      A        A         4
3      B        C         9
~~~

Edges 0 and 1 are parallel yet have different IDs. Edge 2 is a self-loop at A.

Advantages:

- Every edge has its own identifier.
- Parallel edges and self-loops are preserved naturally.
- Easy to sort edges by weight for Kruskal's algorithm.
- Easy to store per-edge labels, timestamps, capacities, or metadata.
- O(V+E) space, if the vertex list is also stored.

Disadvantages:

- Finding all outgoing edges from a vertex requires an O(E) scan of the edge list.
- Checking whether an edge exists between a pair of vertices takes O(E) without an auxiliary index.

An edge list is a solid canonical data source when individual edge identity matters. An adjacency list can be built on top to accelerate per-vertex queries.

## 6. Adjacency List Preserving Parallel Edges with Edge IDs

In a multigraph's adjacency list, each element should describe an **incidence**: adjacent vertex and edge ID. For weighted graphs, weights are looked up from the edge table or stored alongside the incidence.

Undirected example:

~~~text
edges:
e0 = (A, B, 12)
e1 = (A, B, 7)
e2 = (A, A, 4)
e3 = (B, C, 9)

adj[A] = [(B,e0), (B,e1), (A,e2), (A,e2)]
adj[B] = [(A,e0), (A,e1), (C,e3)]
adj[C] = [(B,e3)]
~~~

Under this convention, self-loop `e2` is recorded twice in `adjacency[A]`, once per incidence endpoint. Both entries carry the same edge ID because they belong to the same edge.

This layout ensures `degree(v) = len(adj[v])` in an undirected graph, including exactly two incidences per self-loop.

### 6.1. An Alternative Convention for Self-Loops

Some implementations store a self-loop only once in the adjacency list and add 1 when computing degree. That is also valid if applied consistently. However, you cannot store a loop once and also use `len(adj[v])` directly as the standard degree without adjustment.

This lesson adopts the convention of **storing two incidences for an undirected self-loop** so that `degree = len(adj[v])` holds directly.

### 6.2. Directed Graphs

For directed graphs, we typically separate:

- `out_adj[u]`: arcs leaving u.
- `in_adj[v]`: arcs entering v.

Each arc u -> v has one entry in `out_adj[u]` and one entry in `in_adj[v]`. A self-loop u -> u appears once in each list; thus both in-degree and out-degree increase by one.

## 7. Adjacency Matrix: Must Store Multiplicity Instead of Booleans

For a graph with n vertices, adjacency matrix A has n x n cells.

If A[u][v] is boolean, it only answers whether an edge u-v exists. When there are two parallel edges, writing true twice still yields true. A boolean matrix thus collapses a multigraph into simple adjacency.

To preserve multiplicity, use integers:

\[
A[u][v]=\text{number of edges from } u \text{ to } v.
\]

For an undirected graph, A is symmetric. For a directed graph, A[u][v] counts arcs u -> v.

Undirected example with two A-B edges and one self-loop at A:

~~~text
       A  B  C
A      1  2  0
B      2  0  1
C      0  1  0
~~~

Cell `A[A][A] = 1` indicates one self-loop. The two parallel A-B edges are represented by the value 2.

### 7.1. Computing Degree from an Undirected Matrix

If the diagonal `A[v][v]` stores the **number of self-loops** (each loop counted once), then:

\[
degree(v)=\sum_u A[v][u]+A[v][v].
\]

The row sum already counted each self-loop once; adding the diagonal once more ensures each loop contributes 2 in total.

If instead the matrix stores incidence multiplicity with each self-loop recorded as 2 on the diagonal, `degree(v)` is simply the row sum. Pick one convention and document it clearly.

### 7.2. Weights of Parallel Edges

A single weighted matrix cell cannot hold multiple distinct weights if it is just a scalar. Options include:

- Storing edge counts in the matrix and using an edge list for individual weights.
- Storing a list of weights for each vertex pair.
- Storing an aggregated weight such as minimum, maximum, or sum if the problem only needs that aggregate.
- Using a multi-layered matrix indexed by edge type.

Keeping the minimum weight suffices for some shortest-path problems when parallel edges differ only in weight and have no edge-specific constraints. It is insufficient when listing trips, counting paths, deleting a specific edge, or preserving route identities.

## 8. Incidence Matrix: A Separate Column per Edge

An incidence matrix has one row per vertex and one column per edge. Because each edge gets its own column, parallel edges remain distinct.

For an undirected graph without self-loops, an edge's column has two 1s at its two endpoints. For a self-loop, a common convention writes 2 in that vertex's row to reflect its degree contribution of two.

Example where edges e0 and e1 both connect A-B, and e2 is a self-loop at A:

~~~text
       e0  e1  e2
A       1   1   2
B       1   1   0
C       0   0   0
~~~

Columns e0 and e1 have identical endpoints yet remain two separate columns, preserving both parallel edges.

For a directed graph, a common convention puts -1 at the source vertex and +1 at the target vertex. A self-loop's column can collapse to all 0s because source and target coincide; in that case, an incidence matrix alone cannot distinguish a self-loop without an extra convention or edge list.

Incidence matrices are useful in algebraic graph theory, network flows, and linear models, but generally consume O(VE) cells if stored densely.

## 9. Comparing Multigraph Representations

| Representation | Parallel edges | Self-loops | Typical space | Neighbor query |
| --- | --- | --- | --- | --- |
| Edge list with edge IDs | Preserved naturally | Preserved naturally | O(V+E) | O(E) scan without index |
| Adjacency list with edge IDs | Preserved per incidence | Preserved via 1 or 2 incidences | O(V+E) | O(degree) |
| Boolean adjacency matrix | Loses multiplicity | Only knows loop presence | O(V²) | O(1) adjacency check |
| Edge-count adjacency matrix | Preserves counts | Preserves loop count by convention | O(V²) | O(1) edge count lookup |
| Incidence matrix | One column per edge | Requires special convention | O(VE) dense | Column/row analysis |

When individual edges must be distinguished, edge IDs in an edge list or adjacency list are clear and direct. An edge-count matrix preserves multiplicity without inherently preserving each edge's separate identity.

## 10. Designing Edge IDs and Graph APIs

A multigraph API should distinguish **vertex ID** and **edge ID**.

- Vertex ID identifies a vertex.
- Edge ID identifies a specific edge, even when other edges share the same endpoints.
- Edges can carry weight, label, type, timestamp, or capacity.
- Two edges with the same endpoints must not be automatically treated as the same object.

Example:

~~~python
edge_a = graph.add_edge("A", "B", weight=12)
edge_b = graph.add_edge("A", "B", weight=7)

assert edge_a != edge_b
~~~

If an API only returns true/false from `add_edge` and rejects duplicate edges, that is simple-graph semantics. For a multigraph, `add_edge` typically creates a new edge and returns its edge ID.

### 10.1. Deleting Exactly One Edge

Suppose A-B has three edges e0, e1, e2. A call `remove_edge(A,B)` is ambiguous: which edge should be removed?

Clearer API methods:

- `remove_edge_by_id(e1)`: removes specifically edge e1.
- `remove_all_edges(A,B)`: removes all edges between two vertices.
- `find_edges(A,B)`: returns the list of matching edge IDs.

Avoid a `remove_edge(u,v)` method without defining which edge is chosen when multiple parallel edges exist.

### 10.2. Symmetry in Undirected Graphs

If edge e connects u and v, the adjacency list must hold incidences at both ends. When deleting e, both incidences carrying that edge ID must be removed. For a self-loop u-u under the two-incidence convention, both entries at `adjacency[u]` must be removed.

Deleting only one entry of a self-loop wrongly decrements degree by one and leaves the structure inconsistent.

## 11. Python Implementation for Directed/Undirected Multigraphs

The example below uses:

- An edge list as the store for each edge and its weight.
- Adjacency lists storing `(adjacent_vertex, edge_id)` pairs.
- For undirected edges, adding two incidences.
- For undirected self-loops, adding both incidences to the same list.
- For directed graphs, separating `out_adj` and `in_adj`.

~~~python
class MultiGraph:
    def __init__(self, vertex_count, directed=False):
        if (
            not isinstance(vertex_count, int)
            or isinstance(vertex_count, bool)
            or vertex_count < 0
        ):
            raise ValueError("vertex_count must be a non-negative integer")

        self.n = vertex_count
        self.directed = directed
        self.edges = []

        if directed:
            self.out_adj = [[] for _ in range(self.n)]
            self.in_adj = [[] for _ in range(self.n)]
        else:
            self.adj = [[] for _ in range(self.n)]

    def _check_vertex(self, v):
        if (
            not isinstance(v, int)
            or isinstance(v, bool)
            or not 0 <= v < self.n
        ):
            raise IndexError("invalid vertex ID")

    def add_edge(self, u, v, weight=1):
        self._check_vertex(u)
        self._check_vertex(v)

        edge_id = len(self.edges)
        self.edges.append((u, v, weight))

        if self.directed:
            self.out_adj[u].append((v, edge_id))
            self.in_adj[v].append((u, edge_id))
        else:
            # Two incidences for every undirected edge.
            # If u == v, both entries live in the same adj[u].
            self.adj[u].append((v, edge_id))
            self.adj[v].append((u, edge_id))

        return edge_id

    def degree(self, v):
        self._check_vertex(v)
        if self.directed:
            raise ValueError("use in_degree/out_degree for directed graphs")
        return len(self.adj[v])

    def out_degree(self, v):
        self._check_vertex(v)
        if not self.directed:
            raise ValueError("out_degree is only for directed graphs")
        return len(self.out_adj[v])

    def in_degree(self, v):
        self._check_vertex(v)
        if not self.directed:
            raise ValueError("in_degree is only for directed graphs")
        return len(self.in_adj[v])

    def neighbors(self, v):
        self._check_vertex(v)

        if self.directed:
            incidences = self.out_adj[v]
        else:
            incidences = self.adj[v]

        for neighbor, edge_id in incidences:
            weight = self.edges[edge_id][2]
            yield neighbor, edge_id, weight

    def validate(self):
        edge_count = len(self.edges)

        if self.directed:
            out_seen = [0] * edge_count
            in_seen = [0] * edge_count

            for u in range(self.n):
                for v, edge_id in self.out_adj[u]:
                    if not 0 <= edge_id < edge_count:
                        return False
                    source, target, _ = self.edges[edge_id]
                    if source != u or target != v:
                        return False
                    out_seen[edge_id] += 1

                for source, edge_id in self.in_adj[u]:
                    if not 0 <= edge_id < edge_count:
                        return False
                    edge_source, target, _ = self.edges[edge_id]
                    if edge_source != source or target != u:
                        return False
                    in_seen[edge_id] += 1

            return all(count == 1 for count in out_seen) and all(
                count == 1 for count in in_seen
            )

        seen = [0] * edge_count

        for u in range(self.n):
            for v, edge_id in self.adj[u]:
                if not 0 <= edge_id < edge_count:
                    return False

                a, b, _ = self.edges[edge_id]
                endpoints_match = (
                    (u == a and v == b) or
                    (u == b and v == a)
                )
                if not endpoints_match:
                    return False

                seen[edge_id] += 1

        # Each undirected edge has exactly two incidences,
        # including self-loops (two incidences at the same vertex).
        return all(count == 2 for count in seen)
~~~

### 11.1. Undirected Example with Parallel Edges and Self-Loop

~~~python
g = MultiGraph(3)

e0 = g.add_edge(0, 1, weight=12)
e1 = g.add_edge(0, 1, weight=7)
e2 = g.add_edge(0, 0, weight=4)
e3 = g.add_edge(1, 2, weight=9)

assert len(g.edges) == 4
assert e0 != e1
assert g.degree(0) == 4
assert g.degree(1) == 3
assert g.degree(2) == 1
assert g.validate()
~~~

Vertex 0 has two incidences from the two parallel 0-1 edges and two incidences from the self-loop 0-0, so `degree(0) = 4`. Vertex 1 has two edges to 0 and one edge to 2, so `degree(1) = 3`.

Sum of degrees = 4 + 3 + 1 = 8 = 2|E|.

### 11.2. Directed Example with Parallel Arcs and Self-Loop

~~~python
dg = MultiGraph(3, directed=True)

d0 = dg.add_edge(0, 1, weight=5)
d1 = dg.add_edge(0, 1, weight=8)
d2 = dg.add_edge(1, 1, weight=2)
d3 = dg.add_edge(2, 1, weight=4)

assert d0 != d1
assert dg.out_degree(0) == 2
assert dg.in_degree(1) == 4
assert dg.out_degree(1) == 1
assert dg.validate()
~~~

Vertex 1 receives two arcs from 0, one self-loop from itself, and one arc from 2, so `in_degree(1) = 4`. The self-loop also increments `out_degree(1)` by one.

## 12. How Must Graph Algorithms Handle Edge IDs?

### 12.1. BFS and DFS

If only reachability is needed, BFS/DFS can iterate over incidences; parallel edges may cause the same vertex to be seen multiple times, but the `visited` array ensures each vertex is enqueued/pushed only once.

Time complexity remains O(V+E) since the adjacency list stores a number of incidences proportional to E. For undirected graphs, there are about 2E incidences, including the two incidences of each self-loop.

If traversed edges, concrete paths, or distinct routes need to be recorded, store `edge_id` in the parent record rather than storing only the parent vertex.

### 12.2. DFS Bug with Parallel Edges

In undirected DFS for finding bridges or articulation points, a common bug is skipping every edge leading back to the parent vertex:

~~~python
if neighbor == parent_vertex:
    continue
~~~

This is wrong when parallel edges exist. If u-v has two edges e0 and e1, one can be the DFS tree edge while the other is a back edge to the parent and must be examined. Skipping both can cause the algorithm to falsely conclude that the edge is a bridge.

The right approach is passing **parent_edge_id** and skipping only the exact edge used to descend from the parent:

~~~python
if edge_id == parent_edge_id:
    continue
~~~

With two parallel edges, the second edge has a different ID and is properly processed as a back edge. A self-loop also has its own edge ID and must be handled according to the algorithm's semantics.

### 12.3. Kruskal and Spanning Trees

In an undirected graph:

- A self-loop cannot connect two different components, so Kruskal skips it because both endpoints share the same DSU root.
- Parallel edges are separate candidates. The algorithm can pick the lower-weight edge; once both endpoints are connected, subsequent parallel edges form a cycle and are skipped.
- If weights are equal, multiple different optimal spanning trees may exist.

If only MST total weight is needed and there are no edge-identity constraints, parallel edges can be reduced to the lightest edge per vertex pair. If you need to know exactly which route/edge was selected, keep edge IDs.

### 12.4. Shortest Path

For shortest paths:

- In an unweighted graph, multiple parallel edges between the same two vertices do not reduce the step count from u to v below 1.
- In a weighted graph, if all parallel edges carry the same meaning and only minimum cost matters, keeping the minimum-weight edge per pair suffices.
- If edges carry different constraints such as vehicle type, opening hours, capacity, or access permissions, they must not be merged solely by endpoints.
- If all paths or path counts must be computed, edge identity must be preserved.

Self-loops do not help reach other vertices. With non-negative weights, a self-loop does not improve the shortest path from a vertex to itself compared to the empty path of cost 0; with negative weights, a self-loop can form a negative cycle and affect shortest-path algorithms.

### 12.5. Topological Sort

In a directed graph, a self-loop is a cycle of length 1, so a graph with a self-loop cannot be a DAG.

Parallel edges can be handled in two ways depending on semantics:

- If each arc is a separate constraint, increment indegree by multiplicity and decrement accordingly as each arc is processed.
- If only the dependency "u must precede v" matters, arcs sharing endpoints are redundant constraints; they can be deduplicated, provided both adjacency and indegree are deduplicated consistently.

Never count indegree by arc multiplicity while storing only one neighbor in a set, because Kahn's algorithm may fail to reduce indegree to 0.

## 13. How Do Parallel Edges and Self-Loops Affect Counting?

Several basic formulas must be understood in terms of edge counts rather than vertex pairs.

| Quantity | Undirected graph | Directed graph |
| --- | --- | --- |
| Number of edges/arcs | Each edge ID counts as one | Each edge ID counts as one |
| Degree | Normal edge +1 at each end; loop +2 | In-degree and out-degree separated |
| Total degree | 2E | Total in-degree = total out-degree = E |
| Parallel edges | Each edge counted separately | Each arc counted separately |
| Self-loop | +2 degree | +1 in and +1 out |
| Distinct neighbor count | Not necessarily equal to degree | Not necessarily equal to in/out-degree |

For example, if a vertex has 4 parallel edges to the same other vertex, it has only one distinct neighbor yet its degree increases by 4. If it also has a self-loop, degree increases by another 2.

## 14. Choosing a Representation by Problem

| Requirement | Representation to consider | Reason |
| --- | --- | --- |
| Distinguish individual edges and per-edge metadata | Edge list + edge IDs | Each edge is an independent record |
| Fast neighbor iteration while keeping multi-edges | Adjacency list with edge IDs | Iterates by incidence |
| Fast lookup of edge count between u,v | Multiplicity-counting adjacency matrix | O(1) cell read |
| Dense graph, moderate V | Adjacency matrix | Direct vertex-pair access |
| Algebraic graph theory or linear models | Incidence matrix | Each edge is a column |
| Reachability only, ignoring multiplicity | Adjacency set can be used | Adjacency relation suffices |
| Need to delete a specific single edge | Edge ID + adjacency index | Identifies the specific edge |

A common design keeps an edge list as the canonical data source and an adjacency list as an index. Edge IDs link both representations: every incidence references the same edge record.

## 15. Checking Multigraph Invariants

A multigraph validator should verify:

- Every edge ID is unique and points to a valid record.
- Both endpoints of every edge fall within the vertex ID range.
- Every undirected edge has exactly two incidences in the adjacency list.
- An undirected self-loop has two incidences at the same vertex under this lesson's convention.
- Every directed arc has one incidence in `out_adj` at the source and one incidence in `in_adj` at the target.
- Endpoints and edge IDs in incidences match the edge list.
- Undirected total degree equals 2E.
- Directed total in-degree and total out-degree both equal E.

The `validate` method in Section 11 checks edge-list/adjacency consistency. Degree-sum checks can be added as an independent assertion.

### 15.1. Checking Degree Sums

~~~python
def check_undirected_degree_sum(graph):
    if graph.directed:
        raise ValueError("undirected graph required")

    total_degree = sum(graph.degree(v) for v in range(graph.n))
    return total_degree == 2 * len(graph.edges)


def check_directed_degree_sums(graph):
    if not graph.directed:
        raise ValueError("directed graph required")

    total_in = sum(graph.in_degree(v) for v in range(graph.n))
    total_out = sum(graph.out_degree(v) for v in range(graph.n))
    edge_count = len(graph.edges)

    return total_in == edge_count and total_out == edge_count
~~~

These checks help catch bugs such as adding only one incidence for an undirected self-loop or forgetting to update `in_adj`/`out_adj` for a directed arc.

## 16. Common Mistakes

1. **Using a neighbor set for a multigraph.** Parallel edges get collapsed.
2. **Using a single scalar weight per vertex pair.** A new edge's weight overwrites the old edge.
3. **Counting an undirected self-loop as degree 1.** By standard convention, a self-loop contributes 2.
4. **Storing a self-loop twice while also adding 2 in degree calculations.** That counts the loop as 4; choose one convention.
5. **Storing a self-loop once and using `len(adj[v])` as degree.** Degree will be short by 1 for each loop.
6. **Deleting edges by endpoint pair without specifying which edge.** Needs edge ID or explicit remove-all semantics.
7. **Skipping every edge to `parent_vertex` in DFS bridge finding.** In a multigraph, skip only `parent_edge_id`.
8. **Having Kruskal treat two parallel edges as one without inspecting weights.** Can miss a cheaper edge.
9. **Counting indegree by multiplicity while using a set for adjacency.** Topological sort may fail to finish properly.
10. **Merging parallel edges in shortest path despite differing attributes.** Can drop valid routes.
11. **Forgetting the second incidence of an undirected edge.** Adjacency at both ends becomes asymmetric.
12. **Forgetting to update `in_adj` or `out_adj` for a directed arc.** Degree and reverse traversal break.
13. **Assuming distinct neighbor count equals degree.** Only true in certain simple loopless graphs.
14. **Mixing up multigraph and pseudograph without stating conventions.** Explicitly state whether self-loops are allowed.
15. **Omitting edge IDs in paths.** Makes it impossible to distinguish two routes sharing start/end vertices.

## 17. Practice Exercises and Hints

**Exercise 1.** Vertex A has three parallel edges connecting to B and one self-loop at A. What is degree(A)?

*Hint:* Three parallel edges contribute 3; the self-loop contributes 2; total is 5.

**Exercise 2.** An undirected graph has 7 edges, 2 of which are self-loops. What is the sum of degrees of all vertices?

*Hint:* By the handshaking lemma, total degree is always 2E = 14.

**Exercise 3.** Why is an adjacency set unsuitable if you need to delete exactly one of three A-B edges?

*Hint:* The set holds only one neighbor B; you need separate edge IDs for individual edges.

**Exercise 4.** For a directed arc u -> u, by how much do in-degree and out-degree of u increase?

*Hint:* Each increases by 1; total degree defined as in+out increases by 2.

**Exercise 5.** In this lesson's undirected adjacency list, how many incidences are stored for a self-loop?

*Hint:* Two incidences at the same vertex, with the same edge ID, so that `degree = len(adj[v])`.

**Exercise 6.** Why must DFS bridge finding skip `parent_edge_id` rather than every edge to `parent_vertex`?

*Hint:* A second parallel edge to the parent is a valid back edge; skipping it can falsely mark a bridge.

**Exercise 7.** A vertex pair has two edges of weights 3 and 8. When finding shortest path purely by total weight, which edge can be kept?

*Hint:* With no other constraints, the weight-3 edge suffices for optimal cost; if route identity or path counting is needed, keep both.

**Exercise 8.** How does a directed self-loop appear in an incidence matrix using -1 at source and +1 at target?

*Hint:* Source and target coincide so the two values cancel to 0; a convention or edge list is needed to avoid losing loop information.

**Exercise 9.** In Kruskal's algorithm, can a self-loop ever be selected into a spanning tree? Why or why not?

*Hint:* No. Both endpoints belong to the same component, so the edge forms a cycle and DSU rejects it.

**Exercise 10.** A graph has 4 parallel A-B edges and one B-C edge. What are the distinct neighbor count of B and degree(B)?

*Hint:* Distinct neighbors = 2 (A and C); degree(B) = 5 because each edge is counted.

## 18. Key Takeaways

- Simple graphs disallow self-loops and parallel edges; multigraphs allow multiple edges sharing endpoints. Some conventions use pseudograph when self-loops are also permitted.
- **Parallel edges are multiple distinct edge IDs**, even with identical endpoints.
- **An undirected self-loop contributes 2 to degree**; a directed self-loop contributes 1 to in-degree and 1 to out-degree.
- For undirected graphs, total degree equals 2E; for directed graphs, total in-degree and total out-degree both equal E.
- Adjacency sets and boolean matrices lose multiplicity; use edge lists, adjacency lists with edge IDs, or edge-count matrices.
- This lesson stores two incidences for every undirected edge, including self-loops, so `degree(v) = len(adj[v])`.
- In undirected DFS on a multigraph, skip only `parent_edge_id`; do not skip all edges to `parent_vertex`.
- Self-loops are never included in a spanning tree; parallel edges remain separate candidates in Kruskal's algorithm.
- Parallel edges can be merged by optimal weight in some shortest-path/MST problems, but only when edge identity and attributes no longer matter.
- Validators should cross-check the edge list against incidences, verify two incidences per undirected edge, and verify degree sums.

When a model includes self-loops or parallel edges, treat **each edge as a distinct entity with an identifier**, and treat adjacency merely as an index to locate its incidences. This design preserves multiplicity, allows deleting a specific edge, computes degrees accurately, and lets algorithms like DFS bridge finding, Kruskal, and shortest path handle multigraph semantics properly.
