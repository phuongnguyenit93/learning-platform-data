# Sort and join spills to disk and how to diagnose them

When a query needs to sort many rows or join two large datasets, the DBMS typically uses working memory to hold intermediate data. If the data volume exceeds the budget allocated to the operation, the DBMS may split the data into pieces, write them temporarily to disk, and read them back to finish. This phenomenon is called spill to disk, sort spill, or hash spill. It increases latency, I/O, and pressure on temporary storage, especially when many queries run concurrently.

In the **Memory and Caching** chapter of the **DATABASE_PERFORMANCE** module, this lesson guides you through recognizing sort and join spills, understanding memory allocation mechanisms, reading execution plans, and tracing root causes. The **DATABASE_PERFORMANCE** module trains a methodology for optimizing database performance based on workload measurement, execution plans, statistics, and data access mechanisms; its content covers index design, SQL improvement, identifying transaction contention, I/O bottlenecks, memory, and post-tuning verification. Diagnosing spills requires combining plans, cardinality, row width, statistics, memory grants, and actual I/O metrics.

## 1. What is a spill?

Operators such as SORT, HASH JOIN, HASH AGGREGATE, or DISTINCT may need to retain large amounts of intermediate data. The DBMS estimates the required memory and allocates a budget according to configuration, current load, and resource limits.

If actual data exceeds usable memory, the operator can switch to an out-of-memory algorithm:

- SORT divides data into sorted runs in memory, writes the runs to temporary space, and merges them to produce ordered output.
- HASH JOIN partitions the inputs into multiple partitions or batches, writes portions to temporary space, and processes them batch by batch.
- HASH AGGREGATE may partition groups or switch strategies when the hash table does not fit in memory.
- Several other operators can also create worktables or temporary data when limits are exceeded.

Spilling is a mechanism that lets a query still complete when data does not fit in memory, not necessarily an error. However, writing and reading temporary data adds I/O, which can make the query much slower than purely in-memory execution.

Distinguish three concepts:

- **Buffer cache:** stores data and index pages to reduce reads from storage.
- **Query execution memory:** working memory for sorts, hashes, and intermediate operators.
- **Temporary storage:** space for storing temporary data when operations spill or create temporary objects.

Increasing the buffer cache does not automatically give sorts or hashes more working memory. Conversely, increasing memory per operator can reduce remaining cache or create RAM pressure when many queries run concurrently.

## 2. How does a sort spill work?

A query using ORDER BY may need to sort the entire result set if no access path already provides the required order.

~~~sql
SELECT order_id, created_at, total
FROM orders
WHERE tenant_id = :tenant_id
ORDER BY created_at DESC, order_id DESC;
~~~

If the DBMS must read millions of rows and sort them, it can use memory for sorting. When data exceeds the budget, an external sort algorithm creates sorted runs and writes them to temporary space. Then the system merges the runs to produce the final order.

Common signs:

- Sort method is external merge or an equivalent out-of-memory strategy.
- The plan reports disk or temp space usage.
- The number of merge passes increases.
- Temp reads/writes rise noticeably.
- Duration of the sort operator is large compared to the rest of the plan.

Not every ORDER BY causes a spill. If an index has a matching order and the filter uses an index prefix, the DBMS may read data in the needed order. If the query only retrieves the top few rows, a top-N strategy can retain far less data than a full sort, depending on the DBMS and plan.

### 2.1. Why is a sort larger than expected?

A sort must hold sort keys and usually the columns needed to return rows. Data width strongly affects memory usage. If the query selects many wide columns such as JSON, TEXT, BLOB, or long payloads, intermediate data can be much larger than row count alone suggests.

Common causes:

- Filter predicates return more rows than estimated.
- Query sorts on many columns or expressions.
- Intermediate rows are wide due to selecting many columns.
- A JOIN creates fan-out before the sort.
- DISTINCT or GROUP BY introduces additional sort steps.
- No index supports the ordering.
- Skewed data distribution or parameters altering cardinality.

Look at both row count and row width. One million narrow rows and one million rows carrying wide columns have vastly different memory requirements.

## 3. How does a hash join spill work?

A hash join usually builds a hash table from one input (the build side), then probes it with rows from the other input (the probe side). If the hash table fits in memory, the join can proceed efficiently without sorting either side.

~~~sql
SELECT o.order_id, c.customer_name
FROM orders AS o
JOIN customers AS c
  ON c.customer_id = o.customer_id
