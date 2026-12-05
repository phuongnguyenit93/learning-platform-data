# Converting Row, UdtValue, and TupleValue

When querying Apache Cassandra with the Java Driver, data does not immediately arrive as an application Java entity. A CQL result is normally read through a **`Row`**; if a column holds a **user-defined type (UDT)**, that column's value can be read as a **`UdtValue`**; and a **tuple** column is read as a **`TupleValue`**. These classes belong to the **Java Driver's** data representation layer. In **Spring Data Cassandra**, the mapping converter can further map them into Java objects via `@Table`, `@UserDefinedType`, `@Tuple`, and related annotations.

This lesson belongs to the **Type Conversion** chapter of the **`SPRING_DATA_CASSANDRA`** module. The module focuses on accessing Cassandra with entity mapping, repositories, `CassandraTemplate`, and CQL queries. Whether you choose to read `Row` directly or use automatic mapping, you still need query-driven table design, proper partition keys, and an understanding of consistency levels, paging, and the cost of transferring/decoding data in a distributed system.

**Learning objectives:**

1. Properly distinguish the role, scope, and data access patterns of `Row`, `UdtValue`, and `TupleValue`.
2. Safely read basic types and nested values, including `null` checks and tuple ordering.
3. Construct `UdtValue` and `TupleValue` instances and bind them into prepared statements for CQL writes.
4. Use Spring Data Cassandra to map UDTs/tuples to Java classes and read them via repositories or `CassandraTemplate`.
5. Decide when to convert manually at the driver layer and when to use Spring Data conversion/mapping.
6. Handle schema changes, frozen values, paging, and performance limits without confusing type conversion with query capability.

## 1. Three objects, three data scopes

Let's start with a delivery order record containing a recipient address and pickup coordinates. A row in the table has multiple **CQL columns**; the address column has multiple **UDT fields**; the coordinates column has multiple **tuple elements**.

```mermaid
flowchart TD
    A["SELECT from delivery_orders_by_id"] --> B["Row: one result row"]
    B --> C["order_id: UUID"]
    B --> D["recipient: UdtValue"]
    B --> E["pickup_coordinates: TupleValue"]
    B --> F["status: String"]
    D --> G["street, city, postal_code by field name"]
    E --> H["[0] latitude, [1] longitude by position"]
    B --> I["Spring Data MappingCassandraConverter"]
    I --> J["DeliveryOrder entity"]
    J --> K["Address @UserDefinedType"]
    J --> L["Coordinates @Tuple"]
```

| Java Driver 4.x type | Represents | How to access | What it is NOT |
| --- | --- | --- | --- |
| `Row` | **One row** returned by a CQL query | `getUuid("order_id")`, `getUdtValue("recipient")` | A Java entity with business behavior |
| `UdtValue` | **One UDT value** with named fields | `getString("city")`, `getInt("...")` | An independent table or a result row |
| `TupleValue` | **One tuple value** with indexed elements | `getDouble(0)`, `getString(1)` | A named-field collection or multiple result rows |

`Row`, `UdtValue`, and `TupleValue` all provide APIs to read values decoded by the driver according to **CQL type metadata**. For nested data, you can retrieve a `UdtValue` or `TupleValue` **from a column in `Row`**, and then read its inner components.

**Keep the distinction clear:** a `Row` does not contain "multiple child rows" just because a column holds a UDT or tuple. A `SELECT` returning 100 rows gives you 100 `Row` instances to process (across fetch pages); each row may contain 0, 1, or more columns holding UDT/tuple values.

## 2. Preparing a consistent CQL schema for all examples

Assume the practice environment already has the `rental_learning` keyspace. First create the address UDT, then create the table:

```sql
CREATE TYPE IF NOT EXISTS rental_learning.address_type (
    street text,
    city text,
    postal_code text
);

CREATE TABLE IF NOT EXISTS rental_learning.delivery_orders_by_id (
    order_id uuid PRIMARY KEY,
    recipient frozen<address_type>,
    pickup_coordinates tuple<double, double>,
    status text,
    created_at timestamp
);
```

Here:

- `order_id` is the sole **partition key**. Cassandra uses this key to compute tokens and determine the replicas responsible for storing the record.
- `recipient` is **one UDT column** with three named fields: `street`, `city`, `postal_code`. The `frozen<address_type>` type requires updating it as a single whole value.
- `pickup_coordinates` is **one tuple column** consisting of two `double` positions, with no CQL element names. By convention, position 0 is **latitude** and position 1 is **longitude**.
- `status` and `created_at` are regular scalar columns.

In CQL, tuples inherently have frozen semantics; do not think of them as lists whose individual elements can be updated independently. For UDTs, `frozen` in the sample DDL makes clear that the entire address is written as **one value**, rather than modifying individual fields independently.

Insert a sample row with CQL:

```sql
INSERT INTO rental_learning.delivery_orders_by_id (
    order_id, recipient, pickup_coordinates, status, created_at
) VALUES (
    4fcf49c7-a5df-4cef-b2be-b5114bad6401,
    {street: '12 Le Loi', city: 'Ho Chi Minh', postal_code: '700000'},
    (10.7768, 106.7009),
    'CREATED',
    '2026-11-25T02:00:00Z'
);
```

Query by key:

```sql
SELECT order_id, recipient, pickup_coordinates, status, created_at
FROM rental_learning.delivery_orders_by_id
WHERE order_id = 4fcf49c7-a5df-4cef-b2be-b5114bad6401;
```

This is a **full partition-key query**, well suited to Cassandra. Creating a UDT or tuple does not automatically let you quickly find all orders in a city or within a coordinate radius; those requirements call for dedicated data models, tables/indexes, or query services.

## 3. Reading Row with the Java Driver

`Row` is the Java Driver's result type, located in `com.datastax.oss.driver.api.core.cql` in driver 4.x. A CQL statement returns a result set, and each element in that set is a `Row`.

```java
import com.datastax.oss.driver.api.core.CqlSession;
import com.datastax.oss.driver.api.core.cql.PreparedStatement;
import com.datastax.oss.driver.api.core.cql.ResultSet;
import com.datastax.oss.driver.api.core.cql.Row;
import java.time.Instant;
import java.util.UUID;

UUID orderId = UUID.fromString(
        "4fcf49c7-a5df-4cef-b2be-b5114bad6401");

PreparedStatement byId = session.prepare("""
    SELECT order_id, recipient, pickup_coordinates, status, created_at
    FROM rental_learning.delivery_orders_by_id
    WHERE order_id = ?
    """);

ResultSet result = session.execute(byId.bind(orderId));
Row row = result.one();

if (row != null) {
    UUID id = row.getUuid("order_id");
    String status = row.getString("status");
    Instant createdAt = row.getInstant("created_at");
}
```

**Reading the code:**

1. `session` is a **`CqlSession` created and managed by the application** (usually a shared Spring bean). Never create a new session per query.
2. `PreparedStatement` defines parameterized CQL with `?`; `bind(orderId)` passes the key value as a `UUID`.
3. `ResultSet.one()` retrieves the next row or returns `null` if there is no row.
4. `Row.getUuid`, `getString`, and `getInstant` convert values from CQL into driver-supported Java types.

For basic data types, common mappings include:

| CQL | Java Driver getter | Common Java type |
| --- | --- | --- |
| `uuid` | `row.getUuid("order_id")` | `UUID` |
| `text`/`varchar` | `row.getString("status")` | `String` |
| `timestamp` | `row.getInstant("created_at")` | `Instant` |
| `date` | `row.getLocalDate("event_day")` | `LocalDate` |
| `int` | `row.getInt("quantity")` | `int` |
| `bigint` | `row.getLong("total")` | `long` |
| `double` | `row.getDouble("latitude")` | `double` |
| `boolean` | `row.getBoolean("enabled")` | `boolean` |

The getter examples at the bottom of the table apply when the CQL query actually selects columns with matching names and types. You cannot call `getInt("quantity")` on a `Row` from the `delivery_orders_by_id` example if neither the table nor the `SELECT` includes a `quantity` column.

### Checking null vs. columns omitted from SELECT

Two situations must be distinguished:

- Column **present in the result with a null value**: check `row.isNull("status")` or rely on getters that return null where supported by the API.
- Column **not selected** in the `SELECT` statement: do not assume a getter will return null; accessing a column name absent from the result metadata can throw an error.

Example:

```java
if (row != null && !row.isNull("status")) {
    String status = row.getString("status");
}
```

For getters returning **primitives** such as `getInt` or `getDouble`, check for null beforehand to avoid misreading or conversion issues. Do not replace null with 0 if 0 is a meaningful business value.

## 4. Reading UdtValue by field name

A UDT column allows accessing fields by name; at the driver layer, the value is a `UdtValue` in `com.datastax.oss.driver.api.core.data`.

```java
import com.datastax.oss.driver.api.core.data.UdtValue;

if (row != null) {
    UdtValue recipient = row.getUdtValue("recipient");

    if (recipient != null) {
        String street = recipient.getString("street");
        String city = recipient.getString("city");
        String postalCode = recipient.isNull("postal_code")
                ? null : recipient.getString("postal_code");
    }
}
```

`Row.getUdtValue("recipient")` retrieves **the value of the `recipient` column**. Then `recipient.getString("city")` retrieves **the value of the `city` field** inside that UDT. These are two distinct levels:

```text
Row                         UdtValue
│
├── order_id                 UUID
├── recipient ──────────────► street       String
│                            city         String
│                            postal_code  String
├── pickup_coordinates       TupleValue
└── status                   String
```

If the `recipient` column is null, `getUdtValue` may return null. If the UDT exists but one of its fields is null, `recipient.isNull("postal_code")` detects null **on that field**. Handle both cases carefully.

### UDTs have field names; tuples do not

In CQL, `address_type` defines `street`, `city`, and `postal_code`. Field names belong to the **UDT schema**; therefore, when the UDT type or field names change, Java code calling `getString("city")` must also stay compatible with the new schema.

A `UdtValue` does not represent a row in an `address_type` table. A UDT is declared with `CREATE TYPE` and then used as the **type of a column** in a table or another supported structure.

### Updating a frozen UDT

Because the column in this lesson is declared as `recipient frozen<address_type>`, do not expect to update `recipient.city` alone via CQL:

```sql
-- Not valid for a frozen<address_type> recipient column:
-- UPDATE rental_learning.delivery_orders_by_id
-- SET recipient.city = 'Da Nang'
-- WHERE order_id = ...;
```

