# Serializing Cyclic Graphs While Preserving Node Identity

## 1. Why Must Graph Serialization Handle Identity?

A graph in a program is often represented by node objects holding references to other nodes. For instance, node A can point to B and C; both B and A can point to the same node C.

When saving a graph to JSON, sending it over a network, or writing to a file, we must convert in-memory object structures into transmittable data. This process is **serialization**. The reverse process, turning stored data back into in-memory objects, is **deserialization**.

Graphs introduce three situations that ordinary recursive tree serialization fails to handle properly:

1. **Cycles:** A points to B, and B points back to A.
2. **Shared references:** A and B both point to the same object C.
3. **Self-loops:** A points to A itself.

Simply nesting child objects inside parent objects causes cycles to recurse infinitely. Duplicating a shared node's contents everywhere it appears yields two separate C objects after decoding, losing original identity and structure.

The solution is assigning **a unique ID per node** and storing edges as **references to IDs**. When decoding, instantiate all nodes first and wire up edges afterward. This preserves cycles, self-loops, and shared references.

In the **COMPUTER_SCIENCE_DATA_STRUCTURES** module, learners build foundations across arrays, linked lists, stacks, queues, hash tables, trees, heaps, and graphs, emphasizing invariants, operations, and time/space complexity to choose appropriate structures. This lesson in the **Graph Representations** chapter focuses on turning a graph with circular references into serialized storage while faithfully restoring every node's identity.

After this lesson, you will be able to:

1. Distinguish a node's value from the node object's identity.
2. Explain why recursive object nesting fails for cyclic graphs.
3. Design a node format with IDs and edges referencing by ID.
4. Serialize a cyclic graph via traversal with a visited map.
5. Deserialize in two passes to handle forward references and cycles.
6. Preserve self-loops, parallel edges, multiple roots, and shared subgraphs.
7. Analyze time and space complexity in terms of node count and edge reference count.
8. Verify results using object identity comparisons.

## 2. Object Graphs Differ from Nested Trees

A tree has a unique path from the root to every node. When representing a tree as nested objects, each child node typically appears under a single parent node.

General graphs have no such restriction:

- A node can have multiple incoming nodes.
- A node can point to itself.
- Following edges can return to an already-visited node.
- Multiple roots can share references to the same graph region.

Example:

~~~text
A ----> B
|       |
|       v
+-----> C
        |
        +----> A
~~~

In the diagram, A points to B and C; B also points to C; C points back to A. This graph contains a cycle and node C is shared by two paths.

### 2.1. In-Memory Structure

A simple object model:

~~~python
class Node:
    def __init__(self, value):
        self.value = value
        self.edges = []
~~~

Each element in `edges` references another `Node` object. We can view `value` as business data, while the `Node` object itself is an entity with its own identity.

### 2.2. Equal Values Do Not Mean the Same Node

Two objects can carry the same value yet remain two distinct nodes:

~~~python
x = Node("user-7")
y = Node("user-7")

assert x.value == y.value
assert x is not y
~~~

If the graph contains both `x` and `y`, the serializer must assign two different IDs. Using `value` as the ID mistakenly merges two nodes and alters graph structure.

Conversely, if two edges point to `x`, both must point to the same ID. Upon decoding, both edges must reference the exact same `Node` object.

## 3. Object Identity and Serialization IDs

**Identity** answers "is this the exact same object?". In Python, the `is` operator checks identity:

~~~python
a = Node("A")
b = Node("B")

a.edges.append(b)

assert a.edges[0] is b
~~~

`b.value` can be copied into a new object, yet doing so does not make the new object `b` itself.

### 3.1. IDs Serve as Reference Names in the Document

During serialization, assign a unique ID to every node object included in the document:

~~~text
In-memory object              ID in document

object A -------------------> "n0"
object B -------------------> "n1"
object C -------------------> "n2"
~~~

This ID is used in two places:

- The node record's `id` field to define the node.
- The edge's `to` field to reference the target node.

For example, an edge from `n0` to `n2` is stored as `{"to": "n2"}`. There is no need to nest `n2`'s full record inside `n0`.

### 3.2. Internal IDs vs. Long-Term Stable IDs

A serializer can generate IDs like `n0`, `n1`, `n2` in traversal order. These IDs only need to be unique within one document.

Never write Python's `id(object)` directly to a file as a long-term ID. That value is meaningful only within the current process and is not designed to remain stable across runs.

