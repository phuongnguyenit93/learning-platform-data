# Per-query, per-operator, and per-connection memory

A database management system uses memory for many purposes: storing frequently accessed data pages, performing sorts, building hash tables for joins, creating temporary tables, maintaining session state, and serving background tasks. These memory regions have different lifecycles and allocation scopes. One portion is shared across the entire instance; another is tied to a query; another is tied to each operator in an execution plan; and yet another persists per connection/session.

Failing to distinguish these scopes easily leads to misconfiguration. For example, increasing working memory per sort can make a single standalone query faster, but when hundreds of queries run concurrently, total memory demand can exceed RAM. Conversely, increasing shared cache will not necessarily solve a hash join query spilling to disk due to insufficient working memory. To optimize properly, you need to identify which memory region is constrained, which query or session is holding memory, the concurrency level, and the actual costs in the execution plan.

This lesson belongs to the **Memory and Caching** chapter of the DATABASE_PERFORMANCE module. The DATABASE_PERFORMANCE module trains a methodology for optimizing database performance based on workload measurement, execution plans, statistics, and data access mechanisms; its content covers index design, SQL improvement, identifying transaction contention, I/O bottlenecks, memory, and verifying results after tuning. Therefore, memory analysis must combine allocation scope, concurrent query count, number of memory-consuming operators, execution plans, spills, cache hits, and OS metrics.

## 1. Four memory scopes to distinguish

Memory serving a database workload can be divided into four main groups:

| Scope | Consumer | Example work | Typical lifecycle |
| --- | --- | --- | --- |
| Instance shared memory | Many sessions and queries | Buffer pool, shared buffer cache, shared pool | While the instance is running |
| Query working memory | One SQL execution | Memory grant, work area, sort/hash workspace | While the query or operators need it |
| Per-operator memory | One operator in an execution plan | Sort, hash join, hash aggregate, window operation | During that operator's execution phase |
| Per-connection memory | One connection/session/process | Stack, session state, cursors, network buffers, session variables | From open until session close or reuse |

These groups are a conceptual breakdown. How a DBMS allocates and accounts for memory may combine some areas or use engine-specific structures. For instance, SQL Server typically allocates a query-level memory grant shared among operators needing workspace; PostgreSQL can allocate work_mem separately for multiple sort/hash operations; Oracle manages PGA work areas per process and operator; MySQL InnoDB has a shared buffer pool while several working buffers are allocated per thread or operation.

### 1.1. Shared memory

Shared memory holds data or structures that can be used across many sessions. For example:

- Buffer pool or shared buffers storing data and index pages read from storage.
- Shared pool or plan cache storing metadata, SQL plans, and reusable structures.
- Synchronization structures, dictionary cache, log buffers, and other internal management regions.

The goal is usually to reduce storage access, reduce SQL parsing overhead, and share data between queries. Shared memory is typically configured at the instance or database level. Increasing it can improve cache hits if cache is genuinely the bottleneck and the OS still has sufficient RAM.

### 1.2. Query working memory

Working memory serves operations that must hold intermediate data during execution. A SQL statement may need memory to:

- Sort rows for ORDER BY or support merge operations.
- Build a hash table for a hash join.
- Group rows via hash aggregate.
- Compute window functions or process intermediate data.
- Materialize a result set or create internal temporary tables.

If the memory allocated for the work is insufficient, the DBMS may split data into multiple passes, write intermediate data to disk, or use a temporary tablespace. That allows the query to finish, but typically increases I/O and latency.

### 1.3. Per-operator memory

An execution plan can contain multiple memory-consuming operators. For example:

~~~text
Scan orders
    |
Hash Join  <--- needs memory for hash table
    |
Sort       <--- needs memory for rows to sort
    |
Hash Aggregate <--- needs memory for groups
    |
Return rows
~~~

Do not assume an entire query uses only one single memory region. In PostgreSQL, multiple sort or hash operations can each receive separate allocations up to the work_mem limit; in SQL Server, a query's memory grant is shared among operators needing workspace; in Oracle, work areas are managed per operation. Understand the engine's model before estimating totals.

### 1.4. Per-connection memory

Each connection can require memory for:

- Thread/process stack or execution structures.
- Transaction state, cursors, and prepared statements.
- Network buffers, protocol state, and in-flight data.
- Session variables, temporary tables, and session metadata.
- Working buffers allocated while the session executes queries.

