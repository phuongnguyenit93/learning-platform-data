# Mapping Numeric, Boolean, Text, and Binary Data Types

## Learning Objectives

In **Spring Data Cassandra**, a Java entity is mapped to columns of an **Apache Cassandra** table through metadata and data conversion mechanisms. Choosing the wrong type can cause numeric overflow, loss of precision, garbled text, or failure to decode binary payloads. This happens even when the CQL query specifies the correct partition key.

After completing this lesson in the **Data Types** chapter of the `SPRING_DATA_CASSANDRA` module, you will be able to:

- Map numeric types `tinyint`, `smallint`, `int`, `bigint`, `varint`, `float`, `double`, and `decimal` to common Java types.
- Choose the appropriate type for counters, monetary prices, measured quantities, and values that may exceed fixed integer limits.
- Distinguish `boolean` from numeric or text "yes/no" representations; handle the difference between `Boolean` and `boolean` in Java.
- Understand `ascii`, `text`, and `varchar` and how they map to `String` without losing Vietnamese/Unicode data.
- Understand `blob`, `ByteBuffer`, hex literal syntax in CQL, and safe byte handling.
- Build properly typed entities, repositories, and prepared CQL statements while evaluating their impact on partitions, paging, and performance.

## 1. How Are CQL Types Mapped to Java?

A Cassandra column has a **CQL type** defined in the schema. The Java Driver knows how to encode and decode standard CQL types to and from their corresponding Java types. Spring Data Cassandra uses mapping mechanisms to transfer data between CQL rows and entity properties.

```mermaid
flowchart LR
    A["Java Entity"] --> B["Spring Data mapping / converter"]
    B --> C["Bound values for CQL"]
    C --> D["CqlSession / Java Driver"]
    D --> E["Apache Cassandra Table"]
    E --> D
    D --> F["CQL Row / values"]
    F --> B
    B --> A
```

Two layers of responsibility must be distinguished:

1. **Schema and Java Driver:** what type the column has; which Java types are supported by codecs; how values are transmitted to Cassandra over the protocol.
2. **Spring Data mapping:** which Java property corresponds to which column; how entities are instantiated from read results; whether any custom conversions are involved.

`CassandraMappingContext` manages entity metadata (table name, column names, primary key). `MappingCassandraConverter` handles converting between entities and Cassandra data representations. Repositories and `CassandraTemplate` rely on these components, but **they cannot automatically turn an incompatible CQL type into a valid one**.

For example, if a column is `int` and the program attempts to write a number exceeding the 32-bit integer range, adding `@Column` will not lift that limit. You must reselect the column type, Java type, or data model.

## 2. Basic Type Reference Table

The following table describes common mappings in Java Driver 4.x and compatible versions of Spring Data Cassandra. Java **wrapper/reference** types are preferred when a column value may be missing.

| CQL Type | Common Java Type | Meaning and Notes |
| --- | --- | --- |
| `tinyint` | `Byte` / `byte` | 8-bit signed integer; from −128 to 127. |
| `smallint` | `Short` / `short` | 16-bit signed integer; from −32,768 to 32,767. |
| `int` | `Integer` / `int` | 32-bit signed integer; suitable for moderate quantities. |
| `bigint` | `Long` / `long` | 64-bit signed integer; suitable for large yet bounded counters/sequences. |
| `varint` | `BigInteger` | Arbitrary-precision integer within practical resource limits. |
| `float` | `Float` / `float` | 32-bit IEEE 754 floating point; has representation error. |
| `double` | `Double` / `double` | 64-bit IEEE 754 floating point; higher precision than `float` but still has rounding error. |
| `decimal` | `BigDecimal` | Arbitrary-precision decimal; suitable for values requiring exact decimal arithmetic. |
| `boolean` | `Boolean` / `boolean` | Two logical values `true` and `false`; consider how missing states are represented. |
| `ascii` | `String` | Text restricted to ASCII characters. |
| `text` | `String` | UTF-8 encoded Unicode text. |
| `varchar` | `String` | In Cassandra, equivalent to `text`. |
| `blob` | `ByteBuffer` | Sequence of bytes; `byte[]` can be used with appropriate handling/conversion. |
| `counter` | `Long` / `long` on read | **Special type**, incremented/decremented via counter operations; do not use like a regular `bigint`. |

