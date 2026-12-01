# Sizing Connection Pools According to Database Processing Capacity

A connection pool lets an application reuse database connections rather than opening and closing physical connections for each request. However, increasing pool size does not automatically increase throughput. If an application opens too many concurrent active connections, the database may spend extra memory and workers on sessions, perform frequent context switches, and suffer CPU, I/O, and lock contention. When that happens, many requests run concurrently yet total work completed per second can drop.

Pool sizing must be based on the sustainable processing capacity of the database and the number of requests that genuinely need concurrent access. You must distinguish open connections from active queries, measure how long a request holds a connection, find the point where adding concurrency stops improving throughput, and divide the connection budget across all application instances, background jobs, and operational tools.

In database performance tuning, a well-sized pool keeps concurrent operations in the region where the database operates efficiently, while placing bounded queues with explicit timeouts at the application layer. This lesson covers estimating load with Little's Law, finding optimal concurrency through benchmarking, calculating total pool size under horizontal scaling, pooling modes, differences across DBMSs, and post-deployment monitoring workflows.

## 1. Connections, sessions, transactions, and active queries

These concepts are related but not synonymous:

- **Connection:** the communication channel from the application or proxy to the database, typically persisting across many requests when reused by a pool.
- **Session:** the database-side context attached to a client connection, holding state such as session variables, role, transaction settings, and associated resources.
- **Transaction:** a unit of work starting and ending with `COMMIT` or `ROLLBACK`.
- **Active query:** a statement currently being executed by the database or waiting on a resource to proceed.
- **Idle connection:** an open connection that is not executing any statement at the moment of observation.
- **Idle in transaction:** a session not currently executing a statement while a transaction remains open; this state can hold locks or snapshots and cause significant impact.

An application might hold 100 connections in a pool while only 8 are running queries; the other 92 remain idle and ready to serve incoming requests. Conversely, 20 simultaneously active connections can saturate a database if each query requires heavy CPU or I/O.

Therefore, when sizing a pool, do not merely ask how many connections the database allows. Ask how many concurrent transactions or queries the database can handle while still meeting throughput and latency targets.

## 2. Why can opening too many connections slow the database down?

Each connection can introduce costs on both the application and database sides:

- Memory for sessions, protocol state, buffers, and internal structures.
- Server-side processes or threads, depending on DBMS architecture.
- Authentication, TLS setup, session initialization, and session variable setup overhead on creation.
- Context switching when there are more runnable workers than CPU capacity.
- Contention on buffer pools, latches, locks, logs, and shared structures.
- More concurrent queries increasing demand for memory grants, sort/hash workspaces, and I/O queues.
- More concurrent transactions modifying overlapping data regions, increasing lock waits or deadlocks.

Once CPU or storage is saturated, adding connections only makes more tasks wait on one another. Elapsed time rises, connections are held longer, and the pool struggles to return connections to idle state. This creates a feedback loop: slow requests hold connections longer, the pool empties, new requests queue, and timeouts climb.

### 2.1. The connection ceiling is not a concurrency target

Parameters such as `max_connections`, user connection limits, or session limits are protective and operational ceilings. They are not recommendations that the application should keep that many active connections open.

A database may permit hundreds or thousands of sessions while achieving peak throughput when only a small fraction of them are running heavy queries. Idle sessions can be acceptable if per-session resource cost is low, though they still consume memory and management overhead.

Do not raise the connection limit just to silence "too many connections" errors. First determine whether connections are being held by long requests, connection leaks, open transactions, an oversized pool, or genuine load growth.

## 3. Why does an undersized pool also cause problems?

If a pool has only a few connections while the database still has capacity to spare, requests must wait for connections to be returned. Consequences:

- Pool acquire wait rises even while database CPU and I/O have headroom.
- Application throughput falls below what the database could serve.
- Requests time out at the application layer before queries are sent.
- A single long transaction can occupy much of the pool and block short requests.
- Traffic bursts create long queues at the pool.

