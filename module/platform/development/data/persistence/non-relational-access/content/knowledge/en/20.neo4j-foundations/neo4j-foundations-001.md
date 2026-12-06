# Nodes, Directed Relationships, Labels, and Properties in a Graph

> **Module:** `DATA_PERSISTENCE_NON_RELATIONAL_ACCESS` — learn how Java applications access NoSQL document, key-value, wide-column, and graph models using MongoDB, Redis, Cassandra, and Neo4j; practice designing read/write operations while evaluating indexes, consistency, transactions, scaling, and error handling.  
> **Chapter:** Neo4j Foundations. This lesson introduces the components of a **property graph** in Neo4j: **nodes, directed relationships, labels, relationship types, and properties**, from modeling to Cypher queries and access via the Java Driver.

A retail application needs to answer: "Which orders has customer Lan placed, which products does each order contain, and what is the quantity of each product?" With a document database, you might embed a list inside a document or store IDs for follow-up queries. With Redis, you might design keys/Sets around access paths. With Cassandra, you must design tables around query patterns and partition keys. With **Neo4j**, links between entities are represented **directly as directed edges that can hold properties**.

However, a graph model **does not automatically guarantee** valid data, fast queries, or unique relationships. If you create nodes without stable identifiers, use `CREATE` instead of `MATCH/MERGE` without control, or omit tenant filtering, the system can create duplicate customers, link the wrong orders, or traverse the graph with massive fan-out.

**Foundational question:** "Which entities should be nodes, which links should be directed relationships, what do labels/types express, which properties belong on nodes or relationships, and within what boundaries will Java read/write them?"

## 1. Learning Objectives

After this lesson, you will be able to:

1. Distinguish **node**, **relationship** (directed edge), **label** (node label), **relationship type** (edge type), and **property** (key–value data).
2. Explain why a relationship has a **start node, an end node, and exactly one type**; and why an undirected query pattern can still match stored directed edges.
3. Model a Java/NoSQL problem as a simple graph with appropriate business identifiers, labels, types, and properties.
4. Write basic Cypher with `CREATE`, `MATCH`, `WHERE`, `RETURN`, `MERGE`, `SET`, `REMOVE`, `DELETE`, and `DETACH DELETE`.
5. Understand properties on nodes and relationships; distinguish a missing field from `null` and recognize the limitation of storing nested maps/objects as a single property.
6. Read one-way, reverse, directionless, multi-hop, and depth-bounded relationship patterns.
7. Use the Neo4j Java Driver to execute parameterized Cypher, manage sessions/transactions, and read typed results.
8. Recognize the need for uniqueness constraints, tenant isolation, indexes, versioning/idempotency, and performance boundaries when traversing large graphs.
9. Test cases involving wrong relationship direction, duplicate nodes, duplicate edges, missing properties, and unbounded queries.

## 2. Intuition Behind the Property Graph Model

Neo4j organizes data into **nodes** representing entities and **relationships** connecting nodes. Both nodes and relationships can carry **properties**. A node can carry multiple labels, whereas each relationship has one **type**.

Business example:

```mermaid
flowchart LR
    C["Customer\nid=cust-42\nname=Lan"]
    O["Order\nid=ord-104\nstatus=PAID"]
    P["Product\nsku=SKU-7\nname=Keyboard"]
    C -->|"PLACED"| O
    O -->|"CONTAINS\nquantity=2"| P
```

Reading the diagram:

- The `Customer` node represents a customer.
- The `Order` node represents an order.
- The `Product` node represents a product.
- The `PLACED` relationship directed from **Customer → Order** expresses "customer placed order".
- The `CONTAINS` relationship directed from **Order → Product** expresses "order contains product"; the `quantity` property belongs to **the product's line occurrence in the order**, not necessarily to the global product.

### 2.1. Representing with Cypher

```cypher
(c:Customer {id: "cust-42", name: "Lan"})
    -[:PLACED]->
(o:Order {id: "ord-104", status: "PAID"})
    -[:CONTAINS {quantity: 2}]->
(p:Product {sku: "SKU-7", name: "Keyboard"})
```

This is **a graph pattern** illustrating the data shape, not a standalone executable statement. In a real query, add `MATCH` or `CREATE`, along with parameters and conditions identifying the target entities.

### 2.2. How Is a Property Graph Different from Tables or Nested Objects?

| Concept | Neo4j Property Graph | Corresponding Concept in Other Systems |
| --- | --- | --- |
| Entity | Node carrying one or more labels | Row or document |
| Identifier | Business properties and constraints; nodes also have internal identity | Primary key, `_id`, key |
| Link | Relationship with explicit direction and type | Foreign key, reference ID, join |
| Link-specific data | Relationship properties | Join table with extra columns, link object |
| Querying links | Cypher pattern/traversal | JOIN, ID lookup, pre-built query tables |
| Sorting/pagination | `ORDER BY`/`LIMIT` on query results | Data-source query sort/page |

You should not conclude that graphs are always faster than SQL or document databases. Advantage depends on **how data is connected and the actual query paths**, graph size, cardinality, indexes, and how traversal is bounded.

## 3. Node: A Vertex Representing an Entity

A node can represent a customer, account, order, device, system, service, or other domain concept.

In Cypher:

```cypher
(c:Customer {id: "cust-42", name: "Lan"})
```

- `c` is a **variable** used within a statement, not a permanently stored node name in the database.
- `:Customer` is a **label**.
- `id` and `name` are **properties**.
- An actual node exists only after an appropriate creation operation, such as `CREATE`, not merely because you wrote a pattern in documentation.

### 3.1. A Node Can Have Multiple Labels

```cypher
CREATE (c:Customer:VerifiedCustomer {
  tenantId: "tenant-a",
  id: "cust-42",
  name: "Lan"
})
RETURN labels(c) AS labels, c.id AS customerId;
```

The node above carries **two labels**, `Customer` and `VerifiedCustomer`. Labels help with querying, organizing data, building indexes/constraints, and expressing roles or classifications.

**Multiple labels do not mean the node is two copies**. It is still a single node with its identity and properties. In an authorization system, the `VerifiedCustomer` label does not authenticate a user by itself; it is only metadata in the database that must be maintained according to business rules.

### 3.2. A Node Can Have No Labels

A node can have no labels; syntax like `()` can match any node. However, in a large service, **explicit labels** help query by entity type, enforce constraints, govern the model, and avoid scanning the entire graph.

```cypher
MATCH (n)
RETURN count(n) AS nodeCount;
```

This is a query over the entire set of nodes; do not put it on an API hot path just because the syntax is short. For a specific request, start with a label and indexed/constrained properties:

```cypher
MATCH (c:Customer {tenantId: $tenantId, id: $customerId})
RETURN c.name AS name;
```

## 4. Relationship: A Directed, Typed Edge

In a Neo4j property graph, a relationship has:

1. A **start node**.
2. An **end node**.
3. **Exactly one relationship type**.
4. Zero or more properties.

Example:

