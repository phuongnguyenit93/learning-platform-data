# Forecasting Storage Capacity, Data Growth, and Connection Limits

Database storage usage and connection counts typically grow steadily alongside users, transactions, business history, and integrated services. By looking only at remaining free space or current session counts, operations teams may discover too late that a volume is about to fill up, transaction logs cannot be reused, connection pools are queueing, or the DBMS has hit its session/worker limits. At that point, emergency resource scaling can be costly, disruptive, and still fail to resolve the true bottleneck.

Forecasting storage capacity and connection limits must be based on measured trends, data growth models, retention policies, workloads, and DBMS capacity. Storage calculations must account for data, indexes, transaction logs, temporary space, backups, and maintenance headroom. Connection calculations must account for concurrent requests and connection hold times, aggregate pools across all application instances, and the resources consumed by each session.

In the **Performance Operations** chapter, this lesson presents how to forecast storage capacity, data growth, and connection limits. The material aligns with the **DATABASE_PERFORMANCE** module's goal: developing a methodology to optimize database performance based on load measurement, execution plans, statistics, and data access mechanics. We will build a baseline, estimate data/index/log growth rates, calculate time-to-exhaustion, determine headroom and retention, and establish connection budgets across the application, pool, proxy, and DBMS. Decisions are validated against growth scenarios and peak loads.

A useful capacity plan must answer: which component is growing fastest, how long until thresholds are reached, how much headroom is needed for peaks and maintenance, how many connections the DBMS can safely serve, and when to scale or reshape the workload.

## Learning Objectives

After this lesson, you will be able to:

- Distinguish logical data size, allocated size, used space, and expandable free capacity.
- Estimate growth for data, indexes, transaction logs, temporary space, and backups.
- Calculate growth rates, time-to-exhaustion, and capacity requirements across multiple scenarios.
- Evaluate the impact of retention, archiving, partitioning, and replication on storage capacity.
- Determine headroom for peak load, maintenance, backups, recovery, and unexpected growth.
- Distinguish connections, sessions, active requests, idle connections, and workers.
- Estimate connection demand from arrival rate and connection hold time.
- Calculate total pool budgets when applications run across multiple replicas/services.
- Understand connection/session/worker/memory limits across PostgreSQL, MySQL, SQL Server, and Oracle.
- Choose pools, proxies, queues, and admission control to keep concurrency within capacity.
- Monitor trends, alert on time-to-exhaustion, and validate capacity plans.

## 1. What Does Database Capacity Consist Of?

### 1.1. Logical Size vs. Physical Size

Distinguish the following concepts:

- **Logical data size:** the amount of business data as measured by the DBMS or application, such as row count and payload size.
- **Allocated size:** the size of files/tablespaces/volumes allocated by the DBMS.
- **Used space:** the portion currently occupied by pages, segments, extents, or files.
- **Free space inside files:** reusable free space within already allocated files.
- **Filesystem/cloud volume free space:** remaining free space on the underlying volume.
- **Maximum provisioned capacity:** the upper limit that the storage service or platform allows scaling up to.

These figures are not synonymous. Database files may have 2 TB allocated while holding only 1.4 TB of used data; the filesystem may still have 500 GB free. Conversely, a DBMS may have internal free space while the underlying volume is nearly full and files cannot extend further.

### 1.2. Components to Include in Forecasts

A capacity plan should calculate separately:

| Component | Contents |
|---|---|
| Data tables | Business data, row versions, and page overhead |
| Indexes | B-tree, secondary, unique, partial, or expression indexes |
| Transaction log | WAL, redo log, or binary/transaction log depending on DBMS |
| Temporary space | Sorts, hash spills, temp tables, workfiles, and temporary tablespaces |
| System/catalog | Metadata, system tables, and internal structures |
| Backup | Full, incremental, differential, archive, and staging |
| Replication | Log retention, replica backlogs, and data copies |
| Maintenance headroom | Index rebuilds, vacuuming, compaction, reorganization, and migrations |
| Operational reserve | File growth, bursts, recovery, and prolonged incidents |

Do not simply sum every component if they reside on different volumes. Plan capacity per filesystem, volume, tablespace, or storage tier because bottlenecks can arise on an individual volume.

### 1.3. Capacity Is Not Performance

Ample free space on a volume does not prove I/O is fast enough. Conversely, high IOPS and throughput will not save the system if the log or temp volume runs out of space.

Track separately:
- Capacity and growth rate.
- IOPS, throughput, latency, and queue depth.
- Data/log/temp allocation.
- Utilization ratio and autoextend capability.
- Quota limits and provisioned caps.

Capacity planning answers "when do we run out of space"; performance monitoring answers "is the read/write path keeping up with load." Both must work together, but neither replaces the other.

## 2. Measuring Data Growth Rates

