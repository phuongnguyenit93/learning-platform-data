# Codecs, Serializers, and Converters: Different Responsibilities Across Libraries

When a Java application works with NoSQL, an `Order` object may be turned into MongoDB BSON, Redis bytes, Cassandra CQL column values, or Neo4j node/relationship properties. This transformation step is often loosely called "serialization," yet libraries use three terms—**codec**, **serializer**, and **converter**—with distinct scopes. Confusing them easily causes type errors, unreadable legacy records, double encoding, lost timestamp precision, or cache keys that stop matching after a new deployment.

This lesson belongs to the **Data Representation** chapter of the `DATA_PERSISTENCE_NON_RELATIONAL_ACCESS` module, focusing on how Java accesses document, key–value, wide-column, and graph stores. Its goal is to clarify the responsibilities of each data-transformation component so you can choose the right extension point in the MongoDB Java Driver, Redis clients, Cassandra Java Driver, and Neo4j Java Driver, while evaluating impacts on queries, indexes, transactions, consistency, scaling, and error handling.

After this lesson, learners will be able to:

- Trace the layers data passes through from a domain object to the database representation and back.
- Distinguish codecs, serializers, and converters by **inputs, outputs, and owning layer**, rather than by class name alone.
- Identify corresponding extension APIs in MongoDB, Redis, Cassandra, Neo4j, and related Spring Data libraries.
- Design transformations that preserve the semantics of identifiers, money, time, enums, nulls, and custom types.
- Test round-trips, backward compatibility, decoding failures, key/index impact, and serialization overhead in Java applications.

## 1. Three Terms: Shared Goal, Different Responsibilities

| Term | Typical Responsibility | Input → Output | Practical Examples |
| --- | --- | --- | --- |
| **Codec** | Encodes and decodes a data type according to the **format or protocol used by the library/driver** | Java value ↔ BSON / CQL bytes / Redis key–value bytes | MongoDB `Codec<T>`, Cassandra `TypeCodec<T>`, Lettuce `RedisCodec<K,V>` |
| **Serializer** | Converts an object into a storable/transmittable form, usually **`byte[]`**, text, or JSON, and reads it back via a deserializer | `CartSnapshot` ↔ UTF-8 JSON; `String` ↔ `byte[]` | Jackson `ObjectMapper`, Spring Data Redis `RedisSerializer<T>` |
| **Converter** | Transforms **one data type or model** into another, often without touching raw bytes | `Money` ↔ `Document`; `OrderStatus` ↔ `String` | Spring Data MongoDB custom conversions, domain-to-persistence adapter converters |

This is a **responsibility-based distinction**, not a rigid definition enforced identically by every library. A codec may also handle object mapping alongside byte encoding; a serializer may be named a codec; a `Converter<A,B>` may output `byte[]`. **The specific library's API and contract determine what actually happens.**

How to read code accurately:

- `codec.encode(value)` may produce a `ByteBuffer`, write to a `BsonWriter`, or convert a Java object into a CQL value, depending on the driver.
- `serializer.serialize(value)` typically handles wire formats like JSON, UTF-8, or binary, though the library may also attach type metadata.
- `converter.convert(value)` typically translates structural or semantic form—such as `Money` into `currency` + `amount`; it **does not by default** handle transport or networking.

### A Typical Data Flow

```text
Application / Domain
  Order, Money, OrderStatus
        |
        | Adapter mapper / converter
        v
Persistence representation
  OrderDocument, RedisCartValue, CQL column values, graph properties
        |
        | Driver / framework codec or serializer
        v
Database representation / wire protocol
  BSON, Redis command arguments as bytes, CQL native protocol, Bolt
        |
        v
MongoDB / Redis / Cassandra / Neo4j
```

Reads reverse the corresponding steps. In a real stack, **all three separate layers may not exist**. For instance, a MongoDB POJO codec can map POJOs directly to BSON; Spring Data MongoDB typically converts entities to `Document` and delegates BSON encoding to the driver; the Neo4j Java Driver exposes `Value` and `Record` mapping while Bolt encoding remains internal to the driver.

