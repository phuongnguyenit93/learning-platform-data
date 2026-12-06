# Mapping Java Types, JDBC Types, and Database Column Types

## 1. Which Layers Does a Java Attribute Pass Through to Enter the Database?

In a Java application using Hibernate ORM, data types do not live in just one place. For example, an entity's `BigDecimal price` attribute is seen by Java as a `BigDecimal`, JDBC must transmit the value according to a corresponding data type, and PostgreSQL may store it in a `numeric(14, 2)` column. Hibernate must coordinate **three type layers**:

1. **Java type:** the type of the field/property in the entity, governing how the application manipulates the value.
2. **JDBC type:** how values are represented, bound as parameters, and read as results when communicating with the database via JDBC.
3. **Database SQL/DDL column type:** the actual type of the column in the schema, influenced by the database dialect and table definition.

```mermaid
flowchart LR
    A["Java Entity<br/>BigDecimal price"] --> B["Hibernate<br/>JavaType"]
    B --> C["Hibernate<br/>JdbcType"]
    C --> D["JDBC PreparedStatement<br/>DECIMAL / NUMERIC"]
    D --> E[("Database<br/>NUMERIC(14,2)")]
    E --> F["JDBC ResultSet"]
    F --> G["Hibernate<br/>JdbcType + JavaType"]
    G --> H["Java Entity<br/>BigDecimal price"]
```

The key point: **the Java type, JDBC type code, and SQL type name of a database are not necessarily the same**. Hibernate provides the mapping between them while relying on the dialect to interpret differences among PostgreSQL, MySQL, Oracle, SQL Server, and other database management systems.

## 2. Clearly Distinguishing Java Type, JDBC Type, and SQL Column Type

| Layer | Examples | What It Governs | Source of Truth |
|---|---|---|---|
| **Java type** | `String`, `Long`, `BigDecimal`, `LocalDate`, `UUID` | Value and behavior on the Java side; how Hibernate compares or manages values | Field/property declaration and Java type descriptor |
| **JDBC type** | `VARCHAR`, `BIGINT`, `DECIMAL`, `DATE`, `TIMESTAMP`, `OTHER` | How values are bound/extracted via JDBC; how results are retrieved | JDBC type descriptor, Hibernate configuration, and driver |
| **SQL column type** | `varchar(100)`, `bigint`, `numeric(14,2)`, `uuid`, `jsonb` | How the database stores and validates data; DDL syntax | Actual schema, dialect, migrations, and DDL declarations |

### Java Type

When declaring:

```java
@Column(name = "price", nullable = false, precision = 14, scale = 2)
private BigDecimal price;
```

Java knows `price` is a `BigDecimal`. This is an object representing decimal numbers with precision suitable for currency, prices, or calculations requiring control over fractional digits.

### JDBC Type

For the `price` field, Hibernate typically selects JDBC `NUMERIC` or `DECIMAL` depending on the mapping. On write, Hibernate coordinates with the JDBC driver to pass the value as a parameter in a SQL statement:

```sql
INSERT INTO products (price) VALUES (?);
```

The `?` placeholder is bound with the appropriate `BigDecimal` value rather than concatenating SQL strings. On read, the JDBC value is converted back into the Java type declared by the entity.

### SQL Column Type

On PostgreSQL, the column may be:

```sql
price NUMERIC(14, 2) NOT NULL
```

In this case, `precision = 14` is the maximum total number of digits and `scale = 2` is the number of digits after the decimal point. The actual definition depends on the database system. Some databases have different rounding rules, precision/scale limits, or type names.

**Important:** `@Column(precision = ..., scale = ...)` primarily describes mapping metadata and DDL; it does not replace validation at the Java layer, nor does it guarantee that the deployed schema actually matches the annotation when the schema is managed via migrations.

## 3. How Does Hibernate Select Types?

For *basic attributes*, Hibernate ORM 6.x uses these core concepts:

- **`JavaType`:** describes the Java-side data type, such as `BigDecimal` or `LocalDate`, including how to compare, hash, convert representations, and other characteristics.
- **`JdbcType`:** describes the JDBC interaction mechanism, such as the binder/extractor used to set parameters and read values.
- **`DdlType`:** represents the SQL type name or pattern used when Hibernate generates DDL for the corresponding database.
- **`BasicType`:** a basic mapping representation linking a Java type to a JDBC type along with related metadata.
- **`Dialect`:** adapts how Hibernate generates SQL/DDL and uses database-specific capabilities.

For an attribute:

```java
private LocalDate publishedOn;
```

Hibernate can infer:

```text
Java attribute:  LocalDate
Java type:       LocalDate
JDBC mapping:    DATE
PostgreSQL DDL:  date
```

When customizations are added—such as `@JdbcTypeCode(...)`, `@Convert(...)`, or `@Column(...)`—the outcome can change component by component. Therefore, you must read **the entire mapping** rather than looking solely at the Java type name.

> The descriptions and examples below target modern Hibernate ORM with the `jakarta.persistence.*` package and Hibernate ORM 6.x type APIs. Annotation names, dialect capabilities, and defaults may differ in older Hibernate versions.

## 4. Common Type Mapping Reference Table

The following pairings are **common illustrations**, not immutable rules across every dialect, version, driver, and configuration:

| Java Attribute | Common JDBC Type | Possible SQL Column Type | Notes |
|---|---|---|---|
| `String` | `VARCHAR` | `varchar(255)`, `varchar(n)` | `@Column(length = n)` affects DDL length; Unicode/collation support is determined by the DB |
| `char` / `Character` | `CHAR` | `char(1)` | Differs from `String` in length and representation |
| `int` / `Integer` | `INTEGER` | `integer` / `int` | Primitive cannot hold `null`; wrapper can hold `null` |
| `long` / `Long` | `BIGINT` | `bigint` | Commonly used for identifier keys and counters |
| `short` / `Short` | `SMALLINT` | `smallint` | Smaller range than `Integer` |
| `boolean` / `Boolean` | `BOOLEAN` or equivalent type | `boolean`, `bit`, or numeric form | Depends on database/dialect boolean support |
| `BigDecimal` | `NUMERIC` / `DECIMAL` | `numeric(p,s)`, `decimal(p,s)` | Should define precision/scale according to business requirements |
| `float` / `Float` | `FLOAT` / `REAL` | `real` / `float` | Approximate floating-point; unsuitable for money requiring decimal accuracy |
| `double` / `Double` | `DOUBLE` | `double precision` or equivalent | Has binary representation rounding error |
| `LocalDate` | `DATE` | `date` | Calendar date only, no time or time zone |
| `LocalTime` | `TIME` | `time` | Time of day only |
| `LocalDateTime` | `TIMESTAMP` | `timestamp`, `datetime` | Carries no time zone information |
| `Instant` | Timestamp mapping per Hibernate policy | `timestamp` or appropriate timezone type | Must check time configuration and dialect |
| `OffsetDateTime` | Timestamp with/without timezone per strategy | `timestamp with time zone` or equivalent | Do not assume the database preserves the original offset |
| `UUID` | `UUID`, `BINARY`, `VARCHAR`, or other type | `uuid`, `binary(16)`, `char(36)` | Depends on database capabilities and mapping overrides |
| `byte[]` | `VARBINARY` | `varbinary`, `bytea`, `blob` | Binary data; `@Lob` changes mapping intent |
| `Enum` | `TINYINT`/`SMALLINT` or string/native enum | `smallint`, `varchar`, native enum | Controlled via `@Enumerated` or custom mapping |
| `Map<String, Object>` | Specialized JSON mapping when declared | `jsonb`, `json`, or other type | JSON is not inferred merely because the Java type is `Map` |

Examples such as `varchar(255)` or `timestamp with time zone` describe **possible outcomes**, not a guarantee that Hibernate will generate that exact DDL string on every database.

