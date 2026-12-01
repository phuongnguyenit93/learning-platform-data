# Cold cache after restarts, deployments, or failovers

After a database restarts, an application deploys a new version, or the system fails over to a standby host, performance can degrade noticeably for a period. Previously fast queries begin reading many pages from storage, p95/p99 latency climbs, and read I/O and queues increase, even when CPU is not yet the main bottleneck. A common cause is a cold data cache (cold cache): the data and index pages frequently used by the workload are not yet present in the newly active host's memory.

In DATABASE_PERFORMANCE, you must understand a cold cache as a state across multiple memory layers, pinpoint which layer lost its contents, build a controlled warm-up procedure, and measure recovery time. Database restarts, application deployments, and failovers do not produce the same cache state. Some caches may survive at the OS or storage layer while the new instance's buffer pool is completely empty. The execution plan cache (plan cache) can also turn cold independently of the data cache.

The goal is not to force every piece of data into RAM at all costs. The goal is to bring the critical working set back to a warm state fast enough without overloading storage, filling the cache with low-value data, or triggering a simultaneous load spike when traffic returns.

## 1. What is a cold cache?

A cache is a temporary storage region holding frequently accessed data or results to avoid re-reading or recomputing them. A cold cache is a state where the items needed by the current workload are not yet in the relevant cache, so queries must fetch them from slower storage tiers or rebuild the information.

For example, a query fetching recent orders normally reads index and data pages already in RAM. After the database switches to another host, the new host's buffer pool does not yet hold those pages. The first query must read from storage; subsequent queries can be faster once pages are loaded into cache.

A cold cache does not necessarily mean every cache is empty. Data pages may still reside in the OS page cache, storage controller cache, or device cache. Conversely, a database buffer pool can lose all its contents when the process or instance restarts. Distinguish which cache is cold before choosing a remediation.

### 1.1. Common symptoms

- Physical reads rise sharply compared to normal levels.
- Read IOPS, read throughput, and storage latency rise as traffic returns.
- Buffer cache hit ratio drops during the initial period.
- p95/p99 latency is much higher than the median.
- Queries reading popular tables or indexes start slow and gradually improve.
- Wait events related to page reads or I/O increase.
- CPU may be lower than normal if queries are waiting on storage, or higher if warm-up causes heavy scans and decompression.
- Application throughput drops even though request volume has not risen proportionally.

These symptoms alone are not enough to prove a cold cache. Slow storage, query plan changes, stale statistics, RAM shortages, checkpoints, recovery, or contention can produce similar signs. Compare against baselines and inspect multiple metrics together.

### 1.2. Cold cache vs. routine cache misses

A cache miss is a single access that does not find an item in cache. Misses are normal even when a system is steady. Cold cache is a broader state: a substantial share of the working set is not yet loaded, keeping miss rates and read costs elevated over a period.

Do not aim for a 100% hit ratio. Some queries reading new or rare data will always cause cache misses. Trying to pin every page in RAM can fill the cache with low-value data and push out the critical working set.

## 2. Cache layers to distinguish

A data read request can traverse multiple layers:

1. Application or service cache: query results, object cache, Redis, or business-level cache.
2. Database data cache: buffer pool or buffer cache holding data pages and index pages.
3. Plan cache: stores execution plans or prepared statement state.
4. Operating system page cache: caches file blocks/pages read from files if the configuration and I/O path use it.
5. Storage controller, SAN, hypervisor, or device cache: holds blocks at the infrastructure layer.

Layers have different lifecycles and scopes. Restarting an application can wipe in-process cache without wiping the database buffer pool. Restarting the database can wipe the buffer pool while the OS still retains its page cache. Failing over to another host typically loses the target instance's in-RAM cache even when data sits on shared storage.

| Cache layer | Contents | Events that make it cold | Typical recovery |
|---|---|---|---|
| Application cache | Objects, responses, or business results | App restart, cache key change, flush | Controlled API or job warm-up |
| Database data cache | Data pages and index pages | Instance restart, node failover, working set shift | Workload warm-up or engine prewarm feature |
| Plan cache | Execution plans, prepared statements, or execution metadata | Restart, plan flush, schema/compile context change | Recompile via representative workload and verify plans |
| OS page cache | Read file pages/blocks | Host reboot, memory pressure, file cache eviction | Selective reads from storage |
| Storage cache | Blocks at controller/device | Storage failover, power cycle, cache policy change | Depends on infrastructure and storage system |

