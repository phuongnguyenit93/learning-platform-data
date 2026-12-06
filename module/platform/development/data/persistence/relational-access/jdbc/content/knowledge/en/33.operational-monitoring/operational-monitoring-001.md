# Monitoring Active Connections, Idle Connections, and Pool Wait Queues in JDBC

## Learning Objectives

A **JDBC** application can use a `DataSource` to obtain a `Connection`, execute parameterized SQL with `PreparedStatement`, read a `ResultSet`, write CRUD data, and manage transactions. In production environments, connections are typically supplied by a **connection pool** rather than creating a new physical connection for every request. A pool enables connection reuse, but it is also a **finite resource**: when all connections are borrowed, new requests may have to queue, time out, or fail.

Therefore, pool monitoring cannot stop at the question “is the database still alive?”. A service may still be able to reach the DBMS while most requests wait too long on `getConnection()`. Conversely, a pool with many idle connections does not necessarily indicate a problem if it is intentionally configured to keep connections in reserve for peak traffic.

This lesson in the **Operational Monitoring** chapter focuses on four metrics:

- **Active / borrowed / in-use:** connections currently borrowed by the application.
- **Idle / available:** connections already present in the pool and ready to be borrowed.
- **Total:** total number of connections managed by the pool at the time of observation.
- **Pending / awaiting:** number of requests waiting to be granted a connection from the pool.

You will learn how to read them accurately in a JDBC context, build meaningful charts and alerts, distinguish pool exhaustion caused by slow queries from connection leaks, estimate capacity across instances, and validate under realistic load rather than relying on a single snapshot.

After this lesson, you will be able to:

1. Interpret `active`, `idle`, `total`, `pending`, and the pool's maximum limit without confusing them with the number of running SQL queries.
2. Measure **connection acquisition wait time** and **connection hold time** alongside connection counts.
3. Collect metrics through pool-specific APIs, JMX, or metrics libraries, while understanding that the JDBC `DataSource` interface does not provide these measurements itself.
4. Classify symptoms of saturation, slow queries, long transactions, failures when opening new connections, and connection leaks.
5. Design dashboards, alert thresholds, and runbooks for operating with a bounded number of connections.
6. Estimate fleet-wide connection budgets and verify configuration using ramp-up, burst, and network-failure test scenarios.

## 1. How Does a Connection Pool Work?

In standard JDBC, `javax.sql.DataSource` describes how an application **requests a connection**; the interface itself does not mandate pooling or metrics mechanisms. A pool is an additional implementation layer, which may be provided by an application server, a framework, or a library such as **HikariCP**.

A typical borrow/return lifecycle looks like this:

```mermaid
flowchart TD
    A["JDBC request / job"] --> B["dataSource.getConnection()"]
    B --> C{"Does the pool have an available connection?"}
    C -->|Yes| D["Borrow logical Connection"]
    C -->|"No; capacity to create remains"| E["Create/validate physical Connection"]
    C -->|"No; limit reached"| F["Wait in pool"]
    E --> D
    F -->|"A connection is returned"| D
    F -->|"Acquisition timeout expired"| G["Throw Connection acquisition error"]
    D --> H["PreparedStatement / ResultSet / transaction"]
    H --> I["Connection.close()"]
    I --> J["Pool resets/validates and returns to idle or discards"]
```

When using a pool, calling `Connection.close()` on the logical object normally **returns the connection to the pool**, rather than necessarily closing the physical socket. Whether the pool retains the connection, validates its health, resets the session, or discards a broken connection depends on the implementation.

A single physical connection can sequentially serve many requests; during each borrow, the application may execute multiple statements or a transaction containing multiple DML operations.

### 1.1. Difference Between One Borrow and One Query

For example, a service executes:

```java
try (Connection connection = dataSource.getConnection()) {
    loadAccount(connection, accountId);
    loadSettings(connection, accountId);
    updateLastSeen(connection, accountId);
}
```

The three calls are hypothetical application methods; the example only illustrates connection ownership. One `getConnection()` call may span **three SQL statements**. While the service is processing results or performing CPU work between statements, the connection remains **active** even though the DBMS is not executing a query at that exact moment.

Therefore:

> **Active connections ≠ concurrent SQL queries ≠ active database sessions.**

Active counts belong to the **application-side pool**. The DBMS may report sessions as idle-in-transaction, waiting on locks, or executing a SQL statement; those are different perspectives.

## 2. Definitions of the Four Core Metrics

| Metric | Meaning in a pool | Correct interpretation |
| --- | --- | --- |
| `active` | Connections leased to callers and not yet returned | Includes Java processing time while the connection remains open, not just SQL execution time |
| `idle` | Physical connections held by the pool and ready to be borrowed | Does not mean the database has no work; applies only to that pool |
| `total` | Total number of connections currently managed by the pool | Usually approximately `active + idle` at the same observation time |
| `pending` | Requests waiting for the pool to grant a connection | Typically reflects the pool's queue/waiters, not every waiting request in the application |
| `max` | Configured upper limit of the pool | A configuration ceiling, not the true capacity of the DBMS |
| `minIdle` or equivalent minimum | Number of idle connections the pool tries to maintain if supported | Not a guarantee that this exact number exists at every instant |

**Important note:** metric names, update timing, and exact semantics vary by pool. Some pools report `waiting threads` instead of `pending requests`; with Java 21 virtual threads, the name “threads” still just means **waiting callers**, not how many platform threads are blocked.

### 2.1. Relationship Between Active, Idle, and Total

At an ideal instant, within the **same pool**:

\[
C_{\mathrm{total}} \approx C_{\mathrm{active}} + C_{\mathrm{idle}}
\]

and:

