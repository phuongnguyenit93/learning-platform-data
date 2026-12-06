# Querying Customer and Product Relationships with Neo4j

A store wants to answer two questions: "Which customers have purchasing behavior close to Linh's?" and "What else did customers who bought shared products with Linh buy?". If data consists only of independent keyed records, the application must join result sets manually. With Neo4j, customer, order, and product relationships become first-class parts of the model and query.

This lab in module DATA_PERSISTENCE_NON_RELATIONAL_ACCESS uses Neo4j and the Java Driver to build a small purchase graph, query relationships, and return explainable recommendations. The goal is understanding graph modeling, traversal bounds, parameterization, transactions, and failure behavior. MongoDB, Redis, and Cassandra are not needed here; combining multiple stores only fits when distinct requirements justify it.

## 1. Learning Objectives and Business Rules

After this lab, you will be able to:

- Choose nodes, relationships, properties, and identity constraints for purchase data.
- Write Cypher starting from a customer and traversing relationships of explicit direction, type, and depth.
- Score recommendations by distinct supporting customers rather than accidentally counting multiple paths.
- Run parameterized queries from Java, consume results inside transactions, and manage driver lifecycles properly.
- Write an order and its relationships in one transaction; recognize retry and uniqueness limits.
- Inspect query plans, identify high-degree nodes, and distinguish output limits from traversal work limits.

Rules applied throughout this lab:

1. Only orders with `status = 'COMPLETED'` count as purchase evidence.
2. `CONTAINS` relationships store one edge per product in an order; item counts live on `quantity`.
3. A peer customer is considered related if they bought at least one product in common with the target customer within the evaluation window.
4. Recommendations include only active products not previously purchased by the target customer in any completed order.
5. A product's score is the count of distinct related customers who bought it within the evaluation window.

These rules omit line-item returns, fraud, inferred preferences, and revenue weighting. When extending them, update both data semantics and queries; never treat a simple recommendation score as purchase probability.

## 2. Data Model: Order as an Identifiable Node

The graph has three node labels and two relationship types:

```mermaid
flowchart LR
    C["Customer: customerId, displayName"]
    O["Order: orderId, status, createdAt"]
    P["Product: productId, sku, name, active"]
    C -->|"PLACED"| O
    O -->|"CONTAINS: quantity, unitPriceMinor, currency"| P
```

Example path:

```text
(Customer {customerId: "c-linh"})
  -[:PLACED]->
(Order {orderId: "o-001", status: "COMPLETED"})
  -[:CONTAINS {quantity: 1, unitPriceMinor: 1290000, currency: "VND"}]->
(Product {productId: "p-keyboard", sku: "KB-001"})
```

| Element | Meaning | Invariant to preserve |
|---|---|---|
| Customer | Customer by application identity | `customerId` unique and stable |
| Order | Order with its own lifecycle | `orderId` unique; placed by exactly one customer |
| Product | Product in catalog | `productId` and SKU managed separately |
| PLACED | Customer placed the order | Directed from Customer to Order |
| CONTAINS | One product line in an order | Positive `quantity`; at most one edge per (order, product) pair |

Modeling `Order` as a node captures repeat purchases across separate orders, filtering by status and timestamp, and preserving point-in-time prices on order lines. Using only `Customer-[:BOUGHT]->Product` with a counter makes distinguishing individual orders and handling cancellations or refunds difficult.

`unitPriceMinor` is an integer in the smallest unit defined by the currency contract. In this lab's VND data, `1290000` represents 1,290,000 VND; for USD, the smallest unit is typically cents. Never apply a blanket "divide by 100" rule across currencies. Never use binary floating-point numbers for prices needing exact arithmetic.

Relationship direction is a modeling convention. Neo4j can traverse backward from `Product` to `Order`; no reverse duplicate edge is needed solely for query support.

## 3. Environment Setup and Constraints

Use an isolated lab database supporting Cypher and a compatible Neo4j Java Driver. Examples use standard Neo4j 5 and Java 17+ syntax. If using another version line, verify constraint syntax and driver APIs against your version; avoid mixing driver versions outside project dependency policies.

Before loading data, run in Neo4j Browser or your lab Cypher tool:

```cypher
CREATE CONSTRAINT customer_id_unique IF NOT EXISTS
FOR (c:Customer) REQUIRE c.customerId IS UNIQUE;

CREATE CONSTRAINT order_id_unique IF NOT EXISTS
FOR (o:Order) REQUIRE o.orderId IS UNIQUE;

CREATE CONSTRAINT product_id_unique IF NOT EXISTS
FOR (p:Product) REQUIRE p.productId IS UNIQUE;

CREATE CONSTRAINT product_sku_unique IF NOT EXISTS
FOR (p:Product) REQUIRE p.sku IS UNIQUE;
```

