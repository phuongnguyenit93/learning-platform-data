# Evaluating the Limits of `PreparedStatement` for Security and Performance

## 1. What problems does `PreparedStatement` solve?

**JDBC (Java Database Connectivity)** provides the Java API for accessing relational databases. When executing SQL with dynamic data, `java.sql.PreparedStatement` lets you declare the **statement structure** with `?` placeholders and pass **values** via `setString()`, `setLong()`, `setDate()`, or other `setXxx()` methods.

For example, a system allows users to look up an order by ID:

```java
String sql = "SELECT id, status FROM orders WHERE id = ?";

try (PreparedStatement statement = connection.prepareStatement(sql)) {
    statement.setLong(1, orderId);

    try (ResultSet rs = statement.executeQuery()) {
        while (rs.next()) {
            System.out.println(rs.getLong("id") + ": "
                    + rs.getString("status"));
        }
    }
}
```

Here `connection` is an open `java.sql.Connection` owned by the caller. The code uses `java.sql` types and does not close the connection because the example scope only manages the statement and result set.

Parameterization provides **two key benefits**:

1. **Security:** dynamic values are transmitted as data rather than concatenated into SQL text, mitigating SQL injection at properly bound positions.
2. **Statement reuse:** multiple executions can reuse the same SQL structure and statement object; the driver/DBMS *may* optimize repeated preparation or execution.

However, the claim that "using `PreparedStatement` always makes SQL safe and faster" is **inaccurate**. It does not protect dynamically concatenated SQL parts, does not enforce user permissions, and does not automatically turn an unindexed SQL query into an efficient one.

## 2. The core boundary: SQL structure vs. SQL values

`PreparedStatement` can be viewed as a fixed SQL statement description paired with a separate set of supplied values:

```mermaid
flowchart TD
    A[Application] --> B[SQL structure with ? markers]
    A --> C[Values from input]
    B --> D[PreparedStatement]
    C --> E[setXxx at each position]
    E --> D
    D --> F[JDBC Driver]
    F --> G[Database executes SQL]
```

Example:

```sql
SELECT id, email
FROM account
WHERE email = ? AND active = ?;
```

```java
statement.setString(1, "mai@example.test");
statement.setBoolean(2, true);
```

The first `?` receives a **string value**, and the second receives a **boolean value**. JDBC numbers parameters starting from **1**. The value `"mai@example.test"` may contain quotes or special characters yet remains a **data value**, never turning into new SQL syntax concatenated by the application.

Whether the driver sends the query to the server as a *server-side prepared statement* or handles parameters on the client depends on the driver and configuration. The key API guarantee is that **the application supplies SQL structure and parameters separately**; do not assume every driver immediately issues a physical `PREPARE` on the server upon calling `connection.prepareStatement(sql)`.

## 3. SQL injection protection and its limits

### Direct string concatenation is the risk point

The following snippet is **unsafe** if `emailInput` comes from untrusted data:

```java
// WRONG: untrusted data becomes part of SQL syntax.
String sql = "SELECT id FROM account WHERE email = '"
        + emailInput + "'";

try (Statement statement = connection.createStatement();
     ResultSet rs = statement.executeQuery(sql)) {
    // ...
}
```

A user can enter quote characters or SQL syntax, altering the concatenated statement from the original email lookup. Never try to patch this with a few manual `replace("'", "''")` calls, because escaping also depends on dialect, encoding, and syntactic context.

Replace it with:

```java
String sql = "SELECT id FROM account WHERE email = ?";

try (PreparedStatement statement = connection.prepareStatement(sql)) {
    statement.setString(1, emailInput);

    try (ResultSet rs = statement.executeQuery()) {
        while (rs.next()) {
            System.out.println(rs.getLong("id"));
        }
    }
}
```

The `emailInput` value is always passed in a **value expression** position and cannot turn into `OR`, `UNION`, or a second SQL statement concatenated by application code. This is the primary goal of parameterization.

### `PreparedStatement` does not protect SQL assembled outside placeholders

This pattern remains vulnerable:

```java
// WRONG: userId is parameterized, yet an extra clause is concatenated directly.
String sql = "SELECT id, amount FROM payment "
        + "WHERE user_id = ? ORDER BY " + userSortExpression;

try (PreparedStatement statement = connection.prepareStatement(sql)) {
    statement.setLong(1, userId);
    // ...
}
```

`userSortExpression` has already become **SQL structure** before the statement is prepared. Having a placeholder elsewhere does not make it safe. Likewise, dynamically concatenating table names, column names, operators, `WHERE` clauses, `JOIN` expressions, or entire `ORDER BY` segments from untrusted input is not protected by other bound parameters.

### "Safe from injection" does not mean "authorized access"

Suppose a multi-tenant application executes:

```sql
SELECT id, total
FROM invoice
WHERE id = ?;
```

This query may prevent injection on `id`, yet still return another tenant's invoice if the application fails to enforce authorization. A safer SQL query regarding **data partitioning** is:

```sql
SELECT id, total
FROM invoice
WHERE id = ? AND tenant_id = ?;
```

Both parameters must come from appropriate sources: `id` is the target object, while `tenant_id` should come from the server's **trusted authentication/authorization context**, never trusting an arbitrary tenant ID sent by the client. Access control may also require coordinating application logic, database policies, least-privilege DB accounts, and security testing.

**`PreparedStatement` prevents data from being interpreted as syntax at bound positions; it does not check whether the user is allowed to read or modify that record.**

## 4. What cannot be replaced with `?`

`PreparedStatement` placeholders are for **data values**, not arbitrary object names or SQL syntax.

| Component | Bind with `?`? | Example / Approach |
| --- | --- | --- |
| ID, email, amount, timestamp | Yes | `WHERE id = ?`; `statement.setLong(1, id)` |
| `INSERT` or `UPDATE` values | Yes | `SET status = ?` |
| `NULL` values | Yes, with appropriate type | `setNull(index, Types.VARCHAR)` |
| Table name | No | Select from whitelist or trusted config mapping |
| Column name | No | Select from permitted columns |
| `ASC` / `DESC` keywords | No | Select via logic branch or enum |
| Arbitrary SQL operators and expressions | No | Build only controlled expressions |
| Element count in `IN (...)` | Does not auto-expand | Generate exact number of placeholders per element |
| `LIMIT` or `OFFSET` values | Depends on dialect and supported positions | Some DBs allow value binding; still validate bounds |

Example of mistaken intent:

```java
// SEMANTICALLY WRONG: ? is a value expression, not a column name.
String sql = "SELECT id FROM account ORDER BY ?";
statement.setString(1, "created_at");
```

If the driver/DB accepts this, it may treat `"created_at"` as **a constant string**, not an instruction to sort by the `created_at` column. Results will not be ordered as expected. Never try to pass table names or SQL fragments into `setString()` to "make them safe".

### Selecting a sort column via whitelist

A safe way to build dynamic SQL is mapping a client request to **one of the fixed expressions** defined by the application:

```java
enum AccountSort {
    NEWEST("created_at DESC, id DESC"),
    EMAIL("email ASC, id ASC");

    final String sqlOrderBy;

    AccountSort(String sqlOrderBy) {
        this.sqlOrderBy = sqlOrderBy;
    }
}

String sql = """
        SELECT id, email, created_at
        FROM account
        WHERE tenant_id = ?
        ORDER BY
        """ + sort.sqlOrderBy;

try (PreparedStatement statement = connection.prepareStatement(sql)) {
    statement.setLong(1, authenticatedTenantId);
    try (ResultSet rs = statement.executeQuery()) {
        // Read data.
    }
}
```

This snippet assumes `sort` is a resolved enum value and `authenticatedTenantId` comes from a trusted context. Dynamic SQL still exists, yet only **two predefined statement structures** are possible. Avoid mappings like `"created_at " + request.getDirection()` when sort direction has not been constrained.

## 5. Three easily confused cases: `LIKE`, `IN`, and conditional lists

### `LIKE ?` blocks injection but does not disable wildcards

Consider:

```sql
SELECT id, name FROM customer WHERE name LIKE ?;
```

