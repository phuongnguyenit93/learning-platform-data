# Adding and Removing Vertices or Edges While Keeping Indices Consistent

> **Module:** COMPUTER_SCIENCE_DATA_STRUCTURES  
> **Scope:** Build data structure foundations across arrays, linked lists, stacks, queues, hash tables, trees, heaps, and graphs. Learn invariants, operations, and time/space complexity to choose the right structure for each problem.  
> **Chapter:** Graph Representations

## Learning Objectives

After this lesson, you will be able to:

1. Identify all indices that must be updated when adding or removing vertices/edges.
2. State invariants linking the vertex set, edge table, adjacency list, and endpoint index.
3. Implement `add_vertex`, `add_edge`, `remove_edge`, and `remove_vertex`.
4. Properly handle directed graphs, undirected graphs, self-loops, and parallel edges.
5. Choose a vertex deletion policy: reject when edges remain or cascade-delete incident edges.
6. Analyze update costs for adjacency lists and adjacency matrices.
7. Verify indices contain no orphaned references or lost edges.
8. Design consistent updates when graphs are stored in databases or mutated concurrently.

## 1. Why Do Graph Updates Easily Break Data Consistency?

A graph in an application rarely lives in just one data structure. You may maintain:

- A vertex table to look up objects by ID.
- An edge table to look up individual relationships by edge ID.
- An adjacency list to fetch a vertex's neighbors quickly.
- An endpoint-pair index to check for duplicate edges.
- Auxiliary tables to query by edge type, weight, or attributes.

These structures are multiple views into **the exact same graph**. When an edge is added or deleted, every related index must reflect that exact change.

For instance, if `edge-17` is deleted from the edge table while forgetting to delete it from the adjacency list, neighbor queries still see an edge that no longer exists. This is a **dangling/stale reference**.

If a vertex is deleted while leaving its edges in the edge table, the graph holds invalid endpoints. If an edge is deleted from the adjacency list without removing it from the endpoint index, re-adding that edge may be falsely rejected as a duplicate.

The core lesson here is: **every update operation must keep all representations synchronized under an explicit set of invariants**.

## 2. Commonly Maintained Data Structures

Consider a directed graph with vertices A, B, C and two arcs:

~~~text
A ----> B
B ----> C
~~~

An implementation may maintain:

| Structure | Purpose |
| --- | --- |
| `vertices` | Vertex ID → vertex data |
| `edges` | Edge ID → edge/arc data |
| `out_adj` | Source vertex → target vertices and edge IDs |
| `in_adj` | Target vertex → source vertices and edge IDs |
| `endpoint_index` | Endpoint pair → matching edge IDs |

Example:

~~~text
vertices = {A, B, C}
edges = {
  e1: (A, B),
  e2: (B, C)
}

out_adj:
  A -> {B: {e1}}
  B -> {C: {e2}}
  C -> {}

in_adj:
  A -> {}
  B -> {A: {e1}}
  C -> {B: {e2}}
~~~

For undirected graphs, the adjacency list typically stores relationships at both ends:

~~~text
A ----- B

adj[A] = {B: {e1}}
adj[B] = {A: {e1}}
~~~

When parallel edges exist, each neighbor maps to a set of edge IDs rather than a single ID.

## 3. Invariants to Preserve

Before writing add/remove operations, define what must always hold true.

### 3.1. Vertex Invariants

1. Each vertex ID appears at most once in `vertices`.
2. Each vertex has exactly one corresponding adjacency bucket area.
3. No adjacency entry exists for a non-existent vertex.

### 3.2. Edge Invariants

1. Each edge ID is unique within `edges`.
2. Both endpoints of every edge exist in `vertices`.
3. Each edge in the edge table appears in every adjacency index required by the model.
4. No orphaned edge IDs exist in adjacency lists.
5. `endpoint_index` contains only existing edge IDs and matches each edge's endpoints.

### 3.3. Graph-Type Invariants

- **Directed:** arc u → v lives in `out_adj[u][v]` and `in_adj[v][u]`.
- **Undirected:** edge {u, v} lives in the adjacency of both u and v; both sides must be symmetric.
- **Simple graph:** no two edges share the same endpoint pair under directed/undirected conventions.
- **Self-loop-allowing graph:** edge u–u must be handled consistently; never add/remove the same entry twice just because both endpoints coincide.
- **Multigraph:** multiple edge IDs can coexist in one endpoint-pair bucket.

### 3.4. Identity Invariants