```cypher
(c)-[:PLACED]->(o)
```

means the `PLACED` relationship is stored with direction **c → o**. When viewed from o back to c:

```cypher
(o)<-[:PLACED]-(c)
```

This is **the same stored direction**, simply written from the opposite end in the pattern.

### 4.1. Three Relationship Matching Patterns

```cypher
// Match PLACED relationship from c to o.
MATCH (c:Customer)-[:PLACED]->(o:Order)
RETURN c.id, o.id;

// Match the same direction, written from the Order side.
MATCH (o:Order)<-[:PLACED]-(c:Customer)
RETURN o.id, c.id;

// Match without constraining direction.
MATCH (a)-[:PLACED]-(b)
RETURN a, b;
```

**Important:** The "undirected" pattern `-[:PLACED]-` only states that **the query may traverse in either direction**; it **does not create an undirected relationship in the database**. Every relationship is still stored with a concrete start node and end node.

If an application needs a symmetric social relation ("two people are friends"), you can:

- Choose **one directed relationship** with a canonical convention and query in both directions when needed.
- Store **two opposite directed relationships** if the domain genuinely needs each direction separately.
- Create an intermediate node to represent a relationship with complex metadata/lifecycle.

The choice must be defined in the model. Do not create both directions just because you think Neo4j has an "undirected edge" type.

### 4.2. A Relationship Must Have a Type, but Cannot Have Multiple Types Simultaneously

`:PLACED`, `:CONTAINS`, `:FOLLOWS`, and `:OWNS` are examples of **relationship types**. Each concrete relationship has **one** type. To express two different behaviors between the same pair of nodes, you can create **two separate relationships**, each with its own type.

Nodes can carry multiple labels; a relationship is not identical in structure to a multi-labeled node.

### 4.3. Self-Loops and Parallel Edges Are Allowed

```cypher
CREATE (u:User {id: "u-self"})
CREATE (u)-[:REFERS_TO]->(u);
```

This is a **self-loop**, a relationship from a node to itself.

Neo4j also allows **multiple relationships** between the same pair of nodes, even with the same type:

```cypher
MATCH (a:User {id: "u1"}), (b:User {id: "u2"})
CREATE (a)-[:FOLLOWS {source: "import"}]->(b)
CREATE (a)-[:FOLLOWS {source: "api"}]->(b);
```

These are two distinct relationships (assuming both nodes exist). If business rules allow only **one follow from A to B**, the application must enforce deduplication rules and not assume the type and endpoints form an automatic unique constraint.

### 4.4. A Relationship Has Its Own Properties

```cypher
MATCH (o:Order {id: "ord-104"})
MATCH (p:Product {sku: "SKU-7"})
CREATE (o)-[line:CONTAINS {
  quantity: 2,
  unitPriceMinor: 1999
}]->(p)
RETURN type(line) AS relationType,
       line.quantity AS quantity;
```

`quantity` and `unitPriceMinor` belong to **the order line**, not to `p.currentPriceMinor` on the product. A product's current price can change, whereas the price applied when placing the order needs a contract snapshot location.

If an order line has its own identity, multiple statuses, vouchers/adjustments, lifecycle, and links to inventory, consider modeling `(:Order)-[:HAS_LINE]->(:OrderLine)-[:FOR_PRODUCT]->(:Product)` rather than packing too much metadata onto a relationship.

## 5. How Do Labels, Relationship Types, and Properties Differ?

These three concepts are easily confused:

| Component | Attached To | Purpose | Examples |
| --- | --- | --- | --- |
| **Label** | Node | Classification or role of a node | `:Customer`, `:VIP` |
| **Relationship type** | Relationship | Expresses the meaning of a link | `:PLACED`, `:CONTAINS` |
| **Property** | Node or relationship | Data values for an entity/link | `name`, `status`, `quantity` |

Example:

```cypher
CREATE (c:Customer:VIP {
  id: "cust-42",
  name: "Lan",
  active: true
})
CREATE (o:Order {
  id: "ord-104",
  status: "PAID"
})
CREATE (c)-[r:PLACED {channel: "web"}]->(o);
```

- `Customer` and `VIP` are labels on c.
- `PLACED` is the type of r.
- `channel` is a property of r.
- `status` is a property of o.

**Modeling guideline:** Use labels for classifications meaningful to querying/indexing/constraints; use properties for specific or frequently changing values; use a relationship type when a kind of connection has independent meaning. There is no rigid formula that fits every domain.

### 5.1. Labels Do Not Replace Authorization

Attaching `:TenantA` to a node **does not automatically prevent** a service for tenant B from reading that node if the query and database permissions allow it. Tenant isolation requires design at identity, query, and security boundaries, not just a tenant-named label.

### 5.2. Types Do Not Replace Direction Rules

`FOLLOWS` is typically directed: A following B does not imply B follows A. `MARRIED_TO` or `CONNECTED_TO` may carry symmetric domain meaning, yet physical storage direction still exists; queries must follow the chosen convention.

### 5.3. Label and Type Names Are Structural Parts of a Query

In standard Cypher patterns, use labels/types fixed in static queries, such as `MATCH (c:Customer)` or `MATCH (a)-[:PLACED]->(b)`. When constructing dynamic queries from user input, **never concatenate strings directly** to inject unvalidated labels, types, or property keys. Libraries or Cypher versions may support certain dynamic syntax, but you still need **allowlists, validation, and authorization**—do not treat value parameter binding as a mechanism permitting arbitrary structural changes.

## 6. Property: Key–Value Data on Nodes and Relationships

A property has a **name** and a **value of a type supported by Neo4j**. Both nodes and relationships can hold multiple properties.

Example creating a node:

```cypher
CREATE (p:Product {
  sku: "SKU-7",
  name: "Mechanical Keyboard",
  active: true,
  stock: 12,
  priceMinor: 1999,
  tags: ["keyboard", "usb-c"],
  listedAt: datetime("2026-11-29T08:00:00Z")
})
RETURN p;
```

Commonly used types include:

- String, Boolean, and numeric types such as integer/float per Neo4j semantics.
- Dates/times and durations using supported temporal functions/types.
- Spatial points when the problem involves location.
- Lists of property values subject to version-specific type and homogeneity rules.

**Do not confuse a property graph with a document store**: Neo4j **does not directly store an arbitrary nested Map/object** as a node property like a BSON document. When complex structure is needed, you can flatten properties, create related nodes, or serialize to a string with its own schema; each option carries trade-offs for querying, updates, and constraints.

### 6.1. A Map Can Be a Parameter Without Being a Property Value

Using a map to populate node fields is valid:

```cypher
CREATE (c:Customer)
SET c += {
  id: "cust-42",
  name: "Lan",
  active: true
}
RETURN c;
```

Here `SET c += map` **spreads the key–value pairs onto the node's properties**. It does not store a nested map object inside a single property.

Example to avoid if intending to store a Map object as a direct property:

```cypher
// Incorrect intent if trying to store a Map object directly as a property:
CREATE (c:Customer {profile: {city: "Hanoi", zip: "100000"}});
```

Instead use flattened properties such as `profileCity`, `profileZip`, or a node pattern `(:Customer)-[:HAS_PROFILE]->(:Profile)` when independent relationships or metadata are needed.

### 6.2. Missing Properties and Null

In Neo4j, setting a property to `null` normally means **removing** that property:

```cypher
MATCH (c:Customer {id: "cust-42"})
SET c.phone = null
RETURN c.phone IS NULL AS hasNoPhone;
```

Similarly:

```cypher
MATCH (c:Customer {id: "cust-42"})
REMOVE c.phone;
```

For non-existent properties, accessing `c.phone` returns `null`; the `IS NULL` predicate checks this state. Do not design contracts that rely on distinguishing "property exists with null value" from "property absent" as in some document stores; if three states are required, model an **explicit status property** or an explicit node/structure.

### 6.3. Properties Do Not Automatically Enforce Business Constraints

Negative `priceMinor`, zero `quantity`, or a meaningless string in `status` can still be written if the application and schema constraints do not prevent them. Some Neo4j editions/versions support additional property type/existence constraints, which must be verified for your deployment. **Property value types in a graph do not replace domain validation**.

## 7. Creating a Sample Graph with CREATE

Consider a small retail model with one customer, one order, and two products.

```cypher
CREATE (c:Customer {
  tenantId: "tenant-a",
  id: "cust-42",
  name: "Lan"
})
CREATE (o:Order {
  tenantId: "tenant-a",
  id: "ord-104",
  status: "PAID",
  createdAt: datetime("2026-11-29T08:00:00Z")
})
CREATE (p1:Product {
  tenantId: "tenant-a",
  sku: "SKU-7",
  name: "Keyboard"
})
CREATE (p2:Product {
  tenantId: "tenant-a",
  sku: "SKU-8",
  name: "Mouse"
})
CREATE (c)-[:PLACED {channel: "web"}]->(o)
CREATE (o)-[:CONTAINS {quantity: 2, unitPriceMinor: 1999}]->(p1)
CREATE (o)-[:CONTAINS {quantity: 1, unitPriceMinor: 799}]->(p2)
RETURN c.id AS customerId,
       o.id AS orderId,
       p1.sku AS firstSku,
       p2.sku AS secondSku;
```

This is an illustrative **multi-clause CREATE statement**. Running it again can create **business-duplicate nodes and relationships** if no uniqueness constraints or idempotency mechanisms exist. Do not paste this raw statement repeatedly in production.

### 7.1. Why Define Explicit Business Identity?

Neo4j manages internal identities and provides functions like `elementId(n)` to reference elements within query contexts. However, **internal IDs are not long-term business identity contracts**; do not store them as durable API IDs or foreign IDs in MongoDB/Redis/Cassandra.

Use stable properties, for example:

```text
Customer: (tenantId, id)
Order:    (tenantId, id)
Product:  (tenantId, sku)
```

Depending on topology and domain partitioning, you can use global UUIDs or compound business keys. Then place uniqueness constraints to protect uniqueness when concurrent writers create nodes.

### 7.2. Avoid Using Names as Identifying Keys

`MATCH (c:Customer {name: "Lan"})` can match **multiple customers**, even within the same tenant; names can also change. Use a stable `id` and `tenantId` from the authenticated context, and use name only as a display property.

## 8. Uniqueness Constraints and Indexes for Nodes

A highly connected graph still needs **schema constraints and indexes** to prevent duplicate nodes and start traversals from the right entry point.

Cypher example on Neo4j versions supporting modern syntax:

```cypher
CREATE CONSTRAINT customer_tenant_id IF NOT EXISTS
FOR (c:Customer)
REQUIRE (c.tenantId, c.id) IS UNIQUE;

CREATE CONSTRAINT order_tenant_id IF NOT EXISTS
FOR (o:Order)
REQUIRE (o.tenantId, o.id) IS UNIQUE;

CREATE CONSTRAINT product_tenant_sku IF NOT EXISTS
FOR (p:Product)
REQUIRE (p.tenantId, p.sku) IS UNIQUE;
```

This is a **schema migration** operation, not something to run on every HTTP request. Constraint creation can fail if existing data violates uniqueness; clean up and reconcile data beforehand.

Time-based queries may benefit from a dedicated index:

```cypher
CREATE INDEX order_status_date IF NOT EXISTS
FOR (o:Order)
ON (o.tenantId, o.status, o.createdAt);
```

Index syntax, naming, and index types depend on the Neo4j version and edition. Do not create indexes on every property by intuition; use `EXPLAIN`/`PROFILE` and real workloads to verify index selection.

### 8.1. Uniqueness Is Scoped by Label and Properties

A constraint on `(c:Customer {tenantId,id})` protects **Customer nodes** on that key pair. It does not automatically prevent another node labeled `ExternalCustomer` or `Supplier` from sharing the same ID unless corresponding constraints exist. When a node has multiple labels, you must design identity rules across labels.

### 8.2. Node Constraints Do Not Automatically Prevent Duplicate Edges

Uniqueness of `Order.id` does not mean an Order has at most one `PLACED` edge or one `CONTAINS` edge per product. Relationship cardinality must be protected by write workflows, state checks, or a model with appropriate identity/constraints. Do not treat node uniqueness as automatic proof of edge uniqueness.

## 9. Reading Data with MATCH and RETURN

`MATCH` expresses **the graph pattern to find**. You can match nodes by label/property and follow relationships from them.

### 9.1. Finding a Customer's Orders

```cypher
MATCH (c:Customer {tenantId: $tenantId, id: $customerId})
      -[:PLACED]->(o:Order)
WHERE o.tenantId = $tenantId
RETURN o.id AS orderId,
       o.status AS status,
       o.createdAt AS createdAt
ORDER BY o.createdAt DESC, o.id DESC
LIMIT $limit;
```

- `$tenantId`, `$customerId`, and `$limit` are **parameters**, never concatenated directly into the query string.
- `MATCH` starts from the identified customer and follows `PLACED` in the stored direction.
- `WHERE` also checks the tenant on Order, preventing cross-tenant leakage if the graph was linked incorrectly.
- `RETURN` projects only the needed scalars rather than returning entire nodes containing PII.
- `ORDER BY`/`LIMIT` define the result contract. Without sorting, order sequence is not guaranteed.

### 9.2. Multi-Step Queries

```cypher
MATCH (c:Customer {tenantId: $tenantId, id: $customerId})
      -[:PLACED]->(o:Order)
      -[line:CONTAINS]->(p:Product)
WHERE o.tenantId = $tenantId
  AND p.tenantId = $tenantId
RETURN o.id AS orderId,
       p.sku AS sku,
       p.name AS productName,
       line.quantity AS quantity,
       line.unitPriceMinor AS unitPriceMinor
ORDER BY o.id, p.sku
LIMIT $limit;
```

