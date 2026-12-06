# Diagnosing JDBC Resource Leaks Without Excessive Overhead

In the **Operational Monitoring** chapter, Java systems using JDBC must detect connections or database resources that are not released promptly. A `Connection` borrowed from a pool and never returned can stall incoming requests until they time out. An unconsumed large `ResultSet` or a long-lock-holding transaction can trigger similar symptoms. However, turning on per-SQL logging, capturing stack traces on every connection borrow, or hammering DB monitoring views for diagnosis can make the observability system slow the application down even further.

The goal is **collecting enough evidence to distinguish true leaks from legitimate slow operations while keeping observation overhead under control**. This lesson covers the lifecycle of `Connection`, `PreparedStatement`, `ResultSet`, and BLOB/CLOB streams; reading pool metrics; designing low-cardinality metric labels; sampling and rate-limiting logs; using pool leak detection selectively; cross-checking DB signals; and following a tiered diagnostic workflow instead of enabling heavy tools up front.

Examples use standard JDBC APIs (`DataSource`, `Connection`, `PreparedStatement`, `ResultSet`), with certain examples **explicitly marked as specific to HikariCP or PostgreSQL**. Diagnostic features offered by one pool or database should never be assumed standard across every driver.

## 1. What Is a “Resource Leak” in a JDBC Application?

Distinguish resources that have related yet distinct lifecycles:

| Resource | Acquired or created via | When to release | Symptom when held improperly |
| --- | --- | --- | --- |
| `Connection` | `DataSource.getConnection()` | End of the connection-owning unit of work; framework-managed in Spring transactions | Active connections climb, idle hits zero, requests wait |
| `PreparedStatement`/`Statement` | `connection.prepareStatement(...)` | After executing and reading statement-owned results | Cursors, statement handles, or driver/DB memory linger |
| `ResultSet` | `executeQuery()`, `getGeneratedKeys()` | After consuming rows, before closing statement | Holds cursors, buffers, sometimes keeps connections busy |
| `InputStream`/`Reader` from LOB | `rs.getBinaryStream(...)` or `getCharacterStream(...)` | Finish reading while `ResultSet` remains valid | Ties up DB session, I/O, memory, or fails on premature close |
| Transaction | `setAutoCommit(false)` or transaction manager | `commit`/`rollback` when business unit completes | Retains locks, snapshots, `idle in transaction` sessions |
| Pool/driver internals | Managed by pool or driver | Per pool/driver lifecycle policy | Excess physical connections, sockets, or off-heap memory |

A **true leak** is a code path that fails to release a resource it is responsible for closing. A **long hold** is a resource that eventually returns, yet stays leased longer than reasonable. Both can exhaust a pool, though the fixes differ: leaks require fixing ownership or cleanup paths, whereas long holds require shrinking transactions, tuning SQL, or consuming results sooner.

With pools, `Connection.close()` usually **returns the logical connection** to the pool rather than closing the underlying physical socket immediately. The pool keeps physical connections *idle* for reuse. Hence seeing many application sessions open on the DB **does not by itself prove a leak**.

### Standard Lifecycle and Common Failure Points

```text
Request / job
    |
    v
DataSource.getConnection()
    |  active +1 per pool accounting
    v
prepareStatement -> execute -> ResultSet.next/getXxx
    |                               |
    |                               +--> may fetch more batches over network
    |                               +--> may stream BLOB/CLOB bytes
    v
close ResultSet -> close Statement -> close Connection
                                            |
                                            v
                                     return to pool
                                     active -1
```

Closing the parent connection may invalidate child statements and result sets, yet **never skip closing children because of parent close**: explicit reverse-order `try-with-resources` clarifies ownership and frees cursors/streams earlier.

## 2. Do Not Confuse Pool Exhaustion Symptoms with a Confirmed Leak

Metrics commonly exposed by connection pools:

