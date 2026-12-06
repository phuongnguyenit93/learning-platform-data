# Reading by Key and Representing Not-Found Cases

In the **DATA_PERSISTENCE_NON_RELATIONAL_ACCESS** module, a Java application performs read/write operations across multiple NoSQL storage models: MongoDB (document), Redis (key-value), Cassandra (wide-column), and Neo4j (graph). A fundamental operation is **reading by key** (*lookup by key*): knowing the identifier of a record or entity and wanting to retrieve its corresponding data.

For example, the API `GET /orders/{orderId}` must determine whether an order exists within the customer or tenant scope permitted to access it. In Java, you should not collapse every absence of data into the same `null` value. There are at least three distinct outcomes to differentiate:

1. **Found:** the record exists and its data can be returned, even if some optional fields are missing.
2. **Not found:** the read operation completed validly at an authoritative source, and no record matched the key and access conditions.
3. **Indeterminate (read failure/unknown):** the operation failed due to timeout, connection failure, authentication failure, data deserialization error, or other incident. In that case, you cannot conclude whether the record exists or not.

Each driver signals *not found* differently, while the meaning of the result depends on **key type, data model, TTL, index, consistency, topology, and cache**. This lesson focuses on designing a sound read path and representing outcomes clearly in a Java application.

## 1. How Does Key Lookup Differ from Search?

**Key lookup** takes an identifier input designed to pinpoint a single entity or a small group of data directly: MongoDB `_id`, Redis key, Cassandra partition/primary key, or an indexed identifier property in Neo4j. **Search** can filter by content, time, and status, returning multiple elements.

| System | Common locator for lookup | Condition for efficient access | Common not-found signal |
| --- | --- | --- | --- |
| **MongoDB** | `_id` or unique indexed field; may include `tenantId` condition | `_id` type must match (String, ObjectId, UUID/Binary...), query uses an appropriate index | `find(...).first() == null` |
| **Redis** | Key by convention, e.g., `order:view:<tenant>:<id>` | Knowing the exact key, data type, and codec/serializer | `GET` returns null/nil when the key does not exist |
| **Cassandra** | Full partition key, plus clustering columns when reading a single row | CQL `WHERE` matches primary key schema and access pattern | `ResultSet.one() == null` if no row exists |
| **Neo4j** | Stable identifier property of a node; with index/constraint | Cypher `MATCH` by business ID and appropriate scope | Query returns no records |

**No data matching a filter condition** does not always mean the root entity does not exist. For example, a Cypher query searching for "an order with at least one item" returning 0 records could happen because the order exists but has no `HAS_ITEM` relationship yet. Likewise, reading a Redis cache and finding no key only proves a **cache miss**, not that the primary data was deleted.

### 1.1. A Running Example

Suppose the Java domain model is:

~~~java
import java.time.Instant;
import java.util.UUID;

record OrderView(
    UUID orderId,
    String tenantId,
    String status,
    Instant createdAt
) {}
~~~

Each storage option must clearly answer:

- **Key:** What types store `tenantId` and `orderId`; what condition isolates data between tenants?
- **Result:** Which record defines that `OrderView` exists, and which fields are allowed to be absent?
- **Errors:** Do read failures throw exceptions, return a separate error state, or get mistakenly turned into `Optional.empty()`?
- **Authoritative source:** Is data read from the primary store or merely a cache/projection that can lag?

In the examples below, assume `orderId` is a UUID **stored as a canonical string** in MongoDB and Neo4j, stored as a native UUID in Cassandra, and used as a string segment in Redis keys. That is an illustrative choice, not a universal requirement; a real application must follow its deployed data representation.

## 2. Designing Stable Keys Before Calling the Driver

A `getById` is only correct if callers and writers agree on **the key-construction rules**. For instance, the string `"a-b"` cannot find a record stored as a BSON ObjectId or Binary UUID merely by having the same textual content.

### 2.1. Normalizing Identifiers and Scope

In a multi-tenant API, the logical key is usually `(tenantId, orderId)`. `tenantId` should be obtained from the trusted authentication/authorization context rather than directly trusting a query parameter from the client.

~~~java
record OrderKey(String tenantId, UUID orderId) {
    OrderKey {
        if (tenantId == null || tenantId.isBlank()) {
            throw new IllegalArgumentException("tenantId is required");
        }
        java.util.Objects.requireNonNull(orderId, "orderId");
    }
}
~~~

