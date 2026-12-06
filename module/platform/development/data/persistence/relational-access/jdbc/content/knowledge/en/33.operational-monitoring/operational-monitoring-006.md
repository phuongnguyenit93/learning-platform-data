# Monitoring Timeouts, Deadlocks, and Connection Errors in JDBC

A Java system using **JDBC** may run smoothly under light load yet fail in cascades when traffic climbs: `DataSource.getConnection()` takes several seconds, `PreparedStatement.executeUpdate()` times out, two transactions wait on each other's locks, or `Connection.commit()` throws a network error. If logs only emit **“Database error”**, operators struggle to distinguish root causes and may take counterproductive actions—such as enlarging the pool during database lock contention or retrying a write whose commit status is unknown.

The lesson **“Monitoring Timeouts, Deadlocks, and Connection Errors”** belongs to the **Operational Monitoring** chapter of the **JDBC** module. Its goal is establishing how to **observe, classify, alert on, and investigate** failures along a data request's path: from acquiring a `Connection` via `DataSource`, running SQL with `PreparedStatement`, reading a `ResultSet`, through `commit()`, `rollback()`, and returning the connection to the pool. Examples use standard JDBC APIs; pool- and DBMS-specific details are explicitly noted as implementation-dependent.

**Central principle:** tie every failure to its **phase**, **duration**, **transaction state**, **SQLState/vendor code**, **pool metrics**, and **database evidence**. Timeouts, lock waits, deadlocks, and dropped connections can look alike at the API boundary, yet **they do not share the same cause or recovery strategy**.

## 1. Which Stages Does a JDBC Request Traverse?

Before classifying failures, identify where to measure.

```text
HTTP request / background job
              │
              ▼
      DataSource.getConnection()
         │             │
         │             └── Pool waits for idle connection,
         │                 creates/validates physical connection
         ▼
      Usable Connection
              │
              ▼
   prepareStatement(...) + bind parameters
              │
              ▼
   executeQuery() / executeUpdate() / executeBatch()
         │          │
         │          └── Server parse/plan, read/write, lock wait,
         │               execution and response
         ▼
      ResultSet.next() / getXxx()
         │
         └── May fetch additional rows over network
              │
              ▼
    commit() or rollback() if transactional
              │
              ▼
    ResultSet/Statement/Connection.close()
              │
              └── Pooled Connection usually returns to pool
```

Not every request executes all steps. For example, an auto-commit `SELECT` does not involve an explicit `commit()` call. Drivers may prepare statements client-side or server-side, eager-fetch or lazy-fetch rows, and vary network round-trips. Hence the measurements below are **application-side observations**, not direct readings of database CPU.

| Stage | Suggested metric name | Question answered |
| --- | --- | --- |
| Acquire connection | `jdbc.acquire.duration` | How long did the request wait for a `Connection`? |
| Create physical connection | `jdbc.connection.creation.duration` if pool/driver exposes it | Are DNS, TCP, TLS, auth, and session init slow? |
| Validate connection | `jdbc.connection.validation.duration` if pool exposes it | Are many broken idle connections failing validation? |
| Prepare and run SQL | `jdbc.statement.duration` | Which SQL is slow, waiting on locks, or failing? |
| Read results | `jdbc.resultset.read.duration` | Was the query fast while fetching/mapping was slow? |
| Hold connection | `jdbc.connection.hold.duration` | How long was the connection held from checkout to return? |
| End transaction | `jdbc.transaction.commit.duration` / `rollback.duration` | Was commit or rollback slow or failing? |
| Full request | `request.duration` | How long did the user actually wait? |

Never add measurements across sources mechanically: some timers **overlap**. For example, `statement.duration` may already include fetch time if measured around the entire `ResultSet` lifecycle.

## 2. Distinguishing Four Easily Confused Symptom Groups

| Group | Typical symptom | Additional observable clues | Investigation direction |
| --- | --- | --- | --- |
| **Pool borrow timeout** | `getConnection()` throws `SQLException` after waiting | Pool `active` near max, `idle=0`, `pending` climbing | Long connection holds, slow SQL, pool sizing, leaks |
| **SQL execution timeout** | `executeQuery()`/`executeUpdate()` throws `SQLTimeoutException` or another timeout error | High statement latency, lock waits, or heavy query execution | Execution plan, locks, driver/server timeouts |
| **Deadlock** | DB aborts one transaction to break a wait cycle | Deadlock diagnostics/logs, matching SQLState/vendor code | Row update order, transaction scope, indexes, contention |
| **Connection error** | `getConnection()`, `execute...()`, or `commit()` reports connection exception | SQLState class `08` may appear; pool creation/validation failures rise | DNS, TCP/TLS, auth, DB restart/failover, server session limit |

These four groups are **not mutually exclusive**. For example, an `UPDATE` blocked by a long lock causes query timeouts; multiple requests keep holding connections while waiting on locks, filling the pool so subsequent requests hit borrow timeouts. The primary cause is **lock contention**, while borrow timeouts are a **cascading consequence**.

Conversely, never blame every statement timeout on deadlocks. The server may be missing an index, scanning too many rows, or waiting on I/O. Cross-check DB evidence instead of guessing from duration alone.

## 3. Distinguishing Timeouts by Scope and Units

JDBC and connection pools maintain multiple independent timers:

| Limit | Operation affected | Typical API / configuration | What it does not guarantee |
| --- | --- | --- | --- |
| **Pool acquisition/borrow timeout** | Waiting to obtain a connection from the pool | Pool-specific property | Does not bound SQL execution time |
| **Connect/login timeout** | Establishing physical connection and logging in | Driver properties, `DataSource.setLoginTimeout(seconds)` | Not equivalent to pool borrow timeout across all pools |
| **Validation timeout** | Checking connection before leasing | Pool config, `Connection.isValid(seconds)` | Does not guarantee the connection stays alive afterward |
| **Query timeout** | Statement execution per driver support | `Statement.setQueryTimeout(seconds)` | Does not cover full request, fetch, commit, or rollback |
| **Network/socket timeout** | Waiting on network I/O over the connection | `Connection.setNetworkTimeout(executor, millis)` or driver property | Does not replace query timeout or transaction deadline |
| **Transaction timeout** | Transaction scope per manager/server | Framework/server setting; no single standard JDBC setter | Does not necessarily cancel every step on the exact dot |
| **Request deadline** | End-to-end business time budget | Propagated by application/framework across layers | Does not automatically cancel a blocked JDBC call |

