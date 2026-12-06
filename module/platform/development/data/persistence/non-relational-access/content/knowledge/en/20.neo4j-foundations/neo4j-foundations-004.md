# Cypher with MATCH, CREATE, MERGE, SET, and DELETE

## 1. From Tabular and Document Data to Graph Queries

In the **DATA_PERSISTENCE_NON_RELATIONAL_ACCESS** module, Java applications explore multiple NoSQL models: MongoDB stores documents, Redis provides key-value access, Cassandra optimizes wide-column access patterns, and **Neo4j** stores data under the **property graph** model. This lesson belongs to the **Neo4j Foundations** chapter and focuses on five foundational Cypher clauses: **MATCH, CREATE, MERGE, SET, and DELETE**.

Suppose the Order Service needs to answer:

1. Which customer placed a specific order?
2. Which orders has a customer placed, ordered newest first?
3. Which products are frequently purchased together with the product currently viewed?
4. When receiving an <code>OrderPlaced</code> event again, how do we avoid creating duplicate customer/order/relationship records?
5. When deleting an order projection or old relationships, how do we avoid accidentally deleting another tenant's data?

These are questions where **relationships between entities** form a core part of the read path. Neo4j lets you describe a relationship pattern directly in Cypher rather than forcing the application to fetch multiple ID lists and join them in Java.

### Learning Objectives

After this lesson, learners will be able to:

- Model nodes, labels, relationships, relationship types, directions, and properties.
- Read Cypher syntax accurately for node/relationship patterns, variables, and parameters.
- Use <code>MATCH</code> and <code>OPTIONAL MATCH</code> to read graphs with filters, projections, sorting, and limits.
- Understand that <code>CREATE</code> **always creates** the specified elements and when that causes duplicates.
- Use <code>MERGE</code> to match-or-create patterns, plus <code>ON CREATE SET</code> and <code>ON MATCH SET</code> to control updates.
- Explain why <code>MERGE</code> **does not automatically guarantee** business uniqueness in every concurrent scenario.
- Use <code>SET</code>, <code>REMOVE</code>, and null properly under Neo4j semantics.
- Distinguish deleting relationships/nodes with <code>DELETE</code> from <code>DETACH DELETE</code>.
- Design parameterized queries, unique constraints/indexes, transaction boundaries, and tenant scoping.
- Execute queries using the Neo4j Java Driver while managing <code>Driver</code>, <code>Session</code>, transaction retries, and result consumption.
- Inspect <code>EXPLAIN</code>/<code>PROFILE</code> plans, write integration tests, and define boundaries between Neo4j and other data stores.

## 2. Property Graph: Key Components to Remember

A property graph consists of:

- **Node:** an entity such as a customer, order, or product.
- **Label:** a tag classifying nodes, e.g., <code>:Customer</code>, <code>:Order</code>, <code>:Product</code>. A node can carry multiple labels.
- **Relationship:** a directed edge connecting two nodes, e.g., <code>:PLACED</code>, <code>:CONTAINS</code>, <code>:FOLLOWS</code>.
- **Relationship type:** the edge category name; each relationship has one type.
- **Properties:** key–value pairs on nodes/relationships, e.g., <code>customerId</code>, <code>status</code>, <code>quantity</code>.
- **Path:** a sequence of nodes and relationships connected according to a pattern.

Conceptual example:

~~~mermaid
flowchart LR
    C["Customer: tenant-a / cust-01"] -->|PLACED| O1["Order: ord-101"]
    C -->|PLACED| O2["Order: ord-102"]
    O1 -->|CONTAINS quantity=2| P1["Product: P-101"]
    O1 -->|CONTAINS quantity=1| P2["Product: P-102"]
    O2 -->|CONTAINS quantity=1| P1
~~~

In Cypher, nodes are written in parentheses <code>()</code> and relationships as <code>-[:TYPE]-&gt;</code>. The arrow indicates the stored relationship direction. Neo4j can match relationships in reverse or regardless of direction if the pattern allows, yet **direction must be defined consistently in the domain model**.

### 2.1. Business Identifiers Should Be Explicit

A customer with <code>customerId="cust-01"</code> is not necessarily the same entity across all tenants. In a multi-tenant system, identity may be the pair:

~~~text
(tenantId = tenant-a, customerId = cust-01)
(tenantId = tenant-b, customerId = cust-01)
~~~

These are **two distinct Customers**. Clearly define node types, business keys, and tenant boundaries up front; later <code>MATCH</code>/<code>MERGE</code> queries depend on those choices.

### 2.2. A Neo4j Graph Does Not Replace Every Other Data Store

Suppose MongoDB holds authoritative orders, Redis holds product caches, Cassandra stores activity timelines, and Neo4j acts as a projection for purchase relationships. A <code>CREATE</code>/<code>MERGE</code> in Neo4j does not share a single transaction with MongoDB, Redis, and Cassandra. That shapes your event consumption, idempotency, retry handling, and reconciliation strategies covered later.

## 3. Anatomy of a Cypher Statement

A typical read query looks like:

~~~cypher
MATCH (c:Customer)-[:PLACED]->(o:Order)
WHERE c.tenantId = $tenantId
  AND c.customerId = $customerId
RETURN o.orderId AS orderId,
       o.status AS status
ORDER BY o.createdAt DESC
LIMIT 20;
~~~

Meaning:

| Component | Effect |
|---|---|
| <code>MATCH</code> | Find matching patterns in the graph |
| <code>(c:Customer)</code> | Variable <code>c</code> represents a node carrying label Customer |
| <code>-[:PLACED]-&gt;</code> | Relationship of type PLACED, directed Customer → Order |
| <code>(o:Order)</code> | Variable <code>o</code> represents an Order node |
| <code>WHERE</code> | Filter matched results |
| <code>$tenantId</code> | Parameter passed from Java/driver; never concatenate literals into queries |
| <code>RETURN</code> | Select values sent back to the client |
| <code>AS</code> | Assign an alias to a result field |
| <code>ORDER BY</code> | Sort results |
| <code>LIMIT</code> | Cap the number of returned records |

Cypher is not SQL, even though some keywords look familiar. Its core mechanism is **node-and-relationship pattern matching**, not implicit joins over foreign keys.

### 3.1. Variables Are Scoped Only to the Query

In <code>MATCH (c:Customer)</code>, <code>c</code> is a local query variable, not a node name stored on disk. Likewise, <code>o</code> is a matched node, not automatically a Java object. When using <code>WITH</code> to reshape a pipeline, only variables carried forward through <code>WITH</code> remain referenceable in subsequent scopes.

### 3.2. Labels and Relationship Types Are Not Ordinary String Values

<code>:Customer</code> is a label, <code>:PLACED</code> is a relationship type, whereas <code>c.customerId</code> is a property. These structural identifiers cannot automatically be bound via the same <code>$value</code> mechanism as scalar values across all Neo4j versions. When dynamic structure is needed, use syntax supported by your Neo4j version or an allowlist of fixed identifiers; never splice unchecked user input into query strings.

### 3.3. Directionality of Relationships

~~~cypher
MATCH (c:Customer)-[:PLACED]->(o:Order)
RETURN c.customerId, o.orderId;
~~~

differs from:

~~~cypher
MATCH (o:Order)-[:PLACED]->(c:Customer)
RETURN c.customerId, o.orderId;
~~~

when data is actually stored in the Customer → Order direction. To match regardless of direction, write:

~~~cypher
MATCH (c:Customer)-[:PLACED]-(o:Order)
RETURN c.customerId, o.orderId;
~~~

However, use undirected patterns only when business semantics call for them; doing so otherwise can mask edges created backward or widen the match set unnecessarily.

## 4. Creating Sample Data and Protecting Business Keys

Before illustrating the clauses, establish the model:

~~~text
Customer:
  label: Customer
  key: tenantId + customerId
  other properties: name, createdAt

Order:
  label: Order
  key: tenantId + orderId
  other properties: status, totalCents, createdAt

Product:
  label: Product
  key: tenantId + sku
  other properties: name, category

Relationship:
  (Customer)-[:PLACED]->(Order)
  (Order)-[:CONTAINS {quantity}]->(Product)
~~~

In Neo4j 5.x, define unique constraints on business keys (verify syntax and Edition against your environment):

~~~cypher
CREATE CONSTRAINT customer_identity IF NOT EXISTS
FOR (c:Customer)
REQUIRE (c.tenantId, c.customerId) IS UNIQUE;
~~~

~~~cypher
CREATE CONSTRAINT order_identity IF NOT EXISTS
FOR (o:Order)
REQUIRE (o.tenantId, o.orderId) IS UNIQUE;
~~~

~~~cypher
CREATE CONSTRAINT product_identity IF NOT EXISTS
FOR (p:Product)
REQUIRE (p.tenantId, p.sku) IS UNIQUE;
~~~

These constraints prevent two nodes with the same label from sharing **the same key tuple** when values are present within constraint scope. **Composite uniqueness does not make every key property mandatory** in all configurations. If required fields must never be absent, validate in the application and consider existence/key constraints supported by your Neo4j version and edition.

### 4.1. Why Must Constraints Exist Before Concurrent MERGE?

<code>MERGE</code> searches for a pattern and creates it if missing. When concurrent transactions touch the same business key without an appropriate constraint, never rely on <code>MERGE</code> alone as proof of global uniqueness. Unique constraints enforce the invariant inside the database; under contention, a transaction may receive a conflict/constraint error, which the application must handle and retry per error category.

### 4.2. DDL Should Not Run on Every Request

<code>CREATE CONSTRAINT</code> may scan data/indexes and fails if duplicates already exist. Run it inside an owned migration process, measure impact, and plan duplicate cleanup before enabling constraints; never let hundreds of pods fire DDL on startup while taking live traffic before the schema is ready.

### 4.3. Do Not Rely on elementId as a Business Key

Neo4j maintains internal identifiers for nodes/relationships and exposes <code>elementId()</code> for specific purposes, yet internal IDs must not serve as durable business keys across MongoDB, Redis, or event streams. Use stable <code>customerId</code>, <code>orderId</code>, and <code>eventId</code> paired with explicit tenant scope.

## 5. MATCH: Finding Nodes by Label and Properties

A query finding a single customer:

~~~cypher
MATCH (c:Customer)
WHERE c.tenantId = $tenantId
  AND c.customerId = $customerId
RETURN c.customerId AS customerId,
       c.name AS name;
~~~

