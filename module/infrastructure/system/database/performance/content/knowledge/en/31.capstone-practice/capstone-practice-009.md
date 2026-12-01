# Tuning Connection Pools Through Concurrency Load Testing

A connection pool determines how many database connections an application instance can borrow concurrently and how long requests wait when the pool runs out of connections. A pool that is too small creates queueing in the application, increasing connection acquisition latency and reducing throughput even when the database still has headroom. A pool that is too large can push too many concurrent queries into the database, driving up CPU, I/O, locks, memory, and tail latency. Therefore, pool sizing must be selected through controlled concurrency load testing.

Within the scope of **DATABASE_PERFORMANCE**, database performance optimization is grounded in load measurement, execution plans, statistics, and data access mechanisms. Connection pool tuning is part of concurrency control: you must measure connection hold time, pool wait time, active running queries, database state, and execution plan quality. The goal is finding a balance between throughput, latency, and resource utilization while keeping the total connection count across the entire system within a safe budget.

This lesson builds a practical exercise from baseline to configuration decision: understanding the connection lifecycle, calculating cluster-wide budgets, measuring pool wait/hold times, designing a concurrency sweep, interpreting results against SLOs, configuring Java/HikariCP, validating on mixed workloads, and rolling out with monitoring.

## 1. Objectives of the Practice Exercise

After this exercise, learners will be able to:

- Distinguish request concurrency, worker concurrency, pool size, and database session count.
- Measure connection acquisition wait time and connection hold time.
- Estimate average busy connections from throughput and average connection hold time.
- Calculate total connections across multiple instances, workers, and services.
- Design concurrency load tests to locate the database saturation point.
- Distinguish an undersized pool from a database out of serving capacity.
- Choose `maximumPoolSize`, `minimumIdle`, and timeouts based on measurements.
- Inspect execution plans and wait metrics when throughput stops scaling with pool size.
- Roll out changes in stages with stop conditions and a rollback plan.

This exercise uses Java JDBC and HikariCP as examples. The measurement principles apply to other connection pools; specific metric and configuration names depend on the library.

## 2. Where Does the Connection Pool Sit in the Processing Path?

Applications typically do not open a new TCP connection for every query. Instead, a `DataSource` hands out an existing connection from a pool, the application runs a transaction or query, and then closes the connection to return it to the pool.

~~~text
HTTP request / background job
            |
            v
Application worker
            |
            | getConnection()
            v
       Connection pool
       /      |       \
   active   idle    pending
     |                |
     v                |
 Database session     |
     |                |
 query / transaction  |
     |                |
 commit / rollback    |
     |                |
 close Connection ----+
      (return to pool)
~~~

With pooled connections, calling `close` normally returns the logical connection to the pool; it does not necessarily close the physical connection to the server. The pool may validate and reset session state before lending the connection to the next request.

### Quantities not to confuse

| Quantity | Meaning |
|---|---|
| Request concurrency | Number of requests currently in flight or waiting |
| Worker concurrency | Number of application threads/tasks able to run concurrently |
| Pool maximum size | Maximum connections the pool can lend concurrently |
| Active connections | Connections currently borrowed by the application |
| Idle connections | Connections sitting in the pool available to lend |
| Pending borrowers | Threads currently waiting for a connection |
| Database sessions | Sessions present on the database server side |
| Active SQL statements | Statements actually executing or being processed by the server |

A single request might use no database connection, use one connection briefly, or hold a connection across a transaction. A request might also invoke multiple database services or fan out into parallel queries. Hence, concurrent request count does not equal required connections.

## 3. What Problems Do Undersized and Oversized Pools Create?

### Undersized pool

When all connections are borrowed, incoming requests must wait. Common symptoms:

- Pending count or threads awaiting connections rise.
- Connection acquisition p95/p99 rises.
- The database still has CPU/I/O headroom and active sessions are below measured serving capacity.
- Requests time out while acquiring a connection before SQL even starts.
- Low throughput despite an unsaturated database.
- Rising connection hold time from slow queries or transactions drains the pool quickly.

In this case, increasing the pool can help, provided you verify the database still has capacity and connections are not held too long due to application bugs.

### Oversized pool

A large pool lets many statements enter the database simultaneously. Once the database nears CPU, I/O, lock, or log limits, adding connections usually raises contention instead of throughput.

Common symptoms:

- Database CPU or storage utilization approaches saturation.
- Throughput flattens despite larger pool sizes.
- p95/p99 query latencies rise.
- Lock waits, deadlocks, or transaction durations increase.
- Buffer/cache pressure, temp spills, or log flush latencies increase.
- Many active sessions exist while each completes less work.
- Connection acquisition waits drop, yet end-to-end latency increases.

What you want to optimize is completed throughput at acceptable latency and resource usage—not open connection count.

## 4. Connection Budgets Must Be Calculated System-Wide

Pools are configured per process/instance, yet the database sees the aggregate sessions from all sources.

A budget model:

~~~text
Peak total connections
  = sum(instance count × pool max per instance)
  + worker/job pools
  + other services
  + operational and monitoring tools
~~~

For example, 6 application instances with a max pool of 24 connections each can open up to 144 connections. With 2 worker services totaling 20 connections and 15 connections for batch/reporting, application load can reach 179 sessions. You must still add headroom for admin work, migrations, backup tooling, replication, and recovery.

### Do not use max_connections as a pool target

The DBMS session limit is a technical ceiling. It does not prove the database can efficiently execute that many concurrent queries. Every session consumes memory, backend/thread resources, and transaction state. Safe operating limits must be determined through testing.

Reserve budget for:

- DBAs and emergency operations.
- Monitoring, backups, and migrations.
- Replication or HA per architecture.
- Background jobs and maintenance.
- Connections during rolling deployments.
- Failover, when multiple instances converge on a single database node.

### Rolling deployments can temporarily spike pool totals

During a rolling deployment, old and new instances run concurrently for a window. If both cohorts keep full pools, total connections can temporarily exceed steady-state configuration.

Account for surge capacity, autoscaling, and failover topology. Cap maximum instance counts or scale pool size per cluster size if an autoscaler is active.

## 5. Measuring Connection Acquisition and Connection Hold Time

The two most critical pool-layer metrics are:

- **Acquisition time:** elapsed time from calling `getConnection()` until receiving a connection.
- **Hold time:** elapsed time from receiving a connection until returning it to the pool.

If acquisition time is high while hold time is short and the database has headroom, the pool may be too small or bursts may be large. If hold time is high, look for slow queries, long transactions, non-DB work done while holding a connection, or connection leaks.

### Measuring in JDBC

The example below illustrates measuring both intervals. `metrics.record` represents your application's metrics library:

~~~java
long acquireStarted = System.nanoTime();
long acquiredAt = 0L;

try {
    try (Connection connection = dataSource.getConnection()) {
        acquiredAt = System.nanoTime();

        metrics.record(
            "db.connection.acquire",
            acquiredAt - acquireStarted
        );

        orderRepository.loadOrder(connection, orderId);
    }
} catch (SQLException e) {
    if (acquiredAt == 0L) {
        metrics.record(
            "db.connection.acquire.failure",
            System.nanoTime() - acquireStarted
        );
    }
    metrics.increment("db.connection.error");
    throw e;
} finally {
    if (acquiredAt != 0L) {
        metrics.record(
            "db.connection.hold",
            System.nanoTime() - acquiredAt
        );
    }
}
~~~

The outer `finally` block runs after `try-with-resources` closes the logical connection, so hold time includes returning the connection to the pool. In production code, ensure metric recording never throws an exception that alters business flow. Use `System.nanoTime()` for durations since it is monotonic; do not use `currentTimeMillis()` for latency measurements.

If `getConnection()` throws a timeout, still record acquisition failures and wait time before failure. Never attach SQL parameters or sensitive data to metric labels.

### Hold time is not just query execution time

A connection may be held across:

- Starting a transaction.
- Executing one or more queries.
- Reading the `ResultSet`.
- Data mapping/transformation.
- Waiting on locks.
- Calling external services or CPU processing mistakenly placed inside a transaction.
- Committing or rolling back.
- Session cleanup/reset.

If a request holds a connection for 500 ms while SQL takes only 80 ms, the remaining 420 ms must be explained. Cutting hold time can be far more effective than growing the pool.

### Recording percentiles

Collect p50, p95, and p99 for acquisition time, hold time, and query duration. Averages can hide outlier requests holding connections for very long periods. Tag metrics with normalized pool name, service, workload class, and operation; avoid unbounded-cardinality labels like request IDs.

## 6. Observing Pool State

Most pools expose counts of active, idle, total, and awaiting threads. With HikariCP, read `HikariPoolMXBean` or built-in Micrometer metrics depending on configuration.

Example:

~~~java
HikariPoolMXBean poolBean = hikariDataSource.getHikariPoolMXBean();

if (poolBean != null) {
    int active = poolBean.getActiveConnections();
    int idle = poolBean.getIdleConnections();
    int total = poolBean.getTotalConnections();
    int waiting = poolBean.getThreadsAwaitingConnection();

    metrics.gauge("db.pool.active", active);
    metrics.gauge("db.pool.idle", idle);
    metrics.gauge("db.pool.total", total);
    metrics.gauge("db.pool.pending", waiting);
}
~~~

The MXBean is a point-in-time snapshot; never draw conclusions from a single sample. Collect at intervals short enough to catch bursts without imposing heavy overhead.

### Interpretation

