# Vertices, Edges, Arcs, and Choosing Identifiers for Objects

> **Module:** COMPUTER_SCIENCE_DATA_STRUCTURES  
> **Scope:** Build data structure foundations across arrays, linked lists, stacks, queues, hash tables, trees, heaps, and graphs. Learn invariants, operations, and time/space complexity to choose the right structure for each problem.  
> **Chapter:** Graph Representations

## Learning Objectives

After this lesson, you will be able to:

1. Model a graph using a set of vertices and a set of edges/arcs.
2. Distinguish between a **vertex**, an **undirected edge**, and a **directed arc**.
3. Determine when the order of the two endpoints matters.
4. Recognize self-loops, parallel edges, and graph variants.
5. Distinguish between an object's identity, display label, and attributes.
6. Choose stable IDs for vertices and edges in real-world data.
7. Model business objects as vertices and their relationships as edges/arcs.
8. Implement a basic graph model in Python and validate data invariants.

## 1. What Objects and Relationships Do Graphs Describe?

A road network has cities and roads connecting them. A social network has users and follow relationships. A software dependency system has packages and "A needs B" relationships. These problems share the same structure:

- There is a set of **objects** to model.
- There is a set of **relationships** between objects.
- We want to query, analyze, or transform those relationships.

A **graph** is a mathematical model consisting of vertices and edges/arcs connecting the vertices.

General notation:

~~~text
G = (V, E)
~~~

Where:

- V (vertex set) is the set of vertices.
- E (edge set) is the set of edges or arcs, depending on the graph type.

Road network example:

~~~text
V = {Hanoi, Hai Phong, Da Nang, Hue}
E = {
    {Hanoi, Hai Phong},
    {Da Nang, Hue}
}
~~~

Each city is a vertex. Each road is modeled as an edge connecting two vertices.

The key point is that a graph describes **relationships**, not just a list of objects. If we only store a list of cities without storing road connections, we do not yet have a road network.

## 2. Vertex: An Object Placed in the Graph

A **vertex** is an entity that the problem treats as a node in the network.

Examples:

| Problem | Vertex represents |
| --- | --- |
| Social network | User |
| Map | Intersection, city, or location |
| Computer network | Router, switch, or server |
| Software dependencies | Library package or task |
| Workflow | Step or state |
| Biology | Protein, gene, or metabolite |

### 2.1. A Vertex Should Represent an Unit with Clear Identity

Suppose a system has two people both named "An". If the name is used as the identifier, the two people could be mistakenly merged into a single vertex.

~~~text
Person A: id = user-104, name = An
Person B: id = user-287, name = An
~~~

These are two different vertices because their IDs differ, even though their display labels are identical.

### 2.2. Vertices Can Carry Attributes

In addition to an ID, a vertex may have:

- Display name.
- Object type.
- Geographic coordinates.
- Operational status.
- Creation timestamp.
- Application-specific metadata.

Example:

~~~python
vertex = {
    "id": "station-17",
    "label": "Central Station",
    "kind": "rail_station",
    "latitude": 10.776,
    "longitude": 106.701,
}
~~~

Attributes help describe the object, while `id` identifies which object is being referenced.

## 3. Undirected Edge: A Directionless Relationship

In an undirected graph, an edge connects two vertices without assigning a direction from one end to the other.

~~~text
A ----- B
~~~

We write the edge between u and v as:

~~~text
{u, v}
~~~

Both endpoints play an equal role:

~~~text
{u, v} = {v, u}
~~~

For a simple undirected graph, the edge set can be viewed as a set of **unordered** vertex pairs:

~~~text
E ⊆ {{u, v} | u, v ∈ V and u != v}
~~~

The condition `u != v` excludes self-loops; if the model allows self-loops or parallel edges, the edge definition must be extended.

Examples:

- Two cities connected by a two-way road.
- Two people who are friends in a symmetric relationship.
- Two devices connected by an undirected link.

If A is a friend of B, the relationship simultaneously expresses that B is a friend of A. Therefore, an undirected edge is a natural model.

### 3.1. Endpoints of an Edge

The two vertices connected by an edge are called its **endpoints**. The edge e = {u, v} is incident to both u and v.

In a simple graph, an edge connects two distinct vertices, and there is at most one edge between a pair of vertices.

### 3.2. Degree of a Vertex

