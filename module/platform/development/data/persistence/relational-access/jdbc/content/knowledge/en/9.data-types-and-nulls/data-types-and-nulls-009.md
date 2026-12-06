# Using getObject with a Target Class and Checking Support in JDBC

In the **Data Types and NULLs** chapter, when reading a column via `ResultSet`, applications often want to receive the value directly as the needed Java type: `Integer` for a nullable integer, `BigDecimal` for money, `LocalDate` for a date, or `OffsetDateTime` for a timestamp with time zone information. JDBC provides `getObject(column, Class<T>)` to **request the driver to convert the SQL value to a specific target class**, making data-mapping code clearer.

However, **not every JDBC driver supports every target class for every SQL column type**. A driver advertising support for a JDBC API version also does not guarantee that every individual conversion works. This lesson explains how to use the API properly, handle `NULL`, verify support on real drivers and databases, and prepare fallback approaches when needed.

**JDBC (Java Database Connectivity)** is the Java API for accessing relational databases. The examples below use Java, `java.sql.ResultSet`, `java.sql.DatabaseMetaData`, and `java.sql.ResultSetMetaData`; actual support depends on the Java version, driver, SQL type, and DBMS.

## 1. What is getObject with a target class used for?

`ResultSet` provides two key overloads:

```java
<T> T getObject(int columnIndex, Class<T> type) throws SQLException;
<T> T getObject(String columnLabel, Class<T> type) throws SQLException;
```

When calling it, you specify:

1. **Column to read**: 1-based `columnIndex`, or `columnLabel`, which is the SQL result column label including `AS` aliases.
2. **Target Java class**: `Integer.class`, `BigDecimal.class`, `LocalDate.class`, etc.
3. **Result**: an object of type `T` when the conversion is supported; **Java `null` if the SQL value is `NULL`**.

Example:

```java
Integer points = resultSet.getObject("points", Integer.class);
BigDecimal creditLimit = resultSet.getObject("credit_limit", BigDecimal.class);
LocalDate joinDate = resultSet.getObject("join_date", LocalDate.class);
```

When compatible with the SQL type and driver, this approach avoids manual casting from `Object` while preserving the column's `NULL` state.

### Comparing three ways to read

Suppose the `points` column is SQL `INTEGER` and allows `NULL`:

| Call | Return type | When SQL column is `NULL` | What to note |
|---|---|---|---|
| `getInt("points")` | `int` | `0` | Must call `wasNull()` right after the getter |
| `getObject("points")` | `Object` | `null` | Specific Java class is determined by the driver's default mapping |
| `getObject("points", Integer.class)` | `Integer` | `null` | Requires driver support for converting SQL type to `Integer` |

Two distinct cases stand out clearly:

```java
// When SQL points = NULL and driver supports typed getObject:
Integer unknown = resultSet.getObject("points", Integer.class); // null

// When SQL points = 0:
Integer knownZero = resultSet.getObject("points", Integer.class); // 0
```

This is the strength of wrapper classes: `Integer` can represent both a numeric value and the absence of a value, whereas `int` cannot.

## 2. Understanding Class<T> and nullable results properly

### 2.1. The target class must match the data semantics

The target class specifies **the Java type the application wants to receive**. It does not alter the database column type, does not automatically upgrade the driver, and does not guarantee the driver can convert arbitrarily.

```java
Integer quantity = rs.getObject("quantity", Integer.class);
Long orderId = rs.getObject("order_id", Long.class);
BigDecimal amount = rs.getObject("amount", BigDecimal.class);
String description = rs.getObject("description", String.class);
```

Choose a class capable of representing the full data range. For example, if SQL `BIGINT` can exceed the `Integer` range, use `Long.class`. If SQL `DECIMAL(18, 2)` holds monetary values, `BigDecimal.class` is safer than `Double.class` because it avoids binary floating-point precision loss.

**Do not use `int.class` or `boolean.class` as a default choice** when data can be `NULL`. Primitive class literals cannot represent Java `null`; the compatible, unambiguous choices are `Integer.class`, `Boolean.class`, and the other wrapper classes.

### 2.2. SQL NULL is preserved as Java null

