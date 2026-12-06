# Pool Sizing and Its Relationship to Server-Side Processing Capacity

In the **Connections and Resources** chapter of the **DATA_PERSISTENCE_FUNDAMENTALS** module, a seemingly simple operational decision—setting the **connection pool size**—can directly affect latency, throughput, stability, and resilience of a Java application. Too small a pool causes requests to queue even when the database still has processing capacity. Too large a pool can push more work down to the database server than it can handle, increasing resource contention and slowing down the entire system.

Pool size must be chosen based on **actual application connection usage**, **database processing capacity and connection limits**, **number of running application instances**, and **acceptable latency**. There is no single right number for every system, and the number of concurrent HTTP requests is not the number of database connections needed.

## 1. What Is a Connection Pool and What Does It Limit?

Each JDBC connection to a database typically corresponds to a server-side session, protocol state, authentication, memory, and resources for executing queries. Creating a new connection also incurs costs for network setup, TLS if used, login, and session initialization.

A **connection pool** keeps a set of established connections for the application to borrow and return. For example, with HikariCP:

```text
                   Java Application
        ┌───────────────────────────────┐
Request │  Borrow connection            │
   ────►│  ┌─────────────────────────┐  │
        │  │ HikariCP connection pool│  │
        │  │  Active: being borrowed │  │
        │  │  Idle: ready to borrow  │  │
        │  │  Pending: waiting       │  │
        │  └──────────┬──────────────┘  │
        │             │                 │
        └─────────────┼─────────────────┘
                      ▼
             Database server
        ┌───────────────────────────────┐
        │ CPU, RAM, I/O, locks, WAL,    │
        │ sessions and workers          │
        └───────────────────────────────┘
```

When calling `DataSource.getConnection()`, the application borrows a connection. When calling `close()` on a pool-provided connection, most pools **return the connection to the pool** for reuse rather than closing the physical session immediately. The pool can replace broken or expired connections per configuration.

Concepts to distinguish:

| Concept | Meaning | Not synonymous with |
| --- | --- | --- |
| **Maximum pool size** | Limit on physical connections managed by **one pool** at a time per pool contract. | Total connection limit across a multi-instance system. |
| **Active connections** | Number of connections currently borrowed by the application. | Number of queries actively consuming CPU at the database. |
| **Idle connections** | Number of open connections currently free in the pool. | Completely free resources on the server. |
| **Pending threads/requests** | Number of tasks waiting to borrow a connection. | All waiting requests across the system. |
| **Acquisition wait time** | Time from requesting a borrow until receiving a connection or timing out. | Time the database spends executing the SQL statement. |
| **Connection hold time** | Duration the application keeps the connection after borrowing. | Only database CPU query processing time. |

An **active connection in the pool** may be executing SQL, waiting on a lock, waiting on I/O, or simply sitting inside a transaction that Java has not returned yet. Therefore, increasing the number of connections does not necessarily let the server process more useful operations.

## 2. Lifecycle of a Request and Where Queues Form

Suppose an order creation request needs brief database access:

```text
HTTP request
    │
    ├─ Authentication and input validation (no connection needed yet)
    │
    ├─ Borrow connection ─────────► May wait at pool
    │
    ├─ BEGIN / SELECT / UPDATE / INSERT
    │                           May wait for CPU, I/O, locks at database
    ├─ COMMIT or ROLLBACK
    │
    ├─ Return connection
    │
    └─ Build response and return HTTP
```

If the pool has lent out all connections, the next request must **wait for a free connection**, or fail when the wait times out. If the pool still has connections available but the database server is saturated, the request can still be slow **inside the query**, waiting for CPU, disk, locks, or other queues.

These two bottlenecks have different remedies:

- **Pool bottleneck:** fewer connections available than the demand for holding connections at that moment. Measure borrow waits, connection hold times, and whether the database still has capacity to serve.
- **Database-side bottleneck:** adding connections can cause more queries to contend for the same CPU, I/O, memory, or locks; enlarging the pool usually just pushes work into deeper queues.

Request latency can be roughly decomposed as:

```text
T_request =
    T_pre_DB_processing
  + T_connection_acquire_wait
  + T_connection_hold
  + T_post_DB_processing

T_connection_hold =
    T_SQL + T_lock/I/O/network_wait + T_app_holding_connection
```

Connection hold time outside SQL execution matters greatly: if Java borrows a connection and then calls an external API taking 300 ms, that connection occupies a pool slot for the entire 300 ms even if the database server is idle.