\[
0 \le C_{\mathrm{active}}, C_{\mathrm{idle}};\qquad
C_{\mathrm{total}} \le C_{\mathrm{max}}
\]

The **approximately** sign is intentional: the pool may be creating, validating, or retiring connections, or updating counters non-atomically. If code calls four getters sequentially, each value may also be read at **slightly different instants**. Do not write an alert claiming “pool bug” just because a single sample differs by 1 connection.

These metrics belong to **one instance of one pool**. If there are 6 replicas, each configured with a maximum of 12 connections, you must not look at one instance's chart and conclude the entire fleet uses at most 12.

### 2.2. Pending Is Not the Length of Every Queue

Suppose an application has a semaphore limiting 30 tasks before they are allowed to call `getConnection()`. Meanwhile, HTTP ingress has another 500 requests waiting on the semaphore. The pool might report only `pending=5`, because **the other 495 requests have not entered the pool's wait queue yet**.

Similarly, an asynchronous job queue or message consumer may hold thousands of jobs while no task is currently calling `getConnection()`. You must monitor **queues at each layer**, rather than using a single `pending` gauge to represent all backlog.

## 3. How to Read Common Pool States

Suppose a pool has `maximumPoolSize = 12`. The following numbers are **illustrative examples only**:

| Active | Idle | Total | Pending | Initial interpretation |
| ---: | ---: | ---: | ---: | --- |
| 2 | 10 | 12 | 0 | Many connections available; no signs of pool waiting |
| 10 | 2 | 12 | 0 | Pool is busy but still has small headroom |
| 12 | 0 | 12 | 35 | Pool is saturated; many callers are waiting for connections |
| 12 | 0 | 12 | 0 | Pool is full but no wait queue observed yet; could be normal peak load |
| 5 | 0 | 5 | 12 | Pool may be trying to create more connections, creation is slow/failing, or another limit applies |
| 0 | 0 | 0 | 20 | Check whether the pool is uninitialized, the database is unreachable, or the pool has shut down |
| 1 | 11 | 12 | 0 | Possible excess capacity, or intentionally keeping connections ready for bursts |

**Never diagnose from a single row.** You must observe trends over time, acquire latency, connection timeouts, SQL latency, transaction duration, DBMS health, and request load.

### 3.1. Situation: active = max, idle = 0, pending increasing

This is a strong signal that **connection borrow demand exceeds immediate supply**. However, root causes can differ:

- Slow SQL or lock waits cause each request to hold its connection for a long time.
- Transactions span non-DB work, such as external HTTP calls.
- Streaming `ResultSet` or LOBs are read slowly by the consumer.
- `Connection` is not closed on error paths (*leak*).
- Too many concurrent jobs/batches or retries create a traffic spike.
- The pool is sized too small for demand while the DBMS still has sufficient capacity.

Do not immediately increase `maxPoolSize`. If 12 connections are stuck on locks, raising it to 24 can worsen database contention. You need to know **why connections are being held**.

### 3.2. Situation: high idle, pending equals 0

Normally the pool still has capacity for new requests. However, do not automatically conclude the pool should be shrunk: some systems intentionally keep warm connections for low latency when bursts arrive.

If idle remains **consistently** high across all replicas for many hours, the DBMS is near its session limit, and there are no significant bursts, you may consider lowering minimum idle or pool max after benchmarking. Understand the pool's own scaling and lifetime mechanics, because a high `max` does not necessarily mean that many physical connections are always open.

### 3.3. Pending increases while active has not reached max

This situation should not be ignored. Several possibilities exist:

- The pool is **creating/validating physical connections** and has not handed them out yet.
- The DBMS is rejecting new connections, or DNS/TLS/login is slow or experiencing network errors.
- The pool is closing/replacing a batch of expired connections.
- Metrics were sampled at mismatched timestamps.
- The pool configuration/implementation has secondary limits or custom allocation policies.

Check **connection creation rate**, login/handshake errors, and safely filtered pool logs, rather than just tweaking limits.

## 4. Don't Monitor Only Gauges: Measure Timing and Errors

The four counters are snapshots of resource counts. To understand user impact, you also need latency distributions and error counters.

| Metric group | Typical units | Questions answered |
| --- | --- | --- |
| Active/idle/total/pending | Connections or requests | Current pool load and capacity |
| **Connection acquire duration** | ms or seconds, p50/p95/p99 | How long do callers wait from requesting to receiving a connection? |
| **Connection usage/hold duration** | ms or seconds, p50/p95/p99 | How long do callers hold a connection before returning it? |
| Connection creation duration | ms or seconds | Is opening a new physical session slow? |
| Connection acquisition timeouts | Count/s, total | How many callers failed to acquire a connection within the limit? |
| Connection validation failures | Count/s | Are validated connections found broken/evicted? |
| Query execute latency | ms or seconds | Is SQL execution slow? |
| Transaction duration | ms or seconds | Are transactions held open too long? |
| DB sessions/CPU/I/O/locks | DBMS-specific | Is the bottleneck in the database or the application? |
| Request rate/error rate/latency | RPS, %, ms | Are users actually experiencing impact? |

### 4.1. Acquire Duration Differs from Connection Creation Duration

`DataSource.getConnection()` may have to **wait for an existing connection to be returned**, or the pool may decide to **open a new physical connection**. Both cause the caller to wait. Therefore:

\[
T_{\mathrm{acquire}}
=
\text{time Connection is granted}
-
\text{time getConnection() is called}
\]

This interval is not always authentication time. If acquire p95 rises while the DBMS reports fast connection logins, the cause may be pool exhaustion due to long hold times.

### 4.2. Connection Hold Duration Differs from Query Duration