A small pool can be the right choice when the database is already near saturation. However, if the pool is smaller than the concurrency required in the efficient operating region, it becomes an application-layer bottleneck.

Two kinds of waiting must be distinguished:

1. **Waiting to acquire a connection:** the request is waiting for the pool to grant a connection.
2. **Waiting on database processing:** a connection has been granted, but the query is waiting on CPU, I/O, locks, or workers.

Simply increasing the pool when the database is saturated can shift the queue from the application down into the database and make matters worse. When the database has spare capacity and the pool is too small, a controlled pool increase can improve throughput.

## 4. Little's Law and estimating concurrency

Little's Law describes the relationship between the average number of items in a system, the arrival/completion rate, and the average time an item spends in the system:

\[
L=\lambda\times W
\]

Where:

- \(L\): average number of items currently in the system.
- \(\lambda\): throughput, average completed items per second.
- \(W\): average time an item spends in the system, in seconds.

To estimate the concurrent connections needed for a workload, you can use:

\[
C_{avg}\approx \lambda_{tx}\times T_{hold}
\]

Where \(\lambda_{tx}\) is transactions per second and \(T_{hold}\) is the average duration a transaction holds a connection from pool checkout to pool return.

Example:

- The application completes 240 database transactions per second.
- Each transaction holds a connection for an average of 30 ms, or 0.03 seconds.

\[
C_{avg}\approx 240\times0.03=7.2
\]

Average concurrency is roughly 8 held connections. This is an average estimate, not a final pool configuration. You must inspect latency distributions, bursts, p95/p99, queries per transaction, and concurrent request arrivals.

### 4.1. Use actual connection hold time

Connection hold time does not necessarily equal SQL server execution time. If the application checks out a connection and then calls an external API, processes data, or waits on a user before committing/returning, the connection remains held throughout that window.

Example:

~~~text
Checkout connection
  -> BEGIN
  -> SELECT
  -> call HTTP service taking 800 ms
  -> UPDATE
  -> COMMIT
Return connection
~~~

In this example, the HTTP call extends connection hold time even though the database is not executing a query for most of that interval. The usual fix is to avoid holding a transaction/connection while waiting on non-database work, when business logic permits.

To apply Little's Law, measure time from pool checkout to check-in, and separately measure query execution and database wait times. Do not use overall HTTP response time if most of it occurs outside the connection.

### 4.2. One request can use multiple transactions

If each request starts multiple transactions or performs multiple connection checkouts, count connection checkouts rather than just HTTP requests. One request might run three sequential transactions; another might run several queries in parallel.

Choose the appropriate unit of work: transaction, connection checkout, or query execution. The formula is meaningful only when throughput and duration are measured for the same unit.

### 4.3. Do not use the average as the sole limit

An average concurrency of 8 does not mean a pool size of 8 is always enough. Traffic arrives in bursts and connection hold times have long tails. Inspect histograms or percentiles of checkout duration, active connections, pool wait, and request arrival rates.

You can test several pool sizes around the observed concurrency, while using benchmarks to locate where throughput saturates and latency climbs. Do not multiply average concurrency by an arbitrary factor and treat it as an exact formula.

## 5. Finding the database saturation point

A database typically has a concurrency range where throughput grows as concurrent work increases. Beyond a point, resources become the bottleneck and throughput rises very little or stops rising while latency and wait times continue climbing. This inflection point is often called the saturation knee.

An illustrative experiment:

| Active concurrency | Throughput | p95 latency | Interpretation |
|---:|---:|---:|---|
| 2 | 120 tx/s | 18 ms | Headroom available |
| 4 | 220 tx/s | 20 ms | Throughput scales clearly |
| 8 | 360 tx/s | 25 ms | Still scaling efficiently |
| 16 | 390 tx/s | 55 ms | Saturation begins |
| 32 | 395 tx/s | 140 ms | Throughput barely increases |
| 64 | 390 tx/s | 310 ms | Contention degrades latency |

