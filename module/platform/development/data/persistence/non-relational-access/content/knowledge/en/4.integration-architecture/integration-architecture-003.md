# Capability-Oriented Repositories Instead of Forcing All Stores into One CRUD Interface

## 1. The Problem: One CRUD Interface Cannot Express Business Capabilities

In Java applications, methods like `save()`, `findById()`, `findAll()`, and `deleteById()` are often a convenient starting point for building a data-access layer. However, when an application reads and writes across **MongoDB, Redis, Cassandra, and Neo4j**, creating a `GenericRepository<T, ID>` and forcing every store to implement it identically easily hides their distinct capabilities and constraints.

For instance, a retail system has the following requirements:

- View the **20 most recent orders for a customer**, paginated by time.
- **Reserve inventory if enough stock remains**, even when multiple requests arrive concurrently.
- Read a **temporary shopping cart** by customer key and expiration time.
- Find **connection paths** among accounts, devices, and payment methods.
- Record **events by partition key**, at high throughput and ordered by time.

If everything is represented only by `findAll()` or `save(entity)`, critical constraints disappear from the contract: which index is required, which partition is hit, how conditional updates work, how far transactions reach, whether data may be stale, and which operations can be safely retried.

**Principle of this lesson:** design repositories/ports around **the business capabilities to be delivered**; each store's adapter is responsible for translating that capability into queries, keys, and transactions suited to its technology.

This lesson belongs to the **Integration Architecture** chapter of the **DATA_PERSISTENCE_NON_RELATIONAL_ACCESS** module. Its goal is to help you organize Java code accessing document, key-value, wide-column, and graph stores according to business requirements, while clearly seeing trade-offs in indexing, consistency, transactions, scaling, and error handling.

After this lesson, you will be able to design clear data-access contracts, scope repositories properly, implement adapters for different stores, and test them against the same observable behavior.

## 2. Why Does Forcing Every Store into One Generic CRUD Cause Problems?

Consider a seemingly convenient interface:

```java
interface GenericRepository<T, ID> {
    T save(T entity);
    java.util.Optional<T> findById(ID id);
    java.util.List<T> findAll();
    void deleteById(ID id);
}
```

Questions arise immediately in real-world usage:

| Hidden capability | Problem when only CRUD exists |
| --- | --- |
| Query by partition key | `findAll()` might require scanning across many Cassandra partitions |
| Filtering, sorting, pagination | `findById()` cannot describe querying history by customer and time |
| Conditional writes | `save()` cannot express “decrement stock only if enough remains” |
| TTL and expiration | `deleteById()` does not represent the auto-expiring lifecycle of a Redis cart |
| Path traversal | `findAll()` does not express “find related nodes within at most 3 hops” in Neo4j |
| Data freshness | `findById()` does not tell whether reads may come from a cache or lagging replica |
| Transactions and retries | `save()` does not clarify atomic boundaries, duplicates, or post-commit timeouts |

The problem does not lie in CRUD itself. When a business need genuinely only creates, retrieves, modifies, and deletes an entity by key, CRUD can suffice. The problem arises when **the interface promises a broader operation model than the underlying store is designed and verified to support**.

For example, an unbounded `findAll()` may work in a demo with 100 objects but cause out-of-memory reads when data grows to millions of records. Likewise, a `save()` API returning the persisted object does not implicitly confirm that all dependent records were committed consistently.

### 2.1. Two Different Purposes Often Get Mixed Together

Separate:

1. **Business model:** what actions do users need to perform, and what invariants must the system protect?
2. **Storage mechanics:** how does MongoDB use documents/indexes, how does Redis store keys/TTLs, how does Cassandra partition by query, and how does Neo4j traverse relationships with Cypher?

A repository/port is a way to draw **a boundary between those two purposes**. The business model can be expressed via Java interfaces; adapters handle driver details, queries, data mapping, and technology-specific error handling.

However, abstraction must be honest. If the business requires a graph traversal or tolerates stale reads for a period, the contract must reflect that. Do not try to erase essential properties of a data source just to reuse the same interface.

## 3. Going from Use Cases to Repository Contracts

A simple design method:

1. **Write down the business action:** “customer views order history,” “reserve two in-stock items,” “find accounts sharing a device.”
2. **List inputs and outputs:** identifier keys, filters, ordering, limits, result shape.
3. **Identify invariants:** what must remain true after the operation succeeds, even under concurrency?
4. **Determine guarantees:** write acknowledgment point, read freshness, atomicity scope, durability across failures.
5. **Specify errors:** not found, conflict, timeout, transient rejection, unknown write outcome.
6. **Choose method names and signatures** that reflect the business operation; only then design the adapter.

An illustrative mapping table:

| Use case | Appropriate contract | Guarantees required |
| --- | --- | --- |
| Customer views latest orders | `OrderHistoryQuery.latestFor(customerId, cursor, limit)` | Only that customer's orders; stable order and pagination |
| Check and reserve inventory | `InventoryReservation.tryReserve(sku, qty, requestId)` | Never over-reserve; no duplicate side effects |
| Load active cart | `ActiveCartStore.load(customerId)` | May be empty due to expiration; clear durability policy |
| Find risk relationships | `AccountConnectionFinder.pathsFrom(accountId, maxDepth, limit)` | Bounded traversal, relationship filtering, and authorization |
| View device history | `DeviceEventHistory.recent(deviceId, before, limit)` | Query exact partition/bucket and ordering |

**Method names are part of the design.** `tryReserve` hints at controlled failure; `latestFor` conveys ordering; `pathsFrom` expresses relationship traversal. This business information is lost if every action is called `save` or `findAll`.

## 4. Distinguishing Business Ports from Storage Adapters

A ports-and-adapters layout may look like this:

```mermaid
flowchart TB
    API[REST API / Handler] --> UC[Application use cases]
    UC --> H[OrderHistoryQuery]
    UC --> R[InventoryReservation]
    UC --> C[ActiveCartStore]
    UC --> G[AccountConnectionFinder]
    H --> M[MongoDB adapter]
    H --> S[SQL adapter if appropriate]
    R --> I[Inventory-guarding adapter]
    C --> K[Redis adapter]
    G --> N[Neo4j adapter]
    M --> MD[(Document store)]
    S --> RD[(Relational store)]
    I --> AD[(Authoritative inventory source)]
    K --> KV[(Key-value store)]
    N --> GD[(Graph store)]
```

Interfaces sit near the application or domain layer depending on design conventions. That layer dictates **what needs to be done**. Adapters are implementation details depending on drivers and infrastructure; the business layer does not need to import `MongoCollection`, `RedisTemplate`, `CqlSession`, or Neo4j's `Driver`.

For example, the same `OrderHistoryQuery` contract might have two adapters, one using MongoDB and one using SQL. That **does not mean** every kind of store is suited to fulfill the contract: an adapter should only be used when there is a correct, efficient, and verifiable way to implement it.

Benefits of this boundary include:

- Changing storage technology as requirements evolve with limited impact on use cases.
- Testing business rules without starting every database.
- Writing shared *contract tests* for adapters that promise the same behavior.
- Allowing a system to combine multiple storage capabilities with clearly explained responsibilities and data freshness.

Boundaries do not exempt the business model from understanding operational limits: for instance, an unbounded API remains a poor design even if hidden behind a clean interface.

## 5. Java Example: Interfaces Driven by Business Semantics

Suppose an order management application has simple models:

```java
import java.time.Instant;
import java.util.List;
import java.util.Objects;

record CustomerId(String value) {
    CustomerId {
        Objects.requireNonNull(value, "customerId");
        if (value.isBlank()) throw new IllegalArgumentException("blank customerId");
    }
}

record OrderId(String value) {}

record OrderSummary(
    OrderId id,
    Instant createdAt,
    String status,
    long totalAmountMinorUnits
) {}

record OrderPage(
    List<OrderSummary> items,
    String nextCursor
) {
    OrderPage {
        items = List.copyOf(items);
    }
}

interface OrderHistoryQuery {
    // Contract: customer's orders only, newest first, up to 'limit'.
    // cursor is a system-issued token, not client-supplied SQL/CQL/Cypher.
    OrderPage latestFor(CustomerId customerId, String cursor, int limit);
}
```