\[
T_{\mathrm{hold}}
=
\text{time Connection is returned}
-
\text{time borrow succeeded}
\]

Example:

```text
GET Connection:                  waited 450 ms
SQL SELECT:                      executed 25 ms
Data mapping:                    10 ms
External API call (holding conn): 1,200 ms
Connection.close():              returned to pool

Acquire latency = 450 ms
Connection hold  ≈ 1,235 ms, plus close overhead if measured after close
SQL duration     = 25 ms
```

If you only have a SQL duration chart, you might misread that the database is fast so there is no reason for the pool to be exhausted. In reality, the connection is being held by **1.2 seconds of external I/O**.

**Request latency** also includes other parts, such as admission wait, CPU processing, and HTTP serialization. Do not add individual p95 values together and treat the sum as the end-to-end request p95: percentiles of distributions do not add linearly like that.

## 5. Collecting Metrics: Standard DataSource vs. Specific Pools

`javax.sql.DataSource` specifies the connection-acquisition interface. **It has no standard methods** such as `getActiveConnections()` or `getPendingQueueLength()`. Consequently, collection depends on the connection pool implementation your application actually uses.

Common sources:

1. **Pool-specific metrics API:** some pools expose beans/counters for active, idle, total, pending, wait, and usage.
2. **JMX:** some pools register MBeans; the monitoring system can scrape/export the bean's measurements.
3. **Micrometer/OpenTelemetry or built-in collector:** hooks into pool metrics and pushes/exposes them to the monitoring backend.
4. **Application-layer instrumentation:** measures `getConnection()` wait and hold time using a monotonic clock; does not replace internal pool gauges.
5. **DBMS monitoring:** observes sessions, locks, CPU, and slow SQL to explain why the pool is occupied.

**Designate a single owner responsible for measuring and exporting pool metrics** to avoid double counting when the same pool is recorded by both JMX and a metrics library under different names.

### 5.1. HikariCP Example: Reading active/idle/total/pending

**HikariCP** is a connection pool library outside standard JDBC. In an application that **already configures a `HikariDataSource`** and has HikariCP on its dependencies, you can read `HikariPoolMXBean`:

```java
import com.zaxxer.hikari.HikariDataSource;
import com.zaxxer.hikari.HikariPoolMXBean;
import java.util.Objects;

public final class HikariPoolSnapshotReader {
    public record Snapshot(
        int active, int idle, int total, int pending
    ) {}

    private final HikariDataSource dataSource;

    public HikariPoolSnapshotReader(HikariDataSource dataSource) {
        this.dataSource = Objects.requireNonNull(dataSource);
    }

    public Snapshot read() {
        HikariPoolMXBean pool = dataSource.getHikariPoolMXBean();
        if (pool == null) {
            throw new IllegalStateException(
                "Pool is not initialized or MXBean is unavailable"
            );
        }

        return new Snapshot(
            pool.getActiveConnections(),
            pool.getIdleConnections(),
            pool.getTotalConnections(),
            pool.getThreadsAwaitingConnection()
        );
    }
}
```

This example only **reads metrics**; it does not use passwords or mutate pool configuration. `getThreadsAwaitingConnection()` is HikariCP's representation of **waiting callers**, not a request to spawn additional platform threads.

Notes:

- Values are an **instantaneous snapshot**, not guaranteed to capture all four numbers atomically; the pool can change between getter calls.
- `getHikariPoolMXBean()` may not be available before the pool is initialized.
- This snippet is **HikariCP-specific**. Application server `DataSource`s or other pools do not necessarily expose this class/bean.
- If using a JMX exporter, MBean registration or metric reporters may require separate configuration. Do not assume every HikariCP instance is automatically exposed on a monitoring endpoint.
- Do not invoke pool control APIs when the goal is strictly metric collection.
- Do not use these getters to make transaction-critical decisions, as values may change immediately after reading.

### 5.2. Plain JDBC Example: Measuring Borrow Wait and Hold Time

Even when using a pool without a convenient metrics API, an application can measure the **connection borrow path** at the repository layer. The following example accepts a `DataSource` and a recorder through an application-defined interface:

```java
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.ResultSet;
import java.sql.SQLException;
import java.util.Objects;
import javax.sql.DataSource;

public final class MeasuredOrderRepository {
    public interface Timings {
        void acquisitionNanos(long duration);
        void holdNanos(long duration);
        void acquisitionFailed();
    }

    private final DataSource dataSource;
    private final Timings timings;

    public MeasuredOrderRepository(DataSource dataSource, Timings timings) {
        this.dataSource = Objects.requireNonNull(dataSource);
        this.timings = Objects.requireNonNull(timings);
    }

    public String findStatus(long orderId) throws SQLException {
        long requestedAt = System.nanoTime();
        final Connection connection;

        try {
            connection = dataSource.getConnection();
        } catch (SQLException error) {
            timings.acquisitionFailed();
            throw error;
        }

        long borrowedAt = System.nanoTime();
        timings.acquisitionNanos(borrowedAt - requestedAt);

        try (connection) {
            String sql = "SELECT status FROM orders WHERE id = ?";

            try (PreparedStatement ps = connection.prepareStatement(sql)) {
                ps.setLong(1, orderId);

                try (ResultSet rs = ps.executeQuery()) {
                    return rs.next() ? rs.getString("status") : null;
                }
            }
        } finally {
            // finally runs after try-with-resources, including Connection.close().
            timings.holdNanos(System.nanoTime() - borrowedAt);
        }
    }
}
```

This example requires **Java 9+** for the `try (connection)` syntax. `Timings` must be wired by the application to an appropriate metric recorder, typically a histogram for durations and a counter for errors. **Do not log every borrow directly** under high load, as high-volume logging can create a new bottleneck and leak data.

