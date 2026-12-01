# Tableless Queries and Dialect Limitations

Normally, an SQL query retrieves data from a table:

```sql
SELECT customer_id, full_name
FROM customers;
```

However, not every query needs to read a business table. You can ask the DBMS to compute an arithmetic expression, return a constant, display the current time, or evaluate a conditional expression. In several DBMSs, the following statement is valid:

```sql
SELECT 2 + 3 AS result;
-- result = 5
```

A common source of confusion is that **whether `FROM` can be omitted depends on the SQL dialect and DBMS version**. PostgreSQL, MySQL, SQLite, and SQL Server support many forms of `SELECT` without `FROM`; traditional Oracle requires the single-row source `DUAL`, while newer Oracle versions add support for `FROM`-less syntax.

This lesson explains how tableless queries work, when to use them, differences across DBMSs, and limitations to keep in mind. At the same time, it distinguishes **dialect limitations** from **row-limiting** syntax such as `LIMIT`, `TOP`, and `FETCH FIRST`.

## 1. What Is a Tableless Query?

A **tableless query** (*SELECT without FROM*) is a statement that returns a result computed from constants, expressions, functions, or parameters, **without directly referencing a regular source table in a `FROM` clause**.

Examples:

```sql
SELECT 42 AS answer;

SELECT 'Hello SQL' AS greeting;

SELECT 10 * 3 AS total;

SELECT CASE
           WHEN 15 >= 10 THEN 'PASS'
           ELSE 'FAIL'
       END AS result;
```

On PostgreSQL, MySQL, SQLite, and SQL Server, these statements typically return one row containing the computed values.

| Statement | Result Column Name | Value |
| --- | --- | --- |
| `SELECT 42 AS answer` | `answer` | `42` |
| `SELECT 'Hello SQL' AS greeting` | `greeting` | `Hello SQL` |
| `SELECT 10 * 3 AS total` | `total` | `30` |
| `SELECT CASE ... END AS result` | `result` | `PASS` |

These queries are useful for checking connectivity, testing SQL operators and functions, verifying type conversions, or constructing small datasets for testing.

### 1.1. "Not Reading a Table" Does Not Mean "Not Using the Database"

The statement is still parsed, syntax-checked, evaluated, and returned as a result set by the DBMS. For some functions, the DBMS may read session state, the system clock, metadata, sequences, or consume execution resources.

Therefore, the accurate statement is: **the query does not reference a business source table via `FROM`**, not that the DBMS performs zero I/O or accesses no state at all.

Example:

```sql
-- PostgreSQL/MySQL/SQL Server/SQLite: general form example.
SELECT CURRENT_TIMESTAMP AS observed_at;
```

This query does not read a customer table, yet still asks the DBMS for the current timestamp according to its own semantics.

### 1.2. Why Can SELECT Produce a Result Without FROM?

You can picture a scalar expression without a source table as being evaluated in a **single-row context**:

```text
Expression:  2 + 3
               |
               v
         +------------+
         | result = 5 |
         +------------+
              1 row
```

Some DBMSs model this directly with `SELECT` without `FROM`. Other DBMSs require specifying a **single-row dummy table**.

This is an intuitive way to remember the result behavior; internal execution mechanisms and special features such as set-returning functions can vary across DBMSs.

## 2. Basic Expressions Without a Source Table

Examples in this section apply to PostgreSQL, MySQL, SQLite, and SQL Server unless noted otherwise.

### 2.1. Numeric, String, and NULL Constants

```sql
SELECT
    100 AS quantity,
    'SQL' AS language_name,
    NULL AS optional_value;
```

Logical result:

| quantity | language_name | optional_value |
| ---: | --- | --- |
| 100 | SQL | `NULL` |

`NULL` is a missing/unknown value in SQL, not a text string. When displaying results, each SQL tool may render a `NULL` cell differently.

### 2.2. Arithmetic Operations

```sql
SELECT
    8 + 2 AS addition,
    8 - 2 AS subtraction,
    8 * 2 AS multiplication;
```

Result:

| addition | subtraction | multiplication |
| ---: | ---: | ---: |
| 10 | 6 | 16 |

Pay attention to **integer division and type casting**, which can vary across DBMSs:

```sql
SELECT 1 / 2 AS half;
```

Do not assume every dialect returns `0.5`. Some DBMSs or operand types apply integer division; others may return a decimal or floating-point number.

If you need a fractional result, choose and cast operands according to the rules of the DBMS you use, for example in PostgreSQL:

```sql
SELECT 1.0 / 2 AS half;
-- 0.50000000000000000000 (display format may vary)
```

### 2.3. CASE Expressions

`CASE` returns a value based on conditions:

```sql
SELECT CASE
           WHEN 75 >= 60 THEN 'Passed'
           ELSE 'Failed'
       END AS exam_result;
-- Passed
```