`%` or `_` in SQL `LIKE` are **pattern wildcards**, not injection syntax. If the application passes `"%" + keyword + "%"`, a user typing `%` can make the query match far more rows than intended even though it is bound completely safely.

If business logic needs to match a **literal character string**, escape `LIKE` special characters according to your dialect. Illustrative example for a DBMS supporting `ESCAPE '!'`:

```java
static String escapeLikeLiteral(String value) {
    return value.replace("!", "!!")
                .replace("%", "!%")
                .replace("_", "!_");
}

String sql = """
        SELECT id, name
        FROM customer
        WHERE name LIKE ? ESCAPE '!'
        """;

try (PreparedStatement statement = connection.prepareStatement(sql)) {
    statement.setString(1, "%"
            + escapeLikeLiteral(keyword) + "%");
    try (ResultSet rs = statement.executeQuery()) {
        // Read rows whose name contains the literal keyword.
    }
}
```

This addresses **search semantics**, complementing injection protection. `ESCAPE` conventions and collation/case sensitivity can differ across DBMSs; test with your target driver.

### One `?` does not replace an entire `IN` list

The following example does not produce a list of IDs as desired:

```java
// WRONG intent: one placeholder accepts a single value.
String sql = "SELECT * FROM product WHERE id IN (?)";
statement.setString(1, "1,2,3");
```

The string `"1,2,3"` is **a single value**, not three parameters `1`, `2`, `3`. You can generate placeholders matching the **validated list size**, then bind each element:

```java
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.ResultSet;
import java.sql.SQLException;
import java.util.ArrayList;
import java.util.Collections;
import java.util.List;

static List<Long> findProductIds(
        Connection connection, List<Long> ids) throws SQLException {
    if (ids == null || ids.isEmpty()) {
        return List.of();
    }
    if (ids.size() > 500) {
        throw new IllegalArgumentException("Too many ids");
    }

    String placeholders =
            String.join(",", Collections.nCopies(ids.size(), "?"));
    String sql = "SELECT id FROM product WHERE id IN ("
            + placeholders + ") ORDER BY id";

    List<Long> result = new ArrayList<>();
    try (PreparedStatement statement = connection.prepareStatement(sql)) {
        for (int i = 0; i < ids.size(); i++) {
            Long id = ids.get(i);
            if (id == null) {
                throw new IllegalArgumentException("Null id");
            }
            statement.setLong(i + 1, id);
        }

        try (ResultSet rs = statement.executeQuery()) {
            while (rs.next()) {
                result.add(rs.getLong("id"));
            }
        }
    }
    return result;
}
```

The dynamic structure here **only generates `?` markers matching element count**; ID values are still bound. The threshold 500 is an **illustrative business limit**, not a universal JDBC limit. Drivers and DBs may limit parameter counts, SQL length, or request size; for very large lists, consider temporary tables, joins against staging tables, DB-supported array/table-valued parameters, or chunked processing.

### Assembling optional `WHERE` conditions

Many search screens filter by status, date range, or name. You can assemble SQL structure from a **predefined set of conditions**, appending each only when input is present:

```java
StringBuilder sql = new StringBuilder(
        "SELECT id, status FROM orders WHERE tenant_id = ?");
if (status != null) {
    sql.append(" AND status = ?");
}
sql.append(" ORDER BY id");

try (PreparedStatement statement =
             connection.prepareStatement(sql.toString())) {
    statement.setLong(1, authenticatedTenantId);
    if (status != null) {
        statement.setString(2, status);
    }
    // executeQuery() and process ResultSet.
}
```

This **combines fixed, controlled SQL fragments**; never append arbitrary query expressions sent by users. Each combination of conditions produces a different *SQL shape*, affecting statement caches and execution plans: this is one of the performance trade-offs of dynamic queries.

## 6. Binding the right types and handling `NULL`

Parameterization does not mean every piece of data should be turned into a string with `setString()`. The driver needs proper types to convert values and choose appropriate operators in the database.

