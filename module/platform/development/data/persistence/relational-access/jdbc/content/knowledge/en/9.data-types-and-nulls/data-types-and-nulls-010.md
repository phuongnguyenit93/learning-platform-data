# Checking for Information Loss During Data Type Conversion in JDBC

## 1. Why can type conversion corrupt data without throwing an error?

**JDBC (Java Database Connectivity)** is the API enabling Java applications to access relational databases. When an application calls `PreparedStatement.setXxx(...)` or `ResultSet.getXxx(...)`, data must cross the boundary between **Java data types**, **SQL types**, the **JDBC driver**, and sometimes **type-conversion expressions inside the database**.

A conversion can complete without throwing `SQLException`, yet the converted value **no longer carries all of the original information**. For example:

- `DECIMAL(12,2)` retains only two decimal places; `12.345` may be rejected or rounded according to DBMS rules.
- The integer `3_000_000_000L` is outside the Java `int` range; narrowing via a cast can yield an entirely different number.
- The monetary amount `0.1` represented as `double` does not store the exact decimal fraction `1/10`.
- A SQL `NULL` value read with `getInt()` produces `0`, which without checking `wasNull()` blends with a real zero.
- A Unicode string may exceed a column limit even if its visible character count is smaller than the DBMS's byte limit.
- A timestamp with a time zone can change meaning when read into `LocalDateTime` or converted across time zones.

This lesson in the **Data Types and NULLs** chapter focuses on **detecting early, verifying intentionally, and preventing information loss** when data travels from Java to the database or from the database back to Java.

### 1.1. Data path diagram

~~~mermaid
flowchart LR
    A[Java value] --> B[PreparedStatement.setXxx / setObject]
    B --> C[JDBC Driver]
    C --> D[Column type / CAST / SQL constraints]
    D --> E[(Stored data)]
    E --> F[SQL SELECT / expression]
    F --> G[ResultSet.getXxx / getObject]
    G --> H[Received Java type]
    H --> I[Verify against data contract]
~~~

There are **two independent directions to verify**:

1. **Java → SQL:** does the input data fit the target SQL type and preserve its exact meaning?
2. **SQL → Java:** does the Java read type have sufficient value range, precision, and semantic information for the SQL data?

A test checking only “insert succeeded” is insufficient; you must verify whether **stored and read-back** data satisfies the business contract.

## 2. Common forms of information loss

| Category | Form of information loss | Example | How to detect |
| --- | --- | --- | --- |
| Integers | Value-range overflow on narrowing | `long → int` | Check bounds or use `Math.toIntExact(...)`. |
| Decimals | Rounding or fractional truncation | `12.345 → DECIMAL(...,2)` | Use `BigDecimal.setScale(..., UNNECESSARY)` before binding. |
| Floating-point numbers | Binary representation error | `0.1 double` | Compare using true decimals; never use `double` for money. |
| Strings | Truncation, character substitution, space padding | `VARCHAR(n)` / `CHAR(n)` | Check DBMS limits, encoding, and round-trip behavior. |
| Date and time | Loss of offset, time zone, or fractional seconds | `TIMESTAMP → LocalDateTime` | Pick semantically accurate temporal types and verify precision/time zone. |
| `NULL` | Turning NULL into a primitive default | `getInt(NULL) → 0` | Call `wasNull()` right after getter or use a reference type. |
| BOOLEAN/ENUM | Collapsing multiple states into fewer states | Status string → boolean | Define mappings and handle out-of-domain values. |
| Binary/LOB data | Byte truncation or incomplete stream reads | BLOB → incomplete `byte[]` | Verify length, checksum, and stream lifecycle. |

**Distinguish “valid type” from “valid value”:** A query can return a Java-valid `String` or `long` that is still wrong from a business perspective because it was altered earlier.

## 3. Start from the SQL type contract and metadata

Before choosing getters or setters, know the **actual column type**. `ResultSetMetaData` lets you inspect the SQL type reported by the driver for a query result:

~~~java
import java.sql.ResultSet;
import java.sql.ResultSetMetaData;
import java.sql.SQLException;

public static void printColumnMetadata(ResultSet rs)
        throws SQLException {
    ResultSetMetaData md = rs.getMetaData();

    for (int i = 1; i <= md.getColumnCount(); i++) {
        System.out.printf(
                "column=%s, sqlType=%s, precision=%d, scale=%d, nullable=%d%n",
                md.getColumnLabel(i),
                md.getColumnTypeName(i),
                md.getPrecision(i),
                md.getScale(i),
                md.isNullable(i));
    }
}
~~~