**Design boundary:** the domain enforces business invariants; converters handle model mapping and conventions; serializers/codecs handle representation and wire/storage contracts. Smaller applications may combine steps, provided you know where each responsibility lives so changes stay safe.

## 2. Picking the Right Extension Point per Ecosystem

| Ecosystem | Common Component / Concept | Conversion Scope | Common Confusion |
| --- | --- | --- | --- |
| **MongoDB Java Driver** | `org.bson.codecs.Codec<T>`, `CodecRegistry`, `PojoCodecProvider` | Java value/POJO ↔ BSON via `BsonReader`, `BsonWriter` | A driver codec registry is not automatically the same as Spring Data MongoDB's `Converter` system |
| **Spring Data MongoDB** | `MongoConverter`, `MappingMongoConverter`, `MongoCustomConversions` | Entity/value object ↔ `Document` with mapping metadata | Converters handle model mapping; the driver still handles BSON encoding |
| **Lettuce (Redis)** | `RedisCodec<K,V>` | Java key and value ↔ Redis command byte buffers | A Lettuce codec may wrap Jackson internally; there is no default "Redis entity mapping" for arbitrary objects |
| **Spring Data Redis** | `RedisSerializer<T>`, template serializers | Key/hash key/hash value/value ↔ `byte[]` | Key and value serializers can differ; changing the key serializer breaks lookups of existing keys |
| **Cassandra Java Driver 4.x** | `TypeCodec<T>`, codec registry | Single CQL value of a `DataType` ↔ Java value | Codecs operate on **column values**, not whole aggregates or partition keys |
| **Spring Data Cassandra** | Mapping / Custom Conversions | Java entity/value object ↔ row/column data per mapping | Spring-level converters differ from protocol-level type codecs |
| **Neo4j Java Driver** | `Value`, `Record`, `Values`, application-written mappers | Java parameter ↔ Cypher value; `Record` → DTO/domain | No general custom `CodecRegistry` API like MongoDB's for domain objects |
| **Spring Data Neo4j** | Property conversion, mapping, and custom converters | Node/relationship properties ↔ custom Java types | Converters operate at Spring's object-mapping layer; Bolt wire encoding stays inside the driver |

Exact class names depend on library versions; verify against the pinned versions in your project. The table focuses on stable functional roles across API groups rather than implying they are interchangeable.

### Pinpointing Failures

Suppose a Java API reads `OrderStatus.PAID` as `UNKNOWN`. Locate the exact failure point:

1. What is actually stored in the database: `"PAID"`, `"paid"`, or the integer `2`?
2. Did the driver read the underlying type (`String`, number, BSON value, CQL type) properly?
3. Did the converter map the status code properly? How are legacy or unrecognized codes handled?
4. Did the API response DTO intentionally transform `PAID` into `"paid"`?

A failure at step 2 points to the codec/serializer; step 3 points to the converter; step 4 points to response mapping. Fixing the wrong layer by rewriting the entire database format can break compatibility with existing records.

## 3. Shared Domain Example: `Money` and `OrderStatus`

Suppose the domain defines `Money` and an order status:

```java
import java.util.Locale;
import java.util.Objects;

public record Money(String currency, long minorUnits) {
    public Money {
        currency = Objects.requireNonNull(currency, "currency")
            .toUpperCase(Locale.ROOT);
        if (!currency.matches("[A-Z]{3}")) {
            throw new IllegalArgumentException("ISO currency code required");
        }
    }
}

public enum OrderStatus {
    CREATED("created"),
    PAID("paid"),
    CANCELLED("cancelled");

    private final String code;

    OrderStatus(String code) { this.code = code; }

    public String code() { return code; }

    public static OrderStatus fromCode(String raw) {
        for (OrderStatus status : values()) {
            if (status.code.equals(raw)) return status;
        }
        throw new IllegalArgumentException("Unknown order status code: " + raw);
    }
}
```

`Money` uses **integer minor units** to avoid precision loss from `double`. How `minorUnits` maps to VND, USD, or another currency must follow an explicit domain policy rather than assuming the same decimal count for every currency. Status is persisted via a stable code `"paid"` instead of `Enum.name()` so Java constants can be renamed without altering stored data.

