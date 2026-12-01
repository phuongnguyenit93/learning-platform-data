# Measuring JDBC and Separating Connection Acquisition, Execution, and Result Reading Times

## Learning Objectives

After this lesson, you can:

- Describe the lifecycle of a JDBC operation from the moment the application requests a connection until it finishes reading results and returns the connection to the pool.
- Measure connection acquisition wait time, execute-call time, ResultSet consumption time, and commit/release time separately.
- Explain why `executeQuery()` time does not always equal database SQL execution time.
- Distinguish client time, server time, network time, pool wait time, and data mapping overhead.
- Use percentile metrics and query fingerprints to pinpoint bottlenecks in Java applications.
- Combine JDBC instrumentation with execution plans and connection pool metrics to verify optimizations.

## 1. Why Separate Timings in JDBC?

A Java API calling a database can be slow for many different reasons: waiting for a connection in the pool, opening a physical connection, sending the statement over the network, the database planning and executing the SQL, transmitting result rows back, the driver decoding data, the application mapping the ResultSet into objects, or a transaction commit waiting for a log flush.

If you only measure the total duration of a repository method, you know the operation is slow, but not which part takes the time. If you only measure `executeQuery()`, you may also miss the time spent reading rows because the driver might fetch results in batches or buffer them entirely.

The scope of DATABASE_PERFORMANCE focuses on workload measurement, execution plans, statistics, and data access mechanisms. For Java applications, you need to correlate JDBC-layer metrics with database metrics to distinguish pool wait, network, server execution, and result processing times.

A useful measurement should answer:

- How long does the application wait to acquire a connection?
- How long does it take from calling execute until the driver returns control?
- How long does it take to read the entire ResultSet and convert it into application data?
- How long does the transaction commit take?
- How many rows are read, how many SQL statements are sent, and how many database calls are made?
- Does the latency come from a few queries or from application-wide pool/concurrency contention?

## 2. Lifecycle of a JDBC Operation

A typical query flow can be divided into the following stages:

```text
Application starts operation
          |
          v
DataSource.getConnection()
          |
          v
Pool wait / physical connection creation / authentication
          |
          v
Create PreparedStatement and bind parameters
          |
          v
executeQuery() / execute()
          |
          v
Server processing + network + driver receiving results
          |
          v
ResultSet.next() / getXxx() / object mapping
          |
          v
COMMIT (if explicit transaction)
          |
          v
Close ResultSet/Statement
          |
          v
Connection.close() returns connection to pool
          |
          v
Operation complete
```

This is a measurement model; not every driver executes these steps completely separately. A driver might buffer data right inside `executeQuery()`, or only fetch additional data when the application calls `ResultSet.next()`. Therefore, client-side timer boundaries reflect the duration of the measured API call and do not always cleanly isolate server work.

## 3. Defining the Time Intervals

### Connection Acquisition Time

Measured from calling `DataSource.getConnection()` until a usable `Connection` is received.

With a connection pool, this interval may include:

- Time spent waiting for an idle connection to be returned to the pool.
- Time for the pool to create a new physical connection when below maximum capacity.
- DNS, TCP handshake, TLS handshake, and authentication if a new connection must be opened.
- Session initialization or setting certain connection properties.

When the pool already has an idle connection, acquisition time is primarily the overhead of borrowing the connection and internal synchronization. When the pool is exhausted, wait time can spike sharply even if the database still executes SQL quickly.

For deeper analysis, distinguish pool borrow wait from physical connection creation. A single aggregate acquisition metric cannot tell you for sure whether latency comes from waiting on the pool or opening new connections; use pool metrics/events to separate the two cases.

### Execute-Call Time

Measured from right before `executeQuery()`, `executeUpdate()`, or `execute()` until the method returns or throws an error.

This interval may include:

- Sending the request through the driver and network.
- Parsing, binding, planning, or looking up a cached plan on the server.
- Database execution time sufficient to return initial data.
- Driver buffering part or all of the result set.
- Waiting on network fetches if the driver needs to receive data before returning.

Therefore, execute-call time is the duration of the JDBC call from the client side. It is not a pure measurement of server execution time.

### ResultSet Reading and Consumption Time

