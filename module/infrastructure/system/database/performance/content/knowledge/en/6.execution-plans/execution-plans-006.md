# Analyzing Buffers, Disk Reads, and Memory Spills via Execution Metrics

An execution plan shows how a database management system (DBMS) intends to access and process data. When running a query with runtime statistics, buffer metrics, block reads, temporary data, and details on sort or hash execution help explain why the query is fast or slow. These signals are especially critical when a seemingly simple query reads many pages, when the cache fails to retain the hot working set, or when intermediate operations exceed memory and spill to disk.

In the **DATABASE_PERFORMANCE** module, performance tuning must rely on load measurements, execution plans, statistics, and data access mechanisms. The **Execution Plans** chapter focuses on reading I/O and memory traces inside execution metrics. Learners will be able to distinguish cache hits from block reads, understand the limits of disk-read metrics, spot sort/hash spills, compare estimated versus actual row counts, and select SQL, index, or configuration changes based on evidence.

After this lesson, learners will be able to:

- Explain buffer hits, buffer reads, dirty buffers, temporary blocks, and I/O timing.
- Distinguish reading a block into a DBMS buffer from reading physically from a storage device.
- Read buffer statistics in execution plans and avoid double-counting parent/child nodes.
- Identify sort or hash operations spilling out of memory via sort method, batch count, and temporary I/O.
- Combine estimated rows, actual rows, loop counts, and block accesses to pinpoint root causes.
- Select appropriate improvements and verify results under a representative workload.

## 1. Buffers and the Path of a Data Read

### 1.1. Data Pages and Buffers

A DBMS typically manages stored data in units of pages or blocks. A query needing a single data row may have to access the page containing that row. A page can hold many rows or part of an index structure. Consequently, the number of rows returned does not directly indicate how many page reads occurred.

To avoid reading storage repeatedly, the DBMS maintains a memory buffer pool. When a required page already resides in the buffer pool, the DBMS can serve its contents from RAM. When the page is absent from the buffer pool, the DBMS requests the data from the storage layer and loads the page into the appropriate buffer area.

The simplified path of a read can be illustrated as follows:

~~~text
Query needs a data page
             |
             v
      Look up in buffer
        /          \
       /            \
   Present         Absent
     |                |
     v                v
 Buffer hit      Read request
                      |
                      v
               OS / storage
                      |
                      v
               Load into buffer
                      |
                      v
                 Return data
~~~

A buffer hit is generally much cheaper than loading a page into the buffer. However, a hit does not mean the query is free: the DBMS must still locate the page, evaluate predicates, process rows, and possibly perform joins, sorts, or computations.

### 1.2. Cache Layers

A database server can have multiple caching layers retaining data:

- Buffer pool or shared buffers managed by the DBMS.
- Operating system page cache.
- Storage device or controller cache.
- Network storage or cloud platform cache layers.

When the DBMS needs a page absent from its buffer pool, the OS may still find the data in its page cache. In that case, the DBMS records a buffer read to load the page into its buffer pool, yet the physical device may not perform an actual disk read.

Therefore, distinguish between:

- **Buffer hit:** page already resides in the DBMS-managed buffer area.
- **Buffer read/miss:** DBMS must load the page into its buffer area.
- **Physical device read:** underlying storage hardware must actually serve the read request.

A buffer read metric alone does not prove physical disk reads occurred. To assess storage hardware, cross-check I/O timing, OS metrics, volume/device statistics, and DBMS wait events.

### 1.3. Buffer Hits Are Not Sole Proof of Good Performance

A high hit ratio is generally helpful, yet insufficient to conclude a query performs well:

- A query can hit many pages while still processing millions of rows and burning CPU.
- A query may read cold pages on its first run and then become faster once caches warm up.
- A query may hit index pages yet visit many scattered heap pages to retrieve table data.
- Caching cold/unuseful pages can evict the active working set of other workloads.
- A server-wide high hit rate can mask a specific query performing excessive reads.