Vertex/edge IDs represent stable identity. Changing a label or weight does not create a new object. When an object is deleted and later re-added, ID policy must specify whether old IDs can be reused or new IDs are issued.

## 4. Adding a Vertex: `add_vertex`

Adding a vertex is typically straightforward:

1. Verify the ID does not already exist.
2. Insert vertex data into `vertices`.
3. Create empty adjacency buckets for the vertex.
4. Initialize corresponding entries in any auxiliary type/status indices.

~~~python
def add_vertex(vertex):
    if vertex.id in vertices:
        raise ValueError("duplicate vertex id")

    vertices[vertex.id] = vertex
    out_adj[vertex.id] = {}
    in_adj[vertex.id] = {}
~~~

For an undirected graph using a single `adj`, replace the last two lines with `adj[vertex.id] = {}`.

### 4.1. Why Not Automatically Overwrite Duplicate Vertex IDs?

If `add_vertex` overwrites an existing vertex, old edges continue referencing that ID while now pointing to a different object. That silently alters edge semantics without an explicit update operation.

Safe APIs usually reject duplicate IDs. If labels/attributes need updating, provide a dedicated `update_vertex` operation modifying only permitted attributes.

### 4.2. Adding a Vertex to an Adjacency Matrix

In an adjacency matrix, adding a vertex generally requires adding a new row and column. With ordinary 2D arrays, reallocation/copying can cost O(V²). Dynamic matrices or sparse storage have different costs.

## 5. Adding an Edge/Arc: `add_edge`

An edge insertion operation must validate preconditions before mutating any data:

1. Edge ID is not already in use.
2. Source and target both exist.
3. Are self-loops permitted?
4. Are parallel edges permitted?
5. If simple graph, endpoint key does not yet exist.
6. Are weight and attributes valid per the contract?

After validation:

- Add edge to `edges`.
- Add edge ID to adjacency indices.
- Add edge ID to `endpoint_index`.

These steps form **one logical operation**. Never let other queries observe a half-updated state.

### 5.1. Endpoint Keys for Directed and Undirected Graphs

For directed arcs:

~~~text
key(u -> v) = (u, v)
~~~

Swapping endpoints produces a different relationship:

~~~text
(u, v) != (v, u)
~~~

For undirected edges:

~~~text
key({u, v}) = frozenset({u, v})
~~~

`frozenset` represents an unordered pair without needing to compare or sort IDs. For self-loops, `frozenset({u, u})` equals `frozenset({u})`, so self-loops are identified consistently.

### 5.2. Adding an Undirected Edge

For edge e = {u, v}:

~~~text
edges[eid] = (u, v)
adj[u][v].add(eid)
adj[v][u].add(eid)
endpoint_index[key({u,v})].add(eid)
~~~

If `u == v`, update `adj[u][u]` only once. Do not add the same edge ID twice into its own bucket.

### 5.3. Adding a Directed Arc

For arc e = (u, v):

~~~text
edges[eid] = (u, v)
out_adj[u][v].add(eid)
in_adj[v][u].add(eid)
endpoint_index[(u,v)].add(eid)
~~~

Never add the arc to `out_adj[v][u]` unless the application genuinely has a separate reverse arc.

## 6. Removing an Edge/Arc: `remove_edge`

Deleting by edge ID is the cleanest approach, especially when parallel edges are allowed.

Procedure:

1. Look up edge in `edges`; if absent, return `False` or raise an error per contract.
2. Read `source`, `target`, and endpoint key from the edge record itself.
3. Remove edge ID from `edges`.
4. Remove edge ID from matching adjacency buckets.
5. If a bucket becomes empty, delete the neighbor entry as well.
6. Remove edge ID from `endpoint_index`; if its bucket becomes empty, delete the endpoint key.

~~~text
remove_edge(eid):
    edge = edges[eid]
    read u, v from edge
    delete eid from edges
    delete eid from adjacency of u and v
    delete eid from endpoint_index
~~~

### 6.1. Why Read Endpoints from the Edge Table?

Avoid requiring callers to pass `u` and `v` for deletion. Callers might pass wrong endpoints, causing the edge ID to be deleted from the edge table while remaining stuck in another adjacency bucket. The edge table is the canonical source for an edge ID's endpoints.

### 6.2. Deleting One Edge in a Multigraph

Suppose we have:

~~~text
e1: A ----- B
e2: A ===== B
~~~

Deleting `e1` removes only ID `e1` from the A–B bucket. The bucket must remain because `e2` is still active.

Only when no edge IDs remain in the bucket should the neighbor entry and endpoint key be deleted.

### 6.3. Deleting a Self-Loop

