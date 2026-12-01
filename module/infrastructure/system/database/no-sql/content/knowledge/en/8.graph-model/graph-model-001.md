# Nodes, Edges, Properties, and Identifiers of Graph Elements in NoSQL

## 1. Why does graph data need a different perspective?

In many applications, the key question is not just "what fields does an entity have?" but also **"who or what is that entity related to, and through which steps?"**. For example:

- Which orders has a customer placed?
- Which products does an order contain, and how many of each product were purchased?
- Who does a person follow; who is following them?
- Which services does a service depend on directly or indirectly?
- Through which groups or roles is a person granted access to a resource?

A **graph database** represents entities and relationships as a structure that can be traversed along links. It is a family within NoSQL, particularly well suited to requirements where **relationships between entities are core data**.

In this lesson, we use the **labeled property graph** model used by Neo4j to explain four foundational components:

1. **Node (vertex):** an element representing an entity or a concept.
2. **Edge (relationship):** a meaningful link between nodes.
3. **Property:** data describing a node or an edge.
4. **Identifier (identity):** how to distinguish one element from others and look it up reliably.

The examples use **Neo4j's Cypher** syntax. Another graph database may use different naming, supported relationship types, or ID rules; Cypher syntax should not be treated as a standard syntax across all graph storage engines.

## 2. Looking at the big picture with an order graph

Suppose a bookstore has one customer, one order, and two products:

```text
  (Customer C001)
        |
        | PLACED
        v
   (Order O1001) -------- CONTAINS {quantity: 2} -------> (Product P10)
        |
        +---------------- CONTAINS {quantity: 1} -------> (Product P20)
```

The ovals in the diagram are **nodes**. The arrows labeled `PLACED` and `CONTAINS` are **directed, typed edges**. The `{quantity: 2}` part is a **property on the edge** connecting the order to product P10.

Mathematically, a graph can be broadly described as:

\[
G=(V,E)
\]

Where:

- \(V\) is the set of nodes (*vertices*).
- \(E\) is the set of edges (*edges*), each connecting specified endpoints.

The **property graph** model adds labels and properties:

\[
\text{Node} = (\text{identity},\ \text{labels},\ \text{properties})
\]

\[
\text{Relationship} =
(\text{identity},\ \text{startNode},\ \text{type},\ \text{endNode},\ \text{properties})
\]

This is a **conceptual model** to aid structural understanding, not the exact definition of every ID-management API. In a specific graph database, labels, properties, internal IDs, and unique constraints have their own rules.

| Component | Example | Business meaning |
|---|---|---|
| Node | `(:Customer {customerId: "C001"})` | A customer |
| Node label | `Customer`, `Order`, `Product` | Categorizes nodes |
| Edge | `(Customer)-[:PLACED]->(Order)` | Customer placed an order |
| Edge type | `PLACED`, `CONTAINS` | Defines the meaning of the link |
| Node property | `name`, `createdAt`, `status` | Describes the entity |
| Edge property | `quantity`, `unitPriceAtPurchase` | Describes the relationship or interaction |
| Business ID | `customerId`, `orderId`, `sku` | Looks up the exact entity across APIs and persistent data |
| Internal ID | ID assigned by the DBMS | Supports internal element management in the storage engine |

## 3. Node: determining what constitutes an entity

A **node** typically represents something with an **independent identity** that the application wants to query, link, or manage through its own lifecycle. For example:

- `Customer` — customer.
- `Order` — order.
- `Product` — product.
- `User`, `Team`, `Role` — user, team, role.
- `Service`, `Database` — technical system component.

A node can have a **label** indicating what type it belongs to, and **properties** describing it.

Example in Cypher:

```cypher
CREATE (c:Customer {
  customerId: 'C001',
  name: 'Mai',
  loyaltyTier: 'SILVER'
})
RETURN c;
```

Where:

- `c` is a **temporary variable name within the query**. It is not the customer's ID.
- `:Customer` is the node's label.
- `customerId`, `name`, and `loyaltyTier` are properties.
- `C001` is the business identifier defined by the application.

### Node labels are not IDs