If an application needs to recognize the same entity across multiple saves, use a stable business key such as a UUID or database primary key. Temporary serialization IDs and business IDs can be kept as two separate fields.

## 4. Why Does Recursive Object Nesting Fail on Cycles?

A naive approach converts each node into an object containing all adjacent nodes:

~~~python
def naive_encode(node):
    return {
        "value": node.value,
        "edges": [naive_encode(target) for target in node.edges],
    }
~~~

With A → B → A:

~~~text
naive_encode(A)
  -> naive_encode(B)
       -> naive_encode(A)
            -> naive_encode(B)
                 -> ...
~~~

The algorithm has no stopping point because it keeps revisiting seen objects.

Even when a graph is acyclic, recursive nesting still duplicates shared nodes multiple times:

~~~text
      A       B
       \     /
        \   /
          C
~~~

Serializing C separately inside A and B writes two C records into the document. Deserializing creates two separate objects. The restored graph loses the shared reference.

### 4.1. A Visited Set Is Necessary, Paired with IDs

A visited set prevents traversing a node repeatedly. However, marking visited and skipping subsequent encounters is not enough to reconstruct edges. You must record the visited node's assigned ID so later edges can reference that ID.

Rules:

1. On encountering a new object, issue an ID and create a node record.
2. On encountering an object that already has an ID, reuse the existing ID.
3. Every edge is always written as a reference to the target ID.

## 5. Serialization Format: Node Table and Reference Table

A simple format can consist of three fields:

- `version`: schema version.
- `roots`: list of root node IDs.
- `nodes`: list of node records; each record has an ID, value, and edges.

Example:

~~~json
{
  "version": 1,
  "roots": ["n0"],
  "nodes": [
    {
      "id": "n0",
      "value": "A",
      "edges": [{"to": "n1"}, {"to": "n2"}]
    },
    {
      "id": "n1",
      "value": "B",
      "edges": [{"to": "n2"}]
    },
    {
      "id": "n2",
      "value": "C",
      "edges": [{"to": "n0"}]
    }
  ]
}
~~~

This document defines:

- A is `n0`.
- B is `n1`.
- C is `n2`.
- A points to B and C.
- B also points to C.
- C points back to A.

Reference `n2` appears in two separate edges while only one node record `n2` exists. That is how C's identity is preserved.

### 5.1. Why Is the `roots` Field Needed?

In some problems, a graph has multiple start nodes or multiple disconnected components. The `roots` field identifies which objects are the document's entry points.

When serializing one root, `roots` holds one ID. With multiple roots, the list holds multiple IDs. The list can also repeat an ID if two initial root slots reference the same object and that needs to be preserved.

Not every node has to be reachable from a root in every model. If you want to save an arbitrary disconnected set of nodes, pass all of those nodes in `roots` or define an additional field listing entry points per the application contract.

### 5.2. Edges with Metadata

An edge can also store weight, label, or edge ID:

~~~json
{
  "to": "n2",
  "label": "depends-on",
  "weight": 3.5,
  "edge_id": "e17"
}
~~~

The edge list remains an array. Therefore, two parallel edges both pointing to `n2` can still be stored as two distinct elements, even if their metadata match.

## 6. Serialization Workflow: Traverse and Issue IDs Once

To serialize a cyclic graph, maintain a map from **object identity** to document ID:

\[
id\_by\_identity[id(node)] = node\_id.
\]

In Python, `id(node)` serves strictly as a temporary key during traversal. The final document stores serializer-generated string IDs.

### 6.1. Algorithm

1. Accept the list of roots.
2. Initialize a stack containing the roots.
3. Pop a node from the stack.
4. If the node's identity is already in the map, do not issue a new ID.
5. Otherwise, issue a new ID and append the node to the discovered list.
6. Push target nodes of outgoing edges onto the stack if undiscovered.
7. After discovery finishes, emit a record for each node and convert each edge into its target ID.

~~~text
        roots
          |
          v
        stack
          |
          v
  ID already issued for this node?
       /       \
     Yes        No
     |           |
     |        Issue ID
     |        Save node
     |        Push neighbors onto stack
     \           /
       Continue until stack is empty
                |
                v
       Write node records and edge references
~~~

### 6.2. Why Not Stop at Revisits?

When a node already has an ID, we do not need to explore it again. However, the edge currently being processed must still be recorded in the source node's record using the existing target ID. Consequently:

- Cycles point back to an existing ID.
- Shared references share the same ID.
- Self-loops reference the source node's own ID.

## 7. Python Implementation of Node Model and Serializer

This example uses an edge list where each element is a `(target, label, weight)` tuple. If labels or weights are unused, `None` can be passed.

~~~python
class Node:
    def __init__(self, value):
        self.value = value
        self.edges = []


def add_edge(source, target, label=None, weight=None):
    source.edges.append((target, label, weight))


def serialize_graph(roots):
    roots = list(roots)
    id_by_identity = {}
    ordered_nodes = []
    stack = list(reversed(roots))

    # Discover each object exactly once.
    while stack:
        node = stack.pop()
        identity = id(node)
        if identity in id_by_identity:
            continue

        node_id = f"n{len(ordered_nodes)}"
        id_by_identity[identity] = node_id
        ordered_nodes.append(node)

        # Push reversed so pop order resembles original edge order.
        for target, _label, _weight in reversed(node.edges):
            if id(target) not in id_by_identity:
                stack.append(target)

    # Once discovery completes, every edge target has an ID.
    records = []
    for node in ordered_nodes:
        records.append({
            "id": id_by_identity[id(node)],
            "value": node.value,
            "edges": [
                {
                    "to": id_by_identity[id(target)],
                    "label": label,
                    "weight": weight,
                }
                for target, label, weight in node.edges
            ],
        })

    return {
        "version": 1,
        "roots": [id_by_identity[id(root)] for root in roots],
        "nodes": records,
    }
~~~

The function takes an iterable `roots` and returns a dictionary containing only JSON-serializable values, assuming `value`, `label`, and `weight` are JSON-compatible.

### 7.1. Serialized Graph Covers Only the Reachable Region

Because the algorithm starts from `roots`, it writes only nodes reachable by following edges from at least one root. Objects outside the reachable region are excluded from the document.

If an application needs to save every node in a graph registry, pass all registry nodes as `roots` or design the input to list the exact node set to serialize. Never silently expect the serializer to discover objects unreachable from `roots`.

## 8. Deserialization: Instantiate Nodes First, Connect Edges Second

This is the decisive step for restoring cycles. Reading a record and immediately recursing to construct target nodes hits the same circularity issue when an edge points to a node still being constructed.

Instead, use **two passes**:

**Pass 1 — instantiate every node object**

- Read each record.
- Create a new `Node` from `value`.
- Store it in a `nodes` map by ID.

**Pass 2 — connect edges**

- Re-read each record.
- Look up the source object in the map.
- For each edge, look up the target ID in the map.
- Append a direct reference to the target object into the source's edge list.

~~~text
Document:
n0 -> n1
n0 -> n2
n1 -> n2
n2 -> n0

Pass 1: allocate
nodes["n0"] = Node("A")
nodes["n1"] = Node("B")
nodes["n2"] = Node("C")

Pass 2: wire references
A -> B, C
B -> C
C -> A
~~~

By the time Pass 2 starts, A, B, and C all exist. Thus edge C → A simply looks up `nodes["n0"]`; no re-creation or recursion is needed.

### 8.1. Deserializer Implementation

~~~python
def deserialize_graph(document):
    if not isinstance(document, dict):
        raise ValueError("graph document must be an object")
    if document.get("version") != 1:
        raise ValueError("unsupported graph format version")

    records = document.get("nodes")
    root_ids = document.get("roots")
    if not isinstance(records, list) or not isinstance(root_ids, list):
        raise ValueError("nodes and roots must be lists")

    nodes = {}

    # Pass 1: instantiate exactly one object per ID.
    for record in records:
        if not isinstance(record, dict):
            raise ValueError("node record must be an object")
        node_id = record.get("id")
        if not isinstance(node_id, str) or node_id in nodes:
            raise ValueError("invalid or duplicate node ID")
        if "value" not in record or not isinstance(record.get("edges"), list):
            raise ValueError("node record missing value or invalid edges")
        nodes[node_id] = Node(record["value"])

    # Pass 2: connect edges by looking up allocated IDs.
    for record in records:
        source = nodes[record["id"]]
        for edge in record["edges"]:
            if not isinstance(edge, dict):
                raise ValueError("edge record must be an object")
            target_id = edge.get("to")
            if not isinstance(target_id, str) or target_id not in nodes:
                raise ValueError(f"reference to non-existent node: {target_id}")

            target = nodes[target_id]
            source.edges.append((
                target,
                edge.get("label"),
                edge.get("weight"),
            ))

    # Restore exact order and any repeated IDs in roots.
    roots = []
    for root_id in root_ids:
        if not isinstance(root_id, str) or root_id not in nodes:
            raise ValueError(f"non-existent root ID: {root_id}")
        roots.append(nodes[root_id])

    return roots