| Observation | Likely Area to Check |
|---|---|
| Active near max, pending rising, DB has headroom | Small pool, bursts, or high connection hold time |
| Active near max, pending rising, DB CPU/IO saturated | DB is the bottleneck; growing the pool may worsen it |
| Low active, high pending | Abnormal pool metrics or worker behavior; inspect pool, threads, and acquisition |
| High idle, pending at 0 | Pool currently has excess capacity at measurement time |
| Low total, high pending | Slow connection creation, DB rejecting connections, or pool unable to grow |
| Low active, yet high hold time | Some connections held long; check transactions, `ResultSet`, and non-DB code |
| High active, low DB active SQL | Sessions `idle-in-transaction`, connections held between steps, or app waiting inside transaction |

Cross-check with server-side session counts and states. An active connection on the pool side does not necessarily correspond to a running SQL statement; the connection might be idle inside a transaction or waiting on application logic.

## 7. Estimating Busy Connections from Throughput and Hold Time

Little's Law gives a helpful estimate for the average number of borrowed connections:

~~~text
Average busy connections
  ≈ database operation throughput × average connection hold time
~~~

For instance, if an application completes 400 database operations per second with an average connection hold time of 50 ms (0.05 seconds):

~~~text
L ≈ 400 × 0.05 = 20 connections
~~~

The result 20 is the average busy connections under steady workload conditions with consistent operation/hold-time definitions. It is not automatically `maximumPoolSize`.

If a request runs multiple queries on the same connection, measure throughput in units of connection checkouts or corresponding transactions. If a request borrows multiple connections in parallel, count concurrent checkouts rather than just HTTP requests.

### Sanity checking with the math

If metrics show 20 busy connections on average while pool max is 12, there may be multiple instances/pools or mismatched scopes between throughput and hold time. If pool max is 100 while only 8 connections are busy at peak, verify whether workload scale was sufficient and whether the pool is actually a bottleneck.

### Adding headroom for variance

Throughput and hold time fluctuate. Bursts, slow queries, lock contention, and background jobs cause connection demand to vary. Use distributions and peak tests to choose limits rather than multiplying the average by an arbitrary factor.

## 8. Determining Database Capacity Before Tuning the Pool

Connection pools should be tuned to the database's serving capacity. Before testing, identify how much concurrency the database can handle within SLOs.

### Common limits

- CPU compute or scheduler capacity.
- Data I/O and log I/O.
- Lock/latch contention.
- Buffer pool/shared buffers and memory grants.
- Temp space and sort/hash spills.
- WAL/redo/log flushes.
- Worker, session, or process limits.
- Network bandwidth and round trips.
- Replication lag or primary limits.

If the database is already saturated on CPU or log flushes, a larger pool creates no extra physical capacity.

### Inspect query workloads first

Gather query fingerprints/digests, call counts, total/average durations, rows, logical reads/buffers, and plans. Identify which queries hold connections longest or create lock waits.

A query with a bad execution plan inflates hold time, draining the pool. In that case, optimizing the query or index can reduce required connections without growing the pool.

### Distinguish app pool wait from database wait

- Pool wait: the application has not obtained a connection yet.
- Lock wait: the database session exists, but waits on a lock.
- I/O wait: the session waits on pages/files/logs.
- CPU runnable: the session is ready to run, lacking CPU scheduler capacity.
- Network wait: client/server waits on data transfer.

Do not lump all wait types into a single "database latency" number.

## 9. Designing Concurrency Load Tests

A good test must answer a clear question: is the pool throttling throughput, or has the database hit saturation?

### Hold non-tested variables constant

Within a test round, keep unchanged:

- DBMS version and configuration.
- Schema, indexes, and statistics.
- Dataset and data distribution.
- SQL/query mix and parameter groups.
- Number of application instances.
- Application CPU/memory quotas.
- Network path.
- Background jobs.
- Cache state or warm-up procedure.
- Measurement duration and collection method.

When changing pool size, do not simultaneously alter indexes, query shapes, and DBMS configs. Otherwise you will not know which change produced the outcome.

### Use two testing phases

**Phase A — Find the workload concurrency region**

Keep pool size fixed at baseline. Gradually increase concurrent requests/workers to locate where throughput plateaus and latency climbs sharply. Observe pool pending alongside database saturation.

**Phase B — Find the right pool size**

Select a representative load near expected peak. Hold query mix and offered load constant, and sweep pool max across candidate levels. Measure throughput, tail latency, acquisition waits, and DB metrics.

Separating these two phases prevents changing input concurrency and pool size simultaneously, which muddies interpretation.

## 10. Choosing Load Models: Closed-Loop vs. Open-Loop

### Closed-loop / concurrency-based

The load generator maintains a fixed count of concurrent users/requests. Only after one completes does it send the next.

Advantage: easy to model active users and find throughput at each concurrency level.

Limitation: when the system slows down, request submission rate drops automatically. This can mask the true load the system must sustain.

### Open-loop / arrival-rate-based

The load generator issues requests at a fixed rate—e.g., 500 requests/second—regardless of whether previous requests finished.

Advantage: tests the system under steady offered load and clearly reveals queue buildup when service rate falls behind.

Limitation: requires capping load generator queues and tracking late/unissued requests. If the generator lacks capacity, metrics are invalid.