A system can have millions of nodes all carrying the `Customer` label. A label only helps classify, filter, or apply constraints/indexes; **it is not used to uniquely distinguish an individual customer**.

In Neo4j, a node can also carry **multiple labels**, for example:

```cypher
CREATE (p:Person:Customer {
  personId: 'U001',
  customerId: 'C001',
  name: 'Mai'
})
RETURN p;
```

This is still **one single node**, carrying both the `Person` and `Customer` labels; it is not two nodes created and connected together. Add labels when they carry genuine meaning in the data domain or in query patterns, rather than multiplying labels for every trivial state.

### When should you create a new node?

A piece of data is usually worth modeling as a node when it:

1. Needs to be identified independently, such as a product with its own `sku`.
2. Is referenced by multiple other entities, such as a permission group with many members.
3. Has its own relationships to traverse, such as a project depending on multiple services.
4. Has an independent lifecycle or update rules, such as an order with its own status.

Conversely, a customer's display name, product color, or delivery phone number is usually suitable as a **property** when there are no separate relationships worth managing.

### Distinguishing entities from values

Consider two options:

```text
Option A:
(Customer {customerId: "C001", city: "Hanoi"})

Option B:
(Customer {customerId: "C001"})-[:LIVES_IN]->(City {code: "HN"})
```

Option A is simple if the application only needs to display or filter by city name. Option B is useful if the city has many properties of its own and relationships worth querying, such as which province/region it belongs to, which transit routes connect to it, or how many customers live there.

Not every string in a document needs to be turned into a node. **The importance of the relationship and the access pattern** is what justifies choosing a graph structure.

## 4. Edge (relationship): relationships are data

An **edge** connects two nodes and expresses a connection. In Neo4j's labeled property graph, each relationship:

- Has a **start node** and an **end node**.
- Has **exactly one type (relationship type)**.
- Can have **its own properties**.
- Is a first-class graph element, distinct from the two nodes it connects.

Example:

```cypher
MATCH (c:Customer {customerId: 'C001'})
MATCH (o:Order {orderId: 'O1001'})
CREATE (c)-[:PLACED]->(o);
```

Read as a business statement: **customer C001 placed order O1001**.

### Edge direction

`(c)-[:PLACED]->(o)` represents the direction **from the customer to the order**. A reversed-direction query can still find the stored edge:

```cypher
// From customer, find the orders the customer placed.
MATCH (c:Customer {customerId: 'C001'})-[:PLACED]->(o:Order)
RETURN o.orderId;

// From order, find the customer who placed it (traversing the stored edge in reverse).
MATCH (o:Order {orderId: 'O1001'})<-[:PLACED]-(c:Customer)
RETURN c.customerId;
```

Arrow direction is part of the structure and semantics; a query can **traverse a stored edge in reverse** by writing the matching pattern. When you want to find edges of that type regardless of direction, Cypher supports an undirected pattern:

```cypher
MATCH (a)-[:RELATED_TO]-(b)
RETURN a, b
LIMIT 10;
```

An undirected pattern is a **query** construct; it does not mean the edge stored in Neo4j becomes undirected or implicitly has an opposite edge added.

### A one-way relationship does not imply a symmetric relationship

In a social network:

```text
(User U01)-[:FOLLOWS]->(User U02)
```

This means U01 follows U02; it **does not imply** that U02 also follows U01. If two people follow each other, two edges can exist:

```text
(U01)-[:FOLLOWS]->(U02)
(U02)-[:FOLLOWS]->(U01)
```

For relationships that are symmetric in business semantics, such as "two people are friends after both accept", you should standardize how they are stored (one edge queried from either end, or two edges by convention) to avoid conflicting data.

### Self-loops and parallel edges

Under the property graph model, a graph can have:

- **Self-loop:** an edge going from a node back to itself, such as an account with a forwarding rule pointing to itself (if business rules allow).
- **Multiple edges between the same two nodes:** there can be `FOLLOWS`, `WORKS_WITH`, or multiple `PURCHASED` relationships representing different transactions.

Two edges connecting the same pair of nodes **are not automatically the same edge**, even when they have the same type. Business rules must define whether multiple interactions are allowed or only a single logical relationship is permitted.

