# Evaluating Specialized Types Beyond Standard Mapping

When mapping Java entity attributes to relational databases using Jakarta Persistence (JPA), familiar types like `String`, `Integer`, `BigDecimal`, or `LocalDate` usually need little configuration. Yet real-world data also includes JSON/JSONB, SQL arrays, database-defined enum types, geospatial geometry, time ranges, IP addresses, vectors, user-defined types, or complex structured domain objects.

**The challenge is not merely getting a value saved.** A sound mapping must also ensure the value reads back accurately, can be queried and indexed as required, participates properly in dirty checking on entity updates, does not lose data during migrations, and incurs an acceptable level of database/provider coupling.

This lesson explains how to identify the boundaries of standard attribute mapping in **JPA**, choose across options from `@Embeddable` and `AttributeConverter` to Hibernate extensions or direct SQL, and evaluate the trade-offs of each choice in system design.

## 1. How Far Does "Standard Mapping" Reach?

### 1.1. Attribute Mapping Categories in JPA

JPA supports more mapping styles than just "one field = one column". Distinguish:

| Mapping Style | Used For | Examples |
|---|---|---|
| **Basic attribute** (`@Basic` or default) | Single value mapped by provider via JDBC | `String`, `int`, `BigDecimal`, `LocalDate`, `byte[]` |
| **Enum** (`@Enumerated`) | Values from a Java enum constant set | `EnumType.STRING`, `EnumType.ORDINAL` |
| **Temporal** | Java date/time values | `LocalDate`, `LocalDateTime`, `Instant`, `OffsetDateTime` per version/provider support |
| **LOB** (`@Lob`) | Large character or binary data | `String` as CLOB, `byte[]` as BLOB per mapping/provider |
| **Embeddable** (`@Embeddable`, `@Embedded`) | Value object spanning multiple columns of the parent row | `Address(street, city, zipCode)` |
| **Element collection** (`@ElementCollection`) | Collection of values or embeddables stored in an auxiliary table | Tag list, multiple addresses |
| **Relationship** | Reference to another entity | `@ManyToOne`, `@OneToMany` |
| **Attribute converter** (`@Convert`) | Converts one Java type to another basic type when reading/writing an attribute | `MoneyStatus ↔ String`, `Preferences ↔ String` |

Types such as UUIDs and modern temporal APIs have varying support across JPA generations; for instance, **Jakarta Persistence 3.1** standardized UUID support and UUID ID generation. That still **does not guarantee every database stores UUIDs using the same SQL type**.

Whenever encountering an "unusual type", separate three questions:

1. **Does JPA understand the Java type?**
2. **Does JDBC/the driver know how to transmit that value using the matching SQL type?**
3. **Does the database support the operators, indexes, and constraints needed for that type?**

Question 1 may be yes while question 2 or 3 is not met, and vice versa.

### 1.2. Five Layers to Traverse

```text
Java Attribute
     │  (Preferences, InetAddress, Geometry, List<String>...)
     ▼
JPA Metadata
     │  (@Basic, @Convert, @JdbcTypeCode, @Embedded...)
     ▼
JPA Provider / ORM Type System
     │  (Java type, mutability plan, JDBC mapping)
     ▼
JDBC Driver
     │  (PreparedStatement binding, ResultSet extraction)
     ▼
Database
        (JSONB, ARRAY, geometry, enum, range, VARCHAR...)
```

You cannot simply change `@Column(columnDefinition = "jsonb")` and expect a Java object to turn into JSONB automatically. `columnDefinition` primarily describes the column type for DDL or metadata; **it does not automatically supply serialization, JDBC binding, or SQL operators**.

Conversely, using `AttributeConverter<Preferences, String>` lets JPA convert an object into a string, yet that **does not mean** the database accepts that string as a JSONB parameter or that JPA can query nested JSON keys.

## 2. Criteria for Evaluating a "Specialized" Data Type

Before choosing a mapping approach, clarify these requirements:

| Question | Impact on Choice |
|---|---|
| Is the data structure fixed or frequently changing? | Fixed structure with clear constraints suits normalized columns/tables; flexible attributes may suit JSON. |
| Only store and read back, or filter/group/sort by nested fields? | Strong query/index requirements favor native SQL types or relational design. |
| Are unique, check, foreign key, or exclusion constraints needed? | Databases generally enforce them better on dedicated relational columns. |
| Can the value be mutated partially in memory? | Mutable objects complicate dirty checking and caching. |
| What is the size per value and row count? | Affects row width, TOAST/LOB storage, network bandwidth, and conversion cost. |
| Do we need to switch databases or providers? | Coupling to dialects and extensions must be consciously accepted. |
| Will schema updates/data migrations be needed in the future? | DDL, renaming JSON fields, or changing DB enum types can be costly. |
| Does the data need encryption or separate access control? | Requires proper security, indexing, and privilege design—not just a converter. |

