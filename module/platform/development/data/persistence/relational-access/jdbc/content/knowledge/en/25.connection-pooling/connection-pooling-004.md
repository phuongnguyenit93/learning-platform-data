# Choosing Pool Size Based on Database Capacity

A **JDBC** application typically serves many concurrent requests, while creating a physical connection to a relational database consumes time and resources. A **connection pool** retains connections for reuse: the application borrows a `Connection`, executes SQL via `PreparedStatement`, reads `ResultSet`, and calls `close()` to return the connection to the pool. As a result, many requests do not have to open a new connection session from scratch.

However, a larger pool **does not mean a faster system**. Each physical connection consumes resources on the DBMS side; too many queries running concurrently can cause CPU, I/O, lock, and memory contention. Within the **Connection Pooling** chapter, this lesson explains how to choose pool size based on **actual database capacity**, connection limits, number of application instances, connection hold time, and load test metrics. Examples follow standard `DataSource`, `Connection`, `PreparedStatement`, `ResultSet`, and JDBC transactions.

> **Key message:** Choose `maximumPoolSize` not by the number of concurrent requests or the DBMS's `max_connections`, but by the **useful concurrency** the DB can sustain, within the total budget of all pools and based on measurements under real load.

## 1. What Does a Connection Pool Help With, and Where Are Its Limits?

A `DataSource` is the standard `javax.sql.DataSource` interface for obtaining a `Connection`. The name `DataSource` itself **does not guarantee a pool**: the underlying implementation may create a new connection every time, or use a pooling library such as HikariCP, Apache Commons DBCP, or an application-server-managed pool. Parameters such as `maximumPoolSize`, `minimumIdle`, and `connectionTimeout` are configurations of a **specific pool**, not generic methods of `java.sql.Connection`.

Request flow diagram:

```mermaid
flowchart LR
    A[Request from application] --> B[Connection wait queue]
    B --> C[Connection pool]
    C --> D1[Connection 1]
    C --> D2[Connection 2]
    C --> D3[Connection N]
    D1 --> E[(DBMS)]
    D2 --> E
    D3 --> E
```

When an idle connection is available, the pool can grant it immediately; if all are borrowed and the pool has reached its limit, new requests usually **wait up to a configured duration**, then receive an error if no connection becomes available. When the application calls `Connection.close()` on a pool-issued connection, that is normally the action of **returning the logical connection to the pool**; it does not necessarily close the physical socket.

In return, the application must close connections properly and return them in an appropriate state. A pool of 30 connections where 25 are held during external HTTP waits is often less effective than a smaller pool used with proper lifecycles.

### A Pool Does Not Fix Slow SQL Queries

| Bottleneck | Does Increasing the Pool Help? | Approach |
| --- | --- | --- |
| Opening a new connection on every request | Potentially: a pool reduces session setup overhead. | Use a pooled `DataSource` and reuse connections. |
| Running out of connections while DB still has idle resources | Potentially, up to a point. | Increase with control, monitor wait time and throughput. |
| DB CPU is already near saturation | Usually no; can even worsen p95/p99. | Optimize SQL/indexes, reduce load, add appropriate caching, or scale DB capacity. |
| Lock waits, deadlocks, long transactions | Increasing the pool can create more competing transactions. | Shorten transactions, review isolation, lock order, indexes. |
| I/O or transaction log is the bottleneck | More concurrent requests do not produce faster I/O. | Measure IOPS, wait events, batching, and write design. |
| Connections held during external service calls | Increasing the pool only masks symptoms temporarily. | Close connections before wait steps that do not need the DB. |

## 2. Two Different Limits: Session Count and Processing Capacity

### 2.1. Connection Limit Allowed by the DBMS

DBMSs typically have a hard limit or practical cost for concurrent connections. For example, PostgreSQL has the `max_connections` setting; other database systems have corresponding session, worker, or resource limits. That limit must leave room for:

- Administrative, monitoring, migration, and operational tool connections;
- Other services sharing the same DBMS or DB endpoint;
- Scheduled jobs, replica/routing connections, and other pools;
- Maximum instances during auto-scaling or **rolling deployments**, when old and new instances coexist;
- Reserves for incidents, failover, and emergency operations.

A preliminary capacity check:

\[
\sum_{\text{all pools accessing the same DB}} \text{maxPoolSize}
\;\leq\;
\text{DBMS session limit}
\;-\;
\text{sessions for other services}
\;-\;
\text{admin/operations reserve}
\]

