# Choosing Between setXxx Methods and setObject in JDBC

In JDBC (*Java Database Connectivity*, the Java API for accessing relational databases), `PreparedStatement` lets you write SQL statements with `?` placeholders and pass values from Java into each parameter position. When binding values, two commonly used API groups are **type-specific methods** such as `setString()`, `setLong()`, `setBigDecimal()` and the **general-purpose method `setObject()`**.

This lesson from the **Parameterized Queries** chapter helps you choose the right setter for each data type, avoid type conversion errors, precision loss, `NULL` misunderstandings, and time shifts when working with JDBC drivers. The focus is on **SQL type semantics**, rather than merely getting a Java value into a query.

After this lesson, you will be able to:

- Know when to prefer `setXxx` to convey clear data-type intent.
- Understand `setObject` overloads, especially when declaring a target SQL type.
- Handle `NULL`, decimal numbers, date/time types, and binary data.
- Recognize type conversions that depend on the driver and DBMS.
- Write and verify an `INSERT`/`SELECT` statement using multiple parameter types.

## 1. PreparedStatement binds **values**, not SQL code

Suppose we need to find orders by buyer and a minimum amount threshold:

```sql
SELECT id, total_amount
FROM orders
WHERE customer_id = ? AND total_amount >= ?
```

The two `?` marks are positions holding **SQL values**. We bind them in order, **numbered from 1**:

```java
try (PreparedStatement statement = connection.prepareStatement(sql)) {
    statement.setLong(1, customerId);
    statement.setBigDecimal(2, new BigDecimal("150.00"));

    try (ResultSet result = statement.executeQuery()) {
        while (result.next()) {
            System.out.println(result.getLong("id"));
        }
    }
}
```

This snippet assumes `connection`, `sql`, and `customerId` are already declared within an appropriate connection lifecycle. When binding with `PreparedStatement`, the driver receives values separately from the SQL structure. This handles special characters safely and prevents SQL injection at **value** positions.

Crucially, the setter also passes **type information** to the driver. The same value representation `"150.00"` might be treated as text, an integer, a decimal, or another type; that affects comparison rules, conversions, precision, and parameter type resolution for the SQL statement.

**You cannot use `?` in place of table names, column names, or sort directions.** For example, `ORDER BY ?` does not allow the parameter to become the identifier `price`; it only represents a value. When a sort column is dynamic, you must select from a list of valid column names in code before building the identifier part.

## 2. setXxx: choosing a setter by data type and purpose

The `setXxx` family provides explicit setters. Each method name emphasizes the **Java type passed in** and typically reflects the kind of value the application intends to send.

| Java Value | Commonly Used Setter | Common SQL Column Type | Notes |
|---|---|---|---|
| `String` | `setString(index, value)` | `VARCHAR`, `CHAR`, some text types | Do not use to "emulate" every data type |
| `int` | `setInt(index, value)` | `INTEGER` | Watch out for limits and overflow during conversion |
| `long` | `setLong(index, value)` | `BIGINT` | Suitable for bigint IDs |
| `short`, `byte` | `setShort()`, `setByte()` | `SMALLINT`, `TINYINT` | `TINYINT` and signed/unsigned handling differ by DB |
| `boolean` | `setBoolean(index, value)` | `BOOLEAN` or equivalent | Some DBs store booleans using specialized types |
| `BigDecimal` | `setBigDecimal(index, value)` | `DECIMAL`, `NUMERIC` | Suitable for currency and exact decimal precision |
| `double`, `float` | `setDouble()`, `setFloat()` | `DOUBLE`, `REAL`/`FLOAT` | Binary floating-point numbers have representation error |
| `byte[]` | `setBytes(index, value)` | `VARBINARY` or supported binary type | For small payloads; holds the full array in heap |
| `InputStream` | `setBinaryStream(...)` | Supported large binary types | Keep the stream open until the statement finishes reading |
| `java.sql.Date` | `setDate(index, value)` | `DATE` | Legacy API; convert from `LocalDate` when appropriate |
| `java.sql.Time` | `setTime(index, value)` | `TIME` | Legacy API; do not confuse with timestamp |
| `java.sql.Timestamp` | `setTimestamp(index, value)` | `TIMESTAMP` | Be careful with time zones and timestamp semantics |
| SQL `NULL` | `setNull(index, sqlType)` | Specific SQL type | Do not use `setInt`/`setBoolean` to represent null |

