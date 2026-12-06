# Measuring Latency, Throughput, and Resource Utilization

## Learning Objectives

After this lesson, learners can:

- Distinguish **latency**, **throughput**, **concurrency**, and **resource utilization** in the persistence layer of a Java application.
- Define measurement boundaries accurately: from HTTP request, transaction, pool wait time, and SQL time to commit and data transfer time.
- Interpret p50/p95/p99, histograms, error rates, and connection, CPU, memory, I/O, WAL, lock, and cache metrics without equating the average with the user experience.
- Use Java/Micrometer and PostgreSQL statistics to identify bottlenecks while keeping production safe.
- Design load tests with clear workload, data size, read/write ratio, concurrency, and correctness criteria.
- Propose optimization directions that can be verified with before/after numbers, while recognizing side effects on durability, isolation, connections, and data safety.

## 1. What Is Persistence Performance and Why Measure Multiple Dimensions?

A Java API returning a list of orders takes 40 ms with a single user, yet jumps to 1.8 seconds during peak hours. PostgreSQL reports each SQL query takes only 20 ms. Is the database already well optimized and is the problem in HTTP?

**No conclusion can be drawn yet.** A request might spend 1.5 seconds **waiting to borrow a connection** from HikariCP, 20 ms running SQL, 100 ms mapping rows to objects, and the rest serializing or queuing in the web server. A fast SQL statement does not guarantee a fast API under concurrent requests.

In the `DATA_PERSISTENCE_FUNDAMENTALS` module, learners study data models, schemas, queries, indexes, transactions, isolation, resources, durability, and performance optimization. These choices create trade-offs: adding an index can reduce read latency but increases write and maintenance costs; enabling WAL synchronization preserves durability but increases commit cost; broad locks reduce race conditions in some problems but can cause waiting.

**Performance is not a single number.** At least three questions must be asked:

1. **Latency:** How long does a unit of work take to complete, including wait time?
2. **Throughput:** How many valid units of work does the system complete per unit of time?
3. **Resource utilization:** How busy are finite resources, where are waits occurring, and how much headroom remains?

```mermaid
flowchart LR
    C[Client] --> W[HTTP / Thread queue]
    W --> P[Connection pool: acquire]
    P --> Q[Database: SQL + locks + I/O]
    Q --> M[Map ResultSet / DTO]
    M --> R[Response]
    Q --> X[Transaction COMMIT / WAL]
    X --> R
    W -. latency .-> P
    P -. wait .-> Q
    Q -. server execution .-> M
```

The diagram illustrates a conceptual flow; in a real application, the order of SQL execution, mapping, and commit depends on the use case. Not every request commits, and a single request can execute multiple SQL statements.

### An Initial Data Example

| Metric over 5 minutes | Off-peak | Peak hours |
| --- | ---: | ---: |
| Successful order API throughput | 80 request/s | 150 request/s |
| API latency p50 | 45 ms | 110 ms |
| API latency p95 | 90 ms | 1,800 ms |
| Average SQL latency | 18 ms | 22 ms |
| Connection acquire time p95 | 5 ms | 1,450 ms |
| Pool active/pool max | 6/20 | 20/20 |
| Pool pending | 0 | 45 |

This hypothetical data suggests **connection pool waiting** is a primary candidate to investigate, rather than proving the pool is too small. Pool exhaustion can be a consequence of another slow SQL query, transactions holding connections during external API calls, deadlocks, leaks, or concurrency exceeding database capacity.

## 2. Latency: Measuring a Unit of Work End-to-End Properly

**Latency** is the duration from a defined start point to a defined end point. Without boundary definitions, two charts bearing the same label "latency" can measure completely different things.

### 2.1. Types of Latency to Distinguish

| Measurement scope | Start → End | Meaning |
| --- | --- | --- |
| **HTTP end-to-end** | Request arrives at service boundary → response completes | Closer to client experience, though excludes external network outside the server |
| **Use case** | Service starts business execution → returns result/error | Includes multiple reads/writes, mapping, external calls if any |
| **Connection acquisition** | Start borrowing from pool → obtain `Connection` or timeout | Measures queue time and connection acquisition cost |
| **SQL execution** | Start JDBC execute → completes per API contract | May include network, server/lock wait; row streaming may occur afterward |
| **Result consumption** | Start reading `ResultSet` → mapping finishes | Reflects fetch, network, mapping, and row count |
| **Transaction duration** | Transaction starts → commit/rollback completes | Important for lock holding and resource usage |
| **Commit latency** | `commit()` starts → result/exception returned | May depend on WAL flush, replication, and network |

Note: `executeQuery()` returning a `ResultSet` **does not mean all rows have been read**. Depending on the JDBC driver, fetch size, and cursor, most data transfer time may occur inside `next()` calls. Measuring only the `executeQuery()` call can miss the cost of large result sets.

### 2.2. Decomposing Latency and Avoiding Double Counting

In a sequential flow, we can approximate:

\[
L_{\text{request}} \approx L_{\text{queue}} + L_{\text{acquire}} +
L_{\text{DB}} + L_{\text{mapping}} + L_{\text{response}}
\]

This is an illustrative decomposition model. In flows with multiple queries, parallel processing, external API calls, or streamed responses, some intervals **overlap**. Do not add `SQL duration` and `transaction duration` if the transaction already encompasses the SQL; nor add stage p95 values directly to predict overall p95.

**Measure duration with a monotonic clock** such as `System.nanoTime()`. Do not subtract two `System.currentTimeMillis()` values to measure short code segments: wall-clock time can jump and resolution may be unsuitable. UTC timestamps remain useful for correlating logs, traces, and charts.

### 2.3. Average, p50, p95, and p99

Suppose out of 100 requests, 95 complete in 30 ms and 5 take 1,000 ms. The average is:

\[
\bar L = \frac{95 \times 30 + 5 \times 1000}{100} = 78.5\ \text{ms}
\]

The average of 78.5 ms hides the fact that 5% of users wait a full second. Therefore, histograms and percentiles are needed:

- **p50 (median):** roughly 50% of observations have latency not exceeding this value.
- **p95:** roughly 95% of observations have latency not exceeding this value; reveals the slow tail missed by the average.
- **p99:** reflects the very slow tail, often sensitive to lock waits, GC pauses, pool contention, and distribution tails.
- **Max:** the maximum value in the window; can be useful, but is very sensitive to outliers and sample size.

