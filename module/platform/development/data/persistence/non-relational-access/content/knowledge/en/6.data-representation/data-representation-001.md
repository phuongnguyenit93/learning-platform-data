# Mapping Java Types to Store-Specific Data Types

In the **DATA_PERSISTENCE_NON_RELATIONAL_ACCESS** module, a Java application accesses four NoSQL storage families: **document** (MongoDB), **key-value** (Redis), **wide-column** (Cassandra), and **graph** (Neo4j). Each system has a different type system and storage model. Therefore, a Java field such as `BigDecimal total`, `Instant createdAt`, or `UUID orderId` does not necessarily have an identical equivalent representation across all four systems.

**Type mapping** is the set of rules for transforming data in Java into a format accepted by the storage engine and reconstructing the Java data when reading it back. Those rules affect **precision, value range, the meaning of `null`, sort order, indexing, querying, version compatibility, and data safety**.

For example, consider an order with a total amount of `123456.78`, a creation timestamp of `2026-11-29T09:30:00.123Z`, a UUID order ID, and a list of line items. If you pass the entire Java object into a default serializer without considering the target system, you may round monetary values, lose timestamp precision, change UUID representations across driver versions, or turn a nested structure into a string that cannot be queried by field.

The goal of this lesson is to build **intentional** mappings from the Java business model to the actual stored data, and to verify round-trip reads on MongoDB, Redis, Cassandra, and Neo4j.

## 1. Three Data Type Layers to Distinguish

A Java class and a database record should not be treated as identical objects. A practical design typically has three layers:

~~~text
Java domain model / DTO
        |  Conversion and validation rules
        v
Persistence representation / document / field map
        |  Driver, codec, or serializer
        v
Actual storage types of MongoDB / Redis / Cassandra / Neo4j

On read: reverse from stored data -> codec -> mapper -> domain object.
~~~

Suppose Java uses:

~~~java
import java.math.BigDecimal;
import java.time.Instant;
import java.util.List;
import java.util.Map;
import java.util.UUID;

enum OrderStatus { NEW, PAID, CANCELLED }

record OrderItem(String sku, int quantity, BigDecimal unitPrice) {}

record OrderSnapshot(
    UUID orderId,
    UUID customerId,
    BigDecimal total,
    String currency,
    Instant createdAt,
    OrderStatus status,
    List<OrderItem> items,
    Map<String, String> attributes
) {}
~~~

This is the **business model**, not the physical schema. MongoDB can store all `items` inside a single document; Redis may only store the status and total in a hash for caching; Cassandra may store one row per event or a table keyed by customer; Neo4j can represent customers and orders as two nodes connected by a relationship. Using different storage structures for the same data does not mean having four equal sources of truth: the application must define which store is authoritative and how projections are synchronized.

Before mapping, agree on:

- **Business meaning:** what currency applies to the monetary amount, is the identifier immutable, and is the time an absolute instant or a local date?
- **Value range:** can numbers be negative or exceed 64 bits; can strings be empty; can dates be before 1970?
- **Absence semantics:** do an unprovided field, a `null` field, and an empty-value field mean different things?
- **Query requirements:** do you need to filter/sort by fields, or only read an entire blob by key?
- **Compatibility requirements:** will old and new code versions read the data concurrently during deployment?

## 2. Common Java Type Mapping Table

The table below describes **common choices**, not an automatic rule of every framework or codec. The Redis column describes the representation the application chooses when using Redis Strings/Hashes; Redis does not have Java-typed columns like a SQL table.

| Meaning / Java | MongoDB BSON | Redis | Cassandra CQL | Neo4j property |
| --- | --- | --- | --- | --- |
| `String` | String | Bytes/string per codec (usually UTF-8) | `text` / `varchar` / `ascii` | `STRING` |
| `boolean` / `Boolean` | Boolean | String `true/false` or `0/1` by convention | `boolean` | `BOOLEAN` |
| `int` / `Integer` | Int32 | Numeric string or custom-encoded bytes | `int` (32 bit) | `INTEGER` (64 bit) |
| `long` / `Long` | Int64 | Numeric string; integer commands when valid | `bigint` (64 bit) | `INTEGER` (64 bit) |
| `float` / `double` | Double (BSON has no Float32) | Decimal string or sorted set score (double) | `float` / `double` | `FLOAT` (double) |
| `BigDecimal` | Decimal128 when within supported range; or string by convention | Decimal string or integer in smallest units | `decimal` | Decimal string or scaled integer |
| `BigInteger` | No arbitrary BSON BigInteger; range check/encoding required | Arbitrary numeric string if only storing/reading | `varint` | No integer beyond 64 bits; use string/other representation |
| `UUID` | Binary subtype 4 (standard) or canonical string | String/bytes | `uuid`, `timeuuid` when semantics match | Usually canonical string |
| `Instant` | BSON DateTime: milliseconds since UTC epoch | ISO-8601/epoch by convention | `timestamp`: milliseconds since epoch | `datetime` with appropriate offset/zone |
| `LocalDate` | ISO string or explicit DateTime convention | ISO string `yyyy-MM-dd` | `date` | `date` |
| `LocalTime` | ISO string / integer depending on design | ISO string / integer depending on design | `time` | `localtime` / `time` per business rules |
| `byte[]` / `ByteBuffer` | BSON Binary | Raw bytes in value | `blob` (`ByteBuffer`) | Byte array when supported as a property type |
| `List<T>` | BSON Array, elements can be nested | Redis List/Set/Sorted Set or a serialized value | `list<T>`, `set<T>` if elements are valid CQL types | Array of supported property type; not an arbitrary array of nested maps |
| `Map<String,T>` | Embedded document if keys are valid | Redis Hash or JSON/protobuf in value | `map<K,V>` with valid CQL types | Map used as Cypher parameter/result; **cannot store an entire map as one property** |
| `enum` | Usually stored as a defined name/code | String/bytes | Usually `text` or a defined code | Usually `STRING` |