## 3. Why Doesn't a Larger Pool Always Process Faster?

Imagine a database with 8 CPU cores and a workload consisting mainly of compute-heavy queries. If the application sends 200 such queries concurrently, the server **does not have 200 CPU cores** to execute them all at once. Queries must share CPU, caches, memory, and the scheduler.

As concurrency increases:

1. At low load, additional parallel queries help utilize CPUs and devices better.
2. Near the saturation threshold, throughput rises more slowly and reaches the **knee** of the curve.
3. Beyond that threshold, adding queries can increase context switching, lock contention, memory pressure, I/O, and p95/p99 latency; throughput may plateau or even drop.

```text
Throughput
    ^
    |                     _________
    |                  __/
    |               __/
    |            __/
    |         __/
    |      __/
    |_____/
    +------------------------------------> Concurrent queries
                 ↑
            Region to measure
            saturation point

Latency usually rises sharply if more work is pushed past saturation.
```

This is a **conceptual model**, not a measured curve for every database. An I/O-bound workload may benefit from more connections than CPU cores, whereas a workload contending on locks over a hot row can stall with just a few concurrent transactions.

With PostgreSQL, each typical client connection corresponds to a backend process, adding memory and session management overhead. Some memory regions for sort/hash operations can be allocated **per query operator** and per worker, rather than being fixed per connection; hence RAM pressure can rise sharply with many complex concurrent queries. Other DBMSs have different thread/session models, yet all have finite resource limits.

**Key rule:** pool size limits the concurrency an application can send to the database. It is a **client-side load-throttling valve**, not a switch to increase database capacity.

## 4. Estimating Connection Demand Using Little's Law

A useful starting point is **Little's Law**:

\[
L = \lambda \times W
\]

Where:

- **\(L\):** average number of concurrent jobs inside **the system under consideration**.
- **\(\lambda\):** average job completion rate, such as connection borrows per second.
- **\(W\):** average time a job spends in that system.

To estimate **currently borrowed connections**, define the system under consideration as **the interval from obtaining a connection to returning it to the pool**. Then:

\[
\text{Average active connections}
\approx
\text{Connection borrows/sec}
\times
\text{Average connection hold time (sec)}
\]

This is an average relationship over a sufficiently steady operating window—**not a direct formula for the optimal pool**, nor should full HTTP request latency be used in place of connection hold time.

### Quantitative Example

An API receives **240 requests/second**. Of those, 20% do not access the database, while 80% borrow a connection **once**. Measurements show each borrow holds the connection for an average of **40 ms**.

```text
Connection borrows per second
    = 240 × 0.80
    = 192 borrows/sec

Average hold time
    = 40 ms
    = 0.040 seconds

Average active connections
    ≈ 192 × 0.040
    = 7.68
```

Thus, this workload needs about **8 concurrently borrowed connections on average across the entire group of instances serving 240 requests/second**. Peak demand, bursts, uneven load distribution, and p95 hold times can be higher. You cannot deduce that `pool size = 8` is optimal or definitely sufficient.

If **240 requests/second is the load of a single instance**, then 7.68 describes that instance. If 240 requests/second is the load **across 6 instances**, average connections must be divided according to each instance's traffic; do not multiply 7.68 by 6 again.

Suppose a developer accidentally holds the connection for an extra 200 ms while calling an HTTP service:

```text
Hold time rises from 40 ms to 240 ms.
Average active connections ≈ 192 × 0.240 = 46.08.
```

Connection demand increases nearly **6-fold** even though SQL statements, request rate, and database capacity have not changed. That is why **shortening connection hold time** is often more effective than enlarging the pool.

### How to Use the Estimate

First measure \(\lambda\) and \(W\) for **the actual running workload**, then test several pool sizes with headroom for variability. For example, you might probe 8, 12, and 16 on **one instance** if workload and connection budget permit. Final values must be chosen via load testing, monitoring borrow wait charts, throughput, latency, and database saturation.

**Do not multiply p95 of W by peak \(\lambda\) and treat it as an exact probabilistic formula for p95 concurrency.** Burst distributions, correlation between load and latency, multiple borrows per request, other queues, and load balancing all influence the outcome. Little's Law is merely a starting point to understand averages.

## 5. Total Database-Side Connection Budget

A production application typically has **multiple instances**, not just one JVM. Each instance creates its own pool. With 8 pods, each configured with `maximumPoolSize = 20`, that service alone can demand up to:

\[
8 \times 20 = 160 \text{ connections}
\]

Even if each pod only uses a few connections most of the time, under shared high load they can open up to their configured limits. Other services, migrations, monitoring, and administration also need connections.

A simple budget calculation:

\[
C_{\text{app,max}} \le
\left\lfloor
\frac{
C_{\text{db,available}}
- C_{\text{reserved}}
- C_{\text{other services}}
}{
N_{\text{app,max}}
}
\right\rfloor
\]

Where:

- \(C_{\text{db,available}}\) is the connection limit permitted for the workload group per DB config/role and policy.
- \(C_{\text{reserved}}\) is the share set aside for administration, health checks, failover, or emergencies.
- \(C_{\text{other services}}\) is the budget for other actors sharing the same server.
- \(N_{\text{app,max}}\) is the **maximum number of instances that can exist simultaneously**, including scale-outs and rolling deployments.

### Allocation Example

Suppose a PostgreSQL server has a total connection limit of 100, and the organization budgets:

| Item | Connections |
| --- | ---: |
| Total server limit | 100 |
| Reserved for admin, monitoring, and emergencies | 12 |
| Budget for other applications | 16 |
| **Remaining for order service** | **72** |
| Max instances running concurrently during deployment/scale-out | 8 |
| **Budgeted max limit per instance** | **9** |

```text
(100 - 12 - 16) / 8 = 9 connections/instance
```

If configured with `maximumPoolSize = 9`, all 8 instances together can open at most 72 connections, fitting the service's budget. You can choose **fewer than 9** if measured load is low and extra headroom is desired for bursts or operational tools.

**This is only a session-count limit**; it does not prove 72 concurrent queries will run efficiently. The database may saturate at a much lower level due to CPU, I/O, locks, or WAL. Conversely, if connection slots remain spare while request demand grows, assess server capacity and architecture before raising pools beyond budget.

In PostgreSQL, you can inspect:

```sql
SHOW max_connections;

SELECT
    application_name,
    state,
    COUNT(*) AS connections
FROM pg_stat_activity
WHERE datname = current_database()
GROUP BY application_name, state
ORDER BY connections DESC;
```

Query results are a **point-in-time snapshot**; use time-series monitoring to see peaks. Actual connection limits are also subject to slots reserved for special roles, account quotas, and infrastructure settings. Do not treat the entire `max_connections` figure as free budget.

### Auto-scaling and Rolling Deployments

If there are normally 6 pods, but during a rolling update two old pods are still running when two new pods start, the database can see 8 pools at once. Budget for **8**, not 6. If the autoscaler can reach 12 pods, budget for 12 or design another throttling layer.

For architectures with separate read and write pools, calculate **per-database-endpoint budgets**: primary, read replicas, analytics databases, and shared services. Never arbitrarily sum budgets across different servers, and never assume replicas share connection limits with the primary.

## 6. Pool Size vs. Server-Side Query Execution Capacity

Database capacity is not measured solely by session count. Identify the resource limiting the workload:

| Workload or bottleneck type | Signs | Effect of increasing pool |
| --- | --- | --- |
| **CPU-bound** | High server CPU, compute-heavy queries, growing run queue. | Usually increases CPU contention past saturation. |
| **I/O-bound** | High read/write wait times, disk throughput hitting limit. | May help exploit parallelism up to a point, then adds I/O queuing. |
| **Lock contention** | Multiple transactions waiting on same row/table, high deadlocks or lock waits. | Can increase wait time and deadlock probability. |
| **Memory pressure** | Rising RAM usage, swap, or temp file spilling. | More concurrent queries can worsen memory pressure. |
| **WAL/commit latency** | Slow log flush, rising commit p95. | More parallel transactions rarely help if write device is the bottleneck. |
| **App holding connections too long** | High pool active, but DB has few executing queries. | Enlarging pool masks the hold-time bug and weakens throttling. |
| **Pool too small while DB is idle** | High pending/acquire latency, low DB CPU/I/O, throughput rises when testing larger pool. | May help, provided budget remains and load tests confirm. |

For example, a table has a single `counter` row updated by every transaction. Whether the pool has 5 or 100 connections, transactions still must serialize updates to **that same row**. The real problem may be data design or transaction length, not connection count.

Conversely, with many independent I/O-bound queries across distributed data, a pool larger than CPU core count can be useful. Hence rules of thumb like **"pool size = CPU cores × 2"** are not universal rules. Core-count heuristics are only hypotheses to test, never a replacement for workload benchmarking.

