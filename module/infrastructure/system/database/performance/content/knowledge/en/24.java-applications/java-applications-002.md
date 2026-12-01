# HikariCP: Connection Count, Wait Times, and Usage Metrics

Java applications typically do not open a new database connection for each SQL statement and close the physical connection afterward. Establishing a connection can be costly in both time and resources on the application and the database side. A **connection pool** maintains a group of already-created connections, allowing threads to borrow a connection while accessing data and return it to the pool for other requests to use. HikariCP is a popular connection pool in the Java ecosystem, designed to manage connection lifecycles and allocation with low overhead.

A pool can become a bottleneck if sized too small, configured with inappropriate timeouts, or if the application holds connections for too long. Conversely, a pool that is too large can push too many sessions onto the database, increasing context switching, memory usage, lock contention, and query latency. Therefore, you should choose connection counts based on database capacity and actual concurrency, configure timeouts according to the request's time budget, and monitor active, idle, pending, acquire time, and usage time metrics.

In the **DATABASE_PERFORMANCE** module, this lesson connects database performance with how Java applications consume connection resources. You will learn the connection lifecycle in HikariCP, how to choose `maximumPoolSize` and `minimumIdle`, distinguish the various timeouts, read metrics to identify pool saturation or connection leaks, and validate configuration under representative load. The goal is to maintain just enough connections, bound wait times, and help the database process load steadily.

## 1. What Problem Does a Connection Pool Solve?

A physical JDBC connection may require DNS, TCP handshake, TLS, authentication, database session allocation, and session state initialization. If an application creates a connection for every statement, these costs repeat and can cause sudden load spikes on the database.

HikariCP keeps a set of open connections. When a request needs the database, the application calls `DataSource.getConnection()`. The pool returns an idle connection if available; if all connections are currently borrowed and the pool has not reached its limit, HikariCP can create a new connection; if the limit is reached, the request must wait until a connection is returned or `connectionTimeout` expires.

When the application calls `Connection.close()` on a connection provided by HikariCP, the call normally returns the proxy connection to the pool for reuse. It does not mean immediately closing the underlying physical TCP connection. The pool can still close physical connections when they reach end of lifetime, encounter errors, are no longer needed, or when the pool shuts down.

### Simplified Lifecycle

```text
Java Request
    |
    v
DataSource.getConnection()
    |
    +---- Idle connection available? ---- Yes ----> Borrow connection
    |                                                 |
    +---- Below maximumPoolSize?                      v
    |             |                              Execute SQL
    |            Yes                                  |
    |             |                                   v
    |     Create connection                   close() / return to pool
    |                                                 |
    +---- Full ---------------------------------------+
                  |
                  v
           Wait up to connectionTimeout
                  |
          Connection acquired / timeout
```

A pool throttles concurrent connections from a single application instance to the database. It does not automatically limit the total number of connections across all pods, servers, batch jobs, admin tools, or other services. Total connection load must be budgeted at the system-wide level.

## 2. Basic States and Metrics of HikariCP

HikariCP typically exposes measurements for connection counts and usage durations. Exact metric names depend on version, integration, and registry, but the core concepts include:

| Metric | Meaning | How to Interpret |
|---|---|---|
| Active connections | Number of connections currently borrowed by the application | Sustained high values may indicate slow queries or insufficient pool capacity |
| Idle connections | Number of connections ready for requests | Being 0 during peak hours can be normal if pending is 0; read alongside other metrics |
| Total connections | Total physical connections currently in the pool | Usually between `minimumIdle` and `maximumPoolSize` depending on config and load |
| Pending threads | Number of threads waiting to borrow a connection | Sustained non-zero pending indicates queuing at the pool |
| Connection acquire time | Time from request until a connection is received | High values slow down requests before SQL even starts |
| Connection usage time | Time a connection is held from borrow to return | High values may result from slow queries, long transactions, or code holding connections too long |
| Connection timeout count | Number of times a connection could not be acquired before deadline | Investigate the pool, database, and connection lifecycle |
| Connection creation/close | Number of connections created and closed | Large fluctuations may suggest mismatched min/max settings, connection errors, or lifetime issues |