**You must distinguish between "the driver can convert it" and "the value is stored unchanged."** For example, Java `Instant` preserves nanosecond precision, whereas BSON DateTime and Cassandra `timestamp` typically store **milliseconds**. Sub-millisecond nanosecond data will be lost if written only to a timestamp field of that kind.

### 2.1. Primitives, Wrappers, and Optional Fields

In Java, `int` and `boolean` cannot hold `null`, whereas `Integer` and `Boolean` can. When the database returns a missing value or `null`, do not accidentally turn it into `0` or `false`: those values can change business meaning.

For example, an "unverified" status differs from "verified and the result is false." A Java field can express this distinction clearly using a wrapper, a status type, or a dedicated DTO. `Optional<T>` is useful at the API/service layer, but **you should not assume every persistence mapper understands `Optional` out of the box**. Define explicitly how `Optional.empty()` translates to an absent field, `null`, or a default value.

For Java records, the constructor receives all declared components; some mappers require codec configuration, constructor binding, or supporting modules. Round-trip tests must run through the exact mapper used in production, not just by visually inspecting JSON.

## 3. MongoDB: From Java to BSON

MongoDB stores documents in **BSON**, where each field has an independent type. This is an advantage when nested structures are needed, but it also means you must choose numeric, temporal, and ID types carefully so querying and sorting do not produce surprises.

### 3.1. Basic BSON Types and a Java Example

The MongoDB Java Sync Driver can operate directly with `org.bson.Document`. For the `OrderSnapshot` model above, an intentional mapping looks like this:

~~~java
import org.bson.Document;
import org.bson.types.Decimal128;

import java.util.Date;
import java.util.stream.Collectors;

Document doc = new Document("_id", order.orderId().toString())
    .append("customerId", order.customerId().toString())
    .append("total", new Decimal128(order.total()))
    .append("currency", order.currency())
    .append("createdAt", Date.from(order.createdAt()))
    .append("status", order.status().name())
    .append("items", order.items().stream()
        .map(item -> new Document("sku", item.sku())
            .append("quantity", item.quantity())
            .append("unitPrice", new Decimal128(item.unitPrice())))
        .collect(Collectors.toList()))
    .append("attributes", new Document(order.attributes()));

collection.insertOne(doc);
~~~

This snippet assumes `order` of type `OrderSnapshot` and `collection` of type `MongoCollection<Document>` are already initialized. Storing UUIDs as strings keeps the example clear and is not meant to claim strings are the best choice for every system.

The resulting stored document has the following conceptual structure:

~~~javascript
{
  _id: "11111111-1111-1111-1111-111111111111",
  customerId: "22222222-2222-2222-2222-222222222222",
  total: NumberDecimal("123456.78"),
  currency: "VND",
  createdAt: ISODate("2026-11-29T09:30:00.123Z"),
  status: "NEW",
  items: [
    { sku: "P-01", quantity: 2, unitPrice: NumberDecimal("61728.39") }
  ],
  attributes: { channel: "mobile" }
}
~~~

`NumberDecimal` and `ISODate` here are familiar MongoDB Shell notations, **not standard JSON**. In *Extended JSON*, those same BSON types have different notations. Never assume that converting to standard JSON and parsing it back will preserve BSON Decimal128, Date, and Binary types.

### 3.2. Numbers, Currency, and the Decimal128 Range

MongoDB has BSON Int32, Int64, Double, and Decimal128. Java's `BigDecimal` has arbitrary precision; **Decimal128 cannot hold every representable BigDecimal**. Decimal128 supports up to **34 significant digits** and has exponent bounds. If a value exceeds the Decimal128 range or a codec lacks a mapping rule, conversion may fail or require an agreed-upon rounding policy.

