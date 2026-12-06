# Column Read or Write Expressions with `@ColumnTransformer` in Hibernate

In the standard ORM model, Hibernate maps a Java property to a SQL column: when reading, it retrieves the value from the column; when writing, it passes the value via a JDBC parameter into an `INSERT` or `UPDATE` statement. However, there are cases where **the value in the database and the value used by Java code are represented differently**, and the most suitable conversion is a **SQL expression executed by the database**.

Hibernate provides the annotation **`org.hibernate.annotations.ColumnTransformer`** to declare SQL expressions when **reading** (`read`) or **writing** (`write`) a mapped column. For example, the database stores temperature in Celsius while the Java domain works in Fahrenheit; Hibernate can embed the conversion formula directly into SQL while the rest of the application simply uses a `temperatureFahrenheit` property.

This is a **Hibernate-specific** feature belonging to advanced mapping. It is useful for unit conversions, values normalized by SQL functions, and certain database-level data processing mechanisms. To use it properly, you need to understand expression shapes, `?` placeholder counts, entity state synchronization, SQL data types, and the boundaries of queries that bypass ORM mappings.

## 1. Where ColumnTransformer Fits in the ORM Process

Let us distinguish three layers of values:

1. **Java value:** the value read and written by the entity and business logic, e.g. `77.0°F`.
2. **SQL expression:** the calculation Hibernate embeds into statements, e.g. `(? - 32.0) * 5.0 / 9.0`.
3. **Database value:** the value stored in the physical column, e.g. `25.0°C`.

```mermaid
flowchart LR
    JAVA["Java Entity: 77.0 °F"] --> W["Write expression: (?-32)*5/9"]
    W --> DB[("Column temperature_c: 25.0 °C")]
    DB --> R["Read expression: temperature_c*9/5+32"]
    R --> BACK["Java Entity: 77.0 °F"]
```

For reads:

```text
Database column -> SQL read expression -> JDBC result -> Java property
```

For writes:

```text
Java property -> JDBC parameter ? -> SQL write expression -> Database column
```

If the read and write transformations are designed as **proper inverses**, most business code does not need to know how the database stores the value.

### Compared to Standard Column Mapping

Without a transformer:

```java
@Column(name = "temperature_c")
private Double temperatureCelsius;
```

Conceptual read/write:

```sql
SELECT temperature_c FROM sensor_readings WHERE id = ?;
UPDATE sensor_readings SET temperature_c = ? WHERE id = ?;
```

With a transformer:

```java
@Column(name = "temperature_c")
@ColumnTransformer(
    read = "temperature_c * 9.0 / 5.0 + 32.0",
    write = "(? - 32.0) * 5.0 / 9.0"
)
private Double temperatureFahrenheit;
```

Illustrative SQL:

```sql
SELECT temperature_c * 9.0 / 5.0 + 32.0
FROM sensor_readings
WHERE id = ?;

UPDATE sensor_readings
SET temperature_c = (? - 32.0) * 5.0 / 9.0
WHERE id = ?;
```

In both cases, the **physical column** name remains `temperature_c`. The transformer only changes how Hibernate **reads the expression** and **assigns the value** in SQL.

## 2. Syntax of `@ColumnTransformer`

The annotation resides in the package:

```java
import org.hibernate.annotations.ColumnTransformer;
```

General form:

```java
@Column(name = "physical_column")
@ColumnTransformer(
    read = "SQL expression returning Java-facing value",
    write = "SQL expression consuming ?"
)
private SomeType property;
```

Key components:

| Component | Meaning |
| --- | --- |
| `@Column(name = "...")` | Specifies the mapped column name |
| `@ColumnTransformer(read = "...")` | SQL expression used to read the value from the column |
| `@ColumnTransformer(write = "...")` | SQL expression used when writing the value to the column |
| `forColumn = "..."` | Specifies the target column if one property maps to multiple columns |
| `?` in `write` | Placeholder for the **single** value Hibernate binds via JDBC |

You can declare only `read`, only `write`, or both. However, this choice affects consistency between Java and database values; we examine the write-only case in a later section.

### Mandatory Rule for `write` Expressions

**A write expression must contain exactly one JDBC parameter placeholder `?`.**

Valid shapes:

```java
@ColumnTransformer(write = "upper(?)")
@ColumnTransformer(write = "round(?, 2)")
@ColumnTransformer(write = "(? - 32.0) * 5.0 / 9.0")
```

Each line above is an alternative example of a single annotation for a property; do not place all three annotations simultaneously on the same column as if three writes were chained.

Unsuitable examples:

```java
// Missing placeholder: Hibernate has nowhere to bind the property value.
@ColumnTransformer(write = "CURRENT_TIMESTAMP")

// Two placeholders: violates the single-property-value contract.
@ColumnTransformer(write = "coalesce(?, ?)")

// Do not write SQL expressions by embedding user data directly.
@ColumnTransformer(write = "'some user value'")
```

The exact count of `?` matters because Hibernate needs to know where to bind the **single property value**. Extra dynamic parameters cannot be assumed to be passed into the annotation like an independent prepared SQL statement.

### Rules for `read` Expressions

The `read` expression must produce a value that can be mapped to the property's Java type and usually must **reference the corresponding column name**.

For example:

```java
@Column(name = "temperature_c")
@ColumnTransformer(
    read = "temperature_c * 9.0 / 5.0 + 32.0"
)
private Double temperatureFahrenheit;
```

The `read` fragment does not use `?` as the property value. It is an expression applied to the database column. When Hibernate generates SQL, the provider handles aliases/identifiers based on the mapping; do not hardcode an alias like `t.temperature_c` assuming that alias exists in every query Hibernate generates.

### Not a Full SQL SELECT/UPDATE Statement

`read` should be **a SQL expression** returning a value, not a complete `SELECT ... FROM ...` string. Similarly, `write` is **the right-hand expression of an assignment**, not a full `UPDATE table SET ...` statement.

For example:

```java
read  = "upper(display_name)"
write = "lower(?)"
```

Hibernate automatically embeds the expression into the SQL generated for the entity mapping.

## 3. Practical Example: Java Uses Fahrenheit, Database Stores Celsius

This example is a clear two-way unit conversion, ideal for understanding the mechanics of `ColumnTransformer`.

Suppose the database has the table:

```sql
CREATE TABLE sensor_readings (
    id BIGINT GENERATED BY DEFAULT AS IDENTITY PRIMARY KEY,
    sensor_code VARCHAR(80) NOT NULL,
    temperature_c DOUBLE PRECISION NOT NULL
);
```

This is illustrative DDL in familiar PostgreSQL syntax; in another database, identity syntax and data types may differ. The table stores **Celsius** in the `temperature_c` column.

The Java entity wants to work with **Fahrenheit**:

```java
import jakarta.persistence.Column;
import jakarta.persistence.Entity;
import jakarta.persistence.GeneratedValue;
import jakarta.persistence.GenerationType;
import jakarta.persistence.Id;
import jakarta.persistence.Table;
import org.hibernate.annotations.ColumnTransformer;

@Entity
@Table(name = "sensor_readings")
public class SensorReading {

    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    private Long id;

    @Column(name = "sensor_code", nullable = false)
    private String sensorCode;

    @Column(name = "temperature_c", nullable = false)
    @ColumnTransformer(
        read = "temperature_c * 9.0 / 5.0 + 32.0",
        write = "(? - 32.0) * 5.0 / 9.0"
    )
    private Double temperatureFahrenheit;

    protected SensorReading() {
        // JPA requires a no-arg constructor.
    }

    public SensorReading(String sensorCode, double temperatureFahrenheit) {
        this.sensorCode = sensorCode;
        this.temperatureFahrenheit = temperatureFahrenheit;
    }

    public Long getId() {
        return id;
    }

    public String getSensorCode() {
        return sensorCode;
    }

    public Double getTemperatureFahrenheit() {
        return temperatureFahrenheit;
    }

    public void setTemperatureFahrenheit(double fahrenheit) {
        this.temperatureFahrenheit = fahrenheit;
    }
}
```

In Java, `temperatureFahrenheit` represents Fahrenheit. In the database, `temperature_c` represents Celsius. The two formulas:

\[
C = (F - 32)\times \frac{5}{9},\qquad
F = C\times \frac{9}{5}+32
\]

For `77°F`, the stored value is mathematically `25°C`. When reloading the entity, `25°C` is transformed back to `77°F`.

### Persisting a New Entity

```java
SensorReading reading =
    new SensorReading("SENSOR-01", 77.0);

entityManager.persist(reading);
```

Equivalent SQL may look like:

```sql
INSERT INTO sensor_readings (
    sensor_code,
    temperature_c
)
VALUES (
    ?,
    (? - 32.0) * 5.0 / 9.0
);
```

Hibernate binds `"SENSOR-01"` to the string parameter and `77.0` to the transformer placeholder. The database computes the Celsius value before storing it in `temperature_c`.

### Reading an Entity from the Database

```java
SensorReading reading =
    entityManager.find(SensorReading.class, readingId);

Double fahrenheit = reading.getTemperatureFahrenheit();
```

The read SQL may be generated with the formula:

```sql
SELECT
    id,
    sensor_code,
    temperature_c * 9.0 / 5.0 + 32.0
FROM sensor_readings
WHERE id = ?;
```

`getTemperatureFahrenheit()` receives the value of the read expression rather than the raw number stored in `temperature_c`.

### Updating a Managed Entity

```java
SensorReading reading =
    entityManager.find(SensorReading.class, readingId);

reading.setTemperatureFahrenheit(98.6);

// On flush, Hibernate updates with the transformed value.
```

Illustrative SQL:

```sql
UPDATE sensor_readings
SET temperature_c = (? - 32.0) * 5.0 / 9.0
WHERE id = ?;
```

For `98.6°F`, the database receives a Celsius value of about `37.0`. If the entity has `@Version`, Hibernate can add the version condition and update the version field according to optimistic locking.

**Note:** the numbers in the example use `Double`. Floating-point arithmetic can introduce rounding errors. If the data is money or quantities requiring fixed precision, use appropriate SQL/Java types and rounding rules.

## 4. Must `read` and `write` Be Inverses?

For mappings where Java should always observe the same semantic value after writing and re-reading, **you should construct both expressions so that the read result matches the written value**.

Notation:

- `W(v)` is the SQL transformation when writing Java value `v`.
- `R(c)` is the SQL transformation when reading the column containing `c`.

The usual goal is:

\[
R(W(v)) \approx v
\]

The "approximately equal" sign is appropriate when transformations involve floating-point math, rounding, or lossy conversions.

In the temperature example:

```text
W(77.0) = (77 - 32) * 5 / 9 = 25.0
R(25.0) = 25 * 9 / 5 + 32 = 77.0
```

This is a bidirectional relationship where Hibernate can treat the managed Java value as consistent with the state read from the database according to the mapping semantics.

### When the Read Cannot Reverse the Write

For example:

```java
@Column(name = "search_code")
@ColumnTransformer(write = "lower(?)")
private String searchCode;
```

Suppose Java calls:

```java
entity.setSearchCode("AbC");
```

The database stores `abc`, but the Java object may still hold `AbC` in the same Persistence Context. If reloaded in another context (with no `read` expression declared), it will receive `abc`.

Result:

```text
Java value before write: "AbC"
Database value after write: "abc"
Java value after reload: "abc"
```

With a lossy normalization like `lower`, no read expression can recover the original uppercase letters from lowercased data. If the domain defines `searchCode` as always lowercase, normalize in Java before setting or design the property API consistently instead of expecting the original casing to survive a refresh.

### Why Can Persistence Context State Diverge?

Hibernate tracks managed entities and can use the current Java value for dirty checking. When SQL write transforms the value in one direction, **the value in the object and the value stored in the database may differ**.

Hibernate has mechanisms to recognize when a write lacks a suitable inverse read, and in some configurations/versions may need to refresh state after `INSERT` or `UPDATE`. Hibernate's `@Generated` annotation can be used to request re-reading a value after a write in supported cases; details depend on version and mapping.

Things to remember:

- **Do not assume** the Java object automatically changes to the normalized value after SQL runs.
- If the exact post-write value is required immediately, design consistent transformations or **refresh/reload** at the appropriate point.
- Hibernate cannot mathematically prove that two SQL strings you supply are perfect inverses for all inputs.
- If the transformation is lossy, expect the stored value and input value to differ by design.

## 5. `read`-Only: Presenting Stored Values Through SQL

