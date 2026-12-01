# Connection Pool Exhaustion, Queue Buildup, and Retry Storms

A Java application can stop serving requests even while the database is still running—simply because no free connections remain in the connection pool. New requests wait for connections; growing queues stretch response times; client timeouts trigger retries; retries add more load and hold even more connections. This feedback loop can escalate an initial slowdown into a retry storm, rapidly degrading both application and database.

In the **Troubleshooting** chapter of the **DATABASE_PERFORMANCE** module, this lesson explains how to detect connection pool exhaustion, analyze queue buildup, and prevent retry storms. The **DATABASE_PERFORMANCE** module builds database performance tuning skills grounded in workload measurement, execution plans, statistics, and data access mechanics—covering index design, SQL improvements, transaction contention, I/O and memory bottlenecks, and post-change verification. Addressing pool exhaustion therefore requires combining application metrics, connection hold times, execution plans, lock waits, database limits, and system-wide retry policies.

## 1. What Problem Does a Connection Pool Solve?

Opening a physical database connection is expensive: TCP/TLS handshakes, authentication, session initialization, parameter setup, and server-side resource allocation. If every request opens and closes its own connection, the application generates massive short-lived connection churn, adding overhead and making database connection limits hard to control.

A connection pool keeps a set of pre-opened connections ready. When a request needs database access, it borrows a connection; after the transaction finishes and the connection handle is closed, the physical connection returns to the pool for reuse.

A pool typically tracks:

- **Active connections:** connections currently borrowed by the application.
- **Idle connections:** connections ready for incoming requests.
- **Maximum pool size:** upper connection limit of the pool.
- **Pending waiters:** requests waiting to acquire a connection.
- **Acquire timeout:** maximum duration a request may wait for a connection.
- **Connection hold time:** duration from borrowing to returning a connection.
- **Connection creation/validation:** work spent opening or validating connections.

A pool caps the database sessions created by an application instance and amortizes connection setup cost. It does not automatically make queries faster. If queries slow down or transactions hold connections longer, pool slots stay occupied longer and fewer connections remain for other requests.

## 2. What Is Pool Exhaustion?

Pool exhaustion occurs when every allocatable connection is borrowed or unavailable while new requests keep asking for connections. With a maximum pool size of 20, if all 20 connections are active, the 21st request must wait or time out.

A typical progression:

1. Traffic rises or a query starts running slowly.
2. Requests hold connections longer than normal.
3. Active connections approach maximum pool size.
4. Incoming requests queue up waiting for connections.
5. Acquire latency rises and requests time out.
6. Clients or upstream layers retry.
7. Retries generate extra requests competing for the same pool.
8. Queues grow, timeouts surge, and the system can lose availability.

Pool exhaustion is a symptom of imbalance between the arrival rate of database-bound requests, connection hold time, and available connections. It does not prove the database has hit CPU saturation or `max_connections`. The database may still have spare resources while the application starves for pool slots because connections are held in application code, waiting on locks, waiting on network, or waiting on external services.

## 3. Queue Buildup and Positive Feedback Loops

Connection queues build when request arrivals outpace connection returns. If timed-out requests get retried, actual database invocations can exceed original user actions.

For example, one user action triggers one request. The gateway retries twice, and a service retries twice more. Without cross-layer coordination, one user action multiplies into several executions. As load rises, retries amplify load further.

Positive feedback loop:

~~~text
Slow query / DB
      |
      v
Connections held longer
      |
      v
Pool runs out of free connections
      |
      v
Requests queue and time out
      |
      v
Client / service retries
      |
      v
More requests compete for connections
      |
      +----------> Query / DB gets even slower
~~~

The danger is that retries are designed to help requests survive transient failures. When a system is overloaded, retries create zero extra capacity—they only add competing work.

## 4. Relationship Between Throughput, Pool Size, and Hold Time

Little's Law helps relate concurrency in the system, throughput, and processing time:

~~~text
Average active connections
    ≈ database throughput × average connection hold time
~~~

If an application executes 200 database operations per second and each operation holds a connection for 100 ms on average, average active connections sit around 20.

If hold time rises to 500 ms at the same 200 operations/second, average active connections climb toward 100. An unchanged pool size immediately starts queuing.