Here, `OrderPage` and `OrderSummary` represent **the data the screen needs**, not copies of a MongoDB document or Cassandra row. `nextCursor` is issued by the system and must be validated/generated under consistent rules. Enforce upper bounds on `limit` via application configuration (e.g., 1–100) and verify read permissions before calling the repository.

For reserving inventory, do not use `save(Inventory)` because a caller might read a stale value and overwrite concurrent updates:

```java
record ReservationId(String value) {}

record ReservationResult(
    ReservationId reservationId,
    boolean accepted,
    String reason
) {}

interface InventoryReservation {
    // Repeated processing of the same requestId must yield a consistent outcome.
    // accepted=true only when stock is reserved according to business invariants.
    ReservationResult tryReserve(
        String sku,
        int quantity,
        String requestId
    );
}
```

The contract should be further documented: `quantity` must be positive, `requestId` is mandatory and unique within its defined scope, whether a successful write is durable as promised, and how the client can query the outcome using `requestId` after a timeout.

**Java signatures alone do not enforce these properties.** The adapter must implement them properly using conditional updates, unique constraints, or appropriate transactions; concurrency and retry testing are mandatory.

### 5.1. Separating Commands and Queries When Needs Differ

Reading order history and placing a new order have very different constraints. Instead of one large interface with all methods, split them:

```java
record PlaceOrderCommand(
    CustomerId customerId,
    List<String> productIds
) {}

record PlaceOrderReceipt(OrderId orderId, String status) {}

interface OrderPlacement {
    PlaceOrderReceipt submit(PlaceOrderCommand cmd, String idempotencyKey);
}

interface OrderDetailsQuery {
    java.util.Optional<OrderSummary> findVisibleOrder(
        OrderId orderId,
        CustomerId requestingCustomer
    );
}
```

`OrderPlacement` represents the capability to perform an action with invariants; `OrderDetailsQuery` represents the capability to query authorized visible data. Splitting is truly helpful only when it avoids bloated interfaces or expresses behavior accurately. Do not create dozens of tiny interfaces for operations sharing one clear responsibility.

## 6. Designing Contracts Aligned with Data Access Models

Each data store favors certain operations, yet repositories should be derived from **business questions**, then verified to ensure the store can implement them properly.

### 6.1. Document / MongoDB: Querying by Fields and Object Shape

Fitting use cases: listing orders by `customerId` and time; order details with line items read together. The adapter can organize orders as one document per order with a compound index supporting history queries.

Example *illustrating the query for the first page*, assuming every order has a string `orderId`:

```javascript
db.orders.createIndex({
  customerId: 1,
  createdAt: -1,
  orderId: -1
});

db.orders.find(
  { customerId: "customer-101" },
  { _id: 0, orderId: 1, createdAt: 1, status: 1, totalAmountMinorUnits: 1 }
).sort({ createdAt: -1, orderId: -1 }).limit(20);
```

Indexes and query predicates must be verified with `explain` against realistic data. If using cursors for subsequent pages, conditions must rest on the sort key pair `(createdAt, orderId)` and handle ties consistently when multiple orders share the same `createdAt`.

A MongoDB adapter can use the Java driver with `MongoCollection<Document>`; the example below implements only the first-page operation to clarify where mapping lives:

```java
import com.mongodb.client.MongoCollection;
import org.bson.Document;
import java.util.ArrayList;
import java.util.List;
import java.util.Objects;
import static com.mongodb.client.model.Filters.eq;
import static com.mongodb.client.model.Sorts.*;

final class MongoLatestOrders {
    private final MongoCollection<Document> collection;

    MongoLatestOrders(MongoCollection<Document> collection) {
        this.collection = Objects.requireNonNull(collection);
    }

    List<OrderSummary> firstPage(CustomerId customerId, int requestedLimit) {
        if (requestedLimit < 1) throw new IllegalArgumentException("limit");
        int limit = Math.min(requestedLimit, 100);
        List<OrderSummary> result = new ArrayList<>();

        for (Document row : collection.find(eq("customerId", customerId.value()))
                .sort(orderBy(descending("createdAt"), descending("orderId")))
                .limit(limit)) {
            result.add(new OrderSummary(
                new OrderId(row.getString("orderId")),
                row.getDate("createdAt").toInstant(),
                row.getString("status"),
                row.getLong("totalAmountMinorUnits")
            ));
        }
        return result;
    }
}
```

