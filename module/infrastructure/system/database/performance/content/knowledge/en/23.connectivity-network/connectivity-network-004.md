# Distinguishing Connection Acquisition Wait Time from SQL Execution Time

## Why separate connection acquisition time and SQL execution time?

An API querying a database can respond slowly even when the SQL query runs fast. For example, the database finishes the query in 20 ms, yet the request takes 500 ms before receiving the result. If the operations team looks only at SQL execution time, they may wrongly conclude the database has no issue and miss the real cause: the application had to wait for the connection pool to grant a connection.

Conversely, connection acquisition time may be very low while the request is still slow because SQL execution takes a long time, waits on locks, transfers many rows over the network, or the application takes too long processing results. To optimize effectively, end-to-end duration must be broken down into separately measurable phases.

A typical request may go through:

1. Waiting to acquire a connection from the pool.
2. If the pool must open a new connection, performing DNS lookup, TCP handshake, TLS handshake, and authentication.
3. Sending the statement through the driver and network.
4. Database parsing, planning if needed, executing, and waiting on resources.
5. Returning metadata and result rows over the network.
6. Driver fetching the data; application mapping and processing the results.
7. Application closing or returning the connection to the pool.

These phases may overlap or be implemented differently by the driver. Some APIs measure execute to include the round-trip to the server and receiving the first batch of results; fetching the rest is measured separately. Some tools record only the total time from sending the command until reading all results. Therefore, you must know the exact start and end points of each metric.

In database performance tuning, distinguish:

- **Connection acquisition time:** time from when the application requests a connection until it receives one from the pool or connection creation mechanism.
- **Physical connection establishment time:** time to create a new connection to the database, including network and authentication steps.
- **SQL client elapsed time:** client-observed time from calling execute until completion of the measured portion; may include network round-trip, server processing, and part or all of fetching.
- **Database execution time:** time the database engine spends executing work according to the DBMS's measurement model.
- **Result fetch/transfer time:** time to fetch and transfer all result rows to the application.
- **Request end-to-end time:** total request time at the application layer, including non-database work.

A single aggregate metric does not reveal which phase dominates. This lesson shows how to break down latency, read connection pool metrics, correlate application telemetry with the database, diagnose pool exhaustion, and tune timeouts/concurrency based on measurement.

## Connection lifecycle in the application

### What does a connection pool do?

Opening a physical connection to a database is costly: resolving the hostname, establishing TCP, negotiating TLS if enabled, authenticating, initializing the session, and configuring session state. If the application creates and closes a physical connection for every request, this overhead can become large and create unnecessary load on the database.

A connection pool keeps a set of open connections for reuse. When a request needs the database, it borrows an idle connection; upon completion, the connection returns to the pool. A pool typically manages:

- Minimum and maximum connection counts.
- In-use and idle connections.
- Requests waiting for a connection.
- Connection acquisition wait time.
- Physical connection creation time.
- Validation of whether a connection is still usable.
- Idle duration, lifetime, and eviction policies.
- Timeouts and mechanisms to detect connections held too long.

A pool does not give the database infinite processing capacity. It caps concurrent sessions and reuses connections. If concurrent requests exceed available connections, requests wait. If the pool is too large, the database may have to handle too many simultaneous sessions and transactions, increasing context switching, lock contention, memory usage, and queuing.

### Borrowing from a pool is not the same as opening a TCP connection

When the application calls `getConnection` or an equivalent API, measured duration can cover several cases:

- **Pool has an idle connection:** grabs the connection and returns nearly instantaneously.
- **All connections are busy:** the request enters a wait queue until a connection is returned.
- **Pool has headroom and needs to create a connection:** pool opens a new physical connection; acquisition time can include DNS, TCP, TLS, authentication, and session initialization.
- **Stale connection is invalid:** pool discards or re-validates and then creates another connection.
- **Pool is at limit:** request keeps waiting or hits acquisition timeout.

