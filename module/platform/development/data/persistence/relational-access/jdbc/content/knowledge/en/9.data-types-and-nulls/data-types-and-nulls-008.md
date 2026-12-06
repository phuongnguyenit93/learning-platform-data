# Specifying Explicit Types When the JDBC Driver Cannot Infer Them

## 1. Why do JDBC parameters sometimes need explicit type declarations?

**JDBC (Java Database Connectivity)** is the Java API for accessing relational databases through drivers. When using `PreparedStatement`, the application writes SQL with `?` placeholders and passes values via `setInt()`, `setString()`, `setObject()`, or other setters.

In simple cases, the driver has enough information to determine the type:

```java
String sql = "SELECT id FROM account WHERE id = ?";
try (PreparedStatement statement = connection.prepareStatement(sql)) {
    statement.setLong(1, accountId);
    try (ResultSet rs = statement.executeQuery()) {
        while (rs.next()) {
            System.out.println(rs.getLong("id"));
        }
    }
}
```

Assuming `account.id` is a `BIGINT` column, `setLong(1, accountId)` clearly states the Java value type to transmit. The SQL statement also provides context: the parameter is compared against a column whose type is already defined in the schema.

Problems arise when **the Java value does not specify a SQL type**, **the SQL statement does not provide clear enough context**, or **the driver does not support inferring a given mapping**. Common situations:

- Passing `null` with `setObject(index, null)`: there is no Java object from which to infer a type.
- The SQL contains `SELECT ?`, `COALESCE(?, ?)`, or complex expressions lacking a clear target type.
- Passing a Java type that can be stored in SQL in multiple ways, such as date/time, UUID, JSON, enum, or DBMS-defined types.
- A table uses `DECIMAL`, `TIMESTAMP WITH TIME ZONE`, or `VARBINARY`, yet the driver chooses a default type different from the desired column type.
- The driver and database version do not fully support `setObject(index, value)` inference for a given object class.

In such cases, the application may need to **specify the SQL type explicitly at bind time** using `setNull(index, sqlType)` or `setObject(index, value, targetSqlType)`. If the SQL parser itself needs an explicit type right inside the expression, you may need `CAST(? AS ...)` using the DBMS syntax.

> **Principle:** a value's Java type, parameter's SQL type, and target column's SQL type are related, but the driver does not always infer them accurately. The type passed must be based on **the schema and business meaning**, never chosen arbitrarily just to silence an error.

## 2. Three sources of information the driver uses to determine type

```mermaid
flowchart TD
    A[Java value] --> D[JDBC driver parameter mapping]
    B[JDBC setter: setString, setNull, setObject] --> D
    C[SQL context and column schema] --> E[Database SQL parser]
    D --> E
    E --> F[Type checking and conversion]
    F --> G[SQL statement execution]
```

The following example illustrates levels of explicitness:

```java
// Explicit Java type: long.
statement.setLong(1, 42L);

// Let driver infer from the Java class of value.
statement.setObject(2, someValue);

// Explicitly declare SQL type for NULL.
statement.setNull(3, java.sql.Types.VARCHAR);

// Explicitly declare target SQL type for an object.
statement.setObject(4, someValue, java.sql.Types.DECIMAL);
```

This assumes `statement` is an open `PreparedStatement` and the parameter positions exist. Calling `setObject(index, value)` is convenient when a Java object maps unambiguously under JDBC; however, when `value == null` or the object type lacks a driver-supported mapping, use an overload with a target type.

JDBC numbers parameters starting from **1**. If a SQL statement has two `?` markers, positions `1` and `2` must be bound separately; the same Java value appearing twice in SQL still counts as **two distinct parameters**.

## 3. `setNull(index, sqlType)`: the standard way to pass a typed SQL `NULL`

`null` in Java is a null reference; **SQL `NULL` is a special value of a typed SQL expression**. In many contexts, the database still needs to know whether it is `VARCHAR NULL`, `INTEGER NULL`, or `DATE NULL` to parse the expression.

JDBC provides:

```java
void setNull(int parameterIndex, int sqlType) throws SQLException;
```

The `sqlType` parameter is a type code defined in `java.sql.Types`.