### Active, Idle, and Pending Must Be Read Together

A single point-in-time snapshot is not enough to conclude the pool has a problem. For example, `active = maximumPoolSize` for a few seconds may just reflect a brief burst. If `active` stays pinned at the ceiling, `idle = 0`, `pending` rises, and acquire latency climbs, the pool is building a queue.

If `active` is low, `idle` is high, and pending is always 0, the pool may be larger than needed. However, check peak cycles, batch jobs, and load ramp-ups before shrinking it.

### Acquire Time vs. Usage Time

- **Acquire time** measures how long a request waits for the pool to supply a connection. This is the portion of time a request may be blocked before starting its query.
- **Usage time** measures how long the application holds a connection. It includes SQL execution time, reading results, work inside the transaction, and anything else happening before returning the connection.

If acquire time is high while usage time is short, check pool size, concurrent requests, and connection creation speed. If usage time is high, look for slow queries, long transactions, large result sets, or code holding connections while waiting on other work.

## 3. Choosing maximumPoolSize

`maximumPoolSize` is the limit on physical connections a HikariDataSource can maintain. When borrowed connections hit this limit and no idle connections remain, new threads must wait.

Do not mechanically set the pool size equal to concurrent requests or web server threads. A database has limits on CPU, I/O, memory, sessions, locks, and parallel query capacity. Too many connections can force the database to context-switch across many sessions, increasing contention and lowering throughput.

### System-Wide Connection Budgeting

Suppose a service has 6 replicas, each with a pool max of 20 connections. That service alone can open up to 120 connections. Add background workers, reporting services, migrations, and admin tools, and total sessions can be substantially higher.

One way to budget is:

\[
C_{application} = N_{replicas} \times P_{max}
\]

Then add other connection sources and compare against the database limit:

\[
C_{total} = C_{application} + C_{jobs} + C_{admin} + C_{other}
\]

Leave headroom for failovers, rolling deployments, autoscaling, and administrative connections. During rollouts, old and new versions can coexist briefly, temporarily increasing active pools.

### A Smaller Pool Can Be Faster Than a Larger Pool

A smaller pool caps the concurrency entering the database. Excess requests queue in the application instead of spawning more sessions competing for resources inside the database. If the database is already saturated, enlarging the pool can increase lock wait times, CPU context switches, and p99 latency without increasing committed transactions.

The goal is not to keep `active` pinned at `maximumPoolSize`. The goal is to achieve required throughput with acceptable wait times and latency while leaving the database capacity to serve other workloads.

### Heuristics Are Only Starting Points

Some HikariCP guides cite empirical formulas based on CPU core counts and effective storage spindles as a starting point for experimentation. These are not universal formulas for every workload, cloud database, SSD, or I/O-bound query mix. Start from the database session budget and test realistic concurrency; never ship an empirical number to production without measuring.

### Avoid One Pool per Request or Tenant

Normally, an application creates one or a few `DataSource` instances managed over the application lifecycle. Never create a new HikariDataSource per request. If every tenant or module creates its own pool, total connections scale with tenant count and become hard to control. Only use multiple pools when there is a clear reason such as separating read/write workloads, different databases, or load isolation; sum the limits of all pools together.

## 4. minimumIdle and Pool Scaling Behavior

`minimumIdle` is the minimum number of idle connections the pool tries to maintain. If left unconfigured, HikariCP generally defaults to fixed-pool behavior with minimum idle matching maximum pool size. Setting `minimumIdle` lower than `maximumPoolSize` allows the pool to scale with load and close excess idle connections after an appropriate period.

### Fixed Pool

A fixed pool keeps connection count close to maximum pool size. The advantage is that when load spikes, connections are already ready; the application rarely incurs connection creation cost during peaks. The downside is holding many sessions open even during low traffic.

### Elastic Pool

An elastic pool maintains a minimum number of connections, expands when needed, and can shrink when idle. This reduces idle sessions during quiet periods, but during sudden load bursts, creating new connections can increase acquire time. If the database or network initializes connections slowly, test warm-up and peak bursts.