WHERE o.created_at >= :start_time
  AND o.created_at < :end_time;
~~~

Depending on cardinality and cost, the optimizer picks the build and probe sides. If the build side is larger than expected or each row carries lots of data, the hash table can exceed the budget. The DBMS may split data into multiple batches, write part to temp storage, and process batch by batch.

Signs in the plan:

- Hash batch count is greater than one or rises with load.
- Presence of spill level, spilled bytes, or temp I/O.
- Hash join consumes significant memory.
- Actual build rows far exceed estimated rows.
- Wait time reading/writing temporary space increases.

A multi-batch hash join does not automatically prove the query is badly written. It indicates the dataset to process exceeds in-memory capacity under the configuration and budget at that moment. Determine why the dataset is large: insufficient filtering, stale statistics, poor join order, wide rows, or low allocated memory.

## 4. Distinguishing spills from other causes of slowness

A slow query is not necessarily caused by spilling. Distinguish:

| Symptom | Primary indicators | Investigation direction |
|---|---|---|
| Sort/hash spill | Temp reads/writes, external sort, hash batches, or spill warnings | Memory grants, cardinality, row width, temp I/O |
| Buffer cache miss | Heavy page reads from storage, dropping cache hits | Working set, index/table access, storage latency |
| Lock contention | Lock waits, blocking chains, long-held transaction locks | Transactions, isolation, concurrent access |
| CPU-bound | High CPU, low I/O wait, expensive compute operators | Expressions, row count, algorithms, parallelism |
| Storage-bound | High I/O latency, deep queues, throttled throughput | Storage, scan volume, temp I/O |
| Network-bound | Long result transfer time, slow client reads | Rows/columns returned, fetch size, network |
| Estimate error | Large gap between estimated rows and actual rows | Statistics, skew, parameter sensitivity |

A minor spill may not matter if the query still meets latency targets. Conversely, repeated spills on critical queries can spike p95/p99 and cause contention on temporary storage. Judge by actual impact, not merely by the presence of a warning.

## 5. Memory grants and query memory budgets

Many DBMSs allocate memory for sort/hash operations. The budget may be calculated from estimated rows, row width, algorithm, parallel threads, and system-wide limits.

Understand three boundaries:

1. **Configuration limit:** maximum or parameter setting an operation is allowed to use.
2. **Memory grant/work area:** memory actually allocated to the query or operator.
3. **Actual memory used:** memory the operator actually needs when running against real data.

A low grant can cause spills even when the machine has free RAM, because the DBMS caps allowable allocations to protect the whole system. An overly large grant can also cause issues: concurrent queries wait for grants or consume most of RAM.

Do not raise global limits just because one query spills. Identify which queries need memory, concurrent query count, and impact on caches, the OS, and other services.

## 6. Cardinality estimates affect memory grants

The optimizer typically estimates row counts and data width before execution. These estimates affect join algorithm choice, hash join build side, hash table size, memory grant, intermediate row counts, and index vs. scan decisions.

If estimated rows are several times lower than actual rows, the DBMS may allocate less memory than required and cause spills. If estimated rows are higher than actual, the grant may be too large, reducing concurrency.

Common causes of misestimates include:

- Statistics stale after bulk loads or large data changes.
- Histograms failing to capture frequent or rare values.
- Correlated columns where the optimizer assumes independence.
- Skew across tenants or partitions.
- Different parameter values yielding different cardinalities.
- Expressions or type conversions hindering optimizer estimation.

Find the first step where estimated rows diverge significantly from actual rows. If the discrepancy starts at a scan/filter, fixing statistics or predicates there can improve the whole plan instead of merely boosting the memory grant at the final spilling operator.
## 7. Row width and intermediate datasets

A query can build unnecessarily wide intermediate rows. If you only need order_id to join with another table, yet the query carries along JSON payloads, long notes, and many descriptive columns, sort/hash operators must hold far more data.

Ways to reduce row width:

- Select only columns actually needed at each step.
- Push projections down before sorts/hashes when semantics permit.
- Filter early to reduce row count.
- Avoid JOINs creating fan-out prior to aggregation.
- Aggregate to the right grain before joining if the result requires aggregated granularity.
- Omit LOB or large payload columns from sort keys if unneeded.
- Use EXISTS when only checking existence.

For example, instead of joining all order_items rows with products just to retrieve order_ids, check existence:

