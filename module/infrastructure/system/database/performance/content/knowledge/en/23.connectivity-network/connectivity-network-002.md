# Connection Pools, Active Connections, and Queues

Applications typically process many concurrent requests, while each database connection consumes memory, sockets, session state, and management resources on both the client and server. Creating a new connection for every SQL statement increases network handshake, authentication, and session initialization overhead. Conversely, opening too many connections simultaneously can place memory, scheduling, context-switching, locking, and I/O pressure on the database. A connection pool eliminates most connection lifecycle overhead by reusing a bounded set of connections.

Optimizing a connection pool is not just about increasing `maximumPoolSize`. You must understand how many connections the application is borrowing, how many are idle, how many requests are waiting, connection hold time, limits across all application instances, and the actual capacity of the database. A pool that is too small creates queues in the application; a pool that is too large can push the queue down into the database and slow down every query. The goal is to maintain a concurrency level aligned with the database's processing capacity while bounding queues and wait times so the system degrades in a controlled manner.

In DATABASE_PERFORMANCE, the connection pool is part of the query path alongside SQL, execution plans, indexes, transactions, and network resources. Therefore, both pool wait and SQL execution time must be measured; looking at active connection count alone cannot tell you whether the database is overloaded or the application is holding connections improperly.

## 1. What is a connection pool?

A connection pool manages a set of database connections that are pre-created or created on demand. When a request needs to access the database, the application borrows a connection from the pool, uses it for a period of time, and then returns it to the pool for another request to reuse.

Basic lifecycle:

1. The application requests a connection.
2. The pool provides an idle connection if one is available.
3. If no connection is available and the pool has not reached its limit, the pool may create a new connection.
4. If the pool has reached its limit, the request must wait in a queue.
5. When the request finishes, the connection is returned to the pool.
6. The pool validates, retains, reuses, or closes the connection according to configuration.

A pool manages physical or logical connections depending on the library and architecture. In common JDBC pools, the `Connection` object the application receives is typically a proxy/wrapper. Calling `close()` causes the wrapper to return the underlying connection to the pool rather than immediately closing the database socket.

### 1.1. Why not create a connection for each SQL statement?

Creating a new connection can involve:

- Opening a TCP socket and performing a handshake.
- Performing a TLS handshake if the connection is encrypted.
- Authenticating the user.
- Configuring session settings, transaction defaults, timezone, role, or schema.
- Allocating state and resources on the database server.
- Setting up driver and protocol state in the application.

When a request runs only a short query, connection creation overhead can exceed SQL execution time. Reusing connections reduces this overhead and helps control the number of database sessions.

However, a pool does not make SQL queries themselves faster. A query missing an index can still scan millions of rows when run on a reused connection. The pool mainly manages database access and application-side concurrency.

### 1.2. A pool is not a query result cache

A connection pool holds connections and session state. It does not automatically cache SELECT results to return to subsequent requests. Data caches, plan caches, and application caches are separate mechanisms.

A reused connection can retain session state if the application or driver fails to reset it properly. This differs from data caching and can cause bugs if a subsequent request inherits the previous request's schema, role, isolation level, timezone, or session variables.

## 2. Pool states and metrics

To interpret pool health accurately, distinguish the following concepts:

| Metric | Meaning |
|---|---|
| Maximum pool size | Maximum number of connections the pool is allowed to manage |
| Active / in-use | Connections currently borrowed by the application |
| Idle / available | Connections ready to be handed out to requests |
| Pending / waiting | Requests waiting for a connection |
| Total | Total connections currently in the pool, usually active plus idle |
| Acquire time | Time from when a request asks for a connection until it receives one |
| Usage / hold time | Time the application holds a connection before returning it |
| Creation time | Time required to create a new connection |
| Timeout count | Number of times a connection could not be acquired within the timeout |

Metric names may differ across HikariCP, DBCP, c3p0, frameworks, and proxies. Understand the meaning rather than relying on names alone.

### 2.1. Active connections

An active connection is a connection currently borrowed by the application. It may be executing SQL, waiting for database results, or simply held in code without running any statement.

Thus, a high active count does not necessarily mean the database is running many queries. An application might hold a connection while:

- Waiting on a call to another HTTP service.
- Processing data or serializing JSON.
- Waiting on a user or message broker.
- Performing CPU work that does not need the database.
- Forgetting to close a `ResultSet`, `Statement`, or `Connection`.
- Opening a transaction and failing to commit/rollback.

If active stays near maximum for a sustained period, measure usage time and determine where connections are being held.

### 2.2. Idle connections

An idle connection is a connection sitting in the pool and not currently borrowed by a request. Idle is not necessarily wasteful: it allows the next request to obtain a connection immediately without creating a new one.

Keeping too many idle connections can consume database-side sessions and memory. Keeping too few can increase connection creation overhead during sudden traffic spikes. Balance this according to traffic patterns, connection creation time, and database limits.

### 2.3. Pending requests and queues

Pending is the number of requests waiting for the pool to supply a connection. Queuing occurs when demand to borrow connections temporarily exceeds the number of connections available to hand out.

A brief spike in pending during a burst can be normal. Continuously rising pending counts, rising acquire latency, and timeouts indicate the pool or database cannot keep up with the request rate.

A queue does not create additional processing capacity. It only holds requests waiting. If the queue is unbounded, when the database is overloaded, waiting requests can grow until they exhaust threads, memory, and deadlines across the entire application.

## 3. How does pool size affect the database?

Each connection typically corresponds to a session or a stateful execution unit on the database. Depending on the engine, a session can consume background memory, session memory, workers, or scheduling slots. Many concurrent connections can increase:

- Memory used for sessions and query execution.
- Number of workers requiring scheduling and context switching.
- Number of queries competing for CPU, I/O, and buffer cache.
- Likelihood of lock contention on hot rows or indexes.
- Number of concurrent transactions and old data versions that must be retained.
- Pressure on connection management, authentication, and the network.

Increasing pool size can improve throughput when the database still has capacity and the application was previously constrained by connection count. Past a certain point, however, throughput may plateau or drop while latency and contention rise.

### 3.1. Pool too small

When the pool is too small relative to required concurrency:

- Requests wait for connections even though the database still has capacity.
- Acquire latency and pending counts rise.
- Application threads are tied up while waiting.
- A single query holding a connection for a long time can block many short requests behind it.

However, do not immediately increase the pool whenever you see pending requests. If connections are being held too long due to slow SQL or long-running transactions, enlarging the pool just pushes more queries into the database and can worsen the situation.

### 3.2. Pool too large

A large pool allows many queries to run simultaneously. If the database is already saturated on CPU or I/O, adding connections does not increase completed work per second. They merely compete for resources, increasing context switching, lock waits, and memory pressure.

For example, a database handles roughly 40 concurrent queries efficiently for its current workload. If the application opens 300 connections and all run heavy queries simultaneously, the database may have to schedule far more work than its real capacity. Individual query latency rises, connections are held longer, and the pool saturates even faster.

The optimal number must be measured by query type, schema, indexes, hardware, engine, and load level. There is no universal rule that each CPU core needs a fixed number of connections.

## 4. Calculating total connections across the whole system

`maximumPoolSize` usually applies to one pool inside one process or application instance. When running multiple pods/VMs, total connections can be a multiple of that value.

Example:

| Component | Count | Max pool per instance | Max total |
|---|---:|---:|---:|
| API service | 6 | 20 | 120 |
| Worker service | 3 | 10 | 30 |
| Reporting service | 2 | 8 | 16 |
| Application total | 11 | — | 166 |

The database also needs connections for DBAs, migrations, monitoring, replication, schedulers, and other services. Therefore, you cannot allocate the entire `max_connections` limit to a single application's pool.

### 4.1. Connection budget formula

A simple budgeting approach:

\[
N_{\text{app}} =
\sum_{i=1}^{k}
R_i \times P_i
\]

Where:

- \(R_i\) is the number of replicas in application group \(i\).
- \(P_i\) is the maximum pool size per replica.
- \(N_{\text{app}}\) is the maximum total connections the pools can open.

The budget should satisfy:

\[
N_{\text{app}} + N_{\text{other}} + N_{\text{reserve}}
\leq N_{\text{db-limit}}
\]