Therefore, a high acquisition metric alone does not prove the database is slow to accept connections. Inspect active, idle, and pending connection counts, new connection creation count, creation duration, and timeout counts together.

### Returning connections to the pool

With JDBC, closing a `Connection` object obtained from a pool typically returns the logical connection to the pool rather than immediately closing the physical socket. If the application forgets to close it, the connection can remain held indefinitely and the pool gradually exhausts.

The safe pattern is try-with-resources:

~~~java
try (Connection connection = dataSource.getConnection();
     PreparedStatement statement =
         connection.prepareStatement(
             "SELECT order_id, status FROM orders WHERE order_id = ?")) {

    statement.setLong(1, orderId);

    try (ResultSet resultSet = statement.executeQuery()) {
        while (resultSet.next()) {
            long id = resultSet.getLong("order_id");
            String status = resultSet.getString("status");
            // Process the required results
        }
    }
}
~~~

The `try-with-resources` block ensures `ResultSet`, `Statement`, and the logical `Connection` are closed in the proper order even when exceptions occur. With a pool, closing the connection returns it to the pool. Avoid holding a connection while calling HTTP services, waiting on users, or running long non-database CPU tasks.

### Connection pools and transactions

A transaction typically needs to hold a connection for the entire span from start to commit or rollback. If the application begins a transaction and performs non-database operations before ending it, the connection stays occupied even though the database is not continuously executing SQL.

Poor example:

~~~java
Connection connection = dataSource.getConnection();
try {
    connection.setAutoCommit(false);

    updateOrder(connection, orderId);

    // Call remote service while still holding the transaction/connection
    callExternalPaymentService();

    insertAuditRecord(connection, orderId);
    connection.commit();
} catch (Exception e) {
    connection.rollback();
    throw e;
} finally {
    connection.close();
}
~~~

The external service call can take hundreds of milliseconds or several seconds. Throughout that interval, the connection and potentially database locks remain held. The pool exhausts quickly as load increases.

A better design usually shortens the transaction and separates external steps using an appropriate pattern such as outbox, saga, or intermediate states if business rules require cross-system coordination. Do not simply move the call outside the transaction if doing so breaks required atomicity; redesign the business boundaries instead.

## Breaking down request latency

### Timing model

A simple analytical model:

~~~text
request_elapsed =
    application_queue_time
  + connection_acquisition_time
  + sql_client_elapsed_time
  + result_processing_time
  + other_application_time
~~~

If the pool must create a new connection, `connection_acquisition_time` can contain `physical_connection_establishment_time`. If a connection is already open, physical creation time does not appear in that request.

`sql_client_elapsed` can be decomposed further:

~~~text
sql_client_elapsed =
    driver_prepare_and_bind
  + network_round_trip
  + database_server_work
  + result_transfer_and_fetch
~~~

This is only a mental model. In practice, drivers may buffer results, prefetch, use asynchronous protocols, or stream data over multiple round trips. Server work and network transfer can interleave as the application fetches batches.

Do not sum metrics if they overlap. For example, an execute span may already include server wait time and round-trip time; adding server elapsed from the database onto client elapsed can double-count.

### Example: pool wait dominates

A request has the following numbers:

| Phase | Duration |
|---|---:|
| Waiting to acquire connection | 420 ms |
| Client-side SQL execute | 35 ms |
| Result fetch and mapping | 15 ms |
| Remaining application processing | 20 ms |
| Total | 490 ms |

SQL is only a small fraction. Tuning an index to drop execute from 35 ms to 25 ms saves roughly 10 ms, whereas the main cause is 420 ms waiting on the pool. Investigate long-held connections, an undersized pool, long transactions, or whether the database has reached its concurrency limit.

### Example: SQL dominates

Another request:

| Phase | Duration |
|---|---:|
| Waiting to acquire connection | 2 ms |
| Client-side SQL execute | 680 ms |
| Result fetch and mapping | 70 ms |
| Remaining application processing | 18 ms |
| Total | 770 ms |