Unique constraints protect uniqueness on specified properties and create lookup indexes for entry points. They do not force every node to carry those properties, nor enforce all structural rules in the model table. For example, these constraints do not automatically forbid an `Order` from having two `PLACED` edges from two different customers.

The application must validate required fields and route writes through flows upholding business invariants. If existence or property-type constraints are needed, check support in your deployed version and edition. Never mistake unique constraints for complete foreign-key enforcement.

In operations, deploy constraint changes via migrations and audit existing data. `IF NOT EXISTS` makes re-runs safe by name/definition, yet does not fix existing duplicates or schema mismatches.

## 4. Loading a Dataset with Clear Expected Outcomes

The dataset contains four customers, four products, and five orders. Minh buys a mouse in two separate orders to verify that recommendation scores do not inflate from repeat purchases by the same peer. Hoa's order is `PENDING` and must not count as purchase evidence.

The `MERGE` statements below serve only to initialize a small dataset sequentially by one user in a lab. This is not a concurrency-safe production ingestion design.

### 4.1. Customers and Products

```cypher
UNWIND [
  {id: 'c-linh', name: 'Linh'},
  {id: 'c-minh', name: 'Minh'},
  {id: 'c-an', name: 'An'},
  {id: 'c-hoa', name: 'Hoa'}
] AS row
MERGE (c:Customer {customerId: row.id})
SET c.displayName = row.name;
```

```cypher
UNWIND [
  {id: 'p-keyboard', sku: 'KB-001', name: 'Bàn phím cơ'},
  {id: 'p-mouse', sku: 'MS-001', name: 'Chuột không dây'},
  {id: 'p-headset', sku: 'HS-001', name: 'Tai nghe'},
  {id: 'p-monitor', sku: 'MN-001', name: 'Màn hình'}
] AS row
MERGE (p:Product {productId: row.id})
SET p.sku = row.sku, p.name = row.name, p.active = true;
```

### 4.2. Orders and Line Items

```cypher
UNWIND [
  {id: 'o-001', customer: 'c-linh', status: 'COMPLETED',
   at: '2026-11-20T08:00:00Z',
   lines: [{product: 'p-keyboard', quantity: 1, price: 1290000}]},
  {id: 'o-002', customer: 'c-minh', status: 'COMPLETED',
   at: '2026-11-21T08:00:00Z',
   lines: [{product: 'p-keyboard', quantity: 1, price: 1290000},
           {product: 'p-mouse', quantity: 1, price: 450000}]},
  {id: 'o-003', customer: 'c-an', status: 'COMPLETED',
   at: '2026-11-22T08:00:00Z',
   lines: [{product: 'p-keyboard', quantity: 1, price: 1290000},
           {product: 'p-mouse', quantity: 2, price: 450000},
           {product: 'p-headset', quantity: 1, price: 890000}]},
  {id: 'o-004', customer: 'c-hoa', status: 'PENDING',
   at: '2026-11-23T08:00:00Z',
   lines: [{product: 'p-keyboard', quantity: 1, price: 1290000},
           {product: 'p-monitor', quantity: 1, price: 3500000}]},
  {id: 'o-005', customer: 'c-minh', status: 'COMPLETED',
   at: '2026-11-24T08:00:00Z',
   lines: [{product: 'p-mouse', quantity: 1, price: 450000}]}
] AS row
MATCH (c:Customer {customerId: row.customer})
MERGE (o:Order {orderId: row.id})
SET o.status = row.status, o.createdAt = datetime(row.at)
MERGE (c)-[:PLACED]->(o)
WITH o, row
UNWIND row.lines AS line
MATCH (p:Product {productId: line.product})
MERGE (o)-[r:CONTAINS]->(p)
SET r.quantity = line.quantity,
    r.unitPriceMinor = line.price,
    r.currency = 'VND';
```

These seed `MERGE`s do not remove old relationships if you edit the arrays and re-run. To preserve reference results, use a clean lab database with the exact dataset or a controlled reset script. Never run broad deletes on shared databases.

## 5. Starting with a Single-Customer Query

Set parameters as supported by your Cypher tool:

```text
customerId = "c-linh"
since = "2026-01-01T00:00:00Z"
limit = 10
```

Query purchase history:

```cypher
MATCH (c:Customer {customerId: $customerId})
      -[:PLACED]->(o:Order)-[line:CONTAINS]->(p:Product)
WHERE o.status = 'COMPLETED'
RETURN o.orderId AS orderId,
       o.createdAt AS purchasedAt,
       p.productId AS productId,
       p.name AS productName,
       line.quantity AS quantity,
       line.unitPriceMinor AS unitPriceMinor,
       line.currency AS currency
ORDER BY purchasedAt DESC, orderId ASC, productId ASC;
```

For `c-linh`, results show one keyboard line in `o-001`. The query anchors on constrained `customerId`, then traverses specified edges. When an order has multiple lines, each line becomes a separate result row: "one result row" does not necessarily mean "one order".

Never expose internal Neo4j node IDs as business keys in REST APIs or integration messages. Application-managed `customerId`, `orderId`, and `productId` stay stable across data re-imports, environment moves, and storage changes.

## 6. Finding Customers with Shared Purchases

```cypher
MATCH (me:Customer {customerId: $customerId})
      -[:PLACED]->(mine:Order)-[:CONTAINS]->(product:Product)
WHERE mine.status = 'COMPLETED'
  AND mine.createdAt >= datetime($since)
WITH DISTINCT me, product
MATCH (product)<-[:CONTAINS]-(theirs:Order)<-[:PLACED]-(peer:Customer)
WHERE theirs.status = 'COMPLETED'
  AND theirs.createdAt >= datetime($since)
  AND peer <> me
RETURN peer.customerId AS customerId,
       peer.displayName AS displayName,
       count(DISTINCT product) AS sharedProducts
ORDER BY sharedProducts DESC, customerId ASC
LIMIT $limit;
```

Linh connects with An and Minh; each shares one product (the keyboard). Hoa is excluded because Hoa's order is incomplete. On tied scores, `customerId` breaks ties deterministically.

`WITH DISTINCT me, product` collapses repeat purchases by the target customer before expanding outward. `count(DISTINCT product)` counts distinct shared products; `count(*)` would count duplicate paths from repeat orders and distort the meaning of "shared products".

This score is not normalized by purchase history size. A heavy buyer shares products with many people. If Jaccard-style similarity is needed, compute each user's product set and denominator; never relabel `sharedProducts` as "90% similarity" without actually computing such a metric.

## 7. Recommending Products from Related Customers

The next query runs in three stages: gather seed products, gather related peer customers, and gather their candidate products.

```cypher
MATCH (me:Customer {customerId: $customerId})
      -[:PLACED]->(myOrder:Order)-[:CONTAINS]->(seed:Product)
WHERE myOrder.status = 'COMPLETED'
  AND myOrder.createdAt >= datetime($since)
WITH me, collect(DISTINCT seed) AS seeds
UNWIND seeds AS seed
MATCH (seed)<-[:CONTAINS]-(peerOrder:Order)<-[:PLACED]-(peer:Customer)
WHERE peer <> me
  AND peerOrder.status = 'COMPLETED'
  AND peerOrder.createdAt >= datetime($since)
WITH me, collect(DISTINCT peer) AS peers
UNWIND peers AS peer
MATCH (peer)-[:PLACED]->(otherOrder:Order)-[:CONTAINS]->(candidate:Product)
WHERE otherOrder.status = 'COMPLETED'
  AND otherOrder.createdAt >= datetime($since)
  AND candidate.active = true
  AND NOT EXISTS {
    MATCH (me)-[:PLACED]->(pastOrder:Order)-[:CONTAINS]->(candidate)
    WHERE pastOrder.status = 'COMPLETED'
  }
RETURN candidate.productId AS productId,
       candidate.name AS name,
       count(DISTINCT peer) AS supportingCustomers
ORDER BY supportingCustomers DESC, productId ASC
LIMIT $limit;
```

With `customerId = 'c-linh'`, `since = '2026-01-01T00:00:00Z'`, and `limit = 10`, expected output:

| productId | name | supportingCustomers |
|---|---|---:|
| p-mouse | Chuột không dây | 2 |
| p-headset | Tai nghe | 1 |

Both Minh and An bought the mouse. Minh bought it in two orders yet contributes only one vote. An bought the headset, giving it one vote. The keyboard is excluded because Linh already bought it; the monitor is absent because Hoa's order is incomplete.

Notice the two distinct time windows:

- Seeds, peers, and candidate purchases are scoped to the window starting at `$since`.
- `NOT EXISTS` inspects all completed order history to exclude previously bought items even before `$since`.

This is an intentional business choice. If you only want to avoid repeat purchases within 90 days, add the time filter inside the subquery. Conversely, do not blindly copy the same date predicate everywhere assuming recommendation semantics stay unchanged.

