# Detecting Slow Queries and Long-Lock-Holding Transactions in JDBC

A Java API calls `PreparedStatement.executeQuery()` and takes 15 seconds to return. A developer might assume the SQL query ran for 15 seconds and needs another index. Yet that latency can also come from **waiting on a connection pool**, **waiting for another transaction to release a lock**, **multi-round driver row fetching**, or **slow Java result processing**. Conversely, an `UPDATE` that finishes in 5 ms may sit inside an **uncommitted transaction for minutes**, continuing to hold locks and block other requests.

Therefore, JDBC operations require observing **both slow queries and long-lock-holding transactions**, and telling them apart. This topic belongs to the **Operational Monitoring** chapter of the JDBC module, connecting practical database access via `DataSource`, `PreparedStatement`, and `ResultSet` with database-side monitoring signals.

Lesson objectives:

- Break down JDBC latency into pool wait, SQL execution, fetch/mapping, and transaction lifecycle.
- Identify slow queries using application metrics, slow-query logs, and DBMS statistics.
- Distinguish a long-running active query, a query **waiting on a lock**, and an `idle in transaction` session still holding locks.
- Use PostgreSQL diagnostic tools such as `pg_stat_activity`, `pg_blocking_pids(...)`, `pg_locks`, `pg_stat_statements`, and `EXPLAIN` safely.
- Connect observations to real JDBC APIs: `setQueryTimeout(...)`, `commit()`, `rollback()`, `Connection.close()`, and connection pools.
- Build alerts, incident runbooks, and controlled lock-wait reproduction tests.

**Illustrative scope:** detailed diagnostic SQL uses PostgreSQL. The principles apply across JDBC in general, though system view names, permissions, and lock/timeout mechanisms must be verified for each DBMS and driver version.

## 1. Three Symptoms That Look Identical from the Application

Consider three requests that each take 10 seconds:

| Symptom | Possible JDBC appearance | What actually happened | How to investigate |
|---|---|---|---|
| **Expensive query** | `executeQuery()` or `rs.next()` takes long | Large table scan, costly join/sort, heavy I/O | `EXPLAIN`, query stats, buffer I/O |
| **Lock-waiting query** | `executeUpdate()` blocks without returning | Another transaction holds a conflicting lock | Wait events, blocking PID, transaction age |
| **Connection pool wait** | `dataSource.getConnection()` takes long | Pool ran out of idle connections due to long holds/leaks | Active/idle/pending, borrow latency, hold time |

There is another critical phenomenon:

**A transaction holding locks for a long time is not necessarily executing slow SQL.** After an `UPDATE`, the application may wait on an HTTP call or simply forget `commit()`. SQL already finished, yet the transaction remains open and locks can persist.

```text
Request A                                 Request B
------------------------------            -------------------------
borrow Connection A                       borrow Connection B
setAutoCommit(false)
UPDATE accounts WHERE id=7
  -> SQL finishes in 5 ms
                                       UPDATE accounts WHERE id=7
                                          -> waits 10 s for lock
external HTTP call 10 s
commit()
                                       UPDATE proceeds once lock releases
```

If you only list “slow-running SQL”, Request A may never appear as a slow active query even though it is the **blocker**. Meanwhile, Request B appears as a slow query even though adding an index will not help.

## 2. Naming Time Intervals Properly

A JDBC-backed request can pass through several stages:

```text
HTTP / message / job
    |
    +-- [A] wait to borrow Connection from DataSource/pool
    |
    +-- [B] create PreparedStatement, bind parameters
    |
    +-- [C] executeQuery()/executeUpdate()
    |           |
    |           +-- database parse / plan / execute
    |           +-- wait for row/table/advisory lock
    |           +-- network / initial response
    |
    +-- [D] ResultSet.next() + getXxx() + data mapping
    |           |
    |           +-- may fetch additional batches from database
    |
    +-- [E] business logic inside transaction
    |
    +-- [F] commit() or rollback()
    |
    +-- [G] close() logical Connection -> return to pool
```

A useful metric set:

| Metric | Java measurement point | Interpretation |
|---|---|---|
| `db.pool.acquire.duration` | Before/after `DataSource.getConnection()` | Pool wait plus opening/validating connection |
| `db.query.execute.duration` | Before/after `Statement.execute...()` | Duration of JDBC execute call; **not always full server execution** |
| `db.result.fetch.duration` | From obtaining `ResultSet` until all rows are read | Network fetches and row mapping |
| `db.rows.read` | Number of times `rs.next()` returns `true` | Result volume consumed in Java |
| `db.transaction.duration` | From transaction start to commit/rollback | Application-side transaction lifetime |
| `db.transaction.commit.duration` | Before/after `commit()` | Transaction confirmation duration |
| `db.pool.connection.usage` | From borrow to close | Logical connection hold duration |

These names are **metric design suggestions**, not mandatory standard names in JDBC or Micrometer.

### `executeQuery()` Returning Fast Does Not Guarantee Fast Fetching

Depending on the driver and result set type, `executeQuery()` may return after receiving only an initial chunk of rows; subsequent `ResultSet.next()` calls fetch remaining batches. Other drivers buffer larger amounts before returning `ResultSet`.

Thus, timing only around `executeQuery()` can miss bottlenecks in code reading millions of rows. Conversely, `fetch + mapping` time also includes Java CPU work; do not attribute all of it to the database.

### `System.nanoTime()` and Wall-Clock Time

In Java, use `System.nanoTime()` for **elapsed intervals** because it is monotonic and far better suited than `System.currentTimeMillis()` for measuring durations. When aligning timelines across systems, also log wall-clock timestamps via your logging/tracing stack. Never subtract `nanoTime()` values captured on **two different JVMs**.

## 3. Measuring JDBC Queries from the Application Side

The following Java 17+ example uses an orders table:

```sql
CREATE TABLE sales_orders (
    id           BIGINT PRIMARY KEY,
    tenant_id    BIGINT NOT NULL,
    total_amount NUMERIC(14, 2) NOT NULL,
    created_at   TIMESTAMPTZ NOT NULL
);
```

The SQL schema snippets here target PostgreSQL. The goal is measuring multiple phases while fetching a tenant's orders.

### 3.1. Pattern for Measuring Pool, Execute, and Fetch