You can use a shorter **map pattern**:

~~~cypher
MATCH (c:Customer {
  tenantId: $tenantId,
  customerId: $customerId
})
RETURN c.name AS name;
~~~

Both express the same common equality predicate. If a unique index exists on <code>(tenantId,customerId)</code> and the query aligns, the engine can perform an index seek instead of scanning all Customers; verify using <code>EXPLAIN</code>/<code>PROFILE</code> rather than assuming.

### 5.1. MATCH a Directed Relationship

~~~cypher
MATCH (c:Customer {
    tenantId: $tenantId,
    customerId: $customerId
})-[:PLACED]->(o:Order)
RETURN o.orderId AS orderId,
       o.status AS status,
       o.totalCents AS totalCents
ORDER BY o.createdAt DESC, o.orderId DESC
LIMIT $limit;
~~~

In multi-tenant applications, also enforce that **the order belongs to the same tenant**:

~~~cypher
MATCH (c:Customer {
    tenantId: $tenantId,
    customerId: $customerId
})-[:PLACED]->(o:Order {tenantId: $tenantId})
RETURN o.orderId AS orderId, o.status AS status
ORDER BY o.createdAt DESC, o.orderId DESC
LIMIT $limit;
~~~

Filtering the target node protects tenant scoping if legacy data contains cross-tenant edges. Still, **preventing cross-tenant edges** must be enforced on the write path; filtering only on reads does not repair corrupted data.

### 5.2. MATCH Returns Only What Exists

If a pattern does not match, no row is produced. Do not confuse "no relationship" with "Customer does not exist": a Customer→Order query returns zero rows even when the Customer exists but has placed no orders.

### 5.3. Anchoring by ID and Traversing Along an Edge

~~~cypher
MATCH (o:Order {
    tenantId: $tenantId,
    orderId: $orderId
})
MATCH (c:Customer)-[:PLACED]->(o)
WHERE c.tenantId = $tenantId
RETURN c.customerId AS customerId,
       c.name AS name;
~~~

Finding the Order by business key first establishes a selective starting point, then traverses to find its owner. If data or links can be inconsistent, define clear rules for 0, 1, or multiple owners; never assume a `PLACED` edge is unique purely from its type name.

## 6. Multi-Step MATCH, Fan-Out, and Path Variables

A query finding customers who bought a specific product:

~~~cypher
MATCH (c:Customer {tenantId: $tenantId})
      -[:PLACED]->(o:Order {tenantId: $tenantId})
      -[:CONTAINS]->(p:Product {
          tenantId: $tenantId,
          sku: $sku
      })
RETURN DISTINCT c.customerId AS customerId
LIMIT 100;
~~~

Readable, yet watch out for:

- A customer can buy the product in multiple orders, yielding duplicate rows before <code>DISTINCT</code>.
- Order/Product nodes can have high fan-out; traversal cost grows with traversed edges.
- If the query starts from all Customers in a large tenant instead of an indexed Product SKU, the planner might pick an expensive path; inspect the real plan.
- <code>LIMIT 100</code> does not automatically make a query cheap if many matches must be traversed to compute `DISTINCT` or sorting.

### 6.1. Path Variables

~~~cypher
MATCH path =
      (c:Customer {tenantId: $tenantId})
      -[:PLACED]->(o:Order)
      -[:CONTAINS]->(p:Product {sku: $sku})
WHERE o.tenantId = $tenantId
  AND p.tenantId = $tenantId
RETURN path
LIMIT 10;
~~~

A path can be convenient for visualization and graph exploration, yet never return entire paths containing sensitive properties from an API when the client only needs a few IDs. In production, use intentional projections to bound payloads and enforce access control.

### 6.2. Variable-Length Relationships and Traversal Bounds

Cypher has syntax for matching multi-hop relationships; syntax and quantified path pattern capabilities vary across Neo4j versions. For multi-hop queries, **bound depth, types, and fan-out**, and monitor query plans. Never let clients specify unbounded hop counts because high-degree nodes cause path counts to explode.

### 6.3. Cartesian Products from Unconnected MATCH Clauses

~~~cypher
MATCH (c:Customer), (p:Product)
RETURN c.customerId, p.sku
LIMIT 10;
~~~

This forms a Cartesian product of both matched sets. A small <code>LIMIT</code> does not prove the overall query is cheap, especially if paired with sorting or aggregation. When nodes are related, express the relationship pattern or explicit join keys; if a cross product is truly intended, bound inputs and cost.

## 7. OPTIONAL MATCH: Returning Nodes Even When Relationships Are Absent

An API wants Customers along with their newest Order, even for Customers with no Orders:

~~~cypher
MATCH (c:Customer {
  tenantId: $tenantId,
  customerId: $customerId
})
OPTIONAL MATCH (c)-[:PLACED]->(o:Order {
  tenantId: $tenantId
})
RETURN c.customerId AS customerId,
       o.orderId AS orderId;
~~~

When Customer exists without Orders, <code>o</code> becomes **null** in the result. When Customer does not exist, the initial `MATCH` produces zero rows. Those are two distinct outcomes.

### 7.1. Scoping WHERE Properly with OPTIONAL MATCH

If an Order condition must apply **during the optional match**, place it inside the pattern or attach `WHERE` directly to the `OPTIONAL MATCH`:

~~~cypher
MATCH (c:Customer {
  tenantId: $tenantId,
  customerId: $customerId
})
OPTIONAL MATCH (c)-[:PLACED]->(o:Order)
WHERE o.tenantId = $tenantId
  AND o.status = 'PAID'
RETURN c.customerId AS customerId,
       o.orderId AS paidOrderId;
~~~

Moving `WHERE` into a later stage and filtering `o.status` without handling null can accidentally discard Customers without Orders, turning `OPTIONAL MATCH` into an inner join.

### 7.2. Do Not Confuse OPTIONAL MATCH with "One Order"

If a Customer has 100 Orders, the query returns 100 rows. To fetch only the latest Order, use an appropriate subquery/aggregation/ordering pattern while controlling fan-out rather than merely adding <code>OPTIONAL</code>. For example:

~~~cypher
MATCH (c:Customer {
  tenantId: $tenantId,
  customerId: $customerId
})
CALL (c) {
  OPTIONAL MATCH (c)-[:PLACED]->(o:Order)
  WHERE o.tenantId = $tenantId
  RETURN o
  ORDER BY o.createdAt DESC, o.orderId DESC
  LIMIT 1
}
RETURN c.customerId AS customerId,
       o.orderId AS newestOrderId;
~~~

This illustrates a **CALL subquery with newer variable-scoping syntax in recent Neo4j 5.x releases**, whose syntax depends on version. If your deployment lacks that scoped-variable syntax, use the version's standard variable-import syntax or an appropriate aggregation query. For a single Customer, you can use <code>OPTIONAL MATCH</code> followed by <code>WITH ... ORDER BY ... LIMIT 1</code>, though always test multi-Customer behavior before using it in list APIs.

## 8. WHERE, Parameters, Nulls, and Type Comparisons

### 8.1. Conditional Comparisons

~~~cypher
MATCH (o:Order)
WHERE o.tenantId = $tenantId
  AND o.totalCents >= $minimumCents
  AND o.status IN ['PAID', 'SHIPPED']
RETURN o.orderId, o.totalCents
ORDER BY o.totalCents DESC
LIMIT $limit;
~~~

<code>AND</code>, <code>OR</code>, <code>NOT</code>, and <code>IN</code> support logical filtering. When combining `AND` and `OR`, use parentheses to make precedence explicit:

~~~cypher
WHERE o.tenantId = $tenantId
  AND (o.status = 'PAID' OR o.status = 'SHIPPED')
~~~

Never write:

~~~cypher
WHERE o.tenantId = $tenantId
  AND o.status = 'PAID' OR o.status = 'SHIPPED'
~~~

assuming all results remain tenant-scoped. The `SHIPPED` branch is no longer constrained by tenant as intended.

### 8.2. Null / Missing Properties

In Neo4j's property graph, an ordinary property **is not stored with an explicit null distinct from a missing property**. <code>SET n.prop = null</code> deletes the property, matching <code>REMOVE n.prop</code> in its removal goal.

To check that a property exists, use:

~~~cypher
MATCH (o:Order)
WHERE o.tenantId = $tenantId
  AND o.cancelledAt IS NOT NULL
RETURN o.orderId, o.cancelledAt;
~~~

To check that it is missing:

~~~cypher
MATCH (o:Order)
WHERE o.tenantId = $tenantId
  AND o.cancelledAt IS NULL
RETURN o.orderId;
~~~

Never write <code>= null</code> or <code>&lt;&gt; null</code> as ordinary comparisons, because Cypher null logic uses <code>IS NULL</code>/<code>IS NOT NULL</code>. Comparing a missing property against a regular value yields null/unknown, affecting <code>WHERE</code>.

### 8.3. Money and Time

If orders store integer <code>totalCents</code>, pass matching integer/long parameters. Never use floating-point doubles for monetary amounts requiring exactness.

For timestamps, Neo4j supports temporal types such as date/datetime/localdatetime. Standardize which temporal type you store, timezone rules, and Java conversion types. Never mix ISO strings with temporal datetimes expecting range queries and indexes to behave identically.

### 8.4. LIMIT and Parameters

<code>LIMIT $limit</code> accepts an integer parameter; the application must still validate and cap <code>limit</code> (e.g., 1–100) before sending. Parameters separate data from query syntax, yet **do not automatically limit traversal depth or scanned rows**.

## 9. CREATE: Always Creating New Nodes and Relationships

<code>CREATE</code> creates the entities specified in its pattern. It **does not check for existing nodes with matching properties** beforehand. That is the first distinction to remember before writing event-ingestion APIs with retries.

~~~cypher
CREATE (c:Customer {
    tenantId: $tenantId,
    customerId: $customerId,
    name: $name,
    createdAt: datetime()
})
RETURN c.customerId AS customerId;
~~~

If executed twice without constraints, two nodes share the same business key. With a unique constraint, the second insert fails with a constraint violation; `CREATE` **does not** turn into an upsert automatically.

### 9.1. CREATE on a Full Pattern

~~~cypher
CREATE
    (c:Customer {
        tenantId: 'tenant-a',
        customerId: 'cust-demo',
        name: 'Sample customer'
    })-[:PLACED {
        source: 'demo'
    }]->(o:Order {
        tenantId: 'tenant-a',
        orderId: 'ord-demo',
        status: 'CREATED',
        totalCents: 259000
    })
