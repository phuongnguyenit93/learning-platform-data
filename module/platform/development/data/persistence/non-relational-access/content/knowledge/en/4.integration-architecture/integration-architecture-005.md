# Encapsulating Queries, Type Conversion, and Error Mapping

## Learning Objectives

After this lesson, you will be able to:

- Design data-access boundaries so Java business code does not depend on MongoDB, Redis, Cassandra, or Neo4j syntax.
- Encapsulate queries by intended purpose: access keys, result limits, tenant filters, pagination, and timeouts.
- Convert cleanly and safely between domain models and BSON documents, Redis values, Cassandra rows, and Neo4j records.
- Distinguish empty results, malformed data, constraint violations, infrastructure failures, and unknown write outcomes.
- Design retry policies, idempotency, logging, and tests suited to each read/write operation.

## 1. Three Concerns to Separate

The **DATA_PERSISTENCE_NON_RELATIONAL_ACCESS** module examines how Java applications access NoSQL stores across document, key-value, wide-column, and graph models. Each system has its own query syntax, data types, indexes, and consistency guarantees. This raises an architectural question: **How can storage be swapped while preserving the meaning of business operations?**

Suppose an API receives a request to fetch an order belonging to the current store. The business needs to know which orders may be read and how results should be interpreted. MongoDB needs BSON filters; Redis needs keys and codecs; Cassandra needs CQL following partition keys; Neo4j needs Cypher and projections from nodes/relationships. If application services write all these operations directly, schema or driver changes ripple throughout business code.

Three responsibilities should be separated:

1. **Query encapsulation:** express what needs to be found/updated via stable contracts; implement statements inside per-store adapters.
2. **Type mapping:** convert BSON, rows, values, keys, or graph records into domain objects; validate schema and validity.
3. **Error translation:** turn driver errors into outcomes or failure categories that application services can handle uniformly.

~~~mermaid
flowchart LR
    API[HTTP / gRPC] --> App[Application service]
    App --> Port[Query / Command Port]
    Port --> M[MongoDB adapter]
    Port --> C[Cassandra adapter]
    Port --> N[Neo4j adapter]
    App --> Cache[Cache Port]
    Cache --> R[Redis adapter]
    M --> MM[BSON mapper]
    C --> CM[Row mapper]
    N --> NM[Graph mapper]
    R --> RM[Codec / Key builder]
~~~

In the **Ports and Adapters** architecture, application-side interfaces describe use case intent; adapters depend on drivers. You do not need—and should not force—all four stores to support the exact same set of generic CRUD operations. A sensible command in MongoDB may not exist or may be prohibitively expensive in Cassandra.

## 2. Query Contracts: Expressing Intent Instead of Syntax

### 2.1. Using Meaningful Domain Types

The following example uses Java 17; these are illustrative contracts without database library dependencies.

~~~java
import java.math.BigDecimal;
import java.time.Instant;
import java.util.List;
import java.util.Optional;
import java.util.UUID;

record TenantId(String value) {
    TenantId {
        if (value == null || value.isBlank()) {
            throw new IllegalArgumentException("tenantId is required");
        }
    }
}

record OrderId(UUID value) {
    OrderId {
        if (value == null) {
            throw new IllegalArgumentException("orderId is required");
        }
    }
}

record OrderView(
        OrderId id, TenantId tenant, String orderNumber,
        String status, BigDecimal total, Instant createdAt) {}

record OrderSearch(
        TenantId tenant, String status,
        Instant fromInclusive, Instant toExclusive,
        int limit) {
    OrderSearch {
        if (tenant == null || fromInclusive == null
                || toExclusive == null
                || !fromInclusive.isBefore(toExclusive)) {
            throw new IllegalArgumentException("Invalid search range");
        }
        if (limit < 1 || limit > 100) {
            throw new IllegalArgumentException("limit must be 1..100");
        }
    }
}

interface OrderQueryPort {
    Optional<OrderView> findById(TenantId tenant, OrderId id);
    List<OrderView> search(OrderSearch query);
}
~~~

`OrderView` is a data model meant for reading, not a mandatory copy of a database document. `Optional.empty()` means **the query succeeded but found no matching record**, not that the database connection failed.

The tenant must be determined from the application's authentication and authorization context. Each adapter then injects the tenant into queries or storage keys. Accepting a `tenantId` parameter from a client without authorization checks is insufficient to prevent cross-tenant reads.

### 2.2. What Should a Query Contract Specify?