Example of what not to do:

~~~java
double approximate = order.total().doubleValue(); // Loses decimal precision.
doc.append("total", approximate);                // BSON Double.
~~~

For currency, reasonable options include:

- Use **Decimal128** when the monetary range and precision/scale are verified.
- Use an **integer in the smallest currency unit** (e.g., cents) when scale is fixed; `Long` can be used if it fits within 64 bits.
- Use a **canonical decimal string** if you need to preserve numbers larger than the native range, while accepting that numeric comparison/sorting will require additional handling.

Do not store monetary amounts as `double` just because an API accepts it. Also store `currency` and the scale policy, because `"123.45"` alone does not tell you the currency unit.

### 3.3. UUID, ObjectId, and Consistency in Query Keys

By default, MongoDB often generates an `ObjectId` for `_id` when the application does not supply one. That is a dedicated BSON type (`org.bson.types.ObjectId`), **different** from Java's `UUID`. You can choose ObjectId, UUID, or a string as your ID, but you must use it consistently across all collections, queries, and APIs.

If you choose UUID as BSON Binary, configure a consistent **UUID representation**, typically subtype 4 (*standard*). Historically, the MongoDB Java Driver had different legacy UUID representations; reading UUIDs generated by older systems without specifying the representation can lead to mismatched keys or codec errors. During migration, inspect the actual values on disk before changing driver settings.

### 3.4. Dates, Times, and Nested Structures

`Date.from(Instant)` converts an instant to BSON DateTime (UTC milliseconds). If the original `Instant` contains sub-millisecond nanoseconds, that part is not preserved. `LocalDate` represents a **calendar date without a time zone**, so do not automatically convert it to "00:00 UTC" if the business domain actually uses a local date. You can store an ISO `yyyy-MM-dd` string or another documented convention; the choice affects sorting and range filtering.

MongoDB allows nested documents and arrays, so `items` can be represented directly. However, if a list grows unboundedly, a BSON document has a size limit of around **16 MiB**, and nested updates are prone to contention. For large datasets or independent reads/writes, split into separate collections or use another model.

Field keys from `Map<String, String>` must be validated: field names containing `.`, `$`, or special characters may face handling rules or restrictions in drivers, update commands, indexes, and external tools. Do not use user-supplied keys directly as field paths without escaping/validation rules.

### 3.5. Object Encoding and Decoding

`Document` mapping is explicit but can produce boilerplate. The MongoDB Java Driver supports **codec registries / POJO codecs**; Spring Data MongoDB has its own converters and mapping mechanisms. When using automatic mapping, configure and test field names, enums, UUIDs, `BigDecimal`, `Instant`, Java `record` types, and classes with custom constructors. Which types a library supports depends on the **driver/framework version and codec configuration**; the example above intentionally maps manually to expose key decisions.

## 4. Redis: Data Is Bytes; Structures and Codecs Are Chosen by the Application

Redis does not directly store Java objects or field "column types." Redis provides **data structures** such as String, Hash, List, Set, Sorted Set, and Stream, with keys and values represented as bytes at the protocol level. The Java client uses a codec/serializer to convert `String`, JSON, Protobuf, or bytes into those structures.

### 4.1. Choosing Structures by Access Pattern

| Java Data | Common Redis Representation | Consequences |
| --- | --- | --- |
| A complete cached object | `SET key jsonBytes` / JSON text via serializer | Easy to store and fetch the whole object; updating a single field requires read/write-back or a suitable extension |
| `Map<String, String>` | `HSET key field value` / Hash | Convenient to read/edit a single field; fields still require encoding conventions |
| Insertion-ordered list | List, e.g. `LPUSH` / `LRANGE` | Suitable for queues/simple lists; not automatically an attribute search index |
| Unique set | Set, e.g. `SADD` | Suitable for membership; no business ordering |
| Leaderboard / time ranking | Sorted Set with double score | Ordered by score; must account for precision and tied scores |
| Append-only event stream | Stream, e.g. `XADD` / `XREADGROUP` | ID, fields, and consumer semantics provided by Redis; payload still needs an application schema |

Example using Lettuce's synchronous API and a Redis Hash for an order **read projection**:

~~~java
import io.lettuce.core.api.StatefulRedisConnection;
import java.util.Map;

// redisClient is initialized and lifecycle-managed at application scope.
try (StatefulRedisConnection<String, String> connection = redisClient.connect()) {
    var commands = connection.sync();
    String key = "order:view:" + order.orderId();
    commands.hset(key, Map.of(
        "customerId", order.customerId().toString(),
        "total", order.total().toPlainString(),
        "currency", order.currency(),
        "createdAt", order.createdAt().toString(),
        "status", order.status().name()
    ));
    commands.expire(key, 300); // 300-second TTL for cached data.

    Map<String, String> fields = commands.hgetall(key);
    // Application mapper parses UUID, BigDecimal, Instant, enum and validates.
}
~~~