Limitations of this measurement pattern:

- `acquisitionNanos` includes both pool wait and connection creation/validation time if the pool performs them inside `getConnection()`.
- `holdNanos` measures until **after `close()`**, including cleanup overhead; it does not pinpoint which statement was slow.
- Other code paths in the application may borrow connections without going through this repository. Full visibility requires adequate instrumentation coverage.
- When `getConnection()` throws, there is no hold duration because no connection was successfully borrowed.
- Do not treat `acquisitionFailed()` counts as a replacement for pool-specific timeout counters: failures can stem from authentication, network, or configuration.

### 5.3. Never Put Sensitive Data in Metric Labels

Metric labels should have a **bounded set of values**: pool name, read/write role, service, environment, or instance. Avoid using:

- Customer ID, very high-cardinality tenant ID, order ID, or request ID.
- Full JDBC URLs if they contain credentials or sensitive infrastructure details.
- SQL statements containing actual parameters, passwords, tokens, or user emails.
- Free-form stack traces/SQL error messages as metric labels.

Traces may retain an appropriate correlation ID for investigating a specific request, but metric labels must remain bounded in cardinality. SQL logging and JDBC tracing must strip sensitive parameters before emitting telemetry.

## 6. Minimum Dashboard for Operating a Pool

A useful dashboard should display metrics **over time** and **per pool/instance**, not just a single aggregate number at the moment the page is opened.

Suggested layout:

| Area | Panels | How to read |
| --- | --- | --- |
| **Capacity** | Active, idle, total, maximum | Does the pool have headroom or frequently hit the ceiling? |
| **Waiting** | Pending, connection acquisition wait p95/p99 | Are queues building up and impacting requests? |
| **Failures** | Acquire timeout/error rate, auth and DB network errors | Are callers failing to receive connections? |
| **Usage** | Hold time p50/p95/p99, transaction duration | Are connections held long due to SQL or non-DB code? |
| **Workload** | Requests/s, in-flight jobs, batch/export count | Does traffic growth correlate with pending? |
| **Database** | DB sessions, CPU/I/O, lock wait, long-running queries | Is a DBMS bottleneck constraining the pool? |
| **Fleet** | Replica count and sum of pool max/total | Is the whole fleet exceeding the connection budget? |

### 6.1. Prometheus/Micrometer: Example Metric Naming

With an appropriate HikariCP and Micrometer setup, metrics may be exported under conventions such as:

```text
hikaricp_connections_active
hikaricp_connections_idle
hikaricp_connections_pending
hikaricp_connections
hikaricp_connections_max
```

**These are common names, not a standard JDBC API or guaranteed across every exporter/version.** Verify the actual metric names, units, and labels exposed by your running endpoint. Some reporters use different names or aggregate/rename labels.

Example PromQL queries **only when the exported metrics actually carry those matching names**:

```promql
# Inspect each series per pool/instance.
hikaricp_connections_active

# Number of waiting callers, observed alongside active and max.
hikaricp_connections_pending

# When needing a sum across instances while keeping pool names separate.
sum by (pool) (hikaricp_connections_active)
```

The last line only makes sense if the exporter actually includes a `pool` label and you want to sum replicas belonging to the same pool group. To diagnose a skewed instance, you must **keep the instance/pod label**. Never divide the sum of active connections across multiple instances by the `max` of **one instance** and call it fleet-wide utilization.

### 6.2. Choosing Sampling Cadence and Viewing Windows

- Active/idle/pending gauges are **point-in-time states**. Sampling too infrequently can miss short bursts.
- Acquire/hold time histograms reveal tail latency that gauges cannot show.
- Alerts need a long enough evaluation window to avoid noise from normal brief spikes.
- When analyzing an incident, compare **the exact same time window** across request rate, pending, pool usage, and DBMS locks.
- If metrics come from multiple clock sources, account for clock skew and scrape intervals.

A single data point of `active=12` for one second does not by itself prove the pool is overloaded. A sustained trend of `active=12, idle=0, pending>0` paired with rising acquire p99 and timeouts is an actionable signal.

## 7. Alert Design: Detect Impact, Not Just Threshold Crossings

A good alert answers:

1. Who is impacted?
2. Has the condition persisted long enough to warrant intervention?
3. Which metrics and components should operations inspect first?
4. Is there a safe load-shedding or mitigation path?

### 7.1. Illustrative Alert Rule Guidelines

| Illustrative condition | Meaning to evaluate | Response level |
| --- | --- | --- |
| Active/max above 90% continuously **and** pending increasing | Pool is nearing saturation and callers are waiting | Early warning; investigate load/hold time |
| Sustained positive pending **and** acquire p95 exceeds SLO | Users are beginning to experience pool-induced latency | Impacting alert |
| Acquisition timeout rate above baseline | Some requests fail to obtain connections | High priority if affecting critical requests |
| Sudden spike in hold p99 | A subset of requests/transactions is holding connections long | Look for slow SQL, locks, or external I/O |
| Low total despite high active/pending | Pool cannot open new connections | Check DB session budget, TLS, auth, network |
| Sustained very high idle across all replicas | Potential excess physical connections | Optimization opportunity; usually not an urgent page |

**90%, p95, and duration windows are illustrative guidelines only**, not universal defaults suited to every system. Choose thresholds based on SLOs, normal bursts, pool maximums, peak-hour traffic, and business criticality.

An alert solely on `active/max > 0.9` can produce false positives when 10 short tasks concurrently borrow 10 connections without anyone waiting. Conversely, a pool at `active=5/max=20` where every new request is blocked by connection-creation or environment errors still requires action.

