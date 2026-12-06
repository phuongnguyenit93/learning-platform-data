# Organizing Storage Adapters and Boundaries with Application Services

## 1. The Architectural Problem to Solve

A Java application using MongoDB, Redis, Cassandra, or Neo4j needs to call drivers to read and write data. If the business logic layer constructs BSON, CQL, Cypher queries, and Redis commands directly, storage decisions leak into every part of the application. A small change such as renaming a cache key, adding an index, or changing a retry policy can force edits across multiple use cases, making testing difficult and obscuring where responsibility lies when failures occur.

A **storage adapter** is the component that connects the application's model and requirements to the specific API of a storage system. The **boundary with application services** specifies what the use case asks for and what the adapter must handle on its own: queries, data mapping, driver management, timeouts, technical errors, single-store transactions, and access constraints.

This lesson belongs to the **Integration Architecture** topic in the `DATA_PERSISTENCE_NON_RELATIONAL_ACCESS` module. Its goal is to help Java applications use document, key–value, wide-column, and graph models while keeping business rules, transaction limits, consistency, and failure handling clear.

After this lesson, you will be able to:

- Define the responsibilities of the **domain**, **application service**, **port**, and **storage adapter**.
- Design ports around use case behaviors, specifying keys, query bounds, outcomes, and errors.
- Organize adapters for MongoDB, Redis, Cassandra, and Neo4j without leaking driver types into business logic.
- Choose appropriate transaction boundaries, especially when a use case must update multiple stores.
- Test contracts, consistency, retries, timeouts, and adapter substitutability.

## 2. Dividing Responsibilities: Who Decides What?

Consider an e-commerce system with features to rename products, fetch product details, record view counts, and recommend related products.

| Component | Responsible for | Should not be responsible for |
| --- | --- | --- |
| **API/controller** | Input validation, HTTP request/response mapping, HTTP status codes | Writing store queries, handling driver transactions |
| **Application service** | Executing use cases, orchestrating ports, applying application policies such as authorization, idempotency, and dependency-failure behavior | Creating `MongoClient`/`CqlSession`, assembling BSON/Cypher/CQL |
| **Domain model/service** | Business invariants, state transition rules, entity validity decisions | Understanding Redis TTLs or Cassandra partition keys |
| **Outbound port** | Contract the application needs for reads/writes: parameters, outcomes, error semantics, expected atomicity | Forcing all stores to share generic CRUD and query styles |
| **Storage adapter** | Translating port contracts into driver commands, mapping data, choosing appropriate keys/indexes, handling technical errors | Arbitrarily deciding new business rules |
| **Infrastructure configuration** | Creating, configuring, sharing, monitoring, and closing clients/connections/drivers | Creating a new client for each business operation |

You can view dependency relationships through the *Ports and Adapters* (hexagonal architecture) model:

```mermaid
flowchart LR
    HTTP["REST Controller\n(inbound adapter)"] --> UseCase["Application Service\n(use case)"]
    UseCase --> Domain["Domain model\n(business rules)"]
    UseCase --> Ports["Outbound Ports\n(application interfaces)"]
    Ports -. "implemented by" .-> Mongo["MongoDB Adapter"]
    Ports -. "implemented by" .-> Redis["Redis Adapter"]
    Ports -. "implemented by" .-> Cassandra["Cassandra Adapter"]
    Ports -. "implemented by" .-> Neo4j["Neo4j Adapter"]
    Mongo --> M[("MongoDB")]
    Redis --> R[("Redis")]
    Cassandra --> C[("Cassandra")]
    Neo4j --> N[("Neo4j")]
```

Arrows from the application service to ports represent **source-code dependencies**: the application knows the interfaces it needs. Adapters implement those interfaces and are wired at application startup, for example via dependency injection. The exact placement of ports in `application.port.out` or `domain.repository` packages can vary by project style; the key principle is that **business code does not import driver types**.

### 2.1. A Usable Java Package Structure

```text
com.example.catalog
├── domain
│   ├── Product.java
│   └── ProductName.java
├── application
│   ├── RenameProductService.java
│   ├── GetProductService.java
│   ├── RecordProductViewService.java
│   └── port
│       ├── ProductWriter.java
│       ├── ProductReader.java
│       ├── ProductCache.java
│       ├── ViewEventWriter.java
│       └── RecommendationReader.java
├── adapter
│   ├── in
│   │   └── http/ProductController.java
│   └── out
│       ├── mongo/MongoProductAdapter.java
│       ├── redis/RedisProductCacheAdapter.java
│       ├── cassandra/CassandraViewEventAdapter.java
│       └── neo4j/Neo4jRecommendationAdapter.java
└── config
    └── StorageConfiguration.java
```