This is a table of **common mappings**, not a guarantee that every Spring Data version will automatically convert every equivalent Java variant. When using custom types or `byte[]` in an entity, verify the codecs, conversions, and round-trip read/write behavior of your running version.

### Distinguishing Storage Size from Representation Size

- `tinyint`, `smallint`, `int`, and `bigint` are integers with fixed range limits.
- `varint` and `decimal` use variable-length/precision representations, which are useful for large values but may increase storage and processing overhead.
- `float` and `double` are **binary floating-point numbers**, not exact decimal numbers.
- `blob` stores **raw bytes**, with no inherent concept of text, image, PDF, or JSON; the application must understand the payload format.

A `null` value is distinct from `0`, `false`, an empty string, and an empty blob. For regular data columns, Cassandra should not be relied upon to assign default values automatically to omitted fields; the application must define the semantics of missing data.

## 3. Mapping Integer Types

### 3.1. Choose by Value Range, Not Just Today's Size

Consider the following scenarios:

| Data | Type to Consider | Why |
| --- | --- | --- |
| Integer rating scale 0–5 | `tinyint` / `Byte` | Small range with clear bounds. |
| Quantity of items in a package under 30,000 | `smallint` / `Short` | Can be appropriate if the upper bound is verified. |
| Inventory quantity for a SKU | `int` / `Integer` or `bigint` / `Long` | Depends on maximum expected growth and business operations. |
| Total units sold over many years | `bigint` / `Long` | Avoids `int` overflow as data grows over time. |
| Numeric codes/sequences beyond 64-bit range | `varint` / `BigInteger` | When very large integers are truly needed; do not arbitrarily substitute for UUID/string identifiers. |

Exact bounds:

```text
tinyint   -> -128 .. 127
smallint  -> -32,768 .. 32,767
int       -> -2,147,483,648 .. 2,147,483,647
bigint    -> -9,223,372,036,854,775,808 .. 9,223,372,036,854,775,807
varint    -> arbitrary-size integer, practically constrained by memory, protocol, and resources
```

When an `int` column already stores data and business values may exceed its limit, **you cannot simply change `Integer` to `Long` in the entity and assume the stored data has become `bigint`**. The CQL schema and read/write code must be migrated together through an appropriate migration process.

### 3.2. Do Not Confuse `bigint` with `varint`

Both types support integers, however:

- `bigint` is a 64-bit integer, mapping naturally to `Long`.
- `varint` supports values beyond the 64-bit range, mapping to `BigInteger`.

Java example:

```java
import java.math.BigInteger;

Long unitsSold = 15_000_000_000L;
BigInteger externalSequence =
        new BigInteger("123456789012345678901234567890");
```

Do not use `long` for `varint` values larger than `Long.MAX_VALUE`, or call `BigInteger.longValue()` without range checks: the conversion can silently truncate the value. If you genuinely need to convert back to `long`, `longValueExact()` detects out-of-range numbers by throwing an exception.

### 3.3. `counter` Is a Numeric Type with Special Write Rules

The `counter` type in Cassandra is not a normal `bigint`. It is used for incrementing and decrementing counters:

```sql
CREATE TABLE page_views_counter (
    page_id uuid PRIMARY KEY,
    view_count counter
);

UPDATE page_views_counter
SET view_count = view_count + 1
WHERE page_id = 11111111-1111-4111-8111-111111111111;

SELECT view_count
FROM page_views_counter
WHERE page_id = 11111111-1111-4111-8111-111111111111;
```

Notes:

- Do not write a `counter` column with `INSERT ... VALUES (..., 100)` like a regular number.
- Do not mix counter columns with non-counter regular columns in the same counter table.
- Incrementing/decrementing a counter is **not a safely repeatable operation** on client timeout: resending `+1` can add another increment. Do not use the same retry strategy as an idempotent assignment.
- If the business requires absolute accuracy for billing or inventory, a single Cassandra counter alone is not sufficient to enforce all business invariants.

