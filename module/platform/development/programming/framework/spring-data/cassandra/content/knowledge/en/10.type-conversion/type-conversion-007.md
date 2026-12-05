# CodecRegistry and Driver-Layer Type Mapping in Spring Data Cassandra

When a **Spring Data Cassandra** application writes an entity via a repository or `CassandraTemplate`, Java data must be transformed into values that the **Apache Cassandra Java Driver** can encode using the CQL protocol. The read path goes in reverse: the driver decodes returned data into supported Java types, and then Spring Data maps them into entities. The central component for resolving codecs at the **driver layer** is `CodecRegistry`.

This lesson belongs to the **Type Conversion** chapter of `SPRING_DATA_CASSANDRA`, focusing on how the driver selects `TypeCodec`, default mappings, `ExtraTypeCodecs`, custom codecs, codec registration, and how this differs from Spring Data's `CassandraCustomConversions`. Understanding this boundary helps resolve conversion errors, design tables properly for CQL, use paging and consistency effectively, and avoid placing domain data rules in the wrong layer.

The code snippets illustrate **Java Driver 4.x** under the `com.datastax.oss.driver.api...` namespace; class names and Spring Boot integration details may vary across version lines. Check your actual dependencies before copying snippets into a project.

## 1. Where does CodecRegistry sit in the read and write paths?

A codec converts between **a CQL type** and **a Java type**. For example, CQL `text` typically maps to `String`; `timestamp` typically maps to `Instant`. The driver needs to know how to serialize values into bytes on the Cassandra protocol and deserialize them back.

```mermaid
flowchart LR
    A["Java Entity / DTO"] --> B["Spring Data: MappingCassandraConverter"]
    B --> C["Driver: CqlSession + CodecRegistry"]
    C --> D["TypeCodec: encode"]
    D --> E["CQL protocol / Cassandra"]
    E --> F["TypeCodec: decode"]
    F --> G["Driver: Row"]
    G --> H["Spring Data: MappingCassandraConverter"]
    H --> I["Java Entity"]
```

The flow above is a **conceptual model**. For operations using `CqlSession`, `PreparedStatement`, and `Row` directly, the application can invoke codecs **without going through Spring Data mapping**. With repositories, Spring Data may convert domain objects into driver-supported types before codecs process them.

To distinguish the layers:

| Layer | Responsibility | Example |
|---|---|---|
| **Cassandra schema** | Defines columns, keys, and CQL types | `status text`, `created_at timestamp` |
| **Java Driver / CodecRegistry** | Selects `TypeCodec` and encodes/decodes CQL ↔ Java | `text` ↔ `String`; `text` ↔ enum if a codec is registered |
| **Spring Data Cassandra / MappingCassandraConverter** | Maps rows into entities, property/constructor binding, Spring converters | `@Column("status")`, `Converter<String, OrderState>` |
| **Application** | Domain rules, validation, value normalization | Code `P` means "paid" |

**Codecs do not redesign schemas.** If a table has partition key `(tenant_id, bucket_day)`, installing a new codec will not allow efficient lookups by `status` alone. Partition keys, clustering keys, consistency, and paging still follow the distributed data model.

## 2. Common default mappings

The driver includes built-in codecs for basic types; you do not need to register a codec for every field.