```java
String sql = """
        UPDATE customer_profile
           SET nickname = ?, loyalty_points = ?, birthday = ?
         WHERE customer_id = ?
        """;

try (PreparedStatement statement = connection.prepareStatement(sql)) {
    statement.setNull(1, java.sql.Types.VARCHAR);
    statement.setNull(2, java.sql.Types.INTEGER);
    statement.setNull(3, java.sql.Types.DATE);
    statement.setLong(4, customerId);

    int updated = statement.executeUpdate();
    System.out.println("Updated rows: " + updated);
}
```

The example assumes `nickname`, `loyalty_points`, and `birthday` allow `NULL` and have types `VARCHAR`, `INTEGER`, and `DATE` respectively. If a column has a `NOT NULL` constraint, passing SQL `NULL` can still be rejected by the database; explicit typing **does not bypass schema constraints**.

### Choosing `sqlType` by target column

| Target SQL column | Common `Types` code | How to bind NULL |
| --- | --- | --- |
| `VARCHAR` | `Types.VARCHAR` | `setNull(index, Types.VARCHAR)` |
| `CHAR` | `Types.CHAR` | `setNull(index, Types.CHAR)` |
| `INTEGER` | `Types.INTEGER` | `setNull(index, Types.INTEGER)` |
| `BIGINT` | `Types.BIGINT` | `setNull(index, Types.BIGINT)` |
| `DECIMAL(p, s)` | `Types.DECIMAL` | `setNull(index, Types.DECIMAL)` |
| `BOOLEAN` | `Types.BOOLEAN` | `setNull(index, Types.BOOLEAN)` |
| `DATE` | `Types.DATE` | `setNull(index, Types.DATE)` |
| `TIME` | `Types.TIME` | `setNull(index, Types.TIME)` |
| `TIMESTAMP` | `Types.TIMESTAMP` | `setNull(index, Types.TIMESTAMP)` |
| `TIMESTAMP WITH TIME ZONE` | `Types.TIMESTAMP_WITH_TIMEZONE` | `setNull(index, Types.TIMESTAMP_WITH_TIMEZONE)` if supported by driver |
| `BLOB` | `Types.BLOB` | `setNull(index, Types.BLOB)` |

These are **standard JDBC SQL type codes**, which does not mean every DBMS supports every type identically. For example, `BOOLEAN` may be implemented differently across products; some drivers may map special types to `Types.OTHER`.

### Why shouldn't you just use `setObject(index, null)`?

```java
// May lack sufficient information for the driver or database:
statement.setObject(1, null);

// Explicit about the SQL type:
statement.setNull(1, java.sql.Types.VARCHAR);

// Also declares target type, subject to driver contract:
statement.setObject(1, null, java.sql.Types.VARCHAR);
```

`setObject(index, null)` may work when the DBMS infers the type from the target column position, but can fail in complex expressions or with drivers requiring an explicit SQL type. `setObject(index, null, Types.VARCHAR)` is a target-typed overload; when you only intend to pass `NULL`, **`setNull(index, Types.VARCHAR)` expresses that intent more clearly**.

Some setters such as `setString(index, null)` are supported by drivers and can produce the right result; however, when deliberately passing SQL `NULL`, using `setNull` clarifies the target type and avoids relying on inference from a null argument.

## 4. `setObject(index, value, targetSqlType)` for non-NULL values

When a value is non-null but default mapping may not fit, `PreparedStatement` provides the overload:

```java
void setObject(int index, Object value, int targetSqlType)
        throws SQLException;
```

`targetSqlType` specifies **the SQL type the application wants the driver to convert the value into**, rather than relying solely on `value`'s Java class. Example:

```java
import java.math.BigDecimal;
import java.sql.PreparedStatement;
import java.sql.Types;

// Assumes statement is open and SQL has 3 matching parameters.
statement.setObject(1, new BigDecimal("1250.75"), Types.DECIMAL);
statement.setObject(2, 19, Types.INTEGER);
statement.setObject(3, "NEW", Types.VARCHAR);
```

This snippet illustrates type guidance and does not claim the driver can always convert every Java-class → SQL-type pair. If the Java type and SQL type are incompatible, the driver may throw `SQLException`. Keep the Java type aligned with business semantics; for instance, for money, use `BigDecimal` instead of `double` to avoid binary rounding errors.

### Overloads using `SQLType` and `JDBCType`

Since **JDBC 4.2 (Java 8)**, there are overloads accepting `java.sql.SQLType`:

```java
import java.sql.JDBCType;

statement.setObject(1, new BigDecimal("1250.75"),
                    JDBCType.DECIMAL);
statement.setObject(2, "ACTIVE", JDBCType.VARCHAR);
```

`JDBCType` is an enum implementing `SQLType` for standard JDBC types. This avoids memorizing many `Types` constants, though **the driver must still support the overload and corresponding conversion**. Some older drivers or versions may throw `SQLFeatureNotSupportedException` on the `SQLType` overload; in that case, consider using the `int targetSqlType` overload if supported by the driver with the same semantics.

JDBC also has an overload accepting a `scaleOrLength` parameter:

```java
statement.setObject(1, new BigDecimal("123.456"),
                    java.sql.Types.DECIMAL, 2);
```

For numeric types like `DECIMAL`/`NUMERIC`, the last argument is **scale** (digits after the decimal point) per the JDBC contract; rounding/conversion and validity still depend on the driver, SQL column, and actual precision/scale. **Do not replace business validation and rounding logic with a `scaleOrLength` argument assuming all drivers behave identically.**

## 5. Complete example: updating multiple nullable columns with explicit types

Suppose a table has these columns:

```sql
CREATE TABLE customer_profile (
    customer_id    BIGINT PRIMARY KEY,
    nickname       VARCHAR(100) NULL,
    loyalty_points INTEGER NULL,
    credit_limit   DECIMAL(12, 2) NULL,
    birthday       DATE NULL
);
```

`NULL` syntax and data types may vary across DBMSs. The Java example below uses **Java 17+** with `record` and a configured `DataSource`:

```java
import java.math.BigDecimal;
import java.sql.Connection;
import java.sql.Date;
import java.sql.PreparedStatement;
import java.sql.SQLException;
import java.sql.Types;
import java.time.LocalDate;
import java.util.Objects;
import javax.sql.DataSource;

public final class CustomerProfileRepository {
    public record ProfileChange(
            long customerId,
            String nickname,
            Integer loyaltyPoints,
            BigDecimal creditLimit,
            LocalDate birthday) {
    }

    private final DataSource dataSource;

    public CustomerProfileRepository(DataSource dataSource) {
        this.dataSource = Objects.requireNonNull(dataSource);
    }

    public int updateProfile(ProfileChange change) throws SQLException {
        Objects.requireNonNull(change);
        String sql = """
                UPDATE customer_profile
                   SET nickname = ?,
                       loyalty_points = ?,
                       credit_limit = ?,
                       birthday = ?
                 WHERE customer_id = ?
                """;

        try (Connection connection = dataSource.getConnection();
             PreparedStatement statement = connection.prepareStatement(sql)) {

            if (change.nickname() == null) {
                statement.setNull(1, Types.VARCHAR);
            } else {
                statement.setString(1, change.nickname());
            }

            if (change.loyaltyPoints() == null) {
                statement.setNull(2, Types.INTEGER);
            } else {
                statement.setInt(2, change.loyaltyPoints());
            }

            if (change.creditLimit() == null) {
                statement.setNull(3, Types.DECIMAL);
            } else {
                statement.setBigDecimal(3, change.creditLimit());
            }

            if (change.birthday() == null) {
                statement.setNull(4, Types.DATE);
            } else {
                statement.setDate(4, Date.valueOf(change.birthday()));
            }

            statement.setLong(5, change.customerId());
            return statement.executeUpdate();
        }
    }
}
```

In this example, each nullable column is bound **using a strongly typed setter**; when the Java value is `null`, the code uses `setNull` with the matching type. The caller passes `ProfileChange`, while the repository handles JDBC details.

Invocation:

```java
CustomerProfileRepository.ProfileChange change =
        new CustomerProfileRepository.ProfileChange(
                101L,
                null,                         // nickname -> VARCHAR NULL
                20,                           // INTEGER
                new BigDecimal("1000.00"),    // DECIMAL
                null                          // birthday -> DATE NULL
        );

int updated = repository.updateProfile(change);
```

This assumes `repository` has been created from an environment-appropriate `DataSource`. The update returns the affected row count; `0` may mean no record matched the `WHERE` clause. Column names, string lengths, precision/scale, and `CHECK`/`NOT NULL` constraints are still governed by the schema.

**Design point to note:** this model interprets `null` as “write SQL `NULL` into the column”. In a partial-update API (PATCH), `null` might mean “clear value”, whereas “field omitted” means “keep unchanged”; those two states must be modeled separately at the API layer. Explicit type binding cannot resolve that business ambiguity.