There are cases where the database stores a stable value, but the application wants to read it through a SQL function.

For instance, for reading purposes, wanting never to receive `NULL` in Java:

```java
@Column(name = "discount_rate")
@ColumnTransformer(read = "coalesce(discount_rate, 0)")
private java.math.BigDecimal discountRate;
```

If `discount_rate` is `NULL`, reading returns `0` per the SQL expression. This is a **read rule**, not meaning the DB column actually changed from `NULL` to `0`.

If code updates `discountRate` and the property is normally writable, with no `write` declared, Hibernate binds the Java value as a regular column assignment. Do not equate `read = coalesce(...)` with a database default or constraint.

Another scenario is rounding a numeric field:

```java
@Column(name = "stored_amount")
@ColumnTransformer(read = "round(stored_amount, 2)")
private java.math.BigDecimal displayedAmount;
```

Reading may round the value, but if the field remains writable, the business logic must understand this property can lose precision on round-trips. If you only need a computed display value, `@Formula` or a projection may express the intent better.

### `read` Does Not Modify Underlying Data

If the DB data itself needs to be normalized, `read` does not accomplish that. It only alters the retrieval expression. Likewise, if another system queries the column directly with ordinary SQL, it still sees the original physical value.

## 6. `write`-Only: Normalizing Values at the Database

This usage fits when you want the DB to apply an expression at write time, for example:

```java
@Column(name = "normalized_email")
@ColumnTransformer(write = "lower(trim(?))")
private String normalizedEmail;
```

The SQL may be:

```sql
INSERT INTO contacts (normalized_email)
VALUES (lower(trim(?)));
```

However, if the application assigns:

```java
contact.setNormalizedEmail("  Hello@Example.COM  ");
```

the database stores `hello@example.com`; the Java object is not guaranteed to immediately update to the normalized string. If the domain names the property `normalizedEmail`, ensure the getter reflects that concept accurately.

Approaches:

1. Normalize in Java before assigning, and enforce with a database constraint.
2. Provide semantically consistent read and write behavior.
3. Refresh the entity when the transformed DB state is needed.
4. Use database generated/default/trigger with appropriate synchronization if the database truly owns the value.

Do not add `@ColumnTransformer(write = ...)` merely to avoid a one-line `value.toLowerCase()` in Java; choose it when **database-side processing** has a clear reason, such as legacy compatibility or specialized SQL functions.

## 7. `@ColumnTransformer` and Hibernate-Generated SQL

Hibernate uses mapping metadata when generating ORM operations. Illustrations with the `SensorReading` entity:

| Operation | Role of Transformer |
| --- | --- |
| `persist(new SensorReading(...))` | `write` appears on the value to INSERT |
| Modify managed property then flush | `write` appears on the value to UPDATE |
| `find(SensorReading.class, id)` when loading from DB | `read` appears when reading the property |
| JPQL `select r.temperatureFahrenheit` | Hibernate can use the property's read expression when building SQL |
| JPQL `where r.temperatureFahrenheit > :x` | Mapping expression can affect the SQL predicate; inspect actual SQL |
| Direct native SQL on `sensor_readings.temperature_c` | Does not automatically apply the entity's transformer to hand-written SQL |
| Plain JDBC or ETL writing to the table | Does not go through Hibernate annotations |
| DB triggers/defaults | Operate independently of the transformer unless SQL/mapping explicitly coordinate |

For JPQL predicates, the read expression can alter how the database executes filtering. For example:

```java
List<SensorReading> hotReadings =
    entityManager.createQuery(
        "select r from SensorReading r " +
        "where r.temperatureFahrenheit > :limit",
        SensorReading.class)
    .setParameter("limit", 86.0)
    .getResultList();
```

Hibernate must express the property's meaning per the mapping when compiling SQL, but **do not guess the exact verbatim SQL** or performance from JPQL alone; inspect the actual query produced by your provider and dialect.

### SQL Expressions Only Have Meaning in the Target DB

Functions like `upper`, `lower`, `round`, and `coalesce` are widely supported, whereas casts, math, JSON processing, encryption, and specialized functions can differ across PostgreSQL, MySQL, SQL Server, Oracle, or H2.

`@ColumnTransformer` uses a **SQL fragment**, not a portably translated JPQL expression. If you change databases or dialects, re-verify the expression.

## 8. Monetary Example: Storing Smallest Units, Returning Display Units

An application may store money in **minor units** like cents in the database to avoid binary floating-point issues, while Java uses `BigDecimal` in major currency units.

Suppose `price_cents` is an integer column:

```sql
CREATE TABLE catalog_prices (
    id BIGINT PRIMARY KEY,
    price_cents BIGINT NOT NULL
);
```

In formula terms:

\[
\text{priceDecimal} = \frac{\text{priceCents}}{100}
\]

\[
\text{priceCents} = \operatorname{round}(\text{priceDecimal} \times 100)
\]

An illustrative transformer mapping:

```java
@Entity
@Table(name = "catalog_prices")
public class CatalogPrice {

    @Id
    private Long id;

    @Column(name = "price_cents", nullable = false)
    @ColumnTransformer(
        read = "price_cents / 100.0",
        write = "round(? * 100)"
    )
    private BigDecimal price;

    protected CatalogPrice() {}

    public BigDecimal getPrice() {
        return price;
    }
}
```

This illustrates the expression mechanism, **not a guarantee of unadjusted portable mapping**. Some databases return different numeric types from `price_cents / 100.0` or `round(...)`; storing into a `BIGINT` column may require an explicit `CAST`. Hibernate also needs to know the JDBC type, and schema validation may flag a mismatch between Java `BigDecimal` and a physical `BIGINT` column.

If the primary need is converting `BigDecimal` to `Long` at the application layer, **`AttributeConverter`** is usually simpler and more portable. A transformer makes more sense when SQL functions are mandatory, for legacy compatibility, or to leverage database processing.

For money, always define currency, scale, rounding mode, and value bounds—not just a multiplication/division formula. For instance, `USD` commonly has two decimal places, but not all currencies are the same.

## 9. Specialized SQL Function Example: Database-Side Data Transformation

One reason to consider `@ColumnTransformer` is that the database provides a dedicated function that Java does not execute directly.

### Encryption with PostgreSQL Functions: Conceptual Example