You do not need to create a grades table just to test `CASE` syntax. This is especially helpful when learning conditional logic or verifying a processing formula.

### 2.4. COALESCE and NULL Values

`COALESCE` returns the first argument that is not `NULL`:

```sql
SELECT
    COALESCE(NULL, 'unknown') AS display_name,
    COALESCE(NULL, NULL, 10) AS amount;
```

Result:

| display_name | amount |
| --- | ---: |
| unknown | 10 |

This example decouples testing expressions from table data, making it easy to observe the semantics of `NULL` and missing-value functions.

### 2.5. Aliases for Result Columns

The name assigned with `AS` is a **column alias** in the result set:

```sql
SELECT
    2026 AS current_year_example,
    'VI' AS locale_code;
```

`AS` creates no physical column and modifies no schema. It only specifies the display name for the expression in the result.

Without an alias, the DBMS may auto-generate a name like `?column?`, `(No column name)`, or the expression text, depending on the tool and dialect. In application queries, setting explicit aliases keeps result handling predictable.

## 3. Querying Time and System Functions Without FROM

Time or environment functions are often tested using tableless queries.

### 3.1. CURRENT_DATE and CURRENT_TIMESTAMP

Across many DBMSs:

```sql
SELECT
    CURRENT_DATE AS today,
    CURRENT_TIMESTAMP AS observed_at;
```

Meaning:

- `CURRENT_DATE`: current date in the DBMS/session context.
- `CURRENT_TIMESTAMP`: current date and time value with data type semantics and precision depending on the DBMS.

**Do not expect identical output across every system**. Time values can depend on session time zone, server time zone, or transaction start time. For example, PostgreSQL ties `CURRENT_TIMESTAMP` to the start time of the current transaction; that mechanism does not mean every DBMS behaves identically.

To compare timestamps across servers or record real-world events, understand the exact date/time types and time zones in effect.

### 3.2. Dialect-Specific Functions

| DBMS | Example | Description |
| --- | --- | --- |
| PostgreSQL | `SELECT version() AS db_version;` | PostgreSQL version information. |
| MySQL | `SELECT DATABASE() AS selected_database;` | Selected database name in the session; may be `NULL`. |
| SQL Server | `SELECT DB_NAME() AS selected_database;` | Current database name. |
| SQLite | `SELECT sqlite_version() AS db_version;` | SQLite library version. |
| Traditional Oracle | `SELECT SYSDATE AS observed_at FROM DUAL;` | System time following Oracle semantics. |

These functions are not universal syntax that can be copied verbatim across DBMSs. When building applications supporting multiple database engines, isolate dialect-specific SQL into corresponding adapters or configurations.

### 3.3. Connection Checks

A statement like:

```sql
SELECT 1 AS ok;
```

is commonly used to verify a connection channel and basic SQL execution capability in DBMSs that support `SELECT` without `FROM`.

However, **successfully executing `SELECT 1` does not prove that the entire data system is healthy**. It does not necessarily confirm read permissions on business tables, query performance, replication status, or complex transaction behavior.

In applications, use driver/pool validation mechanisms or DBMS-appropriate health checks rather than assuming `SELECT 1` is always the best choice for every system.

## 4. Key Difference: SELECT Without FROM by Dialect

Syntax like `SELECT 1 AS result` looks deceptively simple, yet does not behave identically across every DBMS and version.

| DBMS | `SELECT 1 AS result;` without `FROM` | Compatible Syntax |
| --- | --- | --- |
| PostgreSQL | Supported | `SELECT 1 AS result;` |
| MySQL | Supported | `SELECT 1 AS result;` |
| SQLite | Supported | `SELECT 1 AS result;` |
| Microsoft SQL Server | Supported | `SELECT 1 AS result;` |
| Oracle Database 19c/21c and traditional versions | Not supported in standard form | `SELECT 1 AS result FROM DUAL;` |
| Oracle Database 23c/23ai and later | Supports `SELECT` without `FROM` for expressions | `FROM DUAL` can be omitted where environment/version supports it |
| IBM Db2 | Differs from the above | Can use `VALUES 1` or `SELECT 1 FROM SYSIBM.SYSDUMMY1` per Db2 |

Version-specific variants and limits must be confirmed on the target deployment environment. In particular, **do not take an example that runs on newer Oracle and assume older Oracle versions support it**.

### 4.1. PostgreSQL

```sql
SELECT 1 AS answer;

SELECT CURRENT_DATE AS today;

SELECT 'Hello PostgreSQL' AS message;
```

PostgreSQL supports `SELECT` without `FROM`. Ordinary scalar expressions produce one row.

You can filter the output row with `WHERE`:

```sql
SELECT 'visible' AS status
WHERE 10 > 5;
-- One row: visible

SELECT 'hidden' AS status
WHERE 10 < 5;
-- No rows.
```