### Use both when possible

Closed-loop maps the concurrency/throughput curve. Open-loop validates SLOs at target arrival rates and overload. When reporting results, state the test type and load model explicitly; never compare metrics from the two models as equivalent.

## 11. Preparing Environment and Workload

Before running:

1. Use a staging/performance environment sized close to production.
2. Load a dataset matching realistic size and distributions.
3. Confirm indexes and statistics are ready.
4. Disable or pin out-of-band background jobs.
5. Verify the load generator is not the bottleneck.
6. Synchronize clocks and measurement windows.
7. Build dashboards for pool, application, DBMS, and storage.
8. Ensure test data can be safely reset or replayed.
9. Configure abort thresholds if the DB or test environment overloads.
10. Run a low-concurrency smoke test to verify data and correctness.

### Query mix

A representative workload might include:

| Group | Example Weight | Characteristics |
|---|---:|---|
| Order lookup | 45% | Short SELECT, index lookup |
| Customer search | 20% | Filter/join, skewed parameters |
| Status update | 20% | UPDATE, short transaction |
| Audit/event write | 10% | INSERT or small batch |
| Light reporting | 5% | Aggregate, heavier reads |

Weights are examples. Derive them from real traffic profiles or explicitly document test assumptions. Do not test only a trivial SELECT if production runs write transactions and faces lock contention.

### Transaction scope

Model how the application actually uses connections:

- Autocommit vs. explicit transactions.
- Queries per transaction.
- `ResultSet` consumption time.
- Commit/rollback.
- Retries on deadlocks or timeouts.
- Non-DB processing performed while holding a connection.

If a test runs one SELECT and immediately closes the connection, results do not represent endpoints holding connections across full transactions.

## 12. Running a Concurrency Sweep

A test round can follow these steps:

1. Start the application and pool with baseline settings.
2. Verify connection counts and database state.
3. Warm up until throughput and caches stabilize.
4. Run low concurrency to capture a reference point.
5. Step up concurrency—e.g., 8, 16, 24, 32, 48, 64 workers.
6. At each step, wait for stabilization and measure over a fixed window.
7. Record throughput, p50/p95/p99, pool wait, hold time, and DB metrics.
8. Stop stepping up if latency breaches thresholds, errors spike, or the DB hits limits.
9. Let the system drain queues and return to baseline.
10. Repeat key points to verify stability.

Warm-up and steady-state durations depend on workload; for example, a few minutes of warm-up and 10–15 minutes of measurement per step. Do not treat these intervals as universal standards. Batch jobs, checkpoints, or cache warm-up may need longer windows.

### Avoiding coordinated omission

If a load generator sends a new request only after the previous finishes, slower responses cause it to emit fewer requests and report artificially rosy latencies. In arrival-rate scenarios, account for delayed or unscheduled requests; never omit them from reports.

### Repetition and noise checks

Rerun representative points at least a few times if budget permits. If results fluctuate widely, check background tasks, cache state, autoscaling, noisy neighbors, and load generators before picking a configuration.

## 13. Recording Metrics on Every Run

Every test window should capture the same metric set.

| Layer | Metrics |
|---|---|
| Load generator | Offered rate, completed rate, concurrency, dropped/late requests |
| API | Throughput, p50/p95/p99, errors/timeouts |
| Pool | Active, idle, total, pending, acquisition latency |
| Connection | Hold time, checkout count, timeout count |
| Query | Calls, total/average time, rows, logical reads |
| DBMS | CPU, active sessions, runnable/waiting, memory |
| Lock | Lock waits, deadlocks, transaction age |
| Storage | IOPS, throughput, read/write latency, queue depth |
| Log | Commit latency, WAL/redo/log flush throughput |
| Memory/temp | Buffer/cache hits, memory grants, temp spills |
| Replication | Lag and apply throughput if applicable |

### Aligning measurement scopes

If pool metrics are per instance while database metrics are cluster-wide, aggregate across the exact same time window. If one instance receives uneven traffic, its active pool may run higher; do not average instances blindly while ignoring distribution.

### Tagging versions and configurations on results

Each run needs a run ID, commit/application version, pool settings, DBMS version, dataset version, load profile, and start/end timestamps. Never label runs "test 3" without recording corresponding pool max and concurrency.

## 14. Configuring HikariCP for Testing

HikariCP is a widely used JDBC connection pool. The example below uses illustrative values to build a configuration adjustable across test runs:

~~~java
HikariConfig config = new HikariConfig();

config.setJdbcUrl(jdbcUrl);
config.setUsername(databaseUser);
config.setPassword(databasePassword);

config.setPoolName("orders-pool");
config.setMaximumPoolSize(24);
config.setMinimumIdle(8);

config.setConnectionTimeout(3_000);
config.setIdleTimeout(600_000);
config.setMaxLifetime(1_500_000);

HikariDataSource dataSource = new HikariDataSource(config);
~~~