`N_other` represents connections for tasks outside the main applications; `N_reserve` is operational and failover headroom. This formula is only a configuration ceiling. The maximum permitted connection count is not the number of connections the database can process efficiently at once.

### 4.2. Account for scale-out and failover scenarios

If autoscaling increases replicas from 6 to 15, the total pool can more than double even though each replica's configuration did not change. If two clusters point to the database simultaneously during a region switch, total connections can temporarily exceed normal steady state.

When budgeting, account for:

- Maximum replicas allowed by the autoscaler.
- Rolling deployments where old and new versions coexist.
- Blue/green deployments with two clusters running in parallel.
- Failover and the window before old nodes close all connections.
- Separate pools for read/write, tenants, or different datasources.
- Connections opened by migrations, monitoring, and admin tools.

Do not inspect configuration on only a single pod. Check actual total sessions on the database and reconcile them against running pools/replicas.

## 5. Using connection hold time to estimate concurrency

A useful way to estimate connection demand is Little's Law:

\[
L = \lambda \times W
\]

Where:

- \(L\) is the average number of items in the system.
- \(\lambda\) is the average completion or arrival rate, in items per second.
- \(W\) is the average time an item spends in the system.

For a pool, you can approximate the average number of held connections:

\[
C_{\text{avg}} \approx \lambda_{\text{db}} \times T_{\text{hold}}
\]

`T_hold` is the time a request holds a connection, including SQL execution time and any time the application keeps the connection between operations. You must use measured connection hold time, not SQL time alone.

For example, a workload completes 500 database operations per second and each operation holds a connection for an average of 40 ms:

\[
500 \times 0.040 = 20
\]

Average usage corresponds to roughly 20 held connections if each operation needs one connection over non-overlapping intervals. This is a starting point for benchmarking, not a conclusion that pool size must equal 20. You must add headroom for bursts, latency distribution, long transactions, and multiple SQL statements per connection.

### 5.1. Measuring connection hold time

Suppose a request:

1. Borrows a connection.
2. Runs a SELECT for 15 ms.
3. Transforms data for 80 ms.
4. Calls an HTTP service for 200 ms.
5. Runs an UPDATE for 10 ms.
6. Returns the connection.

SQL runs for only 25 ms, yet the connection is held for roughly 305 ms. The pool must be sized for the 305 ms window. If the HTTP call is moved outside the transaction/connection, usage time can drop significantly.

### 5.2. Do not size on averages alone

If p95 usage time is much higher than the mean, a few long requests can occupy connections and force short requests to wait.

Inspect histograms of acquire time and usage time, not just averages. Track p95/p99, the number of requests holding connections for long durations, and the breakdown by query type.

## 6. Queues, backpressure, and concurrency limits

A pool acts as a concurrency limiter. When all connections are borrowed, new requests must wait or be rejected after a timeout.

A useful queue needs bounds:

- Maximum number of waiting requests.
- Maximum wait time.
- Number of threads or tasks allowed to wait.
- Rejection or load-shedding policy when thresholds are exceeded.

Backpressure is the mechanism that signals upstream callers that the system cannot accept more work at the current rate. Instead of letting requests queue indefinitely, the application can return transient errors, reduce concurrency, rate-limit, or offload work to a durable queue.

### 6.1. Why do long queues cause cascading latency?

When the database slows down:

1. Connections are held longer.
2. Active connections approach the pool limit.
3. New requests queue in the pool.
4. Application threads are occupied while waiting.
5. Thread pools exhaust and requests at the HTTP layer also queue up.
6. Request deadlines expire before SQL even runs.
7. Clients retry, generating more requests and increasing load.

This is a negative feedback loop. Timeouts, queue limits, rate limits, and retry policies must work together to break the cycle.

### 6.2. Queues do not replace processing capacity

Enlarging a queue can only absorb short bursts if the database can drain the backlog afterward. If the sustained arrival rate exceeds the database's completion rate, the backlog continues to grow. In that case, you must shed load, scale capacity carefully, or optimize queries.

A large queue can mask an incident for a few minutes and then cause all requests to time out at once. Size queue capacity based on deadlines and recovery ability, not on the maximum number of threads the application can spawn.

## 7. Connection wait time and timeouts

Acquire timeout limits how long a request waits for the pool to supply a connection. It differs from query timeout and lock timeout:

| Timeout | What does it bound? |
|---|---|
| Pool acquisition timeout | Time waiting to borrow a connection from the pool |
| Connection creation timeout | Time to create a new connection, if separately configurable by the library |
| Query/command timeout | Time waiting for statement results in the driver |
| Statement timeout | Execution limit on the database server |
| Lock timeout | Time waiting to acquire a lock |
| Transaction timeout/deadline | Time for the entire transaction or unit of work |

Example for an API with a 1-second deadline:

- Pool acquire timeout: 150 ms.
- Statement timeout: 600 ms.
- Client command timeout: 700 ms.
- Remaining budget reserved for application processing and sending the response.

This is only a budget allocation example. If pool wait already consumes 150 ms, the remaining budget for the request shrinks accordingly. Do not set a query timeout larger than the API's deadline and leave the application waiting for a result that is no longer useful.

When an acquire timeout occurs, usually no SQL has been sent to the database yet. Logging the error as a query timeout misleads diagnosis when the true cause is pool exhaustion.

## 8. Connection lifecycle and resource management

A connection must be returned to the pool whether the SQL succeeds, fails, times out, or throws an exception in code. If the application forgets to close a connection, the pool cannot reuse it and the active count can climb steadily until hitting the maximum.

### 8.1. Use try-with-resources in Java

With JDBC, `Connection`, `PreparedStatement`, and `ResultSet` must all be closed. Try-with-resources ensures `close` is called even when exceptions occur:

~~~java
String sql = "SELECT id, status FROM orders WHERE id = ?";

try (Connection connection = dataSource.getConnection();
     PreparedStatement statement = connection.prepareStatement(sql)) {
    statement.setLong(1, orderId);

    try (ResultSet resultSet = statement.executeQuery()) {
        if (resultSet.next()) {
            return new OrderStatus(
                resultSet.getLong("id"),
                resultSet.getString("status")
            );
        }
    }
}
~~~

In a JDBC pool, `connection.close()` returns the connection to the pool. Failing to close connections can cause leaks; closing multiple times is usually handled by the wrapper, though you should not rely on that behavior.

### 8.2. Do not hold connections during non-database work

Avoid this pattern:

~~~java
try (Connection connection = dataSource.getConnection()) {
    Order order = loadOrder(connection, orderId);
    PaymentResult result = paymentClient.charge(order);
    updatePayment(connection, orderId, result);
}
~~~

If the payment service takes 2 seconds, the connection is held for the entire wait even though the database is doing nothing. If a transaction is open, locks may also be held throughout the network call.

A better design is usually:

1. Read data in a short transaction.
2. Commit and return the connection.
3. Call the external service outside the transaction.
4. Open a new transaction to write the result, using status/idempotency to handle retries.

This cannot be applied mechanically if business logic requires atomicity across multiple systems; in that case, use a saga, outbox, or an appropriate coordination protocol rather than holding connections and locks during network calls.

### 8.3. Transactions must have clear boundaries

A connection can be returned to the pool once its transaction commits or rolls back. Do not keep transactions open across unnecessary operations.

A long transaction can:

- Hold row/table locks for a long time.
- Retain snapshots and old data versions.
- Increase deadlocks or lock waits.
- Hold connections and reduce available pool capacity.
- Delay vacuum/undo cleanup or log truncation depending on the engine.

Pool sizing cannot compensate for transactions prolonged by application design.

## 9. Java configuration example with HikariCP

HikariCP is a popular JDBC connection pool. Example configuration:

~~~properties
spring.datasource.hikari.maximum-pool-size=16
spring.datasource.hikari.minimum-idle=4
spring.datasource.hikari.connection-timeout=500
spring.datasource.hikari.idle-timeout=600000
spring.datasource.hikari.max-lifetime=1740000
spring.datasource.hikari.validation-timeout=1000
~~~

General meaning:

- `maximum-pool-size`: maximum number of connections in the pool.
- `minimum-idle`: target number of idle connections the pool tries to maintain.
- `connection-timeout`: maximum time to wait for a connection, in milliseconds.
- `idle-timeout`: how long an idle connection can be retired when the pool has more than `minimum-idle`.
- `max-lifetime`: maximum lifetime of a connection before the pool replaces it.
- `validation-timeout`: maximum time to validate that a connection is still usable.

