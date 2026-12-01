# Full Table Scans and When Sequential Scans Are Beneficial

In the **Access Paths** chapter of the **DATABASE_PERFORMANCE** module, it is important to understand that the optimizer chooses how to read data based on expected work rather than always preferring an index. A *full table scan* or *sequential scan* can be a fast and stable choice when a query needs most of the data, the table is small, or the cost of accessing individual rows via an index exceeds the cost of reading consecutive pages.

The goal of database performance tuning is to reduce the total cost of serving the workload: pages read, CPU spent filtering and processing, intermediate memory, I/O wait time, and impact on other queries. Therefore, seeing `Seq Scan`, `Table Scan`, or `TABLE ACCESS FULL` in an execution plan is not enough to conclude a query has a problem. You must compare filter predicates, actual row counts, pages read, data width, cache state, and concurrent load.

## 1. What Is a Full Table Scan?

A full table scan is a method of sequentially reading the data portions of a table to find rows matching a condition or to process the entire dataset. Operator names and storage organizations vary by DBMS:

| DBMS | Common plan name | General meaning |
|---|---|---|
| PostgreSQL | `Seq Scan`, `Parallel Seq Scan` | Sequentially reads heap pages; may use multiple parallel workers |
| MySQL/InnoDB | `type = ALL` in `EXPLAIN`; full table scan | Reads the entire table. In InnoDB, table data is organized as a clustered index, usually the primary key if one exists |
| SQL Server | `Table Scan`, `Clustered Index Scan` | Reads the entire heap or the entire leaf level of a clustered index |
| Oracle Database | `TABLE ACCESS FULL` | Reads blocks of the table segment; may use multiblock I/O and direct path depending on conditions |

These operators are not strictly identical in storage organization or physical read mechanics. What they share is a read scope covering the entire table or corresponding data structure, rather than locating a small region via an index lookup.

Sequential scans often take advantage of reading multiple consecutive blocks, read-ahead, caching, and batch processing. However, you should not assume every scan reads only a single contiguous range of physical blocks on the device. Page layout, fragmentation level, partitioning, caching, and the storage layer all affect the actual read path.

## 2. Why Sequential Scans Are Sometimes Faster Than Indexes

An index helps locate needed rows without inspecting the whole table. Yet after finding the keys, the DBMS may still have to access data pages to retrieve the missing columns. If a query needs many rows, these page accesses can generate substantial, scattered I/O.

Compare the two execution approaches:

- **Using an index:** search for keys in the index tree, identify matching rows, and potentially read additional table pages to fetch missing columns. If results are spread across many pages, numerous data accesses can occur.
- **Sequential scan:** read table pages over a broad range, evaluate filter predicates on each row, and keep matching results. Each page can be processed once during the scan.

Suppose the `orders` table has 10 million rows. A reporting query aggregates revenue for a common status, matching 7 million rows and reading multiple columns. An index that does not cover those columns can lead to reading the index and then revisiting the table repeatedly. A sequential table scan can read pages in a single pass, filter data, and compute the sum at lower cost.

Conversely, if a query looks up a single order by primary key and returns only one row, scanning the entire table does an enormous amount of wasted work. When few rows are needed and a suitable index exists, an index seek or index lookup is usually more efficient.

### 2.1. An Intuitive Cost Model

The two choices can be illustrated simply as follows:

\[
C_{scan} \approx C_{read\ all\ pages} + C_{filter\ all\ rows}
\]

\[
C_{index} \approx C_{traverse\ index} + C_{read\ matching\ entries}
              + C_{fetch\ required\ rows}
\]

This is a mental model, not the exact cost formula of any specific DBMS. Optimizers also account for CPU, page counts, caching, clustering degree, parallelism, sort costs, memory, statistics, and many other factors.

As the proportion of matching rows increases, the number of data reads via an index and pages touched can grow to the point where a sequential scan is cheaper. There is no fixed selectivity threshold that applies to every table. The break-even point varies with row size, index structure, clustering degree, storage type, cache state, requested columns, and concurrent workload.

### 2.2. Scenarios Where Full Table Scans Are Typically Beneficial