**No mapping table completely replaces the driver's documentation.** Some SQL types are vendor-specific, such as `UUID`, `JSONB`, `ENUM`, or `GEOGRAPHY`. Drivers may support passing these via `setObject` or extended APIs, but you should not assume the same Java type works across every database.

### Example: choosing setters based on schema

Given columns `customer_id BIGINT`, `email VARCHAR(255)`, `amount DECIMAL(12,2)`:

```java
statement.setLong(1, customerId);
statement.setString(2, email);
statement.setBigDecimal(3, new BigDecimal("875.30"));
```

This makes it explicit that parameter 1 is a 64-bit integer ID, parameter 2 is text, and parameter 3 is a decimal number. Do not convert money to `double` and pass it with `setDouble()` simply because `double` is convenient for Java math.

For decimal columns, precision also depends on **`precision` and `scale` in the schema**. `setBigDecimal()` does not bypass constraints like `DECIMAL(12,2)`; if you pass a number with too many total digits or too many fractional digits, the database/driver may round or reject it according to system rules. Validate and normalize values in the business layer.

## 3. setObject: general-purpose API and overloads

`setObject` allows passing a Java object and letting the driver map it to an SQL type. Key overloads of `PreparedStatement` include:

```java
// Driver infers SQL type from Java class and SQL statement context:
statement.setObject(1, value);

// Request a specific target SQL type:
statement.setObject(1, value, java.sql.Types.DECIMAL);

// Also provide scale/length when the overload fits the SQL type:
statement.setObject(1, value, java.sql.Types.DECIMAL, 2);

// JDBC 4.2+: express target type via SQLType:
statement.setObject(1, value, java.sql.JDBCType.DECIMAL);
```

Here, `statement` is a `PreparedStatement`, and `value` is an assumed input value. Overloads taking `int targetSqlType` are defined in JDBC; overloads taking `SQLType` belong to JDBC 4.2 and **may not be fully implemented by all drivers**. For specialized types, verify the driver's actual capabilities. Do not treat `scaleOrLength` as applying identically to every SQL type: its meaning depends on the target type and overload.

### 3.1. setObject(index, value): when is it suitable?

Usually appropriate when:

- The value is a Java type directly supported by JDBC 4.2 / the driver, such as `LocalDate`, `LocalDateTime`, or `OffsetDateTime` with a matching SQL type.
- The data access layer has clear schema/metadata and runtime types align with column types.
- You need to work with vendor-specific types, such as PostgreSQL `UUID`, and have verified driver support.

However, if the SQL type is **unclear** or the data can be `null`, type inference can be ambiguous. For example:

```java
statement.setObject(1, "42"); // Driver may treat this as VARCHAR
statement.setObject(1, 42L);  // Usually inferred from Long/BIGINT
```

Both might be accepted when compared against an integer column in certain setups, but implicit conversion rules are **inconsistent across DBMSs**. For a `BIGINT` column, `setLong()` expresses exact intent and relies less on type coercion.

### 3.2. setObject(index, value, targetSqlType): when an explicit target type is needed

You can instruct the driver to convert a Java object to a specific SQL type:

```java
statement.setObject(1, invoiceId, java.sql.Types.BIGINT);
statement.setObject(2, total, java.sql.Types.DECIMAL);
statement.setObject(3, issuedOn, java.sql.Types.DATE);
```

Here `invoiceId`, `total`, and `issuedOn` are assumed to be `Long`, `BigDecimal`, and `LocalDate` respectively. This call **does not guarantee every conversion is valid**: if the driver does not support converting the object to the requested SQL type, JDBC may throw `SQLException` or `SQLFeatureNotSupportedException`. Test against the target database and do not expect `setObject(?, "abc", Types.INTEGER)` to magically convert a non-numeric string into a number.