| CQL type | Common Java type in Driver 4.x | Notes |
|---|---|---|
| `text`, `varchar` | `String` | Character data; do not confuse with auto-mapped JSON objects |
| `ascii` | `String` | CQL `ascii` restricts the character set compared to `text` |
| `boolean` | `Boolean` / `boolean` | Null requires explicit checking for primitives |
| `int` | `Integer` / `int` | 32-bit integer |
| `bigint` | `Long` / `long` | 64-bit integer; also distinguish from counter semantics |
| `varint` | `BigInteger` | Arbitrary-precision integer |
| `decimal` | `BigDecimal` | Suitable for monetary values needing decimals, with explicit precision rules |
| `float`, `double` | `Float`, `Double` | Unsuitable for monetary amounts requiring exact precision |
| `uuid`, `timeuuid` | `UUID` | `timeuuid` has distinct value/meaning constraints |
| `timestamp` | `Instant` | Absolute point in time; does not store original timezone |
| `date` | `LocalDate` | Calendar date without time of day |
| `time` | `LocalTime` | Time of day without date or timezone |
| `blob` | `ByteBuffer` | Pay attention to `position`, `limit`, and binary data |
| `inet` | `InetAddress` | IPv4/IPv6 matching the CQL type |
| `list<text>` | `List<String>` | Collection with an explicit element type |
| `set<uuid>` | `Set<UUID>` | Set semantics per CQL |
| `map<text,int>` | `Map<String, Integer>` | Keys and values with matching codecs |
| UDT / tuple | `UdtValue` / `TupleValue` | Mapping directly to domain objects usually requires extra mapping |

The types above are common driver examples, not a promise that every Java variant such as `LocalDateTime`, `ZonedDateTime`, or `byte[]` has a default codec for the same CQL type. Some alternative mappings are provided by `ExtraTypeCodecs`.

Example of reading directly from a `Row`:

```java
UUID orderId = row.getUuid("order_id");
Instant createdAt = row.getInstant("created_at");
String status = row.getString("status");
BigDecimal total = row.getBigDecimal("total_amount");
```

Values are decoded by the driver using their corresponding codecs. You do not need to write `new MyStringCodec()` to read `text` as a `String`.

## 3. How does CodecRegistry select a codec?

The driver stores built-in and custom codecs in `CodecRegistry`. Conceptually, a lookup answers two questions:

1. What is the **CQL type** of the value/column, e.g., `text`?
2. What is the **Java type** expected by the caller, e.g., `String`, `OrderStatus`, or `List<OrderStatus>`?

You can visualize it as:

```text
CQL text + Java String          → default codec
CQL text + Java OrderStatus     → custom codec, if registered
CQL blob + Java ByteBuffer      → default codec
CQL blob + Java byte[]          → alternative codec, if registered
CQL text + Java UnsupportedType → CodecNotFoundException
```

Direct lookup API example:

```java
import com.datastax.oss.driver.api.core.type.DataTypes;
import com.datastax.oss.driver.api.core.type.codec.TypeCodec;
import com.datastax.oss.driver.api.core.type.codec.registry.CodecRegistry;
import com.datastax.oss.driver.api.core.type.reflect.GenericType;

CodecRegistry codecs = session.getContext().getCodecRegistry();

TypeCodec<String> defaultTextCodec =
    codecs.codecFor(DataTypes.TEXT, GenericType.STRING);
```

In normal read/write operations, **there is no need to call `codecFor` manually**; the driver resolves codecs when you call `get...`, `set...`, or bind values.

Important detail: the driver checks **built-in codecs** before custom codecs. Do not register a new `text` ↔ `String` codec expecting it to override `TypeCodecs.TEXT`. If you need to represent CQL `text` with a new domain type, use a distinct Java type (such as `OrderStatus`) or pass a **specific codec instance** to `get`/`set` where the driver API permits.

### Parameterized types and GenericType

Java erases generic type information at runtime in many cases. For `List<Price>` or `Optional<UUID>`, `List.class` is not enough to describe element types. The driver uses `GenericType<T>`:

```java
import com.datastax.oss.driver.api.core.type.reflect.GenericType;

GenericType<List<String>> namesType = GenericType.listOf(String.class);

// For complex nested generics:
GenericType<Map<String, List<UUID>>> complicated =
    new GenericType<Map<String, List<UUID>>>() {};
```

These examples require importing `java.util.List`, `Map`, and `UUID`. Several driver APIs offer convenience methods like `row.getList("tags", String.class)` and `boundStatement.setList(...)`; use `GenericType` when describing complex types or custom codecs completely.

## 4. CQL example: account event logs by day