For a self-loop `e = (u, u)` or `{u, u}`, source and target coincide. Deletion code must avoid processing the same adjacency bucket twice in a way that causes errors.

~~~python
if u == v:
    remove_from_bucket(u, u, edge_id)
else:
    remove_from_bucket(u, v, edge_id)
    remove_from_bucket(v, u, edge_id)
~~~

In a directed graph, a self-loop still appears in both `out_adj[u][u]` and `in_adj[u][u]`, because these are two separate indices.

## 7. Removing a Vertex: `remove_vertex`

Deleting a vertex is more involved because the vertex may be an endpoint of many edges/arcs.

Suppose:

~~~text
A ----- B -----> C
        |
        v
        D
~~~

If B is deleted, edges A–B, B→C, and B→D must be handled. Simply deleting B from `vertices` leaves edges pointing to a deleted vertex.

There are two common API policies:

### 7.1. RESTRICT Policy: Reject If Incident Edges Remain

`remove_vertex(v)` succeeds only when v has no incoming or outgoing edges/arcs.

Advantages:

- Prevents accidental loss of relationship data.
- Callers must explicitly handle edges first.
- Fits when edges hold independent business meaning.

Disadvantages:

- Callers must query and delete incident edges beforehand.
- May require multiple requests/transactions.

### 7.2. CASCADE Policy: Delete All Incident Edges

When deleting v, the system automatically deletes every edge having v as source or target, and only then deletes the vertex.

Advantages:

- Leaves no edges referencing deleted vertices.
- Concise API for models where edges exist only while both endpoints exist.

Disadvantages:

- Deleting one vertex can delete vast numbers of edges.
- Cascading impact should be logged or confirmed if relationship data has independent value.

No single policy fits every application. The contract must state it clearly.

### 7.3. Identifying the Incident Edge Set

For undirected graphs, collect all edge IDs in v's adjacency.

For directed graphs, take the union of:

- Edge IDs in `out_adj[v]` (outgoing edges).
- Edge IDs in `in_adj[v]` (incoming edges).

Use a **set** for the union because a self-loop at v appears in both `out` and `in` indices yet is a single edge.

### 7.4. Deletion Order

With CASCADE:

1. Validate that the vertex exists.
2. Collect a snapshot of incident edge IDs.
3. Call `remove_edge` for each ID.
4. Delete v's adjacency buckets.
5. Delete the vertex from `vertices`.

Never delete the vertex before finding its edges, because indices may then lack enough information to locate and clean up edges.

## 8. Consistent Implementation Using Adjacency Indices and Edge Table

This section implements a graph using:

- A vertex table and an edge table.
- For directed graphs: out-adjacency and in-adjacency.
- For undirected graphs: symmetric adjacency.
- An endpoint index to look up edges by endpoint pair.

Each adjacency bucket maps a neighbor to a **set of edge IDs**. Hence, the same vertex pair can hold multiple edges when `allow_parallel` is enabled.

### 8.1. Edge Data Type

~~~python
from dataclasses import dataclass, field


@dataclass
class Edge:
    id: str
    source: str
    target: str
    weight: float | None = None
    attributes: dict = field(default_factory=dict)
~~~

Edge ID identifies the edge; `source`/`target` identify the two endpoints; `weight` and `attributes` hold mutable domain data.

### 8.2. Graph Supporting Add/Remove