**Practical recommendation:** prefer dedicated setters when Java and SQL types are clear; use `setObject` when you need modern mappings, generic types, or a specific target SQL type, and specify the target type whenever ambiguity is possible.

### 3.3. When scale is needed for DECIMAL

```java
BigDecimal amount = new BigDecimal("19.95");
statement.setBigDecimal(1, amount);

// Another general-purpose option:
statement.setObject(1, amount, java.sql.Types.DECIMAL, 2);
```

For monetary data, `setBigDecimal` is usually easier to read. The overload with scale may perform conversion/rounding depending on the contract and driver; **do not rely on it as your business rounding rule**. If the application requires exactly two decimal places:

```java
BigDecimal validated = amount.setScale(2, RoundingMode.UNNECESSARY);
statement.setBigDecimal(1, validated);
```

This assumes `java.math.BigDecimal` and `java.math.RoundingMode` are imported. `UNNECESSARY` throws `ArithmeticException` if rounding would be needed. If business rules allow rounding, explicitly choose a mode like `HALF_UP` or `HALF_EVEN` rather than leaving it to the database.

## 4. Complete example: INSERT with multiple parameter types

Suppose an application has an invoices table. The DDL below illustrates common relational types (boolean/timestamp syntax may differ across DBs):

```sql
CREATE TABLE invoices (
    id            BIGINT PRIMARY KEY,
    invoice_code  VARCHAR(64) NOT NULL,
    total_amount  DECIMAL(12, 2) NOT NULL,
    issued_on     DATE NOT NULL,
    reviewed_at   TIMESTAMP NOT NULL,
    paid          BOOLEAN NOT NULL,
    note          VARCHAR(500)
);
```

We use a Java record to pass strongly typed data. `issuedOn` is a **calendar date**, `reviewedAt` is a **local date-time without an offset**, and `note` may be `null`.

```java
import java.math.BigDecimal;
import java.math.RoundingMode;
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.SQLException;
import java.sql.Types;
import java.time.LocalDate;
import java.time.LocalDateTime;
import java.util.Objects;
import javax.sql.DataSource;

public final class InvoiceDao {
    public record NewInvoice(
            long id,
            String invoiceCode,
            BigDecimal totalAmount,
            LocalDate issuedOn,
            LocalDateTime reviewedAt,
            boolean paid,
            String note) {}

    private final DataSource dataSource;

    public InvoiceDao(DataSource dataSource) {
        this.dataSource = Objects.requireNonNull(dataSource);
    }

    public long insert(NewInvoice value) throws SQLException {
        Objects.requireNonNull(value);
        Objects.requireNonNull(value.invoiceCode());
        Objects.requireNonNull(value.totalAmount());
        Objects.requireNonNull(value.issuedOn());
        Objects.requireNonNull(value.reviewedAt());

        String sql = """
                INSERT INTO invoices (
                    id, invoice_code, total_amount, issued_on,
                    reviewed_at, paid, note
                ) VALUES (?, ?, ?, ?, ?, ?, ?)
                """;

        try (Connection connection = dataSource.getConnection();
             PreparedStatement statement = connection.prepareStatement(sql)) {

            // Type-specific setters:
            statement.setLong(1, value.id());
            statement.setString(2, value.invoiceCode());
            statement.setBigDecimal(3,
                    value.totalAmount().setScale(2, RoundingMode.UNNECESSARY));

            // Java time via JDBC 4.2:
            statement.setObject(4, value.issuedOn());
            statement.setObject(5, value.reviewedAt(), Types.TIMESTAMP);

            statement.setBoolean(6, value.paid());

            // NULL with explicit SQL type:
            if (value.note() == null) {
                statement.setNull(7, Types.VARCHAR);
            } else {
                statement.setString(7, value.note());
            }

            int affectedRows = statement.executeUpdate();
            if (affectedRows != 1) {
                throw new SQLException(
                        "INSERT expected 1 affected row, actual: " + affectedRows);
            }
            return value.id();
        }
    }
}
```