| Aspect | Example | Practical meaning |
| --- | --- | --- |
| Scope | Mandatory tenant | Protects data isolation boundaries |
| Access path | Technical ID or normalized order number | Selects the right index or query table |
| Time range | [fromInclusive, toExclusive) | Eliminates boundary and timezone ambiguity |
| Limit | 1–100 records | Prevents unbounded queries |
| Ordering | createdAt descending, orderId ascending | Deterministic results for pagination |
| Freshness | Authoritative source vs. cache/projection | Prevents accidentally reading lagging data |
| Timeout | Use case deadline and backend budget | Avoids hanging requests indefinitely |
| Missing result | Optional / empty list | Separates absence from failure |
| Error policy | Conflict, timeout, unavailable, bad data | Consistent handling strategy |

When record volumes are large, consider **keyset/cursor pagination** using a stable sort order and unique tie-breaker key. Deep offsets can waste resources or drift as data changes. Cursors must be bound to filters, tenant, and query sort order; if exposed externally, protect them against tampering.

A port should only promise operations that adapters can genuinely implement. If the backend only supports querying by partition key, do not add `findAll()` and perform full scans just to pretend the contract is fulfilled.

### 2.3. Separating Read Paths and Write Paths

Read paths may fetch from a Redis cache or projection, while write paths target the authoritative source:

~~~java
interface OrderCommandPort {
    OrderId create(NewOrder order, String idempotencyKey);
    void changeStatus(TenantId tenant, OrderId id,
                      String expectedStatus, String newStatus);
}

record NewOrder(TenantId tenant, String orderNumber,
                BigDecimal total, Instant createdAt) {}
~~~

The signature `changeStatus(...)` states the expected prior status condition. The adapter must enforce concurrency checks using the source's capabilities rather than reading and writing in two unchecked steps while another request might modify the record.

## 3. MongoDB: BSON Filters and Document Mappers

### 3.1. Placing Queries in the Adapter

Suppose the `orders` collection stores:

~~~javascript
{
  _id: "550e8400-e29b-41d4-a716-446655440000",
  tenantId: "shop-a",
  orderNumber: "SO-2026-0052",
  orderNumberCanonical: "SO-2026-0052",
  status: "NEW",
  total: NumberDecimal("480000.00"),
  createdAt: ISODate("2026-11-29T08:00:00Z")
}
~~~

In this example `_id` is **intentionally stored as a string UUID**, not a BSON ObjectId or BSON UUID. A Java adapter using the MongoDB Sync Driver can encapsulate finding by ID:

~~~java
import com.mongodb.client.MongoCollection;
import com.mongodb.client.model.Filters;
import java.util.Optional;
import org.bson.Document;
import org.bson.conversions.Bson;

final class MongoOrderByIdReader {
    private final MongoCollection<Document> collection;
    private final OrderDocumentMapper mapper;

    MongoOrderByIdReader(
            MongoCollection<Document> collection,
            OrderDocumentMapper mapper) {
        this.collection = collection;
        this.mapper = mapper;
    }

    Optional<OrderView> find(TenantId tenant, OrderId id) {
        Bson filter = Filters.and(
                Filters.eq("_id", id.value().toString()),
                Filters.eq("tenantId", tenant.value()));
        Document document = collection.find(filter).first();
        return Optional.ofNullable(document).map(mapper::toView);
    }
}
~~~

Filtering on both `_id` and `tenantId` enforces the access scope defined in the contract. Adding a filter alone does not prove authorization is complete; the application must verify the actor has rights to that tenant and resource.

If lookups by business code are required, add a separate read path using `tenantId` and `orderNumberCanonical`; a suitable index would be:

~~~javascript
db.orders.createIndex(
  { tenantId: 1, orderNumberCanonical: 1 },
  { unique: true }
);
~~~

Indexes must be created during migration/provisioning, never per request. Pre-existing duplicate records can cause unique index creation to fail; clean/reconcile data beforehand. Do not treat having a unique index as proof every query is fast: evaluate execution plans for actual query patterns.

### 3.2. Schema-Validating Mappers Instead of Arbitrary Casts

~~~java
import java.math.BigDecimal;
import java.time.Instant;
import java.util.Date;
import java.util.UUID;
import org.bson.Document;
import org.bson.types.Decimal128;

final class OrderDocumentMapper {
    OrderView toView(Document d) {
        try {
            String id = requiredString(d, "_id");
            String tenant = requiredString(d, "tenantId");
            String number = requiredString(d, "orderNumber");
            String status = requiredString(d, "status");
            Decimal128 total = d.get("total", Decimal128.class);
            Date createdAt = d.getDate("createdAt");
            if (total == null || createdAt == null) {
                throw new IllegalArgumentException(
                        "Required numeric/date field is missing");
            }
            BigDecimal value = total.bigDecimalValue();
            Instant time = createdAt.toInstant();
            return new OrderView(
                    new OrderId(UUID.fromString(id)),
                    new TenantId(tenant), number, status, value, time);
        } catch (RuntimeException ex) {
            throw new StoredDataMappingException(
                    "Invalid orders document shape", ex);
        }
    }