| Application / SQL Data Type | Suggested Binding | Caveats |
| --- | --- | --- |
| `BIGINT` / ID | `setLong(index, id)` | JDBC numbers from 1; validate numeric range |
| `DECIMAL` / money | `setBigDecimal(index, amount)` | Use `BigDecimal` to avoid floating-point inaccuracy |
| `BOOLEAN` | `setBoolean(index, active)` | Boolean type/syntax depends on DBMS |
| `DATE` | `setDate(index, Date.valueOf(localDate))` | Passes calendar date without time; driver date rules apply |
| `TIMESTAMP` | `setTimestamp(index, timestamp)` or `setObject` with supported temporal type | Check timezone handling and JDBC 4.2 support |
| `VARCHAR NULL` | `setNull(index, Types.VARCHAR)` | Declare SQL type when passing `NULL` |
| Large BLOB/CLOB | `setBinaryStream` / `setCharacterStream` | Manage stream lifecycle and resources |

Example updating an email that may be cleared to SQL `NULL`:

```java
String sql = "UPDATE account SET recovery_email = ? WHERE id = ?";
try (PreparedStatement statement = connection.prepareStatement(sql)) {
    if (recoveryEmail == null) {
        statement.setNull(1, java.sql.Types.VARCHAR);
    } else {
        statement.setString(1, recoveryEmail);
    }
    statement.setLong(2, accountId);
    int updated = statement.executeUpdate();
}
```

Data-type mismatches or column conversions can make queries fail, or trigger implicit casts that prevent indexes from being used as expected. Verify the schema and actual parameter types. `setObject(index, null)` does not always give the driver enough info to infer an SQL type; whenever possible, use `setNull(index, sqlType)`.

Additionally, **input validation is still necessary** even after binding: start date should not follow end date, page numbers must stay within bounds, string lengths must fit, and the user must have permission to act. Prepared statements solve the SQL syntax boundary, not business validity.

## 7. Performance limits: preparing a statement does not make SQL fast by itself

Many expect `PreparedStatement` to always outperform `Statement` simply because of the word "prepared". In reality, performance is shaped by **the driver, network, DBMS, reuse frequency, execution plan, and the query itself**.

A prepared query can still:

- Scan an entire table due to missing indexes or non-selective filters.
- Sort or join massive amounts of data.
- Transfer millions of rows over the network because the application failed to limit results.
- Block on locks, concurrent transactions, or server resource limits.
- Use a plan poorly suited to current parameter values because of statistics or caching/generic plan choices.
- Lose time creating and closing statements too often or paying a network round trip on every execution.

### When can preparation/reuse provide benefits?

```mermaid
flowchart TD
    A[Application executes SQL] --> B{Does SQL structure repeat?}
    B -->|Yes| C[Reuse PreparedStatement within Connection scope]
    C --> D[Driver/DB may reuse prep work or plan]
    B -->|No| E[Each SQL may need separate preparation]
    D --> F[Measure actual runtime]
    E --> F
    F --> G[Evaluate indexes, plan, round trips, locks, and row counts]
```

When one SQL structure runs many times with varying values, `PreparedStatement` lets Java reuse a single statement object and may let the driver/DB reuse preparation work. However:

1. **There is no guarantee one `prepareStatement(sql)` equals one `PREPARE` on the server.** The driver may prepare client-side, defer server-side preparation, or apply its own execution-count threshold.
2. **There is no guarantee the server retains and reuses the same execution plan.** Plans can depend on parameter values, DBMS configuration, statistics, invalidation, and generic/custom plan policies.
3. **There is no guarantee repeated preparation always helps.** For one-off queries, prepare or cache costs may be negligible or even add overhead in some setups.
4. **Statements are normally bound to one `Connection`.** Closing the connection or returning a pooled handle ends statement reuse in application code. Drivers/pools may maintain internal caches per configuration.

### Evaluating common claims

| Claim | Assessment |
| --- | --- |
| "A `PreparedStatement` is always faster than a `Statement`" | **Not true in all cases**; must be measured |
| "Preparing SQL once and binding multiple times on the same statement can reduce overhead" | **Possible**, depending on driver/DB and execution pattern |
| "All JDBC drivers always perform server-side prepare immediately" | **No**; varies by driver and configuration |
| "Parameterization creates indexes or picks optimal plans automatically" | **No**; index design and optimization belong to the DB |
| "One prepared SQL handles all values with identical performance" | **No**; data selectivity can differ drastically |
| "Sharing a statement across threads is faster" | **Do not assume thread-safety**; avoid concurrent use of one statement |
| "Using `PreparedStatement` prevents injection when bound properly" | **Yes**, at positions passing values via parameters |