Some physical storage choices:

| Store | Physical key example | Notes |
| --- | --- | --- |
| MongoDB | `_id = "f4e..."`, field `tenantId` | `_id` is unique only within a collection; add a tenant filter to queries to restrict access. If `orderId` is unique only within a tenant, use a compound unique index or encoded compound ID. |
| Redis | `order:view:shop-a:f4e...` | Follow naming conventions, escape segments if they contain delimiters; enforce key-length limits and TTL rules. |
| Cassandra | `PRIMARY KEY ((tenant_id, order_id))` | Both parts of the partition key must be provided; do not expect efficient queries when only `order_id` is known. |
| Neo4j | `(:Order {tenantId: "shop-a", id: "f4e..."})` | Index or uniqueness constraint on the identifier combination; avoid relying on internal node IDs, which may change. |

Fields like email, phone number, or external order codes can change or be reused. If used as keys, define normalization, uniqueness, and migration policies. For public identifiers, distinguish **malformed input** (which may return HTTP 400) from a **valid key that does not exist** (which may return HTTP 404).

### 2.2. Do You Need the Full Key or Only Part of It?

MongoDB can look up by `_id`, Redis needs the exact key, Cassandra usually needs the full partition key per schema, and Neo4j needs an appropriately indexed property pattern. A seemingly identical `findByOrderId` method in Java may require different data structures in each system.

**Reading a single row** and **reading a multi-row partition** are two different API shapes in Cassandra. If the partition key is `customerId` and the clustering key is `createdAt`, querying by `customerId` returns multiple orders; if you want a single order by `orderId`, you need an order-ID lookup table or an additional schema-aligned key.

Do not use `LIMIT 1` to mask multiple records sharing the same logical key when a uniqueness constraint is actually needed. It is better to design keys/constraints accurately and check for duplicate data errors in systems that support them.

## 3. MongoDB: Absent Document vs. Absent Field

The MongoDB Java Sync Driver provides `find(filter).first()`, which returns `null` when **no document matches the filter**. This is a valid not-found case, unlike connection or server errors, which typically throw an exception.

### 3.1. Reading by ID with the MongoDB Java Driver

~~~java
import com.mongodb.client.MongoCollection;
import com.mongodb.client.model.Filters;
import org.bson.Document;

import java.util.Optional;

// mongoOrders: MongoCollection<Document> obtained from MongoDatabase.
Optional<Document> findMongoOrder(
        MongoCollection<Document> mongoOrders, OrderKey key) {
    Document document = mongoOrders.find(
        Filters.and(
            Filters.eq("_id", key.orderId().toString()),
            Filters.eq("tenantId", key.tenantId())
        )
    ).first();

    return Optional.ofNullable(document);
}
~~~

The method returns `Optional.empty()` if the query completes successfully with no document. On network, authentication, or server timeout errors, **let the exception propagate** to the error-handling layer. Never write `catch (Exception e) { return Optional.empty(); }`, as that turns a system outage into a false "order does not exist" message.

MongoDB has an index on `_id` by default. When querying both `_id` and `tenantId`, the database can use the `_id` index to locate the candidate and then check the tenant; you should still verify `explain` and query cost against real data. If the application uses `ObjectId` or Binary UUID for `_id`, adjust the `Filters.eq` value type accordingly.

### 3.2. Document Found, Field Missing

Consider two documents:

~~~javascript
// Document A: couponCode field does not exist.
{ _id: "order-1", tenantId: "shop-a", status: "NEW" }

// Document B: couponCode field exists with BSON null.
{ _id: "order-2", tenantId: "shop-a", status: "NEW", couponCode: null }
~~~

`document.get("couponCode") == null` can be true in **both cases**. To distinguish an absent field from a field set to `null`, also use `document.containsKey("couponCode")`. And to determine whether the document itself exists, first check whether **the entire `document` is `null`**.

~~~java
Document doc = mongoOrders.find(Filters.eq("_id", id)).first();
if (doc == null) {
    // No document matches the key.
} else if (!doc.containsKey("couponCode")) {
    // Document exists, couponCode field is absent.
} else if (doc.get("couponCode") == null) {
    // Document exists, couponCode field holds BSON null.
} else {
    // Document and field both have values.
}
~~~