These values only illustrate configuration syntax, not a recommendation to copy verbatim. `maximum-pool-size=16` must be calculated alongside replica count and database limits. Setting `minimum-idle` lower than maximum lets the pool scale with load, though it can add connection creation time during bursts. Some workloads need more idle connections pre-warmed; measure to confirm.

### 9.1. Leak detection

HikariCP provides `leakDetectionThreshold` to warn when a connection is held longer than a threshold. This is a diagnostic tool, not an automatic mechanism to reclaim leaked connections.

A long-held connection may be:

- A true leak from forgetting to close.
- A legitimate but long-running transaction.
- A slow or blocked query.
- Code holding a connection while calling an external service.

Inspect the stack trace and usage duration to distinguish these cases. Setting the threshold too low triggers false positives; setting it too high detects leaks too late.

### 9.2. maxLifetime and connections closed by infrastructure

Some databases, proxies, firewalls, or load balancers close connections after a timeout. `maxLifetime` should be shorter than the infrastructure layer's lifetime limit where possible, so the pool proactively replaces connections before they are closed unexpectedly.

Do not set `maxLifetime` too short, as that causes churn: many connections must repeatedly re-authenticate and re-initialize. Pools typically stagger retirement times to avoid mass simultaneous closures; check your library version's behavior.

### 9.3. Keepalive and validation

Validation detects unusable connections before handing them to requests. Keepalive can prevent proxies or firewalls from closing idle connections, though it generates extra background traffic.

Do not enable a heavy validation query on every borrow if the driver supports JDBC4 `isValid()` or a more efficient mechanism. Check the configuration of your pool and driver.

## 10. Combining pools with thread pools and request concurrency

If a web server has 300 request threads while the datasource has only 20 connections, at most roughly 20 requests can concurrently borrow connections from that pool. Remaining requests must wait.

This is not necessarily a bug. Limiting concurrency can protect the database. However, if hundreds of threads are stuck in acquire wait, they can exhaust the thread pool and degrade endpoints that do not even need the database.

### 10.1. Limit concurrency before the pool

You can use a semaphore, bulkhead, or per-endpoint concurrency limit so only a bounded number of requests enter the database-accessing section. When the limit is reached, new requests are rejected or queued in a controlled way.

Conceptual example:

~~~java
if (!databasePermit.tryAcquire()) {
    throw new ServiceOverloadedException();
}

try {
    return service.executeDatabaseWork();
} finally {
    databasePermit.release();
}
~~~

Permits must be released in `finally`. Permit counts must be coordinated with pool size and other paths sharing the same database; do not grant permits equal to maximum pool size independently to every endpoint if they share one pool.

### 10.2. Virtual threads do not increase database capacity

Virtual threads reduce thread overhead in the application and allow more tasks to wait on I/O. They do not give the database extra CPU, memory, or workers. If thousands of virtual threads simultaneously request from a 20-connection pool, still at most 20 connections are granted and the rest must wait or be throttled.

Pools and concurrency limits still must be sized to database capacity, even when the application uses virtual threads or reactive programming.

## 11. Application-side pools and connection poolers/proxies

Two layers are commonly encountered:

- Application pool: manages connections from each application process to the database or proxy.
- Database-side pooler/proxy: accepts many client connections and multiplexes them onto fewer server connections, if the pooling mode allows.

For example, PgBouncer has these modes:

| Mode | How server connections are assigned | Implications |
|---|---|---|
| Session pooling | Holds a server connection for the entire client session | Better session-state compatibility, less multiplexing |
| Transaction pooling | Assigns a server connection for a transaction, returns after COMMIT/ROLLBACK | Higher sharing, restricts session-dependent features |
| Statement pooling | Returns server connection after each statement; disallows multi-statement transactions | More restrictive and unsuitable for all applications |

Transaction pooling can be incompatible with session state such as temporary tables, session-level `SET`, session-scoped advisory locks, cursors held across transactions, or prepared statements as expected by the application. Support for certain features has evolved across PgBouncer versions; verify documentation and actual configuration.