Measured from the start of iterating over the ResultSet until all required rows are read and mapping is complete.

This interval may include:

- Calls to `ResultSet.next()` and fetching additional batches from the server.
- Transmitting data over the network per fetch.
- Driver type conversion and value decoding.
- Application calls to `getLong`, `getString`, `getTimestamp`, or corresponding getters.
- Mapping each row into a DTO/entity and any processing inside the loop.

If the driver already buffered the entire result during the execute-call, reading time may be short. If the driver uses a cursor or fetches in batches, reading time may contain most of the network transfer and subsequent server fetches.

### Commit and Release

With explicit transactions, commit may wait for the database to flush logs according to its durability mode. Measuring commit separately helps detect cases where SQL executes quickly but transaction confirmation is slow.

`Connection.close()` in a pooled application usually returns the connection to the pool rather than closing the underlying socket or physical session. Close/release time is typically small, but if there is a session reset, rollback of an unfinished transaction, or validation, it can become significant.

## 4. Measuring with a Monotonic Clock in Java

Use `System.nanoTime()` to measure time intervals. This is a monotonic clock suitable for elapsed time; do not use `System.currentTimeMillis()` for measuring duration because the wall clock can be adjusted.

The following example measures acquisition, execute-call, and result reading separately:

```java
long requestStart = System.nanoTime();
long acquireNanos = 0L;
long executeCallNanos = 0L;
long resultConsumeNanos = 0L;
long rowsRead = 0L;

try (Connection connection = dataSource.getConnection()) {
    long acquiredAt = System.nanoTime();
    acquireNanos = acquiredAt - requestStart;

    String sql = """
        SELECT order_id, customer_id, total_amount
        FROM orders
        WHERE customer_id = ?
        ORDER BY created_at DESC
        """;

    try (PreparedStatement statement = connection.prepareStatement(sql)) {
        statement.setLong(1, customerId);

        long executeStart = System.nanoTime();
        try (ResultSet rs = statement.executeQuery()) {
            long executeReturnedAt = System.nanoTime();
            executeCallNanos = executeReturnedAt - executeStart;

            long consumeStart = System.nanoTime();
            while (rs.next()) {
                long orderId = rs.getLong("order_id");
                long customer = rs.getLong("customer_id");
                BigDecimal amount = rs.getBigDecimal("total_amount");
                mapOrder(orderId, customer, amount);
                rowsRead++;
            }
            resultConsumeNanos = System.nanoTime() - consumeStart;
        }
    }
}

long totalNanos = System.nanoTime() - requestStart;
recordJdbcTimings(
    acquireNanos,
    executeCallNanos,
    resultConsumeNanos,
    totalNanos,
    rowsRead
);
```

This is an illustrative example of timer placement. In production code, you must handle exceptions, record errors, and ensure metrics are emitted even when the operation fails. `mapOrder` is a hypothetical application function; its mapping time is included in `resultConsumeNanos`.

### Units and Conversion

`System.nanoTime()` returns a relative nanosecond count. You can convert it to milliseconds when recording metrics:

```java
double millis = nanos / 1_000_000.0;
```

Keep nanosecond precision in intermediate calculations, but do not interpret this to mean the measurement system has physical accuracy down to individual nanoseconds. Actual resolution and overhead depend on the JVM, OS, and hardware.

## 5. Do Not Mechanically Sum Nested Timers

In the example above, `executeCallNanos` and `resultConsumeNanos` are measured sequentially. Their sum together with acquisition may approximate the total operation, yet other intervals such as statement preparation, mapping, commit, or close were not measured separately.

If a parent timer wraps child timers, do not add both into a total because that double-counts time. For example:

```text
total request:       |--------------------------------------|
connection acquire:  |----|
execute call:             |----------|
result consume:                      |----------------|
commit:                                                |---|
```

Define metrics clearly:

- `jdbc.connection.acquire`: time spent waiting on `getConnection()`.
- `jdbc.statement.execute`: time spent calling the execute API.
- `jdbc.result.consume`: time spent iterating the ResultSet and mapping.
- `jdbc.transaction.commit`: time spent on explicit commit.
- `jdbc.connection.release`: time spent returning the connection to the pool.
- `jdbc.operation.total`: time from operation start to completion.