The result produces **one row per matched path**, not necessarily one row per Order. An order containing two products produces at least two rows. If the graph has multiple relationships of the same type between the same node pair, the row count may exceed expectations.

### 9.3. Reverse-Direction Queries

To find which orders contain a Product:

```cypher
MATCH (p:Product {tenantId: $tenantId, sku: $sku})
      <-[:CONTAINS]-(o:Order)
WHERE o.tenantId = $tenantId
RETURN o.id AS orderId
ORDER BY o.id
LIMIT $limit;
```

You do not need to create a reverse edge `PRODUCT_IN_ORDER` if the domain only needs to traverse backward over the existing relationship. Cypher supports traversing stored relationships in reverse.

### 9.4. OPTIONAL MATCH When a Link May Be Absent

```cypher
MATCH (c:Customer {tenantId: $tenantId})
OPTIONAL MATCH (c)-[:REFERRED_BY]->(referrer:Customer)
WHERE referrer.tenantId = $tenantId
RETURN c.id AS customerId,
       referrer.id AS referrerId
LIMIT $limit;
```

`OPTIONAL MATCH` behaves like an optional join: if no matching branch exists, variables from that branch can be `null`. Do not confuse it with mandatory `MATCH`, which drops rows lacking the link. Place conditions for the optional part carefully and verify semantics so you do not accidentally filter the result down to only customers who have a referrer.

## 10. CREATE vs. MERGE: Always Create vs. Find or Create

### 10.1. CREATE Always Intends to Create

```cypher
CREATE (c:Customer {
  tenantId: $tenantId,
  id: $customerId,
  name: $name
})
RETURN c;
```

Without a uniqueness constraint, two requests with the same intent can create **two nodes**. If a constraint exists, the second request fails with a unique key error—the application must reconcile data rather than silently ignoring the error or generating random IDs.

### 10.2. MERGE Tries to Match a Pattern; If Unmatched, Creates It

```cypher
MERGE (c:Customer {
  tenantId: $tenantId,
  id: $customerId
})
ON CREATE SET
  c.name = $name,
  c.createdAt = datetime()
RETURN c;
```

`MERGE` operates on **the specified pattern**, not as a "full-object upsert" regardless of metadata. Choose stable identifying properties for the match pattern; use `ON CREATE SET`/`ON MATCH SET` per contract.

If you put `name` in the pattern:

```cypher
MERGE (c:Customer {
  tenantId: $tenantId,
  id: $customerId,
  name: $name
});
```

when `name` changes, the pattern fails to match the existing node and attempts to create another node, or hits the ID uniqueness constraint. Display names **are not identity** and must not be part of a `MERGE` key if the domain allows renaming.

### 10.3. MERGE on an Entire Path Can Cause Unexpected Results

Contrast:

```cypher
// Risky if expecting each endpoint to always be reused:
// MERGE searches for the full pattern before creating unmatched parts.
MERGE (c:Customer {id: $customerId})
      -[:PLACED]->
      (o:Order {id: $orderId});
```

with a controlled design:

```cypher
MATCH (c:Customer {tenantId: $tenantId, id: $customerId})
MATCH (o:Order {tenantId: $tenantId, id: $orderId})
MERGE (c)-[r:PLACED]->(o)
RETURN type(r) AS relationType;
```

The second case **resolves both endpoints first**, then handles only the relationship between those exact two nodes. If an endpoint does not exist, `MATCH` does not implicitly create stub nodes and the query returns no matching record.

**Concurrency note:** `MERGE` handles match/create within a transaction, yet **does not replace all uniqueness guarantees**, especially for relationships lacking proper constraints/identity under competing writers. Verify schema, uniqueness, and retry handling per application contract.

## 11. SET and REMOVE: Changing Labels and Properties Intentionally

### 11.1. Adding or Updating Properties

```cypher
MATCH (c:Customer {tenantId: $tenantId, id: $customerId})
SET c.name = $newName,
    c.updatedAt = datetime()
RETURN c.id AS id, c.name AS name;
```

`SET` sets property values; if a property does not yet exist, it is added. A `SET` on one node does not automatically update related nodes.

### 11.2. Updating with Maps: Patch vs. Full Replacement

```cypher
// Patch properties present in the map, preserving other properties.
MATCH (c:Customer {tenantId: $tenantId, id: $customerId})
SET c += $allowedChanges
RETURN c;
```

`SET c += $allowedChanges` updates the supplied properties; `null` values in the map remove those properties. If `allowedChanges` comes directly from an unvalidated JSON request, a client could modify `tenantId`, `id`, or sensitive roles—a **mass assignment** vulnerability. Always build the map from an allowlist of permitted fields.

Contrast with:

```cypher
// Replaces the entire property set with the map,
// which can wipe out tenantId/id and other metadata.
MATCH (c:Customer {tenantId: $tenantId, id: $customerId})
SET c = $replacementProperties;
```

`SET c = map` replaces **the property set**, not labels or connected relationships. It can erase business IDs or tenant fields and break query contracts. Use it only when genuinely intending to replace the entire validated property set.

### 11.3. Removing Properties and Labels

```cypher
MATCH (c:Customer {tenantId: $tenantId, id: $customerId})
REMOVE c.legacyPhone
SET c:VIP
RETURN labels(c) AS labels;
```

`REMOVE c.legacyPhone` deletes a property. `SET c:VIP` adds the `VIP` label; `REMOVE c:VIP` removes the label without deleting the node or edges. Do not confuse "removing a label" with "deleting an entity".

### 11.4. Updating Relationship Properties

```cypher
MATCH (o:Order {tenantId: $tenantId, id: $orderId})
      -[line:CONTAINS]->
      (p:Product {tenantId: $tenantId, sku: $sku})
SET line.quantity = $quantity
RETURN line.quantity AS quantity;
```

If the graph contains **two CONTAINS relationships** between the same Order and Product, this pattern matches and updates both. That may indicate a data-modeling bug. Before updating, define whether the model permits "one line per (order, sku)" or "multiple lines with separate IDs"; do not assume the database merges edges automatically.

## 12. When to Use an Intermediate Node Instead of Relationship Properties?

An order–product link with a simple `quantity` can sit on a relationship. However, when an order line has:

- An independent `lineId` that can be updated/deleted by ID.
- Multiple shipments, returns, or promotions.
- Per-line fulfillment status.
- Links to warehouses, parcels, or suppliers.
- Independent audit history or authorization needs.

an `OrderLine` node can be clearer:

```mermaid
flowchart LR
    O["Order ord-104"] -->|"HAS_LINE"| L["OrderLine line-1\nqty=2\nunitPriceMinor=1999"]
    L -->|"FOR_PRODUCT"| P["Product SKU-7"]
```

A Cypher pattern:

```cypher
MATCH (o:Order {tenantId: $tenantId, id: $orderId})
MATCH (p:Product {tenantId: $tenantId, sku: $sku})
CREATE (line:OrderLine {
  tenantId: $tenantId,
  id: $lineId,
  quantity: $quantity,
  unitPriceMinor: $unitPriceMinor
})
CREATE (o)-[:HAS_LINE]->(line)
CREATE (line)-[:FOR_PRODUCT]->(p);
```

