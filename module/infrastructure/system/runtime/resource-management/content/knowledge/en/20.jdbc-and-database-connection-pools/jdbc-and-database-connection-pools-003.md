# Sizing Pools by Database Capacity and Connection Hold Time

## Objectives

A connection pool bounds the number of physical connections an application can use concurrently. An undersized pool forces requests to wait for connections even when the database still has capacity; an oversized pool can push the database into overload, increasing memory usage, context switching, lock contention, and latency.

Pool sizing must start from the database's safe connection budget, then allocate across all services and replicas. Next, use actual throughput together with application connection hold time to estimate required concurrency. Finally, verify through load testing and production metrics.

After this lesson, learners will be able to:

- Distinguish a physical connection from a connection lease borrowed by the application from a pool.
- Calculate a service's connection budget from database limits and other workloads.
- Multiply pool limits by maximum replica count, including rolling deployments and autoscaling.
- Use Little's Law to estimate held connections.
- Measure connection hold time and distinguish it from query execution time.
- Recognize pool saturation, database saturation, and queueing.
- Design short transactions, timeouts, and backpressure.
- Avoid deadlocks when a request needs to hold multiple connections.
- Verify pool sizes via load tests, metrics, and runbooks.

Examples use JDBC and HikariCP for illustration. Property names and lifecycle behavior must be verified against your deployed pool version. Numbers in examples are hypothetical for calculation purposes, not configurations suitable for every database.

## 1. Connection pools manage leases and physical connections

A JDBC DataSource can serve connections from a pool rather than opening a new physical connection for each `getConnection()` call.

When the application calls `getConnection()`, the pool grants a connection lease. When the application calls `Connection.close()`, the connection is usually returned to the pool for reuse; it does not necessarily close the TCP connection or physical session on the database.

~~~text
Application request
       |
       | DataSource.getConnection()
       v
Connection pool
       |
       +---- idle physical connection
       |
       +---- leased connection ----> JDBC work
                                      |
                                      | Connection.close()
                                      v
                                  return to pool
~~~

The pool manages physical connections, idle/leased states, wait times, and eviction policies. The application manages leases: acquiring a connection, using it within the scope of work, and returning it promptly.

Distinguish two operations:

- `Connection.close()`: for a pooled connection, typically returns the lease to the pool.
- `DataSource` or pool `close()`: the lifecycle owner shuts down the pool and releases physical connections owned by the pool.

Do not hold a connection lease longer than necessary. A held lease occupies a pool slot even if the thread is waiting on HTTP, processing JSON, or doing CPU work that does not need the database.

## 2. Database connection limits are not a single application's private budget

Databases typically enforce a maximum number of connections/sessions, but you should not allocate that entire limit to a single service.

A portion of connections must be reserved for:

- Administrators and operational tools.
- Monitoring, backups, migrations, and health checks.
- Replication, failover, or internal database components.
- Other services and batch workloads.
- Background tasks with separate execution windows.
- Headroom for deployments, autoscaling, or incidents.

Beyond configured limits, databases also have processing capacity limits. A database may accept 500 connections yet achieve optimal throughput at a much lower concurrency. Each session consumes memory, worker/process overhead, lock state, and scheduling cost.

Therefore, define two separate limits:

1. **Connection ceiling**: the number of connections allowed by the database or proxy.
2. **Sustainable concurrency**: the number of concurrent connections the database can process while still meeting throughput and latency SLAs.

The application's budget must stay below both limits.

## 3. Calculating a safe connection budget for a service

Let:

- `C_db`: configured connection limit or quota of the database/proxy.
- `C_safe`: database concurrency verified as sustainable under representative workloads.
- `C_admin`: reservation for administration and emergencies.
- `C_ops`: monitoring, migrations, backups, and operational tasks.
- `C_other`: budget for other services.
- `C_background`: batch workloads or background tasks.
- `C_headroom`: buffer for bursts and topology changes.

Connection budget available for the service under design:

\[
C_{\text{service}} =
\min(C_{\text{db}}, C_{\text{safe}})
- C_{\text{admin}}
- C_{\text{ops}}
- C_{\text{other}}
- C_{\text{background}}
- C_{\text{headroom}}
\]

If the database enforces multiple quotas—such as per-user, per-role, per-database, or proxy limits—apply the strictest limit along the service's connection path.