### 2.1. Start from Actual Measurements

Collect daily or weekly history:
- New, updated, and deleted row counts.
- Table and index sizes.
- File/tablespace usage.
- Log bytes generated.
- Peak temporary space.
- Backup size and backup retention period.
- Replica lag and log retention.
- Partition count and size per partition.

Measure across multiple business cycles to capture peak days, month-end, seasonality, and large batches. An ordinary day may not represent period close or promotional campaigns.

### 2.2. Estimating from Row Counts and Average Row Size

A simple model for an append-heavy table:

~~~text
Data growth per period
  = New rows per period × Average stored bytes per row
~~~

Average size must reflect actual physical storage, including row/page overhead, alignment, compression, and variable-length columns where applicable. Do not take average JSON payload length from an API and treat it as physical row size.

Illustrative example: a table adds 2 million rows/day with an average stored size of 700 bytes/row:

~~~text
2,000,000 × 700 bytes = 1.4 GB/day (approximately)
~~~

This is only the data table estimate. Indexes, logs, free space, compression, and overhead can make actual capacity requirements substantially different.

### 2.3. Estimating from Observed Trends

If historical data over time is available, you can compute the average growth rate:

~~~text
Average growth rate
  = (Current size - Previous size) / Elapsed time
~~~

For seasonal data, calculate separate rates by day of week, month, campaign season, or business segment. Use moving averages or percentiles of growth rates instead of a single long-term average.

If growth is accelerating over time, a linear model will underestimate demand. Compare:
- Linear growth: roughly constant bytes/day.
- Percentage growth: data grows proportionally to current scale.
- Step change: sudden jumps after tenant onboarding, imports, or retention changes.
- Seasonal growth: growth tied to business cycles.

Do not extrapolate a few days of data into a multi-year forecast when business patterns can shift.

### 2.4. Forecasting by Table and Partition

Total database growth can obscure which specific table is growing rapidly. Break down by:
- Hot transactional tables.
- History/audit tables.
- Business log tables.
- Staging/ETL tables.
- Relatively static reference tables.
- Partitions by day/month/tenant.

This enables distinct retention policies and more accurate forecasts. An audit table can outgrow the core business table even if it receives few read queries.

### 2.5. Distinguishing Updates from Physical Growth

An UPDATE does not necessarily overwrite old bytes in place. Depending on the DBMS and storage engine, updates can create new row versions, page splits, dead tuples, or log records. Deletes may also not immediately return file space to the filesystem.

Therefore, flat row counts do not guarantee flat storage usage. Also track:
- Logical row count.
- Table/index allocated pages.
- Bloat or fragmentation indicators per DBMS.
- Dead row versions and vacuum/purge progress.
- Log bytes generated.
- Reusable space inside files vs. space returned to the OS.

## 3. Forecasting Index, Log, and Temporary Space

### 3.1. Index Growth

Each index stores keys, row locators/primary keys, and page structures. Index growth depends on:
- Number of inserted rows.
- Number of indexes on the table.
- Key width and included columns.
- Key uniqueness and distribution.
- Page fill factor, splits, and fragmentation.
- Compression and DBMS implementation.

A schema change adding an index can substantially increase storage and write amplification. When forecasting, measure size per key index rather than applying one fixed ratio across all tables.

### 3.2. Transaction Log Growth

Log volume depends on write operations, types of modified data, index maintenance, transaction size, replication, backup/archiving, and recovery mechanisms.

Monitor:
- Log bytes/s and bytes/day.
- Log file allocated/used space.
- Log backup or archive rate.
- Long-running transactions.
- Replication slots/replica lag or log shipping backlogs.
- Checkpoints and log truncation/reuse.
- Peak log usage during bulk loads, index rebuilds, and migrations.

A database with low data growth can still generate massive logs if batch updates/deletes or frequent index rebuilds occur.

### 3.3. Log Retention and Non-Reusable Logs

Transaction logs may fail to truncate/reuse when:
- Backups/archives are incomplete.
- A replica or consumer has not received the logs.
- A replication slot pins WAL.
- A long-running transaction remains open.
- Recovery/checkpoints have not advanced far enough.
- A log shipping or CDC consumer falls behind.

Exact mechanisms vary by DBMS. When logs grow abnormally, find why logs are being retained rather than merely expanding the file. Increasing space buys time to respond, but does not remove the retention root cause.

### 3.4. Temporary Space

Sorts, hash joins, hash aggregations, materialization, and temporary tables can use temp space. Peak temp usage depends on query plans, memory grants, concurrency, and data sizes.

Measure:
- Peak temp bytes by workload.
- Spill counts/bytes.
- Temp tablespace or tempdb growth.
- Concurrent heavy queries.
- Temporary space used during batches, index builds, and maintenance.