In the Hash above, `total` is a **decimal string** and `createdAt` is an ISO-8601 string. Redis does not automatically know they are `BigDecimal` and `Instant`; the Java mapper is responsible for parsing, validating, and handling missing fields. TTL is a caching decision and is inappropriate if this were an authoritative order record requiring durable storage.

### 4.2. Numeric Representation When Atomic Operations Are Needed

Redis supports integer commands like `INCRBY` on String values that represent valid integers within the supported range. If you need to adjust inventory atomically, you typically use an **integer** rather than writing a JSON string and performing client-side read-modify-write.

~~~text
SET stock:P-01 100
DECRBY stock:P-01 2
GET stock:P-01
~~~

`DECRBY` is atomic as a **single command**, but by itself it does not prevent negative inventory; checking and decrementing only when stock is sufficient requires an appropriate atomic mechanism (such as a Lua script or conditional operation) and a retry policy. For currency, an integer in the smallest unit can be used, but overflow and scale must be considered. Sorted Set scores use **double**; do not use scores as the source of truth for monetary amounts requiring decimal precision.

### 4.3. Serializers, Versioning, and Binary Data

When using a UTF-8 String codec, only values encoded as strings can be read as strings. A value containing Protobuf bytes or an image cannot be safely read with an arbitrary `StringRedisCodec`. If you need bytes, use a codec with the appropriate value type, such as `RedisCodec<String, byte[]>` in Lettuce, or work with raw bytes as supported by your client.

If using JSON for caching:

~~~json
{
  "schemaVersion": 2,
  "orderId": "11111111-1111-1111-1111-111111111111",
  "total": "123456.78",
  "currency": "VND",
  "createdAt": "2026-11-29T09:30:00.123Z",
  "status": "NEW"
}
~~~

`total` is intentionally a string. This is an **application data contract**, not "Redis automatically mapping `BigDecimal`." `schemaVersion` lets readers distinguish old and new formats during rolling deployments of multiple service versions. Do not use **Java native serialization** (`ObjectOutputStream`/`Serializable`) as a long-term storage format across deployments: it is tightly coupled to Java classes, hard to inspect, and poses security risks if untrusted data is deserialized.

## 5. Cassandra: Explicit Matching Between Java Types and CQL Types

Cassandra defines types in the **CQL schema**. The Java Driver provides codecs for many common types; for the 4.x driver line, the key mappings include:

| CQL | Common Java Type | Notes |
| --- | --- | --- |
| `ascii`, `text`, `varchar` | `String` | `ascii` restricts the character set; use `text` for Unicode data |
| `boolean` | `Boolean` / `boolean` | Check for null before unboxing to a primitive |
| `int` / `smallint` / `tinyint` | `Integer` / `Short` / `Byte` | Choose the matching signed numeric range |
| `bigint` / `counter` | `Long` | `counter` has dedicated update semantics and is not treated like a regular bigint column |
| `varint` | `BigInteger` | Can exceed the 64-bit range |
| `decimal` | `BigDecimal` | Supports arbitrary-precision decimals within system and resource limits |
| `float` / `double` | `Float` / `Double` | Floating-point numbers; do not use for exact currency |
| `uuid` / `timeuuid` | `UUID` | `timeuuid` carries time-based semantics and is not interchangeable with any arbitrary UUID |
| `timestamp` | `Instant` | Instant value with millisecond resolution |
| `date` | `LocalDate` | Calendar date without time zone |
| `time` | `LocalTime` | Time of day; CQL supports nanosecond resolution |
| `duration` | `CqlDuration` | Contains months, days, and nanoseconds; not always equivalent to `java.time.Duration` |
| `blob` | `ByteBuffer` | Watch position/limit and memory handling |
| `inet` | `InetAddress` | IPv4/IPv6 address |
| `list<T>` / `set<T>` | `List<T>` / `Set<T>` | Element type must have a valid codec |
| `map<K,V>` | `Map<K,V>` | Key/value types must be CQL-compatible |
| UDT / tuple | `UdtValue` / `TupleValue` | Requires codec/mapping matching schema definition |

**Exact support depends on the driver/Cassandra version** and the CQL types used. Custom or newer types may require registering codecs. Never assume Java `Object` or arbitrary generic types can be automatically written to CQL.

### 5.1. Schema and Prepared Statement Example

~~~sql
CREATE TABLE order_snapshots_by_id (
    order_id     uuid PRIMARY KEY,
    customer_id  uuid,
    total        decimal,
    currency     text,
    created_at   timestamp,
    status       text
);
~~~

In Java Driver 4.x:

~~~java
import com.datastax.oss.driver.api.core.cql.BoundStatement;
import com.datastax.oss.driver.api.core.cql.PreparedStatement;
import com.datastax.oss.driver.api.core.cql.Row;