Even without a source table, `WHERE` still decides whether to keep the output row. With special features like **set-returning functions** (`generate_series`), PostgreSQL can even produce multiple rows; never conclude unconditionally that every `SELECT` without `FROM` yields only one row.

### 4.2. MySQL

```sql
SELECT 1 AS answer;

SELECT NOW() AS observed_at;

SELECT VERSION() AS db_version;
```

MySQL allows omitting `FROM` when evaluating expressions. MySQL also accepts `FROM DUAL` in Oracle-compatibility contexts, though it is generally optional:

```sql
SELECT 1 AS answer FROM DUAL;
```

Just because a DBMS accepts the name `DUAL` does not mean `DUAL` is a stored business table managed identically across every system.

### 4.3. SQLite

```sql
SELECT 1 AS answer;

SELECT 'SQLite' AS database_name;

SELECT CURRENT_TIMESTAMP AS observed_at;
```

SQLite supports `SELECT` without `FROM`; a `SELECT` query with scalar expressions and no regular source returns a single result row.

```sql
SELECT 100 AS amount
WHERE 1 = 0;
-- No rows.
```

SQLite also has many dialect-specific SQL features and a flexible type system. Expression or function syntax supported in PostgreSQL does not necessarily exist in SQLite.

### 4.4. SQL Server (T-SQL)

```sql
SELECT 1 AS answer;

SELECT GETDATE() AS observed_at;

SELECT DB_NAME() AS current_database;
```

SQL Server does not require `FROM` when a `SELECT` statement only evaluates expressions. `GETDATE()` and `DB_NAME()` are T-SQL-specific functions.

SQL Server differs considerably from PostgreSQL/MySQL in functions, data types, string concatenation, and row-limiting syntax. Do not treat "both accept `SELECT 1`" as proof that all other queries are compatible.

### 4.5. Oracle and DUAL

In traditional Oracle releases such as 19c/21c, ordinary `SELECT` statements require a `FROM` source. Oracle provides the special table **`DUAL`** for evaluating expressions:

```sql
SELECT 1 AS answer
FROM DUAL;

SELECT 10 * 3 AS total
FROM DUAL;

SELECT SYSDATE AS observed_at
FROM DUAL;
```

`DUAL` is a single-row object serving queries that need a formal source. Oracle optimizes expression-only queries against `DUAL` (e.g., `FAST DUAL`), so `FROM DUAL` should not be interpreted like scanning a regular business table full of records.

Oracle Database 23c/23ai added support for `SELECT` without `FROM` in certain cases. Even so, `FROM DUAL` remains familiar and essential when supporting older Oracle versions.

### 4.6. Db2 and Dummy Tables

IBM Db2 commonly uses a `VALUES` expression or the dummy table `SYSIBM.SYSDUMMY1`:

```sql
-- Db2: direct value expression
VALUES 1;

-- Db2: SELECT with a single-row dummy table
SELECT 1 AS answer
FROM SYSIBM.SYSDUMMY1;
```

Exact names and support can vary across Db2 variants and versions, but the general rule remains: choose the statement form supported by your DBMS rather than blindly copying `SELECT` without `FROM`.

## 5. How Do DUAL, Dummy Tables, and Tableless Queries Differ?

There are two ways to express the goal "produce a result from an expression":

```mermaid
flowchart TD
    A["Goal: return the value 2 + 3"]
    A --> B["Dialect allows omitting FROM"]
    A --> C["Dialect requires a single-row source"]
    B --> D["SELECT 2 + 3 AS result"]
    C --> E["SELECT 2 + 3 AS result FROM DUAL"]
    D --> F["Result: 5"]
    E --> F
```

**In terms of result semantics** for scalar examples, the two forms can be equivalent. **In terms of syntax and execution**, they are not a single SQL clause that runs across every DBMS.

Several distinctions to keep in mind:

1. **`DUAL` in Oracle** is a special object for single-row queries; it is not a name guaranteed by standard SQL across all DBMSs.
2. **`SYSIBM.SYSDUMMY1` in Db2** serves a similar purpose with its own name and rules.
3. **`SELECT` without `FROM`** is directly accepted by many DBMSs; users do not need to create any table themselves.
4. Creating a regular table named `dual` in another DBMS **does not turn it into a standard system object** and can cause compatibility headaches.

For multi-database libraries, generate SQL based on a **dialect** detected from the driver/ORM or explicit configuration.

## 6. Can a Tableless Query Return 0, 1, or Many Rows?

### 6.1. One Row from Scalar Expressions

Typical case:

```sql
SELECT 7 * 8 AS value;
-- One row, value = 56.
```

A list of multiple expressions in `SELECT` still produces **multiple columns of the same single row**, not multiple rows:

```sql
SELECT
    1 AS first_value,
    2 AS second_value,
    3 AS third_value;
```

