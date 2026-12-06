# Custom Queries, Projections, and Result Mapping

> **Module:** `DATA_PERSISTENCE_NON_RELATIONAL_ACCESS` — learning how Java applications access and design reads/writes across NoSQL document, key-value, wide-column, and graph models using MongoDB, Redis, Cassandra, and Neo4j; covering indexing, consistency, transactions, scaling, and failures.  
> **Chapter:** Java and Neo4j. This lesson dives into **custom Cypher queries**, **projections** (returning only the needed data), and **result mapping** into safe Java types across both the **Neo4j Java Driver** and **Spring Data Neo4j**.

An API needs to return "a customer's 20 most recent orders, with status, total amount, and line-item count." If Java runs `MATCH (o:Order) RETURN o` and returns the raw node, the API may leak unnecessary fields, transfer excessive data, and couple directly to graph structure. If the API runs `MATCH (o)-[:CONTAINS]->(p) RETURN o, p`, each order with multiple products produces multiple rows; a mapper calling `record.single()` or mapping one row to one order breaks. If a developer returns only a few properties yet asks the framework to populate an **entity with full relationships**, the result may lack data or fail shape expectations.

**Central message:** Design in order from **business question → Cypher result row shape → Java DTO/projection type → mapping rules → query bounds and tests**. Never write a mapper assuming "every query definitely returns one node" when Cypher does not enforce that shape.

## 1. Learning Objectives

After studying this lesson, you will be able to:

1. Distinguish **custom Cypher queries**, **entity mapping**, **interface/DTO projections**, and **manual mapping from `Record`/`Value`**.
2. Write `MATCH`, `OPTIONAL MATCH`, `WITH`, `RETURN`, `collect`, `DISTINCT`, `ORDER BY`, and `LIMIT` to control result shape.
3. Avoid row multiplication when a node has many relationships, wrong counts from aggregation, and `single()` errors on 0 or many records.
4. Use the Neo4j Java Driver to turn scalars, temporal values, lists/maps, nodes, relationships, and paths into Java DTOs with null and type checks.
5. Use Spring Data Neo4j with `@Node`, `@Id`, `@Relationship`, repository `@Query`, and appropriate projections; understand limitations when custom queries return partial graphs.
6. Handle query parameters, tenant isolation, nullable fields, scalar types, pagination, and large datasets cleanly.
7. Separate transaction/session lifecycles from result materialization and avoid letting cursors/results outlive closed resources.
8. Verify performance via `EXPLAIN`/`PROFILE`, starting-node indexes, fan-out, response sizes, and p95/p99 latency.
9. Write integration tests confirming data content, cardinality, DTO types, authorization, and missing-relationship scenarios.

## 2. Three Distinct Layers: Query, Projection, and Mapping

A graph read flow:

```mermaid
flowchart LR
    A["API request\ncustomerId / tenant"] --> B["Service\nvalidate + authorize"]
    B --> C["Custom Cypher query\nMATCH / WHERE / RETURN"]
    C --> D["Neo4j Result\nRecord / Value"]
    D --> E["Mapper or SDN projection"]
    E --> F["DTO\nOrderSummary / OrderDetails"]
    F --> G["JSON response\nexact fields"]
```

- **Custom query:** Expresses *what data to find and how to traverse/combine it* in the graph.
- **Projection:** Selects *which result columns/fields reach the application/API layer*—scalars, maps, DTOs, or partial entity data.
- **Mapping:** Decides *how Neo4j values convert to Java types*, e.g., `Value.asString()`, `asLong()`, `asList(...)`, `asNode()`, or Spring Data Neo4j entity mapping.

Example result row:

```cypher
RETURN o.id AS orderId,
       o.status AS status,
       count(p) AS productCount;
```

This is a **Cypher-level projection**. One record has keys `orderId`, `status`, and `productCount`. Java can map it to:

```java
record OrderSummary(
    String orderId,
    String status,
    long productCount
) {}
```

If Cypher renames alias `productCount` to `items` while the mapper still calls `record.get("productCount")`, mapping fails even though the database holds valid data.

### 2.1. When to Use Entities vs. When to Use DTOs

| Need | Return Shape to Consider | Why |
| --- | --- | --- |
| Load aggregate to update in Neo4j | Purpose-mapped entity | Needs identity and invariant-bearing relationships |
| List of 20 orders with two fields | DTO / closed interface projection | Avoids fetching unneeded properties |
| Dashboard `count/sum` | Scalar / record DTO | No single graph entity corresponds to an aggregate value |
| Multi-hop path query | DTO / graph-specific view | A path is not inherently one node entity |
| API listing products per order | Nested DTO via `collect` or controlled Java grouping | One Order has many Products, not 1-to-1 with rows |
| Very large read sets | Batched/streamed result processing | Never call `list()` and hold everything on the heap |

**Rule:** Use entities for the **storage model**, and DTOs/projections for **read contracts**. They may overlap in trivial CRUD, yet are not the same thing by default.

## 3. Sample Graph and Business Identity

Suppose a retail system has:

```mermaid
flowchart LR
    C["Customer\nid=cust-42"] -->|"PLACED"| O["Order\nid=ord-104\nstatus=PAID"]
    O -->|"CONTAINS\nlineId=line-1\nquantity=2"| P1["Product\nsku=SKU-7"]
    O -->|"CONTAINS\nlineId=line-2\nquantity=1"| P2["Product\nsku=SKU-8"]
```

An order can have **multiple** `CONTAINS` edges. Each edge carries `lineId` and `quantity`, while product name and SKU live on Product. Target API response:

```json
{
  "orderId": "ord-104",
  "status": "PAID",
  "lines": [
    { "lineId": "line-1", "sku": "SKU-7", "quantity": 2 },
    { "lineId": "line-2", "sku": "SKU-8", "quantity": 1 }
  ]
}
```

This is the desired **JSON response**, not how Neo4j stores a nested object property on Order. In the graph, `lines` are constructed from relationships.

### 3.1. Basic Identity Constraints

Suppose `Order.id`, `Customer.id`, and `Product.sku` are **database-wide unique**; every query still includes `tenantId` to enforce access boundaries:

```cypher
CREATE CONSTRAINT order_id_unique IF NOT EXISTS
FOR (o:Order) REQUIRE o.id IS UNIQUE;

CREATE CONSTRAINT customer_id_unique IF NOT EXISTS
FOR (c:Customer) REQUIRE c.id IS UNIQUE;

CREATE CONSTRAINT product_sku_unique IF NOT EXISTS
FOR (p:Product) REQUIRE p.sku IS UNIQUE;
```

If IDs are only unique **within each tenant**, switch to composite constraints like `(tenantId, id)` and adjust Spring Data Neo4j entity identity accordingly. `@Id String id` in this lesson assumes IDs are genuinely unique across all tenants. Never create a global `id` constraint while letting tenants reuse the same IDs.

Never run schema DDL on every HTTP request; manage it through migrations or controlled initialization.

### 3.2. Test Fixture Records