These numbers are illustrative only. If a real workload shows similar results, concurrency around 8 to 16 warrants closer evaluation; do not pick 64 simply because the database permits 64 connections.

### 5.1. Throughput and latency must be viewed together

A configuration with slightly higher throughput but much higher p99 may violate your SLO. Observe:

- Transactions/second or queries/second.
- p50, p95, p99 latency.
- CPU utilization and run queue.
- Logical/physical I/O and storage latency.
- Lock waits, latch waits, and deadlocks.
- Memory pressure, sort/hash spills.
- Connection pool waits and timeouts.

### 5.2. Benchmark step by step

Increase concurrency in steps while keeping queries, data, cache conditions, and read/write ratios constant. Each step must run long enough for the workload to stabilize, not just a short burst. Stop when throughput no longer grows proportionally or latency/waits cross thresholds.

Benchmark with representative background load. An idle database can tolerate far higher concurrency than peak hours alongside backups, replication, reporting, and maintenance.

## 6. Calculating the system-wide connection budget

Pools are configured per application process or instance, yet the database sees the combined connections from all sources.

A general budget:

\[
C_{total}=C_{app}+C_{jobs}+C_{ops}+C_{other}
\]

Where:

- \(C_{app}\): connections from application services.
- \(C_{jobs}\): ETL workers, schedulers, consumers, or batch jobs.
- \(C_{ops}\): monitoring, migrations, DBAs, and admin tools.
- \(C_{other}\): replication clients, proxies, integrations, and other workloads depending on the DBMS.

This total must stay below the safe connection ceiling while not exceeding the concurrency the database can sustain.

### 6.1. Calculating by application instance count

If a service has \(P\) instances and each instance has a max pool of \(S\), the maximum connections from that service is:

\[
C_{service}=P\times S
\]

Example:

- The application runs 4 replicas.
- Each replica has a max pool of 12.
- An ETL worker can use up to 6 connections.
- Admin and monitoring tools require a reserve of 4 connections.

Total potential open connections:

\[
4\times12+6+4=58
\]

When autoscaling grows from 4 to 10 replicas without changing pool size, the application alone can open up to 120 connections. Therefore, calculate against maximum replica count or adjust per-instance pool size to match deployment scale.

### 6.2. Reserve budget for operations

Do not allocate the entire connection budget to application pools. Reserve slots for:

- DBAs and emergency access.
- Monitoring, health checks, and migrations.
- Background workers and schedulers.
- Replication or integration clients.
- Headroom during service restarts or failovers.

If the DBMS provides reserved or administrative connection slots, understand how they work and do not count them as normal application slots.

### 6.3. Dividing the budget across multiple services

When multiple services share one database, no service can pick its max pool independently without accounting for the others. Maintain a shared total budget and allocate by priority, throughput, latency sensitivity, and actual request volume.

A reporting service may need fewer connections while holding them longer. An OLTP service with many short requests may need a different pool profile. Using the same pool size for every service usually fails to reflect workload differences.

## 7. Pool sizing example with autoscaling

Suppose benchmarking shows the database performs best at roughly 32 concurrently active transactions holding connections for the primary application workload. To leave room for background jobs and DBAs, operations allocates at most 24 slots to this service.

The deployment can scale from 3 to 6 replicas. Dividing the budget evenly at maximum scale:

\[
S_{per-instance}=\left\lfloor\frac{24}{6}\right\rfloor=4
\]

Each instance sets max pool to 4, giving a max total of 24 at 6 replicas. If you had configured 8 per instance based on the current 3 replicas, scaling to 6 instances would raise total pool size to 48 and blow past the budget.

An alternative is using a centralized proxy or pooler that caps total server connections. Even then, verify whether the proxy genuinely multiplexes sessions or merely forwards connections, and whether the application's session features are compatible with the pooling mode.

