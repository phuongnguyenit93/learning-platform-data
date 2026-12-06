# Assessing SQL Syntax Portability and JDBC Escape Syntax

## 1. When a Java Application Must Run on Multiple DBMSs

Suppose an ordering system written in Java initially uses PostgreSQL. The next customer requires running the same application on MySQL or SQL Server. The Java code using **JDBC (Java Database Connectivity)** still calls `Connection`, `PreparedStatement`, and `ResultSet`, yet SQL statements that run fine on PostgreSQL may fail or produce different results on the new DBMS.

For example, PostgreSQL and MySQL commonly use `LIMIT 10 OFFSET 20` for pagination. SQL Server uses `ORDER BY ... OFFSET 20 ROWS FETCH NEXT 10 ROWS ONLY`. PostgreSQL has `ILIKE` for case-insensitive string matching, whereas search syntax and semantics across other DBMSs are not identical.

**Portability** must be evaluated across multiple layers:

| Aspect | Question to Answer |
| --- | --- |
| **Java API** | Does the code still use standard JDBC types and methods when switching drivers? |
| **SQL syntax** | Can the new DBMS parse the statement, or can the JDBC driver translate the syntax? |
| **Semantics** | Does the same input data produce results matching business requirements? |
| **Operations** | Do transactions, privileges, timeouts, connection limits, and performance meet requirements? |

JDBC standardizes **how Java sends SQL, receives results, and manages connections/transactions**. It is not a universal compiler from every SQL dialect to every other dialect. One tool that helps reduce syntax differences is **JDBC escape syntax**.

## 2. How Do Common SQL, SQL Dialects, and JDBC Escapes Differ?

| Style | Example | Meaning |
| --- | --- | --- |
| Common SQL | `SELECT id FROM products WHERE price > 0 ORDER BY id` | Supported by many DBMSs, though still dependent on schema and data types. |
| SQL dialect | PostgreSQL `ON CONFLICT`, MySQL `ON DUPLICATE KEY UPDATE`, SQL Server `TOP` | Syntax or features specific to a DBMS and version. |
| JDBC escape syntax | `{fn UCASE(name)}`, `{d '2026-01-01'}` | Notation defined by JDBC for the driver to process or translate. |
| Parameter marker | `?` in `PreparedStatement` | Placeholder for **values** passed from Java, not table names, column names, or SQL keywords. |

For instance, the following snippet uses standard JDBC APIs:

```java
String sql = "SELECT id, name FROM products WHERE id = ?";

try (PreparedStatement statement = connection.prepareStatement(sql)) {
    statement.setLong(1, productId);
    try (ResultSet rows = statement.executeQuery()) {
        if (rows.next()) {
            System.out.println(rows.getString("name"));
        }
    }
}
```

The Java code only depends on JDBC interfaces, yet the query still requires the `products` table, `id` and `name` columns, and read privileges on the target database. **Syntactically valid SQL also does not guarantee identical results**: collation, type-casting rules, `NULL`, Unicode, timezones, or transactions can introduce semantic differences.

## 3. JDBC Escape Syntax: What Does the Driver Do with Curly Braces?

JDBC escape syntax uses **curly-brace `{...}`** constructs and specified keywords. When escape processing is enabled, the driver can recognize these constructs and translate them into corresponding SQL expressions for the target DBMS, if supported.

```mermaid
flowchart LR
    A[Java Application] --> B[SQL with JDBC escapes]
    B --> C[JDBC driver]
    C --> D[DBMS-compatible SQL]
    D --> E[(Database)]
    E --> F[Result or SQLException]
    F --> A
```

Example:

```sql
SELECT {fn UCASE(name)} AS uppercase_name
FROM products
WHERE created_on >= {d '2026-01-01'};
```

Depending on the driver, `UCASE` may be translated into the DBMS's corresponding function call and the date literal may be formatted in the target syntax. You cannot know the exact translated output from curly braces alone; verify against driver capabilities.