Instead, replace the entire value:

```sql
UPDATE rental_learning.delivery_orders_by_id
SET recipient = {
    street: '12 Le Loi',
    city: 'Da Nang',
    postal_code: '550000'
}
WHERE order_id = 4fcf49c7-a5df-4cef-b2be-b5114bad6401;
```

Whole-value writes have implications for **concurrent updates**: two writers reading the same old address and writing different changes can overwrite each other under Cassandra's timestamp resolution. Apply update rules appropriate to your business requirements.

## 5. Reading TupleValue by element position

Tuples store elements in the order declared in `tuple<T1, T2, ..., Tn>`. In our example table, `pickup_coordinates tuple<double, double>` has:

- `index 0`: latitude, CQL type `double`.
- `index 1`: longitude, CQL type `double`.

In the Java Driver:

```java
import com.datastax.oss.driver.api.core.data.TupleValue;

if (row != null) {
    TupleValue coordinates = row.getTupleValue("pickup_coordinates");

    if (coordinates != null) {
        Double latitude = coordinates.isNull(0)
                ? null : coordinates.getDouble(0);
        Double longitude = coordinates.isNull(1)
                ? null : coordinates.getDouble(1);
    }
}
```

**Why is there no `getDouble("latitude")`?** Because CQL tuples do not store element names. Spring Data can attach Java field names such as `latitude` via `@Tuple` and `@Element(0)`, but that name is **application mapping metadata**, not a CQL tuple field name.

| Mistake | Consequence |
| --- | --- |
| Calling `getDouble(1)` and assigning to `latitude` | Swaps coordinate meanings without any type error |
| Assuming 1-based indexing | Reads wrong element or exceeds tuple bounds |
| Calling primitive getters when an element is null | May throw or misinterpret null |
| Treating a tuple like a list you can append to arbitrarily | CQL tuples have a fixed number of elements and fixed types |
| Using a tuple as a geospatial lookup key | Does not index or compute distances for efficient queries |

**Tuples have frozen values.** To change only the latitude, the write statement must replace **both coordinates**:

```sql
UPDATE rental_learning.delivery_orders_by_id
SET pickup_coordinates = (10.7800, 106.7009)
WHERE order_id = 4fcf49c7-a5df-4cef-b2be-b5114bad6401;
```

In Java, construct a tuple value containing all corresponding components. There is no general CQL `SET pickup_coordinates[0] = ...` syntax for tuples.

## 6. Manually mapping a Row into a DTO

When using raw CQL directly or fetching only a subset of data that does not match a full entity, you can **manually map a `Row` into a DTO**. Example using a Java record:

```java
import java.util.UUID;
import com.datastax.oss.driver.api.core.cql.Row;
import com.datastax.oss.driver.api.core.data.UdtValue;
import com.datastax.oss.driver.api.core.data.TupleValue;

public record DeliverySummary(
        UUID orderId,
        String city,
        Double latitude,
        Double longitude,
        String status) {
}

static DeliverySummary mapDelivery(Row row) {
    UdtValue address = row.getUdtValue("recipient");
    TupleValue point = row.getTupleValue("pickup_coordinates");

    String city = address == null || address.isNull("city")
            ? null : address.getString("city");

    Double latitude = point == null || point.isNull(0)
            ? null : point.getDouble(0);

    Double longitude = point == null || point.isNull(1)
            ? null : point.getDouble(1);

    return new DeliverySummary(
            row.getUuid("order_id"),
            city,
            latitude,
            longitude,
            row.getString("status"));
}
```

**Structure note:** in a complete Java file, place `mapDelivery` inside a utility/service class or make it a method on the record. The snippet focuses on mapping logic; it is not a standalone compilation unit you can paste anywhere verbatim. Java records require a Java version supporting records.

Advantages of manual mapping:

- Reads only the needed columns; lets you tailor DTOs per API.
- Explicit control over null rules, validation, and data normalization.
- Useful when CQL queries use projections or structures that do not directly match an entity.

Trade-offs:

- You must maintain column/field names, Java types, and tuple indexes manually.
- Schema changes can break mapping logic or silently return wrong values.
- Duplicated boilerplate easily creates inconsistencies across APIs.

If repositories all operate on the same table/entity, consider **Spring Data entity mapping** to avoid writing repetitive conversions manually.

## 7. Creating UdtValue and TupleValue for writes

For direct CQL, UDT values must be constructed from the **type metadata in the keyspace**, and tuples from a `TupleType` with types in the right order.

Driver 4.x example:

```java
import com.datastax.oss.driver.api.core.CqlIdentifier;
import com.datastax.oss.driver.api.core.CqlSession;
import com.datastax.oss.driver.api.core.data.TupleValue;
import com.datastax.oss.driver.api.core.data.UdtValue;
import com.datastax.oss.driver.api.core.cql.PreparedStatement;
import com.datastax.oss.driver.api.core.type.DataTypes;
import com.datastax.oss.driver.api.core.type.TupleType;
import com.datastax.oss.driver.api.core.type.UserDefinedType;
import java.time.Instant;
import java.util.UUID;

UserDefinedType addressType = session.getMetadata()
        .getKeyspace(CqlIdentifier.fromCql("rental_learning"))
        .orElseThrow()
        .getUserDefinedType(CqlIdentifier.fromCql("address_type"))
        .orElseThrow();

UdtValue recipient = addressType.newValue()
        .setString("street", "12 Le Loi")
        .setString("city", "Ho Chi Minh")
        .setString("postal_code", "700000");

TupleType pointType = DataTypes.tupleOf(
        DataTypes.DOUBLE, DataTypes.DOUBLE);

TupleValue coordinates = pointType.newValue()
        .setDouble(0, 10.7768)
        .setDouble(1, 106.7009);

PreparedStatement insert = session.prepare("""
    INSERT INTO rental_learning.delivery_orders_by_id (
        order_id, recipient, pickup_coordinates, status, created_at
    ) VALUES (?, ?, ?, ?, ?)
    """);

session.execute(insert.bind(
        UUID.fromString("4fcf49c7-a5df-4cef-b2be-b5114bad6401"),
        recipient,
        coordinates,
        "CREATED",
        Instant.parse("2026-11-25T02:00:00Z")));
```

**Preconditions for this example:** `session` is an initialized `CqlSession`; the UDT/table schema exists and driver metadata is up to date; dependencies match Java Driver 4.x; the database user has write permissions. `getKeyspace(...).orElseThrow()` and `getUserDefinedType(...).orElseThrow()` will fail clearly if the schema is not yet present in metadata.

Distinguish:

1. `UserDefinedType` is the **type descriptor** for a UDT, used to create `UdtValue`.
2. `TupleType` is the **type descriptor** for a tuple, used to create `TupleValue`.
3. `UdtValue`/`TupleValue` are **concrete values** bound to columns in a CQL statement.
4. `PreparedStatement` carries parameter metadata; `bind(...)` produces a bound statement for a single execution.
5. `CqlSession` is a shared resource; do not close it after each write.

### Ensuring UDT/tuple types match the schema

If Java constructs a `TupleType` as `tuple<float,float>` while the CQL column is `tuple<double,double>`, the driver or Cassandra can reject the value due to incompatible types. Similarly, fetching a UDT from a **different keyspace** or stale metadata can cause type mismatch errors.

In systems with multiple keyspaces or clusters, always retrieve metadata from the exact target where the CQL statement executes. After schema migrations, ensure **schema agreement** and refreshed driver metadata before preparing or writing data with the new type.

### Retrieving types from column metadata

In generic tooling, you may already have `ColumnDefinitions` or table/column metadata and want to obtain the column type rather than manually building `DataTypes.tupleOf(...)`. Check the metadata type and cast to `TupleType` **only when** the column is genuinely a tuple. Never blindly cast from a `text` or `frozen<address_type>` column.

## 8. How does Spring Data Cassandra map them automatically?

When using entities and repositories, Spring Data Cassandra has a **mapping converter** driven by entity and data-type metadata. Conceptually:

```mermaid
flowchart LR
    A["Driver Row"] --> B["Spring Data mapping converter"]
    B --> C["DeliveryOrder @Table"]
    A --> D["UdtValue"]
    A --> E["TupleValue"]
    D --> B
    E --> B
    C --> F["Address @UserDefinedType"]
    C --> G["Coordinates @Tuple"]
```

When reading an entity, the framework can:

- Inspect `@Table` to identify the table.
- Inspect `@PrimaryKey`/`@Column` to connect CQL columns to Java properties.
- For UDT fields, use `@UserDefinedType` metadata and matching field names.
- For tuples, use `@Tuple` and `@Element` ordinals.
- Apply built-in type conversions and **custom conversions** when needed.

Thus, when fully mapped, services do not need to call `row.getUdtValue(...)` or `row.getTupleValue(...)` directly; they work with **Java domain objects**.

### 8.1. Mapped UDT

```java
package example.delivery.data;

import org.springframework.data.cassandra.core.mapping.Field;
import org.springframework.data.cassandra.core.mapping.UserDefinedType;

@UserDefinedType("address_type")
public class Address {
    @Field("street")
    private String street;

    @Field("city")
    private String city;

    @Field("postal_code")
    private String postalCode;

    public Address() {
    }

    public Address(String street, String city, String postalCode) {
        this.street = street;
        this.city = city;
        this.postalCode = postalCode;
    }

    public String getStreet() { return street; }
    public void setStreet(String street) { this.street = street; }
    public String getCity() { return city; }
    public void setCity(String city) { this.city = city; }
    public String getPostalCode() { return postalCode; }
    public void setPostalCode(String postalCode) {
        this.postalCode = postalCode;
    }
}
```

In a UDT, `@Field("postal_code")` specifies the CQL field name corresponding to the Java property `postalCode`. This annotation is different from `@Column`, which is used for columns of a table entity. `Address` is **not a separate table**.

### 8.2. Mapped tuple

```java
package example.delivery.data;

import org.springframework.data.cassandra.core.mapping.Element;
import org.springframework.data.cassandra.core.mapping.Tuple;

@Tuple
public class Coordinates {
    @Element(0)
    private Double latitude;

    @Element(1)
    private Double longitude;

    public Coordinates() {
    }

    public Coordinates(Double latitude, Double longitude) {
        this.latitude = latitude;
        this.longitude = longitude;
    }

    public Double getLatitude() { return latitude; }
    public void setLatitude(Double latitude) {
        this.latitude = latitude;
    }
    public Double getLongitude() { return longitude; }
    public void setLongitude(Double longitude) {
        this.longitude = longitude;
    }
}
```