An adapter converter can be very small:

```java
public final class OrderStatusConverter {
    public String toStoredCode(OrderStatus status) {
        return status.code();
    }

    public OrderStatus fromStoredCode(String code) {
        if (code == null) {
            throw new IllegalArgumentException("Missing order status");
        }
        return OrderStatus.fromCode(code);
    }
}
```

This is a pure Java converter with zero driver dependencies. It does **not** encode into BSON, Redis bytes, or the CQL protocol. Each adapter decides how to store the `"paid"` string and when to invoke the converter.

### Policy for Unexpected Data

On **business write paths**, invalid enums must be rejected. On **legacy read paths**, you can:

- Reject and alert on data corruption when an unrecognized status genuinely violates invariants.
- Apply a versioned read migration from legacy codes to new codes using a tested lookup table.
- Return `UNKNOWN` in a **read-only DTO** when display tolerance is required, while never treating an unknown status as valid for state-changing commands.

Never default `null` to `CREATED` just to make decoding succeed; doing so can cause the system to misinterpret a paid order.

## 4. MongoDB: BSON Codecs and Mapping-Layer Converters

The MongoDB Java Driver uses `Codec<T>` to define how types are read and written over BSON. A `CodecRegistry` lets the driver resolve the codec for a given type. Built-in codecs cover standard types; for POJOs, you can configure `PojoCodecProvider` or use Spring Data's `MappingMongoConverter`.

### Java Driver POJO Codec Example

```java
import com.mongodb.ConnectionString;
import com.mongodb.MongoClientSettings;
import com.mongodb.client.MongoClient;
import com.mongodb.client.MongoClients;
import com.mongodb.client.MongoCollection;
import org.bson.codecs.configuration.CodecRegistry;
import org.bson.codecs.pojo.PojoCodecProvider;

import static org.bson.codecs.configuration.CodecRegistries.fromProviders;
import static org.bson.codecs.configuration.CodecRegistries.fromRegistries;

public final class MongoPojoExample {
    public static void run(String uri) {
        CodecRegistry registry = fromRegistries(
            MongoClientSettings.getDefaultCodecRegistry(),
            fromProviders(PojoCodecProvider.builder().automatic(true).build())
        );

        MongoClientSettings settings = MongoClientSettings.builder()
            .applyConnectionString(new ConnectionString(uri))
            .codecRegistry(registry)
            .build();

        try (MongoClient client = MongoClients.create(settings)) {
            MongoCollection<OrderDocument> orders = client
                .getDatabase("shop")
                .getCollection("orders", OrderDocument.class);
            // orders.insertOne(document) when OrderDocument has valid mapping.
        }
    }

    public static class OrderDocument {
        private String id;
        private String statusCode;

        public OrderDocument() {}

        public String getId() { return id; }
        public void setId(String id) { this.id = id; }

        public String getStatusCode() { return statusCode; }
        public void setStatusCode(String statusCode) { this.statusCode = statusCode; }
    }
}
```

This illustrates registry setup; mapping `id` cleanly to `_id` requires explicit conventions or annotations and verifying the actually stored document. `automatic(true)` is convenient for prototypes, whereas production code should explicitly control schemas, types, and mapped classes so POJO refactors do not accidentally change persistence representations. `OrderDocument` is a **persistence object**, not necessarily the `Order` domain entity holding invariants.

To control low-level BSON encoding for a complex type, implement `Codec<Money>` (`encode(BsonWriter,...)`, `decode(BsonReader,...)`, `getEncoderClass()`) and register it in `CodecRegistry`. Specify exact BSON shape, null handling, and error behavior rather than implementing the methods ad hoc.

### When Using Spring Data MongoDB

A typical stack:

```text
Order domain
    -> Adapter converter / mapper
OrderDocument (mapped entity)
    -> MappingMongoConverter / custom conversions
org.bson.Document
    -> MongoDB Java Driver BSON Codec
BSON sent to MongoDB
```

To convert `Money` into a queryable structure, you can use Spring `Converter`s:

```java
import org.bson.Document;
import org.springframework.core.convert.converter.Converter;
import org.springframework.data.convert.ReadingConverter;
import org.springframework.data.convert.WritingConverter;

@WritingConverter
final class MoneyWriteConverter implements Converter<Money, Document> {
    @Override
    public Document convert(Money source) {
        return new Document("currency", source.currency())
            .append("minorUnits", source.minorUnits());
    }
}

@ReadingConverter
final class MoneyReadConverter implements Converter<Document, Money> {
    @Override
    public Money convert(Document source) {
        Number amount = source.get("minorUnits", Number.class);
        if (amount == null) {
            throw new IllegalArgumentException("Missing minorUnits");
        }
        return new Money(source.getString("currency"), amount.longValue());
    }
}
```

This is an **extension point example**, not a complete Spring configuration. Both converters must be registered via Spring Data MongoDB's custom conversions configuration, and input/output types and converter selection must be tested against your exact Spring Data version and mapping context.

The `Money ↔ Document` pair is valuable when querying by `currency` or `minorUnits`, because the data is persisted as structured BSON fields. Serializing the entire `Money` object as one JSON string makes filtering and indexing by `currency` awkward or impossible. BSON shape is part of the query contract, not just a Java convenience.

**Key distinction:** `MoneyWriteConverter` does not replace the BSON codec for `Document`. Conversely, registering a custom `Codec<Money>` on the Java Driver does not guarantee Spring Data will bypass `MappingMongoConverter`. Choose the extension point that belongs to the stack you actually use.

## 5. Redis: Client Codecs and Cache Payload Serializers

Redis treats keys and values primarily as bytes; Java semantics such as `CartSnapshot` or `OrderSummary` must be defined by the application. An application might use Jackson to produce JSON and Lettuce's `RedisCodec` to encode keys and values for Redis commands.

### Simple Case: `StringCodec` + Jackson

```java
import com.fasterxml.jackson.databind.ObjectMapper;
import io.lettuce.core.RedisClient;
import io.lettuce.core.api.StatefulRedisConnection;
import java.util.Map;

public final class RedisJsonCache {
    public static void run(String uri) throws Exception {
        ObjectMapper mapper = new ObjectMapper();
        RedisClient client = RedisClient.create(uri);

        try (StatefulRedisConnection<String, String> conn = client.connect()) {
            Map<String, Object> summary = Map.of(
                "schemaVersion", 1,
                "orderId", "O-100",
                "status", "paid"
            );

            String json = mapper.writeValueAsString(summary);
            conn.sync().set("order-summary:v1:O-100", json);

            String stored = conn.sync().get("order-summary:v1:O-100");
            if (stored != null) {
                Map<?, ?> decoded = mapper.readValue(stored, Map.class);
                System.out.println(decoded.get("status"));
            }
        } finally {
            client.shutdown();
        }
    }
}
```

In this example:

- **Jackson serializer/deserializer** converts Map ↔ JSON text.
- **Lettuce's default `String` connection codec** converts text keys/values ↔ bytes for the Redis protocol.
- **Business converter** (when present) maps `Order` to `OrderSummary` before serialization and verifies version/fields after reading.

This example omits TTL to focus on terminology; real caches require expiration, invalidation, tenant isolation, and size limits. `RedisClient` is normally managed at application scope rather than created per HTTP request.

### A Custom `RedisCodec` Can Subsume the JSON Layer

Lettuce defines `RedisCodec<K,V>` with four methods:

```java
// Conceptual contract, not a complete implementation class.
ByteBuffer encodeKey(K key);
K decodeKey(ByteBuffer bytes);

ByteBuffer encodeValue(V value);
V decodeValue(ByteBuffer bytes);
```

A `RedisCodec<String,CartSnapshot>` can encode keys as UTF-8 and values as UTF-8 JSON. Here the **serializer lives inside the codec**, so the application does not call `writeValueAsString` separately. When implementing one manually, read `ByteBuffer.remaining()` and respect `position`/`limit` rather than assuming every `ByteBuffer` exposes a backing `array()`.