Result:

| first_value | second_value | third_value |
| ---: | ---: | ---: |
| 1 | 2 | 3 |

### 6.2. Zero Rows When WHERE Is False

```sql
SELECT 1 AS result
WHERE 1 = 2;
-- 0 rows.
```

In DBMSs or versions requiring `DUAL`, use the corresponding form:

```sql
-- Oracle 19c/21c:
SELECT 1 AS result
FROM DUAL
WHERE 1 = 2;
-- 0 rows.
```

This is a handy way to test `WHERE` semantics without building a sample table.

### 6.3. Multiple Rows with UNION ALL

On PostgreSQL/MySQL/SQLite/SQL Server, you can combine multiple expression queries:

```sql
SELECT 1 AS id, 'A' AS label
UNION ALL
SELECT 2 AS id, 'B' AS label
UNION ALL
SELECT 3 AS id, 'C' AS label
ORDER BY id;
```

Result:

| id | label |
| ---: | --- |
| 1 | A |
| 2 | B |
| 3 | C |

`UNION ALL` combines results and **preserves duplicate rows** if any exist. This builds a small dataset independent of business tables.

In Oracle 19c/21c, each `SELECT` branch requires `FROM DUAL`:

```sql
SELECT 1 AS id, 'A' AS label FROM DUAL
UNION ALL
SELECT 2 AS id, 'B' AS label FROM DUAL
UNION ALL
SELECT 3 AS id, 'C' AS label FROM DUAL
ORDER BY id;
```

### 6.4. VALUES as a Way to Generate Temporary Data

Besides `SELECT` without `FROM`, many DBMSs provide the **table value constructor** `VALUES` to construct rows directly:

```sql
-- PostgreSQL and SQLite can run standalone VALUES.
VALUES
    (1, 'Basic'),
    (2, 'Advanced');
```

Or in PostgreSQL, name columns via a derived table:

```sql
SELECT v.level_id, v.level_name
FROM (
    VALUES
        (1, 'Basic'),
        (2, 'Advanced')
) AS v(level_id, level_name)
ORDER BY v.level_id;
```

Standalone `VALUES` syntax, column-aliasing syntax, and cross-row type inference **vary by DBMS**. For instance, T-SQL can use `VALUES` inside a derived table via `FROM (VALUES ...)`, so do not assume every system accepts a standalone `VALUES (...)` statement.

`VALUES` is not quite the same concept as `SELECT` without `FROM`; it is a **statement-generated data source**, convenient for testing or building constant sets.

### 6.5. Set-Returning Functions

Some DBMSs have functions that generate sets of values. PostgreSQL example:

```sql
SELECT n
FROM generate_series(1, 3) AS s(n)
ORDER BY n;
```

Result: three rows with `n = 1, 2, 3`.

This is a **query with a source in `FROM`**, yet it reads no physical business table. It helps distinguish:

- `SELECT` **without `FROM`**: a syntactic form.
- Query **not reading a stored table**: a broader property that can use data sources generated by functions or `VALUES`.

Do not conflate the two descriptions when analyzing real SQL.

## 7. Can Expression Queries Accept Parameters?

Yes. Applications frequently pass parameters via prepared statements without querying a table.

In Java JDBC, the following statement uses the `?` placeholder:

```java
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.ResultSet;

public class ScalarQueryExample {
    public static int doubleValue(Connection connection, int input)
            throws Exception {
        String sql = "SELECT CAST(? AS INTEGER) * 2 AS result";

        try (PreparedStatement statement =
                 connection.prepareStatement(sql)) {
            statement.setInt(1, input);

            try (ResultSet resultSet = statement.executeQuery()) {
                if (!resultSet.next()) {
                    throw new IllegalStateException("No scalar result");
                }
                return resultSet.getInt("result");
            }
        }
    }
}
```

The SQL `SELECT CAST(? AS INTEGER) * 2` illustrates parameter binding on DBMSs supporting `SELECT` without `FROM`; for traditional Oracle, `FROM DUAL` and an appropriate cast type would be needed. Bind placeholder syntax also depends on driver or tool (`?` in JDBC, `$1` in some PostgreSQL APIs, named variables in T-SQL, etc.).

**Advantage:** the parameter is transmitted as data through the driver, rather than concatenating user strings into SQL. Use prepared statements for dynamic values even when the query reads no table.

## 8. Dialect Limitations: Not Every Feature Works the Same Way

An **SQL dialect** is the set of syntax and features implemented by a specific DBMS/version. The same goal of "returning a value" can run into several constraints.

### 8.1. Whether FROM Can Be Omitted

This is the most direct difference:

```sql
-- PostgreSQL/MySQL/SQLite/SQL Server:
SELECT 100 AS amount;

-- Traditional Oracle:
SELECT 100 AS amount FROM DUAL;

-- Db2:
VALUES 100;
```