~~~python
class Graph:
    def __init__(
        self,
        directed=False,
        allow_parallel=False,
        allow_self_loops=False,
    ):
        self.directed = directed
        self.allow_parallel = allow_parallel
        self.allow_self_loops = allow_self_loops

        self.vertices = {}
        self.edges = {}
        self.endpoint_index = {}

        self.adj = {}
        self.out_adj = {}
        self.in_adj = {}

    def _endpoint_key(self, u, v):
        if self.directed:
            return (u, v)
        return frozenset((u, v))

    @staticmethod
    def _add_to_bucket(index, owner, neighbor, edge_id):
        index[owner].setdefault(neighbor, set()).add(edge_id)

    @staticmethod
    def _remove_from_bucket(index, owner, neighbor, edge_id):
        bucket = index[owner].get(neighbor)
        if bucket is None:
            raise RuntimeError("missing adjacency bucket")

        bucket.remove(edge_id)
        if not bucket:
            del index[owner][neighbor]

    def add_vertex(self, vertex_id, **attributes):
        if vertex_id in self.vertices:
            raise ValueError("duplicate vertex id")

        self.vertices[vertex_id] = dict(attributes)

        if self.directed:
            self.out_adj[vertex_id] = {}
            self.in_adj[vertex_id] = {}
        else:
            self.adj[vertex_id] = {}

    def add_edge(
        self,
        edge_id,
        source,
        target,
        weight=None,
        **attributes,
    ):
        # Validate all preconditions before writing to any index.
        if edge_id in self.edges:
            raise ValueError("duplicate edge id")
        if source not in self.vertices:
            raise KeyError("unknown source vertex")
        if target not in self.vertices:
            raise KeyError("unknown target vertex")
        if source == target and not self.allow_self_loops:
            raise ValueError("self-loops are not allowed")

        key = self._endpoint_key(source, target)
        existing = self.endpoint_index.get(key)
        if existing and not self.allow_parallel:
            raise ValueError("parallel edges are not allowed")

        edge = Edge(
            id=edge_id,
            source=source,
            target=target,
            weight=weight,
            attributes=dict(attributes),
        )

        # After validation, update representations as one logical operation.
        self.edges[edge_id] = edge

        if self.directed:
            self._add_to_bucket(
                self.out_adj, source, target, edge_id
            )
            self._add_to_bucket(
                self.in_adj, target, source, edge_id
            )
        else:
            self._add_to_bucket(
                self.adj, source, target, edge_id
            )
            if source != target:
                self._add_to_bucket(
                    self.adj, target, source, edge_id
                )

        self.endpoint_index.setdefault(key, set()).add(edge_id)
        return edge

    def remove_edge(self, edge_id):
        edge = self.edges.get(edge_id)
        if edge is None:
            return False

        source = edge.source
        target = edge.target
        key = self._endpoint_key(source, target)

        if self.directed:
            self._remove_from_bucket(
                self.out_adj, source, target, edge_id
            )
            self._remove_from_bucket(
                self.in_adj, target, source, edge_id
            )
        else:
            self._remove_from_bucket(
                self.adj, source, target, edge_id
            )
            if source != target:
                self._remove_from_bucket(
                    self.adj, target, source, edge_id
                )

        endpoint_bucket = self.endpoint_index[key]
        endpoint_bucket.remove(edge_id)
        if not endpoint_bucket:
            del self.endpoint_index[key]

        del self.edges[edge_id]
        return True

    def incident_edge_ids(self, vertex_id):
        if vertex_id not in self.vertices:
            raise KeyError("unknown vertex id")

        if self.directed:
            edge_ids = set()
            for bucket in self.out_adj[vertex_id].values():
                edge_ids.update(bucket)
            for bucket in self.in_adj[vertex_id].values():
                edge_ids.update(bucket)
            return edge_ids

        edge_ids = set()
        for bucket in self.adj[vertex_id].values():
            edge_ids.update(bucket)
        return edge_ids

    def remove_vertex(self, vertex_id, policy="cascade"):
        if policy not in ("cascade", "restrict"):
            raise ValueError("policy must be cascade or restrict")

        if vertex_id not in self.vertices:
            return False

        incident = self.incident_edge_ids(vertex_id)
        if policy == "restrict" and incident:
            raise ValueError("vertex still has incident edges")

        # Use a snapshot because remove_edge mutates the adjacency being iterated.
        for edge_id in list(incident):
            self.remove_edge(edge_id)

        if self.directed:
            del self.out_adj[vertex_id]
            del self.in_adj[vertex_id]
        else:
            del self.adj[vertex_id]

        del self.vertices[vertex_id]
        return True

    def neighbors(self, vertex_id):
        if vertex_id not in self.vertices:
            raise KeyError("unknown vertex id")

        if self.directed:
            # For directed graphs, neighbors returns successors.
            return set(self.out_adj[vertex_id])
        return set(self.adj[vertex_id])

    def successors(self, vertex_id):
        if not self.directed:
            raise TypeError("successors is for directed graphs")
        if vertex_id not in self.vertices:
            raise KeyError("unknown vertex id")
        return set(self.out_adj[vertex_id])

    def predecessors(self, vertex_id):
        if not self.directed:
            raise TypeError("predecessors is for directed graphs")
        if vertex_id not in self.vertices:
            raise KeyError("unknown vertex id")
        return set(self.in_adj[vertex_id])

    def edges_between(self, source, target):
        if source not in self.vertices or target not in self.vertices:
            raise KeyError("unknown endpoint")
        return set(
            self.endpoint_index.get(
                self._endpoint_key(source, target), set()
            )
        )
~~~

### 8.3. Why Must Vertex Deletion Use a Snapshot?