In Spring Data Redis, `RedisSerializer<T>` is the direct extension point for keys, values, hash keys, and hash values on `RedisTemplate`. Typically keys use a UTF-8 serializer while values use a typed JSON serializer matching the DTO; once the template configures a JSON serializer, the application must not JSON-encode strings a second time.

```text
Option A: Lettuce String connection
  OrderSummary -> Jackson JSON string -> Redis String codec -> bytes

Option B: Spring Data RedisTemplate
  OrderSummary -> RedisSerializer (JSON bytes) -> Redis connection

Option C: Lettuce custom RedisCodec<String,OrderSummary>
  OrderSummary -> custom codec (JSON bytes) -> Redis
```

Never call Jackson to produce a JSON string and then pass **that string** through a JSON serializer: the result becomes a double-quoted/escaped JSON string. Likewise, changing a key serializer can make existing keys "disappear" from the application even though they remain in Redis, because the new key bytes no longer match the old key bytes.

### Risks in Choosing a Serializer

- **Java native serialization** is poorly suited for cross-service caching: it couples to Java classes, breaks easily on refactors, and poses security vulnerabilities when deserializing untrusted bytes.
- **JSON with arbitrary type metadata** must restrict allowed classes; never enable unrestricted polymorphic deserialization on untrusted payloads.
- **Typed JSON bound to stable DTOs** is easier to inspect and migrate than JSON embedding internal class names, at the cost of size and parsing overhead.
- **MessagePack/CBOR/Protobuf/Avro** can optimize payload size or schema enforcement when needed, still requiring versioning and compatibility rules.

For cached data, you can bump a key prefix from `v1` to `v2` and let old keys expire. For durable data, changing serializers requires a backward-read/migration plan rather than merely swapping configuration.

## 6. Cassandra: `TypeCodec` for CQL Column Values

Cassandra Java Driver 4.x maps individual **CQL values** to Java types via `TypeCodec<T>`. Built-in codecs cover standard CQL types like `text`, `bigint`, `uuid`, and `timestamp`. Codecs do not replace decisions about partition keys, clustering columns, or read/write consistency.

Table example:

```sql
CREATE TABLE orders_by_id (
    tenant_id text,
    order_id text,
    status_code text,
    total_minor_units bigint,
    currency text,
    created_at timestamp,
    PRIMARY KEY ((tenant_id, order_id))
);
```

An adapter can combine built-in codecs with domain converters:

```java
import com.datastax.oss.driver.api.core.CqlSession;
import com.datastax.oss.driver.api.core.cql.PreparedStatement;
import com.datastax.oss.driver.api.core.cql.Row;
import java.time.Instant;

public final class CassandraOrderRowExample {
    private final CqlSession session;
    private final PreparedStatement find;
    private final OrderStatusConverter statuses = new OrderStatusConverter();

    public CassandraOrderRowExample(CqlSession session) {
        this.session = session;
        this.find = session.prepare(
            "SELECT status_code, total_minor_units, currency, created_at " +
            "FROM orders_by_id WHERE tenant_id=? AND order_id=?"
        );
    }

    public OrderView find(String tenantId, String orderId) {
        Row row = session.execute(find.bind(tenantId, orderId)).one();
        if (row == null) return null;

        return new OrderView(
            orderId,
            statuses.fromStoredCode(row.getString("status_code")),
            new Money(row.getString("currency"), row.getLong("total_minor_units")),
            row.getInstant("created_at")
        );
    }

    public record OrderView(
        String orderId, OrderStatus status, Money total, Instant createdAt
    ) {}
}
```

Here, `getString`, `getLong`, and `getInstant` rely on the driver's built-in codecs, whereas `statuses.fromStoredCode` and `new Money(...)` perform **business conversion** after column decoding. `TypeCodec` handles Java ↔ CQL column value; the adapter assembles multiple columns into an object.

When a custom codec is warranted for a Java type matching a specific CQL type, implement and register `TypeCodec<T>`. However, if a value object has multiple queryable fields, it is usually cleaner to store them as separate columns and map in the adapter or Spring Data Cassandra. Packing everything into a `blob` sacrifices column-level filtering and indexing.