## 3. Scenarios that commonly make caches cold

### 3.1. Database restart or host reboot

When a database process stops, instance-private memory regions such as the buffer pool usually lose their contents. If the host also reboots, the OS page cache can be cleared. Once the service comes back up, early queries must re-read the working set from storage.

The database may need recovery time to apply logs or restore transaction state before taking normal traffic. Recovery time and cache warm-up are two distinct phases: completing recovery does not mean the buffer cache is warm.

### 3.2. Application deployments

A rolling deployment can start fresh processes, losing application caches, connection pools, and prepared statements in old processes. If the database does not restart, the database data cache may stay warm. However, a new workload may touch different tables, columns, or query paths, shifting the working set.

A release that changes SQL, ORM mappings, query parameters, or business flows can also alter plan cache usage. Separate the effects of application cache, plan cache, and data cache when measuring.

### 3.3. Failover or host switchover

During a failover, the standby node may have synchronized data yet not hold hot pages in RAM. Shared storage or replication guarantees data availability, not shared in-memory caches. The target host must load its own working set.

If failover happens during peak hours, the first wave of queries can simultaneously push a massive surge of page reads down to storage. That easily triggers a read storm and spikes p99.

### 3.4. Working set shifts or memory pressure

Even without a restart, a large batch scan, heavy report, or new workload can evict critical pages from the buffer pool. The cache can then become relatively cold for primary transactional queries.

Increasing buffer pool size does not always solve this. If the working set exceeds usable RAM or continuous scans occur, the system can still churn the cache.

## 4. Data cache and plan cache are separate issues

The data cache holds data and index pages to cut I/O. The plan cache holds compiled execution plans or prepared state to cut compile/optimization overhead.

After a restart, both can be cold, yet their symptoms differ:

- A cold data cache typically raises physical reads and storage latency.
- A cold plan cache can raise compile/optimization CPU and lengthen query preparation time.
- A new plan may differ from the old one due to statistics, schema, parameters, engine version, or environment differences.
- A query can have a good plan yet still be slow because data pages are not warm.
- A query can have a warm data cache yet still be slow due to plan regression.

Never use a single metric to judge both. Monitor physical reads and buffer hits for the data cache; monitor compilations, plan reuse, query store, or prepared statement metrics for the plan cache.

### 4.1. Query plan changes after deployment

Schema migrations, statistics updates, or application releases can make the optimizer pick different plans. If a query previously used an index seek and switches to a table scan after deployment, warming up only makes the bad scan slightly faster temporarily; it does not fix the plan regression.

Save execution plans and metrics before and after deployment. Check estimated vs. actual rows, chosen indexes, join order, sort/hash spills, and actual parameters. Use plan forcing or hints only with evidence, after evaluating blast radius and having a removal plan.

## 5. Working set and warm-up priority order

The working set is the set of data and index pages frequently accessed by the workload over a time window. Effective warm-up focuses on the high-value working set rather than sequentially reading every table.

You can categorize data into:

- Critical working set: pages serving core transactional flows, authentication, customer lookups, inventory, or active orders.
- Secondary working set: commonly run reports that do not directly impact every request.
- Cold/archive data: historical data rarely accessed.
- One-time scan data: data read only during a special batch or report.

Prioritize by access frequency, business impact, latency target, size, and reuse likelihood. A huge, rarely queried table should not automatically be warmed before a small index serving most requests.

### 5.1. Building the target list

Useful data sources:

- Top queries by total duration, execution count, and physical reads.
- Top tables/indexes by read count or buffer usage.
- Query Store, performance schema, or engine workload statistics.
- APM and application traces to identify critical endpoints.
- Peak-hour reports and core business flows.
- Deployment plans, batch schedules, and expected traffic ramp times.

Do not use a single query list for every node if the primary, replicas, reporting nodes, and workers serve different workloads.

### 5.2. Working set size versus RAM

