# Measuring Connection Borrow, Execution, and Result Mapping Time in JDBC

## 1. Why Break Down the Time Within a JDBC Call?

A Java API using JDBC may take 500 ms to return data, yet that **does not mean the SQL statement ran on the database for 500 ms**. The latency observed from the application can come from multiple segments:

1. **Connection acquisition (borrowing):** waiting for the pool to provide a `Connection`, or creating a physical connection when no pool is used.
2. **Query preparation and submission:** creating a `PreparedStatement`, binding parameters, sending the command, and receiving the initial response.
3. **Data retrieval (fetch/iteration):** the JDBC driver reading rows from the server, waiting on the network, and advancing the `ResultSet` cursor.
4. **Column reading and mapping:** converting JDBC data types to Java types, instantiating DTOs/entities, and adding them to a collection.
5. **Resource cleanup and follow-up processing:** closing the `ResultSet`/statement, returning the connection to the pool, running business logic, or building the HTTP response.

~~~mermaid
flowchart LR
    A[API receives request] --> B[DataSource.getConnection]
    B --> C[prepare + bind + execute]
    C --> D[ResultSet.next]
    D --> E[getXXX + create DTO]
    E --> D
    E --> F[close + return Connection]
    F --> G[Return response]
~~~

In **JDBC (Java Database Connectivity)**, `Connection`, `PreparedStatement`, and `ResultSet` are the standard APIs for Java to interact with a relational database. The driver and the database management system decide how much work happens in each call, so measuring individual segments is more practical than placing a timer around `executeQuery()` alone.

**Goal:** Build a repeatable measurement to determine whether time is being lost on connections, statement execution, or reading/mapping results, and then use that evidence to choose the next optimization step.

## 2. Timestamps and Metrics to Collect

| Metric | Start | End | Interpretation |
| --- | --- | --- | --- |
| **Borrow time** | Immediately before `DataSource.getConnection()` | Immediately after obtaining `Connection` | Time the application waits for a connection, including pool wait and possibly creating a new connection. |
| **Execute-call time** | Before `prepareStatement`, parameter binding, and `executeQuery` | Immediately when `executeQuery()` returns `ResultSet` | Time to set up and perform the initial SQL call; does not guarantee all rows have been downloaded. |
| **Time to first row** | Immediately before SQL preparation/execution | After the first `next()` returns a row | Latency from the start of the SQL call until the application sees the first row. |
| **Next/fetch time** | Before each `ResultSet.next()` | After each `ResultSet.next()` | Total time advancing the cursor; may include network waits and data decoding. |
| **Read + mapping time** | Before `getLong`, `getString`, and object creation | After adding the result object | Time spent reading columns, converting types, allocating objects, and application mapping. |
| **End-to-end JDBC time** | Before borrowing the connection | After closing all JDBC resources | Latency across the entire data-access span, including gaps and resource-closing cost. |

Keep three points in mind:

- **SQL execution time on the server differs from `executeQuery()` time on the client.** Client-side time also depends on network send/receive, the driver, and how fetching works. To inspect the server side in isolation, you need data from DBMS monitoring tools or the actual execution plan.
- **There is no completely uniform fetch/mapping boundary across all drivers.** Some drivers prefetch many rows during `executeQuery()`; others fetch in batches during `next()`; reading a column via `getXXX()` can also trigger decoding or data loading. Therefore, the metric names "Next/fetch" and "Read + mapping" describe **observable call spans** rather than guaranteeing a strict separation of CPU, database, and network time.
- **Connection borrow time does not equal physical connection creation time.** If the pool has idle connections, `getConnection()` can return very quickly; if the pool is exhausted, the measurement primarily reflects wait time.

### 2.1. Which Clock Should You Use?

Within the same Java process, use `System.nanoTime()` to compute **elapsed intervals**:

~~~java
long started = System.nanoTime();
doWork();
long elapsedNanos = System.nanoTime() - started;
double elapsedMillis = elapsedNanos / 1_000_000.0;
~~~

`System.nanoTime()` is designed for measuring elapsed time and is unaffected by system clock adjustments like `System.currentTimeMillis()`. It **does not guarantee nanosecond-accurate measurements**: actual resolution depends on the platform, and reading the clock itself has overhead. Do not use `nanoTime()` values as timestamps to compare across machines; when date-time log timestamps are needed, use a separate wall-clock timer.