Always inspect block counts, timings, actual rows, loop counts, and operator types in the execution plan. Use hit ratio as a diagnostic signal, not a standalone optimization goal.

### 1.4. Buffers Measure Blocks, Not Rows

In PostgreSQL, `BUFFERS` statistics typically report blocks hit, read, dirtied, or written. The default block size is commonly 8 KB, though you should check your specific configuration rather than assuming it for every system.

For example, a query returning 20 rows may read hundreds of pages if rows are scattered or the plan scans a wide region. Conversely, a query returning thousands of rows may touch fewer pages if rows are packed sequentially and accessed efficiently.

Thus, never infer read volume from returned row counts. Check the execution plan and buffer statistics to see how much data the DBMS actually touched.

## 2. Reading BUFFERS Information in PostgreSQL

### 2.1. Using EXPLAIN ANALYZE with BUFFERS

PostgreSQL lets you inspect a projected plan with `EXPLAIN` and an executed plan with runtime metrics via `EXPLAIN ANALYZE`. The `BUFFERS` option appends buffer access statistics to the plan nodes.

Example:

~~~sql
EXPLAIN (ANALYZE, BUFFERS, VERBOSE)
SELECT order_id, created_at, total_amount
FROM orders
WHERE customer_id = 123
ORDER BY created_at DESC
LIMIT 50;
~~~

Reported details may include:

- **shared hit:** number of blocks found in shared buffers.
- **shared read:** number of blocks read into shared buffers.
- **shared dirtied:** number of shared buffer blocks modified during execution.
- **shared written:** number of blocks written out by the backend during execution.
- **local hit, local read, local dirtied, local written:** equivalent metrics for local buffers, typically associated with temporary tables.
- **temp read, temp written:** number of temporary blocks read or written, typically appearing when intermediate operations use temporary files.

Which fields appear depends on the operation type and actual activity. If a buffer category was not used, the plan omits that metric group.

### 2.2. Understanding shared hit and shared read

Suppose a node displays:

~~~text
Buffers: shared hit=120 read=35
~~~

This means within that node's scope, the DBMS found blocks in shared buffers 120 times and had to load 35 blocks into shared buffers. This does not necessarily mean 35 physical disk reads; the OS or storage layer may have served part of them from cache.

Consider block size and plan context too. If 35 blocks are read once for a small query, that may be normal overhead. If a node scans a huge table and reads hundreds of thousands of blocks per invocation, re-examine predicates, indexes, and processed row counts.

### 2.3. Understanding dirtied and written

**shared dirtied** reflects blocks in shared buffers modified during execution. For instance, an `UPDATE` or `INSERT` can dirty both data pages and index pages.

**shared written** reflects blocks written out by the backend during execution. Do not mistake it for total system physical writes or equate it with all checkpoint activity. PostgreSQL uses dedicated background writing and checkpoint mechanisms; backends, the background writer, and the checkpointer write dirty pages at different times.

When measuring read queries, dirtied/written counts are usually absent or tiny (aside from hint-bit updates). For write queries, they show how many buffer blocks were modified, though you still need WAL metrics, commit latency, and I/O statistics to understand full write cost.

### 2.4. Understanding temp read and temp written

**temp read** and **temp written** indicate blocks read from or written to temporary file space. Sorts, hash joins, or hash aggregates can produce large intermediate datasets. When memory allocated to an operation is insufficient, the DBMS splits data into pieces and spills part of it to temporary files.

Example:

~~~text
Sort
  Sort Key: created_at DESC
  Sort Method: external merge  Disk: 18432kB
  Buffers: shared hit=240 read=80
  I/O Timings: shared read=12.400
  Buffers: temp read=2200 written=2250
~~~

This is an illustrative output. `external merge` and `Disk` indicate that the sort used an external on-disk method, while temporary blocks reflect temporary data reads/writes. Read the entire plan to see why Sort received so many rows and whether input can be trimmed or access paths improved.

### 2.5. Do Not Double-Count Buffers Across Parent and Child Nodes