    private static String requiredString(Document d, String field) {
        String value = d.getString(field);
        if (value == null || value.isBlank()) {
            throw new IllegalArgumentException(
                    "Required field is missing: " + field);
        }
        return value;
    }
}

final class StoredDataMappingException extends RuntimeException {
    StoredDataMappingException(String message, Throwable cause) {
        super(message, cause);
    }
}
~~~

**Key points when mapping MongoDB:**

- BSON ObjectId, BSON UUID, and string UUID are not interchangeable in storage types. Pick one representation, one codec, and one API convention.
- BSON Date has millisecond precision. Java `Instant` can hold nanoseconds; round-tripping can truncate sub-millisecond parts.
- Currency should use `BigDecimal` with explicit scale, precision, and rounding. Never cast to `double` and treat results as exact.
- A missing field and a field with BSON null can have distinct meanings. If the business differentiates them, use `containsKey` or explicit schema contracts.
- When a document exists but mapping fails, the error is **BAD_DATA** or a storage contract violation; never convert it into “not found.”

In production, apply systematic validation for status enums, negative/positive amounts, and `schemaVersion`. Never log entire documents containing sensitive info when a mapper fails.

## 4. Redis: Key Builders, Codecs, and Distinguishing Cache Misses

Redis handles key-value data and various data structures, yet the adapter must make clear what type each key holds and how long it lives. Example:

~~~text
nra:prod:orders:<tenant>:by-id:<orderId>
~~~

Strings inside `<...>` are placeholders replaced by normalized/encoded components. In Redis Cluster, `{...}` in actual keys acts as a **hash tag** routing keys into the same hash slot; avoid creating unintentional hash tags, as they can cause hot slots.

### 4.1. Encapsulating Key Construction

~~~java
import java.nio.charset.StandardCharsets;
import java.util.Base64;

final class CacheKeys {
    private CacheKeys() {}

    static String order(String env, TenantId tenant, OrderId id) {
        return "nra:" + part(env)
                + ":orders:" + part(tenant.value())
                + ":by-id:" + id.value();
    }

    private static String part(String value) {
        if (value == null || value.isBlank()) {
            throw new IllegalArgumentException("Empty key segment");
        }
        return Base64.getUrlEncoder().withoutPadding()
                .encodeToString(value.getBytes(StandardCharsets.UTF_8));
    }
}
~~~

URL-safe Base64 separates segments unambiguously; **it is not security encryption**. Avoid placing emails, tokens, or sensitive data in keys, since keys may appear in administrative tools and logs.

### 4.2. Cache Ports Have Different Semantics from Query Ports

~~~java
import java.time.Duration;
import java.util.Optional;

interface OrderCachePort {
    Optional<OrderView> get(TenantId tenant, OrderId id);
    void put(OrderView order, Duration ttl);
    void evict(TenantId tenant, OrderId id);
}
~~~

`Optional.empty()` from `get(...)` is a **cache miss**, not proof that the order does not exist at the source. Timeout or connection-refused errors must not be silently turned into cache misses inside the adapter. The application service may choose to fall back while still recording the operational failure.

~~~mermaid
flowchart TD
    Q[Read order] --> R[GET Redis]
    R -->|Hit, valid value| Done[Return data]
    R -->|Miss| Source[Read source]
    R -->|Redis error| Decision{Is cache mandatory?}
    Decision -->|No| Source
    Decision -->|Yes| Error[Report infrastructure error]
    Source -->|Data found| Fill[SET cache with TTL]
    Fill --> Done
    Source -->|Not found| Absent[Not found]
~~~

When Redis fails and many requests fall back simultaneously, the primary datastore can face a surge in load. Bound concurrency, timeouts, connections, and consider circuit breakers. Where caching is strictly a read optimization, `put(...)` failures after a successful source read can be logged without failing the business response; this policy belongs in the use case rather than being completely hidden.

### 4.3. Codecs and Versioning

Suppose JSON is stored:

~~~json
{
  "schemaVersion": 2,
  "orderId": "550e8400-e29b-41d4-a716-446655440000",
  "tenantId": "shop-a",
  "status": "NEW",
  "total": "480000.00",
  "createdAt": "2026-11-29T08:00:00Z"
}
~~~

