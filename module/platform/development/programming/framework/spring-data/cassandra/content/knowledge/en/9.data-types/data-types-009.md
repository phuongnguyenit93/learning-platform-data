# `@CassandraType` and Explicit CQL Type Control

## Learning Objectives

After this lesson, you will be able to:

- Explain how Spring Data Cassandra infers CQL types from Java fields and when `@CassandraType` must be declared.
- Use the three annotation attributes correctly: `type`, `typeArguments`, and `userTypeName` for scalar, collection, and user-defined types (UDTs).
- Distinguish `UUID` vs. `timeuuid`, `int` vs. `bigint`/`varint`, `decimal` vs. `double`, `date`/`time` vs. `timestamp`, and `duration` vs. plain second counts.
- Combine `@Table`, `@Column`, `@CassandraType`, `@UserDefinedType`, repositories, `CassandraTemplate`, and CQL without introducing metadata that conflicts with the actual schema.
- Recognize the limits of the annotation: it does not alter existing columns, create converters/codecs, choose partition keys, or turn collections into relational tables.
- Inspect schemas and run read/write tests to avoid type-conversion errors, precision loss, null issues, retry bugs, and oversized partitions.

This lesson belongs to the **Data Types** chapter in **SPRING_DATA_CASSANDRA**: accessing Apache Cassandra with Spring Data Cassandra, including entity mapping, repositories, `CassandraTemplate`, and CQL queries. Choosing the right types is part of **query-driven table design**: partition key and clustering column types affect parameter binding, value comparisons, range queries, paging, and performance in a distributed system.

## 1. Why Is `@CassandraType` Needed?

A Cassandra table has a CQL schema that explicitly defines every column's type:

~~~sql
CREATE TABLE orders_by_id (
    order_id uuid PRIMARY KEY,
    customer_id uuid,
    created_at timestamp,
    total_amount decimal,
    tags set<text>
);
~~~

A Java entity can map these using standard Java types:

~~~java
@Table("orders_by_id")
public class OrderById {
    @PrimaryKey("order_id")
    private UUID orderId;

    @Column("customer_id")
    private UUID customerId;

    @Column("created_at")
    private Instant createdAt;

    @Column("total_amount")
    private BigDecimal totalAmount;

    @Column("tags")
    private Set<String> tags;

    // Constructor, getters, setters...
}
~~~

In many cases, Spring Data Cassandra's `MappingCassandraConverter` already has enough information to infer types. You do not need to place `@CassandraType` on every field mechanically. However, a single Java type can correspond to **multiple CQL types**:

- `String` can correspond to `text`, `varchar`, or `ascii`.
- `UUID` can be stored as `uuid` or `timeuuid`, which enforce different constraints.
- A Java collection needs exact element types matching the CQL schema, especially for `Map` or composite element types.
- With `UdtValue`, Java does not indicate the UDT's name in the keyspace.
- With custom converters, a domain Java type does not necessarily match any default CQL convention.

**`@CassandraType` lets you declare the intended CQL type directly in mapping metadata**, reducing ambiguity when Spring Data converts between Java objects and Cassandra driver values.

### 1.1. Where the Annotation Fits in the Data Flow

~~~mermaid
flowchart LR
    A[Java Entity] --> B[MappingCassandraConverter]
    C["@CassandraType / @Column"] --> B
    B --> D[Java Driver codec / CQL statement]
    D --> E[Cassandra Table Schema]
    E --> D
    D --> B
    B --> F[Entity Read Back]
~~~

Role of each layer:

| Component | Responsibility |
| --- | --- |
| Java field type | The data representation the application works with: `UUID`, `Instant`, `BigDecimal`, `Map`, etc. |
| `@CassandraType` | Hints/declares the Cassandra type that mapping should target |
| `MappingCassandraConverter` and custom conversions | Converts between entities, domain types, and driver representations |
| Java Driver codec | Encodes/decodes supported Java types to binary protocol per CQL type |
| Actual CQL schema | Defines existing columns, names, types, partition keys, clustering keys, and constraints |

**Do not confuse an annotation with a migration:** changing `@CassandraType(type = Name.BIGINT)` does not turn an existing `int` column in Cassandra into `bigint`. On mismatch, statements fail during mapping, binding, decoding, or server execution. Schema and data changes must go through a dedicated migration process.

## 2. Exact Syntax of `@CassandraType`

Imports in Spring Data Cassandra:

~~~java
import org.springframework.data.cassandra.core.mapping.CassandraType;
import org.springframework.data.cassandra.core.mapping.CassandraType.Name;
~~~

The three attributes of the annotation:

~~~java
@CassandraType(
    type = Name.MAP,
    typeArguments = {Name.TEXT, Name.BOOLEAN},
    userTypeName = ""
)
private Map<String, Boolean> flags;
~~~

| Attribute | Type | Required? | Meaning |
| --- | --- | --- | --- |
| `type` | `CassandraType.Name` | Yes | Primary CQL type, e.g., `TEXT`, `TIMEUUID`, `MAP`, `UDT` |
| `typeArguments` | `CassandraType.Name[]` | No | One element for `list`/`set`; two elements for `map` (key then value) |
| `userTypeName` | `String` | No | User-defined type name when using `UDT` and it cannot be inferred from a `@UserDefinedType` class |

The annotation can be placed on fields and other API-supported locations, including query method parameters. This lesson focuses on entity fields since that is the most common usage in `Spring Data Cassandra`.

For collections, remember the exact number of `typeArguments`:

~~~java
@CassandraType(
    type = Name.SET,
    typeArguments = Name.TEXT
)
private Set<String> tags;

@CassandraType(
    type = Name.LIST,
    typeArguments = Name.UUID
)
private List<UUID> relatedIds;

@CassandraType(
    type = Name.MAP,
    typeArguments = {Name.TEXT, Name.BOOLEAN}
)
private Map<String, Boolean> settings;
~~~

| Java Field | Expected CQL | Meaning of `typeArguments` |
| --- | --- | --- |
| `Set<String>` | `set<text>` | One argument: `TEXT` |
| `List<UUID>` | `list<uuid>` | One argument: `UUID` |
| `Map<String, Boolean>` | `map<text, boolean>` | Two arguments: key `TEXT`, value `BOOLEAN` |
| `Map<UUID, BigDecimal>` | `map<uuid, decimal>` | Two arguments: `UUID`, `DECIMAL` |