In PostgreSQL, `BUFFERS` statistics on a plan node include the activity of its child nodes beneath it. Therefore, summing `shared hit` or `shared read` across every line in the plan will double-count the same work.

Use the root node's metrics for the query-wide total and read child nodes to see which branch contributed to the cost. When examining any individual node, remember its figures already roll up its children's work.

## 3. Distinguishing Buffer Reads from Storage Reads

### 3.1. Why shared read Does Not Equal Physical Disk Reads

When PostgreSQL misses a block in shared buffers, it asks the operating system to read that block. The OS can satisfy that request from its page cache rather than hitting the storage device. Hence:

- **shared hit** is a hit in PostgreSQL's shared buffers.
- **shared read** is a block brought into shared buffers through an OS read call.
- Device-level metrics provide storage-tier proof and must be collected separately.

This explains why a query can show `shared read` activity with very low read time: the blocks were already in the OS page cache. Conversely, a query with few `shared read` blocks where each read suffers high latency can still be noticeably slow.

### 3.2. Using I/O Timing for Additional Context

PostgreSQL can display I/O read/write timings inside execution plans when appropriate tracking is enabled, such as the `track_io_timing` parameter.

You can check the setting:

~~~sql
SHOW track_io_timing;
~~~

If needed in a test environment with appropriate privileges:

~~~sql
SET track_io_timing = on;
~~~

When supported and enabled, plans can show lines like:

~~~text
I/O Timings: shared read=18.732 write=2.115
~~~

These values are typically reported in milliseconds. They show how long the DBMS waited on read/write system calls, though they still require interpretation alongside block counts and cache layers. Enabling timing tracking can introduce measurement overhead in certain environments; verify impact and configuration policies before enabling broadly in production.

### 3.3. Cross-Checking with the OS and Storage Layer

If a plan shows high block reads or high I/O timings, also inspect:

- Device read latency and write latency.
- Actual IOPS and throughput relative to provisioned limits.
- Queue depth or number of pending I/O requests.
- CPU I/O wait and memory pressure.
- Swap activity, page faults, and OS page cache behavior.
- Volume, VM, or cloud storage IOPS/bandwidth throttling limits.

On Linux, utilities like `iostat` and `vmstat` provide part of this picture:

~~~bash
iostat -xz 1
vmstat 1
~~~

Collect metrics over the exact timeframe of the query. An hourly host-wide I/O summary cannot explain a query running for a few hundred milliseconds if background load fluctuates sharply.

### 3.4. Analysis Example

Suppose two executions of the same query show:

| Metric | Run A | Run B |
|---|---:|---:|
| shared hit | 18,000 | 17,900 |
| shared read | 2,000 | 2,100 |
| I/O read timing | 8 ms | 145 ms |
| Execution time | 75 ms | 220 ms |

Block counts are nearly identical, yet read timing differs sharply. A reasonable hypothesis is that Run B experienced higher read latency at the OS or storage tier. Cross-check device metrics, page cache, background load, and wait events to confirm.

Conversely, if `shared read` jumps from 2,000 to 80,000 while read timing stays low, the query accessed far more data that was mostly served from lower-level caches. Even then, check CPU, processed rows, and access paths, as scanning huge block volumes incurs other costs beyond storage device latency.

## 4. Reading Estimated Rows and Actual Rows

### 4.1. Estimated vs. Actual Rows

The optimizer relies on statistics to estimate how many rows flow through each node. With `EXPLAIN ANALYZE`, PostgreSQL displays both estimated and actual row counts.

Example:

~~~text
Index Scan using idx_orders_customer on orders
  (cost=0.42..120.00 rows=50 width=32)
  (actual time=0.080..18.200 rows=12000 loops=1)
  Index Cond: (customer_id = 123)
  Buffers: shared hit=9000 read=120
~~~

Here, the optimizer estimated roughly 50 rows, whereas actual execution returned 12,000 rows. Such a large gap can cause upper nodes to select the wrong join strategy, join order, or memory allocation.