An idle connection can still consume baseline memory. Some buffers are allocated only when a statement requires them and are retained or reused depending on engine behavior. Therefore, not every per-connection parameter is immediately multiplied by connection count at instance startup; distinguish baseline allocation, retained allocation, and maximum limits.

## 2. Why you need to know which scope memory belongs to

Consider three symptoms:

1. Low cache hits, many disk page reads, and many queries reading the same dataset. This may be a shared cache issue or a working set larger than RAM.
2. A query exhibits sort/hash spills even though the system has plenty of RAM. This may be a memory grant or work area issue for that query.
3. RAM grows with connection count, even when many sessions are idle. This may be baseline per-session memory, per-thread buffers, or session state.

Three symptoms require three different investigation paths. Increasing shared cache will not necessarily reduce spills; increasing work_mem will not necessarily improve cache hits; reducing connections can lower baseline memory but will not fix an execution plan reading too many rows.

A useful set of questions:

- Is the memory being used by the instance, query, operator, or session?
- Is it pre-allocated or allocated only on demand?
- Is it shared or exclusive?
- Is it freed after the statement, transaction, or connection close?
- How many concurrent queries or operators are running?
- Are there spills, waits, swapping, cache evictions, or allocation errors?

## 3. Operators that commonly consume memory

### Sort

A sort must hold rows or sort keys to produce an ordering. If the dataset exceeds memory, the engine can write sorted runs to disk and perform multi-pass merges. The execution plan may show an external sort, disk spill, or temp I/O.

Common causes:

- Sorting too many rows due to unselective filters.
- Selecting too many columns, making rows wide and increasing memory needed.
- Missing an appropriate index to provide the required order.
- ORDER BY or DISTINCT generating a large sort.
- Underestimated cardinality leading to insufficient memory allocation.

### Hash Join

A hash join usually builds a hash table from one side of the join and probes with the other. Required memory depends on row count, row width, hash keys, and structural overhead. If the hash table exceeds its limit, the engine can partition data and spill to disk.

An underestimate in row count or row width can make the hash table larger than expected. Check build input, actual rows, estimated rows, row width, and spill indicators.

### Hash Aggregate

Hash aggregate maintains state for groups. The number of distinct groups and the size of aggregate state determine memory usage. GROUP BY on high-cardinality datasets can require more memory than expected.

If there are very many groups or memory is insufficient, the DBMS may spill partitions or switch to another strategy. Reducing input rows, narrowing columns, and checking selectivity often helps more than immediately raising memory limits.

### Window functions and materialization

Window functions may need to sort by partition key and window ordering. Some plans must buffer or materialize intermediate data to compute results. CTEs, subqueries, or temporary results are not always materialized; behavior depends on the optimizer and DBMS.

### Other operations

Bitmaps, spools, distinct, set operations, temporary tables, and certain JSON/XML operations can consume significant memory. When reading an execution plan, look for the actual operators consuming memory and temporary resources, not just the surface SQL syntax.

## 4. Per-query memory and concurrency

A query may use moderate memory when run alone yet create pressure when many queries run concurrently. Total memory depends on:

- Number of active sessions.
- Number of concurrent queries.
- Number of memory-consuming operators in each query.
- Number of parallel workers.
- Data size and skew.
- Engine allocation, sharing, capping, and reclamation mechanisms.

Generalized estimation model:

\[
M_{\text{total}} \approx M_{\text{fixed}} + M_{\text{shared}} + M_{\text{sessions}} + M_{\text{queries}} + M_{\text{background}} + M_{\text{reserve}}
\]

Where:

- \(M_{\text{fixed}}\): baseline process/instance structures.
- \(M_{\text{shared}}\): shared caches and shared memory regions.
- \(M_{\text{sessions}}\): baseline memory and state for connections.
- \(M_{\text{queries}}\): working memory for currently running queries.
- \(M_{\text{background}}\): maintenance, replication, backup, and background tasks.
- \(M_{\text{reserve}}\): headroom for the OS, agents, file cache, and load spikes.

This is a mental model, not an exact allocation formula for every engine. Regions can overlap or be accounted inside one another; avoid double-counting the same allocation.

### Example of per-operator allocation

Suppose a workload has 30 concurrent queries. Each query has two memory-consuming operators and each operator has a working limit of roughly 32 MB. A rough upper-bound calculation might be:

\[
30 \times 2 \times 32\text{ MB} = 1920\text{ MB}
\]

This figure excludes session memory, caches, parallel workers, background tasks, and the OS. Nor does it guarantee every operator will use its maximum simultaneously; it simply illustrates why multiplying limits by concurrency matters more than looking at a single query in isolation.

For engines using query-level memory grants, do not apply per-operator multiplication as if every operator receives an independent grant. Read the engine's grant mechanism. In PostgreSQL, work_mem applies per operation and parallel workers can raise total allocation; in SQL Server, a grant is issued to the query and distributed among operators needing workspace.

### Per-connection memory and connection pools

Suppose each session has a 3 MB baseline and the application opens 600 physical connections. Baseline overhead is roughly 1.8 GB, excluding larger buffers allocated when queries run. This is only an illustrative calculation; actual baselines vary by engine, driver, extensions, workload, and measurement method.

A connection pool helps cap physical connections and reuse sessions. However, a pool that is too large still holds many simultaneous sessions; a pool that is too small can cause application queuing. Size the pool based on required concurrency and database capacity, not simply web request count.

## 5. Shared memory and cache

Shared cache reduces data reads from storage. For example, the buffer pool holds table/index pages; a shared pool may hold plans or metadata. High cache hits are usually helpful, though they do not automatically prove optimal configuration.

A cache that is too small can cause churn: pages are loaded and evicted before reuse. A cache that is too large can take RAM away from query workspaces, the OS, or other processes, increasing spills and swapping.

### Cache hit is not the only goal

When evaluating cache, check:

- Does the working set fit within cache capacity?
- Which pages do queries read, and are they reused?
- Are physical reads truly the bottleneck, or is data served from the OS page cache?
- Are large scans pushing hot pages out of the cache?
- How do cache hits change alongside latency, IOPS, and throughput?

A workload sequentially reading large datasets may have a low cache hit ratio yet perform well if sequential I/O is fast and queries rarely repeat. Conversely, high cache hits with insufficient query workspace can still produce heavy spills.

## 6. PostgreSQL: shared_buffers, work_mem, and backend memory

PostgreSQL has memory regions with distinct scopes:

- shared_buffers: shared buffer cache region across the instance.
- work_mem: base limit for operations such as sorts and hashes.
- hash_mem_multiplier: multiplier applied to hash operation memory limits relative to work_mem in supported versions.
- maintenance_work_mem: memory for maintenance operations such as VACUUM or index creation; not the workspace limit for regular SELECTs.
- Backend private memory: connection state, memory contexts, parser/executor, and other allocations.

### Understanding work_mem correctly

work_mem is not a maximum budget for an entire query or the entire server. A query can have multiple sort/hash operations; each operation can use its own memory region. Parallel queries can spawn multiple workers and raise total memory usage. Hash operations can use a limit multiplied by hash_mem_multiplier depending on version.

Example session-level setting:

~~~sql
SET work_mem = '32MB';
~~~

This is an illustrative example of setting it at the session level. Do not set a large value for every session just because one query needs more memory. You can consider a dedicated setting for a controlled task, then restore the value or close the session.

### Observing queries and spills

Read the execution plan:

~~~sql
EXPLAIN (ANALYZE, BUFFERS)
SELECT customer_id, SUM(total_amount)
FROM orders
GROUP BY customer_id
ORDER BY SUM(total_amount) DESC;
~~~

Look for signs such as external merge sort methods, disk usage, temp read/write, or hash batches greater than one. EXPLAIN ANALYZE executes the actual query; choose an appropriate environment and test scope.

You can inspect database-level temp metrics:

~~~sql
SELECT
    datname,
    temp_files,
    pg_size_pretty(temp_bytes) AS temp_written,
    stats_reset
FROM pg_stat_database
ORDER BY temp_bytes DESC;
~~~

These are cumulative metrics since statistics reset, not attributable directly to a single query. You can enable pg_stat_statements to analyze query statistics and log_temp_files to log temporary files above a threshold; configuration and permissions must suit the environment.

To inspect the current backend's memory contexts on supported versions:

~~~sql
SELECT name, parent, level, total_bytes, free_bytes, used_bytes
FROM pg_backend_memory_contexts
ORDER BY used_bytes DESC;
~~~