This adapter class only illustrates how to isolate BSON, query, and mapping details inside the infrastructure layer. A full `OrderHistoryQuery` implementation must add pagination, cursor validation, error handling, and data-freshness contracts. BSON fields must match the types written at ingestion; otherwise, mapping must validate and handle legacy schemas.

**Key boundary:** the use case does not need to know the `Document` structure; the adapter knows how to execute the query to ensure accurate, complete, and ordered results.

### 6.2. Key-Value / Redis: Cache, Sessions, and TTL as Explicit Capabilities

An `ActiveCartStore` interface representing an active shopping cart can be designed as:

```java
import java.time.Duration;
import java.util.Optional;

record CartSnapshot(
    CustomerId owner,
    List<String> itemSkus,
    Instant lastUpdatedAt
) {}

interface ActiveCartStore {
    Optional<CartSnapshot> load(CustomerId customerId);

    // Store cart with a business-permitted time-to-live.
    void put(CartSnapshot cart, Duration ttl);

    void evict(CustomerId customerId);
}
```

With Redis, the adapter can map `customerId` to a namespaced key such as `cart:v1:customer-101`, serialize the payload, and set a TTL. A cache miss or expiration does not necessarily mean “the customer has never had a cart”; it represents the state of **no active copy available** per the store's commitment.

If Redis is solely a **cache** for durable data from another store, separate the contracts:

```java
interface ProductCache {
    Optional<ProductView> getIfPresent(String productId);
    void put(String productId, ProductView product, Duration ttl);
    void invalidate(String productId);
}

interface ProductCatalog {
    ProductView getAvailableProduct(String productId);
}
```

`ProductCatalog` is the business capability returning product data; `ProductCache` is an acceleration mechanism that may miss and needs a fallback. The application layer must determine whether prices, inventory, or permissions may be served from a lagging cache. A TTL cannot serve as a guarantee that data is always fresh.

Items to verify with Redis: expired values, memory eviction, behavior on restart, cache stampedes, hot keys, and synchronization policies with the authoritative source.

### 6.3. Wide-Column / Cassandra: Repositories Tied to Partitions and Queries

Cassandra typically requires designing tables around query patterns. Contract:

```java
record ShipmentEvent(
    String shipmentId,
    Instant occurredAt,
    String eventId,
    String status
) {}

interface ShipmentEventHistory {
    // Access by shipmentId and time bound, paginated.
    List<ShipmentEvent> recent(
        String shipmentId,
        Instant beforeExclusive,
        int limit
    );
}
```

Example CQL for storing events by shipment:

```sql
CREATE TABLE shipment_events_by_shipment (
    shipment_id text,
    occurred_at timestamp,
    event_id uuid,
    status text,
    PRIMARY KEY ((shipment_id), occurred_at, event_id)
) WITH CLUSTERING ORDER BY (
    occurred_at DESC,
    event_id DESC
);
```

Within a `shipment_id` partition, rows are sorted by clustering columns. The adapter uses the Java driver and *prepared statements* to hit the exact partition key. As events grow over time, a shipment with a very long history can make a partition too large; at that point, evaluate time bucketing or alternative data organization.

Example:

```sql
SELECT occurred_at, event_id, status
FROM shipment_events_by_shipment
WHERE shipment_id = ?
  AND occurred_at < ?
LIMIT ?;
```

This query describes only the first page or a single data window; in practice, design cursors/pagination consistent with the sort order and driver paging state. Do not expose raw paging state or user-constructed CQL queries directly in public APIs without controls.

If a use case arises to “find all events across all shipments with status ERROR,” that is a **different access pattern**. Do not add `findAllByStatus` to the repository above and expect Cassandra to search across all partitions quickly. Design a dedicated table/projection for the new access pattern, or consider an appropriate search/analytics store if requirements allow.

### 6.4. Graph / Neo4j: Traversal Is a Behavior, Not Node CRUD

When the business asks “from account A, find chains of accounts linked via shared devices within at most 3 hops,” a sensible interface is a bounded traversal:

```java
record ConnectionPath(List<String> accountIds) {}

interface AccountConnectionFinder {
    List<ConnectionPath> findPaths(
        String startAccountId,
        int maxHops,
        int maxResults
    );
}
```

The Neo4j adapter can use Cypher, but it must check permissions and bound the number of traversed edges. An example fixing max depth at 3 for illustration:

```cypher
MATCH (start:Account {id: $startId})
MATCH p = (start)-[:SHARED_DEVICE*1..3]-(other:Account)
WHERE other.id <> $startId
RETURN [node IN nodes(p) | node.id] AS accountIds
LIMIT $limit
```

Never interpolate arbitrary Cypher expressions from user input. Parameters `startId` and `limit` must be bound, and `limit` capped from above. If the business allows choosing flexible depth, the adapter must safely validate syntax and bounds while measuring query plans.

Relationship problems can use Neo4j when multi-hop traversals are needed, but that does not mean every simple `findById` lookup belongs in a graph database. In graphs with high-degree nodes (supernodes), even low-hop queries can expand across huge numbers of edges; profile queries and enforce resource budgets.

## 7. Repositories Must Specify Data Rights and Responsibilities

An interface can be misused if constraints beyond Java types are left unstated. For each method, documentation should state:

| Contract property | Question to answer |
| --- | --- |
| Identity | Does input identify an individual or a set? Who is allowed to read/write? |
| Query shape | Which filters, sorts, projections, pagination, and limits are guaranteed? |
| Missing result | How are non-existent, expired, and not-yet-synced states distinguished? |
| Mutation semantics | Create-only, replace, append, compare-and-set, or partial update? |
| Idempotency | Does calling twice with the same request ID produce extra side effects? |
| Consistency | How are read-after-write, concurrent writes, and replica lag handled? |
| Durability | When success is returned, to what level is the write confirmed? |
| Atomic scope | One key, one document, one partition, multiple records, or a transaction? |
| Failure | Can timeouts, unknown outcomes, conflicts, and unavailability be expressed? |
| Bounds | Are there limits on result count, time, payload size, traversal depth, and load? |

Authorization typically lives at the application boundary or domain service, yet a repository must never become a bypass around data access controls. For example, instead of `findById(orderId)` and forgetting ownership checks, use `findVisibleOrder(orderId, requestingCustomer)` and enforce ownership at a trusted boundary. Complex permissions require coordinating application policy with source-level filtering; method names alone do not replace real checks.

## 8. Avoiding Leaking Infrastructure Details to the Business Layer

Signs of poor abstraction:

```java
// Examples to avoid in the application layer:
MongoCollection<Document> getOrderCollection();
Object runRawCql(String query);
String executeCypher(String cypher);
void setRedisKey(String key, String payload);
```

When use cases call these APIs, they must decide document shapes, key naming, CQL/Cypher syntax, TTLs, paging, retries, and access rules themselves. Changing stores could force nearly all business code to change.

A well-designed adapter performs concrete tasks:

1. **Translates requests** from business value objects and DTOs into driver operations.
2. **Maps data** from BSON/Redis payloads/CQL rows/graph records into contract Java types.
3. **Enforces bounds**: result count, payload size, cursors, deadlines, and concurrency.
4. **Handles exceptions**: translates technical errors into meaningful failures so use cases can decide on retries/display.
5. **Attaches observability**: metrics, traces, and logs categorized by operation, outcome, latency, and error code.

This does not require hiding every technological property. If the business genuinely needs **reads that may be up to 5 seconds stale**, the contract can reflect that in its name, such as `ProductSearchProjection`; however, avoid exposing raw driver options like `ReadPreference` on business APIs when the read policy is already determined by the use case.

## 9. Multiple Data Sources: Defining Authority and Synchronization

An application may use multiple stores because each serves a distinct capability. Still, a single business value should not have multiple “sources of truth” without explicit rules.

For example: orders are written to the authoritative source, Redis holds a fast-read copy, and Neo4j maintains a relationship projection for analysis.

```mermaid
flowchart LR
    C[Checkout use case] --> P[OrderPlacement port]
    P --> A[(Authoritative order store)]
    A --> O[Transactional outbox / event publishing]
    O --> E[Event consumer]
    E --> R[(Redis cache / read model)]
    E --> G[(Neo4j relationship projection)]
    Q[OrderHistoryQuery] --> A
    V[Product or relation query] --> R
    V --> G
```

