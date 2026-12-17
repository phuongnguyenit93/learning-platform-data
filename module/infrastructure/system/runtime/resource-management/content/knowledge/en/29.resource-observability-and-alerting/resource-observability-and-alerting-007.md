# Measuring Connection Pool Active, Idle, Pending, and Acquisition Time

Connection pools reuse physical connections to databases or external services. Pools reduce connection setup overhead and cap concurrent connections, yet they are also finite resources. When connections are held too long, queries slow down, or traffic spikes, callers wait for connections; without observing the right pool states, operations teams can mistake pool saturation for database latency, executor starvation, or connection leaks.

The four signals to read together are **active**, **idle**, **pending**, and **acquisition time**. Active shows leased connections; idle shows ready connections; pending shows waiting callers; acquisition time shows how long callers wait to obtain a connection. In the **RUNTIME_RESOURCE_MANAGEMENT** module, these metrics help govern sockets, file descriptors, threads, transactions, and connection capacity across their lifecycles.

## 1. What Does a Connection Pool Manage?

A connection pool maintains a set of physical connections already established to a database or remote service. The application borrows a connection for an operation, then closes the logical connection to return it to the pool.

With JDBC, code normally calls `DataSource.getConnection()`. When pooled, the returned `Connection` object is usually a proxy/wrapper. Calling `close()` on the wrapper typically returns the connection to the pool instead of immediately closing the physical socket.

Pools can manage:

- Creating and validating physical connections.
- Minimum and maximum connection counts.
- Distributing connections to callers.
- Tracking borrowed connections.
- Evicting broken or expired connections.
- Queuing or rejecting callers when capacity is exhausted.
- Acquisition timeouts and validation.

A pool does not automatically speed up queries and does not guarantee the database can handle every open connection. Raising pool size can push heavier load onto the database without increasing throughput.

## 2. Four Core States to Observe

| Metric | Meaning | Operational Question |
|---|---|---|
| Active | Connections currently borrowed by callers | How many connections are actively in use? |
| Idle | Connections sitting in the pool ready to be leased | Are spare connections available? |
| Pending | Callers/threads waiting for a connection | How many requests cannot get a connection immediately? |
| Acquisition time | Time from borrow request to receiving a connection | How long must callers wait for a connection? |

Also monitor total, maximum, minimum, usage time, creation time, and timeout counts if supported by the pool.

Exact metric names and detailed semantics can differ across HikariCP, Apache Commons DBCP, c3p0, and application-server pools. Always check the documentation for your specific implementation and version.

## 3. Active Connections

Active is the number of connections handed out to callers and not yet returned. With JDBC, a connection normally stays active from a successful `getConnection()` call until the caller invokes `close()` on the wrapper.

High active counts can indicate legitimate high load. They can also indicate:

- Long-running queries or transactions.
- Callers forgetting to close connections.
- Code holding connections across HTTP calls or CPU-heavy work.
- Threads blocked while holding a connection.
- Connections held across unnecessary multi-step business logic.

Do not conclude a leak merely because active stays near maximum at one point in time. Inspect active duration, acquisition time, pending count, and query/transaction latency in the same window.

## 4. Idle Connections

Idle is the number of created connections sitting ready to be borrowed. High idle counts are not necessarily wasteful; a pool may maintain idle connections to absorb bursts without establishing new physical connections.

Zero idle connections can be normal under steady load utilizing full pool capacity. If `idle == 0` alongside `active == maximum` and rising `pending`, the pool is saturated.

If idle stays persistently high while active stays low, the pool may be oversized or `minimumIdle` may be too high. Before shrinking the pool, evaluate bursts, connection creation latency, and whether the database can handle simultaneous connection storms.

## 5. Pending Callers

Pending is the number of callers waiting for the pool to grant a connection. In many pools, this counts threads waiting on a connection rather than tasks sitting in an executor queue.

Rising pending counts indicate demand exceeds immediately available capacity. Causes include:

- Active has reached maximum.
- Connections are held too long.
- Slow database queries.
- Prolonged transactions or lock waits.
- Slow connection creation.
- Pool evicting or validating connections.
- Many callers arriving simultaneously in a burst.