## 5. Properties: place data on a node or on an edge?

In a property graph, both nodes and edges can carry **key–value** pairs.

Example of a customer:

```text
(:Customer {
  customerId: "C001",
  name: "Mai",
  loyaltyTier: "SILVER"
})
```

Example of an order-contains-product relationship:

```text
(:Order {orderId: "O1001"})
   -[:CONTAINS {quantity: 2, unitPriceAtPurchase: 150000}]->
(:Product {sku: "P10", name: "Book A"})
```

**`name`** is an attribute of the product; **`quantity`** is an attribute of *that product's appearance in that specific order*. If P10 appears in two orders, each `CONTAINS` edge can have a different `quantity`.

Current price and price at the time of transaction also differ:

| Data | Where to put it? | Reason |
|---|---|---|
| `Product.name` | `Product` node property | Describes the current product |
| `Product.currentPrice` | `Product` node property | Current listed price |
| `CONTAINS.quantity` | `Order → Product` edge property | Tied to the quantity in a specific order |
| `CONTAINS.unitPriceAtPurchase` | `Order → Product` edge property | Preserves the historical transaction price |
| `Order.status` | `Order` node property | Status of the order itself |
| `PLACED.placedAt`, if needed | `Customer → Order` edge property | Timestamp when the placement relationship occurred |

You should not place `quantity` on the `Product` node if it is a per-order quantity: a single product can appear in many different orders with different quantities.

### Neo4j property data types

Basic properties in Neo4j can hold strings, numbers, booleans, temporal values, spatial points, and **arrays/lists of supported primitive values**. You must not assume that a Neo4j property can hold arbitrary nested objects like a JSON document.

Reasonable example:

```cypher
CREATE (p:Product {
  sku: 'P10',
  name: 'Book A',
  tags: ['education', 'book'],
  active: true
});
```

If you need to store multiple sub-objects with their own identities or properties, model them as nodes and edges instead of trying to cram a deep JSON structure into a single property. Additionally, Neo4j **does not store properties with a `null` value as an independent value**: setting a property to `null` generally means removing that property. Therefore, you must distinguish **absence of a field** from an empty value according to application convention.

### Properties that change over time

For example, an employee previously belonged to Team A and later moved to Team B. Overwriting a single current `MEMBER_OF` edge can lose history. One way to model this is:

```text
(User U01)-[:MEMBER_OF {from: 2025-01-01, until: 2026-05-31}]->(Team A)
(User U01)-[:MEMBER_OF {from: 2026-06-01}]->(Team B)
```

When history and point-in-time queries are needed, clearly define the semantics of `from`, `until`, closed/open intervals, and how overlapping or duplicate intervals are handled. Edge fields are very helpful, but maintaining temporal invariants remains a business design responsibility.

## 6. Node identifiers: display names differ from identity

Consider two customers:

```text
(Customer {customerId: "C001", name: "Mai"})
(Customer {customerId: "C002", name: "Mai"})
```

Two nodes have the same name `Mai` yet are **two different customers**. Conversely, if customer C001 changes their display name, they are still C001. Thus, you must separate:

- **Descriptive properties** such as `name`, `title`, `city`: can collide or change.
- **Business identifiers** such as `customerId`, `orderId`, `sku`: used to distinguish elements per the system's contract.
- **Database internal identifiers**: managed by Neo4j; should not be relied upon to stably identify entities in long-lived APIs.

### Choosing a stable, meaningful business ID

A good ID needs a clear uniqueness scope and must not be modified when name, description, email, or other attributes change. For example:

```text
Customer: customerId = "C001"
Order:    orderId    = "O1001"
Product:  sku        = "P10"
```

If `sku` can change by supplier, consider using an immutable `productId` as the primary business key while keeping `sku` as a mutable attribute. Do not use an email address as a unique ID if the product allows users to change their email.

### An ID must have a **uniqueness scope**

In a multi-tenant application, two tenants can both have `orderId = "O1001"`. You can enforce globally unique IDs across the system, or use a composite key:

```text
(tenantId, orderId)
("T1", "O1001") != ("T2", "O1001")
```