RETURN c.customerId, o.orderId;
~~~

This creates a new Customer, a new Order, and a new relationship. **It does not link the order to an existing Customer.** Use this form only when intending to create all three elements in the same transaction.

### 9.2. Creating a Relationship Between Two Existing Nodes

~~~cypher
MATCH (c:Customer {
    tenantId: $tenantId,
    customerId: $customerId
})
MATCH (o:Order {
    tenantId: $tenantId,
    orderId: $orderId
})
CREATE (c)-[r:PLACED {
    createdAt: $occurredAt
}]->(o)
RETURN c.customerId, o.orderId;
~~~

This locates both endpoints first and creates a relationship. If re-executed, `CREATE` adds **parallel relationships with the same endpoints and type**, because property graphs permit parallel edges. When business rules require a unique relationship, use `MERGE` with an appropriate pattern and concurrency/idempotency controls.

### 9.3. When Is CREATE Appropriate?

- Creating genuinely distinct new entities/events each time, each with an independent identity.
- Seeding test fixtures in an isolated database.
- Initial imports with deduplication plans and unique constraints.
- When business rules demand insert-only semantics, surfacing conflicts explicitly.

Never use unguarded `CREATE` to replay an event after a timeout: the server may have committed even though the client missed the reply, producing duplicates on retry.

## 10. MERGE: Match or Create an **Entire Pattern**

<code>MERGE</code> checks whether a pattern exists and creates it if missing according to Cypher semantics. For a single node:

~~~cypher
MERGE (c:Customer {
    tenantId: $tenantId,
    customerId: $customerId
})
RETURN c.customerId AS customerId;
~~~

This is commonly used to match-or-create a Customer. Still, **MERGE does not replace unique constraints under concurrent transactions**. Enforce database-level business-key constraints, validate input, and handle transient/constraint failures properly.

### 10.1. Do Not MERGE on Mutable Fields

Wrong:

~~~cypher
MERGE (c:Customer {
    tenantId: $tenantId,
    customerId: $customerId,
    name: $name
})
RETURN c;
~~~

If a customer changes their name, the entire pattern no longer matches. Neo4j tries to create a second Customer node or throws a constraint error instead of updating the name. Correct approach:

~~~cypher
MERGE (c:Customer {
    tenantId: $tenantId,
    customerId: $customerId
})
SET c.name = $name
RETURN c.customerId, c.name;
~~~

The `MERGE` key should contain only **immutable business identity**; names, prices, statuses, and last-seen timestamps are business attributes that change over time.

### 10.2. ON CREATE SET and ON MATCH SET

~~~cypher
MERGE (c:Customer {
    tenantId: $tenantId,
    customerId: $customerId
})
ON CREATE SET
    c.createdAt = $createdAt,
    c.name = $name
ON MATCH SET
    c.lastSeenAt = $seenAt
RETURN c.customerId,
       c.createdAt,
       c.lastSeenAt;
~~~

- <code>ON CREATE SET</code> runs only when `MERGE` creates the node.
- <code>ON MATCH SET</code> runs only when `MERGE` matches an existing node.
- An unconditional <code>SET</code> after `MERGE` runs regardless of match or creation for rows passing through.
- If every retry passes a fresh <code>seenAt=datetime()</code>, final state still changes; you cannot claim the whole operation is strictly idempotent.

For event replay, use timestamps from the **original event** rather than regenerating timestamps in the consumer. You also need guards preventing late events from overwriting newer state.

### 10.3. MERGE Does Not Clean Up Legacy Duplicates

If two Customers with the same key already exist without constraints, `MERGE` can match multiple nodes and multiply output rows. It never deduplicates existing data. Run migration/deduplication before enabling unique constraints and deploying new writers.

### 10.4. Nulls in MERGE Keys

Never treat <code>null</code> as a wildcard. A `MERGE` property map with a null identity property fails. Validate <code>tenantId</code>, <code>customerId</code>, and <code>orderId</code> before issuing the command.

## 11. MERGE Relationships: Match Endpoints First

An anti-pattern:

~~~cypher
MERGE (c:Customer {
    tenantId: $tenantId,
    customerId: $customerId
})-[:PLACED]->(o:Order {
    tenantId: $tenantId,
    orderId: $orderId
})
RETURN c, o;
~~~

This merges **the entire pattern**. When Customer and Order already exist without `PLACED`, the query can attempt to create the whole pattern—causing duplicate nodes or constraint errors instead of reusing both existing nodes independently as intended.

The proper pattern handles endpoints separately before merging the relationship:

~~~cypher
MERGE (c:Customer {
    tenantId: $tenantId,
    customerId: $customerId
})
ON CREATE SET c.name = $customerName

MERGE (o:Order {
    tenantId: $tenantId,
    orderId: $orderId
})
ON CREATE SET
    o.status = $status,
    o.totalCents = $totalCents

MERGE (c)-[r:PLACED]->(o)
ON CREATE SET r.createdAt = $occurredAt

RETURN c.customerId AS customerId,
       o.orderId AS orderId;
~~~

Unique constraints on node identities prevent duplicate nodes under concurrency. For relationships, `MERGE` with appropriate locking/transaction behavior expresses "one edge" in common scenarios, though you still need integration/concurrency tests and explicit edge identities whenever multiple edges between the same endpoints are valid.

### 11.1. MATCH When an Endpoint Must Already Exist

If consumers must not create stub Customers upon receiving an Order:

~~~cypher
MATCH (c:Customer {
    tenantId: $tenantId,
    customerId: $customerId
})
MERGE (o:Order {
    tenantId: $tenantId,
    orderId: $orderId
})
ON CREATE SET o.status = $status
MERGE (c)-[:PLACED]->(o)
RETURN o.orderId;
~~~

If the Customer is absent, `MATCH` yields 0 rows and no Order is created by this pipeline. That is **correct** when the event requires an existing Customer, or **wrong** if the event carries full Customer details yet arrives out of order. Choose according to ownership and event contracts.

### 11.2. Relationships with Their Own Event IDs

If a Customer interacts multiple times with the same Order:

~~~cypher
MATCH (c:Customer {
    tenantId: $tenantId,
    customerId: $customerId
})
MATCH (o:Order {
    tenantId: $tenantId,
    orderId: $orderId
})
MERGE (c)-[r:INTERACTED {
    eventId: $eventId
}]->(o)
ON CREATE SET r.occurredAt = $occurredAt
RETURN r.eventId;
~~~

For global event identity, protect uniqueness across more than just that endpoint pair—for example using an event node with a unique constraint or a relationship uniqueness constraint where supported by your version and edition. Never `MERGE` on `eventId` while ignoring the risk that the same `eventId` gets created between different endpoints.

### 11.3. MERGE Does Not Resolve Late-Arriving Updates

First receiving `OrderPaid(version=8)`, then replaying `OrderCreated(version=6)`. If a post-`MERGE` clause unconditionally executes <code>SET o.status = $status</code>, state regresses. Identity deduplication and event ordering/versioning are distinct requirements. Add version guards and test concurrency, or use ordered consumers plus reconciliation.

## 12. SET: Updating Properties and Labels

### 12.1. Setting One or More Properties

~~~cypher
MATCH (o:Order {
    tenantId: $tenantId,
    orderId: $orderId
})
SET o.status = 'PAID',
    o.paidAt = $paidAt
RETURN o.orderId, o.status, o.paidAt;
~~~

If no Order matches, no node is updated. Zero affected rows does not tell you whether the ID was missing, the tenant differed, a status filter failed, or a required relationship was absent.

### 12.2. SET += map Preserves Other Properties

~~~cypher
MATCH (o:Order {
    tenantId: $tenantId,
    orderId: $orderId
})
SET o += $updates
RETURN o.orderId, o.status;
~~~

<code>SET o += map</code> updates keys present in the map while keeping unrelated keys intact. However, if callers control the map without allowlisting, they can tamper with <code>tenantId</code>, <code>orderId</code>, or authorization fields. Moreover, null values in the map delete those properties. Distinguish omitted fields from explicit nulls in PATCH DTOs.

### 12.3. SET = map Replaces the Entire Property Map

~~~cypher
MATCH (o:Order {
    tenantId: $tenantId,
    orderId: $orderId
})
SET o = $replacement
RETURN o;
~~~

This **replaces all properties**. If `$replacement` omits <code>tenantId</code>/<code>orderId</code>, identifying keys vanish or the constraint rejects the query. Never use it for client-submitted partial updates.

| Expression | Semantics |
|---|---|
| <code>SET n.field = value</code> | Update a single field |
| <code>SET n += map</code> | Add/update keys present in map |
| <code>SET n = map</code> | Replace the entire property set |
| <code>SET n.field = null</code> | Remove property |
| <code>SET n:Label</code> | Add label |

### 12.4. SET Label

~~~cypher
MATCH (c:Customer {
    tenantId: $tenantId,
    customerId: $customerId
})
SET c:VipCustomer
RETURN labels(c) AS labels;
~~~

Labels aid classification and indexing, yet are not security boundaries. If VIP status changes frequently, consider a <code>tier</code> property or explicit rules governing label addition/removal, evaluating effects on indexes and data.

### 12.5. An Atomic Statement Within a Transaction Still Has Retry Risk

~~~cypher
MATCH (p:Product {
    tenantId: $tenantId,
    sku: $sku
})
SET p.viewCount = coalesce(p.viewCount, 0) + 1
RETURN p.viewCount AS viewCount;
~~~

An update statement inside a Neo4j transaction is atomic within the database, yet **not idempotent** if executed twice after a timeout. Use stable event IDs and deduplication when exact counting per logical event is required.

### 12.6. Do Not Overwrite State from Late Events

When processing `OrderCreated(version=6)` after `OrderPaid(version=8)`, <code>SET o.status='CREATED'</code> reverts state backward. Store <code>lastAppliedVersion</code> and use conditional updates with appropriate transaction/concurrency semantics; test races against a real Neo4j instance. Merging a node solves node existence, not ordering.

## 13. REMOVE, NULL, and Deleting Properties

To delete a property:

~~~cypher
MATCH (c:Customer {
    tenantId: $tenantId,
    customerId: $customerId
})
REMOVE c.legacyFlag
RETURN c.customerId;
~~~

Equivalent in intent:

~~~cypher
MATCH (c:Customer {
    tenantId: $tenantId,
    customerId: $customerId
})
SET c.legacyFlag = null
RETURN c.customerId;
~~~