If the critical working set exceeds the RAM available to the database cache, all hot pages cannot stay resident together. Prioritize by access probability and miss cost, and review queries, indexes, partitioning, and data tiering.

RAM alongside the buffer pool must also leave room for:

- Operating system memory.
- Connections, sorts/hashes, query execution, and temporary workspaces.
- Auxiliary database processes.
- Application caches and monitoring agents.
- Other co-located host services if present.

Never configure the buffer pool to take nearly all physical RAM while ignoring peak query memory. When the host swaps or hits memory pressure, latency can become far worse than any cache gain.

## 6. Controlled warm-up

Warm-up proactively reads or touches critical data to load it into cache before real load arrives. Options include:

- Workload replay from representative queries filtered and scrubbed of sensitive data.
- Small, range-bounded, prioritized read queries.
- Database-native prewarm mechanisms.
- Reloading application-layer caches after the database is ready.
- Shifting traffic gradually once warm-up metrics reach thresholds.

Warm-up must enforce limits on concurrency, IOPS, CPU, and duration. Running too many concurrent warm-up queries can itself overload storage, cause contention, and slow production queries.

### 6.1. Tiered priority warm-up

A typically suitable sequence:

1. Verify the database has completed recovery and is ready for queries.
2. Load indexes and pages needed by critical transactional flows.
3. Warm small, frequently used lookup/reference tables.
4. Run representative queries for high-frequency endpoints.
5. Expand to secondary workloads.
6. Ramp traffic in steps while watching read latency, queue depth, and p95/p99.

Exact ordering must reflect access patterns. A warm-up query can read many unneeded pages if it performs a full table scan or picks an inappropriate plan.

### 6.2. Resource limits

Set explicit limits:

- Maximum concurrent warm-up queries.
- Maximum read rate or I/O budget.
- Maximum duration per target group.
- Maximum rows and result size returned.
- Allowable CPU budget.
- Stop conditions if p95/p99 or storage latency crosses thresholds.

Prefer read-only queries and avoid statements with side effects. Never invoke business functions, triggers, or stored procedures that write data just to warm the cache.

### 6.3. Avoiding cache pollution

Cache pollution happens when warm-up loads too much low-value data, pushing critical pages out of cache. For example, running a full table scan on a huge archive table right before opening traffic can replace much of the transactional working set.

Reduce risk by:

- Warming only tables/indexes proven to be used frequently by the workload.
- Using block ranges or data slices if the tool supports them.
- Avoiding full historical table scans when only recent data is needed.
- Running in small batches, checking cache hits and physical reads after each step.
- Stopping if I/O or latency of critical queries rises.

## 7. PostgreSQL: prewarm and real workloads

PostgreSQL uses shared buffers as the instance's primary buffer cache. The OS page cache may also participate depending on I/O configuration.

The pg_prewarm extension provides a function to load a relation's blocks into cache. Example:

~~~sql
CREATE EXTENSION IF NOT EXISTS pg_prewarm;

SELECT pg_prewarm('public.orders', 'buffer');
SELECT pg_prewarm('public.orders_customer_created_idx', 'buffer');
~~~

The buffer mode reads blocks into the PostgreSQL shared buffer cache. The extension also has other modes such as read or prefetch with different behaviors; check documentation for your exact version before using them. Large relations can fill the cache and cause pollution, so you may need to limit block ranges instead of warming the whole relation.

### 7.1. Checking cache state

You can use the pg_buffercache extension to inspect pages currently in shared buffers if the extension is installed and permissions allow. Do not install extensions or change production settings just for one metric without following operational change procedures.

Combine with:

- pg_stat_database and pg_stat_io in supported versions to view block reads and I/O.
- pg_stat_statements to identify queries with high shared/local/temp blocks.
- EXPLAIN (ANALYZE, BUFFERS) on representative queries.
- Wait events and storage latency.

A shared hit does not guarantee data was served entirely from physical RAM across every layer; understand the OS and storage caches. Compare physical reads, buffer reads, and actual latency.

### 7.2. After restart or failover

A workflow may include:

1. Wait for PostgreSQL to finish crash recovery and confirm readiness.
2. Start warm-up for priority queries/relations.
3. If using pg_prewarm, select high-value relations or block ranges.
4. Measure shared buffer activity, physical reads, and p95/p99.
5. Ramp traffic gradually once I/O stabilizes.