In Spring Data Cassandra, avoid calling `save()` on an entity containing a counter expecting it to behave like a regular `Long` update. Counter operations require statements or APIs that properly support counter semantics.

## 4. Floating-Point and Decimal Numbers: `float`, `double`, and `decimal`

### 4.1. Floating Point Does Not Guarantee Exact Representation of Every Decimal

Java `Float` and `Double` use binary floating-point representation. They are well suited for sensors, measurements, approximate coefficients, and calculations where minor rounding error is acceptable.

```java
double measured = 0.1 + 0.2;
System.out.println(measured); // Typically prints: 0.30000000000000004
```

If `measured` is written to a `double` column, Cassandra stores the exact floating-point value computed by the program and **does not automatically round it to an exact decimal 0.3**.

Comparison:

| Need | Consider | Avoid |
| --- | --- | --- |
| Sensor temperature, approximate ratios | `double` / `Double` | Expecting exact decimal comparisons with zero rounding error. |
| Computed scores where 32-bit precision suffices | `float` / `Float` | Using it for money just to save a few bytes. |
| Unit price, monetary amounts, values needing financial rounding rules | `decimal` / `BigDecimal` | Direct `double` addition/subtraction for money. |
| Money in a fixed smallest unit | `bigint` / `Long` | Ignoring currency/scale or overflow risks. |

### 4.2. `decimal` and `BigDecimal`

With a CQL column:

```sql
-- A column declared in CREATE TABLE:
unit_price decimal
```

Java:

```java
import java.math.BigDecimal;
import java.math.RoundingMode;

BigDecimal unitPrice = new BigDecimal("149.90");
BigDecimal vatRate = new BigDecimal("0.08");
BigDecimal total = unitPrice
        .multiply(BigDecimal.ONE.add(vatRate))
        .setScale(2, RoundingMode.HALF_UP);
```

Construct `BigDecimal` from a **decimal string** or an integer value with an explicit scale. `new BigDecimal(0.1)` can carry over binary representation inaccuracy from the `double` literal. When adding, multiplying, or dividing, standardize scale, rounding mode, and currency rules at the business layer.

Pay attention to the difference between:

```java
new BigDecimal("1.0").compareTo(new BigDecimal("1.00")) == 0; // true
new BigDecimal("1.0").equals(new BigDecimal("1.00"));         // false
```

The two values are numerically equal but have different **scales**. If `BigDecimal` is used in comparisons, caches, or idempotency logic, explicitly define when to use `compareTo()` and when to normalize scale. Also, do not assume a `decimal` column enforces a specific currency scale according to business conventions.

### 4.3. `decimal` or `bigint` for Storing Money?

Both can be suitable in different models:

- Use `decimal` when the business requires flexible decimal places and exact arithmetic with `BigDecimal`.
- Use `bigint` to store the **smallest currency unit** (e.g., cents) when the entire system strictly defines the unit, currency, and quantity bounds. Convert at the API boundary to avoid interpreting `14990` as `14990` major currency units.

Do not use `float`/`double` simply because a price has a decimal point; rounding errors can accumulate across totals, taxes, and discounts.

## 5. Boolean: `true`, `false`, and Unknown State

CQL `boolean` represents the logical values `true` or `false`. Java provides two options:

```java
private boolean active;  // Java primitive: defaults to false
private Boolean verified; // Can be null when unknown/unset
```

| Scenario | Meaning That May Be Needed |
| --- | --- |
| `active = true` | Currently active. |
| `active = false` | Explicitly determined to be inactive. |
| `verified = null` | No verification information yet; not equivalent to `false`. |

If the entity uses primitive `boolean`, an unset column cannot be distinguished from `false` at the Java layer. For columns that may be absent, use `Boolean` and clearly define how the service handles `null`.

In CQL:

```sql
-- Boolean literals are written directly as true or false
INSERT INTO product_snapshot_by_id (product_id, available)
VALUES (
    11111111-1111-4111-8111-111111111111,
    true
);
```

This snippet assumes the example table `product_snapshot_by_id` created in a later section. `'true'` is a text string literal in CQL and should not be used when binding a boolean value; pass a `Boolean` when using prepared statements.