**Analysis of API choices:**

1. `id` is `BIGINT`: `setLong()` passes the right 64-bit integer type.
2. `invoice_code` is `VARCHAR`: `setString()` accurately represents text data.
3. `total_amount` is `DECIMAL(12,2)`: `setBigDecimal()` avoids imprecise binary floating-point representation of `double`.
4. `issued_on` is `DATE`: passes `LocalDate` using `setObject()` on a driver supporting JDBC 4.2 mappings.
5. `reviewed_at` is `TIMESTAMP`: passes `LocalDateTime` and declares target `Types.TIMESTAMP` to make the target SQL type explicit.
6. `paid` is boolean: uses `setBoolean()` for a boolean column or driver-supported equivalent.
7. `note` may be absent: uses `setNull(7, Types.VARCHAR)`, avoiding type inference from `null`.

The example uses a single SQL `INSERT` and closes the statement/connection via `try-with-resources`. If a business operation needs multiple write statements in one transaction, all statements must use **the same connection in that transaction**; do not call `getConnection()` separately for each step and assume the whole sequence can be rolled back.

Some older drivers or DBMSs do not fully support JDBC 4.2 Java Time mappings. In those cases, an explicit compatibility approach is needed, such as `setDate(index, java.sql.Date.valueOf(localDate))` or `setTimestamp(index, java.sql.Timestamp.valueOf(localDateTime))` when the **time semantics** of the column permit. Do not switch types just to "silence an error" if doing so alters timezone semantics.

## 5. NULL: pick the target type before passing an absent value

`NULL` in SQL means "no known value", distinct from number `0`, empty string, and boolean `false`. Parameter type still matters even when the value is NULL.

**Recommended:**

```java
statement.setNull(1, java.sql.Types.VARCHAR);
statement.setNull(2, java.sql.Types.INTEGER);
statement.setNull(3, java.sql.Types.DECIMAL);

// Target SQL type can also be declared when using setObject:
statement.setObject(4, null, java.sql.Types.DATE);
```

**Use caution with:**

```java
statement.setObject(1, null); // No target SQL type specified
```

This call may work on one driver and fail or be interpreted differently on another, especially when the server must infer the parameter type or the query involves operators or overloads. Adding `Types.VARCHAR`, `Types.DATE`, `Types.DECIMAL`, etc. based on the schema makes it explicit. Some DB-specific types may require `Types.OTHER` along with a database type name or a specialized API; do not blindly use `Types.OTHER` for every type without checking the driver.

Be careful with boxed Java types:

```java
Integer quantity = null;

// Wrong: auto-unboxes null before JDBC receives the value.
// statement.setInt(1, quantity); // NullPointerException

if (quantity == null) {
    statement.setNull(1, java.sql.Types.INTEGER);
} else {
    statement.setInt(1, quantity);
}
```

`setString(index, null)` or `setBytes(index, null)` may be handled by drivers as SQL NULL, but **reading the code does not convey the intended SQL type as clearly as `setNull()`** and may depend on the driver/column. For nullable primitive wrappers, avoid letting Java auto-unbox `null`.

If you need to distinguish "column omitted from request" from "user wants to update column to SQL NULL", a single Java `null` value is not enough; design an input model that explicitly represents three states: unchanged, set to NULL, or set to a value.

## 6. Date/time types: don't confuse date, local time, and instant

Date and time are areas where `setObject()` shines thanks to modern Java's `java.time` types, but **column semantics must be defined first**.

| Requirement | Java Type to Consider | Common SQL Type | API / Caveats |
|---|---|---|---|
| Date only, no time | `LocalDate` | `DATE` | `setObject(index, localDate)` on JDBC 4.2 drivers |
| Time of day only | `LocalTime` | `TIME` | `setObject(index, localTime)` if supported |
| Date-time without timezone | `LocalDateTime` | `TIMESTAMP` | Contains no offset/timezone |
| Point in time with offset | `OffsetDateTime` | `TIMESTAMP WITH TIME ZONE` or equivalent | `setObject()` when supported by driver; offset storage may vary |
| Absolute instant in application | `Instant` | Depends on schema/driver | Do not assume direct JDBC mapping across all DBs |

