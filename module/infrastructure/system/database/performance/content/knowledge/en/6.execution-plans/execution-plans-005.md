# Identifying Joins, Sorts, Aggregations, and Temporary Data Spills

An execution plan describes how a database management system (DBMS) transforms an SQL statement into data access, combination, and processing operations. During performance optimization, reading the plan reveals where a query spends its effort: a join processing too many rows, a sort holding a huge dataset in memory, an aggregation creating many groups, or intermediate data spilling to temporary storage.

Within the scope of DATABASE_PERFORMANCE, identifying these operators connects measurement metrics to concrete causes. A plan can contain many legitimate operators; the mere presence of Hash Join, Sort, or a temporary table does not automatically prove a query is poor. Inspect actual row counts, loop counts, data sizes, allocated memory, spill indicators, and per-branch timings to pinpoint which operator forms the bottleneck.

## 1. How to Read an Execution Plan

Plans are typically presented as a tree. Lower operations feed data into higher operations. When reading, start from the leaf nodes where data is retrieved from tables or indexes, then trace how rows are filtered, joined, sorted, aggregated, and returned.

Key metrics include:

- **Operator:** the operation performed, such as Index Scan, Nested Loop, Hash Join, Sort, or Hash Aggregate.
- **Estimated rows:** the number of rows the optimizer predicts the operator will produce.
- **Actual rows:** the number of rows actually produced during execution, if the tool supports actual plans.
- **Loops:** the number of times the operator is invoked. An operator returning few rows per call can still be expensive if executed thousands of times.
- **Width or row size:** the average width of rows the operator must pass along or hold in memory.
- **Cost:** the optimizer's internal cost estimate. Cost is typically used to compare alternatives within the same DBMS and configuration, not actual milliseconds.
- **Actual time and wait time:** observed timing as reported by the tool; remember that a parent node's timing may include the timing of its child nodes.
- **Buffers, I/O, memory grant, and spills:** pages read/written, memory granted or used, and indicators that intermediate data had to be written to disk.

One of the most informative signals is a discrepancy between estimated rows and actual rows. If the optimizer predicts 100 rows when execution processes 500,000 rows, it may choose an unsuitable join algorithm, join order, or memory allocation. Causes include stale statistics, skewed distributions, correlated columns, or non-representative query parameters.

For instance, a node invoked 20,000 times returning 3 rows each time processes roughly 60,000 rows in total. Looking solely at the number 3 per call underestimates the cost. Always examine Actual Rows alongside Loops, and follow your tool's exact definition because some viewers show the per-loop average.

## 2. Identifying Joins

A join combines rows from two sources according to a condition. The optimizer chooses among different algorithms depending on input sizes, indexes, data ordering, statistics, memory, and estimated costs. Three common join families are Nested Loop, Hash Join, and Merge Join.

### 2.1. Nested Loop Join

Nested Loop takes each row from the outer input and searches for matching rows in the inner input. For each outer row, the DBMS can scan the inner input or perform an index lookup.

Execution pattern:

~~~text
for each row in outer:
    find matching rows in inner
    emit joined rows
~~~

Nested Loop is often well-suited when the outer input is small and the inner input has a selective access path, such as an Index Seek or Index Lookup on the join key. It can also be effective for queries needing only the first few rows.

Signals to investigate:

- The outer input has far more rows than estimated.
- The inner operator has a very high Loops count.
- The inner side performs repeated Table Scans or Index Scans instead of selective seeks.
- Rows read on the inner side far exceed final rows retained.
- Key Lookups or extra fetches repeat for every outer row.

For example, if the outer side has 200,000 orders and the inner side must scan 1 million rows per order, cost escalates rapidly. Conversely, 200,000 Index Seeks against a well-suited index might still be a sound strategy depending on selectivity, cache residency, and I/O cost.

Verify whether the join predicate uses compatible data types and key columns, whether the inner index fits, and whether filters can shrink the outer input before joining. Do not add an index just because you see Nested Loop; confirm that the inner operator is genuinely expensive and that a new index actually supports the access predicate.

### 2.2. Hash Join

Hash Join typically builds a hash table from one input (the build input), then reads the other input (the probe input) to find matching keys. This algorithm works well when both datasets are relatively large and lack pre-sorted order for a Merge Join.