This is a steady-state approximation. Real systems must also account for bursts, hold-time distributions, long transactions, concurrent requests, and lock waits. Hold-time p95/p99 can matter far more than the mean.

A larger pool can absorb short bursts, yet if the database is already saturated, extra connections drive higher context switching, lock contention, memory usage, and I/O queuing. Size pools around the concurrency the database handles efficiently—never pick an arbitrary huge number.

## 5. Separate Pool Acquire Wait from SQL Execution Time

A database-backed request passes through several stages:

1. Wait to acquire a connection from the pool.
2. Bind parameters and send the statement.
3. Wait for database execution.
4. Receive and consume results.
5. Commit or roll back.
6. Close statement/result set and return the connection to the pool.

Measuring only total request time hides where the bottleneck sits. Separate:

- **Connection acquisition time:** from request to receiving a connection.
- **Connection usage/hold time:** how long the application holds the connection.
- **SQL execution time:** statement runtime as reported by driver or database.
- **Result consumption time:** time spent reading the full result set.
- **Transaction duration:** from `BEGIN` to `COMMIT`/`ROLLBACK`.
- **Application-layer queue time:** time spent waiting in executors, semaphores, or request queues.

High acquire time paired with normal SQL execution time usually indicates pool saturation, long hold times, or too few available connections. High SQL execution time points to query plans, locks, I/O, CPU, or database limits. Both can occur together.

## 6. Common Reasons Connections Are Held Too Long

### 6.1. Slow Queries

Queries scanning too many rows, using poor join orders, spilling sorts/hashes, missing indexes, or suffering bad cardinality estimates stretch connection hold time.

### 6.2. Lock Contention

A transaction waiting on a lock still holds its connection. An `UPDATE` waiting for another transaction to commit can occupy a pool slot for seconds even when database CPU is low.

### 6.3. Overly Long Transactions

An application opens a transaction and runs unneeded steps, external API calls, file I/O, or user-wait steps before committing. Both the connection and potentially locks remain held throughout.

### 6.4. Slow `ResultSet` Consumption

An application reads a huge `ResultSet`, transforms rows one by one, or streams slowly to a client while still holding the connection. Fetch and processing time can outweigh server SQL execution time.

### 6.5. Connection Leaks

A code path fails to close a connection or return it to the pool after an exception. Active connections climb steadily and fail to drop after requests finish.

### 6.6. Waiting on Another Service While Holding a Connection

An application borrows a connection, reads a row, makes an HTTP call to another service, and only then writes back to the database. Whenever the external service slows down, connections stay pinned while the database sits idle.

### 6.7. Nested Acquisition and Application-Layer Deadlocks

A thread holding one connection calls another method or service that tries to borrow a second connection. When multiple threads do this near pool exhaustion, threads deadlock on the pool even though the database has no lock deadlock.

## 7. Detect Connection Leaks and Long Hold Times

Connection leaks typically show active connections creeping upward without returning to baseline after load subsides. Inspect:

- Active, idle, and pending connection counts over time.
- Connection hold time p50/p95/p99.
- Acquire timeout counts.
- Connection creation and close rates.
- Thread stacks of threads awaiting or holding connections.
- Unclosed transaction logs.
- Code paths borrowing connections without closing them in every branch.

In JDBC, use `try-with-resources` to guarantee connection handles, statements, and result sets are closed:

~~~java
try (Connection connection = dataSource.getConnection();
     PreparedStatement statement = connection.prepareStatement(
         "SELECT order_id, status FROM orders WHERE order_id = ?")) {

    statement.setLong(1, orderId);

    try (ResultSet resultSet = statement.executeQuery()) {
        while (resultSet.next()) {
            processOrder(resultSet);
        }
    }
}
~~~

On a pooled connection, closing the handle returns the connection to the pool rather than closing the physical socket. Never skip `close` assuming the pool will reclaim it immediately; the pool can reuse a connection only after the application returns it.

If `processOrder` runs slow work or calls external services, consider extracting needed data into an in-memory structure, closing the `ResultSet` and connection promptly, and running non-database work afterward. Balance memory usage and consistency requirements when splitting steps.

## 8. Transaction Boundaries and Connection Hold Time