Do not forecast temp space solely from data size. A query can produce intermediate results far larger than its final output.

### 3.5. Backups and Copies

Backup capacity depends on retention, compression, incremental chains, differential change rates, full backup cadence, and archive retention duration. Never assume backups are always a fixed percentage of database size.

Account for:
- Full backup size and frequency.
- Incremental/differential change rates.
- WAL/redo/archive log retention.
- Backup staging and restore workspace.
- Replica storage and snapshot retention.
- Retention window required by recovery objectives.

Backups stored on the same volume as data can contend for I/O and capacity. Separating storage reduces contention if the underlying backend is genuinely independent.

## 4. Retention, Archiving, and Data Lifecycle

### 4.1. Retention Is an Input to the Capacity Plan

Retention defines which data must remain in the active database. For example:
- Current transactions kept online for 24 months.
- Audit records kept online for 12 months, then moved to archive.
- Session/temporary business state kept for only 30 days.
- Aggregated reporting data kept longer than granular detail data.

These are policy examples, not defaults. Retention must follow business, legal, audit, security, and organizational recovery requirements.

### 4.2. Forecasting with Fixed Retention

If daily new data is roughly steady and kept online for R days, active data volume approaches:

~~~text
Online rows ≈ Daily new rows × Retention days
~~~

If growth varies seasonally, use cyclical history and peak forecasts. Retention only caps data size if archive/purge jobs actually complete and are not blocked by transactions, replication, or backup requirements.

### 4.3. Partitioning Clarifies Lifecycle Management

Partitioning by time or key can help:
- Measure capacity per period.
- Archive/detach/drop old data.
- Rebuild or maintain individual partitions.
- Reduce scan scope when queries include matching predicates.

Partitioning does not shrink storage on its own. Without a detach/drop/archive process, total data keeps growing. Verify global indexes, foreign keys, constraints, and partition-drop semantics per DBMS.

### 4.4. Archiving and Querying Historical Data

Moving data to an archive reduces the primary database footprint but introduces new requirements:
- Archive storage and retention.
- Mechanisms to look up historical data.
- Ability to restore back online.
- Consistency between online and archive stores.
- Network and query costs.
- Encryption, access control, and deletion policies.

Do not archive data solely to save space if applications still need instant lookups under the same SLA as online data.

### 4.5. Deleting Data Does Not Automatically Return Space to the OS

DELETE typically marks rows or creates new versions depending on the engine; files may stay the same size and reuse internal space. VACUUM, purge, shrink, compaction, or rebuild operations have different semantics and can cause I/O or locking.

Distinguish between:
- Reducing logical row count.
- Increasing free space inside database files.
- Reducing allocated file size.
- Returning bytes to the filesystem/cloud volume.

Choose the operation based on your goal and measure its impact on the workload.

## 5. Calculating Time-to-Exhaustion and Headroom

### 5.1. Growth Rate and Time to Threshold

With a roughly steady growth rate:

~~~text
Time to threshold
  = (Usable capacity - Current usage) / Growth rate
~~~

Illustrative example: a volume has 2 TB capacity, currently uses 1.4 TB, and grows on average 20 GB/day. If all 600 GB remaining were usable, theoretical time to full is 30 days. In reality, you must subtract headroom, maintenance space, and autoextend limits.

### 5.2. Use Usable Capacity Instead of Total Capacity

Do not treat the entire volume capacity as the database budget. Subtract:
- Mandatory free space for the OS and other services.
- Headroom for datafile growth.
- Temp and log peaks.
- Index rebuild or migration workspace.
- Backup staging if sharing the volume.
- Reserve for incidents or bursts.

Example:

~~~text
Usable DB capacity
  = Provisioned capacity
  - Operational reserve
  - Maintenance reserve
  - Other workloads
~~~

If data, log, and temp sit on separate volumes, calculate separately for each volume. A full log volume can halt write workloads even when the data volume has plenty of free space.

### 5.3. Workload-Based Headroom

Headroom must cover:
- Peak insert/update rates.
- Checkpoints and log bursts.
- Bulk loads/ETL.
- Index rebuilds or online maintenance.
- Backups/restores.
- Replica lag or log retention.
- Unexpected growth and incident response time.

There is no single headroom percentage right for every DBMS. Base it on historical peaks, storage expansion lead time, procurement timelines, and SLAs.

### 5.4. Three Forecasting Scenarios

Prepare at least three scenarios:

| Scenario | Assumptions | Purpose |
|---|---|---|
| Base | Growth near observed average | Routine operational budgeting |
| High | Growth near peak or high percentiles | Preparing for seasonality and campaigns |
| Stress | Large tenant onboarding, imports, retention changes, or lagging replicas | Testing resilience to abnormal events |

Document each scenario's assumptions and forecast horizon. If the business plan expects to double customer count, factor that into the model rather than purely extrapolating history.