| Metric | Meaning | Follow-up question |
| --- | --- | --- |
| **Active / borrowed / in-use** | Connections currently leased to app code | Do they belong to active requests, long jobs, or unclosed paths? |
| **Idle / available** | Connections ready to be borrowed | Is idle low from momentary load or abnormal holds? |
| **Total** | Total connections managed by pool | Is it near configured max and DB session cap? |
| **Pending / awaiting** | Callers or threads waiting for a connection | How long are wait times? |
| **Acquisition duration** | Time to obtain a connection from pool | Delayed by pool queue, validation, or physical creation? |
| **Hold/usage duration** | Time from successful borrow to return | Which operations hold longest and why? |
| **Timeout/error count** | Failed borrows or JDBC errors | Do spikes track active/pending climbs? |

Not every pool uses identical metric names or definitions. A snapshot of `active=max, idle=0` under peak traffic can be completely normal. Conversely, **active failing to drop after requests/jobs finish and traffic returns near zero** strongly warrants investigation—though you must still check background tasks, streaming reads, and unfinished transactions.

### Three Illustrative Time-Series Patterns

```text
A. Rises then recovers (may be legitimate load)
active: 1 -> 5 -> 10 -> 6 -> 1
waiting:0 -> 0 ->  3 -> 0 -> 0

B. Rises without recovering after traffic stops (suspected leak)
active: 1 -> 3 -> 6 -> 9 -> 9 -> 9
waiting:0 -> 0 -> 1 -> 5 -> 0 -> 0

C. Held long yet eventually returned (suspected slow query/tx/stream)
active: 1 -> 10 -> 10 -> 10 -> 3 -> 1
hold p99: spikes sharply during the plateau
```

These numbers illustrate shape only, **not recommended alert thresholds**. Correlate against throughput, active requests, transaction age, and deployment timestamps. Note especially that `waiting=0` during quiet traffic **does not disprove** leaked connections still sitting unreturned.

## 3. Tiered Observation: Start with Cheap Signals

A low-overhead observability progression typically runs:

1. **Built-in aggregate pool metrics:** active, idle, pending, timeouts; sampled at moderate intervals rather than per data row.
2. **Operation-level JDBC metrics:** borrow/hold durations, query error counts, long transaction counts using fixed operation names.
3. **Sampled traces:** capture a fraction of requests or slow outliers; never create spans per `ResultSet.next()`.
4. **Conditional, rate-limited logs:** emit only on hold-threshold breaches, timeouts, or specific error classes.
5. **Time-bounded deep diagnostics:** borrow-site stack traces, thread dumps, DB stats, scoped SQL traces; turn back off or lower level once evidence is gathered.

The core insight is that **most healthy requests need zero stack traces or detailed log lines**.

| Mechanism | Typical overhead | How to minimize impact |
| --- | --- | --- |
| Reading pool active/idle/pending metrics | Low, though involves sync/collection | Poll periodically; never read inside row-processing loops |
| Categorized error counters | Low with stable labels | Never put SQL, IDs, or raw exception messages in labels |
| Borrow/hold duration histograms | Clock reads + sample recording | Use efficient metric libraries with sensible buckets |
| One log line per SQL statement | Heavy formatting, I/O, storage, shipping | Log only slow/failing calls with sampling and rate limits |
| Stack trace on every `getConnection()` | Object allocation, CPU, GC pressure | Enable pool leak detection only when needed or sample lightly |
| Continuous DB stat view polling | Extra DB load and query traffic | Bound frequency, filters, row limits, and execution time |
| Full tracing per statement/row | Heavy span volume and telemetry cost | Trace per request and SQL operation, never per row |

## 4. Fix Resource Lifecycles Before Increasing Monitoring Intensity

Instrumentation never fixes missing cleanup. In repositories that own their connections, keep the basic pattern unambiguous:

```java
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.ResultSet;
import java.sql.SQLException;
import java.util.Optional;
import javax.sql.DataSource;

public final class CustomerReader {
    private final DataSource dataSource;

    public CustomerReader(DataSource dataSource) {
        this.dataSource = dataSource;
    }

    public Optional<String> findEmail(long id) throws SQLException {
        String sql = "SELECT email FROM customer WHERE id = ?";

        try (Connection connection = dataSource.getConnection();
             PreparedStatement ps = connection.prepareStatement(sql)) {
            ps.setLong(1, id);

            try (ResultSet rs = ps.executeQuery()) {
                if (!rs.next()) {
                    return Optional.empty();
                }
                return Optional.ofNullable(rs.getString("email"));
            }
        }
    }
}
```