The `total` value is stored as a decimal string to preserve precision across JSON codecs; `createdAt` uses explicit UTC ISO-8601. `schemaVersion` helps handle older cached entries during new version rollouts.

A cache value failing schema validation can be **invalidated and re-read from source** after emitting a metric. Never return an `OrderView` filled with arbitrary defaults or treat a corrupted payload as a valid record.

Redis provides atomic single-key commands such as `SET key value NX EX 300`. `NX` writes only if the key does not exist, yet a key with a TTL cannot replace a durable unique constraint at the authoritative store. Operations across multiple keys or systems are not automatically atomic together.

## 5. Cassandra: Prepared Statements and Partition-Key Queries

Cassandra optimizes reads and writes around query-driven data modeling. A table accessed by ID:

~~~sql
CREATE TABLE orders_by_id (
    tenant_id text,
    order_id uuid,
    order_number text,
    status text,
    total decimal,
    created_at timestamp,
    PRIMARY KEY ((tenant_id, order_id))
);
~~~

Valid query following the partition key:

~~~sql
SELECT tenant_id, order_id, order_number, status, total, created_at
FROM orders_by_id
WHERE tenant_id = ? AND order_id = ?;
~~~

Do not translate an arbitrary `search(...)` by status or time into a Cassandra scan using `ALLOW FILTERING`. If the business needs queries by status or daily order lists, design dedicated access tables and bound partition/bucket sizes.

### 5.1. Java Driver 4: Binding Values and Mapping Rows

~~~java
import com.datastax.oss.driver.api.core.CqlSession;
import com.datastax.oss.driver.api.core.cql.BoundStatement;
import com.datastax.oss.driver.api.core.cql.PreparedStatement;
import com.datastax.oss.driver.api.core.cql.Row;
import java.util.Optional;
import java.util.UUID;

final class CassandraOrderByIdReader {
    private final CqlSession session;
    private final PreparedStatement query;

    CassandraOrderByIdReader(CqlSession session) {
        this.session = session;
        this.query = session.prepare("""
            SELECT tenant_id, order_id, order_number,
                   status, total, created_at
            FROM orders_by_id
            WHERE tenant_id = ? AND order_id = ?
            """);
    }

    Optional<OrderView> find(TenantId tenant, OrderId id) {
        BoundStatement bound = query.bind(tenant.value(), id.value());
        Row row = session.execute(bound).one();
        if (row == null) {
            return Optional.empty();
        }
        return Optional.of(mapRow(row));
    }

    private OrderView mapRow(Row row) {
        String tenant = row.getString("tenant_id");
        UUID id = row.getUuid("order_id");
        String number = row.getString("order_number");
        String status = row.getString("status");
        var total = row.getBigDecimal("total");
        var created = row.getInstant("created_at");
        if (tenant == null || id == null || number == null
                || status == null || total == null || created == null) {
            throw new StoredDataMappingException(
                    "Invalid orders_by_id row",
                    new IllegalArgumentException("Required column is null"));
        }
        return new OrderView(new OrderId(id), new TenantId(tenant),
                number, status, total, created);
    }
}
~~~

This example uses Java 17 and the exact schema shown above. In production applications, configure request timeouts, consistency levels, execution profiles, and `CqlSession` lifecycles. Typically a single session is shared across the application's lifetime instead of recreating it per request.

Prepared statements bind **data values**, avoiding concatenating input strings into CQL. Keyspace, table, and column names are query structure; if dynamic selection is needed, use configuration or a controlled allowlist, never arbitrary HTTP input.

### 5.2. Conditional Write Failures Differ from Connection Failures

Example operation reserving an order number:

~~~sql
INSERT INTO order_id_by_number
    (tenant_id, order_no_canonical, order_id)
VALUES (?, ?, ?)
IF NOT EXISTS;
~~~

An **LWT** returns whether the condition was applied. `[applied] = false` indicates a **failed write condition**, usually translating to a business conflict; it is not a network failure exception. A timeout on an LWT after sending does not let you conclude the command was definitely not applied.

Writing to the lookup table and the `orders_by_id` table are separate steps; an LWT on one key does not turn a multi-table workflow into an ACID transaction. Define intermediate states, idempotency, and reconciliation for partial completion.

## 6. Neo4j: Cypher, Records, and Optional Relationships

For graphs, a query can return nodes, relationships, paths, or scalar projections. Example finding the area containing a device:

~~~cypher
MATCH (d:Device {tenantId: $tenantId, uid: $deviceId})
OPTIONAL MATCH (d)-[:LOCATED_IN]->(a:Area)
RETURN d.uid AS deviceId,
       d.name AS deviceName,
       a.uid AS areaId,
       a.name AS areaName;