An appropriate uniqueness constraint on `OrderLine(tenantId,id)` is needed. This example is a creation operation and is not automatically idempotent on retry; if creation fails mid-workflow, a Neo4j transaction within **the same database** ensures statements in a managed transaction commit or roll back together according to policy. Side effects outside Neo4j still require idempotency or an outbox.

**Guideline:** When a link has its own lifecycle, identity, or multiple independent connections, "reifying the relationship into a node" reduces ambiguity.

## 13. Graph Traversal: Multi-Step Patterns, Paths, and Bounds

A core strength of a graph database is expressing multi-hop connections:

```cypher
MATCH (c:Customer {tenantId: $tenantId, id: $customerId})
      -[:PLACED]->
      (o:Order)
      -[:CONTAINS]->
      (p:Product)
WHERE o.tenantId = $tenantId AND p.tenantId = $tenantId
RETURN DISTINCT p.sku AS sku
ORDER BY sku
LIMIT $limit;
```

`DISTINCT` deduplicates products if a customer bought the same product across multiple orders. Do not assume `DISTINCT` is free; many paths or relationships can still build a large intermediate set before deduplication.

### 13.1. What Is a Path?

A **path** is a sequence of nodes and relationships matching a pattern. You can name a path:

```cypher
MATCH path = (c:Customer {tenantId: $tenantId, id: $customerId})
             -[:PLACED]->
             (o:Order)
             -[:CONTAINS]->
             (p:Product)
WHERE o.tenantId = $tenantId AND p.tenantId = $tenantId
RETURN length(path) AS hops,
       [n IN nodes(path) | labels(n)] AS nodeLabels,
       [r IN relationships(path) | type(r)] AS edgeTypes
LIMIT $limit;
```

- `length(path)` counts **the number of relationships**, not nodes.
- `nodes(path)` returns the nodes along the path.
- `relationships(path)` returns the relationships along the path.

Do not return entire paths containing sensitive information to public APIs; choose a minimal projection.

### 13.2. Variable-Length Paths

Follower network example:

```cypher
MATCH (u:User {tenantId: $tenantId, id: $userId})
MATCH path = (u)-[:FOLLOWS*1..3]->(other:User)
WHERE other.tenantId = $tenantId
RETURN DISTINCT other.id AS suggestedUserId
ORDER BY suggestedUserId
LIMIT 100;
```

`*1..3` is the classic variable-length traversal syntax in Cypher across supported versions; newer versions offer different quantified path pattern syntax, so verify against your deployed version. The meaning here is traversing **1 to 3 hops** in the `FOLLOWS` direction.

**Major warning:** Increasing depth from 3 to 8 can cause path counts to explode if each node has many edges. `LIMIT 100` on the output **does not guarantee the engine only explores 100 paths**. You must bound starting points, edge types, depth, predicates, and cardinality, and inspect the query plan.

### 13.3. Direction Is Not Just Arrow Drawing

In `A -[:FOLLOWS]-> B`:

- Finding whom A follows: `(a)-[:FOLLOWS]->(b)`.
- Finding who follows A: `(a)<-[:FOLLOWS]-(b)`.
- Finding neighbors regardless of direction: `(a)-[:FOLLOWS]-(b)`.

These three queries have **different business meanings**. Do not choose an undirected pattern merely because it "returns more results".

## 14. Cardinality and Proper Relationship Modeling

When designing a graph, state cardinality in domain terms:

| Relationship | Source | Target | Example Business Rule |
| --- | --- | --- | --- |
| `PLACED` | Customer | Order | Each Order belongs to exactly one Customer; one Customer has many Orders |
| `CONTAINS` | Order | Product | Each Order contains many Products; each Product appears in many Orders |
| `FOLLOWS` | User | User | Directed; A following B does not imply B follows A |
| `MEMBER_OF` | User | Team | A user can belong to multiple teams; role belongs to membership |
| `DEPENDS_ON` | Service | Service | Directed; not necessarily symmetric, cycles may occur |

**Neo4j can store multiple relationships; it does not automatically enforce every domain cardinality invariant.** For example, "each Order belongs to only one Customer" requires rules in the service, update commands, and tests. If you need to transfer Order ownership, decide how to remove/update the old edge within a single transaction.

### 14.1. Avoid Unbounded Fan-Out

If a Product node has millions of connected Orders, querying from Product to all Orders can produce a huge row count. "The query has only one MATCH" does not mean the work is small. You may need to:

- Start from the selective side (e.g., Orders within a tenant and date range).
- Restrict relationship type, direction, and hop count.
- Paginate with a stable sort and an index on the starting point.
- Redesign supernodes or add classification/bucket layers if appropriate for the workload.
- Use aggregate queries or pre-normalized access paths instead of returning every path.

## 15. Neo4j Java Driver: Connections, Parameters, and Reading the Graph

The Neo4j Java Driver runs Cypher over Bolt/Neo4j protocol, typically via `org.neo4j.driver.*`. The examples below follow the modern driver style with `Driver`, `Session`, and **managed transactions** (`executeRead`, `executeWrite`); exact versions must be managed alongside your dependencies and Neo4j server.

### 15.1. Creating a Driver with the Right Lifecycle

```java
import org.neo4j.driver.AuthTokens;
import org.neo4j.driver.Driver;
import org.neo4j.driver.GraphDatabase;
import org.neo4j.driver.Session;
import org.neo4j.driver.SessionConfig;

String uri = System.getenv("NEO4J_URI");
String user = System.getenv("NEO4J_USER");
String password = System.getenv("NEO4J_PASSWORD");

if (uri == null || user == null || password == null) {
    throw new IllegalStateException("Neo4j connection configuration missing");
}

try (Driver driver = GraphDatabase.driver(
        uri, AuthTokens.basic(user, password))) {

    driver.verifyConnectivity();

    try (Session session = driver.session(
            SessionConfig.forDatabase("neo4j"))) {
        // Run the queries in the examples below using this session.
    }
}
```

`Driver` manages resources and the connection pool, so create it **once per application lifecycle** rather than per HTTP request. The `try` block illustrates a standalone program. `Session` is short-lived per unit of work; never share a session across multiple threads arbitrarily. Configure TLS, timeouts, routing, database name, and credentials from the environment; never hardcode secrets in source code.

### 15.2. Reading Data with Cypher Parameters

```java
import org.neo4j.driver.Session;
import org.neo4j.driver.SessionConfig;
import java.util.List;
import java.util.Map;

record OrderView(String orderId, String status) {}

String cypher = """
    MATCH (c:Customer {tenantId: $tenantId, id: $customerId})
          -[:PLACED]->(o:Order)
    WHERE o.tenantId = $tenantId
    RETURN o.id AS orderId, o.status AS status
    ORDER BY o.createdAt DESC, o.id DESC
    LIMIT $limit
    """;

try (Session session = driver.session(
        SessionConfig.forDatabase("neo4j"))) {

    List<OrderView> orders = session.executeRead(tx ->
        tx.run(cypher, Map.of(
            "tenantId", tenantId,
            "customerId", customerId,
            "limit", 20
        )).list(record -> new OrderView(
            record.get("orderId").asString(),
            record.get("status").asString()
        ))
    );

    for (OrderView order : orders) {
        System.out.println(order);
    }
}
```