| Scenario | Why a scan may be suitable |
|---|---|
| Query needs most of the rows | Reading all pages in one pass can be cheaper than many lookups via an index |
| Small table | Few pages exist; opening and traversing an index may provide no benefit |
| Period-wide aggregation reports | Queries must read large amounts of data to compute `SUM`, `COUNT`, `AVG`, or group rows |
| Index does not cover the query | Using an index may require revisiting the table to fetch many columns |
| Data read in batches | Scans can leverage read-ahead, batch processing, or parallel scans |
| Cache already holds most of the table | Reading pages from memory can be cheaper than performing numerous index accesses and lookups |
| Partition or read scope is already narrowed | Scanning within pruned partitions can be efficient even though it scans an entire partition |

A `COUNT(*)` query on a large table may need to read the entire data structure if no metadata or alternative structure satisfies the exact requirement. A monthly revenue report may also need to read most rows for that month. In these cases, a scan is not a design flaw; it may be the least expensive way to complete the work.

## 3. Factors That Decide Between Scan and Index Access

Optimizers usually combine multiple factors when selecting an access path.

### 3.1. Selectivity and Number of Rows Returned

Selectivity indicates the fraction of rows satisfying a condition. A predicate like `WHERE order_id = 123` typically has very high selectivity because it matches one row. A predicate like `WHERE status = 'OPEN'` may match most of the table if that status is common.

Actual row count matters more than looking only at the number of distinct values. Two columns with the same number of distinct values can still have very different distributions. If statistics misestimate the frequency of a common value, the optimizer may pick an inappropriate scan or index access.

### 3.2. Row Width and Number of Columns Queried

A query needing only two small columns can use a covering index to read less data. A query fetching many columns or large columns may prevent an index from covering the result. When most of a row must be read, a table scan can reduce trips back to data pages.

For example, the following query only needs columns that could reside in a suitable composite index:

```sql
SELECT order_id, created_at
FROM orders
WHERE tenant_id = 42
  AND status = 'OPEN';
```

Whereas the following query requires many additional columns:

```sql
SELECT *
FROM orders
WHERE status = 'OPEN';
```

Avoid using `SELECT *` in applications when all columns are not needed. Even so, trimming the column list alone does not guarantee the optimizer will choose index access; you must still measure on real data.

### 3.3. Clustering and Data Locality

If rows with nearby index keys also lie near each other on data pages, index access may require fewer page reads. If matching rows are scattered across many pages, index lookups can generate many random accesses. Clustering degree therefore affects the real cost of index access.

For data organized by a clustered index, such as in InnoDB or SQL Server, accessing by the clustered key behaves differently from a heap or a heap table with a secondary index. Study the storage model of your specific DBMS before inferring lookup counts.

### 3.4. Caching and Storage Type

When a table resides in the buffer pool or cache, a scan can read from RAM at low cost. When data is not in cache, read time depends on storage and parallel read capability. SSDs, NVMe drives, and distributed storage systems have different characteristics; you cannot apply a universal selectivity threshold borrowed from another environment.

Measure both warm cache and cold cache when both reflect operational conditions that must be supported. Do not flush caches or restart a shared server just to run a cold-cache test without a controlled operational plan.

### 3.5. Parallelism and Concurrent Load

Some DBMSs can split a scan into multiple parts and process them in parallel. Parallel scans can reduce elapsed time for large queries, but they increase total CPU, I/O, and resource contention. If many queries scan concurrently, overall system throughput can drop even though individual queries finish faster.

Therefore, evaluate both single-query duration and its impact on other workloads. A report running faster by using many workers is not necessarily a good choice if it slows down online transactions.

## 4. Reading Execution Plans When Encountering a Table Scan

When you see a scan in an execution plan, check the following details:

1. **Scan scope:** is it scanning the whole table, one partition, or a bounded region?
2. **Estimated rows vs. actual rows:** how many rows did the optimizer predict versus how many were actually read/retained?
3. **Rows removed by filter:** how many rows were discarded after reading? A high discard ratio may suggest the filter predicate is not leveraging an index, though it is not enough on its own to conclude the scan is wrong.
4. **Page count or logical reads:** how many blocks/pages did the scan read? Compare this against table size and an index-based plan.
5. **CPU and elapsed time:** is time spent mainly on filtering/computation or waiting on I/O?
6. **Parallelism:** how many workers were used, and is the speedup proportional to the CPU consumed?
7. **Sort, hash, and memory:** does the scan feed many rows into a sort/hash or cause spills to temporary storage?
8. **Predicate pushdown and partition pruning:** are conditions applied early at the data-read layer, or filtered only after reading large amounts of data?

### 4.1. PostgreSQL

Example inspection of an aggregation query:

```sql
EXPLAIN (ANALYZE, BUFFERS, SETTINGS)
SELECT status, COUNT(*)
FROM orders
WHERE created_at >= TIMESTAMPTZ '2026-01-01 00:00:00+07'
GROUP BY status;
```

If the plan shows `Seq Scan` or `Parallel Seq Scan`, inspect:

- `actual rows` and `Rows Removed by Filter` to see how many rows flowed through the scan and how many were filtered out.
- `Buffers: shared hit` and `shared read` to understand shared buffer activity. `shared read` does not always mean a physical device read, because the OS may serve it from the page cache.
- `Planning Time` and `Execution Time` to separate planning overhead from statement execution.
- Worker details in `Parallel Seq Scan` to evaluate parallel efficiency.

`EXPLAIN ANALYZE` actually executes the query. Run it only on safe read queries or in a test environment if the statement modifies data. You can compare against an index access alternative on an equivalent copy of the data, but do not force the planner by disabling scans in production just to prove a hypothesis.

### 4.2. MySQL/InnoDB

With MySQL, inspect `EXPLAIN` or `EXPLAIN ANALYZE` on supported versions:

```sql
EXPLAIN ANALYZE
SELECT status, COUNT(*)
FROM orders
WHERE created_at >= '2026-01-01 00:00:00'
GROUP BY status;
```

In tabular `EXPLAIN` output, `type = ALL` typically indicates a full table scan. Also inspect `rows`, `filtered`, `key`, `possible_keys`, and `Extra`. `rows` is the estimated number of rows to read; `filtered` is the estimated percentage remaining after filter conditions. In InnoDB, tables are organized as a clustered index, so a full scan typically reads the leaf pages of the clustered index. If the primary key is wide, this structure also affects scan size and cost.

`EXPLAIN ANALYZE` displays execution iterators along with actual time and row counts. Compare actual rows against estimates, and check whether time is spent in the scan or in upstream sort/aggregate operators. On versions without `EXPLAIN ANALYZE`, use `EXPLAIN` and appropriate runtime measurement tools.

### 4.3. SQL Server

In SQL Server, inspect the Actual Execution Plan to distinguish a `Table Scan` on a heap from a `Clustered Index Scan` on a clustered index. Combine with metrics:

```sql
SET STATISTICS IO ON;
SET STATISTICS TIME ON;

SELECT status, COUNT(*)
FROM dbo.orders
WHERE created_at >= '2026-01-01T00:00:00'
GROUP BY status;

SET STATISTICS IO OFF;
SET STATISTICS TIME OFF;
```

Check logical reads, physical reads, scan count, CPU time, and elapsed time. In the execution plan, inspect actual rows, estimated rows, predicates, parallelism, memory grants, and spill warnings. A `Clustered Index Scan` is not necessarily a bad choice; if the query needs most rows, reading the entire leaf level can be cheaper than a series of key lookups.

### 4.4. Oracle Database

Oracle may show `TABLE ACCESS FULL` in the execution plan. To capture actual runtime metrics, you can use `GATHER_PLAN_STATISTICS` on a test statement and view the corresponding cursor:

```sql
SELECT /*+ GATHER_PLAN_STATISTICS */
       status, COUNT(*)
FROM orders
WHERE created_at >= DATE '2026-01-01'
GROUP BY status;

SELECT *
FROM TABLE(
  DBMS_XPLAN.DISPLAY_CURSOR(
    NULL,
    NULL,
    'ALLSTATS LAST +PREDICATE +BUFFERS'
  )
);
```