## 7. Configuring a Connection Pool in a Java Application

**HikariCP** is a common choice in the Java/Spring ecosystem. The Spring Boot configuration example below illustrates a pool for **one instance**. The numbers are only initial test points, assuming the budget from Section 5 has been allocated.

```yaml
spring:
  datasource:
    url: jdbc:postgresql://db.internal:5432/orders
    username: ${DB_USER}
    password: ${DB_PASSWORD}
    hikari:
      pool-name: orders-pool
      maximum-pool-size: 9
      minimum-idle: 3
      connection-timeout: 2000
      validation-timeout: 1000
```

Meaning:

- **`maximum-pool-size: 9`:** this single pool will not proactively exceed 9 connections per HikariCP's contract, including both borrowed and idle connections.
- **`minimum-idle: 3`:** HikariCP attempts to maintain this minimum number of idle connections when possible; the pool can still open up to 9 if demand grows. Some systems omit `minimumIdle` so the pool acts nearly fixed-size; balance startup/burst demand against connection budgets.
- **`connection-timeout: 2000`:** maximum wait of about **2 seconds** to borrow a connection before failing, distinct from the timeout of a running SQL statement.
- **`validation-timeout: 1000`:** time limit for connection health validation as applied by HikariCP; does not protect queries from running long.

These values are **not default recommendations for every environment**. Network latency, peak load, API SLOs, and server limits may demand different choices. Do not set `connection-timeout` very high merely to hide overload, as requests will hang and consume additional application-tier resources.

### Lifetime and Other Timeouts

A connection can be closed by a proxy, firewall, or server when too old or idle. HikariCP provides mechanisms such as `maxLifetime` and `keepaliveTime` to manage connection age and health within pool capabilities. If infrastructure enforces a connection lifetime limit, set the pool lifetime **appropriately lower than the infrastructure limit** to reduce borrowing a connection right as it is severed.

Do not confuse:

| Timeout | What does it limit? |
| --- | --- |
| **Pool acquisition timeout** | Waiting to borrow an available or newly created connection. |
| **Connect timeout** | Establishing network connection/database login, driver-dependent. |
| **Socket/read timeout** | Waiting for data from server over network connection, driver- and operation-dependent. |
| **Statement/query timeout** | Time a SQL statement is allowed to execute/wait per driver or DBMS mechanism. |
| **Lock timeout** | Time waiting to acquire a lock, if supported by DBMS. |
| **Transaction timeout** | Time a transaction is allowed to exist per framework/DBMS. |
| **Connection lifetime/idle timeout** | Lifespan or idle duration of a physical connection. |

A query blocked on a lock for 30 seconds can still hold a connection for 30 seconds even with `connectionTimeout = 2000ms`, because this timeout only applies **while borrowing the connection**. Configure query, transaction, and lock timeouts appropriately at the right layers, then handle rollback if a transaction fails.

## 8. Borrow Late and Return Early: Direct Ways to Reduce Pool Demand

Reducing **connection hold time** often increases throughput without creating additional database sessions.

Anti-pattern example:

```text
Borrow connection
  ├─ Read data from DB                   15 ms
  ├─ Call HTTP to external service      250 ms
  ├─ Business processing in Java         20 ms
  ├─ Update DB                           15 ms
  └─ Return connection

Connection held for ~300 ms.
```

If no business constraint requires holding a single transaction across everything, rearrange it:

```text
Read needed data with short connection
  └─ Return connection

Call HTTP / compute without holding connection

Borrow connection for short write transaction
  ├─ Re-verify critical conditions via SQL/lock/version
  ├─ UPDATE/INSERT
  ├─ COMMIT
  └─ Return connection
```

Splitting the read and write means state can change in between, so you must **re-verify business conditions inside the write transaction**. You can use `UPDATE ... WHERE ...`, a `version` column, row locks, or an appropriate isolation level. Never trade correctness to save connections.

With JDBC, `try-with-resources` ensures connections are returned upon completion, even if exceptions occur:

```java
import java.math.BigDecimal;
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.ResultSet;
import java.sql.SQLException;
import javax.sql.DataSource;

public final class AccountRepository {
    private final DataSource dataSource;

    public AccountRepository(DataSource dataSource) {
        this.dataSource = dataSource;
    }

    public BigDecimal loadBalance(long accountId) throws SQLException {
        try (Connection connection = dataSource.getConnection();
             PreparedStatement statement = connection.prepareStatement(
                     "SELECT balance FROM accounts WHERE id = ?")) {
            statement.setLong(1, accountId);

            try (ResultSet rows = statement.executeQuery()) {
                if (!rows.next()) {
                    throw new SQLException("Account does not exist");
                }
                return rows.getBigDecimal("balance");
            }
        } // close() returns connection to pool per DataSource mechanism.
    }
}
```

When using Spring's `@Transactional`, note that the transaction manager may borrow and hold a connection for the **entire transaction scope**. Do not wrap a slow API call inside a `@Transactional` method and expect `JdbcTemplate` to return the connection after each SQL statement. With JPA/Hibernate, connection acquisition timing can depend on transaction and configuration, so **measure actual hold time** instead of guessing from annotation placement.

Additionally, sources of prolonged connection holding include:

- Streaming a large `ResultSet` while processing each row very slowly.
- Keeping a cursor open while calling external services.
- Leaving transactions **`idle in transaction`**: running no SQL yet not committing or rolling back.
- Blocking on a hot row lock or full-table-scan query.
- Forgetting to close connection/statement/result set on error paths, causing a **connection leak**.

In PostgreSQL, transactions left open too long can also hold snapshots or locks, hindering certain MVCC cleanup of old row versions. Thus connection lifecycle management affects database stability beyond just counting pool slots.

## 9. Measure Pool and Database Simultaneously; Avoid Blind Tuning

Looking at a single chart showing "pool active = max" is not enough to decide to increase size. Correlate **application-side** and **database-side** metrics on the same timeline.

### Metrics from the Connection Pool

With HikariCP and a suitable metrics system, monitor:

| Metric | Interpretation |
| --- | --- |
| **Active / idle / total connections** | Utilization and number of open connections in the pool. |
| **Pending threads** | Whether tasks are waiting to borrow a connection. |
| **Acquisition duration** | p50/p95/p99 wait time to borrow a connection. |
| **Usage / hold duration** | How long connections are held after borrowing. |
| **Connection timeout count** | How many times a connection could not be borrowed in time. |
| **Connection creation / validation failures** | Whether the pool hits errors opening or reusing connections. |
| **Leak detection warnings** | Signals of excessive hold times needing investigation; warnings alone do not prove an actual leak. |

When using Spring Boot/Micrometer, Hikari metrics can typically be exported through your observability stack. Exact names, tags, and collection capabilities vary by version and integration. What matters is measuring **borrow wait time** and **hold time**, not just total connection count.

### PostgreSQL-Side Metrics

Simple diagnostic queries:

```sql
-- Distribution of connections by state and current wait type.
SELECT
    state,
    wait_event_type,
    COUNT(*) AS sessions
FROM pg_stat_activity
WHERE datname = current_database()
GROUP BY state, wait_event_type
ORDER BY sessions DESC;
```

```sql
-- Sessions currently holding an open transaction while idle.
SELECT
    pid,
    application_name,
    state,
    now() - xact_start AS transaction_age,
    wait_event_type
FROM pg_stat_activity
WHERE datname = current_database()
  AND state = 'idle in transaction'
ORDER BY transaction_age DESC NULLS LAST;
```

Beyond session counts, measure server CPU, I/O latency/throughput, buffer cache, temp file usage, query execution time, deadlock/lock wait counts, WAL flush latency, and replication lag (if applicable). Viewing `pg_stat_activity` may be restricted by permissions on other sessions' info; do not escalate application privileges solely to collect full monitoring data.

### Inference Table Under High Load

| Combined observation | What to check first | Action |
| --- | --- | --- |
| High pool pending; low DB CPU/I/O; short hold time | Pool too small to utilize DB, or uneven distribution across instances. | Try small increase within budget and re-measure. |
| High pool pending; DB CPU 100% and query latency rising | Database is CPU-saturated. | Optimize queries/indexes, reduce per-request cost, throttle load, or scale server capacity. |
| High active; many `idle in transaction` sessions | Transactions are held open. | Shorten transactions, fix code/timeouts, find non-returning paths. |
| High active; heavy DB lock waits | Data contention. | Analyze transactions, lock ordering, hot spots, split operations. |
| Low active; high acquisition timeouts | Pool failing to create connections, server rejecting, or network issues. | Check connection creation errors, server limits, driver, network, and proxy. |
| Enlarged pool, throughput flat, p99 rising | Past saturation knee or higher contention. | Shrink pool back to healthier zone; find server bottleneck. |