```cypher
MERGE (c:Customer {id: "cust-42"})
ON CREATE SET c.tenantId = "tenant-a", c.name = "Lan";

MERGE (o:Order {id: "ord-104"})
ON CREATE SET o.tenantId = "tenant-a",
              o.status = "PAID",
              o.createdAt = datetime("2026-11-29T08:00:00Z");

MERGE (p1:Product {sku: "SKU-7"})
ON CREATE SET p1.tenantId = "tenant-a",
              p1.name = "Keyboard";

MERGE (p2:Product {sku: "SKU-8"})
ON CREATE SET p2.tenantId = "tenant-a",
              p2.name = "Mouse";

MATCH (c:Customer {id: "cust-42"})
MATCH (o:Order {id: "ord-104"})
MERGE (c)-[:PLACED]->(o);

MATCH (o:Order {id: "ord-104"})
MATCH (p1:Product {sku: "SKU-7"})
MERGE (o)-[l1:CONTAINS {lineId: "line-1"}]->(p1)
ON CREATE SET l1.quantity = 2;

MATCH (o:Order {id: "ord-104"})
MATCH (p2:Product {sku: "SKU-8"})
MERGE (o)-[l2:CONTAINS {lineId: "line-2"}]->(p2)
ON CREATE SET l2.quantity = 1;
```

This is solely a test-environment fixture. `MERGE` on a pattern **does not automatically provide all edge uniqueness guarantees** under concurrent writers or duplicate relationships. For invariant line uniqueness, design edge identities, transaction/concurrency protocols, or model `OrderLine` as its own node.

## 4. Custom Cypher: Return Exactly the Columns the API Requires

Querying paid orders for a customer:

```cypher
MATCH (c:Customer {tenantId: $tenantId, id: $customerId})
      -[:PLACED]->
      (o:Order {tenantId: $tenantId})
WHERE o.status = $status
RETURN o.id AS orderId,
       o.status AS status,
       o.createdAt AS createdAt
ORDER BY createdAt DESC, orderId DESC
LIMIT $limit;
```

Key details:

- `MATCH` specifies the Customer → Order path via `PLACED` in the proper direction.
- `tenantId` is enforced on **both endpoints** per contract; it must come from trusted authentication/authorization, not just a JSON body.
- `$customerId`, `$status`, and `$limit` are **parameters**.
- `RETURN` defines three output keys with stable aliases.
- `ORDER BY` establishes ordering, with `orderId` breaking ties when Orders share timestamps.
- `LIMIT` caps **returned rows**, not necessarily preventing large prior traversals.

**Do not** write:

```cypher
MATCH (c:Customer)-[:PLACED]->(o:Order)
RETURN c, o;
```

in a multi-tenant API lacking scoping, authorization predicates, and response bounds. Returning raw entities/graphs can leak PII or create huge payloads.

## 5. Query Shape: Each Matching Relationship Can Produce Another Row

Example:

```cypher
MATCH (o:Order {id: $orderId})
      -[line:CONTAINS]->
      (p:Product)
RETURN o.id AS orderId,
       p.sku AS sku,
       line.quantity AS quantity;
```

With two order lines, the query normally returns:

| orderId | sku | quantity |
| --- | --- | --- |
| ord-104 | SKU-7 | 2 |
| ord-104 | SKU-8 | 1 |

**One Order does not equal one Record.** If a mapper calls:

```java
var record = tx.run(query, params).single();
```

it throws an exception when **multiple rows** return, even though both query and data are completely valid. Pick the right contract:

- **Flat list of rows:** `List<OrderLineRow>`, one record per line.
- **One Order with a list of lines:** Use `collect` in Cypher or bounded grouping in Java.
- **Single Order by ID:** Query returns one row via aggregation, or `single()` backed by a proven uniqueness invariant.
- **Optional Order:** Handle 0 rows via `Optional` rather than misusing `single()` as optional.

### 5.1. DISTINCT Does Not Fix Every Design Flaw

`DISTINCT` removes records whose projected columns are completely identical. Yet:

```cypher
MATCH (o:Order)-[line:CONTAINS]->(p:Product)
RETURN DISTINCT o.id AS orderId;
```

returns each Order once while **discarding per-line details**. When sums/counts are needed, aggregate intentionally; never abuse `DISTINCT` to hide invalid duplicate data.

### 5.2. Avoid Row Multiplication from Multiple OPTIONAL MATCH Clauses

A query fetching both lines and coupons:

```cypher
MATCH (o:Order {id: $orderId})
OPTIONAL MATCH (o)-[:CONTAINS]->(p:Product)
OPTIONAL MATCH (o)-[:USES_COUPON]->(cp:Coupon)
RETURN o.id, p.sku, cp.code;
```

With 3 products and 2 coupons, the result has **3 × 2 = 6 rows**. Calling `count(p)` or `sum(line.quantity)` after the Cartesian expansion produces **wrong numbers**. **Aggregate each branch before joining**, or use subqueries appropriate for your Cypher version.

## 6. collect and OPTIONAL MATCH: Nested DTOs While Preserving Empty Orders

Query returning one record for an Order even if it has no Products yet:

```cypher
MATCH (o:Order {tenantId: $tenantId, id: $orderId})
OPTIONAL MATCH (o)-[line:CONTAINS]->
               (p:Product {tenantId: $tenantId})
WITH o,
     collect(
       CASE
         WHEN p IS NULL THEN null
         ELSE {
           lineId: line.lineId,
           sku: p.sku,
           quantity: line.quantity
         }
       END
     ) AS lines
RETURN o.id AS orderId,
       o.status AS status,
       lines AS lines;
```

Things to note:

1. `OPTIONAL MATCH` preserves the Order even with no matching edges.
2. When Product does not match, `CASE` evaluates to null; `collect` ignores nulls, yielding an empty list when no lines exist.
3. `WITH o, collect(...) AS lines` groups rows back per Order.
4. `RETURN` emits one record for the found Order.
5. If the Order does not exist, the query still returns **0 records**—never fabricating an empty Order.
6. If two edges share `lineId`, `collect` keeps both entries: mappers must not silently merge them if the domain requires unique lines.

Placing the tenant filter inside the **Product pattern** matters: putting `WHERE p.tenantId = $tenantId` carelessly after `OPTIONAL MATCH` can accidentally drop rows where Product is null. Test custom queries with **an Order having zero Products** and **an invalid edge to a cross-tenant Product**.

### 6.1. When Multiple Sub-Lists Are Needed

To return both lines and coupons, one Cypher strategy collects each branch inside a subquery:

```cypher
MATCH (o:Order {tenantId: $tenantId, id: $orderId})

CALL (o) {
  OPTIONAL MATCH (o)-[line:CONTAINS]->(p:Product)
  WHERE p.tenantId = o.tenantId
  RETURN collect(
    CASE WHEN p IS NULL THEN null
         ELSE {lineId: line.lineId, sku: p.sku}
    END
  ) AS lines
}

CALL (o) {
  OPTIONAL MATCH (o)-[:USES_COUPON]->(cp:Coupon)
  WHERE cp.tenantId = o.tenantId
  RETURN collect(
    CASE WHEN cp IS NULL THEN null
         ELSE cp.code
    END
  ) AS couponCodes
}

RETURN o.id AS orderId,
       lines,
       couponCodes;
```

**Cypher version note:** Importing variables via `CALL (o) { ... }` belongs to newer Neo4j versions; on older servers, use the corresponding subquery import syntax or split into separate queries and combine in the service. Never adopt syntax blindly because another version's docs show it.

### 6.2. Caution When Collecting Very Large Lists