`typeArguments` must never be mistaken for collection size, rows per page, or key column order. It only describes the element/key/value types of a CQL collection. If a field is **not** a collection/map, `typeArguments` has no effect.

### 2.1. `Name` Represents CQL Types, Not Java Classes

Common constants:

~~~java
Name.TEXT
Name.ASCII
Name.INT
Name.BIGINT
Name.VARINT
Name.DECIMAL
Name.TIMESTAMP
Name.DATE
Name.TIME
Name.UUID
Name.TIMEUUID
Name.LIST
Name.SET
Name.MAP
Name.UDT
Name.TUPLE
~~~

These constants are `CassandraType.Name` enum values, not table names, Java classes, or strings passed to the annotation.

Invalid syntax example:

~~~java
// WRONG: type requires the Name enum, not a String.
@CassandraType(type = "timeuuid")
private UUID eventId;
~~~

Valid example:

~~~java
@CassandraType(type = Name.TIMEUUID)
private UUID eventId;
~~~

Which constants exist on Spring Data's `Name` enum must be checked against your **Spring Data Cassandra version**. For instance, CQL `vector` support arrived in newer Cassandra/Spring Data releases with additional mapping requirements; do not assume an older library version supports it simply because the server does.

## 3. Scalar Types and Subtle Differences That Cause Bugs

When conventions are unambiguous and schemas match, annotations are optional; the table below lists common type pairs:

| CQL Type | Common Java Type | Meaning / Constraints |
| --- | --- | --- |
| `text` / `varchar` | `String` | UTF-8 Unicode string |
| `ascii` | `String` | ASCII characters only; never use for Vietnamese/Unicode text |
| `boolean` | `Boolean` / `boolean` | True/false logical value |
| `tinyint` | `Byte` | 8-bit integer |
| `smallint` | `Short` | 16-bit integer |
| `int` | `Integer` | 32-bit integer |
| `bigint` | `Long` | 64-bit integer |
| `varint` | `BigInteger` | Arbitrary-precision integer |
| `float` | `Float` | 32-bit IEEE-754 floating point |
| `double` | `Double` | 64-bit IEEE-754 floating point |
| `decimal` | `BigDecimal` | Arbitrary-precision decimal; suited for money when scale is explicitly managed |
| `uuid` | `UUID` | Regular UUID; may be any version |
| `timeuuid` | `UUID` | Requires UUID version 1 |
| `date` | `LocalDate` | Calendar date only, no time or time zone |
| `time` | `LocalTime` | Time of day, nanosecond precision |
| `timestamp` | `Instant` | Absolute instant, stored in Cassandra as milliseconds |
| `inet` | `InetAddress` | IPv4/IPv6 address |
| `blob` | `ByteBuffer` | Arbitrary binary data |
| `duration` | Java Driver `CqlDuration` | Separate months/days/nanoseconds; differs from fixed durations |
| `counter` | 64-bit numeric value on read | Updated only via counter increment/decrement; cannot be stored like regular `bigint` |

This table shows typical mappings with Cassandra Java Driver 4.x; custom converters registered in a project can alter Java domain types. Never pick types purely by similar names: **data semantics and value ranges decide**.

### 3.1. `TEXT`, `VARCHAR`, and `ASCII`

~~~sql
CREATE TABLE customer_profiles (
    customer_id uuid PRIMARY KEY,
    full_name text,
    country_code ascii
);
~~~

~~~java
@Table("customer_profiles")
public class CustomerProfile {

    @PrimaryKey("customer_id")
    private UUID customerId;

    @Column("full_name")
    @CassandraType(type = Name.TEXT)
    private String fullName;

    @Column("country_code")
    @CassandraType(type = Name.ASCII)
    private String countryCode;

    // Constructor, getters, setters...
}
~~~

Choosing `ascii` for a country code such as `"VN"` makes sense if the data contract guarantees ASCII-only characters. Never use `ascii` for personal names or accented Vietnamese text: `"Nguyễn"` requires `text`/`varchar`. In Cassandra, `varchar` and `text` both represent UTF-8 strings, so distinguishing them is rarely necessary.

Annotations do not replace input validation. If an API receives `countryCode = "Việt Nam"`, validate it before writing to return a clear domain error; do not rely on driver encoding failures as input validation.

### 3.2. `INT`, `BIGINT`, `VARINT`, and `DECIMAL`

~~~sql
CREATE TABLE order_amounts_by_id (
    order_id uuid PRIMARY KEY,
    item_count int,
    total_amount decimal,
    reward_points varint
);
~~~

~~~java
@CassandraType(type = Name.INT)
private Integer itemCount;

@CassandraType(type = Name.DECIMAL)
private BigDecimal totalAmount;

@CassandraType(type = Name.VARINT)
private BigInteger rewardPoints;
~~~

Practical differences:

- `int` and `bigint` are both **fixed-width integers**, with different 32-bit and 64-bit bounds.
- `varint` is an arbitrary-length integer, suited only when values genuinely exceed `long`; otherwise it adds unnecessary encoding and storage overhead.
- `decimal` stores decimals more accurately than `float`/`double` for monetary values. Avoid using `double` for money and trying to "fix" it with `@CassandraType(type = Name.DECIMAL)` on a `Double` field: switch the Java field to `BigDecimal` and review the API contract.
- `BigDecimal` does not automatically enforce business rounding or scale rules. For money, define units and rounding rules in the domain (e.g., two decimal places) instead of expecting Cassandra to enforce them.

Boundary example: storing 4,294,967,296 in an `int` column overflows the 32-bit limit. If the business requires that range, migrate the schema to `bigint`/`varint` and update Java types/converters accordingly. Changing the annotation alone fixes nothing.

### 3.3. `UUID` and `TIMEUUID`

Java's `UUID` represents both CQL types, yet `timeuuid` requires UUID version 1:

~~~sql
CREATE TABLE events_by_user (
    user_id uuid,
    event_id timeuuid,
    description text,
    PRIMARY KEY ((user_id), event_id)
) WITH CLUSTERING ORDER BY (event_id DESC);
~~~