`idleTimeout` only applies when the pool is allowed to shrink below maximum size—that is, when `minimumIdle` is lower than `maximumPoolSize`. Connections are not closed if doing so would drop the pool below minimum idle. Do not use `idleTimeout` as a way to bound query or transaction duration.

## 5. Distinguishing the Timeouts

HikariCP has multiple timeouts for different stages. Setting them all to the same value or raising all of them when errors occur usually hides the root cause.

| Parameter | What It Controls | On Expiration |
|---|---|---|
| `connectionTimeout` | Maximum time to wait for a connection from the pool | `getConnection()` fails, typically throwing `SQLTransientConnectionException` |
| `validationTimeout` | Maximum time to verify a connection is still valid | Validation fails to finish in time; value must be less than `connectionTimeout` |
| `idleTimeout` | How long an idle connection above minimum can be retired | The pool may close excess idle connections |
| `maxLifetime` | Maximum lifetime of a physical connection in the pool | Connection is retired; in-use connections are normally removed only when returned |
| `keepaliveTime` | Interval to check/keep alive idle connections | Pool may ping idle connections; must be less than `maxLifetime` |
| `leakDetectionThreshold` | Warning threshold for a connection borrowed too long | Logs a warning with a stack trace; does not automatically reclaim the connection |

Parameters and valid ranges can vary by HikariCP version. Always check the documentation for the exact version in use.

### connectionTimeout

`connectionTimeout` is how long a request waits for an available connection. It is neither a query timeout nor a transaction timeout. If the pool is full because queries are running slowly, increasing `connectionTimeout` only makes requests wait longer; it does not make the database faster.

Set the timeout to fit the request deadline. For example, if an API has a 2-second deadline, do not let connection acquisition alone wait 30 seconds before returning an error. Leave time for the query, result processing, and response.

### validationTimeout

Validation timeout bounds how long connection validation can take. It must be smaller than connection timeout so validation does not exceed the acquisition wait budget. For JDBC drivers supporting `Connection.isValid()`, HikariCP can normally use this mechanism; only configure `connectionTestQuery` when the driver requires a custom test query per its documentation.

### maxLifetime

Some firewalls, load balancers, proxies, or database servers close connections after a fixed duration. `maxLifetime` should be shorter than that limit so the pool proactively replaces connections before infrastructure drops them unexpectedly. HikariCP normally does not retire an in-use connection mid-operation; an expired connection is removed once returned to the pool.

Do not set `maxLifetime` too low or you create churn: constantly closing/opening connections, increasing authentication and database load. Do not set it longer than infrastructure limits if that causes connections to die unexpectedly.

### keepaliveTime

Keepalive can prevent idle connections from being closed by network devices or proxies due to inactivity. HikariCP only checks idle connections; it does not run keepalive on connections currently borrowed by the application. `keepaliveTime` must be less than `maxLifetime` and align with infrastructure idle timeout policies.

### leakDetectionThreshold

Leak detection warns when a connection has been borrowed longer than the threshold. It is a diagnostic tool, not a timer that automatically closes connections. A valid long-running query can also trigger the warning. Use the stack trace to locate where the connection was borrowed and verify it is returned on every success and error path.

## 6. Using Connections Properly in Java

Always return connections to the pool even when a query throws an exception. With plain JDBC, use try-with-resources:

```java
public Customer findCustomer(DataSource dataSource, long customerId)
        throws SQLException {
    String sql = "SELECT customer_id, display_name "
               + "FROM customer WHERE customer_id = ?";

    try (Connection connection = dataSource.getConnection();
         PreparedStatement statement = connection.prepareStatement(sql)) {
        statement.setLong(1, customerId);

        try (ResultSet resultSet = statement.executeQuery()) {
            if (!resultSet.next()) {
                return null;
            }
            return new Customer(
                    resultSet.getLong("customer_id"),
                    resultSet.getString("display_name"));
        }
    }
}
```

When `Connection.close()` is called, HikariCP receives the connection back for reuse. `Statement` and `ResultSet` objects must also be closed to release associated resources.

### Do Not Hold Connections While Doing Non-Database Work