This is an **upper bound** for planning, not a requirement to open that many connections. Some pools only create additional connections under load; some keep a minimum number of idle connections. You must also distinguish the **configured maximum** connections from the number **actually open** at a given moment.

### 2.2. Useful Processing Capacity Limit

A DBMS might allow 200 connection sessions yet achieve its best throughput when only a few dozen queries are actively running at once. Connections beyond the optimal zone can increase context switching, buffer cache contention, I/O queuing, and lock waits. This is typically the **knee** of the performance curve: increasing concurrency past that point makes latency climb rapidly while throughput barely improves.

Therefore, **two separate questions** must be answered:

1. **How many connection sessions does the DB allow?** This is a technical and operational limit.
2. **How much concurrent SQL work can the DB process efficiently?** This is a performance limit that must be measured with real query types, indexes, data, and hardware.

Pool size should satisfy **both**, while maintaining reasonable queuing capacity and load shedding on the application side.

## 3. Summing Pools When an Application Has Multiple Replicas

Do not calculate each instance as if it were the only application. Suppose a service runs 6 replicas, each with a pool of up to 20 connections to **the same primary DB**. This service alone can demand up to:

\[
6 \times 20 = 120 \text{ connections}
\]

If during a rolling deployment 8 replicas temporarily coexist, the maximum can become:

\[
8 \times 20 = 160 \text{ connections}
\]

When the DBMS limits sessions to 180 and other applications, admin tools, or pools also exist, 160 may already exceed the real budget even though **each instance only declares 20**.

Consider a budgeting example where all numbers are **hypothetical for illustration**:

| Item | Connection Count |
| --- | ---: |
| Allowed DBMS session limit | 200 |
| Reserve for admin/monitoring/emergencies | 30 |
| Other services and background tasks | 30 |
| **Remaining for the service being sized** | **140** |
| Max coexisting replicas during rollout | **8** |
| **Session-budget ceiling** per pool/replica | **17** (since 8 × 17 = 136) |

**17 is only an illustrative session ceiling, not a recommended pool size.** If the DB only processes around 48 heavy concurrent queries efficiently for this service, a setting of 17 across 8 replicas allows up to 136 borrowed connections, which can slow the system down. The chosen size must also factor in borrow demand and load test results.

With multiple `DataSource`s (read pool, write pool, job pool, tenant pools...), you must sum specifically those pools accessing **a DB resource with a shared limit**. If there are separate primary and read replicas, budget **per endpoint** and check where reads/writes might redirect during failover. If a job opens an additional pool, it is not exempt from the budget merely because it is not an HTTP request.

## 4. Estimating Demand Using Throughput and Connection Hold Time

When load is relatively steady, **Little's Law** gives a practical relationship:

\[
L = \lambda \times W
\]

Where, **considering only the borrowed-connection segment**:

- \(L\): **average** number of currently borrowed connections;
- \(\lambda\): units of work using a connection per second;
- \(W\): **average connection hold time** (seconds) per borrow.

For example, a service receives 300 requests/second, each request borrows a connection once, and average hold time is 60 ms:

\[
L = 300 \times 0{,}060 = 18
\]

So on average about **18 connections are borrowed across the whole service**, not 300. With 6 evenly balanced replicas, that is roughly **3 busy connections per replica**. However, choosing a pool of exactly 3 per replica may force sudden spikes to wait. You might **try** 6–8 connections per replica, then adjust according to load distribution and DB capacity; this is an empirical starting point, not a formula guaranteeing optimality.

**Conditions so the calculation does not mislead:**

1. \(\lambda\) is **connection borrows per second**, not necessarily equal to QPS. If one request borrows twice, count twice; if one transaction handles multiple requests, redefine the unit.
2. \(W\) is measured **from when the connection is granted until `close()`/return to pool**, including time Java holds it without running SQL. **Do not** use only query execution time as `W` if mapping, data processing, or external service calls also occur.
3. `L` is only an **average** under relatively steady conditions. It does not represent p95/p99, bursts, imbalance between replicas, or DB resource limits.
4. The formula helps reveal demand; it **does not directly output the optimal pool size**. Headroom must be added based on actual variance and the DB's useful concurrency limit.

If p99 connection hold time surges because transactions are waiting on locks, the number of busy connections increases even though request volume has not changed. Simply increasing the pool can **worsen lock contention**. Therefore, investigate *why* connection hold time increased before loosening limits.

## 5. How Undersized and Oversized Pools Manifest