A mapping decision must describe **data access behavior**. For example, "a customer's preferences are read as a whole and rarely change" differs vastly from "find 100,000 customers with `marketingOptIn` true inside JSON and sort by membership tier."

## 3. The Toolkit: From Standard JPA to Provider Extensions

| Solution | Coupling Level | Strengths | Main Limitations |
|---|---|---|---|
| Standard JPA basic mapping | Low | Simple, easy to maintain | Cannot express every specialized SQL type |
| `@Embeddable` across multiple columns | Low | Constraints, filtering, indexing per component | Requires fixed schema |
| `@ElementCollection` / child entity | Low to medium | Relational querying, clear foreign keys/indexes | Extra tables, JOINs, and collection management |
| `AttributeConverter<X,Y>` | Standard JPA | Cleanly translates a Java value to a supported basic type | Does not define specialized SQL types, operators, or JDBC bindings |
| Hibernate `@JdbcTypeCode`, `@Type`, or Type SPI | Higher | Supports JSON, SQL ARRAY, custom JDBC types... | Coupled to provider version, dialect, and driver |
| Native SQL / SQL builder | Coupled to SQL dialect | Uses database operators, indexes, and functions directly | Requires managing result mapping and portability |
| Redesign schema / specialized system | Architectural coupling | Fits querying, constraints, and data scale | Modeling changes, migrations, and operational complexity |

**No "standard" level guarantees faster performance.** The right choice depends on specific operations, data shape, and long-term requirements.

## 4. Typical Case: JSON and JSONB

### 4.1. When Does Storing JSON in a Column Make Sense?

Suppose a `customer_profiles` table has core attributes such as `id` and `email`, plus a `preferences` structure:

```json
{
  "theme": "dark",
  "notificationsEnabled": true,
  "language": "vi"
}
```

JSON fits when the preferences structure can evolve, is typically read/written as a single unit, and does not need independent relationships. If the application constantly JOINs on `language`, builds reports by `theme`, or needs unique/complex constraints, dedicated columns or relational tables are cleaner.

Distinguish:

- **String-stored JSON:** content serialized into `VARCHAR`/`TEXT`/CLOB; the database does not necessarily understand JSON structure.
- **Database JSON/JSONB types:** the database understands the structure or stores it in a specialized format, supporting dedicated operators/functions/indexes. PostgreSQL offers `json` and `jsonb` with distinct properties; other DBMSs have their own syntax and features.

### 4.2. Approach A: Using `AttributeConverter` to Store JSON as a String

This is a **relatively provider-independent JPA** example. A Java 17 record serves as a value object with stable fields:

```java
package com.example.shop.domain;

public record Preferences(
    String theme,
    boolean notificationsEnabled,
    String language
) {}
```

The converter uses Jackson to serialize/deserialize. The Jackson library must be declared in project dependencies:

```java
package com.example.shop.persistence;

import com.example.shop.domain.Preferences;
import com.fasterxml.jackson.core.JsonProcessingException;
import com.fasterxml.jackson.databind.ObjectMapper;
import jakarta.persistence.AttributeConverter;
import jakarta.persistence.Converter;
import jakarta.persistence.PersistenceException;

@Converter
public class PreferencesJsonConverter
        implements AttributeConverter<Preferences, String> {

    private static final ObjectMapper JSON = new ObjectMapper();

    @Override
    public String convertToDatabaseColumn(Preferences value) {
        if (value == null) {
            return null;
        }
        try {
            return JSON.writeValueAsString(value);
        } catch (JsonProcessingException ex) {
            throw new PersistenceException(
                "Unable to serialize Preferences to JSON", ex);
        }
    }

    @Override
    public Preferences convertToEntityAttribute(String raw) {
        if (raw == null) {
            return null;
        }
        try {
            return JSON.readValue(raw, Preferences.class);
        } catch (JsonProcessingException ex) {
            throw new PersistenceException(
                "Invalid Preferences JSON data", ex);
        }
    }
}
```

Applied to the entity:

```java
package com.example.shop.domain;

import com.example.shop.persistence.PreferencesJsonConverter;
import jakarta.persistence.Column;
import jakarta.persistence.Convert;
import jakarta.persistence.Entity;
import jakarta.persistence.GeneratedValue;
import jakarta.persistence.Id;
import jakarta.persistence.Table;

@Entity
@Table(name = "customer_profiles")
public class CustomerProfile {

    @Id
    @GeneratedValue
    private Long id;

    @Column(name = "preferences_json", length = 4000)
    @Convert(converter = PreferencesJsonConverter.class)
    private Preferences preferences;

    protected CustomerProfile() {}

    public void updatePreferences(Preferences value) {
        this.preferences = value;
    }

    public Preferences getPreferences() {
        return preferences;
    }
}
```

With this setup, the converter returns `String`, so the column is treated as a character type matching the provider's mapping. `length = 4000` is only an illustrative cap; choose actual column types/lengths according to data and database. Using CLOB/TEXT or larger sizes is a separate schema decision.