## 5. Entity Example with Multiple Data Types

Suppose a sales system stores products, statuses, and a set of extended attributes. The entity below uses JPA annotations combined with a Hibernate-specific annotation for JSON mapping:

```java
package com.example.catalog;

import jakarta.persistence.Column;
import jakarta.persistence.Entity;
import jakarta.persistence.EnumType;
import jakarta.persistence.Enumerated;
import jakarta.persistence.GeneratedValue;
import jakarta.persistence.GenerationType;
import jakarta.persistence.Id;
import jakarta.persistence.Table;
import org.hibernate.annotations.JdbcTypeCode;
import org.hibernate.type.SqlTypes;

import java.math.BigDecimal;
import java.time.Instant;
import java.time.LocalDate;
import java.util.Map;
import java.util.UUID;

@Entity
@Table(name = "products")
public class Product {

    @Id
    @GeneratedValue(strategy = GenerationType.UUID)
    private UUID id;

    @Column(name = "sku", nullable = false, unique = true, length = 64)
    private String sku;

    @Column(name = "price", nullable = false, precision = 14, scale = 2)
    private BigDecimal price;

    @Column(name = "active", nullable = false)
    private boolean active;

    @Column(name = "available_on")
    private LocalDate availableOn;

    @Column(name = "created_at", nullable = false)
    private Instant createdAt;

    @Enumerated(EnumType.STRING)
    @Column(name = "status", nullable = false, length = 32)
    private ProductStatus status;

    @JdbcTypeCode(SqlTypes.JSON)
    @Column(name = "attributes")
    private Map<String, Object> attributes;

    protected Product() {
        // Constructor required by JPA/Hibernate.
    }

    // Business constructors and getters/setters omitted.
}

enum ProductStatus {
    DRAFT, ACTIVE, ARCHIVED
}
```

The example above demonstrates:

- `UUID` in Java is mapped to a SQL type matching the dialect and UUID strategy; `GenerationType.UUID` is the identifier generation option in modern Jakarta Persistence.
- `BigDecimal` explicitly specifies precision/scale so the schema reflects decimal requirements.
- `boolean` represents a required value in Java because a primitive cannot be `null`.
- `LocalDate` represents a calendar date, distinct from a specific point in time such as `Instant`.
- `@Enumerated(EnumType.STRING)` stores the enum constant name rather than its ordinal index, avoiding issues when declaration order changes.
- `@JdbcTypeCode(SqlTypes.JSON)` requests JSON mapping; how it is stored depends on the database and the JSON support library present on the classpath.

With PostgreSQL, the schema **can be designed** as follows:

```sql
CREATE TABLE products (
    id UUID PRIMARY KEY,
    sku VARCHAR(64) NOT NULL UNIQUE,
    price NUMERIC(14, 2) NOT NULL,
    active BOOLEAN NOT NULL,
    available_on DATE,
    created_at TIMESTAMP WITH TIME ZONE NOT NULL,
    status VARCHAR(32) NOT NULL,
    attributes JSONB
);
```

This DDL is **illustrative for reading the model**, not a guarantee that Hibernate will emit these exact lines. Hibernate/the dialect may choose a different timestamp type depending on time-storage configuration, may add constraints for enums, or may use other DDL details. If migration tools are used, the final schema is determined by the applied migration scripts.

## 6. What Happens When Hibernate Reads and Writes an Attribute?

Consider an entity with:

```java
@Column(name = "price", precision = 14, scale = 2)
private BigDecimal price;
```

When running:

```java
Product product = session.find(Product.class, productId);
BigDecimal currentPrice = product.getPrice();
```

Hibernate coordinates with the driver to read the `price` column from the JDBC `ResultSet`, uses the mapping to convert the data into a `BigDecimal`, and sets it on the entity.

When writing:

```java
product.setPrice(new BigDecimal("159.90"));
// The entity is managed: upon flush, Hibernate may emit the corresponding UPDATE.
```