When the driver supports `getObject(column, Class<T>)` and the corresponding conversion, if the column value is SQL `NULL`, the return value is Java `null`:

```java
Integer retries = rs.getObject("retry_count", Integer.class);

if (retries == null) {
    System.out.println("Retry count not yet recorded");
} else if (retries == 0) {
    System.out.println("Confirmed: 0 times");
} else {
    System.out.println("Retried: " + retries + " times");
}
```

For getters returning objects, comparing directly against `null` is usually sufficient; you do not need to call `wasNull()` as well to distinguish from `0` or `false`. `wasNull()` is specifically useful for getters returning primitive types, such as `getInt()`, `getLong()`, and `getBoolean()`.

A Java object field's `null` value **differs** from a query returning no rows. `ResultSet.next() == false` means **there is no record to read**; whereas a row existing with a SQL `NULL` column yields `getObject(...) == null`.

### 2.3. Do not auto-unbox a nullable value

`Integer` and `Boolean` are reference types; Java can automatically convert them to `int` or `boolean` during assignment or comparison. If the value is `null`, unboxing throws `NullPointerException`:

```java
Integer points = rs.getObject("points", Integer.class);

// Dangerous when points == null:
// int count = points;
// if (points > 0) { ... }

if (points != null && points > 0) {
    System.out.println("Points are positive");
}
```

For nullable `Boolean`, `Boolean.TRUE.equals(value)` only checks the true state; if business logic needs to distinguish `null`, `true`, and `false`, use three explicit branches.

## 3. Mapping table from SQL types to Class<T>

The table below lists Java target classes **generally appropriate** for the corresponding SQL types. Whether `getObject(column, Class<T>)` executes successfully must still be verified on the specific driver and DBMS.

| Typical SQL type | Target Java class to consider | Notes |
|---|---|---|
| `SMALLINT` | `Short.class` | Preserves small-integer range |
| `INTEGER` | `Integer.class` | Can be `null` if column is nullable |
| `BIGINT` | `Long.class` | Avoid narrowing to `Integer`, which risks overflow or conversion errors |
| `DECIMAL` / `NUMERIC` | `BigDecimal.class` | Preserves decimal precision |
| `REAL` / `FLOAT` / `DOUBLE` | `Float.class` / `Double.class` per SQL type | Has binary floating-point representation error |
| `CHAR` / `VARCHAR` | `String.class` | Supports strings; handle `NULL`/empty-string differences by DBMS |
| `BOOLEAN` / `BIT` | `Boolean.class` if DBMS has an appropriate mapping | DBMS may emulate boolean via numeric types |
| `DATE` | `LocalDate.class` | JDBC 4.2 temporal mapping; verify driver support |
| `TIME` | `LocalTime.class` | Time of day without date/time zone |
| `TIMESTAMP` | `LocalDateTime.class` | Date and time without carrying an offset in the object |
| `TIME_WITH_TIMEZONE` | `OffsetTime.class` | Only when DBMS/driver supports this SQL type and conversion |
| `TIMESTAMP_WITH_TIMEZONE` | `OffsetDateTime.class` | Stores and interprets offset according to DBMS/driver |
| `BINARY` / `VARBINARY` | `byte[].class` when supported by the driver | For large data, stream APIs are typically appropriate |

**Vendor-specific** types such as PostgreSQL `UUID`, JSON/JSONB, array types, or custom structs often have specific rules; for example, `getObject("id", UUID.class)` may work with a compatible driver, but is **not a universal guarantee for every SQL type or every DBMS**. Read driver documentation before requesting classes like `UUID.class` or custom JSON classes.

### JDBC 4.2 and java.time

JDBC 4.2 expanded support for Java 8 Date and Time API types. Example:

```java
LocalDate businessDate = rs.getObject("business_date", LocalDate.class);
LocalTime openingTime = rs.getObject("opening_time", LocalTime.class);
LocalDateTime createdAt = rs.getObject("created_at", LocalDateTime.class);
OffsetDateTime createdWithOffset =
        rs.getObject("created_with_offset", OffsetDateTime.class);
```

These classes represent different meanings:

- `LocalDate` has only a date.
- `LocalTime` has only a time of day.
- `LocalDateTime` has date and time, **carrying no offset or time zone**.
- `OffsetDateTime` has date, time, and a UTC offset; this does not mean preserving a zone ID like `Asia/Ho_Chi_Minh`.

In particular, do not assume you can read `OffsetDateTime` directly from any `TIMESTAMP` column. Check the schema, the DBMS's timestamp type, how the driver reads offsets, and business requirements. Some DBMSs store values in the session time zone or normalize timestamps rather than preserving the input offset.

## 4. Complete example: reading a DTO with typed getObject

Suppose a customer profile management application uses the table:

```sql
CREATE TABLE customer_profiles (
    profile_id      BIGINT PRIMARY KEY,
    loyalty_points  INTEGER NULL,
    credit_limit    DECIMAL(12, 2) NULL,
    joined_on       DATE NULL,
    last_seen_at    TIMESTAMP NULL,
    nickname        VARCHAR(100) NULL
);
```

To illustrate data states, two sample rows might contain the following values:

| `profile_id` | `loyalty_points` | `credit_limit` | `joined_on` | `last_seen_at` |
|---|---|---|---|---|
| `1` | `NULL` | `NULL` | `NULL` | `NULL` |
| `2` | `0` | `0.00` | Valid date | Valid timestamp |

The Java example below uses a preconfigured `DataSource`, `PreparedStatement` to avoid concatenating values into SQL, and `record` to represent the DTO. `record` requires Java 16 or later; the `java.time` API requires Java 8+. The JDBC driver must support the requested target-class conversions.

```java
import javax.sql.DataSource;
import java.math.BigDecimal;
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.ResultSet;
import java.sql.SQLException;
import java.time.LocalDate;
import java.time.LocalDateTime;
import java.util.Optional;

public final class CustomerProfileReader {

    public record Profile(
            long id,
            Integer loyaltyPoints,
            BigDecimal creditLimit,
            LocalDate joinedOn,
            LocalDateTime lastSeenAt,
            String nickname) {}

    public static Optional<Profile> findById(
            DataSource dataSource, long profileId) throws SQLException {

        String sql = "SELECT profile_id, loyalty_points, credit_limit, "
                + "joined_on, last_seen_at, nickname "
                + "FROM customer_profiles WHERE profile_id = ?";

        try (Connection connection = dataSource.getConnection();
             PreparedStatement statement =
                     connection.prepareStatement(sql)) {

            statement.setLong(1, profileId);

            try (ResultSet rs = statement.executeQuery()) {
                if (!rs.next()) {
                    // No row matching profileId.
                    return Optional.empty();
                }

                Profile profile = new Profile(
                        rs.getLong("profile_id"),
                        rs.getObject("loyalty_points", Integer.class),
                        rs.getObject("credit_limit", BigDecimal.class),
                        rs.getObject("joined_on", LocalDate.class),
                        rs.getObject("last_seen_at", LocalDateTime.class),
                        rs.getString("nickname"));

                return Optional.of(profile);
            }
        }
    }
}
```

Here, `profile_id` is a non-null primary key, so `getLong(...)` fits; the remaining columns can be `NULL`. When `loyalty_points` is `NULL`, the record's `Integer loyaltyPoints` component is `null`; if the column is actually 0, the component is `0`. For `credit_limit`, `BigDecimal` preserves exact decimal digits.

The difference between **row not found** and **row with NULL column** is clear:

```java
Optional<CustomerProfileReader.Profile> found =
        CustomerProfileReader.findById(dataSource, 1L);

if (found.isEmpty()) {
    System.out.println("Profile not found");
} else {
    Integer points = found.get().loyaltyPoints();

    if (points == null) {
        System.out.println("Profile exists but has no points yet");
    } else {
        System.out.println("Current points: " + points);
    }
}
```

`Optional.empty()` in this example represents **no record exists**. It should not be used directly as a substitute for every nullable column value when mapping entities/DTOs.

### Using column name or column index?

You can write:

```java
Integer pointsByName = rs.getObject("loyalty_points", Integer.class);
Integer pointsByIndex = rs.getObject(2, Integer.class);
```

Indices are **1-based** and depend on column order in `SELECT`. With column names, if SQL uses an alias:

```sql
SELECT loyalty_points AS points FROM customer_profiles;
```

then `rs.getObject("points", Integer.class)` uses the **column label** `points`. Do not assume drivers handle every original column-name vs. alias variant identically; choose clear aliases and use them consistently.

## 5. What happens if the driver does not support the conversion?

When a conversion is requested, the application may encounter:

- **`SQLFeatureNotSupportedException`**: the driver does not support the requested method/feature. This is a subclass of `SQLException`.
- **Other `SQLException`**: the driver cannot convert the SQL type to the desired Java class, column access error, data error, connection error, or server error.
- **`ClassCastException`** when a developer performs an improper cast on the untyped `getObject(column)` result. `getObject(column, Class<T>)` declares the expected type, though it does not make every conversion valid.

Example that can fail on a driver/DBMS not providing conversion to `LocalDate`:

```java
LocalDate joined = rs.getObject("joined_on", LocalDate.class);
```

This is a **compatibility error**, not an indication that the column is `NULL`. A normal SQL `NULL` value must be represented as Java `null` when the method supports the conversion properly.

### 5.1. Fallback for nullable numeric columns

When the driver explicitly reports typed `getObject` is unsupported, you can fall back to a primitive getter and `wasNull()`:

```java
import java.sql.ResultSet;
import java.sql.SQLException;
import java.sql.SQLFeatureNotSupportedException;

public static Integer readNullableInt(ResultSet rs, String columnLabel)
        throws SQLException {
    try {
        return rs.getObject(columnLabel, Integer.class);
    } catch (SQLFeatureNotSupportedException unsupported) {
        int value = rs.getInt(columnLabel);
        return rs.wasNull() ? null : value;
    }
}
```

`wasNull()` must be called **immediately after** `getInt(...)`; if another column is read in between, the `NULL` flag may reflect the wrong column.

Do not write:

```java
int value = rs.getInt("loyalty_points");
Integer points = value == 0 ? null : value; // Wrong: real 0 is treated as NULL.
```

### 5.2. Fallback for java.time

For standard SQL `DATE` and `TIMESTAMP` columns without offset, you can read using traditional JDBC getters and convert, if suitable for the SQL type/driver:

```java
import java.sql.ResultSet;
import java.sql.SQLException;
import java.sql.Date;
import java.sql.Timestamp;
import java.time.LocalDate;
import java.time.LocalDateTime;

public static LocalDate readNullableDate(
        ResultSet rs, String columnLabel) throws SQLException {

    Date value = rs.getDate(columnLabel);
    return value == null ? null : value.toLocalDate();
}

public static LocalDateTime readNullableTimestamp(
        ResultSet rs, String columnLabel) throws SQLException {

    Timestamp value = rs.getTimestamp(columnLabel);
    return value == null ? null : value.toLocalDateTime();
}
```

This is a conversion approach for **plain DATE/TIMESTAMP**. Do not apply it mechanically to `TIMESTAMP WITH TIME ZONE` or data requiring offset/instant preservation: how the driver converts timestamps through the JVM/session time zone can alter temporal meaning. For absolute-instant data, choose column types, Java types, and time zone policies consistently.

### 5.3. Fallbacks must be conditional

The `catch (SQLFeatureNotSupportedException ...)` pattern only handles cases where the driver **explicitly reports** the feature is unsupported. In practice, some drivers throw a generic `SQLException` when failing to convert to a specific class. In that case, inspect `SQLState`, vendor error codes, and documentation before falling back to traditional getters.

**Do not catch all `SQLException`s and silently fall back**, because that can mask genuine failures like broken connections, missing columns, or failed queries:

```java
// Do NOT do this:
// try {
//     return rs.getObject("loyalty_points", Integer.class);
// } catch (SQLException ignored) {
//     return 0; // Loses NULL and hides all errors.
// }
```

A good organization strategy is recording driver capabilities during integration testing and picking the appropriate read code upfront, rather than retrying multiple paths after every `SQLException` in production.

## 6. Checking support: what metadata helps with and what it does not