Suppose a system stores events with severity levels represented by string codes. Choose a table serving the query pattern **recent events for an account on a given day**:

```sql
CREATE TABLE events_by_account_day (
    account_id uuid,
    bucket_day date,
    occurred_at timestamp,
    event_id uuid,
    severity text,
    tags list<text>,
    payload blob,
    PRIMARY KEY ((account_id, bucket_day), occurred_at, event_id)
) WITH CLUSTERING ORDER BY (occurred_at DESC, event_id DESC);
```

`(account_id, bucket_day)` is the composite partition key. `occurred_at` and `event_id` are clustering columns. Example query:

```sql
SELECT occurred_at, event_id, severity, tags, payload
FROM events_by_account_day
WHERE account_id = ?
  AND bucket_day = ?
LIMIT 20;
```

`?` placeholders are bind parameters in the driver; when running `cqlsh` manually, replace them with CQL literals. The `severity` column has CQL type `text`, while the application wants to work with a Java enum to avoid passing arbitrary strings.

## 5. Using ExtraTypeCodecs for enums: the built-in option

Driver 4.x provides several alternative codecs via `ExtraTypeCodecs`. For an enum whose names do not change, a simple option is mapping **enum name ↔ CQL text**:

```java
public enum Severity {
    INFO, WARN, ERROR
}
```

Register the codec when building the session:

```java
import java.net.InetSocketAddress;
import com.datastax.oss.driver.api.core.CqlSession;
import com.datastax.oss.driver.extras.codecs.ExtraTypeCodecs;

CqlSession session = CqlSession.builder()
    .addContactPoint(new InetSocketAddress("127.0.0.1", 9042))
    .withLocalDatacenter("dc1")
    .withKeyspace("codec_lab")
    .addTypeCodecs(ExtraTypeCodecs.enumNamesOf(Severity.class))
    .build();
```

This illustrates an **application-managed session**, assuming local Cassandra is running, `dc1` matches the DC name, and keyspace `codec_lab` exists. With Spring Boot auto-configuration, register codecs on the **Boot-managed session builder** rather than creating an unnecessary second session.

Once registered, read/write `severity` using the enum type:

```java
// A PreparedStatement created from an appropriate INSERT.
BoundStatement insert = prepared.boundStatementBuilder()
    .setUuid("account_id", accountId)
    .setLocalDate("bucket_day", bucketDay)
    .setInstant("occurred_at", occurredAt)
    .setUuid("event_id", eventId)
    .set("severity", Severity.WARN, Severity.class)
    .setList("tags", tags, String.class)
    .setByteBuffer("payload", payloadBytes)
    .build();

session.execute(insert);

// From the Row retrieved by the matching SELECT:
Severity severity = row.get("severity", Severity.class);
String rawSeverity = row.getString("severity"); // "WARN"
```

The variables `prepared`, `accountId`, `bucketDay`, `occurredAt`, `eventId`, `tags`, `payloadBytes`, and `row` are prepared in surrounding code. `payloadBytes` has type `ByteBuffer`. In real projects, create `PreparedStatement` via `session.prepare(...)` before binding by column name.

**Caveat:** `enumNamesOf` stores `Severity.name()`. If `WARN` is renamed to `WARNING`, legacy data storing `"WARN"` can no longer be read into the new enum. If enum constant names might change, store stable codes and write an explicit mapping codec.

## 6. When you need stable storage codes: writing a MappingCodec

Suppose CQL `status text` stores short codes `N`, `P`, `C`, while Java uses an enum with descriptive names. You can write `MappingCodec<String, OrderStatus>`: it reuses the driver's `String` codec to handle bytes and defines only the **String ↔ OrderStatus** translation.

```java
public enum OrderStatus {
    NEW("N"),
    PAID("P"),
    CANCELLED("C");

    private final String code;

    OrderStatus(String code) {
        this.code = code;
    }

    public String code() {
        return code;
    }

    public static OrderStatus fromCode(String code) {
        for (OrderStatus value : values()) {
            if (value.code.equals(code)) {
                return value;
            }
        }
        throw new IllegalArgumentException("Unknown order status: " + code);
    }
}
```