This structure is one option, not a mandatory standard. For small applications, grouping by feature may be preferable to creating dozens of packages. Avoid letting folder structure obscure business rules and actual dependencies.

## 3. Designing Ports from Use Cases, Not from Drivers

### 3.1. Ports Should Express Business Questions

A `GenericRepository<T>` interface with `save`, `findAll`, `deleteAll`, and `join` sounds reusable, but those capabilities differ dramatically across MongoDB, Redis, Cassandra, and Neo4j. Forcing everything into the same interface often leads callers to assume operations or transactions carry identical semantics across every store.

Start from concrete use cases:

- Customers need to view product details by ID.
- Administrators need to rename a product if the current version still matches.
- The service records view events by device and time.
- The recommendation service fetches products related to a given product.

Some ports can be written in Java 17 as follows:

```java
public record Product(
    String id,
    String name,
    long priceVnd,
    long version
) {}

public record ViewEvent(
    String eventId,
    String deviceId,
    Instant occurredAt,
    String productId
) {}

public interface ProductReader {
    Optional<Product> findById(String productId);
}

public interface ProductWriter {
    // Must write the product and event emission intent atomically,
    // within a single transaction of the same source store.
    RenameResult renameAndRecordEvent(
        String productId,
        String newName,
        long expectedVersion,
        String requestId
    );
}

public interface ProductCache {
    Optional<Product> findById(String productId);
    void put(Product product, Duration ttl);
    void evict(String productId);
}

public interface ViewEventWriter {
    void append(ViewEvent event);
}

public interface RecommendationReader {
    List<String> findRelatedProductIds(String productId, int limit);
}
```

`Product`, `ViewEvent`, and `RenameResult` are **application types**. They do not contain `org.bson.Document`, `RedisCommands`, `com.datastax.oss.driver.api.core.cql.Row`, or `org.neo4j.driver.Record`. When swapping adapters, the service still works against the same contract.

The `limit` bound in `RecommendationReader` expresses a use case requirement: never return an unbounded graph. `ViewEventWriter.append` needs to define what “written successfully” means (confirmed by a store or merely enqueued). For asynchronous operations, a dedicated port can express an **accepted** status instead of implicitly treating it as durably persisted.

### 3.2. Port Contracts Must Specify More Than Method Signatures

For example, `ProductWriter.renameAndRecordEvent` must specify:

| Contract concern | Illustrative rule |
| --- | --- |
| Identity | `productId` uniquely identifies a product within its owning scope |
| Update condition | Only rename if `version == expectedVersion` |
| Atomicity | The product record and outbox record commit together or roll back together |
| Outcome | `UPDATED`, `NOT_FOUND`, `VERSION_CONFLICT`; on technical failure, throw a classified error |
| Duplicate requests | `requestId` helps detect duplicate requests; requires a clear policy on the returned outcome |
| Execution time | Configured timeout/budget propagated along the call chain per the platform used |
| External side effects | Do not write directly to Neo4j/Redis as part of the source transaction |

**A good contract describes verifiable properties**, not just parameter types. That allows adapters or driver libraries to change without forcing the service to relearn every failure scenario.

### 3.3. Separating Commands and Queries When Needs Differ

You do not have to use the same port for source writes and projection reads. For example:

- `ProductWriter` writes authoritative data in MongoDB.
- `ProductReader` queries canonical information from MongoDB.
- `ProductCache` reads/writes Redis as an acceleration layer.
- `RecommendationReader` reads built relationships in Neo4j.

Separating ports lets services make explicit which queries can tolerate stale data. However, **separating ports does not require splitting microservices**: all four adapters can live in the same Java application if that fits operational scale.

## 4. Application Services Hold Use Case Flows and Business Rules

Consider an administrator renaming a product. An application service should handle use case authorization checks (or coordinate with an authorization component), validate requests, enforce business rules, and invoke ports according to their contracts.

```java
public final class RenameProductService {
    private final ProductWriter productWriter;

    public RenameProductService(ProductWriter productWriter) {
        this.productWriter = productWriter;
    }

    public RenameResult execute(
        String productId,
        String newName,
        long expectedVersion,
        String requestId
    ) {
        if (productId == null || productId.isBlank()) {
            throw new IllegalArgumentException("Missing product id");
        }
        if (newName == null || newName.isBlank()) {
            throw new IllegalArgumentException("Missing product name");
        }
        if (requestId == null || requestId.isBlank()) {
            throw new IllegalArgumentException("Missing request id");
        }

        // More complex domain rules belong in Product/ProductName.
        return productWriter.renameAndRecordEvent(
            productId,
            newName.trim(),
            expectedVersion,
            requestId
        );
    }
}
```

To keep the sample code focused on boundaries, `RenameResult` can be declared as:

```java
public enum RenameResult {
    UPDATED,
    NOT_FOUND,
    VERSION_CONFLICT,
    ALREADY_APPLIED
}
```