| Escape Form | Purpose | Example |
| --- | --- | --- |
| `{fn function(arguments)}` | Scalar function. | `{fn UCASE(name)}` |
| `{d 'yyyy-mm-dd'}` | Date literal. | `{d '2026-01-01'}` |
| `{t 'hh:mm:ss'}` | Time literal. | `{t '09:30:00'}` |
| `{ts 'yyyy-mm-dd hh:mm:ss'}` | Timestamp literal; may include fractional seconds. | `{ts '2026-01-01 09:30:00.125'}` |
| `{escape 'c'}` | Specifies the escape character for `LIKE`. | `LIKE 'A!_%' {escape '!'}` |
| `{oj ...}` | Outer join. | `{oj p LEFT OUTER JOIN c ON p.category_id = c.id}` |
| `{call procedure(...)}` | Calls a stored procedure. | `{call update_stock(?, ?)}` |
| `{? = call function(...)}` | Calls a routine with a return value slot. | `{? = call calculate_tax(?)}` |

**Limitation:** these constructs do not cover all of SQL. Nor is a driver required to support every function, data type, and routine variant that might appear in an application.

## 4. Scalar Functions with `{fn ...}`

DBMSs may use different function names or syntax. JDBC specifies escape function names across string, numeric, date/time, and system categories:

```sql
SELECT
    id,
    {fn UCASE(name)} AS upper_name,
    {fn LENGTH(name)} AS name_length
FROM products
WHERE id = ?;
```

Other examples:

```sql
SELECT {fn ABS(delta)} FROM inventory_changes;
SELECT {fn CONCAT(first_name, last_name)} FROM customers;
```

These statements illustrate **JDBC escape notation**; do not claim every driver supports every example. A driver may map `UCASE` to the DBMS's function name, yet string length, case folding, `NULL`, and Unicode behavior can still depend on the DBMS or collation.

To inspect which functions the driver **declares** it supports, query `DatabaseMetaData`:

- `getStringFunctions()`: string functions.
- `getNumericFunctions()`: numeric functions.
- `getTimeDateFunctions()`: date/time functions.
- `getSystemFunctions()`: system functions.

These methods return function names as a **comma-separated string**. Metadata results are a starting point, but you must execute queries with the right data types and compare outputs to verify actual support.

## 5. Escaping Date, Time, and Timestamp Literals

DBMSs may have different literal syntax or rules for casting strings to date/time values. JDBC provides three forms:

```sql
-- DATE: date
SELECT id FROM orders WHERE order_date = {d '2026-01-01'};

-- TIME: time of day
SELECT id FROM schedules WHERE starts_at >= {t '09:30:00'};

-- TIMESTAMP: date and time
SELECT id FROM audit_events
WHERE created_at < {ts '2026-01-01 09:30:00.125'};
```

The tables above are assumed to exist to illustrate syntax. The driver may translate the escape, yet the DBMS still decides how to compare the literal with the column type. **Timestamps without timezone information** need clear conventions at the business layer; escapes do not attach timezones automatically.

For date/time values originating from the application, using strongly typed parameters is usually preferable to embedding literals in SQL:

```java
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.ResultSet;
import java.sql.SQLException;
import java.time.LocalDate;

public final class OrdersFromDate {
    public static void run(Connection connection, LocalDate from)
            throws SQLException {
        String sql = "SELECT id FROM orders WHERE order_date >= ? ORDER BY id";

        try (PreparedStatement statement = connection.prepareStatement(sql)) {
            // JDBC 4.2: drivers must support java.time mapping.
            statement.setObject(1, from);
            try (ResultSet rows = statement.executeQuery()) {
                while (rows.next()) {
                    System.out.println(rows.getLong("id"));
                }
            }
        }
    }
}
```

With drivers that do not yet support `LocalDate` via `setObject`, `statement.setDate(1, java.sql.Date.valueOf(from))` can be used for `DATE` columns. Specific design is needed for `TIMESTAMP`, `TIMESTAMP WITH TIME ZONE`, and which timezone timestamps are interpreted in.

## 6. Escaping Wildcard Characters `%` and `_` in `LIKE`

In SQL, `%` normally matches any sequence of characters and `_` matches any single character. When searching for **literal `%` or `_` characters in data**, the application must represent them as ordinary characters.

For example, to find product codes starting with the two characters `A_`, where `_` is a literal character:

```sql
SELECT id, code
FROM products
WHERE code LIKE 'A!_%' {escape '!'};
```

In the pattern `A!_%`, the `!` before `_` indicates that `_` is not a wildcard, while the trailing `%` remains a wildcard. If the prefix comes from a user, **bind an escaped pattern** rather than concatenating SQL directly:

```java
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.ResultSet;
import java.sql.SQLException;

public final class ProductPrefixSearch {
    public static void run(Connection connection, String prefix)
            throws SQLException {
        if (prefix == null) {
            throw new IllegalArgumentException("Prefix must not be null");
        }
        String sql = "SELECT id, code FROM products "
                   + "WHERE code LIKE ? {escape '!'} ORDER BY id";
        String pattern = escapeLike(prefix) + "%";

        try (PreparedStatement statement = connection.prepareStatement(sql)) {
            statement.setString(1, pattern);
            try (ResultSet rows = statement.executeQuery()) {
                while (rows.next()) {
                    System.out.println(rows.getString("code"));
                }
            }
        }
    }

    private static String escapeLike(String value) {
        return value.replace("!", "!!")
                    .replace("%", "!%")
                    .replace("_", "!_");
    }
}
```

Input `A_` produces pattern `A!_%`; input `50%` produces `50!%%`, where the first `%` is literal data and the final `%` is the wildcard. **Escape syntax declares the escape character, while the application itself is responsible for constructing the intended pattern.** Collation and index usage remain governed by the DBMS.

## 7. Outer Join Escape `{oj ...}`

Many modern DBMSs directly support outer join syntax:

```sql
SELECT p.id, c.name
FROM products p
LEFT OUTER JOIN categories c ON p.category_id = c.id;
```

JDBC has a corresponding escape form:

```sql
SELECT p.id, c.name
FROM {oj products p LEFT OUTER JOIN categories c
      ON p.category_id = c.id};
```

The driver can process `{oj ...}` according to the DBMS's join capabilities. You can inspect `DatabaseMetaData.supportsOuterJoins()`, `supportsFullOuterJoins()`, or `supportsLimitedOuterJoins()`. Not all DBMSs support the exact same join variants.

For many target DBMSs, writing `LEFT OUTER JOIN` directly is already clear and appropriate. Do not add escapes merely assuming curly braces always make queries more portable; base decisions on the **actual list of drivers/DBMSs that must be supported**.

## 8. Routines: `{call ...}` and `{? = call ...}`

Stored procedures and functions vary considerably across DBMSs: how they are defined, `IN/OUT` parameters, return types, multiple result sets, and transactions. JDBC provides `CallableStatement` and escape forms:

```sql
-- Stored procedure
{call update_stock(?, ?)}

-- Routine with a return value
{? = call calculate_tax(?)}
```

Example of a hypothetical `calculate_tax` function accepting and returning a `DECIMAL` value:

```java
import java.math.BigDecimal;
import java.sql.CallableStatement;
import java.sql.Connection;
import java.sql.SQLException;
import java.sql.Types;

public final class TaxFunction {
    public static BigDecimal calculate(Connection connection,
                                       BigDecimal amount)
            throws SQLException {
        try (CallableStatement call =
                     connection.prepareCall("{? = call calculate_tax(?)}")) {
            call.registerOutParameter(1, Types.DECIMAL);
            call.setBigDecimal(2, amount);
            call.execute();
            return call.getBigDecimal(1);
        }
    }
}
```

Position `1` is the return-value parameter and `2` is the input parameter; JDBC indices start at **1**. This example runs only when a matching routine exists on the target DBMS and the driver supports that calling style. Escapes **do not translate stored procedure bodies** or all parameter rules across database systems.

## 9. Default Escape Processing and `setEscapeProcessing`

`Statement.setEscapeProcessing(boolean)` enables or disables JDBC escape processing on an applicable statement. **Under JDBC, escape processing is enabled by default**.

```java
try (Statement statement = connection.createStatement()) {
    statement.setEscapeProcessing(true);
    try (ResultSet rows = statement.executeQuery(
            "SELECT {fn UCASE(name)} FROM products")) {
        while (rows.next()) {
            System.out.println(rows.getString(1));
        }
    }
}
```

This is a syntax example assuming an existing `connection`; it also depends on the table and driver support for the function. If escape processing is disabled, `{fn ...}` syntax may be sent verbatim to the DBMS and rejected.

**Note:** With `PreparedStatement` or `CallableStatement`, the driver may already parse the SQL **when preparing the object**. Per the API contract, disabling escape processing after preparing may have no effect. Therefore, do not use `preparedStatement.setEscapeProcessing(false)` as a guaranteed way to stop the driver from translating escapes.

