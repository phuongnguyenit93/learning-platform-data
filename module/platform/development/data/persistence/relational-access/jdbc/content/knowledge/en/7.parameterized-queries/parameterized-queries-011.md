# Distinguishing Driver-Side and Server-Side Statement Preparation

When writing `connection.prepareStatement(sql)` in Java, a developer receives a `PreparedStatement` object to pass values via `?` and execute SQL. The name *prepared statement* easily creates an assumption: the moment `prepareStatement()` is called, the database management system has already parsed the SQL, optimized a plan, and cached that plan on the server. **The JDBC API guarantees none of this.**

In **JDBC (Java Database Connectivity API for relational database access)**, *statement preparation* may occur primarily **in the client-side JDBC driver**, **on the database server (DBMS)**, or a combination of both. The exact mode depends on the driver, configuration, connection behavior, SQL statement, and execution count. This lesson from the *Parameterized Queries* chapter distinguishes these mechanisms and examines their impact on correctness, performance, and resource lifecycles.

## 1. Distinguishing three concepts often grouped under "prepare"

| Concept | Where It Occurs | What It Means |
| --- | --- | --- |
| **JDBC `PreparedStatement`** | Java API and driver-implemented object | Associates SQL with `?` markers to `setXxx()`, `executeQuery()`, `executeUpdate()`, etc. |
| **Driver-side preparation / emulation** (*client-side preparation / emulation*) | Inside the Java application process | Driver retains the SQL template and parameter types/values and handles how to send commands to the server; may construct a query representation per run |
| **Server-side preparation** (*server-side prepared statement*) | Inside a DBMS connection session | Server retains a parsed/prepared form of the statement for re-execution with different parameters; plan retention/reuse varies by DBMS |

**Server-side preparation does not always mean caching a single fixed execution plan.** A DBMS may parse SQL and retain its structure while choosing to replan based on parameter values, schema versions, statistics, or optimization strategies. Details in PostgreSQL, MySQL, SQL Server, and Oracle differ.

### Two conceptual processing flows

```text
                 Java Application
            PreparedStatement(sql)
                    |
               setXxx(...), execute()
                    |
                JDBC Driver
                    |
     +--------------+----------------+
     |                               |
     v                               v
 A. Driver-side prepare       B. Server-side prepare
 Driver manages SQL template  Driver sends prepare/parse
 and value encoding when      request to server (possibly
 sending to the server        on the first execute)
     |                               |
     v                               v
 DBMS receives appropriate    Server retains prepared
 command and executes         state per DBMS mechanism
                                     |
                                     v
                             Bind parameters, execute
                             (can repeat multiple times)
     |                               |
     +---------------+---------------+
                     |
               ResultSet / update count
                     |
                 Java Application
```

The diagram only illustrates **logical responsibilities**. Some protocols, such as PostgreSQL's extended query protocol, further separate Parse, Bind, and Execute messages; an *unnamed* statement can still be parsed server-side for a single execution **without** becoming a long-lived named prepared statement for reuse.

## 2. What does `prepareStatement()` promise?

JDBC defines the Java interface and how parameters are passed. Code using the standard API:

```java
String sql = "SELECT id, total_amount FROM orders WHERE customer_id = ?";

try (PreparedStatement statement = connection.prepareStatement(sql)) {
    statement.setLong(1, customerId);

    try (ResultSet result = statement.executeQuery()) {
        while (result.next()) {
            long id = result.getLong("id");
            java.math.BigDecimal total =
                    result.getBigDecimal("total_amount");
            // Process data per business logic.
        }
    }
}
```

`connection` is an open `java.sql.Connection`, `customerId` is a `long`; the snippet sits inside a method handling `SQLException` with `java.sql.PreparedStatement` and `java.sql.ResultSet` imported. The `orders` table and its columns must exist in the DBMS.

At the API level, an application can rely on the following when using a compliant JDBC driver:

- `prepareStatement(sql)` returns an object capable of binding parameters and executing supported SQL.
- `?` marks represent **value positions**; indices start at **1**.
- `setLong()`, `setString()`, `setBigDecimal()`, `setNull()`, etc. bind values to matching positions.
- The same `PreparedStatement` instance can be re-executed with new parameter values within the statement's lifecycle.
- `executeQuery()`, `executeUpdate()`, and `execute()` handle results per the JDBC contract and driver capabilities.