Do not force a `status text` column into a boolean if the domain genuinely has multiple states such as `PENDING`, `SUSPENDED`, and `ARCHIVED`. In such cases, a text type with valid values enforced at the business layer is more appropriate.

### A Boolean Does Not Automatically Make a Query Efficient

Even though you can read or write `available`, the query:

```sql
-- Do not expect this to be allowed or efficient just because the column is boolean:
-- SELECT * FROM product_snapshot_by_id WHERE available = true;
```

cannot be routed by `product_id` if the table's partition key is `product_id`. To list available products, you must design a suitable table or query mechanism; because `boolean` has only two possible values, using it alone as the partition key for a large table can cause a **hot partition**.

## 6. Text: `ascii`, `text`, and `varchar`

### 6.1. `String` in Java, Different Character Ranges

All three CQL types commonly map to `String`, yet their usage differs:

| CQL Type | Supported Data | Recommendation |
| --- | --- | --- |
| `ascii` | ASCII characters | Use when the protocol or domain guarantees ASCII-only values, such as a standardized technical code. |
| `text` | Unicode text via UTF-8 | Suitable for personal names, descriptions, Vietnamese, and multilingual content. |
| `varchar` | Same semantics as `text` in Cassandra | May appear in legacy schemas or for SQL naming compatibility. |

Example:

```sql
CREATE TABLE localized_label_by_id (
    id uuid PRIMARY KEY,
    sku ascii,
    display_name text,
    description varchar
);

INSERT INTO localized_label_by_id (
    id, sku, display_name, description
) VALUES (
    11111111-1111-4111-8111-111111111111,
    'SKU-001',
    'Cà phê rang xay',
    'Sản phẩm dành cho khách hàng Việt Nam'
);
```

Accented characters such as “à”, “ê”, and “ệ” **are not part of ASCII**. If you change `display_name` to `ascii`, accented values may be rejected by the codec/driver or fail compatibility checks. Do not choose `ascii` just because strings are usually short.

### 6.2. `text` Does Not Mean Full-Text Search

A `text` column does not automatically provide:

- `LIKE '%keyword%'` across all rows like a free-text search engine.
- Case-insensitive or accent-insensitive Vietnamese search.
- Locale-aware linguistic and punctuation sorting according to business rules.

Cassandra relies on keys and the indexing/query mechanisms supported by the specific version; text search capabilities depend on data modeling and appropriate search tools. A Spring Data repository does not turn a `String` field into a full-text index.

### 6.3. Text Normalization and Length Limits

If a code such as `sku` is used in a key or exact-match query, normalize it before writing:

- Define whether comparisons are case-sensitive or case-insensitive.
- Define whether leading/trailing whitespace is allowed.
- For Unicode, consider consistent **normalization** when comparing or using text as a key.
- Enforce length limits based on product requirements and operational capacity; `text` is not a reason to store huge documents in every row.

For example, `"café"` can be formed from different sequences of Unicode code points while looking identical. If used as a partition key, different byte sequences correspond to different keys. Normalization rules must be applied consistently across every service writing data.

When writing raw CQL, a single quote inside text must be escaped according to CQL syntax. In applications, prefer **prepared statements and bind values** over string concatenation, both to prevent syntax errors and to avoid injecting user input into statement structure.

## 7. Binary Data: `blob` and `ByteBuffer`

### 7.1. `blob` Is a Byte Sequence, Not an Application-Level Hex String

The CQL `blob` type stores a sequence of bytes. In textual CQL statements, you can write hex literals with a `0x` prefix:

```sql
-- Three bytes: 01, 23, FE
-- This value is stored in the BLOB column, not as the character string "0x0123FE".
UPDATE product_snapshot_by_id
SET thumbnail = 0x0123FE
WHERE product_id = 11111111-1111-4111-8111-111111111111;
```

In the Java Driver, the default Java type for CQL `blob` is `java.nio.ByteBuffer`:

```java
import java.nio.ByteBuffer;

byte[] thumbnailBytes = new byte[] {
        0x01, 0x23, (byte) 0xFE
};
ByteBuffer thumbnail = ByteBuffer.wrap(thumbnailBytes);
```