// session: CqlSession configured and reused at application scope.
PreparedStatement insert = session.prepare(
    "INSERT INTO order_snapshots_by_id " +
    "(order_id, customer_id, total, currency, created_at, status) " +
    "VALUES (?, ?, ?, ?, ?, ?)"
);

BoundStatement bound = insert.bind(
    order.orderId(),          // UUID -> uuid
    order.customerId(),       // UUID -> uuid
    order.total(),            // BigDecimal -> decimal
    order.currency(),         // String -> text
    order.createdAt(),        // Instant -> timestamp (milliseconds)
    order.status().name()     // enum -> text
);
session.execute(bound);

Row row = session.execute(
    session.prepare(
        "SELECT total, created_at FROM order_snapshots_by_id WHERE order_id = ?"
    ).bind(order.orderId())
).one();

if (row != null && !row.isNull("total")) {
    java.math.BigDecimal total = row.getBigDecimal("total");
    java.time.Instant createdAt = row.getInstant("created_at");
}
~~~

For performance, prepared statements should be **prepared once and reused**, rather than re-prepared on every request as shown in the condensed read path above. Settings such as timeouts, paging, local datacenter, consistency level, idempotency, and error handling must be configured for the actual workload.

### 5.2. Collections and UDTs Are Not an Unbounded Replacement for Documents

Cassandra provides `list`, `set`, `map`, and UDTs. However, stuffing an unbounded `items` list into a single row can create large rows/partitions, high update costs, and significant tombstones. If you need to query individual `OrderItem` entries, it is usually better to design a table with partition and clustering keys aligned to the access pattern, such as `order_items_by_order`.

With UDTs, the mapper must know the keyspace's UDT schema; for UDTs used inside collections or when an immutable value is required, `frozen` rules affect how updates work. Do not copy a deeply nested Java object model into a single CQL column just because the driver can encode it.

### 5.3. `null`, `UNSET`, and Tombstones

In Cassandra, **writing `null` to a column** can create a *tombstone* representing a deletion, whereas **`UNSET`** (when supported by the statement/driver) tells Cassandra not to write anything for that column. These are two distinct behaviors, especially in partial updates.

Suppose a DTO updates only `status` and does not include `total`. The mapper must not automatically write `total = null` if the intent is "leave `total` unchanged." Use an update statement that includes only the modified fields, or explicitly mark parameters as `UNSET`. When reading, check `row.isNull(column)` before converting to a non-nullable primitive to avoid distorting the data's meaning.

## 6. Neo4j: Java Objects to Properties and Relationships

Neo4j models entities as **nodes**, links as **relationships**, and attributes as **properties**. It has no model for storing an arbitrary nested Java object as a single property. The Java Driver converts supported Java types into Cypher/Bolt values.

Commonly used types include `String`, `boolean`, 64-bit integers, double floats, `LocalDate`, `LocalDateTime`, offset/timezone date-time types, `Duration`, points, and arrays of supported property types. A **Map** can be passed as a Cypher parameter, but **you cannot assign an entire map as a property** on a node or relationship. Likewise, a list of maps or nested objects is not a valid property array simply because Java has `List<Map<...>>`.

### 6.1. Order Example: Nodes, Relationships, Scalar Properties

~~~cypher
MERGE (c:Customer {id: $customerId})
MERGE (o:Order {id: $orderId})
SET o.totalMinor = $totalMinor,
    o.currency   = $currency,
    o.createdAt  = $createdAt,
    o.status     = $status
MERGE (c)-[:PLACED]->(o)
~~~

Java Driver:

~~~java
import java.time.OffsetDateTime;
import java.time.ZoneOffset;
import java.util.Map;

long totalMinor = order.total()
    .movePointRight(2)
    .longValueExact(); // Valid only when the currency/scale specifies 2 decimal places.

Map<String, Object> params = Map.of(
    "customerId", order.customerId().toString(),
    "orderId", order.orderId().toString(),
    "totalMinor", totalMinor,
    "currency", order.currency(),
    "createdAt", OffsetDateTime.ofInstant(order.createdAt(), ZoneOffset.UTC),
    "status", order.status().name()
);

try (var neo4jSession = driver.session()) {
    neo4jSession.executeWrite(tx -> {
        tx.run(
            "MERGE (c:Customer {id: $customerId}) " +
            "MERGE (o:Order {id: $orderId}) " +
            "SET o.totalMinor = $totalMinor, o.currency = $currency, " +
            "    o.createdAt = $createdAt, o.status = $status " +
            "MERGE (c)-[:PLACED]->(o)",
            params
        ).consume();
        return null;
    });
}
~~~

