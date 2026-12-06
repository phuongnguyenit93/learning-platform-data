# Handling Overflow and Converting Between Numeric Types in JDBC

## 1. Why Can Accessing Numeric Data Produce Incorrect Results?

An order management application written in Java uses **JDBC (Java Database Connectivity)** to access a relational database. The product table stores selling prices, stock quantities, revenue, and IDs. When querying, the program must convert values from SQL types to Java types; when writing, the conversion happens in the reverse direction.

Suppose the `order_total` column stores the monetary amount `123456789012.34`, and a developer reads it using `ResultSet.getInt(...)`. A Java `int` integer cannot represent that value. Depending on the SQL type, the JDBC driver, and the requested conversion, the program might throw a `SQLException`, lose the fractional part, or produce an unexpected result. If `double` is used to handle money, binary approximation can introduce errors even without range overflow.

Three issues must be clearly separated:

1. **Overflow:** the value or calculation result falls outside the representable range of the target type.
2. **Loss of precision or fractional digits:** the conversion keeps the value in range but rounds, truncates fractional digits, or converts from an exact decimal number to a binary approximation.
3. **Incorrect data semantics:** `NULL` is read as `0`, an unsigned number exceeds the signed type limit, or an automatic conversion depends on the database/driver.

When using JDBC, you need to understand **the SQL type in the database, the intermediate type handled by the driver, and the Java type received by the application**. You cannot conclude something is safe just because the SQL statement ran without error.

## 2. Three Layers of Numeric Value Conversion

```mermaid
flowchart LR
    A[(SQL Column: BIGINT / DECIMAL / DOUBLE)] --> B[JDBC driver]
    B --> C[ResultSet getter / getObject]
    C --> D[Java Type: long / BigDecimal / double]
    D --> E[Business calculation]
    E --> F[PreparedStatement setter]
    F --> B
    B --> A
```

On the read side, `ResultSet` provides methods such as `getInt()`, `getLong()`, `getDouble()`, `getBigDecimal()`, and `getObject()`. On the write side, `PreparedStatement` provides `setInt()`, `setLong()`, `setDouble()`, `setBigDecimal()`, and `setObject()`.

Safety is not merely whether a getter returns a value. A result must simultaneously satisfy **sufficient range, sufficient precision, correct data semantics, and proper `NULL` handling**.

For example, monetary prices with fractional parts usually require a `DECIMAL`/`NUMERIC` column and `BigDecimal`. An integer counter that fits within 32-bit limits can use `INTEGER`/`int`; a `BIGINT` key controlled within the signed 64-bit range can use `long`.

## 3. Common SQL Numeric Types and Corresponding Java Types

| SQL Type | Common Java Type | What to Check |
| --- | --- | --- |
| `SMALLINT` | `short` or `int` | Does the value fit within the Java type's range? |
| `INTEGER` / `INT` | `int` or `long` | Is there a risk of sums/counters exceeding 32 bits? |
| `BIGINT` | `long` | Can the column contain unsigned values exceeding `Long.MAX_VALUE`? |
| `TINYINT` if supported by DBMS | `byte`, `short`, or `int` | Signed/unsigned behavior depends on the DBMS. |
| `DECIMAL(p,s)` / `NUMERIC(p,s)` | `BigDecimal` | Precision, scale, value range, and rounding rules. |
| `REAL` | `float` | An approximate floating-point type; has binary rounding errors. |
| `FLOAT` / `DOUBLE PRECISION` | `double` or `float` depending on DBMS/driver | Type names, precision, and mapping may vary. |

The mappings above are **design guidelines**, not a guarantee that every DBMS has the same ranges and implementation. For instance, MySQL has `UNSIGNED` variants, whereas PostgreSQL does not apply the same unsigned integer type model to regular integer columns. A DBMS may also extend how it handles `NUMERIC` or special values.

**Ranges of common Java integer types:**

| Java Type | Bits | Minimum Value | Maximum Value |
| --- | ---: | ---: | ---: |
| `byte` | 8 | -128 | 127 |
| `short` | 16 | -32,768 | 32,767 |
| `int` | 32 | -2,147,483,648 | 2,147,483,647 |
| `long` | 64 | -9,223,372,036,854,775,808 | 9,223,372,036,854,775,807 |