~~~sql
SELECT o.order_id
FROM orders AS o
WHERE EXISTS (
    SELECT 1
    FROM order_items AS oi
    WHERE oi.order_id = o.order_id
);
~~~

The optimizer can implement this as a semi-join, avoiding materializing every child row combination when the query only needs to know at least one line item exists.

Reducing row counts and row widths is usually more sustainable than adding memory. It reduces RAM, temp I/O, and data transferred between operators.

## 8. Optimize sorts before adding memory

When you detect a sort spill, check whether the sort is truly necessary.

- Does the query strictly require ORDER BY?
- Can an index supply the needed order?
- Can filter predicates use an index prefix?
- Can top-N or LIMIT avoid a full sort?
- Does DISTINCT or GROUP BY trigger an unnecessary sort?
- Does the sort happen after a JOIN that increases fan-out?
- Can columns or rows be reduced before sorting?

Example:

~~~sql
SELECT order_id, created_at
FROM orders
WHERE tenant_id = :tenant_id
ORDER BY created_at DESC
LIMIT 100;
~~~

A suitable index such as (tenant_id, created_at DESC) can seek to the tenant slice and read 100 rows in order instead of sorting the tenant's entire order set. Actual eligibility depends on the DBMS, data distribution, and plan.

Do not create an index solely to eliminate a minor sort if index maintenance costs outweigh the benefit. Measure pages read, rows returned, and impact on INSERT/UPDATE/DELETE.

## 9. Optimizing hash joins and hash aggregates

When hash spills occur, check:

- Was the build side chosen correctly based on actual cardinality?
- Can inputs be filtered before building the hash table?
- Are unnecessary columns being carried in hash rows?
- Do join keys have compatible data types?
- Do statistics and histograms reflect actual distributions?
- Can join order be changed or inputs pre-aggregated?
- Are multiple hash operations competing for memory simultaneously?
- Is the query running in parallel with many workers multiplying total memory?

If a large table joins with a small key set, filtering or deduplicating the key set before joining can shrink the hash table. If the query only checks existence, EXISTS/semi-join can avoid materializing every matching pair.

Do not force join algorithms with hints based on a single measurement. A hash join that spills at low load may behave differently when cache is warm or data changes. Test across multiple parameter sets and concurrent loads.

## 10. Diagnosing on PostgreSQL

PostgreSQL provides information about sort methods, hash batches, and temporary blocks in plans and statistics.

### 10.1. EXPLAIN ANALYZE

~~~sql
EXPLAIN (ANALYZE, BUFFERS, VERBOSE)
SELECT order_id, created_at, total
FROM orders
WHERE tenant_id = 42
ORDER BY created_at DESC;
~~~

In the output, watch for:

- Sort Method: quicksort usually indicates an in-memory sort; external merge indicates sorting using temporary space.
- Disk: amount of temporary space used by the sort if reported.
- Hash: number of buckets, batches, and memory usage.
- Buffers: shared/local/temp blocks read and written.
- Actual Rows and estimated rows at each node.
- Workers planned/launched if the query runs in parallel.

EXPLAIN ANALYZE executes the statement. For write statements or queries with functions having side effects, evaluate impact and use a safe environment or transaction. Do not run analysis on production without understanding load and query behavior.

### 10.2. work_mem and hash_mem_multiplier

work_mem is the base memory budget for certain sort and hash operations, not total memory for the whole server or a single connection. One query can have multiple sort/hash operations; parallel queries can have multiple workers; many sessions can run simultaneously. Thus, increasing work_mem globally can multiply total memory demand across operations and concurrency.

PostgreSQL provides hash_mem_multiplier to adjust the memory limit for hash operations relative to work_mem. Defaults and behavior depend on version. Consult documentation for your version and measure before changing.

You can test a dedicated value for a session or transaction once you confirm a query needs extra memory, while accounting for operator counts and concurrent queries. Do not set a huge work_mem for all connections just to handle one rare query.

### 10.3. Tracking temporary files and statistics

PostgreSQL observability tools:

- log_temp_files can log temporary files exceeding a configured threshold.
- pg_stat_database provides temp_files and temp_bytes per database.
- pg_stat_statements, when enabled and configured appropriately, can provide temp_blks_read and temp_blks_written per query.
- EXPLAIN (ANALYZE, BUFFERS) helps pinpoint the node generating temp I/O.

Statistical counters typically accumulate since the last reset. Record reset timestamps and compare over equivalent intervals. Rising total temp_bytes does not by itself point to the offending query; correlate with query fingerprints or logs.