This Java driver example uses a managed transaction; `driver` is configured and lifecycle-managed outside this snippet. `MERGE` guarantees match-or-create behavior for the pattern within the transaction context, but **it does not replace a uniqueness constraint** under concurrent requests. If `Customer.id` and `Order.id` must be unique, declare the corresponding constraints in Neo4j.

### 6.2. Money, UUIDs, Time, and Complex Structures

Neo4j `INTEGER` is a 64-bit signed integer; `FLOAT` is a floating-point number. There is no decimal property with arbitrary Java `BigDecimal` semantics like CQL `decimal`. Storing `totalMinor` as a `long` is safe **only if** the scale and range are well defined. If a currency has a different number of decimal places, obtain the scale from the currency policy and use `longValueExact()` to detect rounding or overflow. Another option is a canonical decimal string, in which case numeric queries require separate handling.

UUIDs are commonly stored as canonical strings and can be protected by uniqueness constraints. `OffsetDateTime` represents an instant with an offset, unlike `LocalDateTime` which has no time zone; when reading back, choose a Java type with matching semantics.

For `items`, you typically create nodes and relationships such as `(Order)-[:HAS_ITEM]->(OrderItem)` or another graph structure matching traversal needs. For `attributes`, you can set **individual scalar properties** after validating keys, or represent them as related nodes. Do not pass an entire `Map<String, String>` as a single property `o.attributes`; a map is a parameter container, not a valid scalar property.

## 7. Common Cases That Cause Data Loss and Semantic Bugs

### 7.1. Floating-Point Numbers, Money, and Large Integers

In Java:

~~~java
new java.math.BigDecimal("0.1")
    .add(new java.math.BigDecimal("0.2"))
    .compareTo(new java.math.BigDecimal("0.3")) == 0; // true

double x = 0.1 + 0.2;
System.out.println(x); // Usually 0.30000000000000004.
~~~

Therefore, define a **money value object** containing both amount and currency. Before writing, validate scale, sign, maximum bounds, and rounding policy:

- MongoDB: `Decimal128` if it fits within the supported range; otherwise use another representation.
- Redis: a defined decimal string or integer in minor units; do not put monetary amounts directly into a sorted-set score as the source of truth.
- Cassandra: `decimal`/`BigDecimal` or a scaled integer.
- Neo4j: integer minor units within the Long range, or a defined string representation.

Do not call `BigDecimal.doubleValue()` as a convenient shortcut when exact precision is required. Also avoid `new BigDecimal(0.1)` when you intend the exact string `"0.1"`; use `new BigDecimal("0.1")` or another intentional constructor/factory.

### 7.2. Time: Absolute Instants vs. Local Dates and Times

| Java | Meaning | Appropriate Storage |
| --- | --- | --- |
| `Instant` | A point on the UTC timeline | MongoDB Date, Cassandra timestamp (note milliseconds), Redis ISO/epoch, Neo4j datetime with offset |
| `LocalDate` | Calendar date without time zone | Cassandra date, Neo4j date, MongoDB/Redis ISO date per schema |
| `LocalDateTime` | Date and time without offset/timezone | Store only when the domain genuinely requires local clock time; if it is an absolute event, convert using an explicit zone |
| `ZonedDateTime` | Date and time with a zone such as `Asia/Ho_Chi_Minh` | Store instant/offset and **zone ID** if the domain needs to reconstruct time zone rules |

Example:

~~~java
import java.time.*;

LocalDateTime local = LocalDateTime.of(2026, 11, 29, 16, 30);
ZoneId businessZone = ZoneId.of("Asia/Ho_Chi_Minh");
Instant eventAt = local.atZone(businessZone).toInstant();
// eventAt = 2026-11-29T09:30:00Z
~~~

Converting `LocalDateTime` to UTC without knowing the source zone is semantically wrong. When Java has nanoseconds but the store only keeps milliseconds, **specify a rounding or truncation rule** and test it. If strict ordering within the same millisecond is needed, add a sequence or event ID rather than relying on a truncated timestamp.

### 7.3. `null`, Absent Fields, and Empty Values

| System | States to Distinguish |
| --- | --- |
| MongoDB | **Missing** field, field with BSON `null`, field with empty string or empty array; `$exists` behaves differently from simple equality checks |
| Redis | Non-existent key, non-existent Hash field, existing key with empty string; TTL can also cause a key to disappear |
| Cassandra | Column with no value on read, writing `null` can create a tombstone, `UNSET` leaves the column untouched in appropriate updates |
| Neo4j | Setting a property to `null` **deletes the property**; there is no "existing property with null value" as in a BSON document |

Applying a default in a mapper (e.g., missing `status` => `NEW`) is safe only when it is part of a **documented versioning contract**. If missing data actually indicates an error, defaults can mask corrupted records. In PATCH APIs, distinguish "field omitted" from "field sent to clear"; you may need a wrapper type such as `PatchField<T>` instead of a DTO where everything collapses to `null`.