Transactions should wrap only work needing atomicity, consistency, and isolation. Opening a transaction too early or committing too late inflates connection hold time and can pin locks.

An anti-pattern:

~~~java
try (Connection connection = dataSource.getConnection()) {
    connection.setAutoCommit(false);

    Order order = loadOrder(connection, orderId);
    ExternalResponse response = paymentClient.authorize(order);
    updateOrder(connection, order, response);

    connection.commit();
}
~~~

Here, both connection and transaction remain held across the payment service call. If the HTTP timeout is 5 seconds, the connection can stay occupied for at least 5 seconds with the database doing nothing.

Move external service calls outside the transaction when business semantics allow, using a state machine or transactional outbox to coordinate steps. Never split transactions arbitrarily in ways that break business invariants.

The rule is simple: never hold a connection while waiting on work that does not need the database. Prepare inputs beforehand, open the transaction right before required reads/writes, commit promptly upon completion, and always roll back on errors.

## 9. Read Pool Metrics

A pool dashboard should include at minimum:

| Metric | Meaning | Warning sign to investigate |
|---|---|---|
| Active connections | Connections currently borrowed | Pinned near maximum for extended periods |
| Idle connections | Connections ready for use | Zero while pending waiters climb |
| Pending threads/waiters | Requests waiting for a connection | Growing steadily or failing to drain after peaks |
| Acquire latency | Time spent waiting for a connection | Rising p95/p99 |
| Acquire timeout count | Failed connection acquisitions | Spiking during traffic waves |
| Usage/hold duration | How long connections are held | Rising prior to pool exhaustion |
| Connection creation rate | Rate of opening new physical connections | Abnormal spikes or creation errors |
| Connection timeout/validation failures | Unusable connections | Points to network, database, or config issues |

Do not watch pool utilization percentage alone. A pool at 90% active with zero pending waiters and low acquire latency may be healthy. Conversely, a pool at 70% active with hung connections, unallocatable idle slots, or validation timeouts can still fail requests.

Track metrics per instance, pod, service, and database endpoint. If each instance keeps its own pool, the sum across all instances is what hits database capacity.

## 10. Database-Side Diagnosis

When pools exhaust, inspect the database side at the same timestamp:

- Active vs. idle session counts.
- Longest-running queries.
- Lock waits and blocking chains.
- CPU, I/O latency, buffer/cache hits, and temp I/O.
- Open transactions and transaction age.
- Connection limits and reserved connections.
- Replication or maintenance workloads.
- Error logs, deadlocks, and statement timeouts.

If the pool is 100% active while the database shows few sessions executing queries, connections are likely held inside the application, stalled on network, waiting on external services, or sitting `idle in transaction`. If the database shows many active queries and heavy lock waits, resolve the database bottleneck or reduce concurrency.

In PostgreSQL, `pg_stat_activity` reveals backends, states, `xact_start`, and `wait_event`. In SQL Server, inspect sessions/requests, wait stats, and blocking. In MySQL, inspect process lists, Performance Schema, and InnoDB lock waits. In Oracle, inspect sessions, wait events, and SQL Monitor where available. Exact views and permissions vary by DBMS.

Never declare the database healthy solely because CPU is low. Lock waits, storage latency, connection limits, log flushes, or network delays can bottleneck the system at low CPU.

## 11. Size Pools Across the Entire System

Suppose the database allows up to 300 application connections after reserving headroom for administration, replication, monitoring, and auxiliary services. If 6 application instances each set `maximumPoolSize` to 60, potential demand reaches 360—exceeding the budget.

Calculate:

~~~text
Maximum total connections =
    instance count × max pool per instance
  + connections from other workers/jobs
  + connections from other tools and services
~~~

Pool sizing must account for autoscaling. If pod count doubles while each pod keeps a fixed pool size, total connections double too. During rolling deployments, old and new pods coexist temporarily, pushing peak connections higher than steady state.

Establish a system-wide connection budget and allocate quotas per service. Reserve connections for administration and recovery. Never hand 100% of database `max_connections` to normal application traffic.

## 12. Why Raising `maximumPoolSize` Can Make Things Worse

Enlarging the pool can cut acquire wait if the database still has headroom for higher concurrency. Yet if the database is already saturated, adding connections allows more queries to execute simultaneously and contend for CPU, I/O, locks, memory grants, and buffer cache.