`tenantId` must come from an authenticated context; `customerId` must be domain-validated; here `status` is assumed to be a non-null String. If a property may be null, check `Value.isNull()` or use appropriate optional mapping.

**Why use parameters?** They separate data from syntax, prevent injection, and let the database recognize the query shape. Never build Cypher by concatenating user-supplied `customerId` inside quotes.

### 15.3. Reading Nodes, Relationships, and Properties by Type

When a query genuinely needs graph objects:

```java
String q = """
    MATCH (c:Customer {tenantId: $tenantId, id: $customerId})
          -[rel:PLACED]->(o:Order)
    WHERE o.tenantId = $tenantId
    RETURN c, rel, o
    LIMIT 10
    """;

try (Session session = driver.session()) {
    session.executeRead(tx -> {
        tx.run(q, Map.of(
            "tenantId", tenantId, "customerId", customerId
        )).list(record -> {
            var customer = record.get("c").asNode();
            var relationship = record.get("rel").asRelationship();
            var order = record.get("o").asNode();

            String id = customer.get("id").asString();
            String type = relationship.type();
            String orderId = order.get("id").asString();
            return id + " -" + type + "-> " + orderId;
        }).forEach(System.out::println);
        return null;
    });
}
```

Driver `Node`/`Relationship`/`Path` types are **read-only values returned from a query**, not ORM-managed entities tracked to auto-save when mutated in Java. To update data, issue a Cypher mutation inside a transaction. Never use `elementId()` as a durable foreign business ID across services.

## 16. Neo4j Java Driver: Writing Relationships in a Transaction

If Customer and Order already exist and business rules permit linking them:

```java
import java.util.Map;
import org.neo4j.driver.Session;
import org.neo4j.driver.SessionConfig;

String createRelation = """
    MATCH (c:Customer {tenantId: $tenantId, id: $customerId})
    MATCH (o:Order {tenantId: $tenantId, id: $orderId})
    MERGE (c)-[placed:PLACED]->(o)
    RETURN type(placed) AS relationType
    """;

try (Session session = driver.session(
        SessionConfig.forDatabase("neo4j"))) {

    String relationType = session.executeWrite(tx -> {
        var result = tx.run(createRelation, Map.of(
            "tenantId", tenantId,
            "customerId", customerId,
            "orderId", orderId
        ));
        return result.single()
            .get("relationType")
            .asString();
    });
}
```

`single()` requires the query to return **exactly one record**; if an endpoint does not exist, `MATCH` returns no records and the code must map the failure to an appropriate domain outcome. Constraints ensure Customer/Order identities are unique before treating two `MATCH` clauses as strictly sufficient.

### 16.1. Managed Transactions May Retry Callbacks

Transient errors can cause the driver to re-execute the `executeWrite` callback per retry policy. Therefore:

- Pass stable IDs; never generate new random business IDs **inside the callback** when retries could repeat.
- Do not send emails, call payment gateways, or publish messages from inside the callback if those side effects are non-idempotent.
- Use uniqueness constraints, endpoint checks, and event/operation IDs when APIs require retries.
- Even when a Neo4j transaction commits, the response can be lost after commit; **unknown outcome** must still be handled at the application layer.

### 16.2. Graph Transactions Do Not Span Other NoSQL Systems

A Neo4j transaction can create nodes and relationships within **the same Neo4j database** with supported atomicity. It does not simultaneously commit a MongoDB order, Redis cache, Cassandra event, and email gateway. When synchronizing multiple stores, establish a **source of truth**, outbox/event transport, consumer idempotency, and domain reconciliation.

### 16.3. Guarding Cardinality and Versions

For example, `MERGE (c)-[:PLACED]->(o)` does not prove that "Order o belongs only to c". If another Customer already has a `PLACED` edge to the same Order, the query can still create an additional edge. Before creating, verify the current owner or model owner ID on Order with uniqueness/conditional updates in a consistent transaction, test concurrency, and apply appropriate locking/constraints when needed.

## 17. Deleting Nodes, Relationships, and Labels: Distinguishing Scope of Impact

### 17.1. Deleting a Relationship Only

```cypher
MATCH (c:Customer {tenantId: $tenantId, id: $customerId})
      -[r:REFERRED_BY]->
      (ref:Customer {tenantId: $tenantId, id: $referrerId})
DELETE r;
```

This deletes only the matched relationships, **not nodes c or ref**. Be certain of direction and cardinality; if multiple edges of the same type exist between two endpoints, this statement may delete more than intended.

### 17.2. DELETE on a Node with Edges Fails Under Normal Rules

```cypher
MATCH (o:Order {tenantId: $tenantId, id: $orderId})
DELETE o;
```

If node o still has relationships, deleting the node directly does not cascade to all edges and normally fails. This protects against a class of accidental deletions, though it does not replace authorization.

### 17.3. DETACH DELETE Is Dangerous If Scope Is Undefined

```cypher
MATCH (o:Order {tenantId: $tenantId, id: $orderId})
DETACH DELETE o;
```

`DETACH DELETE` deletes the node **and every relationship attached to it**. It does not delete nodes at the other ends, yet losing all edges to an Order can affect history, audits, or projections. For workflows requiring history retention, use `CANCELLED`/`deletedAt` status (soft delete) and retention policies instead of immediate hard deletion.

### 17.4. REMOVE Label Does Not Delete the Node

```cypher
MATCH (c:Customer {tenantId: $tenantId, id: $customerId})
REMOVE c:VIP
RETURN labels(c) AS labels;
```

This changes only the label. If `:VIP` is used in queries, indexes, or business roles, the change still has significant logical impact even though the node remains.

## 18. Efficient Queries: From Starting Point to Fan-Out

Graphs easily invite "short but expensive" queries:

```cypher
MATCH (a)-[r]->(b)
RETURN a, r, b;
```

This pattern can traverse vast numbers of relationships and return huge payloads; never use it in an unscoped production API. Start from a business key:

```cypher
MATCH (c:Customer {tenantId: $tenantId, id: $customerId})
      -[:PLACED]->(o:Order)
WHERE o.tenantId = $tenantId
RETURN o.id AS orderId
ORDER BY o.createdAt DESC, o.id DESC
LIMIT 20;
```

### 18.1. Using EXPLAIN and PROFILE Appropriately

```cypher
EXPLAIN
MATCH (c:Customer {tenantId: $tenantId, id: $customerId})
      -[:PLACED]->(o:Order)
RETURN o.id
LIMIT 20;
```