```java
import javax.sql.DataSource;
import java.math.BigDecimal;
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.ResultSet;
import java.sql.SQLException;
import java.util.ArrayList;
import java.util.List;
import java.util.Locale;
import java.util.logging.Level;
import java.util.logging.Logger;

public final class OrderQueryProbe {
    private static final Logger LOG =
            Logger.getLogger(OrderQueryProbe.class.getName());

    private final DataSource dataSource;

    public OrderQueryProbe(DataSource dataSource) {
        this.dataSource = dataSource;
    }

    public record OrderSummary(long id, BigDecimal totalAmount) {}

    public List<OrderSummary> findRecentOrders(
            long tenantId, int limit) throws SQLException {

        if (tenantId <= 0 || limit <= 0 || limit > 500) {
            throw new IllegalArgumentException("Invalid arguments");
        }

        final String queryName = "orders.findRecentByTenant";
        final String sql =
                "SELECT id, total_amount " +
                "FROM sales_orders " +
                "WHERE tenant_id = ? " +
                "ORDER BY created_at DESC, id DESC LIMIT ?";

        long started = System.nanoTime();
        long borrowNs = -1;
        long executeNs = -1;
        long fetchNs = -1;
        int rowsRead = 0;
        boolean success = false;

        try (Connection connection = dataSource.getConnection()) {
            borrowNs = System.nanoTime() - started;

            try (PreparedStatement ps =
                         connection.prepareStatement(sql)) {
                ps.setLong(1, tenantId);
                ps.setInt(2, limit);

                // A safeguard; not a hard deadline in every case.
                ps.setQueryTimeout(5);

                long executeStarted = System.nanoTime();
                try (ResultSet rs = ps.executeQuery()) {
                    executeNs = System.nanoTime() - executeStarted;

                    long fetchStarted = System.nanoTime();
                    List<OrderSummary> result = new ArrayList<>();

                    while (rs.next()) {
                        result.add(new OrderSummary(
                                rs.getLong("id"),
                                rs.getBigDecimal("total_amount")));
                        rowsRead++;
                    }

                    fetchNs = System.nanoTime() - fetchStarted;
                    success = true;
                    return result;
                }
            }
        } catch (SQLException failure) {
            LOG.log(Level.WARNING,
                    "JDBC query failed: " + queryName
                    + ", SQLState=" + failure.getSQLState()
                    + ", vendorCode=" + failure.getErrorCode());
            throw failure;
        } finally {
            long totalNs = System.nanoTime() - started;

            // Compact log for learning: real systems should emit
            // histograms/traces by queryName rather than logging every request.
            LOG.log(Level.INFO, String.format(Locale.ROOT,
                    "query=%s success=%s rows=%d " +
                    "borrow_ms=%.3f execute_ms=%.3f " +
                    "fetch_ms=%.3f total_ms=%.3f",
                    queryName, success, rowsRead,
                    millis(borrowNs), millis(executeNs),
                    millis(fetchNs), millis(totalNs)));
        }
    }

    private static double millis(long ns) {
        return ns < 0 ? -1.0 : ns / 1_000_000.0;
    }
}
```

About this code:

- `borrow_ms` covers pool waiting and implementation work inside `getConnection()`.
- `execute_ms` measures the Java `executeQuery()` call, which can include sending SQL, lock waits, execution, and initial result reception.
- `fetch_ms` measures the `rs.next()` loop and value mapping; depending on the driver, it also includes extra network fetches.
- `total_ms` additionally includes preparation, resource closing, and logging overhead outside other intervals.
- `-1` indicates **execution never reached that phase** due to an error; do not record it as a measured duration of 0.
- `rowsRead` counts successfully processed rows; on a mid-loop error, it reflects rows processed prior to failure.

**Never place raw customer IDs, sensitive tenant IDs, or full SQL with interpolated parameters into metric labels.** When tenant-level visibility is needed, add only bounded dimensions compliant with privacy policy. Use a stable query name like `orders.findRecentByTenant` for aggregation.

### 3.2. Why Not Blame the DB Based on Total Request Time Alone?

Suppose a request logs:

```text
borrow_ms=8900
execute_ms=12
fetch_ms=3
total_ms=8920
```

The DB query itself was very fast; the bottleneck is **pool wait**. Adding an index on `sales_orders` will not directly help if the pool is exhausted because earlier requests hold transactions while waiting on an external service.

Conversely:

```text
borrow_ms=2
execute_ms=12000
fetch_ms=4
total_ms=12010
```

Here you must check whether `execute_ms` was slow because **the DB was doing heavy work** or **waiting on a lock**. Those two causes require different fixes.

Another example:

```text
borrow_ms=2
execute_ms=8
fetch_ms=15000
total_ms=15020
```

The query may be returning too many rows, hitting slow network transfer, or running a heavy Java mapper. Inspect row counts, payload size, and `ResultSet.next()` behavior before changing indexes.

## 4. Tracking Transaction Duration Separately from Query Duration

Calling `executeUpdate()` does not reflect total lock-holding duration. A transaction holds locks until it finishes via `commit()`/`rollback()` (or according to DBMS-specific locking rules). Therefore, track **when transactions start and end**.

A plain JDBC pattern:

```java
import javax.sql.DataSource;
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.SQLException;
import java.util.concurrent.TimeUnit;
import java.util.logging.Logger;

public final class InventoryReservation {
    private static final Logger LOG =
            Logger.getLogger(InventoryReservation.class.getName());

    private final DataSource dataSource;

    public InventoryReservation(DataSource dataSource) {
        this.dataSource = dataSource;
    }

    public void reserve(long itemId, int quantity)
            throws SQLException {

        if (itemId <= 0 || quantity <= 0) {
            throw new IllegalArgumentException("Invalid input");
        }

        try (Connection connection = dataSource.getConnection()) {
            connection.setAutoCommit(false);
            long transactionStarted = System.nanoTime();
            String outcome = "UNKNOWN";

            try {
                try (PreparedStatement ps = connection.prepareStatement(
                        "UPDATE inventory_items " +
                        "SET available = available - ? " +
                        "WHERE id = ? AND available >= ?")) {

                    ps.setInt(1, quantity);
                    ps.setLong(2, itemId);
                    ps.setInt(3, quantity);
                    ps.setQueryTimeout(4);

                    if (ps.executeUpdate() != 1) {
                        throw new SQLException(
                                "Item missing or insufficient inventory");
                    }
                }

                // Do not perform HTTP calls / sleep / user waits here.
                connection.commit();
                outcome = "COMMITTED";

            } catch (SQLException | RuntimeException failure) {
                try {
                    connection.rollback();
                    outcome = "ROLLED_BACK";
                } catch (SQLException rollbackFailure) {
                    outcome = "UNKNOWN";
                    failure.addSuppressed(rollbackFailure);
                }
                throw failure;
            } finally {
                long elapsed = System.nanoTime() - transactionStarted;
                LOG.info("operation=inventory.reserve outcome="
                        + outcome + " transaction_ms="
                        + TimeUnit.NANOSECONDS.toMillis(elapsed));
            }
        }
    }
}
```