This is **one architectural option**, not a mandatory pattern for every application. In some cases a single store satisfies all access patterns; adding a second store only increases synchronization, backup, security, and recovery overhead.

When replicas/projections exist, determine:

- **Who is the authoritative source?** When data diverges, which store dictates the true state?
- **How are changes propagated?** Where do events originate, how is emission guaranteed, and can they arrive late or duplicated?
- **What staleness is acceptable?** Which flows tolerate eventual consistency, and which must read directly from the write source?
- **When synchronization fails?** Are there retries, dead-letter queues, alerts, replay, and projection rebuilds?
- **When schemas change?** Are event versions and backfills managed?

If an authoritative source transaction needs to write data and publish an event together, the **transactional outbox** pattern is often worth considering: save business changes and an outbox record within the same transaction of a transaction-capable source, then deliver events asynchronously. This reduces the risk of “write succeeded but event lost” compared to two independent calls. Nevertheless, consumers must still tolerate duplicate or redelivered events; adding an outbox does not magically create atomic transactions across MongoDB, Redis, Cassandra, and Neo4j.

### 9.1. CQRS Is an Architectural Choice, Not a Prerequisite for Repositories

You can use a dedicated read model to optimize `latestFor` while the write model protects business invariants. That is a form of separating reads and writes (*CQRS*). Yet if one model and one store already meet requirements, do not build a pipeline merely to follow an “architectural pattern.”

Deciding to split reads and writes should be evidence-based: complex read queries, heavy read traffic, vastly different indexing needs from writes, or tolerance for sync lag.

## 10. Transactions, Consistency, and Errors Belong to the Contract

Capability-based repositories go beyond naming methods. Callers need to understand what an operation promises when failures occur.

### 10.1. Atomicity Scope

- **One document** in MongoDB, **one key operation** in Redis, **one update under Cassandra's model**, or **one transaction** in Neo4j each carry different guarantees depending on the operation and configuration.
- A use case such as “place order + deduct stock + charge payment” spanning multiple services cannot infer an atomic transaction simply because every repository has `save()`.
- If invariants must be protected across multiple entities, choose an authoritative source and suitable strategy: single-store transaction, conditional update, reservation, or asynchronous coordination with compensation where the business permits.

Repositories should **not** promise “system-wide transactions” if they cannot be verified. Preconditions belong in the contract or in the use case coordinating multiple ports.

### 10.2. Timeouts Do Not Mean an Operation Was Not Executed

Suppose a Java client calls `tryReserve` and times out after 2 seconds. Three possibilities exist: the command never reached the server; the server rejected it; or the server reserved the stock but the response was lost.

Appropriate behavior may include:

1. Generate a unique `requestId` up front.
2. Persist and look up the outcome by `requestId` at the authoritative source.
3. If the response is lost, query the request status before deciding whether to send another side-effecting command.
4. Retry only under a policy aligned with safe repeatability and attempt limits.

If the contract leaves unknown states undefined, the application layer might return “failed” even though stock was reserved, or trigger a duplicate reservation. That is a business bug, not merely a connection error.

### 10.3. Error Classification at the Adapter Boundary

An illustrative set of outcomes/exceptions:

| State | Business meaning | Typical behavior |
| --- | --- | --- |
| `NotFound` | No data matches the specified condition | Return empty/404 appropriate to the use case |
| `Conflict` | Request is no longer valid against current version/state | Re-read, notify conflict, or conditionally retry |
| `Unavailable` | Storage service temporarily unresponsive | Bounded retry, circuit breaker, or temporary error |
| `UnknownWriteOutcome` | Cannot confirm whether the operation committed | Look up by idempotency key; avoid blind retries |
| `DataCorruptionOrMappingError` | Stored data violates schema/contract | Alert and handle carefully; do not treat as not found |

Do not translate **every** exception into `Optional.empty()`; doing so turns a dropped connection into “no order exists” and displays incorrect information. Conversely, do not force the application layer to branch across dozens of MongoDB/Redis/Cassandra/Neo4j-specific exceptions when they share the same meaning for the use case.