`ResultSet` closes first, followed by `PreparedStatement`, then `Connection`. Even if `executeQuery()`, `getString()`, or an early `return` throws, `try-with-resources` releases each resource. If `close()` itself fails alongside a primary error, Java preserves the cleanup failure as a *suppressed exception*.

**Never return an open `ResultSet` outside the scope that closes its `Connection`.** For small lists, map into DTOs while connected; for large streams, design explicit streaming lifecycles and monitor hold duration. `InputStream`s read from `ResultSet` must be consumed while the result set and parent JDBC resources remain valid.

### With Spring JDBC, Who Closes the Connection?

In Spring, `@Transactional`, `JdbcTemplate`, or a transaction manager may own the connection. In that case, a DAO **must not call `commit()`, `rollback()`, or `connection.close()`** on framework-managed connections. Prefer `JdbcTemplate`; when dropping down to plain JDBC, use `DataSourceUtils.getConnection(...)` / `DataSourceUtils.releaseConnection(...)` consistently. The DAO still closes statements and result sets it creates itself. Blindly calling `close()` “to fix leaks” can break transactions and introduce new bugs.

## 5. Measuring Connection Borrow and Hold Time Without Tracing Every SQL

Lightweight repository instrumentation often needs only **two checkpoints**:

- **Acquisition duration:** from before `dataSource.getConnection()` until the borrow succeeds.
- **Hold duration:** from successful borrow until the owning block returns the connection.

`System.nanoTime()` is suited for elapsed intervals. Use `System.currentTimeMillis()` when wall-clock timestamps are needed, never as the primary latency clock.

Example using a minimal metric interface so queries remain decoupled from specific telemetry libraries:

```java
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.ResultSet;
import java.sql.SQLException;
import java.util.Objects;
import javax.sql.DataSource;

public final class TimedLookup {
    public interface TimingMetrics {
        void recordAcquireNanos(String operation, long nanos);
        void recordHoldNanos(String operation, long nanos);
    }

    private final DataSource dataSource;
    private final TimingMetrics metrics;

    public TimedLookup(DataSource dataSource, TimingMetrics metrics) {
        this.dataSource = Objects.requireNonNull(dataSource);
        this.metrics = Objects.requireNonNull(metrics);
    }

    public long countCustomers() throws SQLException {
        long acquireStarted = System.nanoTime();
        Connection connection = dataSource.getConnection();
        long borrowedAt = System.nanoTime();

        try (connection) { // Java 9+: connection is effectively final.
            // Omit IDs/raw SQL from labels to keep series cardinality low.
            // Record inside try so connection still closes if callback throws.
            metrics.recordAcquireNanos(
                    "customer_count", borrowedAt - acquireStarted);
            try (PreparedStatement ps = connection.prepareStatement(
                    "SELECT COUNT(*) FROM customer");
                 ResultSet rs = ps.executeQuery()) {
                if (!rs.next()) {
                    throw new SQLException("COUNT(*) returned no rows");
                }
                return rs.getLong(1);
            }
        } finally {
            // Runs after try-with-resources calls connection.close().
            metrics.recordHoldNanos(
                    "customer_count", System.nanoTime() - borrowedAt);
        }
    }
}
```

`TimingMetrics` defines only an API; production wires it to the configured metrics registry. **Metric recorders must be fast, non-blocking, and exception-safe**, because observer failures must never lose JDBC results or mask a primary `SQLException`. Avoid emitting a log line per sample here; let the metrics backend aggregate counts and latency distributions.

This pattern measures **successful connection acquisitions**. When `getConnection()` throws on timeout, record elapsed time inside a dedicated `catch` branch around acquisition alongside a borrow-error counter. `hold duration` includes SQL processing, result iteration, and part of closing/returning the connection; it is **not** pure SQL execution time.

For multi-row operations, you may also measure `executeQuery()` and `ResultSet.next()/getXxx()` separately at **operation boundaries**, never per row without compelling justification. Never re-scan a `ResultSet` just to compute payload sizes for telemetry.

## 6. Metric Labels: Avoid High Cardinality and Sensitive Data

Metrics look cheap initially, yet explode in cost when label combinations grow unbounded. Each distinct label tuple can allocate a new time series in your telemetry store.