PostgreSQL has the `pgcrypto` extension, where functions like `pgp_sym_encrypt` and `pgp_sym_decrypt` can encrypt/decrypt at the SQL layer.

Illustrative expression:

```java
@Column(name = "secret_bytes")
@ColumnTransformer(
    read = "pgp_sym_decrypt(secret_bytes, current_setting('app.crypto_key'))",
    write = "pgp_sym_encrypt(?, current_setting('app.crypto_key'))"
)
private String secret;
```

If Hibernate uses this expression pair in SQL, the idea is:

```sql
-- Write expression for a BYTEA column:
pgp_sym_encrypt(?, current_setting('app.crypto_key'))

-- Read expression to extract text content:
pgp_sym_decrypt(secret_bytes, current_setting('app.crypto_key'))
```

This example **only illustrates the concept** and is not a complete entity ready to copy into any project: `pgcrypto` must be installed, the column typically has type `BYTEA`, JDBC/DDL mapping for Java `String` must be handled appropriately, and schema validation and dialect settings must be compatible.

An application using database-level encryption must also decide:

- Who has access to keys and how keys are provisioned/rotated.
- Whether the key is passed into the DB session via a secure mechanism.
- How to ensure connection pools do not leak session settings across tenants/requests.
- How logging/query tracing avoids exposing plaintext or keys.
- Whether searching, indexing, and unique constraints on ciphertext still meet requirements.
- Mechanisms for key rotation, backup, and restore of encrypted data and keys.
- Impact on native SQL, ETL, or tools reading the DB outside Hibernate.

**Never hardcode secrets into annotation SQL.** Any string in an annotation typically resides in source code and runtime metadata; retrieving a key via a DB/session setting with a clear security policy is only one part of the solution. Encryption does not replace authentication, authorization, or sensitive data governance.

### When Should You Avoid a Transformer?

If the goal is merely to avoid a simple type conversion in Java, or the database lacks a compelling function, pushing logic into SQL can raise operational costs and reduce database portability. For encryption, consider standard application-layer solutions or key management services per system requirements rather than assuming a SQL transformer is best.

## 10. Distinguishing `@ColumnTransformer` from `@AttributeConverter`

`@AttributeConverter` belongs to **Jakarta Persistence** and converts values between the entity's Java type and the JDBC/database type **in Java code**.

Simple example converting a status to a single-character code:

```java
import jakarta.persistence.AttributeConverter;
import jakarta.persistence.Converter;

@Converter
public class StatusConverter
        implements AttributeConverter<OrderStatus, String> {

    @Override
    public String convertToDatabaseColumn(OrderStatus attribute) {
        if (attribute == null) {
            return null;
        }
        return attribute == OrderStatus.ACTIVE ? "A" : "I";
    }

    @Override
    public OrderStatus convertToEntityAttribute(String dbData) {
        if (dbData == null) {
            return null;
        }
        return "A".equals(dbData)
            ? OrderStatus.ACTIVE
            : OrderStatus.INACTIVE;
    }
}
```

And in the entity:

```java
@Convert(converter = StatusConverter.class)
@Column(name = "status_code")
private OrderStatus status;
```

In this example:

- The Java converter decides `"A"` or `"I"`.
- SQL simply binds the converter-processed value without wrapping statements in `upper(?)`, `round(?)`, or database functions.
- Converter logic is more independent of SQL dialects, though the stored JDBC type still must be compatible with the database.

Comparison:

| Criterion | `@ColumnTransformer` | `@AttributeConverter` |
| --- | --- | --- |
| Where defined | Hibernate-specific annotation | Standard Jakarta Persistence |
| Where processed | **Database via SQL expression** | **Java before bind / after read** |
| Can use DB-specific SQL functions | Yes | Not directly inside the converter |
| Alters column expression in SQL | Yes | Usually no |
| Portability | Depends on SQL functions/dialect | Generally higher |
| Java debugger friendliness | Core logic runs in DB | Logic runs in Java |
| Index/SQL query impact | Can be significant if column is wrapped in a function | Depends on stored data type |
| Good fit | SQL unit conversion, DB-specific functions | Enums/codes, domain values mapped to JDBC types |

Avoid combining `@Convert` and `@ColumnTransformer` on the same property without thoroughly understanding the conversion order, post-converter JDBC type, and SQL type expected by the transformer. Two transformations can interact in hard-to-spot ways.

### When Is a Converter Better?

- Conversion logic is straightforward in Java.
- You want to avoid SQL dialect dependencies.
- You have a value object type to map consistently across many entities.
- You need to test conversions independently of the database.
- No DB functions are needed in read/write expressions.

### When Is a Transformer Better?

- You must use a SQL function available in the database.
- Legacy data is stored in a format differing from the Java domain with an established SQL conversion convention.
- You need to apply a transformation inside Hibernate-generated SQL operations.
- There is a clear technical reason to process in the DB, and the application accepts dialect dependency.

## 11. Distinguishing from `@Formula`, Generated Columns, and `@Generated`

### `@Formula`: Computed Property on Read

Hibernate `@Formula` maps a **read-only SQL expression** to a property, typically for derived values without a directly writable column.

```java
import org.hibernate.annotations.Formula;

@Formula("subtotal + tax_amount")
private BigDecimal totalAmount;
```

If `totalAmount` is computed from two columns and should not be updated directly through that property, `@Formula` usually expresses the intent more clearly than `@ColumnTransformer`.

### `@ColumnTransformer`: Still a Column-Bound Property

`@ColumnTransformer` attaches to **one or more mapped columns** and can define how writes behave. It is useful when a property corresponds to physical data that `INSERT/UPDATE` statements must process.

Comparison:

| Need | Tool to Consider |
| --- | --- |
| Property read from a SQL expression, not directly written | `@Formula` |
| Writing a column via an expression like `lower(?)` | `@ColumnTransformer(write = ...)` |
| Reading a column via a SQL function | `@ColumnTransformer(read = ...)` |
| Java converting a value object to a JDBC type | `@AttributeConverter` |
| Column generated by DB or modified by trigger after write | Generated value mapping, e.g. `@Generated` per Hibernate version |
| Read-only column, never written | `@Column(insertable = false, updatable = false)` if appropriate |
| DB-normalized data | Constraints, generated columns, triggers, or migrations depending on goal |