Do not deduce `server_execution = execute_call - network` because network, buffering, and driver behavior are not measured independently by client timers.

## 6. Separating Pool Wait from Opening Physical Connections

A connection pool like HikariCP manages a set of physical connections that the application borrows and returns. When calling `getConnection()`, the application may:

1. Immediately receive an idle connection.
2. Wait for a connection currently used by another request to be returned.
3. Wait for the pool to create an additional connection if below maximum and able to open one.
4. Wait until timeout when the pool is exhausted and no connection is returned.

Metrics to monitor alongside acquisition latency:

- Active connections: number of connections currently borrowed.
- Idle connections: number of idle connections in the pool.
- Pending/waiting threads: number of requests waiting for a connection.
- Total connections: total connections currently open.
- Connection creation rate and creation time.
- Acquisition timeout and timeout count.
- Connection usage duration: how long the application holds a connection.

If acquisition p95 rises while active connections hit maximum and pending threads increase, the pool is likely saturated. If the pool has idle connections yet acquisition is still slow, investigate internal pool locks, validation, DNS, or driver behavior.

### Pool Too Small vs. Pool Too Large

A pool that is too small can force requests to wait for connections even when the database still has spare capacity. A pool that is too large can push too many concurrent sessions onto the database, increasing memory usage, context switching, lock contention, and CPU scheduling overhead.

Pool sizing should be based on database capacity, number of application instances, number of workers, connection hold time, and required concurrency. If you have 12 instances each with a max pool of 30, the database can receive up to 360 connections from that application alone; you must add workers, admin tools, schedulers, and other services to the total.

Do not increase pool size simply because acquisition latency is high. First check whether the database is saturated on CPU, I/O, or locks. Adding connections to an already saturated database can worsen execute times and p99.

## 7. Measuring Execute-Call Time Properly

Measure directly around the JDBC call:

```java
long start = System.nanoTime();
try (ResultSet rs = statement.executeQuery()) {
    long elapsed = System.nanoTime() - start;
    metrics.recordExecuteCall(elapsed);
    // Read ResultSet in a separate step
}
```

In this example, `executeQuery()` returns before ResultSet reading begins. However, the driver may already have received or buffered a significant amount of data during method execution. With other drivers, execute may return when only part of the result is ready.

Therefore, explicitly name the metric `execute-call`, not `database-time`, unless you have a corresponding server-side measurement.

### Statement Preparation and Parameter Binding

Time spent creating a `PreparedStatement`, binding parameters, and closing the statement can be measured separately if needed. However, avoid splitting too finely upfront if instrumentation overhead is high or the numbers do not drive decisions.

PreparedStatement can help reuse statements and bind values safely. However, a JDBC prepared statement does not guarantee that every DBMS will always use a server-side prepared plan; behavior depends on the driver, configuration, and engine.

### Caching and First-Run Effects

The first run may include parsing, planning, loading metadata, opening a connection, or cache misses. Subsequent runs may hit the plan cache, statement cache, buffer cache, or connection pool.

Measure warm-up and steady state separately. If you only measure the first run, you may mistake initialization overhead for steady-state execution cost. If you only measure after warm-up, you may miss cold-start costs that matter for infrequently executed workloads.

## 8. Measuring ResultSet Reading Time and Row Count

ResultSet consumption should be measured alongside row count and estimated bytes. A query that takes 20 ms to execute but reads 100,000 rows in 800 ms has a very different profile from a query that executes in 400 ms and returns 10 rows.

Useful metrics:

- Number of rows returned.
- Time from the first row to the last row.
- `ResultSet.next()` time if separation is needed.
- Time spent calling getters and mapping DTOs/entities.
- Estimated result size or bytes received over the network if exposed by the driver/proxy.
- Number of fetch round trips or fetch batches if observable.

### Separating Fetch from Mapping

If you need to know whether time is spent in network/driver vs. mapping logic, you can measure both parts inside the loop:

```java
long fetchAndReadStart = System.nanoTime();
long mappingNanos = 0L;
long rows = 0L;

while (rs.next()) {
    long mappingStart = System.nanoTime();

    OrderDto dto = new OrderDto(
        rs.getLong("order_id"),
        rs.getBigDecimal("total_amount")
    );
    output.add(dto);

    mappingNanos += System.nanoTime() - mappingStart;
    rows++;
}

long consumeNanos = System.nanoTime() - fetchAndReadStart;
```

`consumeNanos` includes `next()`, getters, mapping, and fetch time performed by the driver. `mappingNanos` is nested inside it, so do not add these two metrics together. This is an approximation; getters can also trigger data conversion or decoding.

Do not create a per-row timer on every request if measurement overhead is significant. Enable detailed breakdown via sampling, per endpoint, or in benchmarks.

## 9. Fetch Size, Cursors, and JDBC Driver Buffering

JDBC `Statement.setFetchSize()` is a hint to the driver for how many rows to retrieve per fetch. It is not a standard guarantee that every driver will use a server-side cursor or fetch that exact number of rows.

```java
try (PreparedStatement ps = connection.prepareStatement(sql)) {
    ps.setFetchSize(500);
    ps.setLong(1, customerId);

    try (ResultSet rs = ps.executeQuery()) {
        while (rs.next()) {
            // process each row
        }
    }
}
```

The effect of fetch size depends on the driver and configuration:

- Some drivers buffer the entire result by default; execute-call may absorb most of the transfer cost.
- Some drivers support cursors or batched fetching; `ResultSet.next()` may wait on the network when the next batch is needed.
- Some drivers require disabling auto-commit or specific configuration before using cursor streaming.
- A fetch size that is too small increases round trips; too large increases client memory usage and data per fetch.

For example, PostgreSQL JDBC has specific conditions for cursor-based fetching, where auto-commit and fetch size must be configured appropriately. MySQL Connector/J has different streaming/cursor modes controlled by driver properties. Read the documentation for your exact driver version instead of assuming `setFetchSize()` always enables streaming.

### Choosing a Fetch Size

Choose fetch size based on:

- Average row count and size per row.
- Application RAM and number of concurrent read queries.
- Round-trip latency between app and database.
- The driver's data buffering behavior.
- How long cursors, connections, and transactions are held.

A large fetch size can reduce round trips but increases memory footprint and connection hold time. For large datasets, streaming reduces client memory but can hold transactions/snapshots and connections open longer.

## 10. Transaction Commit as a Separate Interval

In auto-commit mode, each statement is usually committed automatically according to driver and database behavior. If an application needs atomicity across multiple statements, use an explicit transaction and measure commit separately.

```java
long commitNanos = 0L;

connection.setAutoCommit(false);
try {
    updateOrder(connection, orderId);
    insertAudit(connection, orderId);

    long commitStart = System.nanoTime();
    connection.commit();
    commitNanos = System.nanoTime() - commitStart;
} catch (SQLException e) {
    connection.rollback();
    throw e;
}
```

Commit latency can be affected by log flush, group commit, replication acknowledgement, storage latency, and transaction size. A statement may execute quickly yet commit slowly due to the durability path.

Measuring commit separately helps correlate with WAL/redo/transaction log metrics. Do not weaken commit durability or disable synchronous durability just to make metrics look better if business requirements demand durable commits.

For multi-statement transactions, record both total transaction duration and individual execute durations. Total connection/transaction hold time can impact the pool and lock contention even when each individual SQL statement is fast.

## 11. Distinguishing Client Time from Server Execution

Client timers cannot accurately separate server execution, network, and driver overhead on their own. To find server-side cost, correlate with database metrics:

- Query fingerprint or normalized SQL.
- Call count and total execution time.
- Execution plan and estimated/actual rows.
- Logical reads, physical reads, and buffer hits.
- CPU time, elapsed time, and wait events.
- Lock waits, I/O waits, memory grants, or spills.
- Rows returned and bytes transferred if available.

### PostgreSQL

`pg_stat_statements` can provide call counts, total/mean time, and block metrics per query fingerprint when the extension is installed and enabled. `EXPLAIN (ANALYZE, BUFFERS)` lets you inspect actual rows, loops, and buffer activity for a specific query.

### MySQL