Sustained high pending is typically a stronger saturation signal than a single high active snapshot.

## 6. Total, Maximum, and Minimum

Total usually indicates the total physical connections currently existing in the pool; in steady state, `total` generally equals `active + idle`. While the pool creates or closes connections, counts may shift between scrapes.

Maximum is the upper limit of concurrent connections the pool may maintain. Minimum or `minimumIdle` is the baseline the pool tries to retain per implementation policy.

Do not add `pending` into `total`. Pending represents callers waiting for connections, not existing connections.

## 7. What Is Acquisition Time?

Acquisition time is how long a caller waits from requesting a connection until the pool returns one successfully. With JDBC, this can be measured around `DataSource.getConnection()`.

This duration can include:

- Waiting for a connection returned by another caller.
- Waiting for the pool to create a new connection when capacity permits.
- Validation or handoff overhead depending on implementation.
- Scheduling delay on the calling thread.

Acquisition time is not query execution time. Queries only begin after the caller obtains the connection and sends a statement.

Verify your pool's metric definition: some instrumentation measures acquisition at the API boundary, while others separate creation and wait times into distinct timers.

## 8. Acquisition Latency vs. Connection Usage Time

These two timers answer different questions:

| Timer | Measured Interval | Diagnostic Purpose |
|---|---|---|
| Acquisition time | From borrow request to receiving connection | Pool wait, creation, or validation delays |
| Usage time | From receiving to returning connection | How long callers hold connections |
| Query duration | From executing query to completion | Database/query performance |
| Transaction duration | From start to commit/rollback | Transaction scope and lock holding |

If acquisition time climbs while usage time stays normal, the pool may temporarily lack capacity or connection creation is slow. If usage time climbs, connections are held too long; check queries, transactions, application processing, and cleanup.

## 9. Example: Reading Pool States

Suppose a pool has a maximum of 30 connections:

| Scenario | Active | Idle | Pending | Initial Interpretation |
|---|---:|---:|---:|---|
| Low load | 4 | 20 | 0 | Plenty of connections ready |
| High steady load | 28 | 2 | 0 | Near saturation, callers not yet waiting significantly |
| Pool saturated | 30 | 0 | 18 | 18 callers waiting |
| Slow queries/transactions | 30 | 0 | 75 | Connections held long, backlog growing |
| After load drops | 8 | 22 | 0 | Pool has freed capacity |

These are illustrative snapshots. One scrape shows neither trend nor cause. Inspect time series, acquisition histograms, and usage durations.

## 10. Pool Utilization Ratio

A common derived metric:

~~~text
pool utilization = active / maximum
~~~

For example, 24 active out of 30 maximum equals 80% utilization.

Brief periods of high utilization can be normal. Prolonged high utilization paired with pending waiters and rising acquisition p95/p99 signals that the pool lacks headroom.

Do not alert on utilization alone. A pool can run at 100% active with zero pending if demand matches capacity; conversely, acquisition time can spike due to slow connection creation even before active reaches maximum.

## 11. Why High Active Does Not Automatically Mean a Leak

Active is the count of borrowed connections, not lost connections. A batch workload may legitimately utilize nearly the entire pool for a period.

To distinguish legitimate load from a leak, check:

- Is connection usage time rising abnormally?
- Are connections held beyond expected thresholds?
- Where do caller stacks point in thread dumps?
- Are queries/transactions slow or locked?
- Does active drop after the burst ends?
- Are leak detection warnings and borrow stack traces appearing?

Leaks usually appear as connections never returned after an operation ends or hold times far exceeding the contract. Slow queries still hold connections legitimately, though they must be addressed as bottlenecks.

## 12. JDBC Must Close Connections on Every Execution Path

Use try-with-resources to close `ResultSet`, `Statement`, and `Connection`:

~~~java
try (Connection connection = dataSource.getConnection();
     PreparedStatement statement =
             connection.prepareStatement(
                     "select status from orders where id = ?")) {

    statement.setLong(1, orderId);

    try (ResultSet resultSet = statement.executeQuery()) {
        if (resultSet.next()) {
            return resultSet.getString("status");
        }
    }
}
~~~

Closing order in try-with-resources ensures `ResultSet` and `Statement` close before `Connection`. With a pool, `close()` returns the logical connection to the pool.