## 3. Java Example: Measuring Each Stage of a Query

Suppose the system has a table `app_user(id, name)` and `DataSource` is properly configured with a JDBC driver. The example below uses **Java 17+**, imports only standard Java/JDBC APIs, and accepts a `DataSource` from the application; you do not need to choose a specific pool to use this measurement.

~~~java
import javax.sql.DataSource;
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.ResultSet;
import java.sql.SQLException;
import java.util.ArrayList;
import java.util.List;

public final class JdbcStageTimer {
    private JdbcStageTimer() {}

    public record UserRow(long id, String name) {}

    public record Metrics(
            long borrowNanos,
            long executeNanos,
            long firstRowNanos,  // -1 if the query returns no rows
            long nextNanos,
            long mappingNanos,
            long totalNanos,
            int rowCount) {}

    public record Observation(List<UserRow> rows, Metrics metrics) {}

    public static Observation measure(
            DataSource dataSource, long fromId, long toId)
            throws SQLException {

        final String sql = """
                SELECT id, name
                FROM app_user
                WHERE id BETWEEN ? AND ?
                ORDER BY id
                """;

        List<UserRow> rows = new ArrayList<>();
        long borrowNanos = 0;
        long executeNanos = 0;
        long firstRowNanos = -1;
        long nextNanos = 0;
        long mappingNanos = 0;

        long totalStarted = System.nanoTime();
        try (Connection connection = dataSource.getConnection()) {
            borrowNanos = System.nanoTime() - totalStarted;

            // Include prepare, bind, and execute in the SQL call duration.
            long queryStarted = System.nanoTime();

            try (PreparedStatement ps = connection.prepareStatement(sql)) {
                ps.setLong(1, fromId);
                ps.setLong(2, toId);

                try (ResultSet rs = ps.executeQuery()) {
                    executeNanos = System.nanoTime() - queryStarted;

                    while (true) {
                        long nextStarted = System.nanoTime();
                        boolean hasRow = rs.next();
                        long nextFinished = System.nanoTime();

                        nextNanos += nextFinished - nextStarted;

                        if (!hasRow) {
                            break;
                        }
                        if (firstRowNanos < 0) {
                            firstRowNanos = nextFinished - queryStarted;
                        }

                        long mappingStarted = System.nanoTime();

                        long id = rs.getLong(1);
                        String name = rs.getString(2);
                        rows.add(new UserRow(id, name));

                        mappingNanos += System.nanoTime() - mappingStarted;
                    }
                }
            }
        } // ResultSet, PreparedStatement, and Connection are closed.

        long totalNanos = System.nanoTime() - totalStarted;
        Metrics metrics = new Metrics(
                borrowNanos,
                executeNanos,
                firstRowNanos,
                nextNanos,
                mappingNanos,
                totalNanos,
                rows.size());

        return new Observation(List.copyOf(rows), metrics);
    }

    public static double millis(long nanos) {
        return nanos / 1_000_000.0;
    }
}
~~~

Usage once `dataSource` is available:

~~~java
JdbcStageTimer.Observation observation =
        JdbcStageTimer.measure(dataSource, 1_000L, 1_499L);

JdbcStageTimer.Metrics m = observation.metrics();

System.out.printf(
        "rows=%d, borrow=%.2f ms, execute=%.2f ms, " +
        "firstRow=%.2f ms, next=%.2f ms, map=%.2f ms, total=%.2f ms%n",
        m.rowCount(),
        JdbcStageTimer.millis(m.borrowNanos()),
        JdbcStageTimer.millis(m.executeNanos()),
        m.firstRowNanos() < 0
                ? -1.0
                : JdbcStageTimer.millis(m.firstRowNanos()),
        JdbcStageTimer.millis(m.nextNanos()),
        JdbcStageTimer.millis(m.mappingNanos()),
        JdbcStageTimer.millis(m.totalNanos()));
~~~

**How to interpret and limits of the example:**

