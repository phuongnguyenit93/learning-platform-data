# Evaluating Interactions Between Parameter Types and Query Plans in JDBC

When tuning JDBC queries, many developers focus on indexes, row counts, or connection pool sizes while overlooking an important detail: **the data type `PreparedStatement` binds for a `?` marker can influence how the database resolves expressions and chooses an execution plan**. Two queries with identical SQL text and identical displayed values may be handled differently by the database when one receives an integer and the other receives a string; similarly, a Unicode string may be transmitted differently from a plain `VARCHAR` string.

Not every parameter-type mismatch slows down a query. Some DBMSs coerce parameters cleanly and still use indexes; others must convert **column values**, hurting index-seek capability. Furthermore, **parameter selectivity** can also alter which plan gets compiled or reused, even when SQL types match perfectly.

This lesson belongs to the **Performance** chapter of the **JDBC** module, aiming to practice evaluating interactions among `DataSource`, `Connection`, `PreparedStatement`, `setXxx` methods, SQL column types, drivers, indexes, and the query optimizer. We combine mechanism analysis, practical Java examples, execution-plan inspection, and controlled experimentation.

After this lesson, you will be able to:

- Distinguish **Java type**, **JDBC bind type**, **SQL column type**, and **the type the DB actually uses during optimization**.
- Choose `setLong`, `setString`, `setBigDecimal`, `setObject`, and `setNull` matching the data contract.
- Spot *implicit conversions* that can affect search predicates and index usage.
- Explain why parameters with differing selectivity can produce different plans or ill-fitting cached plans.
- Compare execution plans and timings using **representative parameter values**, rather than extrapolating from one run.
- Recognize DBMS- and driver-specific caveats across PostgreSQL, SQL Server, Oracle, MySQL, and JDBC drivers when interpreting results.

## 1. Path of a Parameter from Java to the Query Optimizer

Consider:

```sql
SELECT account_id, email, credit_limit
FROM customer_account
WHERE account_id = ?;
```

The application binds a parameter:

```java
try (PreparedStatement statement = connection.prepareStatement(sql)) {
    statement.setLong(1, 501L);
    try (ResultSet result = statement.executeQuery()) {
        while (result.next()) {
            // Read results.
        }
    }
}
```

The flow from application to results looks like:

```text
Java long / Long
       |
       v
PreparedStatement.setLong(1, 501L)
       |
       v
JDBC driver: parameter representation + wire protocol
       |
       v
DBMS: inferred type of ? marker in SQL context
       |
       v
Compare with account_id BIGINT, type-conversion rules
       |
       v
Optimizer: statistics, indexes, selectivity, execution plan
       |
       v
Execute, retrieve rows, return ResultSet to Java
```

Crucially, **a setter method does not always map 1-to-1 to a single wire-level or server-side type across all drivers**. A driver may inspect SQL metadata, server-side prepared statement kinds, connection properties, or DB casting behavior. Thus, calling `setLong` clearly states intent to send a 64-bit integer, yet verifying which type the server **actually** sees requires checking your specific driver and DB.

### Four Pieces of Information Not to Mix Up

| Category | Example | Where Determined |
| --- | --- | --- |
| Java value type | `long`, `String`, `BigDecimal`, `LocalDateTime` | Application code |
| JDBC type requested via setter | `setLong`, `setObject(..., Types.DECIMAL)` | Application code / JDBC API |
| SQL type of column or expression | `BIGINT`, `VARCHAR(254)`, `DECIMAL(15,2)` | Schema and SQL query |
| Internal type during comparison/planning | May be column type, parameter type, or converted expression | DBMS, optimizer, and driver |

Mismatches across layers can alter **semantics** (cast errors, rounding, timezone shifts) before affecting **performance**. Never change a bound type solely to trigger an index seek if doing so changes query results.

## 2. Illustrative Schema and Key Queries

Suppose we have an accounts table:

```sql
CREATE TABLE customer_account (
    account_id    BIGINT PRIMARY KEY,
    email         VARCHAR(254) NOT NULL UNIQUE,
    account_state SMALLINT NOT NULL,
    credit_limit  DECIMAL(15, 2) NOT NULL,
    created_at    TIMESTAMP NOT NULL
);

CREATE INDEX idx_customer_account_state
    ON customer_account (account_state);

CREATE INDEX idx_customer_account_created_at
    ON customer_account (created_at);
```

This is **illustrative near-standard SQL DDL**; index syntax, `TIMESTAMP`, string lengths, and collation rules vary by DBMS. An index on `account_state` is not automatically helpful if nearly all rows share one state; the index on `created_at` depends on the time ranges queried.

Queries to evaluate:

```sql
-- 64-bit integer primary key.
SELECT account_id, email FROM customer_account WHERE account_id = ?;

-- String unique key.
SELECT account_id, email FROM customer_account WHERE email = ?;

-- Small-integer column that may have skewed distribution.
SELECT COUNT(*) FROM customer_account WHERE account_state = ?;

-- Timestamp column; range condition may use an index.
SELECT COUNT(*) FROM customer_account
WHERE created_at >= ? AND created_at < ?;

-- Exact decimal update.
UPDATE customer_account SET credit_limit = ? WHERE account_id = ?;
```

Expected parameter contract:

| Column | SQL Type | Appropriate Java Setter | What to Verify |
| --- | --- | --- | --- |
| `account_id` | `BIGINT` | `setLong` | Avoid binding numeric IDs arbitrarily as strings |
| `email` | `VARCHAR(254)` | `setString`, matching driver string mode | Collation, how driver sends Unicode, and conversions |
| `account_state` | `SMALLINT` | `setShort` | Valid values and per-state selectivity |
| `credit_limit` | `DECIMAL(15,2)` | `setBigDecimal` | Decimal accuracy, precision, scale |
| `created_at` | `TIMESTAMP` | `setObject(..., Types.TIMESTAMP)` or `setTimestamp` | Timestamp type, timezone semantics, JDBC 4.2 support |

Setter choice is not just about "making queries fast": it must match **data types and business rules**. Indexes, statistics, and real data distribution then determine which access path the optimizer picks.

## 3. Choosing Parameter Types Consistent with SQL Columns

### 3.1. `BIGINT`: Do Not Turn IDs into Strings Unnecessarily

```java
String sql = "SELECT email FROM customer_account WHERE account_id = ?";

try (PreparedStatement statement = connection.prepareStatement(sql)) {
    statement.setLong(1, 501L);
    try (ResultSet result = statement.executeQuery()) {
        if (result.next()) {
            System.out.println(result.getString("email"));
        }
    }
}
```

If `setLong(1, 501L)` is replaced by `setString(1, "501")`, some DBs coerce the string to a number and still use the index; others may require different casts, throw errors, or choose poorer plans. **There is no universal rule that binding a string always causes a table scan**, yet unnecessary conversions increase coupling to driver and DBMS casting rules.

In particular, strings like `"00501"` or `"501x"` do not share integer-ID semantics. When inputs arrive from HTTP/JSON, validate and parse into `long` before binding instead of letting the DB decide how to convert invalid strings.

### 3.2. `DECIMAL`: Use `BigDecimal` to Preserve Exact Values

```java
BigDecimal amount = new BigDecimal("12345.60");
statement.setBigDecimal(1, amount);
```

`BigDecimal` represents exact base-10 decimals, matching `DECIMAL(15,2)`. By contrast, `double` is binary floating point; many decimal fractions such as `0.1` cannot be represented exactly in binary floating point. Using `setDouble` for currency can introduce conversion or comparison discrepancies, besides forcing the optimizer to handle a different input type from the column.

To enforce exact scale to two decimal places:

```java
BigDecimal normalized = amount.setScale(
        2, java.math.RoundingMode.UNNECESSARY);
statement.setBigDecimal(1, normalized);
```

`setScale(..., UNNECESSARY)` trims trailing redundant zeros while rejecting values that actually require rounding. For `DECIMAL(15,2)`, also validate business sign constraints and total precision; **driver parameter metadata never replaces schema constraints**.

### 3.3. `SMALLINT`: Bind Explicitly, Watch Data Distribution

```java
short state = 1;
statement.setShort(1, state);
```

Matching types is the first step. If `account_state = 1` matches 95% of rows while `account_state = 9` matches 0.1%, the same `account_state = ?` predicate can optimize very differently across the two inputs. That involves **selectivity and parameter-sensitive plans**, not a parameter-type bug.

### 3.4. `TIMESTAMP` and Java Date-Time Types

With JDBC 4.2, one way to bind is:

```java
import java.sql.Types;
import java.time.LocalDateTime;

LocalDateTime from = LocalDateTime.of(2026, 1, 1, 0, 0);
statement.setObject(1, from, Types.TIMESTAMP);
```

For `TIMESTAMP WITHOUT TIME ZONE` (or columns with local-date-time semantics), `LocalDateTime` can be appropriate. For columns storing absolute instants with timezones, clarify the `TIMESTAMP WITH TIME ZONE` / `OffsetDateTime` / UTC contract and driver support. **Never pick a date-time type solely because an execution plan looks nicer** if it changes timestamp meaning.

If a driver lacks JDBC 4.2 `LocalDateTime` support, a compatible fallback is `setTimestamp(index, Timestamp.valueOf(from))` when time semantics align. Verify boundary cases around timezones and daylight-saving time on your actual DB.

### 3.5. When `setObject` and an Explicit Target SQL Type Are Needed

`setObject(index, value)` is convenient, yet may force the driver to infer the SQL type from the Java class and context. In ambiguous cases, pass an explicit target SQL type:

```java
statement.setObject(1, 501L, java.sql.Types.BIGINT);
statement.setObject(2, new BigDecimal("120.00"),
                    java.sql.Types.DECIMAL);
```

This is standard API, though exact conversions still depend on the JDBC driver and DBMS. Never pass an arbitrary target type to `setObject` just to silence an exception. When a clear typed setter like `setLong` or `setBigDecimal` fits, prefer it for readability and predictability.

## 4. Implicit Type Conversion and Index Usage (*Sargability*)

**Sargability** describes whether a query predicate can be exploited efficiently by an access structure like an index. A direct predicate on an indexed column is usually a good baseline:

```sql
SELECT account_id
FROM customer_account
WHERE account_id = ?;
```

Compare with a version transforming the **column** in the predicate:

```sql
SELECT account_id
FROM customer_account
WHERE CAST(account_id AS VARCHAR(30)) = ?;
```