In JDBC, **column indices start at 1**. `precision` and `scale` are particularly important for numeric types; for strings, length interpretation may differ. Do not treat every `0` returned by metadata as proof that the column genuinely holds zero digits or has zero length: the driver may simply be unable to report bounds for an expression.

Related metadata APIs:

| API | What does it report? | Limitations to remember |
| --- | --- | --- |
| `ResultSetMetaData.getColumnType(i)` | Type code per `java.sql.Types` for SELECT results. | May reflect the type **after a `CAST` expression**, not the original column type. |
| `getColumnTypeName(i)` | SQL type name reported by the driver/DBMS. | Names can be DBMS-specific. |
| `getPrecision(i)` / `getScale(i)` | Precision and decimal digits, depending on SQL kind. | Not always complete or applied identically. |
| `isNullable(i)` | Result column nullability per metadata. | Can return `columnNullableUnknown`. |
| `DatabaseMetaData.getColumns(...)` | Column types per schema/table, including `DATA_TYPE`, `TYPE_NAME`, `COLUMN_SIZE`, `DECIMAL_DIGITS`. | Depends on privileges, schema, and driver metadata reporting. |
| `ParameterMetaData` | Parameter info for `PreparedStatement`. | Some drivers cannot infer type/precision before server-side prepare. |

**Do not use metadata as the sole verification measure.** A column reporting `DECIMAL(10,2)` may accept input values under a DBMS rounding mode; verify stored values when precision is critical.

## 4. Integers: detect overflow instead of casting

Java has fixed integer value ranges:

| Java type | Value range |
| --- | --- |
| `byte` | −128 to 127 |
| `short` | −32,768 to 32,767 |
| `int` | −2,147,483,648 to 2,147,483,647 |
| `long` | −9,223,372,036,854,775,808 to 9,223,372,036,854,775,807 |

Corresponding SQL types `TINYINT`, `SMALLINT`, `INTEGER`, and `BIGINT` store integers, though **exact ranges depend on the DBMS**. For instance, some DBMSs have `UNSIGNED` variants that Java's signed `long` cannot fully hold.

### 4.1. Example of silent corruption via casting

~~~java
long databaseValue = 3_000_000_000L;

int unsafe = (int) databaseValue;
System.out.println(unsafe); // A value completely different from 3_000_000_000.
~~~

This cast does not throw an exception when the value exceeds `int`. If an ID or quantity is altered, accessing the wrong object can cause severe business bugs.

### 4.2. Checked conversion

~~~java
long databaseValue = 3_000_000_000L;

try {
    int safe = Math.toIntExact(databaseValue);
    System.out.println(safe);
} catch (ArithmeticException ex) {
    throw new IllegalArgumentException(
            "Value exceeds Java int range: " + databaseValue, ex);
}
~~~

`Math.toIntExact(long)` throws `ArithmeticException` if the value cannot be represented exactly as an `int`. When the source is `BigDecimal`:

~~~java
BigDecimal value = new BigDecimal("123.00");

int exact = value.intValueExact(); // 123, no fractional loss.

BigDecimal fractional = new BigDecimal("123.45");
fractional.intValueExact(); // ArithmeticException: has fractional part.
~~~

`BigDecimal.intValue()` / `longValue()` **can drop fractional parts or corrupt out-of-range values**, so use `intValueExact()` / `longValueExact()` when the contract requires exact conversion.

### 4.3. Choose the right getter from the start

If a SQL `BIGINT` column can exceed the `int` limit, read it as `long`:

~~~java
long orderId = rs.getLong("order_id");
~~~

Avoid calling `getInt("order_id")` hoping the driver detects overflow automatically. Driver overflow/truncation checks may be inconsistent across DBMSs.

If the business layer genuinely needs an `int`:

~~~java
long orderIdLong = rs.getLong("order_id");
if (rs.wasNull()) {
    throw new IllegalStateException("order_id cannot be NULL");
}
int orderId = Math.toIntExact(orderIdLong);
~~~

**Place `wasNull()` immediately after the getter being checked.** Another getter call beforehand can make `wasNull()` apply to a different column.

## 5. DECIMAL/NUMERIC: controlling precision and scale

`DECIMAL(p,s)` or `NUMERIC(p,s)` types are intended for decimal values with defined precision.

- **Precision `p`:** total number of decimal digits allowed by the type definition.
- **Scale `s`:** number of digits to the right of the decimal point.
- With `DECIMAL(10,2)`, the integer part typically holds up to **8 digits**, and the fractional part holds up to **2 digits**.

Examples:

| Value | Can `DECIMAL(10,2)` store it exactly? | Reason |
| --- | --- | --- |
| `12.34` | Yes. | Fits precision and scale. |
| `99999999.99` | Yes under typical value ranges. | 8 integer digits, 2 fractional digits. |
| `100000000.00` | No. | 9-digit integer part exceeds limit. |
| `12.345` | Cannot be kept unchanged at scale 2. | Must be rounded or rejected. |
| `12.340` | Has the same **numeric value** after normalizing to scale 2. | Trailing zero does not change numeric value, though scale representation changes. |

Whether the DBMS rejects, rounds, or warns on values exceeding the type depends on the DBMS and configuration mode. **Do not rely on those differences to protect financial data.**

### 5.1. Prefer `BigDecimal` over `double` for money and exact decimals

~~~java
// Decimal value defined exactly from a string.
BigDecimal amount = new BigDecimal("1200.35");

// Avoid constructing BigDecimal from a double literal for exact decimals.
BigDecimal fromBinary = new BigDecimal(0.1);
System.out.println(fromBinary); // Exposes binary representation error.
~~~

`new BigDecimal("0.1")` represents the exact decimal `0.1`. `BigDecimal.valueOf(0.1)` uses the decimal representation of the `double` value, which is generally safer than the `double` constructor, though it **cannot restore original precision if prior arithmetic already lost accuracy**.

**Safe pattern for money:** Receive values in valid decimal format, parse directly with `BigDecimal(String)`, and bind with `PreparedStatement.setBigDecimal(...)`.

### 5.2. Validate decimals before writing

The following method requires numbers to **fit `DECIMAL(p,s)` without rounding**:

~~~java
import java.math.BigDecimal;
import java.math.RoundingMode;
import java.util.Objects;

public final class DecimalConstraints {
    private DecimalConstraints() {}

    public static BigDecimal requireExact(
            BigDecimal value, int precision, int scale) {
        Objects.requireNonNull(value, "value");

        if (precision <= 0 || scale < 0 || scale > precision) {
            throw new IllegalArgumentException(
                    "Requires 0 <= scale <= precision and precision > 0");
        }

        final BigDecimal normalized;
        try {
            // Allows 12.340 -> 12.34, but rejects 12.345 -> 12.35.
            normalized = value.setScale(
                    scale, RoundingMode.UNNECESSARY);
        } catch (ArithmeticException ex) {
            throw new IllegalArgumentException(
                    "Decimal digits exceed scale=" + scale, ex);
        }

        int integerDigits = Math.max(
                0, normalized.precision() - normalized.scale());

        if (integerDigits > precision - scale) {
            throw new IllegalArgumentException(
                    "Integer part exceeds DECIMAL(" + precision
                    + "," + scale + ")");
        }

        return normalized;
    }
}
~~~

Examples:

~~~java
DecimalConstraints.requireExact(
        new BigDecimal("12.340"), 10, 2);       // 12.34

DecimalConstraints.requireExact(
        new BigDecimal("12.345"), 10, 2);       // Throws exception.

DecimalConstraints.requireExact(
        new BigDecimal("100000000.00"), 10, 2); // Throws exception.
~~~

This snippet is scoped to the common `DECIMAL(p,s)` model with `0 <= s <= p`. Some DBMSs allow declaring scales outside that range or interpret numeric types differently; supporting such variants requires dedicated policy per DBMS docs.

This is **application-side validation** to catch errors early; it does not replace column constraints, permissions, transactions, or verifying written data in the database.

### 5.3. Intentional rounding is a business rule

If business logic **permits** rounding, pick an explicit policy:

~~~java
BigDecimal original = new BigDecimal("12.345");

BigDecimal rounded = original.setScale(
        2, RoundingMode.HALF_UP); // 12.35
~~~

`HALF_UP`, `HALF_EVEN`, `DOWN`, etc. are not equivalent. Never silently pick a rounding mode merely so inserts succeed; for prices, taxes, exchange rates, and currencies, the rule must come from the business contract.

**Note:** `new BigDecimal("12.340")` and `new BigDecimal("12.34")` are equal in **numeric value** when compared with `compareTo(...) == 0`, whereas `equals(...)` also compares scale. Therefore, in round-trip checks, decide whether you need to preserve **numeric value** or also **scale representation**.

## 6. Validated writes with `PreparedStatement`

Suppose a table has `amount DECIMAL(10,2)` and `quantity INTEGER`:

~~~java
import java.math.BigDecimal;
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.SQLException;
import javax.sql.DataSource;