Hibernate relies on the Java type descriptor to recognize/manipulate the value and the JDBC type descriptor to bind the parameter for the `PreparedStatement`, while the database enforces the rules of the `NUMERIC(14,2)` column. Flushing/committing belongs to persistence and transaction mechanics, not the data type itself.

### Why Use JDBC Parameters?

A parameterized query such as:

```java
List<Product> products = session.createQuery(
    "from Product p where p.price >= :minPrice",
    Product.class
).setParameter("minPrice", new BigDecimal("100.00"))
 .getResultList();
```

allows Hibernate to bind the proper data type while avoiding concatenating user-supplied values into SQL syntax. Never manually format `BigDecimal`, date/time, or UUID values into SQL strings when the API supports parameter binding.

## 7. Controlling Column Types with @Column

Jakarta Persistence's `@Column` provides column metadata, for example:

```java
@Column(name = "display_name", length = 120, nullable = false)
private String displayName;

@Column(name = "amount", precision = 19, scale = 4)
private BigDecimal amount;
```

Commonly used attributes:

| Attribute | Meaning |
|---|---|
| `name` | Physical column name or logical name depending on the naming strategy |
| `length` | Length applied to data types where length is meaningful, typically strings |
| `precision` | Total numeric precision for applicable columns |
| `scale` | Number of digits after the decimal point |
| `nullable` | Nullability information for mapping/DDL |
| `unique` | Declares uniqueness for schema generation; does not replace migration management |
| `columnDefinition` | Custom SQL type/column declaration fragment, database-dependent |

Example forcing DDL syntax:

```java
@Column(name = "attributes", columnDefinition = "jsonb")
@JdbcTypeCode(SqlTypes.JSON)
private Map<String, Object> attributes;
```

`columnDefinition = "jsonb"` is a **PostgreSQL-specific** detail and is not portable across all databases. It affects how the column is defined in DDL; `@JdbcTypeCode(SqlTypes.JSON)` specifies the JDBC mapping for JSON data. **A DDL declaration does not replace data conversion/binding configuration.**

### Annotations Do Not Automatically Alter an Existing Schema

If a migration created an `amount DECIMAL(10,2)` column and the entity changes to `@Column(precision = 19, scale = 4)`, Hibernate does not guarantee that the actual schema has changed. This depends on the schema management mode:

- `validate`: checks schema compatibility at startup within tool capabilities; does not modify tables.
- `create` / `create-drop`: recreates the schema per configuration; can cause data loss and is only suitable for controlled environments.
- `update`: attempts partial schema updates; should not be treated as a full migration solution.
- Tools like Flyway/Liquibase: explicitly manage DDL change history in deployed systems.

Even when `validate` succeeds, you still need migrations/constraints and real integration tests for critical data requirements.

## 8. @JdbcTypeCode: Intentional JDBC Type Selection

In Hibernate ORM 6.x, the `@JdbcTypeCode` annotation lets you choose the JDBC/Hibernate `SqlTypes` code that an attribute will use:

```java
import org.hibernate.annotations.JdbcTypeCode;
import org.hibernate.type.SqlTypes;

@JdbcTypeCode(SqlTypes.JSON)
private Map<String, Object> metadata;
```

`SqlTypes` includes codes matching `java.sql.Types` as well as Hibernate extension codes for specialized data types. Do not treat a `SqlTypes` code as a fixed SQL column name: for the same `SqlTypes.JSON`, dialects may decide how to create/bind JSON differently across databases.

### When to Use It?

- When a Java type allows multiple storage representations and you need to select the one matching the schema.
- When using specialized types like JSON and the dialect/driver supports them.
- When the default mapping does not match an existing schema.

### Limitations

- The database and JDBC driver must support binding and reading that data representation.
- For JSON, Hibernate may require a suitable JSON mapper library, such as Jackson or JSON-B depending on configuration and version.
- Forcing a non-default JDBC type may not be valid for the declared Java type. If the conversion is unsupported, you will need a converter or custom type mapping.
- DDL, JDBC type code, and Java data must agree. Changing only one of the three layers can cause runtime errors or schema validation failures.