Codec:

```java
import com.datastax.oss.driver.api.core.type.codec.MappingCodec;
import com.datastax.oss.driver.api.core.type.codec.TypeCodecs;
import com.datastax.oss.driver.api.core.type.reflect.GenericType;

public final class OrderStatusCodec
        extends MappingCodec<String, OrderStatus> {

    public OrderStatusCodec() {
        super(TypeCodecs.TEXT, GenericType.of(OrderStatus.class));
    }

    @Override
    protected OrderStatus innerToOuter(String value) {
        return value == null ? null : OrderStatus.fromCode(value);
    }

    @Override
    protected String outerToInner(OrderStatus value) {
        return value == null ? null : value.code();
    }
}
```

Register `new OrderStatusCodec()` with `addTypeCodecs(...)`. When a `Row` contains `status = 'P'`, calling `row.get("status", OrderStatus.class)` returns `OrderStatus.PAID`. When binding `OrderStatus.CANCELLED` to a CQL `text` column, the codec writes `'C'`.

Advantage: renaming the Java constant `PAID` while keeping `code = "P"` will not change the on-disk data format. Trade-off: you must define policies for **unknown codes**, legacy data, nulls, and compatibility when adding new states.

`MappingCodec` fits when an "inner" codec already exists (here `TypeCodecs.TEXT`) along with a conversion to your domain "outer" type. It reduces the risk of manipulating raw bytes or protocol versions manually.

### When must you implement TypeCodec directly?

If no suitable inner codec exists, you can implement `TypeCodec<T>` to define:

- `getCqlType()`: the CQL type handled by the codec.
- `getJavaType()`: the Java type handled by the codec (using `GenericType<T>`).
- `encode(T value, ProtocolVersion version)`: Java → `ByteBuffer` per protocol.
- `decode(ByteBuffer bytes, ProtocolVersion version)`: `ByteBuffer` → Java.
- `format(T value)`, `parse(String literal)`: CQL literal representation and back.

Handle nulls, boundary values, protocol versions, and thread safety according to the API contract. If you only need to translate string codes into enums or value objects, `MappingCodec` is usually easier to maintain than manual byte encoding.

## 7. Initializing, registering, and looking up codecs

There are two common approaches in Java Driver 4.x.

### 7.1. Registering at session creation — preferred

```java
CqlSession session = CqlSession.builder()
    .addContactPoint(new InetSocketAddress("127.0.0.1", 9042))
    .withLocalDatacenter("dc1")
    .withKeyspace("codec_lab")
    .addTypeCodecs(
        ExtraTypeCodecs.enumNamesOf(Severity.class),
        new OrderStatusCodec()
    )
    .build();
```

Benefit: all read/write paths using this session see the codecs before the first request is sent. In multithreaded applications, keep codecs **free of per-request mutable state**, reuse the session for its lifetime, and close it cleanly on shutdown.

### 7.2. Registering at runtime — only with good reason

```java
import com.datastax.oss.driver.api.core.type.codec.registry.MutableCodecRegistry;

MutableCodecRegistry registry =
    (MutableCodecRegistry) session.getContext().getCodecRegistry();

registry.register(new OrderStatusCodec());
```

Driver 4.x uses a mutable registry, yet this cast depends on the registry implementation; verify if the application swaps out the default registry. Runtime registration after queries have already started can make conversion behavior harder to predict; prefer registering when building the session or before serving requests.

### 7.3. Querying a codec by type pair

```java
CodecRegistry registry = session.getContext().getCodecRegistry();

TypeCodec<OrderStatus> statusCodec =
    registry.codecFor(DataTypes.TEXT, GenericType.of(OrderStatus.class));
```