**Units differ:** `setQueryTimeout(int)` and `isValid(int)` take **seconds**; `setNetworkTimeout(..., int)` takes **milliseconds**. HikariCP, DBCP, Tomcat JDBC Pool, and driver properties vary in names and units. Every dashboard and runbook must explicitly state **layer and unit**.

A slow `DataSource.getConnection()` call **does not prove** the driver spent that time opening a connection—the pool may simply have no idle handles. Likewise, a fast `executeQuery()` does not prove result retrieval was fast, because `ResultSet.next()` may fetch over the network.

### A Timeout Does Not Mean “The Server Definitely Stopped”

When `Statement.setQueryTimeout(2)` or `Statement.cancel()` runs, the driver coordinates with the database to attempt bounding or canceling the SQL per driver support. Receiving `SQLTimeoutException` or `cancel()` returning **does not prove**:

- That the server executed zero part of the command.
- That the transaction rolled back or nothing committed.
- That the connection remains safe to reuse.
- That external systems received no side effects from triggers, events, or outbound calls.

Specifically, **an error during `Connection.commit()` can leave the commit status indeterminate**. That requires reconciliation/idempotency, not blind retries.

## 4. Deadlock, Lock Wait, and Serialization Failure Are Three Distinct Concepts

### Lock Wait

Transaction B wants to modify a row locked by Transaction A. B must wait until A commits/rolls back or a wait limit expires. If A eventually finishes, this is an ordinary **lock wait**, not a deadlock.

```text
Transaction A                 Transaction B
-------------                 -------------
UPDATE row #1
   holds lock #1               UPDATE row #1
                                  waits for lock #1
COMMIT
   releases lock #1            resumes execution
```

Extended lock waits can trigger query timeouts. You need to find **which transaction is blocking**, its SQL, and its transaction age—not just the blocked SQL.

### Deadlock

A deadlock is a **dependency cycle**: A holds a resource B needs while B holds a resource A needs. Neither can advance unless the cycle is broken.

```text
Transaction A                    Transaction B
-------------                    -------------
UPDATE row #1                    UPDATE row #2
holds lock #1                    holds lock #2
        │                               │
        ▼                               ▼
waits lock #2 ◄──── wait cycle ───► waits lock #1
        │                               │
        └────── Database detects ───────┘
                 and aborts one side
```

DBMSs typically run deadlock detection and abort one victim transaction. **Which transaction becomes the victim can vary** with scheduling, engine, lock granularity, and load. The application should handle rollback and retry the **entire transaction** only when proven safe.

### Serialization Failure or Conflict Rollback

A transaction can be aborted because the database cannot preserve the requested isolation level (especially `SERIALIZABLE`), even without a classic lock cycle. **SQLState `40001`** is commonly used for serialization/transaction rollback failures; on some engines, deadlocks also report under that code. Therefore:

- **Do not treat every `40001` as a deadlock.**
- **Do not assume deadlocks share the same vendor code or SQLState across all databases.**
- **Do not assume every `UPDATE` timeout is a lock wait or deadlock.**

Product-specific signals to verify against your driver:

| Database | Common signal | Notes |
| --- | --- | --- |
| PostgreSQL | SQLState `40P01` for deadlock; `40001` for serialization failure | Check server logs and lock order; different root causes |
| MySQL/InnoDB | Deadlock commonly vendor code `1213`, SQLState `40001`; lock wait timeout uses a different code | Statement vs. transaction rollback after lock wait timeout depends on config/engine |
| SQL Server | Deadlock victim commonly error number `1205` | Verify SQLState and exception class against your exact driver version |
| Oracle Database | Deadlock commonly reported via errors like `ORA-00060` | Never lump all lock errors into deadlock; check traces/logs and tx state |

This table shows **product identification examples**, not a cross-database classifier relying on one number. Multi-driver systems need test-verified classifiers and product-specific documentation.

## 5. What Are SQLState, SQLException Subclasses, and Vendor Codes Good For?

`SQLException` exposes standard diagnostics:

```java
String sqlState = exception.getSQLState();
int vendorCode = exception.getErrorCode();
SQLException next = exception.getNextException();
```

Common subclasses:

- `SQLTimeoutException`: driver-reported timeout per support; still requires **phase** to distinguish query, network, or other waits.
- `SQLTransientConnectionException`: JDBC classification for a transient connection failure; does not by itself prove retrying business writes is safe.
- `SQLNonTransientConnectionException`: driver-classified non-transient connection error; check config, TLS, credentials, or endpoint.
- `SQLTransactionRollbackException`: driver-classified transaction rollback, potentially deadlock/serialization; insufficient alone to pinpoint cause.
- `BatchUpdateException`: batch error carrying `getUpdateCounts()` and a `getNextException()` chain.

Useful SQLState groups:

| SQLState | Broad meaning | Recommended action |
| --- | --- | --- |
| Class `08` | Connection exceptions | Inspect broken connection, network, driver, DB/pool, and **which phase failed** |
| Class `40` | Transaction rollback | Inspect isolation, contention, deadlock diagnostics, and retry policy |
| `40001` | Serialization failure per SQL/JDBC convention; may represent other conflicts per driver | Cross-check vendor code/driver and test transaction behavior |
| `40P01` | Deadlock detected in PostgreSQL | Inspect PostgreSQL logs and lock cycle |
| `null` or proprietary | Cannot classify by SQLState alone | Rely on exception subclass, vendor code, and pool/DB evidence |

These codes are **not the sole failure dimension**. A network drop during `commit()` is far riskier than a connection failure before any SQL ran, even though both may report SQLState class `08`. Re-run classification tests after driver upgrades in case SQLStates shift.