## 11. Avoiding Bloated Interfaces and Wrong Abstractions

Two common extremes:

**Overly broad interface:**

```java
interface UniversalStore<T, ID> {
    T save(T value);
    T upsert(T value);
    T findById(ID id);
    List<T> findAll();
    List<T> search(String expression);
    List<T> traverse(String startId, int depth);
    void expire(ID id, long seconds);
    void beginTransaction();
    void commit();
}
```

Only some stores can meaningfully implement some of these methods; other adapters must throw `UnsupportedOperationException` or secretly perform full scans. This signals the contract describes an imaginary feature set rather than a cohesive business capability.

**Overly fragmented interfaces:**

```java
interface FindOrderById { /* ... */ }
interface FindOrderByCustomer { /* ... */ }
interface CountOrdersByCustomer { /* ... */ }
interface FindOrderByStatus { /* ... */ }
```

Splitting every SQL/CQL statement can produce countless interfaces without clarifying the business model. Group operations serving **the same responsibility and the same consistency boundary**, and split only when real reasons exist—such as pace of change, testing, permissions, or distinct implementations.

A quick sanity check: “If I change the storage location without changing business behavior, do I have to modify the use case?” If the answer is yes because the use case knows keys, query syntax, raw cursors, or driver exceptions, the boundary may be leaking.

## 12. Testing Repositories by Contract, Not Just Mocks

Mocks help test application service rules, but they do not prove that an adapter genuinely enforces atomicity, indexes, TTLs, synchronization, or pagination. Combine two layers of testing:

1. **Unit / use case tests:** replace ports with fakes to verify business flows, missing-data cases, conflicts, and display decisions.
2. **Contract / integration tests:** run adapters against an actual store or representative test environment; verify observable port behavior. For concurrency, retries, and consistency, run real contention tests.

Example scenario suite for `InventoryReservation`:

| Scenario | What to verify |
| --- | --- |
| 5 items in stock, reserve 2 | Succeeds; remaining quantity is accurate |
| 1 item in stock, reserve 2 | Rejected; no partial write leaving negative stock |
| Two distinct requests concurrently reserve 4 when only 5 remain | Both cannot succeed if invariants forbid over-reserving |
| Resend the same `requestId` | Does not create a new reservation or deduct stock a second time |
| Timeout after commit | Status can be determined via request ID or reconciliation process |
| Member restart during write | Behavior matches durability commitments and error states |

For `OrderHistoryQuery`, test suites should check descending order, pagination with identical timestamps, ownership filtering, result limits, new items arriving mid-pagination, and expired or invalid cursors.

For `AccountConnectionFinder`, test valid paths, high-degree nodes, cycles, maximum depth, result counts, unauthorized access, and timeouts. An adapter passing tiny graph tests is not enough for production load: benchmark with representative relationship distributions.

**Contract tests do not mean every adapter must finish in the same number of milliseconds.** They verify shared business semantics; performance and scalability need separate criteria per implementation.

## 13. Evaluating Performance and Observability by Use Case

When repositories have business names, measurement becomes clearer too. Instead of only monitoring “database query latency,” you can track:

- `OrderHistoryQuery.latestFor`: p50/p95/p99, page counts, rows read, index usage status.
- `InventoryReservation.tryReserve`: success rate, conflicts, retries, unknown outcomes, invariant violations (target: 0).
- `ActiveCartStore.load`: cache hits/misses, TTLs, latency, disconnections.
- `ShipmentEventHistory.recent`: accessed partitions, data sizes, cost of fetching next pages.
- `AccountConnectionFinder.findPaths`: depth, nodes/edges traversed, branching factor, latency percentiles.

A trace can link `HTTP request → use case → repository port → adapter → driver`. Logs should not record sensitive payloads, full queries containing secrets, or unnecessary identifying data. Metric labels should keep reasonable cardinality; never attach individual `customerId` or `orderId` values to metric tags and explode cardinality.

Benchmarks are meaningful only with business-representative datasets and workloads: cache misses, customers with huge histories, hot partitions, high-degree graph nodes, replica failures, retries, and freshly updated data. Benchmark results of a simple `findById` call must never be used to conclude the entire system meets requirements.