Avoid this pattern:

```java
try (Connection connection = dataSource.getConnection()) {
    updateOrder(connection);
    paymentGateway.callRemoteService(); // May wait on network for several seconds
    writeAuditRecord(connection);
}
```

While calling the payment service, the connection remains held even though the database is idle. If many requests do this simultaneously, active connections rise and the pool quickly drains.

Design short transactions and coordinate external actions via business state, outbox, or saga patterns where appropriate. However, do not split transactions arbitrarily if doing so breaks atomicity required by business logic.

### Transaction Scope Must Be Explicit

In Spring, the transaction manager typically borrows a connection when the transaction begins accessing the database and returns it when the transaction completes. A `@Transactional` method spanning multiple service calls can hold a connection longer than expected. Avoid placing network calls, sleeps, file I/O, or user waits inside a transaction.

Do not manually open connections inside a framework-managed transaction unless you understand how the transaction manager binds connections to threads. Use `JdbcTemplate`, JPA repositories, or access mechanisms configured to participate in the same transaction.

## 7. Pool-Locking and Holding Multiple Connections per Thread

A special edge case occurs when each thread can hold multiple connections at the same time. If every thread already holds one connection and each waits for a second connection, the pool may have no idle connections left for any thread to make progress. This is pool-locking.

A theoretical bound often cited to avoid this kind of deadlock is:

\[
P_{min} = T_n \times (C_m - 1) + 1
\]

Where:

- (T_n) is the number of concurrent threads that can hold connections.
- (C_m) is the maximum number of connections each thread can hold simultaneously.
- (P_{min}) is the minimum pool size under this multi-connection holding model.

For example, if 8 threads can each hold up to 2 connections simultaneously, the formula gives 9. This formula avoids one form of pool-locking under those assumptions; it is not a formula for choosing optimal database pool size.

A better design is usually to reduce the number of connections held concurrently per thread, avoid nested transactions or unnecessary multi-datasource access, and keep resource acquisition order consistent. If multiple connections per thread are unavoidable, test for deadlocks at both the pool and database layers.

## 8. Configuring HikariCP in Spring Boot

Spring Boot normally auto-configures HikariCP as the default pool when the library is on the classpath and the application provides datasource settings. It can be configured in `application.yml`:

```yaml
spring:
  datasource:
    url: jdbc:postgresql://db-host:5432/appdb
    username: app_user
    password: ${DB_PASSWORD}
    hikari:
      pool-name: app-db-pool
      maximum-pool-size: 12
      minimum-idle: 4
      connection-timeout: 1500
      validation-timeout: 1000
      idle-timeout: 300000
      max-lifetime: 1500000
      keepalive-time: 120000
      leak-detection-threshold: 0
```

These numbers are configuration examples, not universal recommendations. `maximum-pool-size: 12` must be evaluated alongside replica count and database session limits. `connection-timeout: 1500` is 1.5 seconds; it must fit the request deadline and normal latency. `leak-detection-threshold: 0` disables leak warnings; only set a positive threshold during investigation or for a clear operational reason.

### Configuring in Java

```java
HikariConfig config = new HikariConfig();
config.setJdbcUrl(jdbcUrl);
config.setUsername(username);
config.setPassword(password);
config.setPoolName("app-db-pool");
config.setMaximumPoolSize(12);
config.setMinimumIdle(4);
config.setConnectionTimeout(1500);
config.setValidationTimeout(1000);
config.setMaxLifetime(1_500_000);

HikariDataSource dataSource = new HikariDataSource(config);
```

The application must manage the `HikariDataSource` lifecycle as a shared component. On application shutdown, the pool should be closed once to release connections and internal threads. Never create a new datasource per repository or request.

### Be Careful with Environment-Specific Config

A pool size suited for a single-instance dev machine may not fit production with many replicas. Calculate total connections across autoscaling max replicas, background jobs, and rolling deployments. Do not store database passwords in committed config files; use a secret manager or environment variables per deployment policy.

## 9. Measuring HikariCP with Micrometer and JMX