Advantages: simple to implement, centralizes conversion logic, requires no database-native JSON type.

Limitations:

1. JPA treats the attribute as **a single scalar value**; JPQL has no built-in portable syntax to query `preferences.theme`.
2. Any change to the attribute may require re-serializing/rewriting the entire JSON string, depending on dirty checking.
3. If the database needs valid-JSON constraints or JSON-path querying, a plain string approach does not provide them.
4. A converter mapping to `String` does not ensure the JDBC binder uses PostgreSQL's `jsonb` type. Pointing the same field at a `jsonb` column solely via `columnDefinition="jsonb"` can trigger parameter type errors; in that case you need JSON-aware JDBC mapping or controlled casting.

Do not enable `@Converter(autoApply = true)` for all `Preferences` if different properties of the same Java type need different SQL representations across tables.

### 4.3. Approach B: Native JSONB with Hibernate 6 and PostgreSQL

If you want the database to manage the data as a true JSON type, Hibernate 6 can use `@JdbcTypeCode(SqlTypes.JSON)`:

```java
package com.example.shop.domain;

import jakarta.persistence.Column;
import jakarta.persistence.Entity;
import jakarta.persistence.Id;
import org.hibernate.annotations.JdbcTypeCode;
import org.hibernate.type.SqlTypes;

@Entity
public class CustomerProfile {

    @Id
    private Long id;

    @JdbcTypeCode(SqlTypes.JSON)
    @Column(name = "preferences", columnDefinition = "jsonb")
    private Preferences preferences;

    protected CustomerProfile() {}

    public void replacePreferences(Preferences newPreferences) {
        this.preferences = newPreferences;
    }
}
```

This configuration has two distinct parts:

- `@JdbcTypeCode(SqlTypes.JSON)` is a **Hibernate-specific** directive telling the provider to select JSON JDBC mapping.
- `columnDefinition = "jsonb"` is **PostgreSQL-specific** DDL; other databases have different type names or handling.

The application needs a compatible Hibernate version, PostgreSQL driver, and a JSON serialization library supported by Hibernate (usually Jackson or JSON-B depending on setup). This snippet targets a specific stack, **not standard Jakarta Persistence annotations**.

PostgreSQL schema example:

```sql
CREATE TABLE customer_profiles (
    id bigint PRIMARY KEY,
    preferences jsonb NOT NULL
);
```

When querying by a key inside JSON:

```sql
SELECT id, preferences
FROM customer_profiles
WHERE preferences ->> 'theme' = 'dark';
```

This is **PostgreSQL SQL**: `->>` extracts a JSON key value as text. If this query runs frequently, consider an expression index:

```sql
CREATE INDEX ix_customer_theme
    ON customer_profiles ((preferences ->> 'theme'));
```

For JSONB containment filters, consider a GIN index depending on operators and workload:

```sql
CREATE INDEX ix_customer_preferences_gin
    ON customer_profiles USING GIN (preferences);
```

These two index types serve different query patterns. Do not create both just because the column is JSONB: indexes slow down writes and consume disk space. Verify with `EXPLAIN (ANALYZE, BUFFERS)` on representative data and volume.

### 4.4. Subtle JSON Edge Cases

**SQL `NULL` and JSON `null` differ.** In PostgreSQL, `NULL` means the column value is absent; `'null'::jsonb` is a valid JSON value. Inside a JSON object, a missing key also differs from a key with value `null`. Converters and Java models must define behavior clearly for each case.

**Ordering and formatting:** JSONB may normalize storage differently from raw input text. If preserving exact bytes, whitespace, or original key order is required, consider storage format and type carefully.

**Schema evolution:** renaming `notificationsEnabled` in a record does not automatically migrate existing stored data. Migrations, backward-compatible deserialization, or payload versioning are needed.

**Dirty checking:** with mutable objects like `Map<String, Object>` or classes with setters, nested mutations may not be detected by the provider as expected if snapshot/mutability handling is inadequate. Using immutable value objects and **replacing the whole reference** is easier to control; still verify how the provider compares values at flush time.

**Validation:** knowing a string or structure is valid JSON does not mean the database knows business rules. Validate input values before persisting, e.g., ensuring `theme` is in an allowed list. If invariants must hold even when external SQL writes to the table, add database constraints or controls.

## 5. SQL `ARRAY` and Value Collections

### 5.1. Database Arrays Are Not Java Collections

An entity with `Set<String> tags` or `List<Integer> scores` is not automatically mapped by standard JPA to a SQL `ARRAY` column. Databases like PostgreSQL support `text[]` and `integer[]`; JDBC has its own API (`java.sql.Array`) for sending/receiving arrays, and Hibernate may offer support depending on version/dialect.

Specialized column example:

```sql
CREATE TABLE products (
    id bigint PRIMARY KEY,
    tags text[] NOT NULL
);
```