For native SQL containing curly braces, such as certain JSON expressions, understand how the driver's parser behaves rather than disabling escape processing system-wide without checking the impact.

## 10. What Can `Connection.nativeSQL(...)` Observe?

This API asks the driver to convert an SQL statement into native syntax:

```java
String nativeSql = connection.nativeSQL(
        "SELECT {fn UCASE(name)} FROM products");
System.out.println(nativeSql);
```

`nativeSQL(...)` **does not execute the query**, does not access data rows, and does not verify whether accounts or schemas exist. One driver may leave compatible SQL untouched, while another translates it differently.

Therefore, the returned string is useful when inspecting escape syntax, yet **does not prove the statement succeeds or preserves semantics**. To verify portability, you still must execute the SQL and compare results.

## 11. Using `DatabaseMetaData` to Survey Capabilities

`DatabaseMetaData` lets an application query the driver/database about versions and features:

| Metadata API | Meaning |
| --- | --- |
| `getDatabaseProductName()`, `getDatabaseProductVersion()` | DBMS name and version. |
| `getDriverName()`, `getDriverVersion()` | Driver and version. |
| `getStringFunctions()`, `getNumericFunctions()` | Declared list of string/numeric functions. |
| `getTimeDateFunctions()`, `getSystemFunctions()` | Declared list of date-time/system functions. |
| `supportsOuterJoins()`, `supportsFullOuterJoins()` | Declared outer join capabilities. |
| `supportsStoredProcedures()` | Stored procedure support per metadata. |
| `getIdentifierQuoteString()` | Character used to quote identifiers. |
| `getSQLKeywords()` | Vendor-specific keywords per metadata contract. |

Example combining metadata probing and **test execution**:

```java
import java.sql.Connection;
import java.sql.DatabaseMetaData;
import java.sql.PreparedStatement;
import java.sql.ResultSet;
import java.sql.SQLException;
import javax.sql.DataSource;

public final class EscapeCapabilityProbe {
    public static void run(DataSource source, long productId)
            throws SQLException {
        String sql =
                "SELECT {fn UCASE(name)} AS upper_name FROM products WHERE id = ?";

        try (Connection connection = source.getConnection()) {
            DatabaseMetaData meta = connection.getMetaData();
            System.out.println("DBMS: " + meta.getDatabaseProductName()
                    + " " + meta.getDatabaseProductVersion());
            System.out.println("Driver: " + meta.getDriverName()
                    + " " + meta.getDriverVersion());
            System.out.println("Functions: " + meta.getStringFunctions());
            System.out.println("Native SQL: " + connection.nativeSQL(sql));

            try (PreparedStatement statement = connection.prepareStatement(sql)) {
                statement.setLong(1, productId);
                try (ResultSet rows = statement.executeQuery()) {
                    if (rows.next()) {
                        System.out.println(rows.getString("upper_name"));
                    } else {
                        System.out.println("Product not found");
                    }
                }
            }
        }
    }
}
```

This example assumes a `products(id, name)` table, a validly configured `DataSource`, and a driver supporting the function. If the driver cannot process the escape, the `SQLException` error is test evidence to record. **Metadata reflects declared capabilities, whereas executing and comparing results confirms actual capability.**

## 12. Differences That JDBC Escapes Do Not Solve

| Requirement | Common Differences | Handling Strategy |
| --- | --- | --- |
| Pagination | PostgreSQL/MySQL use `LIMIT/OFFSET`; SQL Server uses `OFFSET ... FETCH NEXT`. | Dialect-specific adapter or supporting framework. |
| Upsert | `ON CONFLICT`, `ON DUPLICATE KEY UPDATE`, `MERGE`. | DBMS-specific SQL and concurrency testing. |
| Retrieving keys after `INSERT` | `RETURNING`, `OUTPUT`, or separate mechanisms. | Consider `getGeneratedKeys()` per driver capabilities. |
| Identifiers | Double quotes, backticks, square brackets; case folding differs. | Controlled schema design and identifier quoting. |
| DDL | `SEQUENCE`, `IDENTITY`, indexes, JSON/UUID/arrays differ. | DBMS-specific migrations. |
| Locking and transactions | `SELECT ... FOR UPDATE`, lock hints, MVCC, isolation. | Consistent design and concurrency tests per system. |
| Search | `ILIKE`, regex, full-text search, collation. | Design around DBMS features. |