In an undirected graph, the **degree** of vertex v is the number of edges incident to v. If there is a self-loop at v, the loop is counted twice toward the degree by undirected graph convention.

Example:

~~~text
    A
   / \
  B---C
      |
      D
~~~

- deg(A) = 2.
- deg(B) = 2.
- deg(C) = 3.
- deg(D) = 1.

Handshaking lemma:

~~~text
Σ deg(v) = 2|E|
~~~

Each undirected edge contributes one unit of degree to each endpoint, so the total degree equals twice the number of edges (with a self-loop contributing two to the same vertex).

## 4. Directed Arc: A Relationship with Direction

In a directed graph, the relationship goes from a source vertex to a target vertex.

~~~text
A ----> B
~~~

We write an arc from u to v as:

~~~text
(u, v)
~~~

The order of the two endpoints matters:

~~~text
(u, v) != (v, u)
~~~

For a simple directed graph, the arc set is a set of **ordered** pairs:

~~~text
A ⊆ V × V
~~~

If self-loops are disallowed, pairs (u, u) are excluded. If multiple arcs in the same direction between a pair of vertices are allowed, each arc must be stored as a separate object.

Examples:

- A following B on a social network does not mean B follows A.
- Task A depending on B does not mean B depends on A.
- A one-way route from u to v does not automatically allow traveling from v back to u.

### 4.1. Source and Target Vertices

For arc (u, v):

- u is the **source vertex (tail/source)**.
- v is the **target vertex (head/target)**.

For a vertex in a directed graph:

- **In-degree:** the number of arcs entering the vertex.
- **Out-degree:** the number of arcs leaving the vertex.

Example:

~~~text
A ----> C <---- B
        |
        v
        D
~~~

- A has out-degree 1, in-degree 0.
- B has out-degree 1, in-degree 0.
- C has in-degree 2, out-degree 1.
- D has in-degree 1, out-degree 0.

Both the sum of in-degrees and the sum of out-degrees equal the number of arcs:

~~~text
Σ indegree(v) = |E|
Σ outdegree(v) = |E|
~~~

### 4.2. Do Not Replace Arcs with Undirected Edges

If an application stores arc A → B and then queries B → A, the result must depend on whether the reverse arc exists.

Dropping direction loses important information. In a dependency graph, doing so can invert execution order; in a social network, it can turn a one-way follow relationship into a two-way friendship.

## 5. Undirected and Directed Graphs: Choosing by Semantics

| Question about the relationship | Suitable model |
| --- | --- |
| Are two people friends with each other? | Undirected edge, if friendship is mutually confirmed |
| Does A follow B? | Directed arc A → B |
| Does the road allow two-way traffic? | Undirected edge |
| Does the route only allow travel from A to B? | Arc A → B |
| Does package A require package B before running? | Dependency arc under a clearly defined convention |
| Do two devices have a symmetric physical link? | Undirected edge |

A real-world relationship may require multiple different graphs depending on the question. For instance, a road system might have an undirected graph for physical connectivity and a directed graph for traffic flow direction.

## 6. Self-Loops and Parallel Edges

Not every graph is restricted to a single edge between two distinct vertices.

### 6.1. Self-Loop

A self-loop is an edge/arc connecting a vertex to itself:

~~~text
   ┌───┐
   v   |
   A --┘
~~~

In a directed graph, a self-loop at u is the arc (u, u). In an undirected graph, a self-loop is the edge {u, u}.

A self-loop can signify:

- A state that can transition back to itself.
- A server sending events to itself.
- A vertex with a self-referential relationship.

Simple undirected graphs typically disallow self-loops. More general models may allow them.

### 6.2. Parallel Edges

Two or more parallel edges are distinct edges connecting the same pair of vertices.

~~~text
A ===== B
 \_____/
~~~

For example, between two cities there are multiple different routes; between two servers there are multiple independent physical connection channels.

If edges are identified solely by their endpoint pair, individual routes cannot be distinguished. When each route must be preserved, every edge must have its own ID.

### 6.3. Common Graph Types

| Type | Directed | Self-loops | Parallel edges/arcs |
| --- | --- | --- | --- |
| Simple undirected graph | No | No | No |
| Undirected multigraph | No | By definition | Yes |
| Undirected pseudograph | No | Yes | Possible |
| Simple directed graph | Yes | Usually no | No |
| Directed multigraph | Yes | By definition | Yes |