**Note:** `ALREADY_APPLIED` is only meaningful if the adapter actually stores and looks up the outcome of a completed `requestId`. Passing a request ID string across an interface does not make an operation automatically idempotent.

For a domain rule such as “do not allow renaming when the product is legally locked,” the application service needs to load or inspect domain state and ensure the rule still holds at update time. Checking against a stale read and then writing unconditionally can cause *time-of-check/time-of-use* bugs. You can use optimistic locking, atomic conditional updates, or perform the check within the same transaction.

## 5. MongoDB Adapter: Translating Ports into Document Queries

MongoDB fits well when a product is a structured document and needs attribute-based queries, but the adapter must take responsibility for converting Java models to BSON and back.

### 5.1. Read Adapter

The example below uses the MongoDB Java Sync Driver. `MongoCollection<Document>` is configured and injected into the adapter; the application does not create new connections per request.

```java
public final class MongoProductReader implements ProductReader {
    private final MongoCollection<Document> products;

    public MongoProductReader(MongoCollection<Document> products) {
        this.products = products;
    }

    @Override
    public Optional<Product> findById(String productId) {
        Document doc = products.find(
            Filters.eq("_id", productId)
        ).first();

        if (doc == null) {
            return Optional.empty();
        }

        return Optional.of(new Product(
            doc.getString("_id"),
            doc.getString("name"),
            doc.getLong("priceVnd"),
            doc.getLong("version")
        ));
    }
}
```

This assumes the schema uses a `String` `_id` and stores `priceVnd` and `version` as BSON Int64. If legacy data uses `ObjectId` or Int32, the adapter needs a compatible mapper or migration; do not silently cast types and mask data corruption.

All BSON conventions, field names, indexes, schemas, and type conversions stay inside the adapter. Because it queries by `_id`, MongoDB provides a default index on this field. If you add searches by category or price, introduce a dedicated query port with explicit filters/sorting/pagination and appropriate indexes.

### 5.2. Atomic Writes Within One Store

Suppose renaming a product must update the product document and create an outbox record to later sync caches or Neo4j projections. The `ProductWriter` interface can represent **one atomic business operation**; the MongoDB adapter implements it using a MongoDB transaction rather than pushing `ClientSession` up to the application service.

An abbreviated snippet illustrates the core of the adapter operation:

```java
// Executed inside the MongoDB adapter.
// MongoClient, products, and outbox are already injected.
// The MongoDB deployment must support transactions.
try (ClientSession session = mongoClient.startSession()) {
    Boolean updated = session.withTransaction(() -> {
        UpdateResult result = products.updateOne(
            session,
            Filters.and(
                Filters.eq("_id", productId),
                Filters.eq("version", expectedVersion)
            ),
            Updates.combine(
                Updates.set("name", newName),
                Updates.inc("version", 1L)
            )
        );

        if (result.getModifiedCount() == 0L) {
            return false;
        }

        outbox.insertOne(
            session,
            new Document("eventId", requestId)
                .append("productId", productId)
                .append("version", expectedVersion + 1L)
                .append("type", "ProductRenamed")
                .append("newName", newName)
                .append("published", false)
        );
        return true;
    });
}
```

This snippet illustrates only the **transaction boundary**, not a complete implementation of `ProductWriter`: it still needs to distinguish `NOT_FOUND` from `VERSION_CONFLICT`, enforce idempotency with a unique constraint on `requestId`, handle uncertain transaction outcomes due to network errors, and translate driver exceptions into application-boundary errors. Because the driver may automatically retry the entire callback on transient transaction errors, the callback must not produce side effects outside MongoDB.

The key point is that the service asks to “rename and record event emission intent,” and the adapter ensures both changes fall within **a transaction boundary supported by MongoDB**. Redis and Neo4j are not part of this transaction.

### 5.3. Where to Place Transaction Policies

There is no rule that every transaction must be opened in the application service or always inside the adapter. Evaluate the need:

- If a use case updates only one document, a single atomic conditional update may suffice.
- If a use case needs to write to multiple collections in the same MongoDB database, you can provide an atomic business port or a sufficiently concrete `UnitOfWork` abstraction where the adapter manages `ClientSession`.
- If a use case must write to both MongoDB and Neo4j, never assume a MongoDB transaction will roll back Neo4j. You need an outbox, consumer, saga, or revised ownership boundaries depending on the business requirements.

A generic `UnitOfWork` must not turn the application layer into a holder of MongoDB, Neo4j, or Cassandra transaction objects.

## 6. Redis Adapter: Cache as a Read Accelerator

Redis is commonly used for key–value data, TTLs, counters, and fast-access data structures. A `ProductCache` adapter should standardize key naming rules, serializers, TTLs, and cache miss handling.