~~~

Each ID produces exactly one object in `nodes`. All edges and roots look up into this same map, so all references to the same ID receive the exact same object.

### 8.2. Why Validate Duplicate IDs and Missing References?

If two records share ID `n0`, the map can overwrite one node with another. If an edge references an ID missing from `nodes`, the restored graph will have a dangling edge. Deserializers should therefore reject malformed documents rather than guessing.

## 9. Complete Example: Cycles, Shared References, and Self-Loops

Create three nodes:

- A points to B and C.
- B points to C.
- C points back to A and self-loops to C itself.

Edges:

~~~text
A -> B
A -> C
B -> C
C -> A
C -> C   (self-loop)
~~~

Python model:

~~~python
a = Node("A")
b = Node("B")
c = Node("C")

add_edge(a, b, label="a-b", weight=5)
add_edge(a, c, label="a-c", weight=2)
add_edge(b, c, label="b-c", weight=3)
add_edge(c, a, label="c-a", weight=4)
add_edge(c, c, label="self", weight=0)

document = serialize_graph([a, b, a])
~~~

The `roots` list contains `a` twice. This intentionally tests that two root slots hold references to the same object.

### 9.1. Round-Trip Through JSON and Restore

~~~python
import json


encoded = json.dumps(document, ensure_ascii=False, allow_nan=False)
decoded_document = json.loads(encoded)
restored_roots = deserialize_graph(decoded_document)

restored_a = restored_roots[0]
restored_b = restored_roots[1]
restored_a_again = restored_roots[2]
restored_c = restored_a.edges[1][0]
~~~

### 9.2. Verifying Identity, Not Just Values

~~~python
# Both initial root slots point to A.
assert restored_a is restored_a_again

# A -> B and the second root point to the same B.
assert restored_a.edges[0][0] is restored_b

# A -> C and B -> C point to the same C object.
assert restored_a.edges[1][0] is restored_c
assert restored_b.edges[0][0] is restored_c

# C -> A restores the cycle.
assert restored_c.edges[0][0] is restored_a

# C -> C restores the self-loop.
assert restored_c.edges[1][0] is restored_c
~~~

Checking only `value` would let a separate duplicate copy of C with value `"C"` pass the test. Identity comparisons with `is` prove that both edges truly reference the exact same object.

## 10. Structures Preserved

With the node table and ID reference format, we preserve:

| Original feature | Representation | Post-decode check |
| --- | --- | --- |
| Cycle A → B → A | Edge contains ID of existing node | Following edges returns to exact original object |
| Self-loop A → A | Edge has `to` equal to A's ID | `target is source` |
| Shared reference A → C, B → C | Both edges have `to = ID of C` | Both targets are the same object |
| Two nodes with same value | Two records with two IDs | Two distinct objects despite equal values |
| Multiple roots | List of root IDs | Order and repeated references preserved |
| Parallel edges | Multiple elements in `edges` array | Edge count and order preserved |
| Edge weights/labels | Metadata in each edge record | Metadata stays attached to the exact edge |

### 10.1. Parallel Edges and Edge Order

If A has two distinct edges both pointing to B:

~~~json
{
  "id": "n0",
  "value": "A",
  "edges": [
    {"to": "n1", "label": "primary"},
    {"to": "n1", "label": "backup"}
  ]
}
~~~

Do not merge two entries simply because they share the same target ID. They may carry different meanings, and the original adjacency list may depend on edge order.

### 10.2. Undirected Graphs

If the in-memory model stores each undirected edge via two symmetric references, e.g., A has an edge to B and B has an edge to A, the serializer records both entries. The deserializer restores both entries.

This format does not automatically infer an undirected edge from a single reference. If an application stores an undirected edge once in an edge table, define a separate schema and generate both directions according to application rules during decoding.

## 11. Identity Differs from Value and Business Keys

Three concepts must remain separate:

| Concept | Question answered | Example |
| --- | --- | --- |
| Value | What data does the node hold? | `name = "Lan"` |
| Object identity | Do two references point to the same object? | `object A is object B` |
| Business key | Which entity does the system track across saves? | `user_id = "u-104"` |