Performance Schema statement events and statement digests help summarize time, call count, rows examined, rows sent, and waits by statement. `EXPLAIN ANALYZE` in supported versions provides actual execution metrics for a query.

### SQL Server

Query Store, actual execution plans, `SET STATISTICS IO, TIME ON`, and DMVs help correlate queries with CPU, duration, logical reads, waits, and plan changes.

Server-side metrics define timing differently across products. For example, elapsed time may include server waits; CPU time excludes wait time. Do not directly compare columns with similar names without understanding how they are measured.

## 12. Correlating Requests, JDBC Spans, and Query Fingerprints

To tie a Java request to a database query, you need a correlation identifier. You can use a trace ID, span ID, request ID, or normalized query fingerprint.

A trace might look like:

```text
HTTP request
  |
  +-- service method
       |
       +-- connection acquire
       |
       +-- JDBC execute
       |       +-- database query fingerprint
       |
       +-- ResultSet consume
       |
       +-- transaction commit
       |
       +-- connection release
```

Traces help reveal endpoints issuing many sequential queries, N+1 repeated queries, connection pool waits, or CPU-heavy result mapping.

Do not log or trace raw SQL containing literals, sensitive parameter values, access tokens, or personal data. Use fingerprints or normalized SQL, enforce length limits, and apply telemetry security policies.

## 13. Percentile Statistics Instead of Averages Alone

Averages can hide very slow requests. For example, 99 requests taking 10 ms and one request taking 1,000 ms yield an average near 20 ms, yet the user hitting the slow request still experiences a full second.

You should track:

- p50: typical median latency.
- p90/p95: the slower portion relative to most requests.
- p99/p99.9: tail latency.
- Maximum: useful for investigation, though sensitive to outliers.
- Throughput and error/timeout rate in the same window.

Percentiles require sufficient sample size and an appropriate time window. For high-cardinality metrics, avoid creating a time series per user ID or order ID. Group by endpoint, query fingerprint, database, pool, or operation type.

### Histograms and Timers

Timers/histograms allow percentile aggregation in metrics backends. Across multiple application instances, histograms can be merged by bucket; do not average per-instance p95 values to compute a system-wide p95.

Measure acquisition, execute-call, result-consume, and commit separately with the same base tag set for comparison. Also track the total operation to verify whether overall latency improves.

## 14. Detecting N+1 and Repeated Queries from JDBC Metrics

If a request executes 1 list query and N calls to the same query fingerprint, execution counts scale with row count. JDBC instrumentation can detect:

- Queries per request.
- Call counts per fingerprint.
- Total execute time by fingerprint.
- Rows returned per call.
- Connection acquisition count and connection hold time.

For example, a request returning 100 orders issues 101 queries: one for the order list and 100 to look up customers. Even if each query takes only 2 ms, total round trips and server overhead can be substantial.

Improvements may include JOINs, ORM fetch joins, batch loading by ID set, DataLoader, or request-scoped caching. Always check cardinality and avoid row multiplication when joining one-to-many relationships.

Do not just count queries. A request with 2 queries where the second scans 10 million rows can cost more than 100 point-lookup queries. Combine query count with execution time, rows examined, rows returned, and execution plans.

## 15. ORMs and Repository Layers Can Hide JDBC Cost

JPA/Hibernate or repository frameworks can emit SQL beyond statements written directly in services:

- Lazy loading triggers extra queries when getters are called.
- Flushing can emit SQL at commit time or before another query.
- Batch fetching and JDBC batching depend on configuration.
- Entity hydration, dirty checking, and persistence context consume CPU/RAM.
- Transaction interceptors may open/commit transactions outside the measured method.

If you only measure a repository method, you may miss when ORM flushing or mapping occurs in another layer. Use a JDBC proxy/instrumentation or tracing datasource to observe actual statements, while avoiding double-counting with existing instrumentation.

With Hibernate, statistics and SQL logging can help investigate query counts, entity fetches, and batching; weigh overhead and sensitive data exposure before enabling detailed SQL logging in production.

## 16. Wrapper Example Around DataSource

In large systems, you should not manually write timers around every SQL statement. Use a datasource proxy, JDBC instrumentation, or OpenTelemetry instrumentation to emit spans for acquire, statement, and result set.