HikariCP can expose metrics via Micrometer or JMX. In Spring Boot Actuator, with proper metrics configuration, pool metrics are typically exported under names starting with `hikaricp.connections`. Exact full names and tags depend on Spring Boot, Micrometer, and HikariCP versions.

Common quantities to monitor:

- `active`: number of connections currently borrowed.
- `idle`: number of idle connections.
- `pending`: number of threads waiting for a connection.
- `max`: pool ceiling.
- `min`: minimum idle level.
- `timeout`: count of expired connection waits.
- `acquire`: time to acquire a connection.
- `usage`: time a connection is held.
- `creation`: time to create a new connection if the integration exports this metric.

### Observability Setup

With Spring Boot Actuator and an appropriate Micrometer registry, you can inspect metrics endpoints according to your application's security configuration. For example, Actuator endpoints typically have paths like `/actuator/metrics`; a specific metric might be `/actuator/metrics/hikaricp.connections.active`. Do not expose metrics endpoints publicly without proper access controls and information filtering.

HikariCP also supports JMX via the `registerMbeans` setting. JMX is useful in some operational environments, but administrative ports and authentication must be properly secured.

### Naming Pools and Choosing Tags

Use recognizable `poolName` values like `orders-db-pool` or `reporting-db-pool` to distinguish multiple pools. Avoid creating high-cardinality tags like user ID, request ID, or SQL parameters; metrics can bloat monitoring memory and become difficult to aggregate.

## 10. Reading Metrics for Diagnosis

### Case A: Pool Saturation

Symptoms:

- `active` is frequently equal to `max`.
- `idle` is near 0.
- `pending` stays above 0.
- Acquire time and timeout count increase.

Investigation steps:

1. Identify which queries hold connections longest via usage time and query fingerprints.
2. Check lock waits, slow queries, I/O, and transaction durations in the database.
3. Check whether application code holds connections during API calls or unrelated work.
4. Compare total pool limits across all replicas against database session capacity.
5. Only increase maximum pool size if the database has spare capacity and tests prove throughput improves.

### Case B: High Usage Time but Low Pending

The pool is not necessarily saturated, yet connections are held for a long time. Causes may include slow queries, returning too many rows, slow `ResultSet` reading in the app, or transactions wrapping too many operations. Examine query durations and the time from borrowing to returning connections.

### Case C: Pending Rises Even Though the Database Looks Idle

Check connection creation, network, DNS, TLS, authentication, database connection limits, and connection validation. The pool may be taking too long to create new connections, or many connections may be retiring simultaneously. Check HikariCP logs and JDBC driver errors.

### Case D: Low Active Yet Timeouts Still Occur

Verify you are looking at the right pool, whether multiple datasources/pools exist, when timeouts occur, and whether requests are waiting on connection creation. The pool might be closed, the database might be rejecting new connections, or timeouts may be coming from a different pool.

### Case E: Connection Leak

If active climbs steadily over time and never returns to baseline, and pending grows even without matching request rate growth, connections may not be getting returned. Enable leak detection temporarily during investigation, inspect stack traces, audit all exception paths, and ensure try-with-resources or the transaction manager closes resources.

Leak detection only warns that a connection was held longer than the threshold. A valid long-running transaction can also trigger a warning. Verify the code path and usage time before concluding there is a leak.

## 11. HikariCP Does Not Replace Query Timeouts

Timeouts must be configured at the proper layer:

| Layer | Example | Scope |
|---|---|---|
| HTTP/request | Request deadline or gateway timeout | Total request processing time |
| Connection pool | Hikari `connectionTimeout` | Waiting to borrow a connection |
| JDBC statement | `Statement.setQueryTimeout()` or driver setting | Statement execution wait time as supported by driver |
| Transaction | Framework/database transaction timeout | Maximum allowed transaction lifetime |
| Network/database | Socket timeout, server-side statement timeout | Waiting on network response or server-side limit |

If a request deadline is 3 seconds, the sum of pool wait, SQL execution, result processing, and response serialization must fit within that budget. Setting `connectionTimeout` to 10 seconds can cause requests to exceed their deadline before SQL even begins.