When `loops` exceeds 1, actual rows and timings are displayed as per-loop averages in many cases. To estimate total rows processed, multiply rows per loop by `loops`; do not read the single `rows` value in isolation.

### 4.2. How Misestimates Impact I/O and Memory

Inaccurate row estimates can lead to:

- Choosing a nested loop for an actually large dataset, repeating inner relation accesses many times.
- Choosing a hash join whose hash table grows far larger than expected.
- Choosing a sort or aggregate that needs far more memory than estimated.
- Picking a poor join order that balloons intermediate results.
- Underestimating pages to read or rows to filter.
- Triggering heavy temporary I/O when sorts/hashes overflow memory.

If estimates and actuals diverge sharply, check table statistics, predicate selectivity, column correlations, and data distribution. `ANALYZE` updates statistics in PostgreSQL, though it should be run following operational procedures with awareness of plan-change impacts.

### 4.3. Rows Removed by Filter

A scan node may show how many rows were discarded by a residual filter. Example:

~~~text
Seq Scan on events
  (actual time=0.050..240.000 rows=300 loops=1)
  Filter: (tenant_id = 9001)
  Rows Removed by Filter: 4500000
  Buffers: shared hit=12000 read=8000
~~~

Only 300 rows are returned, yet the scan inspected and discarded millions of rows. This signals a need to evaluate predicate selectivity, applicable indexes, table partitioning, or query structure.

Not every sequential scan is bad. If a query needs most of the table or the table is tiny, sequential reading can be cheaper than index traversal. Compare rows read, buffer usage, and actual time instead of applying a blanket "always use an index" rule.

## 5. Detecting Sort Spills and Hash Spills

### 5.1. In-Memory Sort vs. External Sort

An `ORDER BY`, `DISTINCT`, `GROUP BY`, or merge join input may require sorting rows. If data fits within granted memory, the DBMS sorts in RAM. Otherwise, it partitions data into runs, writes them to temporary files, and merges them back from disk.

PostgreSQL can display sort methods such as:

~~~text
Sort Method: quicksort  Memory: 4096kB
~~~

or:

~~~text
Sort Method: external merge  Disk: 98304kB
~~~

`quicksort` with `Memory` indicates an in-memory sort using that method. `external merge` and `Disk` indicate sorting spilled to temporary files on storage.

Spilling to disk generally increases duration due to writing and reading intermediate data. Still, not every external sort should be eliminated by raising memory. Examine input row counts, data width, sort requirements, and whether rows can be filtered earlier before sorting.

### 5.2. Hash Join and Batch Counts

Hash join typically builds a hash table from one input and probes it with the other. If the hash table exceeds granted memory, it splits into multiple batches to process chunks sequentially.

Illustrative output:

~~~text
Hash
  Buckets: 65536  Batches: 8  Memory Usage: 2048kB
  Buffers: shared hit=700 read=150
  Buffers: temp read=900 written=920
~~~

A hash node with `Batches` greater than 1 indicates partitioning into multiple batches; `temp read`/`written` confirms intermediate data spilled to temporary files. Inspect both the `Hash Join` and `Hash` nodes to see which side built the table, actual row counts, and input size.

A single-batch hash operation does not guarantee everything is optimal—it can still burn substantial CPU or allocate a huge hash table. Conversely, multi-batch execution can be a valid strategy when datasets legitimately exceed RAM budgets; evaluate cost against latency targets.

### 5.3. Hash Aggregate and Grouped Data

`GROUP BY` may use hash aggregation or sort-based aggregation depending on the optimizer and DBMS. When group counts or input sizes are large, hash aggregation can overflow memory and generate temporary I/O.

When analyzing, check:

- Input row count entering the aggregate.
- Actual number of output groups.
- Optimizer's estimated number of groups.
- Memory usage and batch count.
- Temporary blocks read/written.
- Whether rows can be filtered or pre-aggregated earlier.

If valid filter predicates can shrink row counts prior to aggregation while preserving semantics, that is often a strong way to reduce intermediate volume.