### 7.2. Spike Error Alerts Must Consider the Denominator

If an instance sees 2 acquire timeouts in 5 minutes out of 10 total requests, the impact rate is vastly different from 2 timeouts out of one million requests. Combine:

- Absolute error count.
- Error rate over total connection requests.
- Request/error rate of critical APIs.
- Number of affected replicas.
- Metric collection delay.

Define alerts with explicit units. Do not compare a metric in **milliseconds** against a threshold meant for **seconds**, or query arbitrary histogram buckets without verifying how the exporter defines units.

## 8. Runbook: Analyzing When a Pool Starts Queuing

When the dashboard shows pending rising, follow an investigation order from **user impact** to **root cause**.

```mermaid
flowchart TD
    A["Acquire p95/timeouts increasing"] --> B{"Active near max?"}
    B -->|Yes| C["Check hold duration"]
    B -->|No| D["Check connection creation/validation"]
    C --> E{"Slow SQL / DB locks?"}
    E -->|Yes| F["Investigate query plan, indexes, locks, transactions"]
    E -->|No| G["Look for external work, long streaming, or leak"]
    D --> H["Check DB connection limit, network, auth, TLS"]
    F --> I["Shed/limit load + fix root cause"]
    G --> I
    H --> I
    I --> J["Verify pending, latency, and timeouts recover"]
```

### Step 1 — Confirm Impact and Scope

- Did the request rate increase?
- Is only one pool, one instance, or all replicas affected?
- Are read or write APIs impacted? Which batch job, export, or HTTP endpoint increased load?
- Are acquisition timeouts occurring? Are requests aggressively retrying?
- Does the DBMS report lock waits, high CPU, I/O saturation, or session limits?

If one replica shows active near max and high pending while other replicas look normal, prioritize checking **local errors, a connection leak, or skewed load balancing**. If the whole fleet rises together, inspect traffic and DBMS capacity.

### Step 2 — Distinguish Undersized Pool from Long-Held Connections

Compare hold duration and SQL duration side by side:

| Observation | Priority hypothesis |
| --- | --- |
| Hold p99 rises together with SQL p99 and lock waits | Slow query/transaction or lock blocking |
| Hold p99 rises while SQL p99 stays flat | Code holds connection during non-DB work, slow ResultSet reads, or missed close |
| Active stays at max after traffic drops near 0 | Leak, hung task, or unclosed transaction/cursor |
| Active drops quickly when traffic drops; brief pending | Normal burst or pool max needs tuning within budget |
| Low total, rising pending, and connection creation errors | DBMS/network/auth/TLS or pool connection-provisioning issue |

**A connection leak is not the same as a long connection hold time.** A 20-minute export may be valid by design yet exhaust the pool; conversely, a code path that forgets `close()` can leave a borrowed connection unreturned forever. Pool leak detection tools generally rely on a **borrow duration threshold**, so you must inspect stack traces and business logic to confirm.

### Step 3 — Locate the Code Path Holding the Connection

Common mistakes:

- Returning a `ResultSet` or JDBC `InputStream` outside the repository and letting the consumer read it later.
- Calling an HTTP service or writing a network file **while holding a borrowed connection** without needing a transaction.
- Catching an exception and returning early without `try-with-resources`.
- Forgetting to close `ResultSet`, `PreparedStatement`, or `Connection` on a branch.
- Running overly large batches or transactions that hold locks/connections for too long.
- Calling `getConnection()` **a second time** while a task already holds a connection on a very small pool; this can self-deadlock the pool.
- Using the pool for overly frequent health checks while the database is degraded.

Do not fix a leak by raising `maximumPoolSize` indefinitely. That may merely delay when the pool runs dry.

### Step 4 — Inspect the DBMS Side

Pool metrics answer “is the connection borrowed in the JVM?”, whereas the DBMS shows whether the session is:

- Executing SQL or waiting on a lock?
- Idle with an open transaction?
- Constrained by CPU, memory, I/O, or max sessions?
- Waiting on another transaction holding a lock?
- Rejected due to connection count, account, or TLS?

System tables/views for inspecting sessions, blocking queries, and locks differ across PostgreSQL, MySQL, SQL Server, Oracle, and other DBMSs. **Do not treat one vendor's monitoring syntax as a universal JDBC standard.** Verify permissions and avoid logging sensitive SQL parameters.

### Step 5 — Mitigate Impact Before Optimizing

Depending on the situation, you can:

- Throttle or pause non-urgent batch/export jobs.
- Limit concurrent DB requests using admission control.
- Stop retry storms and enforce backoff.
- Handle a blocking transaction holding up many tasks under approved administrative procedures.
- Optimize SQL/indexes or shorten connection hold time.
- Adjust pool max **if DBMS capacity and connection budget allow**.
- Check rollouts, connection rotation, and instance state when authentication errors occur.

Never blindly recommend “kill all slow sessions” or “increase pool size” as a blanket response: it can abort critical work or escalate lock contention.

### Step 6 — Verify Recovery

After remediation, monitor:

- Pending returns to baseline.
- Acquire p95/p99 recovers.
- Acquisition timeout rate drops.
- Active/idle reflects normal traffic patterns again.
- Hold duration decreases or has a clear business explanation.
- DBMS CPU/locks/sessions return to safe ranges.
- API-layer error rate and request latency return to targets.

An alert clearing solely because someone increased the acquisition timeout is not necessarily recovery: users may simply be waiting longer.

## 9. Estimating Pool Limits Against the Fleet-Wide Budget

Pool size does not depend solely on one instance's demand. The DBMS has a system-wide connection limit shared across services, administrative tasks, and deployments.

Suppose:

- The DBMS allows at most `120` connections.
- `30` connections must be reserved for administration and failover.
- Other workloads have a budget of `18` connections.
- The JDBC service scales up to `4` replicas, each with **one pool**.

Average budget ceiling per replica:

\[
P_{\mathrm{max,instance}}
\le
\left\lfloor
\frac{C_{\mathrm{DB,max}} - C_{\mathrm{reserve}} -
      C_{\mathrm{other}}}{N_{\mathrm{replicas}}}
\right\rfloor
\]

\[
P_{\mathrm{max,instance}}
\le
\left\lfloor \frac{120 - 30 - 18}{4} \right\rfloor
= 18
\]

**18 is a ceiling from the budget example, not a default recommendation to “pick pool 18”.** The DBMS may hit CPU or lock limits well before hitting session limits. A smaller pool sometimes achieves comparable throughput with better tail latency.

Account accurately for replica count **at maximum scale**, separate read/write pools, background workers, migrations, and old-plus-new instances coexisting during rolling deployments. If the database sits behind a connection proxy/broker, still check both proxy and DBMS limits—do not infer server-side session counts solely from application socket counts.

### 9.1. Using Little's Law to Estimate Average Active Connections

For a workload near steady state:

\[
L \approx \lambda \times W
\]

Where:

- `L`: **average** number of borrowed connections.
- `λ`: number of **connection borrows** per second for the workload under consideration.
- `W`: average **connection hold time** (seconds).

For example, an instance has 125 borrows/second, each held for an average of 52 ms:

\[
L \approx 125 \times 0.052 = 6.5
\]

This suggests an average active demand of about **6.5 connections**. Do not conclude a pool size of 7 is definitely sufficient: bursts, p95/p99 hold time, long transactions, isolation, deadlocks, and DBMS bottlenecks still create higher peaks. The formula is **a starting point for forming hypotheses**, not an automatic pool-size calculator.

### 9.2. Utilization and Queuing

An intuitive measure:

\[
U_{\mathrm{pool}}(t)
=
\frac{C_{\mathrm{active}}(t)}{C_{\mathrm{max}}}
\]

If `U=1` in a sample, the pool is using all configured slots; to know the severity of overload, check `pending` and acquire latency as well. Conversely, `U=0.6` does not guarantee zero waiting if the pool is still creating connections or another limit applies.

**Do not apply an incorrect ratio-addition formula when aggregating:** to compute fleet utilization, sum active connections and **sum the exact total max of pools in the same group**, then divide. Avoid averaging per-instance ratios when instances have different pool maxes without proper weighting.

## 10. Long Transactions and ResultSet Streaming Can Keep the Pool Busy

JDBC transactions and streaming directly affect active connections.

### 10.1. Short-Scoped Transaction Ownership

A transaction pattern with explicit rollback:

```java
try (Connection c = dataSource.getConnection()) {
    c.setAutoCommit(false);
    try {
        updateInventory(c, productId, quantity);
        insertReservation(c, requestId, productId, quantity);
    } catch (SQLException | RuntimeException error) {
        try {
            c.rollback();
        } catch (SQLException rollbackError) {
            error.addSuppressed(rollbackError);
        }
        throw error;
    }

    // Do not treat SQLException on commit() as proof of rollback.
    c.commit();
}
```

The DML methods in the example are application-defined and must use the **same connection**. Do not assume a failed `commit()` definitely reverted changes: a network failure right at commit can leave an indeterminate outcome.

Throughout the scope above, the connection is **active** even when Java code is validating data between two statements. Therefore, minimizing **non-SQL** time inside a transaction usually benefits both pool availability and lock contention.

### 10.2. Streaming Holds the Connection Until Reading Finishes

Example:

```java
try (Connection c = dataSource.getConnection();
     PreparedStatement ps = c.prepareStatement(
         "SELECT id, payload FROM audit_log ORDER BY id",
         ResultSet.TYPE_FORWARD_ONLY,
         ResultSet.CONCUR_READ_ONLY)) {

    ps.setFetchSize(200);

    try (ResultSet rs = ps.executeQuery()) {
        while (rs.next()) {
            sendToSlowClient(rs.getLong(1), rs.getString(2));
        }
    }
}
```

`sendToSlowClient(...)` is an illustrative application-defined method. Even when `setFetchSize(200)` takes effect, if the client consumes slowly, **the connection remains borrowed** for the duration of the wait. With DBMSs that use server-side cursors/transactions for streaming, long-lived sessions or transactions can also result.

If the consumer is slow:

- Read a bounded page of data into an independent DTO, **close the connection, and then send the page**.
- Or spool results to a file/intermediate store before serving the client.
- Cap the number of concurrent large exports.
- If a long-lived snapshot/cursor is required, measure **hold time** and allocate a dedicated, properly budgeted pool.

A good backpressure design does not just bound a `Queue`; it also ensures the producer does not hold a connection while the queue stays full for too long.

## 11. Java 21 Virtual Threads Do Not Multiply Physical Connections

In Java 21, `Executors.newVirtualThreadPerTaskExecutor()` allows many tasks to wait on I/O with lower thread overhead. However, if the pool only has 10 connections, **10,000 virtual threads will not make the pool grant 10,000 connections**.

When load increases:

- Many virtual threads may wait on `getConnection()`.
- `pending` can climb very high without a corresponding jump in JVM CPU.
- Connection acquisition timeouts still occur.
- The DBMS still has session, CPU, and lock limits.

You must **bound in-flight DB tasks** or apply admission control at the request/job scheduler. A semaphore can limit tasks entering the DB section, but if the application spawns unbounded virtual threads **before the semaphore**, another queue is still growing. Bound both ingress and queued work.