`LocalDateTime` expresses "2026-11-16 09:30" but **does not specify** which timezone 09:30 is in. `Instant` represents a point on the UTC timeline, while `OffsetDateTime` carries both date-time and a UTC offset. For events requiring an exact instant, choose a consistent storage convention and conversion strategy across client, server, and application.

For example, when the database/driver properly supports `TIMESTAMP WITH TIME ZONE`:

```java
OffsetDateTime createdAt =
        OffsetDateTime.parse("2026-11-16T09:30:00+07:00");
statement.setObject(1, createdAt, java.sql.Types.TIMESTAMP_WITH_TIMEZONE);
```

Do not assume the column retains region names like `Asia/Ho_Chi_Minh`; many DBMSs normalize to an instant or offset without storing the original zone ID. If the application needs to reconstruct appointments by civil timezone, you may need to store the zone ID such as `Asia/Ho_Chi_Minh` separately.

Legacy setters `setDate()`, `setTime()`, and `setTimestamp()` accept `java.sql.*` types; with drivers that use the default timezone to interpret values, results can vary with server/JVM configuration. Some overloads accept a `Calendar` when controlling conversion in legacy APIs. Test across different timezones and daylight saving transitions if relevant.

## 7. Specialized cases: binary, UUID, JSON, array, and enum

`setXxx()` and `setObject()` are not strictly interchangeable; for special types, the right method can vary.

| Data | Approach | What to Verify |
|---|---|---|
| Small binary in `VARBINARY` | `setBytes(index, bytes)` | Column size limits, heap memory holding the array |
| Large file / BLOB | `setBinaryStream(index, stream, length)` or `setBlob` API | Whether driver supports streaming for the column, stream lifecycle |
| `UUID` | `setObject(index, uuid)` if driver supports native UUID; or `setString()` if stored as text | Actual SQL type and vendor-specific binding |
| JSON/JSONB | JSON string or driver-specific object/`setObject` with target type | Driver and DB may require cast, type wrapper, or `Types.OTHER` |
| SQL ARRAY | `Connection.createArrayOf()` and `setArray()` when supported | Element type, driver, call `Array.free()` when appropriate |
| Business enum | Use explicit string or numeric code; map per schema | Consider data compatibility when renaming enums |
| XML / CLOB column | `setSQLXML()`, `setCharacterStream()`, or specialized API | Correct text type and encoding, resource cleanup |

For large files, do not call `Files.readAllBytes()` followed by `setBytes()` just because the API is short; the application could end up holding the entire file in heap. Example:

```java
try (InputStream file = Files.newInputStream(path);
     PreparedStatement statement = connection.prepareStatement(
             "INSERT INTO attachments (id, payload) VALUES (?, ?)")) {

    statement.setLong(1, attachmentId);
    statement.setBinaryStream(2, file, Files.size(path));
    statement.executeUpdate();
}
```

This snippet assumes `connection`, `path`, and `attachmentId` exist, along with imports for `java.io.InputStream`, `java.nio.file.Files`, and `java.sql.PreparedStatement`. In particular, the stream must remain open while the statement executes. If the file size could change between calling `Files.size()` and reading, stabilize the source and enforce appropriate upload limits.

Do not call `setObject(index, enumValue)` expecting the driver to understand a Java enum's meaning, nor pass an arbitrary JSON object assuming the database will serialize it automatically. **Explicitly specify serialization, SQL type, and supported conversions.**

## 8. Common parameter-binding mistakes