A missing or mistyped required field is a **data/serialization error** under the domain contract, and should not silently become "order not found". For instance, if `status` is required, `doc.getString("status")` returning `null` should be handled via schema migration rules or by raising an error.

### 3.3. Projections and Conditional Reads

If an API only needs `id`, `status`, and `createdAt`, a projection can reduce returned data:

~~~java
var doc = mongoOrders
    .find(Filters.and(
        Filters.eq("_id", key.orderId().toString()),
        Filters.eq("tenantId", key.tenantId())))
    .projection(com.mongodb.client.model.Projections.include(
        "_id", "status", "createdAt"))
    .first();
~~~

A returned document lacking a field because **a projection excluded it** does not mean that field is absent in the database. Therefore, DTOs used for lookups should have explicit contracts matching the requested field list, avoiding reusing a full-document mapper on an incomplete projection.

In a replica set or sharded cluster, read preference, read concern, and routing paths can affect visibility of newly written data. A lookup failing to see a document on a read source may mean **the new record is not yet visible** under a configuration that allows stale reads. Do not jump immediately to "permanently deleted".

## 4. Redis: Absent Key vs. Cache Miss, Missing Field, and Error

Redis is particularly well suited for key-based reads when the API already knows the key. However, a `GET` command knows nothing about Java's `OrderView`; it merely reads the String value at the key and the client decodes it.

### 4.1. `GET` with Lettuce

~~~java
import io.lettuce.core.api.StatefulRedisConnection;
import java.util.Optional;

Optional<String> findRedisString(
        StatefulRedisConnection<String, String> redis,
        String key) {
    String encoded = redis.sync().get(key);
    return Optional.ofNullable(encoded);
}
~~~

Suppose keys follow the convention `order:view:shop-a:<uuid>` and the String codec uses UTF-8. When the key does not exist or its TTL has expired, Redis returns nil, and a typical sync client returns Java `null`. If the stored value is the literal string `"null"`, the result is **the String `"null"`**, not an absent key. If the key holds a data type other than String, `GET` may raise a type error (*WRONGTYPE*) instead of returning null.

If `GET` is used for a **cache**, `Optional.empty()` is only a **cache miss**. You must read the authoritative data source before concluding `NotFound` for the order.

### 4.2. Redis Hash: Distinguishing Key and Field

With an order stored as a Hash:

~~~text
HSET order:view:shop-a:123 status NEW total 123456
HGET order:view:shop-a:123 status   # "NEW"
HGET order:view:shop-a:123 coupon   # nil if coupon field is absent
HGETALL order:view:shop-a:123      # map of existing fields
~~~

`HGET` returns nil when the field does not exist, even when **the entire Hash key does not exist**. Similarly, `HGETALL` returns an empty map if the key is absent; checking for an "empty map" works to detect a missing required projection, but does not tell you why the data is absent.

Do not run `EXISTS key` followed by `GET key` expecting both commands to always see the same state: TTL expiration, eviction, or concurrent writes/deletes can alter the key between the two requests. If you genuinely need an atomic snapshot across multiple fields/keys, use commands/methods with appropriate atomicity guarantees for the deployment model and Redis Cluster.

### 4.3. Value Conventions and Negative Caching

If the cache stores JSON, use an explicit envelope or codec contract:

~~~json
{
  "schemaVersion": 1,
  "orderId": "11111111-1111-1111-1111-111111111111",
  "status": "NEW",
  "createdAt": "2026-11-29T09:30:00Z"
}
~~~

Do not assume that `GET` returning a non-empty String means a valid record. Malformed JSON, missing required fields, or a schema version unsupported by the reader are **decoding errors or invalid cache entries**. You can discard the corrupt cache entry and fall back to reading the primary source while recording metrics for investigation.

**Negative caching** is the technique of caching a "no record found" result briefly to avoid repeating expensive lookups. You must clearly distinguish a `NOT_FOUND` sentinel from real data payloads via an envelope type or a separate namespace; set a short TTL and define invalidation when a record is newly created. Otherwise, users may receive 404 responses for several seconds after an order was successfully created.

`eviction`, lagging Redis replicas, or asynchronous cache updates can all cause read values to be missing or stale. A cache layer is not responsible for making the final determination on primary-record existence unless the system contract grants it that authority.

## 5. Cassandra: Reading with the Full Partition Key and Checking the Row