Query timeout does not always guarantee the server immediately stops all work. Cancellation behavior depends on the driver and DBMS; test to confirm the statement is actually canceled and the transaction is left in a valid state.

## 12. Aligning Pool Sizing with Database Capacity

The pool is a load-throttling valve. Sizing it requires considering both processing capacity and other workloads sharing the database.

### Limits to Account For

- Database connection/session limit and reserve capacity for administration.
- Maximum replicas during autoscaling or rolling deployments.
- Pools for APIs, workers, schedulers, batch jobs, and reporting.
- Connections from migrations, monitoring, backups, and operational tools.
- Concurrent queries the database can handle without sharp spikes in lock waits, CPU, or I/O latency.
- Long-running transactions or analytical queries that hold connections for extended periods.

### Do Not Optimize a Pool in Isolation

If an API has a pool of 20 connections while the database can only handle 40 concurrent transactions cleanly for the overall workload, two replicas alone can consume the entire budget. If background workers also open 20 connections per replica, the API can suffer session contention even when its own pool is not full.

You can separate read/write or OLTP/analytics workloads using distinct datasources, read replicas, or queues. However, every additional pool represents a new connection budget; enforce total limits and priority policies.

### Queuing at the Application Tier

A smaller pool may cause requests to queue in the application. That can be preferable to flooding the database with excessive concurrent queries, provided the queue is bounded. If requests wait too long, fail fast with controlled overload errors or shed load early rather than holding thousands of threads waiting on connections.

Combine connection pools with bounded executors, bulkheads, backpressure, and request deadlines to control total concurrency. Avoid unbounded queues, which turn overload into runaway latency and memory growth.

## 13. Testing Pool Configuration

Never choose pool size from single-request benchmarks or a laptop environment. Test with production-like workloads:

1. Determine read/write ratio, SQL durations, transaction lengths, and concurrent requests.
2. Pick several small, medium, and large `maximumPoolSize` values within the database budget.
3. Hold data, query mix, replica count, and database configuration constant.
4. Measure commit throughput, p50/p95/p99, acquire time, usage time, pending, timeouts, and database session count.
5. Monitor database CPU, I/O, lock waits, memory, log flushes, and connection churn.
6. Test peak bursts, rolling deployments, database failovers, and network interruptions.
7. Verify the pool recovers after closed connections or database restarts.
8. Select the configuration that achieves target throughput with stable latency and headroom for other traffic.

### The Throughput Curve

As pool size increases, throughput may initially rise because more queries run concurrently. Beyond a certain point, the database saturates; throughput flattens or drops while p99, lock waits, and active sessions keep climbing. The right operating point usually sits just before saturation, with enough headroom for spikes and other services.

Do not compare only HTTP requests/second. Measure successful transaction commits in the database, timeouts/retries, and data correctness. A larger pool may accept more requests upfront while completing fewer successfully.

## 14. Illustrative Configuration and Interpretation

```yaml
spring:
  datasource:
    hikari:
      pool-name: checkout-db-pool
      maximum-pool-size: 10
      minimum-idle: 3
      connection-timeout: 1200
      validation-timeout: 800
      max-lifetime: 1500000
      keepalive-time: 120000
      leak-detection-threshold: 0
```

Suppose the service runs at most 5 replicas, each with a pool max of 10. The checkout service alone can open up to 50 connections. If the database reserves only 60 sessions for the checkout application, very little margin remains for migrations, workers, monitoring, and admin tasks. If autoscaling grows to 8 replicas, the maximum becomes 80 and can exceed the budget.

In this example, `connection-timeout` of 1.2 seconds is the wait limit for acquiring a connection, not query duration. `max-lifetime` of 25 minutes is an illustrative value; it must be shorter than any proxy/database timeout if infrastructure enforces a tighter limit. `keepalive-time` must be smaller than max lifetime. Leak detection is disabled; enable it temporarily when investigating long-held connections.

Do not copy this configuration blindly across every service. A batch worker with long transactions, an OLTP API with tight request deadlines, and a reporting job may each require different pool sizes, timeouts, and concurrency limits.

## 15. Diagnostic Checklist for Connection Acquisition Errors