A system supporting multiple DBMSs must select the appropriate pattern.

### 8.2. Different Function Names

Example retrieving the current time:

```sql
-- PostgreSQL:
SELECT CURRENT_TIMESTAMP AS observed_at;

-- MySQL:
SELECT NOW() AS observed_at;

-- SQL Server:
SELECT GETDATE() AS observed_at;

-- SQLite:
SELECT CURRENT_TIMESTAMP AS observed_at;

-- Traditional Oracle:
SELECT SYSTIMESTAMP AS observed_at FROM DUAL;
```

These expressions **do not necessarily share identical return types, time zones, evaluation timing, or precision**. Never treat functions as strictly equivalent merely because they all fetch "the current time".

### 8.3. Different String Concatenation

On PostgreSQL/SQLite/Oracle, the `||` operator is common:

```sql
-- PostgreSQL and SQLite:
SELECT 'Hello' || ' ' || 'SQL' AS message;
```

SQL Server commonly uses `+` for strings, while MySQL provides the `CONCAT` function:

```sql
-- SQL Server:
SELECT 'Hello' + ' ' + 'SQL' AS message;

-- MySQL:
SELECT CONCAT('Hello', ' ', 'SQL') AS message;
```

`NULL` handling during concatenation and argument data types also differ. When writing portable SQL, pick syntax/functions verified across your target DBMSs.

### 8.4. Booleans and Return Types

Example:

```sql
SELECT TRUE AS flag;
```

PostgreSQL supports Boolean literals; MySQL treats `TRUE` as a numeric alias in many contexts; SQLite has its own rules; SQL Server has no standalone Boolean literal `TRUE` used identically to PostgreSQL. Oracle also changed SQL Boolean support in newer releases.

When writing basic expression queries meant to run across multiple DBMSs, plain numbers and strings are typically more portable than Boolean literals or dialect-specific casts.

### 8.5. Function Scope and Privileges

Some functions may only be called in specific statement types or require corresponding privileges. Some read session state, advance sequences, or are user-defined functions with side effects.

A `SELECT` without `FROM` can still cause effects beyond returning a constant if it calls a function with side effects or uses a sequence. Therefore, in production systems, never assume every such query is "harmless" solely because `FROM` is absent.

### 8.6. Different Type-Casting Syntax

`CAST` is widely supported:

```sql
SELECT CAST('123' AS INTEGER) AS numeric_value;
```

However, type names and handling of invalid inputs still vary. PostgreSQL also supports shorthand syntax:

```sql
-- PostgreSQL-specific:
SELECT '123'::INTEGER AS numeric_value;
```

Do not use `::INTEGER` in a query expected to run directly on SQL Server or MySQL.

## 9. Distinguishing "Dialect Limitations" from "Row Limits"

The word "limit" has two common meanings in SQL discussions:

1. **Dialect limitations:** which DBMS accepts `SELECT` without `FROM`, which functions exist, whether `DUAL` is supported, and which syntax is valid.
2. **Limiting returned rows:** fetching only the top rows of a result, commonly using `LIMIT`, `TOP`, or `FETCH FIRST`.

Both relate to SQL syntax, but they **are not the same thing**. Understanding both makes it easier to read examples across different DBMSs.

### 9.1. LIMIT in PostgreSQL, MySQL, and SQLite

Example from the `products` table:

```sql
SELECT product_id, product_name
FROM products
ORDER BY product_id
LIMIT 5;
```

The query retrieves at most the first five rows ordered by `product_id`. To skip the first ten rows and fetch at most the next five:

```sql
SELECT product_id, product_name
FROM products
ORDER BY product_id
LIMIT 5 OFFSET 10;
```

This form is common across PostgreSQL, MySQL, and SQLite. SQL Server does not use `LIMIT` as a standard equivalent clause.

MySQL also supports `LIMIT 10, 5` with reversed argument order compared to `LIMIT 5 OFFSET 10`. The `LIMIT count OFFSET skip` form is usually clearer when moving between PostgreSQL, MySQL, and SQLite.

### 9.2. TOP in SQL Server

In T-SQL:

```sql
SELECT TOP (5)
    product_id,
    product_name
FROM products
ORDER BY product_id;
```

`TOP (5)` caps output at five rows. Without `ORDER BY`, "the first five rows" **has no guaranteed order**.

For offset pagination in SQL Server:

```sql
SELECT product_id, product_name
FROM products
ORDER BY product_id
OFFSET 10 ROWS
FETCH NEXT 5 ROWS ONLY;
```

In SQL Server, `OFFSET ... FETCH` syntax requires `ORDER BY`.

### 9.3. FETCH FIRST/NEXT in Standard SQL and Oracle

Several DBMSs such as PostgreSQL, modern Oracle, and Db2 support `FETCH`-based row limiting:

```sql
SELECT product_id, product_name
FROM products
ORDER BY product_id
FETCH FIRST 5 ROWS ONLY;
```

Since 12c, Oracle supports `OFFSET ... FETCH` pagination syntax:

```sql
SELECT product_id, product_name
FROM products
ORDER BY product_id
OFFSET 10 ROWS
FETCH NEXT 5 ROWS ONLY;
```

Do not mechanically replace every `LIMIT` with `FETCH` across all systems without checking syntax and version support.

### 9.4. Comparison Table for Row Limiting

| DBMS | Common Way to Fetch 5 Rows | Pagination: Skip 10, Take 5 |
| --- | --- | --- |
| PostgreSQL | `LIMIT 5` or `FETCH FIRST 5 ROWS ONLY` | `LIMIT 5 OFFSET 10` |
| MySQL | `LIMIT 5` | `LIMIT 5 OFFSET 10` |
| SQLite | `LIMIT 5` | `LIMIT 5 OFFSET 10` |
| SQL Server | `TOP (5)` | `OFFSET 10 ROWS FETCH NEXT 5 ROWS ONLY` with `ORDER BY` |
| Oracle 12c+ | `FETCH FIRST 5 ROWS ONLY` | `OFFSET 10 ROWS FETCH NEXT 5 ROWS ONLY` |
| Db2 | `FETCH FIRST 5 ROWS ONLY` | Depends on version / `OFFSET ... FETCH` syntax |

### 9.5. ORDER BY Keeps Results Stable

`LIMIT` or `TOP` only restricts the **number of rows**; they do not decide which rows appear without an explicit ordering.

```sql
-- Without ORDER BY: the 5 returned rows can vary.
SELECT product_id
FROM products
LIMIT 5;

-- With ORDER BY: deterministic order by identifier key.
SELECT product_id
FROM products
ORDER BY product_id
LIMIT 5;
```

Even `ORDER BY price` can be unstable if multiple rows share the same `price`. For pagination, add an identifying column to guarantee a unique ordering:

```sql
SELECT product_id, price
FROM products
ORDER BY price, product_id
LIMIT 5 OFFSET 10;
```

This guarantees a deterministic order within a given data snapshot. When the table changes between page requests, offset pagination can still duplicate or skip rows; systems requiring stable iteration across concurrent updates need an appropriate pagination strategy.

### 9.6. Row Limiting on Tableless Queries

A scalar expression query normally returns only one row:

```sql
-- PostgreSQL:
SELECT 42 AS answer
LIMIT 1;
```

`LIMIT 1` here does not change the usual result set. Meanwhile:

```sql
-- PostgreSQL:
SELECT 42 AS answer
LIMIT 0;
-- No rows.
```

Similarly in SQL Server:

```sql
SELECT TOP (1) 42 AS answer;
```

However, **you cannot use `LIMIT` to fix a missing `FROM` error on DBMSs that require `FROM`**. For example, on Oracle 19c, you must write `FROM DUAL` first before considering row-limiting syntax if actually needed.

## 10. Purpose and Syntax Cross-Reference Table

| Goal | PostgreSQL | MySQL | SQL Server | Oracle 19c |
| --- | --- | --- | --- | --- |
| Return number 1 | `SELECT 1;` | `SELECT 1;` | `SELECT 1;` | `SELECT 1 FROM DUAL;` |
| Compute 2 + 3 | `SELECT 2 + 3;` | `SELECT 2 + 3;` | `SELECT 2 + 3;` | `SELECT 2 + 3 FROM DUAL;` |
| Get current date | `SELECT CURRENT_DATE;` | `SELECT CURRENT_DATE;` | `SELECT CAST(GETDATE() AS DATE);` | `SELECT CURRENT_DATE FROM DUAL;` |
| Produce two rows from two constants | `SELECT 1 UNION ALL SELECT 2;` | `SELECT 1 UNION ALL SELECT 2;` | `SELECT 1 UNION ALL SELECT 2;` | `SELECT 1 FROM DUAL UNION ALL SELECT 2 FROM DUAL;` |
| Fetch first five rows from a table | `... LIMIT 5` | `... LIMIT 5` | `SELECT TOP (5) ...` | `... FETCH FIRST 5 ROWS ONLY` |

The table only illustrates common syntax; in real applications, always check the corresponding version and data types. Newer Oracle versions add support for `SELECT` without `FROM`, and SQL Server/SQLite have the specifics noted in earlier sections.

## 11. Applying This in Applications and SQL Tools

### 11.1. Testing Expressions Before Embedding in Table Queries

Suppose an application needs to compute a tier classification based on a rule:

```sql
-- Test the standalone expression first (PostgreSQL/MySQL/SQLite/SQL Server).
SELECT CASE
           WHEN 250 >= 200 THEN 'HIGH'
           ELSE 'NORMAL'
       END AS tier;
```