## 8. Example of properly scoped statement reuse

Suppose you need to update emails for multiple accounts. Creating one statement, then binding and executing multiple times can reduce object creation and SQL re-preparation costs:

```java
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.SQLException;
import java.util.List;
import javax.sql.DataSource;

public final class EmailUpdater {
    public record Change(long accountId, String email) {}

    public static int updateEmails(
            DataSource dataSource, List<Change> changes)
            throws SQLException {

        String sql = "UPDATE account SET email = ? WHERE id = ?";
        int total = 0;

        try (Connection connection = dataSource.getConnection();
             PreparedStatement statement = connection.prepareStatement(sql)) {

            for (Change change : changes) {
                if (change.email() == null) {
                    throw new IllegalArgumentException("email is null");
                }
                statement.setString(1, change.email());
                statement.setLong(2, change.accountId());
                total = Math.addExact(total, statement.executeUpdate());
            }
        }
        return total;
    }
}
```

This snippet **does not guarantee all updates belong to an atomic transaction**. It uses the connection's current `autoCommit` setting (typically enabled by default on fresh connections), so each statement may commit individually. If business rules require "all or nothing", manage transactions explicitly or use a transaction manager.

Also, `total` is an `int`, suited for counts within that range. If totals can be huge, use `long` and the corresponding large update count API. Using `Math.addExact` catches overflow rather than letting the total wrap silently.

**Concurrency note:** never store a `PreparedStatement` in a singleton and share it across requests/threads. Statements and connections hold parameter, result, transaction, and resource state. Reusing within a single unit of work with clear ownership is far easier to control.

## 9. Optimizing bulk writes: batching and transactions are separate decisions

When every `executeUpdate()` causes a network exchange with the server, round-trip counts can grow large. `PreparedStatement.addBatch()` and `executeBatch()` let you group multiple parameter sets into a batch for the driver to dispatch/execute appropriately. Drivers may optimize round trips, though there is no guarantee every batch becomes a single round trip or a single SQL command.

Example with a method-owned transaction:

```java
import java.sql.BatchUpdateException;
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.SQLException;
import java.util.List;
import javax.sql.DataSource;

public final class BatchStatusUpdater {
    public record Change(long accountId, String status) {}

    public static void updateStatuses(
            DataSource dataSource, List<Change> changes)
            throws SQLException {

        String sql = "UPDATE account SET status = ? WHERE id = ?";
        try (Connection connection = dataSource.getConnection()) {
            connection.setAutoCommit(false);
            try (PreparedStatement statement =
                         connection.prepareStatement(sql)) {

                for (Change change : changes) {
                    statement.setString(1, change.status());
                    statement.setLong(2, change.accountId());
                    statement.addBatch();
                }

                if (!changes.isEmpty()) {
                    int[] counts = statement.executeBatch();
                    // Check SUCCESS_NO_INFO if exact counts are required.
                    if (counts.length != changes.size()) {
                        throw new SQLException("Unexpected batch count size");
                    }
                }
                connection.commit();
            } catch (SQLException | RuntimeException failure) {
                try {
                    connection.rollback();
                } catch (SQLException rollbackError) {
                    failure.addSuppressed(rollbackError);
                }
                throw failure;
            }
        }
    }
}
```

This simple example illustrates binding and batching: it does not validate business status rules or inspect individual row outcomes. During batch execution, a driver may return `Statement.SUCCESS_NO_INFO` instead of exact row counts for an entry; on error, `BatchUpdateException` may be thrown with update counts for entries reported so far. Large transactions can still hold locks, grow transaction logs, and strain the DB, so tune batch sizes using benchmarks and business needs.

**Do not blindly retry an entire batch after a connection drop or commit failure** when per-statement outcomes are uncertain. Use deliberate transactions, idempotency keys, unique constraints, or reconciliation per business rules. `PreparedStatement` does not solve retries or atomicity on its own.