- `borrowNanos` only measures `getConnection()`; it does not include building the `DataSource` or starting the pool.
- `executeNanos` measures statement creation, parameter binding, and calling `executeQuery()`; in this example, these sub-steps are not split because the goal is to distinguish the three main cause groups.
- `firstRowNanos` is measured **from the start of the SQL call**, so it can include `executeNanos`. This is an **overlapping metric**; do not add it to the other stages to get a total.
- `nextNanos` includes the final `next()` call that returns `false`. This value covers cursor traversal and driver-dependent fetching.
- `mappingNanos` covers `getXXX()`, instantiating `UserRow`, and adding to the `ArrayList`. `List.copyOf(rows)` runs after `totalNanos` finishes measuring because it constructs the example's return value. If you want to measure the entire repository method, place the timer at the caller layer wrapping that operation as well.
- `totalNanos` includes the resource-closing time performed by `try-with-resources`. The sum of the detailed measured stages may be smaller than `totalNanos` due to untimed segments.
- The example returns every row matching the specified ID range. On large datasets, restrict the range by business requirements or use server-side pagination; avoid unbounded loads just to benchmark.

**Note on errors:** The sample code propagates exceptions to the caller; if `getConnection()` or `executeQuery()` fails, it does not publish a successful metrics sample. In production, place instrumentation inside `try/finally` to record failure durations and classify the appropriate `outcome`, while still closing resources and preserving the exception.

## 4. Reading Measurement Results Without Confusion

Suppose a run yields the following **illustrative** numbers:

| Metric | Value |
| --- | ---: |
| Borrow connection | 3 ms |
| Prepare/bind/execute | 6 ms |
| Time to first row | 15 ms |
| Total `ResultSet.next()` call time | 24 ms |
| Column read and mapping | 8 ms |
| Total JDBC including resource cleanup | 44 ms |
| Row count | 500 |

From those numbers, you can say:

- The pool granted a connection in 3 ms in **this run**; there is no sign of heavy waiting in this single sample.
- Calling `executeQuery()` took 6 ms, but query execution and row retrieval **may not have finished** when `ResultSet` was returned.
- `next()` accumulated 24 ms; this is an important direction to investigate if the query returns many rows or the driver fetches in batches.
- `firstRow=15 ms` is measured from the start of the SQL call and **already includes `execute=6 ms`**, so do not add 15 ms to the total.
- 8 ms of mapping for 500 rows is an observation for this data context. If the row count multiplies several times, total mapping time may also grow even if each row is fast to process.

**Warning about summing durations:** `borrow + execute + next + mapping` is only an approximation of the timed segments, while `firstRow` overlaps with `execute` and `next`. Do not sum every column and conclude the stopwatch is broken. If the total fluctuates, first examine untimed intervals, actual row counts, and interference from garbage collection or other threads.

### 4.1. Distinguishing Latency and Throughput

Two queries with the same 50 ms duration where one returns 2 rows and the other returns 10,000 rows have different performance characteristics. Alongside latency, record **row count**, payload size (if safely measurable), operation type, and query count per request.

Useful diagnostic metrics:

~~~text
mapping_time_per_row ≈ mappingNanos / rowCount  (if rowCount > 0)
next_time_per_row    ≈ nextNanos / rowCount     (rough estimate)
queries_per_request  = number of query calls in one request
rows_per_request     = total rows processed by the request
~~~

Dividing by row count only helps compare similar workloads; it **does not turn next time into exact "network time per row"**. One `next()` call might fetch an entire batch of rows while subsequent calls merely read from a buffer.

## 5. Measuring in a Connection Pool Environment

`DataSource.getConnection()` on a pool (for example, HikariCP) typically returns a **logical/proxy connection**. Calling `close()` normally returns the connection to the pool for reuse. Separate three concepts:

| Measurement | Meaning |
| --- | --- |
| **Acquire/borrow latency** | The request waits until `getConnection()` returns, including waiting in the pool. |
| **Connection usage/hold time** | The interval from borrowing until returning the connection, including SQL, mapping, and Java work while still holding `Connection`. |
| **Physical connection creation** | TCP/TLS/authentication and DB session initialization time when the pool actually creates a new connection. |

A high borrow time may result from the pool running out of idle connections, connections being held too long, expensive queries, or the DB accepting new connections slowly. Looking at a single number cannot distinguish among these causes.

When observing a pool, also track the metrics exposed by the **actual pool**: total connections, active, idle, pending threads, borrow timeouts, and connection hold time. Check the metric names in the specific library/registry version you use; do not assume every pool emits the same names.