Note that Cassandra `timestamp` uses millisecond resolution. Persisting a nanosecond `Instant` into `timestamp` truncates sub-millisecond precision; round-trip tests should compare **at the promised precision** rather than expecting nanoseconds to survive. For `decimal`, `varint`, `uuid`, or collection types, pick matching Java types/codecs and test overflow, nulls, and ordering.

### A Converter Cannot Fix a Wrong Query Design

If data is partitioned by `(tenant_id, order_id)`, no better codec can fix a query by `customer_id`. Serving orders by customer and time requires a suitable table/read model and partition key. Codecs control **value representation**; your access model determines **which partitions and rows get read**.

## 7. Neo4j: `Value` and `Record`, Distinct from MongoDB `CodecRegistry`

The Neo4j Java Driver passes parameters as Cypher values and returns results in `Record` instances containing `Value` entries. Bolt protocol encoding is managed internally by the driver. Applications typically map between `Value`/nodes/relationships and DTOs/domain types directly, rather than registering a global driver-level `Codec<Order>`.

Query projection example:

```java
import java.util.List;
import org.neo4j.driver.Driver;
import org.neo4j.driver.Record;
import org.neo4j.driver.Session;
import static org.neo4j.driver.Values.parameters;

public final class Neo4jOrderQueries {
    private final Driver driver;

    public Neo4jOrderQueries(Driver driver) {
        this.driver = driver;
    }

    public List<OrderGraphView> forCustomer(String tenantId, String customerId) {
        try (Session session = driver.session()) {
            return session.executeRead(tx -> tx.run(
                "MATCH (c:Customer {tenantId: $tenantId, id: $customerId})" +
                "-[:PLACED]->(o:Order) " +
                "RETURN o.id AS orderId, o.statusCode AS statusCode",
                parameters("tenantId", tenantId, "customerId", customerId)
            ).list(this::toView));
        }
    }

    private OrderGraphView toView(Record row) {
        return new OrderGraphView(
            row.get("orderId").asString(),
            OrderStatus.fromCode(row.get("statusCode").asString())
        );
    }

    public record OrderGraphView(String orderId, OrderStatus status) {}
}
```

`row.get(...).asString()` converts the driver's `Value` to `String`; `OrderStatus.fromCode(...)` maps the storage code to the domain enum. Each step has a distinct responsibility. The example omits explicit database selection and detailed tenant authorization to focus on mapping; production code must pin the target database, create indexes/constraints, check nulls, and enforce tenant access controls.

Node and relationship properties do not accept arbitrary complex domain objects like `Money` directly. Adapters generally decompose them into scalar properties (e.g., `currency`, `totalMinorUnits`) or use Spring Data Neo4j property conversion. Encoding `Money` as a JSON string inside one property makes numeric filtering/sorting harder than storing properly typed properties.

When using Spring Data Neo4j, property converters belong to **Spring's mapping layer**, not a "Bolt codec" in the driver. As with MongoDB and Cassandra, choose converters aligned with the framework actually executing database access.

## 8. Designing Data Representation Contracts for Safe Deployment

Even renaming a single Java field can make previously stored data unreadable if the storage schema depends directly on class or enum names. Treat the storage format as a **contract that outlives any single application process**.

### Decisions to Lock Down

| Concern | Question to Answer | Example Convention |
| --- | --- | --- |
| Field names | Can they survive Java refactors unchanged? | `statusCode` stays fixed even if `OrderStatus` is renamed |
| Type IDs | How are object types distinguished? | `type: "order_summary"` checked against an allowlist |
| Schema version | How are legacy records identified and migrated? | `schemaVersion: 2`, reading both v1 and v2 during transition |
| Null/missing | Does an absent field differ from null? | Missing `currency` → error or explicit migration rule |
| Enums | How are unknown codes handled? | Reject on commands; controlled fallback display on queries |
| Time | UTC, timezone, and precision? | ISO-8601 in JSON; verify ms precision for BSON/CQL timestamps |
| Numbers | Long, Decimal128/decimal, or floating point? | Money stored as `long` minor units + `currency` |
| Secrets/PII | Are raw JSON/BSON payloads logged on decode failures? | Log ID and error code; redact sensitive payload data |
| Redis keys | How are key bytes versioned? | `order-summary:v2:{tenant}:{id}` with stable prefix and encoding |