These values are not universal recommendations. `maximumPoolSize` must follow your connection budget and benchmark results. `minimumIdle` sets target idle connections when the pool scales; setting it equal to `maximumPoolSize` configures a fixed-size pool.

### Maximum pool size

Caps concurrent connections lent by one pool. When all connections are checked out, additional threads wait until a connection returns or `connectionTimeout` expires.

Do not reflexively set `maximumPoolSize` equal to HTTP server thread count. Workers may not use the database at every moment, and the database may only serve a fraction of that concurrency efficiently.

### Minimum idle

Minimum idle connections the pool tries to maintain. Higher values reduce connection-opening latency during bursts at the cost of extra idle sessions. Across multiple instances, total `minimumIdle` counts toward your budget too.

### Connection timeout

Maximum time spent waiting to borrow a connection. Timeout must align with total request deadlines. If a request only has 200 ms left while `connectionTimeout` is 5 seconds, threads wait long after clients have given up.

### Max lifetime and idle timeout

`maxLifetime` should be shorter than connection age limits enforced by the database, proxy, or infrastructure. `idleTimeout` only shrinks the pool when `minimumIdle` is lower than `maximumPoolSize`. Consult HikariCP documentation for your version and environment limits.

### Leak detection

Leak detection helps catch connections held too long, though legitimate long transactions can also trigger warnings. Enable an appropriate threshold during diagnostics, inspect stack traces, and cross-check hold times before declaring a leak.

## 15. Changing One Variable at a Time

When sweeping pool sizes, hold all other parameters constant. Typical sequence:

| Run | Pool max | Pool min idle | Offered load | Objective |
|---|---:|---:|---|---|
| A | 8 | 4 | Fixed | Small-pool baseline |
| B | 16 | 4 | Fixed | Check reduced pool waits |
| C | 24 | 8 | Fixed | Check throughput and DB saturation |
| D | 32 | 8 | Fixed | Locate saturation onset |
| E | 48 | 8 | Fixed | Confirm whether gains plateaued |
| F | 64 | 8 | Fixed | Run only if DB remains safe |

This table is an illustrative plan, not a mandatory sequence. If the DB hits limits at Run D, do not push through Run F. Stop at predefined safety thresholds.

Only after choosing pool max should you test adjusting `minimumIdle`, timeouts, or worker counts separately. Never change pool max, query indexes, and DB configuration in the same run.

## 16. Example Test Results

Suppose an order-processing service runs against the same dataset, query mix, and offered load. Only `maximumPoolSize` varies.

| Pool max | Throughput (txn/s) | p95 (ms) | Acquire p95 (ms) | DB CPU | Avg Lock Wait |
|---:|---:|---:|---:|---:|---:|
| 8 | 300 | 240 | 85 | 48% | 3 ms |
| 16 | 500 | 250 | 35 | 70% | 5 ms |
| 24 | 625 | 290 | 18 | 84% | 8 ms |
| 32 | 640 | 470 | 7 | 96% | 25 ms |
| 48 | 638 | 900 | 2 | 99% | 80 ms |
| 64 | 610 | 1,450 | 1 | 99% | 150 ms |

These figures only illustrate how to read results. Assume the p95 SLO is 300 ms and target throughput is at least 600 transactions/second.

### Interpretation

- Pool 8: the database has headroom while acquisition waits are high; the pool throttles throughput.
- Pool 16: throughput rises clearly and p95 stays well inside SLO.
- Pool 24: throughput meets target, p95 nears threshold, and DB CPU is higher; validate further under peak load.
- Pool 32: throughput barely grows while p95 breaches SLO and CPU nears saturation.
- Pool 48/64: throughput flattens or drops while latency and lock waits spike sharply.

In this example, pool 24 is a candidate for further testing because it hits target throughput with p95 inside SLO. If workloads have heavy bursts or variance, 16 may be chosen for headroom, or queries must be optimized before locking in 24. Final decisions must rely on repeated runs and realistic peak loads.

### Lesson from the table

Acquisition wait drops as the pool grows, yet that does not guarantee end-to-end latency drops. Past saturation, requests enter the database faster only to wait longer on CPU, locks, or I/O. The pool simply shifted the queue from the application into the database.

## 17. Identifying the Database Saturation Point

Saturation is the region where adding concurrency fails to yield proportional throughput gains while latency or waits spike.

Combined indicators:

- Completed throughput flattens.
- p95/p99 grows nonlinearly.
- CPU nears allocated limits or runnable queues grow.
- Storage latency/queue depth rises.
- Lock waits/deadlocks climb.
- Commit latency or log flushes rise.
- Active sessions rise without rising completion rate.
- Temp spills or memory pressure rise.

### Do not rely on a single CPU threshold

A database can saturate at 65% CPU if storage or locks are the bottleneck. Conversely, 95% CPU in a batch workload might still meet throughput if SLOs allow and no other workloads suffer.

Saturation must be judged from the combination of throughput, tail latency, wait events, and SLOs.