Neo4j does not store explicit null properties separately from absent properties as some document stores do. Hence <code>IS NULL</code> indicates an absent/unset property, and <code>SET ... = null</code> removes it.

### 13.1. REMOVE Label

~~~cypher
MATCH (c:Customer {
    tenantId: $tenantId,
    customerId: $customerId
})
REMOVE c:VipCustomer
RETURN labels(c);
~~~

The label is removed while the node and its relationships remain. Removing a label affects constraints and indexes tied to that label; never treat `REMOVE` label as a way to bypass validation.

### 13.2. Privacy and Anonymization

When erasing PII, removing an email property does not automatically clear personal data from relationships, backups, or MongoDB/Cassandra projections. You need a data inventory, legal retention policies, and propagation/reconciliation—not a single `REMOVE` query.

## 14. DELETE vs. DETACH DELETE

<code>DELETE</code> deletes the specified nodes or relationships. It does not automatically strip edges when deleting a node.

### 14.1. Deleting a Relationship

~~~cypher
MATCH (c:Customer {
    tenantId: $tenantId,
    customerId: $customerId
})-[r:PLACED]->(o:Order {
    tenantId: $tenantId,
    orderId: $orderId
})
DELETE r;
~~~

Customer and Order remain intact. If parallel `PLACED` edges exist, the pattern matches and deletes all of them; to delete one specific event, identify the relationship with a valid identity.

### 14.2. DELETE on a Node Without Relationships

~~~cypher
MATCH (o:Order {
    tenantId: $tenantId,
    orderId: $orderId
})
DELETE o;
~~~

If Order still has any relationships, plain `DELETE` on the node is rejected by Neo4j. Do not retry this error infinitely; decide whether to delete edges first or adjust policy.

### 14.3. DETACH DELETE a Node and All Its Relationships

~~~cypher
MATCH (o:Order {
    tenantId: $tenantId,
    orderId: $orderId
})
DETACH DELETE o;
~~~

This deletes the Order **and every relationship attached to it**, including edges not mentioned in `MATCH`. Customer and Product nodes at the opposite ends remain.

| Statement | Deletion Scope |
|---|---|
| <code>DELETE r</code> | One or more relationships bound to r |
| <code>DELETE n</code> | Node that has no remaining relationships |
| <code>DETACH DELETE n</code> | Node along with all attached relationships |
| <code>REMOVE n.prop</code> | Property only |
| <code>REMOVE n:Label</code> | Label only |

### 14.4. Multi-Tenancy and Deleting Cross-Tenant Edges

Even when <code>MATCH (o:Order {tenantId:$tenantId})</code> scopes the node properly, <code>DETACH DELETE o</code> deletes every edge attached to that node—potentially including edges to another tenant created by an earlier bug. Understand data ownership and impact; never assume `DETACH DELETE` removes only edges shown in a sub-pattern.

### 14.5. Retention and Soft Deletion

If orders require audits or reconciliation, consider soft-delete statuses and retention windows instead of immediate physical deletion. Conversely, soft delete does not automatically satisfy privacy erasure requirements when data must be purged; enforce a system-wide deletion workflow and legal retention policy.

## 15. Conditional Deletion and Batched Operations

Before any destructive operation: verify authorization/tenant, inspect candidates, estimate blast radius, ensure backup/restore readiness, run in bounded batches/transactions, and reconcile result counters.

Count candidates:

~~~cypher
MATCH (o:Order)
WHERE o.tenantId = $tenantId
  AND o.status = 'CANCELLED'
  AND o.createdAt < $cutoff
RETURN count(o) AS candidateOrders;
~~~

Counting can be slow without an index, and **count-then-delete** does not freeze a snapshot across concurrent writes.

### 15.1. Bounded-Batch Deletion

~~~cypher
MATCH (o:Order)
WHERE o.tenantId = $tenantId
  AND o.status = 'CANCELLED'
  AND o.createdAt < $cutoff
WITH o
LIMIT $batchSize
DETACH DELETE o;
~~~

Run via an operational workflow with bounded batches, checkpoints, and metrics. Each transaction may observe an evolving candidate set as live writes occur. Never wipe the entire database when targeting one tenant's records.

### 15.2. Severe Anti-Pattern

~~~cypher
// DANGER: suitable only for intentionally resetting an isolated test database.
MATCH (n)
DETACH DELETE n;
~~~

Never execute this in production; it can wipe **the entire graph**. Restrict destructive query privileges by application role and operational workflow.

### 15.3. Update and Deletion Counters

The Neo4j Java Driver provides <code>ResultSummary</code> and counters like <code>nodesDeleted</code>, <code>relationshipsDeleted</code>, and <code>propertiesSet</code>. Emit metrics and alerts if counts exceed expectations; "no exception thrown" is not enough verification.

## 16. WITH, DISTINCT, Aggregation, and UNWIND

<code>WITH</code> passes variables and values to the next query stage, allowing sorting, limiting, or aggregating before traversing further relationships.

### 16.1. Limiting Orders Before Traversing to Products

~~~cypher
MATCH (c:Customer {
    tenantId: $tenantId,
    customerId: $customerId
})-[:PLACED]->(o:Order {tenantId: $tenantId})
WITH o
ORDER BY o.createdAt DESC, o.orderId DESC
LIMIT 20
MATCH (o)-[line:CONTAINS]->(p:Product {
    tenantId: $tenantId
})
RETURN o.orderId AS orderId,
       p.sku AS sku,
       line.quantity AS quantity;
~~~

One Order can contain multiple Products, so final output can have **more than 20 rows** even though `WITH` capped Orders at 20. If you want one Order object with nested items, aggregate and bound payload size.

### 16.2. DISTINCT When Multiple Paths Reach the Same Node

~~~cypher
MATCH (c:Customer {tenantId: $tenantId})
      -[:PLACED]->(o:Order {tenantId: $tenantId})
      -[:CONTAINS]->(p:Product {
          tenantId: $tenantId,
          sku: $sku
      })
RETURN DISTINCT c.customerId AS customerId
LIMIT 100;
~~~

A Customer can buy the same Product across several Orders, producing duplicate rows before <code>DISTINCT</code>. `DISTINCT` deduplicates customer IDs in the output, yet does not make prior traversals free.

### 16.3. Counting and Summing Without Inflation from Duplicate Paths

~~~cypher
MATCH (c:Customer {
    tenantId: $tenantId,
    customerId: $customerId
})-[:PLACED]->(o:Order {tenantId: $tenantId})
WITH DISTINCT c, o
RETURN c.customerId AS customerId,
       count(o) AS orderCount,
       sum(o.totalCents) AS totalCents;
~~~

<code>WITH DISTINCT c, o</code> deduplicates Customer–Order pairs before counting and summing, protecting totals if historical data contains multiple `PLACED` edges between the same endpoints. Writing <code>count(DISTINCT o)</code> alongside un-deduplicated <code>sum(o.totalCents)</code> would inflate the sum.

### 16.4. COLLECT into a List

~~~cypher
MATCH (o:Order {
    tenantId: $tenantId,
    orderId: $orderId
})-[line:CONTAINS]->(p:Product {tenantId: $tenantId})
RETURN o.orderId AS orderId,
       collect({
         sku: p.sku,
         quantity: line.quantity
       }) AS items;
~~~

<code>collect</code> aggregates rows into a list; bound list sizes if Orders can have many Products. For an Order lacking `CONTAINS` edges, `MATCH` drops the Order; use `OPTIONAL MATCH` when the API must return an Order with an empty items list.

### 16.5. UNWIND for Batched Input

~~~cypher
UNWIND $products AS product
MERGE (p:Product {
    tenantId: $tenantId,
    sku: product.sku
})
ON CREATE SET p.createdAt = product.createdAt
SET p.name = product.name,
    p.category = product.category
RETURN count(p) AS processedRows;
~~~

<code>UNWIND</code> expands a list into rows. It does not deduplicate repeated SKUs or arbitrate event versions. Applications should validate and deduplicate inputs, apply version rules, and use bounded batches rather than sending millions of items in one transaction.

## 17. EXPLAIN, PROFILE, and Graph Traversal Performance

Business-correct Cypher can still be slow if it starts from a large node set, crosses high-degree hubs, introduces Cartesian products, or sorts/collects massive intermediate sets.

### 17.1. EXPLAIN Does Not Execute; PROFILE Executes

~~~cypher
EXPLAIN
MATCH (c:Customer {
    tenantId: $tenantId,
    customerId: $customerId
})-[:PLACED]->(o:Order {tenantId: $tenantId})
RETURN o.orderId, o.createdAt
ORDER BY o.createdAt DESC
LIMIT 20;
~~~

<code>EXPLAIN</code> returns the planned execution without executing the query body. <code>PROFILE</code> executes the query to report actual metrics such as rows and DB hits (depending on version/runtime).

**Warning:** Running `PROFILE` on <code>SET</code> or <code>DETACH DELETE</code> queries **actually modifies or deletes data**. Never run `PROFILE` on destructive queries in production just to view the plan; use `EXPLAIN` or run `PROFILE` in an isolated test database.

### 17.2. Plan Components

| Operator / Metric | What to Understand |
|---|---|
| NodeByLabelScan | Scans nodes by label; may visit many nodes |
| NodeIndexSeek | Uses an index for matching predicates |
| NodeUniqueIndexSeek | Looks up identifying keys via unique index |
| Expand / Expand(All) | Traverses edges from bound nodes |
| Filter | Drops non-matching rows |
| Sort / Top | Sorts or selects top-N; can consume memory |
| Eager | May materialize rows to satisfy read/write dependencies |
| CartesianProduct | Combines unrelated sets, multiplying row counts |
| Rows, DB Hits | Estimated/actual work counters per stage |

Operator names and plan details vary across Neo4j versions. Do not hardcode logic against fixed operator names; use them to locate bottlenecks in your query shape.

### 17.3. Starting Points Should Be Selective

To query buyers of SKU `P-101`, a unique constraint/index on <code>(tenantId,sku)</code> lets the planner locate the Product first and traverse edges backward:

~~~cypher
MATCH (p:Product {
    tenantId: $tenantId,
    sku: $sku
})<-[:CONTAINS]-(o:Order {
    tenantId: $tenantId
})<-[:PLACED]-(c:Customer {
    tenantId: $tenantId
})
RETURN DISTINCT c.customerId AS customerId
LIMIT 100;
~~~

