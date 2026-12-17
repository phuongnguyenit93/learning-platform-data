# Limiting Connection Acquisition Wait Time and Waiter Count

JDBC connections are a finite resource. Applications usually borrow connections from a shared pool rather than opening a physical connection for each SQL statement. When every connection in the pool is in use, new requests must wait for a connection to be returned or be rejected upon timeout.

Limiting the number of connections alone is not enough. If thousands of requests queue up waiting for a small pool, waiting threads continue holding stacks, request contexts, objects, and deadlines; growing queues can drive up heap, threads, and latency together. In the **RUNTIME_RESOURCE_MANAGEMENT** module, you must bound both the wait time and the number of callers allowed to wait, while budgeting connections across all application instances.

## 1. What resources does a connection pool manage?

A JDBC connection typically represents a database session over a TCP socket. A physical connection may hold:

- Sockets and process file descriptors/handles.
- TCP state and kernel network buffers.
- Session, transaction state, and prepared statement caches in the driver/database.
- `Connection`, `Statement`, `ResultSet` objects, and buffers in the JVM.
- A slot within the database's connection limit.

The pool holds a set of physical connections and grants a logical `Connection` to each borrower. When a borrower calls `close()` on a pooled connection, the pool usually resets appropriate state and returns the physical connection to the idle state for reuse.

Thus, `close()` on a pooled `Connection` normally returns the lease to the pool rather than closing the TCP connection immediately. The application must still close the logical connection after every use so the pool knows the slot is free.

## 2. `DataSource.getConnection()` is a potentially blocking wait point

Standard JDBC defines `DataSource.getConnection()` to obtain a connection, but does not define a standard per-call timeout parameter. Pools implement their own waiting policies.

With a pool, a `getConnection()` call may:

1. Take an available idle connection.
2. Wait for another borrower to return a connection.
3. Create a new physical connection if the pool is below its limit and can open another.
4. Wait past a deadline and throw `SQLException` if a connection cannot be granted.

Do not treat `getConnection()` as an instantaneous operation. It is an admission point to the database and must be included in the request's latency budget.

## 3. Distinguishing active, idle, and pending

Most connection pools expose several operational concepts:

| Concept | Meaning |
|---|---|
| Maximum pool size | Maximum number of physical connections the pool may hold |
| Active / in-use | Connections currently held by borrowers |
| Idle / available | Connections currently in the pool ready to be granted |
| Pending / waiting | Callers waiting for a connection |
| Acquisition wait | Time from requesting to receiving a connection |
| Connection hold time | Time a borrower holds a connection before returning it |

For example, a pool has a maximum size of 20, active is 20, and idle is 0. The next request must wait or time out. If active is 12 and idle is 8, the caller can receive a connection immediately.

Pending is not connections; it is the number of callers waiting for the resource. A pool with 20 connections can still have 2,000 pending callers overloading the application.

## 4. What is connection acquisition timeout?

Acquisition timeout is the maximum time a caller is allowed to wait for the pool to grant a connection. When the timeout expires, the pool returns an error so the application can handle overload instead of waiting forever.

Example with HikariCP:

~~~java
HikariConfig config = new HikariConfig();
config.setPoolName("orders-db");
config.setMaximumPoolSize(20);
config.setConnectionTimeout(800); // milliseconds
config.setValidationTimeout(500); // milliseconds

HikariDataSource dataSource = new HikariDataSource(config);
~~~

These numbers are illustrative and must be chosen according to latency budgets and database capability. HikariCP uses `connectionTimeout` to bound how long a caller waits for a connection from the pool; `validationTimeout` sets a limit on connection validation and must be smaller than `connectionTimeout`.

JDBC does not define a standard `connectionTimeout` property across all DataSources. Actual configuration depends on the pool, driver, and framework. Consult the documentation for your deployed version.

## 5. Acquisition timeout is not query timeout

A database request has multiple phases, and each phase needs its own timeout:

| Timeout | What does it bound? |
|---|---|
| Pool acquisition timeout | Time waiting to obtain a logical connection from the pool |
| Physical connect timeout | Time to establish TCP/session to the database when creating a new connection |
| Validation timeout | Time to verify a connection is still valid |
| Network/socket timeout | Time waiting on network operations per driver capability |
| Statement query timeout | Execution time of a statement per JDBC driver |
| Transaction timeout | Maximum duration for a transaction per framework/database |
| Request deadline | Total time a request is allowed to live |

If the acquisition timeout is 800 ms, the caller can wait up to that duration for a connection. After receiving the connection, the query can still run much longer without query/transaction/network timeouts.

Conversely, query timeout does not pull a request out of the pool wait queue. If all connections are busy, the SQL statement has not been sent to the database and `Statement` query timeout has had no chance to apply.

## 6. Why must the number of waiters also be bounded?

Threads waiting for a connection still consume resources:

- Thread stacks and native thread resources.
- Request context, tracing spans, security context, and heap objects.
- Memory retained by closures, futures, and callbacks.
- An executor slot if the task runs synchronously.
- Request deadline budget spent making zero progress.

If the system accepts requests faster than the database can process them, the pending queue grows. A long queue merely delays rejection while increasing latency and memory pressure. When requests time out en masse, clients may retry and generate additional load.

Capping connection count protects the database. Capping waiting callers protects the application. Both are needed.

## 7. Pool size and waiter limit are two distinct bounds

Suppose a pool has 20 connections. You might choose:

- At most 20 callers holding connections.
- At most 30 callers waiting to acquire a connection.
- The 51st caller rejected immediately rather than queueing.

Maximum waiter count is not automatically derived from maximum pool size. Some pools expose a specific queue or waiter limit setting; others only offer acquisition timeout and allow many callers to wait inside the implementation. JDBC does not specify a universal `maxWaiters` property.

For instance, HikariCP provides `maximumPoolSize` and `connectionTimeout`, but you should not assume a universal setting to cap exact waiting threads. If admission control is needed, place a bulkhead/semaphore at the application layer before calling `DataSource`.

## 8. Bounded admission using a bulkhead

A bulkhead limits how many requests may enter the database-access region. A simple pattern can cap both waiting callers and callers allowed to hold database slots.

~~~java
private final Semaphore dbPermits = new Semaphore(20, true);
private final Semaphore waiterSlots = new Semaphore(30, true);

@FunctionalInterface
interface SqlWork<T> {
    T run(Connection connection) throws Exception;
}

<T> T withDatabaseConnection(
        DataSource dataSource,
        Duration waitBudget,
        SqlWork<T> work) throws Exception {

    if (waitBudget.isNegative() || waitBudget.isZero()) {
        throw new SQLTimeoutException("No database wait budget remains");
    }

    // Allow at most 30 callers to enter the queue waiting for a permit.
    if (!waiterSlots.tryAcquire()) {
        throw new SQLTransientConnectionException(
                "Database wait queue is full");
    }

    boolean permit;
    try {
        permit = dbPermits.tryAcquire(
                waitBudget.toNanos(),
                TimeUnit.NANOSECONDS
        );
    } catch (InterruptedException interrupted) {
        Thread.currentThread().interrupt();
        throw interrupted;
    } finally {
        waiterSlots.release();
    }

    if (!permit) {
        throw new SQLTransientConnectionException(
                "Timed out waiting for database permit");
    }

    try (Connection connection = dataSource.getConnection()) {
        return work.run(connection);
    } finally {
        dbPermits.release();
    }
}
~~~

This example omits imports and caller-side exception handling. `dbPermits` must be a shared semaphore across all paths accessing the same pool; do not create a new one per request. `waiterSlots.tryAcquire()` does not block, so callers exceeding the limit are rejected immediately. A caller that acquires a permit holds it until the `Connection` is closed.

Set `dbPermits` no larger than the portion of the connection pool allocated to this workload. If other code paths call `DataSource` directly bypassing the semaphore, the bulkhead no longer controls total concurrency. If the pool reserves connections for background jobs or health checks, subtract those reservations from the permit budget.