## 8. Which limits should a pool configuration include?

A production pool typically needs multiple parameters beyond max size:

| Parameter | Meaning | Considerations |
|---|---|---|
| Minimum/initial size | Connections kept warm or created at startup | Avoid slow cold starts without over-allocating idle slots |
| Maximum size | Maximum connections the pool can grant | Must fit within the system-wide budget |
| Acquire/connection timeout | Time a request waits to obtain a connection | Set according to application latency budget |
| Max queue/pending requests | Maximum requests allowed to wait on the pool | Prevent unbounded queues and memory exhaustion |
| Idle timeout | Time a connection stays idle before closing | Balance reopen cost against idle connection footprint |
| Max lifetime | Maximum lifetime of a connection | Rotates connections; avoid expiring all connections at once |
| Validation/keepalive | Check or keep connections alive | Avoid overly frequent probes or redundant round trips |
| Leak detection | Detect connections held too long | Diagnostic aid; threshold must accommodate valid long transactions |

### 8.1. Acquire timeout

When the pool is full, requests wait until a connection is returned or the timeout expires. Too long a timeout lets requests pile up and inflates response times; too short a timeout causes errors during brief bursts even when the database could still handle them.

Set acquire timeout based on the request SLO and remaining budget for queries and application processing. Never set an infinite timeout.

### 8.2. Queue limits

An unbounded queue can turn a brief overload into a massive backlog, consuming memory and causing requests to expire before they are served. Cap pending requests or use admission control to fail fast when the system is overloaded.

### 8.3. Idle timeout and max lifetime

Idle timeout reclaims excess connections when traffic drops. Max lifetime rotates connections to avoid holding sessions forever or hitting infrastructure limits. If all connections are created at the same time and expire simultaneously, the pool can trigger a connection storm. Use jitter or staggered lifetime mechanisms if the pool supports them.

## 9. Keeping checkout duration short

Pool capacity can be wasted if the application holds connections longer than necessary.

Poor example:

~~~text
checkout connection
BEGIN
SELECT account
call external payment service
wait for user confirmation
UPDATE account
COMMIT
return connection
~~~

The connection and transaction remain held while calling an external service or waiting on a user. This can exhaust the pool and hold locks/snapshots for a long time.

Better design, when business rules permit:

~~~text
read required data
return connection
call external service
checkout connection
verify current version/state
conditional UPDATE
COMMIT
return connection
~~~

This approach requires optimistic concurrency, idempotency, or appropriate business rules to handle data changes between the two accesses. Do not split a transaction if business atomicity requires all operations inside a single transaction.

Other causes of prolonged connection hold time:

- Connection leaks from missing close/return on error paths.
- Streaming results not fully consumed or closed.
- Open transactions forgotten without commit/rollback.
- Query timeouts failing to cancel the statement or return the connection properly.
- Application holding the connection during serialization or API calls.
- A slow query due to locks/I/O extending checkout duration.

Use `try/finally`, context managers, or library transaction scopes to guarantee connections are returned when exceptions occur.

## 10. Session pooling, transaction pooling, and statement pooling

Not all pools operate at the same level.

### 10.1. Session pooling

The pooler assigns a server connection to a client for the duration of the session. Session state is generally preserved across transactions. This offers broad application compatibility, but lower multiplexing efficiency because an idle client still holds a server connection.

### 10.2. Transaction pooling

The pooler assigns a server connection only for the duration of a single transaction. After `COMMIT`/`ROLLBACK`, the server connection can be given to another client. This lets many client connections share a smaller set of server connections.

However, the application must not assume session state persists across transactions. Features to check include:

- `SET` session variables or session-state changes.
- Temporary tables surviving across transactions.
- Session-level advisory locks.
- `LISTEN`/`NOTIFY` or session-bound subscriptions.
- Cursors held across transactions.
- Server-side prepared statements and how the pooler manages them.
- Role, search path, timezone, or session settings.