Here the pool is not the bottleneck. Inspect the actual execution plan, logical reads, wait events, lock waits, sort/hash spills, and volume of returned data. Enlarging the pool will likely not help and may even add load to the database.

### Example: physical connection creation dominates

A newly started service or one continuously recreating connections may record high acquisition times. If the pool cannot keep connections warm, requests may pay DNS, TCP, TLS, authentication, and session initialization costs.

Compare connection creation time with the time to borrow an existing connection. If physical connection creation is slow, check DNS, network path, TLS handshake, authentication provider, database listener, session limits, and pool policies. If connections are closed too frequently, check max lifetime, idle timeout, validation, and network intermediaries.

## Reading connection pool metrics

### Core metrics

| Metric | Meaning | Signs to investigate |
|---|---|---|
| Active connections | Connections currently borrowed by the application | Repeatedly hitting max can cause queuing |
| Idle connections | Connections ready to be borrowed | Zero during peak hours often accompanies pool waits |
| Pending/waiting borrowers | Requests waiting for a connection | Sustained growth shows the pool cannot keep up |
| Maximum pool size | Connection ceiling of the pool | Too small causes waits; too large can overload DB |
| Acquisition time | Time to obtain a connection | Rising p95/p99 requires separating queue vs. creation |
| Connection creation time | Time to open a physical connection | High values point to DNS/TCP/TLS/auth or DB listener |
| Usage/hold time | Time a connection stays borrowed | High values point to long transactions, slow fetch, or leaks |
| Timeout count | Failures to acquire a connection in time | Can trigger request errors and retry storms |
| Connection lifetime/idle | Connection age or idle duration | Too short causes continuous reconnections |

Metric names vary by library. HikariCP, Apache DBCP, c3p0, application server pools, and drivers expose metrics differently. Consult the documentation for your exact version and verify units and whether metrics are histograms, counters, or gauges before comparing.

### High active count alone does not prove the pool is too small

If active briefly equals maximum while acquisition latency stays low, the pool may be working properly. If active constantly hits maximum, pending grows, and acquisition p95/p99 climbs, the pool is saturating.

Inspect usage duration. If connections are held long due to slow queries, long transactions, or application processing while holding connections, enlarging the pool only increases concurrent database sessions. Find why connections are held before raising limits.

### Zero idle is not always an incident

A pool may consume nearly all connections during a short traffic burst and recover quickly. A single snapshot with `idle = 0` is insufficient to draw conclusions. Inspect time series for active, idle, pending, acquisition latency, and timeouts.

If idle is frequently 0 while pending keeps climbing, the pool lacks enough free connections for the request borrow rate. Then distinguish whether max pool is too low or connection usage time is too long.

### Detecting connection leaks

A connection leak occurs when the application borrows a connection and never returns it to the pool. Symptoms:

- Active climbs steadily and does not drop after requests finish.
- Idle drops to 0 even without proportional traffic growth.
- Pending counts and acquisition timeouts rise.
- Usage time exhibits an abnormally long tail.
- Some connections hold transactions or session state longer than expected.

Enable leak detection or tracing in an appropriate environment to locate the call sites holding connections too long. A leak warning can also be a legitimate long transaction; inspect stack traces and actual durations before changing code. Do not set the leak detection threshold too low if it generates excessive false positives.

## Separating timing phases with instrumentation

### Measuring acquisition separately

Place a timer around the connection acquisition call:

~~~java
long started = System.nanoTime();
try (Connection connection = dataSource.getConnection()) {
    long acquiredAt = System.nanoTime();
    long acquisitionNanos = acquiredAt - started;

    // Record acquisitionNanos to histogram/trace
    executeBusinessQuery(connection);
}
~~~

This measurement captures the time from calling `getConnection` until receiving the connection. If the pool had to create a physical connection, that interval may include creation time. To separate queue wait from creation time, use pool metrics or internal pool instrumentation; an external timer alone cannot tell them apart.