Compare `E-Rows` against `A-Rows`, execution counts, buffer gets, and physical reads. Oracle can use multiblock reads and direct path reads under certain conditions. A large full table scan can be an appropriate choice for reporting or analytics, though you still need to assess its impact on I/O and other workloads.

## 5. Distinguishing Reasonable Scans from Scans Worth Investigating

Do not judge a scan solely by its operator name. The following table suggests an initial classification:

| Symptom | Possible interpretation | What to check |
|---|---|---|
| Small table, fast scan, few buffers/pages | Scan may be the optimal choice | Compare with an index path and overall overhead; usually no change needed |
| Query returns most of the table | Scan may eliminate many scattered lookups | Check columns read, I/O throughput, and parallel processing capability |
| Very large table, only a few rows returned, yet full scan | May be missing a suitable index or optimizer misestimated | Check predicates, data types, functions on columns, statistics, and available indexes |
| Estimated rows far off from actual rows | Statistics or estimation model may not reflect the data | Refresh statistics, check skew, histograms, and column correlations |
| Scan causes high I/O and affects other queries | Scan may compete for storage bandwidth or cache | Review report schedules, partition pruning, concurrency limits, and read plans |
| Scan on a small partition with good pruning | Read scope is already effectively bounded | Verify selected partitions and actual amount of data that must be read |

### 5.1. When a Scan May Be a Problem

Investigate further if a query has high selectivity yet still reads the entire table, especially when the table is large and returned data is small. Potential causes include:

- No index starts with a column matching the filter predicate.
- The filter predicate applies a function or conversion to the column, hindering index usage.
- Parameter and column data types are incompatible, causing implicit conversion.
- Stale statistics, insufficient histograms, or inaccurate cardinality estimation.
- Filter predicates are applied late instead of being pushed down to the data access layer.
- Existing indexes do not cover the required columns and projected lookup counts are too high.
- Partition pruning fails due to predicate phrasing or partition design.

For example, if `created_at` is indexed but a query writes `WHERE DATE(created_at) = '2026-01-01'`, applying a function to the column can prevent a range seek depending on the DBMS. You can rewrite it as a range predicate:

```sql
WHERE created_at >= TIMESTAMP '2026-01-01 00:00:00'
  AND created_at <  TIMESTAMP '2026-01-02 00:00:00'
```

Range predicates typically help the optimizer identify index bounds more clearly. Check datetime types, time zones, and application semantics to ensure results remain identical.

### 5.2. When a Scan Should Be Kept

A scan should likely be kept if the query needs most of the rows, the table is small, indexes do not cover the query, or the scan plan delivers better throughput. For large reports, consider running off-peak, using read replicas, partition pruning, pre-aggregation, or periodic materialized results if business requirements allow.

Do not add an index just to remove a scan operator from the plan. Every index consumes storage, increases insert/update/delete work, lengthens maintenance time, and can dilute cache memory. A new index must demonstrate net benefit across the overall read workload after accounting for write costs.

## 6. Full Table Scans in Partitioned and Large-Data Environments

A query can scan an entire selected partition without scanning the whole table. For instance, if the `orders` table is partitioned by month and a query only requests January, partition pruning can eliminate all other months. The plan still shows a scan on the selected partition, yet the volume of data read is significantly smaller.

```sql
SELECT COUNT(*)
FROM orders
WHERE created_at >= TIMESTAMP '2026-01-01 00:00:00'
  AND created_at <  TIMESTAMP '2026-02-01 00:00:00';
```

Check the list of accessed partitions in the plan and confirm the filter predicate aligns with the partition key. If the predicate cannot be used for pruning, the DBMS may have to widen the scan scope.

For large analytical datasets, some columnstore engines or systems with zone maps/min-max metadata can skip irrelevant segments or row groups. In that case, the read operation may still appear as a scan at the operator level without necessarily reading every byte of physical data. Understand the pruning, predicate pushdown, and storage format capabilities of your specific platform.

## 7. Measurement Workflow to Decide Whether to Optimize a Scan

