# Distinguishing Pool Exhaustion from Database Unavailability

## 1. Two Distinct Incidents That Produce the Same `Connection` Acquisition Error

In Java applications using **JDBC**, most DAOs do not open sockets directly to the database. Instead, they borrow a `Connection` from a pooled `DataSource` (for example, HikariCP), execute a `PreparedStatement`, read a `ResultSet`, manage transactions, and close the handle to return it to the pool.

When a request fails with:

```text
Unable to acquire a JDBC connection within the allowed time.
```

there are at least two distinct hypotheses to separate:

1. **Pool exhaustion / saturation:** existing connections are already borrowed, so incoming requests must wait. The database **may still be completely healthy and serving queries normally** on other connections.
2. **Database unavailable:** the pool cannot create or validate physical connections because the DBMS is down, the network path is blocked, DNS/TLS/authentication fails, a proxy lost connectivity, or the DBMS rejects new sessions.

**A single `DataSource.getConnection()` timeout is not enough to declare either pool exhaustion or a dead database.** The pool might time out because every connection is busy, or it might be trying to open replacement connections while the DBMS refuses them. Conversely, both problems can occur together.

Example:

```text
Case A: DBMS healthy, application holds connections too long

HTTP requests ─┬─> [Pool size = 8; active = 8; idle = 0]
               └─> 18 requests waiting ──> acquisition timeout
                                  |
                                  v
                        DBMS is still serving

Case B: DBMS not accepting new connections

HTTP requests ──> [Pool: zero valid connections]
                                  |
                                  v
                     TCP connect / TLS / auth fails
                                  |
                                  v
                          DBMS or network fault
```

This lesson focuses on **JDBC operational monitoring**, not merely catching `SQLException`. The goal is reading the right signals, pinpointing the failure phase, avoiding hasty diagnoses, picking evidence-backed mitigations, and separating connection-acquisition failures from business transaction outcomes.

## 2. Path of a JDBC Call

A pooled `DataSource` involves two kinds of resources:

- **Logical connection / handle:** the `Connection` object a DAO receives and calls `close()` on. With a pool, `close()` normally **returns the handle to the pool**.
- **Physical connection:** the DBMS session/socket that the pool creates, validates, reuses, or evicts when broken or expired.

```mermaid
flowchart TD
    A["Application calls DataSource.getConnection()"] --> B{"Pool has valid idle connection?"}
    B -- Yes --> C["Grant Connection handle"]
    B -- No --> D{"Pool has headroom to create connection?"}
    D -- Yes --> E["Open physical connection / validate"]
    E -- Succeeded --> C
    E -- Failed --> F["Connection creation failed; keep waiting / timeout"]
    D -- No --> G["Wait for active connection to return"]
    G --> H{"Returned before acquisition timeout?"}
    H -- Yes --> C
    H -- No --> I["Connection acquisition timeout error"]
    F --> I
    C --> J["PreparedStatement / executeQuery / transaction"]
    J --> K["Connection.close(): return to pool"]
```

This diagram illustrates a **conceptual** diagnostic flow. Pool libraries may validate connections on borrow, cache validation results, open connections on background threads, or behave differently by version. Never treat the diagram as exact implementation mechanics for every pool.

Failures can also occur **after successfully borrowing a connection**, such as:

- `executeQuery()` hits a deadlock or long lock wait.
- `executeUpdate()` hits a query timeout.
- Network drops while streaming a `ResultSet`.
- The `commit()` response is lost, leaving the transaction outcome unknown.

Those are **not acquisition timeouts**, even though the API may ultimately surface a `SQLException` in all cases.

## 3. Four Pool States to Monitor

In HikariCP and similar pools, the primary metrics are:

| Signal | Meaning |
| --- | --- |
| **Active** | Connections currently borrowed by the application |
| **Idle** | Connections returned to the pool and ready to be borrowed |
| **Total** | Total connections managed by the pool (active + idle at a consistent instant) |
| **Pending / awaiting** | Threads/requests currently waiting for a connection |
| **Maximum pool size** | Configured ceiling of connections the pool may manage |
| **Acquisition time** | Elapsed time from calling `getConnection()` to obtaining a handle |
| **Acquisition timeout count** | Number of failed borrows exceeding wait timeout |

A simplified mental model:

```text
total ≈ active + idle

pool saturation typically shows:
active ≈ maximumPoolSize
idle   ≈ 0
pending > 0
```

The `≈` symbol is used because **these are dynamic gauges** that may be read at very close yet non-identical instants. A pool may also sit in transitional states while creating, evicting, or replacing connections.

### 3.1. Pool Exhaustion Does Not Necessarily Mean a Leak

Three distinct causes produce the same `active=max` symptom:

- **Legitimate traffic spike:** concurrent transactions exceed pool capacity.
- **Slow queries or lock waits:** requests hold connections long even though code closes them properly.
- **Connection leak:** code forgets `close()`, holds handles across external waits, or leaves transactions open.