`EXPLAIN` describes the planned execution without running the query under plan-explanation semantics. `PROFILE` executes the query to collect runtime statistics, so exercise caution with heavy queries or mutations in live environments.

Observe operators/costs depending on version:

- `NodeIndexSeek`, `NodeByLabelScan`, and corresponding scan operators: where does Neo4j start finding nodes?
- `Expand`/`Expand(All)` and related operators: does it expand across huge numbers of relationships?
- `Filter`: are conditions applied early or after generating a large intermediate set?
- Estimated vs. actual cardinality, database hits, memory, and sorts.
- Page cache, Java p95/p99 latency, and response size.

Operator names and plan shapes vary across versions and runtimes. Never judge a query solely by whether it uses an index; a starting node with millions of neighbors can still trigger massive fan-out.

### 18.2. Limiting Returned Data

`RETURN c` returns the node with all properties, risking privacy leaks or bloated payloads. APIs should normally return scalar/DTO projections:

```cypher
RETURN c.id AS customerId, c.name AS name;
```

Do not `collect` all relationships of a supernode into a large list just to paginate in Java. Paginate with a stable ordering and an appropriate access model.

## 19. Correctness, Access Control, and Transactions

### 19.1. Relationships Can Cross Tenants If Both Ends Are Not Checked

Consider a risky query:

```cypher
MATCH (c:Customer {id: $customerId})
MATCH (o:Order {id: $orderId})
MERGE (c)-[:PLACED]->(o);
```

If IDs are only unique **within a tenant**, this can match the wrong customer or order. If multiple nodes match, it can even link multiple pairs.

A safer pattern enforces explicit scope:

```cypher
MATCH (c:Customer {tenantId: $tenantId, id: $customerId})
MATCH (o:Order {tenantId: $tenantId, id: $orderId})
MERGE (c)-[:PLACED]->(o);
```

`tenantId` must come from an authenticated identity and be authorized at the application/database layer. Tenant predicates in a query are **one layer of defense**, not a replacement for all security controls. If cross-tenant links are legitimately allowed, define explicit policies and authorization rather than opening access automatically.

### 19.2. Nulls, Uniqueness, and Missing Data

A property uniqueness constraint does not mean every node **must possess all properties**: uniqueness rules for missing/null differ from existence rules. Use corresponding validation/constraints per Neo4j version/edition when business rules require `tenantId`/`id` to always be present.

### 19.3. Graph Atomicity Is Not an Exactly-Once API

A node/relationship creation inside a Neo4j transaction commits at most once, yet an HTTP client may time out after the database commits and resend the POST. If the backend generates a new order ID on every retry, two Orders are still created. Use stable operation IDs, unique business keys, and outcome reconciliation; never issue `CREATE` blindly on repeated requests.

### 19.4. Do Not Implicitly Mix Business Invariants into Edge Direction

For instance, if one system uses `(:Order)-[:PLACED_BY]->(:Customer)` while another uses `(:Customer)-[:PLACED]->(:Order)`, both can express the same meaning, yet queries cannot arbitrarily swap type or direction and expect identical results. Establish a unified **graph schema contract** across writers, readers, Java mappings, and migrations.

## 20. Common Mistakes and How to Spot Them

| Mistake | Why It Is Wrong | Mitigation |
| --- | --- | --- |
| Confusing node labels with relationship types | Labels classify nodes; types express edges | Read patterns carefully and use `labels(n)`/`type(r)` |
| Thinking Neo4j stores undirected relationships | Relationships always have a start and end | Define direction convention; use undirected match only when appropriate |
| Using a person's name as a unique key | Names can collide or change | Stable business ID + constraint |
| Treating `elementId` as a durable API ID | Internal identity, not a business contract | Store independent `id`/`sku` |
| Re-running `CREATE` without idempotency | Creates duplicate nodes/edges | Unique constraints, operation ID, reconciliation |
| `MERGE` on a full pattern including mutable fields | Fails to match existing node when fields change | `MERGE` on identity, `SET` metadata |
| `MERGE` with unmatched endpoints | Can create unintended patterns | Match endpoints first, then handle relationship |
| Assuming `MERGE` always forbids duplicate edges | Requires constraints/concurrency strategy | Test concurrent writes and cardinality |
| Using `SET n = map` as a patch | Can wipe out other properties | `SET n += map` with an allowlist |
| Storing a nested Map as a property | Not an arbitrary property type | Flatten properties or link nodes |
| Confusing `null` with a separately stored value | Setting property to null removes it | Model explicit status if needed |
| Undirected `MATCH` when direction matters | Can return reversed links | Use `->` or `<-` accurately |
| Omitting tenant filtering on endpoints | Can link/read wrong tenant data | Scope and authorize all involved endpoints |
| Unbounded path traversal | Exploding fan-out and cost | Selective anchor, hop bounds, inspect plan |
| Thinking `LIMIT` always bounds internal work | Can expand many paths before limiting | Run `EXPLAIN`/`PROFILE`, refine query/model |
| Using `OPTIONAL MATCH` like `MATCH` | Drops entities without links | Check nulls and optional condition placement |
| Broad-filter `DETACH DELETE` | Deletes nodes and all connected edges | Filter by unique ID, dry-run/approval |
| Mutating Java driver `Node` objects expecting DB save | Driver values are not managed ORM entities | Issue explicit Cypher mutations |
| Calling external APIs inside `executeWrite` callback | Callbacks can retry | Outbox/idempotency, separate side effects |
| Ignoring replica/routing/failover | Reads/writes can fail or yield unknown outcome | Configure driver and reconciliation policy |

## 21. Testing the Graph Model and Java Access

| Scenario | Setup / Action | Expected Criteria |
| --- | --- | --- |
| Multi-label node | `Customer:VIP` | Still one node; `labels(n)` reflects both labels |
| Directed relationship | `Customer -[:PLACED]-> Order` | Matching stored direction returns results; wrong-direction pattern does not |
| Undirected match | `(a)-[:PLACED]-(b)` | Returns link regardless of storage direction; creates no new edge |
| Relationship properties | `CONTAINS(quantity=2)` | Reads `line.quantity` accurately, not Product stock |
| Multiple edges between same endpoints | Create two `PLACED` edges | Test demonstrates cardinality is not automatically unique |
| Composite constraint | Two Customers with same `tenantId,id` | Second writer rejected/reconciled |
| `MERGE` identity | Re-run same `tenantId,id` with changed name | No second node created; metadata updated per policy |
| `CREATE` after timeout | Commit succeeded, response lost | Retry with same business ID creates no duplicate |
| `SET +=` vs. `SET =` | Entity has multiple properties | Patch keeps other fields; replace can erase fields |
| Null property | `SET c.phone=null` | Property removed; verified with `IS NULL` |
| `OPTIONAL MATCH` | Customer with no referrer | Still returns customer, referrer is null |
| Multi-hop `MATCH` | Customer → Order → Product | Returns accurate paths, direction, and quantities |
| Variable-length path | Graph with cycles/large hubs | Hop bounded, non-infinite, fan-out monitored |
| Delete relationship | Delete one `r` | Nodes on both sides remain |
| `DETACH DELETE` | Delete Order with edges | Order and edges removed; Product/Customer remain |
| Tenant boundary | Customer A and Order B from different tenants | No cross-tenant linking or reading |
| Java session lifecycle | Read query using `executeRead` | Session closed after scope; driver reused |
| Driver transient retry | `executeWrite` callback re-executed | No duplicated external side effects |
| Concurrent relationship creation | Two workers create edge simultaneously | Business cardinality invariant preserved |
| Query performance | Normal starting node vs. supernode | Measure DB hits/fan-out, p95/p99, memory |