Support for individual features depends on the pooler, version, and configuration. With PostgreSQL/PgBouncer, transaction pooling carries session-semantics restrictions; certain prepared statement features gained support in newer versions/configurations, so verify against your exact version.

### 10.3. Statement pooling

Statement pooling returns the server connection after every single statement and typically disallows multi-statement transactions in the usual way. This is the most restrictive mode, suitable only for applications and protocols designed for it.

### 10.4. Choosing the right pooling mode

If the application relies on session state, session pooling may be necessary. If the workload consists of short, independent transactions without session-state dependencies, transaction pooling can boost multiplexing. Never switch pooling modes without integration tests covering temporary tables, prepared statements, transactions, advisory locks, and any session features in use.

## 11. Differences across DBMSs

### 11.1. PostgreSQL

PostgreSQL typically spawns one backend process per standard client connection. Many sessions can therefore consume substantial memory and process resources. For applications with many short-lived clients, PgBouncer or a compatible pooler can reduce the number of backend server connections maintained.

Key items to monitor:

- `max_connections` and reserved connection slots depending on version.
- Active, idle, and idle-in-transaction backend counts.
- Wait events, query duration, and transaction age.
- PgBouncer client/server connections, pool waits, and queues.
- Replication, autovacuum, and background workers.

Raising `max_connections` can increase baseline resource overhead. Benchmark active backend counts rather than setting `max_connections` to match application client counts.

### 11.2. MySQL

MySQL manages client sessions and threads according to configuration and version. Each connection holds associated state and resources; thread pool plugins in supported distributions/editions can schedule a smaller pool of worker threads than total connections. Thread pooling does not mean every session is multiplexed with transaction semantics like PgBouncer transaction pooling.

Monitor:

- `max_connections` and `Threads_connected`.
- `Threads_running` and connection errors.
- Thread pool queue/active threads if enabled.
- Connection creation rate and aborted connections.
- Lock waits, InnoDB I/O, and the replication applier.

If `Threads_connected` is high while `Threads_running` is low, many sessions are open but idle. If `Threads_running` is high alongside rising CPU/run queue and latency, the database may be carrying excessive concurrency.

### 11.3. SQL Server

SQL Server uses worker threads and schedulers to execute requests. Connection pooling usually lives in client providers such as ADO.NET; the pool reuses physical connections and has its own max pool size. Session count is not equal to running request count.

Monitor:

- User connections and active requests.
- Worker thread availability.
- Scheduler runnable queues.
- Wait statistics, blocking, and deadlocks.
- Connection pool active/free/waiting counts in the application provider.
- Resource Governor if workload throttling is needed.

Do not raise max worker threads or max pool size merely because the application hits timeouts. Determine whether the timeout occurs at connection acquisition, worker queuing, or database execution.

### 11.4. Oracle Database

Oracle distinguishes between sessions and processes and offers different connection and shared-server models. Database Resident Connection Pooling (DRCP) can share server process/session resources across many clients in suitable environments. Shared server and DRCP each have specific usage conditions and trade-offs.

Monitor:

- Sessions/processes and configured limits.
- Active sessions, wait events, and resource manager consumer groups.
- Client-side connection pool or DRCP pool statistics.
- PGA/UGA and per-session resources.
- Listener and connection establishment rate.

Do not equate session count with dedicated server process count across all Oracle configurations.

## 12. Connection storms on startup or scale-out

A service with 20 replicas starting simultaneously and each creating 30 connections can trigger 600 handshakes nearly at once. This causes:

- CPU spikes from authentication and TLS.
- Connection queues at the listener/proxy.
- Sudden spikes in session memory.
- Database hitting connection limits.
- Failed health checks, causing orchestrators to restart containers and amplify the storm.

Mitigations:

- Create connections lazily or use bounded warm-up.
- Apply startup jitter and connection creation rate limits.
- Cap max pool based on maximum replica count.
- Use a centralized proxy/pooler when appropriate.
- Base readiness checks on real serving ability to avoid restart loops.
- Use exponential backoff with jitter when connections fail.
- Do not let all replicas reconnect on a fixed synchronized interval.

When a database fails over or restarts, the pool must purge broken connections and rebuild in a controlled way. If all clients reconnect simultaneously, a freshly recovered database can be overwhelmed immediately.

## 13. Autoscaling and dynamic pool budgets

Autoscaling changes the number of application processes. If max pool is fixed per instance, total potential connections scale with replica count.

Example:

| Replica count | Max pool per replica | Max total connections |
|---:|---:|---:|
| 2 | 10 | 20 |
| 4 | 10 | 40 |
| 8 | 10 | 80 |
| 12 | 10 | 120 |

If the database only budgets 48 connections for the service, configuring 10 per replica will exceed the budget when scaling to 8 replicas.

Options:

- Divide max pool by expected maximum replicas.
- Use a pooler/proxy that caps total server connections.
- Use a central connection budget or admission control.
- Scale down per-instance pool size as autoscaling scales out.
- Split read/write workloads or route part of read queries to replicas when architecture permits.

Do not size based on current replica count. Calculate for max replicas, rolling deployments (old and new replicas coexisting), worker processes, canaries, and other services sharing the database.

## 14. Pool metrics to monitor

### 14.1. Application/pool side

- Total/open connections.
- Active/in-use connections.
- Idle connections.
- Pending/acquire queue length.
- Acquire wait time: p50, p95, p99.
- Acquire timeout count.
- Connection creation/destruction rate.
- Connection lifetime and idle duration.
- Checkout duration and leak detection.
- Count of transactions holding connections for extended periods.

### 14.2. Database side

- Total sessions/connections.
- Active sessions and idle sessions.
- Active query count.
- CPU utilization, run queue, and worker availability.
- I/O latency, IOPS, throughput, and queue depth.
- Lock/latch waits, deadlocks, and blocking.
- Memory pressure, temp spills, and cache hits.
- Log flush latency, replication lag, and background tasks.

### 14.3. Correlating metrics from both sides

A useful dashboard places pool active, pending, and acquire wait alongside DB active sessions, CPU, I/O, and lock waits.

Example interpretations:

- High pool pending, low DB active, low CPU: pool may be too small, connections are held in the application, or connections are leaking.
- High pool active, high DB active, high CPU/run queue: database may be saturated; enlarging the pool risks worsening latency.
- High pool active, low DB active, long transaction age: inspect connections held in the application or idle-in-transaction sessions.
- Low pool active, high DB CPU: a few heavy queries may be consuming CPU, or another workload outside this service is running.
- High DB sessions, low active queries: many idle connections; audit fleet-wide pools, autoscaling, and session limits.

## 15. Example queries to inspect sessions

View names and permissions vary by DBMS. These queries are only starting points for investigation.

### PostgreSQL

~~~sql
SELECT state, wait_event_type, wait_event, COUNT(*) AS sessions
FROM pg_stat_activity
GROUP BY state, wait_event_type, wait_event
ORDER BY sessions DESC;
~~~

To find long-open transactions:

~~~sql
SELECT pid, usename, application_name, state,
       now() - xact_start AS transaction_age,
       wait_event_type, wait_event
FROM pg_stat_activity
WHERE xact_start IS NOT NULL
ORDER BY xact_start;
~~~

### MySQL

~~~sql
SHOW GLOBAL STATUS LIKE 'Threads_connected';
SHOW GLOBAL STATUS LIKE 'Threads_running';
SHOW GLOBAL STATUS LIKE 'Connections';
~~~

Sessions can be inspected via Performance Schema or the process list depending on version and privileges.

### SQL Server