This example assumes table `inventory_items(id, available)` exists. `transactionStarted` is captured after `setAutoCommit(false)` to measure the application-declared boundary; **PostgreSQL's `xact_start` may differ**, because the DBMS starts a transaction when it processes SQL and depending on how the driver initiates transactions.

In particular, if `commit()` fails due to connection loss, the write outcome may be **unknown**. A subsequent `rollback()` attempt does not prove the commit did not happen. Attach a request ID/idempotency key to critical writes and reconcile before retrying automatically.

In applications using **Spring `@Transactional`**, never duplicate `setAutoCommit(false)`, `commit()`, and `rollback()` inside DAOs when the Spring transaction manager owns the connection. Measure duration at the transaction/service boundary or via compatible instrumentation so you do not interfere with framework commit semantics.

## 5. From Slow-Query Logs to Investigation Signals

A **slow query** has no single threshold valid across all products. A dashboard query returning 20 rows in 800 ms may be anomalous, whereas a batch aggregation over tens of millions of rows taking 2 seconds may fall within target.

Signals to collect:

| Signal | Meaning | Used for |
|---|---|---|
| Query call count by name/fingerprint | Frequency | Detecting N+1 and abnormal workloads |
| `p50` / `p95` / `p99` duration | Typical and tail latency | Tracking SLA/SLO and regressions |
| Total consumed time | Which query consumes the most DB time | Prioritizing optimization |
| Rows returned / rows scanned | Filtering selectivity | Catching over-fetching |
| Pool wait time | Application-side resource scarcity | Tuning transactions/pools |
| Open transaction duration | Risk of long lock/snapshot retention | Detecting prolonged transactions |
| Lock wait count/duration | Presence of contention | Investigating blockers |
| Timeout/deadlock/serialization errors | Business impact | Alerting and retry verification |

### Distinguishing Java Slow-Query Logs from DBMS Logs

- **Application-side** logs measure the JDBC call path, potentially including pool wait, network, fetch, and Java work depending on instrumentation scope.
- **DBMS-side** logs focus on server SQL execution, typically excluding app pool borrow waits and full HTTP response serialization.
- `EXPLAIN ANALYZE` is an instrumented single execution, **not a substitute** for continuous production telemetry.

Differences between the two sources are not automatically bugs. You must know which interval each measures and where its start/end boundaries lie.

## 6. Enabling PostgreSQL Slow-Query Logging Under Control

PostgreSQL offers several helpful configuration settings:

```conf
# Example values to evaluate in PostgreSQL configuration:
log_min_duration_statement = '500ms'
log_lock_waits = on
deadlock_timeout = '1s'
```

Meaning:

- `log_min_duration_statement` logs SQL statements exceeding the configured duration; `500ms` here is an **illustrative value only**.
- `log_lock_waits = on` logs lock waits exceeding `deadlock_timeout` where supported by PostgreSQL.
- `deadlock_timeout` also controls how long PostgreSQL waits before running deadlock detection, not merely how long a query is “allowed to wait” before being canceled.

**Never alter cluster-wide production configuration just to run a practice lab.** Some settings require admin privileges and reload/restart depending on the parameter, and low thresholds can generate massive log volume and accidentally record SQL containing sensitive values. Work with DBAs/SREs and enforce appropriate retention, masking/redaction, and sampling.

Thresholds can start from SLOs or current baselines—for example, OLTP queries normally under 100 ms alerting when p95 stays elevated persistently. Never configure alerts with a single flat 500 ms threshold for every query.

### Log Data Must Be Normalized

In logs and traces, include:

- `query_name` or normalized fingerprint; never use raw SQL with interpolated values as a metric label.
- `operation`, service, environment, database role (if safe).
- Correlation ID / trace ID to link requests with JDBC and database logs where supported.
- Duration, row count, SQLSTATE, and outcome.
- Controlled `application_name` on the database session, if supported by the driver.

Avoid logging passwords, credentialed connection URLs, tokens, emails, payment payloads, or full user parameters. Enabling SQL logging on a library can expose bind values; always verify actual configuration.

## 7. Finding Long-Running Sessions with `pg_stat_activity`

In PostgreSQL, the `pg_stat_activity` view describes active backends/sessions. A read-only query to inspect active queries and long transactions:

```sql
SELECT
    pid,
    usename,
    application_name,
    state,
    wait_event_type,
    wait_event,
    clock_timestamp() - xact_start AS transaction_age,
    CASE
        WHEN state = 'active' THEN
            clock_timestamp() - query_start
        ELSE NULL
    END AS active_query_age,
    clock_timestamp() - state_change AS time_in_state
FROM pg_stat_activity
WHERE datname = current_database()
  AND pid <> pg_backend_pid()
  AND (
        state = 'active'
        OR (
            xact_start IS NOT NULL
            AND clock_timestamp() - xact_start > interval '30 seconds'
        )
      )
ORDER BY transaction_age DESC NULLS LAST;
```

Why use `clock_timestamp()`? In PostgreSQL, `now()`/`transaction_timestamp()` stays frozen at the start of **the monitoring session's own transaction**. If a monitoring tool reuses an open transaction, `now()` can compute stale query/transaction ages. `clock_timestamp()` returns the current wall-clock time at evaluation.

### Columns to Understand

| Column | Meaning | Notes |
|---|---|---|
| `pid` | Backend/process ID of the DB session | Not the Java thread ID or HTTP request ID |
| `application_name` | Client label supplied by the session | Useful for grouping services, but requires configuration and bounded cardinality |
| `state` | `active`, `idle`, `idle in transaction`, ... | `idle in transaction` can hold transactions and locks despite running no SQL |
| `wait_event_type` | Category of wait event | `Lock` points to lock waits, not every slow query |
| `wait_event` | Specific wait event | Read alongside `wait_event_type` and PostgreSQL version |
| `xact_start` | Start time of current transaction | May be NULL when no transaction is open |
| `query_start` | Start time of current query, or last query in non-active states | **Never treat query age of an idle session as an active running SQL** |
| `state_change` | Last time state changed | Shows how long a session has sat `idle in transaction` |