**`@Element` order is a data contract.** Indexing starts at 0 and must not be swapped arbitrarily, because two `double` values can still deserialize without error while inverting the meaning of latitude and longitude.

### 8.3. Entity containing both UDT and tuple

```java
package example.delivery.data;

import java.time.Instant;
import java.util.UUID;
import org.springframework.data.cassandra.core.mapping.Column;
import org.springframework.data.cassandra.core.mapping.PrimaryKey;
import org.springframework.data.cassandra.core.mapping.Table;

@Table("delivery_orders_by_id")
public class DeliveryOrder {
    @PrimaryKey("order_id")
    private UUID orderId;

    @Column("recipient")
    private Address recipient;

    @Column("pickup_coordinates")
    private Coordinates pickupCoordinates;

    @Column("status")
    private String status;

    @Column("created_at")
    private Instant createdAt;

    public DeliveryOrder() {
    }

    // Add constructors, getters, and setters for each property.
}
```

This snippet is an **illustrative mapping entity**, not a complete implementation class. In real usage, you need constructors/getters/setters or a materialization strategy compatible with your Spring Data version, along with entity/repository scanning and a matching CQL schema.

**Three annotation levels to distinguish:**

| Level | Annotations | Mapped target |
| --- | --- | --- |
| Table/row | `@Table`, `@PrimaryKey`, `@Column` | `DeliveryOrder` ↔ `delivery_orders_by_id` table |
| UDT value | `@UserDefinedType`, `@Field` | `Address` ↔ `address_type` |
| Tuple value | `@Tuple`, `@Element` | `Coordinates` ↔ `tuple<double,double>` |

`@UserDefinedType` or `@Tuple` do not create additional partitions or separate tables. They describe **how to read/write a column's value**.

## 9. Reading via Repository or CassandraTemplate

Entity-based repository:

```java
package example.delivery.data;

import java.util.UUID;
import org.springframework.data.cassandra.repository.CassandraRepository;

public interface DeliveryOrderRepository
        extends CassandraRepository<DeliveryOrder, UUID> {
}
```

When mapped properly, a service can read:

```java
UUID orderId = UUID.fromString(
        "4fcf49c7-a5df-4cef-b2be-b5114bad6401");

DeliveryOrder order = repository.findById(orderId)
        .orElseThrow();

Address recipient = order.getRecipient();
Coordinates pickup = order.getPickupCoordinates();
```

The usage above assumes `DeliveryOrder` has appropriate getters as noted in Section 8. The repository uses entity metadata to convert **`Row` → `DeliveryOrder`**, as well as **`UdtValue` → `Address`** and **`TupleValue` → `Coordinates`** per the mapping.

With `CassandraTemplate`:

```java
import org.springframework.data.cassandra.core.CassandraTemplate;
import org.springframework.data.cassandra.core.query.Criteria;
import org.springframework.data.cassandra.core.query.Query;

Query byId = Query.query(
        Criteria.where("order_id").is(orderId));

DeliveryOrder order =
        cassandraTemplate.selectOne(byId, DeliveryOrder.class);
```

**Meaning:** `CassandraTemplate` inspects the entity class to look up table name, columns, keys, and converters. With a query on `order_id`, Cassandra can locate the partition. If raw CQL is sent via `CqlSession` and only returns a `Row`, mapping to a domain class **does not happen automatically just because the class has annotations**; you must map manually or invoke the appropriate mapping mechanism.

### Consider DTOs/projections

If an API only needs `order_id` and `status`, there is no reason to fetch the `recipient` and `pickup_coordinates` columns. Using projections or queries selecting only required columns reduces network payload and decoding work. However, when reading a **full entity**, make sure the query selects all columns needed for the converter to construct the entity properly.

## 10. Custom conversions: when default mapping is not enough

Standard annotations handle well-structured UDT/tuple models cleanly. Still, some systems have:

- Monetary amounts or status codes requiring custom validation/normalization.
- Legacy UDTs whose field names do not match Java names and need specialized conversion.
- Tuples with logic converting into immutable value objects.
- Inconsistent legacy data where business logic requires a unified representation.

Spring Data Cassandra allows registering **custom converters** via conversion configuration (`CassandraCustomConversions` or version-appropriate customization). In a custom converter, define both the **read direction** and **write direction**:

```text
Read:
  Row / UdtValue / TupleValue
      → mapping/converter
      → Java domain value

Write:
  Java domain value
      → mapping/converter
      → driver-accepted data type
      → CQL mutation
```

### Example of a custom conversion rule

Suppose a coordinate display DTO wants a validated record. A simple application-layer helper can convert from `TupleValue`:

```java
public record GeoPoint(double latitude, double longitude) {
    public GeoPoint {
        if (!Double.isFinite(latitude) || latitude < -90 || latitude > 90) {
            throw new IllegalArgumentException("Invalid latitude");
        }
        if (!Double.isFinite(longitude) || longitude < -180 || longitude > 180) {
            throw new IllegalArgumentException("Invalid longitude");
        }
    }
}

static GeoPoint toGeoPoint(TupleValue tuple) {
    if (tuple == null || tuple.isNull(0) || tuple.isNull(1)) {
        throw new IllegalArgumentException("Coordinates are missing");
    }
    return new GeoPoint(tuple.getDouble(0), tuple.getDouble(1));
}
```