### 5.5. When to Take Action?

Set thresholds based on lead time:
- Time to order/expand storage.
- Time to execute migrations.
- Testing and approval time.
- Autoextend capabilities and quotas.
- Time to resolve log retention or archive backlogs.

Alerts should trigger before time-to-exhaustion falls below total lead time plus a safety margin. An alert at 95% capacity may be too late if expansion takes multiple days.

## 6. Data Growth Forecast Example

Suppose a system has:
- 4 million new orders per day.
- Measured average stored size of the `orders` table: 600 bytes/row.
- Current indexes equal about 45% of table size in the measured environment.
- Average log growth of 18 GB/day.
- Online retention of 730 days.

Daily data table estimate:

~~~text
4,000,000 × 600 bytes = 2.4 GB/day (approximately)
~~~

Theoretical table size after 730 days, assuming constant rate:

~~~text
2.4 GB/day × 730 days = 1,752 GB
~~~

Index estimate using the observed 45% ratio:

~~~text
1,752 GB × 45% = 788.4 GB
~~~

This is only a baseline model. Add related tables, row versions/bloat, index changes, log retention, temp peaks, backups, and headroom. The 45% index ratio comes from a specific environment's measurements, not a universal rule.

If order growth increases 20% annually or exhibits seasonality, model in phases. If archive/purge jobs miss their schedule, the online footprint can exceed projections despite having a retention policy.

## 7. What Are Connections, Sessions, and Concurrency?

### 7.1. Distinguishing the Concepts

- **Connection:** the client-server communication channel, typically over TCP or another transport mechanism.
- **Session:** the DBMS-side working context holding state such as transactions, settings, temporary objects, or security context.
- **Request/query:** an operation sent over a connection.
- **Active session:** a session currently executing or waiting on a resource.
- **Idle session:** a connected session not currently running a request.
- **Worker/thread/process:** the internal execution unit used by the DBMS to process a session or query.

One connection does not necessarily correspond to a worker continuously burning CPU. However, a session can hold memory, state, locks, transaction snapshots, and other resources even while idle or waiting.

### 7.2. Active, Idle, and Idle-in-Transaction

Distinguish:
- Idle: connection is ready with no active request.
- Active: query is executing or waiting.
- Idle in transaction: a transaction is open, but the session is not currently sending the next statement.

Idle-in-transaction sessions can hold locks, snapshots, or block version cleanup depending on the DBMS and isolation level. Purely idle sessions typically consume fewer resources, though thousands of idle sessions still impose overhead.

### 7.3. User Count Does Not Equal Required Connections

A system with 20,000 users does not necessarily need 20,000 DB connections. Users are not all active simultaneously; application servers multiplex requests through pools. Conversely, an internal service with a few hundred clients can open too many connections if every worker thread opens its own dedicated connection.

Base estimates on arrival rate, connection hold time, concurrency, and SLAs rather than total user accounts.

## 8. Estimating Connection Demand

### 8.1. Little's Law

In steady state, Little's Law gives the relationship:

~~~text
Average concurrent work
  = Arrival rate × Average time in system
~~~

For DB connections, use this as an initial estimate:

~~~text
Average busy connections
  ≈ Requests per second × Average connection hold time (seconds)
~~~

For example, an application sends 800 DB requests/second, each holding a connection for 25 ms on average:

~~~text
800 × 0.025 = 20 busy connections (average)
~~~

The number 20 is average demand under those assumptions. It is not the maximum pool size. Peak arrival rates, tail durations, transaction concurrency, bursts, and headroom may require more; conversely, query pipelining or batching can alter requests per connection.

### 8.2. Connection Hold Time Matters More Than Single Query Execution

A connection can be held from the moment it is checked out of the pool until it is returned. That interval may include:
- Executing multiple SQL statements.
- Reading the entire result set.
- Application-side data mapping.
- Waiting on locks or the network.
- Processing business logic inside a transaction.
- Calling external services while the transaction remains open.

If a DB query takes only 5 ms but the application holds the connection for 200 ms to process results or make an HTTP call, pool demand is far higher than DB execution time alone suggests. Shortening connection hold time can reduce required connections without raising DB limits.

### 8.3. Peaks and Percentiles

Use averages to estimate baseline load; use peaks/percentiles to design capacity. Measure:
- Concurrent active connections over time.
- Connection acquisition wait p95/p99.
- Per-second request arrival rate.
- Connection hold time distribution.
- Transaction duration.
- Bursts and retry counts.

Do not size the permanent pool to an anomalous one-second spike if bursts can be absorbed by a queue. Yet do not ignore recurring peak-hour demand either.

### 8.4. From Request Rate to Connection Demand

If one API request performs multiple DB round trips while holding the same connection, connection demand depends on hold duration, not statement count alone. If each request opens multiple parallel connections, multiply by connections per API request.