`remove_vertex` collects the set of incident edge IDs first. Then each `remove_edge` call deletes entries from adjacency buckets. Iterating directly over a bucket being mutated can skip edges or raise iterator errors.

Snapshotting into a set also ensures a directed self-loop is processed once even though it appears in both `out_adj` and `in_adj`.

### 8.4. Why Does Endpoint Index Use `frozenset` for Undirected Edges?

When vertex IDs are strings, integers, or UUIDs, there is not always a natural comparison order to sort two IDs. `frozenset` represents an unordered pair cleanly:

~~~python
assert frozenset(("A", "B")) == frozenset(("B", "A"))
~~~

For directed graphs, endpoint keys are tuples so A → B and B → A stay distinct.

## 9. Checking All Invariants After Updates

A validator should rebuild expected indices from the edge table and compare against stored indices. This catches:

- Missing edges in adjacency.
- Orphaned edge IDs in adjacency.
- Endpoint index entries pointing to deleted edges.
- Edges whose endpoints no longer exist.
- Asymmetric undirected adjacency.

~~~python
def validate_graph(graph):
    vertex_ids = set(graph.vertices)

    if graph.directed:
        assert set(graph.out_adj) == vertex_ids
        assert set(graph.in_adj) == vertex_ids
        expected_out = {v: {} for v in vertex_ids}
        expected_in = {v: {} for v in vertex_ids}
    else:
        assert set(graph.adj) == vertex_ids
        expected_adj = {v: {} for v in vertex_ids}

    expected_endpoints = {}

    for edge_id, edge in graph.edges.items():
        assert edge_id == edge.id
        assert edge.source in vertex_ids
        assert edge.target in vertex_ids
        assert edge.source != edge.target or graph.allow_self_loops

        key = graph._endpoint_key(edge.source, edge.target)
        expected_endpoints.setdefault(key, set()).add(edge_id)

        if graph.directed:
            expected_out[edge.source].setdefault(
                edge.target, set()
            ).add(edge_id)
            expected_in[edge.target].setdefault(
                edge.source, set()
            ).add(edge_id)
        else:
            expected_adj[edge.source].setdefault(
                edge.target, set()
            ).add(edge_id)
            if edge.source != edge.target:
                expected_adj[edge.target].setdefault(
                    edge.source, set()
                ).add(edge_id)

    assert graph.endpoint_index == expected_endpoints

    if graph.directed:
        assert graph.out_adj == expected_out
        assert graph.in_adj == expected_in
    else:
        assert graph.adj == expected_adj

    if not graph.allow_parallel:
        assert all(
            len(edge_ids) <= 1
            for edge_ids in graph.endpoint_index.values()
        )

    return True
~~~

The validator runs in O(V + E) in terms of vertices, edges, and buckets inspected, plus hash key overhead. Avoid calling it after every production operation if that cost is prohibitive; it is invaluable in tests, debugging, and input validation.

## 10. Testing Additions and Removals Across Graph Types

Tests should check not only return values but also all indices after every operation.

### 10.1. Simple Undirected Graph

~~~python
g = Graph(directed=False)
g.add_vertex("A", label="Alpha")
g.add_vertex("B", label="Beta")
g.add_vertex("C", label="Gamma")

g.add_edge("e1", "A", "B", weight=5)
g.add_edge("e2", "B", "C", weight=7)

assert g.neighbors("A") == {"B"}
assert g.neighbors("B") == {"A", "C"}
assert g.edges_between("A", "B") == {"e1"}
assert g.edges_between("B", "A") == {"e1"}
assert validate_graph(g)

assert g.remove_edge("e1")
assert not g.remove_edge("e1")
assert g.neighbors("A") == set()
assert g.edges_between("A", "B") == set()
assert validate_graph(g)
~~~

For undirected edges, querying endpoints by A–B and B–A must return the same set of edge IDs.

### 10.2. Directed Graph

~~~python
g = Graph(directed=True)
for vertex_id in ("A", "B", "C"):
    g.add_vertex(vertex_id)

g.add_edge("ab", "A", "B")
g.add_edge("ba", "B", "A")
g.add_edge("bc", "B", "C")

assert g.successors("A") == {"B"}
assert g.predecessors("A") == {"B"}
assert g.edges_between("A", "B") == {"ab"}
assert g.edges_between("B", "A") == {"ba"}
assert validate_graph(g)

g.remove_edge("ab")
assert g.edges_between("A", "B") == set()
assert g.edges_between("B", "A") == {"ba"}
assert validate_graph(g)
~~~