Percentiles are **approximations depending on the calculation method/histogram**, not always an exact absolute number. A p99 with 50 observations is not as stable as a p99 with millions of observations. Do not average p95 values across instances to compute a cluster-wide p95; you must **merge histograms/distributions** or use appropriate aggregation techniques.

### 2.4. Measure Errors and Timeouts as Well

An optimization might sharply reduce the p95 latency of **successful requests** merely because the slowest requests turned into **timeouts/errors and were excluded from the statistics**. Therefore, reports must include:

- Counts of started, completed, failed, and timed-out requests;
- Latency broken down by outcome/status or a clear measurement policy;
- Error and timeout rates in the same window;
- Breakdown by endpoint/use case (do not mix checkout with catalog).

**Speeding up by dropping requests is not real performance improvement.** An SLO might state "99% of successful order-read requests under 200 ms over a defined measurement window, with service-side errors below 0.1%"; the exact numbers must be defined by the business, with no universal default for every service.

## 3. Throughput, Concurrency, and Saturation Point

**Throughput** is the number of completed units of work per time interval. Choose the **unit** before comparing:

- `requests/s`: completed HTTP requests;
- `transactions/s`: committed/rolled-back database transactions or business transactions (must specify which);
- `queries/s`: executed SQL statements;
- `rows/s` or `MB/s`: data processed/transferred;
- `orders/min`: business orders processed successfully.

One request can execute 20 SQL statements and two transactions, so `requests/s`, `queries/s`, and `transactions/s` are not interchangeable. Also distinguish **offered load** (incoming requests) from **completed throughput** (finished work). If 300 req/s arrive but only 180 req/s complete and 120 req/s keep queuing, throughput is not 300 req/s.

### 3.1. Little's Law

Under steady-state conditions and consistent measurement boundaries:

\[
N \approx \lambda \times W
\]

Where:

- `N`: average number of work items **in the system**;
- `λ`: average completed throughput, in units of work per second;
- `W`: average time each unit of work spends in the system, in seconds.

For example, if 120 requests/s complete with an average latency of 0.2 seconds, the average number of requests in that scope is approximately `120 × 0.2 = 24`. If measuring **borrowed connections**, use the borrow rate and **connection hold time**; do not directly plug in HTTP latency if a connection is only held for part of the request lifecycle.

Little's Law is a **relationship between averages under appropriate assumptions**; it does not mean every request uses exactly `N` connections, does not determine p99, and does not guarantee the system has reached maximum capacity.

### 3.2. Why Increasing Concurrency Does Not Always Increase Throughput

As concurrent users rise, throughput typically increases initially, then approaches a finite resource limit. After that:

- Database CPU may saturate;
- I/O or WAL flush becomes the limit;
- Multiple transactions contend for the same rows/locks;
- Connection pools and thread pools build queues;
- GC pressure or overly large result payloads increase latency;
- The system starts timing out and **completed throughput** may drop.

```mermaid
flowchart TD
    A[Increase concurrent requests] --> B{Resources available and queues short?}
    B -->|Yes| C[Throughput rises, latency relatively stable]
    B -->|No| D[Queue / lock wait / I/O increases]
    D --> E[p95/p99 increases]
    E --> F[Timeouts, errors, or throughput drops]
    F --> G[Measure bottleneck before tuning pool/index/SQL]
```

The **saturation point** must be found through controlled load testing, not inferred from a fixed CPU threshold. A database can be slow due to row locks even at 30% CPU; conversely, 90% CPU can be acceptable if latency, errors, and headroom remain within SLO.

## 4. Resource Utilization: Do Not Look Only at CPU

**Utilization** indicates how busy a resource is relative to its capacity/configuration. **Saturation** appears when demand exceeds serving capacity and work must wait or be rejected. **Errors** reflect failed operations. These three perspectives prevent assuming a busy resource is automatically "about to fail."

| Layer | What to measure | Possibly related signs |
| --- | --- | --- |
| **JVM/application** | CPU, threads, GC pauses, heap/direct memory, allocation, request queue | Hot CPU, stop-the-world pauses, out-of-memory, thread starvation |
| **Connection pool** | Active, idle, pending, acquisition/usage duration, timeouts | Pool exhaustion, long-held transactions, leaks, or slow DB |
| **Database CPU** | CPU per process/host, active backends, query CPU | Compute-heavy SQL, suboptimal plan, too many queries |
| **Database I/O** | Disk throughput, IOPS, await/latency, cache hit/read, temp files | Queries reading too many pages, sort/hash spilling to disk |
| **Locks/concurrency** | Lock waits, deadlocks, transaction age, blocked queries | Hot rows, long transactions, inconsistent lock ordering |
| **WAL/commit** | WAL bytes, fsync/commit latency, checkpoint I/O, replica lag | Heavy writes, durability settings, slow storage |
| **Network** | RTT, bytes, packet retransmits, broken connections | Large result set transfers, many JDBC round trips |
| **Storage capacity** | Free space, bloat, data and index growth rate | Disk shortage, ineffective vacuum/indexes |

Do not lump host CPU and database CPU into one metric if the machine runs multiple services. In container environments, pay attention to **CPU quota, memory limit**, and the fact that the host may still have spare resources while the container is already throttled.

### 4.1. Busyness and Wait Time Can Defy Expectations

A transaction blocked for 10 seconds on a row lock may consume very little CPU yet cause a 10-second response delay and hold a pool connection the entire time. Therefore, **low CPU does not prove the database is healthy**.

Similarly, raising the pool from 20 to 100 may merely let 80 more transactions contend on the same row, deepening queues/lock waits and consuming more backend memory. Measure the root cause before changing configuration.

### 4.2. Understanding Cache Hits

A high **buffer cache hit** ratio suggests data is being read from memory, but does not by itself prove a query is efficient. A query reading one million pages in RAM can still be slow; a sequential-scan query with `shared_blks_read` may be appropriate for an analytical workload. Evaluate **pages read, rows returned, execution plan, and latency** together.

## 5. Measuring Time in Java: From Monotonic Clock to Micrometer

### 5.1. Minimal Pattern with `System.nanoTime()`

When you need to know how long a code block takes, measure from right before the operation until it finishes, **including exceptions**:

```java
public void doWork() {
    long started = System.nanoTime();
    try {
        performDatabaseWork();
    } finally {
        long elapsedNanos = System.nanoTime() - started;
        // Convert elapsedNanos into a metric with explicit units.
        recordDuration(elapsedNanos);
    }
}
```