Cassandra orients queries around **partition keys and clustering columns**. A `SELECT` call without enough keys may be rejected or fail to hit a direct read path. Design the schema around the lookup before writing the DAO.

### 5.1. Table by Identifier Key

~~~sql
CREATE TABLE order_by_id (
    tenant_id  text,
    order_id   uuid,
    status     text,
    created_at timestamp,
    PRIMARY KEY ((tenant_id, order_id))
);
~~~

With composite partition key `(tenant_id, order_id)`, the value pair identifies the partition/row. Read path:

~~~sql
SELECT tenant_id, order_id, status, created_at
FROM order_by_id
WHERE tenant_id = ?
  AND order_id = ?;
~~~

You cannot assume `WHERE order_id = ?` alone will look up rows quickly across the table, because `order_id` is only **one part of the composite partition key**. If the API looks up orders globally by order ID, adjust the key or add a suitable lookup table; duplicating data by access pattern requires a synchronization strategy.

### 5.2. Java Driver: `Row == null`

~~~java
import com.datastax.oss.driver.api.core.CqlSession;
import com.datastax.oss.driver.api.core.cql.PreparedStatement;
import com.datastax.oss.driver.api.core.cql.Row;
import java.util.Optional;

// Statements should be prepared once at the adapter layer.
final class CassandraOrderReader {
    private final CqlSession session;
    private final PreparedStatement findByKey;

    CassandraOrderReader(CqlSession session) {
        this.session = session;
        this.findByKey = session.prepare(
            "SELECT tenant_id, order_id, status, created_at " +
            "FROM order_by_id WHERE tenant_id = ? AND order_id = ?"
        );
    }

    Optional<OrderView> find(OrderKey key) {
        Row row = session.execute(
            findByKey.bind(key.tenantId(), key.orderId())
        ).one();
        if (row == null) return Optional.empty();

        String status = row.getString("status");
        if (status == null) {
            throw new IllegalStateException("Order status missing");
        }
        return Optional.of(new OrderView(
            row.getUuid("order_id"),
            row.getString("tenant_id"),
            status,
            row.getInstant("created_at")
        ));
    }
}
~~~

Here `one() == null` means **no row** in a valid result. When `row` exists but `status` is null, that is a data error in this example, **not a missing record**. You can use `row.isNull("field")` to check for null before calling primitive getters.

`session.execute(...)` can throw exceptions on timeouts, insufficient replicas, authorization failures, protocol errors, or server errors. Do not turn these errors into `Optional.empty()`. In particular, a read timeout does not permit concluding that the record does not exist.

### 5.3. Consistency, TTL, and Tombstones

Cassandra has per-operation consistency levels; the chosen read/write levels, replication factor, and replica health determine the guarantee of observing recent writes. If a read runs at a level permitting stale data, a "not found" result may reflect **replicas that have not yet received the write**. For invariants requiring read-after-write, design consistency around the requirement rather than just increasing timeouts.

TTLs and deletions create expired states/tombstones. When data expires via TTL, `SELECT` may return no row logically even before compaction physically reclaims disk space. That is not a driver error. If the application needs to distinguish "never existed" from "was deleted", it must store **business state/logical tombstones** in an authoritative store or deletion events; `SELECT` alone does not report existence history.

For tables with clustering columns, distinguish querying a multi-row partition from querying a specific single row. Calling `one()` on a query that can return multiple rows grabs **one** row and hides a design error if the service intended to look up a unique entity.

## 6. Neo4j: No Record vs. Node Missing a Property

In Neo4j, applications typically use **business keys** on node properties and Cypher `MATCH`. Avoid using internal node IDs as stable IDs across the data lifecycle. To prevent duplicate identifiers within a tenant, create a uniqueness constraint supported by your Neo4j version:

~~~cypher
CREATE CONSTRAINT order_tenant_id_unique IF NOT EXISTS
FOR (o:Order)
REQUIRE (o.tenantId, o.id) IS UNIQUE;
~~~

### 6.1. Java Driver: Check for a Record Before Reading

~~~java
import org.neo4j.driver.Driver;
import org.neo4j.driver.Values;
import java.util.Optional;
import java.util.UUID;