Tests should run against a real Neo4j test instance of the target version with constraints deployed and a dataset containing both small graphs and high-degree nodes. Never mock only the Java Driver and conclude the graph model is correct; uniqueness, concurrent `MERGE`, and query plans must be verified against a real database.

## 22. Hands-On Exercises

**Context:** Build a Java retail system using Neo4j to query customer–order–product data. MongoDB holds the source-of-truth order documents, Redis serves as a cache, and Cassandra stores events; Neo4j serves relationship queries. You must specify which system is the **source of truth** and how the projection is synchronized.

### Exercise A — Sketch the Property Graph

Model:

```text
Customer(cust-42, tenant-a, Lan)
Order(ord-104, tenant-a, PAID)
Product(SKU-7, tenant-a, Keyboard)
Product(SKU-8, tenant-a, Mouse)
OrderLine(line-1, qty=2, unitPriceMinor=1999)
OrderLine(line-2, qty=1, unitPriceMinor=799)
```

Requirements:

1. Draw nodes, labels, relationship directions, and properties.
2. Compare the `CONTAINS` property model with the `OrderLine` node model.
3. Choose tenant-scoped unique keys for each node type.
4. Explain why `quantity` should not be placed globally on `Product`.
5. Decide when `VIP` should be a label versus when `membershipTier` should be a property.

### Exercise B — Write Read and Write Cypher

1. Create test nodes using `CREATE`.
2. Create necessary constraints and write `MERGE` on business identity.
3. Create `PLACED` in the right direction and `CONTAINS` edges with quantity.
4. Query all Orders from a Customer; query Orders backward from a Product.
5. Add `OPTIONAL MATCH` to return Customers without a referrer.
6. Write `MATCH path = ...` and extract `length(path)`, `nodes(path)`, and `relationships(path)`.
7. Update only `line.quantity`, proving `p.name` remains unchanged.
8. Compare the effects of `SET c += map` and `SET c = map`.

### Exercise C — Java Driver and Tenant Isolation

Implement a Java repository:

```text
findOrdersOfCustomer(tenantId, customerId, limit)
listProductsInOrder(tenantId, orderId, limit)
linkCustomerToOrder(tenantId, customerId, orderId)
changeCustomerDisplayName(tenantId, customerId, newName)
```

Use Cypher parameters, `SessionConfig.forDatabase`, `executeRead`/`executeWrite`, DTOs, and constraints. Test that tenant A cannot read or link an Order belonging to tenant B, even when IDs match across tenants.

### Exercise D — Handling Duplicate Nodes/Edges and Retries

Launch 2 concurrent requests linking the same Customer and Order. When the first commits but Java times out, the second retries:

- State what conditions prevent creating a duplicate node.
- State why a unique node ID does not prove there cannot be two `PLACED` relationships.
- Design an operation ID, state/constraint, or transaction logic to protect cardinality.
- Avoid calling email/payment inside a retryable callback.
- Describe the reconciliation path when it is unknown whether the first transaction committed.

### Exercise E — Measuring Query Paths

Create one Product connected to hundreds of thousands of Orders, and another Product with only a few Orders. Compare querying from Product versus starting from Order/Customer with selective filters. Use `EXPLAIN`/`PROFILE` to observe starting seeks, expansions, cardinality, DB hits, and Java p95/p99 latency. Answer why `LIMIT 20` does not automatically solve fan-out.

**Grading criteria:** Submissions must distinguish **node/relationship/label/type/property**, accurately represent **direction and cardinality**, enforce identity/tenant constraints, execute Cypher matching concrete query shapes, and keep Java business side effects separate from retryable callbacks.

## 23. Checklist Before Moving a Neo4j Model to Production

- [ ] Every entity type has clear node labels, a stable business identifier, and tenant rules.
- [ ] Relationship directions are **defined in business language**, not merely decorative arrows.
- [ ] Relationship types carry specific meanings; nodes can have multiple labels, while each edge has one type.
- [ ] Properties sit on the right node or relationship; arbitrary nested objects/maps are not stored as single properties.
- [ ] Missing/null properties, data types, migrations, and optional values are clearly distinguished.
- [ ] Cardinality is specified: how many Customers per Order, how many lines per SKU, whether multi-edges are permitted.
- [ ] Unique constraints/indexes exist for business IDs; `elementId` is never used as a durable API key.
- [ ] `CREATE` is used only when intending to create new items; `MERGE` relies strictly on identity with proper constraints.
- [ ] When linking relationships, endpoints are matched and verified first; uncontrolled whole-pattern `MERGE` is avoided.
- [ ] Property patches use allowlists; `SET n = map` is avoided when modifying a single field.
- [ ] Every query and mutation enforces tenant scope and authorization on all involved endpoints.
- [ ] Queries specify explicit edge directions; directionless patterns are used only when business rules allow.
- [ ] Traversals have selective anchors, bounded edge types/depth, and measured fan-out.
- [ ] Queries return minimal projections, intentional sorting/limits, and do not leak PII.
- [ ] `OPTIONAL MATCH`/`DISTINCT`/path counts are evaluated against realistic cardinality.
- [ ] The Java Driver uses parameters, connection pooling, and proper `Driver`/`Session` lifecycles.
- [ ] `executeWrite` callbacks contain no non-idempotent external side effects; retries/timeouts are handled.
- [ ] Deletions clearly distinguish `DELETE r`, `DELETE n`, `DETACH DELETE n`, and `REMOVE n:Label`.
- [ ] Graph transaction scope is understood accurately; multi-store workflows use outbox/reconciliation.
- [ ] Tests cover wrong direction, missing edges, multi-edges, unique constraints, races, tenant boundaries, and supernodes.
- [ ] `EXPLAIN`/`PROFILE` query plans and p95/p99/DB hits are measured before scaling workload.

**Completion criteria:** Learners can look at a Cypher expression such as `(c:Customer)-[r:PLACED]->(o:Order)` and accurately explain that **c/o are nodes, Customer/Order are labels, r is a relationship variable, PLACED is the type, and the arrow is the stored direction**; while also knowing where to place properties, how to use business IDs and constraints, how to match/write from Java, and the limits around traversal, retries, and multi-tenant linking. That is the foundation required to design queries and preserve correctness in a Neo4j graph within a Java NoSQL system.