**Note:** pool charts aggregate data for a single process; with multiple pods, inspect both **per pod** and total, as one hot pod can time out while others are nearly idle.

## 10. Methodology to Select and Validate Pool Size via Load Testing

A repeatable process helps derive configuration from real data:

1. **Characterize the workload.** Distinguish reads/writes, fraction of requests using the DB, borrows per request, fast/slow queries, and long transactions.
2. **Set clear targets.** E.g. required throughput, p95/p99 latency, error rate, borrow wait time, and DB-side CPU/RAM/I/O limits.
3. **Establish a system-wide budget.** Count all pools and max instances, including scaling and rolling deployments.
4. **Measure baseline.** Collect connection hold time, acquisition wait, pending, throughput, timeouts, and server wait events.
5. **Estimate roughly with Little's Law.** Use averages over the same interval with matching units; account for bursts.
6. **Test several sizes within budget.** E.g., 4, 6, and 9 connections/pod on the same workload while keeping pod count, DB config, and load generator constant.
7. **Compare curves, not just one average.** Measure throughput, p95/p99, timeouts, CPU/I/O, lock waits, WAL, and hold times.
8. **Pick a stable operating region.** Avoid sitting right on the saturation threshold and leave headroom for variance, failover, or admin tasks.
9. **Test failure modes.** Observe how the system reacts when a pod dies, DB slows down, network drops, autoscale triggers, or topology changes.

Example table of **hypothetical results to illustrate reading**, not an actual benchmark:

| Pool/pod | Throughput (req/s) | p95 API (ms) | Pool wait p95 (ms) | DB CPU | Notes |
| ---: | ---: | ---: | ---: | ---: | --- |
| 4 | 420 | 320 | 95 | 48% | Relatively large pool queue. |
| 6 | 505 | 250 | 24 | 67% | Improves both throughput and latency. |
| 9 | 515 | 270 | 5 | 89% | Minimal throughput gain, server near saturation. |
| 12 | 510 | 410 | 3 | 98% | Pushes too much work to DB, latency worsens. |

If these numbers came from a valid test, pool 6 may be a better candidate than 9 or 12 for latency and stability targets; also factor in SLOs, bursts, budgets, and workload drift. **Never pick 12 just because pool wait is lowest:** the wait may simply have moved down to the database server.

### What Should Load Tests Reproduce?

- **Steady load:** identify the stable throughput threshold before queues grow unbounded.
- **Short bursts:** observe pending and acquisition timeouts over a few seconds of load spike.
- **Abnormally long transactions:** test timeout mechanisms, releases, and impact of a few requests holding connections long.
- **Concurrent deployments:** multiple starting instances opening connections simultaneously; check server limits and other pools.
- **Degraded server:** do slow I/O or locked queries cause requests to queue excessively?

A synthetic test that does not mirror real request mixes and connection hold-time distributions can yield a poor configuration. If production workload shifts after adding indexes, splitting services, or data growth, re-measure.

## 11. When the Pool Is Full: Timeouts, Queues, and Backpressure

Pool limits prevent sending an **unbounded** number of queries to the database. Yet when load exceeds serving capacity, letting every request wait for many seconds inside the application can exhaust threads, heap, connections to other services, or trigger cascading timeouts.

A resilient system under load typically coordinates **multiple layers of protection**:

```text
HTTP traffic spike
         │
         ▼
Limit in-flight requests / throttle queue
         │
         ▼
Limit concurrent DB tasks (pool size)
         │
         ├─ Borrowed → short transaction → return connection
         │
         └─ Wait expired → fail gracefully
         │
         ▼
Database within measured capacity limits
```

Components to consider:

- **Total request deadline:** time waiting for connections, queries, locks, and other steps must fit the API latency budget.
- **Connection acquisition timeout:** long enough to absorb normal jitter, but not so long as to mask sustained overload.
- **Admission control / backpressure:** limit active executing requests, bound queue sizes, return overload errors, or use `Retry-After` per API policy.
- **Query and transaction timeouts:** prevent a few stuck queries from occupying the entire pool.
- **Controlled retries:** avoid all clients retrying simultaneously while the database is overloaded; use limits, jitter, and idempotency.

If 1,000 requests wait on a 10-connection pool, raising HTTP workers to 1,000 creates no additional database capacity. Throttle at ingress to prevent unbounded queues from forming.