`System.nanoTime()` is meant for measuring elapsed intervals within a process. Use the **difference** between two calls, and never interpret the raw value as a UTC timestamp. `finally` ensures failed operations are not omitted from timing; however, also record the outcome so errors are not accidentally mixed into success latency.

Do not put `System.out.println(...)` or synchronous logging on **every** operation in a high-load benchmark: logging I/O can itself inflate the latency being measured.

### 5.2. JDBC + Micrometer Example: Measuring Acquire and Fetch Separately

Micrometer is a widely used library for recording metrics in Java/Spring applications. The following example measures three intervals:

- `acquire`: time to borrow a `Connection` (including failed borrows);
- `fetch`: time to prepare the statement, execute it, and consume the `ResultSet`;
- `total`: the entire repository operation including borrowing and returning the connection.

```java
import io.micrometer.core.instrument.MeterRegistry;
import io.micrometer.core.instrument.Timer;
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.ResultSet;
import java.sql.SQLException;
import java.util.ArrayList;
import java.util.List;
import java.util.UUID;
import java.util.concurrent.TimeUnit;
import javax.sql.DataSource;

record OrderSummary(UUID id, String status) {}

public final class OrderQueryRepository {
    private final DataSource dataSource;
    private final Timer acquireTimer;
    private final Timer fetchTimer;
    private final Timer totalTimer;

    public OrderQueryRepository(DataSource dataSource, MeterRegistry registry) {
        this.dataSource = dataSource;
        this.acquireTimer = Timer.builder("persistence.connection.acquire")
                .tag("operation", "list_orders")
                .register(registry);
        this.fetchTimer = Timer.builder("persistence.order.fetch")
                .tag("operation", "list_orders")
                .register(registry);
        this.totalTimer = Timer.builder("persistence.order.total")
                .tag("operation", "list_orders")
                .register(registry);
    }

    public List<OrderSummary> findRecent(UUID tenantId, int limit)
            throws SQLException {
        if (tenantId == null || limit < 1 || limit > 100) {
            throw new IllegalArgumentException("Invalid query");
        }
        long totalStart = System.nanoTime();
        try {
            long acquireStart = System.nanoTime();
            Connection connection;
            try {
                connection = dataSource.getConnection();
            } finally {
                acquireTimer.record(
                        System.nanoTime() - acquireStart, TimeUnit.NANOSECONDS);
            }

            try (connection) {
                long fetchStart = System.nanoTime();
                try (PreparedStatement ps = connection.prepareStatement("""
                        SELECT id, status
                        FROM sales_order
                        WHERE tenant_id = ?
                        ORDER BY created_at DESC, id DESC
                        LIMIT ?
                        """)) {
                    ps.setObject(1, tenantId);
                    ps.setInt(2, limit);
                    try (ResultSet rows = ps.executeQuery()) {
                        List<OrderSummary> results = new ArrayList<>();
                        while (rows.next()) {
                            results.add(new OrderSummary(
                                    rows.getObject("id", UUID.class),
                                    rows.getString("status")));
                        }
                        return results;
                    }
                } finally {
                    fetchTimer.record(
                            System.nanoTime() - fetchStart,
                            TimeUnit.NANOSECONDS);
                }
            }
        } finally {
            totalTimer.record(
                    System.nanoTime() - totalStart, TimeUnit.NANOSECONDS);
        }
    }
}
```

The example uses Java features supporting text blocks and `try (connection)` syntax, corresponding to Java 17+ in the course context. It assumes the table `sales_order(tenant_id, id, status, created_at)` already exists; no new schema is created in the measurement example.

**Limitations to understand when reading metrics:**

- `persistence.order.fetch` here **is not purely server SQL execution time**. It includes `prepareStatement`, network, DB wait, fetching rows via the driver, object mapping, and closing the statement/result set. To isolate server execution, add PostgreSQL-side observation/tracing.
- `total` encompasses `acquire` and `fetch`, plus connection closing cost, Java overhead, and other steps. Do not sum `total + acquire + fetch`.
- `Timer` records error cases too thanks to `finally`; to separate outcomes, instrument an additional counter by normalized error category, and do not attach exception messages as tags.
- Query with `limit <= 100` to bound returned data; for real pagination, use an appropriate index and deterministic ordering, such as `(tenant_id, created_at DESC, id DESC)` if the workload fits.
- The SQL query in the example could be slow due to indexes, plans, locks, result sets, or the pool; metrics help separate stages, not automatically reveal the fix.

### 5.3. Histograms and Low-Cardinality Labels

Micrometer's `Timer` can configure histogram/SLO bucket distributions to compute percentiles and export histograms to Prometheus or other backends. Standardize units, bucket intervals, sampling rates, and time-series cardinality.

**Use only low-cardinality tags**: use case name, SQL group, outcome, and bounded shard group. Never attach `userId`, `orderId`, SQL parameters, IP addresses, emails, URLs containing IDs, or full exception messages: high cardinality can blow up metric backend memory and cost while leaking data.

When using Spring Boot with Micrometer/Actuator, HikariCP pools typically expose metrics such as `hikaricp.connections.active`, `idle`, `pending`, `acquire`, and `usage` (depending on configuration and version). Verify exported meters in your actual running system; **do not expose management endpoints** to the Internet without authorization controls.

### 5.4. Using Tracing to Stitch Time Segments Together

Distributed tracing can connect `HTTP request → application service → pool → JDBC → commit` by trace/span ID. A single span helps locate affected flows, but:

- Spans do not replace histograms for computing service-wide p95/p99;
- Sampling may omit many requests, especially rare ones;
- Parent and child spans have **overlapping** durations—do not blindly add durations;
- SQL text and parameters may contain sensitive data; logs/traces need redaction and access control.

For durability requirements, also measure `commit()` and WAL/replication status; a finished span does not by itself prove data has been synchronized to all replicas.

## 6. PostgreSQL: From Overview to Resource-Heavy SQL Queries

The observation queries below favor **read-only** inspection. When measuring in production, ensure proper privileges, consider monitoring query overhead, and avoid posting sensitive data into public tickets or chats.

### 6.1. `pg_stat_activity`: Who Is Running, Waiting, or Holding a Transaction?