public final class InvoiceWriter {
    public static int insert(
            DataSource dataSource,
            long id,
            BigDecimal amount,
            long quantity) throws SQLException {

        BigDecimal safeAmount =
                DecimalConstraints.requireExact(amount, 10, 2);

        int safeQuantity = Math.toIntExact(quantity);

        String sql = """
                INSERT INTO invoice (id, amount, quantity)
                VALUES (?, ?, ?)
                """;

        try (Connection connection = dataSource.getConnection();
             PreparedStatement ps = connection.prepareStatement(sql)) {
            ps.setLong(1, id);
            ps.setBigDecimal(2, safeAmount);
            ps.setInt(3, safeQuantity);

            return ps.executeUpdate();
        }
    }
}
~~~

Here `DecimalConstraints` is the class defined in the previous section. `setBigDecimal(...)` and `setInt(...)` pass **matching Java types** for the data to be stored; they **do not guarantee** the DBMS will keep the data intact if the real column definition differs from assumptions.

If an environment alters the schema from `DECIMAL(10,2)` to `DECIMAL(8,1)` without updating the application, local checks against old parameters are insufficient. Synchronize schema/metadata contracts and run integration tests against the target database.

### 6.1. `setObject(...)` can help, but does not exempt type validation

`PreparedStatement.setObject(index, value)` and overloads accepting `java.sql.Types`/`SQLType` help express target types, such as:

~~~java
ps.setObject(2, new BigDecimal("18.50"), java.sql.Types.DECIMAL);
~~~

Specifying the SQL type informs the driver of conversion intent, yet **does not automatically detect all information loss or enforce business scale rules**. When exactness is required, validate `BigDecimal` upfront and verify the result on the DBMS.

### 6.2. Do not convert to `String` to avoid type errors

Example:

~~~java
// Not recommended: converting everything to String for implicit DBMS CAST.
ps.setString(1, "123.456");
~~~

If the target column is DECIMAL or INTEGER, the driver/DBMS may reject it or convert according to its own rules; errors and semantics also depend on SQL mode, locale, or driver settings. Use a properly typed setter such as `setBigDecimal`, `setInt`, `setLong`, or `setObject` with an explicit SQL type.

## 7. Lossless reading: choose the right getter

A SELECT query may return valid SQL values while the Java getter is too narrow:

~~~java
// amount column is DECIMAL(18,2).
double wrongForMoney = rs.getDouble("amount");
~~~

`double` suits approximate calculations, not storing monetary amounts requiring exactness to cents or fixed decimal places.

Instead:

~~~java
BigDecimal amount = rs.getBigDecimal("amount");
if (amount == null) {
    // Caller decides how to handle SQL NULL.
}
~~~

If you need to turn a decimal into an integer, do not call `getInt(...)` directly on a column that may have a fractional part. Read `BigDecimal`, check for null, then convert exact:

~~~java
BigDecimal quantityDecimal = rs.getBigDecimal("quantity");

Integer quantity = (quantityDecimal == null)
        ? null
        : quantityDecimal.intValueExact();
~~~

Depending on the driver, calling the wrong getter may throw `SQLException` or convert via proprietary rules. **Do not rely on implicit behavior when the data contract requires exact preservation.**

### 7.1. Strict-mapping repository reader pattern

SQL example table `invoice(id BIGINT, amount DECIMAL(10,2), quantity INTEGER)`:

~~~java
import java.math.BigDecimal;
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.ResultSet;
import java.sql.SQLException;
import java.util.Optional;
import javax.sql.DataSource;

public final class InvoiceReader {
    public record Invoice(
            long id, BigDecimal amount, Integer quantity) {}

    public static Optional<Invoice> findById(
            DataSource dataSource, long id) throws SQLException {

        String sql = """
                SELECT id, amount, quantity
                FROM invoice
                WHERE id = ?
                """;

        try (Connection connection = dataSource.getConnection();
             PreparedStatement ps = connection.prepareStatement(sql)) {

            ps.setLong(1, id);

            try (ResultSet rs = ps.executeQuery()) {
                if (!rs.next()) {
                    return Optional.empty();
                }

                long dbId = rs.getLong("id");
                if (rs.wasNull()) {
                    throw new SQLException("invoice.id was unexpectedly NULL");
                }

                BigDecimal amount = rs.getBigDecimal("amount");
                // Example assumes amount is NOT NULL.
                if (amount == null) {
                    throw new SQLException("invoice.amount is NULL");
                }

                int rawQuantity = rs.getInt("quantity");
                Integer quantity = rs.wasNull()
                        ? null
                        : rawQuantity;

                return Optional.of(
                        new Invoice(dbId, amount, quantity));
            }
        }
    }
}
~~~

Note: the example picks `getInt("quantity")` because the column **is declared INTEGER** in the schema contract. If the actual column is `BIGINT` and could exceed the `int` range, read with `getLong` and verify with `Math.toIntExact` before building the DTO.