Hence **high active is a symptom, not a root cause**. Measure connection hold time, SQL execution duration, lock waits, thread stacks, and pool leak warnings as well.

### 3.2. Database Unavailability Can Also Drive Pending Up

When the DBMS or proxy rejects new sessions, the pool may:

1. Have very few valid idle connections left.
2. Attempt creating new connections and fail.
3. Cause callers waiting on `getConnection()` to hit `connectionTimeout`.
4. Surface an error that looks superficially identical to pool saturation.

Especially right after a DBMS restart, stale idle connections may be broken; the pool must discard them and rebuild connections. During that interval, **rising pending** does not prove “the pool is simply too small”.

## 4. Signal-Reading Matrix for Forming Hypotheses

| Observation on an instance | Hypothesis to check first | Additional evidence needed |
| --- | --- | --- |
| `active=max`, `idle=0`, `pending` rising; DB responds over independent channel | Pool saturated by load, slow SQL, or leak | Query latency, lock waits, connection hold time, thread dumps |
| `total < max`, not growing connections; frequent connect/auth/validation failures | Cannot establish physical connections | Driver logs, TCP/TLS/DNS errors, DB session limit |
| `active` moderate, frequent invalid/creation failures after idle periods | Stale connections closed by infra or intermittent DBMS | Validation failures, network/proxy idle timeouts, DB logs |
| `active=max` while waiting threads run almost no SQL | Handles held in application logic | Active duration, borrow stack traces, leak detector, HTTP calls in tx |
| `active=max`, DB shows long lock waits | Lock contention keeping connections occupied | `pg_stat_activity` or DBMS lock views, slow-query log |
| All instances fail connection creation simultaneously; independent check on same path fails | Shared DBMS or network dependency unavailable | Actual DB readiness, proxy, DNS, certs, auth, DB logs |
| Only one instance fails while peers stay healthy | Per-instance config/load/network or isolated pool issue | Compare pod metrics, routes, credentials, thread pools |
| DB sessions near `max_connections` and rejecting new sessions | DBMS connection budget exhausted | Sum of pools across all apps, live sessions, other workloads |

**Never treat a single row as definitive diagnosis.** For example, `total < max` can appear transiently during pool warm-up or connection rotation. A DBMS “reachable” from an admin laptop does not prove the **app-to-DBMS** path works, and an existing open connection running SQL does not prove **new connections** can be established.

## 5. Distinguishing Which Phase Failed

Recording the exact failure phase narrows down root causes far better than exception class names alone.

| Phase | JDBC API | Signals to observe |
| --- | --- | --- |
| **Acquire** | `DataSource.getConnection()` | Wait latency, pending/active, creation failure, acquire timeout |
| **Prepare / bind** | `prepareStatement`, `setXxx` | SQL shape, column/parameter types, statement resources |
| **Execute** | `executeQuery`, `executeUpdate` | Query timeout, deadlock, lock wait, resource limit, connection reset |
| **Fetch** | `ResultSet.next()`, `getXxx` | Fetch latency, network error mid-stream, large payload, driver buffering |
| **Commit / rollback** | `commit()`, `rollback()` | Transaction success, confirmed rollback, or indeterminate outcome |
| **Release** | `Connection.close()` | Handle returned to pool, cleanup error, connection invalidation |

For example, a request borrows a connection and runs a 40-second `SELECT`: slowness in execute/fetch **keeps the connection active long**, thereby **causing acquisition timeouts for other requests**. Looking only at subsequent acquisition timeouts might tempt an operator to grow the pool while missing the slow query root cause.

Record at least **failure phase + per-phase duration + SQLState + vendor error code + business operation name**, rather than a generic “database error”.

## 6. Reading `SQLException` Properly

`SQLException` exposes key diagnostic fields:

```java
import java.sql.SQLException;

public final class SqlErrorDiagnostic {
    private SqlErrorDiagnostic() {}

    public static void log(String phase, SQLException error) {
        System.err.printf(
                "phase=%s exception=%s sqlState=%s vendorCode=%d%n",
                phase,
                error.getClass().getSimpleName(),
                error.getSQLState(),
                error.getErrorCode());

        SQLException next = error.getNextException();
        while (next != null) {
            System.err.printf(
                    "nextException=%s sqlState=%s vendorCode=%d%n",
                    next.getClass().getSimpleName(),
                    next.getSQLState(),
                    next.getErrorCode());
            next = next.getNextException();
        }
    }
}
```

**Never infer cause solely from the exception class name:**

- `SQLTransientConnectionException` can be thrown when a pool fails to grant a connection in time without confirming the **database is unreachable**.
- `SQLNonTransientConnectionException` may signal a severe connection error, yet still requires inspecting error origin, driver, and phase.
- SQLState class **`08`** generally denotes connection exceptions. It **does not** prove the DBMS is completely down; it may reflect a network drop for one instance or one socket.
- SQLState `40001` or DBMS deadlock codes point to **transaction/concurrency** conflicts, not an exhausted pool.
- `SQLTimeoutException` can indicate a SQL statement exceeding its timeout—completely distinct from `getConnection()` waiting too long.