This view describes the backend of the session executing the query, not a report of total private memory across all backends.

### Remediation approach

- Reduce row count and row width before sorts/hashes.
- Add appropriate indexes if sorting can be avoided.
- Update statistics so the optimizer estimates cardinality more accurately.
- Increase work_mem only for measured queries or workloads with bounded concurrency.
- Monitor temp bytes, worker counts, and total backend memory alongside shared_buffers.

effective_cache_size is an estimate for the planner of available cache, not RAM allocated by PostgreSQL.

## 7. SQL Server: memory grants and memory clerks

SQL Server uses memory grants for queries needing workspace, such as sorts and hashes. Grants are typically managed at the query level; operators needing memory share that budget according to the execution plan. If the grant is insufficient, sorts/hashes can spill to tempdb. If the grant is too large, it can hold resources other queries need and cause memory grant waits.

### Observing active memory grants

~~~sql
SELECT
    session_id,
    request_id,
    requested_memory_kb,
    required_memory_kb,
    granted_memory_kb,
    used_memory_kb,
    max_used_memory_kb,
    wait_time_ms,
    grant_time
FROM sys.dm_exec_query_memory_grants
ORDER BY requested_memory_kb DESC;
~~~

Columns and access permissions may vary by version. These values help distinguish queries waiting on a grant, grants that are large yet barely used, or queries consuming nearly all granted memory.

### Observing instance memory pressure

sys.dm_os_memory_clerks shows which components hold memory:

~~~sql
SELECT
    type,
    SUM(pages_kb) AS pages_kb,
    SUM(virtual_memory_committed_kb) AS committed_virtual_kb
FROM sys.dm_os_memory_clerks
GROUP BY type
ORDER BY pages_kb DESC;
~~~

Combine with sys.dm_os_process_memory, sys.dm_os_sys_memory, wait statistics, and error logs to see whether pressure comes from the instance or the OS. Do not draw conclusions from a single large memory clerk; understand the allocation type and trends.

### Symptoms and remediation

- RESOURCE_SEMAPHORE can indicate queries waiting for memory grants.
- Sort/hash spills can appear in actual execution plans or Query Store/Extended Events depending on version.
- A large grant with low max_used_memory_kb can indicate overestimation or an over-provisioned plan.
- A grant smaller than needed can cause spills, especially when estimated rows are lower than actual rows.

Check cardinality estimates, statistics, row width, degree of parallelism, and grant-consuming operators. SQL Server has features such as memory grant feedback in supported versions/configurations; observe plans and actual behavior before changing instance-wide limits.

## 8. MySQL InnoDB: buffer pool and per-thread buffers

InnoDB uses innodb_buffer_pool_size for its shared data and index cache. This makes up a large part of the instance's memory footprint. In addition, several buffers and working structures are allocated per connection/thread or per operation.

Relevant parameters may include:

- sort_buffer_size: per-thread buffer for sorting.
- join_buffer_size: buffer usable for joins that do not use index lookups; one query may need more than one join buffer depending on the plan.
- read_buffer_size: buffer for certain sequential reads.
- read_rnd_buffer_size: buffer for certain ordered reads after sorting.
- tmp_table_size and max_heap_table_size: limits related to in-memory temporary tables in applicable configurations/versions; newer MySQL also has the TempTable engine and its own parameters.

Buffers are not necessarily allocated in full for every connection at connect time. Many regions allocate only when a query needs them. Still, setting per-thread values too high can cause total RAM to surge when many queries run concurrently.

### Observing memory and temporary tables

If Performance Schema memory instrumentation is enabled, you can inspect per-thread allocations:

~~~sql
SELECT
    THREAD_ID,
    EVENT_NAME,
    CURRENT_NUMBER_OF_BYTES_USED,
    HIGH_NUMBER_OF_BYTES_USED
FROM performance_schema.memory_summary_by_thread_by_event_name
ORDER BY CURRENT_NUMBER_OF_BYTES_USED DESC
LIMIT 30;
~~~

To view global allocations:

~~~sql
SELECT
    EVENT_NAME,
    CURRENT_NUMBER_OF_BYTES_USED,
    HIGH_NUMBER_OF_BYTES_USED
FROM performance_schema.memory_summary_global_by_event_name
ORDER BY CURRENT_NUMBER_OF_BYTES_USED DESC
LIMIT 30;
~~~

