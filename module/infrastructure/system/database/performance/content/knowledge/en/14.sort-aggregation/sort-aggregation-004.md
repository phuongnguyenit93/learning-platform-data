# GROUP BY with Hash Aggregation or Sort-Based Aggregation

When a query uses GROUP BY, the DBMS must group rows with identical grouping keys and compute aggregate values such as COUNT, SUM, AVG, MIN, or MAX. There are multiple ways to execute this work. Two common strategies are hash aggregation and ordered aggregation (sort-based or stream aggregation). They produce the same logical result, but have different requirements for input order, memory, I/O, and number of groups processed.

Within the scope of **DATABASE_PERFORMANCE**, database performance optimization must be grounded in workload measurement, execution plans, statistics, and data access mechanisms. For GROUP BY, you need to understand how the optimizer selects an algorithm based on row counts, estimated group counts, data ordering, and resources. A Hash Aggregate plan is not inherently better than a Sort/Group Aggregate; conversely, a Sort step is not always wasted overhead.

This lesson covers the mechanics of both strategies, when each applies, how indexes support aggregation, how to detect disk spills, and how to validate optimizer choices on real workloads.

## 1. GROUP BY and Aggregation

GROUP BY partitions the input row set into groups based on one or more expressions. Each group yields one output row, with aggregate functions computed over the rows belonging to that group.

For example, the sales table has columns sale_id, region, product_id, quantity, and amount. The following query computes revenue and transaction counts by region:

~~~sql
SELECT
    region,
    COUNT(*) AS transaction_count,
    SUM(amount) AS revenue,
    AVG(amount) AS average_amount
FROM sales
GROUP BY region;
~~~

If the table has 50 million rows but only 8 regions, the result has just 8 groups. The DBMS must read the input rows, identify the matching group, and update the aggregate values.

A query can group by multiple columns:

~~~sql
SELECT
    region,
    product_id,
    SUM(quantity) AS units_sold,
    SUM(amount) AS revenue
FROM sales
GROUP BY region, product_id;
~~~

The number of groups can be much larger. With hundreds of regions and millions of product_ids, the actual number of combinations can reach millions. This group count directly affects the memory required for hash aggregation and the work done by sort-based aggregation.

### Concepts to Distinguish

- **Input rows:** number of rows fed into the aggregate operator after filtering and joining.
- **Group key:** one or more columns/expressions defining a group.
- **Number of groups (NDV):** number of distinct values or distinct grouping key combinations.
- **Aggregate state:** intermediate state maintained per group, such as running sum and row count.
- **Output rows:** number of groups produced.
- **HAVING:** filter condition applied to groups after aggregate values have been computed.

Input row count and output group count are two distinct quantities. A huge table can have very few groups; a smaller table can have nearly as many groups as rows.

## 2. Hash Aggregate

Hash aggregation uses a hash table structure to group rows by group key. For each input row, the DBMS computes a hash value from the group key, looks up or inserts the corresponding entry, and updates the state of the aggregate functions.

High-level workflow:

~~~text
Read an input row
        |
        v
Compute hash from group key
        |
        v
Look up entry in hash table
        |
   +----+----+
   |         |
 Exists    Missing
   |         |
   v         v
Update     Create entry
aggregate  and init state
   |         |
   +----+----+
        |
        v
   Read next row
        |
        v
  Emit one row per group
~~~

For instance, with GROUP BY region, the hash table has one entry for each region encountered. Upon reading a row with region = 'NORTH', the DBMS locates the NORTH entry and adds amount to its running sum.

### Cost of Hash Aggregate

Hash Aggregate typically requires:

- Reading all input rows.
- Hashing each group key.
- Looking up or inserting an entry in the hash table.
- Holding aggregate state for all active groups simultaneously.
- Handling hash collisions and resizing structures when needed.

If the number of groups is small and aggregate state is compact, the hash table fits in memory. In that case, the DBMS avoids sorting the entire input by group key.

If the number of groups is large, group keys are wide, or aggregate states consume substantial memory, the hash table can exceed the memory budget. Depending on the DBMS, the operator may split data into multiple batches, write intermediate data to temporary storage, or request a larger memory grant. Spilling to disk increases I/O and execution time.