Map the flow:
- API request rate.
- DB operations/request.
- Connections/request.
- Connection hold duration.
- Read-only vs. transactional ratio.
- Pool queue and DB session count.

## 9. System-Wide Connection Budgeting

### 9.1. Summing Across All Application Replicas

A common mistake is configuring `max=50` on each instance pool while forgetting the application runs 20 replicas. Total potential connections can reach 1,000, not counting background jobs, admin tools, ETL, monitoring, and other replicas.

Budget formula:

~~~text
Potential application connections
  = Sum(max pool size of every application instance)
~~~

Example:
- 12 API replicas × pool max 30 = 360.
- 4 worker replicas × pool max 20 = 80.
- 2 reporting services × pool max 15 = 30.
- Total pool potential = 470 connections.

The DBMS also needs slots for admin, monitoring, migrations, replication, and other services. Never set total pool potential equal to the DBMS's maximum connections.

### 9.2. Reserving Capacity

The DB connection budget should allocate groups for:
- API/OLTP pools.
- Background workers.
- Reporting/analytics.
- ETL/maintenance.
- Replication/CDC and internal services.
- Monitoring.
- Admin/break-glass access.
- Reserve for failover or traffic surges.

A reserved admin connection can be vital when application pools consume nearly the entire limit. Reservation mechanisms vary by DBMS; some systems support reserved slots or privileged roles.

### 9.3. Pool Max and Pool Min

- **Maximum pool size:** upper bound on connections a pool can create.
- **Minimum idle/size:** connections kept warm or maintained at minimum depending on the pool.
- **Acquisition timeout:** max wait time to borrow a connection.
- **Idle timeout:** duration before closing an idle connection.
- **Max lifetime:** maximum age before the pool recycles a connection.
- **Leak detection:** detecting connections not returned to the pool.

An overly large pool min multiplied across many replicas can spawn hundreds of idle sessions right after deployment. An overly large pool max can overwhelm the DBMS when all instances scale up or surge together.

### 9.4. Tying Pool Size to DB Capacity

Pool size should not be chosen mechanically from web thread count or CPU count. Benchmark the DBMS at several active connection levels to find the zone of stable throughput and acceptable tail latency.

If increasing active connections yields no additional throughput while latency and queueing climb, the DBMS has reached saturation. At that point, reducing concurrency or queueing at the application tier can outperform enlarging the pool.

## 10. Connection and Session Limits in DBMSs

### 10.1. Distinct Limits

A DBMS can have multiple independent limits:
- Maximum client connections.
- Maximum sessions.
- Worker/thread/process capacity.
- Memory per connection/session.
- File descriptors/sockets.
- Query execution workers.
- Lock table or internal metadata capacity.
- Licensing or service tier limits.
- Connection limits at proxies/load balancers.

Hitting any limit can manifest as connection rejections, session waits, worker starvation, memory pressure, or rising latency. Raising `max_connections` does not necessarily increase processing capacity.

### 10.2. PostgreSQL

PostgreSQL uses a backend process per standard connection. Each backend carries memory and resource overhead; `work_mem` can be allocated by multiple operators across multiple queries and workers.

Relevant parameters:
- **max_connections:** standard connection limit.
- **superuser_reserved_connections** or version-appropriate reserved connection settings.
- **work_mem:** memory per sort/hash operation, potentially multiplied per operator/worker/session.
- **max_worker_processes, max_parallel_workers** and parallel worker limits.
- **shared_buffers:** shared buffer cache area.

Example viewing sessions:

~~~sql
SELECT state, count(*)
FROM pg_stat_activity
GROUP BY state
ORDER BY count(*) DESC;
~~~

And viewing total connections:

~~~sql
SELECT count(*) AS total_connections
FROM pg_stat_activity;
~~~

Increasing `max_connections` increases required resource headroom and is not the default cure for pool waits. For many applications, PgBouncer or an equivalent pooler can reduce backend connection counts. Transaction pooling has limitations with session state, temporary tables, prepared statements, and session-level settings; verify compatibility before enabling.

### 10.3. MySQL/InnoDB

MySQL enforces `max_connections`; effective connection capacity is also shaped by the thread model, memory buffers, thread cache/pool, and OS resources.

Items to monitor:
- `Threads_connected` and `Threads_running`.
- Connection errors/aborted connections.
- Thread cache usage.
- Per-session buffers and memory.
- `max_connections`.
- Thread pool if supported by edition/plugin and configured.

Example:

~~~sql
SHOW GLOBAL STATUS LIKE 'Threads_connected';
SHOW GLOBAL STATUS LIKE 'Threads_running';
SHOW VARIABLES LIKE 'max_connections';
~~~