The pattern above limits queueing at the application layer. `DataSource.getConnection()` still has its own acquisition timeout; configure it to handle situations where the pool cannot issue a connection even after an application permit is acquired.

JDBC provides no per-call deadline parameter on `DataSource.getConnection()`. The example above bounds waiting for the application permit; afterward, the pool still applies its global `connectionTimeout`. Set pool timeout and driver connect timeout so they fit within the smallest request budget the service commits to. If different deadlines are needed per request, use an API/pool supporting it or an admission gate designed not to enqueue callers into the pool once the budget is exhausted.

## 9. Aligning timeouts with the overall request deadline

Do not add independent timeouts together while forgetting the end-to-end deadline. For instance, if a request has a 2-second total budget, but acquisition waits 1 second, query waits 2 seconds, and retries happen twice, the request can live far longer than expected.

Use a monotonic clock to calculate remaining time:

~~~java
long deadline = System.nanoTime()
        + requestBudget.toNanos();

long remaining = deadline - System.nanoTime();
if (remaining <= 0) {
    throw new SQLTimeoutException("Request deadline exceeded");
}
~~~

`System.nanoTime()` is suitable for measuring elapsed duration because it does not depend on the wall clock. Do not use `currentTimeMillis()` for internal deadlines, as it can be affected by system clock adjustments.

At each phase, recompute the remaining budget and never grant a later phase more time than remains. Include pool wait, connection creation, query execution, commit/rollback, and response serialization. Note that standard JDBC `DataSource.getConnection()` does not accept a remaining budget; pools typically apply a shared acquisition timeout. Do not assume an outer `Future` timeout can stop a blocking connection-acquisition call. If the request deadline expires, prevent starting the next step and let finite pool/driver timeouts terminate the pending operation.

## 10. Combining pool timeout with physical connect timeout

When a pool is below maximum size, it may create a new physical connection. This involves DNS, TCP connect, TLS if enabled, and database authentication. Acquisition timeout and driver connect timeout serve different purposes.

For example, drivers may expose `connectTimeout` or `socketTimeout` via JDBC URL/properties; exact names and units depend on the driver. Configure connect timeout so creating a new connection does not hang indefinitely, while setting pool acquisition timeout so callers do not wait on the pool forever.

When the database loses connectivity, creating new connections may fail repeatedly. The pool should not be treated as an infinite self-healing mechanism; apply bounded retries with backoff and circuit breakers/load shedding at the application layer if the dependency fails persistently.

## 11. Statement timeout, network timeout, and transaction timeout

Once a connection is granted, bound the actual work with timeouts:

~~~java
try (Connection connection = dataSource.getConnection();
     PreparedStatement statement =
             connection.prepareStatement(
                     "select status from orders where id = ?")) {

    statement.setLong(1, orderId);
    statement.setQueryTimeout(2); // seconds

    try (ResultSet result = statement.executeQuery()) {
        if (result.next()) {
            return result.getString("status");
        }
        return null;
    }
}
~~~

`setQueryTimeout()` takes seconds, and cancellation behavior depends on the JDBC driver/database. It is not a deadline for the entire transaction and does not necessarily halt every ongoing network operation.

`Connection.setNetworkTimeout(executor, milliseconds)` can limit network wait time for database operations per the JDBC API, but verify driver support and understand its impact on the connection upon timeout. Transaction timeout is typically managed by the framework or database. Do not use a single timeout to substitute for all layers.

## 12. Connection hold time directly governs pool capacity

Connection hold time is the duration from when a borrower receives a connection until it returns the connection to the pool. During this window, no other caller can use that connection.

Hold time includes:

- SQL execution.
- Reading `ResultSet`.
- Data processing inside the transaction.
- Waiting on locks in the database.
- Application operations inadvertently performed while still holding the connection.

If code calls an HTTP service, waits for user input, or processes large files while holding a transaction/connection, pool capacity is consumed even though the database is idle.