### Hash Aggregate Does Not Guarantee Output Order

A hash table organizes entries by hash rather than by key order. Results may be emitted in an unstable internal order. If the application requires a specific order, ORDER BY must be specified:

~~~sql
SELECT
    region,
    SUM(amount) AS revenue
FROM sales
GROUP BY region
ORDER BY region;
~~~

The optimizer may have to add a Sort after Hash Aggregate. Never rely on incidental order observed when a query lacks ORDER BY.

## 3. Ordered Aggregation (Sort-Based or Stream Aggregate)

Ordered aggregation processes rows already sorted by the group key. Because rows sharing a key arrive consecutively, the DBMS only needs to maintain state for the current group. When the group key changes, it emits the completed group and starts a new one.

Example input pre-sorted by region:

~~~text
NORTH, 100
NORTH, 250
NORTH,  80
SOUTH, 120
SOUTH,  90
WEST,  300
~~~

The operator reads sequentially:

- For NORTH, accumulate 100 + 250 + 80.
- Upon hitting SOUTH, emit NORTH's result and start the SOUTH group.
- Upon hitting WEST, emit SOUTH and start WEST.
- At end of input, emit the final group.

~~~text
Rows sorted by group key
              |
              v
     Read sequentially row by row
              |
              v
       Same group key?
          /       \
        Yes        No
        |             |
        v             v
   Update         Emit old group,
   aggregate      init new group
          \       /
              v
       Grouped result
~~~

### When Is a Prior Sort Needed?

If the input is not already sorted by the group key, the DBMS may need to execute a Sort step before running Stream Aggregate or Group Aggregate.

~~~text
Table Scan
    |
    v
  Sort by region
    |
    v
Stream / Group Aggregate
    |
    v
  Result
~~~

Sorting can consume CPU, memory, and temporary I/O, especially for large inputs. However, if data already arrives in compatible order from an index scan, merge join, or upstream operator, the explicit Sort step can be eliminated.

### Memory Advantage

For simple ordered aggregation, the operator may only need to hold state for the current group rather than an entry for every group. Memory consumption of the aggregate operator itself can be smaller than Hash Aggregate.

Even so, if an input Sort is required, the sort operation still needs memory to buffer rows and can spill to disk. Therefore, do not conclude sort-based aggregation always uses less memory when the Sort step is included.

### Ordered Output Does Not Replace ORDER BY

Stream Aggregate typically receives data ordered by group key and may emit groups in that order. Nevertheless, the SQL contract still does not guarantee result order without ORDER BY. If ordering is an application requirement, declare it explicitly.

## 4. Comparing Hash Aggregate and Sort/Stream Aggregate

| Criterion | Hash Aggregate | Sort/Stream Aggregate |
|---|---|---|
| Input order | Does not require input sorted by group key | Requires input ordered by group key |
| Grouping mechanism | Hash table, one entry per group | Sequential processing of contiguous groups |
| Aggregation memory | Scales with number of groups and state size | Typically holds only the current group's state |
| Sort cost | No sort needed purely for grouping | May require Sort if input is unsorted |
| Spill behavior | Hash table may partition into batches or write temp data | Sort may spill if memory is exceeded |
| Best fit | Unsorted input, moderate group count fitting in memory | Pre-sorted input or index cheaply providing order |
| Output order | Not guaranteed by group key | May emit in input order, though SQL still requires ORDER BY |
| Resources to watch | Hash memory, group count, batches, temp I/O | Sort memory, sort method, disk spill, temp I/O |

The choice depends on the total cost of the entire plan. Hash Aggregate can win when avoiding a large sort and group counts are manageable. Stream Aggregate can win when input is already sorted or an index supplies order without reading too many pages.

## 5. What Drives the Optimizer's Algorithm Choice?

The optimizer estimates the cost of candidate plans using statistics and cost models. For GROUP BY, key factors include:

### Input Row Count

The number of rows surviving WHERE, JOIN, and filter steps determines the volume entering aggregation. If a query discards most rows before GROUP BY, the cost of both strategies drops substantially.

### Estimated Number of Groups

Group count is critical for Hash Aggregate. The hash table needs an entry for every distinct group key. If the optimizer underestimates group count, it may under-predict memory demand.