### Do Not Ignore Exception Chains

One `SQLException` can link multiple `nextException` items; `BatchUpdateException` especially relies on this chain. With Java `try-with-resources`, close-time errors attach via `getSuppressed()`. Preserve full diagnostic context internally while keeping sensitive details out of public API responses.

## 6. Minimum Metric Set for a JDBC Service

A helpful dashboard combines **application**, **pool**, **driver/network**, and **database** metrics rather than counting `SQLException` alone.

| Signal | Metric type | Question answered |
| --- | --- | --- |
| Request latency p50/p95/p99 | Histogram | How severely and on which requests are users delayed? |
| `jdbc.acquire.duration`, success & error | Histogram | Is borrowing connections slow? |
| `jdbc.statement.duration` by operation | Histogram | Which SQL operation consumes time? |
| `jdbc.resultset.read.duration` | Histogram if applicable | Is slowness in fetch/mapping vs. execution? |
| `jdbc.connection.hold.duration` | Histogram | How long are connections held? |
| Pool `active`, `idle`, `pending`, `max` | Gauge | Is the pool saturated or queuing? |
| Pool borrow timeout count | Counter | Are requests failing to obtain connections in time? |
| Connection creation failures/duration | Counter/histogram | Are network, auth, server, or driver failing/slowing new opens? |
| Validation failure/eviction count | Counter | Are idle connections dying and getting evicted? |
| Query/statement timeout count | Counter | Which operations hit SQL timeouts? |
| Transaction rollback/deadlock/serialization count | Counter | How are contention and tx conflicts trending? |
| Commit/rollback failure count | Counter | Are indeterminate transaction outcomes occurring? |
| Database lock wait/blocking time | DBMS metric | Are long-running blockers or lock contention present? |
| Database active sessions, CPU, IO, connection limit | DBMS metric | Which resource is saturating the database? |

**Metric names are suggestions**, not mandatory JDBC standards. `javax.sql.DataSource` has no standard API for `active/idle/pending` or physical connection creation times; those come from the **pool implementation** and observability tooling. Likewise, true deadlock counts need DBMS metrics/logs—counting `40001` in Java alone does not accurately measure deadlocks.

### Safe Metric Label Attributes

Low-cardinality, stable labels:

- `operation`: logical name such as `orders.reserve`, `customers.find`.
- `phase`: `acquire`, `execute`, `fetch`, `commit`, `rollback`.
- `outcome`: `success`, `timeout`, `connection_error`, `transaction_rollback`, `other`.
- `db_profile`: fixed server-managed identifier like `orders-primary`.
- `driver_family` or `db_product` when comparing a small fixed list.

**Never** build labels from raw JDBC URLs, verbatim SQL, parameterized SQL, customer names, request IDs, emails, or raw error messages: they risk leaking sensitive data and exploding time-series cardinality.

## 7. Java Example: Measuring Connection Acquisition, SQL Execution, and Hold Time

The example below uses a `DataSource` and a small metric interface to stay independent of any specific monitoring library. It separates **acquire duration**, **overall SQL handling stage**, and **connection hold duration**.

```java
import javax.sql.DataSource;
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.ResultSet;
import java.sql.SQLException;
import java.util.Objects;
import java.util.Optional;

public final class MonitoredCustomerDao {
    private final DataSource dataSource;
    private final Metrics metrics;

    public MonitoredCustomerDao(DataSource dataSource, Metrics metrics) {
        this.dataSource = Objects.requireNonNull(dataSource);
        this.metrics = Objects.requireNonNull(metrics);
    }

    public Optional<String> findName(long customerId)
            throws SQLException {

        long acquisitionStarted = System.nanoTime();
        Connection acquired;

        try {
            acquired = dataSource.getConnection();
            metrics.duration(
                    "jdbc.acquire", System.nanoTime() - acquisitionStarted,
                    true);
        } catch (SQLException failure) {
            metrics.duration(
                    "jdbc.acquire", System.nanoTime() - acquisitionStarted,
                    false);
            metrics.failure("acquire", failure.getSQLState(),
                    failure.getErrorCode());
            throw failure;
        }

        long holdStarted = System.nanoTime();

        // Only close a Connection that the DAO itself borrowed and owns.
        try (Connection connection = acquired) {
            long operationStarted = System.nanoTime();
            boolean succeeded = false;

            try (PreparedStatement statement =
                         connection.prepareStatement(
                                 "SELECT name FROM customers WHERE id = ?")) {

                statement.setLong(1, customerId);

                try (ResultSet result = statement.executeQuery()) {
                    if (!result.next()) {
                        succeeded = true;
                        return Optional.empty();
                    }

                    // Example schema declares name NOT NULL.
                    String name = result.getString("name");
                    succeeded = true;
                    return Optional.of(name);
                }

            } catch (SQLException failure) {
                metrics.failure("query", failure.getSQLState(),
                        failure.getErrorCode());
                throw failure;

            } finally {
                // Includes prepare/execute/fetch/statement close;
                // does not equal pure database CPU time.
                metrics.duration(
                        "jdbc.customer.find.total",
                        System.nanoTime() - operationStarted, succeeded);
            }

        } finally {
            // Includes Connection.close() to measure from grant
            // until full release back to pool.
            metrics.duration(
                    "jdbc.connection.hold",
                    System.nanoTime() - holdStarted, true);
        }
    }

    public interface Metrics {
        void duration(String operation, long nanoseconds, boolean success);
        void failure(String phase, String sqlState, int vendorCode);
    }
}
```

**Limitations and production refinements:**