In the second query, the DB may need to evaluate `CAST(account_id AS VARCHAR(30))` over many rows rather than seeking directly in the `account_id` index. The actual impact still depends on the optimizer, expression indexes, cast type, and data: **do not claim every function on a column always disables every index**.

### Conversion on the Column Side vs. Parameter Side

```text
Usually desirable:
  Indexed BIGINT column  =  parameter bound/inferred as BIGINT
  DB has a chance to seek directly by key value

Potentially harmful:
  CONVERT/Cast(BIGINT column)  =  VARCHAR parameter
  DB may have to recompute expression across many column values
```

Some DBs coerce the **parameter** to the column type without harming the plan. Others coerce the **column** due to type precedence or collation rules. Therefore, never guess conversion direction from Java code alone; inspect the **execution plan** of the actual query.

### Timestamp Predicates: Avoid Wrapping Columns in Date Casts

Suppose you need records created on 2026-01-05:

```sql
-- Can prevent direct index usage on created_at:
SELECT account_id FROM customer_account
WHERE CAST(created_at AS DATE) = ?;

-- A clearer half-open range:
SELECT account_id FROM customer_account
WHERE created_at >= ? AND created_at < ?;
```

In the second form, bind start-of-day and start-of-**next-day** timestamps according to timezone/schema semantics. With an index on `created_at`, the DB can perform an index range scan—though there is still **no guarantee** the optimizer picks the index if most of the table falls in that window.

Transformations like `LOWER(email)`, `TRIM(email)`, or `SUBSTRING(email, ...)` can also affect plain index usage. If expression-based lookup is needed, evaluate suitable collations, normalized columns, or **expression indexes** when supported by the DB, rather than dropping string normalization blindly for speed.

### Conversions Can Break Correctness Before Hurting Speed

For example, comparing a `DECIMAL` price with a floating-point parameter, or mixing timezone-unaware timestamps, can yield wrong boundary behavior on `<`, `<=`, or `=`. A fast plan returning the wrong rows **is not a valid optimization**. When comparing binding approaches, verify **values and row counts** before comparing timings.

## 5. `VARCHAR`, `NVARCHAR`, and Unicode Strings: A DB-Sensitive Example

In DBMSs that distinguish Unicode vs. non-Unicode string types, the difference between `VARCHAR` and `NVARCHAR` can affect the parameter type received by the server and its comparison rules against the column.

For instance, in **Microsoft SQL Server**, consider a query on an indexed `email VARCHAR(254)` column:

```sql
SELECT account_id
FROM dbo.customer_account
WHERE email = ?;
```

Depending on Microsoft JDBC Driver version and settings, `setString` may transmit parameters in Unicode encoding; `setNString` and driver string properties also play specific roles. When the DB compares `NVARCHAR` against a `VARCHAR` column, **type conversion, collation, and index-access plans** can differ from when both sides are `VARCHAR`.

Avoid oversimplified conclusions:

- Do not claim "`setString` always sends `VARCHAR`" across all drivers.
- Do not claim "Unicode parameters always cause table scans" across every SQL Server collation and plan.
- Do not assume swapping `setNString` for `setString` preserves multilingual data semantics.

The proper process is inspecting the **real schema, collation, driver version, connection properties, and actual execution plan**. Whenever Unicode is required, choose column designs and parameter types that preserve data integrity; never sacrifice Vietnamese text accuracy just to trigger an index seek.

In PostgreSQL, MySQL, or Oracle, string type systems, character sets, and operator/index selection rules differ from SQL Server. Never blindly apply a Microsoft JDBC Driver setting to another product.

## 6. `NULL` and Optional Filters Also Affect Plans

For optional filter fields, applications often write:

```sql
SELECT account_id, email
FROM customer_account
WHERE (? IS NULL OR account_state = ?);
```

When the first parameter is `NULL`, the filter is bypassed. When non-`NULL`, **both parameter positions** must be bound with matching values and types. However, combining both modes via `OR` can prevent the optimizer from picking an optimal plan for both "filtered" and "unfiltered" executions.

Some DBs/drivers also struggle to infer marker types in standalone `? IS NULL` expressions, sometimes needing `CAST(? AS SMALLINT)` or explicit declarations where supported. **Never assume `setNull(1, Types.SMALLINT)` is handled identically by every DB** inside standalone parameter expressions.

When there are only two modes, two fixed SQL templates can be much clearer:

```java
String allSql = """
        SELECT account_id, email
        FROM customer_account
        ORDER BY account_id
        """;

String filteredSql = """
        SELECT account_id, email
        FROM customer_account
        WHERE account_state = ?
        ORDER BY account_id
        """;

// No filter -> prepare allSql.
// With filter -> prepare filteredSql and call setShort(1, state).
```

This exposes two distinct predicate shapes to the DB and simplifies plan inspection. The trade-off is separate cache entries per SQL template. For larger sets of optional filters, construct SQL safely under strict control, keeping parameter lists/types aligned and never concatenating **user values** into SQL.

Also remember:

```sql
WHERE optional_column = NULL
```

is not how to test for SQL `NULL`. Use `IS NULL` to match null columns; `?` placeholders and `setNull` do not alter SQL's three-valued logic.

## 7. Same Type, Same SQL, Yet Different Plans: Selectivity