This is an **application conversion function**, not yet a registered Spring converter. To use it as a global conversion in Spring Data, implement a converter following `Converter<S,T>`, add read/write direction annotations as needed, and register it properly. Do not register an overly broad **`Row → entity` converter** just to handle one specific field; that easily causes unintended side effects on other entities.

**Guideline:** prefer `@UserDefinedType`/`@Tuple` metadata first. Add custom converters only when you have **conversion rules genuinely different from defaults**, and test read/write round trips to ensure data is not silently altered.

## 11. Nulls, data types, and "missing column" vs. "empty/null value"

Across the three classes, check for null at the proper level:

| Case | Appropriate check | Meaning |
| --- | --- | --- |
| No matching row | `row == null` after `result.one()` | Partition/row has no visible result |
| Row exists, UDT column is null | `row.isNull("recipient")` or `getUdtValue(...) == null` | No visible UDT value in the column |
| UDT exists, field is null | `udt.isNull("postal_code")` | Field inside the UDT value has no content |
| Row exists, tuple is null | `row.isNull("pickup_coordinates")` | No visible tuple value |
| Tuple exists, element is null | `tuple.isNull(0)` | Element at that specific index lacks a value |
| Column not in `SELECT` | Absent from `Row` column definitions | Must not be assumed to be null |

In Cassandra, writing `null` or issuing `DELETE` can generate tombstones depending on the operation. **Null in a Java DTO does not by itself tell you** what CQL operation a repository or template will execute. Before updating a field, verify how your API handles **omitting a field**, **setting null**, and **explicit deletion**.

### Never turn null into a valid domain value

For instance, a null latitude tuple element must never default to `0.0`. Latitude `0` is a real coordinate, whereas null means **no data available**. For `int` and `double`, use Java wrappers `Integer` and `Double` in the domain when missing data is valid.

If a UDT contains an unset `postal_code` field, represent it as null in the domain and validate input data. If the business strictly requires a postal code, reject missing data during validation; conversion must never silently synthesize an empty string to hide errors.

## 12. Frozen, atomicity of whole values, and concurrent updates

In the CQL example:

```sql
recipient frozen<address_type>,
pickup_coordinates tuple<double, double>
```

Both are stored with **single composite value** semantics on update:

- `recipient` is declared as `frozen<address_type>`.
- `pickup_coordinates` is a tuple and inherently has frozen semantics.

Suppose two requests concurrently read the same coordinate tuple `(10.7768, 106.7009)`:

1. A wants to change latitude to `10.7800`, reads the old value, and intends to write `(10.7800, 106.7009)`.
2. B wants to change longitude to `106.7100`, also reads the old value, and intends to write `(10.7768, 106.7100)`.
3. If both write the whole tuple, the last write selected by Cassandra's timestamp/conflict resolution rules can cause **one update to be lost**.

`TupleValue` and `UdtValue` encode data accurately, yet **do not automatically merge individual fields or provide transactions across two writers**. If the business must prevent lost updates, consider:

- Serializing updates at the application layer when feasible.
- Modeling independent columns if they are genuinely updated independently.
- Using conditional `IF`/lightweight transactions when contention control is required and accepting the performance trade-offs.

**Do not use multiple sessions or raise consistency level as a direct substitute for concurrency control.** Consistency level governs replica response requirements; it does not turn a whole-tuple read-modify-write into an atomic compare-and-swap.

## 13. Type conversion must go hand in hand with query design and paging

A fast-decoding `Row` does not mean the upstream Cassandra query is efficient. For the table keyed by `order_id`:

```sql
SELECT order_id, status
FROM rental_learning.delivery_orders_by_id
WHERE order_id = 4fcf49c7-a5df-4cef-b2be-b5114bad6401;
```

already supplies the full partition key, so the read path is clear. However, the query "fetch all orders in Ho Chi Minh City" **is not served efficiently** merely because `recipient.city` is available inside `UdtValue`.

If you need to query by city and time, design a dedicated table for that requirement—for example, `delivery_orders_by_city_day` with a partition key based on `(city, day)` and appropriate clustering columns. Maintaining multiple tables incurs write and synchronization overhead, which is a data-modeling trade-off to evaluate.

### Reading multiple Rows and paging

A `SELECT` returning multiple rows can use driver paging:

- `setPageSize(n)` sets the size of **each fetch page**, not the total number of records for the entire query.
- When iterating a `ResultSet` synchronously, the iterator fetches subsequent pages automatically, which can prolong a request if you inadvertently iterate over all results.
- With `AsyncResultSet`, the program explicitly processes the current page and calls `fetchNextPage()` when needed.
- Paging state is tied to the query and parameters; do not treat it as an integer offset.

When rows contain large UDTs or tuples, account for **bytes/page**, not just `rows/page`. 500 rows with multi-field UDTs or nested collections can produce far larger payloads and conversion costs than 500 rows containing only a `UUID`.

### Consistency and performance