In asynchronous designs, a request might not pin an OS thread the entire time, yet **still needs a connection slot** while querying; Java's threading model does not eliminate physical database limits.

## 12. Application-Side Pool vs. Database-Side Pool/Proxy

In multi-application architectures, sometimes a **database connection pooler/proxy** like PgBouncer sits between JVMs and PostgreSQL:

```text
Multiple application instances
    ├─ HikariCP: 8 client connections
    ├─ HikariCP: 8 client connections
    └─ HikariCP: 8 client connections
                      │
                      ▼
                 PgBouncer
                      │
                      ▼
             PostgreSQL server
          (fewer server connections
           in certain pooling modes)
```

Understand the **two distinct limits**:

- **Application pool** limits how many JDBC connections one JVM borrows and reuses, and manages application-tier queuing.
- **Database-side pooler** can manage actual connections from proxy to DBMS; it can multiplex them across many clients if pooler mode permits.

For instance, PgBouncer has common pooling modes:

| Mode | Until when is a server connection assigned to a client? | Consequence |
| --- | --- | --- |
| **Session pooling** | For the entire client session. | Few changes to application session assumptions, but lower multiplexing when many clients sit idle. |
| **Transaction pooling** | For the duration of a transaction; server connection returned after transaction ends. | Can reduce server connections needed for idle clients; operations relying on **session state** must be re-evaluated. |

Under transaction pooling, do not assume session state such as temporary tables, certain prepared statement types, session-level locks, session-level `SET`, or state variables persist on the same backend across transactions. Prepared statement support also depends on pooler/driver version and config; run real integration tests, especially with ORMs.

**A pooler does not turn an 8-core database into an unlimited query server.** It cuts session/backend overhead and caps real connections, yet queries still share CPU, I/O, WAL, and lock resources. Queuing may simply shift from HikariCP to PgBouncer. Measure both tiers if both are present.

If an application holds a transaction open long, transaction pooling must hold that server connection for the transaction too, suffering the same consequences of long transactions. Narrowing transaction scopes and managing timeouts remains essential.

## 13. Leaked Connections, Broken Connections, and Common Pitfalls

### Connection Leaks

An error path skipping `close()` can cause active connections to climb steadily to maximum until every new request waits and times out. Therefore:

- Use `try-with-resources` in JDBC or reliable framework-managed transaction boundaries.
- Close `ResultSet`, `Statement`, and connections in sensible resource order/blocks.
- Monitor hold times and alert on connections borrowed for too long.
- With HikariCP, you can use **leak detection threshold** in appropriate environments to aid diagnosis; long-borrow warnings are not necessarily leaks (they can be legitimate slow queries/transactions).

### Connections Closed by Server

Long-lived pooled connections may be closed by a firewall, proxy, or database when idle. The next borrow then hits a validation error or `SQLException`. You must:

1. Understand server-side and network-device timeouts.
2. Configure lifetime/keepalive/validation appropriately for the environment.
3. Handle transient connection errors at business boundaries, rollback if still possible, and open a new transaction if safe.
4. Never automatically re-run a transaction whose **commit outcome is uncertain** without an idempotency mechanism.

### Misconceptions That Lead to Bad Pool Sizing

| Claim | What to understand |
| --- | --- |
| "200 concurrent requests need 200 connections." | Only requests **actively holding** a connection occupy a slot; many requests may not need the DB yet. |
| "The bigger the pool, the faster the database." | Past the saturation point, larger pools can increase contention and latency. |
| "8 CPU cores means pool must equal 8." | Demand depends on I/O wait, lock wait, and query characteristics. |
| "`max_connections = 100` means each pod can use pool 100." | Combined pools and services can exceed the server limit. |
| "Active = max always means pool is too small." | The DB may be slow or the app may be holding connections too long. |
| "Increasing connection timeout fixes connection shortages." | It only makes requests wait longer; it adds no serving capacity. |
| "Closing a pooled JDBC connection opens a new TCP connection next request." | Normally `close()` returns the logical connection to the pool for reuse. |
| "With PgBouncer we don't care about long transactions." | Long transactions still occupy server connections and can hold locks/snapshots. |
| "Read replicas always solve all pool problems." | Each replica has its own capacity and limits; read-after-write and consistency still require evaluation. |

## 14. Practical Exercise: Designing a Pool for an Order Service

A Java service has the following hypothetical conditions:

- Receives about **360 requests/second** at peak across the cluster.
- **75% of requests** need one connection borrow; average hold time is **55 ms**.
- The cluster can have **8 instances** concurrently during autoscaling or rolling updates.
- PostgreSQL limits connections to **120**, reserving **20** for admin/monitoring and **28** for other systems.

**Step 1: Estimate cluster-wide average active demand.**

```text
Borrows per second = 360 × 0.75 = 270
Average hold time = 0.055 seconds
Cluster-wide average active ≈ 270 × 0.055 = 14.85
```

If load balances evenly across 8 instances, each instance holds around **1.86 connections** on average, though bursts and skew can require more on a single pod. This is **not** grounds to set `pool = 2`.

**Step 2: Calculate the service's maximum connection budget.**

```text
Service budget = 120 - 20 - 28 = 72
Budgeted max per instance = floor(72 / 8) = 9
```

**Step 3: Choose configurations to measure.** You can test `maximumPoolSize` = 4, 6, and 9 in an environment with all 8 instances. For each setting, verify total connections across all services stay within budget, then ramp load and measure acquisition p95, throughput, API p99, DB CPU/I/O, wait events, and timeouts.

**Step 4: Look at causes if the pool waits heavily.** If pool 4 waits long while the DB is idle, testing 6 may make sense. If pool 6 already saturates DB CPU and pool 9 just slows SQL down, optimize queries, indexes, transactions, or server capacity before expanding the pool.

**Step 5: Verify the scenario where all 8 instances truly coexist.** During deployments or autoscaling, new JVMs may open connections while old JVMs are still running. Never budget based on average pod count only to have the database reject connections during a rollout.

From the hypothetical data above, **we cannot yet conclude whether pool 4, 6, or 9 is optimal**. What remains is a measured test against the corresponding workload. What we do reliably know is: average active demand and the **hard connection-budget ceiling** belong to two distinct calculations, and both must be evaluated.

## 15. Self-Check Questions

**Question 1.** There are 10,000 open HTTP connections, yet only 50 requests execute SQL concurrently. Do we need a 10,000-connection pool?

**No.** Open HTTP/keep-alive connections are not borrowed JDBC connections. Measure borrow rates, hold times, load distribution, and DB capacity.

**Question 2.** The pool frequently hits `active = max`, `pending` rises, and DB CPU is near 100%. Is the first step to increase the pool?

**You cannot conclude that.** The database may already be saturated. Measure query latency, CPU, I/O, and wait events; enlarging the pool may worsen the bottleneck.

**Question 3.** A service has 6 pods, each with pool 15. During rollout, up to 9 pods may exist temporarily. How many connections must the database reserve at most from this service?

**Up to 135 connections** if all 9 pools can open 15 connections simultaneously, plus other services. Do not calculate only `6 × 15 = 90`.

**Question 4.** What does Little's Law give for 100 connection borrows/second and an average hold time of 30 ms?

**About 3 average active connections**: `100 × 0.030 = 3`. This is not yet the pool size to configure because bursts and infrastructure limits have not been factored in.

**Question 5.** Does `connectionTimeout = 2s` automatically abort a SQL statement waiting 30 seconds on a lock?

**No.** It primarily limits time spent borrowing a connection. You need query/statement/lock/transaction timeouts depending on driver, DBMS, and framework mechanisms.

**Question 6.** Why can cutting connection hold time from 200 ms to 50 ms help more than enlarging the pool?

With the same borrows per second, by Little's Law, the required average active connections drops **4-fold**. It frees server resources and reduces pool waits, provided shortening the transaction still protects business invariants.

**Question 7.** After adding PgBouncer transaction pooling, can you assume every PostgreSQL session-level state works identically as before?

**No.** Server connections can be reassigned after every transaction. Session-reliant mechanisms must be tested against the pooler, driver, and ORM in your actual configuration.

## Conclusion

**Connection pool size caps the concurrency an application sends to the database**, while the database has finite CPU, memory, I/O, locks, log writers, and connection slots. Too small a pool creates queuing at the application; too large a pool pushes queuing and contention onto the server. Therefore, the right choice requires combining **estimated average held connections**, **total budget across all instances**, **workload characteristics**, and **load testing observing both sides**.

For Java, the foundational improvements are borrowing connections when needed, returning them promptly upon completion, keeping transactions short, and controlling timeouts/connection leaks. Only then tune pool size according to metrics and server capacity. A configuration measured and verified under realistic load is far more reliable than any "CPU cores × factor" rule of thumb or enlarging the pool whenever requests slow down.