For Stream Aggregate, group count affects output volume and group transitions, while Sort cost depends heavily on input row count and row width.

### Row and Group Key Width

Multi-column group keys, long strings, or large data types inflate hash entries. Aggregate states such as DISTINCT or specialized aggregate functions may demand extra storage structures.

### Available Input Order

If an index scan delivers rows ordered by the group key, Stream Aggregate can avoid sorting. If the input comes from an already ordered join output, the optimizer can reuse that order.

### Available Memory and Concurrency

A hash table that fits comfortably in memory during an isolated run can cause pressure when many queries run concurrently. Memory grants or work memory assigned per operator must be evaluated alongside concurrency levels.

### Downstream Ordering Requirements

If the query requires ORDER BY on the group key, a sort-based plan can reuse that order. If a downstream step needs a different order, another sort may still be needed. Evaluate the entire plan rather than looking only at the Aggregate node.

## 6. Cardinality Estimation and Group Counts

Cardinality estimation is how the optimizer estimates row counts at each step. For GROUP BY, the optimizer also needs to estimate the number of distinct groups.

Suppose the sales table has 100 million rows:

- GROUP BY region might produce only 10 groups.
- GROUP BY customer_id might produce 5 million groups.
- GROUP BY region, product_id might produce 20 million group combinations.

All three queries read the same table, yet their memory demands and processing costs differ dramatically.

### Statistics Supporting Estimation

The DBMS may use:

- Number of distinct values (distinct count).
- Histograms and most-common value frequencies.
- Table row count and post-filter row count.
- Multi-column or extended statistics.
- Unique constraints and functional dependencies across columns.

If group key columns are strongly correlated, multiplying individual distinct counts independently can severely skew group count estimates.

For instance, suppose each tenant belongs to only one region. For GROUP BY tenant_id, region, the actual group count is close to the number of tenants; multiplying distinct tenants by distinct regions independently can overestimate dramatically.

### Signs of Misestimation

- Estimated rows at the Aggregate node differ sharply from actual rows.
- Hash Aggregate encounters far more actual groups than anticipated.
- The plan allocates too little memory and spills.
- The optimizer picks Hash Aggregate despite very high group counts, while an ordered input could have made Stream Aggregate more efficient.
- Or conversely, the optimizer picks Sort/Group Aggregate with a massive Sort even though group count is tiny and Hash Aggregate would fit easily.

When discrepancies appear, check statistics before tweaking memory settings or forcing algorithms. Updating statistics can improve estimates, though you should verify whether existing stats adequately capture distributions and correlations.

## 7. How Can Indexes Support GROUP BY?

An index whose key order matches the group key can feed pre-sorted input into Stream Aggregate. This can eliminate the Sort step.

Example query:

~~~sql
SELECT
    tenant_id,
    status,
    COUNT(*) AS order_count,
    SUM(total_amount) AS revenue
FROM orders
WHERE tenant_id = 42
GROUP BY tenant_id, status;
~~~

A B-tree index to consider:

~~~sql
CREATE INDEX idx_orders_tenant_status
ON orders (tenant_id, status);
~~~

Because tenant_id is fixed by an equality predicate, rows within that tenant's range can be read in status order. The DBMS can leverage that order to group by tenant_id, status without a separate Sort, provided the optimizer estimates this access path has lower cost.

### Covering Indexes

In PostgreSQL, columns needed for aggregation can be added via INCLUDE:

~~~sql
CREATE INDEX idx_orders_tenant_status_cover
ON orders (tenant_id, status)
INCLUDE (total_amount);
~~~

This can enable an index-only scan when visibility map conditions allow. INCLUDE does not make total_amount a sort key; it merely stores the value for retrieval from leaf entries.

In MySQL InnoDB, secondary indexes implicitly store the primary key, so covering index design differs. Do not apply PostgreSQL's INCLUDE syntax to MySQL.

### When an Index Is Not Beneficial

If a query must read most of the table, an index scan can incur heavy random access. A sequential scan followed by Hash Aggregate may be cheaper. Indexes also carry storage, cache, and write overhead. Therefore, do not create an index merely because a query contains GROUP BY.

### Column Order Must Match Filter Predicates