A number in an SQL column larger than these limits cannot be represented accurately by a smaller Java type. If values can exceed 64 bits, consider a `NUMERIC`/`DECIMAL` column with a large enough range, read it with `BigDecimal`, and then use `BigInteger` after verifying the number is an integer.

## 4. Where Can Overflow Occur?

Overflow can appear at four points:

| Point | Example | How to Handle |
| --- | --- | --- |
| **At the DBMS on write** | Writing `100000` into `DECIMAL(7,2)`, where the value has six integer digits while the column allows at most five. | Validate precision/scale in the application, keep constraints in the DB, and handle SQL errors. |
| **In an SQL expression** | Adding/multiplying integer values produces a result exceeding the range used by the DBMS for calculation. | Use sufficiently wide types, cast intentionally, and test on the target DBMS. |
| **When JDBC reads/casts** | Reading a `BIGINT` column containing 3,000,000,000 using `getInt()`. | Read with `getLong()` or the appropriate exact type; do not rely on out-of-range conversion behavior. |
| **In Java code** | Adding two large `int` values or casting `long` to `int`. | Use `Math.addExact`, `Math.multiplyExact`, `Math.toIntExact`, or `BigDecimal`/`BigInteger`. |

Not all drivers report errors the same way when encountering out-of-range values during conversion. Therefore, **avoid requesting conversions that the target type cannot represent**, even if a test driver appears to return a result.

SQL example illustrating the issue:

```sql
CREATE TABLE invoices (
    id BIGINT PRIMARY KEY,
    item_count INTEGER NOT NULL,
    amount DECIMAL(7, 2) NOT NULL
);

-- DECIMAL(7,2) has at most 5 digits before the decimal point.
-- 99999.99 fits the range; 100000.00 exceeds that range.
```

The DBMS may throw an error, round, or apply another conversion rule depending on the operation and configuration. The application must have **explicit data acceptance rules**, rather than relying on the database to automatically fix invalid values.

## 5. `getInt()` Is Not a Safe Choice for Every Integer Column

Suppose the `ledger` table has a `total_units BIGINT` column, and one row stores `3000000000` (three billion). This value is within the `long` range but exceeds `Integer.MAX_VALUE`.

```java
String sql = "SELECT total_units FROM ledger WHERE id = ?";

try (PreparedStatement statement = connection.prepareStatement(sql)) {
    statement.setLong(1, ledgerId);

    try (ResultSet result = statement.executeQuery()) {
        if (result.next()) {
            // Not recommended: BIGINT column can exceed int range.
            int units = result.getInt("total_units");
            System.out.println(units);
        }
    }
}
```

Using `getInt()` asks the driver to convert the source data to `int`. When the value is out of range, the program may encounter a conversion error or an unsuitable result depending on the implementation. The right choice when the data range is guaranteed to be within signed 64-bit:

```java
long units = result.getLong("total_units");
```

If an external interface or API requires `int`, check whether the value can be narrowed **after reading it properly**:

```java
long units = result.getLong("total_units");
int unitsForLegacyApi = Math.toIntExact(units);
```

`Math.toIntExact(long)` throws `ArithmeticException` if the value cannot be represented as an `int`, instead of silently truncating bits. That way, the application can report a business data error instead of quietly producing an incorrect number.

Example with the same value:

```java
long large = 3_000_000_000L;

int unsafe = (int) large;
System.out.println(unsafe); // -1294967296: bits have been truncated.

int checked = Math.toIntExact(large); // ArithmeticException.
```

**Difference to note:** this is a cast **in Java**; do not assume the JDBC driver will truncate bits the same way Java's `(int)` expression does. SQL-to-Java conversion details belong to the JDBC contract and the driver's implementation.

## 6. Binary Floating-Point vs. Exact Decimal Numbers

The `float`/`double` types use approximate binary representation. Many familiar decimal values such as `0.1` cannot be represented exactly as finite binary floating-point numbers.

```java
double result = 0.1 + 0.2;
System.out.println(result); // Typically 0.30000000000000004.
```

If you use `DOUBLE` in the database and `getDouble()` in Java, **errors may already occur in the source data**, and original decimal precision cannot be restored by converting to `BigDecimal` after reading.

For monetary amounts, taxes, or rates requiring deterministic decimal precision, commonly use:

- SQL: `DECIMAL(p,s)` or `NUMERIC(p,s)` with designed precision and scale.
- Java: `java.math.BigDecimal`.
- JDBC: `ResultSet.getBigDecimal(...)` and `PreparedStatement.setBigDecimal(...)`.

```java
BigDecimal a = new BigDecimal("0.1");
BigDecimal b = new BigDecimal("0.2");
BigDecimal sum = a.add(b);

System.out.println(sum); // 0.3.
```

Construct `BigDecimal` from a **decimal string** when you want to preserve the exact written value. `new BigDecimal(0.1)` takes the binary approximation of `double` and can yield an unexpectedly long decimal string. `BigDecimal.valueOf(0.1)` uses the string representation of `double`, but constructing directly from a reliable decimal source is still clearer.

Do not use `double` as a substitute for `BigDecimal` just because the value to be stored has two decimal places.

## 7. Precision and Scale of `DECIMAL(p,s)`

`DECIMAL(p,s)` describes a decimal number with:

- **Precision `p`:** total number of significant decimal digits allowed by the type.
- **Scale `s`:** number of fractional digits configured for the type.
- For common types where `0 <= s <= p`, the integer part has at most `p - s` digits.

Examples:

| SQL Type | Integer Digits | Fractional Digits | In-Range Example | Out-of-Range Example |
| --- | ---: | ---: | --- | --- |
| `DECIMAL(7,2)` | 5 | 2 | `99999.99` | `100000.00` |
| `DECIMAL(12,2)` | 10 | 2 | `1234567890.12` | `12345678901.12` |
| `DECIMAL(10,4)` | 6 | 4 | `123456.7890` | `1234567.0000` |

DBMSs may have different limits for `p`, `s`, default declarations, and rounding or error behavior when input fractional digits exceed the scale. Therefore, do not infer from the name `DECIMAL` that writing any arbitrary value will automatically behave as intended.

For example, to store a **non-negative price** in a `DECIMAL(7,2)` column, the application can validate beforehand:

```java
import java.math.BigDecimal;
import java.math.RoundingMode;

public final class PriceRules {
    private static final BigDecimal MAX_PRICE =
            new BigDecimal("99999.99");

    public static BigDecimal validate(BigDecimal value) {
        if (value == null) {
            throw new IllegalArgumentException("Gia khong duoc null");
        }

        // Only accept values represented exactly with 2 fractional digits.
        BigDecimal normalized =
                value.setScale(2, RoundingMode.UNNECESSARY);

        if (normalized.signum() < 0 || normalized.compareTo(MAX_PRICE) > 0) {
            throw new IllegalArgumentException("Gia vuot gioi han DECIMAL(7,2)");
        }
        return normalized;
    }
}
```

`RoundingMode.UNNECESSARY` requires changing the scale **without discarding any non-zero digits**; if rounding is needed, Java throws `ArithmeticException`. For instance, `12.345` is rejected because it cannot be represented exactly with two fractional digits, whereas `12.340` can become `12.34` without losing value.

In business cases that allow rounding, choose an explicit rule such as `HALF_EVEN` or `HALF_UP`, rather than assuming the database, driver, and Java share the same rounding behavior.

```java
BigDecimal raw = new BigDecimal("1.005");
BigDecimal rounded = raw.setScale(2, RoundingMode.HALF_EVEN);
System.out.println(rounded); // 1.00.
```

The appropriate rule depends on accounting policies, tax regulations, and currency units. All boundary comparisons must account for **negative values, zero, and post-rounding values** if the data field allows them.

## 8. Reading `DECIMAL` and Converting to Integer Types Safely

Converting from `BigDecimal` to an integer type can lose fractional digits or overflow the range:

```java
BigDecimal amount = new BigDecimal("123.99");

long truncated = amount.longValue();
System.out.println(truncated); // 123: fractional part lost.

long exact = amount.longValueExact(); // ArithmeticException.
```

Methods such as `longValue()` and `intValue()` **do not guarantee an exact conversion**. For checked conversions:

- `intValueExact()` requires an integer within the `int` range.
- `longValueExact()` requires an integer within the `long` range.
- `toBigIntegerExact()` requires no fractional part.

Example of an SQL `NUMERIC` column containing an integer outside the signed 64-bit range:

```java
BigDecimal source = new BigDecimal("9223372036854775808");

// Cannot be represented by long.
// long invalid = source.longValueExact(); // ArithmeticException.

BigInteger exactInteger = source.toBigIntegerExact();
System.out.println(exactInteger);
```

The example above requires `import java.math.BigInteger;`. The JDBC layer uses `getBigDecimal()` to read an exact SQL decimal column; `BigInteger` is created in Java when the application needs arbitrarily large integers and has verified the fractional part using `toBigIntegerExact()`.

**Do not use `getDouble()` and then cast to `long`** to read large IDs or counters. `double` has finite precision, so it cannot accurately represent all 64-bit integers; casting can also lose other information.

## 9. Writing Numbers via `PreparedStatement`: Choosing Setters Intentionally

Given the table:

```sql
CREATE TABLE product_prices (
    product_id BIGINT PRIMARY KEY,
    unit_price DECIMAL(7,2) NOT NULL
);
```

The following Java code updates the product price and requires the value to satisfy application rules:

```java
import java.math.BigDecimal;
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.SQLException;

public final class ProductPriceWriter {
    public static void updatePrice(
            Connection connection, long productId, BigDecimal newPrice)
            throws SQLException {
        BigDecimal checkedPrice = PriceRules.validate(newPrice);

        String sql =
                "UPDATE product_prices SET unit_price = ? WHERE product_id = ?";
        try (PreparedStatement statement = connection.prepareStatement(sql)) {
            statement.setBigDecimal(1, checkedPrice);
            statement.setLong(2, productId);

            if (statement.executeUpdate() != 1) {
                throw new SQLException("Khong tim thay san pham");
            }
        }
    }
}
```

`setBigDecimal()` expresses the intent to write an exact decimal value, while `setLong()` fits an ID confirmed to be within signed 64-bit limits. The database must still **enforce constraints on the server side**: Java-side validation does not prevent invalid data coming from other applications or standalone SQL statements.

`PreparedStatement.setObject(...)` can also accept numeric Java types, and some overloads allow specifying `java.sql.Types`/target SQL type. However, specific type inference and conversion may depend on the driver. With a known schema, **explicit setters** communicate intent clearly and avoid certain ambiguous conversions.

Example with a nullable decimal column:

```java
if (price == null) {
    statement.setNull(1, java.sql.Types.DECIMAL);
} else {
    statement.setBigDecimal(1, price);
}
```

When sharing code across multiple DBMSs, check target type support and how the driver maps `NUMERIC`/`DECIMAL` on each target DBMS.

## 10. Java Calculations Can Also Overflow Before Writing to SQL

Even when the SQL column is wide enough, the data sent to the database may already be wrong **right inside the Java calculation**:

```java
int max = Integer.MAX_VALUE;
int incorrect = max + 1;
System.out.println(incorrect); // -2147483648: signed integer overflow.
```

This is fixed-width integer behavior in Java, not a JDBC bug. For calculations that require overflow detection, use the `Exact` methods:

```java
int checkedSum = Math.addExact(Integer.MAX_VALUE, 1);
// ArithmeticException.

long checkedTotal = Math.multiplyExact(3_000_000_000L, 4L);
// 12000000000, within long range.
```

Other useful methods include `Math.subtractExact(...)`, `Math.incrementExact(...)`, and `Math.toIntExact(...)`. They can throw `ArithmeticException`; the application should translate the error into an appropriate business message at the necessary boundary.

For monetary calculations or decimal arithmetic, use `BigDecimal.add()`, `subtract()`, `multiply()`, and `divide()`:

```java
BigDecimal price = new BigDecimal("199.90");
BigDecimal quantity = BigDecimal.valueOf(3);
BigDecimal total = price.multiply(quantity);
System.out.println(total); // 599.70.
```

`BigDecimal.divide(...)` can throw `ArithmeticException` if the decimal result is non-terminating and no suitable scale or `MathContext` is provided. For example, `BigDecimal.ONE.divide(new BigDecimal("3"))` has no finite decimal result; choose a rounding policy if the business division allows it.

## 11. `NULL` Is Not Zero

With primitive getters such as `getInt()` and `getLong()`, when the SQL column is `NULL`, JDBC returns **the default value 0** and lets you check via `ResultSet.wasNull()`.