### 6.1. Adapter Example Using Lettuce

This example uses Lettuce's `RedisCommands<String, String>`; the connection is configured, reused, and managed in infrastructure.

```java
public final class RedisProductCache implements ProductCache {
    private final RedisCommands<String, String> redis;
    private final ProductJsonCodec codec;

    public RedisProductCache(
        RedisCommands<String, String> redis,
        ProductJsonCodec codec
    ) {
        this.redis = redis;
        this.codec = codec;
    }

    private String key(String productId) {
        return "product:v1:" + productId;
    }

    @Override
    public Optional<Product> findById(String productId) {
        return Optional.ofNullable(redis.get(key(productId)))
            .map(codec::decode);
    }

    @Override
    public void put(Product product, Duration ttl) {
        long seconds = ttl.getSeconds();
        if (seconds <= 0L) {
            throw new IllegalArgumentException("TTL must be positive");
        }
        redis.setex(
            key(product.id()),
            seconds,
            codec.encode(product)
        );
    }

    @Override
    public void evict(String productId) {
        redis.del(key(productId));
    }
}
```

`ProductJsonCodec` is an application-defined abstraction for encoding/decoding `Product`, not a built-in Lettuce API. You must handle deserialization errors, format versioning, value sizes, and the possibility that older cached entries do not match the current schema.

### 6.2. Cache-Aside in the Application Service

A product-read use case may accept cache failures and fall back to the source, but this is a **use case policy**, not an inherent property of Redis:

```java
public final class GetProductService {
    private final ProductCache cache;
    private final ProductReader source;

    public GetProductService(ProductCache cache, ProductReader source) {
        this.cache = cache;
        this.source = source;
    }

    public Optional<Product> execute(String productId) {
        try {
            Optional<Product> cached = cache.findById(productId);
            if (cached.isPresent()) {
                return cached;
            }
        } catch (CacheUnavailableException ignored) {
            // Cache is optional for this read use case.
            // Adapter/observability records the technical cause.
        }

        Optional<Product> product = source.findById(productId);
        product.ifPresent(value -> {
            try {
                cache.put(value, Duration.ofSeconds(60));
            } catch (CacheUnavailableException ignored) {
                // Do not fail the read result already fetched from source.
            }
        });
        return product;
    }
}
```

`CacheUnavailableException` is an application/port exception mapped by the adapter from Redis connection or timeout errors. **Do not catch every `RuntimeException` and silently ignore it**, because mapper errors or schema mismatches may indicate a bug requiring different handling.

The pattern above still carries a risk of **stale cache**: if a product was just modified in MongoDB, the Redis entry might not be deleted yet or might be repopulated by a concurrent stale read. TTLs, event-driven cache eviction, version checks, and reading from the source at critical steps must be chosen based on the required consistency level. A product cache should not be used to decide checkout prices if the business requires confirming the latest price.

## 7. Cassandra Adapter: Contracts Must Match Partition Keys

Cassandra is a wide-column model oriented around access by partition key and clustering columns. Therefore, a read port should not promise a generic `findAllByAnyField` if the table model does not support it.

Suppose a use case records product view events and reads the 50 most recent events for a device on a given day.

```sql
CREATE TABLE product_views_by_device_day (
    device_id text,
    event_day date,
    occurred_at timestamp,
    event_id text,
    product_id text,
    PRIMARY KEY (
        (device_id, event_day),
        occurred_at,
        event_id
    )
) WITH CLUSTERING ORDER BY (
    occurred_at DESC,
    event_id ASC
);
```

Here `(device_id, event_day)` is the partition key; rows within a partition are ordered by timestamp and event ID. Adding `event_day` bounds partition size under suitable workloads; you still must measure event counts per device/day.

### 7.1. Access-Path-Oriented Port

```java
public interface ViewEventQueries {
    List<ViewEvent> newestByDeviceAndDay(
        String deviceId,
        LocalDate eventDay,
        int limit
    );
}
```

The port makes explicit that the application **must know the device ID and day**. If querying by `product_id` is needed, evaluate a dedicated table serving that query or another analytics system, rather than resorting to inefficient server-side filtering on large datasets.

### 7.2. Adapter with Java Driver

Example using the Apache Cassandra Java Driver 4.x with a session created in infrastructure:

```java
public final class CassandraViewEventReader
        implements ViewEventQueries {
    private final CqlSession session;
    private final PreparedStatement selectRecent;

    public CassandraViewEventReader(CqlSession session) {
        this.session = session;
        this.selectRecent = session.prepare(
            "SELECT event_id, product_id, occurred_at " +
            "FROM product_views_by_device_day " +
            "WHERE device_id = ? AND event_day = ? LIMIT ?"
        );
    }

    @Override
    public List<ViewEvent> newestByDeviceAndDay(
        String deviceId, LocalDate day, int limit
    ) {
        if (limit < 1 || limit > 100) {
            throw new IllegalArgumentException("limit 1..100");
        }

        BoundStatement stmt = selectRecent.bind(
            deviceId, day, limit
        );

        List<ViewEvent> result = new ArrayList<>();
        for (Row row : session.execute(stmt)) {
            result.add(new ViewEvent(
                row.getString("event_id"),
                deviceId,
                row.getInstant("occurred_at"),
                row.getString("product_id")
            ));
        }
        return result;
    }
}
```

This snippet omits configuration for contact points, local datacenter, authentication, timeouts, or consistency levels; those settings belong in infrastructure configuration and are chosen according to SLOs. If results may exceed page limits, the adapter needs a well-designed paging token mechanism, possibly exposing an opaque token to the application layer; avoid leaking the driver's `PagingState` directly into the domain.

Cassandra does not guarantee multi-table RDBMS-style transactions. When an adapter accepts writes, specify consistency levels, safe retryability, event-key idempotency, and timestamp handling. Attaching a deterministic event ID makes writing the same record repeatedly much easier to control than generating a new ID on every retry.

## 8. Neo4j Adapter: Hide Cypher, Expose Relationship Questions

Neo4j represents entities as nodes and relationships. The application should ask a port for **business results** such as “related products,” rather than forcing every service to know Cypher.

```java
public final class Neo4jRecommendationReader
        implements RecommendationReader {
    private final Driver driver;

    public Neo4jRecommendationReader(Driver driver) {
        this.driver = driver;
    }

    @Override
    public List<String> findRelatedProductIds(
        String productId, int limit
    ) {
        if (limit < 1 || limit > 50) {
            throw new IllegalArgumentException("limit 1..50");
        }

        try (Session session = driver.session()) {
            return session.executeRead(tx ->
                tx.run(
                    "MATCH (p:Product {id: $productId})" +
                    "-[:RELATED_TO]->(related:Product) " +
                    "RETURN related.id AS id LIMIT $limit",
                    Map.of(
                        "productId", productId,
                        "limit", limit
                    )
                ).list(record -> record.get("id").asString())
            );
        }
    }
}
```

This example uses the Neo4j Java Driver with parameterized queries. Label names, relationship types, and properties are adapter details. An index or uniqueness constraint on `Product.id` is needed if queries routinely start from a product ID. Additionally, check edge counts traversed, relationship depth, and result limits to prevent overloaded queries.

If Neo4j projections lag behind MongoDB updates, `RecommendationReader` should be treated as an **eventually consistent read path**. Do not use a graph query to confirm order status or checkout price at transaction time.

## 9. Placing Transaction and Consistency Boundaries in the Right Spot

### 9.1. No Automatic Transaction Across Four Adapters

Suppose a use case calls sequentially:

```java
productWriter.renameAndRecordEvent(...);
productCache.evict(productId);
graphProjection.updateProductName(...);
```

If MongoDB has committed and Redis or Neo4j throws an error, throwing an exception in Java **does not roll back the MongoDB record**. Likewise, a framework transaction annotation only applies within the scope of a properly managed transaction manager and resource; it does not implicitly create distributed transactions across MongoDB, Redis, Cassandra, and Neo4j.

Distinguish three cases:

| Requirement | Appropriate boundary | Design points |
| --- | --- | --- |
| Modify multiple fields in one MongoDB document | One atomic document update | Version condition and business invariants |
| Modify source document and write outbox in MongoDB | MongoDB transaction | Data ownership, outbox, transaction retries |
| Update source data then sync Redis/Neo4j/Cassandra | Source commit, event emission, consumer/projection | Eventual consistency, idempotency, replay, reconciliation |

If the business truly requires multiple independent systems to confirm together, consider workflow/saga architectures, compensating actions, or narrowing down to one write source; **do not call three adapters and call it “a transaction.”**

### 9.2. Placing the Outbox at the Source Adapter Boundary

A concrete flow:

```mermaid
sequenceDiagram
    participant API as REST Controller
    participant S as RenameProductService
    participant P as ProductWriter Port
    participant M as MongoDB Adapter
    participant O as Outbox Publisher
    participant B as Broker
    participant C as Projection Consumers
    API->>S: rename(productId, newName, expectedVersion)
    S->>P: renameAndRecordEvent(...)
    P->>M: Adapter implementation
    M->>M: Transaction: update product + outbox
    M-->>S: UPDATED
    S-->>API: Success
    O->>M: Read committed outbox
    O->>B: Publish eventId + aggregateVersion
    B-->>C: Deliver (may repeat)
    C->>C: Idempotent apply to Redis / Neo4j
```