There is no universal JDBC metadata method like `supportsGetObject(Class<T>)` stating whether **every** SQL type → target Java class conversion is supported. Therefore, combine **driver information**, **actual SQL types**, and **value-reading tests**.

### 6.1. Identifying the driver, DBMS, and JDBC API level

```java
import java.sql.Connection;
import java.sql.DatabaseMetaData;

try (Connection connection = dataSource.getConnection()) {
    DatabaseMetaData meta = connection.getMetaData();

    System.out.println("Driver: " + meta.getDriverName());
    System.out.println("Driver version: " + meta.getDriverVersion());
    System.out.println("DBMS: " + meta.getDatabaseProductName());
    System.out.println("Server version: "
            + meta.getDatabaseProductVersion());
    System.out.println("JDBC API: " + meta.getJDBCMajorVersion()
            + "." + meta.getJDBCMinorVersion());
}
```

This snippet assumes `DataSource dataSource`, along with importing `javax.sql.DataSource` and `java.sql.SQLException` if placed inside a method declaring `throws SQLException`. This information helps look up documentation for the exact driver/DBMS version.

Typed `getObject(column, Class<T>)` was added in JDBC 4.1; support for mapping standard `java.time` types was expanded in JDBC 4.2. **The JDBC version number advertised by a driver is not a guarantee that every `Class<T>` conversion succeeds.**

### 6.2. Reading ResultSet column types with ResultSetMetaData

`ResultSetMetaData` helps determine what type a column returned from SQL has:

```java
import java.sql.ResultSet;
import java.sql.ResultSetMetaData;
import java.sql.SQLException;

public static void describeColumns(ResultSet rs) throws SQLException {
    ResultSetMetaData columns = rs.getMetaData();

    for (int i = 1; i <= columns.getColumnCount(); i++) {
        System.out.printf(
                "column=%s, JDBCType=%d, SQLType=%s, JavaClass=%s%n",
                columns.getColumnLabel(i),
                columns.getColumnType(i),
                columns.getColumnTypeName(i),
                columns.getColumnClassName(i));
    }
}
```

| Method | Meaning |
|---|---|
| `getColumnType(i)` | JDBC/SQL type code (match against `java.sql.Types`) |
| `getColumnTypeName(i)` | SQL type name reported by the driver |
| `getColumnClassName(i)` | Expected Java class name returned by untyped `getObject(i)` |
| `getColumnLabel(i)` | Column name/alias for label-based access |
| `isNullable(i)` | Metadata about `NULL` nullability, if provided by the driver |

**Important warning:** `getColumnClassName(i)` describes the Java type of `getObject(i)` **without a target class**. It is **not a list of `Class<T>` classes accepted by typed `getObject`**. A driver may also report nullability at the metadata level, yet actual data or `JOIN` expression results must still be checked against business rules.

### 6.3. DatabaseMetaData.getTypeInfo() and supportsConvert()

`DatabaseMetaData.getTypeInfo()` lists details of SQL types declared by the DBMS/driver. Some drivers also support:

```java
boolean sqlTypeConversion = meta.supportsConvert(
        java.sql.Types.INTEGER, java.sql.Types.BIGINT);
```

However, `supportsConvert(fromType, toType)` asks about **conversions between SQL/JDBC type codes**, not directly whether `rs.getObject("points", Integer.class)` works. Nor does `getTypeInfo()` guarantee a SQL DATE → `LocalDate` conversion on the driver in use.

Metadata should be used to **narrow down capabilities and analyze failures**, while the most reliable answer for application needs lies in testing typed getters with representative data and schemas.

## 7. Practical testing to confirm typed getObject

A meaningful test must run against the **exact SQL**, **exact SQL type**, **exact `Class<T>`**, **exact driver/DBMS**, and **nullable data**. One passing case does not guarantee all other column types succeed.

### 7.1. Table data and test cases needed

With the `customer_profiles` table in section 4, create rows containing:

- `profile_id = 1`: `loyalty_points`, `credit_limit`, `joined_on`, and `last_seen_at` are all SQL `NULL`.
- `profile_id = 2`: `loyalty_points = 0`, `credit_limit = 0.00`, and valid date/time values.
- `profile_id = 3`: `loyalty_points` is positive, `credit_limit` has fractional digits, and valid date/time values.