## 6. Using a helper for nullable fields

When there are many nullable columns, binding logic can be extracted into a helper. A simple approach still requires **the caller to pass the target SQL type**:

```java
import java.sql.PreparedStatement;
import java.sql.SQLException;

static void setNullable(
        PreparedStatement statement,
        int index,
        Object value,
        int targetSqlType) throws SQLException {

    if (value == null) {
        statement.setNull(index, targetSqlType);
    } else {
        statement.setObject(index, value, targetSqlType);
    }
}
```

Usage with types supported by the driver:

```java
setNullable(statement, 1, nickname, java.sql.Types.VARCHAR);
setNullable(statement, 2, loyaltyPoints, java.sql.Types.INTEGER);
setNullable(statement, 3, creditLimit, java.sql.Types.DECIMAL);
```

The helper handles **selecting the JDBC overload**; it does not inspect the schema itself and does not guarantee every type pair converts. For special types or cases needing exact control—such as `LocalDate`, `OffsetDateTime`, or large streams—dedicated setters can be easier to control. For DBMSs with custom `JSON`/`UUID` types, do not use a generic helper assuming `Types.VARCHAR` will always work.

### Do not use `Types.NULL` for all fields

`Types.NULL` is a JDBC type code, **not a shortcut replacing the type of every nullable column**. If the column is `INTEGER`, use `Types.INTEGER`; if the column is `DATE`, use `Types.DATE`. The type code should reflect **the parameter's type in the SQL expression**. Using `Types.NULL` or `Types.OTHER` across all fields may still leave the driver/database without enough information.

## 7. SQL statements that do not reveal the type: `COALESCE`, `CASE`, and `CAST`

A driver can infer a parameter type from a column:

```sql
INSERT INTO account (display_name) VALUES (?);
```

However, in expressions like:

```sql
SELECT COALESCE(?, ?);
```

when **both values are `NULL` and there is no target column**, the database may lack a basis to decide the expression's type. Calling only `setObject(1, null)` and `setObject(2, null)` makes the situation even more ambiguous.

You can declare the type at bind time:

```java
String sql = "SELECT COALESCE(?, ?)";
try (PreparedStatement statement = connection.prepareStatement(sql)) {
    statement.setNull(1, java.sql.Types.VARCHAR);
    statement.setString(2, "Guest");

    try (ResultSet rs = statement.executeQuery()) {
        if (rs.next()) {
            System.out.println(rs.getString(1));
        }
    }
}
```

Depending on the driver/DB, typed binding may still not suffice for the SQL parser to pick a type in every context. In those cases, use an **explicit SQL cast** if the syntax is supported:

```sql
SELECT COALESCE(CAST(? AS VARCHAR(100)), ?);
```

`CAST(? AS VARCHAR(100))` gives the database a target type right inside the SQL statement. That operates at the **SQL parsing layer**, while `setNull(index, Types.VARCHAR)` handles typing at the **JDBC binding layer**. The two mechanisms complement each other but are not identical.

Another example: a query containing `CASE WHEN ? IS NULL THEN ...` can leave the parameter type undetermined because `?` is not compared directly to a specific column. Check the required types of each `CASE` branch and the parameter; you may need to rewrite the condition or use `CAST`.

**Do not wrap indexed columns in `CAST` indiscriminately.** Applying transformations to a **column** (e.g., `CAST(indexed_column AS ...)`) can impair index usage. When needed, prefer binding the right type or casting **the parameter**; check the execution plan on the target DBMS.

## 8. Filtering for `NULL` differs from binding a `NULL` value

Passing a typed `NULL` does not alter SQL's **three-valued logic**:

```sql
-- Wrong if trying to find rows where nickname is NULL:
SELECT customer_id FROM customer_profile WHERE nickname = ?;
```

If `?` is bound with `NULL`, the expression `nickname = NULL` evaluates to `UNKNOWN`, not `TRUE`, so it does not select `nickname IS NULL` rows as intended.

The correct SQL to find null values:

```sql
SELECT customer_id
FROM customer_profile
WHERE nickname IS NULL;
```

When a filter value can be `null`, the application can choose between two predefined SQL statements:

```java
String sql = nickname == null
        ? "SELECT customer_id FROM customer_profile "
            + "WHERE nickname IS NULL"
        : "SELECT customer_id FROM customer_profile "
            + "WHERE nickname = ?";

try (PreparedStatement statement = connection.prepareStatement(sql)) {
    if (nickname != null) {
        statement.setString(1, nickname);
    }
    try (ResultSet rs = statement.executeQuery()) {
        while (rs.next()) {
            System.out.println(rs.getLong("customer_id"));
        }
    }
}
```

Choosing the SQL based on the `null` branch here is **selecting between two fixed structures**; dynamic values are still bound via `PreparedStatement`. Do not concatenate user-supplied values directly into SQL.

Some applications write `WHERE (? IS NULL OR nickname = ?)`. This requires binding **two independent positions** and can make the first parameter's type hard to infer on some drivers/DBs; it can also hinder query optimization. Choose the SQL phrasing and parameter typing based on actual SQL behavior, especially for optional filters or large tables.

## 9. Date/time types: choose the right semantics before binding

Dates and times are prone to bugs when Java and SQL represent different concepts:

| Meaning | Appropriate Java type | Target SQL type | Illustrative binding |
| --- | --- | --- | --- |
| Calendar date without time | `LocalDate` | `DATE` | `setDate(index, Date.valueOf(value))` |
| Time of day | `LocalTime` | `TIME` | `setTime(index, Time.valueOf(value))` |
| Local date and time | `LocalDateTime` | `TIMESTAMP` | `setTimestamp(index, Timestamp.valueOf(value))` |
| Instant with UTC offset | `OffsetDateTime` | `TIMESTAMP WITH TIME ZONE` if supported by DB/driver | `setObject(index, value, JDBCType.TIMESTAMP_WITH_TIMEZONE)` |

Example:

```java
import java.sql.JDBCType;
import java.sql.PreparedStatement;
import java.sql.SQLException;
import java.sql.Types;
import java.time.OffsetDateTime;

static void bindCreatedAt(
        PreparedStatement statement,
        int index,
        OffsetDateTime createdAt) throws SQLException {

    if (createdAt == null) {
        statement.setNull(index, Types.TIMESTAMP_WITH_TIMEZONE);
    } else {
        statement.setObject(
                index, createdAt, JDBCType.TIMESTAMP_WITH_TIMEZONE);
    }
}
```

`JDBCType.TIMESTAMP_WITH_TIMEZONE` is part of JDBC 4.2; verify the driver and actual column type. **Do not force `OffsetDateTime` into a `VARCHAR` string just to make the driver accept it** when the schema needs temporal values with proper semantics. If the DBMS does not support `TIMESTAMP WITH TIME ZONE`, the application must define an explicit instant and time zone storage convention and convert cleanly; do not pick types based solely on Java class names.

For `Instant`, `ZonedDateTime`, and other temporal types, direct support via `setObject` differs across drivers. Check driver capabilities or convert explicitly to a driver-supported type while preserving the application's time zone rules.

## 10. Vendor-specific types: UUID, JSON, enum, and DB-defined types

Not every SQL type has a direct mapping like `VARCHAR`/`INTEGER`. For instance, a UUID can be stored as:

- A native `UUID` type in certain DBMSs.
- `CHAR(36)` holding the character representation of the UUID.
- `BINARY(16)` holding 16 bytes.

These three options differ in column type and binding method. If the schema uses `CHAR(36)`, the application can pass `uuid.toString()` via `setString()`; if using `BINARY(16)`, convert consistently to `byte[]` and use `setBytes()`; if using a native `UUID` type, consult the driver's contract for `setObject` and the target type published by the driver.

Example illustrating a DBMS's native UUID type:

```java
java.util.UUID id = java.util.UUID.randomUUID();

// Some drivers support UUID directly; others require a target type
// or a vendor-specific object.
statement.setObject(1, id);
```

The code above works only if the driver supports mapping `UUID` to the target column. When the driver reports it cannot infer the type, there is no **universal** `Types.OTHER` or `Types.VARCHAR` option across all DBs. Choose the binding method based on **the actual DDL and driver documentation**, and test both non-null values and `NULL`.

JDBC has a `setNull(index, sqlType, typeName)` overload useful for certain user-defined/structured types:

```java
// Syntax template; typeName must be a type name accepted by the driver/DB.
statement.setNull(1, java.sql.Types.STRUCT, "MY_CUSTOM_TYPE");
```