| Use low-cardinality labels | Never use as metric labels |
| --- | --- |
| `operation=customer_lookup` | Full SQL containing parameter values |
| `pool=main_rw` | Per-connection unique `connectionId` |
| `outcome=success/timeout/error` | `userId`, `tenantId`, email, account numbers |
| `error_category=connection/constraint/timeout/other` | Verbatim `SQLException.getMessage()` |
| `db_role=reader/writer` | JDBC URLs containing credentials |

With 10 endpoints each tagged by 10,000 tenant IDs, storage balloons far beyond endpoint-only series. Exact series counts also depend on other labels and backend mechanics; what matters is **bounding distinct values per label**.

When tying a specific request to an incident, put **trace/correlation IDs in access-controlled logs**, not metric labels. Logs may capture safe operation names, durations, and SQLStates while omitting raw parameterized SQL and `ResultSet` contents. When SQL text must be captured for investigation, prefer normalized fingerprints or scrubbed templates with strict retention limits.

### Observation Level Strategy

| Signal | Normal operation | When a leak is suspected |
| --- | --- | --- |
| Active/idle/pending | Periodic aggregate collection | Briefly increase sampling frequency |
| Acquisition/hold histograms | Always on if overhead fits | Inspect p95/p99 by operation name |
| SQL error counters | By stable error class | Cross-check SQLState/vendor codes without logging secrets |
| Warning logs | Important anomalies only | Enable rate-limited slow-operation logs |
| Checkout stack traces | Normally off or very low sampling | Temporarily enable pool leak detection with sensible threshold |
| DB session/wait inspection | Moderate periodic sampling | Conditional queries during active alerts |

**Note:** p95/p99 require representative sample sizes. At low traffic, a handful of slow calls makes percentiles jump wildly; pair percentiles with sample counts and request context.

## 7. Pool Leak Detection: Helpful, Not Final Proof

Standard JDBC `DataSource` defines no API to “enable leak detection”. One concrete implementation is HikariCP's `leakDetectionThreshold`, configured in milliseconds:

```java
import com.zaxxer.hikari.HikariConfig;

HikariConfig config = new HikariConfig();
config.setJdbcUrl(System.getenv("JDBC_URL"));
config.setUsername(System.getenv("DB_USER"));
config.setPassword(System.getenv("DB_PASSWORD"));

config.setMaximumPoolSize(10);
config.setConnectionTimeout(3_000);
config.setLeakDetectionThreshold(15_000); // Illustrative threshold: 15s.
```

This snippet depends on **`com.zaxxer:HikariCP`**. Values shown are illustrative only, not universal recommendations. HikariCP enforces minimum/validation rules and defaults depending on version—check documentation for your deployed version. When a borrowed connection exceeds the threshold, the pool logs a warning with the checkout stack trace; this **does not prove the connection will never return**, nor does it auto-reclaim leaks safely.

### Choosing Thresholds Without Creating Warning Storms

- Start from the **normal hold-duration distribution** of that workload, not an arbitrary tiny number.
- Legitimate long-running reports or streaming downloads will trigger false positives if a low global threshold is set. Consider isolating workloads or shrinking transaction boundaries.
- Enforce **rate-limited logs**, explicit diagnostic time windows, and bounded log sizes/retention.
- On every warning, verify **borrow timestamp, checkout site, active work, and actual return timestamp**. If the connection returns later, it was a long hold or transient stall rather than definitive permanent leakage.
- Conversely, zero warnings never proves zero leaks: the threshold may be too high, detection disabled, logs filtered, or the leaky path unexercised.

HikariCP also exposes instantaneous metrics via `HikariPoolMXBean`:

```java
import com.zaxxer.hikari.HikariDataSource;
import com.zaxxer.hikari.HikariPoolMXBean;

public static void inspectPool(HikariDataSource pool) {
    HikariPoolMXBean state = pool.getHikariPoolMXBean();
    if (state == null) {
        return;
    }

    System.out.printf("active=%d idle=%d total=%d waiting=%d%n",
            state.getActiveConnections(),
            state.getIdleConnections(),
            state.getTotalConnections(),
            state.getThreadsAwaitingConnection());
}
```