Use a monotonic clock such as `System.nanoTime` for elapsed time. Do not use a wall clock subject to NTP adjustments to compute durations.

### Measuring execute and fetch separately

JDBC example:

~~~java
long executeStarted = System.nanoTime();
boolean hasResult = statement.execute();
long executeReturned = System.nanoTime();

long executeNanos = executeReturned - executeStarted;

long fetchStarted = System.nanoTime();
if (hasResult) {
    try (ResultSet rs = statement.getResultSet()) {
        while (rs.next()) {
            consume(rs);
        }
    }
}
long fetchNanos = System.nanoTime() - fetchStarted;
~~~

`executeNanos` is the time from calling `execute` until the driver returns from that call. Depending on driver and protocol, it can include sending the command, server processing up to the first result, and receiving metadata or partial data. `fetchNanos` measures how long the application iterates over the `ResultSet`, which can include batched network transfers and client processing.

To interpret accurately, check how the driver configures fetch size, prefetching, or buffering. If the driver loads the entire result set into memory before `execute` returns, `executeNanos` may include most of the transfer. Do not treat these two numbers as pure server execution time.

### Measuring database-side time

Use database query statistics and tools to inspect server-side time, call counts, row counts, logical reads, physical reads, CPU, and wait events. Some DBMSs provide a query store or statement statistics; some provide actual execution plans or per-session traces.

Correlate application and database data using an appropriate trace ID, session ID, query ID, or query fingerprint. Avoid logging sensitive parameters or full SQL containing personal data. Use normalized query fingerprints and safe metadata instead.

Database-reported time can differ from client time:
- The client may start timing before sending the command.
- The server may record execution time excluding full network transfer.
- The client may fetch slowly or spend a long time processing rows.
- A query may wait on network or client consumption depending on protocol and server behavior.
- Tools may report CPU time, elapsed time, or wait time under different definitions.

Do not compare two metrics just because both use milliseconds. Read their definitions, start/end boundaries, and what work is included.

## Network round-trips and result transfer

### Round-trip time

A SQL statement must travel from client to server and receive a response. Network latency, TLS, proxies, load balancers, and geographic distance all affect round-trip time. If an application sends many sequential statements inside one transaction, every round-trip adds latency.

For example, a business operation running 30 small sequential SQL statements over an 8 ms round-trip link spends at least roughly 240 ms on exchanges alone, before server work and transfer. Combining operations, batching, or using a single well-crafted SQL statement can cut round-trips.

However, overly large batches can increase log generation, lock duration, memory usage, and rollback cost. Pick batch sizes based on workload and transaction boundaries.

### Fetch size and returned data volume

A query may execute fast yet fetch slowly because it returns millions of rows or large columns. Inspect:

- Returned row count and byte volume.
- Size of each row.
- Driver fetch size or batch size.
- Number of round-trips during fetch.
- Time spent mapping objects, decoding JSON, or converting types.
- Whether the application processes each row slowly while holding the connection.

Trimming unnecessary columns, filtering in the database, paginating, or streaming can reduce transferred data. However, streaming holds connections longer if the application consumes rows slowly; balance application memory, connection hold time, and throughput.

### Network latency does not mean the database is slow

If database server-side elapsed time is low while client elapsed time is high, the gap may come from network round-trips, proxies, fetching, driver behavior, TLS, or the application. Measure latency from multiple vantage points and align timestamps. Never conclude the network is at fault solely from the difference between two timers with different scopes.

## Diagnosing common scenarios

### High acquisition latency, low SQL time

Symptoms:
- Connection acquisition p95/p99 increases.
- Pending borrowers increase.
- Active stays near maximum, idle is low.
- Server-side SQL time for queries remains stable.

Possible causes:
- Max pool size is too small for required concurrency.
- Long transactions or long connection usage times.
- Connection leaks.
- Database has reached its concurrency limit, so enlarging the pool will not help.
- A wave of new connection creations is slow due to DNS/TLS/auth or the database listener.