Once the expression is understood, you can integrate it into a table query:

```sql
SELECT
    order_id,
    total_amount,
    CASE
        WHEN total_amount >= 200 THEN 'HIGH'
        ELSE 'NORMAL'
    END AS tier
FROM orders;
```

Being able to run queries without `FROM` **decouples expression testing** from preparing tables and sample data. However, results on constant values do not prove every edge case of real data has been handled.

### 11.2. Generating Temporary Data to Practice JOINs or Comparisons

You can use `VALUES` or `UNION ALL` to construct small row sets inline in SQL, avoiding permanent tables.

PostgreSQL example:

```sql
SELECT v.customer_id, v.customer_name
FROM (
    VALUES
        (1, 'An'),
        (2, 'Bình'),
        (3, 'Chi')
) AS v(customer_id, customer_name)
WHERE v.customer_id >= 2
ORDER BY v.customer_id;
```

Result:

| customer_id | customer_name |
| ---: | --- |
| 2 | Bình |
| 3 | Chi |

The `VALUES` data exists only for the statement's duration and **is not inserted into the `customers` table**.

### 11.3. Never Build Uncontrolled Dynamic SQL Strings

Even when simply testing an expression, user input should still be bound with proper parameters. For example:

```sql
-- JDBC placeholder, for DBMSs supporting SELECT without FROM.
SELECT COALESCE(CAST(? AS VARCHAR(100)), 'unknown') AS display_name;
```

Exact casting syntax may differ on SQL Server, Oracle, or other DBMSs. Never concatenate untrusted data into an SQL string just because the statement lacks `FROM`.

### 11.4. Do Not Confuse a One-Row Result with a One-Column Value

```sql
SELECT 1 AS a, 2 AS b;
```

Returns **one row, two columns**.

```sql
SELECT 1 AS a
UNION ALL
SELECT 2 AS a;
```

Returns **two rows, one column**.

This distinction matters when reading a `ResultSet` in Java/JDBC: row count and column count are two independent dimensions of an SQL result.

## 12. Common Mistakes

### Mistake 1: Copying SELECT 1 into Older Oracle

```sql
SELECT 1;
```

This form can fail on Oracle 19c/21c due to a missing `FROM`.

Use:

```sql
SELECT 1 FROM DUAL;
```

Or on newer Oracle releases supporting `FROM` omission, choose syntax according to the target version.

### Mistake 2: Treating FROM DUAL as Universal Across All DBMSs

Not every DBMS provides `DUAL` with Oracle-like semantics. MySQL supports a compatibility form; PostgreSQL and SQLite do not provide a system `DUAL` table by default.

In PostgreSQL, write `SELECT 1` instead of adding `FROM DUAL` out of Oracle habit.

### Mistake 3: Assuming SELECT Without FROM Always Returns Exactly One Row

That holds for many ordinary scalar expressions, but a statement with a false `WHERE` can return **0 rows**; `UNION ALL` can return multiple rows; PostgreSQL also has set-returning functions.

Evaluate the whole SQL statement, not merely whether `FROM` is present.

### Mistake 4: Assuming Simple Arithmetic Has Identical Result Types Everywhere

`SELECT 1 / 2` can be subject to different integer division or type conversion rules. `CURRENT_TIMESTAMP` can also differ in timing semantics and data types.

Know your operand types, result types, and dialect.

### Mistake 5: Confusing LIMIT with DBMS Execution Limits

`LIMIT 5` is row-limiting syntax supported by some DBMSs. It does not mean "the DBMS physically reads at most five rows" or guarantee a cheap query; the optimizer may still have to filter, sort, or process many rows.

### Mistake 6: Limiting Rows Without ORDER BY

`SELECT ... LIMIT 10` or `SELECT TOP (10) ...` does not guarantee deterministic ordering or a stable row set without a proper `ORDER BY`.

Add an explicit sort key, especially when paginating or comparing results across runs.

### Mistake 7: Treating a Tableless Query as a Comprehensive Health Check

`SELECT 1` only confirms a basic SQL round-trip. It does not verify table access privileges, transaction health, or components outside the DBMS.

Use appropriate health checks and test critical operations directly when needed.

## 13. Practice Exercises

Pick a DBMS available to you. If using Oracle 19c/21c, add `FROM DUAL` to sourceless `SELECT` statements. If using PostgreSQL/MySQL/SQLite/SQL Server, you can start with the `FROM`-less examples.

### Exercise 1. Compute and Name Columns

Write a query returning one row with three columns:

- `base = 10`.
- `bonus = 5`.
- `total = 15`.

Hint:

```sql
SELECT
    10 AS base,
    5 AS bonus,
    10 + 5 AS total;
```

**Result:** one row with three columns `10`, `5`, and `15`.