| Mistake | Symptom | Fix |
|---|---|---|
| Using index 0 instead of 1 | `SQLException` / parameter index out of range | Number `?` marks starting from 1 |
| Missing a placeholder | Driver reports missing parameter value | Match `?` count against all setters |
| Binding in wrong order | Query returns wrong/no data or conversion error | Use constants/comments for complex params, review SQL alongside mapping |
| Using `setString()` for numbers out of convenience | Driver/DB must cast, risking errors or plan issues | Use `setInt()`, `setLong()`, `setBigDecimal()` properly |
| Using `setDouble()` for money | Representation error, confusing value reconciliation | Use `BigDecimal` and `DECIMAL` |
| Calling `setObject(index, null)` when explicit type is needed | Server cannot determine SQL type or picks wrong overload | Use `setNull()` or `setObject(..., targetSqlType)` |
| Passing `LocalDateTime` into an instant-recording column | Wrong offset/event meaning | Standardize types, timezone, and conversions |
| Passing unsupported vendor-specific class | `SQLFeatureNotSupportedException`, cast/SQL type error | Check driver and conversion rules |
| Using `?` for table/column names | Invalid SQL or `ORDER BY` has no expected effect | Use an identifier allowlist |
| Concatenating values into SQL strings | SQL injection and escaping bugs | Use placeholders and setters |
| Retaining old parameters when reusing statement | Next query uses unintended data | Bind all parameters each time, `clearParameters()` when warranted |

### Example: dynamic IN list

A single `?` represents **one value**, not an entire `IN` list. The right approach is to generate placeholders matching the element count, after bounding the count and selecting SQL safely:

```java
List<Long> ids = List.of(10L, 20L, 30L);
String placeholders =
        String.join(", ", java.util.Collections.nCopies(ids.size(), "?"));
String sql = "SELECT id FROM orders WHERE id IN (" + placeholders + ")";

try (PreparedStatement statement = connection.prepareStatement(sql)) {
    for (int i = 0; i < ids.size(); i++) {
        statement.setLong(i + 1, ids.get(i));
    }
    try (ResultSet rows = statement.executeQuery()) {
        while (rows.next()) {
            System.out.println(rows.getLong("id"));
        }
    }
}
```

The example code assumes `connection` is open and `java.util.List`, `java.sql.PreparedStatement`, and `java.sql.ResultSet` are imported. You must handle **empty** lists before forming `IN ()` because that syntax may be invalid, and avoid generating unbounded placeholders since databases may limit parameter counts. Some DBMSs support array parameters or temporary tables for large lists.

## 9. Performance and portability across drivers

There is no rule that `setObject` is always slower than `setXxx`. Significant costs usually come from network round trips, the SQL statement, query planner, rows returned, indexes, and transactions. The top priority when picking a setter is **type accuracy and inspectability**.

However, the actual parameter type can affect how the DB infers types and plans queries. For example, a text parameter for a numeric column or an unrecognized date type may trigger casts, operator errors, or alter index usage depending on the DB. Thus, an application working on H2 may not behave identically on PostgreSQL, MySQL, or SQL Server when using vendor-specific types.

Helpful practices:

1. **Reuse SQL with placeholders** and bind all parameters each time; the DB/driver may leverage statement preparation and caching per its policies.
2. **Use a connection pool properly**, closing `Connection`/`PreparedStatement`/`ResultSet` with `try-with-resources`. With a pool, `Connection.close()` usually returns the connection to the pool.
3. **Use batching when appropriate:** bind a parameter set, call `addBatch()`, loop, then `executeBatch()`. Effectiveness depends on the driver, constraints, batch size, and transactions.
4. **Do not rely solely on `ParameterMetaData`** to infer types of empty parameters: support and metadata lookup cost vary by driver, SQL, and server.
5. **Check affected row counts and SQL errors**, especially when nullability, precision, or conversion is part of the business contract.

Small batch example:

```java
String sql = "INSERT INTO audit_events (event_id, event_text) VALUES (?, ?)";
try (PreparedStatement statement = connection.prepareStatement(sql)) {
    for (AuditEvent event : events) {
        statement.setLong(1, event.id());
        statement.setString(2, event.text());
        statement.addBatch();
    }
    int[] counts = statement.executeBatch();
    // Interpret counts per JDBC and driver contract.
}
```