Queries must include the tenant to avoid mixing data:

```cypher
MATCH (o:Order {tenantId: 'T1', orderId: 'O1001'})
RETURN o;
```

Beyond data constraints, the application must still enforce authorization so users of one tenant cannot view resources of another tenant.

## 7. Neo4j internal IDs and why they should not be used as API keys

Neo4j assigns an internal identifier to graph elements. Cypher provides the `elementId()` function to retrieve an element's ID string, for example:

```cypher
MATCH (c:Customer {customerId: 'C001'})
RETURN elementId(c) AS internalElementId, c.customerId AS businessId;
```

This function is useful when operating within the database scope and appropriate queries, but **internal ID values are not a long-term immutable identity contract for the application**. Deleting/recreating elements, restoring/migrating data, changing database scope, or DBMS version rules can invalidate assumptions about internal IDs. Do not store `elementId(c)` as an API's `customerId`, a foreign key in another system, or a publicly exposed ID without a dedicated management mechanism.

Instead:

```text
API: GET /customers/C001
                    |
                    v
MATCH (c:Customer {customerId: 'C001'})
RETURN c
```

The business identifier is what the system controls and can port alongside data across environments. The internal ID is a storage-layer detail. Both types of IDs can coexist, but **they serve different purposes**.

## 8. Unique constraints to enforce business IDs

Merely setting a `customerId` property does not automatically make it unique. Without a constraint, two creation commands can write:

```cypher
CREATE (:Customer {customerId: 'C001'});
CREATE (:Customer {customerId: 'C001'});
```

The result is **two distinct Customer nodes both carrying `customerId = "C001"`**. Subsequent queries by ID can return multiple results and cause ambiguity.

In Neo4j, you can declare unique constraints before writing data:

```cypher
CREATE CONSTRAINT customer_id_unique IF NOT EXISTS
FOR (c:Customer)
REQUIRE c.customerId IS UNIQUE;

CREATE CONSTRAINT order_id_unique IF NOT EXISTS
FOR (o:Order)
REQUIRE o.orderId IS UNIQUE;

CREATE CONSTRAINT product_sku_unique IF NOT EXISTS
FOR (p:Product)
REQUIRE p.sku IS UNIQUE;
```

In this example, these constraints ensure that no two nodes with the corresponding label have the **same declared ID value**. An `IS UNIQUE` constraint does not by itself guarantee that every node **has** that property; requiring the field to be present must be validated separately or enforced with an existence/node key constraint where supported by the version and edition.

If an ID is only unique **within a tenant**, you can use a composite unique constraint:

```cypher
CREATE CONSTRAINT tenant_order_unique IF NOT EXISTS
FOR (o:TenantOrder)
REQUIRE (o.tenantId, o.orderId) IS UNIQUE;
```

This is a dedicated example for nodes labeled `TenantOrder`. If you apply a multi-tenant model to `:Order` itself in this lesson, replace the `order_id_unique` constraint with the corresponding composite constraint and update all queries to use both `tenantId` and `orderId`. Do not simultaneously enforce global uniqueness on `orderId` if business rules allow two tenants to share the same code.

### `CREATE` and `MERGE` serve different roles

`CREATE` always creates a new element. `MERGE` matches an existing pattern or creates it if it does not exist:

```cypher
MERGE (c:Customer {customerId: 'C001'})
ON CREATE SET c.name = 'Mai'
RETURN c;
```

The `customerId` field needs a clear uniqueness rule. **`MERGE` is not a substitute for a unique constraint** under all concurrent write scenarios: if multiple requests arrive simultaneously without an appropriate constraint, the application risks creating duplicate data. You should also `MERGE` on a stable ID and then `SET` or `ON CREATE SET` mutable properties, rather than combining name and description into the identifying pattern.

## 9. Edge identifiers: why is this part easy to overlook?

In a graph, **an edge is also an element with its own identity**, though the business domain may or may not need a separate key for it.

Simple case:

```text
(Customer C001)-[:PLACED]->(Order O1001)
```