1. `jdbc.acquire` measures **total `getConnection()` time**, not queue wait alone. If the pool creates or validates a connection inside that call, that time is included.
2. `jdbc.customer.find.total` spans from `prepareStatement()` through completing `ResultSet` in scope, not just server-side SQL execution.
3. `jdbc.connection.hold` runs until after `Connection.close()`, exposing long-held transactions/DAOs. Here `success=true` on hold only means the timing itself was recorded—it **does not verify `close()` succeeded**; capture close errors separately or via a pool decorator if needed.
4. When inside a Spring transaction or caller-owned connection, **do not use this pattern to check out a fresh connection**. Instrument the transaction owner or use compatible `JdbcTemplate`/`DataSourceUtils`; never alter transactional connections just to emit metrics.
5. `Metrics` is an illustrative interface; production code should back it with configured Micrometer/OpenTelemetry registries without generating unbounded label strings.
6. For large `ResultSet`s, time `executeQuery()` and `next()`/mapping separately to split parse/execute from fetch. Never assume all rows are fetched before `executeQuery()` returns.
7. If `Optional.of(name)` could receive `null` in a nullable schema, choose an appropriate result model. While unrelated to timeouts, it underscores that metrics never replace data-mapping contracts.

### Which Clock Should You Use?

`System.nanoTime()` suits **elapsed durations** inside one JVM, not wall-clock timestamps. Convert to seconds/milliseconds per your metric library; never compare `nanoTime()` values across machines. To correlate multi-service logs, use trace IDs and synchronized tracing timestamps.

## 8. Reading SQLException Without Losing Diagnostic Context

A root error may carry a `getNextException()` chain and `getSuppressed()` cleanup failures. Example extracting **stable category codes** without printing full SQL or URLs:

```java
import java.sql.SQLException;
import java.sql.SQLTimeoutException;
import java.sql.SQLTransactionRollbackException;

public final class SqlFailureInspector {
    private SqlFailureInspector() {
    }

    public static String category(SQLException failure) {
        SQLException current = failure;
        int checked = 0;

        while (current != null && checked++ < 20) {
            String state = current.getSQLState();

            if ("40P01".equals(state)) {
                return "deadlock_postgresql";
            }
            if ("40001".equals(state)) {
                return "transaction_conflict";
            }
            if (state != null && state.startsWith("08")) {
                return "connection_error";
            }
            if (current instanceof SQLTimeoutException) {
                return "reported_timeout";
            }
            if (current instanceof SQLTransactionRollbackException) {
                return "transaction_rollback";
            }

            current = current.getNextException();
        }

        return "other_sql_error";
    }

    public static void logCodes(SQLException failure) {
        SQLException current = failure;

        for (int index = 0;
             current != null && index < 20;
             index++, current = current.getNextException()) {

            System.out.println(
                    "index=" + index
                    + " class=" + current.getClass().getSimpleName()
                    + " sqlState=" + current.getSQLState()
                    + " vendorCode=" + current.getErrorCode());
        }
    }
}
```

**Never use `category(...)` as an automatic retry decision engine.** It is only a preliminary classifier based on exception class/SQLState. Precedence may need tuning per driver, a `BatchUpdateException` may bury root errors deeper, and true transaction causes require checking DB logs/metrics.

A failure at `commit()` and a failure at `getConnection()` may both fall under `connection_error` yet have **completely different retry safety**. Therefore, log/metric events must also record:

```text
phase=acquire | execute | fetch | commit | rollback | close
operation=orders.create
category=connection_error
sqlState=08006             # illustrative example; do not assume across all drivers
vendorCode=<driver code>
transactionOutcome=unknown # only when outcome is genuinely indeterminate
traceId=<system-generated trace ID>
```

This is an **illustrative format**, not captured from an actual failure. Emit `transactionOutcome=unknown` specifically when the request already sent commit or write work without knowing how far the server progressed—do not attach it to acquire errors before any SQL ran.

## 9. Tracking Transaction State and Handling Rollback Safely

When measuring failures across multi-statement transactions, **the commit/rollback phase is mandatory**. Timing only `executeUpdate()` misses cases where queries succeed yet `commit()` hits a network failure.

A manual JDBC transaction template:

```java
import javax.sql.DataSource;
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.SQLException;

public final class InventoryService {
    private final DataSource dataSource;

    public InventoryService(DataSource dataSource) {
        this.dataSource = dataSource;
    }

    public void reserve(long productId, int quantity) throws SQLException {
        if (quantity <= 0) {
            throw new IllegalArgumentException(
                    "Quantity must be positive");
        }

        try (Connection connection = dataSource.getConnection()) {
            boolean originalAutoCommit = connection.getAutoCommit();
            if (!originalAutoCommit) {
                throw new SQLException(
                        "This service expects to own a new transaction");
            }

            connection.setAutoCommit(false);
            boolean transactionEnded = false;
            boolean commitAttempted = false;
            Throwable primary = null;

            try {
                String sql =
                        "UPDATE inventory SET available = available - ? " +
                        "WHERE product_id = ? AND available >= ?";

                try (PreparedStatement statement =
                             connection.prepareStatement(sql)) {
                    statement.setInt(1, quantity);
                    statement.setLong(2, productId);
                    statement.setInt(3, quantity);

                    if (statement.executeUpdate() != 1) {
                        throw new SQLException(
                                "No inventory row could be reserved");
                    }
                }

                commitAttempted = true;
                connection.commit();
                transactionEnded = true;

            } catch (SQLException | RuntimeException | Error failure) {
                primary = failure;

                // Record metrics separately: commitAttempted distinguishes
                // pre-commit failures from ambiguous state when errors
                // occur during/after commit().
                try {
                    connection.rollback();
                    transactionEnded = true;
                } catch (SQLException rollbackError) {
                    failure.addSuppressed(rollbackError);
                }

                if (commitAttempted) {
                    // Do not assume commit definitely did not occur;
                    // reconcile/check idempotency before any retry.
                }

                throw failure;

            } finally {
                // Avoid setAutoCommit(true) if rollback failed.
                if (transactionEnded) {
                    try {
                        connection.setAutoCommit(originalAutoCommit);
                    } catch (SQLException restoreError) {
                        if (primary != null) {
                            primary.addSuppressed(restoreError);
                        } else {
                            throw restoreError;
                        }
                    }
                }
            }
        }
    }
}
```