## 14. Migration Path from Existing CRUD Repositories

There is no need to rewrite the entire persistence layer at once. You can evolve incrementally by critical use case:

1. **Inventory current usage:** find all calls to `findAll`, `save`, and special queries; map them to business actions.
2. **Pick high-risk access paths:** such as concurrent inventory updates, paginated order history, or caches of sensitive data.
3. **Define capability-based ports:** describe inputs/outputs, invariants, consistency level, timeouts, and access rights.
4. **Write adapters wrapping old mechanisms if sufficient:** move use cases onto ports without needing to swap stores immediately.
5. **Add contract tests and load measurements:** verify correctness, retry safety, latency, and large datasets.
6. **Remove replaced raw access paths:** once all relevant callers use the new port, remove generic methods that encourage bad query patterns.

During transition, coexisting old and new write paths can cause inconsistent updates. Control the cutover timing, establish the authoritative source, and prevent a use case from accidentally writing to two places.

### Before and After Example

**Before** — the use case knows how to fetch all orders and filter in memory:

```java
List<Order> orders = genericRepository.findAll();
List<Order> mine = orders.stream()
    .filter(o -> o.customerId().equals(customerId))
    .sorted(/* sort by created date */)
    .limit(20)
    .toList();
```

**After** — the use case asks for the exact access pattern and the adapter performs bounded querying at the source:

```java
OrderPage page = orderHistoryQuery.latestFor(
    customerId,
    cursor,
    20
);
```

The “before” example could also leak data across customers if authorization mistakes occur; the “after” example is only truly safe when the caller is authenticated and the adapter enforces ownership/access contracts properly. Interfaces help establish boundaries, not replace data protection mechanisms.

## 15. Design Practice Exercise

A Java course-management application has four features:

1. Students view their **20 most recently completed lessons**.
2. The system records **a single completion per student/lesson**, even if the device resends the event.
3. The home page displays a **temporary recommendation list** and tolerates data up to 2 minutes stale.
4. Find **prerequisite course chains** up to 5 hops deep, possibly with multiple branches.

Carry out the following:

- Write a Java interface for each capability or cohesive group of capabilities. Method names must describe inputs, outputs, and business meaning.
- For each interface, state the atomic boundary, idempotency requirements, freshness, pagination/depth bounds, and possible errors.
- Select candidates among MongoDB, Redis, Cassandra, Neo4j, or a relational store; justify choices via data access patterns and invariants, not just product names.
- Write two contract test cases for expected behavior, one concurrency or retry case, and one performance case with extreme data.
- If using multiple stores, identify the authoritative data source, projections/caches, update mechanisms, and recovery paths.

**Self-assessment hints:** the “complete lesson” action requires a mechanism preventing duplicate effects, which cannot be proven with `save(Progress)` alone; recommendation lists can be cached if 2-minute staleness is allowed; prerequisite chains are bounded traversals suited to evaluating a graph store; completion history should be designed around student keys and chronological order.

## 16. Checklist Before Finalizing a Repository

| Check question | Sign of readiness |
| --- | --- |
| Are methods named after business actions? | Readers understand what they do without knowing the datastore |
| Do results match the shape needed by the use case? | Clear DTOs/value objects, avoiding returning driver objects |
| Are queries bounded? | Explicit limit, cursor, time range, or max depth |
| Is there a correctness contract? | Invariants, idempotency, access rights, and freshness are defined |
| Are errors clearly classified? | Missing, conflict, unavailable, and unknown outcome are handled |
| Does the adapter use store capabilities properly? | MongoDB indexes, Redis keys/TTLs, Cassandra partitions, Neo4j traversals are verified |
| Are there tests and measurements? | Contract tests, concurrency, retries, and realistic workload benchmarks |
| If multiple stores, is the authoritative source clear? | Defined sync workflow, duplicate handling, replay, and recovery |

A repository does not have to be one interface per table/collection, nor a wrapper over every database feature. **A useful boundary is a cohesive group of business capabilities sharing the same commitments.** When interfaces clearly express what is read, what is written, and what must remain true, a Java application can leverage the strengths of MongoDB, Redis, Cassandra, or Neo4j while keeping its codebase understandable and verifiable.