PostgreSQL offers array operators such as containment checks and supports GIN indexes. However, moving this to another database does not preserve the same syntax or array capabilities.

### 5.2. Standard JPA Approach: `@ElementCollection`

If tags are elements needing search, constraints, or independent updates, store them in a collection table:

```java
@Entity
@Table(name = "products")
public class Product {

    @Id
    private Long id;

    @ElementCollection
    @CollectionTable(
        name = "product_tags",
        joinColumns = @JoinColumn(name = "product_id")
    )
    @Column(name = "tag", nullable = false)
    private Set<String> tags = new HashSet<>();
}
```

Logical schema:

```text
products               product_tags
--------               ---------------------
id (PK)   ---------->  product_id (FK)
name                    tag
                        (product_id, tag) UNIQUE, if needed
```

The advantage is standard relational SQL—easy to index per tag, enforce uniqueness, and query with JOINs. The trade-off is an extra table and potentially more queries/batch/collection updates.

If tags actually have their own identity, metadata, and lifecycle, a `Tag` entity with `@ManyToMany` or an association entity may be more suitable than `@ElementCollection`.

### 5.3. Choosing `ARRAY`, JSON Array, or Auxiliary Table?

| Characteristic | SQL ARRAY | JSON Array | Auxiliary Table |
|---|---|---|---|
| Data | Homogeneous type, tightly bound to parent row | Flexible, can nest objects | Clear relational structure |
| JPA portability | Depends on dialect/type support | Native types also depend on dialect | Better with standard mappings |
| Querying individual elements | DB-specific operators | DB-specific JSON paths/operators | Standard SQL JOIN/WHERE |
| Uniqueness/FK per element | Harder | Harder | Straightforward |
| Updating individual elements | May require rewriting whole array/custom SQL | May need vendor-specific JSON update | Row-level UPDATE/INSERT/DELETE |
| Best suited for | Small value sets accessed with parent row | Flexible payloads | Relationships needing frequent search/constraints |

A byte array (`byte[]`) for binary payloads is **not synonymous** with a SQL `ARRAY` of business values. They are two completely different mapping concepts.

## 6. Enums: Java Enum Names vs. Native `ENUM` Types

### 6.1. `@Enumerated` Is a Standard JPA Feature

```java
public enum ShipmentStatus {
    NEW, PACKED, SHIPPED, CANCELLED
}

@Entity
public class Shipment {
    @Id
    private Long id;

    @Enumerated(EnumType.STRING)
    @Column(name = "status", nullable = false)
    private ShipmentStatus status;
}
```

Using `EnumType.STRING` to store constant names avoids Java enum reordering corrupting data meanings as `ORDINAL` does. Still, renaming `PACKED` to `READY` can break loading of legacy rows unless migrated accordingly.

In general, JPA uses a character type or suitable type chosen by provider/dialect. `@Enumerated(EnumType.STRING)` **is not a guarantee** that the SQL column is a PostgreSQL native `ENUM`.

### 6.2. PostgreSQL Native `ENUM` Requires Separate Evaluation

Example:

```sql
CREATE TYPE shipment_state AS ENUM (
    'NEW', 'PACKED', 'SHIPPED', 'CANCELLED'
);

CREATE TABLE shipments (
    id bigint PRIMARY KEY,
    status shipment_state NOT NULL
);
```

A database enum type enforces allowed values and has its own comparison behavior, yet the application must bind SQL parameters with the matching type. In some setups, passing a `VARCHAR` parameter to a native enum column causes type mismatch errors; an appropriate mapping/dialect is required, such as Hibernate's native enum support or controlled SQL casting.

Plan carefully for **adding, renaming, and retiring enum values** across deployments. Database migrations and application releases must remain compatible during rolling upgrades. If the value set changes frequently or carries extra metadata, a lookup table with a foreign key may fit better than a native `ENUM`.

### 6.3. Some Enums Need Converters, Though Not Always

If the database already stores codes `"N"`, `"P"`, `"S"`, you can build a `ShipmentStatus ↔ String` converter for legacy compatibility. However, combining `@Enumerated` and `AttributeConverter` on the same attribute is not standardized by JPA; pick one explicit mapping strategy.

When using an enum converter, handle unrecognized values and migrations explicitly; do not silently return a default that masks invalid data.

## 7. UUIDs, Temporal Types, Money, and "Supported Yet Semantically Incomplete" Types

Having a standard JPA mapping for a Java type does not mean **domain semantics** are automatically solved.

### 7.1. UUID

In Jakarta Persistence 3.1, UUID is supported as an identifier type along with `GenerationType.UUID`:

```java
@Entity
public class Invoice {

    @Id
    @GeneratedValue(strategy = GenerationType.UUID)
    private UUID id;
}
```

Databases may store it as a `uuid` type (such as PostgreSQL), characters, or binary depending on provider/dialect. Evaluate:

- Index and write performance when IDs are randomly generated.
- UUID format compatibility between application and database.
- Requirements for passing IDs via APIs or across services.
- ID generation strategy when importing data from external systems.

Avoid hard-coding `columnDefinition="uuid"` if the project must run on databases lacking that type.

### 7.2. Instant, Offset, Timezone, and Durations

Types like `Instant`, `LocalDateTime`, and `OffsetDateTime` carry distinct meanings:

| Java Type | Domain Semantics | Storage Question |
|---|---|---|
| `LocalDate` | Calendar date without timezone | Does the database preserve the exact date? |
| `LocalTime` / `LocalDateTime` | Local date/time, no offset | If events occur across time zones, where does the timezone come from? |
| `Instant` | A point on the UTC timeline | Does the SQL column/provider preserve the needed precision? |
| `OffsetDateTime` | Instant with offset | Does the database preserve the original offset or only the instant? |
| `ZonedDateTime` | Instant with timezone region | Can the database store zone IDs like `Asia/Ho_Chi_Minh`? |

For example, PostgreSQL `timestamp with time zone` represents an instant and **does not retain the entered timezone region name**. If a scheduled meeting must preserve the booker's time zone for future DST rules, a separate `zone_id` column may be needed rather than just a timestamp.

`Duration` and `Period` also differ: exact elapsed time vs. calendar spans such as "one month". SQL `INTERVAL` types and provider mappings may not preserve all interpretations. For business deadlines, schema choices should reflect whether "90 days" or "3 calendar months" is meant.

### 7.3. Money and Multi-Part Values

`BigDecimal` is commonly used for monetary quantities, yet `"100.00"` does not specify currency in multi-currency systems. Rather than serializing a `Money` object into an ambiguous string like `"USD:100.00"`, use an embeddable across two columns:

```java
@Embeddable
public class Money {

    @Column(name = "amount", precision = 19, scale = 4)
    private BigDecimal amount;

    @Column(name = "currency", length = 3)
    private String currency;

    protected Money() {}

    public Money(BigDecimal amount, String currency) {
        this.amount = Objects.requireNonNull(amount);
        this.currency = Objects.requireNonNull(currency);
    }
}

@Entity
public class Payment {

    @Id
    private Long id;

    @Embedded
    private Money total;
}
```

This enables querying, indexing, and constraining by both currency and amount. Add business rounding rules, exchange rates, and decimal places per currency; column `precision`/`scale` does not enforce all financial rules automatically.

## 8. Geospatial Types: Geometry/Geography

A delivery app wants to store service zones as polygons and find stores within customer coverage. With PostgreSQL + PostGIS, the schema can use:

```sql
CREATE EXTENSION IF NOT EXISTS postgis;

CREATE TABLE delivery_zones (
    id bigint PRIMARY KEY,
    boundary geometry(Polygon, 4326) NOT NULL
);

CREATE INDEX ix_delivery_zones_boundary
    ON delivery_zones USING GIST (boundary);
```

`geometry(Polygon, 4326)` is a PostGIS-specific type; `4326` specifies a common coordinate reference system. Enabling extensions may require administrator/database owner privileges.

At the Java layer, you can use JTS geometry types and integrate **Hibernate Spatial** compatible with your Hibernate version. This is not part of provider-independent standard JPA mapping.

Spatial SQL example:

```sql
SELECT id
FROM delivery_zones
WHERE ST_Contains(
    boundary,
    ST_SetSRID(ST_MakePoint(:longitude, :latitude), 4326)
);
```

Understand coordinates and coordinate systems: `ST_MakePoint(x, y)` takes **longitude first, latitude second**. Distance measurements in meters may require `geography`, coordinate projection transforms, or appropriate formulas; never treat one degree of latitude/longitude as one meter.

How to evaluate:

- Only storing coordinate pairs? Two `latitude`/`longitude` columns with constraints may suffice.
- Need `contains`, `intersects`, distances, complex polygons, and spatial indexes? Native spatial types fit better.
- Must run across multiple databases? Plan GIS/ORM tooling and per-database SQL upfront; do not expect standard JPQL to express every spatial operator.

## 9. Ranges, IP Addresses, Vectors, and User-Defined Database Types

### 9.1. Time Ranges

PostgreSQL provides range types like `tsrange` and `tstzrange` plus the overlap operator `&&`. For room reservations:

```sql
CREATE TABLE reservations (
    id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    room_id bigint NOT NULL,
    slot tstzrange NOT NULL
);

CREATE INDEX ix_reservations_slot
    ON reservations USING GIST (slot);
```

The `slot` column represents a time interval with lower/upper bound semantics, not merely a string holding two timestamps. To prevent overlapping reservations for the same room, PostgreSQL even supports exclusion constraints with GiST and an extension:

```sql
CREATE EXTENSION IF NOT EXISTS btree_gist;

ALTER TABLE reservations
ADD CONSTRAINT no_overlapping_reservations
EXCLUDE USING gist (
    room_id WITH =,
    slot WITH &&
);
```

Representing `TimeRange(start, end)` via `@Embeddable` over two JPA columns is more portable, yet lacks built-in range operators and strong overlap exclusion constraints like the above. **Data type suitability is tied directly to business constraints.**

### 9.2. IP Addresses and Network Types

PostgreSQL offers `inet` and `cidr`, supporting specialized network syntax and comparisons. A Java `InetAddress` field is not guaranteed to be mapped to `inet` automatically by standard JPA/JDBC.

Options:

- Store normalized strings if only simple display/lookup is needed.
- Use provider type mappings or JDBC extensions if subnet operations are required.
- Use native columns/types and native SQL for large-scale IP range queries.

Converting to `String` will not turn a JPQL condition into a specialized PostgreSQL network check operator.

### 9.3. Vectors and Full-Text

Some databases offer extensions for vector embeddings or full-text indexing, such as pgvector's `vector` or PostgreSQL's `tsvector`. These types usually have specialized distance/search operators and indexing strategies. When a use case depends on those operators, using native SQL or dedicated library APIs makes more sense than forcing everything through `AttributeConverter`.

### 9.4. Domain Types and Custom Constrained Structures

SQL domains or user-defined types can enforce domain semantics at the database layer. JPA still needs compatible metadata/JDBC binders. If only storing/reading a single value convertible to a basic type, a converter may suffice; if operators, composite structures, or native parameter types are required, use provider extensions or specialized SQL access.

## 10. Real Limitations of `AttributeConverter`

### 10.1. A Converter Handles Only One Attribute

Standard interface:

```java
public interface AttributeConverter<X, Y> {

    Y convertToDatabaseColumn(X attribute);

    X convertToEntityAttribute(Y dbData);
}
```

`X` is the Java type used in the entity, and `Y` is a target type that JPA/JDBC maps as an appropriate basic type. A converter is **not** an arbitrary mapper between an object and an entire object graph, multiple columns, or full SQL expressions.

Things a converter **does not automatically do**:

1. Produce two columns `amount` and `currency` from one `Money` property; use `@Embeddable` when multiple columns are needed.
2. Configure specialized SQL ARRAY/JSONB binders just because it returns `String` or `byte[]`.
3. Add SQL operators like `@>`, `&&`, or `ST_Contains` to JPQL.
4. Create indexes, CHECK constraints, triggers, or data migrations.
5. Define complete dirty-checking/mutability semantics for complex types across every provider.

In JPA, converters are not standardly applied to attributes with mappings such as `@Id`, `@Version`, relationships, `@Enumerated`, or `@Temporal`; check specification/provider requirements before forcing a converter into those cases.

### 10.2. Serialization Overhead

Serializing JSON, XML, or binary formats introduces:

- CPU cost on reads and writes.
- Network payload overhead.
- Risk of legacy stored data becoming incompatible with updated classes.
- Cost of deserializing the entire object when only one field is needed.
- Data loss risks if a converter swallows errors and substitutes default values.

If a converter cannot parse a payload, **throw a clear error** and handle migration rather than silently returning an empty object. With untrusted data, avoid polymorphic deserialization that allows arbitrary class instantiation; use controlled structures and output types.

## 11. Hibernate's Custom Type System: When Is It Needed?

When `AttributeConverter` falls short, Hibernate provides extensions to control how Java values are compared, snapshotted, bound to JDBC, and extracted from `ResultSet`.

Key concepts:

| Hibernate Concept | Primary Responsibility |
|---|---|
| `JavaType` | How a Java type is understood, equality/hash, unwrap/wrap, and value semantics |
| `JdbcType` | How JDBC values are bound/extracted with corresponding SQL types |
| `BasicType` | Pairs a Java type and a JDBC type |
| `MutabilityPlan` | How mutable object state is snapshotted/copied, helpful for dirty checking/cache |
| `@JdbcTypeCode` | Specifies the JDBC type code for an attribute in supported Hibernate versions |
| `UserType` / custom type | Deeper customization mechanism, coupled to Hibernate SPI/version |

API names and registration differ across Hibernate versions. Do not copy Hibernate 5 custom type code into Hibernate 6 expecting it to work unchanged.

### 11.1. Dirty-Checking Example Problem

Suppose an entity holds:

```java
@JdbcTypeCode(SqlTypes.JSON)
private Map<String, Object> preferences;
```

After loading:

```java
profile.getPreferences().put("theme", "light");
```

This is an **in-place mutation of an existing object**, not assigning a new reference. The provider needs a way to detect that before and after states differ, typically through snapshots, equality, and mutability logic. If the mapping or custom type does not define this properly, updates may be skipped or rewritten unnecessarily.

An easier-to-control alternative is an immutable value object:

```java
public record Preferences(String theme, boolean notificationsEnabled) {}

profile.setPreferences(new Preferences("light", true));
```

Even then, understand how the provider detects changes under the active mapping and verify actual read/write behavior.

### 11.2. When to Choose Custom Types?

Invest in custom types only when **multiple entities share the same specialized SQL type** or built-in extensions fail to preserve correct semantics. If only a single report uses a special PostgreSQL operator, native SQL encapsulated in a repository can be cheaper and clearer than building a system-wide Type SPI.

When a custom type becomes an internal library, maintain compatibility across Hibernate, JDBC driver, and database versions; explicitly define null handling, equality, mutability, binary/text representations, and serialization behavior.

## 12. Evaluating Performance and Queryability

### 12.1. Do Not Guess from Column Types Alone

An indexed JSONB column does not guarantee every JSON filter is fast. Indexes only help when operators, access paths, data distribution, and selectivity match. A `TEXT` column can be fast for primary-key lookups yet perform poorly when filtering millions of rows on a nested payload field.

Observe:

- **Query count**: does the ORM emit extra SELECTs when accessing associations?
- **Execution plan**: does the database use indexes, sequential scans, sorts, or hash joins?
- **Rows read vs. rows returned**: filtering in SQL or loading into Java to filter?
- **Serialization cost**: how much payload is parsed/serialized?
- **Write amplification**: does editing one JSON/array element rewrite the entire value?
- **Index maintenance**: do excessive indexes slow down inserts/updates?
- **Memory and cache**: do large objects bloat the persistence context and second-level cache?

For example, if a screen only needs customer name and status, avoid loading entities with large JSON payloads. Use DTO projections to reduce data transfer and deserialization work.

### 12.2. Schema and Migration Considerations

When migrating a JSON-storing `VARCHAR` column to `jsonb`, you may need to:

1. Verify all existing rows contain valid JSON.
2. Clean up malformed data, null semantics, and default values.
3. Add a new column or convert types via controlled migrations.
4. Create new indexes suited to query patterns.
5. Deploy application versions compatible with both old/new schemas during rolling upgrades.
6. Measure table lock duration, update cost, and rollback plans.

For native enums or spatial types, migrations also involve extensions, database privileges, type changes, and provider settings. Never let Hibernate run `create-drop` on environments holding real data.

## 13. Criteria for Evaluating Portability

A system "using JPA" does not mean all of its mappings and queries are equally portable. Evaluate by layer:

| Layer | Typical Portability |
|---|---|
| Java entities and core JPA API | Relatively high across compliant providers |
| `@Embeddable` / `@ElementCollection` | Relatively high, though DDL, naming, and SQL generation differ |
| `AttributeConverter` to basic types | Quite high when targeting common JDBC types |
| `columnDefinition="jsonb"`, `geometry`, `tstzrange` | Database-dependent |
| Hibernate `@JdbcTypeCode` and custom Types | Provider/version/dialect-dependent |
| Native SQL with `->>`, `&&`, `ST_Contains` | Database/extension-dependent |
| GIN/GiST indexes, exclusion constraints | DBMS-dependent, must manage separate migrations |

Therefore, a requirement to "support switching databases" must be concrete: actually switching PostgreSQL to MySQL, or simply running multiple environments all on PostgreSQL? If cross-database portability is mandatory, test on both engines early; avoid choosing native extensions merely for convenience during prototyping.

## 14. Decision-Making Example in an E-Commerce Application

An e-commerce system has four new attributes:

1. `Customer.preferences`: theme, language, notification settings; changes rarely, usually read as a whole.
2. `Product.tags`: needs tag search, uniqueness per product, occasional additions/removals.
3. `DeliveryZone.boundary`: needs geospatial lookup for stores serving a customer location.
4. `Shipment.status`: a few statuses with a stable lifecycle, must ensure valid data.

### 14.1. Grounded Initial Choices

| Attribute | Initial Approach | Rationale |
|---|---|---|
| `preferences` | `@Convert` to string if only storing/reading; native JSONB if key queries/indexes matter | Avoids unnecessary DB coupling; upgrade support when use cases genuinely require it |
| `tags` | `@ElementCollection` or `Tag` entity | Clear JOINs, indexes, and per-tag constraints |
| `boundary` | PostGIS geometry and Hibernate Spatial/native SQL | Requires spatial operators and GiST indexing |
| `status` | `@Enumerated(EnumType.STRING)` or schema-aligned code converter | Readable, manageable migrations on status renames |

**Avoid rushing to apply one solution to every specialized field.** A single JSON converter does not fit geographic zones needing spatial operators; a SQL `ARRAY` does not cleanly replace tag associations if foreign keys and tag metadata are required.

### 14.2. When Design Evolves with Requirements

Months later, the product needs to search customers by `preferences.language` thousands of times per minute. An expression index, generated column, or promotion to a standalone relational column may be needed depending on database capabilities. Thus, initial designs should anticipate **promoting an important field out of JSON into its own column**.