### `@Generated` and Re-Reading DB-Determined Values

If a column is transformed by a database trigger, default, or SQL write expression, Hibernate may need to fetch the **actual value** after insert/update to synchronize the entity.

Some Hibernate versions support annotations such as:

```java
import org.hibernate.annotations.Generated;
import org.hibernate.generator.EventType;

@Generated(
    event = { EventType.INSERT, EventType.UPDATE },
    writable = true
)
```

This is illustrative syntax **dependent on the Hibernate version**, not a standard JPA annotation. The general meaning is to inform Hibernate that the value can be generated or modified by the DB after write operations and to instruct the provider to synchronize it. Whether `writable = true` should be used depends on whether Hibernate binds the column on write and the specific value-generation mechanism.

Do not apply `@Generated` mechanically to every `@ColumnTransformer`: if read and write expressions are already a stable inverse pair and the Java value remains accurate in the domain, re-reading may only add unnecessary round-trips.

## 12. SQL Data Types and Result Mapping Compatibility

A transformer does not magically turn a `Double` into a `String`, a `BIGINT` into a `DECIMAL`, or a `BYTEA` into a `VARCHAR` in disregard of the SQL type system. You must design **the expression's data type and JDBC type** to match the property.

Consider:

```java
@Column(name = "temperature_c")
@ColumnTransformer(
    read = "temperature_c * 9.0 / 5.0 + 32.0",
    write = "(? - 32.0) * 5.0 / 9.0"
)
private Double temperatureFahrenheit;
```

If `temperature_c` is a compatible floating-point type, reading produces a numeric result that usually maps to `Double`. If the physical column is a string storing numbers, the calculation may require a cast; mapping a `Double` field might cause Hibernate schema validation to detect an unexpected column type.

### Casting Where Appropriate

Illustrative SQL (dialect-dependent):

```sql
CAST(price_cents AS DECIMAL(18, 2)) / 100
```

or:

```sql
CAST(round(? * 100) AS BIGINT)
```

Do not assume `CAST` has identical syntax across every database; some DBMSs support `::type`, `CONVERT`, or specific casting rules.

### Precision

For numeric values:

- Choose `BigDecimal`/`DECIMAL` when controlled decimal precision is required.
- Define rounding rules at the right layer.
- Handle overflow and column limits.
- Test negative values, zero, extremes, and numbers with many decimal digits.
- Check cast ordering to avoid unintended integer division.

A transformer is a SQL-level conversion; if the formula is wrong, Hibernate can still emit valid SQL while storing incorrect business values.

## 13. `NULL`, Default Values, and Edge Cases

SQL functions have rules for `NULL`. For instance, the arithmetic expression:

```sql
(? - 32.0) * 5.0 / 9.0
```

typically returns `NULL` when the placeholder receives `NULL`. If `temperature_c` is `NOT NULL`, the database will reject that insert/update.

You can use `coalesce`, but check whether it represents a genuine business rule:

```java
@ColumnTransformer(
    read = "coalesce(temperature_c, 0) * 9.0 / 5.0 + 32.0",
    write = "(? - 32.0) * 5.0 / 9.0"
)
```

On `NULL`, this read returns `32°F`; it **equates an unknown value with 0°C**. In sensor data, that could be a serious bug. Sometimes the right approach is to preserve `null` in Java so the application distinguishes "no data" from a real temperature.

### Database Defaults and Transformers

If a column has a default but Hibernate sends an explicit value via `write`, the default may not apply. Database defaults usually trigger when the `INSERT` omits the column or follows DBMS `DEFAULT` rules—not when passing `NULL` through an arbitrary formula.

If the database should own the default value, design with `insertable=false`, generated values, or intentional insert strategies instead of expecting `@ColumnTransformer` to invoke the default automatically.

## 14. Columns Inside Embeddables or Multi-Column Properties

A Java property does not always map to a single column. In composite mappings or custom types with multiple selectables, Hibernate may need to know **which column an expression applies to**.

`@ColumnTransformer` has a `forColumn` attribute:

```java
@ColumnTransformer(
    forColumn = "temperature_c",
    read = "temperature_c * 9.0 / 5.0 + 32.0",
    write = "(? - 32.0) * 5.0 / 9.0"
)
```

For a single-column property, `forColumn` is usually unnecessary. When a property maps to multiple columns, `forColumn` identifies the exact target column.

Hibernate also supports repeatable annotations or the corresponding container annotation depending on version to declare multiple transformers for complex mappings. Check the actual embeddable/custom type mapping and your Hibernate version before combining multiple expressions.

**Do not use `forColumn` to transform an arbitrary column on another table.** A transformer belongs to columns mapped by the current property; multi-table calculations or subqueries are better handled by projections, `@Formula`, or dedicated queries.

## 15. Impact on Queries and Database Indexes

The `read` expression may be used when Hibernate constructs property reads; when filtering or sorting by that property, the database may have to evaluate the expression for many rows.

Suppose the table has a standard index on `temperature_c`:

```sql
CREATE INDEX idx_sensor_temperature_c
ON sensor_readings (temperature_c);
```

The SQL query:

```sql
SELECT *
FROM sensor_readings
WHERE temperature_c > 30;
```

can leverage the index depending on the optimizer and statistics.

However, with a predicate using the expression:

```sql
SELECT *
FROM sensor_readings
WHERE temperature_c * 9.0 / 5.0 + 32.0 > 86;
```

the database might not use the index in the same way because the column is inside an expression. Some optimizers can rewrite predicates; some databases support **expression/function-based indexes**. Do not generalize that "having an index guarantees fast queries" or "using a transformer always disables indexes."

### How to Evaluate Performance

1. Understand whether business queries search by the **Java value** or the **DB-stored value**.
2. Inspect the actual SQL Hibernate generates.
3. Check the execution plan using the DBMS's tools (`EXPLAIN` or equivalent).
4. If needed, consider expression indexes, generated/persisted columns, or a different storage design.
5. Benchmark on representative data and query patterns.

For frequently searched data, simple unit conversions can sometimes be applied to the **filter parameter in Java** so the query hits the indexed column directly rather than wrapping the column in a SQL function for every row. This requires consistent design between the API/domain and queries.

### Effect on `ORDER BY` and `GROUP BY`