`collect(DISTINCT peer)` avoids re-expanding the same peer across multiple shared products. `count(DISTINCT peer)` keeps scoring accurate when a peer buys the same candidate across multiple orders. `DISTINCT` at both positions solves two distinct stages of the data flow.

## 8. Calling Queries from Java with the Official Driver

Add `org.neo4j.driver:neo4j-java-driver` with a concrete version compatible with your server and JDK. When a framework manages dependencies, defer to it rather than forcing mismatched driver versions. This lab uses the synchronous driver API suited to standard request-per-thread Java services.

### 8.1. Connection Lifecycle

```java
import org.neo4j.driver.AuthTokens;
import org.neo4j.driver.Driver;
import org.neo4j.driver.GraphDatabase;

public class GraphExample {
    public static void main(String[] args) {
        String uri = requiredEnv("NEO4J_URI");
        String username = requiredEnv("NEO4J_USERNAME");
        String password = requiredEnv("NEO4J_PASSWORD");
        String database = requiredEnv("NEO4J_DATABASE");

        try (Driver driver = GraphDatabase.driver(
                uri, AuthTokens.basic(username, password))) {
            driver.verifyConnectivity();
            CustomerProductGraph graph =
                new CustomerProductGraph(driver, database);
            var recommendations = graph.recommend(
                "c-linh",
                java.time.Instant.parse("2026-01-01T00:00:00Z"),
                10
            );
            recommendations.forEach(System.out::println);
        }
    }

    private static String requiredEnv(String name) {
        String value = System.getenv(name);
        if (value == null || value.isBlank()) {
            throw new IllegalStateException("Missing environment: " + name);
        }
        return value;
    }
}
```

Local dev URIs look like `neo4j://localhost:7687`. For remote deployments, use the environment-provided URI and TLS config, such as `neo4j+s://` with trusted certificates. Never disable certificate verification to bypass a connection configuration issue.

`main` closes the driver when the program exits. In long-lived services, share one `Driver` instance and close it on shutdown. `Driver` manages the connection pool and is thread-safe. `Session` and transactions must never be shared arbitrarily across concurrent requests or threads.

`verifyConnectivity` catches connection or auth failures early here; it does not guarantee all future requests stay connected. In production services, decide whether startup should hard-depend on the database based on availability goals.

### 8.2. DTO and Query Class

```java
public record Recommendation(
    String productId, String name, long supportingCustomers
) {}
```

```java
import java.time.Duration;
import java.time.Instant;
import java.util.List;
import org.neo4j.driver.Driver;
import org.neo4j.driver.Result;
import org.neo4j.driver.Session;
import org.neo4j.driver.SessionConfig;
import org.neo4j.driver.TransactionConfig;
import static org.neo4j.driver.Values.parameters;

public final class CustomerProductGraph {
    private final Driver driver;
    private final String database;

    private static final String RECOMMEND = """
        MATCH (me:Customer {customerId: $customerId})
              -[:PLACED]->(myOrder:Order)-[:CONTAINS]->(seed:Product)
        WHERE myOrder.status = 'COMPLETED'
          AND myOrder.createdAt >= datetime($since)
        WITH me, collect(DISTINCT seed) AS seeds
        UNWIND seeds AS seed
        MATCH (seed)<-[:CONTAINS]-(peerOrder:Order)<-[:PLACED]-(peer:Customer)
        WHERE peer <> me
          AND peerOrder.status = 'COMPLETED'
          AND peerOrder.createdAt >= datetime($since)
        WITH me, collect(DISTINCT peer) AS peers
        UNWIND peers AS peer
        MATCH (peer)-[:PLACED]->(otherOrder:Order)-[:CONTAINS]->(candidate:Product)
        WHERE otherOrder.status = 'COMPLETED'
          AND otherOrder.createdAt >= datetime($since)
          AND candidate.active = true
          AND NOT EXISTS {
            MATCH (me)-[:PLACED]->(pastOrder:Order)-[:CONTAINS]->(candidate)
            WHERE pastOrder.status = 'COMPLETED'
          }
        RETURN candidate.productId AS productId,
               candidate.name AS name,
               count(DISTINCT peer) AS supportingCustomers
        ORDER BY supportingCustomers DESC, productId ASC
        LIMIT $limit
        """;

    public CustomerProductGraph(Driver driver, String database) {
        this.driver = driver;
        this.database = database;
    }

    public List<Recommendation> recommend(
            String customerId, Instant since, int limit) {
        if (customerId == null
                || !customerId.matches("[A-Za-z0-9_-]{1,64}")
                || since == null || limit < 1 || limit > 100) {
            throw new IllegalArgumentException("INVALID_RECOMMENDATION_REQUEST");
        }

        SessionConfig sessionConfig = SessionConfig.builder()
            .withDatabase(database)
            .build();
        TransactionConfig transactionConfig = TransactionConfig.builder()
            .withTimeout(Duration.ofSeconds(3))
            .build();

        try (Session session = driver.session(sessionConfig)) {
            return session.executeRead(tx -> {
                Result result = tx.run(RECOMMEND, parameters(
                    "customerId", customerId,
                    "since", since.toString(),
                    "limit", limit
                ));
                return result.list(row -> new Recommendation(
                    row.get("productId").asString(),
                    row.get("name").asString(),
                    row.get("supportingCustomers").asLong()
                ));
            }, transactionConfig);
        }
    }
}
```