```java
long units = rows.getLong("reserved_units");
if (rows.wasNull()) {
    System.out.println("Chua co so luong dat truoc");
} else {
    System.out.println("So luong: " + units);
}
```

**Call `wasNull()` immediately after the getter being checked.** Another getter executed beforehand can update the `NULL` read state, making the conclusion for the earlier column unreliable.

For decimal values, `getBigDecimal(...)` returns `null` when the SQL column is `NULL`:

```java
BigDecimal discount = rows.getBigDecimal("discount");
if (discount == null) {
    // No discount level stored in the DB.
}
```

Clearly distinguish three states: **missing value (`NULL`)**, **zero value**, and **invalid data due to overflow or conversion**. Using `COALESCE(col, 0)` in SQL is only appropriate if business rules genuinely treat `NULL` as 0.

## 12. Unsigned Integers and Oversized `BIGINT`

Java does not have a **64-bit unsigned** primitive integer type equivalent to the full range of `BIGINT UNSIGNED` in some DBMSs. Values larger than `Long.MAX_VALUE` cannot be stored intact in a signed `long`.

Example:

```java
BigDecimal unsignedValue =
        new BigDecimal("18446744073709551615");

// This positive value is larger than Long.MAX_VALUE.
BigInteger exact = unsignedValue.toBigIntegerExact();
```

The range and how a driver reports/reads unsigned types depend on the DBMS. Do not assume every SQL `BIGINT` maps completely to `long`. If the application must support large unsigned values, explicitly design the data domain type, use `BigInteger` or `BigDecimal` with proper checks, and verify the JDBC mapping with the target driver.

Do not arbitrarily combine `Long.parseUnsignedLong(...)` with casts or getters to "patch" out-of-range data; Java methods can operate on unsigned bit representations, but **storage, comparison, and data transfer through JDBC must still remain semantically consistent**.

## 13. Using Metadata to Detect Types and Limits

`ResultSetMetaData` describes the columns of **the query result**:

```java
import java.sql.ResultSet;
import java.sql.ResultSetMetaData;
import java.sql.SQLException;

public final class NumericColumnInspector {
    public static void inspect(ResultSet rows) throws SQLException {
        ResultSetMetaData meta = rows.getMetaData();

        for (int column = 1; column <= meta.getColumnCount(); column++) {
            System.out.printf(
                "Column=%s, type=%d, typeName=%s, precision=%d, scale=%d%n",
                meta.getColumnLabel(column),
                meta.getColumnType(column),
                meta.getColumnTypeName(column),
                meta.getPrecision(column),
                meta.getScale(column)
            );
        }
    }
}
```

The methods:

- `getColumnType(int)` returns the JDBC type code (related to `java.sql.Types`).
- `getColumnTypeName(int)` returns the type name reported by the driver/DBMS.
- `getPrecision(int)` reports precision according to the metadata contract.
- `getScale(int)` reports scale when meaningful.
- `isSigned(int)` indicates whether the column is reported as signed.

For the whole database, `DatabaseMetaData.getTypeInfo()` can provide information about the types supported by the driver/DBMS. **Metadata still has limitations:** an SQL expression like `SUM(amount)`, `CAST(...)`, or an arithmetic function may have a result type different from the source column type; drivers may also report incomplete values depending on the DBMS.

Therefore, treat metadata as **exploratory information to choose a conversion path**, and use actual tests to confirm range, precision, and data behavior.

## 14. Handling JDBC Errors When Values Are Out of Range

Writing or reading out-of-range numeric values can cause the DBMS/driver to throw `SQLException`. Some conversion errors may carry **SQLState `22003`** (numeric value out of range) per SQLState conventions, but **not every driver or DBMS reports the same code**. Type conversion, rounding, data loss, or invalid value errors may also use vendor-specific error codes.

```java
try (PreparedStatement statement = connection.prepareStatement(sql)) {
    statement.setBigDecimal(1, amount);
    statement.executeUpdate();
} catch (SQLException error) {
    System.err.println("SQLState: " + error.getSQLState());
    System.err.println("Vendor code: " + error.getErrorCode());
    System.err.println("Message: " + error.getMessage());
    throw error;
}
```