The planner may choose another route based on statistics; inspect `EXPLAIN`/`PROFILE` on representative data. If a Product is hot with millions of edges, the node index seek remains fast while fan-out traversal is costly. Use time windows, precomputed summaries, or alternative read paths for that use case.

### 17.4. Projections and Payload Limits

If clients need only IDs and status, do not return entire nodes or paths carrying payment metadata, PII, or bloated properties. Projection reduces network bytes and mapping work, though it does not reduce traversed edges if the pattern itself is inefficient.

## 18. Query Safety and Scope Limits

### 18.1. Parameters Instead of String Concatenation

Right:

~~~cypher
MATCH (c:Customer {
    tenantId: $tenantId,
    customerId: $customerId
})
RETURN c.name;
~~~

Wrong:

~~~java
// ANTI-PATTERN: user data controls query syntax.
String unsafe = "MATCH (c:Customer {customerId:'"
        + untrustedInput + "'}) RETURN c";
~~~

Parameterized values prevent value-position injection and allow query-shape reuse, yet do not allowlist label, type, or property names if your app constructs dynamic structure. Use fixed query templates or version-supported dynamic identifier syntax paired with strict validation.

### 18.2. Tenant Must Come from the Authentication Context

~~~cypher
MATCH (c:Customer {
    tenantId: $authenticatedTenantId,
    customerId: $customerId
})-[:PLACED]->(o:Order {
    tenantId: $authenticatedTenantId
})
RETURN o.orderId;
~~~

Never trust a caller-supplied <code>tenantId</code> as proof of authorization. Scope all connected nodes and guard **write paths** against creating cross-tenant edges. Labels and constraints do not constitute business authorization.

### 18.3. Resource Bounds

Set upper bounds on `LIMIT`, variable-length traversal depth, `UNWIND` batch size, payload size, path/collection counts, timeouts, and retry budgets. An injection-free query can still breach SLAs if it scans too much of the graph.

For destructive queries, use least-privilege database accounts, clear transaction boundaries, auditing, and dedicated policies. Never turn a public HTTP API into an arbitrary Cypher console.

## 19. Neo4j Java Driver: Lifecycle, Connections, and Sessions

Java applications can use the Neo4j Java Driver directly. Example Maven dependency:

~~~xml
<dependency>
    <groupId>org.neo4j.driver</groupId>
    <artifactId>neo4j-java-driver</artifactId>
</dependency>
~~~

Or Gradle:

~~~groovy
dependencies {
    implementation("org.neo4j.driver:neo4j-java-driver")
}
~~~

The snippets below follow common **Neo4j Java Driver 5.x** APIs; pin exact versions via your BOM/dependency policy compatible with your Neo4j server and JDK. Do not assume this represents the newest API across all major releases.

### 19.1. Direct Connection

~~~java
import org.neo4j.driver.AuthTokens;
import org.neo4j.driver.Driver;
import org.neo4j.driver.GraphDatabase;
import org.neo4j.driver.Session;
import org.neo4j.driver.SessionConfig;

public class Neo4jHello {
    public static void main(String[] args) {
        String uri = "neo4j://localhost:7687";
        String password = System.getenv("NEO4J_PASSWORD");

        try (Driver driver = GraphDatabase.driver(
                uri, AuthTokens.basic("neo4j", password))) {

            driver.verifyConnectivity();

            try (Session session = driver.session(
                    SessionConfig.forDatabase("neo4j"))) {
                long result = session.run("RETURN 1 AS answer")
                        .single()
                        .get("answer")
                        .asLong();

                System.out.println(result);
            }
        }
    }
}
~~~

**Driver** is designed to be shared with built-in pooling and routing; it normally spans the application lifecycle. **Session** is a lightweight work scope that **must not be used concurrently by multiple threads**; create and close it per request, job, or transaction. **Result** is tied to its session/transaction and can be lazy, so map or consume it before closing the scope.

<code>verifyConnectivity()</code> verifies basic connectivity only; it does not verify labels, constraints, queries, or privileges. <code>neo4j://</code> denotes routing-aware mode; <code>bolt://</code> uses direct connections as configured. Verify TLS, trust stores, credentials, and topology in your deployment.

### 19.2. Spring Bean Managing Driver Lifecycle

~~~java
import org.neo4j.driver.AuthTokens;
import org.neo4j.driver.Driver;
import org.neo4j.driver.GraphDatabase;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class Neo4jDriverConfig {

    @Bean(destroyMethod = "close")
    Driver graphDriver() {
        String uri = System.getenv("NEO4J_URI");
        String username = System.getenv("NEO4J_USERNAME");
        String password = System.getenv("NEO4J_PASSWORD");
        return GraphDatabase.driver(
                uri, AuthTokens.basic(username, password));
    }
}
~~~

This illustrates ownership. Production code needs config validation, secret managers, TLS, auth, connection pool sizing, timeouts, and readiness checks. If Spring Boot / Spring Data Neo4j already provides a `Driver` bean, avoid accidentally registering a second one. Repositories **must not close Driver per request**.

### 19.3. Anti-Pattern: Storing a Session in a Singleton

~~~java
// WRONG: multiple HTTP threads sharing a single Session.
class BadRepository {
    private final Session shared;

    BadRepository(Driver driver) {
        this.shared = driver.session();
    }
}
~~~

Better: keep `Driver` as a singleton, create a local `Session` per method, and close it with try-with-resources.

## 20. Executing Basic Cypher Operations in Java

### 20.1. MATCH with executeRead and DTO Mapping

~~~java
import org.neo4j.driver.Driver;
import org.neo4j.driver.Session;
import org.neo4j.driver.SessionConfig;
import org.neo4j.driver.Values;

import java.util.List;

record OrderSummary(
        String orderId,
        String status,
        long totalCents) {}

final class Neo4jOrderReader {
    private final Driver driver;

    Neo4jOrderReader(Driver driver) {
        this.driver = driver;
    }

    List<OrderSummary> recent(
            String tenantId,
            String customerId,
            int limit) {

        if (limit < 1 || limit > 100) {
            throw new IllegalArgumentException("limit 1..100");
        }

        String cypher =
            "MATCH (c:Customer {tenantId: $tenantId, " +
            "customerId: $customerId})-[:PLACED]->" +
            "(o:Order {tenantId: $tenantId}) " +
            "RETURN o.orderId AS id, o.status AS status, " +
            "o.totalCents AS total " +
            "ORDER BY o.createdAt DESC, o.orderId DESC " +
            "LIMIT $limit";

        try (Session session = driver.session(
                SessionConfig.forDatabase("neo4j"))) {
            return session.executeRead(tx -> {
                var rs = tx.run(cypher, Values.parameters(
                        "tenantId", tenantId,
                        "customerId", customerId,
                        "limit", limit));

                return rs.list(r -> new OrderSummary(
                        r.get("id").asString(),
                        r.get("status").asString(),
                        r.get("total").asLong()));
            });
        }
    }
}
~~~

<code>executeRead</code> is a managed transaction API that may retry the callback on transient errors per driver policy. Keep the callback restricted to data mapping; never send emails, call payment providers, or trigger external side effects inside it. If <code>totalCents</code> can be missing, <code>asLong()</code> needs null checks and validation.

### 20.2. CREATE and Uniqueness Handling

~~~java
String cypher =
    "CREATE (c:Customer {tenantId: $tenantId, " +
    "customerId: $customerId, name: $name}) " +
    "RETURN c.customerId AS id";

try (Session session = driver.session(
        SessionConfig.forDatabase("neo4j"))) {

    String id = session.executeWrite(tx ->
            tx.run(cypher, Values.parameters(
                    "tenantId", tenantId,
                    "customerId", customerId,
                    "name", name))
              .single().get("id").asString());
}
~~~

With an appropriate unique constraint, a duplicate-key `CREATE` raises a constraint violation; do not catch every exception and assume duplicate. If match-or-create semantics are wanted, use `MERGE` on identity keys and account for concurrent failures.

### 20.3. MERGE Endpoints Then MERGE Relationship

~~~java
String cypher =
    "MERGE (c:Customer {tenantId: $tenantId, " +
    "customerId: $customerId}) " +
    "ON CREATE SET c.name = $customerName " +
    "MERGE (o:Order {tenantId: $tenantId, " +
    "orderId: $orderId}) " +
    "ON CREATE SET o.status = $status, " +
    "o.totalCents = $totalCents " +
    "MERGE (c)-[r:PLACED]->(o) " +
    "ON CREATE SET r.createdAt = $occurredAt " +
    "RETURN o.orderId AS id";

try (Session session = driver.session(
        SessionConfig.forDatabase("neo4j"))) {

    String id = session.executeWrite(tx ->
            tx.run(cypher, Values.parameters(
                    "tenantId", tenantId,
                    "customerId", customerId,
                    "customerName", customerName,
                    "orderId", orderId,
                    "status", status,
                    "totalCents", totalCents,
                    "occurredAt", occurredAt))
              .single().get("id").asString());
}
~~~

<code>occurredAt</code> should be a Java temporal type supported by the Neo4j Driver and consistent with your schema (such as <code>OffsetDateTime</code>), not an arbitrary object. Constraints, stable event IDs, ordering, and retry policies are still required beyond `MERGE` syntax.

### 20.4. Conditional SET

~~~java
String cypher =
    "MATCH (o:Order {tenantId: $tenantId, " +
    "orderId: $orderId, status: 'CREATED'}) " +
    "SET o.status = 'CONFIRMED' " +
    "RETURN o.orderId AS id";

try (Session session = driver.session(
        SessionConfig.forDatabase("neo4j"))) {

    boolean changed = session.executeWrite(tx ->
            tx.run(cypher, Values.parameters(
                    "tenantId", tenantId,
                    "orderId", orderId))
              .hasNext());
}
~~~

If no row returns, either the ID is missing, the tenant differs, or the status already transitioned. For strict CAS under concurrency, never rely solely on sequential tests; verify version guards, locking, and transaction semantics against a real Neo4j server.

### 20.5. DELETE with Result Counters

~~~java
String cypher =
    "MATCH (o:Order {tenantId: $tenantId, " +
    "orderId: $orderId}) DETACH DELETE o";

try (Session session = driver.session(
        SessionConfig.forDatabase("neo4j"))) {

    int deletedNodes = session.executeWrite(tx -> {
        var result = tx.run(cypher, Values.parameters(
                "tenantId", tenantId,
                "orderId", orderId));

        return result.consume()
                .counters()
                .nodesDeleted();
    });
}
~~~