Pagination example:

```sql
-- PostgreSQL/MySQL
SELECT id, name FROM products ORDER BY id LIMIT 10 OFFSET 20;

-- SQL Server
SELECT id, name FROM products ORDER BY id
OFFSET 20 ROWS FETCH NEXT 10 ROWS ONLY;
```

Even when both SQL queries run, ensure `ORDER BY` is sufficiently deterministic, such as using a unique primary key; concurrent data changes can still affect result pages. JDBC has `Statement.setMaxRows(...)` to cap rows of a single result, but it is not an offset pagination API and does not guarantee the same performance benefits as DBMS-side pagination.

## 13. Safe Value Binding Does Not Replace Dialect Handling

`PreparedStatement` uses `?` to pass **values**:

```java
String sql = "SELECT id FROM products WHERE price >= ? AND category_id = ?";
try (PreparedStatement statement = connection.prepareStatement(sql)) {
    statement.setBigDecimal(1, minPrice);
    statement.setLong(2, categoryId);
    try (ResultSet rows = statement.executeQuery()) {
        while (rows.next()) {
            System.out.println(rows.getLong("id"));
        }
    }
}
```

The `?` marker **does not replace column names, table names, or SQL keywords**:

```java
// Wrong expectation: binding "name" will not turn SELECT ? into SELECT name.
String invalidSql = "SELECT ? FROM products";
```

If a user can select a sort column name, the application must map the selection through an **allowlist** of permitted identifiers and assemble the structural SQL part in a controlled way. `getIdentifierQuoteString()` can tell you the quote character, but by itself does not resolve all schema and casing issues.

Beyond syntax, bound value types can also alter semantics: `BigDecimal` depends on column precision/scale; `LocalDateTime` or `OffsetDateTime` depends on timestamp types and timezone conversion rules. Test boundary values on each target DBMS.

## 14. Portability Assessment Process

A sound practice when porting a JDBC application across multiple DBMSs:

1. **Identify target environments:** Java versions, JDBC drivers, DBMSs, and server versions; know the exact combinations to support.
2. **Classify SQL:** identify common SQL parts and dialect-dependent parts (upsert, pagination, vendor functions, DDL, locking).
3. **Choose escapes where helpful:** consider `{fn ...}`, date/time literals, `{escape ...}`, `{oj ...}`, and callable syntax.
4. **Inspect metadata:** use `DatabaseMetaData` and, when helpful, `nativeSQL(...)` to understand what the driver declares.
5. **Run integration tests on each DBMS:** prepare equivalent schema/data, execute statements, and compare row counts, types, values, and transactions.
6. **Test edge cases:** `NULL`, Unicode/collation, `%`/`_`, timezones, decimals, pagination order, and concurrent updates.
7. **Observe operations:** timeouts, lock waits, execution plans, and indexes. Syntactically valid SQL does not guarantee acceptable performance.
8. **Keep dialect parts behind clear boundaries:** when DBMS-specific SQL is genuinely needed, place it in a tested adapter rather than forcing one shared syntax that breaks business semantics.

The table below is only a **verification plan**, not measured PASS results:

| Case | PostgreSQL | MySQL | SQL Server |
| --- | --- | --- | --- |
| `SELECT` with `?` marker | Must run tests | Must run tests | Must run tests |
| `{fn UCASE(name)}` | Test driver and output | Test driver and output | Test driver and output |
| `{d '2026-01-01'}` | Test type and value | Test type and value | Test type and value |
| `LIKE ? {escape '!'}` | Test wildcard/collation | Test wildcard/collation | Test wildcard/collation |
| Pagination | Test dialect | Test dialect | Test dialect |

Mark PASS only after running on the exact driver/DBMS and comparing outcomes against business requirements.

## 15. Combined Example: Searching Products by Code and Creation Date

Suppose the `products(id, code, name, created_on)` table has a `DATE` column `created_on`. The application wants to find products whose code starts with a user-provided prefix and whose creation date is not earlier than a given date.