## 9. AttributeConverter: Converting Business Values

Jakarta Persistence's **`AttributeConverter<X, Y>`** converts between an **application type `X`** and a **storage type `Y`** that the persistence provider can further map to JDBC.

For example, an application wants to keep an enum type in Java while storing a short status code in a `VARCHAR(1)` column:

```java
public enum ReviewState {
    NEW, APPROVED, REJECTED
}
```

```java
import jakarta.persistence.AttributeConverter;
import jakarta.persistence.Converter;

@Converter
public class ReviewStateConverter
        implements AttributeConverter<ReviewState, String> {

    @Override
    public String convertToDatabaseColumn(ReviewState value) {
        if (value == null) {
            return null;
        }
        return switch (value) {
            case NEW -> "N";
            case APPROVED -> "A";
            case REJECTED -> "R";
        };
    }

    @Override
    public ReviewState convertToEntityAttribute(String dbValue) {
        if (dbValue == null) {
            return null;
        }
        return switch (dbValue) {
            case "N" -> ReviewState.NEW;
            case "A" -> ReviewState.APPROVED;
            case "R" -> ReviewState.REJECTED;
            default -> throw new IllegalArgumentException(
                "Unsupported state: " + dbValue
            );
        };
    }
}
```

Usage in an entity:

```java
import jakarta.persistence.Column;
import jakarta.persistence.Convert;

@Convert(converter = ReviewStateConverter.class)
@Column(name = "review_state", nullable = false, length = 1)
private ReviewState reviewState;
```

Mapping flow:

```text
ReviewState.APPROVED (Java enum)
    ↓ AttributeConverter<ReviewState, String>
"A" (Java String used for JDBC mapping)
    ↓ JDBC VARCHAR
'A' (VARCHAR(1) in database)
```

Do not place `@Enumerated` on the same attribute when you have chosen a converter for the enum: these are **two different ways of representing the value**. With `autoApply = true` converters, carefully consider the auto-apply scope to avoid unintended conversions in other entities.

**Scope of a converter:** it transforms values between two Java types; `Y` still requires an appropriate JDBC mapping. A converter is not an arbitrary column DDL generator and does not replace database constraints.

## 10. Edge Cases That Easily Cause Discrepancies

### 10.1. BigDecimal, Precision, and Scale

```java
@Column(precision = 12, scale = 2)
private BigDecimal totalAmount;
```

`BigDecimal` is preferred for money and exact decimals, but you must manage:

- **Precision/scale:** for example, `9999999999.99` already uses all 12 digits when counting 10 integer digits and 2 fractional digits.
- **Rounding:** if a calculation produces extra fractional digits, apply an explicit `RoundingMode` rather than expecting the database to truncate as desired.
- **Comparison in Java:** `new BigDecimal("1.0").equals(new BigDecimal("1.00"))` returns `false` because their scales differ, whereas `compareTo(...)` indicates numerical equality. Business logic must choose the appropriate comparison method.

`float` and `double` store approximate binary numbers and must not replace `BigDecimal` for monetary totals requiring accuracy.

### 10.2. LocalDate, LocalDateTime, Instant, and OffsetDateTime

Temporal types represent distinct concepts:

| Java Type | Semantics | Example Use Case |
|---|---|---|
| `LocalDate` | Calendar date, no time or time zone | Birth date, release date |
| `LocalTime` | Time of day, no date or time zone | Recurring opening hours |
| `LocalDateTime` | Local date + time, no time zone/offset identifier | Appointments in local time when regional context already exists |
| `Instant` | An absolute point on the UTC timeline | Record creation/update time, audit |
| `OffsetDateTime` | Date/time with an offset at the represented point | Integration data carrying an offset needing explicit handling |
| `ZonedDateTime` | Date/time tied to a `ZoneId` and time zone rules | Regional scheduling, DST handling |