<code>nodesDeleted()</code> counts deleted nodes and <code>relationshipsDeleted()</code> counts deleted relationships. Counters help detect deletions exceeding expected scope, though they never replace authorization, preflight checks, and auditing.

## 21. Transactions, Commits, and Retries in Neo4j

### 21.1. One Query Is Not a Multi-Store Transaction

Neo4j supports transactions inside its database, yet committing a Neo4j transaction does not commit MongoDB, Redis, or Cassandra together. When MongoDB holds authoritative Orders, treat Neo4j as a **controlled projection** unless system ownership states otherwise.

~~~mermaid
flowchart LR
    A["MongoDB Order + Outbox commit"] --> B["Event publisher"]
    B --> C["Java graph projector"]
    C --> D["Neo4j MERGE transaction"]
    C --> E["Checkpoint / retry"]
    D --> F["Graph read API"]
    E --> C
~~~

A common pattern writes Orders and Outbox events in one MongoDB transaction; a publisher forwards events, and a Java consumer `MERGE`s nodes/edges in Neo4j using stable event IDs/versions, checkpointing only after the Neo4j transaction succeeds. If the consumer crashes between commit and ACK, redelivery occurs: write paths must be idempotent.

### 21.2. executeRead and executeWrite

In Neo4j Java Driver 5.x:

~~~java
try (Session session = driver.session(
        SessionConfig.forDatabase("neo4j"))) {

    List<String> ids = session.executeRead(tx ->
            tx.run(
                "MATCH (o:Order {tenantId:$tenantId}) " +
                "RETURN o.orderId AS id LIMIT $limit",
                Values.parameters(
                    "tenantId", tenantId,
                    "limit", 20))
              .list(r -> r.get("id").asString()));
}
~~~

And a write callback:

~~~java
try (Session session = driver.session(
        SessionConfig.forDatabase("neo4j"))) {

    session.executeWrite(tx -> {
        tx.run(
            "MERGE (c:Customer {tenantId:$tenantId, " +
            "customerId:$customerId})",
            Values.parameters(
                "tenantId", tenantId,
                "customerId", customerId))
          .consume();

        tx.run(
            "MERGE (o:Order {tenantId:$tenantId, " +
            "orderId:$orderId})",
            Values.parameters(
                "tenantId", tenantId,
                "orderId", orderId))
          .consume();

        return null;
    });
}
~~~

Statements inside **one managed transaction callback** belong to the same Neo4j transaction. If the callback throws an exception, the transaction rolls back per driver/database semantics; commit and error handling still require analysis under your failure model.

### 21.3. Callbacks Can Be Re-Executed

Managed transaction functions can **retry on transient errors** per driver policy. Never call email, payment providers, non-idempotent Kafka producers, or Redis/Cassandra updates inside a callback expecting a Neo4j rollback to undo them.

Instead:

1. Keep callbacks strictly to Cypher operations belonging to the same transaction.
2. Coordinate external events through an outbox and idempotent consumers where needed.
3. Treat failures after commit yet before ACK as **unknown outcome**.
4. Retry only when commands/workflows are safe to repeat or deduplicated.
5. Enforce timeouts/deadlines, backoff, and transient vs. permanent error classification.

### 21.4. Access Mode and Routing

In a Neo4j cluster, driver routing directs reads to appropriate readers and writes to writers/leaders per topology. Use <code>executeRead</code>/<code>executeWrite</code> or explicit access modes rather than relying blindly on defaults and ambiguous URIs. Routing alone does not guarantee every reader immediately holds the exact same snapshot across every failure mode.

### 21.5. Bookmarks and Causal Consistency

Bookmarks coordinate causal ordering across sessions and transactions in supported topologies. For instance, if request A writes to the graph and request B must read at least that write, propagating bookmarks via the driver mechanism supports read-your-writes across sessions.

However, bookmarks **apply only within Neo4j**; they do not wait for a MongoDB outbox projector to catch up, nor do they synchronize transactions with Redis. If an API requires "a newly placed order must immediately appear in the graph", wait synchronously for projection/checkpointing or read from the authoritative source rather than relying on a Neo4j bookmark for an event not yet applied to Neo4j.

## 22. Concurrency, Uniqueness, and Event Replay

### 22.1. Two Concurrent CREATEs with the Same Business Key

~~~text
Request A: CREATE Customer(tenant-a, cust-01)
Request B: CREATE Customer(tenant-a, cust-01)
~~~

Without constraints, the result can be two nodes sharing the business key. With a unique constraint on the tuple, one transaction succeeds and the other receives a conflict/constraint violation error. Create constraints before opening concurrent traffic.

### 22.2. Two Concurrent MERGEs

~~~text
A: MERGE Customer(tenant-a,cust-01)
B: MERGE Customer(tenant-a,cust-01)
~~~

`MERGE` is useful for match-or-create, yet never rely on it alone to promise uniqueness across all races. Constraints, transaction locking, retry policies, and integration tests form the verifiable defense. On a race constraint conflict, the application may re-read by key after classifying the error; never turn every exception into success.

### 22.3. Order State by Event Version

Suppose the projection receives:

~~~text
OrderCreated:  eventId=e1, version=1, status=CREATED
OrderPaid:     eventId=e2, version=2, status=PAID
OrderShipped:  eventId=e3, version=3, status=SHIPPED
~~~

If version 2 arrives after version 3, an unchecked <code>SET o.status=$status</code> reverts the graph to `PAID`. Enforce the rule:

~~~text
Apply update only when incomingVersion > storedVersion
Keep unchanged or reconcile when incomingVersion <= storedVersion
~~~

A Cypher query expressing this predicate:

~~~cypher
MATCH (o:Order {
    tenantId: $tenantId,
    orderId: $orderId
})
WHERE coalesce(o.lastAppliedVersion, -1) < $incomingVersion
SET o.status = $incomingStatus,
    o.lastAppliedVersion = $incomingVersion
RETURN o.orderId, o.lastAppliedVersion;
~~~

**Important:** a read-then-`SET` predicate within one query must be tested under real concurrency; for strict linearizable compare-and-set, verify locking/isolation, concurrent writes, and retry semantics for your Neo4j version. Never claim adding `WHERE` alone guarantees perfect CAS under all interleavings.

Another option serializes events per `orderId` upstream, combined with properly locked transactions and periodic reconciliation; the key is specifying the invariant clearly rather than relying on a short Cypher snippet alone.

### 22.4. Graph Projections Need Replay and Rebuild Capability

If an Order is deleted from Neo4j or edges go missing, the service needs a way to rebuild from MongoDB outbox/history (or the designated authoritative source). That requires event retention, stable IDs, checkpoints, schema versions, and snapshot+delta strategies; never assume a read model can always recover once event streams pass retention.

### 22.5. Transaction Retries Do Not Create Exactly-Once Side Effects

Even though a Neo4j transaction is atomic, delivering the same queue event twice still invokes the callback twice; `MERGE` on nodes/edges suppresses structural duplicates in the right model, yet side effects like incrementing counters, updating timestamps, or sending notifications still repeat. Use operation IDs, versions, idempotent transaction design, and outboxes where needed.

## 23. Neo4j, MongoDB, Redis, Cassandra: Choosing the Right Store

| Business Question | Usually Appropriate Store | Notes |
|---|---|---|
| Read Order document by ID and update transactionally | MongoDB | Authoritative source of truth when chosen by domain |
| Cache product summaries or login sessions with TTL | Redis | Eviction, failover, idempotency |
| Customer activity timeline by customer+month | Cassandra | Partition key, clustering order, time buckets |
| Which Products a Customer bought across Orders | Neo4j | Relationship traversal, indexed anchor |
| Simple view counter | Redis/Cassandra/analytics per requirements | Retry and exact counting are separate concerns |
| Verify Order is PAID immediately after source commit | MongoDB if authoritative | Neo4j projection can lag |
| Multi-hop relationship discovery | Neo4j | Bounded depth/fan-out, query plans, ACLs |

Do not force every query into Neo4j simply because `MATCH` can express it, nor turn multi-hop graph queries into hundreds of Redis `GET` calls in Java. Domain invariants and access patterns determine the source of truth; derived read models can be eventually consistent.

### 23.1. Why Dual Writes Are Hard

~~~text
1. Write Order to MongoDB: OK
2. Write MERGE Order to Neo4j: timeout
3. Return API response?
~~~

If MongoDB committed while Neo4j failed or timed out, a Neo4j rollback cannot undo MongoDB. If Neo4j committed while the response was lost, retrying can repeat side effects. A transactional outbox at the source plus an idempotent graph projector tracks which events must be published and reprocessed; you still need projection lag monitoring, dead-letter handling, and reconciliation.

### 23.2. Bookmarks Do Not Guarantee Cross-Store Read-Your-Writes

Immediately after a MongoDB write, a Neo4j graph query may not see the new relationship yet. A Neo4j bookmark orders existing Neo4j transactions only; it cannot force an unrun projector to create data. APIs must define explicit consistency contracts: read from MongoDB when synchronous freshness is required, wait for projection with a timeout, or accept eventual consistency.

## 24. Integration Testing with Real Neo4j via Testcontainers

Mocking `Driver`/`Session` verifies only which query string Java passed; it does not verify Cypher syntax, uniqueness constraints, `MERGE` concurrency, `SET` semantics, `DETACH DELETE`, null handling, or actual query plans.

### 24.1. JUnit 5 and Neo4jContainer

This test uses an isolated container database; dependencies require compatible JUnit 5, Neo4j Driver, and Testcontainers Neo4j modules.

~~~java
import org.junit.jupiter.api.Test;
import org.neo4j.driver.AuthTokens;
import org.neo4j.driver.Driver;
import org.neo4j.driver.GraphDatabase;
import org.neo4j.driver.Session;
import org.neo4j.driver.SessionConfig;
import org.neo4j.driver.Values;
import org.testcontainers.containers.Neo4jContainer;
import org.testcontainers.junit.jupiter.Container;
import org.testcontainers.junit.jupiter.Testcontainers;

import static org.junit.jupiter.api.Assertions.*;

@Testcontainers
class CypherCrudIntegrationTest {

    @Container
    static final Neo4jContainer<?> NEO4J =
        new Neo4jContainer<>("neo4j:5.26")
            .withAdminPassword("test-password-123");