Conversely, **the API does not promise** that `prepareStatement()` immediately sends SQL to the server, creates a named statement on the DBMS, reuses a fixed execution plan, or reduces runtime in every case.

A driver may **defer preparation** until the first `execute()` call. Therefore, when diagnosing syntax or data-type errors, do not assume the exception will be thrown precisely on the `prepareStatement()` line.

## 3. Driver-side preparation: handling parameters on the client

In some modes, the driver constructs the prepared statement object inside the application process. Upon execution, the driver may:

1. Store the SQL template along with parameter positions.
2. Record values and types supplied by `setXxx()` calls.
3. Convert them into a request suited to the DBMS protocol. In client-side emulation mode, transmission may use an SQL query whose values are encoded/escaped by the driver according to product-specific rules.
4. Receive results executed by the server and expose them via JDBC objects.

For example, a driver may emulate `PreparedStatement` over the regular SQL query protocol in a given configuration. In that case, the server may have to parse the statement on each execution rather than retaining a prepared statement between calls.

**Do not equate driver-side preparation emulation with manual string concatenation in application code.** Java code calling `setString()` still delegates data representation to the driver under the JDBC contract; it does not turn input into SQL syntax in application code. To be safe, the driver must properly implement encoding and parameter transmission. Applications must still use parameterized APIs and keep drivers patched.

### Strengths and limitations

| Consideration | Driver-Side Preparation Mode |
| --- | --- |
| JDBC object creation cost | Can be relatively low, since immediate server prepare round trips may not happen |
| Prepared state on server | May retain no reusable server state across runs |
| Plan reuse | Depends on server plan caching and query dispatch; not guaranteed to persist |
| SQL compatibility | Driver may support SQL statements that cannot be prepared server-side under a given protocol/mode |
| Traffic / protocol | May send requests containing rendered SQL text on every run |
| Syntax / type errors | May only surface at `execute()` if the driver has not sent the SQL earlier |

You cannot conclude client-side mode is always slower: for one-off queries, avoiding prepare round trips or server-side state overhead can sometimes be beneficial.

## 4. Server-side preparation: state tied to the DBMS session

In **server-side preparation**, the driver uses protocol/DBMS capabilities to register a prepared statement on the server. Depending on the product, the server may retain parsed syntax, parameter type metadata, and/or execution plans for reuse.

A typical flow:

```text
First use:
Driver ---- prepare/parse SQL --------> DBMS
Driver <--- acknowledgment/describe --- DBMS
Driver ---- bind + execute params ----> DBMS
Driver <--- results ------------------> DBMS

Subsequent runs on the same session/statement:
Driver ---- bind + execute params ----> DBMS
Driver <--- results ------------------> DBMS

When closed or evicted from cache:
Driver ---- deallocate/close (if any) -> DBMS
```

In many DBMSs, server-side prepared statement state is tied to a **single physical connection session**. It is typically not shared automatically across independent connections. Preparing an SQL statement on connection A does not mean connection B already has that prepared statement.

### Trade-offs to weigh

- **Potential benefits:** reduces repeated parsing/preparation work, lowers some client-server payload overhead, or reuses prepared metadata across multiple executions.
- **Potential costs:** initial prepare step, server memory/session state, holding many distinct SQL templates, schema-change invalidation, and lifecycle management.
- **Optimizer dependencies:** the DBMS may select different plans depending on parameters. A shared generic plan may not be optimal for every value; some DBMSs replan automatically when needed.
- **Reuse preconditions:** requires identical valid SQL, compatible driver/connection state, and an active prepared statement.

Hence, benefits typically appear more clearly when an SQL template runs **many times** on reused connections. There is no guarantee server-side is always faster.

## 5. Same JDBC code, different execution modes

Applications do not use two different Java APIs for the two modes. The following example keeps one query template fixed and varies parameter values:

```java
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.ResultSet;
import java.sql.SQLException;
import java.util.List;

public final class RepeatedQueryExample {
    private RepeatedQueryExample() {}

    public static long countMatchingOrders(
            Connection connection, List<Long> customerIds)
            throws SQLException {

        String sql =
                "SELECT COUNT(*) FROM orders " +
                "WHERE customer_id = ? AND status = ?";

        long total = 0;

        try (PreparedStatement statement = connection.prepareStatement(sql)) {
            for (long customerId : customerIds) {
                statement.setLong(1, customerId);
                statement.setString(2, "ACTIVE");

                try (ResultSet result = statement.executeQuery()) {
                    if (result.next()) {
                        total = Math.addExact(total, result.getLong(1));
                    }
                }
            }
        }
        return total;
    }
}
```

The example assumes `orders` has `customer_id` and `status`, and that `customerIds` has been validated as non-null with no null elements. `Math.addExact()` may throw `ArithmeticException` if the total overflows `long`. If the ID list contains duplicates, the method **sums order counts multiple times** per the input list; naming and usage should fit business rules.

Here, **one `PreparedStatement` is created once and executed repeatedly**. This is sensible resource usage when the same query template repeats. Yet **the driver still decides** whether to prepare client-side, server-side, or switch mechanisms based on configuration or execution count.

Calling `connection.prepareStatement(sql)` fresh inside every loop iteration can reduce opportunities to reuse JDBC objects and driver caches. Even so, creating a new `PreparedStatement` does not always lose all caching: some drivers or pools retain metadata/prepared statements according to their own configuration.

## 6. PostgreSQL: extended protocol, unnamed and named prepared statements

**PostgreSQL** is a good example to dispel the misconception that there are only two absolute modes: "client prepare" and "server prepare".

In PostgreSQL's extended query protocol, **Parse**, **Bind**, and **Execute** are distinct protocol steps. A driver can use an **unnamed statement** to send parameterized queries: the SQL is parsed/bound/executed on the server, yet an unnamed statement **is not a named prepared statement retained across multiple executions** in the same sense as a named prepared statement.

The PostgreSQL JDBC Driver (pgJDBC) has a mechanism to switch to **named server-side prepared statements** for repeated SQL once a configured threshold is reached. A common property is `prepareThreshold`; exact defaults and behavior must be checked for your **specific driver version**. The driver also has settings affecting protocol paths and caching.

| Case | What to Understand |
| --- | --- |
| First `prepareStatement(sql)` call | Only guarantees the JDBC object was created; cannot assume a named server-side prepared statement exists yet |
| Extended protocol with unnamed statement | Server still performs Parse/Bind/Execute; does not necessarily reuse a named prepared statement |
| Driver uses named server-side prepared statement | Statement is tracked in the PostgreSQL session; eligible for reuse across executions |
| Driver or connection drops statement | May need to be prepared again on subsequent use |

### How does PostgreSQL SQL `PREPARE` differ from JDBC calls?

PostgreSQL has standalone `PREPARE` and `EXECUTE` SQL commands:

```sql
PREPARE count_active_orders(bigint) AS
SELECT COUNT(*)
FROM orders
WHERE customer_id = $1 AND status = 'ACTIVE';

EXECUTE count_active_orders(42);
EXECUTE count_active_orders(43);

DEALLOCATE count_active_orders;
```

This is **session-scoped SQL supported by PostgreSQL**; `$1` is PostgreSQL's `PREPARE` parameter syntax. It is **not** the `?` syntax of Java's `PreparedStatement`:

```java
String sql =
        "SELECT COUNT(*) FROM orders WHERE customer_id = ? AND status = ?";
try (PreparedStatement statement = connection.prepareStatement(sql)) {
    statement.setLong(1, 42L);
    statement.setString(2, "ACTIVE");
    try (ResultSet result = statement.executeQuery()) {
        // Read COUNT(*).
    }
}
```

Therefore, do not write `PREPARE ...` or `EXECUTE ...` manually inside Java SQL strings to use standard JDBC prepared statements. Let the driver pick the appropriate protocol based on configuration and DBMS capabilities.

PostgreSQL exposes the `pg_prepared_statements` view to inspect **named prepared statements of the current session**, though you should not query from a different connection to deduce the exact state of an application connection. Unnamed statements or emulated modes will not necessarily appear in that view as expected.

## 7. MySQL Connector/J: client-side and server-side preparation

With **MySQL Connector/J**, how the driver handles `PreparedStatement` depends on connection properties and driver version. Common property names include:

| Property (Illustrative) | Role |
| --- | --- |
| `useServerPrepStmts` | Requests the driver to use server-side prepared statements when available |
| `cachePrepStmts` | Enables the driver's prepared-statement cache |
| `prepStmtCacheSize` | Caps the number of entries in the driver's prepared-statement cache |
| `prepStmtCacheSqlLimit` | Maximum SQL length the driver allows in the cache |

Example JDBC URL *with properties for Connector/J*:

```text
jdbc:mysql://localhost:3306/shop?useServerPrepStmts=true&cachePrepStmts=true
```

**Do not copy this configuration string for PostgreSQL or SQL Server**: these properties configure the MySQL driver. Support, defaults, and fallback behavior when SQL cannot be prepared server-side vary by version. In production, consult the **documentation for your exact Connector/J version** and verify actual behavior.

Certain statements or features unsupported by server-side prepare in the driver's expected form may take a different driver path. Using `PreparedStatement` in Java does not remove MySQL server syntax or feature restrictions.

## 8. Where do preparation and caching live?

The phrase "prepared statement cache" can refer to **several distinct caches**:

| Level | What Can Be Retained? | Typical Scope |
| --- | --- | --- |
| **JDBC object** | SQL and parameter state of a Java `PreparedStatement` | Statement object lifecycle |
| **JDBC driver cache** | SQL info, metadata, or server-side prepared handles | Usually tied to physical connection/driver; configurable |
| **Connection pool cache** (if any) | Reuses connections; some pools/drivers also manage statement caches | Pool-library dependent, not universal |
| **DBMS prepared state** | Prepared statement form and server-managed state | Usually tied to session/connection |
| **DBMS plan cache** | Stored/reusable execution plan info per DBMS rules | Depends on engine, parameters, schema, statistics, and cache policy |

**A connection pool is not synonymous with a prepared-statement cache.** A pool reuses physical connections across requests, yet not every pool caches `PreparedStatement` objects. Drivers and DBMSs may maintain separate caches.

For instance: an application checks out a logical connection from HikariCP, runs a `PreparedStatement`, and closes both in `try-with-resources`. When returned to the pool, **the physical connection may stay open**; driver/server prepared state may also be retained if configured. However, the application **must never retain a closed statement object for reuse**.

### When caching performs poorly

If every request creates a distinct SQL string by concatenating values directly, the number of SQL shapes explodes and reuse drops:

```java
// Avoid: every ID produces a different SQL text.
String badSql = "SELECT * FROM orders WHERE customer_id = " + customerId;

// Prefer: stable SQL structure, varying parameter.
String goodSql = "SELECT * FROM orders WHERE customer_id = ?";
```

Still, SQL template counts can vary legitimately with valid dynamic structures such as `IN (?, ?, ?)` across different lengths. Account for cache limits and actual query shape counts; never try to optimize by concatenating data into SQL.

## 9. Is server-side prepare always faster?

**No.** Performance depends on query patterns, call counts, round-trip costs, execution plans, the driver, and the DBMS.

| Scenario | Practical Considerations |
| --- | --- |
| An SQL statement runs only once | Server-side prepare cost can outweigh reuse savings |
| Same SQL template runs thousands of times on one connection | May benefit from reusing parse/metadata/handles |
| Query is slow mainly from scanning millions of rows | Indexing, filtering, pagination, and SQL tuning matter far more than prepare |
| Parameter values have heavily skewed distributions | A generic plan may not fit all values; depends on DBMS replanning |
| Many dynamic queries rarely repeat | Caching may consume memory with low hit rates |
| Pool has many physical connections | The same SQL may need preparing separately on each connection |
| Server limits total prepared statements | Watch thresholds and cache eviction/closing behavior |

**Do not equate plan reuse with result caching.** A server-side prepared statement does not turn old `SELECT` results into cached data by default. Every execution must observe data according to DBMS transaction and isolation semantics.

### Example of parameter-dependent plans

Suppose a `status` column has 99% `'ACTIVE'` rows and 1% `'ARCHIVED'` rows:

```sql
SELECT id FROM orders WHERE status = ?;
```

The best plan for `'ACTIVE'` may differ from `'ARCHIVED'` due to selectivity and indexes. Some DBMSs switch between parameter-specific plans and generic plans; therefore **never assume server-side preparation locks in a single unchanging execution plan**.