~~~java
@PrimaryKeyColumn(
    name = "user_id",
    ordinal = 0,
    type = PrimaryKeyType.PARTITIONED
)
private UUID userId;

@PrimaryKeyColumn(
    name = "event_id",
    ordinal = 1,
    type = PrimaryKeyType.CLUSTERED,
    ordering = Ordering.DESCENDING
)
@CassandraType(type = Name.TIMEUUID)
private UUID eventId;
~~~

Java Driver 4.x provides a utility to generate time-based UUIDs:

~~~java
import com.datastax.oss.driver.api.core.uuid.Uuids;

UUID eventId = Uuids.timeBased();  // UUID version 1
~~~

Ensure `eventId.version() == 1` for values written into CQL `timeuuid`. `UUID.randomUUID()` produces UUID version 4 and is invalid for `timeuuid`. Java's `UUID` type alone cannot express this constraint without annotation/schema validation.

`timeuuid` orders by its time component, making it useful for event clustering. Still, applications must consider timestamp collisions, clock skew across hosts, load distribution, and partition sizes. Never rely on a single unbounded partition just because `timeuuid` carries a timestamp.

### 3.4. `DATE`, `TIME`, `TIMESTAMP`, and `DURATION`

These types are not interchangeable simply because all relate to "time":

~~~sql
CREATE TABLE appointments_by_id (
    appointment_id uuid PRIMARY KEY,
    appointment_date date,
    appointment_time time,
    created_at timestamp,
    reminder_delay duration
);
~~~

~~~java
@CassandraType(type = Name.DATE)
private LocalDate appointmentDate;

@CassandraType(type = Name.TIME)
private LocalTime appointmentTime;

@CassandraType(type = Name.TIMESTAMP)
private Instant createdAt;

@CassandraType(type = Name.DURATION)
private CqlDuration reminderDelay;
~~~

Import `CqlDuration` from `com.datastax.oss.driver.api.core.data.CqlDuration` when using Java Driver 4.x. Example:

~~~java
CqlDuration reminderDelay =
    CqlDuration.newInstance(0, 1, 0);  // 0 months, 1 day, 0 nanoseconds
~~~

CQL `duration` stores **months, days, and nanoseconds**. `1mo` is not a fixed 30 days, and `1d` is not always 24 hours under calendar semantics. Do not blindly map it directly to `java.time.Duration` (which only represents fixed seconds/nanoseconds) without an explicit conversion policy.

Notes:

- `date` contains no time zone or time of day.
- `time` contains no date or time zone.
- `timestamp` represents an instant, stored by Cassandra in **milliseconds**; Java `Instant` can hold nanoseconds and loses sub-millisecond precision on round-trip.
- `duration` cannot be used in a CQL primary key because it has no total ordering independent of a calendar reference date.

If a system must show "09:00 Vietnam time," capture the time zone in the application layer/contract. Storing `LocalTime` alone cannot determine a global instant.

### 3.5. `BLOB` and `INET`

~~~java
@CassandraType(type = Name.BLOB)
private ByteBuffer checksumBytes;

@CassandraType(type = Name.INET)
private InetAddress sourceIp;
~~~

`blob` stores raw bytes; it does not interpret contents as JSON, images, or UTF-8 text. For large assets like images or files, consider object storage and store only metadata/references in Cassandra instead of bloating rows, compaction, and network transfer with large blobs.

`inet` stores IPv4/IPv6 addresses. If your domain holds strings like `"192.0.2.5"`, ensure proper parsing/conversion; putting `Name.INET` on a `String` field does not guarantee Spring Data or the driver automatically provides the desired converter.

## 4. Collections: `LIST`, `SET`, and `MAP` with `typeArguments`

Cassandra supports three primary collection types, suited for **small, bounded groups of data** belonging to a single row/partition. They are a poor choice for storing millions of events for a customer.

~~~sql
CREATE TABLE notification_settings_by_user (
    user_id uuid PRIMARY KEY,
    channels set<text>,
    recent_device_ids list<uuid>,
    feature_flags map<text, boolean>
);
~~~

Explicit mapping:

~~~java
@Table("notification_settings_by_user")
public class NotificationSettings {

    @PrimaryKey("user_id")
    private UUID userId;

    @Column("channels")
    @CassandraType(
        type = Name.SET,
        typeArguments = Name.TEXT
    )
    private Set<String> channels;

    @Column("recent_device_ids")
    @CassandraType(
        type = Name.LIST,
        typeArguments = Name.UUID
    )
    private List<UUID> recentDeviceIds;

    @Column("feature_flags")
    @CassandraType(
        type = Name.MAP,
        typeArguments = {Name.TEXT, Name.BOOLEAN}
    )
    private Map<String, Boolean> featureFlags;

    // Constructor, getters, setters...
}
~~~

Above, `Name` is `CassandraType.Name`. Include imports for `UUID`, `Set`, `List`, `Map`, and the corresponding Spring Data annotations.

### 4.1. Choosing Collections by Usage Pattern

| CQL | Characteristics | Suitable Scenarios | Mistakes to Avoid |
| --- | --- | --- | --- |
| `set<text>` | Deduplicated values, no insertion order | Small tag list | Using as an ordered event log |
| `list<uuid>` | Ordered list, duplicates allowed | Small bounded list of related IDs | Using as an unbounded history or mutating heavily by index |
| `map<text, boolean>` | Unique keys, per-key lookup within a row | Small configuration flags | Replacing a large-scale lookup table |

Collections are not arrays of independent rows that Cassandra automatically paginates like a clustering-key query. Reading a row with an oversized collection transfers a huge payload, causing heap pressure and timeouts. Several `list` mutations also perform **read-before-write** and are unsafe to retry blindly when non-idempotent.

### 4.2. Checking `typeArguments` Order for `MAP`

This example is **wrong** for schema `map<text, boolean>`:

~~~java
// WRONG: arguments are swapped, turning the schema into map<boolean, text>.
@CassandraType(
    type = Name.MAP,
    typeArguments = {Name.BOOLEAN, Name.TEXT}
)
private Map<String, Boolean> featureFlags;
~~~

The correct order is **key first, value second**:

~~~java
@CassandraType(
    type = Name.MAP,
    typeArguments = {Name.TEXT, Name.BOOLEAN}
)
private Map<String, Boolean> featureFlags;
~~~

Mismatched element types may surface during schema generation, statement creation, binding, or decoding. When the table already exists, fixing only one side does not resolve the error; CQL, annotations, and Java types must match.

### 4.3. Nested Collections and `FROZEN`

When nesting collections or placing UDTs inside collections, CQL enforces rules around `frozen<...>`. For example:

~~~sql
CREATE TABLE user_notification_snapshots (
    user_id uuid PRIMARY KEY,
    channel_groups map<text, frozen<set<text>>>
);
~~~

`frozen` is a **CQL schema** concept: for frozen values, Cassandra treats the composite value as a single unit on update instead of updating inner elements separately via non-frozen mechanisms.

`@CassandraType` **is not a replacement for `frozen<...>` in the schema**. For nested types, verify mapping, codec, and CQL support on your Spring Data/driver version. `typeArguments` in the annotation accepts simple `Name` elements; do not treat it as a recursive grammar describing all of `map<text, frozen<set<text>>>`. If default mapping is unclear, use appropriate types/codecs/UDTs and run round-trip tests against Cassandra.

## 5. User-Defined Types: `@UserDefinedType` and `userTypeName`

UDTs group structured fields into a single CQL value. Example shipping address:

~~~sql
CREATE TYPE shipping_address (
    street text,
    city text,
    postal_code text
);

CREATE TABLE orders_by_id (
    order_id uuid PRIMARY KEY,
    status text,
    shipping_address frozen<shipping_address>
);
~~~

Here `shipping_address` is the type declared in the schema; the table column uses `frozen<shipping_address>`. Freezing treats the value as a single unit, fitting address snapshots whose fields are rarely edited individually.

### 5.1. Mapping a UDT to a Domain Class

~~~java
import org.springframework.data.cassandra.core.mapping.Column;
import org.springframework.data.cassandra.core.mapping.UserDefinedType;

@UserDefinedType("shipping_address")
public class ShippingAddress {

    @Column("street")
    private String street;

    @Column("city")
    private String city;

    @Column("postal_code")
    private String postalCode;

    public ShippingAddress() {
    }

    // Getters, setters, or appropriate constructor mapping...
}
~~~

Used inside an entity:

~~~java
@Table("orders_by_id")
public class OrderById {

    @PrimaryKey("order_id")
    private UUID orderId;

    @Column("status")
    private String status;

    @Column("shipping_address")
    @CassandraType(type = Name.UDT)
    private ShippingAddress shippingAddress;

    // Constructor, getters, setters...
}
~~~

Because `ShippingAddress` carries `@UserDefinedType("shipping_address")`, Spring Data can infer the UDT name during mapping. Depending on application setup, you need an appropriate `UserTypeResolver`/driver metadata and the keyspace containing the UDT; Spring Boot/Spring Data normally configures this automatically.

Without `@UserDefinedType`, or when working with driver `UdtValue` directly, specify the type name explicitly:

~~~java
import com.datastax.oss.driver.api.core.data.UdtValue;

@Column("shipping_address")
@CassandraType(
    type = Name.UDT,
    userTypeName = "shipping_address"
)
private UdtValue rawShippingAddress;
~~~

`userTypeName` identifies the **CQL type name**, not a Java class, table, or field name. Never set `userTypeName` on `text` or `int` expecting it to alter the schema.

### 5.2. UDTs Inside Collections

If a row holds a few verified addresses, the schema may use:

~~~sql
CREATE TABLE addresses_by_user (
    user_id uuid PRIMARY KEY,
    addresses list<frozen<shipping_address>>
);
~~~

When an annotation clarifies the UDT element type:

~~~java
@CassandraType(
    type = Name.LIST,
    typeArguments = Name.UDT,
    userTypeName = "shipping_address"
)
private List<ShippingAddress> addresses;
~~~

This declares the intended UDT element type for the collection. In Spring Data, `userTypeName` may be optional if the element class is annotated with `@UserDefinedType` and metadata/`UserTypeResolver` has full info. Verify compatibility with your driver version and frozen schema.

**Watch size carefully:** UDTs/collections fit small groups sharing the parent row's lifecycle; if a user has thousands of addresses, orders, or edit history entries, design a separate query-driven table instead of an ever-growing `list<frozen<udt>>`.

### 5.3. UDT Schemas and Data Evolution

Changing a UDT affects every table and collection using that type. Never assume editing the Java class suffices to add a field to a CQL UDT. Plan schema migrations beforehand or alongside code changes, and test reading legacy data, writing new data, and cross-version compatibility.

For `frozen<shipping_address>`, changing a field like `city` normally requires rewriting the full UDT value under whole-value replacement semantics. Do not assume a Java setter causes the server to patch a single field when the schema is frozen.

## 6. Tuples and Other Composite Types

CQL also offers `tuple<...>`, while Spring Data Cassandra provides dedicated mapping via `@Tuple` and `@Element`. CQL example:

~~~sql
CREATE TABLE location_snapshots (
    location_id uuid PRIMARY KEY,
    point tuple<text, double, double>
);
~~~

A tuple class can be mapped as follows:

~~~java
import org.springframework.data.cassandra.core.mapping.Element;
import org.springframework.data.cassandra.core.mapping.Tuple;

@Tuple
public class LocationPoint {

    @Element(0)
    @CassandraType(type = Name.TEXT)
    private String label;

    @Element(1)
    private Double latitude;

    @Element(2)
    private Double longitude;

    // Constructor, getters, setters...
}
~~~

The entity holds `LocationPoint point` corresponding to column `point`. For tuples, `@Element(0)`, `@Element(1)`, and `@Element(2)` specify **positional indices** inside the CQL tuple—distinct from primary key `ordinal`s. Element order is part of the type itself, so changing it requires evaluating data compatibility and codecs.

CQL tuples have frozen semantics: modifying one component typically rewrites the entire tuple. `@CassandraType(type = Name.TUPLE)` alone does not describe all element types; Spring Data provides `@Tuple`/`@Element` to map structured tuple objects cleanly.