`ByteBuffer` is merely Java's representation of byte data for driver encoding; blob contents **are not automatically decompressed, MIME-detected, or validated as images by Cassandra**.

### 7.2. Watch Out for `position`, `limit`, and Shared Backing Data

`ByteBuffer` maintains a `position` and `limit`. Calling `get()` directly on the buffer advances `position`, affecting how many bytes remain readable afterward. A buffer can also share memory with the original byte array.

To read a buffer into a new byte array without mutating the original buffer's position:

```java
import java.nio.ByteBuffer;

public static byte[] copyRemainingBytes(ByteBuffer source) {
    if (source == null) {
        return null;
    }

    ByteBuffer view = source.asReadOnlyBuffer();
    byte[] result = new byte[view.remaining()];
    view.get(result);
    return result;
}
```

This method copies the exact bytes in the current `position..limit` range; it does not assume the buffer has a backing `array()`. This is important for direct buffers or read-only buffers returned by the driver.

### 7.3. Should You Use `byte[]` Directly in an Entity?

You might be tempted to declare:

```java
private byte[] thumbnail;
```

However, the Java Driver's default mapping for `blob` is `ByteBuffer`. Whether Spring Data automatically converts `byte[]` depends on the version and conversion configuration. In foundational usage, using `ByteBuffer` as the entity field type is clearest; if the business API needs `byte[]`, convert at the service boundary or register tested custom conversions.

When writing a custom conversion:

1. Verify **both the read and write directions**.
2. Do not mutate `position/limit` unexpectedly.
3. Define how `null` and empty byte arrays are handled.
4. Test round-trip behavior with bytes containing `0x00` and bytes greater than `0x7F`, since Java `byte` is signed while blob data is raw unsigned bytes.

### 7.4. Avoid Large Blobs in Hot Queries

Storing small thumbnails or size-bounded binary payloads can be reasonable. However, if every row contains large files, any query issuing `SELECT *` can incur expensive network, heap, and paging overhead.

For very large images or documents, it is often worth storing the content in object storage and keeping only **metadata/object identifiers** in Cassandra. This is an architectural decision driven by requirements, not a blanket ban on all blobs.

If a screen only needs the name and price, `SELECT` only those columns instead of always loading the thumbnail. Total result size, page size, rows per partition, and query frequency all impact performance.

## 8. Complete Example: CQL Table and Spring Data Cassandra Entity

Suppose an application manages a product snapshot by ID. The primary API **reads one product by `product_id`**, so a single primary key suffices for an example focused on mapping. In real systems, screens that list items by category or status will require differently designed queries/tables.

### 8.1. Table Definition

```sql
CREATE TABLE product_snapshot_by_id (
    product_id uuid PRIMARY KEY,
    display_name text,
    sku ascii,
    available boolean,
    stock_qty int,
    pack_size smallint,
    quality_grade tinyint,
    units_sold bigint,
    external_sequence varint,
    unit_price decimal,
    weight_kg double,
    ranking_score float,
    thumbnail blob
);
```

This `CREATE TABLE` statement can be executed in a selected keyspace. The table clearly demonstrates the CQL types, though **it does not imply every system should store all product data in a single table**.

### 8.2. Writing a Product with CQL

```sql
INSERT INTO product_snapshot_by_id (
    product_id,
    display_name, sku, available,
    stock_qty, pack_size, quality_grade,
    units_sold, external_sequence,
    unit_price, weight_kg, ranking_score, thumbnail
) VALUES (
    11111111-1111-4111-8111-111111111111,
    'Cà phê rang xay', 'SKU-001', true,
    1200, 12, 5,
    15000000000, 123456789012345678901234567890,
    149.90, 0.275, 4.25, 0x0123FE
);

SELECT product_id, display_name, sku, available,
       stock_qty, pack_size, quality_grade,
       units_sold, external_sequence, unit_price,
       weight_kg, ranking_score, thumbnail
FROM product_snapshot_by_id
WHERE product_id = 11111111-1111-4111-8111-111111111111;
```