The application needs to know the source outcome; the MongoDB adapter manages transaction details. The publisher and consumers belong to a separate integration boundary, which can run in the same process or separate services. Duplicate, delayed, or out-of-order events must be handled using stable event IDs, per-entity versions, checkpoints, and replay capabilities.

### 9.3. Which Source Should Data Be Read From?

- **Critical transactions:** read or confirm from the source owning the state and appropriate transaction boundary.
- **High-speed queries:** use cache if the business tolerates a bounded staleness window.
- **Recommendations and analytics:** use asynchronous projections once acceptable lag and fallback strategies are defined.

An interface stating only `findById` is insufficient when the same data exists in both source and cache. Port names or contracts should indicate whether results are **canonical** or **best-effort/cached**.

## 10. Error Handling, Timeouts, and Retries: Translating Errors at the Boundary

The four drivers report errors differently. If the service must catch `MongoException`, `RedisCommandTimeoutException`, CQL errors, and `Neo4jException`, adapter encapsulation loses nearly all its value.

Define error categories at the port/application level and ensure adapters map them consistently:

| Scenario type | Representation for application service | Behavior |
| --- | --- | --- |
| Does not exist | `Optional.empty()` or `NOT_FOUND` | Decide response per use case |
| Version conflict | `VERSION_CONFLICT` | Client refreshes data before writing |
| Invalid input | Validation/domain error | Do not retry |
| Timeout or temporary dependency unavailability | `StorageUnavailableException` (with appropriate metadata) | Conditional retry or fallback |
| Schema/deserialization error | `StorageMappingException` | Monitor, fix data/mapper; do not ignore arbitrarily |
| Unique constraint violation | Business outcome or corresponding conflict error | Distinguish duplicate requests from true conflicts |
| Uncertain whether operation committed | “Unknown outcome” error or state requiring reconciliation | Use idempotency key; inspect state before retrying |

Errors can be defined more specifically if the use case demands it. Do not turn every failure into `null` or `Optional.empty()`: “does not exist” is different from “cannot reach the store.”

### 10.1. Timeouts Are a Shared Request Budget

A request with an 800 ms budget must not sequentially allow 700 ms for MongoDB, 700 ms for Redis, and 700 ms for Neo4j. Configure reasonable timeouts based on the **end-to-end budget**, deadlines (if supported by the platform), and resource limits. Use circuit breakers or bulkheads when genuinely needed to protect critical read paths from slow dependencies, while defining which cases may fall back.

### 10.2. Retries Must Be Aware of Command Safety

- Read commands are usually easier to retry, though they still require attempt limits, backoff, and deadlines.
- Write commands may have committed before the client timed out. Retries must rely on idempotency or version conditions.
- Drivers may automatically retry certain errors. If both the adapter and application service retry, actual call counts multiply across layers. Therefore, **choose a single layer responsible for retry policy** and document what the driver already retries automatically.
- Never infinitely retry mapping/schema errors or unsatisfied business preconditions.

Operations such as incrementing a counter without an event ID or deduplication key can produce extra side effects if repeated after a timeout.

## 11. Keeping Resources and Concurrency in the Infrastructure Layer

### 11.1. Client Lifecycle

Drivers typically maintain clients or sessions expensive enough not to be opened/closed per request:

| System | Common management approach | Boundaries to watch |
| --- | --- | --- |
| MongoDB | Create reusable `MongoClient`, obtain database/collection | Connection pool, timeouts, read/write concern |
| Redis (Lettuce) | Manage `RedisClient`/connections; check thread safety per API used | Sync/async APIs, reconnects, backlogs, TTL |
| Cassandra | Create reusable `CqlSession`; reuse prepared statements | Local datacenter, consistency levels, paging, hot partitions |
| Neo4j | Create reusable `Driver`, short-lived sessions/transactions per task | Do not arbitrarily share sessions across threads, transaction retries, routing |

These remarks are general patterns: check specific APIs/versions and thread-safety guarantees of the driver. For example, Neo4j `Session` must not be used concurrently as a shared object, whereas `Driver` is typically reused.

### 11.2. Choosing Sync/Async Deliberately

Do not declare ports asynchronous just because the driver supports it. The decision depends on the application:

- For synchronous request/thread-per-request Java applications, synchronous ports can be simpler to understand and manage.
- For reactive applications, use asynchronous or non-blocking adapters consistently throughout the chain; calling blocking APIs on an event loop can stall threads.
- For high-volume event writes, consider batching, queues, in-flight limits, and backpressure mechanisms. `CompletableFuture` alone does not guarantee non-blocking execution if it internally calls a sync driver on a shared thread.

Ports should describe the guarantees callers need, such as “returns once the broker acknowledges receipt” or “returns once the store confirms the write per configuration,” rather than implicitly equating `void` with durable storage.

## 12. Mapping and Schema Are Part of the Adapter Contract