~~~

The use case only needs a domain data type:

~~~java
import java.util.Optional;

record DeviceLocationView(
        String deviceId, String deviceName,
        String areaId, String areaName) {}

interface DeviceLocationQueryPort {
    Optional<DeviceLocationView> findLocation(
            TenantId tenant, String deviceId);
}
~~~

`OPTIONAL MATCH` can produce a record with **null for areaId and areaName** even though the device exists. This may be a valid result (device not yet assigned to an area). If the model permits multiple areas, the query can return multiple records; the port must represent a list rather than picking one row arbitrarily.

The Neo4j driver exposes `Record`, `Value`, `Node`, `Relationship`, and session/transaction APIs. Mappers should extract required fields into DTOs, checking `Value.isNull()` and numeric/temporal types; never let `Record` or `Node` leak into application services.

### 6.1. Parameterize Values and Constrain Query Structure

Right:

~~~cypher
MATCH (d:Device {tenantId: $tenantId, uid: $deviceId})
RETURN d;
~~~

Wrong:

~~~java
// Do not concatenate user data into Cypher syntax.
String query = "MATCH (d:Device {uid: '" + inputId + "'}) RETURN d";
~~~

Parameters passed through the driver separate data from query syntax. If the application selects labels, relationship types, or property names dynamically, use trusted configuration/allowlists per the Cypher version's capabilities; never concatenate client strings freely.

`MERGE` combined with uniqueness constraints is useful when finding or creating nodes, though you must still handle constraint errors or transaction contention. Never use Neo4j internal IDs/element IDs as long-lived integration identifiers; store a stable `uid` with an appropriate constraint instead.

## 7. Type Conversion: Shared Meaning Across Multiple Stores

| Meaning | Java | MongoDB | Redis | Cassandra | Neo4j |
| --- | --- | --- | --- | --- | --- |
| Technical ID | UUID / value object | BSON UUID, ObjectId, or string per schema | Key segment or JSON | uuid | Convention-based `uid` property |
| Timestamp | Instant | BSON Date | ISO-8601 string or epoch with unit | timestamp | Temporal property |
| Money | BigDecimal | Decimal128 | Decimal string | decimal | No direct Decimal equivalent; consider integer minor units |
| Status | Enum/string | String field | String field | text | String property |
| Absent value | Optional/nullable field | Missing or null | Nil key or JSON null | Null column per schema | Null or missing property |
| Collection | List/Set | BSON array | List/Set/JSON | CQL collection when suitable | List property or relationships |

There is no perfect 1-to-1 mapping. For instance, Neo4j lacks an exact decimal type equivalent to `BigDecimal`; for money, you can store **minor units** as `long` alongside currency and defined decimal places per currency. Redis JSON numbers may pass through floating-point parsers and lose precision; decimal strings are a clearer choice.

### 7.1. Nulls, Missing Fields, and Schema Versions

Distinguish:

- **Required fields:** missing or wrong type is a data error; do not substitute 0 or an empty string.
- **Optional fields:** convert to `Optional.empty()` or a nullable DTO with an explicit contract.
- **New fields:** legacy records may not be backfilled yet; use version-aware compatible mapping or migrations.
- **Removed fields:** handle rollout windows when old and new versions read and write concurrently.

Mappers should be easily testable conversion functions with minimal side effects. Do not let mappers call other networks/databases to “repair” missing data, as that creates hidden side effects and obscures error sources.

### 7.2. Timestamps and Precision

~~~java
import java.time.Instant;

Instant createdAt = Instant.parse("2026-11-29T08:00:00Z");
long epochMillis = createdAt.toEpochMilli();
Instant restored = Instant.ofEpochMilli(epochMillis);
~~~

Some storage formats preserve only millisecond precision. Document epoch units and account for truncation during round-trips. `Instant` suits representing global points in time; reporting by **store local day** also needs `ZoneId` to compute the UTC interval of the local date.

### 7.3. Normalizing Business Keys

Order codes, emails, asset codes, and tenant IDs do not necessarily share the same normalization rules. Rules like trim + uppercase should only be applied when specified by the business. If different adapters normalize differently, a MongoDB unique index and a Redis lookup key may disagree on whether two codes are equal. Store display codes and canonical codes separately if needed.

## 8. Error Mapping: Classifying Before Choosing a Reaction

### 8.1. Error Model at the Adapter Boundary