Do not copy `MY_CUSTOM_TYPE` into another environment or assume this overload is the standard way for every `UUID`/`JSON`. `JSON`, JSONB, database enums, arrays, intervals, and structured types have different mapping rules across DBMSs. Some cases require driver-specific APIs/type descriptors or server-specific `CAST(? AS ...)` syntax.

### Risks of using `setString()` for everything

`setString()` passes a **string value**. If the target column is numeric, temporal, or JSON, the database *might* support implicit conversion, but not every driver/DB accepts it. Implicit conversions can alter semantics, cause format errors, or affect execution plans. **Choose the setter closest to the business/target SQL type** and convert only intentionally.

## 11. Can you rely on `ParameterMetaData` to auto-discover types?

JDBC provides `ParameterMetaData` to query parameter details:

```java
import java.sql.Connection;
import java.sql.ParameterMetaData;
import java.sql.PreparedStatement;
import java.sql.SQLException;

static void inspectParameters(Connection connection) throws SQLException {
    String sql = "UPDATE customer_profile "
            + "SET loyalty_points = ? WHERE customer_id = ?";

    try (PreparedStatement statement = connection.prepareStatement(sql)) {
        ParameterMetaData metadata = statement.getParameterMetaData();
        for (int index = 1; index <= metadata.getParameterCount(); index++) {
            System.out.println("Parameter " + index + ": "
                    + metadata.getParameterTypeName(index));
        }
    }
}
```

Some drivers return helpful information, but **not every driver can accurately determine parameter types for every SQL statement before execution**. A method may throw `SQLFeatureNotSupportedException`, throw `SQLException`, or return generic information like an unknown type.

Therefore, for repositories with a known schema, **declare SQL types in mapping code from the schema/contract**, rather than depending entirely on `ParameterMetaData` to infer types at runtime. Use metadata for diagnostics when supported by the driver, or to build discovery tools with explicit fallback handling.

Distinction:

| Metadata API | Source | Purpose |
| --- | --- | --- |
| `DatabaseMetaData` | `Connection.getMetaData()` | Driver/DB capabilities, tables, columns, and advertised SQL types |
| `ParameterMetaData` | `PreparedStatement.getParameterMetaData()` | Parameters of a prepared SQL statement |
| `ResultSetMetaData` | `ResultSet.getMetaData()` | Column types/labels in a query's result |

`ResultSetMetaData` is not a direct substitute for input parameter SQL types; it describes **result columns**, which do not always indicate the types of input `?` markers.

## 12. Error handling and correctness checks

When a driver cannot identify a type or convert a value, you typically receive `SQLException`. Symptoms can include:

- The driver cannot infer the type of a parameter at a given position.
- The server cannot determine the type of a `NULL` expression.
- The Java value cannot be converted to the target SQL type.
- Number out of column range or `DECIMAL` mismatched with precision/scale.
- Explicit type used but unsupported by the driver/DB.
- Forgot to bind a parameter or bound the wrong index.
- `NULL` data violating a `NOT NULL` constraint.

### Reading useful error details

```java
try {
    // Bind parameters and execute SQL statement.
} catch (SQLException error) {
    System.err.println("SQLState: " + error.getSQLState());
    System.err.println("Vendor code: " + error.getErrorCode());
    System.err.println("JDBC exception: "
            + error.getClass().getName());
    throw error;
}
```

This is an illustrative `catch` block and must be inside a method declaring `throws SQLException`. Error messages vary by driver. When logging, avoid exposing passwords, tokens, personal data, or full sensitive parameter values.

An effective troubleshooting process:

1. Verify **`?` marker positions** and corresponding setters, since indices start at 1.
2. Read the column's **DDL or schema contract**; check SQL type, `NULLABLE`, precision, scale, and length limits.
3. Check the value's actual Java class, including `null`.
4. For `null`, use the appropriate `setNull(index, Types.X)` instead of letting the driver infer from a null reference.
5. For objects with multiple mappings, try the `setObject(..., targetSqlType)` overload or a dedicated setter, per driver support.
6. If SQL context remains ambiguous, consider `CAST(? AS target_type)` or rewriting the expression.
7. Test against the **real driver and server**; never conclude that a trick working on one DB has the same semantics on all DBs.

### Do not fix type errors by concatenating values into SQL

If `PreparedStatement` reports an unknown type, **do not replace `?` with direct string concatenation from input**. That can introduce SQL injection, escaping bugs, and date/time formatting discrepancies. The proper fix is correcting the bind type, schema, or SQL structure per the driver contract.