Do not assume the database stores a full `ZoneId` or preserves the exact offset sent by the user. Many database systems normalize temporal information when writing timezone-aware columns, and Hibernate's handling also depends on its `TimeZoneStorage`/dialect strategy.

For example:

```java
private LocalDate birthday;
private Instant createdAt;
```

`birthday` is a **calendar date** and does not need to be converted to an `Instant`. `createdAt` represents a **global point in time**, so there should be a consistent policy for storing and reading timestamps.

When integrating multiple services, explicitly specify the time zones of the application, database session, JDBC driver, and JSON serialization. For legacy stacks using `java.sql.Timestamp` or `java.util.Date`, inspect how Hibernate maps and normalizes time rather than inferring from the column type name alone.

### 10.3. Enum: Name or Ordinal?

```java
@Enumerated(EnumType.STRING)
@Column(length = 24)
private OrderStatus status;
```

With `EnumType.STRING`, the database typically stores names like `"SHIPPED"`. With `EnumType.ORDINAL`, the database stores the numeric position of the constant in the enum list. **Changing enum declaration order changes the meaning of previously stored ordinal data**, which can lead to severe yet silent bugs.

Therefore, when enum constants may evolve over time, storing the name or a stable code via a converter is generally more maintainable. Renaming a constant is also a data schema change and may require migration.

Some dialects/Hibernate versions support SQL native enums; that is a separate DDL and binding choice, so do not assume every database uses `varchar` for `EnumType.STRING`.

### 10.4. UUID

`java.util.UUID` can be stored:

- Using the database's native `UUID` type, such as in PostgreSQL.
- As 16-byte binary when the schema/driver supports it appropriately.
- As a string, typically 36 characters including hyphens.

These storage options differ in size, read/write behavior, and portability. When mapping an existing schema, verify the existing column rather than assuming all databases support native `uuid`. Also distinguish **how a UUID is generated** from **how a UUID is stored**: `@GeneratedValue(strategy = GenerationType.UUID)` relates to ID generation and does not dictate a single column syntax for all dialects.

### 10.5. JSON and Flexible Structures

```java
@JdbcTypeCode(SqlTypes.JSON)
private Map<String, Object> attributes;
```

JSON mapping is useful when certain attributes are flexible, but you still need an appropriate schema design:

- The database may use `json`, `jsonb`, or another type/representation.
- The JSON mapper and Jackson/JSON-B dependencies must be compatible with the Hibernate configuration.
- Keys and data types inside JSON are typically not validated by the database like regular relational columns.
- Querying by JSON fields, indexing JSON, and migrating between databases depend on database-specific features.
- Do not turn data that requires joins, unique constraints, or strict transactions into JSON simply because JSON mapping is convenient.

### 10.6. Long Strings, Binary Data, and LOBs

```java
@Column(length = 2000)
private String description;

@Lob
private byte[] attachment;
```

`@Lob` indicates an appropriate large object data type, typically `BLOB` for binary data or `CLOB` for character data. LOB storage and access vary across databases and drivers. **`@Lob` is not simply a "very long VARCHAR"**. For long text, evaluate a long-string mapping suited to your dialect and schema; for large files, weigh streaming, backup, storage capacity, and architecture requirements before placing them in the database.

### 10.7. Nullability and Primitive/Wrapper Types

```java
private int quantity;      // Always has a Java value, defaults to 0.
private Integer discount;  // Can be null.
```

The database can contain `NULL` for `discount` if the schema allows it. Conversely, `int` cannot represent `NULL` in Java; avoid primitives for nullable columns if business logic must distinguish "no value yet" from `0`.

`@Column(nullable = false)`, Jakarta Validation's `@NotNull`, database `NOT NULL`, and Java type nullability operate through **different enforcement mechanisms**. For data safety, they should be designed consistently and verified at both the application layer and the actual schema.

## 11. Dialect Determines Compatibility