If a matching `OrderStatusCodec` is not registered or was registered with the wrong type pair, the driver may throw `CodecNotFoundException`. Do not merely check "does any codec exist for text" because the default `text` ↔ `String` codec always exists. Verify the **exact expected Java type**.

## 8. Using a codec directly vs. using the registry

Normally `Row` and `BoundStatement` look up codecs via the registry using the Java type:

```java
OrderStatus status = row.get("status", OrderStatus.class);
BoundStatement updated =
    boundStatement.set("status", OrderStatus.PAID, OrderStatus.class);
```

Some APIs also accept an **explicit codec instance directly**, bypassing registry lookup:

```java
OrderStatusCodec explicitCodec = new OrderStatusCodec();

OrderStatus status = row.get("status", explicitCodec);

BoundStatement updated =
    boundStatement.set("status", OrderStatus.PAID, explicitCodec);
```

This is useful when only one column needs an alternative mapping or when testing a codec. However, the caller must ensure the codec handles the column's actual CQL type. If the real column is `int` while the codec declares `text`, passing an explicit codec cannot make the two schema types compatible.

With APIs returning immutable statements, `set(...)` typically returns a new `BoundStatement`; capture the returned value or use `boundStatementBuilder()`. Calling a setter and ignoring its return value will not produce the desired final statement.

## 9. Collections, UDTs, tuples, blobs, and JSON

`CodecRegistry` handles many complex types via built-in codecs, element codecs, and registered mappings.

### Collections and parameterized types

CQL example:

```sql
CREATE TABLE products_by_id (
    product_id uuid PRIMARY KEY,
    tags set<text>,
    attributes map<text,text>
);
```

In the driver:

```java
Set<String> tags = row.getSet("tags", String.class);
Map<String, String> attrs =
    row.getMap("attributes", String.class, String.class);
```

When using a custom codec for element types, ensure the CQL collection matches and the `GenericType`/element type tokens are exact. A `List<OrderStatus>` carries different type information from `List<String>`; the two are not interchangeable merely because both use `list<text>`.

**Do not assume null collections and empty collections always differ on the wire.** Across CQL versions/protocols, empty collections, unset values, and nulls have specific constraints and semantics. Test round trips with realistic data and your exact server/driver versions.

### Blobs: ByteBuffer vs. byte[]

CQL `blob` maps by default to `ByteBuffer`. If you want `byte[]`, the driver provides `ExtraTypeCodecs.BLOB_TO_ARRAY`:

```java
CqlSession session = CqlSession.builder()
    // Contact points, local DC, keyspace...
    .addTypeCodecs(ExtraTypeCodecs.BLOB_TO_ARRAY)
    .build();

// The payload column has type blob:
byte[] payload = row.get("payload", byte[].class);
```

This is an API snippet; fill in full connection settings before running. With `ByteBuffer`, understand `remaining()`, `position()`, `limit()`, and whether reads advance the buffer position. For large blobs, creating `byte[]` copies data in memory; consider payload sizes and request limits.

### UDTs and tuples

The driver normally returns **`UdtValue`** for user-defined types and **`TupleValue`** for tuples. To convert a UDT into a domain object, you can:

1. Read `UdtValue` with the driver and map fields manually.
2. Use `MappingCodec<UdtValue, Address>` given an inner codec and matching UDT type.
3. Use Spring Data Cassandra mapping/converters when operating through entities.

**UDTs are scoped by name and schema to a keyspace**, so a UDT codec must be bound to the appropriate `UserDefinedType` metadata; do not reuse a codec from one keyspace to read a same-named UDT with a different schema in another keyspace.

### JSON in a text column

`ExtraTypeCodecs.json(MyType.class)` can serialize objects to JSON stored in CQL `text` when required dependencies are present. This is convenient for auxiliary payloads, but Cassandra **does not understand that JSON as efficiently partitionable or filterable columns**. Do not use a giant JSON column as a substitute for query-driven table design requiring clear filtering, sorting, paging, and partition keys.

## 10. Spring Boot: registering codecs on the right CqlSession