In this statement:

- `'Cà phê rang xay'` goes into `text`, while `'SKU-001'` goes into `ascii`.
- `true` is a boolean, distinct from the string `'true'`.
- `149.90` goes into `decimal`, so Java should receive it as `BigDecimal`.
- The `external_sequence` value exceeds the 64-bit range, so Java uses `BigInteger`.
- `0x0123FE` goes into `blob`, representing three bytes.
- `product_id` identifies one partition/row in this table; the `SELECT` specifies the full primary key.

### 8.3. Corresponding Java Entity

```java
import java.math.BigDecimal;
import java.math.BigInteger;
import java.nio.ByteBuffer;
import java.util.UUID;

import org.springframework.data.cassandra.core.mapping.Column;
import org.springframework.data.cassandra.core.mapping.PrimaryKey;
import org.springframework.data.cassandra.core.mapping.Table;

@Table("product_snapshot_by_id")
public class ProductSnapshot {

    @PrimaryKey("product_id")
    private UUID productId;

    @Column("display_name")
    private String displayName;

    @Column("sku")
    private String sku;

    @Column("available")
    private Boolean available;

    @Column("stock_qty")
    private Integer stockQty;

    @Column("pack_size")
    private Short packSize;

    @Column("quality_grade")
    private Byte qualityGrade;

    @Column("units_sold")
    private Long unitsSold;

    @Column("external_sequence")
    private BigInteger externalSequence;

    @Column("unit_price")
    private BigDecimal unitPrice;

    @Column("weight_kg")
    private Double weightKg;

    @Column("ranking_score")
    private Float rankingScore;

    @Column("thumbnail")
    private ByteBuffer thumbnail;

    // Add constructors, getters/setters, and business logic per project requirements.
}
```

This is an **entity skeleton for learning mapping**. In a real project, add initialization/property accessors appropriate to the mapping mechanism and application requirements.

Point to remember: `@Column("unit_price")` declares the **column name**; it does not replace choosing the right Java type `BigDecimal` for CQL `decimal`. Similarly, `@Column("thumbnail")` does not automatically turn `byte[]` into `ByteBuffer` under every configuration.

### 8.4. Repository Lookup by Key

```java
import java.util.UUID;

import org.springframework.data.cassandra.repository.CassandraRepository;

public interface ProductSnapshotRepository
        extends CassandraRepository<ProductSnapshot, UUID> {
    // findById(UUID) and save(ProductSnapshot) are inherited from the repository.
}
```

Usage example:

```java
UUID id = UUID.fromString("11111111-1111-4111-8111-111111111111");
ProductSnapshot product = repository.findById(id).orElseThrow();
BigDecimal price = product.getUnitPrice();
```

The final snippet assumes a `repository` variable is available and the `getUnitPrice()` getter has been added to the entity.

Do not blindly write `findByAvailable(true)` or `findByDisplayNameContaining(...)` expecting Spring Data Cassandra to execute an efficient query on a table keyed by `product_id`. Repository APIs remain bound by CQL partition key, clustering column, and index constraints.

### 8.5. Prepared Statement: Passing the Right Types to the Driver

When explicit CQL is needed or when working directly with `CqlSession`:

```java
import java.math.BigDecimal;
import java.nio.ByteBuffer;
import java.util.UUID;

import com.datastax.oss.driver.api.core.CqlSession;
import com.datastax.oss.driver.api.core.cql.PreparedStatement;
import com.datastax.oss.driver.api.core.cql.BoundStatement;

public static void updatePriceAndThumbnail(
        CqlSession session, UUID productId, byte[] bytes) {

    PreparedStatement prepared = session.prepare("""
        UPDATE product_snapshot_by_id
        SET unit_price = ?, thumbnail = ?
        WHERE product_id = ?
        """);

    BoundStatement bound = prepared.bind(
        new BigDecimal("149.90"),
        ByteBuffer.wrap(bytes),
        productId
    );

    session.execute(bound);
}
```

This example belongs inside an appropriate Java class, using a default keyspace containing the table. In real applications, **reuse prepared statements** instead of re-preparing on every call; `CqlSession` lifecycle management should be handled by Spring/the container.