If each order is placed by only one customer, the `PLACED` relationship can be identified by the `(customerId, orderId)` pair together with the `PLACED` type; a separate `placementId` for the API is not strictly necessary.

Conversely, a person can **purchase the same product multiple times**:

```text
(Customer C001)-[:PURCHASED {at: 2026-11-01, quantity: 1}]->(Product P10)
(Customer C001)-[:PURCHASED {at: 2026-11-12, quantity: 2}]->(Product P10)
```

These two relationships share the same start node, end node, and `PURCHASED` type, yet represent **two distinct transactions**. To refund, trace, or modify each exact transaction, you need to add an identifier such as `purchaseId`, or better yet, model the transaction as an independent **`Order`/`Purchase` node**.

### How to choose a logical key for a relationship

You can define a relationship by the tuple:

```text
(sourceBusinessId, relationshipType, targetBusinessId, qualifier)
```

Here, `qualifier` can be `lineId`, `eventId`, a validity timestamp, or a role, if multiple relationships of the same type between two nodes are allowed.

However, this is an **application-level rule**; it does not mean the graph database automatically enforces uniqueness on that tuple of values. Different DBMSs, editions, and versions vary in their support for relationship property constraints; you must determine exactly where constraints are enforced or control it via a transaction node model.

### When an edge has its own lifecycle, consider turning it into a node

Suppose an order line item needs:

- A `lineId` for exact modification, cancellation, or refund.
- Its own fulfillment status.
- Shipping or refund events linked to **the line item itself**.

Instead of putting everything on the `CONTAINS` edge, you can use an `OrderLine` node:

```text
(Order O1001)-[:HAS_LINE]->(OrderLine L001)-[:OF_PRODUCT]->(Product P10)
                                  |
                                  +-- quantity = 2
                                  +-- unitPriceAtPurchase = 150000
                                  +-- fulfillmentStatus = "PENDING"
```

Then `lineId = "L001"` becomes the business key of a node with an independent lifecycle and relationships. A reasonable starting point is:

```cypher
CREATE CONSTRAINT order_line_id_unique IF NOT EXISTS
FOR (l:OrderLine)
REQUIRE l.lineId IS UNIQUE;
```

Choosing between an **edge with properties** and an **intermediate node** depends on identification, history, lifecycle, and query requirements. There is no single fixed choice for every business domain.

## 10. Neo4j example: creating nodes and relationships with clear identifiers

The commands in this section illustrate **a hypothetical dataset on an empty test database**. If practicing on a database that already contains duplicate IDs, resolve duplicate data before creating unique constraints. The `MERGE` statements below rely on the constraints from Section 8.

### 10.1. Creating three types of nodes

```cypher
MERGE (c:Customer {customerId: 'C001'})
ON CREATE SET
  c.name = 'Mai',
  c.loyaltyTier = 'SILVER';

MERGE (o:Order {orderId: 'O1001'})
ON CREATE SET
  o.status = 'PAID',
  o.createdAt = datetime('2026-11-10T08:30:00Z');

MERGE (p1:Product {sku: 'P10'})
ON CREATE SET p1.name = 'Book A';

MERGE (p2:Product {sku: 'P20'})
ON CREATE SET p2.name = 'Book B';
```

Each `MERGE` matches by label and business ID; `ON CREATE SET` assigns properties only when the node is newly created. If the business requires syncing product names when the data source changes, a separate update rule using `SET` must be defined.

### 10.2. Creating edges between existing nodes

```cypher
MATCH (c:Customer {customerId: 'C001'})
MATCH (o:Order {orderId: 'O1001'})
MERGE (c)-[:PLACED]->(o);

MATCH (o:Order {orderId: 'O1001'})
MATCH (p:Product {sku: 'P10'})
MERGE (o)-[line:CONTAINS]->(p)
SET line.quantity = 2,
    line.unitPriceAtPurchase = 150000;

MATCH (o:Order {orderId: 'O1001'})
MATCH (p:Product {sku: 'P20'})
MERGE (o)-[line:CONTAINS]->(p)
SET line.quantity = 1,
    line.unitPriceAtPurchase = 220000;
```