### Preserve headroom

Do not size a pool right at peak throughput if even a minor burst pushes p99 past thresholds. Pick an operating zone with headroom to absorb bursts, checkpoints, backups, vacuum/analyze, and failovers.

## 18. Checking Execution Plans When Pool Grows Without Throughput Gains

When raising the pool yields no throughput gain, check whether queries consume more resources under concurrency.

### Query fingerprints

Rank queries by calls, total/average duration, CPU/worker time if available, logical reads/buffers, and rows examined. Spot which queries slow down under higher concurrency.

### Execution plans

Inspect:

- Estimated rows and actual rows.
- Index seeks/scans or table scans.
- Join order and loop counts.
- Sort/hash spills.
- Parallel workers.
- Partition pruning.
- Implicit conversions and predicates.
- Locking behavior and transaction durations.

If a heavy table-scan query runs concurrently many times, growing the pool saturates total I/O and CPU. Cutting rows read or improving indexes lets the database serve more requests with the same connection count.

### Statistics

Stale statistics or data skew can steer the optimizer toward bad plans. Refresh statistics when evidence warrants, then rerun the same workload since plans may shift.

## 19. Isolating Workloads When One Pool Serves Mixed Queries

If OLTP, reporting, and batch jobs share one pool, long queries can starve short requests of connections.

Consider separate pools or semaphores per workload class:

- Interactive OLTP.
- Write transactions.
- Reports/analytics.
- Background jobs.
- Maintenance.

Separate pools provide application-tier bulkheads, though they do not create extra CPU, I/O, or memory on the database. Their combined maximum sizes must still fit inside the connection budget.

### Example allocation

Suppose a single service instance has a total connection budget of 24:

~~~text
Interactive read/write: 18
Reports:                 3
Background jobs:         2
Operational reserve:     1
                         --
Total:                  24
~~~

This is illustrative only. Using one shared pool with per-workload semaphores may be preferable if separate pools inflate idle connections or complicate management. Measure fairness, pool waits, and database saturation before splitting.

### Do not let reports monopolize connections

Cap concurrent reports and apply dedicated timeouts. Report queries should read only necessary data, using replicas or summary tables where architecture permits. Replicas also have capacity limits and replication lag; never offload load blindly.

## 20. Distinguishing Connection Leaks from High Hold Times

A connection leak happens when the application borrows a connection and fails to return it due to missing `close` calls or unhandled exception paths. High hold time can be valid—just slow—behavior.

### Signs of a leak

- Active connections climb steadily and do not drop after load ends.
- Idle connections fall to 0.
- Pending threads grow over time.
- Connections stay checked out far longer than normal transactions.
- Leak detection stack traces point to the borrowing site.

### Signs of high hold time without leaks

- Active connections rise with load and fall once requests finish.
- Long hold times trace to slow queries, lock waits, or `ResultSet` reading.
- Connections return to the pool when transactions end.
- No unbounded upward drift in active connections.

### How to investigate

1. Measure checkout/return durations.
2. Tag normalized operation names or trace IDs.
3. Audit `try-with-resources` blocks.
4. Check whether connections stay open across HTTP calls or message waits.
5. Check whether transactions open prematurely.
6. Correlate leak detection stack traces with distributed traces.
7. Verify `ResultSet`/`Statement` closing.
8. Confirm the pool resets connection state after exceptions/rollbacks.

Never enlarge the pool to mask a leak. A bigger pool merely delays when the pool runs dry.

## 21. Pool Timeouts and Queueing

`connectionTimeout` caps how long a thread waits for a connection from the pool. Too long a timeout ties up threads and blows request deadlines; too short a timeout rejects requests during brief bursts even as connections are about to return.

### Deadline budgeting

Example request with a 1,500 ms deadline:

~~~text
Admission wait:              100 ms
Connection acquisition:      200 ms
SQL execution + transaction: 900 ms
Response/cleanup reserve:    300 ms
                             ------
Total:                     1,500 ms
~~~

Numbers are illustrative only. Allocate according to real latencies and SLOs. Query timeouts should align with remaining budget after acquiring a connection.

### Pool timeout is not query timeout

If a connection cannot be acquired, SQL never started. If a connection was acquired and the query waited on a lock, that is a statement/database timeout. Record distinct metrics to know which step failed.

### Retrying on pool timeout

Do not retry immediately on pool timeout. Retries add more borrowers and lengthen the queue. When retrying, use retry budgets, backoff, jitter, and deadlines; often it is better to return a transient error or apply admission control early.

## 22. Sizing Pools Across Instance Counts and Autoscaling

Suppose a service scales from 4 to 10 instances. With pool max 24 per instance:

~~~text
4 instances  × 24 =  96 connections
10 instances × 24 = 240 connections
~~~

When an autoscaler adds instances, total connections climb even though each pool's config stayed fixed. The database can overload immediately after scale-out.

### Controls