A minimal wrapper can measure connection acquisition time:

```java
public final class TimedDataSource implements DataSource {
    private final DataSource delegate;
    private final Timer connectionAcquireTimer;

    public TimedDataSource(DataSource delegate, Timer timer) {
        this.delegate = delegate;
        this.connectionAcquireTimer = timer;
    }

    @Override
    public Connection getConnection() throws SQLException {
        long start = System.nanoTime();
        try {
            return delegate.getConnection();
        } finally {
            connectionAcquireTimer.record(
                System.nanoTime() - start,
                TimeUnit.NANOSECONDS
            );
        }
    }

    @Override
    public Connection getConnection(String user, String password)
            throws SQLException {
        long start = System.nanoTime();
        try {
            return delegate.getConnection(user, password);
        } finally {
            connectionAcquireTimer.record(
                System.nanoTime() - start,
                TimeUnit.NANOSECONDS
            );
        }
    }

    // Remaining DataSource methods delegate to the underlying object.
}
```

This is an illustrative skeleton, not a complete implementation of the `DataSource` interface. In production, delegate all methods, handle unwrap/wrapper behavior, and follow logging and exception contracts. The timer records both successful and failed attempts; you may want a separate metric for acquisition timeouts.

Full measurement of execute and ResultSet requires proxying `Connection`, `Statement`, and `ResultSet`, or using a proven instrumentation library. Avoid writing complex custom proxies if your framework already provides compatible tooling.

## 17. Metric Design and Avoiding Observation Overhead

Instrumentation consumes CPU and allocations and can alter the latency it measures. Some principles:

- Use `nanoTime()` and avoid string formatting on hot paths.
- Use histograms/timers with bounded tag cardinality.
- Do not log every row or every successful execution at INFO level.
- Sample traces for high-volume workloads; keep aggregated metrics for all requests.
- Measure overhead by benchmarking with instrumentation enabled and disabled.
- Record metrics on exceptions, timeouts, and cancellations as well.
- Avoid heavy lock synchronization inside metric callbacks.
- Do not store raw SQL or sensitive parameters without protection policies.

Metrics should include tags like operation, query fingerprint, datasource, database role, and outcome. Avoid tags whose values vary per request—such as customer ID, email, or order ID—as they cause cardinality explosion.

## 18. Benchmarking to Isolate Each Stage

To measure accurately, prepare a workload and run targeted scenarios:

1. **Warm pool:** pool already has idle connections; measure acquisition without contention.
2. **Saturated pool:** increase concurrency to observe pending threads and acquisition p95.
3. **New physical connection:** separately measure connection creation time during pool expansion or cold start.
4. **Small result:** query returning a few rows to focus on execute-call and server work.
5. **Large result:** query returning many rows to measure fetch, network, and mapping.
6. **Heavy mapping:** use the same data but increase DTO/entity processing to identify app-side CPU.
7. **Transaction commit:** compare execute and commit latency under the same durability mode.
8. **Realistic concurrency:** run at production concurrency to expose pool, CPU, I/O, and lock bottlenecks.

Keep data, parameters, plans, cache state, driver version, pool size, network path, and database configuration constant when comparing. Separate warm-up from measurement and collect enough samples for reliable percentiles.

## 19. Workflow for Investigating a Slow JDBC API

1. **Measure total request.** Identify endpoint, p50/p95/p99, throughput, and error rate.
2. **Isolate connection acquisition.** Check pool active/idle/pending counts, timeouts, and connection creation.
3. **Isolate execute-call.** Attach query fingerprints and record call counts, statement types, and outcomes.
4. **Measure ResultSet consumption.** Record rows read, fetch/consume duration, and mapping cost.
5. **Measure commit and release.** Identify log flush time, transaction duration, and connection return time.
6. **Correlate server metrics.** Inspect query stats, actual plans, rows examined, buffer reads, CPU, and wait events.
7. **Correlate network and app CPU.** Check RTT, bytes, retransmissions, allocations, and GC if result processing is slow.
8. **Identify the primary cause.** Pool starvation, server execution, I/O, network, result size, or mapping.
9. **Test one change.** Optimize query/index, reduce rows/columns, adjust fetch size, pool, or mapping based on evidence.
10. **Re-measure the full flow.** Verify both endpoint latency and each stage, not just the SQL timer.