Do not hold connections across network calls or CPU-heavy processing once the query phase finishes. Read the needed data, close the resource, and move to the next step.

## 13. Measuring Acquisition Time at the Application Layer

If the pool does not expose a suitable timer, measure around `getConnection()` using a monotonic clock:

~~~java
long started = System.nanoTime();

try (Connection connection = dataSource.getConnection()) {
    long acquiredAt = System.nanoTime();
    long acquireNanos = acquiredAt - started;

    acquisitionTimer.record(
            acquireNanos,
            TimeUnit.NANOSECONDS
    );

    return executeQuery(connection);
}
~~~

This assumes `acquisitionTimer` is already registered with your metrics library. Use `System.nanoTime()` for duration measurements, never `currentTimeMillis()`.

If `getConnection()` throws `SQLException` or times out, record acquisition failures/timeouts separately; do not record timers only for successes. Never attach SQL text, user IDs, or connection IDs as metric labels.

## 14. Measuring Usage Time and Ensuring Cleanup

Usage time spans from receiving a connection to returning it to the pool. Instrument via a wrapper or pool metrics tracker; avoid stacking extra wrappers if the pool already exports a usage timer.

~~~java
Connection connection = dataSource.getConnection();
long acquiredAt = System.nanoTime();

try (Connection managedConnection = connection) {
    return executeQuery(managedConnection);
} finally {
    long heldNanos = System.nanoTime() - acquiredAt;
    connectionUsageTimer.record(
            heldNanos,
            TimeUnit.NANOSECONDS
    );
}
~~~

`acquiredAt` is captured after `getConnection()` succeeds so acquisition failures are not counted as usage time. In production code, guarantee the connection closes even if instrumentation setup fails; wrappers must also avoid double-counting if the pool already publishes a usage timer.

## 15. Pool Timeouts and Acquisition Timeouts

Acquisition timeout is the maximum time a caller may wait for a connection. Once elapsed, the pool normally throws an exception or returns an error per API.

In HikariCP, `connectionTimeout` caps how long `getConnection()` waits for a connection. Other pools have different property names and semantics.

Timeouts must be less than or equal to the request's remaining deadline. If a request only has 100 ms remaining while pool timeout is 5 seconds, callers can be held well past SLA.

On timeout, record the metric and return an appropriate overload error. Do not retry immediately in a tight loop; retries require backoff, jitter, and a retry budget.

## 16. Rising Pending: Ordered Root-Cause Checks

When pending climbs, start with easily verified signals:

1. Does active equal maximum?
2. Has idle dropped to 0?
3. When did acquisition p95/p99 start climbing?
4. Is usage time increasing?
5. Are query latencies and database waits increasing?
6. Are connection creation/validation failures occurring?
7. Are caller thread pools blocked or starved?
8. Is there a traffic burst or retry storm?

If active has not hit maximum yet pending is high, check metric semantics, pool fairness, connection creation, validation, per-route limits, or multiple pools/partitions. Do not assume `pending` must always be 0 whenever `idle > 0` across every implementation.

## 17. Connection Leak Detection

Some pools support a leak detection threshold. In HikariCP, `leakDetectionThreshold` logs a warning when a connection is borrowed longer than the configured threshold; if the connection is later returned, logs may note its return.

This warning is a diagnostic aid, not definitive proof of a connection leak. Valid long queries or transactions can also exceed the threshold.

Leak detection does not automatically close a connection just for crossing the threshold. Read the borrow stack trace, verify `close()` runs on all branches, and check whether connections are held while awaiting other dependencies.

## 18. HikariCP Metrics and JMX

HikariCP can expose pool state via JMX or metrics integration. Common metrics include:

- Active connections.
- Idle connections.
- Total connections.
- Threads awaiting connection.
- Connection acquisition timer.
- Connection usage timer.
- Connection creation timer.
- Connection timeout counter.

With Micrometer, metric names commonly carry a prefix like `hikaricp.connections` with suffixes for gauge/timer/counter types; when exported to Prometheus, naming conventions may normalize further. Exact names depend on version, registry, and binder.