This snippet illustrates **transaction termination responsibility** without metric wiring and does not replace framework transaction managers. In production, time `commit()`/`rollback()` separately and record `commitAttempted` plus suppressed errors. If rollback fails, the connection state is suspect; the pool needs proper **evict/invalidate** handling rather than assuming `Connection.close()` automatically destroyed the physical connection.

**After `commit()` throws, even a successful `rollback()` does not prove the server did not already commit.** That is why retry rules for `orders.create` differ from retrying an idempotent `SELECT` or a failure rejected **before sending SQL**.

In Spring applications, when `@Transactional` or `TransactionTemplate` owns the transaction, repositories **must not call `commit()`/`rollback()` themselves**. Instrument the transaction manager or corresponding hooks while recording repository failures onto the same trace.

## 10. Investigate Pool Saturation Before Growing the Pool

When logs report “Could not get connection within timeout”, a common reflex is raising `maximumPoolSize`. View the full picture first:

```text
Pool maximum = 20
Active       = 20
Idle         = 0
Pending      = 30
Acquire p99  = high

Hypotheses:
  A. SQL / transactions hold Connections too long
  B. Connection leak
  C. DB bottlenecked on locks or CPU/IO
  D. Incoming traffic exceeds steady DB capacity
```

**Distinguish clearly:**

- **Pool full while DB is healthy:** requests may hold connections across external HTTP/API calls, slow `ResultSet` reads, or unclosed resources.
- **Pool full due to slow DB:** lock-waiting queries, bad plans, or server overload lengthen connection holds.
- **Pool not full yet borrow is slow:** pool may be creating physical connections, validating idle ones, or throttled by internal policy.
- **High creation failures:** DNS/TCP/TLS/auth issues, server session limits, or unreachable DB—not simply an undersized pool.

Some pools emit **leak detection warnings** or hold statistics. However, a “borrowed too long” warning **does not prove a leak**; valid slow transactions trigger it too. Cross-check transaction traces, active SQL, stacks, and borrow/return timestamps.

### Multi-Replica Considerations

Suppose 10 Java replicas each set max pool size to 30. Total potential physical connections reach **300**, before counting batch jobs, migrations, and admin tools. Bumping every pool to 50 yields **500 connections**, potentially breaching DB limits or overloading the server. Size pools using measured throughput, hold times, and DB session budgets—not one replica's metrics alone.

## 11. Cross-Checking Database Evidence

JDBC sees only **client-side symptoms**. Diagnosing deadlocks or query waits requires DBMS data:

- Running or blocked sessions and transactions.
- Transaction start time, running SQL, wait type (lock, IO, network, CPU per DB).
- Blocking tree or lock graph showing **who holds what others await**.
- Deadlock reports/traces and victim statements.
- Query plans, indexes, statistics, and actual row counts.
- Current connection count versus server limits.
- Auth errors, TLS errors, network drops, and restart/failover events.

Example **PostgreSQL-specific** query (not portable cross-DBMS SQL):

```sql
-- Inspect sessions waiting on locks.
-- Requires appropriate stats-viewing privileges.
SELECT
    pid,
    state,
    wait_event_type,
    wait_event,
    xact_start,
    query_start
FROM pg_stat_activity
WHERE datname = current_database()
  AND wait_event_type = 'Lock';
```

On PostgreSQL, functions like `pg_blocking_pids(pid)` locate blocking processes when privileges and version permit. SQL Server, MySQL/InnoDB, and Oracle have their own catalogs/views/traces; never copy PostgreSQL queries blindly onto another DBMS. Enforce strict permissions and polling caps on production diagnostics, since observation itself consumes resources.

**Observing a lock wait does not prove a deadlock.** Only a server/driver deadlock report or equivalent cycle evidence confirms a circular wait. Conversely, deadlocks can occur and resolve in milliseconds, disappearing before an operator opens a snapshot dashboard—so keep **historical event logs/metrics**, not just current gauges.

## 12. Designing Traces Linking Application, Pool, and Database

In multi-service systems, trace an operation end to end from request to DB:

```text
trace_id = 7af...  (example ID issued by tracing system)

HTTP POST /orders
  └─ service.orders.create
       ├─ jdbc.acquire          12 ms
       ├─ jdbc.inventory.reserve 45 ms
       ├─ jdbc.orders.insert    30 ms
       ├─ jdbc.transaction.commit  8 ms
       └─ jdbc.connection.release  1 ms
```

These timings are **illustrative examples**. Use **stable operation names** (`inventory.reserve`, `orders.insert`), avoiding dynamic IDs in span names.

### Fields Recommended in Incident Logs

| Field | Example | Meaning |
| --- | --- | --- |
| `timestamp` | Event time | Correlate with DB logs/host metrics |
| `trace_id` / `span_id` | Stable per-request tracing IDs | Stitch execution steps |
| `db_profile` | `orders-primary` | Identify pool and logical database |
| `operation` | `inventory.reserve` | Operation name without raw SQL |
| `phase` | `execute`, `commit`, `acquire` | Pinpoint failure stage |
| `duration_ms` | Measured latency | Compare against baseline/SLO |
| `sql_state` / `vendor_code` | Codes from `SQLException` | Cross-reference driver/database |
| `exception_class` | `SQLTimeoutException` | Classify error type |
| `attempt` | Attempt number (on retries) | Separate one logical failure from retry noise |
| `transaction_outcome` | `rolled_back`, `committed`, `unknown` | Reduce unsafe retry risk |
| `db_server_version` / `driver_version` | Verified versions | Spot post-upgrade regressions |

### Handling SQL in Logs and Traces

Do not log full SQL with bind values when payloads can contain PII, tokens, card numbers, keys, or access secrets. To group similar queries, use **operation names** or **normalized, access-controlled SQL fingerprints**. SQL text itself can embed literals, so even parameterless query strings can be sensitive.

Never log raw JDBC URLs or connection properties containing passwords, tokens, internal hosts, or TLS secrets. Never expose raw `SQLException.getMessage()` in public responses; return stable categorized errors like `DATABASE_UNAVAILABLE` or `REQUEST_TIMEOUT`, keeping details inside access-controlled operational stores.