When logs show errors like `Connection is not available, request timed out`, check in order:

1. Which pool name threw the error, and what are its current max/min settings?
2. At the time of the error, what were active, idle, total, and pending counts?
3. When did acquire time and timeout count begin rising?
4. Did connection usage time increase? Are requests or transactions holding connections too long?
5. Is the database experiencing slow queries, lock waits, CPU/I/O saturation, or session exhaustion?
6. Did a deploy, autoscaling event, or batch job cause pool counts to jump suddenly?
7. Are there network, DNS, TLS, authentication, or connection validation errors?
8. Are there connection leaks, N+1 queries, huge result sets, or remote calls inside transactions?
9. Is the pool churning connections constantly due to maxLifetime/idleTimeout or infrastructure errors?
10. Do timeouts align with request deadlines and retry policies?

Do not automatically retry infinitely when connection acquisition fails. Retries add more waiting requests and can amplify an outage. Use bounded retries with exponential backoff and jitter when an operation is safely retryable; for write transactions, require idempotency or outcome verification before re-executing.

## 16. Common Mistakes

1. **Setting maximumPoolSize huge to eliminate timeouts:** can overload the database and increase latency.
2. **Calculating pool size for a single instance:** forgetting to multiply by replicas, workers, and other pools.
3. **Raising connectionTimeout to mask pool saturation:** requests merely wait longer.
4. **Confusing connectionTimeout with query timeout:** already-running SQL uses separate driver/database timeouts.
5. **Holding connections while calling external APIs:** reduces connections available for other queries.
6. **Not using try-with-resources:** exceptions can prevent connections from being returned.
7. **Treating leak detection as an automatic leak fixer:** it only warns about long-held connections.
8. **Setting minimumIdle equal to maximumPoolSize everywhere:** can hold too many sessions during low traffic.
9. **Setting maxLifetime longer than proxy/database limits:** connections can be closed unexpectedly mid-use.
10. **Enabling connectionTestQuery unnecessarily:** adds an extra round trip when JDBC `isValid()` is already well supported.
11. **Monitoring only active connections:** ignoring pending, acquire time, usage time, and database waits.
12. **Using unbounded queues when the pool is full:** turns overload into growing latency and memory consumption.
13. **Creating multiple DataSources uncontrollably:** total connections grow unexpectedly.
14. **Evaluating by request rate instead of successful commits:** misses timeouts, retries, and rollbacks.

## 17. Pre-Deployment Checklist

- [ ] Calculated total maximum connections across all replicas, pools, workers, and operational tools.
- [ ] Reserved sessions for administration, migrations, failovers, and other services.
- [ ] Selected `maximumPoolSize` via load testing with representative database workloads.
- [ ] Determined `minimumIdle` based on warm-up needs, baseline traffic, and session overhead.
- [ ] Aligned `connectionTimeout` with request deadlines; did not confuse it with query timeout.
- [ ] Verified `validationTimeout` is smaller than `connectionTimeout`.
- [ ] Aligned `maxLifetime` and `keepaliveTime` with proxy/network/database limits and HikariCP version.
- [ ] Verified every connection is returned via try-with-resources or a transaction manager.
- [ ] Confirmed connections are not held while waiting on external services or unrelated processing.
- [ ] Monitored active, idle, pending, acquire, usage, and timeout counts.
- [ ] Configured alerts for sustained pending threads, rising acquire latency, and increasing timeouts.
- [ ] Tested peak bursts, rolling deployments, database restarts, and network interruptions.
- [ ] Verified commit throughput, p95/p99, lock waits, and database headroom after tuning.

HikariCP helps reuse and bound JDBC connections, yet its effectiveness depends on pool sizing, connection hold duration, and database capacity. Budget total connections across all replicas, set timeouts according to request deadlines, return connections immediately after database work finishes, and monitor active/idle/pending alongside acquire and usage times. When the pool saturates, trace the root cause in queries, transactions, locks, networking, or connection lifecycles before raising limits. Only finalize settings after load tests prove commit throughput and p95/p99 improve while leaving database headroom intact.