An index on (tenant_id, status) can support grouping by status when tenant_id is fixed. However, if a query groups by status across all tenants without filtering tenant_id, this index does not necessarily provide a globally useful order by status.

Consider the leftmost prefix, equality predicates, range predicates, and group key order. DBMSs may offer skip scans or alternative strategies in certain versions, but do not assume they always apply.

## 8. WHERE, HAVING, and Reducing Data Before Aggregation

WHERE filters rows before grouping; HAVING filters groups after computing aggregates.

Example:

~~~sql
SELECT
    customer_id,
    SUM(amount) AS total_amount
FROM payments
WHERE payment_date >= DATE '2026-01-01'
GROUP BY customer_id
HAVING SUM(amount) > 100000;
~~~

WHERE shrinks the input row count entering the Aggregate. HAVING depends on aggregated values and must be applied after grouping, unless the optimizer can perform an equivalent transformation.

If a condition depends solely on the group key, express it in WHERE to filter early:

~~~sql
SELECT
    customer_id,
    SUM(amount) AS total_amount
FROM payments
WHERE payment_date >= DATE '2026-01-01'
  AND customer_id >= 1000
GROUP BY customer_id;
~~~

Do not move a HAVING condition to WHERE if it depends on an aggregate result or if moving it changes query semantics.

### Projecting Only Needed Columns Before Aggregation

Pass only the columns needed for group keys and aggregates into downstream steps. Wide rows inflate sort memory, hash memory, and temp I/O. A subquery or CTE can help structure SQL, but do not assume it is always materialized or always inlined; behavior depends on the DBMS and version.

## 9. Parallel Aggregation

Some DBMSs can distribute aggregation across multiple worker processes. Instead of a single process handling the entire input, each worker reads a slice of data and computes intermediate results.

In PostgreSQL, a parallel plan may include:

- **Partial Aggregate:** each worker computes partial aggregate state for its data slice.
- **Gather or Gather Merge:** collects intermediate results from workers.
- **Finalize Aggregate:** combines partial states to produce the final output.

Conceptual diagram:

~~~text
Worker 1: read data slice 1 -> Partial Aggregate
Worker 2: read data slice 2 -> Partial Aggregate
Worker 3: read data slice 3 -> Partial Aggregate
                         |
                         v
                       Gather
                         |
                         v
                 Finalize Aggregate
                         |
                         v
                    Final result
~~~

Parallel aggregation can boost throughput when tables are large and CPU capacity is available. However, it carries overhead:

- Worker startup and coordination.
- Local aggregation within each worker.
- Transferring intermediate states.
- Final aggregation step.
- Concurrent memory consumption across multiple workers.

If the number of groups is huge, each worker may build extensive per-worker state, multiplying total intermediate data. If the table is small or the query returns few rows, parallelism overhead can outweigh the gains.

Not every aggregate function or expression can be parallelized in every DBMS. Check the execution plan and version capabilities.

## 10. GROUP BY with DISTINCT and Multiple Aggregates

A query may compute multiple aggregates over the same grouping:

~~~sql
SELECT
    region,
    COUNT(*) AS row_count,
    COUNT(customer_id) AS customer_values,
    COUNT(DISTINCT customer_id) AS unique_customers,
    SUM(amount) AS revenue,
    MAX(amount) AS largest_sale
FROM sales
GROUP BY region;
~~~

COUNT(*) counts all rows in the group. COUNT(customer_id) ignores NULLs. COUNT(DISTINCT customer_id) counts distinct non-NULL values per group.

DISTINCT typically requires extra work to deduplicate values. Depending on the DBMS, algorithms may use hashing, sorting, or other intermediate structures. Using an outer Hash Aggregate does not imply inner DISTINCT aggregates incur zero extra overhead.

When multiple distinct expressions are present, memory and processing work can grow. Inspect the detailed plan, temp I/O, and actual execution time.

### NULLs in Aggregation

- COUNT(*) counts rows even when columns contain NULL.
- COUNT(expression) counts only non-NULL expression values.
- SUM, AVG, MIN, and MAX typically ignore NULL values; if no valid non-NULL values exist, the result may be NULL.
- GROUP BY typically groups all rows with a NULL group key into a single group.

Understand these semantics when rewriting or pre-aggregating queries. Replacing COUNT(*) with COUNT(column) can alter results if the column is nullable.