Reduce hold time by acquiring a connection only right before running database work, reading needed data, committing/rolling back, and closing the connection early. Do not hold connections across callbacks or long-lived futures unless transaction protocol semantics strictly require it.

## 13. Use try-with-resources to return connections

A connection acquired from a pool must be closed on every exit path:

~~~java
void updateOrderTransaction(DataSource dataSource) throws Exception {
    try (Connection connection = dataSource.getConnection()) {
        connection.setAutoCommit(false);

        try {
            updateOrder(connection);
            insertAudit(connection);
            connection.commit();
        } catch (Exception failure) {
            try {
                connection.rollback();
            } catch (SQLException rollbackFailure) {
                failure.addSuppressed(rollbackFailure);
            }
            throw failure;
        }
    }
}
~~~

When closing a pool-managed connection, the pool reclaims the lease and prepares the connection for reuse. Without close, the slot stays active and other callers wait until timeout.

Closing `Statement` and `ResultSet` is equally important. Wrap them in try-with-resources to free cursors, server-side resources, and driver buffers. Do not return a `Connection` to the pool while a `ResultSet` or a stream derived from it is still in use.

## 14. Calculate the connection budget across all replicas

Maximum pool size is a per-pool limit, not a system-wide limit. With multiple replicas, total potential connections can be approximated:

~~~text
total possible DB connections
    = replica count x pool size per replica
    + other application pools
    + jobs, migrations, monitoring and admin clients
~~~

For example, 8 replicas with a max pool of 20 connections each can open 160 connections from that service alone. If the database limit is 200, the remainder must cover other services, background jobs, migrations, monitoring, and administration.

When autoscaling adds replicas, total pool capacity also rises. Never check pool size on just one pod. Calculate at maximum replica count and across all pools pointing to the database.

## 15. Size the pool by workload, not thread count

Increasing pool size does not automatically increase throughput. Databases have limits on CPU, IOPS, locks, memory, and concurrent query processing. Too many connections can increase context switching, lock contention, and query latency.

An initial estimate can use Little’s Law:

~~~text
average concurrent connections
    = database operations per second
      x average connection hold time in seconds
~~~

For example, a service executing 120 database operations per second with an average hold time of 40 ms:

~~~text
120 x 0.040 = 4.8 concurrent connections
~~~

This is a theoretical average concurrency. Headroom is needed for bursts and latency variance, but verify with load tests and database metrics. If queries are slow due to DB CPU or locks, enlarging the pool simply makes more queries wait inside the database.

## 16. Wait queues and Little’s Law

For a stable queue, Little’s Law states:

~~~text
average waiters in queue
    = arrival rate
      x average queue waiting time
~~~

With 100 callers per second and an average wait time of 0.2 seconds, there are roughly 20 waiting callers on average. When service rate drops or connection hold time grows, the queue can swell rapidly.

This is a steady-state average relationship, not an exact predictor for bursts or unstable systems. Use it to reason about the trade-off: longer queues mean callers stay longer and retain more resources.

## 17. Choosing waiter limits and overload policies

The waiter limit should be derived from the latency budget, thread budget, and burst load the application can absorb. Do not pick a huge number just to avoid rejecting requests.

Common policies:

- **Fail fast:** reject immediately when no admission slot remains.
- **Bounded wait:** allow waiting within a bounded count and duration.
- **Priority lanes:** reserve separate capacity for critical workloads or operational tasks.
- **Load shedding:** reject lower-priority requests when the database is saturated.
- **Degrade:** serve cached data or degraded functionality if business rules permit.

Returning controlled errors such as HTTP 503/429 at the API layer is usually better than holding requests in an unbounded queue. Responses should be consistent so clients do not retry immediately and cause a retry storm.

## 18. Fairness, starvation, and mixed workloads

A FIFO/fair queue can reduce starvation, but does not by itself resolve differences between short queries and long transactions. A batch workload can monopolize connections and force interactive requests to wait.