Raising `max_connections` can increase memory pressure since certain buffers are allocated per session or operation. A thread pool can cap active threads without eliminating all sessions; check exact behavior by version and distribution.

### 10.4. SQL Server

SQL Server manages connections, sessions, and worker threads via distinct mechanisms. Do not equate max worker threads with maximum connection count. Parallel requests can consume multiple workers; worker exhaustion can occur even when connection count stays well below what the application expects.

Monitor:
- Sessions and requests.
- Worker threads and runnable tasks.
- Thread pool waits such as `THREADPOOL` where applicable.
- Client-side connection pools.
- Resource Governor and workload groups if used.

Example checking active sessions/requests:

~~~sql
SELECT
    COUNT(*) AS session_count
FROM sys.dm_exec_sessions
WHERE is_user_process = 1;

SELECT
    COUNT(*) AS request_count
FROM sys.dm_exec_requests;
~~~

DMVs require appropriate permissions. Worker and connection limits must be evaluated alongside DOP, CPU, and workload characteristics.

### 10.5. Oracle

Oracle distinguishes sessions, processes, and dedicated/shared server architectures. Parameters such as `SESSIONS`, `PROCESSES`, and service/resource limits play distinct roles. One session does not always map one-to-one to a dedicated server process when shared server mode is used.

Monitor:
- Session counts and status.
- Process counts.
- Service-level limits.
- Resource Manager consumer groups.
- Dedicated/shared server usage.
- Application-tier connection pools.

Example viewing sessions by status:

~~~sql
SELECT status, COUNT(*)
FROM v$session
GROUP BY status;
~~~

Permissions for dynamic performance views depend on configuration. When raising session/process limits, account for memory, process overhead, and OS limits.

### 10.6. Verify Against Your Exact Version and Service Tier

Limits and metrics vary by DBMS version, edition, cloud service tier, and configuration. Consult documentation for your exact version and measure on a real instance. Do not copy a `max_connections` value from another environment and assume it is safe capacity.

## 11. Connection Pools, Proxies, and Admission Control

### 11.1. Pooling Reuses Connections and Bounds Concurrency

A connection pool:
- Avoids repeated TCP/TLS/authentication handshakes.
- Caps the number of backend sessions.
- Loans connections to requests only as long as needed.
- Creates an application-tier queue when the pool is exhausted.

A pool queue acts as a protective buffer when configured properly. Acquisition timeout and queue limits must match SLAs; unbounded queues can hold too many waiting requests and trigger memory/thread exhaustion in the application.

### 11.2. Intermediary Proxies/Poolers

A proxy can multiplex many client connections onto fewer DB backend connections while aiding routing, failover, and connection management. However, a proxy adds a network hop, a queue, and another component requiring capacity planning.

When using a proxy, measure separately:
- Client-to-proxy connections.
- Proxy-to-DB backend connections.
- Queue waits at the proxy.
- Backend pool utilization.
- Failover/reconnect behavior.
- Session affinity and transaction semantics.

### 11.3. Session Pooling vs. Transaction Pooling

Session pooling assigns a backend connection to a client session for its duration. Transaction pooling returns the backend connection to the pool after each transaction, increasing multiplexing efficiency.

Transaction pooling is safe only when the application does not rely on session state persisting across transactions. Check:
- Temporary tables.
- Session variables/settings.
- Prepared statements.
- Advisory locks.
- Cursors.
- Temporary objects.
- Session-level role/schema changes.

Never enable transaction pooling without verifying driver/ORM and DBMS behavior.

### 11.4. Admission Control and Queues

Once the DBMS reaches optimal concurrency, the application layer can cap concurrent in-flight requests. Excess requests enter a bounded queue, receive HTTP 429/503, or are handled asynchronously depending on semantics.

Admission control needs:
- Queue size and max wait.
- Timeouts.
- Workload-based priorities.
- Limits for heavy/reporting queries.
- Circuit breakers and load shedding.
- Metrics for rejected/queued requests.

The goal is to keep the system inside the capacity region offering steady throughput and compliant p95/p99 latency.

## 12. Connection Storms, Retries, and Failover

### 12.1. Connection Storms

After a deployment, restart, or failover, many application replicas may create pool connections simultaneously. The DBMS receives a burst of authentication/handshakes and session initialization right when it needs to recover, spiking CPU/network load.

Mitigate risk with:
- Staggered startups.
- Bounded pool warm-up.
- Connection creation rate limits.
- Reconnect jitter.
- Staggered pool max lifetimes so connections do not recycle all at once.
- Backoff when the DBMS rejects connections.

### 12.2. Retry Storms

When requests time out, immediate client retries amplify connection and query demand while the DBMS is already overloaded. Retries must use exponential backoff, jitter, retry budgets, and idempotency for writes.