Suppose a table holds one million accounts:

```text
account_state = 1   -> 950,000 rows (95%)
account_state = 9   ->   1,000 rows (0.1%)
Other states        ->  49,000 rows
```

For:

```sql
SELECT account_id
FROM customer_account
WHERE account_state = ?;
```

Value `9` is highly selective: an index access path can be very efficient. Value `1` matches nearly the whole table: a sequential/table scan may beat traversing an index and fetching heap rows repeatedly. **When the optimizer skips an index, it is not automatically a bug.**

Many DBMSs use histograms, distribution statistics, cardinality estimates, and query metrics to pick plans. Outdated or unrepresentative statistics lead to bad estimates. When diagnosing, compare **estimated rows** vs. **actual rows** in DB execution plans.

### A Reused Plan May Not Suit Every Value

Prepared statements and plan caches avoid repeated compilation, yet a plan chosen for a rare value may perform poorly for a common value—and a scan plan compiled for a common value can be terribly slow for a rare value matching only a few rows.

Mechanisms to understand, whose names and behavior depend on the DBMS:

| DBMS | Concepts to Investigate | Do Not Assume |
| --- | --- | --- |
| **SQL Server** | *Parameter sniffing*, parameter-sensitive plan optimization, plan cache | Every cached plan is bad, or all DB versions share one plan |
| **PostgreSQL** | Custom plan vs. generic plan for prepared statements; driven by preparation policy and stats | `EXPLAIN` on a literal always reflects long-lived pgJDBC plans |
| **Oracle** | Bind variable peeking, adaptive cursor sharing, version-specific optimizer behavior | One bind variable always locks in a single plan forever |
| **MySQL** | Optimizer, prepared-statement behavior, server/driver parameter handling | Every SQL Server/PostgreSQL plan-cache behavior exists identically |

Whether the JDBC driver uses **server-side prepared statements** or another preparation mode also changes how SQL travels. Some drivers use thresholds or properties to decide when to prepare server-side. **Calling `Connection.prepareStatement(...)` once does not guarantee the DB created a server prepared statement or is reusing a specific plan.**

To evaluate realistically, inspect the DBMS, driver, prepare configuration, execution counts, bound values, and the plan observed **in real execution context**, rather than relying on one manual query in an admin console.

## 8. Complete Java Example: Explicit Bind Contract

The repository below uses Java 17+ and `DataSource`. Its goal is keeping **SQL templates stable, parameter types explicit, and resource lifecycles short**. This forms a solid baseline before tuning query plans.

Illustrative file `AccountQueryRepository.java`:

```java
import java.math.BigDecimal;
import java.math.RoundingMode;
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.ResultSet;
import java.sql.SQLException;
import java.sql.Types;
import java.time.LocalDateTime;
import java.util.Objects;
import java.util.Optional;
import javax.sql.DataSource;

public final class AccountQueryRepository {
    private static final String FIND_BY_EMAIL = """
            SELECT account_id, email, credit_limit
            FROM customer_account
            WHERE email = ?
            """;

    private static final String COUNT_BY_STATE = """
            SELECT COUNT(*)
            FROM customer_account
            WHERE account_state = ?
            """;

    private static final String COUNT_CREATED_RANGE = """
            SELECT COUNT(*)
            FROM customer_account
            WHERE created_at >= ? AND created_at < ?
            """;

    private static final String UPDATE_CREDIT = """
            UPDATE customer_account
            SET credit_limit = ?
            WHERE account_id = ?
            """;

    public record Account(
            long id, String email, BigDecimal creditLimit) {
    }

    private final DataSource dataSource;

    public AccountQueryRepository(DataSource dataSource) {
        this.dataSource = Objects.requireNonNull(dataSource, "dataSource");
    }

    public Optional<Account> findByEmail(String email)
            throws SQLException {
        Objects.requireNonNull(email, "email");

        try (Connection connection = dataSource.getConnection();
             PreparedStatement statement =
                     connection.prepareStatement(FIND_BY_EMAIL)) {
            // email column is declared VARCHAR in the sample schema.
            statement.setString(1, email);

            try (ResultSet rs = statement.executeQuery()) {
                if (!rs.next()) {
                    return Optional.empty();
                }
                return Optional.of(new Account(
                        rs.getLong("account_id"),
                        rs.getString("email"),
                        rs.getBigDecimal("credit_limit")));
            }
        }
    }

    public long countByState(short state) throws SQLException {
        try (Connection connection = dataSource.getConnection();
             PreparedStatement statement =
                     connection.prepareStatement(COUNT_BY_STATE)) {

            statement.setShort(1, state);

            try (ResultSet rs = statement.executeQuery()) {
                if (!rs.next()) {
                    throw new SQLException("COUNT query returned no row");
                }
                return rs.getLong(1);
            }
        }
    }

    public long countCreatedBetween(
            LocalDateTime fromInclusive,
            LocalDateTime toExclusive) throws SQLException {

        Objects.requireNonNull(fromInclusive, "fromInclusive");
        Objects.requireNonNull(toExclusive, "toExclusive");
        if (!fromInclusive.isBefore(toExclusive)) {
            throw new IllegalArgumentException("Invalid time interval");
        }

        try (Connection connection = dataSource.getConnection();
             PreparedStatement statement =
                     connection.prepareStatement(COUNT_CREATED_RANGE)) {

            // JDBC 4.2; verify driver support for java.time.
            statement.setObject(1, fromInclusive, Types.TIMESTAMP);
            statement.setObject(2, toExclusive, Types.TIMESTAMP);

            try (ResultSet rs = statement.executeQuery()) {
                if (!rs.next()) {
                    throw new SQLException("COUNT query returned no row");
                }
                return rs.getLong(1);
            }
        }
    }

    public boolean updateCreditLimit(long id, BigDecimal rawAmount)
            throws SQLException {
        Objects.requireNonNull(rawAmount, "rawAmount");
        if (id <= 0) {
            throw new IllegalArgumentException("id must be positive");
        }

        final BigDecimal amount;
        try {
            amount = rawAmount.setScale(2, RoundingMode.UNNECESSARY);
        } catch (ArithmeticException failure) {
            throw new IllegalArgumentException(
                    "Credit limit must fit scale 2 exactly", failure);
        }
        if (amount.signum() < 0 || amount.precision() > 15) {
            throw new IllegalArgumentException(
                    "Credit limit is outside DECIMAL(15,2) range");
        }

        try (Connection connection = dataSource.getConnection();
             PreparedStatement statement =
                     connection.prepareStatement(UPDATE_CREDIT)) {

            statement.setBigDecimal(1, amount);
            statement.setLong(2, id);
            int updated = statement.executeUpdate();
            if (updated > 1) {
                throw new SQLException("Expected at most one account");
            }
            return updated == 1;
        }
    }
}
```