Do not treat the block count returned by pg_prewarm as proof that every endpoint is warm. It only confirms the requested blocks were processed under the chosen mode.

## 8. MySQL InnoDB: saving and loading buffer pool state

InnoDB uses the buffer pool to hold data and index pages. MySQL supports dumping the list of pages currently in the buffer pool and reloading that list after restart in compatible environments.

Commonly used options:

- innodb_buffer_pool_dump_at_shutdown: records buffer pool page info on shutdown.
- innodb_buffer_pool_load_at_startup: reloads pages saved in the dump on startup.
- innodb_buffer_pool_dump_pct: limits the percentage of recent pages recorded in the dump per engine policy.
- innodb_buffer_pool_load_now and innodb_buffer_pool_dump_now: trigger on-demand load or dump in supported versions.

Example configuration:

~~~ini
[mysqld]
innodb_buffer_pool_dump_at_shutdown=ON
innodb_buffer_pool_load_at_startup=ON
innodb_buffer_pool_dump_pct=25
~~~

The dump stores identifiers of which pages to load, not copies of page data. At startup, InnoDB reads the corresponding pages from tablespaces into the buffer pool. If the dump file is missing, pages no longer exist, or the environment changed, loading may not restore the exact previous working set.

### 8.1. Monitoring the load process

Depending on version, you can track progress via status variables such as Innodb_buffer_pool_load_status and details in SHOW ENGINE INNODB STATUS. Check documentation for your running version since names and observability differ.

Also measure:

- Innodb_buffer_pool_reads and Innodb_buffer_pool_read_requests.
- Read IOPS and storage latency.
- Buffer pool pages data/free/dirty.
- Query latency and rows examined.
- Concurrent requests during loading.

### 8.2. Limitations

Loading the buffer pool too fast can compete for I/O with recovery, replication, and production traffic. An old dump may not represent the post-deploy working set. If schemas, indexes, or data changed, the saved page list may no longer provide the same benefit.

After failing over to another server, verify dump files, settings, versions, and tablespace mappings match. Never copy dumps across differently structured environments without checking.

## 9. SQL Server: buffer pool and plan cache

SQL Server uses the buffer pool to hold data pages. After an instance restart, the in-memory buffer pool rebuilds as workloads access data. The plan cache also rebuilds as statements are compiled and executed.

SQL Server does not have a single universal built-in page-list warm-up mechanism for every workload. A safe approach is typically running a representative read workload or controlled warm-up tool based on critical queries and their indexes.

### 9.1. Monitoring the buffer pool

You can observe:

- sys.dm_os_buffer_descriptors to view pages currently in the buffer pool.
- sys.dm_io_virtual_file_stats to view reads/writes and I/O latency per file.
- sys.dm_exec_query_stats and Query Store to identify critical queries.
- Wait statistics to inspect PAGEIOLATCH and related waits.

Page life expectancy is only an aggregate signal and should not use a fixed threshold across all servers or workloads. Look at trends, RAM size, working set, and accompanying I/O waits.

### 9.2. Warm-up with representative queries

Select queries reading critical indexes/tables with common parameters and capped concurrency. If using Query Store, query and plan history helps identify the workload, though Query Store does not automatically load data pages into the buffer pool.

Never run DBCC DROPCLEANBUFFERS or DBCC FREEPROCCACHE on production to "refresh" caches. Those commands belong in controlled test environments; they deliberately chill caches and can cause severe degradation on live systems.

### 9.3. Plan cache after deployment

Query Store can persist query history, runtime statistics, and plans over time to support post-deploy comparisons. That does not mean the active plan cache is already warm. Separate:

- Compile CPU and plan reuse.
- Logical reads and physical reads.
- Plan shape and estimated/actual rows.

If a new plan regresses, warming up the data cache will not fix the root cause. Investigate statistics, parameter sensitivity, schema changes, and plan selection.

## 10. Oracle Database: buffer cache and shared pool

Oracle Database has the database buffer cache for data blocks and the shared pool for shared information such as SQL areas, cursors, and metadata. These two regions play different roles:

- A cold buffer cache increases physical reads.
- A cold shared pool can increase hard parses or metadata loading overhead.