`customerId`, `since`, and `limit` are passed via parameters. Never concatenate Cypher strings from user input. Beyond injection risks, ad-hoc concatenation breaks observability and query-plan caching. Labels and relationship types here are fixed schema elements; if dynamic query shapes are needed, select among app-controlled templates rather than accepting arbitrary Cypher fragments from clients.

`executeRead` declares read intent and enables appropriate cluster routing when URI, driver, and cluster support it. It does not replace database user authorization. Transaction timeouts also do not replace connection acquisition timeouts, pool wait limits, or overall HTTP deadlines; all budgets must be configured together in real services.

`Result` is mapped to DTOs inside the callback. Never return `Result`, lazy streams, or transaction-bound objects outside to read after the session closes. For large purchase histories, avoid unbounded `list()`: design pagination or streaming with explicit resource lifecycles.

In this version of `recommend`, an empty list could mean the customer does not exist, has no purchases, or has no candidates. If the API must distinguish 404 from "no recommendations yet", check `Customer` existence inside the same read flow and design separate responses. Connection failures must still surface as service errors, never empty lists.

## 9. Writing an Order in One Transaction

A graph is only useful if relationships reflect accurate data. Never create an `Order` and let line items fail in a subsequent request. This example treats completed orders as ingested once from an authoritative order source using a stable `orderId`.

Structured input:

```java
import java.time.Instant;
import java.util.List;

public record OrderCommand(
    String orderId, String customerId, Instant createdAt, List<OrderLine> lines
) {}
```

```java
public record OrderLine(
    String productId, long quantity, long unitPriceMinor, String currency
) {}
```

Cypher used in the write operation:

```cypher
MATCH (customer:Customer {customerId: $customerId})
UNWIND $lines AS line
MATCH (product:Product {productId: line.productId})
WITH customer, collect({
  product: product,
  quantity: line.quantity,
  unitPriceMinor: line.unitPriceMinor,
  currency: line.currency
}) AS matched
WHERE size(matched) = size($lines)
CREATE (order:Order {
  orderId: $orderId,
  status: 'COMPLETED',
  createdAt: datetime($createdAt)
})
CREATE (customer)-[:PLACED]->(order)
WITH order, matched
UNWIND matched AS line
WITH order, line, line.product AS product
CREATE (order)-[contains:CONTAINS]->(product)
SET contains.quantity = line.quantity,
    contains.unitPriceMinor = line.unitPriceMinor,
    contains.currency = line.currency
RETURN order.orderId AS orderId, count(contains) AS lineCount;
```

Before starting the transaction, the application must verify:

- `orderId`, `customerId`, and `productId` are valid, non-empty, and match identifier rules.
- `createdAt` is present; timestamps come from the verified source event.
- Line count is between 1 and 100 in this lab contract.
- Each `productId` appears at most once; duplicate product lines must be merged by clear rules or rejected.
- `quantity` is positive, `unitPriceMinor` is non-negative, and `currency` is in the supported list.
- Capture an immutable copy of inputs before entering a potentially retried callback.

`MATCH` matches only existing `Customer` and `Product` nodes. `size(matched) = size($lines)` rejects missing products before creating the order. This check relies on non-duplicate product lines in the input and unique constraints on `productId`; never omit those preconditions assuming counting alone suffices.

`CREATE` for `Order` combined with the unique constraint on `orderId` ensures a given order ID is created at most once. All nodes and relationships of the order live in one transaction. If any step fails, the transaction rolls back instead of leaving partial lines.

A Java method invoking this query looks like the following. `WRITE_ORDER` is the exact Cypher string above declared as a Java text block; the method lives in a class injected with `Driver` and `database`:

```java
public String createCompletedOrder(OrderCommand command) {
    // validateOrder must enforce all input rules listed above.
    validateOrder(command);

    var lines = command.lines().stream()
        .map(line -> java.util.Map.<String, Object>of(
            "productId", line.productId(),
            "quantity", line.quantity(),
            "unitPriceMinor", line.unitPriceMinor(),
            "currency", line.currency()
        ))
        .toList();

    var params = parameters(
        "orderId", command.orderId(),
        "customerId", command.customerId(),
        "createdAt", command.createdAt().toString(),
        "lines", lines
    );

    try (Session session = driver.session(
            SessionConfig.forDatabase(database))) {
        return session.executeWrite(tx -> {
            Result result = tx.run(WRITE_ORDER, params);
            if (!result.hasNext()) {
                throw new IllegalArgumentException(
                    "UNKNOWN_CUSTOMER_OR_PRODUCT");
            }
            var row = result.single();
            if (row.get("lineCount").asLong() != lines.size()) {
                throw new IllegalStateException("INCOMPLETE_ORDER");
            }
            return row.get("orderId").asString();
        });
    }
}
```

`validateOrder` enforces the business validation listed earlier; the snippet above focuses on transaction boundaries and parameter binding. Prepare DTOs, parameter maps, and reference data before entering the callback. If calling external auth or lookup services, never hold a database transaction open waiting on external calls.

`executeWrite` can re-execute the callback when the driver catches a retryable error. Keep the callback strictly inside Neo4j. Never send emails, charge cards, publish messages, or increment external counters inside the callback, as those effects do not roll back with the transaction and can execute repeatedly.

`orderId` must be generated or received from the source before entering the callback. Generating a new business ID per retry destroys reconciliation for the same command. If events must be published after writes, design an outbox or suitable delivery mechanism rather than treating Neo4j commit and message send as one transaction.

### 9.1. Completing Validation for the Write Operation

To provide minimal validation for the method above, add these helpers to the same class. This lab contract supports VND and USD; extending the currency list must include unit rules.

```java
private static void validateOrder(OrderCommand command) {
    if (command == null
            || !validId(command.orderId())
            || !validId(command.customerId())
            || command.createdAt() == null
            || command.lines() == null
            || command.lines().isEmpty()
            || command.lines().size() > 100) {
        throw new IllegalArgumentException("INVALID_ORDER");
    }

    var seen = new java.util.HashSet<String>();
    for (OrderLine line : command.lines()) {
        if (line == null
                || !validId(line.productId())
                || line.quantity() <= 0
                || line.unitPriceMinor() < 0
                || !("VND".equals(line.currency())
                     || "USD".equals(line.currency()))) {
            throw new IllegalArgumentException("INVALID_ORDER_LINE");
        }
        if (!seen.add(line.productId())) {
            throw new IllegalArgumentException("DUPLICATE_PRODUCT_LINE");
        }
    }
}

private static boolean validId(String value) {
    return value != null && value.matches("[A-Za-z0-9_-]{1,64}");
}
```

Freeze the command's `lines` list upon entering the service layer, e.g., using `List.copyOf` after validation. Never let another thread mutate the list between validation and parameter assembly. Parameter maps built in the example are immutable and constructed before the transaction callback.

## 10. Uniqueness, Retries, and Observable Errors

`CREATE` with unique `orderId` prevents two transactions from creating two `Order` nodes with the same ID. Resending the same order raises an identity conflict; the current example does not automatically return an equivalent success response. This is the difference between "not creating duplicate records" and an API with a complete idempotency contract.

To handle redelivered source events:

1. Preserve the source `orderId` or event ID instead of minting a new ID on each receipt.
2. If the order already exists, compare customer, timestamp, and full line items against the original command.
3. Return the stored result when payloads match; raise a conflict when the same ID carries different content.
4. If comparing via content hash, compute the hash server-side from a canonical representation including line order and explicit currency rules.
5. Mark an event processed only via a mechanism recoverable across network drops or process crashes.

Do not swap `CREATE` for `MERGE` across all properties assuming every problem vanishes. For example, `MERGE` on `Order` matching both `orderId` and `status` fails to match an existing node with that ID in a different status, triggering a constraint error. Nor assume `MERGE` on relationships plus node unique constraints automatically preserves relationship uniqueness under concurrent writes.

This lab's completed-order write flow creates once and never mutates existing orders. If the system receives status transitions like `PENDING` to `COMPLETED` or `CANCELLED`, build an update flow enforcing event ordering and versioning. Recommendations stay accurate only when the graph reflects the authoritative source per that contract.