Having both `NULL` and a real `0` detects bugs that turn `NULL` into a default. The date/time cases verify `LocalDate.class`/`LocalDateTime.class`, while `BigDecimal` must preserve fractional digits and scale per data requirements.

### 7.2. Small JDBC verification example

The snippet below verifies the `INTEGER → Integer` conversion on a known row without modifying data:

```java
import javax.sql.DataSource;
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.ResultSet;
import java.sql.SQLException;

public static void verifyNullableInteger(
        DataSource dataSource, long id, Integer expected)
        throws SQLException {

    String sql = "SELECT loyalty_points FROM customer_profiles "
            + "WHERE profile_id = ?";

    try (Connection connection = dataSource.getConnection();
         PreparedStatement statement = connection.prepareStatement(sql)) {

        statement.setLong(1, id);
        try (ResultSet rs = statement.executeQuery()) {
            if (!rs.next()) {
                throw new IllegalStateException("Missing test data id=" + id);
            }

            Integer actual = rs.getObject("loyalty_points", Integer.class);
            if (!java.util.Objects.equals(expected, actual)) {
                throw new IllegalStateException(
                        "Conversion mismatch: expected=" + expected
                                + ", actual=" + actual);
            }
        }
    }
}
```

Once sample data is prepared:

```java
verifyNullableInteger(dataSource, 1L, null);
verifyNullableInteger(dataSource, 2L, 0);
verifyNullableInteger(dataSource, 3L, 12); // If row 3 contains exactly 12.
```

This is a read-only check that must be placed inside a suitable Java class/method with a `DataSource`. Before calling the third line, insert test data with `loyalty_points = 12`. If the conversion is unsupported, `SQLException` is a result to analyze, **not something to automatically treat as a passing test**.

### 7.3. Evaluation criteria

| Check | Expected outcome |
|---|---|
| `INTEGER NULL → Integer.class` | Java `null` |
| `INTEGER 0 → Integer.class` | Java `Integer(0)` |
| `DECIMAL 12.30 → BigDecimal.class` | Exact value `12.30` per DBMS semantics and scale |
| `DATE → LocalDate.class` | Date without shift |
| `TIMESTAMP → LocalDateTime.class` | Date and time matching column type/time configuration |
| Unsupported target class | Explicit exception, not silently using a default value |
| Query with no matching row | `rs.next() == false`, not a `null` column value |

Re-run the verification suite when upgrading the driver, Java runtime, DBMS, or changing schema/column types. If the application uses multiple `DataSource`s, test each real connection.

## 8. CallableStatement also has typed getObject

Besides `ResultSet`, `CallableStatement` has `getObject(index, Class<T>)` and `getObject(name, Class<T>)` overloads for appropriate OUT parameters. Before reading an OUT parameter, register the SQL type and execute the stored procedure/function using DBMS syntax:

```java
import java.sql.CallableStatement;
import java.sql.Types;

// Procedure call SQL here is illustrative; syntax varies by DBMS.
try (CallableStatement call =
             connection.prepareCall("{call read_customer_points(?)}")) {

    call.registerOutParameter(1, Types.INTEGER);
    call.execute();

    Integer points = call.getObject(1, Integer.class);
    // points can be null if the OUT parameter returns SQL NULL.
}
```

The example assumes procedure `read_customer_points` exists and has one `INTEGER` OUT parameter; it cannot run verbatim if the DBMS does not support that declaration/call syntax. For drivers not supporting typed getters on OUT parameters, you can read via `call.getInt(1)` followed by `call.wasNull()`, checking the flag immediately after the getter.

Most rules regarding **target class, NULL, type conversion, and driver verification** also apply to `CallableStatement`.