### Schema Evolution Strategy

Suppose Redis v1 holds:

```json
{"schemaVersion":1,"id":"O-100","status":"paid"}
```

Version 2 adds the order total:

```json
{
  "schemaVersion":2,
  "id":"O-100",
  "status":"paid",
  "total":{"currency":"VND","minorUnits":300000}
}
```

A v2 deserializer must not treat a missing `total` as `0 VND` if that skews reports. Valid options include: accepting v1 as having `total` absent, reloading the total from the authoritative source, or explicitly invalidating v1 cache keys. For short-TTL caches, bumping the key prefix is often simpler than supporting multiple versions. For durable stores, plan backward reads, staged migrations, and rollback paths.

Apply **expand–migrate–contract** for major schema changes: deploy readers that understand both old and new formats, backfill or dual-write under control, monitor the declining rate of legacy records, and only then drop legacy support. When multiple apps/consumers deploy independently, verify both forward and backward compatibility.

## 9. Real-World Bugs in Codecs, Serializers, and Converters

| Symptom | Likely Cause | How to Diagnose and Fix |
| --- | --- | --- |
| Redis `GET` returns null after deploy even though keys exist | Key serializer, prefix, or encoding changed | Compare key bytes and prefixes before/after; migrate or retain backward reader |
| Read-back JSON contains unexpected `\"...\"` escaping | JSON was serialized twice | Trace where Jackson emits JSON and where the framework serializer wraps the value |
| Cassandra column read throws codec/type error | Requested Java type mismatches CQL type/codec registry | Inspect CQL schema and `row.getXxx` calls; register proper codec if needed |
| MongoDB fields missing after class change | POJO mapping conventions/converters changed field names | Inspect actual BSON, `_id` mapping, schema version, and run round-trip tests |
| Neo4j `asString()` fails | Property is null, absent, or non-string | Check Cypher `RETURN`, `Value.isNull()`, and explicit validation |
| Timestamps drift by sub-millisecond nanoseconds | Database stores lower temporal resolution | Confirm unit and precision; normalize before assertions |
| Monetary mismatch across JSON round-trip | Floating point used or undocumented currency conversion | Use minor units/decimals properly, store `currency`, check overflow |
| Legacy records decoded as default enum | Converter swallowed errors or defaulted to `UNKNOWN` on commands | Enforce migration rules; reject commands on invalid status |
| OutOfMemoryError when reading cache | Deserializer receives oversized object or deep nesting | Bound payload/depth, paginate/split records, measure P99 size |
| Codec change breaks field queries | Structured fields collapsed into an unindexed blob or string | Keep queryable fields separate; verify indexes and query plans |

**Error observability rule:** error messages should identify the type, field, and schema version involved, without logging entire payloads containing PII, tokens, or sensitive business data. When a record fails to decode, never silently drop it and make a query appear empty.

## 10. Testing the Conversion Pipeline and Real Queries

Do not test `encode` in isolation; test the reverse read path and queries on each target engine:

1. **Semantic round-trip:** `decode(encode(value))` preserves required properties. When an engine reduces timestamp resolution, normalize before comparing.
2. **Null, missing, unknown:** test absent fields, `null`, unrecognized enums, empty strings, out-of-range numbers, empty collections, and legacy versions.
3. **Types and charsets:** test Vietnamese Unicode text, special characters in keys, UUIDs, valid negative numbers, non-UTF-8 bytes, and `ByteBuffer` with non-zero `position`.
4. **Cross-version compatibility:** new code reads legacy data; old code tolerates new data during rolling deploys when required.
5. **Queryable structure:** MongoDB stores expected fields/indexes; Cassandra uses right CQL types and partition keys; Neo4j properties have right types; Redis uses right key bytes, prefixes, and TTLs.
6. **Failures and observability:** test truncated payloads, undecodable records, post-write timeouts, and client retries; ensure no duplicate writes or silent data loss.
7. **Performance:** measure encode/decode CPU time, byte sizes, allocations, and P95/P99 latency under concurrent load; heavy serialization can saturate Java CPU/GC even when database queries are fast.