These commands apply the convention that **each order has at most one `CONTAINS` edge per product**. If one product is split into multiple independent line items in the same order, you need `lineId` or an `OrderLine` node as shown in Section 9.

`MERGE` on an edge pattern prevents creating duplicate edges of the same pattern during normal sequential execution; it does not by itself guarantee uniqueness under all concurrent edge-writing scenarios. For strong guarantees, appropriate constraints and transaction design are required.

### 10.3. Reading the list of products in an order

```cypher
MATCH (o:Order {orderId: 'O1001'})-[line:CONTAINS]->(p:Product)
RETURN
  o.orderId AS orderId,
  p.sku AS sku,
  p.name AS productName,
  line.quantity AS quantity,
  line.unitPriceAtPurchase AS unitPriceAtPurchase,
  line.quantity * line.unitPriceAtPurchase AS lineTotal
ORDER BY sku;
```

Two `CONTAINS` edges are returned per product; the `quantity` value resides **on each edge**, not on the product. From the sample data:

| orderId | sku | quantity | unitPriceAtPurchase | lineTotal |
|---|---|---:|---:|---:|
| O1001 | P10 | 2 | 150000 | 300000 |
| O1001 | P20 | 1 | 220000 | 220000 |

### 10.4. Traversing two edge types from customer to product

```cypher
MATCH (c:Customer {customerId: 'C001'})
      -[:PLACED]->(o:Order)
      -[line:CONTAINS]->(p:Product)
RETURN
  c.customerId AS customerId,
  o.orderId AS orderId,
  p.sku AS sku,
  line.quantity AS quantity
ORDER BY orderId, sku;
```

The query pattern explicitly specifies two traversal steps:

1. From customer `C001` across the `PLACED` edge to find orders.
2. From each order across the `CONTAINS` edge to find products.

The strength of the graph model is that path structure is expressed directly in the query.

### 10.5. Calculating an order's total amount from edge properties

```cypher
MATCH (o:Order {orderId: 'O1001'})-[line:CONTAINS]->(:Product)
RETURN o.orderId AS orderId,
       sum(line.quantity * line.unitPriceAtPurchase) AS totalVnd;
```

The expected result is `520000`. If there are discounts, shipping fees, refunds, or taxes, the actual total formula must incorporate those rules; the summation above only illustrates the role of **edge properties**.

## 11. Identifiers enable accurate update operations

### Updating a node via business ID

```cypher
MATCH (c:Customer {customerId: 'C001'})
SET c.name = 'Mai Nguyen'
RETURN c.customerId, c.name;
```

The name changes, while `customerId` remains `C001`, so the edges linking the customer to orders **do not have to be recreated because of a name change**.

### Updating an edge via its two endpoints

```cypher
MATCH (o:Order {orderId: 'O1001'})
      -[line:CONTAINS]->
      (p:Product {sku: 'P10'})
SET line.quantity = 3
RETURN o.orderId, p.sku, line.quantity;
```

This condition identifies a single logical relationship **provided the convention holds that there is one `CONTAINS` edge between the order and the product**. If multiple edges exist for the same pair of endpoints, `MATCH` can match multiple edges and `SET` will modify multiple relationships. In scenarios with multiple lines for the same product, match by `lineId` or switch to an `OrderLine` node.

### Deleting identifiable elements

A node with attached relationships generally cannot be deleted directly with `DELETE` without handling its connected relationships. Neo4j supports `DETACH DELETE` to delete a node along with its incident edges; this is a high-impact action and should only be performed when business rules permit deleting all links.

For example, with real customers, deleting a `Customer` node can break links to order history. Many systems choose to deactivate/anonymize information or transfer ownership according to policy rather than deleting all links. The approach must be based on retention and data compliance requirements.

## 12. Distinguishing "an edge between two nodes" from "a path"

An **edge** is a direct link. A **path** is a contiguous sequence of nodes and edges that may span one or more *hops*.

```text
Customer C001 --PLACED--> Order O1001 --CONTAINS--> Product P10
        \_____________________ 2 hops ___________________/
```

Example retrieving a two-hop path:

```cypher
MATCH p = (:Customer {customerId: 'C001'})
          -[:PLACED]->(:Order)
          -[:CONTAINS]->(:Product)
RETURN p
LIMIT 10;
```