If a request performs external I/O while holding a connection, usage time may be high even when execute time is short. The fix may be **shortening the scope for which `Connection` is held**, rather than necessarily increasing the pool size. Over-sizing the pool can also increase pressure on the DB server.

## 6. Collecting Multiple Samples with Micrometer or OpenTelemetry

Timing with `System.nanoTime()` is suitable for local analysis. For ongoing monitoring, convert results into a **timer/histogram** or **trace span** with useful tags.

Example of a wrapper using Micrometer, assuming `Timer` has already been registered and is reused:

~~~java
import io.micrometer.core.instrument.Timer;
import java.sql.Connection;
import java.sql.SQLException;
import java.util.concurrent.TimeUnit;
import javax.sql.DataSource;

public static Connection borrowMeasured(
        DataSource dataSource, Timer borrowTimer) throws SQLException {
    long started = System.nanoTime();
    try {
        return dataSource.getConnection();
    } finally {
        borrowTimer.record(
                System.nanoTime() - started,
                TimeUnit.NANOSECONDS);
    }
}
~~~

The wrapper records failed borrows as well; however, if you want to know the error rate, also record a counter or an `outcome=success|failure` tag at the appropriate instrumentation layer. A `Timer` can be created during application configuration and reused; there is no need to build a new metric on every request.

With tracing, you can use spans named after logical operations such as `db.borrow`, `db.execute`, `db.iterate`, and `db.map` to see a request's path. If the system already enables automatic instrumentation for JDBC or the pool, **check existing spans/metrics first** to avoid duplicate measurement that adds overhead and confuses the data.

Tags should have bounded cardinality: **logical operation** name (`findUsers`, `loadOrders`), pool, DBMS type, success/failure outcome, and environment. **Do not use raw SQL strings containing data, literal IDs, usernames, URLs with secrets, or request IDs as labels**; they explode cardinality, waste storage, and can leak sensitive data.

### 6.1. Why Check p50, p95, and p99?

An average hides extremely slow requests. For each operation type, inspect:

- **p50 (median):** half of the samples are faster than or equal to this value.
- **p95:** roughly 95% of the samples are faster than or equal to this value; the remaining 5% are slower.
- **p99:** near the slowest tail, useful for spotting abnormal timeouts or pool contention.

Note that percentile figures require **enough samples within the observation window**, properly configured histogram export, and a homogeneous group of requests. Do not draw conclusions from the p99 of a group with only a handful of samples. Record sample count, error rate, throughput, and row count distribution together to avoid misinterpretation.

## 7. A Benchmark Process That Produces Reliable Results

A repeatable process consists of these steps:

1. **Choose a representative workload.** Fix the Java version, driver, database, schema/indexes, data, and SQL parameters; separate low-row-count and high-row-count operations.
2. **Warm up before measuring.** Let JIT, class loading, and the pool initialize during a warm-up phase. If your target is cold-start performance, measure cold start separately.
3. **Keep configuration stable.** Record pool size, query timeout, fetch size, transaction mode, TLS configuration, concurrent requests, and database load level.
4. **Collect multiple samples.** Measure per query type, across concurrency levels, alongside error rates; export latency histograms or p50/p95/p99, not just a single best run.
5. **Compare in a controlled manner.** Change **only one factor at a time**, such as fetch size, row limit, or mapping approach; re-measure with the same workload.
6. **Cross-reference with the database side.** If execute/fetch is high, inspect the query plan, scans, lock waits, I/O, buffer cache, and corresponding server metrics.
7. **Verify end-to-end impact.** An optimization that cuts mapping time but increases memory allocation—causing more GC and hurting request p99—may not be an overall system improvement.

**Warm cache vs. cold cache:** The first query may be slow due to buffer cache, page cache, statement compilation, or connection setup. Only compare results across two environments when cache conditions are explicitly recorded. Do not mix cold-start and steady-state results into a single average.

**Control fairness:** If comparing two drivers, use the same database version, JDK, workload, fetch/pool/TLS configuration, and cache state. A performance difference in one driver version does not automatically generalize to other versions or query types.

## 8. Interpreting Common Result Patterns