Warm-up is typically performed via representative read workloads and application flows. Oracle can configure buffer pools such as KEEP or RECYCLE to tune how certain segments use cache, though that is an administrative decision based on workload, not a generic warm-up command for every table.

### 10.1. Measuring cache and I/O

Observability sources may include:

- V$SYSSTAT and V$SESSTAT for logical/physical read statistics.
- V$BUFFER_POOL_STATISTICS for buffer pool statistics.
- V$SQL and related views for cursors and SQL execution.
- V$SYSTEM_EVENT or V$SESSION_WAIT for wait events.
- AWR/ASH if the system is licensed and configured appropriately.

Do not rely solely on buffer cache hit ratio. A system with a high hit ratio can still be slow if remaining physical reads hit critical queries or storage latency is high.

### 10.2. After failover or node switch

The target node may need time to reload blocks and cursors. Under Oracle RAC, each instance has its own cache and cache management; moving workload to another instance does not guarantee all hot blocks already sit in that instance's local cache. Monitor interconnect traffic, cache fusion, and physical I/O according to your deployment architecture.

## 11. Warm-up procedure after restart, deploy, or failover

### 11.1. Before the event

1. Record baselines for p50/p95/p99, throughput, physical reads, IOPS, read latency, CPU, and wait events.
2. Identify the critical working set from query statistics and APM.
3. Document representative queries, parameters, and required indexes.
4. Identify which cache layers will turn cold during the event: application, database, OS, or plan cache.
5. Verify RAM capacity, I/O budget, and background load.
6. Prepare a read-only, bounded, stoppable warm-up script or job.
7. Define readiness criteria and thresholds allowing traffic ramp-up.

### 11.2. After the new instance is ready

1. Confirm recovery/replication has reached a safe architectural state.
2. Confirm schemas and indexes match the final deployment version.
3. Reload recoverable caches from saved state if engine-supported and still compatible.
4. Run warm-up for priority query groups in priority order.
5. Limit concurrency, IOPS, and duration; abort if guardrail thresholds are exceeded.
6. Inspect physical reads, buffer activity, storage queues, and p95/p99.
7. Open traffic in small increments or gradually raise traffic share.
8. Keep monitoring during ramp-up and adjust if cache churn or read latency climbs.

### 11.3. After traffic stabilizes

- Compare metrics against baselines for the same time window and workload type.
- Verify critical query latency has returned to normal levels.
- Identify tables or pages still causing high physical reads.
- Check for cache pollution caused by warm-up or batches.
- Record actual recovery time and update the runbook.
- Note queries with new plans or changed statistics.

## 12. Designing a warm-up workload

A good warm-up workload mimics how the application actually accesses data, while enforcing bounds to avoid overloading the system.

### 12.1. Choosing representative queries

Prioritize:

- High-frequency queries with major impact on p95/p99.
- Queries serving login, authorization, lookups, and core transaction flows.
- Index lookups and data pages with high reuse rates.
- Recent or actively worked data.
- Queries with predictable runtime.

Do not pick a query solely for high total time if it is a rare batch that does not affect initial traffic. Distinguish total resource consumption from startup criticality.

### 12.2. Using representative parameters

Queries can read different data slices by tenant, date, or status. Warming only one parameter value may fail to bring the real working set into cache.

Choose a representative parameter sample reflecting real distribution:

- Large tenants and small tenants.
- Recent data and commonly queried historical ranges.
- Common status values.
- Frequently accessed keys.

You do not need to warm every possible value. Sample by frequency and impact.

### 12.3. Avoiding oversized results

Warm-up mainly needs to read pages, not transfer millions of rows to the application. Use queries with minimal projection, bounded ranges, and avoid shipping huge result sets over the network. However, a small LIMIT does not guarantee all needed pages were read; verify the execution plan and page range accessed.

If a query invokes volatile functions, stored procedures with side effects, or write triggers, do not use it for warm-up. Write dedicated read queries or use engine prewarm tools.

### 12.4. Controlling concurrency

Start with low concurrency, measure storage latency, and step up gradually. If multiple workers warm the same large table together, they can cause duplicate reads and cache contention. Partition targets into small groups so workers do not unnecessarily load the same page range.