You can separate pools or admission budgets for workloads with different profiles, such as interactive requests vs. background batches. However, the sum of pool maximums must still fit within the database connection budget.

Do not create multiple pools to the same database without clear justification. Every pool can hold idle connections, increase physical connections, and complicate observability. When separating pools, set explicit limits and reservations.

## 19. Retrying acquisition timeouts can worsen overload

When `getConnection()` times out, retrying immediately sends more callers into the same queue. If the queue is already saturated, retries add no capacity; they only extend request durations and increase load.

Retries should:

- Have a capped attempt count and overall deadline.
- Use exponential backoff and jitter.
- Retry only when the failure is likely transient.
- Not hold old connections or transactions while retrying.
- Not retry in lockstep across all replicas.
- Combine with circuit breakers/load shedding if the database is unavailable.

Acquisition timeouts usually signal pool saturation or that the database is not returning connections fast enough. Before retrying, check active connections, hold time, query latency, and pending waiters.

## 20. Connection leak detection and acquisition timeout

Acquisition timeout reports that a caller could not acquire a connection in time. It does not identify which borrower is holding a connection too long.

Some pools offer a leak detection threshold to log a stack trace when a connection is held past the threshold. This is a diagnostic tool; it is not a mechanism that automatically reclaims connections in valid use. Setting the threshold too low can cause false warnings on valid long transactions.

Monitor hold times and log borrow sites to locate paths missing close. Check exception, cancellation, timeout, early return, and async callback paths.

## 21. Metrics to monitor

A connection pool dashboard should include:

| Metric | Type | Meaning |
|---|---|---|
| `db_pool_active` | Gauge | Number of connections currently borrowed |
| `db_pool_idle` | Gauge | Number of available connections |
| `db_pool_max` | Gauge | Maximum pool size |
| `db_pool_pending` | Gauge | Number of waiting callers |
| `db_pool_acquire_seconds` | Histogram | Wait time to acquire a connection |
| `db_pool_acquire_timeout_total` | Counter | Count of acquisition timeouts |
| `db_connection_hold_seconds` | Histogram | Connection hold duration |
| `db_connection_creation_total` | Counter | Count of physical connection creations |
| `db_connection_creation_failure_total` | Counter | Failures creating connections |
| `db_query_seconds` | Histogram | Query execution time |
| `db_transaction_seconds` | Histogram | Transaction duration |
| `db_waiter_rejected_total` | Counter | Callers rejected by the admission gate |

Pool metrics can be exported via MXBeans or Micrometer integrations depending on the pool/framework. Actual metric names may vary. Labels should have low cardinality such as pool name, database role, and operation class; avoid full SQL strings, user IDs, or request IDs as labels.

Observe pool metrics alongside database metrics: active sessions, query latency, lock waits, CPU, I/O, and connection limits. High pool pending can stem from slow queries, connection leaks, database saturation, or an undersized pool; correlate signals instead of just raising the maximum.

## 22. Reading signs of pool saturation

Common symptom patterns:

| Observation | Likely causes to inspect |
|---|---|
| Active = max, idle = 0, pending rising | Pool is saturated |
| Acquire wait rising, query latency also rising | Database or queries are slow |
| Active = max, query latency low but hold time high | Application holding connections too long |
| Pending rising, database CPU low | Connection leak, pool sizing, or code path holding leases |
| Creation failures rising | Database/network/authentication issues or driver connect timeout |
| Acquisition timeouts rise after autoscaling | Total pool capacity across replicas exceeds database budget |
| Waiter rejections rising | Admission gate is protecting the application from overload |

A single metric snapshot is insufficient to conclude root cause. Inspect time series, per-request traces, and borrower stack traces when leak detection is enabled.

## 23. Testing timeouts and waiter bounds

Tests should cover:

1. Pool has idle connections: caller gets a connection promptly.
2. All connections are held: caller waits and receives a connection when a slot frees.
3. No connection returns before deadline: acquisition timeout triggers.
4. Waiter limit exceeded: new caller is rejected immediately.
5. Waiting thread is interrupted: waiter slot is released and interrupt status is preserved.
6. `getConnection()` fails after an app permit is granted: permit is released.
7. Query timeout or network timeout: connection is handled per driver/pool contract.
8. Exception inside transaction: rollback/close runs and slot is returned.
9. Scaling up replicas: total pool capacity stays within DB budget.
10. Slow or disconnected database: retries/backoff do not cause a storm.

Use latches/barriers to control when connections are held and returned in tests. Avoid using `Thread.sleep()` as proof that a queue reached a specific state.

## 24. Common design mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| Bounding only `maximumPoolSize` | Many callers still wait, tying up threads/heap | Add waiter limit/admission control |
| Acquisition timeout too long | Requests wait too long, queues retain resources | Tie to request deadline |
| Confusing acquisition timeout with query timeout | Queries can still run long after acquiring connection | Set per-phase timeouts |
| Increasing pool size when DB is saturated | Increases contention and lowers throughput | Measure DB capacity and hold time |
| Not closing Connection | Slots do not return to the pool | try-with-resources on every path |
| Holding connection during HTTP calls or file processing | Hold time rises, pool exhausts quickly | Narrow transaction and connection scope |
| Retrying timeouts immediately | Retry storm and larger queues | Backoff, jitter, retry budget |
| Semaphore protecting only one code path | Other paths still saturate the pool | Use a single shared admission gate for the pool |
| Configuring per-replica max independently | Total connections exceed DB limit | Budget for maximum replica count |
| Treating leak detection as auto-recovery | Valid in-use connections may be misunderstood | Use for diagnostics; fix ownership/cleanup |

## 25. Process for designing connection wait bounds

1. **Measure workload:** request rate, query rate, query latency, and connection hold time.
2. **Compute DB budget:** database limit minus reservations for admin, jobs, and other services.
3. **Choose pool size:** sum across all replicas and all pools.
4. **Set acquisition timeout:** do not exceed remaining request budget.
5. **Set waiter limit:** determine how many callers can wait without exceeding thread/heap budgets.
6. **Choose overload policy:** bounded wait, fail fast, priority, or degrade.
7. **Set query/network/transaction timeouts:** per phase and driver capability.
8. **Reduce hold time:** hold connections only for necessary database work.
9. **Instrument:** active, idle, pending, acquire wait, hold time, timeouts, and rejections.
10. **Load test:** verify bursts, slow database, autoscaling, cancellation, and recovery.

## 26. Review checklist

- [ ] Maximum pool size is calculated across total replicas and all pools.
- [ ] A finite connection acquisition timeout is configured.
- [ ] Maximum waiting callers are bounded or controlled by an equivalent admission gate.
- [ ] Queue overflow has a clear rejection/degradation policy.
- [ ] Waiter and DB permits are released on all success/error/interrupt paths.
- [ ] All code paths accessing the same pool go through the single admission gate if a bulkhead is used.
- [ ] Pool timeout, driver connect timeout, query timeout, and transaction timeout are not confused.
- [ ] Request deadlines are propagated across phases.
- [ ] Connection, Statement, and ResultSet are closed in the proper scope.
- [ ] Connections are not held while waiting on dependencies or non-transactional processing.
- [ ] Retries have backoff, jitter, deadlines, and attempt caps.
- [ ] Metrics exist for active/idle/pending, acquire wait, hold time, timeouts, and rejections.
- [ ] Headroom is reserved for migrations, monitoring, and operational tasks.
- [ ] Pool saturation, waiter bounds, timeouts, and autoscaling have been load tested.

A connection pool protects the database by capping physical connections; an acquisition timeout limits how long a caller waits; a waiter limit protects the application from unbounded queues. Size pools across all replicas, limit how many callers may wait, tie every timeout to the request deadline, and return connections immediately after database work finishes. Monitoring active, idle, pending, acquire wait, and hold time together allows operations to distinguish a slow database, an undersized pool, connection leaks, and application-side overload.