Plan indicators:

- Operator named Hash Join, Hash Match (Join), or equivalent.
- One branch builds the hash table; the other branch probes it.
- Plan exposes row counts, hash table size, memory grant, or batch counts.
- Spill warnings or multiple batches appear when hash data exceeds available memory.

Hash Join can be highly efficient for large joins. Problems arise when actual inputs vastly exceed estimates, rows are wide, keys are heavily skewed, or granted memory is insufficient. Under memory pressure, the DBMS splits data into multiple partitions/batches and writes part of the data to temporary storage.

When investigating, identify the build branch, its row count, and its row width. Check statistics, pre-join filters, and actual row counts. If a spill occurs, determine the cause: misestimation, memory limits, high concurrency, or genuinely huge data. Increasing memory can help one query while starving concurrent queries of RAM; evaluate at the workload level.

With heavily skewed keys, a few values can produce partitions far larger than others. Inspect join key distribution and actual per-branch row counts when supported by tooling. Improving statistics or adjusting filters may help more than merely increasing the memory grant.

### 2.3. Merge Join

Merge Join combines two inputs already sorted by the join key. The engine advances through both ordered streams, matching equal keys and handling duplicate key groups.

Merge Join can be efficient for large datasets when both inputs already arrive in the right order, such as from index scans on the join key. It is also useful when preserving output order benefits a downstream operator.

Things to check:

- Are both inputs delivered in join-key order?
- Did the plan insert a Sort before Merge Join?
- How many rows does that Sort process, and does it spill to disk?
- Are there many duplicate keys forcing many-to-many group cross-matching?
- Does the post-Merge Join order satisfy the query's `ORDER BY`, or is another Sort still needed above it?

Merge Join is not automatically faster than Hash Join. If neither input is already sorted, sorting overhead can outweigh merging benefits. Conversely, when indexes already supply sorted order on large datasets, Merge Join avoids building a large hash table.

### 2.4. Distinguishing Join Conditions from Post-Join Filters

In a plan, distinguish predicates used to match rows from filters applied after matching. A join might match rows on key A and then apply a residual predicate on column B. If the residual predicate discards most rows after the join, the system may have processed a large volume of unneeded pairs.

Check:

- Are the data types on both sides of the join predicate compatible?
- Is there an implicit type conversion on an indexed column?
- Do functions or expressions prevent predicates from using an index?
- Can filter predicates be pushed earlier while preserving query semantics?
- Do statistics reflect correlations between columns in the predicates?

Never push predicates across an outer join mechanically. Moving a predicate from `ON` to `WHERE`, or vice versa, can alter how unmatched rows are preserved. Every SQL rewrite must be verified for correctness.

## 3. Identifying Sort Operations

Sort orders rows by one or more keys. It commonly appears when a query has `ORDER BY`, when an algorithm requires sorted input, or when upstream operators demand ordered rows.

Sort is not always a problem. A small dataset can be sorted quickly in memory. Pay attention when Sort processes many rows, wide rows, consumes large memory grants, or spills to disk.

### 3.1. Reading Sort in a Plan

When encountering Sort, check:

- Input row count and output row count.
- Sort columns and directions (`ASC`/`DESC`).
- Row width and total data volume to sort.
- Whether Sort must consume the entire input before emitting results.
- Memory grant, memory used, or sort method details.
- Any indicators of external sort, disk sort, or spill.

If Sort sits directly above a large scan, the query may read and sort huge numbers of rows even when returning only a handful. If a filter can reduce data before Sort, check whether pushing it preserves semantics and whether the optimizer applies it.

### 3.2. Sort and Indexes

An appropriately ordered index can sometimes allow the DBMS to read rows in the desired order and eliminate a standalone Sort operator. For instance, a query filtering on `customer_id` and ordering by `created_at` may benefit from a composite index leading with `customer_id` followed by `created_at`, depending on predicates and how the engine uses indexes.

Before creating an index to avoid a Sort, verify:

1. Does index column order align with both predicates and `ORDER BY`?
2. Are sort directions and backward scanning supported?
3. Do range comparisons or expressions prevent leveraging index order?
4. Is the index selective enough to reduce rows read?
5. Are the added overhead for `INSERT`, `UPDATE`, `DELETE` and storage cost acceptable?