This snippet assumes `connection`, `events`, and `AuditEvent` exist. Some elements of `counts` may be constants like `Statement.SUCCESS_NO_INFO`, not necessarily `1`; on batch failure, check `BatchUpdateException` and transaction state. Setter selection should remain consistent with column types across every batch element.

## 10. Setter selection decision tree

```text
Target SQL type known?
  |
  +-- Yes: Java/SQL types clear?
  |       |
  |       +-- Suitable direct setter available?
  |       |       |
  |       |       +-- Yes -> use setString/setLong/setBigDecimal/...
  |       |       +-- No  -> consider setObject with target SQL type
  |       |
  |       +-- Could data be NULL?
  |               |
  |               +-- Yes -> setNull(index, Types.XXX)
  |               +-- No  -> bind value with appropriate type
  |
  +-- Unclear: check schema/metadata and API contract
           |
           +-- Do not use setObject(Object) to hide data-type ambiguity
```

You can remember this order:

- **Integer/text/monetary values with clear types:** prefer explicit setters.
- **Java Time or driver-supported object types:** consider `setObject()`; specify target SQL type when needed.
- **NULL values:** choose `setNull()` with SQL type, or `setObject` overload with target type.
- **Database-specific values:** read driver documentation, write explicit conversions, and run integration tests.
- **Large data:** consider streaming APIs instead of holding everything in `byte[]`.

This is a design guideline, not a rule that every line of code must use a single setter. The goal is to make **data-type semantics, conversion errors, and compatibility** visible.

## 11. Test scenarios and practice questions

### Essential integration tests

| Scenario | What to Verify |
|---|---|
| Store `BigDecimal("15.20")` in `DECIMAL(12,2)` | Reads back exact `15.20`, no `double` error introduced |
| Store value with > 2 decimal digits | Application rounds/rejects per business rules |
| Bind `NULL` to `VARCHAR`, `DATE` | Driver accepts target type; reads back as SQL NULL |
| Bind `LocalDate` to `DATE` | Calendar date unchanged after round trip |
| Bind `LocalDateTime` to `TIMESTAMP` | Preserves defined date-time meaning, does not accidentally infer an instant |
| Bind `OffsetDateTime` to timestamp with timezone | Verify instant/offset per driver and DB convention |
| Bind `UUID` to native UUID column | Determine whether driver supports that Java type or needs another approach |
| Bind wrong type: invalid string to number | Verify exception type and how application reports the error |
| Batch multiple parameter sets | Success, failure, and rollback match contract |

Run critical tests on the **target driver and database**, not only on an in-memory database used for unit tests.

### Self-practice questions

**1.** Column `unit_price DECIMAL(12,2)` must store `19.99`. Why is `setBigDecimal()` usually better than `setDouble()`? What should be done if the application receives `19.999`?

**2.** Parameter `nickname` has Java type `String` but is sometimes `null`. Should you call `setObject(index, null)`? Write a binding branch with explicit target `Types.VARCHAR`.

**3.** Column `created_at` represents an absolute point in time. Why might `LocalDateTime` be insufficient? How would you evaluate using `OffsetDateTime` and the database's timestamp type?

**4.** MySQL accepts `setString(1, "123")` to query an integer column, whereas another DBMS throws a conversion error. What is the binding design flaw and where should it be fixed?

**5.** An API lets users choose `sortBy=created_at` or `sortBy=amount`. Should you write `ORDER BY ?` and use `setString()`? What is the safe design?

**6.** A DAO uses `setObject(index, customObject)` to write native JSON, but the driver does not accept that Java type. What options can you inspect to handle this unambiguously?

**Takeaway:** `setXxx` makes value types explicit when passed to SQL; `setObject` is convenient for generic mappings, Java Time, and certain driver-supported types. Choose setters based on **target SQL type, data semantics, and driver capabilities**; for `NULL`, currency, date/time, and specialized types, explicitly verify conversions instead of relying on implicit inference.