## 11. Multi-Level Aggregation: ROLLUP, CUBE, and GROUPING SETS

Some DBMSs support generating multiple aggregation levels within a single query.

Example:

~~~sql
SELECT
    region,
    product_category,
    SUM(amount) AS revenue
FROM sales
GROUP BY ROLLUP (region, product_category);
~~~

ROLLUP can produce results grouped by (region, product_category), subtotals by region, and a grand total. CUBE generates aggregate combinations across multiple dimensions; GROUPING SETS lets you explicitly specify which grouping key sets to compute.

These features can avoid multiple table scans compared to running separate queries, though output group counts and aggregate state can grow. When interpreting results, distinguish natural NULL values in the data from NULLs generated to represent subtotals; the GROUPING function can help identify them depending on the DBMS.

Avoid using CUBE across many dimensions without estimating the number of grouping sets and output volume. Combinations grow exponentially with dimensionality.

## 12. Disk Spills and Memory Pressure

Both Hash Aggregate and Sort can exceed memory budgets. A spill happens when intermediate data must be written to temporary storage to complete the operation.

### Hash Aggregate Spill

Hash Aggregate must retain state for active groups. If the group count or aggregate state size exceeds expectations, the DBMS may split data into multiple batches or spill intermediate data. Processing multiple batches increases read/write I/O and can slow the query considerably.

Signs to look for:

- HashAgg batches or batch counts greater than one.
- Increasing disk usage or temp blocks.
- Temp reads/writes appearing.
- Execution time rising sharply as group counts grow.
- Estimated groups diverging significantly from actual groups.

### Sort Spill

Sort needs memory to hold and order rows. When data does not fit in memory, the DBMS may write sorted runs to disk and merge them. Spilling increases temp I/O and CPU.

Signs include:

- Sort Method indicating external merge or disk usage.
- Large disk usage or temp files.
- Rising temp reads/writes.
- Sort node accounting for a significant fraction of query time.

### Per-DBMS Memory Configuration

PostgreSQL uses work_mem as the budget for certain sort and hash operations; hash operations are also affected by hash_mem_multiplier in supported versions. work_mem is not a server-wide RAM cap. A single query can have multiple memory-consuming nodes, and multiple sessions can run concurrently.

SQL Server uses memory grants for operators such as Sort and Hash Match. Too small a grant causes spills to tempdb; too large a grant reduces query concurrency or induces memory pressure.

MySQL may use internal temporary table structures and sort strategies for GROUP BY. When a temporary table exceeds size limits or cannot stay in memory under that version's rules, data may be stored on disk. Exact parameters and algorithms depend on version, storage engine, and query shape.

Do not increase memory solely to speed up one isolated query. Measure total concurrent queries, memory grants, temp I/O, and overall RAM consumption before tuning.

## 13. Identifying Aggregate Operators in Execution Plans

Operator names vary across DBMSs.

| DBMS | Hash Aggregation | Ordered Aggregation |
|---|---|---|
| PostgreSQL | HashAggregate, Partial HashAggregate | GroupAggregate, typically requiring sorted input |
| SQL Server | Hash Match (Aggregate) | Stream Aggregate |
| Oracle | HASH GROUP BY | SORT GROUP BY |
| MySQL | May use temporary tables and/or index/order strategies; display depends on EXPLAIN and version | May use index order or filesort/temp tables |

Do not look for just a single node name. Read both upstream and downstream nodes to see where data was filtered, sorted, or materialized.

### PostgreSQL Example

Run:

~~~sql
EXPLAIN (ANALYZE, BUFFERS)
SELECT
    tenant_id,
    status,
    COUNT(*) AS order_count,
    SUM(total_amount) AS revenue
FROM orders
WHERE created_at >= TIMESTAMP '2026-01-01'
GROUP BY tenant_id, status;
~~~

One plan may use HashAggregate after scanning qualifying rows. Another plan may Sort by tenant_id, status and then run GroupAggregate. The optimizer chooses based on estimated cost, statistics, available ordering, and memory.

When reading output, inspect:

- Estimated rows and actual rows of the input node.
- Estimated group count and actual output rows.
- Hash batches, memory usage, or disk usage if displayed.
- Sort Method, memory, and disk if present.
- Buffers hit/read and temp blocks.
- Planning Time, Execution Time, and loop counts.

### SQL Server Example

In the Actual Execution Plan, inspect:

- Hash Match (Aggregate): uses hashing to group.
- Stream Aggregate: requires input ordered by group key.
- Sort: step establishing order prior to Stream Aggregate.
- Memory Grant, spill warnings, and tempdb details.
- Actual Number of Rows vs. Estimated Number of Rows.

### MySQL Example

Use EXPLAIN and EXPLAIN ANALYZE if supported by your version. Check:

- Is an index used to satisfy GROUP BY?
- Do Using temporary or Using filesort appear in Extra?
- Rows read vs. rows remaining after filtering.
- Actual timing and which iterator performs the bulk of the work.
- Whether internal temporary tables spilled to disk, using appropriate monitoring instrumentation.

Using temporary or Using filesort does not automatically mean a query is bad. Evaluate dataset size, execution time, and overall cost.

## 14. Example: Choosing Between Hash Aggregate and Stream Aggregate

Suppose the orders table has 120 million rows, with tenant_id, status, and total_amount. The application has two query patterns.

### Pattern A: Grouping by Status for a Single Tenant

~~~sql
SELECT
    status,
    COUNT(*) AS order_count,
    SUM(total_amount) AS revenue
FROM orders
WHERE tenant_id = 42
GROUP BY status;
~~~

If tenant_id selects a small slice of the table and an index `(tenant_id, status) INCLUDE (total_amount)` exists, the DBMS can scan the tenant's range in status order. Stream/Group Aggregate can exploit this order and avoid a Sort.

If no such index exists or the index scan cost is high, Hash Aggregate after scanning the qualifying slice can still be cheaper.

### Pattern B: Grouping All Orders by Tenant and Status

~~~sql
SELECT
    tenant_id,
    status,
    COUNT(*) AS order_count,
    SUM(total_amount) AS revenue
FROM orders
GROUP BY tenant_id, status;
~~~

This query may read nearly the entire table and produce a large number of groups. Hash Aggregate avoids a sort step but requires a large hash table; if it spills across many batches, temp I/O cost can be high.

If data is already organized by tenant_id, status or a suitable index provides order at reasonable cost, Stream Aggregate can be competitive. However, scanning an entire wide index can be more expensive than a table scan. Compare the actual execution plans.

Both queries operate on the same table and aggregate functions yet have very different input characteristics. No single algorithm can be optimal for every GROUP BY in a system.

## 15. Optimizing Aggregate Queries by Workload

Several approaches can reduce work before changing algorithms:

### Filter as Early as Semantics Allow

Place source-row filters in WHERE to shrink the row count entering Aggregate. Use clean range boundaries instead of wrapping columns in functions that prevent index usage or partition pruning.

### Choose the Right Group Key

Do not include columns in GROUP BY if the business logic does not require distinguishing by them. Each extra column can inflate group counts and change logical results.

### Avoid Passing Unnecessarily Wide Columns

Do not use SELECT * in aggregate queries. Keep only the required group keys and aggregate expressions to minimize intermediate data size.

### Consider Pre-Aggregation

When a massive detail table joins to another table, you can sometimes aggregate first by the join key and then join. This can reduce rows participating in the join, provided the transformation preserves semantics.

For example, summing amount by order_id before joining to orders can shrink data if the detail table has many rows per order. However, if the query must group by an attribute on each detail row, or if the join multiplies rows, pushing aggregation earlier can alter results.

Always compare row counts and logical results before and after rewriting.

### Use Summary Tables or Materialized Views When Appropriate

If the same aggregation runs repeatedly over infrequently changing data, consider summary tables or materialized views. This shifts part of the cost from query time to data update or refresh time.

Account for maintenance overhead, data freshness lag, consistency requirements, refresh schedules, and incremental update handling. Materialization does not make cost disappear; it changes when and how the cost is paid.

### Avoid Forcing Algorithms Without Evidence

Optimizer hints or planner toggles can be useful in well-understood cases requiring strict control, but they can cause plans to degrade as data grows or distributions shift. Prioritize fixing statistics, query predicates, and access paths before pinning algorithms.