Sequential getter calls **do not provide an atomic snapshot**: pool state can shift between reads. This is a **HikariCP-specific** API—never cast an arbitrary `DataSource` to `HikariDataSource`. In production, use periodic JMX/metrics integration rather than calling `inspectPool` per request.

## 8. Cross-Checking the DB: Query Sparingly and Ask the Right Questions

Pool gauges tell you connections are leased, not **whether the database is waiting on locks, executing SQL, or sitting on an open transaction**. DBMS views provide that side when pool signals justify looking.

PostgreSQL example checking **session counts by state** without reading every running SQL statement:

```sql
-- PostgreSQL: aggregate query for authorized monitoring tools.
SELECT state,
       wait_event_type,
       COUNT(*) AS session_count
FROM pg_stat_activity
WHERE datname = current_database()
  AND backend_type = 'client backend'
GROUP BY state, wait_event_type
ORDER BY session_count DESC;
```

`pg_stat_activity` is PostgreSQL-specific; columns, cross-session visibility, and state semantics vary across versions and may require dedicated monitoring roles. A DB-side `state='idle'` does not mean the connection is idle in the app pool: application code may still be **holding the borrowed handle without issuing SQL**. Conversely, pool-idle connections keep DB sessions open for reuse.

If many sessions sit `idle in transaction`, hunt for unfinished transactions, network calls inside transactions, or slow stream consumers. If many sessions wait on locks, locate the blocking transaction before adjusting pool sizes.

**To avoid adding monitoring load:**

1. Use controlled monitoring tooling—never run DB diagnostic queries inside business request paths.
2. Select only needed filters, columns, and aggregations; avoid pulling full SQL text, lock lists, or stacks continuously into the app.
3. Use moderate polling cadence, increasing temporarily only during active incidents based on measured overhead and operational needs.
4. Never run `EXPLAIN ANALYZE` casually on production `UPDATE`/`DELETE` statements while hunting leaks: it executes real mutations.
5. Avoid running `pg_terminate_backend` or mass-closing connections just to “clear alerts” without verifying transaction impact; forced termination requires formal incident procedures.

You cannot map an exact JDBC connection handle to a DB session solely from active/idle counts; detailed correlation requires safe, pre-designed tagging mechanisms.

## 9. Common Causes Misdiagnosed as “Leaks”

### Large Queries, Batched Fetching, and Streaming

A `SELECT` returning millions of rows can stream incrementally via `ResultSet.next()`. While this limits peak heap when supported by the driver, it keeps the connection leased throughout iteration. `setFetchSize(...)` is strictly a **JDBC hint**—drivers are not guaranteed to fetch in exact chunks or avoid buffering full results.

Slow HTTP clients reading BLOBs streamed straight from `ResultSet.getBinaryStream()` also hold connections open long after SQL returned row one. To shorten borrow times, consider pagination, chunked processing, or spooling bounded outputs to intermediate storage—never buffer huge BLOBs into `byte[]` just to close the DB connection early.

### Long Transactions or Lock Waits

A transaction holds its connection until `commit`/`rollback`. While waiting for another transaction to release a lock, the pool still counts the connection as active. When queries stall on locks, adding pool connections increases contention and worsens DB load.

With Spring-managed transactions, connections typically stay leased until **the end of the `@Transactional` method**, not the end of a `JdbcTemplate.update()` call. Narrow transaction scopes where business rules allow; never manually `commit` or `close` Spring-owned connections.

### Large Batches and Non-DB CPU/I/O

Large `executeBatch()` runs tie up statements, transactions, and connections for long stretches. N+1 query loops also keep connections busy even when individual statements are fast. Elsewhere, code borrows a connection and then calls an external HTTP API or builds a PDF before needing SQL. Move non-DB work outside connection scope while preserving business atomicity and idempotency.

### Async Tasks or Cancellation Failures

A canceled, timed-out, or exception-throwing async task can skip cleanup if `try-with-resources`/`finally` is missing. Never pass an active transactional connection arbitrarily across threads and async callbacks. Establish a single **closing owner** at borrow time.

## 10. Runbook: From Lightweight Alerts to Time-Bounded Deep Diagnostics

A production-safe workflow never starts by turning on full debug logs:

| Level | Trigger | Cost-controlled action |
| --- | --- | --- |
| **0 – Normal** | Pool and DB healthy | Aggregate metrics, borrow/hold histograms, error counts |
| **1 – Suspected** | Sustained high active, rising pending/timeouts | Review baselines, request concurrency, hold p95/p99, transaction age |
| **2 – Isolated** | Bottleneck workload or window identified | Enable filtered, rate-limited slow trace/log sampling; check DB waits/locks |
| **3 – Deep diagnosis** | Hold origin still unknown | Temporarily enable pool leak detection/stack sampling and bounded thread dumps |
| **4 – Fix verified** | Lifecycle/query/transaction fixed | Regression tests, before/after metric comparison, revert extra diagnostic flags |

**Capture evidence at each level before escalating higher**: onset time, workload, traffic volume, pool settings, driver/DB versions, leased connection counts, wait times, and hold times. You rarely need telemetry from 100% of requests to answer those questions.

### Detailed Workflow

1. **Confirm the alert is real:** inspect time series, sample sizes, and baselines rather than reacting to one random snapshot.
2. **Separate borrow wait from long holds:** did acquisition climb or did hold climb? Is the pool creating physical connections or failing to reach the DB?
3. **Identify standout operations:** use fixed operation names without raw SQL or customer data.
4. **Separate SQL from non-SQL causes:** split `execute` from `ResultSet` read duration; inspect DB lock waits and query plans as needed.
5. **Audit cleanup paths:** check early returns, exceptions, timeouts, cancellations, partially read streams, nested transactions, and async workers.
6. **Escalate diagnostics temporarily:** set realistic thresholds, rate-limit logs/traces, and document exact rollback steps for debug flags.
7. **Fix at the source:** restore proper connection ownership, close statements/result sets, tighten transaction scopes, tune queries, or right-size capacity from measurements.
8. **Verify post-fix:** as traffic drops, active returns to baseline, waiting/timeouts drop, and zero transaction errors or CPU/GC/log spikes appear.

In severe incidents, prioritize data integrity and transaction correctness. Restarting the service frees held handles yet **never fixes the leaky code path**; the problem will return under load.

## 11. Testing Leak Detection Safely Without Impacting Production

Verify detection and cleanup in an **isolated test environment** using a small pool (e.g., 2 connections) and short timeouts:

1. **Happy path:** execute repository methods using `try-with-resources` repeatedly; once tasks finish, active must drop back to zero leased connections if no background jobs remain.
2. **`SQLException` path:** run intentionally invalid SQL in a test; verify statements and connections still close on thrown exceptions.
3. **Long hold path:** hold a connection for a short controlled duration and close in `finally`. Verify threshold warnings fire and active drops afterward.
4. **Simulated unclosed handle:** hold connections long enough to observe pending/acquisition timeouts, then **always close them in `finally`**. Never let tests leave real leaks behind after finishing.
5. **DB lock path:** have two transactions update the same row to simulate lock waits; set timeouts and roll back so CI never hangs indefinitely.
6. **LOB/stream path:** read a large payload slowly, measure hold time and peak heap, and distinguish valid long holds from unclosed streams.
7. **Measure observation overhead:** run the same load test first with baseline metrics, then with bounded leak detection; compare p95/p99 latency, CPU, GC, log lines/s, and telemetry volume.

### Example Intentionally Holding a Connection While Cleaning Up in Test

```java
import java.sql.Connection;
import java.sql.SQLException;
import javax.sql.DataSource;

public static void simulateLongHold(DataSource dataSource)
        throws SQLException, InterruptedException {
    try (Connection connection = dataSource.getConnection()) {
        // Isolated test only; never sleep with a Connection in production.
        Thread.sleep(1_500);
    } // Connection returns to pool even on InterruptedException.
}
```

If the warning threshold exceeds 1.5 seconds, this test will **not** fire a leak warning—align test hold times and thresholds properly rather than assuming leak detection failed. Use `CountDownLatch` and timeouts for concurrent tests; avoid flaky `Thread.sleep(...)` synchronization in CI.

**Never run intentional leak experiments in production**: even a few held connections can trigger timeouts for real users. Never capture heap or thread dumps on every request; those tools carry significant overhead and require dedicated operational procedures.