Optional<OrderView> findNeo4jOrder(
        Driver driver, OrderKey key) {
    try (var session = driver.session()) {
        return session.executeRead(tx -> {
            var result = tx.run(
                "MATCH (o:Order {tenantId: $tenantId, id: $orderId}) " +
                "RETURN o.id AS id, o.tenantId AS tenantId, " +
                "       o.status AS status, o.createdAt AS createdAt",
                Values.parameters(
                    "tenantId", key.tenantId(),
                    "orderId", key.orderId().toString()
                )
            );

            if (!result.hasNext()) {
                return Optional.<OrderView>empty();
            }
            var row = result.next();
            if (row.get("status").isNull()) {
                throw new IllegalStateException("Order status missing");
            }
            return Optional.of(new OrderView(
                UUID.fromString(row.get("id").asString()),
                row.get("tenantId").asString(),
                row.get("status").asString(),
                row.get("createdAt").asZonedDateTime().toInstant()
            ));
        });
    }
}
~~~

The example assumes `o.createdAt` is stored as a Neo4j `datetime` with timezone/offset compatible with the driver's `asZonedDateTime()`, and that `driver` is already initialized. If actual data stores timestamps as strings or epoch numbers, a different mapper is needed. A read path using `executeRead` can retry transactions on transient errors per driver policy; the callback should have no external side effects.

`result.hasNext() == false` means **the query returned no records**. Conversely, a query that finds the node but lacks the `status` property still returns a record with a null value; do not convert it to `Optional.empty()` if `status` is a required field. `single()` can be used when exactly one record is certain, but that API throws an exception if the cardinality is not exactly one; checking `hasNext()` clearly expresses the not-found case.

### 6.2. Be Careful with Relationship Patterns

Example:

~~~cypher
MATCH (o:Order {id: $orderId})-[:HAS_ITEM]->(i:OrderItem)
RETURN o, collect(i) AS items;
~~~

Receiving no result could mean **the order does not exist** or **the order exists but has no `HAS_ITEM` relationships**. If you need to represent an empty order, start from the order node and use `OPTIONAL MATCH`:

~~~cypher
MATCH (o:Order {tenantId: $tenantId, id: $orderId})
OPTIONAL MATCH (o)-[:HAS_ITEM]->(i:OrderItem)
RETURN o, collect(i) AS items;
~~~

Now the query can still return node `o` even when `items` is an empty list. Only having zero records is sufficient to conclude the node for the key is missing. Also check indexes/constraints and tenant conditions at the starting point; graph traversal can become expensive if starting from the wrong anchor.

## 7. Representing Outcomes in Java Architecture

The goal of the repository layer is to separate **record existence** from **individual field values** and **technical errors**. A simple contract:

~~~java
import java.util.Optional;

interface OrderReader {
    // Returns Optional.empty() only when the lookup completes and no order exists.
    // DB, decode, timeout errors... are reported via appropriate exceptions.
    Optional<OrderView> findByKey(OrderKey key);
}
~~~

In the service layer, map only a completed lookup to `Optional`:

~~~java
Optional<OrderView> order = reader.findByKey(key);
if (order.isEmpty()) {
    // Not-found business branch.
} else {
    OrderView view = order.orElseThrow();
    // Record present; fields must still satisfy the DTO contract.
}
~~~

With `Optional<OrderView>`, **do not pass `null` to `Optional.of(null)`**; Java throws `NullPointerException`. `Optional.ofNullable(value)` is only appropriate when `null` from the driver genuinely means "no record", not to mask null required fields or decoder failures.

### 7.1. When Is `Optional` Not Enough?

If the API must distinguish multiple business states, use an explicit **result type**:

~~~java
sealed interface LookupResult<T>
    permits LookupResult.Found, LookupResult.NotFound {

    record Found<T>(T value) implements LookupResult<T> {
        public Found {
            java.util.Objects.requireNonNull(value);
        }
    }

    record NotFound<T>() implements LookupResult<T> {}
}
~~~

When an infrastructure error occurs, you can let a dedicated exception bubble up to an **error boundary**, or add an `Unavailable`/`Failure` variant if the contract requires returning errors as values. Do not use `NotFound` as the default fallback for all exceptions, as that breaks observability and retry handling.

In reactive programming, verify your stack's conventions: a publisher **completing empty** can represent not found, while errors must travel through the error channel. Do not use operators that catch all errors and convert them to empty if the API must distinguish "record absent" from "database outage".

### 7.2. Distinguishing an Absent Record from Malformed Data

A mapper can classify inputs as follows:

| Driver input | Java outcome | Meaning |
| --- | --- | --- |
| No document/row/record or Redis nil at the **authoritative source** | `Optional.empty()` or `NotFound` | Lookup succeeded, no data for key |
| Record present with optional field missing | `Optional.of(DTO)` with optional field handled per rules | Record exists |
| Record present but missing a required field | Mapping/schema exception or separate `InvalidData` result | Corrupt/incompatible data |
| Timeout, permission, handshake, connection error | Technical exception or `Unavailable` | Indeterminate whether record exists |
| Redis cache miss | Internal cache miss; continue lookup at primary source | No conclusion yet on primary record |

If the system needs to express "deleted" separately, store a `DELETED` status or deletion event in a trusted store. `null` from a query does not distinguish whether a record never existed or was previously deleted.

## 8. Exposing Lookup Results in a REST API

In an HTTP API, `404 Not Found` is usually appropriate when the key is valid but **no accessible resource exists** under the contract. `200 OK` fits when the record is found; `204 No Content` is not the standard way to indicate "resource missing" on a get-by-ID endpoint.

Spring Web MVC example:

~~~java
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.RestController;
import java.util.UUID;

@RestController
final class OrderController {
    private final OrderReader reader;
    private final TenantContext tenantContext;

    OrderController(OrderReader reader, TenantContext tenantContext) {
        this.reader = reader;
        this.tenantContext = tenantContext;
    }

    @GetMapping("/orders/{orderId}")
    ResponseEntity<OrderView> getOrder(@PathVariable UUID orderId) {
        OrderKey key = new OrderKey(
            tenantContext.currentTenantId(), orderId
        );
        return reader.findByKey(key)
            .map(ResponseEntity::ok)
            .orElseGet(() -> ResponseEntity.notFound().build());
    }
}
~~~

`TenantContext` here is an application abstraction extracting the tenant from authenticated credentials, not a built-in Spring class; applications implement it according to their authorization mechanism. When the path string cannot be parsed as a UUID, Spring typically handles it as an invalid request error, fitting HTTP 400 depending on handler configuration. For database exceptions, the system should have an error handler returning an appropriate code such as 503 for temporary unavailability instead of letting exceptions turn into 404.

### 8.1. Mapping Scenarios to API Behavior

| Scenario | Possible behavior | Explanation |
| --- | --- | --- |
| Malformed key | `400 Bad Request` | Client must fix input |
| Valid key, lookup at authoritative source finds nothing | `404 Not Found` | Resource not found within permitted scope |
| Resource deleted and API policy keeps a business tombstone | `404` or `410 Gone` per contract | Choose `410` only when **certain** the resource existed and was deleted |
| Unauthenticated user | `401 Unauthorized` | Authentication required per security contract |
| Unauthorized user | `403 Forbidden`, or `404` to avoid leaking existence | Consistent security decision; do not leak cross-tenant existence via response differences |
| Datastore timeout or unavailable | `503 Service Unavailable` / suitable 5xx | Do not conclude "does not exist"; client may retry per policy |
| Record has corrupt required field | 5xx or classified internal error | Data/schema needs fixing, do not convert to 404 |

The HTTP codes above are design guidelines and should align with existing API contracts. If data comes only from a projection or cache, a miss there must **not automatically** produce an HTTP 404.

## 9. Reading Through Cache, Projections, and Eventual Consistency

A NoSQL architecture often coordinates multiple stores: MongoDB as the primary store for orders, Redis caching quick views, Cassandra storing customer read tables, and Neo4j serving relationships. Here, **"not found" in one store does not prove the entire system lacks the order**.

### 9.1. Proper Cache-Aside Flow

~~~mermaid
flowchart TD
    A["GET /orders/{id}"] --> B["Redis GET cache key"]
    B --> C{"Valid cache hit?"}
    C -->|Yes| D["Return cached data per freshness policy"]
    C -->|No| E["Read authoritative store"]
    E --> F{"What did primary source return?"}
    F -->|Found| G["Write cache with TTL and return record"]
    F -->|Not found| H["Return NotFound; optionally short-term negative-cache"]
    F -->|Error / timeout| I["Report error; do not infer NotFound"]
~~~

Java pseudocode:

~~~java
Optional<OrderView> findOrderWithCache(OrderKey key) {
    try {
        Optional<OrderView> cached = cache.read(key);
        if (cached.isPresent()) return cached;
    } catch (CacheReadException ex) {
        // Best-effort policy: record metrics and continue reading primary source.
        metrics.cacheReadFailure();
    }

    // Only the primary source determines NotFound in this flow.
    Optional<OrderView> source = orderSource.findByKey(key);

    if (source.isPresent()) {
        try {
            cache.write(key, source.orElseThrow(), CACHE_TTL);
        } catch (CacheWriteException ex) {
            metrics.cacheWriteFailure();
        }
    }
    return source;
}
~~~

This is pseudocode illustrating policy; `cache`, `orderSource`, `metrics`, and `CACHE_TTL` are application abstractions. This logic **does not by itself solve race conditions**: a record could be deleted between when the primary source returns data and when the cache writes; you need suitable TTLs, post-write invalidation, versioning, or synchronization aligned with required consistency.

If the cache uses negative entries, `cache.read` cannot return just `Optional<OrderView>` if you need to distinguish "cache does not have key" from "cache knows NotFound". Use a dedicated envelope/result such as `CacheHit<OrderView>`, `NegativeHit`, and `CacheMiss`, with clear TTL and invalidation policies.

### 9.2. Unupdated Projections

Suppose an order is created in MongoDB, and then an asynchronous event updates Cassandra `orders_by_customer` and the Neo4j graph. For a few seconds, reads from Cassandra or Neo4j may not see the new order; that is **projection lag**.

If an API requires confirming a newly created order, read back from the authoritative source or use a properly designed **read-your-writes** mechanism. If the API advertises eventual consistency, it can display a syncing status or last-synced metadata. Never treat an empty projection result as proof that the order does not exist in the primary source.

### 9.3. How Read Consistency Affects Reliability of NotFound

| Store | What to inspect when a read finds no record |
| --- | --- |
| MongoDB | Read preference/read concern, primary/secondary, write concern, and replication lag |
| Redis | TTL, eviction, cache invalidation, replicas, and whether cache can be rebuilt |
| Cassandra | Consistency level, replication factor, replica health, TTL/tombstones, and partition-key query path |
| Neo4j | Routing/read replicas, transactions/bookmarks when read-after-write is needed, and graph projection status |

To return `NotFound` with strong guarantees, you must prove that the configured read source and consistency level satisfy the **specific business contract**. There is no single consistency level optimal for all read paths; product recommendation lists can tolerate lag, whereas access control or inventory checks typically require stricter policies.

## 10. Read Errors, Retries, and Operational Observability

Reads are usually idempotent in the sense of not mutating data, yet retries still consume resources and can overload a struggling cluster. Classify exceptions, set **deadlines**, bound retry counts, use jittered backoff where appropriate, and avoid retrying non-recoverable errors like missing permissions.

| Event | Treat as NotFound? | Appropriate action |
| --- | --- | --- |
| Query completes with no record at authoritative source | Yes, per consistency contract | Return missing-record outcome |
| Timeout waiting for response | No | Classify as transient error, bounded retry/record metrics |
| Connection refused, cluster unavailable | No | Detect incident, circuit breaker if present, return service error |
| Auth/ACL error | No | Check credentials/permissions, do not retry indefinitely |
| JSON/BSON/CQL/Bolt decode error | No | Record incompatible data/schema, handle per contract |
| Cache key expired TTL | No, if cache is not authoritative | Fall back to primary source, track cache hit/miss |
| Replica/secondary lacks new data | May observe temporary NotFound | Review consistency level, routing, and read-after-write needs |

To analyze the system, measure separately:

- `lookup_found_total`: successful lookups returning a record.
- `lookup_not_found_total`: successful lookups finding no record for the key.
- `lookup_error_total` with technical error classification labels; do not attach raw IDs as metric labels due to high cardinality.
- `lookup_latency` by backend and operation, prioritizing p95/p99.
- `cache_hit_total`, `cache_miss_total`, and `cache_error_total` so cache misses are not conflated with primary-source NotFound.

In logs, you can record correlation ID, backend, operation, and error category; **do not log full sensitive payloads** or tenant/order keys in ways that leak data. Along a request path, logging the same error multiple times across layers creates noise; establish a clear responsibility boundary for logging.

## 11. Testing Lookup Design

A `findByKey` function must be tested for both **negative outcomes** and **real failures** with corresponding drivers/configurations, not just the happy path:

| Scenario | Expected outcome |
| --- | --- |
| Valid, existing ID | `Found` / `Optional.of(view)`, fields mapped accurately |
| Valid ID that has never existed | `NotFound` / `Optional.empty()`, API 404 per contract |
| ID exists in tenant A, request from tenant B | Must not return tenant A's data; status 403/404 per policy |
| MongoDB document missing an optional field | Still Found with optional field handled properly |
| Cassandra has Row but `status` is null violating schema | Data error reported, does not return NotFound |
| Redis cache key TTL expired | Falls back to primary source; does not conclude 404 from cache miss |
| Neo4j Order has node but no `HAS_ITEM` | Returns Order with empty items if contract allows, using `OPTIONAL MATCH` |
| Connection loss or timeout to primary source | Returns appropriate 5xx error; does not return `Optional.empty()` |
| Cache has payload with wrong version/codec | Does not return corrupt value; reports error or drops entry and reads primary source |
| Create order then immediately read via replica/projection | Observes advertised consistency level, does not assume instant sync |
| Concurrent create/delete and GET | Result matches policy; never returns another tenant's data or stale cache past TTL |

Run integration tests against a MongoDB replica set if using read preferences/transactions, Redis Cluster if using hash slots, multi-replica Cassandra if requiring consistency, and an appropriate Neo4j topology when using routing/bookmarks. Single-node database tests verify only part of the behavior.

### 11.1. Example Test Distinguishing Missing vs. Failure

~~~java
// Repository-layer unit test pseudocode; fakeBackend is illustrative only.
var key = new OrderKey("shop-a", orderId);

fakeBackend.returnNoRecord();
assert reader.findByKey(key).isEmpty();

fakeBackend.throwTimeout();
assertThrows(DataAccessTimeoutException.class,
             () -> reader.findByKey(key));
~~~

The key check is that **a timeout must not be turned into empty**. In integration tests, use real driver exceptions and map them to appropriate system errors; the example above uses illustrative test names, not APIs built into every stack.

## 12. Applied Exercise: Order Lookup API Across Four Stores

A Java system uses MongoDB as the primary source for orders, Redis for key-based caching, Cassandra for an `order_by_id` table serving certain distributed queries, and Neo4j for relationships among Order, Customer, and Item. The API requires `GET /orders/{orderId}` supporting multi-tenancy.

Design the solution in these steps:

1. **Choose key formats:** create an `OrderKey` type and define how UUID and tenant are stored in MongoDB, Redis, Cassandra, and Neo4j.
2. **Write four lookup functions:** each explicitly returning Found/NotFound while surfacing technical errors; clarify whether Redis is only a cache or an authoritative source in each flow.
3. **Test missing-field cases:** MongoDB missing `couponCode`, Cassandra missing `status`, Neo4j lacking a `HAS_ITEM` relationship; decide behavior for each case.
4. **Design REST mapping:** malformed ID, non-existent key, cross-tenant data, database timeout, and corrupt schema must each be handled distinctly.
5. **Add cache-aside:** demonstrate that a cache miss reads MongoDB, with TTL, invalidation, and negative-cache handling when creating a new order.
6. **Test eventual consistency:** simulate delayed update events reaching Cassandra/Neo4j and specify which APIs are permitted to return unsynchronized state.

Evaluate the result by data correctness and **the semantics of not-found**, not merely the count of successful requests. An API that returns 404 as soon as Redis times out may seem "fast", but it mixes infrastructure failure with a wrong business conclusion.

## 13. Key Principles to Remember

Reading by key is syntactically simple, yet correctness depends on **the identifier model, read source, schema, and data visibility**. MongoDB returns `null` when `first()` finds no document; Redis returns nil when a key or hash field does not exist; Cassandra returns no `Row` when a query has no matching row; Neo4j returns no `Record` when `MATCH` finds no match. **No record**, **record missing a field**, **cache miss**, and **read error** are distinct situations.

In Java, express `NotFound` explicitly using `Optional` or a dedicated result type, let timeouts/exceptions follow the error-handling path, derive tenant and ID from trusted sources, and only map to HTTP 404 with proper evidence from an authoritative source. This keeps MongoDB, Redis, Cassandra, and Neo4j serving business-consistent APIs even when data is cached, replicated, or synchronized asynchronously.