1. **Define query requirements.** Record expected rows returned, columns to read, filter conditions, sort order, and latency targets.
2. **Inspect data size and distribution.** Review row counts, page counts, row width, value distribution, partitions, and estimated result fraction.
3. **Read the execution plan.** Identify scan scope, estimated rows, actual rows, predicates, read counts, and upstream operators.
4. **Measure resources.** Record elapsed time, CPU, logical reads, physical reads, buffer hits, I/O latency, memory, spills, and wait events.
5. **Create a baseline comparison.** If a suitable index exists, compare index access against the scan on the same dataset and parameters. Do not rely solely on optimizer cost.
6. **Repeat under controlled conditions.** Measure multiple runs, distinguishing warm/cold cache when needed, and control background tasks.
7. **Test realistic concurrency.** Evaluate throughput, p95/p99, and impact on other queries when the scan runs alongside online workloads.
8. **Choose an evidence-backed change.** You may keep the scan, create or modify an index, rewrite predicates, enable partition pruning, reduce data read, or offload reporting to a replica.
9. **Re-measure after changes.** Compare using the same parameter set, data, and load conditions; verify write and index maintenance costs as well.

### Evaluation Example

Suppose the `orders` table has 30 million rows and a query fetches `OPEN` orders for the current year:

```sql
SELECT status, SUM(total_amount)
FROM orders
WHERE created_at >= TIMESTAMP '2026-01-01 00:00:00'
GROUP BY status;
```

If 70% of rows belong to the current year, the query must read and aggregate a large share of data. A scan can be more efficient than an index range scan plus millions of lookups. If only 0.01% of rows belong to a `tenant_id` and the query needs only a few columns, index access can be better. If the table is partitioned by month, pruning can narrow the scan down to just the needed partitions.

Decisions must be grounded in actual rows, logical/physical reads, CPU, elapsed time, memory, and throughput under load. If a scan is fast in an isolated test yet causes API p99 latency to spike under concurrent execution, consider runtime limits, read replicas, or report scheduling.

## 8. Common Mistakes

- **Assuming a table scan is always bad:** a scan can be cheaper than numerous index accesses when most of the data is needed.
- **Assuming an index seek is always good:** a seek can trigger massive numbers of key lookups or bookmark lookups.
- **Using a fixed selectivity threshold:** the break-even point depends on data, storage, caching, row width, and indexes.
- **Looking only at estimated cost:** cost is not actual execution time; measure runtime and resource usage.
- **Ignoring partition pruning:** scanning one partition does not mean scanning the whole table.
- **Failing to check predicates:** functions on columns, implicit conversions, or mismatched data types can disable index usage.
- **Comparing two plans under different cache conditions:** results may reflect cache state rather than the access path change.
- **Creating indexes just to eliminate scans from the plan:** indexes increase storage and write costs and can hurt overall workloads.
- **Failing to measure under concurrent load:** large scans can consume I/O bandwidth, CPU, and cache, slowing down other queries.
- **Using hints to force access paths prematurely:** hints can lock in a poor plan when data or parameters change.

## 9. Checklist for Reading and Evaluating Table Scans

- [ ] Identified whether the scan covers the full table, a partition, or a clustered/heap structure.
- [ ] Determined the actual fraction of rows to return and the number of columns to read.
- [ ] Compared estimated rows against actual rows.
- [ ] Checked logical reads, physical reads, buffers, and I/O time.
- [ ] Reviewed predicates, residual filters, and partition pruning capability.
- [ ] Checked whether a suitable index or covering index exists.
- [ ] Compared scan vs. index access under the same data, cache, and parameter conditions.
- [ ] Measured CPU, elapsed time, memory, spills, and wait events.
- [ ] Tested at representative concurrency and assessed impact on other workloads.
- [ ] Accounted for write, storage, and maintenance costs if proposing a new index.
- [ ] Saved before/after results to confirm the change genuinely improved the system.

Full table scans and sequential scans are necessary access mechanisms in many workloads. When a query needs to read most of the data, a scan can reduce scattered accesses and leverage batch reading. When a query needs only a tiny fraction of a table, a large scan can signal the need to inspect indexes, statistics, or filter predicates. Reading the execution plan alongside runtime metrics and concurrent load helps determine accurately when to keep a scan and when to change the access path.