An index that removes a Sort but forces the engine to read far too many pages can still be a worse choice. Compare full plans and runtime metrics instead of simply counting Sort operators.

### 3.3. Top-N and LIMIT

When a query combines `ORDER BY` with `LIMIT` or `TOP`, the optimizer may choose a Top-N/Top Sort algorithm to retain only the highest-ranked rows rather than sorting the entire result set conventionally. This cuts memory usage, yet the system may still need to read the entire input to determine which rows belong in the top N.

If a suitable index provides the sort order, the engine can stop early once enough rows are found, depending on filters and the plan. Otherwise, `LIMIT 20` does not guarantee only 20 rows are read. Inspect the input row count to Sort, actual rows, and the operators below it.

## 4. Identifying Aggregations

Aggregations group multiple rows and compute values such as `COUNT`, `SUM`, `AVG`, `MIN`, `MAX`, or deduplicate rows with `DISTINCT`. Aggregations typically appear in `GROUP BY`, `DISTINCT`, certain subqueries, and window functions.

Two common operator families are Stream/Group Aggregate and Hash Aggregate.

### 4.1. Stream Aggregate or Group Aggregate

Stream Aggregate processes rows already ordered by the grouping keys. Because rows sharing the same key arrive consecutively, the engine only maintains state for the current group, updates aggregate accumulators, and emits the result when moving to the next group.

Its advantage is using much less memory than Hash Aggregate when input is already sorted appropriately. Ordering can come from an index or an upstream Sort.

When reading a plan, check:

- Is the input actually ordered by the `GROUP BY` columns?
- Is there a Sort immediately preceding Aggregate?
- How many actual groups are produced compared to input rows?
- Does another operator break or alter ordering before Aggregate?

If millions of rows must be sorted just to run Stream Aggregate, Sort cost can become the bottleneck. Never evaluate Aggregate in isolation while ignoring the operator supplying its sort order.

### 4.2. Hash Aggregate

Hash Aggregate builds a hash table keyed by grouping columns and updates aggregate state per group. It handles unsorted input and is often effective when the number of groups is moderate relative to input rows.

Hash Aggregate requires memory for its hash table. If actual group counts exceed estimates or per-group state is large, memory may run short and force batching or spilling intermediate state to temporary storage.

Signals to inspect:

- Input row count and output group count.
- Estimated groups vs. actual groups.
- Row width or aggregate state size.
- Memory grant, memory usage, batch count, and spill warnings.
- Whether all columns included in `GROUP BY` or `DISTINCT` are actually needed.

Reducing rows before Aggregate lowers cost if filters are valid. Dropping unneeded columns also shrinks intermediate data width. However, never alter filter placement or join logic in ways that change aggregation results.

### 4.3. Partial and Final Aggregate

In parallel or multi-stage plans, the engine may compute partial aggregates per worker and then combine those partial states into a final aggregate. Operator names include Partial Aggregate, Finalize Aggregate, or similar variants.

This typically cuts down data transferred between workers or stages. Still, exchange overhead and intermediate group counts can remain substantial. Check row counts before and after each stage, how many workers actually participated, and synchronization wait time.

### 4.4. DISTINCT and Window Functions

`DISTINCT` usually requires sorting or hashing to identify duplicates. Consequently, `DISTINCT` over many columns can produce a large Sort or Hash Aggregate.

Window functions such as `ROW_NUMBER`, `RANK`, `SUM OVER`, or `LAG` may require partitioning and sorting by `PARTITION BY`/`ORDER BY`. Plans may include Sort, Window Aggregate, or equivalent operators. If a partition contains one massive group or wide input rows, memory and temporary spills can grow.

When a window or distinct operator is expensive, verify whether all included columns are needed, whether an index can supply ordering, and whether input rows can be filtered beforehand. Always verify correctness, especially for order-dependent functions.

## 5. Identifying Temporary Data and Spill Operations

Sort, Hash Join, or Hash Aggregate operators may require temporary work memory. If granted memory is insufficient, part of the intermediate data is written to disk and read back during execution. This process is called a spill.

Distinguish three concepts:

- **In-memory work area:** intermediate data held in RAM for Sort, Hash, or Aggregate.
- **Internal spill or temporary I/O:** engine writes intermediate data to temp files or temporary storage when memory is exhausted.
- **Explicit temporary tables/files created by SQL or application:** data intentionally materialized into a temporary table or object per application logic.

All three can consume resources simultaneously, yet they carry different meanings. A query intentionally creating a temporary table does not equate to an operator spill. Conversely, a query without explicit temp tables can still generate heavy internal temporary I/O inside the engine.

### 5.1. Indicators in PostgreSQL

In PostgreSQL, `EXPLAIN (ANALYZE, BUFFERS)` provides actual time, row counts, buffer hits/reads, and temp block metrics when incurred. Common indicators:

- `"temp read"` and `"temp written"` in `Buffers` indicate temporary blocks read/written.
- `"Sort Method: external merge"` paired with `Disk` details indicates Sort used temporary disk files.
- A Hash node with `Batches` greater than 1 indicates hashing split into multiple batches; inspect memory and temp buffer details.
- Large gaps between estimated rows and actual rows can cause the optimizer to under-allocate work memory.

Example command for reading a plan:

~~~sql
EXPLAIN (ANALYZE, BUFFERS, VERBOSE)
SELECT customer_id, COUNT(*), SUM(total_amount)
FROM orders
WHERE created_at >= TIMESTAMP '2026-01-01 00:00:00'
  AND created_at <  TIMESTAMP '2026-02-01 00:00:00'
GROUP BY customer_id
ORDER BY SUM(total_amount) DESC
LIMIT 20;
~~~

If the plan shows HashAggregate or Sort writing many temp blocks, pinpoint the spilling operator and the row count entering it. Do not interpret `shared read` as direct physical disk reads: blocks may still sit in the OS page cache. `EXPLAIN ANALYZE` executes the statement, so assess load and side effects before running in production.

### 5.2. Indicators in SQL Server

In SQL Server, the Actual Execution Plan can show spill warnings on Sort or Hash Match. Recent versions provide details on spill level, pages or bytes written/read in tempdb, alongside memory grant requested, granted, and used.

Operators to inspect closely:

- Sort with spill warnings or tempdb spill metrics.
- Hash Match (Join/Aggregate) with spill warnings, multiple partitions, or batches.
- Unusually large memory grants or grants far smaller than actual need.
- Operators receiving actual rows far exceeding estimates.
- Spikes in tempdb reads/writes coinciding with query execution.

You can combine Actual Execution Plan with:

~~~sql
SET STATISTICS IO ON;
SET STATISTICS TIME ON;

-- Run the target query here.

SET STATISTICS IO OFF;
SET STATISTICS TIME OFF;
~~~

`STATISTICS IO`/`TIME` reports I/O and timing metrics; the Actual Plan identifies the specific operator. Distinguish I/O on application-created temp tables from engine-initiated spills in tempdb. Also evaluate memory grants across the entire workload, as concurrent queries compete for memory.

### 5.3. Indicators in MySQL

In MySQL, `EXPLAIN ANALYZE` (in supported versions, from 8.0.18) reports actual iterator timings and row counts. `EXPLAIN` or `EXPLAIN FORMAT=TREE` helps identify joins, sorts, and execution steps. Tabular plans may display:

- `"Using temporary"`: the query uses an internal temporary table for part of its processing.
- `"Using filesort"`: MySQL performs an extra sorting pass to satisfy the requested order.

Neither indicator by itself proves data was written to disk. Temporary tables can stay in memory or transition to on-disk storage depending on size, column types, and configuration limits. Filesort can use memory or temporary files. Combine Performance Schema, temporary table status variables, I/O metrics, and relevant configuration to determine actual cost.

MySQL commonly uses Nested Loop for many joins; versions supporting Hash Join display that operator in tree plans. Inspect actual rows and loops at each iterator to spot repeated reads or oversized inputs. Do not infer disk spills solely from `Using temporary` or `Using filesort`.

### 5.4. Pinpointing the Operator Causing Temporary Data

When temp reads/writes rise, do not simply conclude "the query uses too much temp." Trace the plan to find which Sort, Hash Join, Hash Aggregate, or Window operator may be spilling. If tooling does not attribute temp I/O directly to individual operators, correlate actual plan warnings, execution timestamps, tempdb/temp file metrics, and per-operator measurements.