| Error or situation | Application handling |
|---|---|
| Invalid input or duplicate products in one order | Reject before opening transaction |
| Missing referenced Customer or Product | Report referential error; never write partial order |
| Unique constraint violation on orderId | Determine whether it is a replay of the same command or content conflict |
| Authentication or permission failure | Fix config or grants; retrying invalid credentials will not help |
| Retryable transient error | Let managed transaction retry within configured budget |
| Disconnect or timeout around commit | Treat as "may have committed with lost reply"; reconcile by business key before retrying |
| Query returns empty list | Distinguish missing recommendation evidence from infrastructure errors |

Never catch all driver errors and return an empty list. A recommendation endpoint may use a fallback like popular products, provided responses and observability clearly indicate fallback data was used. Never turn a database outage into the business claim "customer has no connections".

Log error codes, query names, durations, returned row counts, and request trace IDs. Never log passwords, credentialed URIs, or full personal data. On timeouts, distinguish connection acquisition, transaction execution, and overall request deadlines to pinpoint bottlenecks accurately.

## 11. Using EXPLAIN and PROFILE to Understand Cost

With parameters bound, prepend `EXPLAIN` to inspect the query plan without running the query. Then, against your lab dataset or controlled test data, use `PROFILE` to execute the query and inspect row counts and db hits per operator.

```cypher
EXPLAIN
MATCH (c:Customer {customerId: $customerId})
      -[:PLACED]->(o:Order)-[:CONTAINS]->(p:Product)
WHERE o.status = 'COMPLETED'
RETURN p.productId AS productId;
```

Replace `EXPLAIN` with `PROFILE` for the read query above to observe execution. `PROFILE` actually runs the query; never run it casually on write queries or production databases just to inspect a plan.

What to look for:

- Does the entry point use the `customerId` constraint lookup or scan all `Customer` nodes?
- How many rows appear after each relationship expansion step?
- How many rows enter `DISTINCT`, aggregations, and sorts?
- Do db hits and memory usage spike on popular products?
- Do planner row estimates diverge sharply from actual rows on representative data?

Specific operator names vary by runtime and version. Understand the roles of index lookups, expansions, filters, aggregations, and sorts rather than memorizing one snapshot.

### LIMIT Does Not Bound All Traversal Work

`LIMIT 10` at the end of a query only caps returned products after scoring and sorting. Prior to that, the engine may traverse many orders and customers. Both `collect(DISTINCT ...)` stages also consume memory for seed and peer sets.

A blockbuster product can link to millions of orders. Expanding from that product to all buyers can be expensive even when returning 10 results. Time windows narrow evidence, yet if the engine traverses edges before filtering dates, it still walks many old relationships.

Cost-reduction tradeoffs must explicitly state semantic impacts:

| Technique | Tradeoff or check needed |
|---|---|
| Restrict seed history by time window | May ignore older preferences; may not eliminate all edge traversals |
| Pick a few most recent seeds | Alters evidence set and can shift rankings |
| Exclude ultra-popular products from seeds | Cuts cost and popularity bias but drops part of the graph |
| Cap or sample peers | Scores become approximate; needs deterministic rules |
| Precompute recommendations via schedule or events | Increases staleness and update complexity |
| Enforce timeouts and input budgets | Caps serving cost; needs timeout fallback strategy |

Never insert arbitrary `LIMIT`s mid-query and keep documenting `supportingCustomers` as an exact count across the full dataset. When pruning evidence, update documentation and score explanations to match.

An index on `Order.createdAt` does not automatically replace traversing from `Customer` via `PLACED`. Planners pick plans from query shape and statistics. Add extra indexes only when queries and plans justify them; each index adds write cost.

## 12. Read Consistency and Scaling Limits

### Read-Your-Writes in a Cluster

`executeWrite` and `executeRead` give the driver routing intent, yet a read in a separate session does not automatically share causal context with an earlier write. In a cluster, read replicas may lag behind recent commits.

Neo4j supports bookmarks to carry transaction causal progress across related units of work. When business rules require "after placing an order, the next request immediately sees the new edges", manage bookmarks or a bookmark manager per your driver and workflow. Never use fixed `sleep` delays as a consistency guarantee.

A write response can return data already known from the committed transaction to avoid an extra read. For recommendations, define acceptable staleness; graphs updated asynchronously from an external order source already carry pipeline lag on top of replica lag.

### Transactions Do Not Span External Systems

Transactions here keep `Order` and relationship creation atomic inside one database. They do not span payment APIs, message brokers, or other databases. If the authoritative order source lives elsewhere, design event delivery and reconciliation; never treat the graph as instantaneously consistent simply because the Cypher write is atomic.