## 10. Query plans and parameter values: a subtle limitation

Suppose an `orders` table has 99.9% of rows in `COMPLETED` status and very few rows in `PENDING`:

```sql
SELECT id, created_at
FROM orders
WHERE status = ?;
```

Running the same SQL with two parameters:

```java
statement.setString(1, "PENDING");
// May suit an index lookup if the value is rare.

statement.setString(1, "COMPLETED");
// May suit a different access strategy when many rows match.
```

Both executions share the **same SQL structure**, yet data volume and optimal plans can differ dramatically. Some DBMSs select or cache plans for prepared statements depending on parameter values and version/configuration. Thus, reusing one plan does not guarantee optimal performance for every value; conversely, do not claim every DBMS always locks in a fixed plan.

To investigate performance, measure on the **real DB, driver, schema, and data**, using the DBMS's plan tool (such as dialect-specific `EXPLAIN`), row statistics, and query timings. Test both common and rare parameter values alongside result set sizes. Do not measure `prepareStatement()` alone, because execution and data transfer usually dominate.

Factors that often have a far bigger impact than swapping `Statement` for `PreparedStatement`:

- Whether suitable indexes exist for filters and sort order.
- Selecting only needed columns, avoiding `SELECT *` when only a few fields are required.
- Limiting results and paginating reasonably instead of accidentally loading huge datasets.
- Using joins or batched queries to eliminate N+1 queries.
- How long transactions hold locks and how long connections stay checked out.
- Batch sizes, fetch sizes, caching, and driver/connection pool tuning.

In some drivers, `setFetchSize(...)` can influence how `ResultSet` rows are fetched, though it is only a hint and may require specific configuration or transactions for streaming. That is a data-reading optimization orthogonal to parameterization benefits.

## 11. Systematically verifying security and performance

Good testing verifies **correct semantics** before drawing speed conclusions. Recommended test cases:

| Check | Data / Scenario | Expected Outcome |
| --- | --- | --- |
| Strings with quotes | Email containing `'` | Treated as data, never breaks SQL structure |
| SQL-like values | Strings containing `OR`, `UNION`, or semicolons | Treated strictly as values when bound properly |
| Client-supplied ORDER BY column | Unknown value not in enum/whitelist | Rejected; never emits arbitrary SQL |
| `LIKE` with `%`/`_` | Literal or wildcard search per spec | Matches expected semantics; escaped when literal |
| Large ID list | `IN` with many parameters | Bounded size; never concatenates values directly into SQL |
| Multi-tenant access | Valid ID belonging to another tenant | Never returns unauthorized data |
| Repeated same-shape query | Small/large datasets, varying iteration counts | Measure total time, prepare overhead, and execution |
| Skewed parameter distribution | Very common vs. very rare value | Inspect execution plan and speed per group |
| Mid-batch failure | Constraint violation or network drop | Handle transaction/state safely without blind retry |
| Resources | Exception in `executeQuery()` or `ResultSet.next()` | Statement, result set, and connection close in scope |

### A simple timing snippet (not a full benchmark)

```java
long start = System.nanoTime();

try (PreparedStatement statement = connection.prepareStatement(
        "SELECT id FROM account WHERE email = ?")) {
    statement.setString(1, email);
    try (ResultSet rs = statement.executeQuery()) {
        while (rs.next()) {
            // Consume results so timing does not skip reading work.
            rs.getLong("id");
        }
    }
}

long elapsedNanos = System.nanoTime() - start;
System.out.println("Elapsed ms: " + elapsedNanos / 1_000_000.0);
```

This snippet times **a single run** covering prepare, execute, and reading results—useful for exploratory logging, not sufficient to declare one strategy faster. To compare two approaches, run multiple iterations, warm up the JVM/driver, control network conditions and caches, use realistic datasets, and observe DB server time and execution plans. Never extrapolate production speed from a single local dev number.

### Protecting sensitive information in logs