Usage:

```java
AccountQueryRepository repository = new AccountQueryRepository(dataSource);

var account = repository.findByEmail("user@example.test");
long activeRows = repository.countByState((short) 1);

long created = repository.countCreatedBetween(
        LocalDateTime.of(2026, 1, 1, 0, 0),
        LocalDateTime.of(2026, 2, 1, 0, 0));

boolean updated = repository.updateCreditLimit(
        501L, new BigDecimal("15000.00"));
```

Notable choices:

| Code Decision | Benefit |
| --- | --- |
| Constant SQL with `?` placeholders | Stabilizes SQL templates, avoids concatenating untrusted data |
| `setShort` for `SMALLINT` | Communicates intent matching the schema |
| `setBigDecimal` for `DECIMAL` | Prevents binary floating-point rounding errors on currency |
| `setObject(..., Types.TIMESTAMP)` | Explicitly specifies target temporal SQL type |
| `created_at >= ? AND created_at < ?` | Avoids casting the entire timestamp column in predicates |
| `try-with-resources` | Closes `ResultSet`, statement, and connection even on error |
| No `EXPLAIN` per request | Avoids diagnostic overhead on business execution paths |

Each method runs one standalone SQL statement; the example does not require multi-statement transactions. If business logic involves multiple `UPDATE`s that must be atomic, put them on the **same `Connection` with `autoCommit = false`**, managing `commit()/rollback()` at the transaction-owner layer. **Accurate bind types and good plans do not replace transactions.**

## 9. Inspecting Execution Plans with Representative Bind Values

To tell whether a parameter type altered the access path, inspect the **actual DB query plan**, not just Java-side speed. Tools include:

| DBMS | Common Tools | What to Observe |
| --- | --- | --- |
| PostgreSQL | `EXPLAIN`, `EXPLAIN (ANALYZE, BUFFERS)` | Seq Scan/Index Scan, estimated vs. actual rows, buffers, timing |
| SQL Server | Actual execution plan, `SET STATISTICS IO/TIME`, DMVs/Query Store | Index Seek/Scan, `CONVERT_IMPLICIT`, estimate vs. actual, logical reads |
| MySQL | `EXPLAIN`, `EXPLAIN ANALYZE` on supported versions | Access method, rows examined, estimates, and actual timing |
| Oracle | `DBMS_XPLAN`, execution statistics, and SQL monitoring tools | Access path, predicate information, bind-related behavior |

**Tool names and capabilities depend on DBMS version.** There is no standard `PreparedStatement.getExecutionPlan()` method in JDBC returning identical plans across databases.

### PostgreSQL Example: Running `EXPLAIN` via JDBC

Use this snippet only in a **test environment** with matching tables; it runs a `SELECT` to inspect the access path. Java code:

```java
String explainSql = """
        EXPLAIN (ANALYZE, BUFFERS)
        SELECT account_id, email
        FROM customer_account
        WHERE account_id = ?
        """;

try (Connection connection = dataSource.getConnection();
     PreparedStatement statement =
             connection.prepareStatement(explainSql)) {

    statement.setLong(1, 501L);

    try (ResultSet plan = statement.executeQuery()) {
        while (plan.next()) {
            System.out.println(plan.getString(1));
        }
    }
}
```

In PostgreSQL, `EXPLAIN ANALYZE` **actually runs the query** to gather stats. This example only runs a `SELECT` so it writes no data, yet the query can still be heavy and compete for resources. Never run it unconditionally on production `UPDATE`/`DELETE` statements: `EXPLAIN ANALYZE` on DML can **execute and mutate data** unless properly isolated and rolled back.

Information to examine:

- **Access path:** index lookup/scan vs. sequential scan, plus optimizer cost rationale.
- **Estimated rows vs. actual rows:** how many rows the DB expected vs. actually produced.
- **Predicate / filter:** whether column casts appear inside search predicates.
- **Buffers/IO:** whether data-page reads truly drop.
- **Execution time:** measure repeatedly to avoid misleading buffer-cache warmth effects.

### Important: Manual `EXPLAIN` May Differ from Application Plans

An `EXPLAIN` run from a separate `PreparedStatement` can be prepared and optimized in a **different** context from a statement the app has run thousands of times. Likewise, a literal SQL query in an admin tool may get a custom plan while an application prepared statement later switches to a generic/cached plan.

When investigating parameter sniffing or generic plans, **observe plans attached to actual statements in real connections/sessions**, with matching preparation modes and parameter types. Tools like Query Store, statement statistics, or `EXPLAIN EXECUTE`/DB prepared-statement views must be used per product, never guessed from a single plan snapshot.

## 10. Designing Controlled Experiments to Compare Parameter Types

Changing `setLong` to `setString` and seeing a query speed up or slow down **does not prove** parameter type was the cause. Timings can shift because caches warmed up, result row counts differed, connections differed, plans were recompiled, or DB background load changed.

A reliable workflow:

1. **Hold schema, indexes, and statistics fixed** while comparing two variants; record actual DDL and column types.
2. **Choose representative inputs:** common values, rare values, non-matching values; for time ranges, test both narrow and wide spans.
3. **Preserve result semantics:** both binding variants must return identical rows and values, otherwise the performance comparison is invalid.
4. **Record SQL template, setter, and Java type:** `setLong`, `setString`, `setObject(..., Types.X)`, `setNull`, and parameter positions.
5. **Record DBMS, JDBC driver, version, collation, and prepared-statement settings** (server-side prepare on/off, pooling/caching).
6. **Perform controlled warm-up**, then measure multiple rounds and latency distributions; isolate startup, connection creation, and statement preparation noise.
7. **Capture plans and stats:** estimated/actual rows, index access, filters, I/O, and server CPU if available.
8. **Compare the full query lifecycle:** preparation, execution, `ResultSet` transfer, mapping, and cleanup.
9. **Repeat under realistic concurrency:** verify plan caches and connection pool limits.
10. Adopt changes only if **results are exact, gains are consistent, and no data risks are introduced**.

An experiment log table:

| Variant | Bind Style | Sample Input | Correct Output? | Plan / I/O / Timing |
| --- | --- | --- | --- | --- |
| A | `setLong(1, 501L)` for `BIGINT` | Existing ID | To verify | Measure on real DB |
| B | `setString(1, "501")` for `BIGINT` | Same ID | To verify | Measure on real DB; may trigger conversion |
| C | `setShort(1, (short) 1)` | Common state | To verify | Measure high/low selectivity |
| D | `setShort(1, (short) 9)` | Rare state | To verify | Compare with reused plan |
| E | `setBigDecimal(1, price)` | Standard `DECIMAL` price | To verify | Check precision and plan |
| F | `setObject(..., Types.TIMESTAMP)` | Date range | To verify | Compare against column casting |

No fabricated performance numbers appear in this table. Real numbers must come from benchmarks/`EXPLAIN` on your target DB. If there is no meaningful difference, **keep properly typed binds and simple code** instead of adding database-specific workarounds.

### Java-Side Timing Alone Does Not Pinpoint Where Time Went

```java
long startNanos = System.nanoTime();

try (PreparedStatement statement = connection.prepareStatement(SQL)) {
    statement.setLong(1, id);
    try (ResultSet rs = statement.executeQuery()) {
        while (rs.next()) {
            // Consume results identically on every run.
        }
    }
}

long elapsedNanos = System.nanoTime() - startNanos;
```

This measures total Java-side duration covering prepare, bind, server execution, network, fetch, mapping, and cleanup. While useful from the caller's perspective, it **does not isolate how much time the query optimizer or server spent**. Correlate with DB metrics and actual execution plans to determine root causes.

Never measure one variant up to `executeQuery()` without draining `ResultSet`, while iterating all rows on the other variant: that compares two unequal workloads, especially when drivers fetch lazily.

## 11. Impact of Plan Caches, Connection Pools, and Statistics

Parameter types also interact with prepared-statement lifecycles:

```text
DataSource / pool
    |
    +-- Physical Connection A -> prepared statement / plan context A
    |
    +-- Physical Connection B -> prepared statement / plan context B
    |
    +-- Physical Connection C -> prepared statement / plan context C

Same SQL template, yet:
 - different prepare timestamps,
 - different initial parameters or selectivity,
 - different session options and cache state,
 - different DB plans chosen or reused.
```

Not every database scopes plans per connection, and not every driver caches identically. However, **measuring a single connection** may fail to represent multi-connection pooled workloads.

Questions to check:

- Was the SQL prepared server-side or only client-side by the driver?
- Does the driver have a threshold before switching to server-side prepared statements?
- Is the DB using a generic/cached plan or planning for current bind values?
- Are distribution statistics fresh and granular enough?
- Are different code paths binding conflicting types for the same SQL template?
- Do differing session options, collations, or schemas fragment plan caches?
- Does a very common value cause regressions for rare values when sharing a plan?