    @Test
    void mergeIsRepeatableAndDeleteIsScoped() {
        try (Driver driver = GraphDatabase.driver(
                NEO4J.getBoltUrl(),
                AuthTokens.basic("neo4j", "test-password-123"));
             Session session = driver.session(
                SessionConfig.forDatabase("neo4j"))) {

            session.run(
                "CREATE CONSTRAINT customer_identity IF NOT EXISTS " +
                "FOR (c:Customer) " +
                "REQUIRE (c.tenantId, c.customerId) IS UNIQUE")
                .consume();

            String upsert =
                "MERGE (c:Customer {tenantId:$tenantId, " +
                "customerId:$customerId}) " +
                "ON CREATE SET c.name=$name";

            for (int i = 0; i < 2; i++) {
                session.executeWrite(tx -> {
                    tx.run(upsert, Values.parameters(
                            "tenantId", "test-tenant",
                            "customerId", "cust-01",
                            "name", "A"))
                      .consume();
                    return null;
                });
            }

            long count = session.executeRead(tx ->
                tx.run(
                    "MATCH (c:Customer {tenantId:$tenantId, " +
                    "customerId:$customerId}) " +
                    "RETURN count(c) AS n",
                    Values.parameters(
                        "tenantId", "test-tenant",
                        "customerId", "cust-01"))
                  .single().get("n").asLong());

            assertEquals(1L, count);
        }
    }
}
~~~

The image tag and dependencies are **illustrative** and do not imply Neo4j 5.26 is the latest release. Testcontainers requires Docker/container runtime resources. Tests creating constraints should use isolated namespaces or databases; never run <code>MATCH (n) DETACH DELETE n</code> on production databases in any test reset.

### 24.2. MATCH/CREATE/MERGE/SET/DELETE Test Matrix

| Category | Setup / Operation | Outcome to Verify |
|---|---|---|
| MATCH | Customer has Orders | Returns only Orders belonging to tenant |
| MATCH miss | Customer absent | 0 rows; not treated as network failure |
| OPTIONAL MATCH | Customer without Orders | Customer row returned with `o = null` |
| CREATE | Same business key twice without constraint | Duplicates possible |
| Constraint | CREATE same key with unique constraint | Conflict classified cleanly |
| MERGE | Re-run Customer MERGE twice | Single node per business key |
| MERGE rel | Re-run PLACED between bound endpoints | No duplicate edge per contract |
| MERGE mutation | Customer renamed | No new node created for changed name |
| ON CREATE SET | `createdAt` on initial creation | Retries do not overwrite `createdAt` |
| ON MATCH SET | Update matching path | Modifies only intended fields |
| SET += map | Partial update | Unmentioned keys stay intact |
| SET = map | Dedicated replacement test | Exposes risk of dropping keys/fields |
| SET null | Property cleared | `IS NULL`/existence semantics behave properly |
| REMOVE label | Strip `VipCustomer` | Node remains |
| DELETE rel | Delete `PLACED` edge | Both endpoints remain |
| DELETE node with rel | Attempt `DELETE o` | Operation rejected/rolled back |
| DETACH DELETE | Delete Order | Node and its edges removed; Product remains |
| Tenant scope | Two tenants share `customerId` | Zero cross-tenant leakage |
| Event replay | `MERGE` stable event ID | Logical event not duplicated |
| Out of order | version 3 arrives before version 2 | State does not revert to version 2 |
| Timeout retry | Commit occurred yet ACK lost | Reconciled by key/version |

### 24.3. Real Concurrency Testing

Run two threads concurrently executing `MERGE` on <code>Customer(tenant-a,cust-01)</code> with an active unique constraint. Assert the invariant "exactly one node per business key" while validating conflict/retry handling per transaction semantics. **Running `MERGE` twice sequentially does not prove concurrency safety.**

For state transitions, race <code>PAID(version2)</code> against <code>SHIPPED(version3)</code>. Final state must match contract regardless of arrival order. If tests fail, fix serialization, locking, or Cypher guards rather than blindly adding retries.

### 24.4. Test Destructive Queries with Safe Scope

Create Customer, Order, and Product in a test database; delete only the Order scoped by tenant + `orderId`, verifying Customer and Product remain while attached edges disappear. Never reset production or shared staging with unscoped `DETACH DELETE`.

## 25. Operational Observability and Cypher Error Diagnostics

| Metric / Signal | Why Needed |
|---|---|
| Query latency p50/p95/p99 by operation name | Detect slow traversals or sorts |
| Nodes created/deleted, relationships created/deleted | Monitor blast radius and duplicate writes |
| Properties set, labels added/removed | Track update volume |
| Constraint violations | Detect races, duplicate data, invalid input |
| Transient retries and transaction errors | Visibility into callback re-executions |
| Connection pool wait/exhaustion | Catch Session leaks or pool saturation |
| Read/write transaction durations | Identify timeouts, contention, resource usage |
| PROFILE rows/DB hits | Spot large scans, Cartesian products, fan-out |
| Graph projection lag | Delay from MongoDB outbox to Neo4j |
| Dead letters / reconciliation mismatches | Unapplied events or data drift |

### 25.1. Classify Errors Rather Than Collapsing into Not-Found

- **No match:** `MATCH` returns 0 rows on a successful query.
- **Unique constraint violation:** business key already exists or raced; respond accordingly.
- **Syntax/type/parameter error:** faulty query/code or schema mismatch; never retry infinitely.
- **Transient/deadlock-like failure:** eligible for bounded retries per driver policy and idempotency.
- **Connection/authentication error:** infrastructure/security issue; never mask as "Customer missing".
- **Timeout after write:** outcome unknown; reconcile via stable key/transaction ledger.
- **Memory/expensive query:** reduce traversal, sorting, `collect`, depth, and batch sizes; add indexes if warranted.

Log operation names, durations, result counters, error classes, and retry counts; never log raw passwords, URI credentials, PII values, or full graph paths holding private data.

### 25.2. Do Not Use elementId in Long-Lived Operational Contracts

`elementId` can help diagnose within a single operation scope, yet must not become a durable business key or permanent cross-service reference. Attach stable business IDs to logs and traces while respecting PII rules and metric cardinality limits.

### 25.3. Run EXPLAIN Before Deploying Query Shape Changes

When changing `MATCH`/`WHERE`/`RETURN` shapes, run `EXPLAIN` on representative data to inspect index seeks, estimated edges/rows, Cartesian products, and sorts/eagers. When profiling updates/deletes with `PROFILE`, use an isolated test database. Use canaries to track latency and projection correctness after rollout.

## 26. Common Anti-Patterns

| Anti-Pattern | Consequence | Replacement |
|---|---|---|
| Using unguarded `CREATE` for event replay | Duplicate Customers/Orders/relationships | `MERGE` on stable identity, unique constraints, dedupe |
| `MERGE` with mutable name/status/price in key map | Field changes create new nodes or constraint errors | `MERGE` on identity; `SET` mutable fields |
| Whole-pattern `MERGE` of Customer–PLACED–Order when endpoints exist | May attempt to recreate endpoints | `MATCH`/`MERGE` endpoints first, `MERGE` edge afterward |
| Assuming `MERGE` alone guarantees concurrency uniqueness | Races/duplicates or unhandled conflicts | Unique constraints and concurrency tests |
| Using internal `elementId` as a business key | No durable cross-system contract | Tenant-scoped stable IDs |
| Not validating `tenantId`/`customerId` before `MERGE` | Null-key errors or data leaks | Validate keys; derive tenant from auth |
| Scoping only the starting node of a path | Can traverse into another tenant via corrupt edges | Scope all key nodes; guard write paths |
| `MATCH` without a selective starting point | Large label scans/traversals | Unique indexes and selective patterns |
| `MATCH` on two unconnected sets | Cartesian product | Connect via pattern or explicit join conditions |
| Unbounded variable-length traversal | Exploding path counts | Cap hops, types, fan-out, deadlines |
| Returning full paths when client needs only IDs | Excessive payload and PII exposure | Authorized DTO projections |
| Treating `OPTIONAL MATCH` as exactly one row | One-to-many yields multiple rows | Scoped subqueries/aggregation/limits |
| Placing `WHERE` where null optional rows get dropped | Loses Customers without Orders | Attach predicates directly to `OPTIONAL MATCH` scope |
| `SET n = partialMap` | Wipes out omitted fields | `SET field` or allowlisted `SET += map` |
| `SET status` from late-arriving events | Reverts state to older version | Version/ordering guards and reconciliation |
| `SET count=count+1` with retries | Double counting | Idempotency/event IDs |
| `DELETE` on node that still has edges | Query fails | Define policy; `DELETE` edges or `DETACH DELETE` |
| `DETACH DELETE` instead of deleting a relationship | Deletes node and unintended edges | Scoped `DELETE r` |
| `MATCH (n) DETACH DELETE n` in an API | Wipes entire database | Prohibit unscoped destructive queries |
| `PROFILE` on destructive production queries | Mutates or deletes live data | Use `EXPLAIN` or test database |
| Creating a `Driver` per HTTP request | Connection pool/handshake overhead | Singleton `Driver` |
| Sharing a `Session` across threads | Violates lifecycle/thread-safety contract | One `Session` per unit-of-work scope |
| `executeWrite` callback calling external services | Retries duplicate external side effects | Transaction-only callbacks, outbox |
| Expecting Neo4j transactions to roll back MongoDB/Redis | Cross-store inconsistency | Ownership, outbox, saga/reconciliation |
| Mocking only the driver in tests | Misses Cypher/constraint/race bugs | Real Neo4j integration tests |

### 26.1. Distinguishing "Query Bugs" from "Model Bugs"

If a `MATCH` query must scan millions of nodes to return 20 IDs, switching driver APIs or trimming the `RETURN` projection is rarely enough. You need to fix starting points, indexes, edge directions, fan-out, and read models. Similarly, if event processing creates duplicates due to missing stable business keys, swapping `CREATE` for `MERGE` alone won't solve unstable keys or out-of-order updates.

### 26.2. Answering "How Many Rows Were Changed?"

A Cypher query can match multiple rows referencing the same nodes or relationships. Metrics such as `propertiesSet` do not always equal distinct business entities; counters track individual mutations. To report affected business entities accurately, return contracted IDs/counters, test for duplicate edges, and confirm transaction outcomes.

## 27. Hands-On Lab: Customer–Order–Product Graph