Consequences can include:

- Higher query latency.
- Worse lock contention and more deadlocks.
- Higher database memory consumption.
- Deeper I/O queues.
- More concurrent open transactions.
- Longer connection hold times.
- Growing pending queues despite a larger pool.

Base pool size on optimal database concurrency and instance count—not on web server thread counts. A modest pool applies healthy backpressure, whereas an oversized pool shifts queuing into the database and destabilizes the system.

## 13. Enforce Bounded Queues

If requests can wait indefinitely for a connection, queues accumulate and pin threads, memory, and request contexts. When the database recovers, a backlog of stale requests surges in at once, piling on load.

Define:

- Acquire timeout aligned with the request deadline.
- Cap on pending waiters or concurrent database-bound requests.
- Queue capacity and behavior when full.
- Cancellation propagation when clients disconnect.
- Deadlines propagated across services.
- Load shedding under overload.

Pool acquire timeout should be less than or equal to the request's remaining time budget. If a request only has 100 ms left while pool acquire timeout is 30 seconds, threads stay tied up long after the response would be useless.

Bounded queues reject excess load early when capacity is exhausted, preserving resources for requests that can actually finish. Controlled rejection beats letting every service hang and cascade timeouts.

## 14. How Do Retry Storms Form?

A retry storm happens when many requests fail or time out together and immediately retry at high rate. If all clients use identical fixed delays, retries synchronize into waves (thundering herd).

For example, 1,000 requests time out after 2 seconds and all retry immediately. A recovering database gets hit with 1,000 fresh requests right when queues are full. With multi-layer retries, execution counts grow exponentially across call hops.

Common drivers:

- Retries without backoff.
- Multiple layers independently retrying the same request.
- Retrying non-recoverable errors.
- Client timeouts shorter than actual processing time, leaving original requests still running on the server.
- Retries lacking an overall time cap.
- Re-sending non-idempotent requests.
- Unbounded queues accepting incoming retries.
- Missing circuit breakers or load shedding.

Retries must belong to a deliberate load-control strategy—not a blind loop around every exception.

## 15. Classify Errors Before Retrying

Not every error is recoverable by retrying.

Consider retrying certain transient errors:

- Connection resets or brief network glitches.
- Completed database failover where the new endpoint is ready.
- Deadlock victims when the transaction is safe to replay.
- Serialization failures under isolation levels requiring transaction retries.
- Explicit database throttling or transient resource errors.

Do not auto-retry:

- Syntax errors or schema mismatches.
- Constraint violations caused by invalid business data.
- Authentication/authorization failures.
- Data type conversion errors.
- Broken query plans or logic bugs.
- Requests past their deadline.
- Ambiguous failures on non-idempotent operations where commit status is unknown.

In Java, `SQLState`, vendor error codes, and exception subtypes help classify errors, though rules must match the specific driver and database. Never treat every `SQLException` as transient.

## 16. Exponential Backoff and Jitter

Exponential backoff widens the wait between retry attempts:

~~~text
delay(n) = min(max_delay, base_delay × 2^n)
~~~

Without jitter, clients failing together retry in lockstep. Jitter adds randomness to spread retries out:

~~~text
actual_delay = random(0, delay(n))
~~~

Illustrative example:

| Retry attempt | Max backoff | Wait range with full jitter |
|---|---:|---:|
| 1 | 100 ms | 0–100 ms |
| 2 | 200 ms | 0–200 ms |
| 3 | 400 ms | 0–400 ms |
| 4 | 800 ms | 0–800 ms |
| 5 | 1,600 ms | 0–1,600 ms |

Cap maximum delay and retry count. Total retry duration must fit within the request deadline. If not enough time remains to complete, stop retrying instead of generating wasted work.

Jitter does not replace retry budgets or circuit breakers; it only desynchronizes retry waves.

## 17. Retry Budgets and Avoiding Multi-Layer Retries

A request may traverse an API gateway, Service A, Service B, and a database client. If each layer retries three times, a single database error triggers far more executions than intended.

Define a retry budget at the request or operation level:

- Maximum total attempts.
- Maximum cumulative time allowed for retries.
- Which layer owns retries.
- Which error classes are retryable.
- Which operations must never retry.
- Maximum ratio of retries to original requests.

Prefer having one layer with full context make retry decisions. Other layers should propagate errors rather than multiplying attempts. If multiple layers retry, calculate worst-case total attempts end-to-end.

A retry budget can be tracked as the ratio of retries to initial requests in a time window. Once the ratio exceeds a threshold, throttle retries or fail fast.

## 18. Keep Deadlines and Timeouts Consistent

Timeouts across layers must align:

- Request deadline at gateway or API.
- Connection pool acquire timeout.
- Statement/query timeout.
- Lock timeout.
- Socket/network timeout.
- External service timeout.
- Total time budgeted for retries and backoff.

Suppose a request has a 2-second deadline. If the gateway already spent 300 ms, the application has 1,700 ms left. Setting pool acquire timeout to 2 seconds and statement timeout to 5 seconds makes meeting the deadline impossible.

Propagate remaining deadlines across layers. Before each retry, verify enough budget remains for backoff plus a realistic execution attempt. When a client cancels a request, attempt to cancel the active statement if safe and stop retrying abandoned requests.

Timeouts do not always halt server work instantaneously. A client may stop waiting while the database keeps running the query. Verify driver/database cancellation behavior and monitor queries continuing after client timeouts.

## 19. Circuit Breakers, Bulkheads, and Load Shedding

### 19.1. Circuit Breaker

A circuit breaker tracks error rates or latency and temporarily stops sending requests to an unhealthy dependency.

Common states:

- **Closed:** lets requests through while monitoring errors.
- **Open:** fails requests fast for a cooldown interval.
- **Half-open:** admits a few probe requests to test whether the dependency recovered.

Circuit breakers prevent pouring traffic onto an overloaded database. Tune failure thresholds, sampling windows, open durations, and probe counts carefully. Avoid overly sensitive thresholds that flap open and closed nonstop.

### 19.2. Bulkhead

Bulkheads isolate resource pools by workload class. For instance, analytical reports use a capped dedicated executor and pool while payment requests get their own connection budget. When one group slows down, it cannot starve the other.

Implement bulkheads via separate pools, semaphores, dedicated executors, or per-endpoint concurrency limits. Avoid creating many large pools against the same database without summing total connections.

### 19.3. Load Shedding

Load shedding rejects or defers lower-priority requests once capacity saturates. Prioritize critical traffic, shed non-urgent reporting queries, or return `Retry-After` responses while recovering.

Make load shedding explicit to clients. If clients receive 503 and retry immediately with zero backoff, shedding worsens the retry storm. Pair status codes with `Retry-After`, jitter, and retry budgets.

## 20. Pool Configuration in Java and HikariCP

HikariCP is a widely used Java connection pool. Common settings to inspect:

- `maximumPoolSize`: maximum connections in the pool.
- `minimumIdle`: minimum idle connections the pool tries to maintain.
- `connectionTimeout`: maximum wait time to acquire a connection.
- `idleTimeout`: idle duration before excess connections may be retired under eligible conditions.
- `maxLifetime`: maximum lifetime of a connection before replacement.
- `validationTimeout`: timeout for connection validation.
- `leakDetectionThreshold`: threshold for logging warnings when a connection is held too long, if enabled.

Illustrative configuration example:

~~~properties
spring.datasource.hikari.maximum-pool-size=20
spring.datasource.hikari.minimum-idle=5
spring.datasource.hikari.connection-timeout=1000
spring.datasource.hikari.validation-timeout=500
spring.datasource.hikari.max-lifetime=1700000
~~~

These numbers illustrate configuration syntax only—they are not universal recommendations. Size settings based on total pools across all instances, database limits, hold times, request timeouts, and concurrency capacity.

`maxLifetime` should generally be shorter than database, proxy, or load-balancer connection timeouts so the pool proactively retires connections before external components sever them. Do not set it so low that the pool constantly churns new connections. `leakDetectionThreshold` helps spot long-held connections during diagnostics; warnings do not by themselves prove a leak and must be corroborated with stack traces and code paths.

## 21. Instrumentation in Java Applications

Emit metrics at both pool and request levels:

- Active, idle, total, and pending connections.
- Acquisition latency p50/p95/p99.
- Connection usage duration p50/p95/p99.
- Timeout counts and connection creation failures.
- Active query count and query duration.
- Transaction duration and rollback count.
- Retry count by error type and calling layer.
- Circuit breaker states and rejected requests.
- Executor queue depth, active threads, and rejected tasks.
- Connection pool wait by service/pod.

When using Micrometer or similar metric systems, keep tag cardinality bounded. Never attach user IDs or request IDs as metric labels, which explodes time-series count. Use traces and logs for per-request debugging; use metrics for trends and percentiles.

Correlation IDs stitch together gateway, service, JDBC, and database logs. In traces, separate spans for pool acquire wait, SQL execution, result consumption, commit, and non-database processing. This reveals immediately whether latency lives in the pool or the query.

## 22. Investigation Workflow for Pool Exhaustion

When a pool exhaustion alert fires, follow this sequence:

1. **Define scope:** one instance, one service, one database, or system-wide?
2. **Check pool metrics:** active, idle, pending, acquire latency, and timeouts.
3. **Check hold time:** how long are connections held, and did hold time rise before queues built?
4. **Inspect requests/traces:** waiting on pool, running SQL, consuming results, committing, or calling external services?
5. **Check for leaks:** thread stacks, leak-detection logs, and exception paths missing `close`.
6. **Check transactions:** long transactions, `idle in transaction`, lock waits, and rollbacks.
7. **Inspect database state:** sessions, queries, CPU, I/O, locks, temp usage, connection limits, and logs.
8. **Check autoscaling:** total max pool across current instances and rolling-deploy peak instances.
9. **Check retries:** actual attempts per user request, backoff, jitter, and per-layer timeouts.
10. **Relieve pressure:** throttle concurrency, pause heavy jobs, or shed low-priority requests.
11. **Fix root cause:** optimize queries, shorten transactions, fix leaks, or tune pools within budget.
12. **Measure post-change:** queues, acquire latency, hold time, query latency, retry rate, and throughput.
13. **Verify recovery:** confirm queues drain, retries return to baseline, and database does not suffer a post-recovery spike.

Never just bump pool size or restart the application and declare victory. Restarting temporarily frees leaked connections while leaving the underlying code bug intact—and simultaneous reconnects and retries after restart can trigger a fresh load spike.

## 23. Responding to an Ongoing Incident

During an active outage, the first priority is halting load amplification and protecting critical paths.

Graduated actions:

- Pause or throttle batch jobs, heavy reports, and backfills.
- Cap concurrency on high-load endpoints.
- Enable load shedding or circuit breakers for lower-priority requests.
- Cut client retries and enforce backoff with jitter.
- Drop incoming requests whose deadlines have already expired.
- Identify sessions, queries, or transactions holding connections longest.
- Cancel queries or terminate sessions only after assessing rollback cost and blast radius.
- As the database recovers, ramp traffic gradually instead of unleashing the entire backlog at once.

Never wipe queues or mass-terminate sessions without knowing what requests and transactions are doing. A transaction may hold uncommitted partial writes requiring database rollback. For requests with ambiguous commit outcomes, reconcile or rely on idempotency before re-sending.

## 24. Example: One Slow Query Triggering a Retry Storm

Suppose an order-status API uses a pool of up to 30 connections. Normally the query takes 20 ms. After data changes, a query missing an index begins taking 2 seconds and holds connections far longer.

Initially:

- 100 requests/second.
- Average hold time 20 ms.
- Average demand roughly 2 active connections.

After the change:

- A subset of queries takes 2 seconds.
- Incoming requests pile up waiting on connections.
- Active connections hit 30.
- Pending waiters grow and acquire timeouts begin.
- The gateway retries requests timing out after 1 second.
- Original queries keep running in the database while retries launch duplicate queries.
- Total query load surges, slowing the database even further.

Investigation and remediation:

**Step 1: Check traces.** Pool wait climbs first, followed by long SQL spans—proving pool exhaustion stems from slow queries and concurrency.

**Step 2: Read the execution plan.** Confirm the query scans too many rows due to a missing index or bad estimate. Fix the query/index and verify actual rows, buffers, and latency.