**Prepared-statement caching is separate from query-plan caching.** Drivers/pools may cache metadata or statement handles while the optimizer still re-plans; conversely, a DB may share plans even for non-`PreparedStatement` SQL. Never treat a "pool cache hit" as proof an execution plan was reused.

### When the Same SQL Has Unstable Performance

If latency swings wildly across parameter inputs, classify by symptom:

| Symptom | Hypothesis to Test | How to Verify |
| --- | --- | --- |
| Integer ID sometimes triggers table scan | Implicit conversion or unsuitable index | Inspect plan predicate, schema, actual bind type |
| Common state slow, rare state fast | Expected selectivity difference | Check actual rows, I/O, stats, per-value plans |
| Rare value suddenly slows down after warm-up | Ill-fitting cached/generic plan | Inspect plans before/after repeated executions, DB mechanics |
| Email `VARCHAR` varies with driver settings | Unicode/collation/type conversion | Check server-seen parameter type, index predicate, driver config |
| Timestamp range ignores index | Column cast or overly wide range | Compare range SQL vs. column `CAST`, check actual rows |
| All values slow during peak load | Pool/locks/I/O/CPU rather than parameter types | Check wait stats, pool metrics, server latency |

Do not merely slap `CAST` onto SQL to force an index while ignoring stale statistics, cardinality, or index design. **Not every scan is a bug needing a fix.**

## 12. `NULL` Types, Metadata, and Limits of JDBC Introspection

When a value can be `NULL`, specifying the SQL type explicitly reduces ambiguity:

```java
if (email == null) {
    statement.setNull(1, java.sql.Types.VARCHAR);
} else {
    statement.setString(1, email);
}
```

This snippet applies to **parameters in a SQL statement permitting `NULL`**. In our sample schema, `email` is `NOT NULL`; attempting to write `NULL` there should be rejected by the DB. In a predicate like `email = ?`, binding `NULL` **will not** match rows where email is `NULL`; use `IS NULL` per SQL semantics.

You can inspect `ParameterMetaData`:

```java
var parameterMeta = statement.getParameterMetaData();
int count = parameterMeta.getParameterCount();
int sqlType = parameterMeta.getParameterType(1);
```

However, **`ParameterMetaData` may not be fully supported by the driver** or may return unknown types when a marker sits inside an expression. Do not treat `getParameterType(1)` as the sole source of truth for picking setters or inferring plans. To confirm performance, examine all four:

- Column types from DDL/`DatabaseMetaData`.
- Values and setters used by the application.
- Parameter types actually inferred/received by the DB, if exposed by DB tooling.
- Conversion expressions and access paths in the actual execution plan.

A driver can throw `SQLFeatureNotSupportedException` on a metadata getter even while `PreparedStatement` executes normally. Separate optional introspection errors from real SQL failures; never catch every `SQLException` from `executeQuery()` assuming it was merely unsupported metadata.

## 13. Common Performance and Correctness Mistakes

| Practice | Risk | Better Approach |
| --- | --- | --- |
| Binding all parameters with `setString` | Unnecessary casts, format errors, DB-dependent plans | Use setters matching SQL types and business rules |
| Using `setDouble` for `DECIMAL` currency | Binary floating-point rounding and unwanted bind type | Use `BigDecimal`/`setBigDecimal` |
| Equating `setString` with wire type `VARCHAR` | Driver Unicode settings may differ | Verify what type the server sees on target DB |
| Wrapping indexed columns in unnecessary `CAST` | Can make predicates non-sargable | Keep columns unwrapped and bind matching types |
| Using `CAST(created_at AS DATE)` for date filters | Can hinder index range seeks | Use half-open timestamp ranges when semantics match |
| Using `(? IS NULL OR col = ?)` for every filter | Single plan may fit neither mode well | Consider separate stable SQL templates per mode |
| Assuming index scan/seq scan is always bad | On huge result sets, scan can beat index lookups | Compare estimated/actual rows, I/O, total time |
| Testing only a single parameter value | Misses data skew and parameter-sensitive plans | Test common, rare, and non-matching values |
| Using literal `EXPLAIN` to assume server-prepare plans | Plan may differ in real JDBC context | Check session, binds, preparation, and actual plans |
| Measuring only the first run | Skewed by warm-up, caches, and connection setup | Measure multiple rounds and document conditions |
| Comparing two bindings returning different row counts | Benchmarks unequal work and hides wrong data | Verify identical results before comparing speed |
| Tuning bind types by altering timezone semantics | Can return shifted timestamps | Choose correct temporal type and meaning first |
| Assuming `ParameterMetaData` is always accurate | Getters may return `UNKNOWN` or be unsupported | Cross-check DDL and DB diagnostic tools |
| Concatenating strings into SQL to "skip prepare" | SQL injection and fragmented SQL templates | Keep using parameterized `PreparedStatement` |
| Sizing huge statement caches without measuring | Wastes memory/handles and retains poor plans | Measure both performance and resource budgets |
| Swallowing `SQLException` when switching setters | Hides type/constraint/SQL errors | Propagate errors and fix the data contract |

## 14. Integration Testing and Practice Scenarios

Testing must run against your real **DBMS, JDBC driver, version, collation, schema, and dataset**. Mock `PreparedStatement` verifies setter call order, yet **cannot prove** whether the optimizer picks an index or triggers an implicit conversion.