In Spring Boot, a single `CqlSession` is typically auto-configured and shared by `CassandraTemplate` and repositories. If you manually create a separate session just to register codecs, code using your manual session may work while repositories continue using Boot's managed session, leading to **inconsistent conversion behavior**.

With **Spring Boot 3.x** offering `CqlSessionBuilderCustomizer`, you can configure:

```java
import org.springframework.boot.autoconfigure.cassandra.CqlSessionBuilderCustomizer;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import com.datastax.oss.driver.extras.codecs.ExtraTypeCodecs;

@Configuration
class CassandraCodecConfiguration {

    @Bean
    CqlSessionBuilderCustomizer codecCustomizer() {
        return builder -> builder.addTypeCodecs(
            ExtraTypeCodecs.enumNamesOf(Severity.class),
            new OrderStatusCodec()
        );
    }
}
```

This is an extension point for **Boot's session builder**. `application.yml` still configures the connection:

```yaml
spring:
  cassandra:
    contact-points: 127.0.0.1
    port: 9042
    local-datacenter: dc1
    keyspace-name: codec_lab
```

**Verify against your exact Spring Boot version:** auto-configuration namespaces may change in newer releases; if the project configures `CqlSession` manually or uses multiple sessions, register codecs on the **exact session** used by `CassandraTemplate`/repositories. Do not just see an `OrderStatusCodec` bean and assume the driver automatically scans and registers it.

## 11. Driver codecs and Spring Data custom converters are two different mechanisms

This is the easiest point to confuse in this lesson.

**Driver codecs** convert `CQL type ↔ Java type` at the protocol boundary. **Spring Data converters** convert a Java value/domain object into another Java value/object desired by the mapping layer before or after talking to the driver.

For the same `status text` column:

```text
Path A — direct Java Driver operations:
  status text ↔ CodecRegistry/OrderStatusCodec ↔ OrderStatus

Path B — entity via Spring Data:
  status text ↔ TypeCodecs.TEXT ↔ String
                ↔ Spring @ReadingConverter/@WritingConverter ↔ OrderStatus
```

This does not mean every repository always follows Path B strictly; Spring Data has default mappings for enums and domain types. However, **registering a driver codec does not guarantee Spring Data will pass the enum directly to the driver so that codec is selected**. Spring Data may convert the enum to a `String` beforehand, causing the driver to use the default `TypeCodecs.TEXT`.

If the requirement is mapping **business codes** `N` ↔ `OrderStatus.NEW` on Spring Data entities, use `CassandraCustomConversions`:

```java
import org.springframework.core.convert.converter.Converter;
import org.springframework.data.convert.ReadingConverter;
import org.springframework.data.convert.WritingConverter;

@ReadingConverter
public class OrderStatusReadConverter
        implements Converter<String, OrderStatus> {

    @Override
    public OrderStatus convert(String source) {
        return OrderStatus.fromCode(source);
    }
}

@WritingConverter
public class OrderStatusWriteConverter
        implements Converter<OrderStatus, String> {

    @Override
    public String convert(OrderStatus source) {
        return source.code();
    }
}
```

These two converters only take effect when registered in the **`CassandraCustomConversions` / `MappingCassandraConverter`** used by the application. They are **not `TypeCodec`s** and do not automatically appear in `session.getContext().getCodecRegistry()`.

Example configuration using `CassandraCustomConversions.create(...)` in Spring Data versions that support it:

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.data.cassandra.core.convert.CassandraCustomConversions;

@Configuration
class CassandraConversionConfiguration {