`pg_stat_activity` also has a `query` column, though SQL text may be truncated per settings and contain sensitive data. On broad dashboards, **do not display or log full query text by default**. Restrict access to authorized incident diagnostics.

Visibility into other sessions depends on role and PostgreSQL version. A monitoring account may need roles like `pg_read_all_stats` or `pg_monitor` per DBA policy; never grant superuser to an application just to read metrics.

## 8. Distinguishing `active`, `idle`, and `idle in transaction`

These three states mean very different things:

### `active`

The session is executing a query or processing a command. If `wait_event_type = 'Lock'`, it may be **waiting on a lock**. If `wait_event_type` is I/O or something else, the bottleneck lies elsewhere. Long `active` queries can also result from CPU, scans, or heavy DBMS work.

### `idle`

The session is waiting for the next command and **has no active transaction visible to the DBMS**. An idle pooled connection typically sits in this state; `idle` alone is not proof of a leak or lock contention.

### `idle in transaction`

The session is not executing a query at the moment of observation, **yet its transaction remains open**. Common causes:

- JDBC code called `setAutoCommit(false)` and forgot `commit()/rollback()`.
- A service executed an `UPDATE` and then waited on an external HTTP call.
- A `@Transactional` method wraps long non-DB work, external APIs, or I/O waits.
- An exception was caught/swallowed, leaving the transaction unfinished.
- A slow `ResultSet` read keeps the connection open inside a transaction.

Not every `idle in transaction` session holds blocking locks; that depends on prior statements and lock modes. Still, it can hold snapshots and resources, interfering with VACUUM and maintenance. Thus, **high transaction age is an investigation signal**, not automatic proof of a blocker.

### Why `query_start` on Idle Sessions Misleads

In non-active states, `query_start` reflects when the **last query** began. Computing `clock_timestamp() - query_start` and labeling it “query has been running 40 minutes” misleads operators: that SQL finished long ago, and the session is actually sitting idle inside a transaction. Always inspect `state`, `state_change`, and `xact_start` together.

## 9. Finding Who Is Blocking Whom with `pg_blocking_pids(...)`

When a query waits on a lock, inspecting the **blocking session** is usually far more effective than checking the waiter's query plan.

```sql
SELECT
    waiting.pid AS waiting_pid,
    waiting.application_name AS waiting_app,
    waiting.state AS waiting_state,
    waiting.wait_event_type,
    waiting.wait_event,
    clock_timestamp() - waiting.query_start
        AS waiting_query_age,
    blocker.pid AS blocking_pid,
    blocker.application_name AS blocking_app,
    blocker.state AS blocking_state,
    clock_timestamp() - blocker.xact_start
        AS blocking_transaction_age
FROM pg_stat_activity AS waiting
CROSS JOIN LATERAL
    unnest(pg_blocking_pids(waiting.pid)) AS blocked_by(pid)
JOIN pg_stat_activity AS blocker
    ON blocker.pid = blocked_by.pid
WHERE waiting.datname = current_database()
ORDER BY waiting_query_age DESC;
```

Example output interpretation:

```text
waiting_pid = 22015
waiting_app = checkout-service
wait_event_type = Lock
waiting_query_age = 00:00:12

blocking_pid = 21988
blocking_app = batch-worker
blocking_state = idle in transaction
blocking_transaction_age = 00:05:20
```

This is **illustrative**, not captured from a live server.

In this situation, the immediate issue may be that `batch-worker` updated a row and left its transaction open. Adding an index for the checkout query **will not fix** the lock held by the worker.

### Limitations of `pg_blocking_pids`

- The function can return multiple blocking PIDs for one waiter; there may be a **blocker chain**.
- One PID can block many requests, causing a cascading queue.
- Cases involving prepared transactions, parallel workers, or the lock manager may need extra care when matching PIDs to `pg_stat_activity` rows.
- Results are an **instantaneous snapshot**; a transaction may finish right after the query runs.
- Polling lock/wait views too aggressively on a busy server adds monitoring overhead. Use sensible polling intervals or query on incident signals.

Using `pg_blocking_pids(...)` to locate actual blockers is generally far more reliable than naively joining `pg_locks` on relation alone, since lock conflict and wait-queue rules are much more nuanced.

## 10. `pg_locks` Helps Explain Which Lock Type Is Being Awaited

When more detail is needed, PostgreSQL provides `pg_locks`:

```sql
SELECT
    pid,
    locktype,
    mode,
    granted,
    relation::regclass AS relation_name,
    transactionid,
    virtualtransaction
FROM pg_locks
WHERE NOT granted
ORDER BY pid, locktype, mode;
```

Key fields:

- `locktype`: kind of locked object—relation, transactionid, tuple, advisory, etc.
- `mode`: lock mode requested by the session.
- `granted=false`: lock request is **waiting**, not yet granted.
- `relation`: relation identifier if applicable; may be NULL for other lock types.
- `transactionid`: helpful for certain transaction-level lock waits.

**A session waiting on a row lock does not necessarily appear only under `locktype='tuple'`**. In PostgreSQL, row-update conflicts often appear as waiting on the transaction ID of the transaction holding the row version. Never conclude “no tuple lock means no row lock wait”.

Never write naive join logic claiming “every session with `granted=true` on the same table is a blocker”: many lock modes on the same relation are mutually compatible. Start with `pg_blocking_pids` to establish blocking relationships, then use `pg_locks` to explain them.

### What Causes Transactions to Hold Locks Long?

- `UPDATE`/`DELETE` DML acquires locks held until the transaction ends.
- `SELECT ... FOR UPDATE` or similar explicit row-locking clauses.
- DDL such as `ALTER TABLE` can require strong locks, stalling concurrent workloads.
- Stored procedures may expand work scope and keep transactions open.
- **Transaction-level** vs. **session-level** advisory locks have different lifetimes.
- Transactions waiting on users, HTTP calls, messages, or external devices instead of committing promptly.

PostgreSQL **session-level advisory locks** can outlive commit/rollback; this differs from ordinary row locks. Always check the lock type and API used before assuming “rollback alone releases every lock”.

## 11. Reproducing a Lock Scenario Safely in a Test Environment

To practice observation, use **three separate SQL sessions** (A, B, and monitor C) on a test PostgreSQL instance. Never create intentional lock contention like this in production.

Table:

```sql
CREATE TABLE inventory_items (
    id        BIGINT PRIMARY KEY,
    available INTEGER NOT NULL
);

INSERT INTO inventory_items(id, available)
VALUES (1, 100);
```