## 11. Diagnosing on SQL Server

SQL Server issues memory grants to queries needing sorts/hashes. Actual execution plans show requested, granted, and used memory grants, along with operator spill warnings.

Check:

- Sort Warning or Hash Warning in the execution plan.
- Spill level and pages/bytes written to tempdb if reported.
- Requested memory, granted memory, and max used memory.
- Estimated rows versus actual rows.
- Memory grant waits and other queries holding grants.
- Tempdb data file I/O, capacity, and contention.

Newer SQL Server versions can support memory grant feedback to adjust grants for subsequent executions. Features, limits, and behavior depend on version, compatibility level, and query shape. Do not treat memory grant feedback as a substitute for fixing cardinality estimates or shrinking intermediate data.

If a query has a large grant but uses only a small fraction, it can force other queries to wait for memory. If the grant is small, sorts/hashes can spill. Inspect both memory grants and concurrency instead of focusing solely on one statement.

## 12. Diagnosing on MySQL

MySQL can use memory for sorts and internal temporary tables, then move certain operations to temporary storage when exceeding limits or when data types are unsuitable for in-memory storage.

Useful diagnostic sources depending on version:

- EXPLAIN and EXPLAIN ANALYZE to inspect iterators, actual rows, and timing.
- SHOW SESSION STATUS or SHOW GLOBAL STATUS with variables such as Created_tmp_tables, Created_tmp_disk_tables, Sort_merge_passes, and Sort_rows.
- Performance Schema to link activity to statements and waits.
- TempTable, tmp_table_size, max_heap_table_size, or related settings depending on version.

Created_tmp_disk_tables does not indicate every form of sort spill; it reflects internal temporary tables written to disk per MySQL's definition. Sort_merge_passes relates to filesort merge passes. Read documentation for your exact version and avoid lumping all counters into one generic spill metric.

If temporary tables move to disk, check intermediate result size, column types, wide columns, and configuration limits. If filesort performs many merge passes, check row count, sort key width, and opportunities to use index ordering.

## 13. Diagnosing on Oracle

Oracle uses PGA work areas for operations such as sorts, hash joins, and bitmap operations. A work area can execute in optimal, one-pass, or multi-pass mode depending on available memory and data volume.

Commonly used views and tools:

- V$SQL_WORKAREA and V$SQL_WORKAREA_ACTIVE to observe work areas.
- V$SQL_PLAN or actual execution plans to inspect operators.
- SQL Monitor in supported environments and versions.
- Temp usage statistics and wait events related to direct path read/write temp.

If a work area runs one-pass or multi-pass, the operation must use the TEMP tablespace. Multi-pass can often increase I/O and duration substantially. Check PGA target/limit, concurrent usage, and instance resource limits.

Do not raise PGA_AGGREGATE_TARGET or PGA limits based on a single SQL statement. Such changes affect the entire instance and can create memory pressure. Review the overall workload, concurrently active work areas, and resource management policies.
## 14. Temp storage can become a new bottleneck

When many queries spill simultaneously, temporary storage can become an independent bottleneck. Even if each query writes only a moderate amount of data, combined temp I/O across sessions can raise latency.

Signs:

- Temp reads/writes rise at the same time p95/p99 spikes.
- High I/O latency on the temp volume.
- Rapid space growth in tempdb or the TEMP tablespace.
- Queries that did not spill previously begin spilling when concurrency rises.
- Sort/hash waits or memory grant waits increase.
- Other workloads slow down even without running large sorts themselves.

Distinguish temp I/O from data I/O. A query may read few table pages yet write gigabytes to temporary storage. Looking only at logical reads or buffer cache hits will miss the root cause.

Monitor capacity, throughput, latency, queue depth, and temp space limits. Ensure temporary space has adequate capacity, but do not treat expanding temp storage as a root fix for queries generating oversized intermediate data.

## 15. Impact of concurrency and parallelism

The memory budget granted to an operator must be viewed in system-wide context. If 20 queries simultaneously run large sorts, total demand can exceed RAM even if each query runs fine alone.

Parallel execution can also increase how many operations or workers use memory. Some DBMSs split grants across workers; some configurations or operators can multiply usage by worker count. Do not assume a parallel query's memory grant equals a single-threaded query's.

When investigating, compare:

- A query running alone vs. the same query under real concurrency.
- Requested/granted memory vs. actually used memory.
- Planned vs. launched worker counts.
- Total temp I/O over time.
- Wait time for memory allocation.
- Other queries running concurrently.
- CPU saturation and storage queues.

If spills appear only under high concurrency, raising per-query memory can worsen the situation. You may need to cap concurrency, adjust workload scheduling, shrink query size, or tune priority queries.

## 16. Systematic diagnostic workflow

When you detect a sort or hash spill, proceed in order:

1. **Identify the query:** capture query fingerprint, parameters, frequency, and user impact.
2. **Confirm the spill:** use actual plans, logs, or engine stats to identify the node, temp I/O volume, and time.
3. **Find the first discrepancy:** compare estimated rows against actual rows from the first scan/filter down to the spilling node.
4. **Check row width:** inspect wide columns, payloads, expressions, and columns carried through operators.
5. **Check ordering and fan-out:** determine whether JOIN, GROUP BY, DISTINCT, or ORDER BY builds a large intermediate set.
6. **Check statistics:** inspect update timestamps, histograms, skew, and column correlations.
7. **Check memory grants/work areas:** requested, granted, used, and configuration limits.
8. **Check concurrency:** concurrent queries, workers, and memory grant waits.
9. **Check temp storage:** reads/writes, latency, queues, and capacity.
10. **Form a hypothesis:** state clearly which change will reduce rows, shrink width, avoid sorts, or raise grants safely.
11. **Test:** use representative data, parameters, and load; save before/after plans.
12. **Re-measure:** p50/p95/p99, CPU, I/O, temp bytes, and impact on other workloads.
13. **Monitor:** check whether spills recur under other parameter sets or load cycles.

Do not begin by raising every memory limit. First identify the spilling node and why it needs so much data.

## 17. Remediation priority order

### 17.1. Reduce rows before the operator

- Push valid filter predicates closer to source tables.
- Use sargable date/range predicates instead of functions on columns.
- Remove unnecessary JOINs.
- Use EXISTS when only checking existence.
- Pre-aggregate before joining if grain allows.
- Check partition pruning.

Reducing row counts typically shrinks sorts/hashes and can eliminate spills without adding memory.

### 17.2. Reduce row width

- Select only needed columns.
- Avoid carrying LOBs or JSON through sorts/hashes unnecessarily.
- Avoid keeping wide columns on the hash build side.
- Separate key retrieval from payload retrieval if doing so cuts intermediate data dramatically.

### 17.3. Improve access paths

- Create or adjust indexes to support ORDER BY when the workload proves a net benefit.
- Order index columns to match filter and join predicates.
- Check whether covering indexes make indexes overly wide.
- Evaluate index access vs. sequential scans using actual plans.

### 17.4. Fix statistics and estimates

- Update statistics after bulk loads or major data changes.
- Inspect histograms for common/rare values.
- Inspect multi-column statistics when correlations exist.
- Check for parameter-sensitive plans.
- Ensure statistics on partitions or temporary tables are appropriate.

### 17.5. Adjust memory in a controlled way

Only after understanding the query and workload should you consider increasing memory for a specific operation or query. Evaluate concurrent queries, sort/hash operation counts, workers, remaining RAM, and impact on cache.

### 17.6. Ensure adequate temp storage

If spills are unavoidable for a legitimate workload, ensure temporary storage has enough capacity and appropriate I/O performance. This is an operational safeguard to keep load handling stable, not a replacement for optimizing cardinality and intermediate data.

## 18. Example: hash join and sort spilling together

Suppose a report fetches completed orders for a tenant, joins with customers and order line items, and sorts by total value:

~~~sql
SELECT
    o.order_id,
    c.customer_name,
    SUM(oi.quantity * oi.unit_price) AS item_total
FROM orders AS o
JOIN customers AS c
  ON c.customer_id = o.customer_id
JOIN order_items AS oi
  ON oi.order_id = o.order_id
WHERE o.tenant_id = :tenant_id
  AND o.status = 'COMPLETED'
  AND o.created_at >= :start_time
  AND o.created_at < :end_time
GROUP BY o.order_id, c.customer_name
ORDER BY item_total DESC
LIMIT 100;
~~~

The plan shows:

- The filter on orders estimates 20,000 rows but actually returns 900,000 rows.
- Hash join with order_items generates a large row volume.
- Hash aggregate needs multiple batches and writes to temp.
- Final sort uses external merge and writes additional temp data.

Do not immediately increase memory for both hash and sort. Investigate in steps:

**Step 1: Check cardinality.** The discrepancy starts at the orders filter. Inspect statistics on tenant_id, status, created_at, and per-tenant distribution. If data is new or heavily skewed, update statistics appropriately.

**Step 2: Shrink the orders set.** Verify time and tenant predicates apply early. Check partition pruning if the table is partitioned by created_at. Evaluate an index on (tenant_id, status, created_at) against the workload and write ratio.

**Step 3: Check fan-out.** order_items has multiple rows per order. The query needs totals per order, so you can aggregate order_items by order_id before joining, after narrowing the qualifying orders set.

**Step 4: Reduce width.** Keep only order_id, customer_id, quantity, and unit_price during summation; avoid dragging unneeded payloads through hashes/sorts.

**Step 5: Inspect the final sort.** When taking top 100 by item_total, the optimizer may use a top-N strategy, though it still must compute sums for qualifying orders. Check whether the plan sorts the full result or uses top-N, and check intermediate data volume.

**Step 6: Re-measure under concurrency.** Compare temp bytes, hash batches, sort method, CPU, I/O, p95/p99, and other queries. If a minor spill remains yet the query meets targets without bottlenecking temp storage, that may be acceptable instead of increasing system-wide memory.

This example shows spilling is a symptom at the end of a causal chain. Fixing cardinality and shrinking intermediate data can resolve hash spills, sort spills, and I/O volume together.

## 19. Common mistakes

- **Immediately increasing work_mem or memory grants globally.** Can push total RAM demand past limits under concurrent queries.
- **Confusing buffer cache with query work memory.** The two memory types serve different purposes.
- **Inspecting only the final spilling node.** Cardinality errors often begin at an earlier scan/filter.
- **Ignoring row width.** Wide columns bloat hash tables and sort runs.
- **Creating an index for every ORDER BY.** Indexes raise write costs and are not always cheaper than sorting.
- **Forcing join algorithms with hints.** May help one parameter set while regressing another.
- **Assuming temp I/O is just buffer cache misses.** Spills can write huge temporary data even when data reads are low.
- **Measuring only a standalone query.** Spills and memory waits often appear only as concurrency rises.
- **Skipping statistics updates after bulk loads.** The optimizer may size grants from estimates that are far too low or too high.
- **Only expanding temp storage.** More space does not reduce redundant work or unnecessary I/O.
- **Treating every spill as a bug to eliminate.** A small spill can be reasonable when avoiding it costs more than the benefit.
- **Failing to measure the full workload after tuning.** Making one query faster can starve other queries of memory or cache.

## 20. Checklist for diagnosing sort/hash spills

- [ ] Identified query fingerprint, parameters, and user impact.
- [ ] Confirmed the spilling node using actual plans, logs, or appropriate stats.
- [ ] Recorded temp reads/writes or spilled bytes.
- [ ] Compared estimated rows against actual rows at each step.
- [ ] Located the first step with a major cardinality discrepancy.
- [ ] Checked row width, wide columns, and intermediate data.
- [ ] Checked JOIN fan-out, GROUP BY, DISTINCT, and ORDER BY.
- [ ] Checked early filtering, pre-aggregation, and partition pruning opportunities.
- [ ] Checked whether an index can provide the required order or a better access path.
- [ ] Checked statistics, histograms, skew, and parameter sensitivity.
- [ ] Checked requested/granted/used memory or work areas.
- [ ] Measured concurrency, parallel workers, and memory grant waits.
- [ ] Checked temp storage latency, throughput, queues, and capacity.
- [ ] Tested changes one hypothesis at a time and saved before/after plans.
- [ ] Measured p50/p95/p99, CPU, I/O, temp bytes, and impact on other workloads.
- [ ] Determined whether any remaining spill is acceptable under SLOs.

## 21. Key principles to remember

Sort or hash spills occur when intermediate data exceeds the memory budget allocated to the operation and the DBMS must use temporary storage. Spills can increase I/O and latency, yet the root cause usually involves cardinality estimates, row width, fan-out, missing early filters, statistics, or memory grants under concurrent load.

Confirm spills with plans and temp I/O metrics, locate the first step with misestimates, and reduce row count and width before considering memory increases. Evaluate concurrency, parallelism, temp storage, and impact on other queries. After each adjustment, compare results and p95/p99 on a representative workload. The goal is bringing queries to stable, appropriate resource levels—not eliminating every spill via unbounded memory allocation.