~~~java
enum StorageErrorKind {
    CONFLICT,       // Uniqueness or write condition violation
    TIMEOUT,        // Deadline/timeout exceeded
    UNAVAILABLE,    // Connection or required nodes unavailable
    BAD_DATA,       // Stored value violates schema/domain contract
    INVALID_QUERY,  // Incorrect query, configuration, or schema
    UNEXPECTED
}

final class StorageAccessException extends RuntimeException {
    private final StorageErrorKind kind;
    private final boolean outcomeUnknown;

    StorageAccessException(
            StorageErrorKind kind, boolean outcomeUnknown,
            String message, Throwable cause) {
        super(message, cause);
        this.kind = kind;
        this.outcomeUnknown = outcomeUnknown;
    }

    StorageErrorKind kind() {
        return kind;
    }

    boolean outcomeUnknown() {
        return outcomeUnknown;
    }
}
~~~

`outcomeUnknown` is especially critical for **writes**: timeouts or dropped connections after sending a command can happen even after the database committed. Never assume failure and blindly replay a non-idempotent command.

| Result or error | Adapter representation | Application service decision |
| --- | --- | --- |
| No document/row/record after successful query | Optional / empty list | 404 or empty list per API |
| Duplicate key or update condition violation | CONFLICT | 409/412 or stored idempotent result |
| Stored data has wrong type | BAD_DATA | Alert, investigate migration; do not return 404 |
| Invalid query/schema | INVALID_QUERY | Fix config/code; do not retry infinitely |
| Timeout | TIMEOUT | Check deadline, assess retry safety |
| Exhausted connections or missing nodes/quorum | UNAVAILABLE | Fallback, circuit breaker, or return error |
| Unclassified | UNEXPECTED | Log correlation ID and investigate |

**Unauthorized access** errors are typically handled at the authentication/authorization layer and sometimes via database ACLs. You may deliberately return 404 to hide resource existence if that is the API policy; this choice must not arise accidentally from a `catch Exception`.

### 8.2. Identifying Errors by Driver

| Technology | Common signals | Proper interpretation |
| --- | --- | --- |
| MongoDB | Duplicate key, error code 11000 | Unique constraint conflict; identify conflicting key |
| MongoDB | Timeout, socket, server selection failure | Infrastructure error; for writes, outcome may be unknown |
| Redis | `GET` returns nil | Normal cache miss |
| Redis | Timeout or connection error | Cache may fall back, but record the failure |
| Cassandra | Write/read timeout, unavailable | Assess consistency and operation state |
| Cassandra | `[applied] = false` from LWT | Write condition unmet; not a transport error |
| Neo4j | Constraint violation | Uniqueness rule conflict |
| Neo4j | Transient error/service unavailable | May retry per transaction policy |
| Neo4j | Query returns 0 records | Not found if query is valid |

Exception names and error codes can change across clients/versions. Rely on **structured exception types, error codes, or status fields**. Do not classify errors by substring matching on error messages, as messages may change across languages or versions.

### 8.3. Translator Example for MongoDB

~~~java
import com.mongodb.MongoException;
import com.mongodb.MongoSocketException;
import com.mongodb.MongoTimeoutException;
import com.mongodb.MongoWriteException;

final class MongoErrorTranslator {
    RuntimeException translate(
            RuntimeException ex, boolean writeOperation) {
        if (ex instanceof MongoWriteException write
                && write.getError().getCode() == 11000) {
            return new StorageAccessException(
                    StorageErrorKind.CONFLICT, false,
                    "Unique constraint violation", ex);
        }
        if (ex instanceof MongoTimeoutException) {
            return new StorageAccessException(
                    StorageErrorKind.TIMEOUT, writeOperation,
                    "MongoDB timed out", ex);
        }
        if (ex instanceof MongoSocketException) {
            return new StorageAccessException(
                    StorageErrorKind.UNAVAILABLE, writeOperation,
                    "MongoDB connection failed", ex);
        }
        if (ex instanceof MongoException) {
            return new StorageAccessException(
                    StorageErrorKind.UNEXPECTED, writeOperation,
                    "MongoDB operation failed", ex);
        }
        return ex;
    }
}
~~~

This illustrates **conservative classification**: the `writeOperation` flag only indicates the operation is a write without pinpointing whether the command was sent/committed. In a production implementation, the translator should inspect error labels, execution phase, and per-command semantics to assess `outcomeUnknown`, rather than treating all MongoExceptions alike. The adapter invokes the translator around driver calls, while mapping errors propagate via `StoredDataMappingException` and get classified separately as `BAD_DATA`.

Another common bug is `catch (Exception) { return Optional.empty(); }`: this turns dropped connections, decoding bugs, and query errors into “no data,” masking serious incidents.