## 9. Common mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| Using `(Integer) rs.getObject("points")` across all DBMSs | Driver may return a different numeric class; cast fails | Use typed getter if supported, or a specific SQL getter |
| Assuming `getObject(column, Class<T>)` converts every SQL type | Throws `SQLException` or `SQLFeatureNotSupportedException` | Check mapping and test against the real DBMS |
| Using `int.class` for a nullable SQL column | Primitive cannot represent `null` | Choose `Integer.class` and handle `null` |
| Assigning nullable `Integer` directly to `int` | Risk of `NullPointerException` on unboxing | Check `null` or choose a default per business rules |
| Reading `DECIMAL` as `Double` for money | Binary floating-point rounding error | Use `BigDecimal.class` / `getBigDecimal()` |
| Reading `BIGINT` as `Integer` without checking range | Overflow or conversion error | Use `Long.class` when appropriate |
| Assuming JDBC 4.2 guarantees all drivers read `OffsetDateTime` | Some SQL types/drivers lack support | Verify column type and run integration tests |
| Using `getColumnClassName()` to decide all usable `Class<T>` types | That metadata describes the untyped getter | Test the specific conversion needed directly |
| Catching all `SQLException`s and returning `null` | Masks network/column/driver errors and corrupts data | Only fall back for clearly categorized cases |
| Confusing `rs.next() == false` with SQL `NULL` column | Fails to separate missing row from missing attribute | Handle query results and nullable attributes at separate layers |
| Calling `wasNull()` after reading another column | Checks NULL status of the wrong column | Call immediately after the relevant primitive getter |
| Treating `Timestamp` and `OffsetDateTime` as always equivalent | Can lose offset and shift the instant | Use SQL/Java types matching time zone requirements |

## 10. Self-check exercises

**Question 1.** Why can `Integer points = rs.getObject("points", Integer.class)` be preferable to `int points = rs.getInt("points")` when the SQL column allows `NULL`?

**Answer:** `Integer` can hold Java `null` corresponding to SQL `NULL`, whereas `getInt()` returns `0` for SQL `NULL` and requires `wasNull()` to distinguish it from a real 0, provided the driver supports typed `getObject`.

**Question 2.** When `getObject("joined_on", LocalDate.class)` fails with `SQLFeatureNotSupportedException`, what can you do?

**Answer:** Check the driver/DBMS documentation; if the column is a standard `DATE`, you can read `java.sql.Date date = rs.getDate("joined_on")` and use `date == null ? null : date.toLocalDate()`.

**Question 3.** Does `ResultSetMetaData.getColumnClassName(i)` prove `rs.getObject(i, LocalDate.class)` will work?

**Answer:** No. That metadata describes the Java class for untyped `getObject(i)`; support for converting to a specific `Class<T>` must be verified separately.

**Question 4.** If a driver advertises JDBC 4.2, can you conclude every date/time column in every DBMS supports `OffsetDateTime.class`?

**Answer:** No. You must consider the exact SQL type, how the DBMS handles time zones, the driver, and practical testing.

**Question 5.** Should you catch all `SQLException`s when calling a typed getter and return `null` to avoid interrupting the application?

**Answer:** No. `SQLException` may indicate connection failure, wrong column name, or unconvertible data; silently returning `null` hides errors and breaks business logic.

**Question 6.** A query returns no rows. Does `getObject(...)` return `null` to indicate “not found”?

**Answer:** No. You must call `rs.next()`; if it returns `false`, there is no row to read. Only call getters when the cursor is positioned on a valid row.

**Question 7.** What does `rs.getObject("price", BigDecimal.class)` avoid compared to `rs.getDouble("price")`?

**Answer:** `BigDecimal` preserves exact decimal values per the data/driver and can hold `null`, whereas `double` is a binary floating-point type that cannot hold `null` and has representation error.

**Question 8.** When the same typed getter works on a development machine but fails after a driver upgrade on a server, what information should be collected?

**Answer:** Java runtime version, actual driver name/version in use, DBMS/server version, SQL type from `ResultSetMetaData`, requested `Class<T>`, `SQLState`/vendor error code, and test results on the target server.

## 11. Key takeaways

`getObject(column, Class<T>)` is a clear way to request the **exact target Java class** when reading data from JDBC, while preserving SQL `NULL` as Java `null` for appropriate reference types. Pick the class based on **SQL type and business logic**, verify **actual driver support** with metadata, documentation, and integration tests, and use traditional getters with `wasNull()` or controlled date/time conversion fallbacks when needed. Preserving both data types and `NULL` semantics helps the Java layer avoid silent bugs when working with relational databases.