| Test Case | What to Verify |
| --- | --- |
| `BIGINT` bound with `setLong` | Correct values, matching column type, sensible PK index plan |
| Passing string for the same ID in test | Equivalent output or proper rejection; any conversion appearing? |
| `VARCHAR` email on SQL Server | Do actual driver/collation cause predicate conversion? |
| `DECIMAL(15,2)` with `BigDecimal` | Exact values, no unintended rounding |
| Narrow vs. wide `created_at` intervals | Row counts and index/range scans align with statistics? |
| Rare vs. common states | Actual rows differ; which plan does optimizer pick after warm-up? |
| Binding `NULL` in nullable filters | Correct SQL semantics, parameter type inferred properly? |
| Multiple physical connections in a pool | Any per-connection differences in prepare/plan/latency? |
| JDBC driver upgrade | Do results, wire parameter types, or plans change? |
| Updating stats/indexes in test | Evidence-based before/after comparison of estimates, plans, and I/O |
| High concurrent load | Separate CPU/I/O/lock/pool bottlenecks from type-conversion costs |

### Exercise 1 — Two Types for One Primary Key

An `account_id BIGINT` column has a primary-key index. One method calls `setLong(1, 501L)` and another calls `setString(1, "501")`. Can you state that the second always causes a table scan?

**Answer:** No. Conversion behavior and plan choice depend on the DBMS and driver. However, `setLong` expresses the integer contract cleanly and avoids redundant casts. Inspect the plan and verify outputs on the real DB to determine impact.

### Exercise 2 — Why an Index Was Not Chosen

The query `WHERE account_state = ?` has an index; with parameter `1` the DB chooses a scan, while with `9` it picks the index. Is this definitely an optimizer bug?

**Answer:** No. If `1` matches nearly the entire table while `9` matches very few rows, choosing different access paths can be completely reasonable. Compare actual rows, I/O cost, and statistics; treat it as an issue only when the plan is shown to be suboptimal for the workload.

### Exercise 3 — Date-Time Expressions

Why can `CAST(created_at AS DATE) = ?` perform worse than `created_at >= ? AND created_at < ?` on an indexed column? What must you account for so both return identical results?

**Hint:** Casting the column can impair index range seeks. Determine start/end-of-day boundaries using the exact timezone, precision, and timestamp semantics, then compare outputs.

### Exercise 4 — Financial Precision

An app writes a credit limit to `DECIMAL(15,2)` using `setDouble` for `0.1`. What problem can arise besides query speed?

**Answer:** `double` suffers binary floating-point representation discrepancies. Use `BigDecimal` with explicit precision/scale rules; never trade correctness for speed.

### Exercise 5 — SQL Server and Unicode

A query on a `VARCHAR` column changes its plan when altering the JDBC driver's string-parameter configuration. Can you conclude "Unicode always disables indexes"?

**Answer:** No. Check the actual parameter type, conversion direction, collation, index predicate, and actual plan. Unicode impact is not uniform across all SQL Server setups.

### Exercise 6 — Plan Cache and Skewed Parameters

A prepared statement runs fast for a common status yet becomes very slow for a rare status after repeated executions. Besides bind type, what should you inspect?

**Hint:** Plan cache, DBMS-specific parameter sniffing / generic vs. custom plans, skewed data, statistics, and estimated vs. actual rows. Inspect plans under the server-side prepare context the real app uses.

### Exercise 7 — `EXPLAIN` and DML

Why should you never run `EXPLAIN ANALYZE UPDATE customer_account ...` directly against production data just to check a plan?

**Answer:** On DBMSs like PostgreSQL, `EXPLAIN ANALYZE` **executes the DML statement**, causing real mutations. Test in a controlled environment with proper transaction/rollback rules without risking production data.

### Exercise 8 — Concluding from One Measurement

One run of `setString` took 3 ms while `setLong` took 5 ms. Can you conclude `setString` is faster for `BIGINT`?

**Answer:** No. Compare repeated runs with verified equivalent outputs, steady workload and cache state, sufficient samples, plans, I/O, and latency distributions. A single timing never proves causation.

### Exercise 9 — Optional Filter Conditions

A search API has an optional status filter, and the current query always uses `(? IS NULL OR account_state = ?)`. Propose an alternative so the DB can optimize both modes separately.

**Hint:** Use two parameterized SQL templates: omit `WHERE account_state` when unfiltered, and use `WHERE account_state = ?` with `setShort` when filtered. Check performance/caching and never concatenate user values into SQL.

## Summary

To **evaluate interactions between parameter types and query plans** in JDBC, start from the data contract: `BIGINT` columns use matching integer types, `DECIMAL` uses `BigDecimal`, and strings/timestamps respect SQL types along with DB Unicode/timezone semantics. Next, inspect how the driver actually binds values, whether the DB casts the column or the parameter, and whether predicates remain index-friendly. **A correct bind type alone does not guarantee a consistently fast plan**: selectivity, statistics, generic/cached plans, skewed distributions, and driver configuration all shape optimizer choices. Use `EXPLAIN`/actual execution plans, test representative parameter values, verify identical outputs, and measure multiple runs under realistic load. Finally, keep `PreparedStatement` parameterized, close `ResultSet`/statement/connection cleanly, and adopt DB-specific optimizations only when backed by empirical evidence.