**Context:** Order Service uses MongoDB as the source of truth; Neo4j is a read model for customer, order, and product relationship queries. A Java consumer reads outbox events and updates the graph. Redis may cache summaries, and Cassandra stores activity timelines; no automatic transaction spans all four stores.

### Part A — Graph Design

Model:

~~~text
(:Customer {
  tenantId,
  customerId,
  name,
  lastAppliedVersion
})

(:Order {
  tenantId,
  orderId,
  status,
  totalCents,
  createdAt,
  lastAppliedVersion
})

(:Product {
  tenantId,
  sku,
  name,
  category
})

(:Customer)-[:PLACED]->(:Order)
(:Order)-[:CONTAINS {quantity}]->(:Product)
~~~

Requirements: explain key identities, directions, labels, and properties; identify mutable vs. immutable fields. Write tenant-scoped composite unique constraints for Customer, Order, and Product.

### Part B — MATCH and OPTIONAL MATCH

Implement:

1. Find a Customer by <code>(tenantId,customerId)</code>.
2. Fetch the 20 newest Orders of a Customer, sorted by `createdAt DESC, orderId DESC`.
3. Return Customers even if they have no Orders using `OPTIONAL MATCH`.
4. Find Customers who bought a given SKU without duplicate customer IDs.
5. Fetch all Products of an Order along with `CONTAINS` `quantity`.
6. Find `PAID` Orders meeting a minimum `totalCents`, properly tenant-scoped across `AND`/`OR` branches if needed.
7. `RETURN` only fields consumed by the DTO, never full paths carrying PII.

For each query, explain how many rows may return (0, 1, or many) and when `DISTINCT`, `COLLECT`, or limits/fan-out matter.

### Part C — CREATE and MERGE

1. Create a new Customer with `CREATE`; re-run in a test database and observe outcomes without constraints, then with constraints.
2. `MERGE` strictly on Customer identity; `SET` name afterward.
3. Create an Order via `MERGE` on tenant + `orderId`.
4. Create `PLACED` between matched/merged endpoints rather than merging the whole pattern as one identity.
5. Create `CONTAINS` linking Order and Product; define explicitly whether an Order may have multiple lines for the same SKU.
6. Replay the same <code>OrderPlaced</code> event twice; verify the graph does not multiply nodes/edges per business contract.
7. Have two workers concurrently `MERGE` the same Customer key and verify constraints uphold uniqueness.

### Part D — SET, REMOVE, and State Updates

1. Transition an Order from `CREATED` to `PAID`, recording `paidAt` from the source event.
2. Use `SET += map` solely for allowlisted fields; verify client attempts to alter `tenantId` are rejected.
3. Contrast `SET n = map` and `SET n += map` using a test record with extra fields.
4. Use `REMOVE` to strip `legacyFlag` and the `VipCustomer` label without deleting the node.
5. Replay version=3 then version=2 events, ensuring status does not regress.
6. Test `SET null` on an optional field and verify `IS NULL`/`IS NOT NULL`.

### Part E — DELETE and Policy

1. Delete a `PLACED` relationship and verify Customer and Order remain.
2. Attempt `DELETE` on an Order that still has `CONTAINS`/`PLACED` edges and observe the error.
3. Run `DETACH DELETE` on an Order **in a test database**, verifying its edges vanish while Product/Customer nodes remain.
4. Write a batched cleanup scoped by tenant/status/cutoff with bounded `batchSize` and change-count metrics.
5. Explain why <code>MATCH (n) DETACH DELETE n</code> must never run against a live user-facing database.

### Part F — Java Driver

Create the port:

~~~java
interface OrderGraphPort {
    void upsertOrderPlaced(
            String tenantId,
            String customerId,
            String customerName,
            String orderId,
            long totalCents,
            java.time.OffsetDateTime occurredAt);

    java.util.List<OrderSummary> latestOrders(
            String tenantId,
            String customerId,
            int limit);

    boolean updateStatus(
            String tenantId,
            String orderId,
            String status,
            long eventVersion);

    long deleteOrder(
            String tenantId,
            String orderId);
}
~~~

Implementation requirements:

- Inject a singleton `Driver`; each method opens a database-scoped `Session` and closes it after mapping/consuming results.
- Use parameterized Cypher; never concatenate arbitrary tenant, customer, or label strings into query text.
- Use <code>executeRead</code> for reads and <code>executeWrite</code> for multi-step updates sharing one transaction.
- Never send emails or perform non-idempotent Kafka/Redis writes inside retryable callbacks.
- Enforce unique constraints and an event-version policy.
- <code>deleteOrder</code> deletes only within the authorized tenant/order and returns clear counters.
- Emit operation-scoped logs/metrics without logging raw PII or passwords.
- Test Neo4j failover/timeouts in an appropriate test setup rather than generalizing from a single node.

### Part G — Testing and Reporting

| Criterion | Required Evidence |
|---|---|
| Graph model | Node labels, relationship types, directions, identities |
| Constraints | Tenant-scoped unique keys and race handling |
| MATCH | Pattern/path filtering, cardinality, projections |
| OPTIONAL MATCH | Customer present without Orders |
| CREATE | Creation semantics, duplicates/conflicts |
| MERGE | Identity-only matching, ON CREATE/ON MATCH, edge idempotency |
| SET | Partial updates, null/REMOVE, versioning |
| DELETE | `DELETE` relationship vs. `DETACH DELETE` node |
| Performance | `EXPLAIN`/`PROFILE`, index seeks, DB hits, fan-out |
| Security | Path-wide tenant scoping, write/delete permissions |
| Java lifecycle | Singleton Driver, per-operation Session |
| Retry | Retryable managed tx callbacks, stable event IDs |
| Multi-store | MongoDB source, Neo4j projection lag/reconciliation |
| Integration | Testcontainers, concurrency, nulls, duplicates, deletes |

**Passing criteria:** produces a graph matching business contracts, prevents duplicate nodes/edges on event replay, blocks cross-tenant queries/writes, avoids accidental node/edge deletion, provides evidence of well-indexed/bounded read paths, and passes integration tests on real Neo4j.

## 28. Self-Assessment Questions

1. What are the components of a property graph?
2. How does a label differ from a relationship type and a property?
3. In <code>(c:Customer)-[:PLACED]-&gt;(o:Order)</code>, what does the edge direction state?
4. How does <code>MATCH</code> differ from <code>CREATE</code> regarding finding vs. creating?
5. What does a `MATCH` Customer→Order query return when the Customer has no Orders?
6. When should you use <code>OPTIONAL MATCH</code>?
7. Why can placing `WHERE` in the wrong scope drop `OPTIONAL MATCH` rows?
8. What risk does an undirected `MATCH` carry if an edge was stored backward?
9. Why should graph queries start from a business key backed by a unique index?
10. Does <code>LIMIT 20</code> automatically make full-graph traversal cheap?
11. How can two independent `MATCH` clauses produce a Cartesian product?
12. `DISTINCT` deduplicates outputs—where does it fail to reduce traversal work?
13. When is `COLLECT` useful, and why can it increase memory pressure?
14. How does <code>WITH</code> alter variable scope and cardinality?
15. Does <code>UNWIND</code> automatically deduplicate its input list?
16. What happens if `CREATE` runs twice with the same business key without a constraint?
17. With a constraint present, does a duplicate `CREATE` turn into a `MERGE` or raise an error?
18. What does it mean that `MERGE` matches or creates by **pattern**?
19. Why shouldn't you `MERGE` a Customer on both ID and a mutable name?
20. Under what conditions do `ON CREATE SET` and `ON MATCH SET` execute?
21. Why is `MERGE` on a full Customer–PLACED–Order pattern not equivalent to three separate `MERGE`s?
22. Why should you match/merge endpoints before merging the relationship between them?
23. Does merging a node remove pre-existing duplicate nodes?
24. Why doesn't `MERGE` automatically solve out-of-order event updates?
25. Does a unique constraint on `(tenantId,customerId)` force those properties to be present on every node?
26. How does <code>SET n += map</code> differ from <code>SET n = map</code>?
27. What does setting a property to `null` mean in Neo4j?
28. How does removing a label differ from `DETACH DELETE` on a node?
29. Why can incrementing a counter once turn into twice under retries?
30. What happens if you `DELETE` a node that still has relationships?
31. Which entities does `DETACH DELETE` delete, and which nodes remain untouched?
32. Why does `DETACH DELETE` require understanding cross-tenant edges and ownership?
33. Is soft deletion always sufficient for privacy erasure requirements?
34. How do `EXPLAIN` and `PROFILE` differ in executing the query?
35. Why is running `PROFILE` on destructive production queries dangerous?
36. How does `NodeIndexSeek` differ from `NodeByLabelScan` in access paths?
37. Does a fast index lookup guarantee supernode traversal will also be fast?
38. Why should Neo4j `elementId` not be used as a durable business ID?
39. How do Neo4j Java `Driver` and `Session` differ in thread safety and lifecycle?
40. Can `executeRead`/`executeWrite` transaction callbacks execute more than once?
41. Why must you never call a payment API inside an `executeWrite` callback?
42. Does a causal bookmark prove a MongoDB outbox event has been projected to Neo4j?
43. When can querying the graph right after a MongoDB commit observe stale data?
44. Is `MERGE` during event replay enough to guarantee exactly-once side effects?
45. Why are event versions or ordering policies necessary?
46. How do null or missing properties affect `WHERE` predicates?
47. When are `LIMIT` and parameterization still insufficient to guard against expensive queries?
48. Which semantics cannot be verified by mocking the Neo4j Driver?
49. When deleting in batches, why doesn't a prior `count` create a snapshot?
50. Which metrics help detect fan-out, duplicate edges, and projection lag?

**Conclusion:** Cypher expresses graph operations through patterns: **MATCH** locates nodes and relationships, **CREATE** always creates new elements, **MERGE** matches or creates a pattern, **SET** updates properties and labels, while **DELETE** and **DETACH DELETE** differ in deletion scope. Using these clauses safely requires defining business identities, directions, tenant boundaries, uniqueness constraints, and transaction boundaries. In Java, reuse `Driver`, scope `Session` to each unit of work, parameterize queries, design retry-safe transactions, and verify behavior against a real Neo4j instance. When combining Neo4j with MongoDB, Redis, and Cassandra, never confuse single-database graph atomicity with a distributed transaction across stores; cross-store consistency demands clear ownership, event IDs, idempotency, and reconciliation.