### Exercise 2. Test CASE

Given score `80`, write a query returning `'PASS'` if the score is 60 or higher, otherwise `'FAIL'`.

```sql
SELECT CASE
           WHEN 80 >= 60 THEN 'PASS'
           ELSE 'FAIL'
       END AS outcome;
```

**Result:** `PASS`.

### Exercise 3. Condition Producing 0 Rows

Write a query without `FROM` that returns `42` only when `1 = 2`.

```sql
SELECT 42 AS answer
WHERE 1 = 2;
```

**Result:** no rows. For traditional Oracle:

```sql
SELECT 42 AS answer
FROM DUAL
WHERE 1 = 2;
```

### Exercise 4. Produce Three Rows Without Creating a Table

Use `UNION ALL`:

```sql
SELECT 'A' AS code
UNION ALL
SELECT 'B' AS code
UNION ALL
SELECT 'C' AS code;
```

**Result:** three rows containing values `A`, `B`, `C`. To guarantee deterministic order in general queries, add a sequence column and `ORDER BY`; do not rely on default display order.

### Exercise 5. Convert a Statement to Oracle 19c

Input:

```sql
SELECT 100 * 2 AS result;
```

**Oracle 19c solution:**

```sql
SELECT 100 * 2 AS result
FROM DUAL;
```

### Exercise 6. Convert a Row-Limiting Query

Given a PostgreSQL query:

```sql
SELECT product_id, product_name
FROM products
ORDER BY product_id
LIMIT 5;
```

**Rewrite for SQL Server:**

```sql
SELECT TOP (5)
    product_id,
    product_name
FROM products
ORDER BY product_id;
```

**Rewrite for Oracle 12c+:**

```sql
SELECT product_id, product_name
FROM products
ORDER BY product_id
FETCH FIRST 5 ROWS ONLY;
```

All three express the same goal of fetching up to the first five rows ordered by `product_id` from the `products` table; they differ only in dialect syntax.

### Exercise 7. Distinguish Rows and Columns

Given:

```sql
SELECT 1 AS x, 2 AS y
UNION ALL
SELECT 3 AS x, 4 AS y;
```

**Question:** how many rows, how many columns?

**Answer:** two rows, two columns. The values are `(1, 2)` and `(3, 4)`.

### Exercise 8. What Can Be Inferred from CURRENT_TIMESTAMP?

```sql
SELECT CURRENT_TIMESTAMP AS observed_at;
```

**Answer:** you can observe that the DBMS returns a timestamp according to its current semantics and configuration. From this statement alone, you cannot infer that every DBMS uses UTC, returns the same precision, uses the same data type, or captures physical wall-clock time at the exact instant of expression evaluation.

## 14. Quick Reference Patterns

| Goal | Suggested Statement | Notes |
| --- | --- | --- |
| Test arithmetic | `SELECT 2 + 3 AS result;` | For DBMSs supporting `SELECT` without `FROM`. |
| Test string expression | `SELECT 'SQL' AS label;` | Assign an alias for a clear column name. |
| Test CASE logic | `SELECT CASE WHEN 1 = 1 THEN 'YES' ELSE 'NO' END AS result;` | No sample data needed. |
| Test NULL | `SELECT COALESCE(NULL, 'fallback') AS result;` | Observe missing-value handling. |
| Get current time | `SELECT CURRENT_TIMESTAMP AS observed_at;` | Syntax and semantics depend on DBMS. |
| Oracle 19c/21c compatibility | `SELECT 1 AS result FROM DUAL;` | Requires a single-row source. |
| Db2 dummy-table compatibility | `SELECT 1 AS result FROM SYSIBM.SYSDUMMY1;` | Confirm Db2 variant/version. |
| Generate multiple rows without a table | `SELECT 1 UNION ALL SELECT 2;` | Traditional Oracle needs `FROM DUAL` in each branch. |
| Limit rows in PostgreSQL/MySQL/SQLite | `... ORDER BY id LIMIT 5` | Only limits output; does not guarantee cheap execution. |
| Limit rows in SQL Server | `SELECT TOP (5) ... ORDER BY id` | `TOP` is T-SQL syntax. |
| Limit rows in Oracle 12c+ | `... ORDER BY id FETCH FIRST 5 ROWS ONLY` | Oracle row-limiting syntax. |

A `SELECT` without `FROM` can be the shortest way to test an SQL expression, provided you choose syntax matching the specific DBMS and version. **`DUAL`, `SYSIBM.SYSDUMMY1`, omitting `FROM`, and dialect-specific functions all fall under dialect compatibility**. When limiting result rows, you must also choose the right `LIMIT`, `TOP`, or `FETCH` clause and enforce deterministic order with `ORDER BY`. Clearly separating these two concerns helps you write SQL that is easier to read, port across engines, and run predictably in real applications.