Results depend on instrumentation and version; not every allocation is tracked. Also monitor status variables related to temporary tables, disk temporary tables, the buffer pool, and process RSS.

### Remediation approach

- Use appropriate indexes for join conditions and filter order to avoid unnecessarily large join buffers.
- Narrow data before sorting or creating temporary tables.
- Size per-thread buffers according to workload and concurrent query count.
- Monitor actual connections, active threads, temporary tables, and memory instrumentation.
- Avoid raising sort_buffer_size or join_buffer_size globally just to fix one query.

## 9. Oracle: SGA, PGA, and work areas

Oracle separates instance shared memory (SGA) from process private memory (PGA). The SGA contains components such as the database buffer cache, shared pool, and redo log buffer. The PGA holds process-private data, including work areas for sorts, hash joins, and several other operations.

With automatic workarea management, Oracle adjusts work area memory based on PGA targets and current load. Common parameters include PGA_AGGREGATE_TARGET and PGA_AGGREGATE_LIMIT; they serve different roles and should not be viewed as an independent budget per query.

### Observing work areas

Views such as V$SQL_WORKAREA_ACTIVE, V$SQL_WORKAREA, and V$SQL_WORKAREA_HISTOGRAM help inspect active work areas, estimated/actual sizes, and counts of optimal, one-pass, or multi-pass executions. For example:

~~~sql
SELECT
    sid,
    operation_type,
    policy,
    actual_mem_used,
    max_mem_used,
    number_passes,
    tempseg_size
FROM v$sql_workarea_active
ORDER BY actual_mem_used DESC;
~~~

Column names and visibility depend on version and privileges. NUMBER_PASSES greater than 0 and non-zero TEMPSEG_SIZE can indicate a work area needed multiple passes or used a temporary segment.

### Observing PGA

~~~sql
SELECT name, value, unit
FROM v$pgastat
WHERE name IN
(
    'total PGA allocated',
    'maximum PGA allocated',
    'over allocation count',
    'cache hit percentage'
);
~~~

These statistics must be read alongside workload and sampling times. PGA is allocated per process; total memory across many processes can be high even when no single session is large.

### Remediation approach

- Check which work areas run one-pass or multi-pass and identify the corresponding queries.
- Inspect cardinality, sort inputs, hash build inputs, and row width.
- Evaluate PGA target/limit against physical RAM and concurrent process count.
- Monitor SGA, PGA, temporary tablespace, and over-allocation indicators.
- Optimize SQL and indexes before broadly raising memory limits.

## 10. Comparing management across DBMSs

| DBMS | Typical shared memory | Typical working memory | Scope caveat |
| --- | --- | --- | --- |
| PostgreSQL | shared_buffers | work_mem, hash_mem_multiplier | Each sort/hash operation and parallel worker can increase total usage |
| SQL Server | Buffer pool and memory clerks | Query memory grant | Grant is at query level, used by operators needing workspace |
| MySQL InnoDB | innodb_buffer_pool_size | Sort/join/read buffers, internal temp tables | Several buffers can be allocated per thread/operation on demand |
| Oracle | SGA, buffer cache, shared pool | PGA work area | Work area per process/operation, auto-tuned under automatic management |

Similar parameter names do not mean identical semantics. PostgreSQL's work_mem is not directly equivalent to SQL Server's memory grant or Oracle's PGA work area. Before porting settings across platforms, understand allocation scope, sharing, limits, reclamation timing, and how spills are reported.

## 11. Signs of memory shortage and over-allocation

### Working memory shortage

- Sorts switch to external/disk-based execution.
- Hash joins or hash aggregates split into multiple batches/partitions.
- Temporary files or temporary tablespace usage increases.
- Query duration and I/O rise at specific operators.
- SQL Server reports spill warnings or memory grant waits.
- Oracle work areas execute one-pass/multi-pass.
- PostgreSQL sees rising temp_files/temp_bytes or logged temp files.
- MySQL sees rising on-disk internal temporary tables or sort/join allocations.

### Shared memory shortage

- Cache churn and low page reuse rate.
- High physical reads on repetitive workloads.
- Multiple queries reading hot data yet the cache cannot retain the working set.
- OS memory pressure appears as the cache competes for RAM with other components.

### Over-allocation