**Connection A** starts a transaction, updates the row, and intentionally leaves it uncommitted:

```sql
BEGIN;

UPDATE inventory_items
SET available = available - 1
WHERE id = 1;

-- Lab only: keep transaction open to observe.
-- Do not run COMMIT/ROLLBACK yet.
```

**Connection B** attempts to update the same row:

```sql
BEGIN;

UPDATE inventory_items
SET available = available - 1
WHERE id = 1;

-- This command may block waiting for A to release its lock.
```

**Connection C** runs the `pg_stat_activity` and `pg_blocking_pids(...)` queries from sections 7–9. Typical expected observations:

- B is `active` waiting on `Lock`.
- A appears as `idle in transaction` once A's `UPDATE` finishes and awaits the next command.
- B is blocked by A.

Then on **A**:

```sql
ROLLBACK;
```

B proceeds once the lock releases. Finish **B**:

```sql
ROLLBACK;
```

Roll back both in the lab to restore initial data. If B times out before A rolls back, PostgreSQL puts B's transaction into an aborted state; roll back B before issuing new statements. Never leave test sessions `idle in transaction` after finishing.

### Takeaway from This Scenario

The blocked query B does not necessarily have a bad execution plan. The table has one row and a primary-key index, yet B must still wait for A's transaction to finish. In real incidents, **identify the blocker and why its transaction lives so long** before tuning the waiter's SQL.

## 12. Observing Cumulative Queries with `pg_stat_statements`

`pg_stat_activity` shows **in-flight** state. To find SQL patterns consuming the most cumulative time over an interval, PostgreSQL offers the `pg_stat_statements` extension when configured by a DBA.

Example query where the extension/view is available:

```sql
SELECT
    queryid,
    calls,
    total_exec_time,
    mean_exec_time,
    max_exec_time,
    rows
FROM pg_stat_statements
WHERE dbid = (
    SELECT oid
    FROM pg_database
    WHERE datname = current_database()
)
ORDER BY total_exec_time DESC
LIMIT 20;
```

Key columns:

| Field | How to read |
|---|---|
| `calls` | How many times the statement pattern ran in the stats interval |
| `total_exec_time` | Total execution time recorded by the extension (ms) |
| `mean_exec_time` | Mean execution time (ms) |
| `max_exec_time` | Slowest recorded execution |
| `rows` | Total rows reported in statistics |
| `queryid` | Query pattern identifier assigned by PostgreSQL |

**Never read `mean_exec_time` in isolation.** A query averaging 2 ms executed 2 million times can consume far more resources than a 500 ms query called a few times. Conversely, an important query's p99 may be high even when its average is low; `pg_stat_statements` and application histograms complement each other.

`pg_stat_statements` requires installation and configuration; depending on version, it needs `shared_preload_libraries`, a restart, and read privileges. Never assume the extension is installed or that the application can create it in production.

Cumulative stats can be reset, and query text is normalized per PostgreSQL rules. It does not reveal which blocker stalled **one specific request**; combine it with wait sampling, logs, and traces.

## 13. When to Inspect `EXPLAIN` Instead of Locks

Once you confirm a query is doing **heavy DB execution work** rather than waiting on locks, inspect its execution plan:

```sql
EXPLAIN
SELECT id, total_amount
FROM sales_orders
WHERE tenant_id = 7
ORDER BY created_at DESC, id DESC
LIMIT 20;
```

In a lab:

```sql
EXPLAIN (ANALYZE, BUFFERS)
SELECT id, total_amount
FROM sales_orders
WHERE tenant_id = 7
ORDER BY created_at DESC, id DESC
LIMIT 20;
```

What to examine:

- `Seq Scan`, `Index Scan`, `Bitmap Heap Scan`, `Sort`, `Hash Join`, `Nested Loop`.
- `estimated rows` vs. `actual rows`, especially large misestimates.
- `Rows Removed by Filter` and `Index Cond`.
- `loops` on child nodes; a node scanning few rows per loop can still be expensive across thousands of loops.
- `Buffers`: shared hit/read, temp read/write, indicating cache and I/O pressure.
- Planning/execution time and the impact of `LIMIT`, `ORDER BY`, and indexes.

**`EXPLAIN ANALYZE` actually executes the SQL.** For `UPDATE`, `DELETE`, or `INSERT`, it modifies data, fires triggers, and acquires locks. Never run it casually in production just to view a plan; use a controlled test environment or appropriate read-only inspection.

If a query is waiting on `wait_event_type='Lock'` with a clear blocker, address **transaction lifetime** first. Indexes can sometimes shorten lock duration by reducing work, yet they never replace timely commit/rollback.

## 14. Pool Exhaustion Can Be a Downstream Effect of Lock-Holding Transactions

A thread waiting on a lock still **holds a pool connection**. When many threads block simultaneously, active connections climb, idle drops to zero, and incoming requests begin waiting on `DataSource.getConnection()`. Database lock contention thus cascades into application pool starvation.

```text
Transaction A holds lock for a long time
       |
       v
Many other UPDATEs wait on locks
       |
       v
Each waiting request still holds a Connection
       |
       v
Pool active hits max, pending rises
       |
       v
New requests wait to acquire a Connection
       |
       v
Widespread pool timeouts / HTTP timeouts
```

With pools like HikariCP, signals commonly observable via MBeans/Micrometer or configured monitoring include:

- **Active**, **idle**, and **total** connections.
- **Pending** threads/requests waiting for a connection.
- Connection borrow wait time.
- Connection hold time per borrow.
- Connection timeouts, validation failures, and evicted/replaced connections.
- Leak detection warnings (if enabled): a connection held past threshold—**not definitive proof of a leak**.

Exact metric and attribute names depend on the pool and version. Never assume increasing `maximumPoolSize` solves the root cause: when the database has a blocker, more connections simply pile up **more lock-waiting queries**, worsening load.

## 15. Three Timeout Layers and Their Real Effect

Teams sometimes mistake timeouts for a cure for long locks. JDBC involves distinct timeout boundaries:

| Mechanism | What it limits | Limitation |
|---|---|---|
| Pool borrow timeout | Waiting too long to acquire a `Connection` | Does not end the lock-holding transaction in the DB |
| `Statement.setQueryTimeout(seconds)` | Asks driver to cap statement execution time | Not a hard deadline across every DBMS/network condition |
| PostgreSQL `statement_timeout` | Caps server-side statement processing | Does not automatically roll back an app-managed transaction cleanly without app handling |
| PostgreSQL `lock_timeout` | Caps waiting for a lock | Does not reduce CPU/I/O of unlocked slow queries |
| PostgreSQL `idle_in_transaction_session_timeout` | Terminates sessions idle in a transaction past limit | Last-resort safety net; breaks connection and needs app/pool handling |
| `Connection.setNetworkTimeout(...)` | Network-level timeout on a JDBC connection | Not equivalent to query timeout or lock-wait limit |