Terminology and conventions for self-loops/parallel edges can vary across texts. When designing an API, explicitly document which cases the model allows.

## 7. Weighted Edges and Attributes

An edge/arc can carry additional data:

- Distance or travel time.
- Data transmission cost.
- Link capacity.
- Reliability.
- Relationship type.
- Validity start/end timestamps.

A weighted graph is often written as:

~~~text
G = (V, E, w)
~~~

Where w maps each edge/arc to a weight value.

Example:

~~~text
Hanoi ---- 120 km ---- Hai Phong
~~~

Weight is an attribute of a **specific relationship**, not the identity of the two cities. If there are two routes between the same two cities, each route can have a different weight.

### 7.1. Do Not Equate Weight with Edge ID

Two edges can have the same weight yet still be two different objects. Conversely, an edge can have its weight updated while keeping its identity intact.

~~~text
edge_id = road-701
source  = city-01
target  = city-09
weight  = 120
~~~

If tomorrow the route is re-measured as 118 km, the ID `road-701` can still remain unchanged because it is still the same route.

## 8. Identity, Label, and Attributes Are Three Distinct Concepts

This is an important design decision when turning business data into a graph.

### 8.1. Identity

Identity answers the question: **is this the exact same object?**

A good ID is usually:

- Unique within the chosen scope.
- Stable over the object's lifecycle.
- Independent of mutable display names.
- Usable as a reference from edges, auxiliary tables, or other systems.

Examples: `user-104`, `station-17`, a UUID, or a database primary key.

### 8.2. Label

A label is a human-readable display name:

~~~text
id    = station-17
label = Central Station
~~~

Labels can be duplicated or changed. Renaming a station should not break edges referencing that station.

### 8.3. Attributes

Attributes describe an object's state or data:

~~~text
id       = station-17
label    = Central Station
status   = active
platform = 6
~~~

Changing `status` or the platform count does not mean creating a new vertex.

### 8.4. Comparison Table

| Component | Question answered | Should it change often? | Used as reference key? |
| --- | --- | --- | --- |
| ID | Which object? | Should not | Yes |
| Label | What name to display? | Can | Usually not |
| Attribute | What properties/state does the object have? | Can | Not by default |

Do not use names, emails, coordinates, or weights as IDs merely because they currently appear unique. Consider whether the value could change, be reused, or be normalized differently in the future.

## 9. Choosing Identifiers for Vertices

### 9.1. Natural Key

A natural key is an attribute inherent to the business domain used to identify an object, for example:

- The ISBN of a book edition.
- An IATA airport code.
- A standardized product code in a system.

Advantages:

- Carries business meaning.
- Can be shared across multiple systems.
- Easy to read and reconcile data.

Risks:

- Can change when business rules change.
- May be reused or not globally unique.
- May suffer from case, whitespace, or normalization issues.

Use a natural key only when the business contract guarantees the required uniqueness and stability.

### 9.2. Surrogate Key

A surrogate key is a system-assigned ID, such as an auto-incrementing integer or a UUID:

~~~text
vertex_id = 8f1a... (UUID)
~~~

Advantages:

- Independent of display names or attributes.
- Easy to keep stable when the object's info changes.
- Well-suited as a reference key between vertices and edges.

Disadvantages:

- Carries no inherent business meaning.
- Requires a mechanism to generate and guarantee uniqueness.
- UUIDs are longer than small integers in some storage layouts.

### 9.3. Local IDs and Global IDs

ID `42` may be unique within one graph but collide with `42` in another graph. If multiple graphs are merged or cross-referenced, you need to:

- Use a global UUID; or
- Use a `(namespace, local_id)` pair; or
- Use an ID prefixed with the system/tenant.

Example:

~~~text
(tenant-a, 42)
(tenant-b, 42)
~~~

Two identical local IDs still identify two different vertices because their namespaces differ.

### 9.4. Do Not Use Array Positions as Long-Term IDs

In a temporary structure, an index can serve as an internal ID:

~~~python
vertices = ["A", "B", "C"]
# A -> 0, B -> 1, C -> 2
~~~

However, if an element in the middle is deleted and the array is compacted, the indices of subsequent vertices can shift. When edges store old indices, relationships will point to the wrong objects.

If using indices to optimize memory, maintain a mapping table from stable IDs to current indices and update all references upon reorganization.