- Process RAM grows with concurrency.
- The operating system begins swapping or aggressively reclaiming memory.
- Effective cache shrinks because query workspaces consume RAM.
- Other queries wait on memory grants or fail to allocate.
- Overall throughput drops even if a few individual queries get faster.
- The instance may hit allocation errors or be terminated by the OS when limits are exceeded.

Not every high RAM usage level is a problem. Caches are typically designed to utilize available RAM. Observe available memory, swap, paging, allocation trends, spills, waits, and latency to identify true pressure.

## 12. Cardinality estimates and row width

The optimizer uses statistics to estimate row counts and pick a plan. These estimates influence memory grants or work areas.

If estimated rows are much lower than actual rows:

- Sorts/hashes may be granted less memory than needed.
- Hash tables may spill.
- The join plan may pick an unsuitable algorithm.
- The query may need multiple passes over temporary data.

If estimated rows are higher than actual:

- The query may receive a larger grant than necessary.
- Memory is held or reserved for the query while other queries are waiting.
- Useful concurrency may drop.

Row width also matters. SELECT * can bloat intermediate data; large text, JSON, or binary columns increase the memory footprint. Select only needed columns and avoid carrying wide columns through sorts/hashes whenever possible.

Compare estimated rows with actual rows at the pressured operator, and check statistics, histograms, skew, and cross-column correlation. Updating statistics can help the optimizer, though it does not replace verifying query logic.

## 13. Memory investigation workflow

When RAM, temp I/O, or query latency rises, proceed step by step:

1. **Identify scope:** is the pressure in shared cache, query workspace, operators, or sessions?
2. **Capture baseline metrics:** instance/process RAM, available memory, swap, connection count, active queries, temp I/O, cache, and grants.
3. **Find top consumers:** which queries/sessions/operators use or are granted the most memory?
4. **Read execution plans:** identify sorts, hashes, aggregates, windows, or materializations; compare estimated vs. actual rows.
5. **Check for spills:** look for temp files, spill warnings, hash batches, one-pass/multi-pass, or disk temporary tables.
6. **Evaluate concurrency:** how many queries run simultaneously, how many operators/workers per query, and how many sessions are open in the pool?
7. **Inspect row width and intermediate data:** is there excess column selection, join fanout, or late filtering?
8. **Check cache:** do working set, cache hits, physical reads, and evictions indicate cache pressure?
9. **Choose targeted changes:** fix SQL/indexes/statistics, cap concurrency, tune the pool, or adjust a specific memory scope.
10. **Re-measure:** compare latency, throughput, spills, peak RAM, temp I/O, cache behavior, and write cost before/after.

Do not start by raising every memory parameter. Identify the exact memory region and consumer causing pressure first.

## 14. Optimization priority order

### Optimize data volume processed

- Push selective filter predicates early in the query.
- Select only required columns instead of SELECT *.
- Fix JOIN conditions to avoid unintended row multiplication.
- Aggregate data at the appropriate grain before joining if business logic allows.
- Use clear boundary pagination or batching for large jobs.

### Optimize access paths and execution plans

- Create or adjust indexes to avoid unnecessary sorts.
- Choose key ordering aligned with equality, range, and ORDER BY clauses.
- Update statistics and address skewed data distributions.
- Review join algorithms and join order in actual plans.
- Reduce row count and row width of hash join/aggregate build inputs.

### Tune concurrency and connection pools

- Limit how many heavy queries can run concurrently.
- Separate reporting and transactional workloads if needed.
- Configure the pool according to the database's actual processing capacity.
- Avoid keeping thousands of idle connections open just to serve high request volumes.
- Use application-side queues or semaphores for high-memory tasks.

### Adjust memory parameters

Change parameters only after capturing a baseline and confirming the exact scope. Test one controlled change at a time, watch peak memory and concurrency, and keep a rollback value ready. A setting that works well for a single query can overload the system at peak load.

## 15. Example: sort spill when reports run concurrently

A report computes revenue by customer and sorts descending. When run alone, the query finishes in acceptable time. At end of day, 40 report sessions run concurrently and the system records a sharp rise in temp I/O.

Query:

~~~sql
SELECT
    customer_id,
    SUM(total_amount) AS revenue
FROM orders
WHERE created_at >= ?
  AND created_at < ?
GROUP BY customer_id
ORDER BY revenue DESC;
~~~

Investigation steps:

1. Check the execution plan to identify hash aggregate, sort, and input row count.
2. Compare estimated rows with actual rows; check whether the time window had a data spike or stale statistics.
3. Inspect row width and the number of distinct customer_id values.
4. Measure concurrent reports, working memory per query, and total temp I/O.
5. Check whether an index supports filtering on created_at and reduces rows read.
6. Try capping report concurrency or running in batches if SLA permits.
7. Re-measure p95, throughput, peak memory, spills, and total batch completion time.

If you raise the memory limit for every query, 40 concurrent queries can demand far more RAM. By optimizing filters, statistics, and group count, or reducing concurrent reports, the system can reduce spills without raising global limits.

## 16. Example: RAM grows with connection count

A service opens a large connection pool to reduce connection creation time. When physical connections rise from 100 to 800, database process RAM increases even though most sessions are idle.

Do not blame the entire increase on one specific buffer parameter. Analyze:

- Baseline memory per process/thread or session.
- Per-thread buffers allocated when queries run.
- Retained temporary tables, cursors, and prepared statements.
- Whether sessions hold open transactions or large session state.
- Whether the connection pool opens more connections than actual required concurrency.
- Whether some sessions have memory leaks or allocations growing over time.

Try reducing pool max size in a test environment while keeping the workload constant, and measure:

- Database baseline and peak memory.
- Active/idle connection counts.
- Application wait time to acquire a connection.
- Throughput and p95/p99.
- Concurrent queries and CPU/I/O utilization.

A smaller pool can shrink the memory footprint, though it increases application queuing if set too low. Pick a size balancing concurrency, latency, and database capacity.

## 17. Post-change verification plan

Before making changes, record a baseline over a representative period:

| Metric | Meaning |
| --- | --- |
| Instance/process memory peak | Peak database memory usage |
| Available RAM and swap | Pressure on the operating system |
| Shared cache hits and physical reads | Shared cache effectiveness |
| Query memory grant/work area | Memory granted to queries |
| Sort/hash spills and temp bytes | Work spilled to temporary storage |
| Active/idle connections | Concurrency level and session cost |
| p50/p95/p99 and throughput | Service quality |
| CPU, IOPS, and read/write latency | Resource impact |
| INSERT/UPDATE duration | Write cost after index or config changes |

After making changes:

1. Re-run the same workload, dataset, and comparable cache conditions.
2. Verify query results preserve identical semantics.
3. Compare actual plans, memory grants/work areas, spill counts, and temp I/O.
4. Measure peak memory at representative concurrency and simulated peak load.
5. Check swap, paging, cache evictions, and wait events.
6. Measure latency and throughput across the entire workload, not only the tuned query.
7. Check write cost, index maintenance, and impact on other sessions.
8. Monitor post-release and roll back if predefined guardrails are exceeded.

Do not declare success simply because a single query runs faster. A good change improves the target while keeping RAM within bounds, avoiding excessive spills/waits, and not degrading other critical workloads.

## 18. Key principles to remember

- Shared memory, query working memory, per-operator memory, and per-session memory have different scopes and lifecycles.
- Sorts, hash joins, hash aggregates, and window operations can consume substantial workspace.
- A single query can contain multiple memory-consuming operators; concurrency and parallel workers can multiply total allocation.
- Do not mechanically multiply every parameter by connection count; understand which buffers allocate upfront, which allocate on demand, and how the engine manages them.
- PostgreSQL work_mem applies per operation; SQL Server typically issues a query-level memory grant; MySQL has per-thread/per-operation buffers; Oracle manages PGA work areas.
- Shared cache reduces read I/O but does not substitute for query working memory.
- Spills, temp I/O, memory grant waits, one-pass/multi-pass, and swapping must be interpreted together with execution plans and workloads.
- Cardinality estimates and row width directly affect memory demand.
- Prioritize reducing intermediate data, improving access paths, updating statistics, and controlling concurrency before raising limits broadly.
- Verify using peak memory, spills, cache behavior, latency, throughput, and write costs under representative load.

Database memory optimization begins by identifying the exact allocation scope and lifecycle. Once shared cache is separated from query, operator, and session workspaces, operators can pinpoint the true cause of spills or memory pressure. Combining execution plans, per-session metrics, concurrency, and before/after measurements helps choose an appropriate configuration without turning a local improvement into an instance-wide out-of-memory risk.