Do not retry every error blindly. Connection refused, serialization failures, deadlocks, timeouts, and business constraint violations require different retry policies.

### 12.3. Failover and Standby Capacity

When a primary fails over to another node, the new node absorbs the full workload. If you size only for normal load without headroom, failover can immediately overload the new primary.

Capacity planning must consider:
- Simultaneous reconnecting connections.
- Pool warm-up.
- Replica promotion and recovery.
- Cold cache start.
- Replication lag.
- Log replay.
- Storage/network capacity of the standby node.

### 12.4. Connection Recovery Time

After failover, stale connections fail and pools must re-establish them. Monitor:
- Connection validation failures.
- Reconnect rate.
- Authentication latency.
- Pool acquisition wait.
- Request retries and error rates.
- Time until throughput stabilizes.

## 13. Monitoring Storage Capacity and Connection Capacity

### 13.1. Capacity Dashboards

Track by database, tablespace, volume, and component:
- Used/allocated/free bytes.
- Daily/weekly data/index growth.
- Log used/allocated and log generation rate.
- Temp peaks and spills.
- Backup/archive sizes.
- Replica storage and lag.
- Autoextend status and quotas.
- Forecasted time-to-threshold.

Trend lines should show both current trajectory and base/high/stress projections.

### 13.2. Connection Dashboards

Track:
- Total, active, idle, and idle-in-transaction sessions.
- Connection pool active/idle/pending.
- Pool acquisition wait p50/p95/p99.
- DB session limits and worker usage.
- Connection creation/reconnect rates.
- Connection errors/timeouts.
- Transaction duration and long-running sessions.
- Queue depth/admission control rejections.

Total connection count alone is insufficient. You need to see which sessions are doing work, which are waiting on resources, and which pool is holding connections too long.

### 13.3. Predictive Alerting

Alerts should consider:
- Current utilization percentage.
- Rate of growth.
- Time-to-exhaustion.
- Expansion lead time.
- Remaining headroom after subtracting maintenance reserve.

For example, a volume at 75% usage growing 3% per day can be far more urgent than a volume at 90% that has not grown for months. Similarly, 60% connection utilization is concerning if active connections are climbing rapidly and pool wait p99 is rising.

### 13.4. Distinguishing Capacity Limits from Performance Bottlenecks

- Out of space: files/volumes cannot grow or accept writes.
- Storage saturation: space remains, but I/O latency/queues are high.
- Connection limit: DBMS rejects new connections.
- Pool saturation: application waits for connections even if the DBMS still has session capacity.
- Worker exhaustion: sessions/requests wait for workers.
- Memory pressure: rising sessions/queries exhaust available RAM.

Each condition requires a different response. Raising `max_connections` will not fix a full disk; expanding disk size will not fix worker starvation.

## 14. Capacity Planning Process

### Step 1: Define Scope and SLAs

Document databases, instances, volumes, workload classes, retention, peak periods, RPO/RTO, and the forecast horizon.

### Step 2: Collect Historical Data

Capture at least one representative business cycle if possible. Record data/index/log/temp/backup growth, connection concurrency, pool waits, and DB resource usage.

### Step 3: Break Down Components

Separate data by table/partition, indexes by object, logs by generation/retention, temp by workload, and backups by policy. Separate volumes to see which component hits a limit first.

### Step 4: Build Scenarios

Compute base/high/stress models. Document assumptions on users, transaction rates, row sizes, index growth, retention, replica lag, and backup frequency.

### Step 5: Calculate Time-to-Exhaustion

Use usable capacity after subtracting headroom/reserves. Compute per volume and per independently bounded component.

### Step 6: Calculate the Connection Budget

Estimate active connection demand from arrival rate × hold time. Sum max pools across all replicas/services, then subtract reserved capacity and non-pool workloads.

### Step 7: Benchmark and Test Limits

Load test across multiple active connection levels, query mixes, and data sizes. Locate where throughput plateaus, latency spikes, or workers/memory/I/O saturate.

### Step 8: Define Actions and Lead Times

Possible actions include:
- Expanding volumes/tiers.
- Adjusting retention/archiving.
- Optimizing indexes/logs/temp usage.
- Reducing connection hold times.
- Tuning pools or proxies.
- Capping concurrency.
- Isolating reporting workloads.
- Scaling up DB instances or preparing scale-out.

### Step 9: Assign Owners and Review Cadence

A capacity plan needs an owner, update date, metric sources, assumptions, and action triggers. Review after business, schema, retention, DBMS version, or traffic pattern changes.

## 15. Example: Combined Storage and Connection Forecast

An application runs 10 API replicas, each with pool max 40. There are also 3 worker replicas with pool max 15, and a reporting service with pool max 20.

Potential pool connections:

~~~text
API:       10 × 40 = 400
Workers:    3 × 15 =  45
Reporting:  1 × 20 =  20
Total:                465
~~~