`PreparedStatement` example:

```java
try (PreparedStatement ps = connection.prepareStatement(
        "UPDATE inventory_items SET available = available - ? " +
        "WHERE id = ? AND available >= ?")) {

    ps.setInt(1, quantity);
    ps.setLong(2, itemId);
    ps.setInt(3, quantity);

    ps.setQueryTimeout(3); // Seconds, as supported by driver.
    int affected = ps.executeUpdate();
}
```

When `executeUpdate()` throws `SQLTimeoutException` or a timeout-related `SQLException`, **never assume the connection is in a clean state**. In PostgreSQL, a failed statement inside a transaction leaves the transaction aborted until rolled back. The application must call `rollback()` or let the transaction manager clean up.

### PostgreSQL Safeguards Require Careful Administration

An environment might configure:

```conf
# Defensive examples, not universal defaults for every workload:
statement_timeout = '30s'
lock_timeout = '5s'
idle_in_transaction_session_timeout = '60s'
```

These limits must be balanced against batch jobs, migrations, legitimate long transactions, drivers, and pools. If the database drops a session on idle-in-transaction timeout, the pool must detect and replace the broken connection; the application must handle the exception rather than treating timeout as business success.

**Timeouts only bound blast radius—they do not fix root causes** like transactions wrapping external I/O, DDL locks, overly broad SQL scans, or uncontrolled retries.

## 16. Emergency Actions: Cancel vs. Terminate

PostgreSQL provides two administrative functions frequently mentioned in runbooks:

```sql
-- Illustrative for authorized operators.
-- Use only a PID verified during the incident.
SELECT pg_cancel_backend(12345);

-- Stronger: terminates the entire backend session.
SELECT pg_terminate_backend(12345);
```

Differences:

| Action | Target | Impact to evaluate |
|---|---|---|
| `pg_cancel_backend(pid)` | Requests cancellation of the active query | Session may stay open; transaction may enter aborted state needing rollback |
| `pg_terminate_backend(pid)` | Terminates the backend/session | JDBC connection breaks; DB rolls back uncommitted work and frees resources |
| Asking the service to commit/rollback properly | Ends transaction via application path | Usually safer when request control and business integrity remain intact |

**Never auto-kill every session above a transaction-age threshold.** A transaction may be performing valid work; terminating a blocker can trigger a long rollback that affects other requests or breaks business flows. Verify owner, transaction type, impact, blocker relationship, and recovery plan first.

For an `idle in transaction` session holding locks that disrupts production, an operational runbook may consider termination after contacting the service owner, assessing risk, and obtaining proper authorization. Success of an admin function does not guarantee the application accurately understands the transaction outcome.

## 17. Actionable Incident Troubleshooting Workflow

A concise runbook for investigating “checkout API latency suddenly jumped to 20 seconds”:

### Step 1 — Confirm Impact and Scope

- Inspect latency p95/p99, error rate, timeouts, and affected request counts.
- Break down by `query_name`, operation, and service; avoid dashboards that lump all SQL together.
- Check recent deployments, migrations, schema/index changes, or traffic spikes around onset.

### Step 2 — Identify Where Time Is Spent

- If **pool acquire** is high: check active/pending/usage and long-held connections.
- If **execute** is high: check wait events, blockers, query plans, and DB CPU/I/O.
- If **fetch** is high: check rows returned, fetch size, network latency, and Java mappers.
- If **transaction duration** is high: inspect service time between SQL statements, remote calls, and commit/rollback paths.

### Step 3 — Identify Waiters and Blockers

Using `pg_stat_activity` and `pg_blocking_pids(...)`, capture:

- Waiter/blocker PIDs and service/`application_name`.
- Query age, transaction age, state, and wait event.
- How many sessions are blocked by the same blocker.
- Whether DDL/migrations or batch jobs are active.
- Whether `idle in transaction` sessions ran `UPDATE` earlier.

### Step 4 — Form Hypotheses and Fix the Root Cause

| Evidence | Priority hypothesis | Remediation direction |
|---|---|---|
| `Lock` wait, blocker `idle in transaction` | Unfinished transaction | Shrink tx boundary, remove external I/O, ensure rollback/commit |
| Active DB query high CPU/IO, no Lock wait | Bad query plan or data volume | `EXPLAIN`, indexes, statistics, limit rows |
| Fast queries, high pool wait | Pool starvation/leak or long hold | Measure connection usage, close resources, resolve blockers |
| Fast execute, very slow fetch | Too many rows or slow Java/network | Pagination, select fewer columns, optimize mapping |
| Timeouts spike after migration | DDL locks, schema change, or plan regression | Inspect migration/locks and new query plans |

### Step 5 — Mitigate and Verify

If operational intervention is needed, prefer ending valid transactions cleanly through the application; cancel/terminate actions must follow authorization and runbook rules. Then verify:

1. Blocking PIDs and lock waits drop.
2. Pool pending and borrow latency return to normal.
3. Query p95/p99 improves.
4. Error rates and retry volumes stop climbing.
5. No duplicate business transactions occurred from retries after indeterminate commits.

### Step 6 — Prevent Recurrence

- Shrink `@Transactional` scopes; avoid slow HTTP calls inside transactions wherever possible.
- Close JDBC transactions explicitly with `commit()/rollback()` and connections with `try-with-resources` when app-owned.
- Configure sensible query/lock timeouts and idle-in-transaction policies where appropriate.
- Add dashboards for query fingerprints, transaction ages, blockers, and pool metrics.
- Write integration tests reproducing lock waits and transaction cleanup.
- Evaluate indexes/statistics when evidence proves queries are genuinely compute/I/O-heavy.

## 18. Propagating Context Cleanly from Java to PostgreSQL

When incidents span layers, connect the signals:

```text
HTTP trace / request ID
       |
       v
Service operation: inventory.reserve
       |
       v
JDBC query name: inventory.decrementIfAvailable
       |
       +--> pool borrow latency
       +--> execute duration / rows affected
       +--> transaction duration
       |
       v
PostgreSQL application_name + backend PID + DB wait metrics
```