## 12. Misdiagnoses and How to Fix Them

| Hasty conclusion | Why it is wrong | Better verification |
| --- | --- | --- |
| “Active equals max means leak” | Pool may be serving valid traffic | Check load, pending, hold duration, and recovery |
| “DB has 50 sessions so 50 connections leaked” | Pool holds idle physical sessions | Compare pool state against DB sessions and pool config |
| “Leak warning proves close() was never called” | Threshold only detects long holds | Check whether the connection returns after warning |
| “Zero warnings means zero leaks” | Detection may be off or threshold too high | Check active after load drops and test error paths |
| “Slow `rs.next()` is Java CPU” | Driver may fetch rows over the network during `next()` | Separate SQL, fetch, network, and CPU with evidence |
| “Growing pool size fixes leaks” | Only delays exhaustion or overloads DB | Fix ownership, queries, and transactions first |
| “Log every SQL to find bugs” | Adds I/O, leaks data, creates noise | Rate-limited error/slow logs, sampled metrics/traces |
| “Closing Connection at end of every DAO is always right” | Spring may own the transaction | Use `JdbcTemplate` or `DataSourceUtils.releaseConnection` |
| “Faster DB polling catches more leaks” | Polling itself loads the DB | Raise temporarily with bounds, filters, and aggregation |
| “Tenant ID labels make debugging easier” | Causes cardinality explosion | Use fixed operation/pool labels; lookup correlation IDs in secure logs |

## 13. Practice Exercise: Planning Cost-Bounded Monitoring

Suppose a JDBC service runs three workloads: `customer_lookup` (short), `daily_report` (many rows), and `attachment_download` (BLOB streaming). The pool exposes active/idle/pending metrics alongside app logs and dashboards.

1. **Inventory resources:** for each workload, who calls `getConnection()`, who closes it, and do any `ResultSet`/LOB streams outlive the query method?
2. **Build baselines:** collect active/idle/pending and acquisition/hold histograms under the three fixed operation names without tenant/user IDs.
3. **Respect workload differences:** `customer_lookup` should hold connections briefly, while `daily_report` and `attachment_download` hold longer for fetching/streaming. Never enforce one arbitrary “leak” threshold across all three.
4. **Add conditional logging:** log only when hold exceeds researched thresholds or on timeout; rate-limit logs/s and omit SQL parameters, credentials, and customer data.
5. **Test error cleanup:** intentionally throw `SQLException` mid-processing and verify active returns to baseline once tasks end.
6. **Measure overhead:** compare CPU, GC, latency, and telemetry volume before/after enabling metrics, trace sampling, or leak detection; scale back frequency or scope if overhead is significant.
7. **Cross-check DB selectively:** inspect transaction age and lock waits during pending spikes rather than polling DB views continuously inside requests.
8. **Audit Spring ownership if used:** ensure DAOs using `JdbcTemplate`/`DataSourceUtils` never `close()` framework-managed connections.
9. **Write a runbook:** document entry criteria for each diagnostic level, owners, evidence storage, how to disable deep diagnostics, and resolution criteria.

**Self-Check Questions:**

- Why might a leak-detection warning indicate a long hold rather than an unclosed connection?
- Must DB physical connection counts always equal pool active connections?
- Why is reading `System.nanoTime()` at borrow and return far cheaper than capturing a stack trace on every borrow?
- When might `ResultSet.next()` be waiting on DB/network rather than Java CPU?
- Why does putting `tenantId` in metric labels overload monitoring systems?
- Under Spring `@Transactional`, why can “fixing a leak” by calling `connection.close()` cause severe errors?
- On pool timeouts, what evidence is needed before deciding to increase pool size?
- Why must tests also measure the overhead of observability tooling itself?

**Key Takeaway:** To diagnose JDBC leaks effectively, **start with clean resource lifecycles and cheap aggregate metrics**, separate **true leaks** from **long-held connections**, and escalate observation depth only when justified by evidence. Measure acquisition/hold durations, watch active/idle/pending, keep label cardinality low, sample and rate-limit logs, and enable stack-based leak detection or deep DB queries strictly with **clear time bounds and scope**. Never let root-cause hunting burn more CPU, heap, I/O, DB load, or expose more sensitive data than the incident itself.