- Calculate pool max against maximum instance count.
- Tune pool config by environment or replica count.
- Cap autoscaling if the database is the bottleneck.
- Use a connection proxy/pooler when architecture and protocol support it.
- Enforce system-wide admission control.
- Maintain separate connection budgets for jobs and services.
- Monitor total server connections, not just per-instance pools.

A proxy/pooler can multiplex certain session/transaction models, though not every application or feature is compatible. Verify transaction semantics, prepared statements, session state, and vendor support before deploying.

## 23. Iterative Tuning Cycle

A controlled tuning loop:

1. **Baseline:** save pool config, query mix, concurrency, and metrics.
2. **Hypothesis:** determine whether pool waits or database saturation is the limit.
3. **Small change:** adjust one parameter, typically maximum pool size.
4. **Load test:** run identical workloads and conditions.
5. **Read results:** throughput, p95/p99, acquisition, hold time, DB waits.
6. **Verify plans:** check whether queries shifted access paths or cardinality.
7. **Iterate:** step up or down only when data shows benefit.
8. **Choose operating region:** meets SLOs with headroom.
9. **Cluster check:** multiply pool size across instances and workers.
10. **Canary:** deploy to a traffic slice before expanding.
11. **Observe:** monitor across full peak cycles and background jobs.
12. **Document decision:** save configuration, test data, and rationale.

### When to increase the pool?

Consider increasing when:

- Pool pending/acquisition waits are high.
- The database retains headroom.
- Query service times are stable.
- Throughput climbed in prior pool increases.
- Total connection budget remains safe.

### When to decrease the pool?

Consider decreasing when:

- DB CPU/I/O/locks are saturated.
- Throughput stays flat while p95/p99 rises.
- Active sessions are excessive.
- Larger pools raise lock waits or log pressure.
- One heavy workload starves critical workloads of connections.

### When NOT to tune the pool?

If hold time spiked due to an execution plan regression, excessive scanning, or long lock-holding transactions, fix that root cause first. Pools only throttle connection concurrency; they do not speed up slow queries.

## 24. Rolling Out New Configuration in Production

Never switch every instance to a new pool size simultaneously without evidence.

### Canary

- Select a small subset of instances.
- Ensure the canary cohort receives workload comparable to the control group.
- Monitor pool active/idle/pending and acquisition latency.
- Monitor database CPU, I/O, locks, sessions, and throughput.
- Compare p95/p99 per endpoint and query fingerprint.
- Halt rollout if stop conditions trigger.

### Stop thresholds

Example thresholds to define beforehand:

- API or query p95 breaches SLO across consecutive windows.
- DB CPU or storage latency crosses safety limits.
- Lock waits/deadlocks spike sharply.
- Pool timeouts or error rates exceed error budgets.
- Total connections approach the server budget.
- Replication lag or commit latency exceeds limits.

Exact thresholds must come from your system's SLOs and baselines—never adopt illustrative numbers as universal defaults.

### Rollback

Keep the previous pool config ready for rapid restoration. Rolling back pool size generally carries less risk than schema changes, yet shrinking a pool too abruptly can stall incoming requests; roll back steadily and monitor pending/latency afterward.

## 25. Complete Practical Exercise Example

Suppose `orders-api` runs 6 instances, each using HikariCP. The database serves order read/write transactions and some light reports.

### Initial context

- Current pool max: 12 connections/instance.
- Minimum idle: 4.
- Peak request concurrency: roughly 180 cluster-wide.
- Peak throughput: 450 transactions/second.
- API p95: 420 ms.
- Pool pending rises during peak hours.
- Peak average database CPU: 55%.
- Some queries hold connections long due to multi-step transactions.

This is hypothetical data for the exercise. Do not deduce that the pool should jump to 24 from this alone; measure hold times and run tests first.

### Step 1 — Check connection budget

With 6 instances and pool max 12:

~~~text
Main application:        6 × 12 = 72 connections
Import worker:                     8 connections
Report service:                    6 connections
Monitoring/admin reserve:         14 connections
                                  --------------
Planned total:                   100 connections
~~~

Compare this total against the database's safe session budget, accounting for autoscaling and failover. Raising pool max to 24 pushes the main app to 144 connections and the planned total to 172.

### Step 2 — Measure hold time

Measurements show:

- Average connection hold time: 45 ms.
- Peak acquisition p95: 110 ms.
- Active connections frequently hover near max.
- Database CPU retains headroom, yet lock waits climb on a status-update query.

Estimate average busy connections at 450 transactions/second:

~~~text
L ≈ 450 × 0.045 = 20.25 connections
~~~

If each transaction maps to one checkout, average busy connections sit around 20 across the measured scope. Yet 6 pools total 72 max, so verify whether metrics cover the full cluster and whether workloads fan out. Peak demand can exceed the average.

### Step 3 — Find causes of hold time

Traces reveal some transactions hold connections while calling a pricing service. Move external calls outside the transaction and hold connections only for queries and commits.