`BigDecimal` is bound to the `decimal` column, `ByteBuffer` to `blob`, and `UUID` to the key. **Parameter binding** lets the driver apply the proper codecs and avoids concatenating user input directly into CQL.

`CassandraTemplate` provides a Spring Data-level API with the same underlying mapping; when adjusting timeouts, consistency, or paging, choose APIs and configuration compatible with your version. They do not replace choosing the right data types.

## 9. Nulls, Default Values, and Column-Level Updates

This is a subtle category of bugs when the CQL schema, entity, and business semantics are misaligned.

### 9.1. Missing Values Do Not Equal Default Values

| Java Type | When Unassigned in a New Object | Risk |
| --- | --- | --- |
| `int`, `long`, `float`, `double` | Defaults to 0/0.0 | Cannot distinguish "missing data" from the value 0. |
| `boolean` | Defaults to `false` | Cannot distinguish "not yet verified" from "verified as false". |
| `Integer`, `Long`, `BigDecimal`, `Boolean` | Defaults to `null` | Must define how absent values are stored, read, and handled. |
| `String`, `ByteBuffer` | Defaults to `null` | `null` is not equivalent to an empty string or a 0-byte blob. |

**Primary key** columns must have valid values to identify the partition/row; never use `null` as a key. For regular columns, intentionally decide how omitted fields are handled—such as defaulting in the service, skipping on update, or clearing the value according to domain semantics.

### 9.2. Cassandra Update Semantics Differ from RDBMS

In Cassandra, `INSERT` and `UPDATE` behave as *upserts* by primary key. Writing `null` to a data column can involve **deleting the value / creating a tombstone**, depending on the statement and framework layer; `null` should not be assumed to mean "leave the existing column unchanged" by default.

For example, if an API only intends to change `unit_price`, use a targeted update operation:

```sql
UPDATE product_snapshot_by_id
SET unit_price = 159.90
WHERE product_id = 11111111-1111-4111-8111-111111111111;
```

When mapping an object with many `null` properties and calling `save()`, understand the write behavior of your Spring Data version and application configuration. Avoid accidentally overwriting or wiping fields omitted from a request.

### 9.3. Validation Rules Are a Business Responsibility

Cassandra does not automatically enforce rules like "quantity must be non-negative", "unit price must have two decimal places", "SKU must match a valid pattern", or "thumbnail size must not exceed N KiB". These constraints must be handled at the application layer, through supporting schema/data design, or through appropriate tests.

**Right type** is the baseline requirement; **right business semantics** is the additional requirement.

## 10. Impact on Performance and Query-Driven Design

Choosing the right types also affects data transfer volume and resource consumption:

| Choice | Potential Impact |
| --- | --- |
| Using `varint` for every small counter | Unnecessary complexity and processing overhead. |
| Using `decimal` with very high precision | Must weigh value size and computation cost against actual need. |
| Storing large blobs in frequently read rows | Increases network, memory, and latency; degrades paging experience. |
| Storing long text in summary tables | A list query may transfer lots of unused data. |
| Using low-cardinality boolean as the sole partition key | Risks large or hot partitions under high data volume or traffic. |
| Choosing the primary key to match read patterns | Enables queries to locate the partition; not determined by Java type names. |

Example:

```sql
-- Return only the fields the UI needs; avoid fetching blobs when unused.
SELECT product_id, display_name, unit_price, available
FROM product_snapshot_by_id
WHERE product_id = 11111111-1111-4111-8111-111111111111;
```

If a screen must list 100 products in a category, the current table does not support that query efficiently merely because it has `display_name text` or `available boolean`. You must design tables around **query patterns**, pick suitable partition keys and clustering columns, and estimate partition sizes.

Spring Data Cassandra provides repositories, `CassandraTemplate`, and CQL mapping, but **it does not change the distributed nature of Cassandra**. Consistency levels control replica acknowledgment per operation; paging reads results incrementally; neither replaces proper data type and key design.

## 11. Common Pitfalls and How to Check Them