`HikariPoolMXBean` also exposes active, idle, total, and threads awaiting connection. JMX must only be opened under controlled access; never expose management endpoints publicly.

## 19. Different Pools May Have Different Metric Semantics

Do not assume every connection pool measures pending, acquisition, and usage identically.

For example:

- One pool counts blocked threads.
- Another counts pending acquisition requests.
- One timer includes connection creation.
- Another separates creation from wait time.
- One pool exports a timeout counter; another only logs exceptions.
- A datasource proxy may add instrumentation overhead.

Document implementation/version and metric sources on dashboards. When switching pool libraries, re-verify semantics before keeping old alert thresholds.

## 20. Minimum Pool Dashboard

A useful dashboard should show per pool:

| Metric | Type | Purpose |
|---|---|---|
| `connections_active` | Gauge | Connections currently borrowed |
| `connections_idle` | Gauge | Connections ready in pool |
| `connections_total` | Gauge | Total existing connections |
| `connections_max` | Gauge | Maximum capacity |
| `connections_pending` | Gauge | Callers waiting |
| `connection_acquire_seconds` | Histogram/Timer | Acquisition latency distribution |
| `connection_usage_seconds` | Histogram/Timer | Hold duration distribution |
| `connection_creation_seconds` | Histogram/Timer | Connection setup duration |
| `connection_timeout_total` | Counter | Acquisition timeout count |
| `connection_leak_suspected_total` | Counter | Threshold-exceeded hold warnings |

Metric names reflect internal conventions; substitute your instrumentation's actual names. Histograms/timers should expose p50, p95, p99, and SLA-aligned buckets.

## 21. Alerting on Saturation, Latency, and Timeouts

Alerts should combine multiple signals:

- Active near maximum sustained over time.
- Pending > 0 and steadily rising.
- Acquisition p95/p99 exceeding budget.
- Rising connection timeout counter.
- Rising usage time or long-held connections.
- Rising database query latency, lock waits, or CPU.
- Rising pool creation/validation failures.

An alert for `active > 90%` for a few seconds can be too noisy during bursts. Choose durations and thresholds based on workload, SLA, and pool recovery time.

Set dedicated alerts for pending/acquisition latency and timeout rates; these directly reflect caller impact.

## 22. Pool Sizing Based on Database Capacity

Do not set `maxPoolSize` solely from application CPU or thread count. Calculate the deployment-wide connection budget:

~~~text
maximum application connections
    = maxPoolSize per replica x maximum replica count
      + other services/pools
      + operational reserve
~~~

This total must fit within the database connection budget with headroom for admin, migrations, monitoring, replication, or other workloads.

If a process has multiple datasources or pools, sum across all pools. Autoscaling multiplies total connections with replica count; local `maxPoolSize` is not a global cap.

## 23. Increasing Pool Size Does Not Always Increase Throughput

Databases have finite processing capacity. More concurrent connections can increase:

- Database context switching and memory usage.
- Lock contention.
- Query queuing.
- Buffer/cache pressure.
- I/O contention.
- Transaction overlap.

If the database is already saturated, enlarging the pool just lets more queries compete and can worsen acquisition and query latencies.

Increase pool size only after measuring database headroom, query concurrency, lock waits, and throughput. Sometimes shrinking pool size stabilizes latency.

## 24. Relationship Between Application Thread Pool and Connection Pool

If 100 blocking JDBC workers share a 20-connection pool, at most around 20 workers can hold connections concurrently; others wait at the pool. This is not inherently wrong, provided pending counts and thread counts are bounded.

If a connection pool has 100 connections while the executor has only 10 workers, the pool may maintain many idle connections that consume database resources while throughput remains capped by the executor.

Align:

- Worker concurrency.
- Connection pool maximum.
- Per-request deadlines.
- Pool acquisition timeouts.
- Queue capacities.
- Transaction/usage durations.

Never let hundreds of workers wait indefinitely for connections.

## 25. Do Not Hold Connections Across Other Downstream Calls

A common bug is opening a transaction, grabbing a connection, reading initial rows, and then calling a slow HTTP service before committing/closing. While waiting on the network, the connection stays active and occupies pool capacity.

Split phases when business semantics permit:

1. Query and read required data.
2. Commit/close the transaction and return the connection.
3. Call the remote service.
4. Open a new transaction if results must be persisted.

Not every transaction can be split due to consistency requirements, yet hold duration and justification must be explicitly understood.

## 26. Long Transactions and Lock Waits

Long transactions keep connections active even when application code is not continuously issuing queries. They also hold database locks, snapshots, or transaction state.

When active counts and usage times are high, check:

- Transaction age.
- Lock waits and deadlocks.
- Query plans and large scans.
- Unclosed cursors/`ResultSet`s.
- Batch sizes.
- Application waiting on users or remote services inside transactions.
- Commit/rollback paths on exceptions.

Measure connection usage time alongside database transaction metrics to separate pool leaks from long transactions.

## 27. Connection Creation and Validation Time

When the pool creates a new connection, setup may traverse DNS, TCP connect, TLS, authentication, and database handshakes. Slow creation raises acquisition time even before the pool is full.

Validation also takes time if connections stay idle long or the database/network is slow. Track creation times, validation failures, and connection churn.

Settings like `maxLifetime`, `idleTimeout`, `keepaliveTime`, and `validationTimeout` depend on the pool. Tune them to database/network policies and avoid expiring many connections simultaneously, which triggers churn. HikariCP includes lifetime attenuation in certain versions to stagger expirations; verify exact behavior.

## 28. Connection Lifetime and Idle Timeout

`maxLifetime` caps the maximum age of a physical connection in some pools. `idleTimeout` retires excess idle connections when the pool exceeds `minimumIdle`. `keepaliveTime` checks or keeps idle connections alive per pool policy.

These settings do not replace acquisition timeouts or query timeouts. They govern physical connection lifecycles, whereas acquisition timeouts govern caller wait times and query timeouts govern database operations.

Never set `maxLifetime` longer than server/proxy limits that close idle sockets externally. Nor set it so short that the pool constantly rebuilds connections.

## 29. Pool Partitioning and Multiple Datasources

A service may run separate pools for read/write traffic, tenant tiers, or distinct databases. This isolates workloads, yet total connections must still be summed across all pools and replicas.

Using a pool per tenant causes pool counts, maintenance tasks, and idle connections to scale with tenant count. For many tenants, a shared pool with per-tenant concurrency gates is usually easier to govern.

Give each pool its own dashboard and alerts, while keeping an aggregate view so individual pools do not mask total database connection demand.

## 30. Timeouts and Retries on Acquisition Failure

Acquisition timeouts often signal pool saturation. Retrying immediately on the same request adds more waiters and worsens saturation.

When an acquisition timeout occurs:

- Record the pool name and timeout outcome.
- Do not hold other resources while retrying.
- Check remaining deadline budget.
- Retry only if policy allows, with backoff and jitter.
- Bound the retry budget.
- Never retry permanent configuration or authentication errors.

If the caller's deadline has expired, return an appropriate error and stop. Never re-queue the same request into an unbounded queue.

## 31. Distinguishing Pool Saturation from Database Saturation

| Pool Signal | Database Signal | Investigation Direction |
|---|---|---|
| Active at max, pending rising | Normal query latency | Undersized pool or burst; check sizing/workers |
| Active at max, pending rising | High query latency/lock waits | Database or transaction bottleneck |
| Low active, high acquisition | Slow connection creation | DNS/connect/TLS/auth/validation |
| Active at max, high usage time | Normal query duration | Application holding connections outside queries |
| Low active, low pending | High database latency | Bottleneck in DB or elsewhere on the network |
| Timeouts jump after deploy | Stable DB metrics | Check pool config, leaks, workers, and traffic patterns |

This matrix is a guide, not a rigid rule. Trace an actual request and align timestamps across application, pool, and database.

## 32. Using Thread Dumps to Diagnose Pending Callers

When pending rises, thread dumps show whether workers are waiting in pool acquisition or holding connections during other work.

Look for:

- Thread stacks calling `DataSource.getConnection()`.
- Threads waiting on locks or monitors while holding connections.
- Threads waiting on HTTP/network calls inside transactions.
- Workers blocked on other executors or semaphores.
- Number of threads sharing the same stack pattern.