A path does not necessarily have its own business ID if it is merely a **transient result of a traversal query**. It differs from an entity like `Order`, which can be created, updated, and retrieved independently.

When traversing multiple hops, branching can grow dramatically. A node with 1,000 outgoing edges can generate a huge number of paths at the next step. Therefore, you should set appropriate depth limits, edge types, starting conditions, and result limits; **having an index to find the starting node does not guarantee multi-hop graph traversal is always cheap**.

## 13. Are labeled property graphs and RDF the same?

Products broadly called **graph databases** may use different models. Two common conceptual families are:

| Aspect | Labeled property graph (e.g., Neo4j) | RDF graph |
|---|---|---|
| Core elements | Nodes and typed relationships | *Subject–predicate–object* triples |
| Representing relationships | Edge connecting two nodes, can carry properties | Predicate linking subject and object |
| Describing entities | Node labels and node properties | Triples with IRIs/literals; classes/types depend on ontology |
| Properties directly on edges | Natural part of a property graph | Typically requires additional modeling techniques for statement metadata |
| Typical query language | Cypher | SPARQL |

Conceptual RDF example:

```text
<customer/C001>  <placed>  <order/O1001> .
<order/O1001>    <contains> <product/P10> .
```

In RDF, an **IRI** is an important form of identifier. In a property graph, business ID properties combined with unique constraints are typically used. You should not directly port every Neo4j feature, such as properties on relationships, to an RDF store without understanding its model.

## 14. Principles for modeling nodes, edges, and IDs

When translating business requirements into a graph, answer in order:

**1. Which entities need their own lifecycle?** For example, customer, order, and product are three node types because they have independent identities and links.

**2. Which verb should the relationship express?** `PLACED`, `CONTAINS`, `FOLLOWS`, and `MEMBER_OF` should clearly state their meaning; avoid overly generic edge types like `RELATED` when the application needs to distinguish different business semantics.

**3. Does the direction of the relationship carry meaning?** `(User)-[:FOLLOWS]->(User)` is directed, whereas a friendship relationship can be modeled using an explicit symmetric rule.

**4. Who or what does a property describe?** Put the customer's name on the Customer node; put an order's purchase quantity on the CONTAINS edge or OrderLine node, not on Product.

**5. Which key looks up the element?** Choose a stable business ID with a defined uniqueness scope, declare constraints, and query by that ID.

**6. Can there be multiple edges of the same type between the same two nodes?** If yes, establish an identification rule for each interaction. When a relationship has its own lifecycle, consider an intermediate node.

**7. Where do actual queries start and how far do they traverse?** Starting nodes usually need fast lookup via label + ID property; bound fan-out and hop count to control cost.

### Readable naming conventions

| Component | Example | Guideline |
|---|---|---|
| Node label | `Customer`, `Order`, `Product` | Nouns indicating entities, consistent casing |
| Relationship type | `PLACED`, `CONTAINS`, `FOLLOWS` | Verbs or phrases with clear meaning |
| Business key | `customerId`, `orderId`, `productId` | Names reflecting scope and identity |
| Property | `name`, `status`, `createdAt` | Conveys meaning and data type |
| Relationship property | `quantity`, `since`, `unitPriceAtPurchase` | Describes the interaction/link itself |

For multi-tenant graphs, keys and queries must also account for `tenantId`. For systems with historical records, clearly distinguish the ID of an **entity** from the ID of a **version**, **event**, or **individual relationship instance**.

## 15. Common design mistakes