Many drivers or pools wrap root exceptions in cause or next-exception chains. Read the **full chain**, not just the top message. Never match English driver message strings as your sole classifier, because wording changes across versions.

### A Pool Timeout Error Carries No Proof About Commit Outcome

A request that ran DML and lost connectivity during `commit()` may sit in an **UNKNOWN** state: the DBMS may have committed without the client receiving acknowledgment. Never retry a non-idempotent operation merely because the pool also happens to be saturated afterward. Reconciliation must rely on durably recorded request IDs/idempotency keys, not `active/idle` gauges.

## 7. Java Example: Measuring Acquisition Separately from SQL Execution

The following sample measures `Connection` acquisition **separately** from SQL execution. When either step throws `SQLException`, logs identify the failing step instead of lumping everything into “DB down”.

Assume table `ops_orders(order_id BIGINT PRIMARY KEY, status VARCHAR(30))` and a configured `DataSource`. The code uses Java 17+ and standard JDBC APIs:

```java
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.ResultSet;
import java.sql.SQLException;
import javax.sql.DataSource;

public final class OrderStatusDao {
    private final DataSource dataSource;

    public OrderStatusDao(DataSource dataSource) {
        this.dataSource = dataSource;
    }

    public String findStatus(long orderId) throws SQLException {
        long acquireStarted = System.nanoTime();
        Connection connection;

        try {
            connection = dataSource.getConnection();
        } catch (SQLException acquireFailure) {
            long acquireMs = elapsedMillis(acquireStarted);
            System.err.println("acquireFailed afterMs=" + acquireMs);
            SqlErrorDiagnostic.log("ACQUIRE", acquireFailure);
            throw acquireFailure;
        }

        long acquireMs = elapsedMillis(acquireStarted);
        System.out.println("connectionAcquiredMs=" + acquireMs);

        // Close handle after work; with a pool, close typically returns to pool.
        try (connection) {
            String sql = """
                    SELECT status
                    FROM ops_orders
                    WHERE order_id = ?
                    """;

            long queryStarted = System.nanoTime();
            try (PreparedStatement ps =
                         connection.prepareStatement(sql)) {
                ps.setLong(1, orderId);
                ps.setQueryTimeout(3); // Seconds; not acquisition timeout.

                try (ResultSet rs = ps.executeQuery()) {
                    String result = rs.next()
                            ? rs.getString("status")
                            : null;
                    System.out.println(
                            "queryAndFetchMs=" + elapsedMillis(queryStarted));
                    return result;
                }
            } catch (SQLException queryFailure) {
                System.err.println(
                        "queryFailedAfterMs=" + elapsedMillis(queryStarted));
                SqlErrorDiagnostic.log("EXECUTE_OR_FETCH", queryFailure);
                throw queryFailure;
            }
        }
    }

    private static long elapsedMillis(long startedNano) {
        return (System.nanoTime() - startedNano) / 1_000_000L;
    }
}
```

Example PostgreSQL schema to test the DAO:

```sql
CREATE TABLE ops_orders (
    order_id BIGINT PRIMARY KEY,
    status VARCHAR(30) NOT NULL
);

INSERT INTO ops_orders(order_id, status)
VALUES (101, 'PAID'), (102, 'PENDING');
```

**Why use `System.nanoTime()`?** It is the appropriate clock for **elapsed intervals**, unaffected by NTP or timezone adjustments to the system clock. Never use `System.currentTimeMillis()` to measure short latencies or relative timeouts.

**Example limitations:** `queryAndFetchMs` here covers only a single `next()` and one row; for multi-row reads or large responses, measure the entire fetch/mapping duration. `try-with-resources` can throw on `Connection.close()` after the query already succeeded; that cleanup failure **does not mean the SQL failed**. In production, emit histograms/metrics rather than printing logs on every request, alongside controlled request IDs and phases.

## 8. HikariCP Example: Snapshot of active, idle, total, pending

With HikariCP, you can read pool state via `HikariPoolMXBean`. The following example assumes the application created a `HikariDataSource` whose pool has initialized:

```java
import com.zaxxer.hikari.HikariDataSource;
import com.zaxxer.hikari.HikariPoolMXBean;

public final class HikariPoolSnapshot {
    public record Snapshot(
            String poolName,
            int active,
            int idle,
            int total,
            int pending) {}

    private HikariPoolSnapshot() {}

    public static Snapshot read(HikariDataSource source) {
        HikariPoolMXBean pool = source.getHikariPoolMXBean();
        if (pool == null) {
            throw new IllegalStateException(
                    "HikariCP pool is not initialized");
        }

        return new Snapshot(
                source.getPoolName(),
                pool.getActiveConnections(),
                pool.getIdleConnections(),
                pool.getTotalConnections(),
                pool.getThreadsAwaitingConnection());
    }
}
```

Observation example:

```java
HikariPoolSnapshot.Snapshot s =
        HikariPoolSnapshot.read(hikariDataSource);

System.out.printf(
        "pool=%s active=%d idle=%d total=%d pending=%d%n",
        s.poolName(), s.active(), s.idle(), s.total(), s.pending());
```

A reading like `active=8, idle=0, total=8, pending=18` on a pool with `maximumPoolSize=8` is a **strong indicator of pool saturation at sample time**. It **does not yet prove** either a connection leak or a healthy DBMS. Observe over time and cross-check SQL/DBMS state.

**Important warning:** metric getters are invoked sequentially. This is not an atomic snapshot; connections may be borrowed or returned between calls. Never write code asserting `total == active + idle` must hold at every instant.

HikariCP can expose metrics via **Micrometer, JMX, or compatible observability backends**. With Spring Boot Actuator appropriately configured, meters for active, idle, pending, timeouts, and acquire duration can be inspected. Exact meter names and binder activation depend on Spring Boot/HikariCP/registry versions—verify them in your deployment rather than assuming endpoints exist.

**Observability security:** never expose metrics/JMX endpoints publicly to the Internet, and never put usernames, passwords, or secret-bearing JDBC URLs into metric labels. Use stable pool names and avoid per-request IDs or dynamic SQL in labels to prevent cardinality explosion.

## 9. Combining Metrics into a Practical Diagnostic Table

Suppose an instance's pool has `maximumPoolSize = 8`. After collecting metrics and logs over several minutes, consider these scenarios (all numbers **hypothetical illustrations**):

| Scenario | Active | Idle | Pending | Prominent errors | Initial interpretation |
| --- | ---: | ---: | ---: | --- | --- |
| Rising load and slow SQL | 8 | 0 | 15 | Acquire timeouts, SQL p95 rising | Pool saturated; find slow queries/locks |
| Unclosed Connections | 8 | 0 | 12 | Lease time climbing steadily, leak warnings | Likely leak or excessively long handle holds |
| DB cannot create new sessions | 0 | 0 | 20 | Connect refused / TLS / auth failures | Suspect DB/proxy/network/auth rather than pool size |
| Healthy pool | 2 | 6 | 0 | Very few errors | No evidence of pool exhaustion |
| DB session cap hit | 3 | 0 | 9 | Too many connections from DBMS | DBMS budget exhausted; calculate fleet total |
| Recovering from failover | 0–2 | 0 | 8–20 | Bursts of validation/creation failures | Pool rebuilding connections; check failover state |

These rows are meaningful only with timestamps and measurement sources. `Active=0, idle=0` can be normal in a pool allowed to shrink to zero; only **pending or creation failures** indicate an incident.

## 10. Checking the DBMS Over a Channel Independent of the Failing Pool

When a pool is exhausted, **never run a health query through that same pool and use its timeout as proof the DBMS is dead**. The health query must borrow a connection too and can time out in the same wait queue.

Investigation requires at least two vantage points:

1. **From the application process:** pool metrics, exception/driver logs, DNS, TCP/TLS to the database endpoint, connection creation time.
2. **From the database/proxy side:** readiness, session counts, connection limits, locks/slow queries, authentication logs, failover state.

With proper privileges and an **authorized, independent diagnostic channel**, test DBMS connectivity from the same network segment as the application. Admin access succeeding from another host proves only **that host's path**, not the application's network route or credentials.

### 10.1. PostgreSQL Example: Session Totals and States

Execute from a properly authorized metadata/monitoring session, **not through the stalled application pool**:

```sql
SHOW max_connections;

SELECT COUNT(*) AS sessions_for_database
FROM pg_stat_activity
WHERE datname = current_database();

SELECT
    state,
    wait_event_type,
    COUNT(*) AS sessions
FROM pg_stat_activity
WHERE datname = current_database()
GROUP BY state, wait_event_type
ORDER BY state, wait_event_type;
```

In PostgreSQL:

- `max_connections` is the server's overall session cap; reserved superuser/admin slots exist per config, so do not treat the entire number as one application's budget.
- `pg_stat_activity` reveals `active`, `idle`, `idle in transaction` states and wait event categories. Visibility into other sessions depends on role, version, and monitoring privileges.
- `wait_event_type = 'Lock'` alongside long-lived active sessions warrants investigating lock contention.
- `idle in transaction` often indicates code opened a transaction without closing it; it can retain locks and raise operational overhead.

A PostgreSQL `idle` session **is not equivalent** to HikariCP's `idle` metric. For example, if the app **borrowed** a connection and is waiting on an HTTP call without running SQL, HikariCP counts it as **active**, whereas the DBMS reports the session as **idle in transaction** or **idle**, depending on transaction state.

### 10.2. When the DBMS Returns “too many connections”

Never simply raise `maximumPoolSize`:

```text
6 app instances × max 20 connections/instance
= 120 potential connections.

Suppose the DBMS only allocates 100 usable slots for this app group:
=> fleet configuration can already exceed budget before counting other jobs.
```