## 13. Alert on Symptoms and Impact, Not Single Thresholds

Alerting solely on `SQLException` count generates noise: one failing write retried three times emits three errors for one request, while a safely retried single deadlock may have zero user impact.

A sound alert design combines:

1. **Impact:** sustained increase in request error rate, timeout rate, p95/p99 latency, or SLO burn rate.
2. **Scope:** service, DB profile, environment, critical operation.
3. **JDBC symptoms:** acquire timeouts, query timeouts, connection creation failures, deadlock/serialization errors.
4. **Supporting causes:** active/idle/pending, DB lock waits, session limits, CPU/IO, network, or TLS.
5. **Duration:** evaluate over a window long enough to ignore transient blips while catching serious incidents fast.

Qualitative illustrative alert matrix:

| Combined signals | Alert category | Response |
| --- | --- | --- |
| API error rate rising + borrow timeouts rising + pool full | Pool/throughput incident | Find who holds connections; check SQL and transactions |
| Query p99 rising + lock waits rising | Lock contention | Inspect blocking tree, long transactions, indexes, update order |
| Unusual spike in deadlock victims | Concurrency regression | Review deadlock reports, lock ordering, and retries |
| Creation failures rising + TLS/auth/connect errors | Connectivity/security incident | Check endpoint, certs, secret rotation, DB availability |
| Commit errors/unknown outcomes appear | Data correctness risk | Limit retries; reconcile via operation/idempotency keys |
| DB CPU/IO high + latency rising, pool not full | DB capacity/query plan | Analyze query plans and DB resources |

No single threshold like `p99=200 ms` or `pending=5` fits every system. Base thresholds on **SLOs, normal load, variance, and on-call response capacity**. Every alert should map to a **concrete investigative action**, not just noise.

## 14. Runbook A: Connection Borrow Timeouts

**Trigger signal:** `DataSource.getConnection()` fails on borrow timeout or checkout latency spikes.

**Procedure:**

1. **Scope it:** one replica, one pool, or all instances? When did it start?
2. **Inspect pool metrics:** active, idle, pending, max, checkout latency, connection hold duration.
3. **If pool is full:** find long-holding requests via traces, thread dumps, and SQL/transaction metrics. Separate leaks from slow SQL and non-DB work.
4. **If pool is not full:** check creation duration/failures, validation failures, DNS/TCP/TLS/auth, and connection creation limits.
5. **Check the database:** current sessions, lock waits, CPU/IO, blocking queries; a slow DB cascades into longer connection holds.
6. **Mitigate impact:** throttle traffic/batch jobs, fix slow queries or prolonged transactions, move external I/O out of transactions. Resize pools only after auditing total fleet connections.
7. **Verify:** pending drops, acquire p99 returns to target, zero leaks, and DB is not overloaded.

**Never** raise borrow timeout just to “reduce errors”. Requests simply queue longer, inflate backlogs, and breach API deadlines. Nor should you raise connect timeout when the pool is already full and cannot create more connections.

## 15. Runbook B: Unusual Deadlocks or Transaction Rollbacks

**Trigger signal:** PostgreSQL SQLState `40P01`, `40001`/`SQLTransactionRollbackException`, or verified vendor codes accompanied by rising transaction rollbacks.

**Procedure:**

1. **Classify the error:** deadlock, serialization failure, or lock wait timeout? Never classify solely by `SQLException.getMessage()`.
2. **Gather DB evidence:** deadlock reports, blocking trees, statements, and lock acquisition order; see which transaction holds locks long.
3. **Pinpoint affected operations:** operation/trace, locked rows/tables, `WHERE` clauses, and indexes on `UPDATE` statements.
4. **Review resource access order:** if two transactions update tables/rows in opposite orders, align ordering where feasible.
5. **Shrink transaction scope:** remove external API calls between writes; shorten lock holds and review batch sizes.
6. **Verify failure handling:** victim transactions must roll back cleanly per DB contract without committing partial steps.
7. **Design bounded retries:** retry the **entire transaction** only for verified safe conflicts with backoff/jitter and deadlines; never retry non-idempotent external side effects.
8. **Re-measure under load:** deadlock counts, rollbacks, lock waits, p99 latency, and throughput—not just a single test request.

Deadlocks can occur even in well-designed systems under heavy concurrency; a small rate handled by clean retries may be acceptable. A sharp jump after a migration, altered update order, or new index/trigger requires investigation.

**Distinguish clearly:** `SERIALIZABLE` isolation can raise serialization conflicts without any deadlock; never lower isolation solely to silence errors if doing so breaks business invariants.

## 16. Runbook C: Connection, TLS, and Indeterminate Commit Failures

**Trigger signal:** surging class `08` `SQLException`s, pool creation failures, mid-SQL disconnects, or errors during `commit()`.

**Procedure:**

1. **Pinpoint timing:** did it occur **before any transaction**, during a `SELECT`, after an `INSERT`, or during `commit()`?
2. **Classify connectivity:** DNS, TCP, TLS handshake, credentials, server session limit, restart/failover, or closed socket.
3. **Correlate pool and DB metrics:** creation/validation failures, active sessions, rejected connections, database events.
4. **Check recent changes:** secret rotation, certificate expiry, JDBC URL/driver upgrades, network policies, DB failover, pool lifetimes.
5. **Recover connections:** let the pool evict invalid handles and allocate fresh ones per implementation policy; never reuse suspect connections.
6. **If commit or post-write failed:** mark **transaction outcome indeterminate** until reconciled via business ID/idempotency key or authoritative data.
7. **Avoid blind retries:** retrying an idempotent read differs sharply from replaying an `INSERT` that may already have committed; enforce per-operation policies.
8. **Verify recovery:** connection error rate drops, TLS/auth succeed, pool replaces broken connections, and zero duplicate/corrupt writes occurred.

### Why Are Commit Timeouts Severe?