If sorting or grouping by a transformed property, SQL may have to evaluate the expression. Rounding or normalization expressions can collapse distinct physical values into the same display value, affecting grouping and sorting outcomes.

For example, `round(amount, 0)` turns both `10.1` and `10.4` into `10`. If business logic requires uniqueness or sorting by the exact original value, choose the appropriate column/expression rather than expecting the ORM to infer your intent.

## 16. Transformers Do Not Replace Unique Constraints or Validation

Example using `lower(trim(?))` to normalize codes:

```java
@Column(name = "normalized_code")
@ColumnTransformer(write = "lower(trim(?))")
private String normalizedCode;
```

Two concurrent requests could send:

```text
Request A: "ABC"
Request B: " abc "
```

After transformation, both become `abc`. If codes must be unique, the database needs a `UNIQUE` constraint on the stored value or an equivalent constraint. Checking for duplicates in Java before inserting does not prevent race conditions.

Similarly, if data is tenant-scoped, the constraint must reflect the proper scope:

```sql
UNIQUE (tenant_id, normalized_code)
```

The transformer applies normalization, while the **unique constraint** protects uniqueness under concurrency and non-Hibernate write paths.

### Does Bean Validation Check After SQL Transformation?

Bean Validation constraints like `@NotBlank`, `@Size`, and `@DecimalMin` typically run against Java values at validation time and do not inherently know what the database will do with `lower`, `trim`, `round`, or encryption functions.

If the stored column's length limit differs from the pre-transformation Java length, enforce validation/constraints at the appropriate layer. For example, normalization/rounding can cause collisions; encryption can increase stored byte length; unit conversions can exceed SQL precision.

## 17. Interaction with Dirty Checking, Flush, and Refresh

Hibernate tracks managed entities in the Persistence Context, detects changes, and synchronizes via SQL on flush.

```java
SensorReading reading =
    entityManager.find(SensorReading.class, id);

reading.setTemperatureFahrenheit(72.0);

entityManager.flush();
```

With the temperature expression pair, Hibernate emits an `UPDATE` with the transformer; the Java object continues representing Fahrenheit. The DB stores Celsius.

### Flush Does Not Mean Refreshing the Entity

`entityManager.flush()` sends pending changes to the database within the transaction; it **does not guarantee that Hibernate re-reads every written value**.

If the SQL write expression involves rounding, database triggers, or a one-way transformation, the Java object might not yet hold the actual normalized database value. When the database state is needed:

```java
entityManager.flush();
entityManager.refresh(reading);
```

`refresh` reloads state for a managed entity per its mapping and can overwrite unflushed changes if called at the wrong time. Therefore, call refresh only purposefully, after handling changes you want to keep.

### Why Test Reads in a New Persistence Context?

Within the same Persistence Context, repeated `find` calls with the same ID may return the same managed instance without issuing a `SELECT`. Thus:

```java
SensorReading first = em.find(SensorReading.class, id);
SensorReading second = em.find(SensorReading.class, id);
```

is not proof that the `read` transformer executed a second time. To observe the database value after a write, you can:

- Call `em.flush()` then `em.clear()` and reload within an appropriate transaction.
- Or open a new `EntityManager`/`Session` after the write transaction commits.
- Or use native SQL to read the physical column and compare against the Java property.

When a conversion is affected by transaction isolation or data written by another transaction, what is observed also depends on isolation level and commit timing.

## 18. Native SQL, Bulk Operations, and Non-ORM Access Paths

`@ColumnTransformer` is metadata that helps Hibernate generate SQL for standard entity operations. It is **not a database trigger** and **does not rewrite arbitrary SQL statements** sent to the table.

Example writing the physical value directly:

```sql
UPDATE sensor_readings
SET temperature_c = 25.0
WHERE id = 10;
```

This SQL writes **25°C** to the column and has no awareness that Java represents Fahrenheit. If an ETL job wants to import `77°F`, it must convert to `25°C` itself or apply the equivalent SQL formula.

### Native SQL in `EntityManager`

```java
entityManager.createNativeQuery(
    "update sensor_readings " +
    "set temperature_c = :celsius where id = :id"
)
.setParameter("celsius", 25.0)
.setParameter("id", id)
.executeUpdate();
```

Because native SQL is written by the application, the passed parameter uses the **physical column's unit**. Hibernate does not automatically inject `write = "(? - 32) * 5 / 9"` into your SQL.

If the entity is already loaded in the Persistence Context, a native UPDATE can leave the managed object stale. Consider `flush` before and `refresh`/`clear` after, depending on the workflow.

### Bulk HQL/JPQL Updates

Bulk updates/deletes do not work like mutating individual managed entities and flushing dirty changes. How Hibernate applies transformer expressions in bulk update SQL can depend on syntax and version. Inspect the actual SQL, and remember that bulk operations can leave the Persistence Context out of sync with the database.

Do not use bulk updates to bypass transformers without checking whether values are interpreted in Java units or physical units.

### SQL Queries Outside Hibernate

Data migrations, stored procedures, reporting tools, and plain JDBC do not see mapping annotations. Document column semantics so all tools use the right units, encoding, and normalization. If a rule must apply **regardless of write path**, database constraints, generated columns, or triggers may be better suited than an annotation that only applies when Hibernate generates SQL.

## 19. Testing Mapping Behavior Against a Real Database

A transformer can "look right" in Java while still depending on SQL data types, operators, functions, and dialects. For critical features, testing **writing Java values, reading the physical column, and reloading the entity** verifies the conversion contract.

Observation idea in a JPA transaction:

```java
SensorReading r =
    new SensorReading("SENSOR-TEST", 77.0);

entityManager.persist(r);
entityManager.flush();

Long id = r.getId();

// Observe the physical column value, bypassing @ColumnTransformer.
Number storedCelsius = (Number) entityManager
    .createNativeQuery(
        "select temperature_c " +
        "from sensor_readings where id = :id"
    )
    .setParameter("id", id)
    .getSingleResult();

// Expected physical value is around 25°C.
double rawValue = storedCelsius.doubleValue();

entityManager.clear(); // Do not reuse the L1-cached instance.

SensorReading loaded =
    entityManager.find(SensorReading.class, id);

// Expected Java property value is around 77°F.
double javaValue = loaded.getTemperatureFahrenheit();
```