~~~sql
SELECT
    s.session_id,
    s.status AS session_status,
    r.status AS request_status,
    r.cpu_time,
    r.total_elapsed_time,
    r.wait_type,
    r.wait_time
FROM sys.dm_exec_sessions AS s
LEFT JOIN sys.dm_exec_requests AS r
    ON r.session_id = s.session_id
WHERE s.is_user_process = 1;
~~~

DMVs may require server state permissions. Results should be filtered by workload and time window; do not conclude from a single snapshot.

## 16. Diagnosing pool exhaustion and database overload

| Symptom | Likely cause | What to check |
|---|---|---|
| High pool pending, low DB CPU | Pool too small or connections held long | Checkout duration, leaks, transaction age, pool/instance count |
| High pool pending, high DB CPU and run queue | Database saturated | Reduce concurrency, optimize queries, benchmark saturation knee |
| High DB sessions, low active queries | Oversized pools or accumulated idle sessions | Fleet-wide pool total, idle timeout, autoscaling |
| Connection timeouts during deploy | Connection storm or insufficient max connection budget | Startup rate, rolling deployment, retry/backoff, max replicas |
| p99 rises when increasing max pool | Oversubscription, lock/I/O contention | Active queries, waits, CPU, I/O queue, and DOP |
| A few requests hold connections very long | Long transactions, streaming, or external service calls | Trace checkout/checkin, transaction boundaries |
| Low DB active yet pool stays full | Connection leaks or app holds connections outside queries | Leak detection, checkout stack traces, idle in transaction |
| Replicas serve stale data | Apply lag or misconfigured replica pool/routing | Replication queue, active sessions, and read routing |
| Connection errors after idle periods | Firewall/NAT/proxy timeout or server reset | Keepalive, validation, max lifetime, and connection errors |

To separate root causes, synchronize timestamps across application metrics, pool metrics, and database metrics. Looking only at total connections on one side makes it hard to identify where requests are waiting.

## 17. Benchmarking and pool size selection workflow

1. **Map all connections.** List services, max replicas, pool per instance, worker jobs, proxies, monitoring, and DBA access.
2. **Measure the workload.** Collect transaction rate, query rate, connection hold time, query service time, and burst distribution.
3. **Identify resource limits.** Measure CPU, memory, I/O, locks, workers, and DBMS connection budget.
4. **Find the saturation knee.** Step up active concurrency and record throughput, p95/p99, CPU, I/O, and waits.
5. **Select target concurrency.** Pick the zone with good throughput and acceptable latency, leaving headroom for background load.
6. **Calculate system-wide pools.** Allocate budget across all services factoring in max replicas, rolling deploys, and background jobs.
7. **Set queues and timeouts.** Bound pending requests, acquire timeouts, query timeouts, and transaction timeouts per SLO.
8. **Audit transaction lifetimes.** Ensure connections are held only while DB access is needed; detect leaks and idle-in-transaction sessions.
9. **Test scaling and failover.** Test connection storms, reconnects, proxy failovers, and autoscaling.
10. **Monitor post-deployment.** Compare pool wait, active sessions, throughput, p95/p99, DB resources, and timeout errors against baseline.

When benchmarking, change one factor at a time. Do not increase pool size, worker count, DOP, and batch size together and attribute the result to a single change.

## 18. Example of choosing configuration from measurements

Suppose an OLTP workload benchmark shows:

- The database reaches near-peak throughput around 28 to 36 active transactions.
- Above 40 active transactions, throughput barely increases while p99 latency climbs rapidly.
- Reporting jobs and monitoring need up to 8 dedicated connections.
- Operations wants to reserve 4 connections as headroom.
- The application can scale up to 6 replicas.

The budget for the OLTP service can be set at 28 concurrent connections to begin testing, then re-measured alongside background workloads. Divided evenly across 6 replicas:

\[
PoolMax_{instance}=\left\lfloor\frac{28}{6}\right\rfloor=4
\]