```text
Application                       Database
───────────                       ────────
INSERT order ───────────────────► written inside transaction
COMMIT ─────────────────────────► may have committed
       ◄─────── connection drops ─ confirmation lost
Application sees SQLException
    │
    └─ CANNOT be sure whether commit succeeded
```

Here, a client-side `rollback()` does not prove the server never committed. The system needs **idempotent business keys**, status reconciliation, or transactional/outbox patterns depending on domain rules.

## 17. Choosing Retry Policies Based on Operation Semantics

Retries are not a universal cure for timeouts, deadlocks, or connection failures.

| Situation | Safe to retry? | Conditions |
| --- | --- | --- |
| `getConnection()` fails before sending SQL | Possibly, bounded | Request deadline remains, backoff applied, no overload amplification |
| Idempotent `SELECT` fails on connection | Worth considering | Read-only without side effects; use a fresh connection and preserve semantics |
| Clear deadlock/serialization failure | Can retry **entire transaction** | Transaction rolled back per contract; no non-idempotent external side effects |
| Query timeout on `UPDATE` | Do not auto-retry immediately | Verify transaction state and whether server wrote changes |
| Socket failure after `INSERT` | Never retry blindly | Requires idempotency/reconciliation first |
| `commit()` reports lost connection | Never retry as if uncommitted | Commit outcome may be indeterminate |
| Unique/check/foreign key violation | Normally do not auto-retry | Data/contract error; fix input or business flow |
| Pool full from overloaded DB | Fast retries cause harm | Concurrency limits, backoff/jitter, circuit breaker, or load shedding |

When retrying a transaction after deadlock, **start a fresh transaction** and re-run all required reads and writes—never replay only the last failing `UPDATE` outside its transaction. Add **jitter** so concurrent requests do not retry in lockstep and intensify contention.

Illustrative deadline-bounded pseudocode:

```java
for (int attempt = 1; attempt <= maxAttempts; attempt++) {
    deadline.requireTime("before database attempt");

    try {
        runWholeTransaction();
        return;
    } catch (SQLException failure) {
        if (!retryPolicy.isKnownSafeTransactionConflict(failure)
                || attempt == maxAttempts) {
            throw failure;
        }

        // Never grant a fresh deadline for the next attempt.
        long delay = Math.min(
                retryPolicy.backoffNanos(attempt),
                deadline.remainingNanos());

        // Pseudocode: handle InterruptedException,
        // check cancellation, and enforce minimum remaining budget.
        TimeUnit.NANOSECONDS.sleep(delay);
    }
}
```

This is a **conceptual skeleton**, assuming `deadline`, `retryPolicy`, and `runWholeTransaction()` are defined by the application. Never use this to auto-retry indeterminate commit errors or arbitrary `SQLException`s: `isKnownSafeTransactionConflict` must be tested against your exact driver/database and business boundaries.

## 18. Testing Observability with Controlled Faults

Observability is trustworthy only once verified that **expected metrics, logs, and traces actually fire** for each failure mode. Never run fault injection or connection blocking against production DBs or unauthorized shared environments.

| Scenario | How to reproduce in test environment | Expected evidence |
| --- | --- | --- |
| Pool borrow timeout | Set small max pool, hold all connections with `CountDownLatch`, attempt third checkout | Acquire failure, pool full/pending, distinct from connect timeout |
| Physical connection failure | Target unavailable test endpoint or bad TLS/credentials | Creation/auth/TLS errors and connection exception in acquire phase |
| Query timeout | Controlled slow SQL with `setQueryTimeout(...)` | `phase=execute`, duration, driver-accurate SQLState/exception |
| Slow `ResultSet` fetch | Large result or test-env network shaping | `next()`/mapping measured separately, not attributed to server execute |
| Lock wait | A holds row lock, B updates same row | Blocking visible and exceeds threshold if configured; not labeled deadlock without cycle |
| Deadlock | A locks row 1 then requests row 2; B locks row 2 then requests row 1 | DB deadlock report, one victim aborted, failure properly classified |
| Serialization failure | Two conflicting transactions under strict isolation | Transaction rollback signal; bounded retry if contract permits |
| Commit outcome unknown | Drop test connection right at commit in isolated test | Operation marked unknown; no blind write replay |
| Leak / long hold | Intentionally hold connection long, then close | Hold duration climbs, pool gauges shift, metrics recover on release |
| Pool validation failure | Corrupt an idle connection in isolated environment | Validation/eviction/creation metrics and recovery |
| Rollback failure | Simulate driver/connection failure during cleanup | Suppressed/cause preserved; suspect connection not reused improperly |

### Orchestrating a Deadlock with Two Connections

In tests, open **two separate `Connection`s**, set `autoCommit=false`, and use `CountDownLatch` or `CyclicBarrier` to guarantee each transaction locks its first row before requesting the other's row. Then have A update row 2 and B update row 1.

Ensure:

- Each thread **owns its own connection**—never share one `Connection` assuming thread safety.
- Enforce barrier/test timeouts so CI never hangs indefinitely.
- Catch and classify `SQLException` on each thread without swallowing errors.
- Roll back both transactions before returning connections to the pool.
- Clean up fixtures and record SQLState, vendor code, DB version, and driver version.
- Assert **data invariants and an actual deadlock error**; never hardcode whether A or B must be the victim.

Engines vary across row locks, gap locks, table locks, and snapshots; tailor the two `UPDATE`s to reliably induce a wait cycle on your test database. Never assume one generic deadlock test behaves identically across products.

## 19. Recommended Operational Dashboard for JDBC

A dashboard should prioritize questions on-call engineers must answer fast.

### Tier 1 — User Impact

- Request rate, error rate, p50/p95/p99 latency by endpoint or operation.
- SLO burn rate and regression windows.
- Failed requests post-retry, distinct from internal attempt counts.

### Tier 2 — Connections and Pool

- Active, idle, pending, maximum pool size per profile.
- Acquire duration, borrow timeout count, and connection hold duration.
- Creation/validation failures and connections being recreated if exposed by the pool.
- Total connections across **all instances** compared against DB limits.