```sql
SELECT
    pid,
    application_name,
    state,
    wait_event_type,
    wait_event,
    now() - query_start AS query_age,
    now() - xact_start AS transaction_age,
    pg_blocking_pids(pid) AS blocking_pids,
    left(query, 120) AS query_sample
FROM pg_stat_activity
WHERE datname = current_database()
  AND backend_type = 'client backend'
ORDER BY xact_start NULLS LAST, query_start NULLS LAST;
```

Interpretation:

- `state = 'active'`: the backend is executing a command; `wait_event_type = 'Lock'` helps find queries blocked by another transaction.
- `state = 'idle in transaction'`: a transaction remains open while currently executing no SQL; it may hold locks, snapshots, and interfere with VACUUM.
- `state = 'idle'`: the backend is idle; usually a valid physical connection in the pool, **not proof of a connection leak**.
- `query_age` has limited meaning when a backend is not active; `query_start` may reflect the last command. Always read it alongside `state` and check `transaction_age`.

A backend waiting on a lock may use very little CPU while causing high latency. In that case, adding CPU or indexes may not address the root cause; you need to find the blocker and inspect transaction scope.

### 6.2. `pg_stat_database`: Database-Wide Trends

```sql
SELECT
    datname,
    numbackends,
    xact_commit,
    xact_rollback,
    blks_read,
    blks_hit,
    tup_returned,
    tup_fetched,
    tup_inserted,
    tup_updated,
    tup_deleted,
    temp_files,
    temp_bytes,
    deadlocks,
    stats_reset
FROM pg_stat_database
WHERE datname = current_database();
```

Counters such as `xact_commit`, `blks_read`, and `deadlocks` are **cumulative since the last statistics reset**, not per-second rates. To calculate `transactions/s`, take the **counter delta between two samples** divided by actual elapsed seconds, check for resets/restarts/wraparound, and compare only within the same database. `numbackends` is a current gauge, not a counter.

Example:

```text
10:00:00 xact_commit = 1,200,000
10:01:00 xact_commit = 1,206,000
=> commit throughput approximately (6,000 / 60) = 100 commit/s
```

This is **database transaction commit** throughput, not 100 successful orders per second. One order may create multiple transactions; one transaction may also process multiple orders.

The hit ratio computed from `blks_hit / (blks_hit + blks_read)` when the denominator is valid is only an indicator of **shared buffer hits**, not CPU cache, OS page cache, or application cache hit rates. Compute it over a measurement window rather than over months of cumulative stats, and evaluate it alongside actual I/O volume.

### 6.3. `pg_stat_statements`: Finding Time-Consuming SQL Patterns

If the `pg_stat_statements` extension has been enabled/configured by a DBA, normalized statements can be observed. For example, on common PostgreSQL versions that provide `total_exec_time` and `mean_exec_time`:

```sql
SELECT
    queryid,
    calls,
    round(total_exec_time::numeric, 2) AS total_exec_ms,
    round(mean_exec_time::numeric, 2) AS mean_exec_ms,
    rows,
    shared_blks_hit,
    shared_blks_read,
    temp_blks_written,
    left(query, 150) AS query_sample
FROM pg_stat_statements
ORDER BY total_exec_time DESC
LIMIT 20;
```

**Do not enable extensions or change configuration in production unilaterally** during exercises. `pg_stat_statements` requires support/configuration such as `shared_preload_libraries` depending on the environment; column structure, viewing permissions, and version behavior can vary. On systems without the extension, the query will fail; verify available observability with your DBA.

`total_exec_time` helps locate SQL patterns consuming the most **total time** from being both slow and frequently executed. `mean_exec_time` gives mean latency per call, **not p95**; `rows` is total rows returned/affected depending on statement type. Take counter deltas across a load window to see which SQL pattern is actually causing peak-hour issues, rather than ranking across days of history.

Do not put full SQL queries containing sensitive literals into dashboards or public channels. The query above extracts only a sample snippet to identify patterns; log/metric security still requires review.

### 6.4. WAL, Checkpoints, and Version-Specific I/O

Metrics such as WAL generation rate, WAL sync time, read/write/fsync I/O, and checkpoints can explain why **write transactions** are slow even when the `UPDATE` itself executes quickly. PostgreSQL provides views such as `pg_stat_wal` and, in newer versions, `pg_stat_io`; column names/metrics and granularity vary by version.

Check the exact version before writing specific monitoring queries. `pg_stat_io` appeared in PostgreSQL 16; do not assume it exists in older PostgreSQL versions. In addition to database views, cross-check OS/container and storage metrics for device latency, disk queue, throughput, and IOPS limits.

**Never disable `fsync` or `synchronous_commit` just to improve benchmark numbers and then use those results to claim production configuration is safe.** These settings alter the durability contract; performance comparisons must preserve business data requirements consistently.

## 7. `EXPLAIN` and `EXPLAIN ANALYZE`: Finding Where SQL Actually Spends Time

Once a suspicious **SQL pattern** is identified, inspecting its execution plan answers how many rows the database scanned, which indexes it used, how it joined, and whether memory-heavy sorts/hashes occurred.

Example query for a tenant's order history:

```sql
EXPLAIN (ANALYZE, BUFFERS)
SELECT id, status, created_at
FROM sales_order
WHERE tenant_id = '11111111-1111-1111-1111-111111111111'
  AND status = 'PAID'
ORDER BY created_at DESC, id DESC
LIMIT 50;
```

This is a **SELECT example on test data** with a dummy ID. Ensure appropriate data access permissions and verify the query cost is acceptable. Do not run `ANALYZE` carelessly on dangerous or expensive SQL in production.

### How Does `EXPLAIN` Differ from `EXPLAIN ANALYZE`?

- Plain `EXPLAIN` gives the optimizer's **estimated plan**, normally without executing the SQL statement.
- `EXPLAIN ANALYZE` **actually executes** the SQL statement to collect runtime statistics; if applied to `UPDATE`/`DELETE`/`INSERT`, it can modify data. For DML statements in test environments, you may need `BEGIN; EXPLAIN (ANALYZE, BUFFERS) ...; ROLLBACK;` while understanding that side effects, triggers, sequences, and external actions **are not necessarily completely rolled back**.
- Even a `SELECT` containing volatile functions or side effects requires care; do not assume every `SELECT` is harmless.
- `BUFFERS` reports buffer page hits/reads/writes at the PostgreSQL level, not network time between Java and the DB.

### What to Read in a Plan