| Observed Symptom | Likely Explanation | Investigation Direction |
| --- | --- | --- |
| Many requests wait to acquire a connection; DB CPU/I/O is low; SQL is fast. | Pool may be too small or some requests hold connections unnecessarily. | Check active, idle, pending, hold time; optimize lifecycle before growing pool. |
| Pool is always full, high request timeouts, high DB CPU/lock waits. | DB is saturated or transactions are stuck; the pool only reflects the pressure. | Optimize queries/indexes, reduce concurrency, address locking, and limit incoming load. |
| Increasing from 8 to 16 per replica yields no throughput gain, higher p99. | Exceeded the DB's useful concurrency region. | Revert to the better setting, analyze wait events, and measure under equivalent load. |
| Pool has many idle connections, high DB connection count, rising DB memory. | Pool is over-provisioned or minimum idle is set too high. | Adjust minimum/maximum limits and sum across replicas. |
| Pool wait time spikes only when nightly jobs run. | Jobs occupy connections too long or share an unthrottled pool. | Limit job concurrency, optimize batch/transactions, consider a separate pool within a shared budget. |
| Scaling out replicas causes more request timeouts. | Total connections rise too fast while DB gains no capacity. | Sum pools across max replicas and coordinate auto-scaling. |

**Adding application replicas does not automatically give the database more processing power.** If the DB is already the bottleneck, 10 replicas opening many connections can perform worse than 5 controlled replicas.

### Relationship Between Wait Time and Throughput

A request may consist of:

```text
Application-side queue
  + time waiting for pool to grant Connection
  + Connection hold time (SQL + mapping + transaction + other processing)
  + non-DB steps after Connection is returned
```

If the pool is tight, **connection acquisition wait time** rises. If the pool is too large and the DB saturates, **SQL/transaction time** rises. Both increase latency, but require different fixes. Looking solely at “pool 100% active” is not enough to conclude you need to increase the size.

## 6. JDBC Example: Measuring Borrow Wait Time and Hold Time

Suppose a sample table:

```sql
CREATE TABLE orders (
    id BIGINT PRIMARY KEY,
    status VARCHAR(30) NOT NULL
);
```

The following Java class uses a preconfigured `DataSource`. It measures **time waiting for connection allocation** and **hold time after allocation**, while closing `ResultSet`, `PreparedStatement`, and `Connection` via `try-with-resources`. This is an example of distinguishing those two intervals, not a replacement for production metrics/telemetry systems.

```java
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.ResultSet;
import java.sql.SQLException;
import java.util.Objects;
import java.util.Optional;
import javax.sql.DataSource;

public final class OrderLookup {
    private final DataSource dataSource;

    public OrderLookup(DataSource dataSource) {
        this.dataSource = Objects.requireNonNull(dataSource);
    }

    public Optional<String> findStatus(long orderId) throws SQLException {
        long acquireStart = System.nanoTime();
        Connection borrowed;

        try {
            borrowed = dataSource.getConnection();
        } catch (SQLException failure) {
            observeAcquireFailure(System.nanoTime() - acquireStart);
            throw failure;
        }

        long acquiredAt = System.nanoTime();
        try (Connection connection = borrowed) {
            String sql = "SELECT status FROM orders WHERE id = ?";
            try (PreparedStatement ps = connection.prepareStatement(sql)) {
                ps.setLong(1, orderId);
                ps.setQueryTimeout(5); // Seconds; not the whole request deadline.

                try (ResultSet rows = ps.executeQuery()) {
                    if (!rows.next()) {
                        return Optional.empty();
                    }
                    return Optional.of(rows.getString("status"));
                }
            }
        } finally {
            // Runs even after close(), including if reading SQL throws.
            long returnedAt = System.nanoTime();
            observeAcquireTime(acquiredAt - acquireStart);
            observeHoldTime(returnedAt - acquiredAt);
        }
    }

    private static void observeAcquireFailure(long nanos) {
        System.err.println("getConnection failed after ms="
                + nanos / 1_000_000.0);
    }

    private static void observeAcquireTime(long nanos) {
        System.out.println("Connection wait/acquire time (ms)="
                + nanos / 1_000_000.0);
    }

    private static void observeHoldTime(long nanos) {
        System.out.println("Connection hold time (ms)="
                + nanos / 1_000_000.0);
    }
}
```

Usage example, assuming the application has provided a pooled `dataSource`:

```java
OrderLookup lookup = new OrderLookup(dataSource);
Optional<String> status = lookup.findStatus(101L);
```