Two nodes can share the same value yet have different identities. Two objects can be decoded at different times yet carry the same business key. Serialization IDs need only distinguish nodes within one document, unless the schema prescribes using stable business keys.

### 11.1. Never Use Values as Default IDs

Example:

~~~python
first = Node({"name": "Lan"})
second = Node({"name": "Lan"})
~~~

Both nodes have equal values yet may represent two different people or two different records. Taking the JSON of `value` as the ID can mistakenly merge them.

### 11.2. When to Use Business IDs?

If a graph models system entities, UUIDs or primary keys can serve as node IDs, provided those IDs are unique within the document and collision-free.

If the same entity may appear multiple times in the graph yet must map to a single node, business IDs are a good fit. If one entity has multiple contextual versions/nodes, issue distinct node IDs and keep the business key inside `value` or metadata.

## 12. Directed, Undirected, and Weighted Edges

The serializer does not need to understand the mathematical semantics of edges to preserve them. It only needs to record the exact reference list and metadata of each edge.

- Directed graph: each edge record is an arc from source node to target ID.
- Symmetric undirected graph: each side holds a corresponding edge record.
- Weighted graph: `weight` is stored in the edge record.
- Multigraph: retain multiple edge records, even when sharing targets.

For a general schema, additional fields like `edge_id`, `label`, `weight`, `direction`, or `metadata` can be added. This lesson's Python example stores `label` and `weight`; if `edge_id` is added, include it in the edge model, serializer, and deserializer. Version the schema whenever data contracts change.

## 13. Complexity of Serialization and Deserialization

Let:

- V_r: number of nodes reachable from `roots`.
- M_r: total number of edge entries stored across reachable nodes.
- P: total payload size of values and metadata.

### 13.1. Serialization

During discovery:

- Each node is assigned an ID once: expected O(V_r) for the identity map.
- Each edge entry is inspected to locate its target: O(M_r).
- Creating node records and edge references: O(V_r + M_r + P).

Total time:

\[
O(V_r+M_r+P).
\]

Auxiliary space for the identity map, stack, and node list:

\[
O(V_r+M_r)
\]

In this upper bound, the stack may hold O(M_r) references when multiple edges push the same unprocessed node. The output document needs an additional O(V_r+M_r+P) memory to store node records, edge records, and payloads.

### 13.2. Deserialization

Pass 1 creates V_r nodes: O(V_r). Pass 2 processes M_r edge references: expected O(M_r) for dictionary lookups.

Total time:

\[
O(V_r+M_r+P).
\]

Memory for the restored graph, including payloads:

\[
O(V_r+M_r+P).
\]

JSON encoding into bytes/text depends on total document size, typically linear in output size.

### 13.3. Undirected Graphs and Edge Entry Counts

When an undirected edge is stored at both ends in adjacency lists, M_r typically equals 2E_r (excluding special self-loop conventions). Then O(V_r+M_r) is equivalent to O(V_r+E_r), dropping constant factors.

To prevent confusion, serializer complexity analyses should use M for **actual edge references written**, rather than assuming M always equals logical edge count E.

## 14. Auto-Generated IDs and Document Determinism

In the example, IDs are issued in the order nodes are popped from the stack. That suffices for unique references within a single serialization.

However, if `roots` order or `edges` order changes, discovery order can shift and IDs `n0`, `n1`, `n2` can bind to different nodes. The graph structure remains isomorphic, yet the JSON text differs.

### 14.1. When Deterministic Output Is Needed

Some use cases require identical documents across runs:

- Hashing or digitally signing documents.
- Diffing snapshots in version control.
- Content-addressed caching.
- Cross-system data synchronization.

Determinism can be improved by:

1. Using a fixed `roots` order.
2. Using stable edge order or sorting by a deterministic key.
3. Storing persistent business IDs/UUIDs when stability across runs is needed.
4. Canonicalizing payload encoding and JSON field ordering by convention.

Do not sort edges arbitrarily if edge order carries application semantics. In that case, preserve original order and ensure the graph source provides deterministic ordering.

### 14.2. Stable IDs Do Not Replace the Identity Map

If two distinct objects mistakenly carry the same business key due to dirty data, the serializer should detect the conflict or issue separate node IDs. Never silently merge them merely because their business IDs match.