### 11.1. Do Not Share a Connection Across Multiple Virtual Threads

Do not place a `Connection` in a singleton field or share a single connection to execute SQL concurrently across multiple virtual threads when the driver has no matching thread-safety contract. Each task should own a borrowed connection within a clear scope, or a service owning a transaction should use one connection sequentially for the business operation.

Active metrics reflect **borrowed connections**, not virtual thread counts. When analyzing an incident, inspect ingress concurrency, job queues, and the pool together.

## 12. Testing Metrics and Controlled Load Scenarios

A dashboard is only trustworthy when its numbers have been verified against deliberate test behavior on a **test database**, using the operational pool, driver, and configuration. Never use production to intentionally exhaust a pool.

### 12.1. Minimum Scenarios

| Scenario | How to simulate | Expected observation |
| --- | --- | --- |
| Unloaded pool | No DB requests after warm-up | Active near 0; idle/total match pool policy |
| One borrowed connection | Hold one `Connection` in test scope | Active increases by about 1 in the right pool |
| Return connection | Close the borrowed `Connection` | Active drops; idle may rise or pool retires connection |
| Exhaust small pool | Configure max 2; two tasks hold connections; third task requests one | Pending appears; acquisition wait increases or times out |
| Slow query | Use a controlled test query/fixture | Hold time increases alongside SQL duration |
| Slow consumer after SELECT | Read data then wait on sink while holding connection | Active stays up; hold rises even though SQL finished |
| Error before close | Throw an exception mid-ResultSet mapping | `try-with-resources` still returns the connection |
| Unclosed connection (negative test) | Simulate bug in an isolated test | Leak detector/active fails to drop as expected |
| DB rejects connection creation | Block new creations in controlled test infrastructure | Low total, rising pending/errors, creation failures |
| Multi-replica scale-up | Run workload across multiple instances | Sum of pool max/total does not exceed budget |
| Short burst | Spike requests briefly | Pending may rise briefly then recover |
| Request cancellation | Interrupt task while waiting on pool or query | Connection not held indefinitely; errors categorized |

**Do not assume gauge values change instantaneously after every test statement.** Pools have housekeeping cycles and metric sampling intervals; tests should wait for the expected state within a bounded timeout rather than asserting flakily on a single tick.

### 12.2. Simple Test Case: Borrowing Two Connections

If a test pool has `maximumPoolSize=2` and no other workload shares it:

```java
// Illustrated in a test that already has a test pool DataSource.
try (Connection first = dataSource.getConnection();
     Connection second = dataSource.getConnection()) {

    // While both remain open: the pool may report active near 2.
    // Verify via the corresponding pool's metrics API.

    // Do not issue a third unbounded wait on the same thread.
}
// After scope: connections are returned per the pool's contract.
```

To test `pending`, use a **separate task** requesting a third connection with a finite acquisition timeout, and assert pending/timeout state before returning the first two connections. With virtual threads as well, enforce timeouts and cleanup if tasks are canceled; never wait indefinitely.

### 12.3. Testing Leaks on Error Paths

In repository code:

```java
try (Connection c = dataSource.getConnection();
     PreparedStatement ps = c.prepareStatement(sql);
     ResultSet rs = ps.executeQuery()) {
    while (rs.next()) {
        mapRow(rs); // May throw SQLException/RuntimeException.
    }
}
```

If `mapRow(...)` throws, Java still closes `ResultSet`, `PreparedStatement`, and `Connection` in reverse order. That is why `try-with-resources` is preferred over closing resources only on the success branch.

The snippet assumes `sql` and `mapRow` are in method scope; it is not a standalone program. With manual transactions, closing the connection does not replace handling `commit()/rollback()` per contract: the transaction owner must clean up safely before returning to the pool.

## 13. Monitoring and Operational Safety Pitfalls to Avoid

### 13.1. Health Checks Can Add Load to the Pool

A probe that calls `dataSource.getConnection()` and `SELECT 1` every second on every replica can be helpful, yet when the pool is exhausted, the probe itself must wait and adds to pending. If both readiness and liveness run heavy or overly frequent database queries, a transient glitch can trigger a restart/retry loop that amplifies load.

Distinguish:

- **Liveness:** the process is alive; normally does not need to query the DB every check.
- **Readiness:** whether the application can serve database-dependent requests according to defined policy.
- **Monitoring:** use metrics to investigate root cause, not just green/red health status.

Do not turn a brief pool hiccup into an automatic fleet-wide restart without an appropriate recovery design.

### 13.2. Metric Collection Must Not Leak Credentials

Never expose usernames, passwords, or JDBC URLs containing secrets in metric labels, logs, or error pages. When diagnosing connection failures, prefer recording:

- Pool name and read/write role.
- SQLState and vendor error code, checked for sensitive details.
- Failure category: connection timeout, authentication, network, or pool closed.
- Request/job correlation ID consistent with policy.

Avoid logging full connection `Properties`, SQL parameter values, and error messages that could contain credentials. Metrics endpoints must have appropriate access controls; infrastructure dashboards can reveal DB names and internal topology.

### 13.3. Pool Max Is a Limit, Not a Retry Strategy

If `getConnection()` fails with a timeout, the application must classify the error and apply backoff/admission control. Immediately firing hundreds of concurrent retries usually grows pending and prevents the DBMS from recovering.

For **write** operations, failures can happen after acquiring a connection, especially during `commit()`. Never use “pool timeout” as a blanket excuse to replay an entire business operation under a new request ID when commit status is indeterminate. Use idempotency and proper transaction reconciliation.

## 14. Common Mistakes