| Component | Questions to ask |
| --- | --- |
| `Seq Scan` | Is a full table scan appropriate given table size and selectivity, or is an index missing? |
| `Index Scan` / `Index Only Scan` | Which index is used, is heap access needed, how does the visibility map affect it? |
| `Rows Removed by Filter` | Did the database read many rows only to discard most of them? |
| `actual rows` vs estimated `rows` | Do data statistics or distribution skew cause a wrong plan? |
| `Nested Loop` / `Hash Join` / `Merge Join` | Does the join fit the data volume or trigger millions of lookups? |
| `Sort`, `Disk` / temp blocks | Are sorts or hashes spilling to disk, and is `work_mem` involved? |
| `Buffers: shared hit/read` | How many pages did the query touch, and how I/O-dependent is it? |
| `Planning Time` / `Execution Time` | Are server-side optimizer and execution costs significant? |

`actual time` numbers in a plan are scoped to each **node** and may be reported per loop (`loops`); do not mechanically sum times across all nodes because parent nodes include child node work. Server-side `Execution Time` also excludes DTO mapping, response serialization, and data transport to the client.

### An Index Can Improve Latency at the Expense of Write Throughput

For the query workload above, an index can be considered:

```sql
-- Candidate in test environment only; not yet a production change.
CREATE INDEX idx_sales_order_tenant_status_created
ON sales_order (tenant_id, status, created_at DESC, id DESC);
```

Before creating it, check whether an equivalent index already exists and measure the plan. This index can speed up filtering and sorting for this workload, but it also increases **storage size, WAL volume, and INSERT/UPDATE/DELETE cost**. In production, consider `CREATE INDEX CONCURRENTLY` and a safe migration plan. Never choose an index based on a single query run on a tiny dataset.

## 8. Designing Comparable Benchmarks

A good benchmark requires a **representative workload**, **stable measurement boundaries**, and **verified correctness**. Running against a 100-row database when production has 100 million rows, or using 1 user when production has 500 concurrent requests, yields conclusions that may not apply.

### 8.1. Define Objectives and Hypotheses

Example:

> At 200 requests/s consisting of 80% order reads, 15% order creations, and 5% payment updates, read API p95 latency must stay under 250 ms and system error rate under 0.1%; increasing load from 100 to 200 requests/s must not increase lock-timeout transaction failures beyond the defined threshold.

These numbers are **hypothetical targets**, not default recommendations. Measurement hypotheses must be concrete: "Connection acquisition time is rising because transactions hold connections too long" is far better than "the database is slow."

### 8.2. Control Input Variables

| Variable | Examples to fix/describe |
| --- | --- |
| Data | Row counts, per-tenant distribution, index count, column sizes, data skew |
| Workload | Read/write ratio, SQL statements/request, result set size, transaction scope |
| Timing | JVM/JIT warm-up, steady-state duration, total sample count |
| Load | Request arrival rate, concurrent clients, think time, ramp-up/ramp-down |
| Environment | CPU/memory limits, disk/IOPS, network topology, DB version, pool size |
| Configuration | Isolation level, indexes, `fsync`/WAL, logging, caching, and replica routing |
| Errors | Retry policy, timeouts, rejected requests, circuit breakers |

**Measure the data you will actually run in production**: if one large tenant generates 60% of traffic, test data spread evenly across 100 tenants may fail to reproduce hot shards, hot rows, and cache pressure.

### 8.3. Closed-Loop vs. Open-Loop Testing

With a **closed-loop load generator**, each virtual user sends the next request only after the current request finishes and after think time. If the server slows down, the request rate automatically drops, which can make **latency look deceptively stable** because load dropped alongside it.

With **open-loop** testing, requests are issued on a predetermined arrival rate schedule regardless of completion time. This tests the ability to handle arriving demand over time, though queues can grow rapidly once the system saturates.

**Coordinated omission** occurs when measurements ignore requests that *should have arrived* while the server was stalled. When comparing p99, you must know how your load tool generates traffic and records latency; never place closed-loop and open-loop results side by side as if they were equivalent.

### 8.4. Four Phases of a Benchmark Run

1. **Preparation:** generate representative data, verify schema/indexes, configure metrics, and establish a baseline. Have a reset plan between runs for write workloads.
2. **Warm-up:** run long enough for JVM/JIT, connection pools, buffer caches, and the system to stabilize at the expected level; do not mix warm-up data into steady-state metrics.
3. **Measurement:** run long enough at the target load, recording completed throughput, latency histograms, errors/timeouts, utilization, and related resources.
4. **Verification and iteration:** check correctness (no lost orders, no oversold inventory), repeat multiple times, record variance, then change only **one causal group** and re-measure.

When identifying capacity limits, run a **step-load test** gradually increasing load and watching where p95/p99, pending counts, errors, or queues start rising sharply. Never intentionally drive production to breaking limits in an unsafe environment.

### 8.5. Do Not Optimize by Sacrificing Correctness

A benchmark variant can be very fast because it disables foreign keys, turns off WAL sync, drops version checks, removes transactions, or allows dirty/partial reads. If production requires ACID, that measurement **does not honor the same contract**.

Set verification criteria alongside latency:

- Count of successfully created orders matches confirmed requests;
- No duplicates per idempotency key;
- Non-negative inventory, valid balances, and no quota overruns;
- Confirmed commits preserve required durability guarantees per configuration;
- Retries do not cause duplicate side effects outside the database.

## 9. Diagnose by Symptoms Rather Than Guessing Config Changes

When an API slows down, start from the **user boundary** and step inward using evidence. An investigation flowchart:

```mermaid
flowchart TD
    A[API p95/p99 rises or throughput drops] --> B{Acquisition p95 rises?}
    B -->|Yes| C[Pool active/pending + usage duration]
    C --> D{Connections held long?}
    D -->|Yes| E[Trace SQL, locks, HTTP in transaction, leaks]
    D -->|Unclear| F[DB capacity, pool sizing, creation failures]
    B -->|No| G{Fetch/JDBC duration rises?}
    G -->|Yes| H[pg_stat_activity, pg_stat_statements, EXPLAIN]
    H --> I[Locks, plan, rows, I/O, WAL, network]
    G -->|No| J[DTO mapping, JSON, JVM/GC, thread queue, external API]
    E --> K[Propose one change and re-measure]
    F --> K
    I --> K
    J --> K
```