    @Bean
    CassandraCustomConversions cassandraCustomConversions() {
        return CassandraCustomConversions.create(config -> {
            config.registerConverter(new OrderStatusReadConverter());
            config.registerConverter(new OrderStatusWriteConverter());
        });
    }
}
```

In some versions, registering custom conversions uses different methods/constructors; verify against your Spring Data line and auto-configuration setup. Avoid registering both a driver codec and Spring converters for the **same mapping** without knowing which path runs, as the two mechanisms may behave differently on error codes or enum renames.

| When you need | Check first |
|---|---|
| Read `Row` directly into a custom type | `TypeCodec` / `ExtraTypeCodecs` / `CodecRegistry` |
| Bind `BoundStatement` directly with a value object | Driver codec |
| Map `@Table` properties with domain logic | Spring Data custom converter |
| API DTOs not tied to Cassandra | Application-layer mapping |
| UDTs with complex mapping requirements | Compare UDT codec vs. Spring Data UDT mapping; test both directions |

## 12. Common conversion errors

| Symptom | Possible causes | What to check |
|---|---|---|
| `CodecNotFoundException` on `row.get(..., SomeType.class)` | Codec unregistered or wrong CQL/Java type pair | Check registry on the right session, actual column type, `GenericType` |
| `getString("status")` works yet `get("status", OrderStatus.class)` fails | `text↔String` codec exists, missing `text↔OrderStatus` | Register enum codec or use a converter at the right layer |
| Registered codec yet repository still writes enum name | Spring Data converted enum to `String` before binding | Check CQL and mapping converter; configure Spring converters |
| Enum read fails after constant rename | Legacy data stores old `Enum.name()` | Use stable storage codes or controlled migrations |
| Timestamps shifted by hours in UI | Confusing `Instant` with `LocalDateTime`/timezone | Store normalized UTC and convert timezone at the app boundary |
| `blob` missing bytes | Mishandling `ByteBuffer.position/limit` | Check buffer state and byte copying logic |
| Collection or nested generic errors | Missing element codec/type token | Specify full type with `GenericType` or matching `getList` |
| `UdtValue` does not map to POJO | Missing UDT codec/mapping or schema mismatch | Check keyspace-scoped UDT metadata and converters |
| `IllegalArgumentException` on unfamiliar status | Codec/domain decoder does not know new code | Define backward-compatibility policy, test legacy data |
| Fails only in production | Driver/Spring version or schema differs from local | Compare resolved versions, keyspace, CQL schema, and startup config |

Conversion errors **differ from** query-model errors. If Cassandra throws `InvalidQueryException` due to a missing partition key, adding a `TypeCodec` will not fix it. If the application hits timeouts at the chosen consistency level, that is not a direct symptom of a broken codec either.

## 13. Correctness and performance when implementing codecs

A buggy codec can **persist corrupted data** or misread values silently. Enforce these constraints:

1. **Deterministic:** the same input must produce the same stored format. Status codes must not depend on `Locale.getDefault()` or enum ordinal order.
2. **Backward compatibility:** new code must have a strategy to read old data; never change formats without a migration.
3. **Null handling:** distinguish null, empty string, and unknown values; domain errors should be explicit.
4. **Thread safety:** codecs registered on a session can be used concurrently by many threads; avoid mutable per-request state in fields.
5. **Memory:** avoid unnecessary copies of `byte[]`, `String`, or large JSON payloads on hot paths.
6. **Prepared statements:** prefer prepared/bound statements so the driver knows column types when binding, reuses queries, and avoids string-concatenated CQL literals.
7. **Observability:** log conversion errors with table/column/type context, without logging sensitive data or full payloads.
8. **Deployment:** coordinate codec upgrades with schema rollouts and other application versions reading the same data.

A codec a few microseconds faster cannot compensate for a query hitting the wrong partition or abusing `ALLOW FILTERING`. In distributed Cassandra, real costs also lie in partition keys, replication/consistency, paging state, network, tombstones, and compaction.

## 14. Lab for testing registry and round trips

Run this on a **dedicated test keyspace**, never a production keyspace:

1. Start a test Cassandra node, create keyspace `codec_lab` (RF=1) and table `events_by_account_day` from Section 4.
2. Create a `CqlSession` with `ExtraTypeCodecs.enumNamesOf(Severity.class)`; prepare an `INSERT` using `session.prepare(...)`.
3. Write `Severity.WARN`, then read raw via `row.getString("severity")` and via `row.get("severity", Severity.class)`.
4. Verify the raw value is `"WARN"` and the enum value is `Severity.WARN`.
5. Additionally register `OrderStatusCodec` for a `status text` column on **another test table**; write `OrderStatus.PAID` and verify the raw value is `"P"` and Java value is `OrderStatus.PAID`.
6. Try reading `status = 'X'` to observe your unknown-code handling policy; with the current example it throws `IllegalArgumentException`.
7. Test without registering the codec: `row.getString(...)` still works, while `row.get(..., OrderStatus.class)` throws `CodecNotFoundException`.
8. If integrating Spring Data, execute the same query via repository/`CassandraTemplate` and verify whether Spring converters or driver codecs are invoked.

Expected results table:

| Test case | Expected result |
|---|---|
| `text` read with `getString` | Original CQL string |
| `text` read as `Severity` after registering enum codec | Enum matching the string name |
| `status='P'` via `OrderStatusCodec` | `OrderStatus.PAID` |
| `OrderStatus.CANCELLED` bound via codec | CQL stores `'C'` |
| Accessing custom Java type with no codec | `CodecNotFoundException` (if no other mapping exists) |
| Unknown code `'X'` with codec from Section 6 | Deterministic error from `OrderStatus.fromCode` |
| Spring Data write via entity with custom converters | CQL stores the exact code produced by configured converter |

**Never use `schema-action: RECREATE` on data you want to keep** just to test a codec; that action can drop and recreate tables. The lab only requires a pre-created CQL schema and a few test rows.

## 15. Checklist before adding a codec

1. Are the CQL column and desired Java type clearly defined?
2. Does the driver already have suitable built-in `TypeCodecs` or `ExtraTypeCodecs`?
3. Is mapping needed at the **driver** layer or only as a converter at the **Spring Data mapping** layer?
4. Is the codec registered on the **exact `CqlSession`** used by repositories and `CassandraTemplate`?
5. Does `codecFor(cqlType, javaType)` locate the right codec?
6. Do generics, UDTs, tuples, and collections have matching type tokens/schemas?
7. Have nulls, unknown codes, legacy data, and future storage codes been tested?
8. Are prepared statements, paging, consistency levels, and Cassandra access patterns still preserved?
9. Do round-trip tests inspect the **actual stored CQL value**, rather than only comparing two Java objects?
10. When upgrading Spring Boot/Spring Data/driver, have APIs been verified and integration tests re-run?

**Key takeaway:** `CodecRegistry` operates at the **Java Driver layer** and selects codecs by **CQL type–Java type pairs** for encoding and decoding. `MappingCassandraConverter` and `CassandraCustomConversions` operate at the **Spring Data layer** to map entities and domain objects. Choosing the right conversion layer keeps code testable and prevents mixing domain logic with protocol representation, while query-driven table design and partition keys continue to govern read/write performance in Cassandra.

## References

- [Apache Cassandra Java Driver 4.18.1 — Custom Codecs](https://apache.github.io/cassandra-java-driver/4.18.1/core/custom_codecs/): `TypeCodec`, `MappingCodec`, `ExtraTypeCodecs`, `addTypeCodecs`, and `MutableCodecRegistry`.
- [Apache Cassandra Java Driver — CodecRegistry API](https://apache.github.io/cassandra-java-driver/4.18.1/api/com/datastax/oss/driver/api/core/type/codec/registry/CodecRegistry.html): `codecFor` overloads by CQL/Java type.
- [Spring Data Cassandra — Custom Conversions](https://docs.spring.io/spring-data/cassandra/reference/cassandra/converters.html): `@ReadingConverter`, `@WritingConverter`, `CassandraCustomConversions`.
- [Spring Boot — Working with NoSQL Technologies](https://docs.spring.io/spring-boot/reference/data/nosql.html): configuring `spring.cassandra.*` and customizing `CqlSessionBuilder`.