| Mistake | Why is it wrong? | How to fix |
| --- | --- | --- |
| “Active equals running SQL queries.” | Connection may be held without executing SQL | Compare with DB active queries and hold duration |
| “High idle definitely means waste.” | Could be warm capacity needed for bursts | Measure demand over time and DB budget |
| “Pending = entire HTTP queue.” | Only waiters inside that pool | Measure admission/job/HTTP queues separately |
| “Active=max once is an incident.” | Short bursts can be normal | Combine pending, acquire latency, and timeouts |
| “Rising pending always means grow the pool.” | Root cause may be locks, leaks, or slow SQL | Investigate hold time and DBMS first |
| “Low total means low load.” | Pool may be unable to create new connections | Check creation errors, auth, network, DB session limit |
| “Closing ResultSet is enough to return connection.” | Statement/connection have separate lifecycles | Use `try-with-resources` to close all of them |
| “Pooled Connection.close() closes the socket.” | Usually only returns logical connection to pool | Understand pool semantics |
| “Hikari metrics are standard JDBC API.” | They belong to the pool implementation | Build pool-specific adapters/instrumentation |
| “Low JDBC query p95 means the pool is healthy.” | Connections may wait to acquire or be held outside SQL | Measure acquire and hold separately |
| “Increasing timeout fixes saturation.” | Only extends wait time | Admission control, SQL optimization, right-sized capacity |
| “One instance max=20 means fleet max=20.” | Sum across replicas can exceed DB budget | Sum pool maxes across all replicas |
| “Virtual threads give unlimited connections.” | Pool and DBMS remain finite | Bound in-flight work and apply backpressure |
| “Leak detector fired means close() was definitely missed.” | Valid long-held connections also trigger it | Check stack trace, workload, and hold duration |
| “Zero pending means no requests are waiting.” | They may be waiting on another semaphore/queue | Measure upstream queues as well |
| “Aggregate charts are enough to find a broken instance.” | Aggregation hides local anomalies | Keep dashboards broken down by instance and pool |

## 15. Practice Exercises

**Exercise 1 — Interpreting a Pool.** A pool has `max=10`, `active=10`, `idle=0`, `pending=25` for 3 minutes; acquire p95 rises sharply. What do you inspect first before raising max?

*Answer hint:* Hold duration, SQL latency, lock waits, long transactions, slow streams/consumers, and leaks. Verify DBMS headroom before adjusting pool settings.

**Exercise 2 — Active vs. Query.** A request finished its SELECT and is calling an external HTTP API while still holding its `Connection`. Is that connection counted as active or idle?

*Answer:* Active, because the caller has not returned the connection to the pool even though the DBMS is not running a SELECT.

**Exercise 3 — Total Connections.** A service has 6 replicas, each with one pool at `max=12`. How many connections can this service alone request from its pools at most if every pool scales to max?

*Answer:* 6 × 12 = **72 connections**, excluding other pools, DBAs, or other applications.

**Exercise 4 — Little's Law.** An instance averages 100 connection borrows/second with an average hold time of 80 ms. What is the estimated average active connections?

*Answer:* 100 × 0.080 = **8 connections**, before accounting for peaks and hold-time distribution.

**Exercise 5 — Pending and Semaphore.** 500 requests are waiting on a semaphore while only 4 requests are waiting inside the pool. Must the pool report `pending=504`?

*Answer:* No. The pool usually knows only about the 4 callers waiting on `getConnection()`. The semaphore queue sits outside the pool and needs its own metric.

**Exercise 6 — Skewed Snapshot.** Calling getters sequentially yields `active=7`, `idle=4`, `total=10`. Is the pool definitely broken?

*Answer:* No. The pool changes between reads; counters are not necessarily captured atomically. Look at trends, pool docs, and re-measure.

**Exercise 7 — High Acquire, Fast SQL.** `getConnection()` p95 is 1.5 seconds; `executeQuery()` p95 is 20 ms; hold p95 is 2 seconds. What is a plausible hypothesis?

*Answer:* Connections are held long by non-DB work, streaming, transactions, or leaks, forcing new callers to wait on the pool. Instrument the hold window in detail.

**Exercise 8 — Low Total.** A pool has `max=20`, yet `total=5` and pending is climbing. Can you conclude pool max is too small?

*Answer:* No. The pool has not reached max; connection creation may be slow or failing due to authentication, network, TLS, DB session budget, or pool policy.

**Exercise 9 — Health Checks.** Why can running `SELECT 1` very frequently on every replica worsen a pool incident?

*Answer:* Probes also need to borrow connections, adding waiters and load while the pool/DBMS is struggling; balance readiness/liveness design and probe frequency.

**Exercise 10 — Commit Error.** A JDBC transaction wrote data, then `commit()` threw a connection error. Metrics show the connection was evicted. Can you assert the transaction rolled back?

*Answer:* No. Commit status may be indeterminate. Reconcile from a fresh connection using a business key/idempotency check.

## Conclusion

**Monitoring connection pools in JDBC requires combining connection counts with how long connections are used.** `Active` shows borrowed connections, `idle` reflects immediate availability, `total` tracks connections managed by the pool, and `pending` represents callers waiting inside the pool. No single metric alone proves the database is overloaded or the application is leaking connections. Also measure acquire p95/p99, hold duration, timeouts, and SQL/transaction latency; correlate metrics by **pool, instance, and fleet** with DBMS sessions, CPU, I/O, and locks. Use `try-with-resources`, shorten borrow scopes, bound concurrency, and maintain runbooks distinguishing slow queries, connection leaks, connection-creation failures, and undersized pools. When dashboards, alerts, and load tests all reflect a clear operational contract, Java applications can use connection pools efficiently without letting hidden queues turn into production outages.