## 10. Choosing Identifiers for Edges/Arcs

For simple graphs, an endpoint pair is sometimes enough to identify an edge. For multigraphs or edge data with an independent lifecycle, assign a separate ID to each edge.

### 10.1. When Is an Endpoint Pair Enough?

If:

- Parallel edges are not allowed.
- There are no self-loops.
- Each pair of endpoints has at most one relationship.
- No independent reference to the edge is needed from other systems.

Then an undirected edge can be identified by a canonicalized pair:

~~~text
key({u, v}) = (min(u, v), max(u, v))
~~~

For a directed arc, preserve the order:

~~~text
key((u, v)) = (u, v)
~~~

### 10.2. When Is an `edge_id` Needed?

If two cities have multiple routes, or two people have multiple different kinds of relationships, the vertex pair is no longer unique.

~~~text
edge_id = route-17
source  = city-A
target  = city-B
kind    = highway
weight  = 12.5
~~~

Another route between A and B has ID `route-29`. Both share the same endpoints yet are two different edges.

### 10.3. Undirected Edges Need Endpoint Canonicalization When Forming Keys

If using a tuple as a key for an undirected edge, `(u, v)` and `(v, u)` must be treated as the same pair:

~~~python
def undirected_pair(u, v):
    return (u, v) if u <= v else (v, u)
~~~

This function assumes IDs are comparable and forbids incompatible ID types. If IDs are UUIDs/strings, they can be canonicalized using a defined stable ordering.

For directed arcs, **do not sort the two endpoints**:

~~~python
directed_key = (source, target)
~~~

Accidentally canonicalizing arcs like undirected edges will merge A → B and B → A into a single relationship.

## 11. Modeling Objects in Python

Using `dataclass` helps clearly separate ID, label, and attributes:

~~~python
from dataclasses import dataclass, field
from typing import Any


@dataclass
class Vertex:
    id: str
    label: str
    attributes: dict[str, Any] = field(default_factory=dict)


@dataclass
class Edge:
    id: str
    source: str
    target: str
    weight: float | None = None
    attributes: dict[str, Any] = field(default_factory=dict)
~~~

In this model:

- `Vertex.id` is the vertex's identity.
- `Vertex.label` is solely for display.
- `Edge.id` distinguishes individual relationships when needed.
- `source` and `target` reference the IDs of the two vertices.
- The `directed` configuration of `Graph` determines whether `source`/`target` order matters.
- `weight` and `attributes` describe the relationship.

For large applications, it is often better to separate directed/undirected into two edge types or two distinct graph classes to avoid checking flags on every operation.

### 11.1. A Minimal Graph with Reference Validation

~~~python
class Graph:
    def __init__(self, directed=False, allow_parallel=False,
                 allow_self_loops=False):
        self.directed = directed
        self.allow_parallel = allow_parallel
        self.allow_self_loops = allow_self_loops
        self.vertices = {}
        self.edges = {}
        self._endpoint_index = {}

    def add_vertex(self, vertex):
        if vertex.id in self.vertices:
            raise ValueError("duplicate vertex id")
        self.vertices[vertex.id] = vertex

    def _endpoint_key(self, source, target):
        if self.directed:
            return (source, target)
        return tuple(sorted((source, target)))

    def add_edge(self, edge):
        if edge.id in self.edges:
            raise ValueError("duplicate edge id")

        if edge.source not in self.vertices:
            raise KeyError("unknown source vertex")
        if edge.target not in self.vertices:
            raise KeyError("unknown target vertex")

        if edge.source == edge.target and not self.allow_self_loops:
            raise ValueError("self-loops are not allowed")

        key = self._endpoint_key(edge.source, edge.target)
        if not self.allow_parallel and key in self._endpoint_index:
            raise ValueError("parallel edges are not allowed")

        self.edges[edge.id] = edge
        self._endpoint_index.setdefault(key, []).append(edge.id)
~~~

This is a core model illustrating IDs and contract checks:

- Vertex IDs and edge IDs must be unique within the graph.
- An edge can only be added when both endpoints already exist.
- Self-loops and parallel edges are controlled via configuration.
- For undirected graphs, the endpoint key is canonicalized; for directed graphs, order is preserved.

This code does not yet implement vertex/edge deletion or an adjacency index for neighbor queries. When deleting a vertex in a real application, you must specify how incident edges are handled: reject if edges remain, or delete those edges in the same consistent operation.