### 7.4. Enums, UUIDs, and Legacy Version Data

Storing enums via `name()` is more readable and extensible than storing `ordinal()`, but **renaming an enum** still breaks legacy data. If renaming is needed, use a stable storage code (such as `"PAYMENT_PENDING"`) and have the mapper translate to the Java enum while handling unknown values. Never silently map an unrecognized status to a valid one like `PAID`.

UUIDs must follow a uniform convention: BSON Binary subtype 4 or canonical string in MongoDB; `uuid` in Cassandra; string/bytes in Redis; string in Neo4j. Java APIs should keep `UUID` in the domain model where appropriate and convert representations only at the persistence adapter. Mixing uppercase, hyphenation, or legacy binary representations can cause record lookups to fail even when IDs "look the same."

### 7.5. Collections, Maps, and Element Ordering

`List` implies ordering; `Set` mainly expresses membership; `Map` represents a key-to-value mapping. When converting:

- MongoDB Arrays preserve element order; embedded documents support nesting but have a document size limit.
- Redis Lists are ordered; Sets do not guarantee order; Sorted Sets order by score; Hashes should not be used as ordered lists.
- Cassandra `list` and `set`/`map` have different update semantics, ordering, and costs; do not assume every collection behaves like an application-ordered list.
- Neo4j array properties only support allowed element types; lists of nested objects require a node/relationship model or another encoding with query trade-offs.

Do not serialize a Java `Set` to a JSON Array and assume stable ordering unless you define a sorting rule. For JSON used in hashing or idempotency, use canonical serialization with deterministic key ordering and explicit numeric types.

### 7.6. Binary Types and Charset Issues

Redis can store arbitrary bytes, MongoDB BSON Binary has subtypes, Cassandra `blob` pairs with `ByteBuffer`, and Neo4j supports byte array properties. When exchanging Unicode strings, use an explicit encoding such as UTF-8 and test with accented Vietnamese text, emojis, combining characters, and whitespace. Never decode byte payloads into `String` using the operating system's default charset.

With `ByteBuffer`, `position` and `limit` define the active byte region, and buffers may share backing memory. When an immutable snapshot is needed, copy or handle defensively; never assume `buffer.array()` is always accessible or contains only the exact bytes to store.

## 8. Organizing Mappers in a Java Architecture

Separate the **business model** from **representation adapters**. Each adapter is responsible for bidirectional `toStore` and `fromStore` conversion, validating data before writes and handling invalid data on reads. For example:

~~~java
interface OrderPersistenceMapper<Stored> {
    Stored toStore(OrderSnapshot order);
    OrderSnapshot fromStore(Stored stored);
}

// MongoDB Adapter:   OrderSnapshot <-> org.bson.Document.
// Redis Adapter:     OrderSnapshot <-> Map<String, String> or JSON bytes.
// Cassandra Adapter: columns in Row / BoundStatement.
// Neo4j Adapter:     nodes + relationships + appropriate properties.
~~~

The interface above only illustrates a **design boundary**. You do not have to force all four stores to implement the exact same mapper returning a full `OrderSnapshot`: Redis may hold a compact projection, Cassandra may have multiple query-driven tables, and Neo4j emphasizes relationships. Storage DTOs should reflect what actually exists in each store. If a projection omits `items`, do not fabricate an empty list and claim it is the original data.

### 8.1. Codec Rules and Schema Versioning

When using JSON, BSON codecs, CQL codecs, or Bolt value conversions, **document the exact rules**:

1. How field names, IDs, enums, and date/time formats are normalized.
2. Whether monetary amounts are stored as Decimal128/decimal, strings, or minor units; where scale and currency live.
3. How readers handle missing fields, `null`, or new types.
4. Which fields can be added or removed during mixed-version deployments.
5. Whether corrupted data is logged, skipped, quarantined, or fails the entire operation.

For example, v1 stored `total` as a JSON number and v2 stores a decimal string to avoid precision loss. A new reader can accept both formats **during the transition period**, while distinguishing exact decimals from values that passed through `double`; digits already lost in v1 cannot be recovered. Once migration completes and v1 producers are retired, the contract can be narrowed to a single type.

There is no need to add `schemaVersion` to every CQL column or property when the schema already governs it; however, for self-serialized blobs or JSON payloads, a version field helps readers identify payload structure.

### 8.2. Choosing a Source of Truth and Managing Projections

Suppose `OrderSnapshot` is primarily stored in MongoDB, while Redis holds a cache, Cassandra stores event history, and Neo4j holds customer-order relationships. These stores **do not share an automatic ACID transaction across all four systems**. Synchronizing projections requires an event publishing / outbox mechanism or appropriate workflow, idempotency keys, record versions, and failure recovery.