How to investigate:
1. Compare active, idle, pending, and max over time.
2. Measure usage/hold time and find call sites holding connections long.
3. Inspect long-open transactions, lock waits, and non-database work inside transactions.
4. Inspect connection creation rate/time separately from acquisition.
5. Check database session count, CPU, I/O, and wait events.
6. Adjust pool size only after confirming whether the database has capacity for more work.

### Low acquisition time, high SQL time

Symptoms:
- Connections are acquired fast, pending is near 0.
- Client SQL elapsed and server elapsed increase.
- Logical reads, CPU, lock waits, or I/O waits rise.

How to investigate:
- Capture the actual execution plan.
- Compare estimated rows against actual rows.
- Check index scans/seeks, joins, sorts, and spills.
- Check blocking, deadlocks, and wait events.
- Measure returned row count and fetch time.
- Check for query plan regressions and parameter sniffing/skew.

Optimize SQL, indexes, or transactions based on evidence. Do not increase pool size as a remedy for slow SQL.

### Slow physical connection creation

Symptoms:
- Acquisition latency spikes when the pool expands or after restarts.
- Connection creation time is high.
- First requests are slower than requests reusing existing connections.

Check:
- DNS resolution and multi-address lookup time.
- TCP connect and firewall/network routes.
- TLS handshake, certificate validation, and cipher negotiation.
- Authentication provider, token exchange, or LDAP/Kerberos if used.
- Database listener, proxy, and session limits.
- Whether pool lifetime/idle settings cause connections to be recreated too often.

Controlled connection warm-up can help if startup latency is an issue. Do not open too many connections simultaneously at startup, as that can cause a connection storm.

### High client SQL time with low server time

Possibilities:
- Slow network round-trips or proxy.
- Fetching many rows or large columns.
- Suboptimal driver buffering or fetch size.
- Slow per-row processing on the client.
- Many sequential SQL statements instead of batching.
- Client threads suffering CPU starvation or scheduler delays.

Measure execute and fetch separately, row/byte counts, round-trip counts, network latency, and application CPU. If server time covers only statement processing, do not subtract it from client elapsed to assume the exact remainder when the two metrics overlap.

### Pool timeouts and retry storms

When acquisition timeouts occur, the application may retry immediately. If many requests retry together, waiting requests and connection demand multiply, saturating the pool further. Application-level retries must have caps, backoff, and jitter, and distinguish transient errors from non-recoverable errors.

Do not set acquisition timeout overly long to mask pool exhaustion; requests will pile up and tie up threads. Nor set it overly short if the workload has normal bursts and the system can recover. Timeouts should fit within the request latency budget and be monitored via histograms and timeout counts.

## Choosing connection pool size

### Both small and large pools have trade-offs

Pool too small:
- Requests wait for connections even when the database can handle more work.
- Acquisition p95/p99 increases.
- Application throughput may be capped by the pool.

Pool too large:
- More concurrent sessions and transactions.
- Database consumes extra memory/session state.
- Lock contention, CPU scheduling, and I/O queues can rise.
- Resource contention makes individual latencies longer.
- Many idle connections add unnecessary overhead.

Pool size must be evaluated system-wide. With 20 application instances each configured with max pool 50, the database can receive up to roughly 1,000 connections from that service alone, excluding workers, migrations, admin tools, and other applications. Sum connection demand across all instances and all pools.

### Using Little's Law as an estimation tool

Little's Law relates average items in the system, throughput, and residence time:

~~~text
L = lambda * W
~~~

Where:
- L is the average number of requests/transactions in the system.
- lambda is the average completion rate (requests/second).
- W is the average time spent in the system (seconds).

For example, if a database workload completes 200 transactions/sec and each transaction holds a connection for an average of 0.05 seconds, the model yields roughly 10 connections in use on average. This is an average estimate, not a recommended max pool. Add margin for bursts, variance, and other workloads, and verify whether the database can sustain higher concurrency.