In a real system, replace `System.out`/`System.err` with aggregated measurements such as histograms, counters, and traces. Do not log every query under high load, as logging itself can increase connection hold time. Measure p50, p95, and p99 rather than just averages.

**Note on measurement meaning:** `getConnection()` can include waiting on the pool, validating an idle connection, or creating a new physical connection. Thus, “acquire time” is not solely queue wait time. “Hold time” in the example includes SQL execution, reading a row, and closing resources; application work after `findStatus` returns **does not hold a connection**.

### Do Not Hold a Connection During Steps That Do Not Need the DB

Avoid:

```java
try (Connection connection = dataSource.getConnection()) {
    String status = readStatus(connection, orderId);
    callSlowExternalService(status);  // Holds connection while waiting on network!
}
```

Prefer:

```java
String status;
try (Connection connection = dataSource.getConnection()) {
    status = readStatus(connection, orderId);
}
callSlowExternalService(status); // Connection has been returned to pool.
```

Both snippets are method bodies where `readStatus` and `callSlowExternalService` are business methods supplied by the application. If logic requires data/transaction consistency across multiple steps, redesign the processing flow; do not arbitrarily split two DB operations that truly belong to one transaction.

## 7. Pool Configuration: Maximum, Minimum, and Timeouts

Specific configuration names vary by library, though common concepts include:

| Parameter | Effect | Notes |
| --- | --- | --- |
| **Maximum pool size** | Caps total connections the pool can manage simultaneously. | Factor in replica count, other pools, and DB capacity. |
| **Minimum idle** | Idle connections the pool tries to maintain, if supported by library. | Too large across many replicas wastes DB sessions. |
| **Connection acquisition timeout** | Max time a request waits to borrow a connection. | On expiration, handle errors and enforce load shedding; do not wait indefinitely. |
| **Idle timeout** | Condition for closing excess idle connections when supported. | May have no effect if minimum idle equals maximum size. |
| **Max lifetime** | Maximum age before the pool replaces a connection per its policy. | Coordinate with DB/network limits; not a transaction duration limit. |
| **Validation/keepalive** | Checks whether a connection is still alive. | Avoid overly frequent checks; monitor recreation errors. |
| **Leak detection threshold** | Reports connections borrowed too long per pool configuration. | Not every long hold is a leak; slow jobs/SQL can trigger similar warnings. |

Example **illustrating HikariCP configuration only** (a library external to the standard JDBC API), requiring HikariCP and an appropriate JDBC driver to run:

```java
import com.zaxxer.hikari.HikariConfig;
import com.zaxxer.hikari.HikariDataSource;
import javax.sql.DataSource;

HikariConfig config = new HikariConfig();
config.setJdbcUrl(System.getenv("JDBC_URL"));
config.setUsername(System.getenv("DB_USER"));
config.setPassword(System.getenv("DB_PASSWORD"));
config.setMaximumPoolSize(8);          // Illustrative number, requires load testing.
config.setMinimumIdle(2);              // Illustrative number.
config.setConnectionTimeout(2_000);   // Wait time (ms).

HikariDataSource pool = new HikariDataSource(config);
DataSource dataSource = pool;

// Pass dataSource to repositories/services.
// Close pool with pool.close() when application terminates.
```

`HikariConfig` and `HikariDataSource` **are not part of the JDK**; this is only an example of implementing a pool via `DataSource`. The values `8`, `2`, and `2000 ms` are not universal recommendations. Do not hardcode DB accounts/passwords in code or logs; configuration sources and secrets must be managed properly. Applications using dependency injection usually create one pool per DB source at startup and close it at shutdown, **not a new pool per request**.

If the pool resides in an application server, it can be configured via environment/JNDI instead of instantiating `HikariDataSource` in application code. In both cases, repositories still use the standard `DataSource` interface, avoiding direct coupling to a pool library's API.

### Timeouts Must Match Overload Policy

Connection wait time should not be infinite. If the DB is overloaded, letting thousands of requests wait inside the application only increases RAM, thread usage, and response times. A system may need concurrent request limits, queue bounds, rate limiting, and controlled rejection when capacity is exceeded. **Increasing timeout does not make the DB process faster**; it only changes how long users wait before receiving an error.

`PreparedStatement.setQueryTimeout(seconds)` belongs to **statement execution time**, distinct from pool wait timeout. Transaction, network/socket, and HTTP request timeouts are separate layers as well. Do not confuse `maximumPoolSize` with web server thread count or the number of connections the DBMS can serve efficiently.

## 8. Load Testing to Find Effective Pool Size

A practical process:

1. **Measure the workload**: read/write ratio, common SQL, p95/p99 query times, transactions, `Connection` borrows/request, background load.
2. **Establish the DB session budget**: total session limit, reserves, coexisting replicas, and other services/pools.
3. **Estimate `L = λW`** using hold-time data to pick an initial testing range, without treating it as the final answer.
4. **Load test with different pool sizes** from small to large under identical conditions: same schema, indexes, data, DB config, and replica count.
5. **Monitor both application and DB**: throughput, acquisition wait p95/p99, active/idle/pending, SQL/transaction latency, CPU, I/O, lock waits, session count, heap/GC.
6. **Find the stable region**: throughput meets SLO, good latency, few pool wait errors, DB still has headroom to recover from bursts.
7. **Test replica changes and failures**: autoscaling, rolling deployment, DB failover, concurrent batch jobs, error rate, and recovery time.

Example **hypothetical test results**, not real measurements or standard thresholds:

| Pool/replica | Replicas | Service Max Connections | Achieved Throughput (req/s) | Borrow Wait p95 | DB CPU |
| ---: | ---: | ---: | ---: | ---: | ---: |
| 4 | 4 | 16 | 180 | 75 ms | 60% |
| 8 | 4 | 32 | 236 | 12 ms | 82% |
| 16 | 4 | 64 | 233 | 20 ms | 95% |

If the target load is 240 req/s, **8/replica** appears to be a better candidate than **16/replica** in this example: increasing size does not raise throughput, while DB CPU and latency degrade. Still, check total request p99, errors, lock contention, and burst handling before deciding. If the DB is already near saturation at 8, optimize queries or DB capacity rather than just adding connections.

**Do not compare results at different loads and draw conclusions about the pool.** Keep the offered load, request distribution, and replica count constant across test runs; reset or control data state when benchmarking write operations. Also measure the whole application: if the DB is fast while non-DB processing cost is high, increasing the pool brings little benefit.

### Identifying Bottlenecks via Metric Groups

| Metric Group | If Abnormal, Prioritize Investigating |
| --- | --- |
| Pool pending and acquire p99 rise; DB activity is low | Connections held unnecessarily, undersized pool, leaks, or uneven distribution. |
| Active connections rise; DB CPU near limit | CPU-intensive queries, missing indexes, too many concurrent SQL queries. |
| High session count but low CPU and high lock waits | Transactions/locks, not lack of connections. |
| Many idle connections while DB consumes high memory | Excess pool/minIdle, too many replicas, or connections across many services. |
| Timeouts rise alongside DB/network incidents | Check driver, network config, failover, validation; do not solve by unbounded pool growth. |

## 9. Long Transactions and Connection Leaks Distort Sizing

A request can hold a connection for a long time even when running only a few SQL statements:

```text
Borrow Connection
    ├── BEGIN transaction
    ├── SELECT
    ├── external API call taking 3 seconds
    ├── UPDATE
    └── COMMIT / close

=> Hold time is several seconds, not just total SQL duration.
```

With just 100 requests/second, if connection hold time jumps from 50 ms to 3 seconds, by `L = λW` the average borrowed connections can jump from **5** to **300**. That does not mean you should configure a pool of 300; it is usually **an architectural signal that connections are held in the wrong place**.

For JDBC transactions:

- Use `setAutoCommit(false)` when multiple commands truly require atomicity, then explicitly `commit()` or `rollback()`.
- Do not open a transaction while waiting for user form input or calling external services. For external integrations, consider transactional outbox, idempotency, or saga designs where appropriate.
- Use `try-with-resources` to ensure `close()` even when errors occur.
- Do not manually alter `autoCommit`, isolation level, or read-only on connections managed by a framework/transaction manager.
- When `commit()` fails, transaction state may be indeterminate; do not blindly retry the whole operation without idempotency.
- If rollback or connection reset fails, the pool needs a mechanism to quarantine/discard connections whose state is no longer reliable.

A **connection leak** is a connection not returned according to its lifecycle; a **long hold** is a connection returned eventually but taking too long. Both exhaust the pool, but leak detection should not be used to automatically conclude every slow request is a leak.

## 10. How Should API Services and Batch Jobs Share Resources?

A job importing one million rows can run for hours. If it shares a pool with online requests and opens many concurrent transactions, the job can occupy nearly all connections, causing API timeouts. Several options:

| Option | Benefit | Conditions |
| --- | --- | --- |
| Same pool with job concurrency limit | Simple, no extra pool config; preserves capacity for API. | Enforce semaphore/worker limit and monitor queues. |
| Separate pool for batch jobs | Isolates job and API queues and timeouts. | **Still count the sum** of both pools in DB connection budget; adds no DB capacity. |
| Commit in short chunks with clear checkpoints | Shortens transactions and aids recovery. | Only suitable when business rules allow non-all-or-nothing across the whole batch; requires idempotency. |
| Staging/bulk load or off-peak scheduling | Leverages DBMS tools and separates load. | Must check DBMS transactions/rollbacks, locks, and constraints. |

Adding a separate pool **does not isolate CPU and I/O** if both still hit the same DBMS. Set a concurrent worker/job limit independently of `maxPoolSize`, monitor API latency while batch runs, and prioritize workloads according to system requirements.

## 11. Pre-Deployment Pool Sizing Checklist

| Question | If Unanswered |
| --- | --- |
| How many connections does the DBMS allow, and how many must be reserved for admin and other services? | No safe upper bound for total pool configuration. |
| How many replicas exist at peak and during rolling deployments? | Cannot calculate system-wide maximum connections. |
| How many times does one request borrow a `Connection`, and what are hold-time p50/p95/p99? | Easy to confuse request concurrency with pool demand. |
| As the pool grows, how do throughput, DB CPU/I/O, lock waits, and SQL latency change? | Have not determined the DB's useful concurrency point. |
| Are batch jobs or other pools sharing the same DB? | Connection budget may be undercounted. |
| When acquisition timeout expires, how does the system return errors/backpressure? | Risk of unbounded queues and SLO violations. |
| Are there leaks, long transactions, or non-DB I/O while holding connections? | Sizing may simply be masking connection lifecycle bugs. |
| Does the pool properly reset session state and replace failed connections? | Risk of transaction/isolation leaks between requests. |
| Have you load-tested during autoscaling, rollout, and DB failover? | A size that works under normal conditions may fail in operations. |

## 12. Practice Exercise

**Scenario:** a JDBC application runs 5 replicas, each with one connection pool. The DBMS allows at most 150 sessions, with 20 sessions reserved for administration and 30 sessions for other services. During a rolling deployment, the application's total replicas can rise to 8. In load testing, the system achieves 200 requests/second, each request borrowing a connection once with an average hold time of 80 ms. When increasing the pool from 8 to 20 per replica, throughput does not increase while DB CPU and lock wait times rise.

Answer the following:

1. Based on the **session count budget**, what is the maximum number of connections allocatable to this application system-wide?
2. When 8 replicas exist, what is the `maxPoolSize`/replica ceiling by session budget if replicas are equal? Is this ceiling already a recommended pool size?
3. According to `L = λW`, how many borrowed connections does the whole application need on average at the measured load? Why does that result not mean choosing that exact number as the pool limit?
4. When increasing the pool raises CPU and lock waits without raising throughput, what does that suggest? Which factors should you measure or optimize first?
5. If a batch job runs against the same DB as the API, how should it be handled so the job does not exhaust connections?
6. If `getConnection()` takes 500 ms while SQL only takes 10 ms, versus if SQL takes 500 ms while `getConnection()` takes 1 ms, do the two situations suggest the same or different fixes?

**Guided answers:**

1. `150 - 20 - 30 = 100` maximum connections allocatable to the application.
2. With 8 replicas, the session-based ceiling is `floor(100 / 8) = 12` per replica; this is only a technical limit, not a performance optimum.
3. `200 × 0.080 = 16` average borrowed connections across the whole application. Headroom is needed for bursts, p95/p99, and uneven distribution, while also checking DB capacity.
4. The DB shows signs of overload or contention under higher concurrency; analyze SQL, indexes, transactions/locks, CPU/I/O, and retest at equivalent load instead of continuing to grow the pool.
5. Limit concurrent workers/jobs, commit in chunks if business logic allows, or use a dedicated pool with a clear total budget.
6. Different: high borrow wait with fast SQL points toward inspecting pool/connection hold/leaks; slow SQL with fast acquire points toward inspecting DB query plans, locks, and processing capacity.

**Key takeaway:** Pool size is a **concurrency limit**, not a “speed up the DB” button. Calculate the **total connections across all pools and replicas**, leave reserves, estimate demand using **connection hold time** rather than SQL time alone, and choose the final size through **load testing** alongside p95/p99, CPU/I/O, lock, and waiting-request metrics. A right-sized pool that returns connections promptly and applies backpressure is generally better than an oversized pool pushing all pressure directly onto the DBMS.