```java
import java.sql.Connection;
import java.sql.Date;
import java.sql.PreparedStatement;
import java.sql.ResultSet;
import java.sql.SQLException;
import java.time.LocalDate;
import javax.sql.DataSource;

public final class PortableProductSearch {
    private final DataSource source;

    public PortableProductSearch(DataSource source) {
        this.source = source;
    }

    public void search(String prefix, LocalDate fromDate) throws SQLException {
        if (prefix == null || fromDate == null) {
            throw new IllegalArgumentException("Missing search criteria");
        }
        String sql = "SELECT id, name FROM products "
                   + "WHERE code LIKE ? {escape '!'} "
                   + "AND created_on >= ? ORDER BY id";
        String pattern = prefix.replace("!", "!!")
                               .replace("%", "!%")
                               .replace("_", "!_") + "%";

        try (Connection connection = source.getConnection();
             PreparedStatement statement = connection.prepareStatement(sql)) {
            statement.setString(1, pattern);
            statement.setDate(2, Date.valueOf(fromDate));
            try (ResultSet rows = statement.executeQuery()) {
                while (rows.next()) {
                    System.out.println(rows.getLong("id")
                            + ": " + rows.getString("name"));
                }
            }
        }
    }
}
```

With a timestamp column instead of date, adjust parameter types and timezone rules. With differing collations, product-code matching may differ. When adding pagination, isolate pagination SQL into a DBMS-specific adapter while keeping parameter binding and `ResultSet` mapping shared.

## 16. Common Misconceptions

| Wrong Claim | Accurate Understanding |
| --- | --- |
| "Using JDBC means all SQL is portable." | JDBC standardizes the API; dialects and semantics still depend on the DBMS. |
| "Every `{fn ...}` works everywhere." | Only functions and argument types supported by the driver/DBMS work. |
| "If `nativeSQL` succeeds, the SQL is valid." | It does not execute and does not verify results. |
| "Escape processing is off by default." | Per JDBC, it is enabled by default on `Statement`. |
| "`{escape '!'}` automatically sanitizes all user patterns." | The application must escape wildcards inside values. |
| "You can bind a column name to `?`." | Markers are only for values, not for replacing SQL structure. |
| "Metadata reporting support earns a PASS." | You must execute the query and compare actual results. |
| "Identical SQL runs equally fast everywhere." | Query plans, indexes, and DBMS configurations differ. |

## 17. Exercises and Self-Check Questions

### Exercise 1: Probing String Functions

Write two queries, one using `UPPER(name)` and one using `{fn UCASE(name)}`. Print `getStringFunctions()` and `nativeSQL(...)`, then run both on the target DBMSs. Test accented Vietnamese names, Unicode, and `NULL` values, recording results alongside driver name and version.

### Exercise 2: Searching for Literal Wildcard Characters

Given codes `A_01`, `A%02`, `AB03`. Use `LIKE ? {escape '!'}` to find only codes starting with the two characters `A_`. Then test prefix `A%` and explain which position in the pattern is a literal data character and which is a wildcard.

### Exercise 3: Assessing a Multi-DBMS Application

A feature needs order pagination, inventory upsert, and retrieving generated keys after `INSERT`. Create a table classifying which SQL parts can be shared, which require separate dialects, `getGeneratedKeys()` feasibility, and which tests must run on PostgreSQL, MySQL, and SQL Server. Do not fill in PASS without execution results.

### Self-Check Questions

1. **What is JDBC escape syntax?** A set of standard curly-brace notations recognized and translated by the driver when supported.
2. **Is `{fn UCASE(name)}` guaranteed to run on every driver?** No. Check metadata and execute on the target DBMS.
3. **What are the date/time literal forms?** `{d '...'}`, `{t '...'}`, and `{ts '...'}`.
4. **What does `{escape '!'}` do?** Specifies the escape character in `LIKE`, distinguishing wildcards from literal data characters.
5. **Does `nativeSQL(...)` execute the query?** No. It only asks the driver to translate the SQL string.
6. **Can `?` bind a column name?** No. Placeholders are for values; identifiers require an allowlist.
7. **Why might SQL that parses cleanly still be non-portable in business terms?** Because collation, data types, `NULL`, timezones, transactions, and execution behavior can differ.

When assessing portability in JDBC, treat **escape syntax as a partial syntax-aid tool**, combined with `PreparedStatement` for safe data binding, `DatabaseMetaData` for surveying drivers, and **integration tests on the exact target DBMSs** to verify business outcomes.