## 9. Retries, Idempotency, and Consistency

### 9.1. Timeouts Do Not Prove Write Failure

Distinguish three situations:

1. Request not yet sent: safe to retry if budget remains.
2. Request sent without receiving a response: database may have committed; outcome is **unknown**.
3. Source write completed but cache/projection update failed: authoritative data is right, read model may be stale.

| Operation | Is retry safe? | Conditions |
| --- | --- | --- |
| Read by ID | Usually yes | Overall deadline, backoff, attempt limit |
| Redis cache read | Usually yes, or fallback | Avoid amplifying load onto source |
| Upsert by stable ID | Possibly | Idempotent payload and write conditions |
| Create order with new UUID each call | Not automatically | Preserve ID/idempotency key of original request |
| Redis INCR | Not automatically | Retry can increment counter twice |
| Cassandra LWT | Needs reconciliation on timeout | Inspect outcome or read state |
| Neo4j transaction callback | Possibly per driver policy | Callback must cause no non-idempotent external side effects |
| DEL cache by key | Usually yes | Stable key and scope |

**Uniqueness** and **idempotency** are not synonyms. A unique constraint says two entities cannot claim the same business key within a scope. Idempotency says resending **the same request** causes no additional business effect. An order-creation API may store an idempotency key along with tenant, operation type, payload fingerprint, and result to detect repeated calls.

### 9.2. Deadlines and Retry Budgets

Set an overall deadline at the use case level and budget time across cache, source, and response serialization. Do not let every layer retry multiple times with a timeout equal to the full deadline. An illustration:

~~~text
HTTP request deadline: 1500 ms
  Authentication/validation
  Redis GET: short timeout
  Source DB read: remaining budget
  Serialization/response
~~~

Actual numbers must be measured. Exponential backoff with jitter prevents synchronized retry storms, though total attempts must still be capped. Circuit breakers and concurrency limits help dampen cascading failures when backends degrade.

### 9.3. Authoritative Data Sources and Read Models

If MongoDB holds canonical orders and Redis is a cache, a successful MongoDB update does not guarantee Redis already holds the new value. If a use case requires **read-after-write**, read from the authoritative source or apply version/validation checks; never rely blindly on a lagging cache.

When multiple stores participate in a workflow, one database's transaction does not automatically extend to another. You can use transactional outbox/CDC and projection workers, combined with idempotent consumers, lag tracking, and rebuild capabilities. Events must be handled carefully when delivered out of order or duplicated.

## 10. Security, Performance, and Observability

### 10.1. Tenant Scope Must Reach Physical Queries

For MongoDB, adapters include `tenantId` in filters; Redis encodes tenant in keys; Cassandra binds tenant in partition keys; Neo4j uses tenant in `MATCH` alongside relationship access checks. These filters complement application authentication/authorization. If the authorized tenant does not match, abort before calling the database.

Avoid:

- Passing unvalidated client query fragments into MongoDB JSON, CQL, or Cypher.
- Letting clients dictate table, collection, label, or Redis prefix names unchecked.
- Logging sensitive payloads, tokens, or full queries containing user data.
- Treating hard-to-guess IDs as authorization instead of ACL checks.
- Unbounded reads or running `KEYS` on production Redis for business queries.

### 10.2. Observability by Stable Operation Name

~~~text
operation = orders.find_by_id
backend = mongodb
result = found | not_found | failure
error_kind = timeout | unavailable | bad_data | conflict
duration_ms = ...
attempt_count = ...
correlation_id = ...
~~~

Measure:

- Latency p50/p95/p99, throughput, active connections, and queued requests per operation.
- Cache hit/miss rates and Redis fallback rates.
- Mapping error counts, incompatible versions, and unique conflicts.
- Slow queries, unsuitable index scans, oversized Cassandra partitions, Redis hot keys, Neo4j graph fan-out.
- Retry counts, writes with unknown outcomes, and cache/projection sync lag.

Never attach unbounded order IDs, arbitrary tenant IDs, keys, or user input as high-cardinality metric labels. Logs should carry enough detail for diagnostics while stripping sensitive data per policy.

### 10.3. Client Lifecycle Management and Execution Models

MongoClient, Redis clients, CqlSession, and Neo4j Driver typically manage their own connections/pools. Instantiate them at the application scope and close them on shutdown rather than per request. Apply appropriate execution profiles, timeouts, and consistency levels per operation.

If the application runs on a reactive/non-blocking stack, avoid calling blocking drivers on the event loop. Choose async/reactive clients or isolate blocking calls to bounded thread pools, depending on resource and throughput needs. Never build a port promising asynchronous results while secretly blocking the event loop.