Set a circuit breaker for warm-up: if production p95 crosses thresholds, storage queues grow excessively, or replication lag worsens, throttle concurrency or stop the job.

## 13. Cache warm-up and traffic ramp-up

Warm-up should not end by flipping 100% of traffic on immediately while caches are still settling. Traffic ramp-up lets you observe system response at each load tier.

An example strategy:

| Stage | Illustrative traffic share | Gate to proceed |
|---|---:|---|
| Smoke test | 1% | Connections, basic queries, and errors are normal |
| Canary | 5-10% | p95, physical reads, and storage latency are stable |
| Expansion | 25-50% | No abnormal cache churn or rising waits |
| Full load | 100% | Throughput and p95/p99 meet targets |

Percentages and durations depend on system scale. If traffic is routed through a load balancer or service mesh, avoid dumping every fresh request onto a newly failed-over node while remaining nodes can share load.

### 13.1. Avoiding thundering herd

Thundering herd occurs when many requests detect a cache miss simultaneously and stampede the database for the same data. After a restart or failover, cold application caches and cold database caches together can amplify this effect.

Reduce risk with:

- Single-flight or request coalescing at the application layer.
- Jitter on warm-up schedules and cache refreshes.
- Capping concurrent requests per cache key.
- Jittered TTLs to prevent simultaneous key expiration.
- Stale-while-revalidate if business logic permits brief stale reads.
- Rate limiting and circuit breakers while the database recovers.

These techniques must preserve freshness and authorization rules. Never serve stale cached data for financial balances, inventory counts, or access permissions if business rules require consistent reads.

## 14. Measuring recovery progress

Do not judge warm-up solely by job runtime or hit ratio. Measure signals tied to real workloads:

| Measurement group | Metrics | Meaning |
|---|---|---|
| Latency | p50, p95, p99 by endpoint/query | Reflects actual user experience |
| Throughput | Requests/transactions per second | Evaluates load-serving capacity |
| Cache | Buffer hits, pages read, cache residency | Tracks working set loading |
| I/O | Read IOPS, MB/s, latency, queue depth | Detects storage bottlenecks |
| Query | Physical reads, logical reads, rows examined | Separates read cost from processing cost |
| CPU | Database CPU, compile/parse CPU | Spots cold plan cache or scans |
| Waits | Read waits, page I/O waits, lock waits | Distinguishes I/O from contention |
| Stability | Error rate, timeouts, retries, replication lag | Controls service impact |

### 14.1. Limits of buffer cache hit ratio

A high hit ratio does not guarantee a fast system. A workload can have a 99% hit ratio while the 1% misses concentrate on critical queries reading very slow pages. A large scan workload can lower the hit ratio while still meeting its SLA.

Read hit ratio alongside:

- Total logical and physical reads.
- Size and selectivity of the working set.
- Storage read latency.
- Execution frequency and latency of critical queries.
- Buffer evictions and cache churn.

### 14.2. Defining warm-up complete

Set completion criteria using multiple metrics, for example:

- Key queries keep p95 below threshold over a sustained window.
- Physical reads per request return close to baseline.
- Storage latency and queue depth stabilize.
- No rapidly rising cache churn.
- CPU and wait events show warm-up is not consuming excessive resources.
- Error/timeout rates are within acceptable levels.

Do not use one fixed hit ratio threshold across every database. Thresholds must align with baseline data, workload, and SLOs.

## 15. Controlled cold-cache testing

To evaluate post-restart recovery resilience, test in a staging environment or an approved maintenance window. Chilling caches in production can cause severe degradation.

Tests should isolate scenarios:

1. Cold database buffer cache with warm OS page cache, if the environment allows.
2. Cold OS page cache and database cache after a host reboot.
3. Cold plan cache with warm data cache.
4. Failover to a node with its own separate buffer pool.
5. Cold application cache while the database remains warm.

Never run cache-flushing commands arbitrarily in production. For instance, PostgreSQL can be affected by restarts or cache-chilling tools; SQL Server has DBCC DROPCLEANBUFFERS and FREEPROCCACHE; Oracle has buffer/shared pool flush commands; use these only in controlled test environments under proper operational authorization.