Choosing `LOCAL_QUORUM`, `ONE`, or another consistency level must be driven by replication factor, topology, and business requirements—**not by whether a column is a UDT or tuple**. Measure p95/p99 latency, throughput, timeouts, retries, application/node CPU, and returned rows/bytes. When benchmarking converters, keep query shape, page size, consistency, partition keys, and payloads comparable.

## 14. Schema evolution and conversion compatibility

### 14.1. When a UDT adds a field

Initially `address_type` had three fields. When adding `country`, the UDT schema can be updated through a controlled migration:

```sql
ALTER TYPE rental_learning.address_type
ADD country text;
```

After this change, previously stored values will lack content for the new field; conversion code must accept `null` or have a backfill process. Update the `Address` class when the application is ready to use the new field, and verify converters and schema agreement between nodes and the driver.

### 14.2. When a tuple changes element count

`tuple<double, double>` and `tuple<double, double, double>` are two distinct types. Merely adding `@Element(2)` to `Coordinates` or calling `getDouble(2)` on old tuples **does not change the schema or existing data**.

If altitude must be added, the typical solution is creating a **new versioned column** such as `pickup_coordinates_v2` or a new table, followed by a controlled migration/backfill. Account for compatibility between old and new readers, TTLs, write timestamps, and missing data.

### 14.3. Renaming fields or changing positions

| Change | Risk |
| --- | --- |
| Renaming `city` in the UDT | `getString("city")` and `@Field("city")` mappings break compatibility |
| Swapping two `double` tuple elements | Deserialization still succeeds, yet latitude and longitude silently swap meaning |
| Changing `timestamp` to another type | `getInstant` or older converters may fail |
| Switching keyspace/cluster | Driver metadata for the UDT may no longer match the target column |
| Changing partition key | Cannot be solved with converters; requires schema/table redesign and data migration |

Successful read conversion alone is **not enough** to confirm data correctness. Verify actual values, element order, numeric precision, nulls, and round trips after schema migrations.

## 15. Common errors and diagnostics

| Symptom | Likely cause | How to resolve |
| --- | --- | --- |
| `row == null` | No row for key, data not written, or no longer visible | Verify partition key and CQL before reading fields |
| Column-name getter throws | Column omitted from `SELECT` or wrong name/casing | Inspect result column definitions and DDL |
| `getUdtValue` fails | Column is not a UDT or type metadata/converter mismatches | Verify CQL schema and driver version |
| `udt.getString("city")` fails | Field does not exist or has a different type | Check `CREATE TYPE`/`ALTER TYPE` and field names |
| `tuple.getDouble(1)` reads wrong value | Swapped ordinals or altered schema | Verify `0..n-1` indexes and sample values |
| `tuple.getDouble(2)` fails | Actual tuple only has two elements | Do not read past schema bounds; migrate if needed |
| Error binding `UdtValue` | UDT obtained from wrong keyspace/stale metadata or wrong type | Fetch type from target keyspace metadata and wait for schema agreement |
| Mapped entity has unexpected null fields | Wrong `@Column`, `@Field`, `@Element`, or custom converter | Cross-check entity ↔ Row ↔ CQL schema |
| Whole-tuple write loses concurrent update | Two writers updating the same frozen value | Control concurrency or split into separate columns |
| Querying by UDT/tuple field is slow | Partition key does not support that query | Design query-driven table/index; avoid full scans |
| Application CPU/memory spikes | Reading too many `Row`s, large nested values, unbounded paging | Measure rows/bytes, limit pages, use projections |

**Layer-by-layer verification workflow:**

1. Inspect **CQL DDL**: verify exact table, UDT, column types, and keyspace.
2. Run a `SELECT` with full partition key and verify the result returns rows and expected columns.
3. Read `Row`, then `UdtValue`/`TupleValue` manually with null checks.
4. Read again through the repository or `CassandraTemplate`; compare Java properties with driver values.
5. If only the Spring layer fails, check annotations, materialization, custom conversions, and dependency versions.
6. If failures occur only under heavy load, measure paging, concurrency, hot partitions, SSTables/tombstones, and timeouts rather than opening extra `CqlSession` instances.

## 16. Practice lab: verifying the round trip

**Step 1 – Create the schema** in the practice keyspace:

```sql
CREATE TYPE IF NOT EXISTS rental_learning.address_type (
    street text,
    city text,
    postal_code text
);

CREATE TABLE IF NOT EXISTS rental_learning.delivery_orders_by_id (
    order_id uuid PRIMARY KEY,
    recipient frozen<address_type>,
    pickup_coordinates tuple<double, double>,
    status text,
    created_at timestamp
);
```

**Step 2 – Write a sample row** using the `INSERT` from Section 2.

**Step 3 – Read with the driver**, observing each layer:

```java
Row row = session.execute(byId.bind(orderId)).one();
if (row == null) {
    throw new IllegalStateException("Order not found");
}

UdtValue address = row.getUdtValue("recipient");
TupleValue coordinates = row.getTupleValue("pickup_coordinates");

System.out.println(row.getUuid("order_id"));
System.out.println(address == null ? null : address.getString("city"));
System.out.println(coordinates == null || coordinates.isNull(0)
        ? null : coordinates.getDouble(0));
```

This snippet assumes `byId` and `orderId` from Section 3, along with driver imports from earlier sections. Expected output: the order UUID, `Ho Chi Minh`, and latitude `10.7768`.