## 11. Verifying Integration Contracts

| Boundary | Scenario to verify | Expected outcome |
| --- | --- | --- |
| Query contract | Limit out of bounds, blank tenant, inverted time range | Rejected before calling DB |
| MongoDB mapper | Missing createdAt, bad Decimal128, invalid UUID | BAD_DATA, not not-found |
| MongoDB unique | Two requests creating same business key | One succeeds, one gets proper conflict |
| Redis codec | Miss, stale JSON schema, bad payload, timeout | Miss differs from failure; policy-driven fallback |
| Cassandra | Read with complete partition key | No unintended cross-partition scans |
| Cassandra LWT | Applied = false | Does not report write success |
| Neo4j | Device with or without Area | Valid Optional, accurate cardinality |
| Tenant isolation | Same ID under different tenant | No data leakage |
| Retry | Timeout after DB already applied write | No duplicate side effects |
| Schema rollout | Old and new records coexist | Compatible reads or explicit error |

Pure mapper tests can run with representative fixtures. Engine-specific behaviors like unique indexes, LWT, TTLs, transactions, and consistency must be verified against real database/driver versions, as mocks cannot replicate those guarantees faithfully. Performance tests should use data distributions close to production.

## 12. Applied Exercise: Device Profile and Operational State

A Java system uses four stores:

- **MongoDB:** authoritative device profiles with `deviceId`, `tenantId`, `assetCode`, `status`.
- **Redis:** latest device state, cached with a 30-second TTL.
- **Cassandra:** device temperature readings over time.
- **Neo4j:** relationships linking devices to areas and responsible staff.

Users need to “find a device by asset code, get its latest state, chart temperature over 24 hours, and show its area name.”

**Requirements:** Design access ports, DTOs, tenant query filters, timeout policies, and reactions when: Redis cannot connect, MongoDB lacks the device, Cassandra lacks quorum, Neo4j lacks an area relationship, or MongoDB data has the wrong timestamp type.

Suggested contracts:

~~~java
import java.math.BigDecimal;
import java.time.Instant;
import java.util.List;
import java.util.Optional;

record DeviceProfile(String deviceId, String assetCode, String status) {}
record DeviceState(String deviceId, String status, Instant observedAt) {}
record TemperaturePoint(Instant measuredAt, BigDecimal celsius) {}
record DeviceArea(String areaId, String areaName) {}

interface DeviceProfileQueryPort {
    Optional<DeviceProfile> findByAssetCode(
            TenantId tenant, String canonicalAssetCode);
}

interface DeviceCachePort {
    Optional<DeviceState> get(TenantId tenant, String deviceId);
}

interface DeviceMeasurementPort {
    List<TemperaturePoint> temperatureSeries(
            TenantId tenant, String deviceId,
            Instant fromInclusive, Instant toExclusive, int limit);
}

interface DeviceGraphPort {
    Optional<DeviceArea> findArea(TenantId tenant, String deviceId);
}
~~~

**Solution approach:**

1. Authenticate tenant from security context. Look up profile via indexed `(tenantId, assetCodeCanonical)` in MongoDB. Absence after a successful query means “not found.”
2. Read Redis using a namespaced key. Cache miss or cache failure allows falling back to source if business rules and request budget permit; Redis failures must emit metrics rather than pretending “device does not exist.”
3. Query Cassandra by `(tenantId, deviceId, timeBucket)` and a bounded time range, avoiding scanning full history or oversized partitions. Missing quorum is an infrastructure error; partial results can be returned only if the API explicitly defines partial responses, never masquerading as an empty measurement list.
4. In Neo4j, having no Area relationship can be a valid state. Distinguish that from a missing Device node or a Neo4j connection error.
5. If BSON holds the wrong timestamp type, the mapper reports BAD_DATA. Do not turn it into 404 or substitute current time.
6. When MongoDB updates state while Redis holds an older value, high-freshness flows should read MongoDB or use version/validation checks. Event-synced caches need lag tracking and invalidation policies.

## Conclusion

**Query encapsulation** keeps MongoDB, Redis, Cassandra, and Neo4j syntax inside adapters so the application expresses only read/write intent. **Type conversion** preserves the semantics of IDs, timestamps, currencies, absent values, and schema versions. **Error mapping** separates empty results from infrastructure outages, protects correctness on retries, and handles writes with unknown outcomes. Combining these three layers with tenant authorization, query bounds, and observability yields a maintainable, scalable, and safer NoSQL integration architecture for Java applications.