### 11.2. Usage Example

~~~python
graph = Graph(directed=False)

graph.add_vertex(Vertex("city-a", "Hanoi"))
graph.add_vertex(Vertex("city-b", "Hai Phong"))

graph.add_edge(Edge(
    id="road-01",
    source="city-a",
    target="city-b",
    weight=120.0,
))
~~~

If `city-a`'s label changes from "Hanoi" to another label, edge `road-01` still points to the right vertex because it references the ID.

### 11.3. Checking Direction and Parallel Edges

An undirected graph disallows parallel edges under the default configuration. Therefore, adding an edge with reversed endpoints and a different ID is still considered a duplicate:

~~~python
try:
    graph.add_edge(Edge(
        id="road-02",
        source="city-b",
        target="city-a",
        weight=125.0,
    ))
except ValueError:
    pass  # The same undirected endpoint pair already exists.
~~~

In a directed graph, two opposite arcs are two different relationships:

~~~python
directed_graph = Graph(directed=True)
directed_graph.add_vertex(Vertex("A", "A"))
directed_graph.add_vertex(Vertex("B", "B"))

directed_graph.add_edge(Edge("arc-1", "A", "B"))
directed_graph.add_edge(Edge("arc-2", "B", "A"))
assert len(directed_graph.edges) == 2
~~~

If the domain requires two separate routes in the same direction between A and B, enable `allow_parallel=True` and assign a distinct `edge_id` to each route.

## 12. Choosing Models for Specific Business Domains

### 12.1. Social Networks

Vertices:

~~~text
user_id, display_name, joined_at
~~~

Arcs:

~~~text
follower_id -> followed_id
~~~

If the platform has bidirectional friendships, they can be modeled separately with undirected edges or two symmetric arcs depending on the queries needed.

Do not use `display_name` as an ID because users can rename themselves or share identical names.

### 12.2. Maps and Transportation

Vertices can be intersections, not necessarily cities. Edges/arcs represent road segments between two intersections.

- Two-way roads: undirected edges or two symmetric arcs.
- One-way roads: arcs.
- Multiple parallel lanes/routes needing distinction: multiple `edge_id`s.
- Weights can be length, time, or cost.

If real-time routing is needed, weights can change while segment IDs remain stable.

### 12.3. Software Dependencies

Vertices are packages/modules. Arcs can represent:

~~~text
package-A -> package-B
~~~

Clearly define whether the arc direction means "A depends on B" or "A must run before B". These two conventions are opposites. Pick one convention and keep it consistent across all algorithms.

Package IDs should distinguish versions if different versions are treated as distinct objects:

~~~text
package = (name, version, registry)
~~~

### 12.4. Computer Networks

Vertices are interfaces, devices, or routers depending on the problem's granularity. Edges can represent physical connections; arcs can represent one-way data flows.

A device has multiple ports. If only `device_id` is used as a vertex, per-port connection info can be lost. When queries need to distinguish ports, model each interface as a vertex or store `port_id` as an attribute/identifier of the endpoint.

## 13. Validating a Graph Model

Before running algorithms on a graph, verify the data invariants:

1. Every vertex ID is unique within its namespace.
2. Every edge ID is unique if edges are individually identified.
3. Both source and target of every edge reference an existing vertex.
4. Undirected edges do not depend on endpoint order.
5. Directed arcs preserve source/target order.
6. Self-loops and parallel edges obey the graph policy.
7. Weights fall within the valid value domain for the algorithm (for example, Dijkstra requires non-negative weights).
8. Labels and attributes are not misused as identities.

### 13.1. Reference Validation in Python

~~~python
def validate_graph(graph):
    for edge_id, edge in graph.edges.items():
        assert edge_id == edge.id
        assert edge.source in graph.vertices
        assert edge.target in graph.vertices

        if not graph.allow_self_loops:
            assert edge.source != edge.target

        key = graph._endpoint_key(edge.source, edge.target)
        assert edge_id in graph._endpoint_index.get(key, [])
~~~

This is a consistency check for the `Graph` structure illustrated in Section 11. If the graph supports deletions/updates, the validator also needs to check the reverse direction from the endpoint index back to the edge table to detect orphaned IDs.

## 14. Common Modeling Mistakes