NoSQL stores may allow flexible schemas, but Java still requires explicit data contracts.

- **Document:** define representations for IDs, currency, timestamps, null/missing fields, schema versions, and nested documents.
- **Key–value:** key namespace rules, TTLs, serializer versions, value size limits, and cache invalidation methods.
- **Wide-column:** partition keys, clustering order, TTL/tombstones, timestamp types, consistency, and partition bounds.
- **Graph:** label/relationship names, relationship directions, uniqueness constraints, node/edge update rules, and traversal bounds.

For example, do not store monetary prices as `double` when the business requires exact precision to the smallest currency unit; `long priceVnd` or an appropriate money type prevents rounding errors. If MongoDB uses `ObjectId` while the API uses `String`, the adapter must define the conversion and how malformed IDs are handled.

When evolving schemas, support **reading legacy data during transition**, add new fields compatibly, perform monitored backfills, and only then drop old fields. Never equate schema flexibility with needing no migrations.

### 12.1. Indexes Reflect Read Ports

| Port | Primary access path | Index/design decision |
| --- | --- | --- |
| `ProductReader.findById` | MongoDB by `_id` | `_id` index; mapper matching ID type |
| `ProductCache.findById` | Redis by `product:v1:{id}` | Key namespace, TTL; no generic filtering queries |
| `ViewEventQueries.newestByDeviceAndDay` | Cassandra by `(device_id,event_day)` | Partition key, clustering order, size bounds |
| `RecommendationReader.findRelatedProductIds` | Neo4j from `Product.id` then edge traversal | Uniqueness/index on code, edge and result limits |

If a feature requires a new query that the current store cannot support efficiently, that is a signal to adjust storage/projection design and possibly add a **new port**. Never secretly implement an unindexed query and return the full list for the application service to filter in memory.

## 13. Testing Boundaries: Test What Callers Are Guaranteed

### 13.1. Unit Tests for Application Services

Use fake ports to verify:

- Blank product names are rejected before calling the store.
- `VERSION_CONFLICT` maps to the proper use case outcome.
- Cache timeouts fall back according to policy; source write errors are not masked.
- Results from `RecommendationReader` are bounded and never accidentally used as checkout prices.

Example:

```java
@Test
void renameRejectsBlankNameWithoutWriting() {
    ProductWriter writer = (id, name, version, requestId) -> {
        throw new AssertionError("must not write");
    };
    RenameProductService service = new RenameProductService(writer);

    assertThrows(
        IllegalArgumentException.class,
        () -> service.execute("P7", " ", 3L, "req-7")
    );
}
```

This test assumes JUnit 5 and `ProductWriter` being a functional interface as in section 3.

### 13.2. Contract Tests for Each Adapter

Fake ports cannot confirm whether CQL uses the right partition key or whether a MongoDB update enforces versions. Therefore, critical adapters require integration/contract tests against real engines in a test environment (using test containers depending on infrastructure). Worthwhile contracts to verify:

| Adapter | Valuable tests |
| --- | --- |
| MongoDB | Mapper round-trip; version conditions; uniqueness/idempotency; product and outbox committing/rolling back together |
| Redis | Key format, TTL, cache miss, corrupted data, outages; caller fallback behavior |
| Cassandra | Reads/writes by partition key and clustering order; result limits; retrying the same event ID |
| Neo4j | Cypher returns correct IDs, traversal limits, transactions, and versioned projection updates |
| Event flow | Duplicates, out-of-order delivery, replay after consumer outage, backfill, and propagation lag measurement |

You do not need integration tests for every trivial mapper line, but you must test **commitments that unit tests cannot prove**.

### 13.3. Testing Failure Scenarios Instead of Only Happy Paths

A practical test: let MongoDB commit the product + outbox, then shut down the Neo4j consumer. Verify that the application service returns a successful source write, events remain replayable, and projection lag is observable; when the consumer restarts, ensure it does not regress state when receiving duplicate or out-of-order events.

If a use case must return an error when a projection is stale, that contract must be documented and tested accordingly—not every use case has to accept eventual consistency.

## 14. Observability, Security, and Operations

The adapter boundary is the right place to collect **controlled technical signals**, while the application service records use case outcomes:

- Measure latency, timeouts, retries, driver errors, connection pools, and query failure rates **by operation type**; avoid attaching product/user IDs as high-cardinality metric labels.
- Propagate correlation IDs and trace spans across services, adapters, publishers, and consumers to locate bottlenecks. Never log passwords, Redis tokens, URIs containing secrets, or user payloads.
- Track unpublished outbox record counts, age of the oldest event, projection lag, cache hit/miss ratios, and version mismatch rates.
- Configure TLS, least-privilege accounts, and separate secret management per store; an adapter needing only read access should only have read permissions.
- Establish backup/restore and schema migration procedures for authoritative data; projections need rebuild plans with sufficient source retention rather than assuming event logs live forever.
- When users request data deletion, have a plan to propagate deletions to caches, graph projections, event stores, and replicas according to retention policies.