For CQL `vector<...>` in newer releases, do not assume `@CassandraType(type = Name.VECTOR)` alone is sufficient. Newer Spring Data versions add dedicated mechanisms like `@VectorType`, requiring both Java Driver and server support for the element type and dimensions. Check the compatibility matrix before adopting it.

## 7. `@CassandraType` Does Not Replace Custom Converters and Codecs

Suppose an application uses a custom value object:

~~~java
public record OrderCode(String value) {
}
~~~

The CQL table stores this value as `text`:

~~~sql
CREATE TABLE orders_by_code (
    order_code text PRIMARY KEY,
    status text
);
~~~

The entity can declare:

~~~java
@Table("orders_by_code")
public class OrderByCode {

    @PrimaryKey("order_code")
    @CassandraType(type = Name.TEXT)
    private OrderCode orderCode;

    @Column("status")
    private String status;

    // Constructor, getters, setters...
}
~~~

However, the Java Driver **does not automatically know** how to encode `OrderCode` with the `text` codec; the annotation only declares the target CQL type. You need custom conversions between `OrderCode` and `String` if Spring Data lacks a built-in converter.

Example converters at the Spring Data layer:

~~~java
import org.springframework.core.convert.converter.Converter;
import org.springframework.data.convert.ReadingConverter;
import org.springframework.data.convert.WritingConverter;

@WritingConverter
public class OrderCodeWriteConverter
        implements Converter<OrderCode, String> {

    @Override
    public String convert(OrderCode source) {
        return source.value();
    }
}

@ReadingConverter
public class OrderCodeReadConverter
        implements Converter<String, OrderCode> {

    @Override
    public OrderCode convert(String source) {
        return new OrderCode(source);
    }
}
~~~

Both converters must be **registered** with `CassandraCustomConversions` or the corresponding conversion configuration mechanism for your Spring Data Cassandra version. Merely creating the classes or adding converter annotations does not guarantee Spring scans and registers them automatically.

In general:

~~~text
OrderCode  --writing converter--> String
   |                                 |
   |                          Java Driver text codec
   |                                 |
   +<--reading converter---  CQL text
~~~

Distinguish:

| Mechanism | Handles |
| --- | --- |
| `@CassandraType` | Declares Cassandra type metadata for a property or parameter |
| Spring `Converter` / `CassandraCustomConversions` | Translates domain objects to/from storable/readable Java types |
| Driver `TypeCodec` | Encodes/decodes driver-known Java types to/from CQL wire bytes |
| CQL Migration | Creates/alters physical schemas in the cluster |

If registering a custom Java codec directly on `CqlSession`, ensure it is registered with the driver and does not conflict with Spring Data conversions. Avoid overlapping bidirectional converters that double-encode or lose data.

### 7.1. The `String` -> `UUID` Case Requires an Architectural Choice

For instance, an API receives an order ID as string `"2b0a..."`, while CQL requires `uuid`. Two common approaches exist:

- Parse the string into `UUID` at the application boundary and let the entity use `UUID` matching CQL.
- If the domain genuinely needs an `OrderId` value object, write converters to and from `UUID` while still validating input format.

Placing `@CassandraType(type = Name.UUID)` on a `String` field without a converter is not a reliable way to auto-parse arbitrary strings. For partition keys, conversion failures can route queries to the wrong partition or fail before sending requests.

## 8. Writing a Real Entity: Keeping Schema and Mapping Aligned

Consider an e-commerce application storing orders by ID along with small order attributes:

~~~sql
CREATE TYPE shipping_address (
    street text,
    city text,
    postal_code text
);

CREATE TABLE orders_by_id (
    order_id uuid PRIMARY KEY,
    created_at timestamp,
    total_amount decimal,
    status text,
    labels set<text>,
    settings map<text, boolean>,
    shipping_address frozen<shipping_address>
);
~~~

Illustrative Java entity:

~~~java
import java.math.BigDecimal;
import java.time.Instant;
import java.util.Map;
import java.util.Set;
import java.util.UUID;

import org.springframework.data.cassandra.core.mapping.CassandraType;
import org.springframework.data.cassandra.core.mapping.CassandraType.Name;
import org.springframework.data.cassandra.core.mapping.Column;
import org.springframework.data.cassandra.core.mapping.PrimaryKey;
import org.springframework.data.cassandra.core.mapping.Table;

@Table("orders_by_id")
public class OrderById {

    @PrimaryKey("order_id")
    @CassandraType(type = Name.UUID)
    private UUID orderId;

    @Column("created_at")
    @CassandraType(type = Name.TIMESTAMP)
    private Instant createdAt;

    @Column("total_amount")
    @CassandraType(type = Name.DECIMAL)
    private BigDecimal totalAmount;

    @Column("status")
    @CassandraType(type = Name.TEXT)
    private String status;

    @Column("labels")
    @CassandraType(
        type = Name.SET,
        typeArguments = Name.TEXT
    )
    private Set<String> labels;

    @Column("settings")
    @CassandraType(
        type = Name.MAP,
        typeArguments = {Name.TEXT, Name.BOOLEAN}
    )
    private Map<String, Boolean> settings;

    @Column("shipping_address")
    @CassandraType(type = Name.UDT)
    private ShippingAddress shippingAddress;

    public OrderById() {
    }

    // Constructor, getters, and setters for fields...
}
~~~

In practice, simple fields like `UUID`, `Instant`, and `BigDecimal` usually **do not need** explicit `@CassandraType` when mapping conventions already match; this example writes them out so readers can see the correspondence with CQL. `ShippingAddress` must be annotated with `@UserDefinedType("shipping_address")` as in Section 5, or use an appropriate `UdtValue`/converter path.

Ensure the schema is created/migrated before saving entities. This example has no JPA-style `@OneToMany`, foreign keys, or `JOIN`s. If a screen needs a customer's orders ordered by time, add a table keyed by `customer_id` with appropriate clustering columns and keep tables synchronized in application logic.

### 8.1. Repositories Operate Against the Real Schema

~~~java
import java.util.UUID;
import org.springframework.data.cassandra.repository.CassandraRepository;

public interface OrderByIdRepository
        extends CassandraRepository<OrderById, UUID> {
}
~~~

Save/read:

~~~java
repository.save(order);

Optional<OrderById> loaded = repository.findById(orderId);
~~~