| Observation | Hypothesis to Test | Evidence-Based Investigation |
| --- | --- | --- |
| **High borrow p95**, low execute | Pool waiting because idle connections are exhausted; connections held too long; slow new connection creation. | Inspect active/idle/pending, timeouts, hold time; check transaction boundaries and DB connection limits. |
| **High execute-call** | Expensive query plan, lock waits, network round-trip, or server returning the first result late. | Use DB tracing/query statistics, check execution plans and lock waits; test a query returning only a few rows. |
| **Low execute but high next/fetch** | Server/driver transferring rows in batches, slow network, many rows, or unsuitable fetch size. | Count rows/bytes, test fetch sizes under the same workload, observe network and per-batch arrival times. |
| **Mapping scales up with row count** | Type conversions, object allocation, reflection, date/time formatting, LOB/JSON decoding, or GC. | Profile CPU/allocations; review `getXXX()` calls, DTOs, and number of fields read. |
| **Total much higher than sum of stages** | Significant untimed cost: close, transactions, other logic, synchronous logging, GC, or thread scheduling. | Add separate timers for missing intervals; inspect traces/profiler. |
| **High single-request latency but each query is short** | Many sequential JDBC calls (N+1 pattern), business logic/serialization, or external service calls. | Count queries/request; measure the repository method and end-to-end request. |
| **Only p99 spikes under high concurrency** | Pool contention, DB saturation, GC, or locking as load rises. | Ramp load in steps, correlate queue/pending, CPU, locks, throughput, and timeout errors. |

Do not fix issues by guessing higher `maximumPoolSize` or `fetchSize`: a single change can shift the bottleneck from the application to the DB server, increase RAM usage, or slow down a different group of queries.

## 9. Fetch Size, Data Volume, and Mapping Strategy

`PreparedStatement.setFetchSize(int)` gives a **hint** for how many rows the driver should fetch in one interaction, but actual behavior depends on the driver, DBMS, transaction, and connection properties. Do not assume calling `setFetchSize(100)` guarantees the driver will always fetch exactly 100 rows per round-trip.

~~~java
try (PreparedStatement ps = connection.prepareStatement(sql)) {
    ps.setFetchSize(100); // Hint; verify on the actual driver.
    try (ResultSet rs = ps.executeQuery()) {
        while (rs.next()) {
            // Read and process each row.
        }
    }
}
~~~

Several choices affect both fetch and mapping:

- **SELECT only the needed columns**, instead of `SELECT *`. Fewer bytes on the network and fewer values to convert.
- **Use server-side pagination/limits** with DBMS-appropriate syntax when business logic only needs a subset of results.
- **Avoid creating many intermediate objects** or using heavy reflection in large loops when a profiler confirms it is a bottleneck.
- **Stream data** when iterating large row sets and supported by the driver; understand that `ResultSet` and the transaction may stay open for the entire processing duration.
- **Be careful with LOBs and large values:** reading `getBytes()`, `getBinaryStream()`, or parsing JSON can involve I/O and large allocations; do not label all of it "CPU mapping".
- **Keep fetch size, ResultSet type, and transaction mode consistent** across benchmark runs; some drivers behave differently with streaming depending on whether auto-commit is enabled or disabled.

For example, if 200,000 rows are pulled into the application solely to count them, consider whether `SELECT COUNT(*)` (matching business conditions) can be used instead of optimizing the Java loop. Measuring deliberately to understand **how much data actually needs to be transferred** is just as important as mapper speed.

## 10. Measurement Mistakes That Lead to Wrong Conclusions

### 10.1. Measuring Only `executeQuery()`

~~~java
long start = System.nanoTime();
ResultSet rs = ps.executeQuery();
long sqlMillis = (System.nanoTime() - start) / 1_000_000;
// Rows are read elsewhere without being timed.
~~~

This snippet only reflects the time to return the `ResultSet`. With drivers that fetch lazily, most query time can show up in `rs.next()`/`rs.getXXX()`. The fix is to keep the timer running until **results have been fully read**, then break it down further if needed.

### 10.2. Timing Every Row While Forgetting Instrumentation Overhead

Two `nanoTime()` calls, updating counters, and logging on every row can skew measurements when mapping is very fast. For initial investigation, time the **entire loop**:

~~~java
long started = System.nanoTime();
int count = 0;
while (rs.next()) {
    consumeRow(rs);
    count++;
}
long iterationAndMappingNanos = System.nanoTime() - started;
~~~