PostgreSQL `application_name` can be set via driver-supported connection properties (such as pgJDBC's `ApplicationName`), though this is **driver-specific**, not a universal standard across all JDBC drivers. Use a stable service name and avoid creating per-request application names that cause cardinality and overhead.

`pg_backend_pid()` helps verify physical sessions in tests and diagnostics. Because pools reuse sessions, a PID does not uniquely identify one request across time. Correlation relies on **timestamps, trace context, and borrow/transaction intervals**, not a PID alone.

Some proxy/observability tools attach trace IDs in SQL comments, which can affect query normalization/plan caches or leak data if comments include sensitive details. Never inject arbitrary comments into all SQL solely for easier searching.

## 19. Other DBMSs Have Similar Tools with Different Syntax

JDBC is a common API, while slow-query and lock-wait instrumentation belong to each DBMS.

| DBMS | Common tools/sources | Limitations to watch |
|---|---|---|
| PostgreSQL | `pg_stat_activity`, `pg_blocking_pids`, `pg_locks`, `pg_stat_statements`, slow-query log | Distinguish state vs. wait event; extension/monitoring privileges |
| MySQL 8 / InnoDB | Performance Schema, `performance_schema.data_lock_waits`, `performance_schema.data_locks`, statement summaries | Requires instrumentation enabled, privileges, and InnoDB lock knowledge |
| SQL Server | `sys.dm_exec_requests`, `sys.dm_tran_locks`, Query Store, execution plans | Session ID, `blocking_session_id`, `wait_type`; DMV permissions per version |
| Oracle Database | Dynamic performance views like `V$SESSION`, ASH/AWR where licensed, execution plans | Verify stats setup, access privileges, and feature licensing |

Example inspecting InnoDB lock waits on MySQL 8 with appropriate privileges:

```sql
SELECT *
FROM performance_schema.data_lock_waits;

SELECT *
FROM performance_schema.data_locks;
```

These two views assist InnoDB lock diagnostics; join keys and column names vary by version and do not mirror PostgreSQL's `pg_locks`. Never confuse Performance Schema statement timers with milliseconds without converting units: many timers report in **picoseconds**.

On SQL Server, a quick look at blocked requests (with proper permissions):

```sql
SELECT
    session_id,
    blocking_session_id,
    status,
    wait_type,
    wait_time,
    total_elapsed_time
FROM sys.dm_exec_requests
WHERE blocking_session_id <> 0;
```

`blocking_session_id` is a helpful clue, yet does not capture every form of contention. In production, use your target DBMS's native diagnostics rather than copying PostgreSQL queries onto another database and assuming equivalent semantics.

## 20. Designing Low-Noise Alerts

A dashboard proves its worth when it distinguishes **“normally slow”** from **“an active incident”**. Do not alert merely because a single query exceeded 1 second.

### Signal Pairs to Watch Together

| Signal pair | Why it matters |
|---|---|
| Query p95/p99 + request error rate | Is slowness actually breaking user tasks? |
| Pool active/pending + acquire duration | Is the pool starving or is load skewed? |
| Lock wait count/duration + blocker transaction age | Is one transaction stalling many waiters? |
| `idle in transaction` count/age + active transactions | Are transactions being left open? |
| DB CPU/IO + `pg_stat_statements` total time | Which queries actually consume resources? |
| Timeout/deadlock rate + retry count | Are retries amplifying the incident? |

**Illustrative example thresholds** (not universal defaults):

- Alert when `inventory.reserve` p95 exceeds 300 ms **sustained** over an evaluation window with sufficient sample volume.
- Alert when a lock wait exceeds 10 seconds on latency-sensitive OLTP flows, capturing the blocking PID.
- Alert when an `idle in transaction` session exceeds 60 seconds **and** shows signs of holding locks/blocking requests.
- Alert when pool `pending > 0` persists alongside borrow p95 climbing well above baseline.

Choose thresholds based on workload characteristics, SLOs, retention, data size, and sample counts. A valid 30-minute batch job should not share the same threshold as a checkout request targeted under 200 ms.

### Why Are Histograms More Useful Than Averages?

Suppose 99 requests take 20 ms and one request takes 10 seconds. The mean hides the severe pain of that outlier group. Histograms and percentiles expose tail latency, though p99 fluctuates wildly on tiny sample counts. Combine request volume, operation grouping, and observation windows instead of staring at a lone percentile.

### Cardinality and Monitoring Cost

Never put `tenant_id`, `request_id`, SQL with bind values, user emails, or backend PIDs into unbounded time-series metric labels. Keep those in **access-controlled traces/logs** within retention/permission policies, while metrics use query name, service, outcome, and small bounded buckets.

Likewise, polling `pg_stat_activity`/`pg_locks` too frequently or logging every SQL statement can itself become significant load. Measure monitoring overhead and grant proportional privileges.

## 21. Integration Testing Lock Waits and Cleanup

A unit test mocking `PreparedStatement` does not prove a real DB locks; it only checks which methods your code invoked. Verifying timeouts, lock waits, and transaction boundaries requires **two independent connections against a real DBMS**.

### 21.1. Scenario to Verify

| Step | Action | Expectation |
|---|---|---|
| A1 | Connection A calls `setAutoCommit(false)` and `UPDATE`s row ID 1 | Uncommitted; may hold lock |
| B1 | Connection B in another transaction `UPDATE`s same row | May block waiting on lock |
| C1 | Connection C queries `pg_stat_activity` and `pg_blocking_pids` | Detects B is blocked by A |
| B2 | Query timeout or DB lock timeout fires on B | Reports `SQLException`/timeout per driver; B must roll back |
| A2 | A rolls back/commits | Lock releases per DB rules |
| B3 | B rolls back and closes | No open transaction remains |
| C2 | Re-check state and data | No leftover waiters/blockers from the test |

When automating in JUnit, coordinate two threads with `ExecutorService`, `CountDownLatch`, and bounded timeouts. Never use `Thread.sleep(...)` in production business transactions; in tests, coordinate with latches instead of fixed sleeps to avoid flaky builds.

Sketch illustrating the blocking setup (placed in two concurrent tasks/connections):

```java
// Connection A: acquire lock in a test transaction.
a.setAutoCommit(false);
try (PreparedStatement ps = a.prepareStatement(
        "UPDATE inventory_items SET available = available - 1 " +
        "WHERE id = ?")) {
    ps.setLong(1, 1L);
    ps.executeUpdate();
}

// Connection B: while A has not committed/rolled back,
// updating the same row may wait on the lock.
b.setAutoCommit(false);
try (PreparedStatement ps = b.prepareStatement(
        "UPDATE inventory_items SET available = available - 1 " +
        "WHERE id = ?")) {
    ps.setLong(1, 1L);
    ps.setQueryTimeout(2);
    ps.executeUpdate();
}

// In test finally blocks, roll back both A and B,
// and close both connections via try-with-resources.
```

**These are two concurrent work units for a lab**, not a single-threaded method that can run sequentially without hanging. Real tests need an overall timeout, `finally` cleanup, and protection against leaving Connection A open if an assertion fails. A timeout `SQLException` on B does not prove A rolled back.

### 21.2. Testing Held-Open Transactions

Write a test that intentionally keeps Transaction A open after an `UPDATE`, then uses Connection C to inspect `xact_start`, `state`, and `pg_blocking_pids`. Finally roll back A and verify B unblocks.

In Spring code, also test a `@Transactional` method containing a simulated slow **non-DB call**. The goal is observing transaction duration climb even when each `executeUpdate()` is fast, then refactoring so slow I/O occurs **before opening** or **after closing** the transaction when business invariants allow.

### 21.3. Tests Must Verify Zero Connection Leaks

After timeout/error tests:

1. `ResultSet`/`PreparedStatement` are closed.
2. Transactions finish explicitly via rollback/commit.
3. Logical `Connection`s are returned to the pool.
4. The pool has zero pending requests left by a leaked connection.
5. PostgreSQL sessions show no leftover `idle in transaction` from the test.
6. If a driver/session enters an unrecoverable error state, the pool detects and evicts the unhealthy connection.

Do not merely assert “received `SQLTimeoutException`”. A thorough operational test verifies **the system recovers and leaves no lingering blocker**.

## 22. Typical Mistakes

| Mistake | Why is it wrong? | Right approach |
|---|---|---|
| Seeing a 15 s request and concluding SQL ran 15 s | Pool wait/fetch/Java may dominate | Measure acquire, execute, fetch, transaction separately |
| Inspecting only the waiter's plan on `Lock` waits | The blocker is the immediate cause | Use `pg_blocking_pids` and inspect the blocker's transaction |
| Seeing `idle in transaction` and assuming every session holds row locks | Not all transactions hold conflicting locks | Check prior DML and actual locks |
| Using `query_start` for an idle session's query age | Reflects the last finished query, not active SQL | Combine `state`, `state_change`, and `xact_start` |
| Assuming `Connection.close()` always rolls back cleanly | Pool/driver behavior varies | Transaction owner must explicitly commit/rollback |
| Calling `setAutoCommit(true)` to “clean up” a failed tx | Can commit unconfirmed work | Roll back first; discard connection if state is unclear |
| Putting full parameterized SQL in metric labels | Data leaks and cardinality explosion | Use stable query names/fingerprints |
| Watching only average query latency | Hides tail latency and rare very slow queries | Track p95/p99, max, calls, total time |
| Growing pool size during DB lock contention | Adds more waiters, increases load | Find blockers and shorten transaction hold times |
| Treating `setQueryTimeout` as the sole fix | Does not fix long transactions; queries can fail mid-tx | Fix root cause and roll back properly |
| Auto-killing every transaction > 30 s | Can abort legitimate batches/migrations | Runbooks with workload classification, authorization, impact review |
| Running `EXPLAIN ANALYZE UPDATE` in production | Actually mutates data | Measure in lab; guard against side effects |
| Seeing `Index Scan` and assuming no problem | May still incur heavy I/O or lock waits | Check actual plan, buffers, wait events |
| Mocking lock timeouts instead of testing PostgreSQL | Mocks lack a lock manager | Run integration tests against a real DB |
| Skipping cleanup after timeout tests | Leaves blockers behind, causing flaky subsequent tests | Roll back and close in `finally` |

## 23. JDBC Monitoring Implementation Checklist

Before considering your slow-query and long-lock monitoring ready:

1. **Time breakdown:** do separate metrics exist for pool acquire, execute, fetch, and transaction duration?
2. **Query identity:** are query names/fingerprints stable without putting sensitive parameters into labels?
3. **Percentiles:** are p95/p99 tracked alongside call counts, error rates, and total time?
4. **DB-side:** are slow-query logs/DBMS statistics enabled with controlled overhead and retention?
5. **Transaction age:** can you inspect `xact_start`, `state`, and `idle in transaction` on PostgreSQL?
6. **Blockers:** do tools distinguish waiting PIDs from blocking PIDs to show who holds locks?
7. **Lock details:** do you know how to read `pg_locks` mode/locktype without writing naive conflict joins?
8. **Pool:** are active, idle, pending, borrow latency, and connection hold time tracked?
9. **Timeouts:** do you distinguish query, lock, pool, network, and transaction timeouts and handle rollback/eviction on errors?
10. **Operational safety:** is there a clear runbook before canceling/terminating backends to avoid killing vital transactions?
11. **Testing:** have you reproduced lock waits on a test DB and verified cleanup and timeout recovery?
12. **Prevention:** have you removed slow external I/O from transactions, bounded result sizes, and tuned plans with evidence?

## Key Takeaways

- **Slow queries, lock waits, and pool waits are three distinct issues**, even though all make requests take seconds.
- **A long-lock-holding transaction may have no query actively running**; `idle in transaction` is a key diagnostic signal.
- In PostgreSQL, `pg_stat_activity` shows session state; **`pg_blocking_pids(...)` identifies blockers**; `pg_locks` reveals lock types and modes.
- `pg_stat_statements` and slow-query logs pinpoint time-consuming SQL patterns, subject to proper setup and privileges.
- **`EXPLAIN ANALYZE` executes the SQL for real**; never run it casually in production, especially on DML.
- Track **pool borrow, execute, fetch, and transaction** timings on the Java/JDBC side to avoid misdiagnosing root causes.
- `setQueryTimeout()` and DBMS timeouts limit blast radius; you still need **proper commit/rollback, connection cleanup, and root-cause fixes**.
- Monitoring must protect sensitive data, bound label cardinality, and measure its own overhead.

A well-operated JDBC system does not merely report “which SQL exceeded 1 second”—it answers **which layer slowed down, who is waiting on whom, which transaction holds locks, and what must change to prevent recurrence**. By connecting Java metrics, pool state, PostgreSQL wait events, and execution plans, engineering teams can fix true bottlenecks instead of guessing at pool sizes or indexes.