Data types also affect consistency: if MongoDB keeps Decimal128 while Neo4j stores a total rounded to `Long`, the two values can diverge even when synchronization succeeds. Define conversion and validation at each adapter, and clearly mark which projection fields are for display or ranking only and which must never be used for financial calculations.

## 9. Round-Trip and Data Compatibility Testing

A mapping is only proven correct when **actual data is written and read back** through the configured driver and serializer, not merely by asserting that `toStore` returns an expected object.

| Test Case | Boundary Data | What Must Be Proven |
| --- | --- | --- |
| **Integers** | `0`, `-1`, 32/64-bit boundaries | No overflow, sign loss, or silent conversion through double |
| **BigDecimal** | `0.01`, large numbers, varying scales | Exact value preserved; explicit failure when exceeding Decimal128/Long bounds |
| **Time** | Pre-epoch, nanoseconds, UTC and multiple time zones | Precision after round-trip is known; local dates are not confused with instants |
| **UUID** | Standard UUIDs, legacy UUIDs stored in BSON | Reads/writes, ID lookups, and migrations use the right representation |
| **Null/absence** | Missing field, `null`, empty string | PATCH/default semantics preserved without unintended tombstones |
| **Unicode** | Vietnamese diacritics, emojis, combining characters | UTF-8/codecs do not corrupt content |
| **Collections** | Empty, duplicates, many elements, nested | Cardinality and ordering match the target model |
| **New enums** | Status value unknown to an older version | Reader reacts per contract without inferring a paid status |
| **Schema versions** | v1 producer with v2 reader, and vice versa | Mixed-version deployment reads properly or rejects cleanly |
| **Load/limits** | Large documents, hashes with many fields, large collections | Limits and query costs are uncovered before production |

Example monetary check in Java:

~~~java
import java.math.BigDecimal;

static void assertMoneyEqual(BigDecimal expected, BigDecimal actual) {
    if (actual == null || expected.compareTo(actual) != 0) {
        throw new AssertionError("Amount changed after persistence round-trip");
    }
}
~~~

`compareTo` checks **numeric value**; `BigDecimal.equals` also checks **scale** (for example, `2.0` and `2.00` are not `equals`). If the business contract requires preserving scale, also verify `expected.scale() == actual.scale()`. For timestamps stored at millisecond resolution, comparisons should follow the **documented rounding/truncation rule** rather than assuming nanosecond preservation.

For Redis, test with the exact **codec** and data structure used in production; for MongoDB, test with the exact `CodecRegistry`, collection, and UUID representation; for Cassandra, test both `UNSET`/null and the exact CQL types; for Neo4j, test node values, arrays, and relationships rather than merely reading back a Cypher parameter. Isolate sample data in dedicated test fixtures, clean up afterward, and never confuse cached data with authoritative data.

## 10. Practice Exercise

Design a Java API `GET /orders/{orderId}` that returns order details including a UUID, total amount `BigDecimal("123456.78")`, creation `Instant`, status, line items, and an optional `couponCode`. The system uses MongoDB as the primary source of truth; Redis caches results; Cassandra serves queries by customer/time; Neo4j models relationships between customers, orders, and products.

Work through these steps in order:

1. **Create a mapping table** for each field between `OrderSnapshot` and the four representations, noting every field omitted from a projection.
2. **Choose how to store the total amount** in each store, proving no precision is lost—especially where Neo4j uses minor units and Redis stores strings.
3. **Define common date/time and UUID rules**, accounting for millisecond precision and BSON subtypes during driver upgrades.
4. **Describe missing/`null`/empty `couponCode`** across MongoDB, Redis Hash, CQL, and Neo4j properties; specify how a PATCH API should handle each case.
5. **Write round-trip integration tests** covering at least an order without a coupon, an item name with emojis, a large monetary total, and a timestamp with nanoseconds.
6. **Test a schema upgrade**, adding `discountAmount` with a clear business default; demonstrate that old and new readers do not lose data during the transition period.

A strong solution will **state explicitly where data loss is intentional** (e.g., the cache holds only a projection, timestamps are truncated to milliseconds) and where data loss is a **bug** (e.g., money converted to double, unknown enums mapped to `PAID`, a missing coupon treated as deleted).

## 11. Key Principles to Remember

Mapping Java types to NoSQL is **data contract design**, not just picking an annotation or calling `toJson()`. With MongoDB, understand BSON, Decimal128, Date, and UUID; with Redis, choose the data structure and codec/serializer; with Cassandra, respect CQL types, collections, null/`UNSET`, and codecs; with Neo4j, distinguish scalar/array properties from graph relationships.

Whenever storing monetary values, timestamps, IDs, or optional data, document the **value range, precision, absence semantics, and read-back rules**. Then verify round-trips using the actual driver and deployment configuration. Doing so enables Java applications to access all four NoSQL systems effectively while preserving data meaning across upgrades, load distribution, projection sync, and error handling.