`collect` constructs an in-memory list inside the database. If one Order has millions of lines, even a **single-row** result consumes massive memory and network bandwidth. When counts can grow large, paginate lines separately or adjust the model rather than stuffing every edge into one JSON payload.

## 7. Projection: Simplifying Data Contracts, Not Just Code

Imagine two endpoints:

```text
GET /orders?customerId=cust-42
=> OrderSummary:
   orderId, status, createdAt, lineCount

GET /orders/ord-104
=> OrderDetails:
   orderId, status, lines[]
```

Never force both onto a single `OrderEntity` carrying dozens of properties and relationships. Each endpoint owns its **query shape, size budget, and DTO**.

### 7.1. Scalar Projection

```cypher
MATCH (o:Order {tenantId: $tenantId, id: $orderId})
RETURN o.id AS orderId;
```

A single scalar arrives inside one `Record`. Mappers should access by alias name rather than index `0` in case `RETURN` column order ever changes.

### 7.2. Count Projection

```cypher
MATCH (o:Order {tenantId: $tenantId, id: $orderId})
OPTIONAL MATCH (o)-[line:CONTAINS]->
               (:Product {tenantId: $tenantId})
RETURN o.id AS orderId,
       count(line) AS lineCount;
```

`count(line)` counts non-null relationships. It can be 0 for an Order with no lines, and 0 does not mean the Order is missing. Rows follow the initial `MATCH`.

### 7.3. Map Projection from Cypher

```cypher
MATCH (o:Order {tenantId: $tenantId, id: $orderId})
RETURN o {
  .id,
  .status,
  createdAt: o.createdAt
} AS orderInfo;
```

`orderInfo` is a **map inside the query result**, not a nested Map property stored on Order. Java can read it via `Value.asMap()` or explicit typed mapping. When stable API contracts matter, keep aliases/keys explicit and test the output shape.

## 8. Neo4j and Java Data Types: Declare the Contract Before Mapping

Cypher returning mixed types:

```cypher
MATCH (o:Order {id: $orderId})
RETURN o.id AS id,
       o.status AS status,
       o.totalMinor AS totalMinor,
       o.paid AS paid,
       o.createdAt AS createdAt,
       labels(o) AS labels,
       properties(o) AS allProperties;
```

Practical mapping table:

| Neo4j / Cypher Value | Common Java Driver API | Things to Watch |
| --- | --- | --- |
| String | `asString()` | Handle nulls or missing aliases explicitly |
| Integer (Cypher) | `asLong()` | Can overflow `int`; use `asInt()` only when domain fits |
| Float | `asDouble()` | Never use double for exact money |
| Boolean | `asBoolean()` | Missing/null is not automatically false |
| `date` | `asLocalDate()` | Date only, no time or offset |
| `datetime` | `asZonedDateTime()` | Carries timezone/offset; define conversion to `Instant` |
| `localdatetime` | `asLocalDateTime()` | Lacks timezone; avoid guessing UTC |
| List | `asList(converter)` | May hold nulls or mixed types; validate every item |
| Map | `asMap()` or converter | Verify key/value types; avoid blind casts |
| Node | `asNode()` | Driver graph value, not an ORM entity |
| Relationship | `asRelationship()` | Exposes type, start/end element IDs, properties |
| Path | `asPath()` | Holds segments/nodes/relationships; not automatically a business DTO |
| Null | `Value.isNull()` | Distinct from an alias missing from the record |

Each `asXxx()` accessor enforces type expectations; calling `asLong()` on String `"100"` is not supported as an automatic business conversion. In the Java Driver, treat mapping failures as **contract/schema errors** to surface and observe rather than silently substituting defaults to "keep going."

### 8.1. Neo4j Lacks a Universal Arbitrary-Precision BigDecimal Property

For monetary amounts, use integer `amountMinor` (minor units, guarding overflow) or a schema-defined decimal representation. Never store `double` and convert with `BigDecimal.valueOf(double)` while promising financial accuracy. For multi-currency values, store `currency` alongside clear scale/rounding rules in the domain.

### 8.2. Internal Node IDs Differ from Business IDs

`elementId(n)` and driver-provided identities are internal graph details. Never expose them as long-lived API IDs or foreign keys in MongoDB/Redis/Cassandra unless under a very specific contract. Rely on `n.id`, `n.sku`, or dedicated business UUIDs guarded by constraints.

## 9. Java Driver: Connections and Resource Lifecycles

Java Driver 5.x uses `org.neo4j.driver.*`. Minimal connection example:

```java
import org.neo4j.driver.AuthTokens;
import org.neo4j.driver.Driver;
import org.neo4j.driver.GraphDatabase;

String uri = System.getenv("NEO4J_URI");
String username = System.getenv("NEO4J_USER");
String password = System.getenv("NEO4J_PASSWORD");

if (uri == null || username == null || password == null) {
    throw new IllegalStateException("Neo4j configuration missing");
}

try (Driver driver = GraphDatabase.driver(
        uri,
        AuthTokens.basic(username, password))) {

    driver.verifyConnectivity();

    // Open short-lived Sessions per unit of work.
    // Never close Driver after every HTTP request in a real app.
}
```

In a real service, `Driver` is managed as a shared bean/resource across the application lifecycle; `Session` is not thread-safe for concurrent sharing across requests. Specify the database explicitly and configure TLS, credentials, retries, timeouts, and pooling per environment.

### 9.1. A Properly Scoped Read Session

```java
import org.neo4j.driver.AccessMode;
import org.neo4j.driver.Session;
import org.neo4j.driver.SessionConfig;

SessionConfig config = SessionConfig.builder()
    .withDatabase("neo4j")
    .withDefaultAccessMode(AccessMode.READ)
    .build();

try (Session session = driver.session(config)) {
    // session.executeRead(...) in the examples below.
}
```

In clusters, routing/read mode, bookmarks, and replica lag affect reading after writes. `executeRead` does not automatically inherit another transaction's snapshot, nor enforce cross-tenant authorization.

## 10. Java Driver: Mapping Scalar Rows into DTOs

Define an immutable DTO:

```java
import java.time.Instant;

record OrderSummary(
    String orderId,
    String status,
    Instant createdAt,
    long lineCount
) {}
```

Cypher returning only needed fields:

```cypher
MATCH (c:Customer {tenantId: $tenantId, id: $customerId})
      -[:PLACED]->
      (o:Order {tenantId: $tenantId})
OPTIONAL MATCH (o)-[line:CONTAINS]->
               (:Product {tenantId: $tenantId})
WITH o, count(line) AS lineCount
RETURN o.id AS orderId,
       o.status AS status,
       o.createdAt AS createdAt,
       lineCount
ORDER BY createdAt DESC, orderId DESC
LIMIT $limit;
```

Java mapping:

```java
import org.neo4j.driver.Driver;
import org.neo4j.driver.Record;
import org.neo4j.driver.Session;
import org.neo4j.driver.SessionConfig;
import java.time.Instant;
import java.util.List;
import java.util.Map;

static OrderSummary toOrderSummary(Record record) {
    var orderId = record.get("orderId").asString();
    var status = record.get("status").asString();
    var createdAtValue = record.get("createdAt");

    Instant createdAt = createdAtValue.isNull()
        ? null
        : createdAtValue.asZonedDateTime().toInstant();

    long lineCount = record.get("lineCount").asLong();

    return new OrderSummary(
        orderId, status, createdAt, lineCount
    );
}

static List<OrderSummary> findOrders(
    Driver driver, String tenantId,
    String customerId, long limit
) {
    if (limit < 1 || limit > 100) {
        throw new IllegalArgumentException("Invalid page size");
    }

    String cypher = """
        MATCH (c:Customer {tenantId: $tenantId, id: $customerId})
              -[:PLACED]->(o:Order {tenantId: $tenantId})
        OPTIONAL MATCH (o)-[line:CONTAINS]->
                       (:Product {tenantId: $tenantId})
        WITH o, count(line) AS lineCount
        RETURN o.id AS orderId,
               o.status AS status,
               o.createdAt AS createdAt,
               lineCount
        ORDER BY createdAt DESC, orderId DESC
        LIMIT $limit
        """;

    try (Session session = driver.session(
            SessionConfig.forDatabase("neo4j"))) {

        return session.executeRead(tx ->
            tx.run(cypher, Map.of(
                "tenantId", tenantId,
                "customerId", customerId,
                "limit", limit
            )).list(record -> toOrderSummary(record))
        );
    }
}
```

Above, `toOrderSummary` and `findOrders` are static methods inside an illustrative mapper/service class. A nullable `createdAt` is accepted in the DTO, though production systems should specify whether missing fields are permitted rather than silently turning bad data into nulls.

**Important:** `.list(...)` materializes results **inside the callback** while the result/transaction is still alive. Never return `Result` outward and call `.list()` after the session closes.

### 10.1. Why `count(line)` May Differ from Distinct SKU Count

If an Order has two lines pointing to the same SKU, `count(line)=2` counts relationships/line items, not distinct Products. For distinct SKU count:

```cypher
COUNT(DISTINCT p)
```

with `p` bound in the pattern. Name the DTO field `lineCount` or `distinctProductCount` accurately instead of calling everything `count` and guessing.

## 11. Java Driver: Mapping Nested Maps/Lists from collect

DTOs:

```java
import java.util.List;

record OrderLineView(String lineId, String sku, long quantity) {}

record OrderDetails(
    String orderId,
    String status,
    List<OrderLineView> lines
) {}
```

Cypher returning one record:

```cypher
MATCH (o:Order {tenantId: $tenantId, id: $orderId})
OPTIONAL MATCH (o)-[line:CONTAINS]->
               (p:Product {tenantId: $tenantId})
WITH o, collect(
  CASE WHEN p IS NULL THEN null
       ELSE {
         lineId: line.lineId,
         sku: p.sku,
         quantity: line.quantity
       }
  END
) AS lines
RETURN o.id AS orderId,
       o.status AS status,
       lines;
```

Java mapper:

```java
import org.neo4j.driver.Record;
import org.neo4j.driver.Value;
import java.util.List;

static OrderLineView toLineView(Value item) {
    if (item.isNull()) {
        throw new IllegalArgumentException("Unexpected null line");
    }

    var data = item.asMap();  // map key -> Java values
    var lineId = (String) data.get("lineId");
    var sku = (String) data.get("sku");
    var quantity = (Number) data.get("quantity");

    if (lineId == null || sku == null || quantity == null) {
        throw new IllegalStateException("Incomplete line projection");
    }

    return new OrderLineView(
        lineId, sku, quantity.longValue()
    );
}

static OrderDetails toDetails(Record record) {
    List<OrderLineView> lines =
        record.get("lines").asList(item -> toLineView(item));

    return new OrderDetails(
        record.get("orderId").asString(),
        record.get("status").asString(),
        List.copyOf(lines)
    );
}
```

The snippet assumes `toLineView` and `toDetails` are static methods in one class. `data.get(...)` and casts rely on **the typed query fixture contract**; if stored data has wrong types, the mapper should throw a contextual error rather than silently converting values with `toString()`. Never use `Map.of(...)` when projections may contain nulls because `Map.of` forbids null keys and values.

### 11.1. Null and Empty Lists Are Different

- **Order absent:** query returns **0 records**.
- **Order exists, zero Products:** record exists, `lines = []` per the `collect` query above.
- **Line missing quantity:** map has `quantity=null` (or missing key), requiring a schema/validation error or explicit default policy.
- **Cross-tenant Product:** filtered in the pattern so cross-tenant info never leaks.

Never return `OrderDetails(orderId=null, lines=[])` when the Order was not found; that masks domain errors.

### 11.2. Ordering Nested Lists deterministically

`collect` does not impose business ordering on lines. If the API expects lines ordered by `line.position`, sort **before aggregating**:

```cypher
MATCH (o:Order {tenantId: $tenantId, id: $orderId})
OPTIONAL MATCH (o)-[line:CONTAINS]->(p:Product)
WITH o, line, p
ORDER BY line.position ASC, line.lineId ASC
WITH o, collect(
  CASE WHEN p IS NULL THEN null
       ELSE {lineId: line.lineId, sku: p.sku}
  END
) AS lines
RETURN o.id AS orderId, lines;
```

Verify query plan/version behavior and null `position` handling; if deterministic ordering is a strict contract, avoid leaving both sort keys null across lines.

## 12. Returning Nodes, Relationships, or Paths Instead of Scalars

A custom query can return graph values:

```cypher
MATCH (c:Customer {tenantId: $tenantId, id: $customerId})
      -[placed:PLACED]->(o:Order {tenantId: $tenantId})
RETURN c AS customer,
       placed AS relation,
       o AS order
LIMIT 10;
```

Neo4j Java Driver:

```java
var records = session.executeRead(tx ->
    tx.run(cypher, params).list(record -> {
        var customer = record.get("customer").asNode();
        var edge = record.get("relation").asRelationship();
        var order = record.get("order").asNode();

        return new RelationView(
            customer.get("id").asString(),
            edge.type(),
            order.get("id").asString()
        );
    })
);
```

`RelationView` is a user-defined DTO, e.g., `record RelationView(String customerId, String type, String orderId) {}`. Driver-returned `Node` and `Relationship` objects are **read-only result values**, not ORM entities that automatically persist edits. To mutate the graph, send Cypher inside a write transaction.

### 12.1. Multi-Hop Paths

```cypher
MATCH path = (c:Customer {tenantId: $tenantId, id: $customerId})
             -[:PLACED]->
             (o:Order)
             -[:CONTAINS]->
             (p:Product)
WHERE o.tenantId = $tenantId
  AND p.tenantId = $tenantId
RETURN path
LIMIT 30;
```

Mappers can call `record.get("path").asPath()` and iterate `nodes()`/`relationships()` or segments per the driver API. **Bound path length, path count, edge types, and tenant filters** before turning whole subgraphs into responses. `LIMIT 30` on returned paths does not prove the engine traversed little data.

### 12.2. Never Use Internal IDs as Business Keys

If DTOs expose `elementId(order)`, downstream consumers may mistakenly persist it as a long-term key. Prefer `order.id`/constrained business identifiers, especially when joining across MongoDB, Redis, or Cassandra.

## 13. Explicitly Handling 0, 1, or Multiple Rows

Three common methods/scenarios:

| Intent | Driver Style | Requirements to Remember |
| --- | --- | --- |
| Strictly one record required | `result.single()` | Throws on 0 or >1 records |
| Zero or one record | Check `hasNext()` then `next()`; verify no second row if needed | Never misuse `single()` as Optional |
| Bounded list | `result.list(mapper)` | Materializes; requires LIMIT/memory cap |
| Large row-by-row processing | Loop `hasNext()/next()` inside session/transaction | Never keep cursor past resource close |
| Scalar aggregation | `RETURN count(...) AS n`, map `asLong()` | Do not confuse one row `count=0` with zero rows |

Example safe Optional lookup with cardinality check:

```java
import java.util.Optional;

static Optional<OrderDetails> findOptionalDetails(
    org.neo4j.driver.Result result
) {
    if (!result.hasNext()) {
        return Optional.empty();
    }

    var first = result.next();

    if (result.hasNext()) {
        throw new IllegalStateException(
            "Expected at most one Order result"
        );
    }

    return Optional.of(toDetails(first));
}
```

Invoke this helper **inside** `executeRead` while `Result` is alive; never return `Result` from the callback. When querying a single Order by unique key with proper `collect` grouping, getting multiple rows indicates query shape or schema drift—never silently "just grab the first row."

## 14. Custom Queries in Spring Data Neo4j

Spring Data Neo4j (SDN) provides entity mapping and repositories. It is **not the same API** as the raw Neo4j Java Driver, though both talk to Neo4j underneath.

Key roles:

- `@Node` maps a domain entity to a node.
- `@Id` marks entity identity in Spring Data.
- `@Property` maps a field to a differently named graph property.
- `@Relationship` declares entity relationships; loading/mapping depends on the mapping model and query.
- `Neo4jRepository<T, ID>` provides CRUD and derived queries.
- `@Query` writes explicit Cypher when derived queries cannot express the desired result shape.
- Interface/DTO projections shrink returned payloads, yet must follow your **SDN version's** mapping rules and query shapes.

### 14.1. A Simple Entity

```java
import org.springframework.data.annotation.Id;
import org.springframework.data.neo4j.core.schema.Node;
import org.springframework.data.neo4j.core.schema.Property;

@Node("Order")
public class OrderEntity {
    @Id
    private String id;       // Database-wide unique ID in this example.
    private String tenantId;
    private String status;

    @Property("totalMinor")
    private Long totalMinor;

    protected OrderEntity() {
        // Spring Data mapping.
    }

    public String getId() { return id; }
    public String getTenantId() { return tenantId; }
    public String getStatus() { return status; }
    public Long getTotalMinor() { return totalMinor; }
}
```

With `@Id String id`, this example assumes `id` is a node property initialized by application logic. When using `@GeneratedValue`, composite identities, converters, or immutable records/entities, mapping differs and must match your SDN version. Never treat `@Id` as database uniqueness without an actual constraint.

### 14.2. Repository and Custom @Query Returning a Node

```java
import java.util.List;
import org.springframework.data.neo4j.repository.Neo4jRepository;
import org.springframework.data.neo4j.repository.query.Query;
import org.springframework.data.repository.query.Param;

public interface OrderRepository
        extends Neo4jRepository<OrderEntity, String> {

    @Query("""
        MATCH (o:Order)
        WHERE o.tenantId = $tenantId
          AND o.status = $status
        RETURN o
        ORDER BY o.id ASC
        LIMIT $limit
        """)
    List<OrderEntity> findByTenantAndStatus(
        @Param("tenantId") String tenantId,
        @Param("status") String status,
        @Param("limit") long limit
    );
}
```

Here `RETURN o` returns a **node** mapped to `OrderEntity`. If the entity also defines `@Relationship` fields, **returning only `o`** may omit related graph edges. Understand custom-query mapping contracts; never assume the repository fires extra queries to populate missing edges.

**Warning:** Never take an entity loaded with partial relationships and blindly call `save(entity)` as if it were the complete aggregate: depending on mapping and persistence strategy, relationships may be modified unexpectedly. For read-only lists, DTOs/projections are usually better.

### 14.3. Interface Projection for Compact Lists

Example **closed projection** selecting basic Order properties:

```java
public interface OrderBrief {
    String getId();
    String getStatus();
    Long getTotalMinor();
}
```

When your Spring Data Neo4j version supports this projection style for the chosen query shape, the repository can return:

```java
@Query("""
    MATCH (o:Order)
    WHERE o.tenantId = $tenantId
    RETURN o
    ORDER BY o.id ASC
    LIMIT $limit
    """)
List<OrderBrief> findOrderBriefs(
    @Param("tenantId") String tenantId,
    @Param("limit") long limit
);
```

**Version note:** Verify how SDN applies projections with `@Query`, interfaces, and entity graphs via integration tests on your project's version. Using `RETURN o` targets entity-property projections; **do not** blindly swap to `RETURN o.id AS id, o.status AS status` expecting identical interface/DTO mapping across every SDN release.

### 14.4. DTO Projection for Aggregated Values

When a query returns `count/sum` instead of a node, consider a constructor/record-based DTO if supported by your SDN version:

```java
public record OrderMetrics(String status, long orderCount) {}
```

Query:

```cypher
MATCH (o:Order {tenantId: $tenantId})
RETURN o.status AS status,
       count(o) AS orderCount
ORDER BY status;
```

This is a **scalar/aggregate result**, not a graph entity. If your SDN version does not map row aliases directly into that DTO style, use `Neo4jClient` with a mapped query or the **Java Driver** to map `Record` explicitly. Never alter entity schemas just to hold computed fields like `orderCount`.

## 15. Neo4jClient: A Bridge for Custom Read Models in Spring

Spring Data Neo4j also provides `Neo4jClient`, handy when you want custom Cypher and explicit column mapping within Spring infrastructure.

Conceptual example (verify exact signatures in your SDN version):

```java
import java.util.List;
import org.springframework.data.neo4j.core.Neo4jClient;

record OrderMetrics(String status, long orderCount) {}

public List<OrderMetrics> countOrdersByStatus(
        Neo4jClient client, String tenantId) {

    return client.query("""
            MATCH (o:Order {tenantId: $tenantId})
            RETURN o.status AS status,
                   count(o) AS orderCount
            ORDER BY status
            """)
        .bind(tenantId).to("tenantId")
        .fetchAs(OrderMetrics.class)
        .mappedBy((typeSystem, record) ->
            new OrderMetrics(
                record.get("status").asString(),
                record.get("orderCount").asLong()
            )
        )
        .all()
        .stream()
        .toList();
}
```

Here the **mapper is explicit** rather than shoehorning an aggregate into `OrderEntity`. `all()` returns a collection and materializes rows; for bounded status counts this fits well. For large outputs, paginate, stream, or batch via supported APIs.

### 15.1. Choosing Driver vs. Neo4jClient/Repository

| Read Approach | Strengths | Limits / Things to Verify |
| --- | --- | --- |
| Java Driver `Result/Record/Value` | Full control, explicit mapping, direct dependency | Own mapper, lifecycle, and policy code |
| SDN Repository derived queries | Minimal code for simple CRUD and lookups | Often cannot express custom aggregations/shapes |
| SDN Repository `@Query` | Clear Cypher, Spring mapping/transaction integration | Must return shape recognized by mapper/projection |
| SDN `Neo4jClient` | Custom Cypher + typed mapper inside Spring | API varies by version; mapper still needs tests |
| Full SDN entity mapping | Clear node/relationship domain model | Graph load/save overhead or partial-mapping pitfalls |