`SQLDataException` is a subclass of `SQLException` used for certain data errors. `DataTruncation` also represents situations where data is truncated; depending on the operation and driver, it may be reported as an exception or a warning. Therefore, when deep diagnosis is needed, inspect the exception chain (`getNextException()`), warnings reported by the driver, and vendor documentation. **Do not treat the absence of an exception as proof that no precision was lost.**

If inside a transaction, handle errors at the transaction boundary: a failed `INSERT` or `UPDATE` may require rolling back and retrying the entire business operation as dictated by the DBMS. Do not continue committing partial updates if correctness requires all steps to succeed.

In logs, record sufficient technical context such as operation name, expected type, precision/scale, and SQLState, but **do not log passwords or sensitive data**. For monetary errors, prefer a clear business message rather than returning raw database error strings to users.

## 15. Complete Example: Reading and Updating Monetary Amounts Accurately

Suppose the following table exists:

```sql
CREATE TABLE product_prices (
    product_id BIGINT PRIMARY KEY,
    unit_price DECIMAL(7,2) NOT NULL
);

INSERT INTO product_prices (product_id, unit_price)
VALUES (1, 1250.50);
```

Repository code accepts a `DataSource` and reads prices with `BigDecimal`, preserving decimal semantics:

```java
import java.math.BigDecimal;
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.ResultSet;
import java.sql.SQLException;
import java.util.Optional;
import javax.sql.DataSource;

public final class ProductPriceRepository {
    private final DataSource dataSource;

    public ProductPriceRepository(DataSource dataSource) {
        this.dataSource = dataSource;
    }

    public Optional<BigDecimal> findPrice(long productId) throws SQLException {
        String sql =
                "SELECT unit_price FROM product_prices WHERE product_id = ?";

        try (Connection connection = dataSource.getConnection();
             PreparedStatement statement = connection.prepareStatement(sql)) {
            statement.setLong(1, productId);

            try (ResultSet rows = statement.executeQuery()) {
                if (!rows.next()) {
                    return Optional.empty();
                }
                BigDecimal price = rows.getBigDecimal("unit_price");
                if (price == null) {
                    throw new SQLException("Gia tri unit_price bat ngo la NULL");
                }
                return Optional.of(price);
            }
        }
    }

    public void updatePrice(long productId, BigDecimal requestedPrice)
            throws SQLException {
        BigDecimal checked = PriceRules.validate(requestedPrice);
        String sql =
                "UPDATE product_prices SET unit_price = ? WHERE product_id = ?";

        try (Connection connection = dataSource.getConnection();
             PreparedStatement statement = connection.prepareStatement(sql)) {
            statement.setBigDecimal(1, checked);
            statement.setLong(2, productId);
            if (statement.executeUpdate() != 1) {
                throw new SQLException("Khong tim thay product_id");
            }
        }
    }
}
```

This example uses `PriceRules` from earlier; the table has a `NOT NULL` constraint, a unique primary key, and assumes `DataSource` is configured with an appropriate JDBC driver. `Optional.empty()` indicates **no row was found**, while a `NULL` `unit_price` (contradicting the schema) is an error handled separately. `try-with-resources` closes the result set, statement, and connection according to their lifecycle.

When `DataSource` uses a connection pool, `Connection.close()` usually returns the handle to the pool. Validation in Java is an additional check layer; actual precision/scale constraints are still enforced by the DBMS.

## 16. Numeric Type Conversion Test Matrix

Before concluding a JDBC mapping is safe, test both normal and boundary cases:

| Case | Sample Value | Expectation to Verify |
| --- | --- | --- |
| `INTEGER` column, read `getInt()` | `2147483647` | Accurately reads the upper bound of `int`. |
| `BIGINT` column, read `getLong()` | `3000000000` | Correctly reads a value exceeding `int` that fits in `long`. |
| Narrowing `long` → `int` | `3000000000` | `Math.toIntExact` must reject it. |
| `DECIMAL(7,2)` column | `99999.99` | Stored and read accurately within range. |
| `DECIMAL(7,2)` column | `100000.00` | Must not be silently stored as an incorrect value. |
| Price with three fractional digits | `12.345` | Application handles it according to the defined rounding or rejection policy. |
| Decimal converted to `long` | `123.99` | `longValueExact()` rejects it because of the fractional part. |
| Nullable column | `NULL` | Not confused with 0; use `wasNull()`/`getBigDecimal()`. |
| Unsigned value outside `long` range | `18446744073709551615` | Use a representable type and conversion path; verify driver behavior. |
| `DOUBLE` data | `0.1 + 0.2` | Note binary error; do not use for exact monetary requirements. |