The diagram helps select the **next piece of evidence**, rather than proving a single root cause from one branch alone. Slow SQL, pool contention, GC, and lock waits can coexist and amplify one another under load.

### 9.1. Scenario A: Missing Index on a List Read Query

**Observation:** p95 latency of an order search endpoint rises as row count grows; `pg_stat_statements` shows one query pattern dominating total time; `EXPLAIN` shows a `Seq Scan` with many discarded rows and a large sort.

**Hypothesis:** querying by `tenant_id`, `status`, and `created_at` lacks an appropriate access path, or the planner chooses a wide scan.

**Experiment:** on representative data, measure the plan and latency before and after adding a candidate index; verify returned row counts and ordering remain identical; also measure write throughput, WAL, and index size.

**Avoid:** creating an index immediately upon seeing `Seq Scan`. On small tables or low-selectivity predicates, `Seq Scan` can outperform an index scan.

### 9.2. Scenario B: N+1 Queries When ORM Reads Associations

**Observation:** each request returns 50 orders yet emits 51 or more SQL statements; individual queries are very fast, yet the whole request is slow due to many round trips.

**Hypothesis:** JPA lazy loading causes N+1 when mapping orders → line items.

**Experiment:** count queries/request and inspect traces, then evaluate DTO projections, suitable fetch joins, batch fetching, or proper paginated queries. Compare latency and bytes/rows transferred over the network.

**Avoid:** blindly fetch-joining every collection; it can cause Cartesian products, duplicate rows, memory overhead, and broken pagination behavior.

### 9.3. Scenario C: Pool Exhaustion Due to HTTP Calls Inside Transactions

**Observation:** PostgreSQL `pg_stat_activity` shows many `idle` backends, while HikariCP reports all connections borrowed and pending rising; SQL queries are fast, yet usage duration is very high.

**Hypothesis:** a service borrows a connection and then calls a payment API or processes files before ending the transaction.

**Experiment:** inspect traces to locate borrow/return timestamps, check `@Transactional` boundaries and error paths. Move non-DB work out of transactions where business rules allow; if reliable post-commit side effects are needed, use outbox/saga with idempotency.

**Avoid:** concluding a connection leak solely from high active count, or infinitely enlarging the pool to mask long-held connections.

### 9.4. Scenario D: Slow Writes Despite Low CPU

**Observation:** commit p95 rises, WAL bytes/s and storage latency increase, and write throughput stops scaling when adding threads. Meanwhile individual row `UPDATE` statements may still execute fast.

**Hypothesis:** the bottleneck lies in WAL flush, synchronous I/O, checkpoints, or configured replication acknowledgements.

**Experiment:** correlate commit latency, WAL/checkpoint/storage metrics, and small-transaction counts; consider valid batching/group commit, reducing index/write amplification, and provisioning appropriate storage hardware.

**Avoid:** disabling commit durability if the contract requires confirmed data not to be lost after a crash.

## 10. Choosing Optimization Levers Based on Evidence

Common performance changes carry **benefits and side effects**. Every proposal should have a hypothesis and measurements to verify it helps the target use case.

| Solution | When worth trying | Trade-offs to check |
| --- | --- | --- |
| **Add/tune index** | Filtering or sorting touches many pages, suboptimal plan | Write/WAL cost, index size, maintenance, migration locks |
| **Change query/DTO projection** | Over-fetching columns/rows, N+1, excessive network round trips | More complex queries, row duplication from joins, domain boundaries |
| **Pagination/keyset** | Deep lists, large `OFFSET`, large result sets | Stable ordering, semantics under concurrent data changes |
| **Batching** | Many small statements, high network/commit overhead | Longer transactions, partial failures, lock duration, batch size |
| **Shrink transaction scope** | High pool usage, lock waits, HTTP inside transactions | Must keep truly dependent steps atomic |
| **Tune connection pool** | High pending due to pool limit while DB has headroom | Oversized pools overload DB; account for total across all instances |
| **Caching** | Repeated reads, rarely changing data, acceptable freshness budget | Stale data, invalidation, memory, stampede, tenant authorization |
| **Partitioning/sharding** | Data/throughput exceeds single-owner capacity on fitting workloads | Routing, cross-shard transactions, rebalancing, global invariants |
| **Tune WAL/storage** | Commit/write-bound, fsync/IO bottleneck | Hardware cost, durability and replication configuration |
| **Concurrency limits/backpressure** | System overloaded, long queues, resource contention | May reject/delay requests; needs clear SLO and admission policy |

### 10.1. Optimize for *Total Cost* Rather Than Single-Query Cost

Suppose adding an index cuts a `SELECT` from 80 ms to 10 ms, while increasing `INSERT` from 8 ms to 12 ms. If the workload is 95% `SELECT`, that may be a good trade-off; if 95% `INSERT`, maybe not. Compare **business throughput, tail latency, CPU/IO, WAL, and errors** under the real workload mix.

Similarly, a query returning 10,000 rows may have a PostgreSQL `Execution Time` of just 20 ms yet spend 700 ms in Java fetching and serializing; adding an index may barely touch the largest cost. You may need to cap returned rows, paginate, or adopt a more suitable transfer format.

### 10.2. Do Not Turn a Cache Into the Source of Invariant Decisions

Caching can boost read throughput, yet trusting cached inventory or balances to approve transactions can break invariants. Catalog reads may allow `stale-if-error` by contract; order writes require atomic SQL, constraints, versioning, or suitable isolation at the authoritative source. When benchmarking, also verify **data correctness** under load.

### 10.3. Formulate a Measurable Hypothesis

A performance improvement proposal should answer:

1. **Specific symptom:** which endpoint's p95 latency, at what load, during which window?
2. **Evidence:** which metrics show the time is spent in pool, SQL, locks, WAL, or mapping?
3. **Causal hypothesis:** what change will reduce that time/cost?
4. **Side effects:** how does it affect memory, write throughput, durability, security, and consistency?
5. **Success criteria:** how much improvement on the same workload, while preserving error rates and invariants?

If after a change p50 drops yet p99 triples or timeouts increase, it cannot yet be deemed a successful optimization. Judge against the actual SLO and priority use cases.

## 11. Designing Dashboards and SLOs for the Persistence Layer

Good SLOs set expectations around **service experience**, not merely "DB CPU below 70%." Hypothetical example for an order creation API:

| Category | Illustrative target | Metrics to export |
| --- | --- | --- |
| End-to-end latency | 95% of valid requests complete under 300 ms | Latency histogram by endpoint, outcome |
| Success rate | At least 99.9% of requests handled per contract in window | Total, success, failure, timeout, rejected |
| Committed throughput | Handle 150 orders/s under representative load | Completed orders/s, offered orders/s, backlog |
| Pool wait | Acquisition p95 under 15 ms at target load | Hikari acquire histogram, active/idle/pending |
| Business safety | Zero duplicate orders or oversold stock | Idempotency conflicts, invariant violations |
| Durability | Commits do not downgrade durability settings | Commit latency, WAL/storage/replication status |

These targets are illustrative for learning and must be tailored to product needs, operational budgets, and real systems. A `409 Conflict` returned when a client submits the same order twice is not a system outage in the same class as `503 Service Unavailable`; classify outcomes clearly.

### 11.1. Counters, Gauges, and Histograms

- **Counter:** how many times an event happened (completed requests, DB timeouts, deadlocks). Compute rates from changes over time and handle resets.
- **Gauge:** instantaneous value (pool active, pending, heap used). Sampling a gauge every 30 seconds can miss 1-second spikes; combine with histograms and traces when needed.
- **Histogram/timer:** distribution of durations or sizes across buckets; useful for aggregating p95/p99 across instances if bucket configs align.

Never compute `(p95(instance-A) + p95(instance-B)) / 2`: percentiles are **not linear**. An instance handling 90% of requests weighs differently from one handling 10%; merge buckets properly weighted by traffic or via a shared observability backend.

### 11.2. Example Prometheus Query with Histograms

Assuming a request duration histogram is exported as `http_server_requests_seconds_bucket` with a `uri` label and suitably configured buckets. An illustrative PromQL query:

```promql
histogram_quantile(
  0.95,
  sum by (le, uri) (
    rate(http_server_requests_seconds_bucket[5m])
  )
)
```

This is an **example with classic histograms**. Actual metric names, available labels, and instrumentation semantics vary by Spring Boot, Micrometer/Prometheus versions, and configuration. If histograms are not exported, this query returns no data; if using native histograms, the query syntax differs. Always verify metrics in your live environment rather than assuming from examples.

Use **normalized** route templates for `uri` such as `/orders/{id}`; never attach raw paths containing per-request IDs, which explode cardinality and may leak data.

### 11.3. Alerting Should Track Impactful Symptoms

Alerting merely because DB CPU crosses 80% for 10 seconds generates noise. Prefer combinations such as:

- Error/timeout rate exceeding threshold;
- Sustained rises in p95/p99 latency or backlog;
- High pool pending and acquire times, or many `idle in transaction` sessions;
- Rising lock waits/deadlocks;
- Disk nearing full, WAL/replication lag, and data-loss risks;
- SLO burn rate or user-impacting metrics.

Certain **data-safety** alerts (disk full, corruption, violated invariants, unrecoverable backups) warrant immediate priority even while p95 still looks healthy. Performance and correctness must be monitored together.

## 12. Before/After Measurement: A Data-Driven Decision Example

Suppose a Java team suspects a list query has an N+1 problem. Two builds are measured on the same dataset, read/write ratio, and 100 request/s load, warmed up and verified for equivalent returned results.

| Metric | Before | After DTO projection optimization | Remarks |
| --- | ---: | ---: | --- |
| SQL statements/request (median) | 51 | 2 | Fewer network round trips |
| End-to-end latency p50 | 180 ms | 80 ms | Better median experience |
| End-to-end latency p95 | 650 ms | 170 ms | Improved slow portion |
| End-to-end latency p99 | 1,200 ms | 290 ms | Lower tail latency |
| Hikari acquire p95 | 120 ms | 12 ms | Connections returned faster |
| Error/timeout rate | 0.2% | 0.1% | Needs statistical significance check |
| PostgreSQL CPU | 55% | 45% | More headroom at this load |

This is **simulated data to practice drawing conclusions**, not actual benchmark results. The numbers suggest DTO projection reduced queries and connection hold times, yet **do not prove causality** if multiple variables changed simultaneously or DB background load differed. Repeat runs, record variance, control noise, and verify invariants.

### What Invalidates Conclusions?

- The "after" run had smaller data or a warm cache while "before" had a cold cache;
- Client load slowed down when the server slowed down (coordinated omission);
- Only successful requests were measured while slow requests timed out;
- A new index was added alongside code changes, yet all credit went to DTOs;
- Write throughput was unmeasured, hiding higher INSERT cost from a new index;
- Averages were used to conclude while SLOs track p95/p99.

When uncertain, explicitly state the **measurement scope and limitations** instead of claiming an optimization is universally faster.

## 13. Practice Exercises and Self-Check Questions

### Exercise 1 — Reading Latency Distributions

An API has 95 requests taking 30 ms and 5 requests taking 1,000 ms. Compute the average latency. If p95 is interpolated under a specific convention, its boundary value can vary by method; which metric helps surface that 1-second group? Why should you not report only the average?

### Exercise 2 — Fast SQL, Slow API

At 200 requests/s, API p95 is 1,500 ms, average SQL execution is 25 ms, Hikari acquire p95 is 1,100 ms, active equals max, and pending is rising. List at least three hypotheses and the metrics to check before increasing the pool size.

### Exercise 3 — Understanding `pg_stat_database`

Over 60 seconds, `xact_commit` rises from 800,000 to 809,000. How many commits/s occurred? If one business request opens two transactions, can commits/s be equated with successful requests/s?

### Exercise 4 — Comparing Percentiles

Instance A serves 9,000 requests with p95 = 100 ms. Instance B serves 1,000 requests with p95 = 600 ms. Can you take `(100 + 600) / 2 = 350 ms` as the cluster-wide p95? Describe a sounder aggregation approach.

### Exercise 5 — N+1 or Index?

A controller returns 100 orders, lazy-loading item details for each order during serialization. PostgreSQL reports each query takes 2 ms, yet the request takes 700 ms. What should be measured, what optimizations apply, and what are the risks of fetch-joining multiple collections?

### Exercise 6 — `EXPLAIN ANALYZE`

A developer runs `EXPLAIN (ANALYZE, BUFFERS) DELETE FROM sales_order ...` in production "just to check the plan." Why is this dangerous? How does plain `EXPLAIN` differ? Why does even a rollback not guarantee all side effects disappeared?