### Tier 3 — SQL and Transactions

- Slowest operations by p95/p99, execution counts, and timeout counts.
- `BatchUpdateException` rate, serialization/deadlock candidates, and transaction rollbacks.
- Commit/rollback failures and operations with **unknown outcomes**.
- Long-running transactions/lock waits and top blockers from the DBMS.

### Tier 4 — DBMS Health

- CPU, memory, IO, active sessions, connection limits, and transaction logs where available.
- Deadlock event counts/server diagnostics.
- Lock wait/blocking chains and query plans for critical operations.
- DB restarts/failovers, TLS/auth failures, and configuration events.

**Read along the causal chain:** if SQL p99 rises first, then connection hold rises, then pool active fills, and finally acquire timeouts climb, fix **SQL/locks** rather than enlarging the pool. If creation failures rise before the pool fills, investigate **endpoint/TLS/network/DB availability**.

## 20. Comprehensive Practice Exercises

### Exercise 1 — Instrumenting a Repository

Starting from `MonitoredCustomerDao` in section 7, add an `UPDATE inventory` method and a `Metrics` implementation recording histograms/counters via your project's telemetry library. Measure acquire, execute, result reading (if applicable), and hold separately, and compare against end-to-end request latency.

### Exercise 2 — Simulating Pool Saturation

Configure a test pool with max 2 connections. Borrow both connections, hold them via a bounded latch, and issue a third `getConnection()`. Record acquire latency, exception type, active/idle/pending, and hold time; explain why this does not prove the server creates connections slowly.

### Exercise 3 — Deadlock vs. Lock Wait

Run two transactions across two connections as in section 18. First reproduce a simple lock wait that eventually releases; second create a true wait cycle. Compare SQLStates, vendor codes, DB logs, and rollback states without labeling every timeout a deadlock.

### Exercise 4 — Connection Errors at Three Stages

In a test database, induce controlled failures during **connection open**, **query execution**, and **commit**. Record the differing phases, determine which cases can retry safely, and identify which require write-state reconciliation.

### Exercise 5 — Designing Alerts and Runbooks

Design three alerts:

1. Pool borrow timeouts rising alongside rising pending.
2. Deadlock/serialization counts rising alongside transaction rollbacks.
3. Connection creation failures rising or commit outcome unknown appearing.

For each alert, specify **trigger condition**, **evidence to inspect**, **owning team/role**, **mitigation steps**, and **incident resolution criteria**. Never pick arbitrary thresholds without baselines/SLOs.

### Self-Check Questions

- Does a 3-second `getConnection()` prove the TCP/TLS handshake took 3 seconds?
- Does `SQLTimeoutException` during an `UPDATE` prove no rows were modified?
- Is a session waiting on a lock always a deadlock? What additional evidence is needed?
- Why is SQLState `40001` insufficient to confirm a deadlock across every DB?
- Why can a fast query with slow `ResultSet.next()` still exhaust the pool?
- What should you do when `Connection.commit()` throws a connection-loss error?
- Why does retrying an entire transaction after a serialization failure differ from retrying only the final `UPDATE`?
- Why shouldn't raw JDBC URLs and SQL parameters be Prometheus labels?
- When a pool fills because transactions hold connections long, what harm can raising max pool size cause?
- Why should DB deadlock reports and JDBC SQLStates be correlated via traces rather than relying on one source alone?

## 21. Operational Monitoring Checklist

- [ ] Measure **acquire duration**, statement duration, result reading duration, and connection hold duration.
- [ ] Capture pool **active/idle/pending/max** plus borrow timeouts and creation/validation failures.
- [ ] Classify failures by **phase**, `SQLException` class, SQLState, vendor code, and next/suppressed exceptions.
- [ ] Separate lock waits, deadlocks, serialization failures, and query timeouts in runbooks.
- [ ] Capture DBMS data on blocking trees/deadlocks, long transactions, session limits, and health.
- [ ] Propagate trace IDs and stable operation names to correlate Java requests, SQL, and DB events.
- [ ] Exclude secrets, raw JDBC URLs, sensitive parameters, and high-cardinality metric labels.
- [ ] Track commit/rollback failures and flag **unknown transaction outcomes** when appropriate.
- [ ] Enforce retry policies strictly for **safe** errors/operations with bounded attempts, backoff, and deadlines.
- [ ] Maintain integration tests covering pool saturation, timeouts, deadlocks, connection failures, and cleanup.
- [ ] Trigger alerts on SLOs/user impact rather than a lone SQL exception count threshold.
- [ ] Maintain escalation paths across app owners, DBAs, network/security, and ops when incidents cross layers.

## 22. Summary

1. **Assign every error to its JDBC phase**: acquire, execute, fetch, commit, rollback, or close. The same `SQLException` carries vastly different risk depending on when it happened.
2. **Instrument application, pool, and database together**. Slow `getConnection()` does not automatically mean slow connection creation, and an `UPDATE` timeout is not automatically a deadlock without evidence.
3. **Distinguish deadlocks, lock waits, and serialization failures**. SQLState and vendor codes are supporting hints, while DB logs and lock graphs confirm root causes.
4. **Track transactions to their final outcome**. `cancel()` and timeouts do not prove rollback; `commit()` errors can leave outcomes unknown.
5. **Never hide errors with blind retries**. Retry only confirmed safe failures within remaining time budgets alongside proper idempotency/reconciliation.
6. **Keep monitoring data safe and useful**. Use operation names, phases, profiles, and traces; omit secrets, PII, and high-cardinality metric labels.
7. **Test alerts and runbooks**, not only business paths. The goal is fast detection, safe mitigation, and verified recovery.

**Conclusion:** monitoring timeouts, deadlocks, and connection errors in JDBC goes far beyond counting exceptions. Effective observability ties together **pool state, SQL phase, error codes, transaction events, and DBMS evidence** to separate symptoms from root causes. With those signals connected, operations teams can optimize actual bottlenecks, safely reconcile uncertain transactions, and protect Java application reliability under changing load and faults.