The DBMS allows 600 client connections. If 40 are reserved for admin/monitoring/replication and 60 as operational reserve, the maximum simple-math budget for application pools is 500. A pool potential of 465 sits below that cap, yet benchmarking is still required because 465 concurrent active sessions could exceed actual CPU/memory/worker capacity.

Workload measurements show 900 DB requests/s with an average connection hold time of 30 ms:

~~~text
Average busy connections
  ≈ 900 × 0.030 = 27
~~~

An average of 27 does not justify a pool max of 465. Inspect peak arrivals, p99 hold time, bursts, transaction duration, and parallel requests per API call. A much smaller pool may sustain throughput while admission control protects the DBMS.

For storage, suppose data/indexes grow by 28 GB/day, log generation is 12 GB/day, and online retention is 365 days. Estimated data footprint:

~~~text
28 GB/day × 365 days = 10,220 GB
~~~

Log generation does not necessarily need all 12 GB/day × 365 days kept on the online volume; retention depends on backup, replication, recovery, and archive policies. Account for log peaks and why logs might fail to be reused. Backups may sit on separate storage with a different retention window.

This example shows that data capacity and connection demand are independent calculations, yet both must rest on real workload measurements. Do not equate max pool with average active connections, and do not equate daily log generation with permanently retained log storage.

## 16. Common Mistakes

**Forecasting from current database size without measuring growth rate.** A table can grow sharply due to seasonality or tenant onboarding.

**Counting only table data.** Indexes, logs, temp space, backups, archives, and maintenance headroom each require dedicated capacity.

**Assuming retention policies automatically shrink databases.** If archive/purge jobs fail to run or logs stay pinned, storage keeps growing.

**Using total volume capacity instead of usable capacity.** Subtract reserves, quotas, maintenance space, and competing workloads.

**Extrapolating a single day into a long-term forecast.** Growth may be linear, exponential/percentage-based, seasonal, or have step changes.

**Treating one replica's pool max as total connections.** Multiply across all replicas and add background/reporting services.

**Setting pool size equal to thread count or user count.** Connection demand depends on arrival rate and hold time.

**Raising `max_connections` when pool waits spike.** Pool waits may mean the DBMS is already saturated; raising the cap can worsen contention.

**Counting sessions while ignoring workers and memory.** Session limits, worker limits, and memory capacity are distinct boundaries.

**Ignoring idle-in-transaction sessions.** These sessions can hold locks or snapshots and slow down cleanup.

**Overlooking connection storms during deploys/failovers.** Simultaneous pool reconnects can overload a recovering DBMS.

**Not reserving admin connections.** When application pools consume the full limit, operators may be locked out during an outage.

**Monitoring only percentage used.** Growth rate, queues, latency, and time-to-exhaustion tell you when to act.

## 17. Storage Capacity and Connection Limit Checklist

- [ ] Distinguished logical size, allocated size, used space, and free space?
- [ ] Measured data/index growth by table and partition?
- [ ] Tracked log generation, log retention, and reasons logs are not reused?
- [ ] Measured peak temporary space and spills?
- [ ] Accounted for backups, archives, replicas, and maintenance workspace?
- [ ] Verified whether retention, archiving, and purging actually complete?
- [ ] Calculated usable capacity after subtracting reserves and headroom?
- [ ] Built base/high/stress growth scenarios?
- [ ] Calculated time-to-exhaustion per volume?
- [ ] Determined expansion lead time and early alert thresholds?
- [ ] Distinguished connections, sessions, active requests, and workers?
- [ ] Measured arrival rate and connection hold time?
- [ ] Summed max pools across all application replicas/services?
- [ ] Reserved capacity for admin, monitoring, replication, and failover?
- [ ] Benchmarked the DBMS across multiple active connection counts?
- [ ] Checked max connections/sessions, worker, memory, and OS limits?
- [ ] Verified pool/proxy semantics and session state compatibility?
- [ ] Monitored pool waits, idle-in-transaction, reconnects, and connection storms?
- [ ] Assigned owners, review cadence, and scaling plans?

## Conclusion

Capacity forecasting must account for data, indexes, logs, temp space, backups, replication, and maintenance headroom on every volume. Use historical growth, retention, and base/high/stress scenarios to compute time-to-exhaustion; always subtract headroom and expansion lead time before setting alert thresholds. Logical size, allocated space, and I/O capability are separate metrics.

Connection forecasting must rely on arrival rates, connection hold times, concurrency, and aggregate pools across all application replicas. A DBMS connection limit is not safe processing capacity; workers, memory, CPU, and lock contention can saturate earlier. Benchmark across active connection levels, reserve slots for admin/failover, monitor pool waits and connection storms, and update the capacity plan whenever workloads, retention, or architecture change.