The returned DTO is materialized, so it remains usable after `ResultSet`, `PreparedStatement`, and `Connection` close.

## 8. NULL: absent data differs from 0 and empty strings

Primitive-returning getters return a **default value** when the SQL column is `NULL`:

| Getter | Java type | Java value when SQL NULL | How to distinguish |
| --- | --- | --- | --- |
| `getInt(...)` | `int` | `0` | `rs.wasNull()` |
| `getLong(...)` | `long` | `0L` | `rs.wasNull()` |
| `getDouble(...)` | `double` | `0.0` | `rs.wasNull()` |
| `getBoolean(...)` | `boolean` | `false` | `rs.wasNull()` |
| `getString(...)` | `String` | `null` | Can check directly. |
| `getBigDecimal(...)` | `BigDecimal` | `null` | Can check directly. |

Error-prone example:

~~~java
int retryCount = rs.getInt("retry_count");

// retryCount == 0 does not tell whether DB stored 0 or NULL.
~~~

Correct approach for a nullable field:

~~~java
int raw = rs.getInt("retry_count");
Integer retryCount = rs.wasNull() ? null : raw;
~~~

**Do not call another getter between `getInt(...)` and `wasNull()`.** `wasNull()` indicates whether **the last column read** was SQL NULL.

When writing `NULL`:

~~~java
if (retryCount == null) {
    ps.setNull(1, java.sql.Types.INTEGER);
} else {
    ps.setInt(1, retryCount);
}
~~~

Do not silently convert Java `null` to `0`, an empty string, or a default date unless that is an **accepted business rule**. Note that some DBMSs handle empty strings specially (for instance, not all DBMSs distinguish empty strings from SQL NULL in the same way).

### 8.1. Should `getObject(...)` be used?

For supported reference types, `ResultSet.getObject(column, Type.class)` can read into the required Java type:

~~~java
Integer retries = rs.getObject("retry_count", Integer.class);
~~~

This is convenient when the driver supports the corresponding mapping, though **it is not a guarantee every driver version supports every requested conversion**. For vendor-specific types or older drivers, test empirically or use explicit getters + `wasNull()`.

## 9. FLOAT/DOUBLE: representation error and precision

Not every issue comes from columns with precision/scale. Floating-point types `float` and `double` are **approximate** base-2 representations.

~~~java
double x = 0.1;
double y = 0.2;

System.out.println(x + y); // Typically prints 0.30000000000000004.
System.out.println((x + y) == 0.3); // false
~~~

When data is stored in approximate SQL types like `REAL` / `FLOAT` / `DOUBLE PRECISION`, precision and rounding rules also vary by DBMS. Reading back as `double` does not turn the value into an exact decimal.

Best practices:

- Use **`DECIMAL/NUMERIC + BigDecimal`** when the contract demands exact decimal values (money, quantities with fixed precision).
- Use `float`/`double` for quantities **tolerating approximation**; define tolerance per the problem domain.
- Do not compare two approximate results with `==` in error-prone computations.
- When accepting `double` inputs, check `Double.isFinite(value)` if business logic disallows NaN/Infinity; support for special values varies across DBMSs.
- When converting floating-point results to integers or decimals, validate exactness and bounds using an **explicit policy**, never assuming casting is lossless.

**Example of tolerance checking:** For scientific data, define an acceptable absolute or relative error. Tolerance must match the unit of measurement and value domain; do not apply one fixed epsilon across every problem.

## 10. Strings: length, encoding, and character loss

A `VARCHAR(n)` column may limit length by **characters**, **code units**, or **bytes** depending on the DBMS, charset, and type configuration. Do not assume `String.length() <= n` is always sufficient.

In Java, `String.length()` counts **UTF-16 code units**, while `codePointCount(...)` counts **Unicode code points**:

~~~java
import java.nio.charset.StandardCharsets;

String text = "A😀";

System.out.println(text.length()); // 3 UTF-16 code units.
System.out.println(text.codePointCount(0, text.length())); // 2 code points.
System.out.println(text.getBytes(StandardCharsets.UTF_8).length);
                                                    // 5 UTF-8 bytes.
~~~

These counts do not necessarily equal **user-perceived characters** (grapheme clusters). For example, an accented letter may consist of multiple code points, and an emoji can be a combining sequence of code points.

### 10.1. Validate before writing

For columns limited by UTF-8 bytes, you can use:

~~~java
byte[] bytes = text.getBytes(StandardCharsets.UTF_8);

if (bytes.length > maxUtf8Bytes) {
    throw new IllegalArgumentException(
            "String exceeds allowed byte limit");
}
~~~