Re-measure hold time after that fix before growing the pool. If hold time drops, required connections may drop too.

### Step 4 — Sweep pool sizes

In staging, fix 6 equivalent instances, query mix, and offered load. Test max 8, 12, 16, 20, and 24 per instance. Record metrics over identical windows and repeat critical levels.

Stop testing if total connections breach test budgets or the database hits configured CPU/lock/I/O thresholds.

### Step 5 — Select configuration

Pick the configuration hitting target throughput with p95/p99 inside SLO, reasonable pool waits, and sufficient DB headroom for bursts/background jobs. If pools 20 and 24 yield similar throughput while 24 raises lock waits, favor the lower value or optimize the contended query.

### Step 6 — Canary and validate

Deploy the new configuration to one instance or a small cohort. Compare against old instances serving comparable traffic. Once stable, expand gradually and watch cluster-wide total connections.

## 26. Common Mistakes in Pool Load Testing

- **Increasing pool size until pending hits 0:** may simply push the queue into the database and spike p99.
- **Using request concurrency as pool size:** ignores non-DB requests, fan-out, and transaction scopes.
- **Measuring only one instance:** ignores cluster-wide total connections.
- **Looking only at averages:** misses p95 and p99 acquisition/hold spikes.
- **Skipping hold time measurement:** hides why connections stay checked out long.
- **Testing trivial SELECTs only:** misses writes, locks, commits, and reports.
- **Changing pool size alongside queries/indexes:** prevents attributing gains accurately.
- **Using closed-loop tests exclusively:** masks offered load when responses slow down.
- **Skipping warm-up or failing to record cache state:** makes runs incomparable.
- **Undersized load generators:** actual offered load falls below plan.
- **Ignoring rolling deployments/autoscaling:** total connections breach server budgets.
- **Setting `connectionTimeout` longer than request deadlines:** wastes threads waiting pointlessly.
- **Growing the pool to fix connection leaks:** only postpones pool exhaustion.
- **Ignoring locks/plans:** slow queries inflate hold times and drain the pool.
- **Lacking stop conditions:** load tests can disrupt shared environments.
- **Finalizing config from a single run:** noise and background tasks skew conclusions.

## 27. Load Test Report Template

A report detailed enough for another team to reproduce should contain:

| Field | Value to Record |
|---|---|
| Run ID | Unique identifier of the test run |
| Application build | Commit/version |
| DBMS/driver | Version/build |
| Pool implementation | Name and version |
| Instance count | Number of processes/replicas |
| Pool max/min idle | Configuration values |
| Offered load | Requests/s or concurrency model |
| Query mix | Read/write/report/batch shares |
| Dataset | Size and data distribution |
| Warm-up/measurement | Window durations |
| Throughput | Completed transactions/s |
| Latency | p50/p95/p99 |
| Pool metrics | Active/idle/pending, acquisition, hold |
| DB metrics | CPU, sessions, locks, I/O, logs |
| Query evidence | Fingerprints, plans, rows, buffers |
| Errors | Timeouts, rejections, deadlocks |
| Decision | Accept/reject config and rationale |

Record unsuccessful runs too. A run showing flat throughput as pool size grows is vital evidence for locating saturation.

## 28. Pre-Finalization Pool Sizing Checklist

- Measured acquisition latency and connection hold time.
- Measured p50/p95/p99 rather than averages alone.
- Separated pool waits from DB lock/I/O/CPU waits.
- Checked query fingerprints and execution plans for primary workloads.
- Tested representative reads, writes, transactions, and long queries.
- Held dataset, query mix, and cache conditions identical across runs.
- Ran concurrency sweeps and pool-size sweeps separately.
- Tracked offered load, completed throughput, and dropped/late requests.
- Verified the load generator is not the bottleneck.
- Summed total pool connections across all instances and workers.
- Accounted for autoscaling, rolling deployments, and failovers.
- Reserved connection budget for admin, monitoring, and maintenance.
- Identified the throughput plateau and latency knee.
- Selected settings meeting SLOs with safety headroom.
- Aligned connection timeout with request deadlines.
- Audited for connection leaks and oversized transaction scopes.
- Prepared dashboards and stop conditions.
- Planned canary rollout and rollback configuration.

## Conclusion

Tuning a connection pool through concurrency load testing balances application-side queueing against database execution capacity. Undersized pools make requests wait for connections even when the database has spare capacity; oversized pools flood the database with concurrent queries, inflating CPU, I/O, locks, and tail latency. Proper sizing must be grounded in acquisition/hold times, throughput, execution plans, wait metrics, and SLOs.

Calculate budgets across the entire cluster, separate concurrency sweeps from pool-size sweeps, keep workloads and datasets consistent, and pick an operating region where throughput meets targets while p95/p99 and resources stay safe. Once chosen, roll out via canary, monitor total connections, and keep rollback ready. If the database is already saturated or connections are held long by poor queries/transactions, fix those root causes before growing the pool.