For diagnostics, you can log the SQL shape, execution duration, row counts, error codes, and `SQLState`; restrict logging passwords, verification codes, tokens, personal data, or all bound values. Drivers or logging libraries may support logging bind parameters, so audit logging configs in production. Parameterization does not prevent sensitive data from appearing in logs, traces, or audit trails.

## 12. Misconceptions to avoid

| Misconception | Accurate Understanding |
| --- | --- |
| "Using one `?` makes the whole SQL safe" | Only properly bound values are separated from SQL syntax |
| "You can pass table or column names to `setString()`" | Placeholders do not replace identifiers or keywords |
| "`PreparedStatement` enforces data authorization automatically" | Authorization must be enforced in application/DB logic |
| "`LIKE ?` always performs literal matching" | `%` and `_` remain pattern wildcards unless escaped |
| "One `?` works for an entire `IN` list" | Needs one placeholder per element or a DB-specific mechanism |
| "All drivers always prepare server-side immediately" | Some drivers prepare client-side or defer preparation |
| "Preparing an SQL statement always makes it faster" | Must measure execution time, plans, indexes, and round trips |
| "Prepared statements eliminate N+1 queries" | N+1 depends on how the application structures queries |
| "Prepared statements guarantee safe transactions" | Transactions must be managed separately |
| "Sharing one statement across threads improves caching" | Statements and connections hold state; never assume thread-safety |
| "When a batch fails, you can immediately retry it" | Part of the batch may already have executed or committed |

## 13. Practice exercises

**Exercise 1 – Distinguishing data and structure.** Given a search screen that filters by email and sorts by `created_at` or `email`, identify which part binds with `?` and which must come from a whitelist. Write the SQL and Java code so an unknown `sort` string is rejected.

**Exercise 2 – Spotting the security bug.** Given:

```java
String sql = "SELECT * FROM orders WHERE tenant_id = ? "
        + "AND status = '" + userStatus + "'";
PreparedStatement ps = connection.prepareStatement(sql);
ps.setLong(1, tenantId);
```

Why is this statement still dangerous despite using `PreparedStatement`? Convert `status` to a second `?`, bind it via `setString(2, userStatus)`, and identify the trusted source for `tenantId`.

**Exercise 3 – Literal search.** A user searches for product names containing `50%_off`. Use `LIKE ? ESCAPE '!'` with the escape helper from Section 5 to verify `%` and `_` are treated as ordinary characters.

**Exercise 4 – Measuring performance.** Write two versions updating 1,000 rows: (a) prepare once and call `executeUpdate()` with new parameters each iteration; (b) use `addBatch()/executeBatch()`. Time multiple runs on a test DB and compare total duration, round trips, and row counts. Note that results vary with driver, network latency, and transaction settings.

**Exercise 5 – Diagnosing query plans.** Given `WHERE status = ?` with one very common status and one rare status, use your target DBMS's SQL analysis tool to inspect the plans and row estimates; explain why the same prepared SQL may not run at the same speed for both values.

**Exercise 6 – Proper data types.** Refactor an `UPDATE account SET balance = ? WHERE id = ?` method to use `BigDecimal` and `setBigDecimal()` instead of passing money as a string or `double`. Discuss how to handle `NULL` and validate valid amounts.

## 14. Principles for project adoption

When writing JDBC in relational data-access applications, sustainable practice means:

1. Build **controlled SQL structures**; use placeholders only for values and whitelists/enums for dynamically chosen syntax.
2. Always bind untrusted data via `setXxx()` with matching types; handle `NULL`, wildcards, and domain limits per business rules.
3. Combine access control, tenant isolation, and least-privilege DB permissions; never mistake parameterization for an authorization system.
4. Reuse statements within **clear connection and task scopes**; close resources via `try-with-resources` and manage transactions independently.
5. Optimize only with measurements: check execution plans, indexes, data skew, call counts, network costs, batching, and driver/DB limits.
6. Handle `SQLException` and uncertain transaction outcomes before retrying write operations.

**Conclusion:** `PreparedStatement` is a foundational tool for **separating data from SQL syntax** and potentially reducing overhead when reusing statements. Its limits lie in dynamically assembled SQL structure, authorization and data-validity requirements, and optimization trade-offs that depend on the driver, database, and actual query workload.