### 15.1. Recording baseline and recovery time

Measure:

- Time from database readiness until key queries meet SLA.
- Time from warm-up start until physical reads stabilize.
- Peak IOPS and latency during warm-up.
- Number of timed-out or retried requests.
- Cache hit ratio across each phase.
- Differences between native prewarm tools and workload replay.

Repeat runs multiple times with identical data and settings to see variance. Do not draw conclusions from a single restart.

## 16. Illustrative post-failover runbook

Suppose primary fails over to node B. Node B has synchronized data and the database is ready, yet the instance's buffer cache is cold.

**Phase 1 — Verify safety**

- Verify primary/replica roles and replication status.
- Confirm recovery is complete and the node can accept writes per architecture.
- Verify schemas, indexes, and statistics match the application release.
- Confirm connection pools point to the right endpoint.

**Phase 2 — Priority warm-up**

- Run read-only queries against tables/indexes serving login and core transactional flows.
- Warm recent data and small reference lookups.
- Limit concurrency and I/O.
- Monitor physical reads, read latency, and p95.

**Phase 3 — Ramp traffic**

- Shift a slice of traffic to node B.
- Monitor cache hits, p95/p99, timeouts, and storage queues.
- Gradually raise traffic as metrics stabilize.
- Throttle or stop warm-up if production latency rises.

**Phase 4 — Complete**

- Confirm key queries meet SLAs.
- Continue monitoring after reaching 100% traffic.
- Record recovery time and warm-up targets used.
- Update the runbook for the next failover.

## 17. Common mistakes

- **Assuming database ready means cache warm:** completed recovery does not mean the working set is loaded.
- **Conflating data cache and plan cache:** rising physical reads differ from rising compile CPU.
- **Warming entire huge tables:** easily causes cache pollution and an I/O storm.
- **Running warm-up with too many workers:** raises storage contention and redundant reads.
- **Opening 100% traffic immediately after restart:** triggers a thundering herd and drives p99 sky-high.
- **Using hit ratio as the sole criterion:** ignores critical query latency and storage behavior.
- **Using queries with side effects to warm cache:** can write data or trigger unintended business logic.
- **Ignoring representative parameters:** warming one tenant does not warm another large tenant's data.
- **Using an old page dump list after schema/index changes:** the working set shifted and warmed pages may no longer help.
- **Confusing Query Store with the buffer cache:** plan history does not load data pages into RAM.
- **Running cache flush commands in production to test:** can cause widespread system slowdowns.
- **Having no stop threshold:** warm-up keeps running even after storage or production latency crosses limits.
- **Ignoring application caches:** a warm database with a cold Redis/object cache can still trigger a traffic spike.

## 18. Cold cache and warm-up checklist

- [ ] Identified the cache-chilling event: restart, host reboot, deploy, failover, or memory pressure.
- [ ] Distinguished application cache, database data cache, plan cache, OS page cache, and storage cache.
- [ ] Saved baselines for query latency, physical reads, IOPS, CPU, and wait events.
- [ ] Identified the critical working set from actual workloads.
- [ ] Evaluated the working set against available RAM and query execution memory.
- [ ] Warm-up is read-only with bounded concurrency, IOPS, CPU, and duration.
- [ ] Selected representative queries/relations and appropriate parameters.
- [ ] Avoided large scans, archive data, and unnecessary cache pollution.
- [ ] Used appropriate DBMS prewarm or buffer pool dump/load features where suitable.
- [ ] Checked plan cache separately from data cache.
- [ ] Planned traffic ramp-up and stop conditions if latency/I/O exceeds thresholds.
- [ ] Controlled thundering herd at the application layer.
- [ ] Defined warm-up completion criteria using SLAs and multiple metrics.
- [ ] Tested cold cache behavior in a safe environment.
- [ ] Recorded recovery time and updated the runbook after restarts/failovers.

A cold cache after a restart, deployment, or failover is an expected state that must be managed as part of performance operations. Identify which cache layers were lost, target the high-value working set, warm up using bounded read workloads, and ramp traffic in stages. Distinguish data cache from plan cache, monitor physical reads alongside storage latency and p95/p99, and declare recovery complete only when critical workloads return within SLA without creating new resource pressure.