## 16. Workflow for Investigating a Slow GROUP BY

Follow this sequence:

1. **Profile the workload:** record the SQL statement, call frequency, parameters, p50/p95/p99 latency, and load level.
2. **Measure the input:** determine row counts after WHERE and JOIN prior to aggregation.
3. **Estimate group count:** measure or inspect statistics on distinct/group keys and column correlations.
4. **Read the execution plan:** determine Hash Aggregate vs. Group/Stream Aggregate, and whether a Sort is present.
5. **Check estimates:** compare estimated rows/groups with actual rows/output.
6. **Inspect memory:** check hash memory, memory grants, sort memory, batches, spills, and temp I/O.
7. **Check available order:** see if an index scan or upstream operator can supply group key order.
8. **Evaluate indexes:** assess composite/covering indexes and their write overhead.
9. **Form a hypothesis:** e.g., higher-than-estimated groups, Sort spill, or WHERE not filtering early enough.
10. **Test a controlled change:** update statistics, adjust indexes, rewrite SQL, or tune memory after factoring in concurrency.
11. **Re-measure:** use identical data, parameters, and load; compare latency, CPU, I/O, temp I/O, and throughput.
12. **Check side effects:** monitor neighboring queries, write latency, RAM usage, and concurrent sessions.

## 17. Common Mistakes

- **Assuming Hash Aggregate is always faster:** a large hash table can spill and generate heavy temp I/O.
- **Assuming Stream Aggregate always uses less memory:** if the entire input must be sorted first, the sort step can consume substantial memory and spill.
- **Looking only at input row count:** group count and group key width heavily drive hash cost.
- **Ignoring order provided by indexes:** an access path avoiding Sort may exist and go unused.
- **Creating an index just because GROUP BY is present:** indexes add write cost and may be skipped if most of the table must be read.
- **Raising work_mem or memory grants based on a single query:** concurrent sessions can push total memory consumption too high.
- **Mistaking Using temporary or filesort for an error:** measure actual cost and data volume.
- **Using HAVING instead of WHERE for row-level filters:** can inflate the number of rows entering aggregation.
- **Adding columns to GROUP BY without checking results:** can increase group counts and alter report semantics.
- **Confusing COUNT(column) and COUNT(*):** NULL values cause these two expressions to return different results.
- **Mechanically pre-aggregating before JOIN:** can change row counts or results under one-to-many relationships.
- **Comparing two plans under differing cache states and loads:** leads to unreliable benchmark conclusions.

## 18. Aggregation Verification Checklist

Before concluding a GROUP BY optimization, answer:

1. How many rows enter the Aggregate operator after filtering and joins?
2. What is the actual group count, and which columns make up the group key?
3. Did the optimizer choose Hash Aggregate or Stream/Group Aggregate, and why?
4. Was the input already ordered, or did it require a Sort?
5. Are estimated rows and estimated groups close to actual values?
6. Did the hash table or Sort spill to disk?
7. What share of cost comes from temp I/O, buffer reads, and CPU?
8. Could a composite index provide group key order or covering access?
9. Can WHERE reduce input rows before GROUP BY while preserving semantics?
10. Are COUNT, DISTINCT, NULLs, HAVING, and grouping sets handled accurately?
11. Does parallel aggregation reduce overall elapsed time after coordination overhead?
12. After the change, did p95/p99, throughput, CPU, memory, I/O, and write cost improve at the same load?

## Conclusion

Hash Aggregate groups rows via a hash table without needing pre-sorted input, though memory grows with group count and aggregate state size. Sort/Stream Aggregate processes rows already ordered by the group key; it can use minimal memory for group state, yet may require an upstream Sort that consumes CPU, RAM, and temp I/O.

The optimizer chooses between these strategies based on input row count, estimated group count, available ordering, data width, access cost, and memory. Indexes can provide order to avoid Sort, but can also make data access costlier than a scan when most of the table must be read.

To optimize GROUP BY, measure actual row and group counts, inspect the execution plan, check spills and temp I/O, evaluate statistics and index ordering, and test one controlled change at a time. Verify on the exact same workload while tracking CPU, memory, I/O, throughput, and write overhead to ensure meaningful system-wide improvement.