| Symptom | Cause to Check | Resolution |
| --- | --- | --- |
| Unable to write large numeric values | `int`/`bigint` column or Java type lacks range | Determine actual maximum values; choose `Long`/`BigInteger` and plan a schema migration if needed. |
| Monetary totals occasionally off in trailing digits | Using `double` or constructing `BigDecimal` from `double` | Use `decimal`/`BigDecimal` with explicit rounding rules. |
| `false` appears when never verified | Primitive `boolean` used | Consider `Boolean` and a `null`-handling convention. |
| Vietnamese names fail to write or read | Stored in an `ascii` column | Use `text` or `varchar`; check charset and codecs. |
| Two visually identical strings fail key lookup | Different Unicode normalization/case | Normalize consistently at the application boundary. |
| Binary payload missing bytes during conversion | `ByteBuffer.get()` shifted position or misread `remaining()` | Create an appropriate view/copy before processing. |
| `byte[]` does not auto-map to `blob` | Version/conversion differences | Check mapping; use `ByteBuffer` or round-trip-tested custom conversions. |
| Filtering by `available` is slow or rejected | Regular column cannot route partitions | Design a query-specific table/index; do not rely on `ALLOW FILTERING` as a default fix. |
| Counter incremented twice after timeout | Retrying non-idempotent increment | Clarify business semantics and choose an appropriate counting strategy. |

When a query fails, isolate the layer:

1. **Schema:** does the CQL column have the expected type?
2. **Mapping:** do the table/column names and Java properties match?
3. **Conversion:** does the codec/converter support the target type?
4. **Query:** is the `WHERE` clause valid for the partition key/clustering columns?
5. **Operations:** is the request too large, hitting many tombstones, scanning too many rows, or misconfigured for consistency/timeout?

## 12. Practice Exercises

**Question 1.** The `unit_price` column is declared as `double`, and Java uses `Double`. The system needs to calculate totals accurate to two decimal places. What should change?

**Hint:** Consider switching to `decimal`/`BigDecimal` or an integer in the smallest currency unit with explicit scale/currency. You must handle data migration, rounding rules, and legacy data checks; changing the Java type alone does not alter the existing schema.

**Question 2.** An `sku ascii` column receives the string `"CÀ-PHÊ-01"`. Why might an error occur?

**Hint:** Accented characters fall outside ASCII. If the domain allows Unicode codes, change the design to `text`; if codes are restricted to ASCII, normalize/validate input before writing.

**Question 3.** With `boolean`, how do you distinguish a customer who declined verification from one who has never been asked?

**Hint:** Use a nullable `Boolean` or an explicit status model; do not let `false` default to both meanings.

**Question 4.** When reading a `blob`, why should you not always call `buffer.array()`?

**Hint:** The buffer may be direct or read-only without an accessible backing array. Use `asReadOnlyBuffer()`/`duplicate()` and read exactly `remaining()` bytes.

**Question 5.** A table has partition key `is_active boolean` and holds millions of products. Does adding `quality_grade tinyint` to the clustering key distribute data across many partitions?

**Hint:** No. A clustering key only sorts/distinguishes rows within a partition; the number of partitions by `is_active` remains tiny. You must redesign the partition key based on query patterns.

**Question 6.** CQL `counter` maps to `Long` when read. Can you increment a counter by calling `save()` on an entity with `count = count + 1` and retrying freely?

**Hint:** No. Counters use dedicated increment/decrement operations, and retries can double-count. Use the semantically appropriate API/CQL statement and determine the accuracy level required by the business.

## Summary

Mapping basic types in Spring Data Cassandra starts with choosing the **CQL type that fits data semantics**: fixed-width integers or `varint` for counts, `decimal`/`BigDecimal` for exact decimals, `boolean`/`Boolean` for logical states, `text`/`String` for Unicode, and `blob`/`ByteBuffer` for bytes.

A sound mapping aligns **CQL schema, Java types, codecs/converters, null handling, and business rules**. Only then should you evaluate query paths via repositories or `CassandraTemplate`, partition key design, consistency, paging, and performance. When all these layers align, your application can read and write Cassandra data reliably and avoid subtle bugs caused by type mismatches, precision loss, or improper byte handling.