Multiple paginated HTTP requests or separate queries also do not create a fixed snapshot of a changing graph. Rankings can shift as new orders arrive or products deactivate. When reproducible reports are required, pin data snapshots and algorithm versions instead of calling live recommendations at arbitrary times.

### Graph Size and Scaling

Graphs express relationships cleanly and spare applications from manual multi-step network joins, yet do not erase combinatorial fan-out costs. As traffic grows, measure query latency, traversed relationships, memory, timeout rates, and write load separately.

Never assume adding nodes to a cluster splits a graph into smaller pieces to speed up a single traversal. Fault tolerance, read scaling, database distribution, and data sharding are distinct concerns depending on deployment architecture. Before choosing topology, identify which data must stay co-located and which paths run frequently.

If the real workload only looks up customers by ID or reads intact order documents, a graph model may not pay for itself. This lab chooses Neo4j because the central questions walk multi-hop relationships and require explainable paths.

## 13. Relationship-Aware Access Control

Knowing a `customerId` does not grant permission to view that customer's purchase history or recommendations derived from their data. The API layer must authenticate callers and authorize access before invoking the query layer.

In multi-tenant systems, filtering tenant only on the starting `Customer` can still allow traversals across shared `Product` nodes into customers of other tenants. Design identities, data boundaries, and every expansion step around tenant policies; never let recommendation results or scores leak purchase connections across forbidden boundaries.

Display names in the sample dataset are illustrative. In production, return minimal explainable phrasing—such as "chosen by customers with shared purchases"—rather than exposing peer identities and purchase histories to end users.

## 14. Result Verification Exercises

Run on the exact lab dataset, recording results before each mutation.

1. **Baseline queries:** run `c-linh` purchase history, then peer query. Result shows one purchased product and two peers: An and Minh.
2. **Ranking:** run recommendations with initial `since`. Mouse scores 2; headset scores 1.
3. **Anti-double-counting:** observe Minh has two orders containing the mouse. Mouse score stays 2 because only two distinct supporting customers exist.
4. **Order status:** flip `o-004` to `COMPLETED` in the lab DB. Hoa becomes a peer and monitor appears with score 1. Revert `o-004` to `PENDING` so subsequent steps use original data.
5. **Deactivated product:** set `p-headset.active = false`. Headset disappears from recommendations. Restore `true` after checking.
6. **Time window:** set `since` after all orders in the dataset. Recommendation list is empty; verify this differs from connection failure.
7. **Exclude already-purchased items:** insert a completed order for Linh containing the mouse using a new `orderId` through the write flow. Mouse is no longer a candidate. Results change not only in scores but by purchase-history exclusion rules.
8. **Transaction and references:** submit a new order referencing a non-existent `productId`. Expect no new `Order` and no partial line items.
9. **Order identity:** resend an existing `orderId`. Expect unique conflict; if idempotency is added, verify payload comparison rather than ignoring all errors.
10. **Query plans:** run `EXPLAIN` then `PROFILE` with representative test data. Explain the entry point and where row counts expand sharply.
11. **Infrastructure failure:** in your isolated lab environment, drop connectivity and observe errors. The API must never return an empty list masquerading as a successful query.

After adding orders, data diverges from the initial seed. Never keep comparing outputs against the original ranking table without accounting for those additions. To start fresh, run your controlled lab database reset procedure.

## 15. Decisions You Must Be Able to Explain

| Question | Basis for answer |
|---|---|
| Why is Order a node? | Captures identity per purchase, status, timestamp, and order lines |
| Why do prices live on CONTAINS? | They represent point-in-time prices for a specific order line |
| Why define identity constraints? | Enforces uniqueness and provides indexed lookup entry points |
| Why are node constraints insufficient for all invariants? | Cardinality and relationship structure must still be enforced by write flows |
| Why count DISTINCT peers? | Scores represent distinct people, not path counts |
| Why does purchase exclusion use a different time window than peer search? | The two predicates express distinct business rules |
| Why must Result be consumed inside callbacks? | Results depend on transaction and session lifecycles |
| Why avoid sending messages inside retried callbacks? | External side effects do not roll back and may execute multiple times |
| Why is trailing LIMIT insufficient to cap cost? | Traversals, aggregations, and sorts may execute prior to LIMIT |
| Why use bookmarks for read-after-write? | Reading sessions need causal progress metadata across cluster nodes |

The lab outcome is a recommendation pipeline whose scoring is traceable: from customer, across completed orders and shared products, to peers and candidate products. Solution quality depends jointly on the data model, score semantics, write contracts, and traversal bounds; a Cypher query returning rows alone does not prove correctness or scalability on large datasets.