### Pure Java Converter Test Example

```java
import org.junit.jupiter.api.Test;
import static org.junit.jupiter.api.Assertions.*;

class OrderStatusConverterTest {
    private final OrderStatusConverter converter = new OrderStatusConverter();

    @Test
    void roundTripEveryStatus() {
        for (OrderStatus original : OrderStatus.values()) {
            String stored = converter.toStoredCode(original);
            assertEquals(original, converter.fromStoredCode(stored));
        }
    }

    @Test
    void rejectsUnknownStatus() {
        assertThrows(IllegalArgumentException.class,
            () -> converter.fromStoredCode("archived_unknown"));
        assertThrows(IllegalArgumentException.class,
            () -> converter.fromStoredCode(null));
    }
}
```

Converter unit tests verify Java rules only. You still need **integration tests** against real drivers and databases (or Testcontainers) to verify BSON representations, Redis byte formats, Cassandra CQL values, and Neo4j properties. If a bug lies in a driver codec, unit tests on pure converters will miss it.

### End-to-End Verification Matrix with the `Money` Example

| Store | Test Write | Read / Verification | Risks to Watch |
| --- | --- | --- | --- |
| MongoDB | `{currency:"VND", minorUnits:300000}` | Read BSON and map to `Money`; test `currency` query | Schema, integer types, indexed fields |
| Redis | JSON value with `schemaVersion`, versioned key | Compare raw bytes and decode typed object | Key prefix, TTL, double-JSON encoding, type metadata |
| Cassandra | Two columns: `currency text`, `total_minor_units bigint` | `getString`, `getLong`, then `new Money` | CQL types, overflow, query-aligned partition |
| Neo4j | Two properties: `currency`, `totalMinorUnits` | `Record.get(...).asString()/asLong()`, then map | Null properties, numeric types, Cypher projection |

This expresses the same **business meaning** across four distinct representations. The goal is not identical binary layouts across all stores, but ensuring the application recovers accurate semantics and queries expected structures.

## 11. Practice Scenario

A Java application has a `ProductPrice` domain model with `productId`, `Money`, `lastUpdatedAt`, and status `ACTIVE/INACTIVE`. MongoDB holds the authoritative source; Redis caches current prices; Cassandra stores price-change history by product and date; Neo4j stores co-purchased product relationships for recommendations.

**Tasks:**

1. For each store, specify the **persistence representation** and the **codec/serializer/converter point** encoding `Money` and status.
2. Describe the MongoDB format for querying by `currency` and price; the Redis format for TTL caching and non-breaking schema updates; CQL types for price history; and Neo4j properties used in queries.
3. Write a driver-independent `PriceStatus ↔ String` converter that handles invalid codes.
4. Describe three minimum tests: round-trip, legacy version data, and index/partition queries against real databases.
5. Explain how to maintain consistency when MongoDB writes a new price successfully but Redis cache invalidation fails, and why serializers alone cannot solve this.

**Implementation hints:** the domain keeps `Money` in minor units; MongoDB can store `currency` and `minorUnits` as fields for indexing; Redis stores typed JSON with a versioned key prefix and TTL; Cassandra stores `productId` + date bucket and price columns aligned to history queries; Neo4j stores basic property values or only product references if the graph focuses purely on relationships. The converter maps statuses via stable codes; codecs/serializers handle wire/storage formats. After updating MongoDB, invalidate cache and handle retries/reconciliation via durable events; cache reads must define an explicit stale-data policy. Correct encoding/decoding never guarantees atomic updates across two stores.

**Key reminder:** always ask **"which type is this layer converting from and to, for what purpose, and at which boundary?"** Codecs, serializers, and converters may overlap depending on the library, yet the storage contract, decoding safety, version compatibility, and queryability must always be designed and tested explicitly.