| Mistake | Consequence | Correction |
|---|---|---|
| Using `name` as the customer lookup key | Two people share a name; renaming breaks logical links | Use a stable `customerId` |
| Treating `:Customer` as a node identifier | Multiple nodes with the same label still need to be distinguished | Use a business key and unique constraint |
| Exposing internal IDs in external APIs | Hard to maintain across migrations, delete/recreate, environment changes | Expose an application-managed business ID |
| Writing `MERGE` alone without a unique constraint | Risk of duplicate records under concurrent writes | Create ID constraints and design transactions properly |
| Putting order `quantity` on the Product node | A product participates in many different orders | Move it to the CONTAINS edge or an OrderLine node |
| Treating `FOLLOWS` as a bidirectional relationship | Wrong semantics for following | Express direction and relationship rules explicitly |
| Updating an edge by endpoints when parallel edges exist | Can accidentally modify/delete multiple transactions | Add a relationship identifier or transaction node |
| Turning every small value into a node | Cluttered graph, queries require extra hops | Keep descriptive values as properties |
| Stuffing arbitrary nested objects into one property | Incompatible with supported property types | Use simple properties or child nodes |
| Traversing from nodes without selective keys or depth bounds | High traversal cost, exploding result sets | Start with ID/index, restrict edge types and hop count |

## 16. Practice exercises

### Exercise 1: Classify nodes, edges, and properties

A learning system has **students**, **courses**, and **instructors**. Students enroll in courses with an enrollment date and progress; instructors teach courses.

Classify the following:

- `Student`, `Course`, `Instructor`.
- `ENROLLED_IN`, `TEACHES`.
- `studentId`, `courseId`, `instructorId`.
- `enrolledAt`, `progressPercent`.

Hint: the three nouns are node types; the two verbs are edge types. `studentId`/`courseId`/`instructorId` are node business IDs. `enrolledAt` and `progressPercent` belong to **an enrollment instance**; if each student can enroll in each course only once, they can sit on the `ENROLLED_IN` edge. If learners can re-enroll multiple times, you need an enrollment ID or an `Enrollment` node.

### Exercise 2: Why are two people with the same name still two nodes?

Suppose:

```text
(:Student {studentId: "S01", name: "An"})
(:Student {studentId: "S02", name: "An"})
```

Explain why you cannot `MERGE` students by `name`. Propose a constraint and a query to find S02 specifically.

One way to implement this:

```cypher
CREATE CONSTRAINT student_id_unique IF NOT EXISTS
FOR (s:Student)
REQUIRE s.studentId IS UNIQUE;

MATCH (s:Student {studentId: 'S02'})
RETURN s.name, s.studentId;
```

### Exercise 3: Multiple edges between the same two nodes

A student enrolls in course C01 in March, cancels, and then re-enrolls in July. If two `ENROLLED_IN` edges are stored between Student S01 and Course C01, how can you accurately identify a specific enrollment to issue a refund or grant a certificate?

Hint: create an `enrollmentId` for each enrollment, or model it as:

```text
(Student S01)-[:HAS_ENROLLMENT]->(Enrollment E001)-[:FOR_COURSE]->(Course C01)
(Student S01)-[:HAS_ENROLLMENT]->(Enrollment E002)-[:FOR_COURSE]->(Course C01)
```

When each enrollment has its own lifecycle, status, and relationships, an `Enrollment` node usually makes the design easier to manage.

### Exercise 4: Two-hop query on the order graph

Based on the data in Section 10, write a query to retrieve all products purchased by `C001` and the total quantity per SKU. An example:

```cypher
MATCH (:Customer {customerId: 'C001'})-[:PLACED]->(:Order)
      -[line:CONTAINS]->(p:Product)
RETURN p.sku AS sku, sum(line.quantity) AS totalQuantity
ORDER BY sku;
```

If reporting policy only counts paid orders, add a filter on the Order node, such as `(o:Order)` and `WHERE o.status = 'PAID'`.

## 17. Conclusion

The graph model is built from **nodes carrying identity**, **edges expressing relationships**, and **properties describing both entities and interactions**. `Customer` and `Product` nodes can share identical names or values while remaining distinct entities; the `CONTAINS` edge holds the purchase quantity and transaction price because those values belong to the order–product relationship.

The key design point is separating **stable business identifiers** from labels, display names, and DBMS internal IDs. You must define the uniqueness scope, declare constraints where possible, account for parallel edges, and use intermediate nodes for relationships that require their own lifecycle or ID.

When you clearly understand the four components **node – relationship – property – identifier**, you can design graphs that reflect business semantics and write accurate traversal queries without confusing an entity, a single interaction, and a transient path.