Not every database proxy can multiplex every kind of workload. When using a pooler, distinguish client connections, server connections, pools per database/user, and waiting requests at both layers.

### 11.1. Avoid double queuing

If the application pool has a large queue and the proxy also has a large queue, requests can wait at multiple layers. This obscures wait times and can cause deadlines to expire before SQL reaches the database.

Set ordered timeouts and measure:

- Application pool wait time.
- Proxy/server pool wait time.
- Lock wait time.
- SQL execution time.

Each request should carry a trace or correlation ID to stitch these segments together.

## 12. Reading signs of pool saturation

A pool can be in the following states:

| Active | Idle | Pending | Initial interpretation |
|---:|---:|---:|---|
| Low | High | 0 | Pool has headroom, no sign of saturation |
| Near max | Low | 0 | Pool utilization is high without queuing yet; check trend and usage time |
| At max | 0 | Increasing | Pool saturated, requests are waiting |
| Low | Low | Increasing | Pool may be creating connections slowly, connections failing, or metrics misaligned in time |
| High | High | 0 | Max pool may be large with part of connections idle; inspect total and real demand |

This is a preliminary reading. Combine it with acquire latency, connection creation, database session count, query duration, and wait events.

### 12.1. Pool saturated while database is not busy

This can happen when:

- The application holds connections during external service calls.
- Connection leaks exist.
- Transactions stay idle or open too long.
- The pool has faulty connections or slow validation.
- Some requests are blocked at another layer while still holding connections.

Inspect leak detection stack traces, connection usage duration, transaction age, and database session states.

### 12.2. Database saturated even though pool is not full

The database can slow down due to I/O, CPU, memory pressure, or lock contention before the pool reaches maximum. As query duration rises, active connections gradually increase because connections are held longer.

Inspect actual execution plans, physical reads, wait events, lock blockers, sort/hash spills, and throughput. Do not enlarge the pool merely because active count is rising; determine whether the database has capacity to accept more queries.

## 13. Diagnosis and observability

### 13.1. Application-layer metrics

Monitor per pool:

- Active, idle, total, and maximum.
- Pending/waiting threads.
- Acquire latency p50/p95/p99.
- Connection usage duration p50/p95/p99.
- Connection creation and validation failures.
- Acquire timeouts and connection leak warnings.
- Count of connections retired or closed abnormally.
- Count of requests holding connections longer than a threshold.

Break metrics down by datasource, service, replica, and workload. Cluster-wide aggregates can hide a single leaking pod or one saturated pool.

### 13.2. Database-layer metrics

Cross-reference with:

- Session/connection count by state.
- Active queries, idle sessions, and idle-in-transaction sessions.
- CPU, memory, IOPS, and read/write latency.
- Lock waits, deadlocks, and wait events.
- Transaction age and open transaction count.
- Commit/rollback throughput.
- Query count, query duration, and physical/logical reads.

If the pool reports 20 active connections while the database sees only 5 running queries, the gap may be idle-in-transaction connections or the application holding connections without sending SQL.

### 13.3. Trace a request end to end

A useful trace separates these spans:

1. Waiting on connection pool.
2. Sending SQL statement.
3. Database execution and waiting for results.
4. Reading result set.
5. Processing data in the application.
6. Returning connection to the pool.

Recording only total repository method duration makes it hard to tell whether a slow request was caused by acquire wait, SQL, or code holding the connection after the query finished.

## 14. Controlled pool sizing workflow

1. **Measure workload:** requests/transactions per second, SQL statements per request, and connection hold time.
2. **Separate workloads:** API, batch, reporting, workers, and migrations have different characteristics.
3. **Calculate fleet-wide budget:** multiply pool size by maximum replicas, plus other clients and database reserve.
4. **Pick initial pool size:** use Little's Law and occupancy data to choose a test value, rather than a rigid formula.
5. **Bound concurrency:** ensure total concurrent queries do not exceed database capacity under a representative workload.
6. **Set queue/acquire timeouts:** bound wait time and prevent unbounded backlogs.
7. **Measure under load:** ramp concurrency gradually while monitoring throughput, p95/p99, CPU, I/O, lock waits, and pending counts.
8. **Find the saturation point:** identify where increasing the pool stops raising throughput or sharply worsens latency.
9. **Inspect usage time:** hunt for long transactions, connection leaks, and non-database work during borrow windows.
10. **Test scale-out/failover:** test at maximum replica count and under rolling deployment scenarios.
11. **Adjust:** tune pool size, queries, indexes, transaction boundaries, or backpressure based on evidence.
12. **Monitor post-deployment:** alert on abnormal increases in pending counts, acquire p95, active/max ratio, or timeouts.