The identity map answers "which Python object has been seen?". The document ID answers "which record represents that object?". These two layers are related yet not necessarily identical.

## 15. Preservation Scope: Nodes, Edges, and Payloads

The schema in this lesson preserves identity of **`Node` objects** and references in `edges`. The `value` field is assumed to be independently serializable data.

For instance, strings, numbers, booleans, null, lists, or JSON-compatible dicts in `value` serialize directly to JSON.

If `value` itself contains an object with circular references, or two nodes' `value` fields point to a shared mutable object, this simple schema does not preserve identity inside `value`. When needed, extend the format so every object requiring identity preservation also gets its own ID and reference.

### 15.1. Edges as Separate Objects

In the `(target, label, weight)` tuple model, edge identity is not preserved the way node identity is. We preserve the count, order, and metadata of each edge entry.

If edges hold independent state or multiple objects reference a shared `Edge` object, introduce an `edges` record table with dedicated `edge_id`s:

~~~json
{
  "edges": [
    {"id": "e0", "from": "n0", "to": "n1", "weight": 5}
  ]
}
~~~

Then edge identities can likewise be preserved using the same two-pass approach.

## 16. Validating Input Documents

Deserialization typically reads from files or networks. Never assume documents are well-formed. Validate at minimum:

1. Is `version` supported?
2. Is `nodes` a list of valid records?
3. Is every node ID properly typed and unique?
4. Does every record have `value` and `edges` matching schema?
5. Does every edge target ID exist?
6. Does every root ID exist?
7. Do edge metadata and payloads match required application types?
8. Are node count, edge count, and payload size within safe bounds?

### 16.1. Distinguish Undeclared IDs from Null Values

If a target ID does not exist, that is a reference error. Never auto-create a dummy empty node or substitute `None`, as doing so masks corrupt data and alters the graph.

### 16.2. Schema Versioning

The `version` field lets applications evolve formats later. For example, version 2 might add node attributes, edge IDs, or new payload types. Deserializers should dispatch by version or reject unsupported versions.

Never change the meaning of an existing field without bumping the version; older programs would misinterpret the data.

## 17. JSON, Pickle, and Trust Boundaries

JSON is a ubiquitous text format, easy to inspect, and does not instantiate arbitrary objects automatically. The ID/reference schema keeps graph structure explicit and cross-language portable.

Python's `pickle` can serialize complex object graphs, yet **never unpickle untrusted data**: unpickling can execute arbitrary code. For inter-service interchange or external inputs, explicit formats like JSON with validation are far safer to control.

JSON is not automatically safe either. Systems still need input size caps, depth/node/edge limits, payload validation, and parse-error handling to prevent resource exhaustion.

## 18. Common Mistakes

| Mistake | Consequence | How to avoid |
| --- | --- | --- |
| Recursively nesting nodes without IDs | Cycles cause infinite recursion | Use node table and edge references |
| Visited set without ID map | Cannot tell which record an edge should point to | Store `identity → node ID` |
| Using `value` as ID | Merges distinct nodes sharing equal values | Issue IDs by object identity |
| Using Python `id(object)` as persistent ID | ID is unstable across processes | Generate document IDs or use business keys |
| Issuing a new ID on every edge encounter | Shared references get duplicated | Issue one ID per object |
| Dropping edges when target is already visited | Loses cycles or shared edges | Still emit edge reference with existing ID |
| Deserializing and wiring edges in one pass | Forward references/cycles lack target object | Two passes: allocate then connect |
| Not checking duplicate IDs | Records overwrite each other | Reject duplicate IDs |
| Not checking target IDs | Creates dangling edges or confusing errors | Validate every reference |
| Saving only one root with multiple entry points | Loses other roots or disconnected parts | Store a `roots` list |
| Merging parallel edges | Loses edges or per-edge metadata | Preserve each edge record |
| Ignoring edge list order when order matters | Changes application behavior | Record and restore exact order |
| Assuming JSON-compatible node values cover all objects | Identity inside payloads can still be lost | Extend schema for payloads needing identity |
| Not versioning the schema | Breaks backward compatibility | Include `version` field and migration rules |

## 19. Round-Trip Test Suite

A solid test suite does more than compare JSON or values. It verifies key identity invariants:

1. Cycles return to the exact original node object.
2. Self-loops point to the source object itself.
3. Two edges sharing a target still point to the same object.
4. Two nodes with equal values remain two distinct objects.
5. Edge order and counts are preserved.
6. Multiple roots and repeated roots are preserved.
7. References to missing IDs are rejected.
8. Duplicate IDs are rejected.

Dedicated test for two nodes with identical values:

~~~python
left = Node("same")
right = Node("same")
root = Node("root")

add_edge(root, left, label="left")
add_edge(root, right, label="right")

restored_root = deserialize_graph(
    serialize_graph([root])
)[0]

restored_left = restored_root.edges[0][0]
restored_right = restored_root.edges[1][0]

assert restored_left.value == restored_right.value
assert restored_left is not restored_right
~~~

### 19.1. Testing Malformed Documents

~~~python
bad_document = {
    "version": 1,
    "roots": ["n0"],
    "nodes": [
        {
            "id": "n0",
            "value": "A",
            "edges": [{"to": "missing"}],
        }
    ],
}

try:
    deserialize_graph(bad_document)
except ValueError:
    pass
else:
    raise AssertionError("must reject missing target reference")
~~~

In real projects, use a test framework and assert specific exception messages/types rather than catching every `ValueError` broadly.

## 20. Mini Project: Saving and Restoring a Service Dependency Map

**Scenario:** A microservice system has services calling one another. A calls B and C; B calls C; C calls back to A for callbacks. Services A and B both reference a shared configuration object C. A service can also have a self-loop when calling an internal endpoint.

### 20.1. Requirements

- Model each service as a `Node`.
- Each edge stores an endpoint label and timeout or weight.
- Serialize from one or more roots.
- Output JSON containing `version`, `roots`, and `nodes`.
- Deserialize back into a fresh object graph.
- Preserve cycles, self-loops, shared references, and parallel edges.
- Reject duplicate IDs, missing roots, and missing edge targets.

### 20.2. Invariants

- Each `Node` object has exactly one ID in the document.
- Every edge target references a declared ID.
- Every ID in `nodes` instantiates exactly one object upon decoding.
- All edges pointing to the same ID resolve to the same object.
- Edge order and metadata are preserved.
- `roots` preserves order and repeated elements.

### 20.3. Test Data

~~~text
roots = [A, B, A]

A -> B  label="http"
A -> C  label="config"
B -> C  label="config"
C -> A  label="callback"
C -> C  label="health-check"
~~~

After a round-trip, verify:

- `roots[0] is roots[2]`.
- `roots[1] is roots[0].edges[0].target`.
- `A -> C` and `B -> C` share the same target object.
- `C -> A` returns to the exact A.
- `C -> C` is a self-loop.

### 20.4. Completion Criteria

The project succeeds when the JSON document has a clear schema, uses two-pass deserialization without edge recursion, preserves all references, rejects malformed data, and passes tests using identity comparisons.

## 21. Practice Exercises and Hints

### Exercise 1 — Cycles

A graph has A → B and B → A. Why does a recursive object-nesting serializer fail to terminate?

**Hint:** Encoding A encounters B which leads back to A; without tracking seen objects, calls continue infinitely.

### Exercise 2 — Shared References

A and B both point to C. If C is serialized as two nested copies, what error appears after deserialization?

**Hint:** The two copies decode into two different objects; shared identity is lost.

### Exercise 3 — Duplicate Values

Two distinct nodes both have `value = "X"`. Can `value` be used as the node ID?

**Hint:** No; it would merge two objects with distinct identities.

### Exercise 4 — Self-Loops

Node A has edge A → A. Which target ID should the reference document record?

**Hint:** A's own ID.

### Exercise 5 — ID Map

What role does the identity map play during serialization?

**Hint:** Records seen objects and their assigned IDs for reuse on subsequent references.

### Exercise 6 — Two-Pass Deserialization

Why must all `Node` objects be created before connecting edges?

**Hint:** So that every target ID, including forward references and cycle back-edges, already has an object in the map.

### Exercise 7 — Duplicate IDs

If two node records share ID `n3`, what should the deserializer do?

**Hint:** Reject the document; never overwrite one object with another.

### Exercise 8 — Missing References

An edge has `to = "n9"` while `nodes` has no `n9`. Why shouldn't an empty `Node` be auto-created?

**Hint:** It is corrupt data; auto-creating masks the error and alters the graph.

### Exercise 9 — Multiple Roots

Why does the schema use a `roots` list instead of a single root ID?

**Hint:** A graph can have multiple entry points or multiple components to preserve.