**Hibernate Dialect** encapsulates differences across database systems: supported data types, SQL generation, pagination syntax, SQL functions, identity/sequence strategies, and schema details.

For example, the same Java model:

```java
private UUID id;
private boolean enabled;
private BigDecimal balance;
```

may produce different column types depending on the database and Hibernate version:

| Requirement | PostgreSQL | Other Databases |
|---|---|---|
| UUID | Has native `uuid` type | May need `binary(16)`, `char(36)`, or native support depending on DBMS |
| Boolean | `boolean` | May be `bit`, numeric, or a boolean type |
| Decimal | `numeric(p,s)` | `decimal(p,s)` or equivalent syntax |
| JSON | `json` / `jsonb` | May have native JSON support or an alternative representation |
| Timestamp and time zone | Specific timestamp types | Timezone support and semantics differ |

Never take a `columnDefinition` that is only valid on PostgreSQL to Oracle or SQL Server and expect Hibernate to translate that syntax automatically. Using JPA annotations does not mean every schema detail is portable.

In Hibernate 6.x, the dialect can usually be inferred automatically from JDBC metadata when the database is accessible. You can explicitly configure `hibernate.dialect` when needed, provided it matches the exact Hibernate version and running database.

## 12. Where Do Mapping Errors Commonly Appear?

### Errors at Bootstrap/Schema Validation

For example, the entity uses `UUID` while the schema has `VARCHAR(36)`, and Hibernate/the dialect infers a different JDBC type. Enabling validation mode can detect mismatches at startup:

```properties
hibernate.hbm2ddl.auto=validate
```

The error message may mention the expected column type and the type reported by the database's JDBC metadata. To troubleshoot, identify:

1. The actual Java type of the field.
2. The JDBC type Hibernate is selecting (default or overridden).
3. The actual column type in the database.
4. The dialect, driver, and Hibernate version.
5. Whether the schema needs a migration or the mapping needs adjustment for compatibility.

Do not blindly patch with `columnDefinition` when the real issue is the JDBC binder or a converter.

### Errors During Parameter Binding

A Java value without a suitable mapping, or a JDBC driver that does not support the specified type, can fail when Hibernate prepares/executes SQL. This error might surface only during inserts, updates, or filtering on that field.

### Errors When Reading Results

For instance, the database returns an invalid string for an enum converter, a number exceeds the Java type's range, or a timestamp is interpreted differently than expected. This occurs when the JDBC extractor or converter transforms database data into a Java value.

### Data Without Exceptions, Yet Semantically Wrong

This category is harder to detect:

- Monetary amounts rounded unexpectedly when column scale is too small.
- Timestamps shifted by hours due to inconsistent timezone conversions.
- Enum ordinals pointing to different states after reordering declarations.
- `NULL` values interpreted as `0` in business logic.
- Strings truncated/rejected due to column limits or collation differences.

Testing with boundary values and realistic data is usually necessary to catch these semantic errors.

## 13. Workflow for Designing Data Types for a New Attribute

Suppose you need to store an order's `subtotal`.

**Step 1 — Define the business semantics.** This is a decimal monetary amount with at most two fractional digits that requires exact calculation.

**Step 2 — Choose the Java type.** Use `BigDecimal` instead of `double`:

```java
private BigDecimal subtotal;
```

**Step 3 — Choose column constraints and JDBC mapping.** Without special requirements, Hibernate typically infers JDBC numeric/decimal. Declare precision and scale:

```java
@Column(name = "subtotal", nullable = false, precision = 18, scale = 2)
private BigDecimal subtotal;
```

**Step 4 — Manage the physical schema.** With PostgreSQL, a migration may create:

```sql
ALTER TABLE orders
    ADD COLUMN subtotal NUMERIC(18, 2) NOT NULL;
```

If the table already contains data, the migration must handle backfill/defaults appropriately before applying `NOT NULL`; the `ALTER TABLE` statement above is only an illustrative example for a table meeting that condition.