### 5.4. Temporary I/O Is Not Always from a Single Node

When a plan reports temporary blocks, check all Sort, Hash, HashAggregate, or other spill-capable nodes. In some cases, temporary I/O rolls up onto parent nodes or aggregate summaries; read the tree structure knowing parent stats can include child nodes.

Also distinguish query-driven temporary spills from temporary tables explicitly created by the application. Plan temp statistics and database-level temp counters can reflect multiple types of temporary activity.

## 6. Pinpointing Causes and Choosing Improvements

### 6.1. When shared read Is High

If a query reads many blocks, check:

1. Does the plan use Seq Scan, Index Scan, or Bitmap Heap Scan?
2. Are actual rows far larger than estimated rows?
3. Are filter predicates sufficiently selective?
4. Do existing indexes match filter predicates and sort order?
5. Is the query fetching unnecessary columns?
6. Does the working set exceed cache capacity, or are matching rows scattered across many pages?
7. Is read latency high at the storage layer?

A well-chosen index can cut down pages accessed, though indexes carry storage and write costs. If the query reads most of the table, sequential scanning may still be the most sensible plan.

### 6.2. When temp read/write Is High

If external sorts, multi-batch hashes, or heavy temp blocks appear, consider:

- Reducing rows prior to sort/hash with valid filter predicates.
- Selecting only necessary columns to shrink intermediate tuple width.
- Inspecting join order and cardinality estimates.
- Evaluating whether an index can satisfy `ORDER BY` or filter conditions.
- Checking whether pagination or batching can break up work while preserving semantics.
- Reviewing memory settings and concurrency before raising memory grants.

Do not assume every sort spill demands raising `work_mem`. When a query has multiple sort/hash nodes and many sessions run concurrently, total memory consumption multiplies quickly.

### 6.3. When Buffer Hits Are High Yet the Query Is Still Slow

High hits with slow runtime can stem from:

- Processing too many rows in RAM.
- Excessive nested loop iterations.
- High CPU spent evaluating expressions, joins, sorts, or aggregates.
- Waiting on locks or internal latches.
- Transmitting huge result sets over the network.
- A plan using an inefficient access path even though pages are cached.

In this scenario, inspect actual rows, loops, per-node timings, rows removed, wait events, and client-side latency. Buffer tuning will not fix computational CPU cost or lock waits.

### 6.4. When shared read Is Low Yet I/O Latency Is High

Even a small number of reads with very high latency can dominate query duration. Cross-check I/O timings, device latency, and queue depth. If DBMS metrics do not correlate with physical device metrics, OS or storage-tier caching may be involved.

Query tuning can cut read counts; upgrading storage performance reduces latency on the remaining reads. Pick the intervention after confirming which layer is the constraint.

## 7. Memory Configuration and Concurrency Limits

### 7.1. work_mem Is Not a Per-Query Total Budget

In PostgreSQL, `work_mem` sets the base memory limit per sort or hash operation before spilling to temporary files. It is not a single fixed cap per query. One query can run multiple memory-consuming operations; many sessions can run simultaneously; parallel queries can spawn multiple workers.

Consequently, actual total RAM usage can far exceed `work_mem`. Setting it too high risks memory exhaustion, OS swapping, or OOM termination.

PostgreSQL also provides related settings such as `hash_mem_multiplier` in supported versions. Exact behavior varies by version and operator. Always consult documentation for your exact version before tuning.

### 7.2. Accounting for Operators and Concurrent Sessions

A prudent budgeting approach lists:

- Maximum concurrent sessions expected at peak load.
- Number of sort/hash operations inside a typical query.
- Number of parallel workers that may run simultaneously.
- Baseline memory for DBMS shared buffers, OS page cache, and applications.
- Headroom for checkpoints, autovacuum, backups, and background jobs.

This serves as capacity budgeting and scenario modeling, not an exact formula for every case since individual operators may allocate less or more than the configured threshold. Measure actual memory consumption under representative load.

### 7.3. Spill Controls in Other DBMSs