The repository relies on entity metadata to bind and read CQL values. It does not "silently fix" actual column types on the cluster. If the database stores `total_amount double` while the Java field declares `BigDecimal`/`DECIMAL`, fix the schema mismatch via migration rather than assuming the repository converts types on the fly during reads.

For conditional updates or specialized queries, use `CassandraTemplate`/`CqlSession`; the exact same data-type rules apply.

### 8.2. `CassandraTemplate` and Partition-Key Queries

~~~java
import java.util.UUID;
import org.springframework.data.cassandra.core.query.Criteria;
import org.springframework.data.cassandra.core.query.Query;

// cassandraTemplate is injected via constructor.
Query query = Query.query(
    Criteria.where("order_id").is(orderId)
);

OrderById result =
    cassandraTemplate.selectOne(query, OrderById.class);
~~~

`orderId` here should be `UUID`, matching CQL `order_id uuid PRIMARY KEY`. Mapping/codecs handle value conversion, whereas query efficiency comes from using the **partition key**—not from `@CassandraType`. Arbitrary queries filtering by `status` on this table do not become efficient just because you annotate the `status` field.

## 9. Controlling Types on Query Parameters and Mapping Boundaries

`@CassandraType` can be placed on **query method parameters** per Spring Data Cassandra's API, which is helpful when a Java type could be inferred ambiguously and the query binds a parameter with a specific CQL type.

Illustrative example:

~~~java
public interface EventsByUserRepository
        extends CassandraRepository<EventByUser, EventKey> {

    @Query(
        "SELECT * FROM events_by_user " +
        "WHERE user_id = ?0 AND event_id = ?1"
    )
    Optional<EventByUser> findOne(
        UUID userId,
        @CassandraType(type = Name.TIMEUUID) UUID eventId
    );
}
~~~

This example assumes `EventByUser`/`EventKey` are defined with partition key `user_id` and clustering key `event_id timeuuid`. Its goal is to illustrate parameter metadata; the actual type must match the schema and supply a version 1 UUID.

Do not treat parameter annotations as a workaround for misdeclared entity field types or an incorrect existing schema. For custom queries, verify conversion and binding paths with integration tests.

## 10. Inspecting CQL Schemas and Verifying Round-Trips

### 10.1. Checking Actual Types in Cassandra

In `cqlsh`:

~~~sql
DESCRIBE TABLE order_service.orders_by_id;
~~~

`DESCRIBE` is a `cqlsh` utility command. To query schema metadata via CQL:

~~~sql
SELECT column_name, type, kind, position
FROM system_schema.columns
WHERE keyspace_name = 'order_service'
  AND table_name = 'orders_by_id';
~~~

`type` shows the physical column type such as `uuid`, `decimal`, `set<text>`, `map<text, boolean>`, or `frozen<shipping_address>`. `kind` shows whether the column is part of the primary key or a regular column. If CQL differs from annotations, decide which side is the intended source of truth and perform a planned migration or mapping adjustment.

Compare at least:

| Check | Expected |
| --- | --- |
| CQL `total_amount decimal` | Java `BigDecimal`, and `Name.DECIMAL` if specified |
| CQL `labels set<text>` | Java `Set<String>`, `Name.SET` + `Name.TEXT` |
| CQL `settings map<text, boolean>` | Java `Map<String, Boolean>`, ordered `TEXT, BOOLEAN` |
| CQL `shipping_address frozen<shipping_address>` | Class with `@UserDefinedType` or `UdtValue` with matching UDT name |
| CQL `event_id timeuuid` | Version 1 Java `UUID` and `Name.TIMEUUID` when disambiguation is needed |
| Partition key `order_id uuid` | Query/binding supplies `UUID orderId` and valid partition predicates |

### 10.2. Testing Round-Trips Instead of Startup Alone

A meaningful test case should:

1. Create the CQL schema on a test Cassandra matching the target version.
2. Instantiate Java objects with `BigDecimal`, `Instant`, `Set`, `Map`, and UDT values.
3. Write via repository/template and read back via `findById`.
4. Compare **business values** after conversion: amounts, sub-millisecond truncation, timestamps, UUID versions, collections, and UDT fields.
5. Intentionally test invalid inputs: UUID v4 into `timeuuid`, accented strings into `ascii`, values overflowing `int`, and maps with mismatched value types.
6. Verify the CQL schema truly matches when Spring Boot schema auto-creation is disabled.

For `Instant`, tests must accept or explicitly truncate to milliseconds when storing in `timestamp`; do not assert nanosecond equality when the database stores milliseconds only.

For `BigDecimal`, distinguish **numeric value** from **scale** as needed. For example, `new BigDecimal("10.0")` and `new BigDecimal("10.00")` are numerically equal, yet Java's `equals()` compares scale; domain contracts should define rounding and scale explicitly.

### 10.3. Categorizing Common Errors

| Symptom | Likely Cause | How to Check |
| --- | --- | --- |
| Cannot bind `String` to a `uuid` column | Incompatible Java type / missing converter | Switch to `UUID` or register a proper converter |
| Error saving UUID v4 into `timeuuid` | `timeuuid` requires UUID version 1 | Generate version 1 UUIDs and validate before writing |
| Accented Vietnamese character error in `ascii` | CQL type forbids non-ASCII | Use `text`/`varchar` for multilingual text |
| Reading `decimal` into `Double` loses precision | Unsuitable Java type | Use `BigDecimal` with an explicit scale policy |
| Unable to read `Map<String, Boolean>` | CQL/`typeArguments` mismatch field types | Align `map<text, boolean>` and mapping |
| Unable to resolve UDT | Wrong UDT name, keyspace, missing resolver/metadata, or missing converter | Check `@UserDefinedType`, `userTypeName`, and schema |
| Error persists after changing annotation | Physical schema was never migrated | Inspect `system_schema.columns` and run migrations |
| Timestamps read back shifted by hours | Confused `timestamp` with local time/display format | Use `Instant` for instants and convert time zones in the UI |
| Collections cause timeouts / high memory | Unbounded collection growth; huge row payloads | Split into a table with proper clustering/partition keys |
| Retrying counter updates produces wrong counts | Counter updates are not idempotent | Design explicit retry/idempotency contracts |