Do not use Little's Law to pick a pool size without measuring usage time, throughput, and queues. If connection hold time grows because SQL slows down, the calculation might suggest a larger pool while actually overloading the database further.

### Measuring optimal concurrency

Test increasing pool limits in steps in an environment with a representative workload. At each step record:
- Request and transaction throughput.
- Acquisition p50/p95/p99.
- Client SQL elapsed and server elapsed.
- Active/idle/pending/timeout counts.
- Database session count, CPU, memory, and wait events.
- Lock waits, deadlocks, and I/O latency.
- Request p95/p99 and errors.

The sweet spot is typically where target throughput is achieved with low acquisition wait, an unsaturated database, and p95/p99 within SLO. There is no universal pool size for every database or application.

## Setting timeouts for the right phase

### Acquisition timeout

Limits how long to wait for a connection from the pool. When it expires, the application should receive a clear error and emit metrics. This timeout does not necessarily bound physical connection creation if the library configures creation timeouts separately.

### Connect timeout

Limits time to establish a physical connection to the database or endpoint. Depending on the library, it may cover TCP connect, TLS, or the driver connection flow. Read driver documentation because names and scopes vary.

### Query/statement timeout

Limits how long a SQL statement may execute or wait per driver/database mechanisms. Some DBMSs provide `statement_timeout` or a query governor; JDBC has `setQueryTimeout` with driver-dependent semantics. A timeout does not guarantee the server halts work instantaneously in every case; verify cancellation behavior and transaction state.

### Socket/read timeout

Limits how long to wait for network data or server responses at the socket/driver layer. If too low, legitimate queries returning large results or running long may be aborted. If too high, requests can tie up connections and threads when the network hangs.

### Request deadline

The API layer should enforce an overall deadline. Inner timeouts must coordinate so requests do not exceed their budget. For example, if 800 ms of deadline remains, do not start a query with a 2-second timeout after waiting 500 ms on the pool. Propagate remaining budget downward and leave time for error handling and cleanup.

## Measurement and diagnosis workflow

1. **Define end-to-end latency:** establish request start and end boundaries.
2. **Instrument each phase:** pool acquisition, physical connection creation, execute, fetch, transaction commit, and application processing.
3. **Collect histograms:** p50/p95/p99, not just averages; record timeouts and error rates.
4. **Collect pool gauges:** active, idle, pending, max, creation rate, and usage duration.
5. **Correlate with database telemetry:** query fingerprints, server elapsed, CPU, logical reads, wait events, blocking, and session counts.
6. **Measure network:** DNS, connect, TLS, round-trips, bytes transferred, and retransmissions where available.
7. **Segment requests:** by endpoint, query fingerprint, tenant, result size, and time window.
8. **Identify the dominant phase:** pool wait, connect, SQL, fetch, network, or application.
9. **Form a hypothesis and make one controlled change:** e.g., fix a connection leak, shorten transactions, optimize SQL, or tune the pool.
10. **Re-measure on the same workload:** keep data, concurrency, parameters, and environment equivalent; verify both latency and throughput.
11. **Check side effects:** session counts, lock waits, memory, CPU, timeouts, retries, and errors.
12. **Monitor post-deployment:** observe peak hours and diverse request groups.

When using distributed tracing, emit separate spans for connection acquisition, query execution, and fetch if the library allows. Attach a trace ID or request ID to link application logs to database sessions/queries. Do not record passwords, tokens, full connection strings, or sensitive data in spans.

## Comprehensive example: order lookup API

An API has a p95 of 600 ms. Application logs record only a single `database_duration = 580 ms` field. The team initially assumes SQL is slow. After separating metrics, results show:

| Component | Illustrative p95 |
|---|---:|
| Pool acquisition | 390 ms |
| Physical connection creation | 3 ms |
| Client execute elapsed | 85 ms |
| Fetch and mapping | 90 ms |
| Other application processing | 35 ms |
| Total | 603 ms |