### Exercise 7 — Does a Larger Pool Help?

Hikari pool size is raised from 20 to 80 connections. Throughput improves by only 2%, p99 rises from 400 ms to 1,200 ms, and lock waits triple. What do you conclude and what should you re-measure?

### Exercise 8 — Faster Writes by Turning Off `fsync`

A PostgreSQL benchmark shows write throughput jumping after disabling `fsync` and reducing commit synchronization. Can this configuration be shipped to production to meet an SLO without further consideration? Which guarantees are affected?

### Exercise 9 — Unrepresentative Workload

A QA team tests with 1,000 rows, one tenant, one user, running 500 sequential requests. Production has 50 million rows, many tenants, 20% writes, and 300 concurrent requests. Within what scope are the current benchmark findings valid? Which variables must be added?

### Exercise 10 — Measuring True Outcomes

An optimization cuts successful-request `p95` by 30%, while timeouts jump from 0.1% to 3%. Can the new version be declared faster and better? How would you define success criteria?

### Exercise 11 — High Cache Hit, Still Slow SQL

A database shows a 99.5% shared buffer hit ratio; one query reports millions of `shared_blks_hit` pages while returning only 20 rows. Does a high hit ratio prove the plan is good? What will you inspect in `EXPLAIN`?

### Exercise 12 — Estimating Queues with Little's Law

A steady workflow processes 50 requests/second with an average in-system latency of 0.4 seconds. Estimate average concurrency. Can you conclude you need exactly 20 JDBC connections?

### Suggested Answers

1. Average is `(95 × 30 + 5 × 1000) / 100 = 78.5 ms`. Inspect the tail via p95/p99/histograms and counts of very slow requests. Boundary p95 values vary with percentile definitions, so never rely on a single context-free p95.
2. Check for transactions holding connections across HTTP/CPU work, query/lock waits inflating usage duration, connection leaks, or a genuinely undersized pool under valid load. Measure Hikari usage/acquire, active/pending, borrow/return traces, `pg_stat_activity`, and DB throughput/CPU/IO. Increase the pool only when the DB has headroom and the hypothesis is confirmed.
3. `9,000 / 60 = 150 commits/s`. You cannot equate this with requests/s if a request opens multiple transactions or a transaction processes multiple business operations.
4. **No.** Percentiles do not add or average linearly. Merge aligned histogram buckets weighted by sample counts or aggregate raw latency samples across the cluster.
5. Count SQL statements/request, round-trip time, rows/bytes transferred, and mapping time. Consider DTO projection, batch fetching, aggregate queries, or controlled fetch joins; joining multiple collections can multiply rows and break pagination semantics.
6. `EXPLAIN ANALYZE` **actually runs DELETE**, removing rows, firing triggers, and creating load. Plain `EXPLAIN` normally only plans. Rollback does not necessarily reverse non-transactional side effects or sequence increments; use a test environment and a safe plan.
7. The system may be **saturated by contention**; extra connections let more transactions pile onto lock waits, increasing p99. Shrink transaction scope/hot rows and analyze lock waits, usage, and throughput under load instead of reflexively enlarging the pool.
8. **No.** It weakens durability and raises risk of inconsistent data after a crash. Preserve required ACID guarantees and optimize SQL, batching, or WAL/storage/hardware safely instead.
9. The benchmark describes only a tiny sequential workload. Add representative dataset/tenant skew, read/write mix, concurrency/arrival rate, indexes, cache state, network/storage conditions, and correctness checks under contention.
10. **Cannot be considered an overall improvement**: slow requests timed out, artificially making the successful-request distribution look better. Report both latency and error/timeout rates against SLOs; prohibit trading correctness/availability for p95 numbers.
11. **No.** The query may be scanning huge numbers of pages in RAM and discarding nearly everything. Inspect rows removed by filter, estimated vs. actual rows, scan type, joins, sorts, page counts, and suitable indexes.
12. `N ≈ 50 × 0.4 = 20` work items in the system. Do not conclude 20 JDBC connections are needed if requests wait on HTTP, queue, or hold connections for only a fraction of the time; you need **connection hold time** and acquisition rate.

## 14. Checklist for Measuring and Optimizing Persistence in Java Applications

- [ ] Define **business workload**, SLOs, and the request/transaction scope to measure.
- [ ] Separate end-to-end, pool acquire, query/fetch, mapping, and commit durations.
- [ ] Use `System.nanoTime()` or an appropriate timer for durations; use wall-clock timestamps for correlation, not adjusted clocks for elapsed intervals.
- [ ] Track **p50/p95/p99/histograms alongside throughput, errors, and timeouts**, not just averages.
- [ ] Specify exact units `requests/s`, `queries/s`, `transactions/s`, `bytes/s`; separate offered load from completed throughput.
- [ ] Never average percentiles across instances; use properly sampled histograms and defined measurement windows.
- [ ] Monitor CPU, GC, heap/direct memory, thread queues, pool active/idle/pending, and connection hold time.
- [ ] Observe DB CPU, buffer reads/hits, disk I/O, temp files, WAL/commit, lock waits, and transaction age.
- [ ] Read PostgreSQL counters using **time-window deltas**, accounting for resets and view/extension versions.
- [ ] When inspecting plans, remember `EXPLAIN ANALYZE` executes SQL; avoid side-effecting DML in production.
- [ ] Never put private IDs, SQL literals, or exception messages into public metric tags/traces.
- [ ] Benchmark with representative data, distributions, result set sizes, load, cache state, and durability/transaction settings.
- [ ] Include warm-up, steady-state, repeated runs, and control for coordinated omission.
- [ ] Verify **invariants, correctness, timeouts, and error rates** after every performance change.
- [ ] Target optimizations at measured bottlenecks; weigh index, WAL, lock, connection, and cache costs.
- [ ] Do not enlarge pools, disable durability, or drop constraints merely to mask symptoms.
- [ ] Document baseline, hypothesis, change, before/after results, and measurement limitations.

**Takeaway:** Measuring persistence performance must connect **user-experienced latency**, **completed work throughput**, and **resources actually busy or waiting**. A fast SQL statement does not guarantee a fast API; low CPU does not mean the database is unblocked; a high cache hit ratio does not prove a query is efficient. In Java, combine timers/traces, connection-pool metrics, and PostgreSQL statistics on representative workloads to find root causes, then verify optimizations **without weakening transactions, durability, authorization, or data integrity**.