**Step 5 — Enforce validity.** Verify non-negative amounts via validation/domain logic or a database `CHECK` constraint if it is a critical invariant; `precision` and `scale` do not enforce non-negativity on their own.

**Step 6 — Verify the read/write path.** Persist, query, and read back boundary values such as `0.00` and `9999999999999999.99` against a real test database to confirm the driver, mapping, and schema interpret the values as expected.

## 14. Short Practice Exercise

Given the entity:

```java
@Entity
class Shipment {
    @Id
    private UUID id;

    private LocalDate shippedDate;

    private BigDecimal shippingFee;

    @Enumerated(EnumType.STRING)
    private ShipmentStatus status;
}
```

Design the mapping for these requirements:

1. `id` is stored as a native UUID in PostgreSQL.
2. `shippedDate` is a shipping date, not a timestamp.
3. `shippingFee` is stored accurately to two decimal places with enough capacity for large fees.
4. `status` does not change meaning merely because enum order changes.
5. The database protects critical constraints when data is written from other applications.

One reference solution:

```java
@Entity
@Table(name = "shipments")
class Shipment {
    @Id
    @Column(name = "id", nullable = false)
    private UUID id;

    @Column(name = "shipped_date")
    private LocalDate shippedDate;

    @Column(name = "shipping_fee", nullable = false,
            precision = 16, scale = 2)
    private BigDecimal shippingFee;

    @Enumerated(EnumType.STRING)
    @Column(name = "status", nullable = false, length = 24)
    private ShipmentStatus status;

    protected Shipment() {}
}
```

For PostgreSQL, the schema should have corresponding columns such as `uuid`, `date`, `numeric(16,2)`, and an enum storage approach suited to the dialect/design. To protect the validity of `shipping_fee` in the database, you can add `CHECK (shipping_fee >= 0)` in the migration.

Note: whether `shippedDate` is nullable or required depends on business logic—for example, an unshipped order does not yet have a shipped date.

## 15. Key Principles to Remember

1. **Start from data semantics.** Calendar dates, absolute instants, money, and character strings have different requirements.
2. **Distinguish the three layers.** The Java type governs entity values; the JDBC type governs JDBC communication; the SQL column type governs database storage.
3. **Understand defaults before overriding.** Hibernate has default mappings for basic types, though `@JdbcTypeCode`, converters, and custom mappings may be needed for specific schemas or specialized types.
4. **Do not confuse DDL with runtime binding.** `@Column(columnDefinition = "...")` describes column syntax; it does not ensure JDBC knows how to convert an arbitrary Java object.
5. **Pay attention to dialect and driver.** PostgreSQL `uuid/jsonb`, booleans, or time zones do not have identical equivalents across all databases.
6. **Keep mappings synchronized with migrations.** Entity annotations, JDBC types, and the physical schema must align; use schema validation and test against the target database.
7. **Test boundary data.** Decimals, enums, timestamps, and `null` values easily produce silent bugs if you only test normal data.

Understanding the path **Java type → Hibernate JavaType/JdbcType → JDBC → SQL column type** helps you read mappings faster, debug type errors at the right layer, and design safer schemas when changing databases or upgrading Hibernate ORM.

### Official Documentation for Further Reading

- [Hibernate ORM — User Guide, Basic Types](https://docs.jboss.org/hibernate/orm/current/userguide/html_single/Hibernate_User_Guide.html#basic)
- [Hibernate ORM — Type System](https://docs.jboss.org/hibernate/orm/current/userguide/html_single/Hibernate_User_Guide.html#basic-type)
- [Hibernate ORM — Javadocs: JdbcTypeCode](https://docs.jboss.org/hibernate/orm/current/javadocs/org/hibernate/annotations/JdbcTypeCode.html)
- [Hibernate ORM — Javadocs: SqlTypes](https://docs.jboss.org/hibernate/orm/current/javadocs/org/hibernate/type/SqlTypes.html)
- [Jakarta Persistence Specification](https://jakarta.ee/specifications/persistence/)