Do not calculate `C_safe` solely from `max_connections`. `C_safe` must be measured via load testing while observing database CPU, lock waits, I/O, query latency, memory, and throughput.

### Allocation example

Suppose a database has a limit of 150 connections. Load testing shows a concurrency level of 110 is the appropriate operating limit before p99 query latency spikes sharply. The operations team reserves:

| Item | Connections |
| --- | ---: |
| Administration and emergencies | 8 |
| Monitoring, backups, migrations | 7 |
| Other services | 30 |
| Background jobs | 10 |
| Headroom | 15 |
| Remaining for the service under design | 40 |

In this example:

\[
C_{\text{service}} = 110 - 8 - 7 - 30 - 10 - 15 = 40
\]

Although the database is configured for 150 connections, the service is allocated a maximum of 40 connections under the chosen budget.

## 4. Multiplying pool size by maximum replica count

Pool size is typically a per-application-instance limit. With multiple replicas, the total number of openable connections is the sum of pools across all instances.

Let:

- `N_max`: maximum number of replicas that can run simultaneously.
- `P_max`: `maximumPoolSize` per replica.
- `P_other`: other pools within the same service/instance.

Potential total connections:

\[
C_{\text{potential}} =
N_{\text{max}} \times
(P_{\text{max}} + P_{\text{other}})
\]

To stay within budget:

\[
P_{\text{max}} \leq
\left\lfloor
\frac{C_{\text{service}}}{N_{\text{max}}}
\right\rfloor
- P_{\text{other}}
\]

`N_max` must include realistic scenarios that can occur:

- Autoscaling reaching max replicas.
- Rolling deployments running old and new pods simultaneously.
- Blue/green deployments keeping both fleets active during a transition window.
- Replicas restarting while old replicas have not yet released all connections.
- Multiple regions or zones connecting to the same database.

### Per-replica example

A service has a 40-connection budget and a maximum of 4 replicas, where 4 already accounts for deployment surge:

\[
P_{\text{max}} = \left\lfloor \frac{40}{4} \right\rfloor = 10
\]

Each instance sets `maximumPoolSize` to 10. If an instance also has a reporting pool with a limit of 3, that reporting allocation must be subtracted from the budget of 10 or accounted for within the service's total pool budget.

If the system autoscales to 6 replicas while keeping pool size at 10, potential connections rise to 60 and exceed the budget. Reduce per-instance pool size, cap replicas, or reallocate capacity before enabling autoscaling.

## 5. When a service has multiple pools, sum them all

An application may create multiple DataSources:

- A pool to the primary transactional database.
- A pool to a read replica.
- Pools for tenants or schemas with separate policies.
- A pool for batch/reporting.
- Pools created by other libraries or modules.

Do not treat each pool independently and assign every pool the same limit. The sum of maximums across all pools on all replicas must fit within the corresponding connection budget.

If pools connect to the same database using different users, the database still has to handle the total sessions. If a pool connects through a proxy, verify how the proxy multiplexes or enforces its own limits; do not add or subtract based on assumptions without verifying the architecture.

## 6. Using Little's Law to estimate held connections

Little's Law describes the relationship between arrival rate, time spent in the system, and the average number of items present:

\[
L = \lambda \times W
\]

For a connection pool:

- `L`: average number of connection leases held by the application.
- `λ`: successful connection acquisitions per second.
- `W`: average connection hold time, from successful acquisition to close/return.

Thus:

\[
C_{\text{avg}} \approx
\lambda_{\text{acquire}} \times
W_{\text{hold}}
\]

Units must match. If throughput is acquisitions/second and hold time is in seconds, the result is the average number of concurrently held connections.

### Example

A service processes 300 transactions per second. Each transaction acquires one connection and holds it for an average of 25 ms:

\[
C_{\text{avg}} = 300 \times 0.025 = 7.5
\]

Roughly 8 connections are held on average under those measured conditions. This is an average, not the `maximumPoolSize` to configure.

If a single request acquires multiple connections or acquires connections multiple times, `λ` must be actual acquisitions rather than HTTP request count. If a transaction holds a connection across multiple phases, `W` must measure the entire lease duration.

## 7. Hold time matters more than single-query execution time

Connection hold time is the duration from when the pool grants a lease until the application returns it via `close()`.

It can include:

- Preparing statements and binding parameters.
- Executing queries/updates.
- Waiting on database processing.
- Reading ResultSets and mapping data.
- Application logic running while the transaction remains open.
- Waiting on locks or waiting on another operation.
- Committing or rolling back.
- Cleanup before returning the connection.

Query execution time is only part of hold time. A query running in 8 ms where the application holds the connection for 150 ms to process data or make HTTP calls inside the transaction occupies a pool slot for 150 ms.

### Example of holding a connection too long

~~~java
try (Connection connection = dataSource.getConnection()) {
    connection.setAutoCommit(false);
    Order order = loadOrder(connection, orderId);

    // Do not hold a transaction/connection while waiting on an external service.
    RiskResult risk = riskClient.check(order);

    updateOrder(connection, order, risk);
    connection.commit();
}
~~~

In this example, the connection is held throughout the entire `riskClient` call. If the external service slows to 500 ms, the pool can be tied up even though the database executes SQL for only a small fraction of that time.

Split the work so necessary reads/writes complete, return the connection, call the external service, and then open another short transaction if business rules allow. Design data consistency and race handling appropriately when splitting transactions.

## 8. Measuring hold time and time distributions

Do not measure only average hold time. Distributions often have a long tail:

- Most transactions hold connections briefly.
- Some transactions wait on locks.
- Some transactions read many rows or process batches.
- Some transactions hit network or database slowdowns.

Track:

- Average connection usage/hold time.
- p50, p95, and p99 hold time.
- Time spent waiting to acquire a connection.
- Active/leased connections.
- Idle connections.
- Threads waiting on the pool.
- Connection timeout count.

Some pools expose usage duration and acquisition duration metrics. If not, instrument around `getConnection()` and `close()` via a wrapper or datasource proxy. Do not log every query with sensitive payloads merely to measure hold time.

Distinguish:

- **Acquire latency**: time from calling `getConnection()` to receiving a lease.
- **Hold time**: time from receiving a lease to returning it.
- **Query latency**: time the database spends executing a statement or query.
- **Transaction duration**: time from transaction start to commit/rollback.

These metrics answer different questions. Rising acquire latency may indicate pool exhaustion; rising hold time may be the cause of pool exhaustion; rising query latency may indicate a busy database or a bad query plan.

## 9. From averages to a candidate pool size

Little's Law gives the average connections needed under steady-state conditions. Actual pool size needs to be higher than the average to absorb variance, while remaining within the database budget.

Process:

1. Measure peak acquire rate of a representative workload.
2. Measure average hold time and p95/p99 distributions.
3. Compute average concurrency using `λ × W`.
4. Identify bursts, batches, and periods with long transactions.
5. Pick a candidate pool size within the database budget.
6. Load test and step pool size up/down to find the optimal throughput point.

Do not multiply p99 hold time by peak acquire rate and treat the result as an exact pool size. Two percentile extremes do not necessarily coincide, and Little's Law uses steady-state averages. Percentiles help understand tail behavior and plan headroom, while load testing validates burst behavior.

### Example continued

Peak acquire rate is 300/sec, average hold time is 25 ms, and average concurrency is roughly 8. If load increases to 400/sec while average hold time stays 25 ms:

\[
C_{\text{avg, peak}} = 400 \times 0.025 = 10
\]

A pool size of 10 may lack headroom for bursts or long-tailed hold times. A pool of 12 can be a candidate to test, provided the database budget and total replica count allow it. Final tuning must rely on throughput, p99 latency, DB load, and acquire wait under load.

## 10. Oversized pools can slow down the database

Adding connections does not equate to adding throughput. Once the database is saturated, more connections can:

- Increase context switching and scheduling overhead.
- Increase memory consumed by sessions, backends, or workers.
- Increase the number of queries competing for CPU and I/O.
- Increase lock contention and deadlocks.
- Increase internal queues and p99 latency.
- Degrade cache locality or increase memory pressure.

An oversized pool allows many threads to send queries to the database simultaneously, slowing everything down. The pool should act as a concurrency cap protecting the database, not a number to maximize.

Find the point where increasing pool size no longer raises throughput or starts degrading p95/p99 latency. That point is usually far more useful than trying to consume all of `max_connections`.

## 11. Undersized pools also cause queueing

If the pool is smaller than concurrency demand:

- Threads must wait for connections to be returned.
- Acquire latency increases.
- Request timeouts may occur before queries even begin.
- Worker threads remain tied up waiting.
- Application queues grow and increase heap usage.

Do not automatically raise the pool size whenever pending threads appear. First inspect hold time and database load. If hold time rose due to slow queries or lock waits, enlarging the pool can overload the database further.

If the database still has headroom and acquire waits are high while active connections consistently hit maximum, controlled pool increases can improve throughput. Verify with load tests instead of tuning off a single chart.

## 12. The pool as backpressure at the database boundary

A pool limits how much work can hold connections concurrently. When the pool is full, new requests must wait or fail after timeout.

This is useful backpressure if queues are bounded and timeouts are appropriate. If all threads wait indefinitely, the pool fails to protect the broader system: worker threads, request state, and heap still grow.

Principles:

- Set a finite connection acquisition timeout.
- Bound request concurrency upstream of the pool.
- Use bounded queues for background work.
- Reject or shed load when the database cannot accept more work.
- Propagate an overall deadline across pool wait and query execution.
- Return connections as soon as they are no longer needed.

Do not place an unbounded queue in front of the pool. A queue merely shifts pressure from the database to application heap and threads.

## 13. Distinguishing pool exhaustion from database saturation

These two conditions look similar but require different responses:

| Signal | Pool exhaustion | Database saturation |
| --- | --- | --- |
| Active connections | Often hitting pool max | May be high or hitting DB limits |
| Pending acquire | Rising | May rise indirectly |
| Hold time | May rise due to app holding too long | Typically rises due to slow queries/locks/I/O |
| DB CPU/I/O | May still be low | Typically high or a DB resource is saturated |
| Query latency | May be normal | Typically rising |
| First action | Find long leases, leaks, or small pool | Reduce concurrency, optimize queries, or scale DB capacity |

Do not conclude there is a pool leak merely because active connections equal maximum. If legitimate workload is actively running and transactions are long, connections may be held legitimately. Inspect lease age, stack traces, active transactions, and running queries.

## 14. Keep transactions short and return connections early

A transaction should wrap the work requiring data consistency, not the entire business request if operations do not need the database.

Example:

~~~java
Order order;
try (Connection connection = dataSource.getConnection()) {
    connection.setAutoCommit(false);
    try {
        order = loadOrder(connection, orderId);
        reserveInventory(connection, order);
        connection.commit();
    } catch (Exception e) {
        try {
            connection.rollback();
        } catch (SQLException rollbackError) {
            e.addSuppressed(rollbackError);
        }
        throw e;
    }
}

RiskResult risk = riskClient.check(order);

try (Connection connection = dataSource.getConnection()) {
    connection.setAutoCommit(false);
    try {
        saveRiskResult(connection, orderId, risk);
        connection.commit();
    } catch (Exception e) {
        try {
            connection.rollback();
        } catch (SQLException rollbackError) {
            e.addSuppressed(rollbackError);
        }
        throw e;
    }
}
~~~

This example illustrates returning the connection before calling an external service. Splitting transactions can change semantics and create windows of intermediate state; use business states, idempotency, outbox, or sagas if the workflow needs consistency across multiple systems.

Do not hold ResultSet, Statement, or Connection open while waiting on users, message brokers, or remote services.

## 15. Closing Connection, Statement, and ResultSet properly

JDBC resources must be closed by scope. With a pooled DataSource, closing the Connection returns the lease to the pool.

~~~java
String sql = "select status from orders where id = ?";

try (Connection connection = dataSource.getConnection();
     PreparedStatement statement = connection.prepareStatement(sql)) {
    statement.setLong(1, orderId);

    try (ResultSet resultSet = statement.executeQuery()) {
        if (resultSet.next()) {
            return resultSet.getString("status");
        }
        return null;
    }
}
~~~

Try-with-resources closes ResultSet, Statement, and Connection in reverse order of opening. The connection is returned to the pool whether the query succeeds or throws an exception.

Do not store a Connection in a shared field for multiple requests to use. A connection lease belongs to a single unit of work; never share it concurrently across threads.

## 16. Leak detection and over-held connections

Connection leaks happen when the application acquires a lease and fails to return it, often due to missing close on an exception path or storing a Connection in a collection.

Signs:

- Active connections steadily climb and do not drop after requests finish.
- Idle connections remain at 0 for long periods.
- Pending acquire counts rise.
- The pool emits connection leak warnings.
- Some requests wait until acquisition timeout.

HikariCP provides a leak detection threshold to log the stack trace where a connection was borrowed if the lease exceeds a configured threshold. This is a diagnostic tool, not an auto-reclaim mechanism.

The threshold must exceed the longest expected valid connection hold time. If set too low, logs will fill with false positives for valid long transactions or batches. If set too high, leaks are detected slowly.

Do not substitute leak detection for try-with-resources. Also do not close a connection from another thread merely because it has been held long; doing so can corrupt an active transaction. Investigate the owner, stack, and query before intervening.

## 17. Sizing when a thread requires multiple connections

A normal request should hold one connection at a time. However, some code nests calls such that the same thread holds a first connection and then requests a second connection.

Example:

1. T1 acquires connection A and holds it.
2. T1 calls a sub-service, which tries to acquire connection B.
3. All other connections in the pool are held by other threads in a similar state.
4. All threads wait for a next connection and cannot release the connection they hold.

This is pool-locking or resource deadlock.

A formula to avoid deadlock in a simple model:

\[
P_{\min} = T_n \times (C_m - 1) + 1
\]

Where:

- `T_n`: number of concurrent threads that may participate.
- `C_m`: maximum connections each thread may hold simultaneously.
- `P_min`: minimum pool size to avoid multi-connection deadlock in the assumed model.

For example, 8 threads each capable of holding up to 2 connections:

\[
P_{\min} = 8 \times (2 - 1) + 1 = 9
\]

This is a resource-deadlock avoidance condition under a specific model, not a formula for optimal throughput or database capacity. It does not replace the DB budget and does not guarantee good application latency.

A better solution is usually to avoid nested acquisition, return connections before calling other components, or enforce a consistent acquisition order.

## 18. Timeouts at each layer

Timeouts to distinguish:

| Timeout | Controls |
| --- | --- |
| Pool acquisition timeout | Wait time to acquire a connection lease |
| Statement/query timeout | Statement execution limit per driver/database |
| Transaction timeout | Total time a transaction is allowed to exist |
| Network/socket timeout | Network I/O wait time per driver |
| Overall request deadline | End-to-end business operation duration |

Pool acquisition timeout does not bound query execution. Query timeout also does not necessarily roll back the transaction or return the connection if the application continues holding the lease.

When the deadline expires:

1. Stop waiting on the pool or cancel the operation per API.
2. Cancel the statement if supported by the driver and appropriate.
3. Roll back the transaction if it is in a state requiring rollback.
4. Close Statement/ResultSet/Connection.
5. Record the timeout at the right layer.

Configure timeouts according to the overall deadline and remaining time budget. Avoid allowing a 30-second pool wait followed by a 30-second query when the request SLA is already exceeded.

## 19. Example budgeted HikariCP configuration

Suppose calculations and load tests confirm each instance is allowed at most 10 connections. An illustrative configuration:

~~~java
HikariConfig config = new HikariConfig();
config.setJdbcUrl(jdbcUrl);
config.setUsername(username);
config.setPassword(password);

config.setMaximumPoolSize(10);
config.setMinimumIdle(2);
config.setConnectionTimeout(1000);
config.setMaxLifetime(1500000);

HikariDataSource dataSource = new HikariDataSource(config);
~~~

Meaning of the values:

- `maximumPoolSize` bounds total connections for this pool on one instance.
- `minimumIdle` is the number of idle connections the pool tries to maintain; it is not the total cap.
- `connectionTimeout` is the acquisition wait before the pool throws an error.
- `maxLifetime` caps connection age in the pool; set it below any age limit enforced by the database or network if one exists.

The numbers 10, 2, 1,000 ms, and 25 minutes are illustrative only. Do not copy them directly without calculating total replicas, measuring hold time, and verifying DB limits.

Do not set `minimumIdle` equal to `maximumPoolSize` solely to keep the pool full. Across many replicas, a large `minimumIdle` can create a connection burst on deploy or restart. Choose a fixed or elastic policy based on traffic patterns and database capability.

## 20. Connection lifetime, keepalive, and database timeouts

Databases, proxies, or firewalls may close idle connections after a period. The pool must detect invalid connections and avoid handing out stale ones.

Common pool-dependent settings:

- `maxLifetime`: maximum age of a physical connection.
- `idleTimeout`: idle duration before excess connections are evicted.
- `keepaliveTime`: periodic check/keepalive interval for idle connections if supported by the pool.
- Validation or connection test: how connection usability is verified.

Do not set arbitrary values:

- `maxLifetime` should be shorter than any external lifetime limit if the infrastructure enforces one.
- Keepalive should not generate excessive traffic or exceed database limits.
- `idleTimeout` only takes effect when the pool holds excess connections above its maintained minimum.
- Do not run validation queries too frequently if the driver/pool already has an appropriate mechanism.

Verify against documentation for your exact database, proxy, driver, and pool versions. A configuration that works in staging may fail in production behind a different firewall or proxy.

## 21. Load testing to find the right pool size

Pool size cannot be chosen by formula alone. Load tests must find the balance among throughput, latency, and DB resources.

Process:

1. Use production-like datasets, query mixes, and transactions.
2. Start with a small pool size as baseline.
3. Step up request load incrementally.
4. Measure throughput, p95/p99 latency, acquire wait, and hold time.
5. Simultaneously measure DB CPU, memory, active sessions, lock waits, I/O, and query latency.
6. Increase pool size in steps within the allowed budget.
7. Identify the point where throughput stops growing significantly while latency/DB load rises.
8. Select a pool size with burst headroom that stays below sustainable concurrency.
9. Repeat at maximum replica count and during rolling deployments.

Also test:

- Short requests mixed with long queries.
- Transactions with lock contention.
- Batches or reports.
- Slow database or elevated network latency.
- Replica restarts.
- Autoscaling and rolling deployments.
- Slow downstreams that increase connection hold time.

Do not benchmark with a single trivial query and extrapolate to the whole application. Query mix and transaction scope govern actual concurrency.

## 22. Pool metrics to monitor

Common metrics:

| Metric | Meaning |
| --- | --- |
| Active/leased connections | Connections currently held by the application |
| Idle connections | Connections available to grant |
| Total connections | Total connections in the pool |
| Pending threads | Threads waiting for a connection |
| Acquire latency | Time spent waiting for a lease |
| Usage/hold duration | Connection hold duration |
| Connection timeout count | Failures to acquire a connection within timeout |
| Connection creation rate | Frequency of opening physical connections |
| Connection close/eviction | Number of discarded connections |
| Leak detection warnings | Warnings for leases exceeding threshold |

Track per pool and per instance. Aggregate across the whole cluster to compare against the database budget; viewing a single instance can miss total connections exceeding the limit.

## 23. Database metrics to monitor

Pool metrics must be read alongside database metrics:

- Total sessions/connections and active sessions.
- CPU, memory, and worker/backend count.
- Query throughput and query latency.
- Lock waits, deadlocks, and open transactions.
- Disk I/O, buffer/cache hits, and temporary spills.
- Replication lag or failover state if applicable.
- Rejected connections or session limit events.

If pool active is high and acquire waits increase while DB CPU is low, connections may be held too long in the application or transactions may be waiting on something else.

If DB CPU, lock waits, or I/O are high while query latency rises, the database may already be saturated. Increasing the pool then typically increases competing queries.

## 24. Diagnosing pool exhaustion

When pending threads rise or acquisition timeouts occur:

1. Identify which pool and how many replicas are affected.
2. Compare active, idle, total, and maximum.
3. Inspect acquire latency, hold time, and leak warnings.
4. Inspect stack traces of the longest-held connection leases if tooling supports it.
5. Check long-open transactions, lock waits, and slow queries.
6. Look for HTTP/RPC calls or CPU work running while connections are held.
7. Check for nested connection acquisition.
8. Cross-reference DB active sessions, CPU, I/O, and connection ceiling.
9. Shed load or fix the cause of long holds before enlarging the pool.
10. Increase pool size only if the database has capacity and the cluster total stays within budget.

Do not randomly kill sessions or close connections solely to lower active counts. That can fail transactions or leave data in undesirable states. Session intervention must follow database runbooks and involve business owners.

## 25. Slow or unreachable database incidents

When the database slows down, connection hold time usually increases. The pool fills faster even if the request rate stays constant.

If a pool has 10 connections and each lease grows from 20 ms to 500 ms, average concurrency at the same acquire rate increases 25x. Requests begin queueing, threads block, and timeouts cascade.