Two opposite arcs have two separate edge IDs. Deleting one arc must not delete the other.

### 10.3. Parallel Edges

~~~python
g = Graph(allow_parallel=True)
g.add_vertex("A")
g.add_vertex("B")

g.add_edge("road-1", "A", "B", weight=10)
g.add_edge("road-2", "A", "B", weight=12)

assert g.edges_between("A", "B") == {"road-1", "road-2"}
assert validate_graph(g)

g.remove_edge("road-1")
assert g.edges_between("A", "B") == {"road-2"}
assert g.neighbors("A") == {"B"}
assert validate_graph(g)
~~~

The neighbor bucket disappears only when the last edge between A and B is removed.

### 10.4. Self-Loops

~~~python
g = Graph(allow_self_loops=True)
g.add_vertex("A")
g.add_edge("loop", "A", "A")

assert g.neighbors("A") == {"A"}
assert g.incident_edge_ids("A") == {"loop"}
assert validate_graph(g)

g.remove_edge("loop")
assert g.neighbors("A") == set()
assert validate_graph(g)
~~~

In an undirected graph, A's adjacency stores the self-loop edge ID once to avoid deleting twice. When computing degree, apply the convention that a self-loop contributes two.

### 10.5. Deleting a Vertex Under Both Policies

~~~python
g = Graph(directed=True)
for vertex_id in ("A", "B", "C"):
    g.add_vertex(vertex_id)
g.add_edge("ab", "A", "B")
g.add_edge("bc", "B", "C")

try:
    g.remove_vertex("B", policy="restrict")
except ValueError:
    pass

assert "B" in g.vertices
assert validate_graph(g)

assert g.remove_vertex("B", policy="cascade")
assert "B" not in g.vertices
assert "ab" not in g.edges
assert "bc" not in g.edges
assert g.neighbors("A") == set()
assert g.predecessors("C") == set()
assert validate_graph(g)
~~~

RESTRICT fails without altering the graph. CASCADE deletes all incident edges before deleting the vertex.

## 11. Adjacency Lists vs. Adjacency Matrices on Updates

Both representations carry different update costs.

### 11.1. Adjacency List

Each vertex stores its neighbors and incident edges:

~~~text
adj[u] = {v1: {e1, e2}, v2: {e3}}
~~~

Advantages:

- O(V + E) memory.
- Iterating neighbors of u takes O(deg(u)) (or O(out-degree) for directed graphs).
- Adding an edge is typically O(1) average when using hash maps/sets.
- Deleting an edge is O(1) average when the edge ID is known and buckets are sets.
- Deleting a vertex can touch only incident edges instead of scanning all vertex pairs.

Disadvantages:

- Checking whether an edge exists between u and v requires map or endpoint-index lookup.
- With plain lists requiring search/delete of an element, it can take O(deg(u)).
- Multiple buckets must be synchronized in undirected or directed graphs.

### 11.2. Adjacency Matrix

An adjacency matrix uses `A[u][v]` to denote edge/arc presence or store weights:

~~~text
      A  B  C
A     0  1  0
B     1  0  1
C     0  1  0
~~~

Advantages:

- O(1) edge check between two vertices.
- Simple O(1) edge add/remove when updating a cell in an already-allocated matrix.
- Fits dense graphs with fixed vertex sets.

Disadvantages:

- O(V²) space, even when the graph is very sparse.
- Adding a vertex requires growing both rows and columns.
- Deleting a vertex typically removes a row/column and updates ID → index mappings, potentially O(V²).
- A single boolean/weight cell cannot represent parallel edges; each cell must store an edge list or map.

### 11.3. Comparing Update Costs

Let V be vertex count, E be edge count, and d(v) be the number of edges incident to v:

| Operation | Adjacency list + edge IDs | Adjacency matrix |
| --- | --- | --- |
| Add vertex | Average O(1) to create buckets | O(V²) if allocating a new matrix |
| Add edge | Average O(1) | O(1) if both indices exist |
| Check edge u–v | Average O(1) with endpoint index; otherwise degree-dependent | O(1) |
| Remove edge by edge ID | Average O(1) with bucket sets and indices | O(1) if no parallel edges and both indices known |
| Remove vertex | Average O(d(v)) with incident-edge index | O(V²) when compacting rows/columns |
| Space | O(V + E) | O(V²) |

Hash map/set O(1) bounds are average/amortized under standard hashing models. If lists are used for adjacency, deleting an edge ID requires searching for the element in the list.

### 11.4. Deleting Vertices in a Matrix and the Index Problem