Record:

- The relevant operator and data branch.
- Actual row count, group count, and row width.
- Memory grant or memory limit.
- Batch/partition count, spill count, and temp volume if available.
- Timing, I/O, and impact on concurrent queries.

## 6. Example: Reading a Reporting Query Plan

Suppose a system aggregates revenue by region and day. Illustrative SQL:

~~~sql
SELECT
    c.region,
    CAST(o.created_at AS DATE) AS order_day,
    COUNT(*) AS item_count,
    SUM(oi.quantity * oi.unit_price) AS revenue
FROM orders AS o
JOIN customers AS c
    ON c.id = o.customer_id
JOIN order_items AS oi
    ON oi.order_id = o.id
WHERE o.created_at >= :from_time
  AND o.created_at < :to_time
GROUP BY
    c.region,
    CAST(o.created_at AS DATE)
ORDER BY revenue DESC;
~~~

Suppose an actual plan from an illustrative run shows:

| Plan Area | Estimated Rows | Actual Rows | Signal |
|---|---:|---:|---|
| Filter orders by time | 40,000 | 420,000 | Underestimated by more than 10x |
| Join customers | 40,000 | 420,000 | Hash Join reads more rows than projected |
| Join order_items | 300,000 | 2,800,000 | Row count grows because each order has multiple line items |
| Aggregate by region and day | 5,000 groups | 18,000 groups | Hash Aggregate consumes heavy memory |
| Sort by revenue | 5,000 | 18,000 | Sort spills to temporary storage |

These numbers only illustrate plan interpretation, not real benchmark results. They suggest several hypotheses:

1. The date filter on `orders` returns far more rows than estimated. Check statistics on `created_at`, temporal distribution, and access path.
2. Joining `order_items` increases row count because each order contains multiple items. That may be entirely valid given the data relationship, not necessarily a join bug. Verify join keys and average items per order.
3. Aggregate produces more groups than predicted. Statistics or correlation between region and date may not be modeled accurately.
4. Sort processes all groups to order by revenue. Without pre-sorted input, sorting is expected; inspect data volume and spill indicators.

Investigation workflow:

1. Compare estimated rows and actual rows at each operator, especially on the `orders` and `order_items` branches.
2. Confirm join keys, referential constraints, and actual items per order. If unexpected row multiplication occurs, fix join predicates before tuning.
3. Check indexes supporting the date range filter on `orders` and access to `order_items` by `order_id`. Column order and index type must fit predicates, selectivity, and the DBMS.
4. Inspect statistics, histograms, and data skew; update statistics in a test environment if needed and re-measure.
5. Check whether Aggregate and Sort spill, whether memory grants or work areas suffice, and whether intermediate rows/columns can be trimmed while preserving output.
6. Re-run with the same snapshot, parameters, cache state, and concurrency; compare timings, logical/physical reads, temp I/O, row counts, and business outputs.

Do not try to eliminate Sort merely because it appears at the top of the plan. `ORDER BY revenue` requires sorting by a computed aggregate value; base-table indexes generally cannot supply that order directly. Focus on reducing input volume, improving estimates, controlling memory pressure, and verifying Sort cost under real load.

## 7. Workflow for Reading Joins, Sorts, Aggregates, and Temp I/O

Apply this sequence for a slow query:

1. **Define scope:** record SQL, parameters, engine version, cache state, concurrent sessions, and measurement goals.
2. **Read from leaf nodes:** inspect scans/seeks, rows read, post-filter rows, and buffers/I/O.
3. **Read joins:** identify algorithms, outer/inner or build/probe inputs, loop counts, pre/post-join row counts, and residual predicates.
4. **Read Sort:** check sort keys, row count, row width, memory grant, and spills.
5. **Read Aggregate:** distinguish Stream/Group from Hash Aggregate, group counts, input ordering, batch counts, and spills.
6. **Track temp I/O:** separate internal operator spills from application-created temporary objects; locate the originating operator and branch.
7. **Check estimates:** compare estimated/actual rows, statistics, and data distribution.
8. **Formulate a concrete hypothesis:** e.g., repeated inner scan, Hash Join spill, Sort processing excess rows, or Aggregate group count underestimation.
9. **Make controlled changes:** test one primary adjustment at a time, such as an index, predicate, statistics update, or work-memory setting.
10. **Verify:** run the same workload and dataset, checking timings, resources, temp I/O, and result correctness.