**Never mix two frameworks on the same write path without knowing which transaction manager owns the transaction.** Opening a raw Driver session inside a Spring transaction does not automatically join the Spring Data Neo4j transaction. For simple read models, pick **one** consistent mechanism.

## 16. Partial Graphs, Entity Mapping, and "Missing Relationship" Bugs

An Order has two `CONTAINS` edges. Query:

```cypher
MATCH (o:Order {id: $orderId})
RETURN o;
```

returns the node **without relationships** in the row. If the SDN entity declares:

```java
@Relationship(type = "CONTAINS", direction =
    Relationship.Direction.OUTGOING)
private List<ProductEntity> products;
```

never assume custom `RETURN o` fetched all required relationships. Spring Data Neo4j maps graphs based on result structure and entity metadata; custom queries loading full entity graphs must **return matching node/relationship structures** verified against version docs and integration tests.

### 16.1. Do Not "Patch" Relationships Arbitrarily from DTOs

A list API needing only `OrderSummary` should return `OrderSummary` instead of loading `OrderEntity` and saving it. Full entity mapping belongs on write paths managing relationship lifecycles and domain invariants.

### 16.2. Relationships with Properties Need Dedicated Modeling

If `CONTAINS` carries `quantity`/`lineId`, use a line DTO projection or SDN `@RelationshipProperties` when full mapping is needed. `List<ProductEntity>` cannot represent per-edge `quantity`. Never store one order's quantity on a global `Product.quantity` property.

### 16.3. Graph Cycles and Payloads

A Customer points to Orders, each Order points back to Customer, Products, and beyond. Serializing graph entities directly to JSON can trigger recursion, giant payloads, or sensitive data leaks. Define API DTOs with explicit depth and fields; never rely on raw object graphs.

## 17. Paginated Queries and Deterministic Ordering

Listing by `createdAt`:

```cypher
MATCH (o:Order {tenantId: $tenantId})
RETURN o.id AS id,
       o.status AS status,
       o.createdAt AS createdAt
ORDER BY createdAt DESC, id DESC
SKIP $skip
LIMIT $limit;
```

Key points:

- `SKIP` is offset pagination; deep offsets raise cost and rows can shift between pages under concurrent writes.
- Ordering needs a unique tie-breaker like `id` so rows sharing `createdAt` never swap unpredictably.
- When a query emits multiple rows per Order due to relationship expansion, `LIMIT` caps **rows**, not distinct Orders.
- `count(*)` in multi-relationship queries may count edges/paths rather than Orders; use `count(DISTINCT o)` or aggregate at the right node scope.
- When returning `Page<T>` from Spring Data repositories, verify count query/sort/paging integration in your **SDN version**; with custom queries, verify count queries explicitly.

### 17.1. Seek / Keyset Pagination

For very large datasets, keyset paginate on the sort pair:

```cypher
MATCH (o:Order {tenantId: $tenantId})
WHERE o.createdAt < $lastCreatedAt
   OR (o.createdAt = $lastCreatedAt AND o.id < $lastId)
RETURN o.id AS id,
       o.createdAt AS createdAt,
       o.status AS status
ORDER BY createdAt DESC, id DESC
LIMIT $limit;
```

This cursor tracks **business sort values**, not a Neo4j internal cursor. Page 1 without a cursor uses a separate query/branch. Paging tokens should bind tenant, filter/sort, and be signed/validated against tampering to cross tenants.

**Keyset does not create a snapshot:** Orders inserted or updated mid-pagination can appear or shift per filter/time semantics. If point-in-time consistency is required, design read contracts/transactions accordingly rather than merely swapping `OFFSET` for keyset.

### 17.2. Indexes Aligned with Query Shapes

A candidate index depending on query and Neo4j version:

```cypher
CREATE INDEX order_tenant_created IF NOT EXISTS
FOR (o:Order)
ON (o.tenantId, o.createdAt);
```

Indexes help match/order nodes in eligible cases, yet cannot cure relationship fan-out on their own. Check `EXPLAIN`/`PROFILE` and real metrics; if sorting depends on edge properties, the query/model may need adjustment.

## 18. Security: Cypher Parameters Do Not Replace Authorization

A parameterized custom query can still leak data:

```cypher
MATCH (o:Order)
WHERE o.status = $status
RETURN o;
```

If an endpoint omits tenant filtering, parameterizing `$status` only prevents bad string concatenation/injection; it **does not** stop returning another tenant's Orders. Always:

1. Derive `tenantId` from the authenticated context and check permissions.
2. Scope both starting nodes and traversed nodes, not only the first Customer.
3. Never let clients supply raw Cypher or arbitrary labels/types to the backend.
4. Use allowlists when sorting dynamically by property names or choosing dynamic relationship types.
5. Return DTOs with authorized fields only; avoid `RETURN n` on PII-bearing nodes.
6. Configure Neo4j database/role permissions per deployment rather than relying solely on app-side filters.

### 18.1. Never Concatenate Field/Sort Names Directly from Requests

Wrong:

```java
String cypher = "MATCH (o:Order) RETURN o ORDER BY o."
    + request.getSortField();
```

Field names can alter Cypher structure. Map inputs against a fixed allowlist (`createdAt`/`id`/`status`) with validation and fixed query shapes. Parameters carry data values; query structure must never come from untrusted input.

## 19. Performance: Projections Save Payload, Not Bad Queries

Returning three properties instead of a large node trims wire bytes and heap. Still, this query:

```cypher
MATCH (a)-[:FOLLOWS*1..6]->(b)
RETURN b.id AS id
LIMIT 20;
```

may still traverse massive paths before selecting 20 records. **Minimal projections do not replace bounding graph traversals.**

### 19.1. EXPLAIN and PROFILE

```cypher
EXPLAIN
MATCH (c:Customer {tenantId: $tenantId, id: $customerId})
      -[:PLACED]->(o:Order)
RETURN o.id AS orderId, o.createdAt AS createdAt
ORDER BY createdAt DESC
LIMIT 20;
```

`EXPLAIN` shows the planned operators. `PROFILE` executes the query for runtime statistics; if a query has mutations, `PROFILE` **executes those mutations**, so never run it carelessly in production.

Metrics/signals to check:

- Is the anchor node found via index seek or label/all-node scan?
- Which relationships expand, and how much do row counts multiply?
- Is there a `CartesianProduct` from disconnected patterns or multiple `OPTIONAL MATCH` clauses?
- Are aggregations/sorts buffering oversized intermediate sets?
- Database hits, allocated memory, actual rows, network bytes, and Java heap.
- Endpoint p95/p99 latency and impact on concurrent queries.

### 19.2. Measuring Mapper Overhead

- `record.get(alias)` and type accessors throw if schemas drift.
- `asMap()`/`asList()` allocate Java collections; giant responses increase GC.
- `list()` retains all DTOs in RAM.
- JSON serialization of nested DTOs can bottleneck after the DB responds.
- N+1 queries (fetching 100 Orders then querying Products per Order) can be far slower than a single bounded batch or DTO projection query.

Do not optimize solely by adding an interface projection while ignoring query counts, cardinality, and serialization volume.