Sum **max pool limits across all instances, background jobs, and services**, plus admin/migration connections and failover headroom. Raising pools per instance can **worsen DBMS rejections** even if acquire timeouts briefly dip on one instance.

### 10.3. Database “Unavailable” Takes Many Forms

| Incident type | Signals to verify |
| --- | --- |
| DBMS process down or failover | DB/proxy readiness, failover events, connect/refused errors |
| Wrong DNS or changed endpoint | Resolution from app, host config, TTL, and DNS logs |
| TLS/certificates | Handshake errors, certificate expiry, CA/truststore |
| Rotated or expired credentials | Authentication failures, secret rotation, DB logs |
| Network partition | TCP timeouts from certain instances/zones while other routes work |
| Proxy out of backend/client slots | Proxy metrics, queues, max-client/max-server connections |
| DBMS running but overloaded | CPU/I/O, max connections, queues, locks, slow admin queries |
| Idle physical socket closed by firewall | Validation failures on reuse, network idle timeouts |

Sometimes the accurate conclusion is **“the database accepts queries over another path, yet cannot serve new connections from this application”**, rather than a binary “DB alive/dead”.

## 11. Separating Slow SQL, Lock Waits, and Connection Leaks

A pool is a bounded resource. Anything that lengthens **connection hold time** can trigger acquisition timeouts.

```mermaid
flowchart LR
    A["Slow SQL / lock wait"] --> D["Connection stays active long"]
    B["HTTP call inside transaction"] --> D
    C["Forgotten close() / leak"] --> D
    D --> E["Active reaches maximumPoolSize"]
    E --> F["Idle = 0; Pending rises"]
    F --> G["getConnection() timeout"]
```

### 11.1. Slow SQL

A query missing an index or using a poor plan can hold a connection long. Inspect query latency by **stable business/normalized query name**, `EXPLAIN`/`EXPLAIN ANALYZE` in a safe environment, DBMS CPU/I/O, rows scanned, and rows returned.

Never optimize by blindly enlarging the pool; when the DBMS is already busy, extra connections worsen CPU, I/O, and lock contention.

### 11.2. Lock Contention

A transaction holding a lock long forces other transactions to wait. From the pool's perspective, all of them count as **active**, even though threads are waiting on the DBMS.

Inspect open transaction durations, lock acquisition order, isolation levels, `SELECT ... FOR UPDATE` queries, and sensible statement/lock timeouts. Fixing the blocking transaction can drop `pending` **without changing pool size**.

### 11.3. Connection Leak or “Long Handle Hold”

Broken code example:

```java
Connection c = dataSource.getConnection();
// Runs SQL, then returns or throws before c.close().
// The pool still counts this handle as active.
```

Fix with short-scoped lifecycle management:

```java
try (Connection c = dataSource.getConnection();
     PreparedStatement ps = c.prepareStatement(
             "SELECT status FROM ops_orders WHERE order_id = ?")) {
    ps.setLong(1, orderId);

    try (ResultSet rs = ps.executeQuery()) {
        if (rs.next()) {
            return rs.getString("status");
        }
    }
}
return null;
```

This snippet lives inside a method returning `String` with valid `dataSource` and `orderId` variables. Distinguish **true leaks** (never closed) from **intentional long leases** (large reports, long transactions). Both deplete the pool, yet require different fixes.

HikariCP offers `leakDetectionThreshold` to warn when a connection is borrowed past a threshold; it is **not a safe auto-reclamation mechanism** nor definitive proof of a leak. Legitimate slow transactions also trigger it.

## 12. Configuring Timeouts So They Do Not Mask Failures

Several distinct timeouts interact:

| Configuration | When does it start counting? | Key nuance |
| --- | --- | --- |
| HikariCP `connectionTimeout` | When `getConnection()` waits for a handle | Does not cap SQL execution time |
| HikariCP `validationTimeout` | When validating a connection | Not the keepalive cadence |
| HikariCP `maxLifetime` | From physical connection creation | Rotates connections proactively; does not cut off active ones right at expiry |
| HikariCP `idleTimeout` | When surplus connections sit idle | Applies when shrinking pool, subject to `minimumIdle` |
| HikariCP `keepaliveTime` | Scheduled check on idle connections | Does not rescue a connection currently borrowed by app code |
| `Statement.setQueryTimeout(seconds)` | During statement execution per driver | Does not guarantee the whole request finishes on time |
| `Connection.setNetworkTimeout(executor, ms)` | For driver network I/O operations | Failure during commit can leave indeterminate outcome |
| DBMS lock/statement/tx timeouts | Per server configuration | Have server-specific rollback/disconnect behavior |

Illustrative HikariCP configuration for a system budgeted at **8 connections per instance**:

```java
import com.zaxxer.hikari.HikariConfig;
import com.zaxxer.hikari.HikariDataSource;

HikariConfig config = new HikariConfig();
config.setJdbcUrl(System.getenv("DB_JDBC_URL"));
config.setUsername(System.getenv("DB_USER"));
config.setPassword(System.getenv("DB_PASSWORD"));

config.setPoolName("orders-primary");
config.setMaximumPoolSize(8);
config.setMinimumIdle(2);
config.setConnectionTimeout(2_000L); // ms: wait at most 2s to borrow
config.setValidationTimeout(1_000L); // ms: validation bound

// Illustrative lifetime tuning parameters only.
// Choose based on actual DBMS/proxy/network timeouts and load testing.
config.setMaxLifetime(25 * 60_000L);
config.setIdleTimeout(5 * 60_000L);
config.setKeepaliveTime(2 * 60_000L);

// Create HikariDataSource ONCE at application lifecycle startup.
HikariDataSource dataSource = new HikariDataSource(config);
```

At application shutdown, close `HikariDataSource` properly—**never create a new pool per request**. Values 8/2/2s/25m/5m/2m are **hypothetical learning examples**, not universal defaults or optimal settings for your system.

**Warning:** on acquire timeouts, simply increasing `connectionTimeout` makes requests **wait longer** without adding capacity. Increasing `maximumPoolSize` may help if the DBMS has verified spare capacity and load was measured, yet can crush an already overloaded database. Fix long holds and check total DBMS budgets first.

## 13. Incident Runbook: From Signal to Action

When JDBC connection acquisition timeouts rise, a consistent workflow prevents unfounded config tweaks.

### Step 1 — Determine Scope of Impact

Capture:

- When did errors start, what is the failure rate, and which services/instances/zones are affected?
- Are errors occurring in `getConnection()` or after borrowing a connection?
- Did a deployment, secret change, certificate rotation, failover, or network policy change happen recently?
- Are peer services sharing the same DBMS seeing similar errors?

Avoid adding load through thousands of immediate retries during an ongoing outage.

### Step 2 — Read Pool Metrics Over Time, Not a Single Sample

Inspect over a meaningful short window:

```text
active / max
idle
pending
acquisition p95, p99
acquisition timeout rate
connection creation / validation errors
connection hold duration and leak warnings (if enabled)
```

If `active/max` hugs 100%, `idle=0`, and `pending` climbs steadily, investigate **why connections are held long**. If `total` cannot grow and creation errors appear clearly, check **connectivity/DBMS**.

### Step 3 — Verify DB Availability Over an Independent Channel

From an appropriate independent channel, verify:

- DB host, DNS, TCP/TLS, and authentication from the same network zone as the app.
- DB readiness and proxy/database logs.
- Active sessions vs. actual limits, lock-waiting transactions, CPU/I/O.
- Failover state and primary/replica roles.

**Never rely on the failing pool's acquisition timeout as an independent test.** If admin connections cannot be obtained either, state that limitation clearly rather than guessing.

### Step 4 — Investigate Prolonged Active Connections

If the DB is reachable and healthy while the pool remains saturated:

1. Inspect query latencies/slow queries and lock waits.
2. Inspect thread stacks or controlled profiles: are threads waiting on DB, network, or external APIs?
3. Audit `try-with-resources`, transaction scopes, and early-return/exception paths.
4. Check batch jobs, report exports, or N+1 loops holding connections long.
5. For leak warnings, verify whether it is a true leak or a valid long-running operation.

### Step 5 — Remediate Based on Verified Cause

| Verified cause | Typical appropriate action |
| --- | --- |
| Slow SQL | Tune queries/indexes/plans, reduce fetched data, paginate |
| Long-lock-holding transaction | Shrink transactions, fix lock ordering, resolve contention |
| Connection leak | Fix missing handle cleanup paths, add lifecycle tests |
| Legitimate overload | Bound concurrency/bulkhead, apply backpressure; consider growing pool **within DB budget** |
| DBMS down or failover | Restore dependency, monitor pool reconnection, prevent retry storms |
| Bad credentials/TLS/DNS | Fix config/secrets/certs/routes and verify from app instance |
| DBMS out of slots | Shrink aggregate pool totals or clear hung sessions; budget fleet-wide |
| Idle sockets dropped | Review validation, lifetime/keepalive, and infra idle timeouts |

Never use `Thread.sleep` on request threads or unbounded retry loops to “wait for the pool to recover”. For DB unavailability, retries need **backoff + jitter**, max attempt caps, deadlines, and optionally circuit breakers/bulkheads. For writes, retry only when **transaction outcome and idempotency** allow.

### Step 6 — Confirm Recovery

Watch:

- Pending and acquisition timeout rate drop.
- Acquisition latency returns to baseline.
- Active/idle stabilize with no ongoing connection churn or rising validation failures.
- Query latency, lock waits, and handle hold durations return to normal.
- DBMS session count stays within budget and business requests succeed.

A single `SELECT 1` succeeding does not prove full service recovery: the pool might still be saturated or business query paths still failing.

## 14. What Should Liveness, Readiness, and Health Probes Measure?

In containerized/Kubernetes platforms or health-checked services, separate probe roles:

| Probe | Primary question | Pitfall if misused |
| --- | --- | --- |
| **Liveness** | Is the process alive and healthy enough to keep running? | Directly depending on DB can trigger mass pod restarts during a DB outage |
| **Readiness** | Should this instance receive new traffic? | Measuring via a saturated pool may report “DB dead” when merely short on handles; define policy carefully |
| **Dependency health** | Can the app reach the DBMS along its current route? | Probes using the app pool also queue; separate “pool busy” from “cannot open sessions” |
| **Synthetic transaction** | Does the real business path work? | Must bound load, use safe test data, and avoid unintended side effects |

Never make a mandatory SQL query part of every liveness check. During a brief DBMS glitch, restarting every app pod simultaneously triggers a **connection storm** right as the database recovers.

Readiness may legitimately flip unready when a critical dependency is truly down, yet if every instance drops out of rotation at once during a shared outage, understand the impact on traffic routing and recovery. Design probes around your specific architecture instead of one rigid rule for every service.

## 15. Alerts Should Combine Multiple Signals

A good operational alert does not page simply because `active=maximumPoolSize` for one second. During normal short bursts, that reading can be harmless.

**Illustrative** alert rules:

| Goal | Combined condition | Why useful |
| --- | --- | --- |
| Sustained pool saturation | `pending > 0` continuously, high `active/max`, rising acquisition p95 | Separates short bursts from prolonged outages |
| Pool acquisition failures | `getConnection()` timeout rate above threshold for several minutes | Measures direct request impact |
| Suspected DB/proxy unavailable | Creation/validation failures rising across multiple instances, independent probe failing | Supporting evidence for DB-related outage |
| Suspected connection leak | Active fails to drop after traffic falls and handle hold times climb | Directs connection-lifecycle investigation |
| DB connection capacity | DBMS sessions near limit alongside creation failures | Prevents enlarging pools and worsening overload |
| Lock/slow query bottleneck | SQL p95 rises, lock waits rise, then pending rises | Points to upstream cause of acquisition timeouts |

Derive thresholds from workload **baselines** and SLOs with duration windows rather than inventing universal percentages. Link alerts to investigation runbooks, and structure dashboards by **service, instance, pool, and DB endpoint** with bounded labels.

With Spring Boot + Micrometer, common HikariCP metric names may include `hikaricp.connections.*`; some backends convert dots to underscores or use different names. Check what your actual deployment emits rather than copying assumed Prometheus names and thinking metrics are missing.

## 16. Common Diagnostic Mistakes

| Mistake | Why is it wrong? | Better practice |
| --- | --- | --- |
| Seeing `getConnection()` timeout and declaring “DB is dead” | Pool may be out of handles from slow SQL or leaks | Check active/idle/pending and probe DB independently |
| Seeing `active=max` and concluding connection leak | Real load or locks also keep connections active | Measure lease time, query latency, thread stacks |
| Seeing DB respond from a laptop and assuming all apps can connect | Network routes, DNS, security groups, secrets differ | Verify from matching network zone and identity |
| Growing `maximumPoolSize` on every pool exhaustion | DBMS may already be overloaded or near `max_connections` | Budget fleet-wide and fix slow SQL |
| Raising `connectionTimeout` to “cure” timeouts | Requests merely wait longer | Identify real bottleneck and apply backpressure |
| Holding a `Connection` across an HTTP call | Ties up an active handle and lengthens transactions | Shrink transactions; run external I/O outside connection scope when possible |
| Using `isValid()` to prove prior transaction rolled back | Liveness differs from commit outcome | Track commit phase and reconcile idempotency keys |
| Running health probes on a saturated pool and reporting DB outage | Probe results get tainted by pool queuing | Separate pool metrics from dependency readiness |
| Reading one point-in-time metric without trends | Pools change rapidly; snapshots skew | Check p95, rates, time windows, and aligned logs |
| Mixing acquire timeouts with query timeouts in logs | Unclear whether to fix pool or SQL | Tag `ACQUIRE`/`EXECUTE`/`FETCH`/`COMMIT` phases |
| Assuming `close()` always closes the socket | With pools, it usually returns the handle | Monitor actual connection creation/retirement |
| Retrying every JDBC error immediately | Can cause retry storms and duplicate side effects | Backoff/jitter, deadlines, and verify transaction outcomes |

## 17. Controlled Testing of Both Failure Modes

Reading logs only during production outages is insufficient. Prepare controlled tests against a **real DBMS/driver/pool** in a test environment.

### 17.1. Testing Pool Saturation While the Database Remains Healthy

With HikariCP set to `maximumPoolSize=1`, borrow one connection and hold it in scope. The second borrow must wait and can time out. This provides **evidence of handle exhaustion** when the DBMS is confirmed reachable over an independent channel:

```java
import com.zaxxer.hikari.HikariConfig;
import com.zaxxer.hikari.HikariDataSource;
import java.sql.Connection;
import java.sql.SQLException;

// Run in test environment with valid test URL/credentials.
HikariConfig cfg = new HikariConfig();
cfg.setJdbcUrl(System.getenv("TEST_JDBC_URL"));
cfg.setUsername(System.getenv("TEST_DB_USER"));
cfg.setPassword(System.getenv("TEST_DB_PASSWORD"));
cfg.setMaximumPoolSize(1);
cfg.setMinimumIdle(1);
cfg.setConnectionTimeout(500L); // HikariCP: milliseconds.

try (HikariDataSource pool = new HikariDataSource(cfg);
     Connection held = pool.getConnection()) {

    // Only connection is borrowed; DBMS is not shut down.
    try (Connection unexpected = pool.getConnection()) {
        throw new AssertionError(
                "Expected second borrow to time out");
    } catch (SQLException expectedAcquireTimeout) {
        SqlErrorDiagnostic.log(
                "ACQUIRE_TEST", expectedAcquireTimeout);
    }
}
```

This assumes test setup where the DBMS accepts connections at pool initialization. With `max=1`, the second borrow cannot get a handle while `held` stays open; avoiding `Thread.sleep` keeps the test independent of thread scheduling. Real tests should assert pool active/idle/pending metrics before and after.

**Never run intentional pool-holding tests in production.** It disrupts live user traffic and triggers noisy alerts.

### 17.2. Testing Database Unavailability

In an isolated test environment, apply controlled fault injection:

- Stop the test DBMS or test database proxy without touching production.
- Block the TCP route from the test app to the test endpoint.
- Intentionally supply bad credentials to observe authentication errors.
- Restart the database/proxy and observe pool validation, connection creation, and recovery duration.

Expectations: logs/metrics show connection creation or validation failures; the pool may build pending requests and throw acquisition timeouts even though **active connections never reached `maximumPoolSize`**. Compare this contrast directly against test 17.1.

### 17.3. Testing Slow SQL Causing Indirect Pool Exhaustion

Run a controlled slow test query or lock wait that occupies all active connections, then observe acquisition timeouts. This demonstrates how **a SQL/transaction root cause** surfaces on other requests as connection-acquisition failures.

For lock tests, use two separate connections and a barrier/`CountDownLatch` to guarantee the lock-holding transaction is established before the second query waits. Avoid guessing server state with `Thread.sleep`.

### 17.4. Verification Matrix

| Test | Pool metrics | DB/proxy metrics | Expected conclusion |
| --- | --- | --- | --- |
| Hold all handles | Active hits max, idle 0, pending appears | DB accepts independent connections | Pool saturated; **no** evidence of DB outage |
| Test DB stopped | Creation/validation fails; pending/timeouts may rise | DB readiness fails | Dependency unavailable |
| Wrong password | Connection creation reports auth failure | DB logs auth rejection | Config/auth error; do not fix by growing pool |
| Long lock wait | High active, rising pending | Sessions waiting on locks | Pool saturation **caused by transactions** |
| Leak | Active stays elevated after work ends | DB sessions persist | Fix handle lifecycle |
| DB recovers | Creation succeeds, pending drops | DB readiness succeeds | System recovered once pool and use cases both work |

## 18. JDBC Operational Checklist

Before concluding “pool exhausted” versus “database unavailable”:

1. **Identify the failure phase:** `getConnection`, `executeQuery`, `ResultSet.next`, `commit`, or `close`.
2. **Read pool metrics over time:** active, idle, total, pending, max, acquisition latency, and timeout rate.
3. **Inspect the exception chain:** SQLState, vendor code, cause, validation/creation errors; never classify by text alone.
4. **Verify DB independently:** matching network route, certs, credentials, proxy, DB readiness, and session count.
5. **If active is high:** investigate slow SQL, locks, connection hold time, transactions, and leaks.
6. **If connections fail to create:** investigate DB/proxy/network/auth/DB connection limits rather than blindly enlarging the pool.
7. **Budget fleet-wide:** sum every instance, job, and service sharing the DBMS.
8. **Keep transactions short and close handles properly:** use `try-with-resources`, never hold connections across long external HTTP calls.
9. **Configure timeouts per layer:** acquisition, query, validation, and network timeouts are distinct.
10. **Manage retries safely:** backoff, deadlines, attempt caps, and idempotency for writes that may have committed.
11. **Design health/alerts cleanly:** liveness avoids restart storms; readiness distinguishes pool starvation from dependency outages.
12. **Test on real drivers, pools, and DBMSs:** isolated fault injection verifying recovery as well.

**Key Takeaway:** **Pool exhaustion** means the application cannot borrow an available `Connection` in time; **database unavailability** means the path to the data service or its ability to serve sessions/queries cannot meet requests. Both produce `getConnection()` errors and can occur simultaneously. Distinguishing them requires combining **JDBC failure phase, pool active/idle/pending, creation/validation failures, DBMS/proxy state, and SQL/transaction latency**. Only after verifying the true cause should you tune queries, fix leaks, resize pools, bound concurrency, or restore the database.