### 14.1. Pool size experiment example

Suppose a service can scale up to 8 replicas. Test three configurations:

| Pool per replica | Max total connections | Questions to answer |
|---:|---:|---|
| 8 | 64 | Is throughput sufficient? How are pending and acquire p95? |
| 12 | 96 | Does throughput increase? Do database CPU/I/O saturate? |
| 16 | 128 | Do gains continue, or do latency, lock waits, and memory pressure worsen? |

Run the same workload and dataset with the same database configuration. Choose the configuration that meets target throughput, maintains stable latency, and leaves headroom for operational tasks. If pool 16 does not increase throughput while raising p99, 8 or 12 may be a better fit.

Do not pick a configuration solely because pending is 0. An oversized pool can eliminate the application-side queue while creating a longer queue inside the database.

## 15. Common design mistakes

- **Increasing `maximumPoolSize` on every timeout:** can overload the database further.
- **Looking only at active connections:** cannot tell whether connections are running SQL or held idle by application code.
- **Ignoring replica count:** a reasonable per-process pool can exceed limits upon scale-out.
- **Allowing unbounded queues:** requests wait past deadlines and tie up threads.
- **Holding connections during HTTP calls or CPU work:** inflates usage time even when SQL is fast.
- **Failing to close connections on exception paths:** causes leaks and pool exhaustion.
- **Returning connections with open transactions:** the next request may inherit transaction or session state.
- **Setting `minIdle` equal to maximum unnecessarily:** holds many idle sessions and increases database pressure.
- **Setting `maxLifetime` too short:** causes connection churn and continuous re-authentication.
- **Setting acquire timeout too long:** masks saturation and causes requests to hit deadlines elsewhere.
- **Confusing pool timeouts with query timeouts:** leads to misdiagnosing root causes.
- **Sharing one unbounded pool across vastly different workloads:** long reports can starve API requests of connections.
- **Assuming virtual threads remove connection limits:** the database still has session and processing limits.
- **Using transaction pooling without checking session state:** can break assumptions about temporary tables, `SET`, or prepared statements.
- **Benchmarking only at low load:** misses the saturation point and queuing behavior under bursts.

## 16. Connection pool operations checklist

- [ ] Measured active, idle, pending, total, and maximum per pool.
- [ ] Collected histograms for acquire time and connection usage time.
- [ ] Distinguished pool wait, query timeout, lock timeout, and connection creation.
- [ ] Calculated total connections across all replicas, services, and datasources.
- [ ] Reserved budget capacity for DBAs, monitoring, replication, and migrations.
- [ ] Validated pool size under representative load and scale-out scenarios.
- [ ] Verified database CPU, memory, I/O, and lock waits are not saturated at the chosen pool size.
- [ ] Configured request queue limits, acquire timeouts, and backpressure.
- [ ] Ensured connections are closed on every success and exception path.
- [ ] Kept transactions short and avoided holding connections during external service calls.
- [ ] Reset session state before connections return to the pool.
- [ ] Configured leak detection and alerts for long-held connections appropriately.
- [ ] Aligned `maxLifetime` with database/proxy/firewall limits.
- [ ] Applied appropriate concurrency limits across API, batch, and reporting workloads.
- [ ] Measured queues at both application pool and server pool if using a proxy/pooler.
- [ ] Tested failover, rolling deployment, and retry behavior when the pool is exhausted.

A connection pool enables connection reuse and bounds concurrency from the application to the database. Active, idle, and pending counts show how the pool is being utilized; acquire time and usage time explain where requests wait and how long connections are held. Size pools based on connection occupancy time, database capacity, and total replica count, then apply bounded queues and timeouts. When a pool saturates, distinguish slow SQL, lock contention, long transactions, and connection leaks before increasing connection count.