## 20. Streaming, Batching, and Result Lifecycles

For small lists (e.g., 20 Orders), `.list(mapper)` works cleanly. For export jobs spanning millions of records, it causes OOM.

Sequential processing inside a transaction:

```java
try (Session session = driver.session(
        SessionConfig.forDatabase("neo4j"))) {

    session.executeRead(tx -> {
        var result = tx.run(
            """
            MATCH (o:Order {tenantId: $tenantId})
            RETURN o.id AS id, o.status AS status
            ORDER BY id
            """,
            Map.of("tenantId", tenantId)
        );

        long rows = 0;
        while (result.hasNext()) {
            var record = result.next();
            processRow(record.get("id").asString(),
                       record.get("status").asString());
            rows++;
        }
        return rows;
    });
}
```

`processRow` **must be pure read processing with no non-idempotent side effects** inside `executeRead`, because managed transaction callbacks can retry on transient errors. When pushing data to HTTP streams, files, or message sinks, keep external side effects out of retryable callbacks and design paging/batching, checkpoints, and idempotency separately.

**Note:** Very long read transactions hold server resources, slow concurrent work, or time out. Use keyset-paged batches with snapshot policies for huge volumes, and inspect driver reactive/backpressure APIs if using a reactive stack.

### 20.1. Do Not Retain Result/Record Graph Context Unnecessarily

`Result` is a cursor tied to a transaction/session lifecycle. Return materialized DTOs out to services/controllers; never keep `Result` and call `next()` after the session closes. While `Record` holds values directly, mapping immediately to DTOs keeps driver types out of the API layer.

## 21. Transactions, Consistency, and Custom Queries

A request reading a summary from Neo4j and updating MongoDB shares no single ACID transaction:

```text
Neo4j read: ASSIGNED_TO=B
MongoDB read: projection still ASSIGNED_TO=A
Redis cache: stale value A
```

If Neo4j is authoritative, MongoDB/Redis may lag due to consumer delay. If MongoDB is authoritative, Neo4j may be a lagging projection. **Properly typed Java projections** do not guarantee **globally fresh state across stores**.

### 21.1. Read-After-Write in Neo4j

Running `executeWrite` followed by `executeRead` in separate sessions may require bookmarks/causal consistency depending on topology, routing, and driver version. Bookmarks support read-your-writes per Neo4j contracts; they do not synchronize Redis/MongoDB/Cassandra.

### 21.2. When Custom Queries Feed Updates

Never use a partial entity projection as the basis to overwrite an entire aggregate under concurrent writers. Updates require proper transactions, versioning/constraints/locking matching business invariants. A DTO holding only `id` and `status` lacks `version` and relationships needed for safe entity saves.

## 22. Common Bugs and Fixes

| Bug | Symptom | Remediation |
| --- | --- | --- |
| Wrong alias | `record.get("orderId")` fails even though query ran | Keep aliases fixed; test queries and mappers together |
| Query returns 0 rows with `single()` | Exception when node is absent | Return Optional/404 per contract |
| Query returns many rows with `single()` | Exception when Order has multiple lines | Use `collect` or list DTOs |
| Cartesian product from multiple branches | Counts/sums inflate unexpectedly | Aggregate per branch or use subqueries |
| Oversized `collect` | DB/JVM RAM and network usage spike | Paginate relationships separately |
| Wrong `count(*)` | Counts paths/edges instead of Orders | Use `count(DISTINCT o)` or query from proper node scope |
| Drops Orders lacking Products | Required `MATCH` drops empty Orders | `OPTIONAL MATCH` + null-aware `collect` |
| `record.get(alias).asLong()` on String | Type mismatch error | Normalize schemas and mappers |
| Wrong timezone | `localdatetime` treated as UTC arbitrarily | Store `datetime` + explicit `Instant` conversion |
| Floating-point prices | Decimal drift after aggregations | Use integer minor units with explicit scale |
| Unstable list ordering | Row order varies across responses | `ORDER BY` before `collect` or pagination |
| Interface projection missing fields | Null fields or mapping failure | Match `RETURN` shape to SDN version |
| Saving partial entity | Relationships mutated unexpectedly | Use DTOs for reads, complete mappings/targeted Cypher for writes |
| Java Driver `Result` used after close | Cursor/session error | Materialize inside the callback |
| N+1 queries | Latency scales linearly with Order count | Batch queries or bounded `collect`/projections |
| Tenant leak | One branch omits tenant predicate | Scope all endpoints and enforce authorization |
| Sort field concatenated from request | Cypher injection / structure drift | Allowlist query shapes |
| Keyset paging misses new items | Data changes during pagination | Document non-snapshot semantics or use sync contracts |
| `RETURN` dumps huge node | API leaks PII or bloats payload | Minimal scalar/DTO projections |
| Transaction callback calls external API | Retries duplicate side effects | Outbox/idempotency outside callbacks |
| Driver/SDN version mismatch | Syntax/mapping/API errors | Pin versions and run integration tests |

## 23. Integration Testing Custom Queries and Mappers

Unit testing DTO constructors never proves Cypher returns the right row count. Run integration tests against a Neo4j test instance matching production's version, constraints, and schema, with fixtures richer than "one Order, one Product."

| Test | Fixture | Expectation |
| --- | --- | --- |
| Query single Order | Existing Order with unique ID | One accurate record or DTO |
| Missing Order | Non-existent Order ID | Optional/404, never a fake object |
| Order with 0 lines | No `CONTAINS` edges | `lines=[]`, Order still returned |
| Order with 2 lines | Two relationships | Flat line query returns 2 rows; details `collect` returns 1 Order + 2 lines |
| Two lines with same SKU | Two distinct `lineId` values | `DISTINCT` does not drop valid lines |
| Two optional branches | 3 lines + 2 coupons | Counts/sums do not multiply into 6 |
| Null property | Order missing `createdAt` | Mapper applies explicit nullability policy |
| Wrong schema type | `quantity="2"` stored as String | Contextual mapping failure, never silent cast |
| DateTime offset | Zoned datetime with non-UTC offset | Java `Instant` matches exact instant |
| Renamed query alias | `orderId` changed to `id` | Test fails and catches drift |
| Tenant A/B | Invalid edge crossing tenants | Never exposes the other tenant's info |
| Missing end node | Customer has broken edge / missing target | Query and mapper follow policy |
| Custom SDN `@Query` | Entity/projection on same fixture | Fields map accurately per SDN version |
| Partial entity | Entity with `@Relationship` child, query returns root only | Test load/save policy; never assume full graph loaded |
| Pagination tie | Two Orders sharing `createdAt` | Stable order via ID tie-breaker |
| Deep offset | 10,000+ Orders | Measure latency, evaluate keyset |
| Supernode | Customer with hundreds of thousands of Orders | Projections do not mask fan-out or p99 issues |
| N+1 | 100 Orders and lines | Verify actual Cypher query count |
| Driver resources | Close session after `executeRead` | DTO stays valid; no retained `Result` |
| Callback retry | Transient read/write failure | No duplicate external side effects |
| Cluster read-after-write | Two sessions and bookmarks | Causal visibility per config |
| Secure projection | Customer with email/phone | API returns only authorized fields |

### 23.1. Minimal Cardinality Test Scenario