Only after confirming the loop is significant should you enable detailed `next` and `mapping` timing on a **small percentage of requests** to pinpoint the component. Never log every row in production. Fine-grained timing also makes instrumented requests not strictly equivalent to uninstrumented ones.

### 10.3. Failing to Measure or Close When Exceptions Occur

A `getConnection()` call that times out can produce the **most important slow sample**, yet code that records metrics only on the success path misses it. Use `try/finally` to record elapsed time and classify failures; use `try-with-resources` to properly close `ResultSet`, `Statement`, and `Connection`. Missing `close()` can exhaust the pool and distort every subsequent benchmark run.

### 10.4. Blaming the JDBC Driver for All Latency

Slow `executeQuery()` can stem from **lock waits**, SQL missing an index, or an overloaded server. Slow `getConnection()` can come from pool exhaustion caused by long transactions in the application. Slow `getString()` can be due to large data transfers or GC. The driver is only **one component** on the path; examine DBMS, pool, JVM, and network metrics before concluding you need to swap drivers.

### 10.5. Measuring SQL Time While Ignoring Transactions and Requests

A single request might execute 100 small queries. At 2 ms each, total JDBC time can be large even though no individual statement looks slow. When optimizing an API, add timers around the **entire repository/service/request** and record query count per request. If queries run inside a long transaction, measure connection hold time and locks as well to understand system pressure.

## 11. Practice Exercise: Finding Why a Request Jumped from 70 to 400 ms

Suppose the `loadCustomers` operation used to take 70 ms but now takes 400 ms under high load. You can proceed as follows:

1. **Establish a baseline:** collect at minimum operation name, row count, borrow/execute/next/map/total times, queries per request, and sample count over the same data range.
2. **Measure at low and high load:** keep SQL, data, DBMS, driver, JDK, and configuration unchanged, increasing only concurrent requests; observe p50/p95 and timeout rate.
3. **If borrow spikes:** correlate pool pending/active/hold time; check where connections are held beyond DB access time.
4. **If execute rises:** correlate with locks, query plans, server CPU/I/O, and DBMS execution time.
5. **If next/map rises:** compare row counts and bytes; verify whether data/transfer volume grew, fetch size changed, or column reading changed.
6. **Test a single change:** for instance, reduce returned columns or shorten connection hold time; re-measure p95, throughput, error rate, GC, and business output.
7. **Document the decision:** save before/after metrics, driver version, pool config, SQL/query ID, DB version, and benchmark conditions so results are reproducible.

A minimal report can follow this structure:

~~~text
operation=loadCustomers
dbms=PostgreSQL
java=17
driver=<artifact-version>
concurrency=20
rows=500
samples=1000
borrow_p50=...
borrow_p95=...
execute_p95=...
next_p95=...
mapping_p95=...
jdbc_total_p95=...
timeout_count=...
notes=...
~~~

The values are placeholders to fill with collected data; never extrapolate a percentile from a single run or sum per-stage percentiles to claim a "total p95".

## 12. Checklist Before Drawing Conclusions on JDBC Performance

- [ ] Measured from **before `getConnection()`** until **after all results are read**, including total end-to-end JDBC duration.
- [ ] Separated at least **borrow**, **prepare/execute**, **ResultSet iteration**, and **mapping**; understood which boundaries depend on the driver.
- [ ] Counted **row count**, queries per request, and tracked timeout/error metrics.
- [ ] Used `System.nanoTime()` for elapsed time, included warm-up, and collected enough samples.
- [ ] Evaluated p50/p95/p99 within the **same workload type**, inspecting pool, JVM, and DBMS.
- [ ] Compared in an environment/configuration close to production; accounted for cache state and concurrency.
- [ ] Preserved cleanup on all branches, without exposing SQL containing secrets or user data in exported metrics.
- [ ] Re-verified **end-to-end** performance after optimization, including errors and resource usage.

**Key takeaway:** To optimize JDBC based on evidence, measure **connection acquisition time**, **SQL call time**, **row iteration/fetch time**, and **result read/mapping time** as distinct phases. Then cross-reference them with the pool, database, JVM, and network. Observed stages show **what is slow in the application**; confirming the root cause requires corroborating evidence from the corresponding component.