If vertex IDs are mapped to indices:

~~~text
vertex_to_index = {A: 0, B: 1, C: 2}
~~~

Deleting B and compacting the matrix can produce:

~~~text
vertex_to_index = {A: 0, C: 1}
~~~

Every reference holding old index 2 must be updated. Never retain edges or caches holding old indices without versioning/remapping.

Some systems use tombstones to mark deleted slots, avoiding immediate matrix compaction. In return, queries and slot allocation must handle empty slots, and the matrix can grow with the total number of vertices ever created.

## 12. Atomicity and Concurrent Updates

In a single-threaded program, update steps can run sequentially. However, in systems with concurrent requests or persistent storage, an add/remove operation must be atomic.

### 12.1. Validate First, Mutate Last

Before writing:

- Check duplicate IDs.
- Check endpoint existence.
- Check self-loop/parallel-edge policy.
- Check attribute types and value ranges.

Only after every condition passes should indices be updated. This minimizes leaving half-finished state on invalid inputs.

The `Graph` class illustrated above assumes a single writer at a time. Validating upfront does not by itself create a transaction or protect against two threads mutating the graph concurrently; if concurrent writes happen, use locks or synchronization covering the entire add/remove operation.

### 12.2. Transactions in Databases

When `vertices`, `edges`, and adjacency indices reside in separate tables, `add_edge` should execute inside a transaction:

~~~text
BEGIN
  validate source/target
  INSERT edge
  INSERT/update adjacency index
  INSERT/update endpoint index
COMMIT
~~~

If any step fails, `ROLLBACK` restores all tables to their pre-operation state.

For `remove_vertex` CASCADE, delete all incident edges and the vertex within the same transaction. If foreign keys are used, `ON DELETE CASCADE` can work when semantics match; external indices/caches outside the database still need updating.

### 12.3. Locks or Concurrency Control

Two concurrent requests might both observe "no edge exists" and both insert an edge into a simple graph. Application-level checks alone are insufficient to prevent race conditions.

Options:

- Unique constraint on the canonicalized endpoint key.
- Transactions with appropriate isolation levels.
- Locks at graph level or endpoint-pair level.
- Compare-and-swap / version checks on snapshot updates.

With in-memory locking, locks must span both validation and all updates to the edge table, adjacency, and endpoint index. Locking individual dictionaries separately can still expose intermediate state to concurrent readers.

For multigraphs, a unique constraint on the endpoint key is inappropriate when parallel edges are allowed; instead, `edge_id` remains unique and `endpoint_index` stores multiple IDs.

### 12.4. Events, Caches, and Secondary Indices

If an update emits events to external systems, emit events only after the main transaction commits. Emitting earlier risks notifying consumers of changes that later roll back.

Adjacency caches or query results must be invalidated/updated alongside the graph's version. Stale caches can expose deleted edges even when primary tables are accurate.

## 13. Attribute Update Operations

Changing a label, weight, or metadata does not always require deleting and re-adding the object.

### 13.1. Updating Vertex Attributes

To change only a label:

~~~python
g.vertices["A"]["label"] = "New Name"
~~~

ID `"A"` stays unchanged, so every edge referencing A remains valid.

### 13.2. Updating Edge Weight

~~~python
g.edges["e1"].weight = 8
~~~

If `endpoint_index` depends only on `source`/`target`, neither adjacency nor `endpoint_index` needs updating. If a secondary weight index exists, it must be updated synchronously.

### 13.3. Changing Endpoints Means Changing the Relationship

If edge `e1` changes from A–B to A–C, never modify only `source`/`target` in the edge table. You must:

1. Remove edge ID from old adjacency buckets.
2. Remove from old `endpoint_index`.
3. Validate that the new endpoint pair is valid and obeys parallel-edge policy.
4. Update `source`/`target` in the edge record.
5. Add to new adjacency buckets and `endpoint_index`.

Implement this via a transaction or a dedicated `rewire_edge` method. Never mutate endpoint fields directly from outside `Graph`.

## 14. Common Mistakes When Adding/Removing