Mitigations:

- Keep pool caps within DB budget; do not grow them unboundedly.
- Use finite acquisition timeouts.
- Set statement/query and transaction timeouts.
- Pause or throttle batch/background work.
- Use circuit breakers or load shedding at the request layer where appropriate.
- Keep queues bounded and return controlled errors.
- Recover in stages when the database returns to avoid a reconnect storm.

After a failover or database restart, many instances may open new connections simultaneously. Pool initialization and retries need limits, backoff, and jitter to prevent a connection storm.

## 26. Rolling deployments and connection surges

Suppose a normal cluster has 4 replicas, each with a max pool of 10 connections. Potential total is 40.

During a rolling deployment, if the system temporarily runs 5 replicas due to surge, total potential becomes 50. If the database budget only allows 40, a steady-state-safe configuration can still exceed the limit during deployment.

Account for:

- `maxSurge` or overlapping old/new replicas.
- Shutdown time of old pods.
- Connections still leased when pods receive SIGTERM.
- `minimumIdle` when multiple new pods start simultaneously.
- Retries/reconnects after failover.

Solutions include limiting surge, shrinking per-replica pools, draining requests before shutdown, staggering startups, or reserving a dedicated deployment budget. Do not check only steady-state replica counts.

## 27. Read/write split and separate pools

An application may use separate pools for primary and read replicas:

- Primary pool serves write transactions and reads requiring strict consistency.
- Read pool serves queries that can tolerate replica lag.
- Reporting pool can enforce low concurrency to avoid impacting primary traffic.

Total connections per database endpoint must be budgeted separately. If primary and replica share underlying infrastructure or failover can redirect traffic, budget for the scenario where all requests hit a single endpoint.

Do not automatically fail over reads to a replica when the primary fails if consistency or permissions disallow it. Pool separation does not replace failover and consistency design.

## 28. Pool sizing and application thread limits

Worker thread count should not be chosen equal to pool size alone. With 200 request workers and a pool of 10 connections, at most ~10 workers can hold connections simultaneously; others can wait.

This can be valid backpressure if queues and timeouts are bounded. However, if workers wait too long for connections, they still tie up threads and other request resources.

Design approaches:

- Cap concurrency of endpoints/jobs requiring the database.
- Separate executors for background batches and main requests.
- Enforce bounded queues.
- Do not hold a connection while waiting on a semaphore or remote service.
- For workloads that can be asynchronous, separate I/O waiting from database leases where semantics allow.

Do not mechanically set pool size equal to server thread count. The database has its own budget and typically does not need one connection per existing thread.

## 29. Connection pool sizing checklist

- [ ] Know connection limits of the database, proxy, and user/role.
- [ ] Measured sustainable concurrency using a representative workload.
- [ ] Reserved connections for admin, monitoring, backups, and headroom.
- [ ] Summed all pools targeting the same database.
- [ ] Multiplied pool max by maximum replica count plus deployment surge.
- [ ] Measured acquire rate and connection hold time.
- [ ] Distinguished acquire latency, hold time, query latency, and transaction duration.
- [ ] Used Little's Law to estimate average concurrency.
- [ ] Used load testing to verify the candidate pool size.
- [ ] Checked database CPU, memory, lock waits, I/O, and query latency.
- [ ] Kept transactions short and excluded unnecessary remote calls.
- [ ] Closed Connection, Statement, and ResultSet on every exit path.
- [ ] Never shared a single Connection lease concurrently across threads.
- [ ] Configured acquisition timeout, query timeout, and overall deadline.
- [ ] Bounded concurrency and queues at the application layer.
- [ ] Enabled leak detection for diagnostics, not as a substitute for cleanup.
- [ ] Checked for nested acquisition and pool-locking.
- [ ] Prepared runbooks for pool exhaustion, DB saturation, and reconnect storms.
- [ ] Tested rolling deployments, autoscaling, and failover.

Connection pool sizing is a problem of allocating a finite database resource. Calculate the budget from the database's sustainable capacity, subtract reservations for other workloads, and divide by the maximum replica count including deployments. Multiply throughput by lease hold time to estimate average concurrency, but choose the final pool size using load tests and metrics. Short transactions, finite timeouts, bounded queues, and clear ownership ensure the pool protects the database rather than becoming a bottleneck.