## 10. Practical verification: observe, measure, and compare

To evaluate the effect of prepare settings, run a repeatable benchmark:

1. **Fix the environment:** same JDK, driver, DBMS versions, schema/indexes, dataset, and pool configuration.
2. **Define scenarios:** one-off queries, looping on one connection, looping through a pool, parameters with differing selectivity.
3. **Record driver configuration:** e.g., `prepareThreshold` in pgJDBC or `useServerPrepStmts` in MySQL Connector/J, along with current caching modes.
4. **Warm up appropriately:** measure initial connect/prepare separately from repeated execution; avoid comparing cold uncached runs against warmed runs.
5. **Track latency and resources:** percentile latencies, throughput, server CPU, round trips, prepared statement counts, cache hit/miss, active connections.
6. **Inspect execution plans:** use `EXPLAIN`/query statistics provided by the DBMS for representative parameters; do not judge only by a single run time.
7. **Verify correctness:** cross-check row counts, types, error paths, permissions, transactions, and boundary values.

You can use `System.nanoTime()` for rough timing, though microbenchmarks are easily skewed by JIT, GC, connection setup, network, and caches. In real systems, combine controlled benchmarks with telemetry from production-like load.

### Observing DBMS state

- **PostgreSQL:** `pg_prepared_statements` shows named prepared statements **for the querying session itself**; `EXPLAIN` and query stats evaluate plans and costs.
- **MySQL:** prepared-statement command counters or Performance Schema can show server prepare/execute paths; exact metric semantics, global scope, and required privileges depend on version.
- **Other DBMSs:** use product-specific diagnostics and plan tools; do not guess from the Java `PreparedStatement` class name.

Note that a pooled `DataSource` may hand your measurement a different physical connection, invalidating conclusions about "already prepared earlier". When comparing, be explicit about whether you are testing on the **same connection** or across a pool.

## 11. Security: does preparation side change parameterization rules?

No. At the application code level, **keeping SQL fixed and binding values with `PreparedStatement.setXxx()` remains the primary rule** to prevent input data from becoming SQL syntax.

```java
String sql = "SELECT id FROM accounts WHERE email = ? AND enabled = ?";
try (PreparedStatement statement = connection.prepareStatement(sql)) {
    statement.setString(1, inputEmail);
    statement.setBoolean(2, true);
    try (ResultSet rows = statement.executeQuery()) {
        // Read permitted rows.
    }
}
```

This code does not concatenate `inputEmail` into the SQL. The driver handles safe parameter transmission/encoding under the JDBC contract, whether in client-side or server-side mode.

**Server-side preparation is not the sole condition for using `PreparedStatement` safely.** Still, do not pick arbitrary outdated drivers or implement custom SQL string escaping: use a maintained driver, apply security updates, and validate data and SQL types.

Parameterization does not replace other controls:

- `?` **cannot represent table/column names, `ORDER BY` keywords, or entire SQL clauses**. Dynamic structural pieces must map from an allowlist.
- Values passed to `LIKE ?` can still contain `%`/`_` wildcards under SQL rules; escape wildcards when literal matching is required.
- Database accounts and application users still need authorization. A properly parameterized query missing tenant/account checks can still expose unauthorized data.
- Stored procedures building unsafe dynamic SQL inside the DBMS can still have SQL injection even when invoked via `CallableStatement`.

**Do not toggle server-side prepare as a substitute for security controls.** Choose prepare settings based on compatibility and measured performance; enforce parameter binding properly in every mode.

## 12. `PreparedStatement` lifecycle and server-side resources

`PreparedStatement` implements `AutoCloseable` via `Statement`. Use `try-with-resources` to close it when done:

```java
try (Connection connection = dataSource.getConnection();
     PreparedStatement statement = connection.prepareStatement(
             "UPDATE stock SET quantity = ? WHERE id = ?")) {

    statement.setInt(1, newQuantity);
    statement.setLong(2, stockId);
    int updated = statement.executeUpdate();
    if (updated != 1) {
        throw new SQLException("Row to update not found");
    }
}
```

This example sits in a method with `dataSource` (`javax.sql.DataSource`), `newQuantity` (`int`), `stockId` (`long`), and appropriate `java.sql` imports.