Database query stats show server elapsed around 45 ms and stable logical reads. Pool metrics show active frequently hitting max, pending rising during peak hours, and a long tail on usage time. Traces reveal some requests hold connections while calling a shipping service.

The team takes action:
1. Shorten connection hold time and avoid holding transactions across external service calls where safe redesign is possible.
2. Verify every exception branch returns connections to the pool.
3. Re-measure active, pending, usage, and acquisition.
4. Increase pool size only if the database has capacity and benchmarks prove benefit.
5. Further optimize fetching because the query returns many unnecessary columns.

After tuning, acquisition p95 may drop substantially while SQL server time remains nearly unchanged. This is a valid improvement because requests wait less on the pool, not because an execution plan changed.

Numbers in this example only illustrate decomposition. In real systems, intervals can overlap; use spans and clear metric definitions to avoid double counting.

## Common mistakes

- **Treating all `getConnection` time as TCP connect:** most borrows simply reuse an open connection; extra time is often queue wait.
- **Lumping pool wait into SQL execution:** leads the team to optimize the wrong layer.
- **Using server query duration as end-to-end duration:** ignores network, fetching, and client processing.
- **Measuring execute without measuring fetch:** misses transfer time for large result sets.
- **Enlarging the pool immediately whenever acquisition slows:** can overload the database if SQL or locks are the real reason connections are held.
- **Inspecting active connections at a single point in time:** misses pending counts, usage duration, and trends over time.
- **Forgetting to close connections on exception paths:** causes leaks and pool exhaustion.
- **Holding connections during external service calls:** ties up connections while no SQL is running.
- **Configuring uncoordinated timeouts:** query or connect timeouts may exceed the request deadline.
- **Retrying immediately on pool timeout:** triggers retry storms and amplifies load.
- **Comparing metrics with mismatched scopes:** client elapsed, server elapsed, and wait time can overlap.
- **Failing to sum pools across all instances:** total connection demand can exceed database capacity.
- **Using averages instead of percentiles:** tail latency can be terrible despite a low mean.
- **Ignoring returned data volume:** server queries run fast yet fetch and mapping remain slow.

## Checklist for distinguishing pool wait and SQL time

- [ ] Is there a dedicated timer around the connection acquisition call?
- [ ] Are acquisition waits distinguished from physical connection creation?
- [ ] Are pool metrics for active, idle, pending, max, and timeouts collected?
- [ ] Are connection usage/hold time measured and leaks detected?
- [ ] Are execute and fetch measured separately with driver semantics understood?
- [ ] Are query fingerprints and server-side execution statistics available?
- [ ] Have logical reads, CPU, lock waits, I/O waits, and actual plans been cross-checked?
- [ ] Have network round-trips, TLS/connect, and bytes transferred been measured when needed?
- [ ] Are request deadlines and separate timeouts set for acquire/connect/query/socket?
- [ ] Has total pool size been summed across all instances and services?
- [ ] Have long transactions and external service calls while holding connections been audited?
- [ ] Have p50/p95/p99, throughput, timeouts, and retry rates been measured?
- [ ] After changes, do database session counts and other workloads remain within limits?

## Conclusion

Connection acquisition wait time and SQL execution time are distinct phases. Acquisition can include pool waiting, connection validation, or physical connection creation; client SQL elapsed can include round-trips, server processing, and partial fetching; database server time is measured within the engine's own boundaries. Without understanding start and end points, teams risk double-counting or misattributing root causes.

Instrument each phase, track histograms alongside pool active/idle/pending/usage metrics, and correlate with query stats, execution plans, wait events, and network telemetry. When acquisition wait is high, examine pool saturation, connection leaks, long transactions, and database capacity. When SQL or fetching dominates, optimize queries, returned data, and transport accordingly. Tune pools and timeouts to the actual workload, then verify latency, throughput, and database health under representative load.