Similar concepts exist across DBMSs with different terminology and metrics:

- **PostgreSQL:** `Sort Method`, `Disk`, `Batches`, `Memory Usage`, `temp read`/`written`, and `BUFFERS`.
- **SQL Server:** actual execution plans display sort/hash spill warnings and memory grants; `SET STATISTICS IO, TIME ON` provides logical reads, physical reads, and timings.
- **MySQL:** `EXPLAIN ANALYZE` reports actual rows, loops, and timings; Performance Schema and InnoDB metrics track temporary tables, buffer pool, and I/O. Exact details depend on version and engine.

Never equate field names across DBMSs as if they share identical definitions. Check documentation for your exact engine and version, and determine whether metrics belong to the buffer layer, OS layer, or storage device.

## 8. Execution Plan Analysis Examples

### 8.1. Scenario: Query Reading Too Many Pages

A report retrieves recent orders for a customer:

~~~sql
EXPLAIN (ANALYZE, BUFFERS)
SELECT order_id, created_at, total_amount
FROM orders
WHERE customer_id = 123
  AND created_at >= TIMESTAMP '2026-01-01 00:00:00'
ORDER BY created_at DESC
LIMIT 100;
~~~

Suppose the plan shows:

~~~text
Limit
  (actual time=320.000..321.000 rows=100 loops=1)
  Buffers: shared hit=9000 read=12000
  -> Sort
       Sort Key: created_at DESC
       Sort Method: top-N heapsort  Memory: 40kB
       -> Seq Scan on orders
            (actual time=0.050..280.000 rows=180000 loops=1)
            Filter: (customer_id = 123 AND created_at >= ...)
            Rows Removed by Filter: 2800000
            Buffers: shared hit=9000 read=12000
~~~

This is illustrative output. The query returns 100 rows, yet `Seq Scan` inspected nearly 3 million rows and read many blocks. Sort used `top-N heapsort` due to `LIMIT`, so it did not spill to disk. The primary issue here is the massive scan and filtering volume.

Investigation checks:

- Do statistics on `customer_id` and `created_at` reflect actual data distribution?
- Is there a suitable index for the predicates and sort order?
- Could a composite index leading with `customer_id` followed by `created_at` help?
- Are all selected columns truly required?
- Does the query actually need all candidate rows?

A composite index is a testable hypothesis, not a change to apply blindly from one plan inspection. Measure read performance, write overhead, index size, and post-change plans.

### 8.2. Scenario: Sort Spilling Out of Memory

Suppose a reporting query aggregates and sorts millions of rows:

~~~sql
EXPLAIN (ANALYZE, BUFFERS)
SELECT customer_id, SUM(total_amount) AS revenue
FROM orders
WHERE created_at >= TIMESTAMP '2026-01-01 00:00:00'
GROUP BY customer_id
ORDER BY revenue DESC;
~~~

A hypothetical plan might show:

~~~text
Sort
  Sort Method: external merge  Disk: 245760kB
  Buffers: shared hit=20000 read=6000
  Buffers: temp read=32000 written=32050
  -> HashAggregate
       Batches: 16  Memory Usage: 8192kB
       Buffers: shared hit=20000 read=6000
~~~

This output shows Sort spilling to disk and HashAggregate using multiple batches. Check input row counts, actual distinct customer count, estimates, filter predicates, and memory configuration.

Testable options include:

1. Updating or improving statistics if estimates are off.
2. Reducing input rows with valid filter predicates.
3. Evaluating data organization or indexes supporting the range filter.
4. Assessing sort/hash memory under realistic concurrency.
5. Testing one controlled change in staging and comparing temp I/O, latency, and memory.

Avoid raising `work_mem` blindly until temp files disappear. Under high concurrency, total RAM impact can be far worse than the benefit of eliminating spills.

### 8.3. Scenario: High Buffer Hits Yet High CPU

A query reads cached tables yet processes massive numbers of rows through expressions or joins. The plan shows high `shared hit` and minimal `shared read`, while execution time remains high.