If the business changes service zones to complex polygons with holes and frequent distance queries, spatial indexing and SRIDs outweigh keeping Java code free of extra annotations.

If shipment statuses are added/edited frequently and require translations, transition permissions, and display ordering, a `shipment_statuses` table may fit better than both Java enums and native database enums.

## 15. Common Misconceptions

| Misconception | Accurate Understanding |
|---|---|
| "JPA cannot map JSON" | Standard JPA has converters to store JSON as strings; native JSON types/queries usually need provider/dialect extensions. |
| "Just `columnDefinition` gives the right JDBC binding" | DDL type and parameter binding/extraction are two separate responsibilities. |
| "`@Convert` lets JPQL query nested object fields" | Converters transform values; they do not add JSON path/operators to JPQL. |
| "`@Enumerated(STRING)` means a native enum in the database" | It describes enum representation; SQL types and binders depend on mapping/provider. |
| "Mapping to JSONB means every UPDATE patches only the changed key" | The ORM may rewrite the whole column; inspect generated SQL and use partial update syntax if mandatory. |
| "`List<String>` automatically becomes `text[]` because Java has List" | Java collections and SQL ARRAYs do not follow the same JPA mapping spec. |
| "JSONB should be used for all flexible data" | Querying, constraints, updates, schema evolution, and indexing often make normalized relational tables a better fit. |
| "Native SQL breaks ORM architecture" | Direct SQL on specialized query paths is a practical choice when cleanly encapsulated. |
| "With a type extension, dirty checking automatically works" | Mutable objects, snapshots, and equality must still align properly. |
| "If it works on Provider A, Provider B will definitely work" | Hibernate extensions, JDBC drivers, and dialects can differ substantially. |

## 16. Recommended Practice Exercises

### Exercise 1: Compare Two Ways to Store `Preferences`

Create a `CustomerProfile` entity and try two independent approaches:

- `PreferencesJsonConverter` to `VARCHAR` or `TEXT`.
- Hibernate 6 `@JdbcTypeCode(SqlTypes.JSON)` with a PostgreSQL `jsonb` column.

Save the same data, read it back, change `theme`, and inspect the emitted SQL. Try filtering by `theme` in the database and compare indexing options. Do not stack both annotations onto one field "just to be safe"; pick one clean setup for each test.

### Exercise 2: Evolving JSON Structure

Save a legacy payload containing the key `notificationsEnabled`. Then rename the DTO field to `allowNotifications` and observe how the converter reads old records. Establish a clear backward-compatibility or migration policy.

### Exercise 3: Compare `ARRAY` with an Auxiliary Table

Design a `products` table holding a tags array in PostgreSQL and design a `product_tags` table. For each approach:

1. Find all products with tag `"java"`.
2. Prevent duplicate tags on one product.
3. Count products per tag.
4. Add/remove one tag without touching unrelated tags.
5. Estimate difficulty if switching to another database.

### Exercise 4: Choose Time Types Matching Business Rules

A booking system lets users pick "9 AM in Ho Chi Minh City" and "9 AM in Berlin". Determine which field must use `Instant`, which must keep `ZoneId`, and what goes wrong if only `LocalDateTime` is saved.

### Exercise 5: Evaluate Spatial Limits

Design delivery zones as simple radii and as polygons with holes. Explain why a `latitude/longitude` pair suffices for point locations, whereas polygons and `ST_Contains` queries require a different data model and index.

## 17. Final Selection Principles

When facing an attribute with a specialized data type, follow this order:

1. **Clarify semantics and access needs.** Store/read as an opaque blob, or query, index, and constrain individual components?
2. **Prefer simple, standard mappings when sufficient.** Basic columns, `@Embeddable`, auxiliary tables, or `AttributeConverter` are usually easiest to maintain.
3. **Choose native SQL types when the database delivers real value.** JSONB, ARRAY, geometry, ranges, vectors... shine when paired with specialized operators/indexes/constraints.
4. **Connect all of Java–ORM–JDBC–SQL cleanly.** DDL annotations do not replace serialization and JDBC binders; converters do not replace dialect extensions.
5. **Evaluate the full data lifecycle.** Nulls, mutability, dirty checking, read/write round-trips, migrations, and provider upgrades all matter.
6. **Measure against real use cases.** Query counts, execution plans, serialization, storage size, and latency matter more than assuming "native types are always faster."
7. **Document technology coupling clearly.** When using Hibernate extensions or PostgreSQL operators, keep that boundary intentional and documented at the repository/mapping layer.

**Conclusion:** The boundary of standard JPA mapping is not where the ORM "stops working", but where you must make an explicit choice between **the simplicity and portability of the Java–relational model** and **the power of database-native specialized types**. Good design picks tools based on access patterns, preserves accurate data semantics, and accepts only controlled dependencies that performance or business rules truly justify.