## 8. Tuning Directions by Signal

| Signal in Plan | Questions to Answer | Tuning Direction to Test |
|---|---|---|
| Nested Loop with repeated inner scan | Is outer input too large? Does inner lack a suitable index? | Shrink outer input validly; review join keys and inner indexes |
| Hash Join with multiple batches or spills | Is build input larger than estimated? Is memory contended? | Check statistics, trim input rows/width, review memory grant |
| Merge Join with Sorts on both inputs | Can indexes supply sort order? Do Sorts spill? | Evaluate indexes aligned with join keys and required order |
| Large Sort before LIMIT | How many rows must the engine read to find top N? | Check order-providing indexes, predicates, and early termination |
| Stream Aggregate preceded by Sort | Can data be read in group order from an index? | Evaluate index ordering and row count needing sorting |
| Hash Aggregate with many groups or spills | Do group count and state width exceed estimates? | Inspect statistics, trim input rows/columns, check memory pressure |
| High Temp I/O without an obvious operator | Is there a hidden spill in the plan or app temp object? | Use actual plan, spill warnings, and DBMS temp statistics |

These directions are hypotheses to test, not automatic rules. New indexes speed up reads at the cost of storage and write overhead. Increasing memory reduces spills for one query while starving concurrent sessions of RAM. Rewriting SQL can alter semantics if join conditions, `NULL`s, duplicates, or evaluation order are not preserved.

## 9. Common Misconceptions

- **Seeing Hash Join and assuming the plan is bad.** Hash Join often fits large inputs well; check sizes, estimates, and spills.
- **Seeing Nested Loop and assuming it must become Hash Join.** Nested Loop excels when outer is small and inner uses an efficient index lookup.
- **Seeing Merge Join and assuming zero Sort cost.** Both inputs may have been sorted prior to merging.
- **Seeing Sort and assuming an index must be added.** Small sorts are cheap; a new index may lack selectivity or hurt writes.
- **Seeing a small LIMIT and assuming few rows are read.** Without index-supplied order, the engine may still process many rows before selecting the top N.
- **Seeing Hash Aggregate and assuming GROUP BY is broken.** Inspect group counts, state size, and memory grants.
- **Seeing `Using temporary` or `Using filesort` and concluding disk writes occurred.** Those MySQL labels do not by themselves prove data spilled to disk storage.
- **Equating temp tables with spills.** An intentionally created temporary table differs from internal Sort/Hash temporary I/O.
- **Looking only at estimated cost.** Cost is not actual time; inspect actual rows, loops, timings, and I/O.
- **Inspecting operators while ignoring data.** Skewed distributions, stale statistics, and parameter values may be the root cause of a poor plan.
- **Raising memory immediately upon seeing a spill.** Check concurrency, memory grants, and overall RAM limits first.

## 10. Plan Evaluation Checklist

- [ ] Saved SQL text, parameters, engine version, and actual execution plan.
- [ ] Read the plan from leaf nodes up to the result-returning root node.
- [ ] Compared estimated rows against actual rows on key nodes.
- [ ] Checked Loops and total actual rows flowing through iterated operators.
- [ ] Identified Nested Loop, Hash Join, or Merge Join and understood both inputs.
- [ ] Confirmed join keys, residual predicates, and potential row multiplication.
- [ ] Checked Sort keys, row counts, row width, and ordering requirements.
- [ ] Distinguished Stream/Group Aggregate from Hash Aggregate.
- [ ] Inspected group counts, memory grants, batch counts, and spill indicators.
- [ ] Separated internal temp I/O from application-created temporary objects.
- [ ] Cross-checked temp metrics, buffers, I/O, and DBMS resources.
- [ ] Checked statistics and data distribution when estimates diverge.
- [ ] Re-measured under identical data, parameters, cache state, and concurrency.
- [ ] Verified query output preserves exact business semantics.

Recognizing joins, sorts, aggregations, and temporary data spills turns an execution plan into a diagnostic map. By pairing operators with actual row counts, loop counts, memory, I/O, and statistics, engineers can locate the exact stage driving cost, choose targeted improvements, and verify gains on a representative workload.