```text
Given:
  Order ord-104 has lines:
    line-1 -> SKU-7 quantity 2
    line-2 -> SKU-8 quantity 1
  Order ord-105 has no lines
When:
  Run list query and detail query
Then:
  Detail(ord-104).lines.size == 2
  Detail(ord-105).lines.size == 0
  Detail(ord-104).orderId == "ord-104"
  No duplicate Order DTOs from join expansion
  Mapper rejects wrong aliases or non-numeric quantity
```

### 23.2. Tenant Boundary Scenario

```text
Given:
  Customer tenant-a is authorized to view Order tenant-a
  Product tenant-b is mistakenly linked to Order tenant-a
When:
  API fetches OrderDetails for tenant-a
Then:
  Never returns SKU/PII of Product tenant-b
  Emits logs/metrics to investigate cross-tenant edge if appropriate
  Never silently mutates the graph during a read
```

### 23.3. Clear Null-Mapping Scenario

Legacy nodes may omit properties. Test **absent property**, **valid typed value**, and **wrong-typed value**. Return null/`Optional` for genuinely optional fields; fail cleanly with context on required fields like `id`, `quantity`, or `currency` instead of emitting invalid business JSON.

## 24. Practice Exercises

**Context:** A Java application uses Neo4j as a read graph for Customer → Order → Product. MongoDB is the source of truth for order documents, Redis caches reads, and Cassandra stores partitioned events. The Neo4j graph is a read model that may lag behind the source of truth; every API must respect tenant boundaries.

### Exercise A — Choosing Query Shape and Projection

Design three endpoints:

1. `GET /customers/{id}/orders` returning `OrderSummary(orderId, status, createdAt, lineCount)`.
2. `GET /orders/{id}` returning `OrderDetails(orderId, status, lines[])`.
3. `GET /analytics/order-statuses` returning `OrderMetrics(status, orderCount)`.

For each endpoint, specify the Cypher query, aliases, Java return types, tenant filters, missing-data behavior, and response limits. Explain why returning `OrderEntity` across all three endpoints is suboptimal.

### Exercise B — Neo4j Java Driver

Implement `OrderSummary` and `OrderDetails` as Java records. Use `Session.executeRead`, parameters, and `Record`/`Value` to map:

- Strings and longs.
- `datetime` → `Instant`.
- List of maps from `collect` → `List<OrderLineView>`.
- An Order with zero lines.
- `single()` when strictly one row is guaranteed and `Optional` when the Order may not exist.

Write tests where an alias changes and where `quantity` is stored as a String.

### Exercise C — Spring Data Neo4j

Create a minimal `OrderEntity` with `@Node`/`@Id`, a repository with `@Query` returning entities by tenant/status, and test an `OrderBrief` interface projection on your project's SDN version. Compare against `Neo4jClient` mapping DTOs from an aggregate query. Explain when to avoid saving an entity loaded as a partial graph.

### Exercise D — Two Relationships Multiplying Rows

An Order has 3 lines and 2 coupons. Write the buggy query with two consecutive `OPTIONAL MATCH` clauses followed by `count` or `sum`; demonstrate the wrong math. Then fix it using per-branch aggregation/subqueries and write assertions for line count, coupon count, and total quantity.

### Exercise E — Pagination and Performance

Given 1 million Orders and 10 million `CONTAINS` edges, compare:

- Unscoped `MATCH (o:Order) RETURN o`.
- Tenant-scoped query with projection and `LIMIT 20`.
- Query with `ORDER BY` + tie-breaker and deep `SKIP`.
- Keyset pagination on `(createdAt,id)`.
- Query collecting all lines on a supernode.

Use `EXPLAIN`/`PROFILE` safely to measure rows, DB hits, memory, index seeks, expansions, and p95/p99. Explain what projections help with and what they **do not** fix.

### Exercise F — Multi-Store Consistency

MongoDB updates an Order to `PAID`, while the Neo4j projection still shows `PENDING`. Which data should Java serve for the payment API vs. the product recommendation API? Identify source of truth, outbox events, idempotent consumers, lag, and how to communicate eventual consistency rather than claiming the projection is "the latest exact state."

**Grading criteria:** Solutions must prove **queries return the exact expected row counts**, projections match field names/types, mappers handle nulls/lists/temporals properly, zero cross-tenant leaks occur, and graph entities are never conflated with read DTOs or cross-store snapshots.

## 25. Checklist Before Shipping Custom Queries to Production

- [ ] Clearly specified whether the API needs an entity graph or scalar DTOs/projections.
- [ ] Custom Cypher uses accurate filters, relationship directions, and tenant scoping on all endpoints.
- [ ] `RETURN` aliases are fixed and mapping tests cover them.
- [ ] `MATCH`/`OPTIONAL MATCH` accurately reflect required vs. optional relationships.
- [ ] Clear understanding of when relationship fan-out causes one node to yield multiple records.
- [ ] `collect`/`count` aggregations avoid miscounting from multi-joins or Cartesian products.
- [ ] Nested list queries bound sizes and sort before aggregating when ordering is contracted.
- [ ] `Record/Value` mappers intentionally handle 0, 1, or many rows.
- [ ] Nulls, missing fields, wrong types, and numeric overflows are handled explicitly.
- [ ] Temporal/timezone and monetary Java types align with storage conventions.
- [ ] Internal graph element IDs are never used as durable business IDs.
- [ ] Java Driver Session/Result lifecycles are respected without returning live cursors out of callbacks.
- [ ] `executeRead`/`executeWrite` callbacks contain no non-idempotent external side effects.
- [ ] SDN entity `@Query` methods return the expected graph shape without blindly saving partial entities.
- [ ] Spring Data projections/DTOs/`Neo4jClient` behavior are verified on the actual project version.
- [ ] Query parameters bind values; dynamic labels/sorts/types use allowlists without arbitrary string concatenation.
- [ ] Responses expose only authorized fields; PII-bearing nodes are not dumped via `RETURN n`.
- [ ] Pagination uses deterministic tie-broken sorting with clear concurrent-update behavior; keyset is not mistaken for a snapshot.
- [ ] Anchor indexes and `EXPLAIN`/`PROFILE` query plans are measured under realistic data.
- [ ] Checked for N+1 queries, supernode fan-out, oversized `collect` lists, JVM heap/GC, and p95/p99.
- [ ] Integration tests cover empty Orders, multi-line Orders, multiple optional branches, cross-tenant edges, nulls, and concurrency.
- [ ] Source of truth and projection lag are tracked when syncing asynchronously with MongoDB/Redis/Cassandra.
- [ ] Logging/metrics/correlation ID policies avoid emitting PII payloads or credentials.
- [ ] Every optimization is validated against **data correctness**, not milliseconds alone.

**Completion criteria:** Given any custom Cypher query called from Java, you should be able to answer **(1)** whether each record represents a node, a relationship, or an aggregate group, **(2)** which projections/aliases form the DTO contract, **(3)** how Strings, numbers, datetimes, nulls, and lists map cleanly, **(4)** why querying multiple relationships can multiply rows or drop empty Orders, and **(5)** how tenant isolation, pagination, performance, and transaction boundaries are maintained. Once demonstrated in code and integration tests, you have a solid foundation for using custom queries, projections, and result mapping safely in Java applications with Neo4j.