### Exercise 10 — Repeated Roots

If initial `roots` is `[A, B, A]`, what must hold after deserialization?

**Hint:** `roots[0]` and `roots[2]` must be the exact same object.

### Exercise 11 — Parallel Edges

A has two distinct edges to B with different labels. Can they be merged into one edge?

**Hint:** No, if edge count and per-edge metadata must be preserved.

### Exercise 12 — Undirected Graphs

If an adjacency list stores undirected edges at both ends, does the serializer automatically add the reverse direction?

**Hint:** No; it writes existing edge entries verbatim. Storing each undirected edge once requires its own schema rule.

### Exercise 13 — Python IDs

Why shouldn't `id(object)` be saved into JSON for reuse in a later run?

**Hint:** That value is valid only in the current process, not a persistent ID.

### Exercise 14 — Business IDs

When should UUIDs or primary keys be used as node IDs?

**Hint:** When entities must be recognized across saves and the ID is unique within the dataset.

### Exercise 15 — Complexity

A reachable graph has V_r nodes and M_r edge entries. What is the serialization time bound assuming average O(1) map lookups?

**Hint:** O(V_r + M_r + P), where P is the payload size to encode.

### Exercise 16 — Shared References and Visited

Why is skipping a visited node without writing an edge reference wrong?

**Hint:** The edge from source to the already-visited node vanishes; its existing ID must still be recorded.

### Exercise 17 — Complex Payloads

If a `Node`'s `value` contains an object with circular references, does the current schema preserve identity inside `value`?

**Hint:** No; the schema preserves only `Node` and edge references. Format extensions are needed for such payloads.

### Exercise 18 — Determinism

Why can `roots` and `edges` order change auto-generated IDs `n0`, `n1`?

**Hint:** They change discovery order. Deterministic output requires stable input ordering or persistent IDs.

### Exercise 19 — Version

Why does the document need a `version` field?

**Hint:** So deserializers know which schema is being read to handle compatibility or reject unsupported versions.

### Exercise 20 — Round-Trip

Write a test proving A → C and B → C still point to the same object after serialize/deserialize.

**Hint:** Retrieve both restored targets and `assert target_a is target_b`.

## 22. Checklist and Summary

Before finalizing a graph serializer, check:

1. **Identity:** Are IDs assigned by object identity or by an intentional key?
2. **Uniqueness:** Does every object have exactly one ID in the document?
3. **References:** Do edges store target IDs instead of recursively nesting objects?
4. **Visited:** Are revisited nodes still referenced using their existing IDs?
5. **Cycles:** Are edges pointing back to already-visited nodes tested?
6. **Self-loop:** Is a node pointing to itself tested?
7. **Shared reference:** Do multiple edges to the same target restore the exact same object?
8. **Equal values:** Are distinct objects prevented from merging?
9. **Roots:** Are root order, count, and repeated IDs preserved?
10. **Two-pass decode:** Are all nodes allocated before wiring edges?
11. **Validation:** Are duplicate IDs, missing targets, and missing roots rejected?
12. **Edges:** Are edge order, parallel edges, and metadata preserved?
13. **Payload:** Are values JSON-compatible, and is any internal identity handled?
14. **Version:** Does the schema have versioning and compatibility rules?
15. **Complexity:** Is complexity analyzed in terms of node count and edge reference count?
16. **Trust boundary:** Are input size limits and validation enforced?

### Key Points to Remember

- General graphs can contain cycles, self-loops, and shared references; they cannot be treated as nested trees.
- Equal values do not mean two nodes share the same identity.
- Serializers need an identity map to assign an ID once per object and write edges as ID references.
- Deserializers need two passes: instantiate all nodes, then connect edges.
- Using one node map for wiring edges and restoring `roots` preserves identity.
- Keep individual edge records so parallel edges, order, and metadata are never lost.
- Complexity is O(V_r + M_r + P) with average O(1) map lookups.
- Auto-generated IDs are stable only within one document; use business IDs for long-term identification.

**Conclusion:** Serializing cyclic graphs requires splitting nodes and references into two separate parts. Each node object is assigned a unique ID; edges store only target IDs. When decoding, instantiate all objects first and connect edges via an `ID → object` map. This two-pass procedure restores cycles, self-loops, multiple roots, and shared references without duplicating nodes. Always test with identity comparisons, because value comparisons alone do not prove object structure was preserved.