The maximum total is 24 connections, slightly below the 28 budget to preserve headroom. The remainder can be allocated intentionally or left unused; there is no need to fill every slot.

If each transaction holds a connection for an average of 25 ms and the workload reaches 240 transactions/s:

\[
C_{avg}\approx240\times0.025=6
\]

Average concurrency is only around 6, though bursts can be higher. A max pool of 24 is a ceiling permitting bursts and distribution across replicas, not a requirement to keep 24 connections continuously active. Inspect acquire wait and DB active concurrency during peaks to confirm.

If the service scales to 10 replicas, a max pool of 4 per instance can create 40 connections. In that case, you must lower the per-instance pool, cap total connections via a proxy, or adjust the budget with validation. Never let autoscaling multiply total connections past database limits.

## 19. Common mistakes

- **Setting pool max equal to the database's `max_connections`.** Other workloads and operational connections also need the database.
- **Assuming more connections always increase throughput.** The database can saturate on CPU, I/O, locks, or workers.
- **Using CPU count as the sole formula.** Queries vary in CPU, I/O, and lock behavior; DOP also changes concurrency.
- **Sizing the pool for a single instance.** Total connections grow with replicas, workers, and rolling deployments.
- **Equating connections with active queries.** Many connections may be idle; a single query may use multiple workers.
- **Measuring only row counts or requests/second.** You must measure connection hold time, logs, CPU, I/O, and latency.
- **Raising pool size to fix pool timeouts without checking the DB.** This can push the queue into the database and worsen p99.
- **Leaving queues unbounded.** Backlogs force requests to wait too long and consume application resources.
- **Holding connections during external API calls.** Checkout duration grows while the database sits idle.
- **Ignoring connection leaks.** A large max pool merely hides the problem and feeds more sessions to the database.
- **Switching to transaction pooling without auditing session state.** Temporary tables, advisory locks, prepared statements, or session variables may not behave as expected.
- **Reconnecting simultaneously after failover.** A connection storm can immediately overload a newly recovered database.
- **Monitoring only DB connections.** You must monitor active sessions, pool pending, acquire wait, CPU, I/O, and lock waits together.

## 20. Connection pool sizing checklist

- [ ] Distinguished connections, sessions, transactions, and active queries.
- [ ] Measured connection hold time from checkout to check-in.
- [ ] Applied Little's Law using throughput and duration in matching units.
- [ ] Measured bursts, p95/p99, and peak concurrency, not just averages.
- [ ] Benchmarked to locate the database saturation knee.
- [ ] Checked CPU, I/O, memory, locks, workers, and query plans at each concurrency step.
- [ ] Calculated total pool size across all services, replicas, jobs, and operational tools.
- [ ] Accounted for maximum replicas, rolling deployments, and connection storms.
- [ ] Configured max size, acquire timeout, queue limit, idle timeout, and max lifetime.
- [ ] Kept transactions short and ensured connections are returned on all error paths.
- [ ] Checked for idle-in-transaction sessions and connection leaks.
- [ ] Selected session/transaction/statement pooling matching session semantics.
- [ ] Verified pooling limits and mechanisms of the DBMS in use.
- [ ] Monitored pool active/idle/pending, acquire wait, and timeouts.
- [ ] Monitored database active sessions, CPU, I/O, locks, workers, and replication.
- [ ] Tested autoscaling, failover, reconnects, and retries with backoff.
- [ ] Confirmed overall workload throughput and p95/p99 meet SLOs after deployment.

Connection pool sizing is a problem of allocating concurrency according to database capacity, not opening as many connections as possible. Little's Law estimates average concurrency from throughput and connection hold time; benchmarking locates the point where the database begins to saturate; fleet-wide budgeting ensures total pool size does not overshoot limits across services and replicas. Combining bounded queues, proper timeouts, short transactions, and dual-sided application/database monitoring lets the system absorb bursts while keeping throughput and latency stable.