Thread dumps are snapshots; compare multiple dumps over an interval to separate progressing threads from stuck ones. Do not generate unbounded continuous dumps, as artifacts consume storage.

## 33. Per-Pool Metrics and Cardinality

If a service uses multiple pools, attach a `pool` label from a finite set such as `orders-read`, `orders-write`, or `reporting`. Avoid full JDBC URLs, SQL text, connection IDs, user IDs, or unbounded tenant IDs as labels.

Pool labels must stay stable across deployments. If pool names vary dynamically by tenant/request, metric series will explode.

Tenant-level diagnosis belongs in logs/traces or bounded top-N reports; primary operational dashboards must stay low-cardinality.

## 34. Pool Saturation Investigation Workflow

1. **Identify the pool:** record implementation, version, max/min, and timeouts.
2. **Read state:** active, idle, pending, total, and maximum.
3. **Read latencies:** acquisition p50/p95/p99, usage, and creation times.
4. **Check timeouts:** counters and exception rates.
5. **Inspect callers:** thread dumps, request deadlines, and transaction scopes.
6. **Inspect the database:** query durations, lock waits, active sessions, CPU, and I/O.
7. **Inspect lifecycle:** close paths, leak detection, and connection churn.
8. **Check deployment totals:** `maxPoolSize` times max replicas plus other clients.
9. **Apply load controls:** bounded workers/queues, acquisition timeouts, bulkheads, and load shedding.
10. **Verify recovery:** pending drops, acquisition latency falls, and active/usage stabilize.

Never increase `maxPoolSize` before confirming the database has spare capacity.

## 35. Common Design Mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| Monitoring only active | Misses waiters and wait latency | Track idle, pending, and acquisition time |
| Treating pending as an executor queue | Misdiagnoses bottleneck layer | Verify metric semantics |
| Treating high active as a leak | False alarm on legitimate load | Check usage time and borrow stacks |
| Not closing JDBC resources | Active climbs, pool drains | Use try-with-resources |
| Holding connections across HTTP calls | Pool slots occupied too long | Split transaction and remote phases |
| Sizing pool by CPU count | Overloads database | Size to database connection budget |
| Looking at a single replica | Total connections exceed DB limit | Multiply by maximum replica count |
| Acquisition timeout too long | Request threads held too long | Tie timeout to remaining deadline |
| Retrying immediately on timeout | Increases pending and load | Use backoff, jitter, and retry budgets |
| Ignoring creation time | Confuses slow setup with pool saturation | Track creation/validation |
| Leak threshold too low | False alarms on valid queries | Tune threshold to usage distribution |
| Exposing JMX publicly | Leaks operational state | Secure management endpoints |

## 36. Review Checklist

- [ ] Pool implementation and version identified.
- [ ] Active, idle, pending, total, and maximum have clear semantics.
- [ ] Pending is understood as callers waiting on the pool, not assumed to be an executor queue.
- [ ] Acquisition time is distinguished from query duration and usage time.
- [ ] Acquisition p50/p95/p99 histograms are collected.
- [ ] Acquisition timeout counter and alerts exist.
- [ ] JDBC `Connection`, `Statement`, and `ResultSet` are closed on every error path.
- [ ] Connections are not held unnecessarily while awaiting remote calls or backoffs.
- [ ] Leak detection is configured with the understanding that warnings do not close connections.
- [ ] Creation/validation metrics exist to spot connection churn.
- [ ] Pool timeouts do not exceed request deadlines.
- [ ] Worker count, pool max, and queue capacity are sized together.
- [ ] Total pool capacity is calculated across maximum replicas and all datasources.
- [ ] Database headroom is verified before increasing pool size.
- [ ] JMX/metrics endpoints have access controls.
- [ ] Dashboards include active, idle, pending, acquisition, usage, and timeouts.
- [ ] Labels have finite cardinality.
- [ ] Bursts, slow queries, lock waits, connection creation failures, and leak paths have been tested.

Active shows leased connections; idle shows ready connections; pending shows waiting callers; acquisition time shows the delay to borrow a connection. Read them together with usage time, creation time, query latency, and database capacity. When a pool saturates, find why connections are held long or created slowly, bound waiters with timeouts/deadlines, and calculate total deployment connections before changing pool sizes.