Do not turn every command inside an adapter into a debug log containing payloads, as doing so wastes resources and increases data-leak risks.

## 15. When Does Abstraction Become Excessive?

The port/adapter architecture is helpful when it makes **business boundaries clearer**. Signs of over-engineering include:

- Creating interfaces that merely forward a single method with no meaningful contract, substitution rationale, or testing value.
- Forcing MongoDB, Redis, Cassandra, and Neo4j into one generic `NoSqlRepository` with ambiguous `save` semantics.
- Making services pass `Bson`, `BoundStatement`, or `Cypher` across layers because the port fails to reflect actual needs.
- Hiding every important store property, misleading callers into thinking transactions, pagination, and consistency are identical.
- Returning `null` for all errors to keep interfaces “simple,” losing the distinction between business errors and infrastructure failures.

A thin adapter—or even a direct repository—can be chosen if the system is small with modest requirements. But when a use case spans multiple read sources, multiple consistency strategies, or needs driver/schema evolution, **behavior-oriented ports** help control the scope of change.

## 16. Exercise: Designing Integration Boundaries for a Use Case

A Java system has three use cases:

1. `GET /products/{id}` returns a product; prefers Redis but can fall back to MongoDB if the cache fails.
2. `PATCH /products/{id}/name` renames with `expectedVersion`; after commit, invalidates cache and updates the name in the graph.
3. `GET /devices/{id}/views?day=...` returns up to 50 newest views for a day from Cassandra.

**Tasks:**

1. Draw a diagram of appropriate application services, ports, and adapters, showing who depends on whom.
2. Write Java contracts for the three use cases, including outcomes, input preconditions, and query limits.
3. Indicate where the rename transaction lives and explain why Redis/Neo4j cannot be rolled back by a MongoDB transaction.
4. Design a `ProductRenamed` message containing `eventId`, `productId`, `aggregateVersion`, `name`; state how the consumer avoids applying older versions.
5. List 3 critical tests covering Redis disconnection, MongoDB version conflict on update, and duplicate events at the consumer.

**Reference solution outline:**

```mermaid
flowchart LR
    Controller["HTTP Adapter"] --> Get["GetProductService"]
    Controller --> Rename["RenameProductService"]
    Controller --> Views["GetDeviceViewsService"]

    Get --> CachePort["ProductCache Port"]
    Get --> ReadPort["ProductReader Port"]
    Rename --> WritePort["ProductWriter Port"]
    Views --> ViewsPort["ViewEventQueries Port"]

    CachePort --> Redis["Redis Adapter"]
    ReadPort --> MongoRead["MongoDB Read Adapter"]
    WritePort --> MongoWrite["MongoDB Write + Outbox Adapter"]
    ViewsPort --> Cassandra["Cassandra Adapter"]

    MongoWrite --> Publisher["Outbox Publisher"]
    Publisher --> Consumer["Idempotent Projection Consumer"]
    Consumer --> Neo4j["Neo4j Projection"]
    Consumer --> Redis
```

- `GetProductService` uses cache-aside, treating cache unavailability as a trigger to read the source; it must record cache errors, maintain proper timeouts, and not mask source errors.
- `RenameProductService` validates inputs/permissions; the source write port ensures the MongoDB document and outbox commit together. An asynchronous consumer then handles Redis invalidation and Neo4j updates by event ID/version.
- `GetDeviceViewsService` enforces `limit <= 50` and requires callers to supply both day and device; the Cassandra adapter uses the proper partition key.
- Key tests: Redis fallback returns data from MongoDB; a version-mismatched update writes no event; an event with `version=12` arriving after `version=13` does not revert the graph to an older state.

## 17. Key Takeaways

- **Application services orchestrate use cases and business rules; adapters handle drivers, queries, mapping, connections, and technical errors.**
- **Ports are behavioral contracts** and should express identifiers, outcomes, bounds, version conflicts, consistency, and retryability rather than mimicking generic CRUD across all stores.
- **MongoDB, Redis, Cassandra, and Neo4j differ in access models.** Adapters must leverage each store's strengths without leaking driver details into domain/application code.
- **Transactions have clear boundaries.** MongoDB writes and outbox records can share a transaction where supported by the environment; updating Redis, Neo4j, or Cassandra afterward requires separate coordination mechanisms.
- **Errors and stale data are part of the contract.** Distinguish not-found, conflict, transient dependency failure, and unknown write outcomes; use bounded retries and idempotency.
- **Test from the contract outward:** unit test use cases with fake ports, run contract/integration tests for drivers/schemas, and test synchronization failures on realistic flows.