## 20. Example Profile Interpretation

Suppose an API has the following p95 profile:

| Stage | p95 Before Optimization | Approximate Share |
| --- | ---: | ---: |
| Connection acquisition | 180 ms | 18% |
| Execute call | 90 ms | 9% |
| ResultSet reading and mapping | 620 ms | 62% |
| Commit and release | 30 ms | 3% |
| Other request processing | 80 ms | 8% |

The profile shows most time is spent reading results and mapping. If you only optimize the execution plan to cut execute-call from 90 ms to 45 ms, total request time drops only slightly.

Inspect row count returned, fetch size, bytes transferred, getters, object allocation, and GC. If the API only needs 20 rows but the query returns 20,000 rows and filters in Java, pushing filters and LIMIT down to SQL can cut network, driver, and mapping costs.

In another case, acquisition p95 is 300 ms and pending threads rise while execute and result consumption are both low. Investigate pool sizing, connection leaks, transactions holding connections too long, or the database receiving too many sessions.

Do not add stage p95 values to derive an exact total p95: percentiles for each stage can come from different requests. To know total p95, measure total operation directly or analyze per-request traces.

## 21. Common Mistakes

- **Calling execute-call time database execution time.** Client timers can include network and driver buffering, or exclude full result fetching.
- **Not measuring connection acquisition.** Pool wait can account for most of the latency.
- **Assuming `Connection.close()` closes the socket.** With a pool, close usually returns the connection to the pool.
- **Measuring only `executeQuery()` and ignoring ResultSet.** Large results can spend most of their time in fetch and mapping.
- **Treating `setFetchSize()` as a streaming guarantee.** Behavior depends on the driver and configuration.
- **Summing parent and child timers.** This can double-count time.
- **Using `currentTimeMillis()` to measure duration.** Wall clocks can be adjusted; use `nanoTime()`.
- **Looking only at averages.** Tail latency p95/p99 better reflects pool waits and slow fetches.
- **Increasing pool size when acquisition is slow without checking the database.** A larger pool can saturate the server.
- **Not counting queries per request.** N+1 can drive up total round trips even when individual queries are fast.
- **Logging raw SQL and sensitive parameters.** Telemetry can leak data or cause high cardinality.
- **Comparing two measurements under different conditions.** Different cache, concurrency, driver, plan, and data invalidate conclusions.

## 22. Pre-Optimization JDBC Checklist

- [ ] Have a total operation timer using a monotonic clock.
- [ ] Measured `DataSource.getConnection()` separately.
- [ ] Separated pool wait from physical connection creation where possible.
- [ ] Measured execute-call around the JDBC API with accurately named metrics.
- [ ] Measured ResultSet iteration time, row count, and mapping.
- [ ] Measured commit for explicit transactions.
- [ ] Tracked active/idle/pending connections, timeouts, and usage duration.
- [ ] Verified fetch size and buffer/cursor behavior for the exact driver.
- [ ] Safely linked requests to query fingerprints or trace IDs.
- [ ] Correlated with server-side query stats and execution plans.
- [ ] Have p50/p95/p99, throughput, and error rate over the same window.
- [ ] Did not double-count nested timers or label client timers as server time.
- [ ] Evaluated instrumentation overhead and cardinality.
- [ ] Re-benchmarked the end-to-end flow under representative concurrency.

## Conclusion

Effective JDBC measurement requires separating connection acquisition, execute-call, ResultSet reading and mapping, commit, and returning the connection to the pool. `executeQuery()` only tells you the duration of the client call; drivers can buffer results or fetch in batches, so remaining read time varies with configuration. Use `System.nanoTime()`, record row counts and query fingerprints, monitor pool active/idle/pending metrics, and correlate with execution plans, server-side query statistics, network, and app CPU. Measuring percentiles alongside throughput on representative workloads shows whether to optimize the pool, SQL, fetch strategy, or mapping—rather than speeding up an isolated piece of code.