## 11. Critical Cassandra Constraints Annotations Cannot Fix

### 11.1. `COUNTER` Is Not a Regular `BIGINT`

~~~sql
CREATE TABLE page_views_by_page (
    page_id uuid PRIMARY KEY,
    views counter
);
~~~

Increment via CQL:

~~~sql
UPDATE page_views_by_page
SET views = views + 1
WHERE page_id = ?;
~~~

Never treat a counter like a `bigint` column by calling `repository.save()` to set an absolute value. Counters have strict rules: you cannot assign values directly, only increment/decrement; all non-primary-key columns in a counter table must be counters; TTLs are unsupported on counters; retrying on timeout risks **double counting**.

`@CassandraType(type = Name.COUNTER)` only declares the type; **it does not turn an arbitrary mutation into a valid counter increment**. If the domain requires exact counts under retries, design deduplication or verify from an immutable event source.

### 11.2. `NULL`, `UNSET`, and Default Values

- Java `null` may represent an absent column value; whether generated statements emit `null`, `UNSET`, or omit the field depends on the API and write path.
- `null` in CQL does not behave like an RDBMS `NOT NULL` constraint; primary key components must always have valid non-null values.
- Using Java primitives (`int`, `boolean`) for nullable fields can trick application code into confusing default `0`/`false` with missing data. Consider nullable wrappers (`Integer`/`Boolean`) per domain contracts.
- Test empty collections, `null` collections, and uninitialized/unset collections in round-trip tests; never assume all three behave identically.

Never use `@CassandraType` to replace input validation or expect it to populate server-side defaults.

### 11.3. Primary Key Types Affect Queries and Clustering

If the schema uses `created_at timeuuid` as a clustering key, range queries and ordering differ from a `text` column storing formatted timestamps. Using `timestamp` orders chronologically rather than lexicographically. Picking the right types enables proper range queries, though **partition keys and clustering order** still depend on access patterns.

For example, finding "a user's 20 newest events for a day" works well with partition key `(user_id, day_bucket)` and clustering `timeuuid DESC`. A table keyed only by `event_id uuid` will not support user/day queries simply by adding `@CassandraType`.

### 11.4. Never Use a Collection as an Unbounded Event Log

~~~sql
-- Hard to operate if each user has millions of events:
CREATE TABLE user_events_bad (
    user_id uuid PRIMARY KEY,
    all_events list<text>
);
~~~

A better model for user/monthly history:

~~~sql
CREATE TABLE events_by_user_month (
    user_id uuid,
    month_bucket text,
    event_id timeuuid,
    payload text,
    PRIMARY KEY ((user_id, month_bucket), event_id)
) WITH CLUSTERING ORDER BY (event_id DESC);
~~~

In the new table, each event is a row with a clustering key; the application can run bounded reads, paginate within partitions, and manage bucket size. This is **query-driven design**, rather than growing a collection without bounds.

## 12. Hands-On Scenario: Storing Multi-Channel Notifications

Business requirements:

- Each notification has a version 1 UUID to sort by receipt time.
- Has a Vietnamese title and delivery status.
- Has a set of selected channels and a small map of boolean feature toggles.
- Has a recipient address stored as a UDT, replaced wholesale on update.
- Must fetch a user's 30 latest notifications for a given day.

### 12.1. Query-Driven CQL Design

~~~sql
CREATE TYPE recipient_address (
    city text,
    country_code ascii
);

CREATE TABLE notifications_by_user_day (
    user_id uuid,
    day_bucket date,
    notification_id timeuuid,
    title text,
    channels set<text>,
    options map<text, boolean>,
    recipient frozen<recipient_address>,
    PRIMARY KEY ((user_id, day_bucket), notification_id)
) WITH CLUSTERING ORDER BY (notification_id DESC);
~~~

### 12.2. Java Mapping

~~~java
@UserDefinedType("recipient_address")
public class RecipientAddress {

    @CassandraType(type = Name.TEXT)
    private String city;

    @Column("country_code")
    @CassandraType(type = Name.ASCII)
    private String countryCode;

    // Constructor, getters, setters...
}

@PrimaryKeyClass
public class NotificationKey implements Serializable {

    @PrimaryKeyColumn(
        name = "user_id",
        ordinal = 0,
        type = PrimaryKeyType.PARTITIONED
    )
    private UUID userId;

    @PrimaryKeyColumn(
        name = "day_bucket",
        ordinal = 1,
        type = PrimaryKeyType.PARTITIONED
    )
    private LocalDate dayBucket;

    @PrimaryKeyColumn(
        name = "notification_id",
        ordinal = 2,
        type = PrimaryKeyType.CLUSTERED,
        ordering = Ordering.DESCENDING
    )
    @CassandraType(type = Name.TIMEUUID)
    private UUID notificationId;

    // Constructor, getters, setters, equals(), hashCode()...
}

@Table("notifications_by_user_day")
public class NotificationByUserDay {

    @PrimaryKey
    private NotificationKey key;

    @CassandraType(type = Name.TEXT)
    private String title;

    @CassandraType(type = Name.SET, typeArguments = Name.TEXT)
    private Set<String> channels;

    @CassandraType(
        type = Name.MAP,
        typeArguments = {Name.TEXT, Name.BOOLEAN}
    )
    private Map<String, Boolean> options;

    @CassandraType(type = Name.UDT)
    private RecipientAddress recipient;

    // Constructor, getters, setters...
}
~~~

This snippet omits imports and boilerplate for the latter two classes. `NotificationKey` needs consistent `equals()`/`hashCode()` across all key components, and key values must remain immutable after saving. Note that Spring Data may need an appropriate UDT resolver configuration, and annotations must match the actual schema.

### 12.3. Queries and Paging

~~~sql
SELECT notification_id, title, channels, options, recipient
FROM notifications_by_user_day
WHERE user_id = ?
  AND day_bucket = ?
LIMIT 30;
~~~

`day_bucket` is the second partition key component, requiring queries to supply both partition key columns. `notification_id` is a `timeuuid` clustering key, returning rows in descending chronological order within the partition.

To view across multiple days, the application selects the relevant day buckets and merges results via a cursor. `@CassandraType` handles type mapping, while efficient paging relies on schema and bounded queries—there is no automatic global offset.