1. **Using a label as an ID:** renaming can break references; two objects with the same name can be confused.
2. **Treating edges and arcs as the same:** loses relationship direction.
3. **Sorting endpoints of a directed arc:** accidentally equates u → v with v → u.
4. **Using endpoint pairs as IDs in a multigraph:** cannot distinguish multiple edges connecting the same two vertices.
5. **Using weight as an ID:** two relationships can share the same weight, and weights can change.
6. **Using array indices as persistent IDs:** deleting or reordering elements shifts index meanings.
7. **Forgetting to check vertex existence before adding an edge:** creates dangling references.
8. **Not defining self-loop/parallel edge policy:** algorithms and data may interpret them differently.
9. **Confusing symmetric relationships with bidirectional relationships:** two opposite arcs can carry separate attributes/weights.
10. **Choosing the wrong vertex granularity:** e.g., modeling an entire device as one vertex when individual ports must be distinguished.
11. **Not documenting dependency arc direction:** topological sort can produce an inverted execution order.
12. **Conflating local IDs across tenants:** identical IDs can point to different objects.

## 15. Practice Exercises

**Question 1.** What components make up a graph G = (V, E)?

**Question 2.** What does a vertex represent in a graph model?

**Question 3.** How does an undirected edge {u, v} differ from a directed arc (u, v)?

**Question 4.** In a directed graph, what are the source and target of arc (u, v)?

**Question 5.** Define in-degree and out-degree.

**Question 6.** What is a self-loop? How does a simple undirected graph typically handle self-loops?

**Question 7.** What are parallel edges and when is a separate `edge_id` needed?

**Question 8.** Why shouldn't a label be used as an ID by default?

**Question 9.** Distinguish between identity, label, and attributes.

**Question 10.** When is an endpoint pair sufficient to identify an undirected edge?

**Question 11.** Why must directed arcs not be canonicalized by sorting their two endpoints?

**Question 12.** What are the pros and cons of natural keys versus surrogate keys?

**Question 13.** Why is an array index not a durable ID if the array supports deletion/compaction?

**Question 14.** If a route changes its weight, does its `edge_id` need to change?

**Question 15.** If two devices have multiple ports and the problem needs to distinguish per-port connections, how should it be modeled?

**Question 16.** For the relationship "A depends on B", what needs to be clarified before using arcs in an algorithm?

<details>
<summary>Answer Hints</summary>

1. V is the vertex set; E is the set of edges/arcs connecting vertices.
2. A vertex represents an entity that the problem treats as a node in the network.
3. An undirected edge has unordered endpoints; a directed arc has a source and target, so (u, v) differs from (v, u).
4. u is the source/tail; v is the target/head.
5. In-degree is the number of incoming arcs; out-degree is the number of outgoing arcs.
6. A self-loop connects a vertex to itself. Simple undirected graphs usually disallow self-loops.
7. Distinct edges connecting the same pair of vertices. Use a separate `edge_id` when routes/relationships must be distinguished or referenced independently.
8. Labels can collide or change; using them as IDs easily causes mix-ups or broken references.
9. Identity identifies the object; label is the display name; attributes describe properties/state.
10. When there are no self-loops or parallel edges, each vertex pair has at most one edge and no separate edge reference is needed.
11. Because source/target order carries meaning; sorting erases direction.
12. Natural keys carry domain meaning but can change or lack global uniqueness; surrogate keys are stable and system-assigned but require an ID generation mechanism.
13. When deleting/compacting elements, indices can shift and old references point to different objects.
14. Not necessarily. If it is still the same route, `edge_id` can remain unchanged; weight is an updated attribute.
15. Model each interface/port as a vertex, or model endpoints with an explicit `port_id`.
16. The arc direction convention: whether A → B means A depends on B or A must execute before B.

</details>

## Key Takeaways

Graphs model objects as **vertices** and relationships as **edges/arcs**. Undirected edges have unordered endpoints, whereas directed arcs distinguish source and target. Whether self-loops and parallel edges are allowed depends on the graph type and data contract.

When modeling, separate **identity** (stable ID), **label** (display name), and **attributes** (properties). Use endpoint pairs to identify edges only when the graph guarantees no parallel edges; if individual relationships must be distinguished, assign a separate `edge_id`. Choosing the right direction semantics, vertex granularity, and ID namespace from the start keeps graph representations and algorithms consistent.