**Step 4 – Read via Spring Data** after creating `Address`, `Coordinates`, `DeliveryOrder`, and the repository:

```java
DeliveryOrder order = repository.findById(orderId)
        .orElseThrow();

System.out.println(order.getRecipient().getCity());
System.out.println(order.getPickupCoordinates().getLongitude());
```

Add the getters on `DeliveryOrder` and Spring configuration as described in Section 8. Expected output: `Ho Chi Minh` and `106.7009`.

**Step 5 – Test null:** in a separate test record, set `postal_code` to null and compare `udt.isNull("postal_code")` against `Address.postalCode`. Verify application validation flow when business rules require a postal code.

**Step 6 – Test swapped tuple elements:** in an experimental mapping class, intentionally swap `@Element(0)` and `@Element(1)`. Because both elements are `double`, serialization may succeed without error while inverting meaning. Restore the mapping and add assertions for expected values.

**Step 7 – Test updates:** replace `recipient` or `pickup_coordinates` with a **whole value**, then read back via both CQL and the repository. Confirm fields/elements are not mis-updated or lost due to stale objects.

## 17. Self-check

**Question 1.** How do `Row`, `UdtValue`, and `TupleValue` differ?

<details>
<summary>Suggested answer</summary>

`Row` represents **one CQL result row** containing columns. `UdtValue` represents a UDT value accessed by **field name**. `TupleValue` represents a tuple accessed by **positional index**.
</details>

**Question 2.** A `Row` has a `recipient` column of type `frozen<address_type>`. What steps are needed to read `city`?

<details>
<summary>Suggested answer</summary>

Fetch `UdtValue address = row.getUdtValue("recipient")`, check for null, and then call `address.getString("city")`. Do not call `row.getString("city")` unless `city` was selected directly as a top-level column.
</details>

**Question 3.** A `tuple<double,double>` stores `(10.7768,106.7009)`. Why is `tuple.getDouble(1)` not the latitude?

<details>
<summary>Suggested answer</summary>

By the lesson's schema convention, element 0 is latitude and element 1 is longitude. Tuples do not store field names; the index determines meaning.
</details>

**Question 4.** Why might a `UdtValue` created from keyspace A's metadata fail when bound to a UDT column in keyspace B?

<details>
<summary>Suggested answer</summary>

UDTs are scoped to a keyspace's schema and metadata. Types may differ in name/fields or lack the same identity even when structurally similar. You must obtain the type from the target keyspace's schema and metadata.
</details>

**Question 5.** If a Spring Data entity uses `@UserDefinedType` and `@Tuple`, does `CqlSession.execute(...)` automatically return `DeliveryOrder`?

<details>
<summary>Suggested answer</summary>

No. The driver returns `ResultSet`/`Row`. Repositories and `CassandraTemplate` use the mapping converter to build domain objects; with direct CQL driver calls, you need manual mapping or an explicit converter invocation.
</details>

**Question 6.** After adding altitude to the coordinate tuple, is simply updating the Java class to add `@Element(2)` enough?

<details>
<summary>Suggested answer</summary>

No. The CQL type and existing stored data still follow the old structure. You need an appropriate schema/migration plan, data conversion, and compatibility testing.
</details>

**Question 7.** The repository returns `Address` and `Coordinates` accurately, yet a query finding all orders for a city is very slow. Should you write another converter?

<details>
<summary>Suggested answer</summary>

That is not the root solution. Converters only change how data is represented between the driver and Java. Query performance lies in partition keys/tables/indexes and requires reviewing the query-driven data model.
</details>

## 18. Key takeaways

- **`Row` is a CQL row; `UdtValue` is a UDT value with named fields; `TupleValue` is a tuple value indexed by position.** These three objects belong to different levels.
- At the driver layer, check for **null rows, null columns, null UDT fields, and null tuple elements** at the exact right level; never treat a column omitted from `SELECT` as null.
- When writing, construct `UdtValue` from the **`UserDefinedType` of the target keyspace** and `TupleValue` from a **`TupleType` with ordered element types**, then bind them into prepared statements.
- Spring Data Cassandra uses **`@Table`/`@Column`**, **`@UserDefinedType`/`@Field`**, and **`@Tuple`/`@Element`** metadata to map into Java objects.
- `frozen<UDT>` and tuples have **whole-value rewrite** semantics; exercise caution with concurrent updates and schema evolution.
- Conversion only solves **data representation**. Partition keys, consistency levels, paging, and payload sizes determine whether the query path is correct and efficient.
- On schema changes, verify **DDL, metadata, converters, and round trips** before shipping new code to production.

### References

- [Spring Data for Apache Cassandra – Object Mapping](https://docs.spring.io/spring-data/cassandra/reference/object-mapping.html)
- [Spring Data for Apache Cassandra – CassandraTemplate](https://docs.spring.io/spring-data/cassandra/reference/cassandra/template.html)
- [Spring Data for Apache Cassandra – Repositories](https://docs.spring.io/spring-data/cassandra/reference/cassandra/repositories/repositories.html)
- [Apache Cassandra Java Driver 4.x – Core manual](https://docs.datastax.com/en/developer/java-driver/4.17/manual/core/)
- [Apache Cassandra – CQL types](https://cassandra.apache.org/doc/stable/cassandra/developing/cql/types.html)