However, this check is accurate only when **the DBMS contract defines the limit in UTF-8 bytes**. If the database uses another charset or defines the limit in characters, validate according to the column's actual semantics.

Do not arbitrarily truncate with `substring(0, n)` assuming the problem is solved, because:

- It can split a surrogate pair or Unicode character cluster.
- It can alter the meaning of names, addresses, or identifiers.
- Java string length does not fully reflect the column's byte/character limit.
- Some DBMSs **space-pad** fixed types like `CHAR(n)` or strip certain trailing spaces per their own rules.

If the application permits truncation, the truncation rule must be a documented and tested **product rule**; never make silent data truncation the default behavior of the JDBC layer.

### 10.2. Detecting alterations on read-back

For values containing diacritics, emojis, and supplementary characters, run round-trip tests:

~~~java
String original = "Tiếng Việt 😀";
String persisted = /* read back via ResultSet.getString(...) */ "";

if (!original.equals(persisted)) {
    throw new IllegalStateException(
            "Unicode content changed after write/read");
}
~~~

This snippet illustrates the comparison; assign `persisted` from actual data read from a test database. If the contract permits Unicode normalization or case folding, **normalize intentionally on both sides** before comparing. Do not treat differences as acceptable merely because `LIKE` searches still match.

**For binary data**, compare with `Arrays.equals(expected, actual)` or an appropriate checksum; a checksum verifies consistency rather than explaining the root cause of corruption.

## 11. Date and time: losing offset, time zone, or fractional seconds

Temporal types fall into two semantic groups that must be separated:

- **Actual instants on the timeline:** e.g., an event occurring at a definite instant, representable as `Instant` or `OffsetDateTime` when supported by the mapping.
- **Local date/time without an attached time zone:** e.g., an appointment at `09:00` on a local calendar, representable as `LocalDateTime`, requiring additional zone information to pinpoint an instant.

JDBC 4.2 specifies mappings for several `java.time` types, though actual support depends on the driver and SQL type. A common pattern:

~~~java
LocalDate date = rs.getObject("business_date", LocalDate.class);
LocalDateTime local = rs.getObject(
        "local_event_time", LocalDateTime.class);
OffsetDateTime occurredAt = rs.getObject(
        "occurred_at", OffsetDateTime.class);
~~~

These calls assume the SQL column and driver support the corresponding mappings, such as `DATE`, `TIMESTAMP WITHOUT TIME ZONE`, and an appropriate timestamp-with-time-zone type. **Do not blindly apply `OffsetDateTime` to every `TIMESTAMP` column.**

### 11.1. Why can `LocalDateTime` lose meaning?

Consider two input strings:

~~~text
2026-11-16T09:00:00+07:00
2026-11-16T09:00:00+00:00
~~~

They share the **same displayed clock time, yet represent two instants seven hours apart**. Keeping only `2026-11-16T09:00:00` in `LocalDateTime` drops the offset information and makes it impossible to recover the two original instants.

Conversely, two different offsets can denote the **same instant**. If the system only needs an absolute instant, store/compare by instant appropriately; if you need to keep the **original user-supplied offset**, decide whether to store the offset (or zone info) separately depending on business goals.

Do not equate `OffsetDateTime` with `ZonedDateTime`: an offset like `+07:00` does not contain full regional time zone rules, such as historical or future daylight saving transitions.

### 11.2. Precision of fractional seconds

Another source of information loss is fractional seconds:

~~~text
Java value:    2026-11-16T09:00:00.123456789
SQL column:    TIMESTAMP(3)
Stored value:  may be rounded/truncated to millisecond precision by the DBMS.
~~~

If the contract requires nanoseconds, know the maximum fractional-second digits supported by the DBMS/driver and apply a rounding or rejection policy before saving.

**Do not rely on formatted display strings to evaluate information loss.** Retrieve the value as a semantically accurate temporal type and compare using `Instant`, `LocalDateTime`, or the exact components required by the contract.

### 11.3. Watch default time zones and DST

Legacy JDBC APIs such as `getTimestamp(...)` and `setTimestamp(...)`, or overloads taking `Calendar`, can depend on the default time zone/`Calendar` and how the driver interprets the SQL type. A change in JVM time zone or a daylight saving transition date can produce different results.

Write integration tests covering: UTC values, varied offsets, dates near DST transitions, and timestamps with fractional seconds. Never test conversion using only one ordinary date and conclude the whole year is safe.

## 12. Non-numeric data: Boolean, JSON, UUID, and LOBs

Beyond numeric/text/date types, several types need explicit conversion contracts:

| Data | Risk | How to verify |
| --- | --- | --- |
| `BOOLEAN`/`BIT` | DBMS/driver may represent using bits, numbers, or strings; NULL differs from false. | Read matching type; check `wasNull()` with `getBoolean()`. |
| ENUM/status | New DB value absent from Java enum; falling back to “UNKNOWN” can lose meaning. | Complete mappings, handle out-of-domain values, plan schema compatibility. |
| UUID | DBMS may store native UUID, `CHAR(36)`, or binary. | Verify format, byte order, and round-trip per DBMS/driver. |
| JSON | Large numbers may be parsed as `double`, losing digits; object fields may change. | Use parser preserving required precision; test large numbers, NULL, ordering/types per requirements. |
| `BINARY/VARBINARY/BLOB` | Byte truncation, incomplete stream reads, wrong byte-to-String encoding. | Keep proper `byte[]`/stream types, verify length/checksum and resource lifetime. |
| SQL `ARRAY` | Element type or NULL elements incompatible with desired Java array. | Check metadata, element data, and driver before converting. |

In particular, if a `BIGINT` larger than `2^53 - 1` is sent as a JavaScript number in a JSON API, digits can be lost **even after reading accurately from JDBC**. Therefore, information-loss checks must cover the full **database → Java → JSON/UI** path when business logic requires exact IDs/numbers.

For BLOB/CLOB, do not return streams or locators still tied to a closed `ResultSet`. Read all data while JDBC resources remain open, or perform a controlled copy into a caller-owned destination.

## 13. SQLWarning and errors: useful signals, but not enough

Some conversions are reported by the database/driver via `SQLException` or `SQLWarning`, but **not every information loss generates a warning**. For example, `double` approximating `0.1` is a property of binary arithmetic, not necessarily a driver error or warning.

`SQLWarning` can be attached to `Connection`, `Statement`, or `ResultSet`. You can collect them for diagnostics:

~~~java
import java.sql.SQLWarning;

public static void reportWarnings(SQLWarning warning) {
    for (SQLWarning w = warning;
         w != null;
         w = w.getNextWarning()) {

        System.out.printf("SQLState=%s, code=%d, message=%s%n",
                w.getSQLState(),
                w.getErrorCode(),
                w.getMessage());
    }
}

// Call at the appropriate point, right after the operation of interest:
reportWarnings(ps.getWarnings());
reportWarnings(connection.getWarnings());
~~~

In production, do not print raw error messages directly if they may contain sensitive data; filter/sanitize logs. Warnings may be cleared by subsequent statement/connection operations depending on driver implementation, so **read them close to the operation** being evaluated.

| Signal | Interpretation |
| --- | --- |
| `SQLException` | Operation error occurred. Inspect SQLState, vendor code, and transaction state. |
| `SQLDataException` (a subclass of `SQLException`) | Data/conversion-related error per JDBC exception hierarchy when used by the driver. |
| `SQLWarning` | Operation may have completed with a warning; investigate the reason. |
| No error/warning | **Insufficient proof** that the value was preserved accurately. Run round-trip and business-contract checks. |

Do not catch all `SQLException`s and fix them by default via string truncation or rounding. When data loss is detected, decide to **reject, convert intentionally, or widen the schema**.

## 14. Round-trip testing on a real database

To catch information loss caused by the driver or server, write **test data**, read it back, and compare against expectations.

~~~mermaid
flowchart LR
    A[Input value] --> B[Validate against contract]
    B --> C[Bind with exact type and INSERT/UPDATE in test transaction]
    C --> D[SELECT back using appropriate getter]
    D --> E{Value still accurate?}
    E -- Yes --> F[PASS]
    E -- No --> G[FAIL: measure scope of data loss]
    F --> H[Rollback test data]
    G --> H
~~~

Example test against a `conversion_probe(id VARCHAR(36) PRIMARY KEY, amount DECIMAL(10,2))` table created in a **test database**:

~~~java
import java.math.BigDecimal;
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.ResultSet;
import java.sql.SQLException;
import java.util.UUID;
import javax.sql.DataSource;