In this case, inspect:

- Actual rows and loops on each node.
- Rows removed after scans.
- Join methods and join order.
- Functions or expressions evaluated over many rows.
- Whether in-memory sorts/hashes consume heavy CPU.
- Session CPU time and wait events.

If all blocks are already cached, adding RAM or growing cache size will not help. Reduce rows processed, improve the plan, or optimize expressions and joins.

## 9. Workflow for Reading and Verifying Execution Metrics

A repeatable workflow:

1. **Select a representative query:** record fingerprint, parameters, transaction type, and execution frequency.
2. **Record baseline metrics:** capture latency, throughput, p50/p95/p99, error counts, and load level.
3. **Capture the actual plan:** run `EXPLAIN ANALYZE` with `BUFFERS` in an appropriate environment.
4. **Trace from root down to costly nodes:** inspect actual rows, loops, buffers, temp I/O, and timings.
5. **Compare estimates vs. actuals:** spot cardinality discrepancies skewing join choices or memory sizing.
6. **Classify I/O:** separate shared hit/read, temp read/write, and I/O timing; cross-check OS and storage hardware.
7. **State a hypothesis:** e.g., excessive block scan, sort spill from large input, or multi-batch hash from underestimation.
8. **Apply one controlled change:** adjust SQL, indexes, statistics, or configuration in a test scope.
9. **Re-measure under comparable load:** keep dataset, parameters, cache state, concurrency, and measurement window consistent.
10. **Verify side effects:** check write overhead, total memory, temp I/O of other queries, locking, and data correctness.

### 9.1. Sample Query for pg_stat_statements

If `pg_stat_statements` is installed and configured, you can inspect statements with high block reads or temporary I/O:

~~~sql
SELECT
    calls,
    shared_blks_hit,
    shared_blks_read,
    temp_blks_read,
    temp_blks_written,
    blk_read_time,
    blk_write_time,
    left(query, 160) AS query_sample
FROM pg_stat_statements
ORDER BY (shared_blks_read + temp_blks_read + temp_blks_written) DESC
LIMIT 20;
~~~

These counters are cumulative statistics over the extension's tracking window, not single-execution measurements. Check call counts and observation duration; a statement executed very frequently can accumulate high block totals even if each individual call is relatively light.

Read/write timings depend on I/O timing tracking settings. Verify your exact PostgreSQL version and extension status before interpreting columns.

### 9.2. Checking Temporary Files at the Database Level

PostgreSQL tracks database-level temporary file statistics in relevant stats views. Example:

~~~sql
SELECT
    datname,
    temp_files,
    pg_size_pretty(temp_bytes) AS temp_data
FROM pg_stat_database
ORDER BY temp_bytes DESC;
~~~

`temp_files` and `temp_bytes` are cumulative per-database counters. They identify which database generates heavy temporary data over the tracking window, though they do not pinpoint individual queries. Correlate them with `pg_stat_statements`, execution plans, and workload timestamps.

Newer PostgreSQL versions also provide `pg_stat_io` with granular I/O metrics by backend type, object, and context. Structure and columns vary by version; consult version-specific documentation.

## 10. Common Mistakes When Analyzing Buffers and Spills

**Equating `shared read` with physical disk reads.**  
`shared read` shows the DBMS had to load blocks into shared buffers. The OS or storage layer may serve them from cache. Cross-check I/O timing and device telemetry.

**Assuming high buffer hits mean a fast query.**  
A query can still process too many rows, burn CPU, wait on locks, or transfer large payloads.

**Summing buffer counts across all plan nodes.**  
PostgreSQL parent node buffer metrics include child node activity. Summing all nodes double-counts work.

**Looking solely at returned row counts.**  
A query returning 100 rows may have scanned millions. Check actual rows, rows removed, loops, and buffer usage.

**Raising `work_mem` immediately upon seeing temp I/O.**  
Check cardinality, input rows, intermediate data width, and concurrency. Unbounded memory increases risk RAM exhaustion.