1. **Deleting only from the edge table:** adjacency retains orphaned edge IDs.
2. **Deleting only from adjacency:** `endpoint_index` still reports the edge exists.
3. **Deleting a vertex before collecting incident edges:** loses the path to locate edges needing cleanup.
4. **Iterating a bucket while deleting from that same bucket:** can skip elements or raise iterator errors.
5. **Deleting the entire bucket when parallel edges remain:** drops still-active edges.
6. **Treating a self-loop as two distinct edges:** can attempt deleting the same edge ID twice.
7. **Conflating opposite arcs:** deleting u → v can accidentally delete v → u.
8. **Failing to validate endpoints before mutating:** creates dangling edges.
9. **Overwriting duplicate vertex IDs:** swaps object identity while existing edges still reference the ID.
10. **Forgetting to remove from `in_adj` when deleting an arc:** predecessor queries return deleted edges.
11. **Forgetting to update auxiliary indices when rewiring:** edge table and endpoint index drift out of sync.
12. **Assuming hash O(1) is strict worst-case:** hash map/set costs are average/amortized.
13. **Not defining RESTRICT vs. CASCADE:** callers and graph implementation disagree on vertex deletion.
14. **Updating multiple tables without a transaction:** mid-operation errors leave partial updates.
15. **Emitting events before commit:** consumers receive changes that were rolled back.

## 15. Self-Check

**Question 1.** Why does a graph often need both an edge table and an adjacency index?

**Question 2.** Name at least four invariants to preserve when updating a graph.

**Question 3.** When adding arc u → v, which indices must be updated?

**Question 4.** Why must an undirected edge's endpoint key be independent of endpoint order?

**Question 5.** Why must edge deletion in a multigraph use edge IDs?

**Question 6.** When deleting a self-loop in a directed graph, which indices must it be removed from?

**Question 7.** Distinguish RESTRICT and CASCADE policies for vertex deletion.

**Question 8.** Why must `remove_vertex` take a snapshot of incident edge IDs before deleting?

**Question 9.** When is a neighbor bucket removed from the adjacency list?

**Question 10.** How do an adjacency list and an adjacency matrix differ in memory and vertex deletion?

**Question 11.** Why should a validator rebuild expected indices from the edge table?

**Question 12.** Why are application-level duplicate checks insufficient in concurrent systems?

**Question 13.** Does updating an edge's weight require updating `endpoint_index`?

**Question 14.** Changing an edge's endpoints requires updating which structures?

**Question 15.** Why should events be emitted only after a transaction commits?

**Question 16.** If an adjacency list uses plain lists instead of sets, what can deleting one edge ID cost?

<details>
<summary>Answer Hints</summary>

1. The edge table stores each edge's identity/attributes; the adjacency index enables efficient neighbor queries.
2. Unique vertex IDs; all endpoints exist; each edge appears properly in adjacency; endpoint index matches edge table; undirected adjacency is symmetric.
3. Edge table, `out_adj[u][v]`, `in_adj[v][u]`, and `endpoint_index[(u,v)]`.
4. Because `{u,v}` and `{v,u}` are the same undirected edge.
5. Because multiple edges can share endpoints; deleting by pair cannot identify a specific edge.
6. `out_adj[u][u]`, `in_adj[u][u]`, endpoint index, and edge table; each index updated once.
7. RESTRICT rejects if edges remain; CASCADE automatically deletes incident edges before deleting the vertex.
8. `remove_edge` mutates buckets being iterated; a snapshot avoids iterator errors and ensures no IDs are missed.
9. When no edge IDs remain in the bucket.
10. Adjacency lists use O(V+E) and delete vertices via incident edges; matrices use O(V²) and vertex deletion usually shifts rows/columns in O(V²).
11. To catch both missing entries and orphaned entries, rather than merely checking what indices currently hold.
12. Two requests can pass validation before either writes; unique constraints, transactions, or locks are needed.
13. No, if `endpoint_index` depends only on the two endpoints; any weight-based indices (if present) must update.
14. Old adjacency, old endpoint index, edge record, new adjacency, and new endpoint index; all updated consistently.
15. If a transaction rolls back after emitting an event, consumers observe an uncommitted change.
16. O(deg(u)) to locate the edge ID in the list, plus shifting/removing elements depending on implementation.

</details>

## Key Takeaways

Adding or removing vertices or edges updates **multiple representations of the same graph**. The edge table stores canonical edges; adjacency indices serve neighbor queries; the endpoint index serves vertex-pair lookups. Every operation must keep indices synchronized without leaving orphaned edges or references to deleted vertices.

When adding an edge, validate IDs, endpoints, self-loops, and parallel edges before mutating. When removing an edge, read endpoints from the edge record and clean up every related index. When removing a vertex, explicitly choose RESTRICT or CASCADE and snapshot incident edges before deletion. Adjacency lists suit sparse graphs and degree-scaled updates; adjacency matrices suit dense graphs with stable vertex sets. In persistent or concurrent systems, use transactions, constraints/locks, and post-commit events to maintain consistency.