public static void assertDecimalRoundTrip(
        DataSource dataSource, BigDecimal input) throws SQLException {

    BigDecimal expected =
            DecimalConstraints.requireExact(input, 10, 2);
    String id = UUID.randomUUID().toString();

    try (Connection connection = dataSource.getConnection()) {
        if (!connection.getAutoCommit()) {
            throw new SQLException(
                    "Example requires test connection with autoCommit=true");
        }

        connection.setAutoCommit(false);
        try {
            try (PreparedStatement insert = connection.prepareStatement(
                    "INSERT INTO conversion_probe(id, amount) VALUES (?, ?)")) {

                insert.setString(1, id);
                insert.setBigDecimal(2, expected);
                insert.executeUpdate();
            }

            try (PreparedStatement select = connection.prepareStatement(
                    "SELECT amount FROM conversion_probe WHERE id = ?")) {

                select.setString(1, id);

                try (ResultSet rs = select.executeQuery()) {
                    if (!rs.next()) {
                        throw new SQLException("Test data not found");
                    }

                    BigDecimal actual = rs.getBigDecimal("amount");
                    if (actual == null
                            || expected.compareTo(actual) != 0) {
                        throw new SQLException(
                                "Round-trip DECIMAL value mismatch");
                    }
                }
            }
        } finally {
            // Roll back test data even when the check fails.
            try {
                connection.rollback();
            } finally {
                connection.setAutoCommit(true);
            }
        }
    }
}
~~~

**Significance of the example:**

- `requireExact(...)` blocks values that do not fit `DECIMAL(10,2)` before writing.
- `setBigDecimal/getBigDecimal` keeps the data path decimal-typed.
- `compareTo(...) == 0` checks numeric equality without conflating display scale.
- The transaction is rolled back so no test rows remain.

This snippet assumes the test connection is **not owned by another transaction manager** and the table already exists. When running inside a framework/connection pool, let the transaction-owning layer manage rollback and state restoration. If rollback or reset fails, the connection may no longer be trustworthy; let the pool/framework handle the error and avoid reusing that connection.

**Never run write probes against production data.** Use a test database matching the deployment environment's DBMS, schema, driver, charset settings, time zone, and SQL mode. If you only test on H2 instead of PostgreSQL/MySQL/SQL Server, you have only verified **H2**, not production's conversion rules.

### 14.1. Testing boundary data

A test suite should include:

| Group | Data to test | Purpose |
| --- | --- | --- |
| `DECIMAL(10,2)` | `0.00`, `99999999.99`, `-99999999.99`, `12.345`, `100000000.00` | Precision, scale, and sign boundaries. |
| Integers | `Integer.MAX_VALUE`, plus 1, `Long.MAX_VALUE` if valid | Detect narrowing/overflow. |
| Nullables | `NULL`, `0`, `false`, empty string | Prevent conflating defaults with missing data. |
| Unicode | Accented Vietnamese, emojis, combining characters, near-limit strings | Charset and length limits. |
| Time | Midday, near midnight, DST, nanoseconds | Offsets, time zones, precision. |
| Approximate floats | `0.1`, very large/small numbers, non-finite if applicable | Rounding error and floating-point limits. |
| Binary/LOB | Empty data, `0x00` bytes, large sizes | No truncation, no byte alteration. |

Beyond valid data, test **error handling on invalid data**: whether exceptions occur, warnings appear, the DBMS rounds silently, and transactions are affected.

## 15. Checklist for designing lossless mappings

- [ ] Know the **actual SQL type**, precision, scale, nullability, and related charset/time zone.
- [ ] Pick a **Java type with sufficient range**; do not read large `BIGINT` values as `int`.
- [ ] Use `Math.toIntExact`, `BigDecimal.intValueExact`, or range checks when narrowing numeric types.
- [ ] Use `BigDecimal` for exact decimals; never pass money through `float/double`.
- [ ] For `DECIMAL(p,s)`, verify representability without rounding via `setScale(..., UNNECESSARY)` and matching precision.
- [ ] If business rules allow rounding/truncation, define **explicit rules** with tests and monitoring.
- [ ] Distinguish SQL `NULL` from `0`/`false` using `wasNull()` or nullable Java types.
- [ ] Validate string limits against actual DBMS semantics; do not conflate UTF-16 code units, Unicode code points, and UTF-8 bytes.
- [ ] Pick temporal types based on **instant, local date-time, offset, or zone**; test fractional-second precision and DST.
- [ ] Prefer typed getters/setters rather than relying on implicit conversion via `setString`/`getString`.
- [ ] Treat `SQLException`/`SQLWarning` as diagnostic signals; **never take the absence of warnings as proof that values survived intact**.
- [ ] Run **round-trip integration tests** with boundary data on the exact deployed DBMS and driver.
- [ ] Check downstream paths after JDBC such as JSON serialization, ORM, and API clients when values must stay exact.
- [ ] Only use lossy conversions when permitted by business policy and explicitly documented.

**Key takeaway:** In JDBC, an API-level “successful” conversion does not mean **lossless**. Verify **value range, precision/scale, NULL, encoding, time zone**, and type semantics before binding or after reading. For values requiring strict exactness, pick matching Java types, apply exact conversions, verify round-trips against the target database, and treat any rounding or truncation as an explicit business decision.