## 13. Common misconceptions

| Misconception | Accurate understanding |
| --- | --- |
| “Java `null` automatically tells the DB which kind of `NULL` it is” | `null` carries no concrete class; it often needs a target SQL type |
| “`setObject(index, null)` is always equivalent to `setNull(index, Types.X)`” | The driver/DB may require an explicit SQL type |
| “Every nullable column is bound with `Types.NULL`” | Use the column/parameter's actual SQL type code |
| “For a `DATE` column, `setString()` with a date string is enough” | Implicit conversion depends on the DB; use an explicit date setter/type |
| “`setObject(..., JDBCType.X)` is guaranteed compatible with every driver” | JDBC 4.2 provides the API, but the driver must still implement and support the conversion |
| “`ParameterMetaData` always reports types before execution” | Information may be missing, unsupported, or inaccurate |
| “`CAST` is always needed” | Many queries have clear column types where typed binding is sufficient |
| “`setNull` bypasses `NOT NULL`” | Schema constraints are still enforced |
| “Binding `NULL` into `= ?` finds `IS NULL` rows” | SQL uses three-valued logic; an `IS NULL` condition is required |
| “`Types.OTHER` works for all UUID/JSON values” | Vendor-specific types depend on the DBMS and driver |
| “Once typed, oversized or malformed data needs no testing” | You must still test bounds, scale, time zones, and constraints |

## 14. Practice exercises

**Exercise 1 – Fix a `NULL` binding bug.** Given:

```java
String sql = "UPDATE customer_profile SET nickname = ? "
        + "WHERE customer_id = ?";
PreparedStatement ps = connection.prepareStatement(sql);
ps.setObject(1, null);
ps.setLong(2, 100L);
```

Switch position 1 to `setNull(1, Types.VARCHAR)`, explain why `Types.VARCHAR` fits based on the schema, and add `try-with-resources` to close the statement.

**Exercise 2 – Three nullable types.** Write a method updating `price DECIMAL(10,2) NULL`, `quantity INTEGER NULL`, and `available_since DATE NULL`. For each field, use the corresponding setter when present and `setNull` with the matching `Types` code when absent.

**Exercise 3 – Distinguish data from SQL conditions.** Explain why `WHERE nickname = ?` with a `NULL` parameter is not equivalent to `WHERE nickname IS NULL`. Write the branch selecting the appropriate SQL statement when the user wants to find empty/null names.

**Exercise 4 – Ambiguous type.** Test `SELECT COALESCE(?, ?)` on a test database with two `null` parameters. Compare three approaches: `setObject(index, null)`; `setNull(index, Types.VARCHAR)`; and using `CAST(? AS VARCHAR(100))` in SQL. Record the results and driver/DB version without assuming all DBMSs behave the same.

**Exercise 5 – Vendor-specific type.** Pick a UUID/JSON column in your current DBMS. Write an integration test for both a non-`NULL` value and SQL `NULL`, read it back with `ResultSet`, and compare with the original data. Explain the SQL type, JDBC setter, and how the driver recognizes the type.

**Exercise 6 – Metadata.** Call `PreparedStatement.getParameterMetaData()` on a query with `?`; if the driver lacks full support, state what the application should rely on to pick the right `Types.X` at bind time.

## 15. Key takeaways when building JDBC repositories

When passing nullable values or data whose type is difficult to infer, determine **the target SQL type from the schema first**, then pick the appropriate JDBC setter:

1. Non-null value, familiar type: prefer specific setters like `setLong`, `setString`, `setBigDecimal`, `setDate`.
2. `null` value: use `setNull(index, Types.X)` with the actual intended SQL type code.
3. Value with multiple possible conversions: consider `setObject(index, value, targetSqlType)` or `JDBCType.X` if supported by the driver.
4. SQL expression lacking type context: add properly formatted `CAST` or rewrite the SQL, checking execution plan impact.
5. UUID/JSON/enum/user-defined types: follow the driver and DBMS contract; test both real values and `NULL`.

**Core mindset:** `PreparedStatement` only separates **SQL syntax** from **bound values**. To transmit data accurately and reliably between Java and a relational database, the application sometimes must also explicitly state **the SQL type that the value represents**, especially when the value is `NULL` or the driver cannot infer it completely.