This is an illustrative observation snippet, not an executed test suite. In automated tests, assert with a **tolerance** for floating-point numbers rather than bit-exact comparison of two `double` values:

```java
assertEquals(25.0, rawValue, 1e-9);
assertEquals(77.0, javaValue, 1e-9);
```

The test suite must configure a real datasource, DDL/migrations, entity registration, and transactions. If the transformer uses PostgreSQL-specific functions, run tests on a compatible PostgreSQL instance rather than expecting H2 to emulate every function accurately.

### Edge Cases to Observe

| Case | What to Verify |
| --- | --- |
| Normal values | Write then read returns the right Java meaning |
| Negative numbers and 0 | Formula handles signs and units properly |
| Boundary values | No unexpected overflow or precision loss |
| `NULL` | SQL expression handles nulls per business rules |
| New `INSERT` | Write transformer is applied |
| Managed `UPDATE` | Value after flush and reload is accurate |
| Same entity in L1 | Cache is not mistaken for a DB query |
| Native SQL | Non-ORM systems use physical data correctly |
| JPQL filter/sort | SQL expression and execution plan are acceptable |
| Switching dialect/DB | SQL functions and casts are supported |
| Uniqueness constraints | Post-normalization collisions are blocked by DB |
| Trigger-generated values | Entity state is synchronized when required |

In development workflows, these tests are particularly valuable when applying transformers to monetary data, controlled statuses, sensitive fields, or migration-related data.

## 20. Reading SQL Logs to See How the Transformer Operates

With Hibernate, you can enable SQL logging in development environments. For example, Spring Boot with Hibernate 6:

```properties
logging.level.org.hibernate.SQL=DEBUG
logging.level.org.hibernate.orm.jdbc.bind=TRACE
```

`org.hibernate.SQL` shows the SQL statement, while the bind logger shows JDBC parameters in compatible Hibernate versions. Exact logger names may vary by version.

With the temperature entity, when inserting `77.0°F`, logs may show:

```text
insert into sensor_readings (..., temperature_c)
values (..., (? - 32.0) * 5.0 / 9.0)
```

When loading the entity, `SELECT` may contain:

```text
temperature_c * 9.0 / 5.0 + 32.0
```

When reading logs, distinguish between the **bound value** and the **database-computed value**: the JDBC log may show `77.0` because that is the Java parameter, while the DB actually stores `25.0` after the write expression.

If a property holds sensitive information, do not enable `TRACE` bind logging in production or uncontrolled log environments. Parameter values can appear in plaintext even when stored encrypted in the DB.

## 21. Common Mistakes with `@ColumnTransformer`

### Mistake 1. `write` Expression Has Zero or Multiple `?`

Wrong:

```java
@ColumnTransformer(write = "lower('ABC')")
```

Wrong:

```java
@ColumnTransformer(write = "coalesce(?, ?)")
```

A single JDBC parameter placeholder is required:

```java
@ColumnTransformer(write = "lower(?)")
```

Hibernate needs to bind **exactly one** property value into the write expression.

### Mistake 2. Using the Java Property Name Instead of the SQL Column Name in `read`

Given:

```java
@Column(name = "temperature_c")
private Double temperatureFahrenheit;
```

the read expression must reference the SQL column `temperature_c`, not assume the database has a `temperatureFahrenheit` column.

### Mistake 3. Putting an Entire SQL Statement into the Annotation

Do not declare `read = "SELECT ... FROM sensor_readings"` or `write = "UPDATE ... SET ..."` instead of an expression. Hibernate generates the SELECT/INSERT/UPDATE statement and inserts your fragment in the appropriate place.

### Mistake 4. Declaring Only `write` and Assuming the Java Object Holds the DB Value

With `lower(?)`, Java may keep `"ABC"` while the DB stores `"abc"`. Design explicit canonicalization or refresh/reload when needed.

### Mistake 5. Mismatched Read/Write Pair

For instance, writing Fahrenheit as Celsius but forgetting to convert Celsius back to Fahrenheit on read. After reloading, the entity data will be in the wrong unit. Document the formulas and round-trip expectations clearly, especially when rounding is involved.

### Mistake 6. SQL Function Missing in the Target Database

`pgp_sym_encrypt` may exist in PostgreSQL after installing the right extension, but not in MySQL or default H2. Transformers embed SQL directly into mappings, so check your dialect/DB and migrations.

### Mistake 7. JDBC Type Mismatch with Column or Function Result

For example, a write function returns `BYTEA`, the column is `VARCHAR`, or a `String` property's default JDBC mapping does not match the schema. This can cause SQL errors, schema validation failures, or result extraction errors. Align property type, physical column type, and read/write expression types.

### Mistake 8. Assuming the Transformer Applies to Native SQL

Native UPDATEs write directly to the column and are not automatically wrapped by the property's `write` fragment. The same applies to ETL/JDBC/SQL migrations. Document the DB storage units/format.

### Mistake 9. Treating the Transformer as a Database Constraint

`@ColumnTransformer(write = "lower(?)")` does not stop other write paths from inserting uppercase text; another service could run direct SQL. If the database must always store lowercase, add an appropriate database constraint or mechanism.

### Mistake 10. Ignoring Index Impact

A condition like `where function(column) = ?` can behave differently from `where column = ?` regarding index usage. Inspect execution plans and consider expression indexes or equivalent queries.

### Mistake 11. Using Lossy Transformations for Values Requiring Exact Preservation

`round`, `trim`, `lower`, or casts may not be reversible. Before choosing a transformer, decide whether Java values must retain every character or digit intact.

### Mistake 12. Thinking `flush()` Updates Normalized Values on the Object

Flush synchronizes SQL, not every property's in-memory value. If the DB transforms data and the Java value differs, use generated-value mappings or refresh as needed.

### Mistake 13. Changing Annotations Without Migrating Existing Data

Suppose the column originally stored Fahrenheit; after adding a transformer, code starts interpreting the column as Celsius. Existing rows do not convert themselves. You need a data migration alongside metadata changes in a consistent plan.

### Mistake 14. Using a Transformer to Mask an Unclear Domain Model

If a property is named `amount` without specifying units, and different transformers are used across tables, developers may pass the wrong units. Use clear property names or value types—like `temperatureFahrenheit`—and document that the physical column stores Celsius.

## 22. Decision Process for Using ColumnTransformer

Before applying it, answer in order:

**1. Is conversion needed when reading/writing the column?**  
If Java and DB store the same type/unit, standard mapping suffices.

**2. Must the conversion run in SQL or can it be done in Java?**  
If merely converting a domain value to a JDBC value, consider `AttributeConverter`. If database functions are needed, a transformer is worth considering.

**3. Is the property a read-only computed value or does it write to a column?**  
If reading a formula across columns, `@Formula` or a projection may fit. If writing a column with a SQL expression, `@ColumnTransformer` has a clear role.

**4. Are read and write semantically aligned?**  
Define how Java values are stored and read back; decide precision, rounding, canonicalization, and null handling.

**5. Is the database schema compatible?**  
Verify physical columns, SQL types, functions, indexes, constraints, and DDL migrations.

**6. What write paths exist outside Hibernate?**  
Native SQL, ETL jobs, other microservices, stored procedures, and bulk operations must understand the physical units/representation.

**7. Must Java state be synchronized after writes?**  
If SQL performs a one-way transformation or triggers modify data, decide on refresh/generated mapping and round-trip costs.

**8. How important is database independence?**  
If supporting multiple DBMSs, SQL-specific transformers increase compatibility overhead; converters or Java-side handling may be better.

## 23. End-to-End Scenario: Storing Celsius While the API Supplies Fahrenheit

Suppose an API serves temperature sensors from a partner in the United States:

```text
HTTP request:
    POST /readings
    { "sensorCode": "SENSOR-01", "temperatureFahrenheit": 77.0 }

Java Domain:
    SensorReading.temperatureFahrenheit = 77.0

Hibernate INSERT:
    temperature_c = (? - 32.0) * 5.0 / 9.0

Database:
    temperature_c = 25.0

Hibernate SELECT:
    temperature_c * 9.0 / 5.0 + 32.0

Java Domain / API response:
    temperatureFahrenheit ~ 77.0
```

When choosing this design, the team should explicitly document:

- `temperature_c` **always** stores Celsius.
- `temperatureFahrenheit` **is always** interpreted as Fahrenheit.
- Any direct SQL writing the column must pass Celsius.
- When using JPQL on the property, understand that Hibernate may apply the mapped SQL expression.
- Define acceptable rounding error for unit conversion.
- For historical data, verify which unit was stored previously.
- Threshold searches and indexes must be evaluated against the actual SQL.

For systems integrating partners with multiple unit systems, choosing **one canonical unit in the domain** (often SI) and converting at the API layer can simplify the model. However, when the domain must expose Fahrenheit while an existing DB stores Celsius, `@ColumnTransformer` is a practical tool to bridge the two representations in SQL.

## 24. Self-Check Questions

**1. Does `@ColumnTransformer` belong to Jakarta Persistence or Hibernate?**

It is a Hibernate-specific annotation in `org.hibernate.annotations.ColumnTransformer`. When using another JPA provider, you cannot assume it is supported.

**2. How many `?` placeholders does a `write` expression need?**

Exactly **one** JDBC placeholder for the property value being written.

**3. Should a `read` expression reference the Java property name or the SQL column name?**

The mapped SQL column name, e.g. `temperature_c`. Hibernate uses that fragment when generating SQL to read the property.

**4. Does `@ColumnTransformer(read = "...")` automatically change values in the database?**

No. `read` only defines the read expression. Updating stored data requires a write operation or a separate database mechanism.

**5. If you write with `lower(?)` and have no `read`, will the Java property automatically become lowercase right after flush?**

Do not assume so. The object may retain the original value while the DB stores the normalized value. Design appropriate synchronization.

**6. How does `AttributeConverter` differ from `ColumnTransformer`?**

A converter performs conversion **in Java** between the entity type and JDBC type; a transformer uses **SQL expressions in the database**.

**7. For a value computed purely as `subtotal + tax` with no direct writes, which annotation should you consider?**

`@Formula` or a projection usually expresses the intent more clearly.

**8. Does native SQL `UPDATE sensor_readings SET temperature_c = 25` use the `write` transformer?**

No. That is application-written SQL. It writes directly in the physical column's semantics.

**9. Why is calling `find` immediately in the same Persistence Context insufficient to test a `read` transformer?**

Because `find` can return the managed object from the first-level cache without running a new SELECT. You need refresh, clear/reload, or a separate session at the right boundary.

**10. What issues need attention when using `round(? * 100)` to store money?**

SQL numeric types, casting to the target column, rounding rules, currency scale, overflow, round-trip discrepancies, and DB/dialect compatibility.

**11. Does `read = "upper(name)"` guarantee that an index on `name` will be used like a normal query?**

No. Filtering/sorting with a function can affect the execution plan; inspect the actual SQL and check indexes/explain plans.

**12. Can `ColumnTransformer` be used to force every service to write encrypted data?**

No. It only affects Hibernate operations using that mapping; other SQL/JDBC paths can bypass it. Protecting all write paths requires database/infrastructure controls.

## 25. Key Principles to Remember

1. **`@ColumnTransformer` declares SQL expressions for column reads/writes**, typically via `read` and `write`.
2. **`write` must contain exactly one `?`** so Hibernate can bind the Java value into SQL.
3. **`read` works with SQL columns**, not Java property names or complete `SELECT` statements.
4. When using both directions, design **`read(write(v))` to preserve the Java semantic value**, accounting for rounding and lossy steps.
5. `@ColumnTransformer` **does not replace `@AttributeConverter`**: one runs SQL in the database, the other converts in Java.
6. For read-only computed properties, **`@Formula`** usually communicates intent more clearly.
7. **Flush, refresh, and Persistence Context** are distinct mechanisms; a SQL write does not ensure the object has reloaded the DB value.
8. **Native SQL, JDBC, ETL, and migrations do not automatically apply transformers**; they must respect the physical column format.
9. SQL expressions must align with **dialect, data types, precision, NULLs, constraints, and indexes**.
10. If transformations affect business-critical or sensitive data, address **state synchronization, concurrency, security, and operations** at the appropriate layers.

When a Java property and a database column have different representations, `@ColumnTransformer` lets Hibernate place the conversion rule directly where SQL is generated. The value of this tool lies in **clarifying the contract between Java and the database**: what Java sees, what SQL computes on write, what the database stores, and whether reading back yields the meaning the application expects.