### 12.4. Scenarios to Verify Yourself

| Scenario | Expected Behavior |
| --- | --- |
| Saving title `"Giao hàng thành công"` | Unicode is preserved via CQL `text` |
| Using `UUID.randomUUID()` for `notification_id timeuuid` | Invalid for the CQL type's UUID version requirement |
| `channels = Set.of("email", "push")` | Stored as a small `set<text>` with no duplicates |
| `options = Map.of("urgent", true)` | Stored as `map<text, boolean>` |
| `country_code = "VN"` | Valid for `ascii` |
| `country_code = "Việt Nam"` | Invalid for CQL `ascii`; validate upfront |
| Saving UDT `RecipientAddress` | Reads back `city` and `countryCode` accurately; verify type name and schema |
| Listing notifications by day | Supplies full partition key, sorted by `timeuuid DESC` |
| Changing annotation without updating schema | Migration is still required; one-sided mapping is insufficient |

## 13. Design and Performance Control Checklist

Before finalizing a field with `@CassandraType`:

1. **Clarify data semantics:** integer vs. floating-point/decimal; instant vs. date; regular UUID vs. timeuuid.
2. **Pick compatible Java types:** `BigDecimal` for decimal, `Instant` for timestamp, version 1 `UUID` for timeuuid; add converters for custom domain types.
3. **Align with CQL:** `@CassandraType`, column names, schema migrations, and cluster/driver versions must agree.
4. **Supply full `typeArguments`:** one argument for `list`/`set`, two for `map` in key/value order.
5. **Distinguish UDTs and `frozen`:** verify UDT name, class/`UdtValue` mapping, and whole-value replacement semantics when frozen.
6. **Respect type constraints:** never use `counter` as `bigint`, `ascii` for Unicode, `duration` in primary keys, or UUID v4 for `timeuuid`.
7. **Define null/precision rules:** nullable wrappers, millisecond timestamps, currency scale, and valid numeric formats.
8. **Cap collection size:** bound element counts and payloads; design a separate table for unbounded histories.
9. **Validate queries:** partition keys and clustering keys must serve required `WHERE`, `ORDER BY`, paging, and consistency needs.
10. **Test round-trips and failure cases:** run against a real test Cassandra; measure latency/payload/tombstones and verify mapping errors.
11. **Manage schema evolution:** use migrations and data backfills when changing types; never expect annotations to rewrite legacy data.
12. **Maintain cross-table consistency:** when denormalizing attributes across multiple query tables, update and reconcile every representation.

## 14. Self-Check Questions

**Question 1.** Does `@CassandraType(type = Name.TIMEUUID)` on a `UUID` field automatically convert every UUID into version 1?

*Hint:* No. You must supply an actual version 1 UUID; the annotation neither generates nor converts UUID versions.

**Question 2.** What `typeArguments` does `Map<String, Boolean>` mapped to `map<text, boolean>` require?

*Answer:* `{Name.TEXT, Name.BOOLEAN}`, key first, value second.

**Question 3.** Why should you avoid `Double` for monetary totals when CQL already uses `decimal`?

*Hint:* Binary floating point loses decimal precision; `BigDecimal` fits better alongside an explicit scale policy.

**Question 4.** When is `userTypeName` needed?

*Hint:* When Spring Data cannot infer the UDT name from a `@UserDefinedType` class, such as mapping a raw `UdtValue`.

**Question 5.** Does `@CassandraType(type = Name.TEXT)` on an `OrderCode` field automatically generate an `OrderCode -> String` converter?

*Answer:* No; you need matching custom converters/mappings.

**Question 6.** Why might a `timestamp` saved from a Java `Instant` lose its nanosecond digits on readback?

*Hint:* Cassandra stores `timestamp` at millisecond precision.

**Question 7.** When should a large `list<text>` be replaced by a table with a clustering key?

*Hint:* When the collection grows unboundedly, inflating payloads and preventing safe pagination/updates.

**Question 8.** Why does adding `@CassandraType(type = Name.BIGINT)` not change an existing `int` column on the server to `bigint`?

*Hint:* The annotation is application-side mapping metadata; you need a schema migration and data migration plan.

**Question 9.** Is it accurate to use `duration` for "1 month" and always convert it to 30 days?

*Hint:* No; month lengths vary and `duration` carries calendar-aware semantics.

**Question 10.** If you want to filter notifications by `user_id` and `day_bucket`, does annotating `title` help a query missing its partition key run efficiently?

*Hint:* No. Performance depends on the partition/clustering model and access pattern, not an annotation on a regular column.

## References

- [Spring Data Cassandra — Mapping](https://docs.spring.io/spring-data/cassandra/reference/object-mapping.html): `MappingCassandraConverter`, `@CassandraType`, collections, UDTs, and tuples.
- [Spring Data Cassandra — `CassandraType` API](https://docs.spring.io/spring-data/cassandra/reference/api/java/org/springframework/data/cassandra/core/mapping/CassandraType.html): `type`, `typeArguments`, and `userTypeName` attributes.
- [Apache Cassandra — CQL Data Types](https://cassandra.apache.org/doc/latest/cassandra/developing/cql/types.html): native types, collections, UDTs, tuples, counters, `frozen`, and constraints.
- [Apache Cassandra — CQL Reference](https://cassandra.apache.org/doc/stable/cassandra/developing/cql/cql_singlefile.html): schema and query syntax.

## Conclusion

`@CassandraType` tells Spring Data Cassandra **the exact intended CQL type** for a property or parameter, especially when one Java type maps to multiple Cassandra types or when using collections, UDTs, and custom converters. `type` selects the primary type, `typeArguments` specifies collection/map element types, and `userTypeName` identifies UDT names when needed.

Reliable mapping aligns **Java domain type → converter/mapping → Java Driver codec → physical CQL schema**. Never expect annotations to alter schemas, synthesize new codecs, or change Cassandra's underlying semantics. Verify round-trips and edge cases such as `timeuuid`, timestamp precision, `decimal`, `null`, `frozen`, and `counter`. Ultimately, choosing sound types goes hand in hand with partition keys, clustering keys, paging, consistency, and payload limits so Spring Data Cassandra queries run reliably in a distributed system.