Once closed, **the JDBC object must not be used again**. Whether the driver immediately deallocates a server-side prepared statement or retains a handle for caching is an implementation detail. Never access a statement after `close()` assuming "the server still caches it".

When a logical connection returns to a pool, the physical connection may remain open for reuse. When the DBMS ends the physical session, session-scoped prepared state typically disappears too. Statements, driver caches, and server resources must be bounded appropriately to prevent excessive memory use.

Some drivers support `Statement.setPoolable(boolean)` from the JDBC API. This is a **hint to the driver about statement pooling**, not a mandatory command that caches every statement, nor a replacement for `Connection` pooling.

## 13. Common misconceptions

| Misconception | Accurate Understanding |
| --- | --- |
| "`prepareStatement()` definitely sends `PREPARE` to the server immediately." | The driver may handle it client-side or defer until `execute()`. |
| "Using `PreparedStatement` means execution plans are always reused." | Plan retention/reuse depends on DBMS, driver, SQL, and configuration. |
| "PostgreSQL Parse/Bind over extended protocol always means a named prepared statement." | Unnamed statements can also be parsed/bound without the same reuse lifecycle as named ones. |
| "Client-side prepare means the application must concatenate input into SQL." | The application still binds parameters; the driver implements safe handling. |
| "Server-side prepare is always faster." | Initial overhead, call count, plans, memory/cache, and DBMS behavior decide. |
| "Creating one `PreparedStatement` suffices for all connections." | Statements are tied to the creating connection; never share arbitrarily across connections. |
| "Connection pools always cache prepared statements." | Connection pooling and statement caching are separate mechanisms. |
| "A prepared statement caches old query results." | Prepared SQL state is not result-set caching. |
| "Calling `setPoolable(true)` enables server-side prepare." | That is a JDBC hint the driver may ignore; server prepare mode is configured separately. |
| "PostgreSQL SQL `PREPARE` is what must be used with JDBC." | `PreparedStatement` uses `?`; the driver manages protocol/server preparation without SQL `PREPARE` strings. |

## 14. Knowledge check

**Question 1.** `connection.prepareStatement(sql)` returns an object successfully. Can you conclude the server has created a named prepared statement?

*Hint:* No. The driver may not have sent SQL to the server yet, may be emulating client-side, or may use an unnamed statement.

**Question 2.** The same SQL runs 1,000 times on one connection vs. only 1 time on another. Which case is more likely to merit considering server-side preparation?

*Hint:* Repeated executions have an opportunity to amortize initial prepare overhead, though performance should still be measured.

**Question 3.** MySQL Connector/J uses `useServerPrepStmts=false`. Must you rewrite Java code from `PreparedStatement` to `Statement`?

*Hint:* No. The driver can implement `PreparedStatement` via client-side preparation/emulation; code using `setXxx()` stays the same.

**Question 4.** Why can't a prepared statement on connection A automatically be used on connection B?

*Hint:* Server-side prepared state is usually tied to a **physical connection session**; two connections maintain separate states.

**Question 5.** Why aren't a driver cache and server-side prepare the same thing?

*Hint:* A driver cache may retain metadata or handles on the client; server-side preparation keeps prepared state inside the DBMS. They can work together but have distinct lifecycles and settings.

**Question 6.** A query filtering on `status` has heavily skewed data distribution. Why might one reused plan not suit all values?

*Hint:* Different selectivities can make the DBMS favor different scan or index strategies; some DBMSs choose between generic and parameter-specific plans.

**Question 7.** If an application uses `PreparedStatement` and binds all values properly, does it need server-side prepare enabled just to make parameter passing safe?

*Hint:* No. What matters in application code is separating SQL structure from data; the driver must implement parameterization per the JDBC contract. Prepare mode is a protocol, performance, and compatibility choice.

## Takeaway

**JDBC `PreparedStatement` is a programming contract for executing parameterized SQL; "driver-side preparation" and "server-side preparation" are two ways of implementing that contract.** Calling `prepareStatement()` does not guarantee the server immediately stores the SQL or an execution plan. Server-side prepared statements can help when queries repeat, at the cost of per-connection state and overhead; client-side preparation may still suit certain queries and configurations. Use `setXxx()` to bind values in all cases, close resources according to their lifecycle, inspect your specific driver and DBMS capabilities, and measure performance before tuning thresholds or enabling caches.