**Step 3: Stop retry amplification.** Cut retry counts, add exponential backoff and jitter, propagate deadlines, and stop retrying expired requests.

**Step 4: Cap load.** Temporarily throttle endpoint concurrency or shed low-priority traffic so critical queries can finish.

**Step 5: Audit transaction/connection lifecycles.** Verify `ResultSet`, `Statement`, and `Connection` are closed and no connections are held during external calls.

**Step 6: Recalculate pool size.** Re-evaluate hold time, throughput, and database capacity. Enlarge pools only if the database has spare concurrency capacity and total connections across all instances stay within budget.

**Step 7: Verify recovery.** Measure pending waiters, acquisition latency, query p95/p99, retry ratio, DB CPU/I/O, and throughput under representative load.

This example shows pool exhaustion rarely starts with pool settings alone. A SQL slowdown stretches hold times, after which timeouts and retries close the loop and degrade the whole system.

## 25. Common Mistakes

- **Raising `maximumPoolSize` immediately on pool exhaustion.** Can push the database past optimal concurrency.
- **Setting pool size equal to web thread count.** Thread count does not equal efficient database concurrency.
- **Watching only active connections.** Always watch pending waiters, acquire latency, and hold duration.
- **Allowing unbounded request waits.** Pins threads and memory while queues grow unchecked.
- **Retrying every `SQLException`.** Data, constraint, and syntax errors never succeed on retry.
- **Retrying at multiple layers.** Multiplies total execution attempts.
- **Using fixed retry delays without jitter.** Synchronizes retries into a thundering herd.
- **Retrying non-idempotent operations.** Risks duplicate writes or double execution.
- **Holding connections during HTTP calls.** Ties up pool slots while the database sits idle.
- **Ignoring long or idle transactions.** Holds connections and locks open indefinitely.
- **Restarting pools without fixing leaks or slow queries.** The outage returns as soon as traffic resumes.
- **Keeping unbounded queues.** Stale requests pile up and slam the database during recovery.
- **Sizing pools per instance in isolation.** Total connections under autoscaling and rolling deploys exceed DB budgets.
- **Measuring only throughput.** p95/p99 and neighboring workloads may still be degrading.

## 26. Checklist to Prevent Pool Exhaustion and Retry Storms

- [ ] Defined a system-wide database connection budget.
- [ ] Summed total pool sizes across all instances, autoscaling bounds, and rolling deploys.
- [ ] Reserved connections for administration, monitoring, and replication.
- [ ] Instrumented active, idle, pending, acquire latency, and hold duration.
- [ ] Separated pool wait time from SQL and transaction duration.
- [ ] Used `try-with-resources` for all JDBC resources.
- [ ] Kept transactions short with zero external calls while holding connections.
- [ ] Checked query plans, lock waits, I/O, and long transactions.
- [ ] Aligned pool acquire timeouts with request deadlines.
- [ ] Bounded queues and endpoint concurrency.
- [ ] Classified errors before enabling retries.
- [ ] Configured exponential backoff, jitter, retry caps, and retry budgets.
- [ ] Eliminated redundant multi-layer retries.
- [ ] Enforced idempotency on retryable operations.
- [ ] Added circuit breakers, bulkheads, or load shedding where appropriate.
- [ ] Monitored retry rates, timeouts, breaker states, and rejected requests.
- [ ] Tested slow-database, failover, and network-interruption scenarios.
- [ ] Verified p95/p99, throughput, and impact on other workloads after changes.

## 27. Key Takeaways

Pool exhaustion happens when connections are held too long or concurrent demand exceeds pool capacity. Growing queues drive up acquisition latency and timeouts; uncontrolled retries amplify traffic into retry storms that keep the database from recovering.

Diagnose by separating pool acquire wait, connection hold time, SQL execution, and transaction duration; inspect leaks, locks, query plans, networks, and total connections across all instances. Keep transactions short, close JDBC resources cleanly, cap queues and concurrency, and align timeouts with deadlines. Retry only transient errors with bounded attempts, exponential backoff, jitter, retry budgets, and idempotency. Use circuit breakers, bulkheads, and load shedding to protect critical paths. After every change, re-measure acquisition latency, hold time, query p95/p99, retry rate, throughput, and database load under realistic concurrency.