This is a **test plan**, not a PASS result. Actual results may differ depending on the database, JDBC driver, SQL mode, and schema. For systems supporting multiple DBMSs, run the same test cases on each supported version combination.

## 17. Misconceptions to Avoid

| Misconception | Correct Understanding |
| --- | --- |
| “SQL `BIGINT` can always be read by Java `int`.” | `int` only has 32 bits; `BIGINT` values can exceed its range. |
| “`double` is accurate enough because display only shows two decimal digits.” | `double` uses binary approximation and does not guarantee decimal accuracy. |
| “Converting `double` to `BigDecimal` restores the original data.” | Errors may have already occurred before the conversion. |
| “`BigDecimal.longValue()` guarantees the integer does not overflow.” | It can truncate fractional parts or information; use `longValueExact()`. |
| “`getLong()` returning 0 means the database stores 0.” | It could be SQL `NULL`; `wasNull()` is required. |
| “`DECIMAL(7,2)` can hold 7 digits before the decimal point.” | It holds at most 5 integer digits in standard configurations. |
| “Using `setBigDecimal()` means the database will accept any number.” | The database still enforces precision, scale, and constraints. |
| “JDBC always reports overflow errors with SQLState 22003.” | Error reporting and specific codes depend on the driver/DBMS. |

## 18. Practice Exercises and Self-Check Questions

### Exercise 1: Fix Narrowing Type Bug

The following snippet reads a quantity from a `BIGINT` column and converts it to `int`:

```java
int count = result.getInt("total_units");
```

Replace it with `getLong()`, use `Math.toIntExact()` only where an API strictly requires `int`, and handle `ArithmeticException` according to business logic. Test with values `2147483647`, `2147483648`, and `3000000000`.

### Exercise 2: Design Prices with Precision/Scale

Given a `DECIMAL(7,2)` column and values `12.34`, `12.345`, `99999.99`, `100000.00`, `-1.00`. Write a Java method using `BigDecimal` to accept **non-negative prices** and reject numbers not represented exactly with two fractional digits. Then change the policy to `HALF_EVEN` rounding and explain the business impact.

### Exercise 3: Handle `NULL` and Large Data

Create a test table with a nullable `BIGINT` column and a `DECIMAL(20,0)` column. Write a query that uses `getLong()`, `wasNull()`, and `getBigDecimal().toBigIntegerExact()` appropriately. Test with a value exceeding `Long.MAX_VALUE` in the `DECIMAL(20,0)` column on the target driver.

### Self-Check Questions

1. **Where can overflow occur in a JDBC flow?** In SQL calculations, driver conversions during read/write, and Java calculations or casts.
2. **When should you use `getBigDecimal()` instead of `getDouble()`?** For SQL decimal data requiring decimal accuracy such as money, taxes, or accounting figures.
3. **What is the difference between `longValue()` and `longValueExact()`?** The `Exact` version rejects fractional parts or values outside the `long` range, whereas the regular version can lose information.
4. **How many integer digits at most does `DECIMAL(7,2)` have?** Five, according to standard decimal configuration for precision 7 and scale 2.
5. **Why call `wasNull()` immediately after `getLong()`?** Primitive getters return 0 for SQL `NULL`, so you need to check the status of the read just performed.
6. **Does `PreparedStatement.setBigDecimal()` guarantee the DBMS will not round or throw an error?** No. The DBMS still determines conversion rules and column limits.
7. **How can you inspect numeric type metadata?** Use `ResultSetMetaData.getColumnType()`, `getPrecision()`, `getScale()`, `isSigned()`, and test boundary values.

When working with numbers in JDBC, choose **Java types matching the SQL value range**, use `BigDecimal` for exact decimal data, validate narrowing conversions before performing them, and do not conflate `NULL` with 0. Rules for precision, scale, rounding, and overflow errors must be defined at the business layer, enforced as database constraints, and verified with test cases on the actual driver/DBMS.