**Inspecting a Sort node while ignoring its input.**  
Sort spills often result from feeding too many rows or columns into the sort. Trimming input often helps more than raising memory.

**Ignoring loop counts.**  
An inner scan may read few blocks per call yet get invoked thousands of times by a nested loop. Evaluate loops alongside buffers and actual rows.

**Comparing two plans with different cache and load states.**  
Buffer hits/reads and timings shift with cache residency, background tasks, and concurrency. Document before/after conditions clearly.

**Running `EXPLAIN ANALYZE` carelessly on production write statements.**  
`EXPLAIN ANALYZE` actually executes the statement. Use an appropriate test environment and understand triggers, sequences, and side effects.

## 11. Analysis Reporting Template

A concise, evidence-backed report can include:

| Item | Details to Record |
|---|---|
| Query | Fingerprint, representative parameters, business purpose |
| Environment | DBMS/version, configuration, dataset size |
| Workload | Read/write ratio, concurrency level, measurement window |
| Plan | Scan/join/sort/aggregate operators, estimated vs. actual rows, loops |
| Buffers | Shared hit/read/dirtied/written, local and temp blocks |
| I/O | I/O timing, device latency, IOPS, throughput, queue depth |
| Memory spill | Sort method, Disk size, hash batches, temp read/write |
| Conclusion | Evidence-backed bottleneck, remaining open hypotheses |
| Change | SQL, index, statistics, or configuration tested |
| Outcome | Latency, throughput, errors, buffers, temp I/O, and side effects |

Example of a well-grounded conclusion:

“The reporting query returns few rows, yet `Seq Scan` processed nearly three million rows and read 20,000 shared blocks. Actual rows diverge widely from estimates. Sort used `top-N heapsort`, so no sort spill occurred in this run. Inspect statistics and composite index suitability for the filter predicates before altering memory settings.”

Or:

“The aggregation query exhibits multi-batch `HashAggregate` and `external merge` Sort; temporary blocks rise alongside p95 latency under concurrent load. This confirms intermediate operations are spilling to temporary I/O. Inspect cardinality, group counts, row width, and total RAM budget across concurrency before adjusting `work_mem`.”

A strong report separates observed data from hypotheses and recommendations. This lets teammates verify conclusions independently rather than relying on guesswork.

## 12. Conclusion

Buffer and temporary I/O metrics in execution plans reveal which storage and memory tiers data traversed and whether intermediate operators overflowed RAM. `shared hit`/`read` reflect shared buffer activity; `temp read`/`written`, sort method, and hash batches expose temporary data spills; I/O timing and OS telemetry evaluate storage-layer latency.

For accurate diagnosis, read actual rows, loops, buffer counts, and tree structure together. Never equate `shared read` with physical disk reads, never double-count parent/child buffers, and never raise memory blindly just because a spill appears. Pinpoint root causes from execution evidence, apply targeted adjustments to SQL, indexes, statistics, or configuration, and re-measure under equivalent workload and concurrency.

## Self-Check Questions

1. How do `shared hit` and `shared read` differ in PostgreSQL?
2. Why does `shared read` not prove a storage device performed a physical disk read?
3. What do `dirtied` and `written` indicate, and why do they not represent all write activity in the system?
4. In which types of operations can `temp read`/`write` appear?
5. Why should you not sum buffer counts across every node in a PostgreSQL execution plan?
6. A query returns 100 rows yet shows millions for `Rows Removed by Filter`. What would you inspect?
7. What issue do `Sort Method: external merge` and a high `Hash Batches` count suggest?
8. Why can increasing `work_mem` create memory pressure when many queries run concurrently?
9. If buffer hits are high yet execution time remains slow, what causes should you check?
10. Describe how to combine `EXPLAIN ANALYZE`, `pg_stat_statements`, and device metrics to validate an I/O hypothesis.

An optimization is verified when repeated measurements show improved latency or throughput, temporary I/O and accessed block counts move in the expected direction, the system remains stable under load, and data correctness is preserved.
