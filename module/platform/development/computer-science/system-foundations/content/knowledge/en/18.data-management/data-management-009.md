# Queries, Execution Plans, and CPU, Memory, and I/O Resources

An SQL statement describes the data an application wants to retrieve or modify. To answer that request, the database management system (DBMS) must parse the statement, find an execution strategy, read data pages, compare and join records, compute results, and return data to the application. The same query can be executed using multiple different plans, with vastly different CPU, memory, and I/O consumption.

For instance, to find recent orders for a customer, a DBMS might scan the entire orders table, traverse an index on customer ID, or read a partition containing only data from a given time window. Which approach is faster depends on how many rows match, table size, index layout, whether data resides in cache or must be read from storage, and the system's concurrent load.

Understanding the path from SQL to an execution plan helps developers read `EXPLAIN` output, spot resource bottlenecks, and optimize queries based on evidence. This is part of Data Management in computer science system foundations: a query is a program planned and executed by the DBMS under CPU, memory, storage, and concurrency constraints.

## 1. From SQL statement to result

A DBMS typically processes queries through the following stages. Specific details and names vary across PostgreSQL, MySQL, SQL Server, Oracle, and others, though the core ideas are similar.

1. **Parsing:** checks SQL syntax and builds a syntax tree.
2. **Semantic analysis:** resolves tables, columns, functions, data types, and permissions; validates identifiers and expressions.
3. **Query rewriting:** normalizes or transforms expressions into forms easier to optimize, such as pushing filter predicates across a join when semantics remain unchanged.
4. **Optimization:** estimates row counts and costs across candidate plans, selecting join order, data access methods, and execution algorithms.
5. **Execution:** runs operators in the plan, fetches pages from buffers or storage, processes records, and produces results.
6. **Result delivery:** streams rows to the application or applies transactional changes.

```mermaid
flowchart TD
    A[SQL from application] --> B[Syntax and semantic analysis]
    B --> C[Query rewrite]
    C --> D[Estimation and optimization]
    D --> E[Physical execution plan]
    E --> F[Read pages and run operators]
    F --> G[Results to application]
    H[Statistics and indexes] --> D
    I[Buffer and storage] <--> F
```

A DBMS may cache or reuse compiled plans. Even so, plans can change when statistics are updated, indexes change, query parameters differ, or DBMS settings and versions change.

## 2. Reading queries in terms of relational operations

SQL is a declarative language: the author states the desired outcome while the DBMS chooses the order and algorithms of execution. You can view a query through relational operations:

- **Selection:** keeps rows matching the `WHERE` condition.
- **Projection:** keeps only required columns in `SELECT`.
- **Join:** combines rows from multiple relations according to a condition.
- **Grouping and aggregation:** groups rows by key and computes `COUNT`, `SUM`, `AVG`, `MIN`, `MAX`.
- **Sorting and limiting:** orders rows via `ORDER BY`, then optionally takes a subset via `LIMIT` or equivalent syntax.

Example:

```sql
SELECT customer_id, SUM(total_amount) AS revenue
FROM orders
WHERE status = 'paid'
  AND created_at >= TIMESTAMP '2026-01-01 00:00:00'
GROUP BY customer_id
ORDER BY revenue DESC
LIMIT 20;
```

Logically, the DBMS must filter paid orders from the specified timestamp, group by customer, sum amounts, sort revenue descending, and take the top 20 groups. The DBMS may execute physical steps in a different order as long as the final result remains equivalent.

One rewrite pushes filters as close as possible to where data is read to cut rows flowing into later steps. However, operations cannot be reordered arbitrarily. For instance, pushing a filter onto the right side of a `LEFT JOIN` can alter how unmatched rows are preserved. The query optimizer must preserve the semantics of `NULL`, outer joins, aggregates, and ordering when required.

## 3. Logical plans and physical plans

A **logical plan** describes which operations must occur, such as filtering, joining, grouping, and sorting. A **physical plan** specifies how the DBMS executes each operation: sequential scan vs. index scan, nested loop join vs. hash join, in-memory sort vs. disk sort.

Example of a simple logical plan:

```mermaid
flowchart TD
    A[Orders] --> B[Filter status = paid]
    B --> C[Group by customer_id]
    C --> D[Compute SUM total_amount]
    D --> E[Sort revenue descending]
    E --> F[Take 20 rows]
```

A physical plan might replace reading `Orders` with a sequential scan or index scan; grouping might use hash aggregation or sort-based aggregation; sorting might stay in RAM or spill to temporary files. A single query therefore has no single fixed execution strategy.

In many DBMSs, a plan is represented as an operator tree. Leaf nodes read from tables or indexes. Upper nodes pull rows from child nodes, process them, and pass rows upward or produce aggregates. Some systems use an iterator model where parent nodes ask child nodes for the next row. Others use batch processing (vectorized execution), passing many rows through an operator at once to reduce function call overhead and improve CPU utilization.

## 4. How does the optimizer choose a plan?

The optimizer typically generates multiple valid candidate plans, estimates their costs, and selects the plan with the lowest predicted cost. Exhaustively searching every plan can be too expensive when joining many tables, so DBMSs apply heuristics, search algorithms, and search bounds.

### 4.1. Statistics and cardinality estimation

A crucial part of optimization is predicting **cardinality**: how many rows each operator will read or produce. A DBMS may maintain statistics such as:

- Estimated row and page counts of tables.
- Number of distinct values in a column (distinct count).
- Minimum, maximum values, and histograms describing distribution.
- `NULL` ratios, frequencies of most common values, and index statistics.
- Extended statistics on correlations between columns, if supported by the DBMS.

Suppose the `orders` table has 10 million rows. If a filter is estimated to retain 1% of rows, the DBMS predicts roughly 100,000 rows moving forward. If the actual selectivity is 40%, a plan built on stale estimates may pick an unsuitable join algorithm or memory allocation.

Estimates can be inaccurate when data is skewed, two columns are correlated, new values appear heavily, statistics are stale, or filters use expressions poorly modeled by the optimizer. For example, `country = 'VN'` and `currency = 'VND'` may be strongly correlated; assuming independence misestimates row counts.

### 4.2. Cost model

Plan cost typically combines several components:

\[
C \approx C_{CPU} + C_{memory} + C_{I/O} + C_{network}
\]

For a single-node DBMS, I/O and CPU typically dominate decisions. In distributed systems, data transfer costs between nodes can also be substantial. The formula above is a conceptual model; every DBMS has its own cost model, units, and weights.

Costs shown by `EXPLAIN` are generally relative optimizer estimates, not guaranteed milliseconds. Do not directly compare cost numbers across different DBMSs or configurations without understanding their units and cost models.

### 4.3. Why do estimated row counts matter?

If an input to a join has only a few rows, a nested loop can be very efficient. If the input has millions of rows, a hash join or merge join may be superior. If the optimizer misestimates row counts by orders of magnitude, it can choose a bad join order, misuse indexes, or allocate far too little memory.

Therefore, when reading plans, compare `estimated rows` against `actual rows` at key nodes. Large discrepancies are a signal to check statistics, data skew, filter expressions, or correlation assumptions between conditions.

## 5. Table and index access methods

### 5.1. Sequential scan

A **sequential scan** reads table pages in order and checks conditions on every row. Sequential scans fit well when a query needs most of the data, the table is small, or continuous reads outperform jumping across many scattered disk locations.

A sequential scan is not inherently a bad plan. If a filter matches 70% of rows, using an index could require reading many scattered data pages and doing more work than scanning the table in one pass. Caching can also make table scans faster than expected if pages are already in RAM.

### 5.2. Index scan

An index is an auxiliary structure for locating rows by key. B+ tree indexes typically support equality comparisons and range scans. Using an index, the DBMS traverses from root through intermediate nodes to leaves, then retrieves row locations or primary keys to read table data.

```sql
CREATE INDEX idx_orders_customer_created
    ON orders (customer_id, created_at);

SELECT order_id, created_at, total_amount
FROM orders
WHERE customer_id = 42
  AND created_at >= TIMESTAMP '2026-01-01 00:00:00';
```

A composite index on `(customer_id, created_at)` can support equality on the leading column and a range condition on the next column. Column usability depends on index type and DBMS rules. In traditional B+ trees, column order in a composite index matters; `(customer_id, created_at)` is generally not equivalent to `(created_at, customer_id)`.

An **index scan** may need to fetch individual table rows after finding keys. If many rows match and are scattered across pages, random reads can be costly. An **index-only scan** can return results straight from the index when it contains all needed columns and the DBMS's visibility conditions allow it.

Some DBMSs offer a **Bitmap Index Scan** paired with a **Bitmap Heap Scan**: the DBMS combines matching row locations into a bitmap and reads table pages in grouped order to reduce scattered random accesses. This helps when predicates match a moderate fraction of a table or combine multiple indexes.

### 5.3. Costs of indexes

Indexes speed up certain read queries but have costs:

- Consume storage space and buffer cache memory.
- Force `INSERT`, `UPDATE`, and `DELETE` operations to update extra index structures.
- Can cause fragmentation or extra maintenance work.
- Rarely used indexes still consume resources and slow down writes.

Do not index every column out of habit. Base index choices on real queries, selectivity, column order, write frequency, and storage capacity.

### 5.4. Index-friendly predicates

Simple conditions on raw columns use indexes more easily than conditions wrapping columns in functions or expressions. For example:

```sql
-- Can leverage an index on created_at.
WHERE created_at >= TIMESTAMP '2026-01-01 00:00:00'

-- May not use a standard B+ tree index on created_at.
WHERE DATE(created_at) = DATE '2026-01-01'
```

The second query can be rewritten as a half-open time interval preserving exact semantics:

```sql
WHERE created_at >= TIMESTAMP '2026-01-01 00:00:00'
  AND created_at <  TIMESTAMP '2026-01-02 00:00:00'
```

This is an example of a **SARGable** predicate: a filter expression written so the optimizer can search via an index. However, functions on columns can still use expression indexes if the DBMS supports them and a matching index exists. Implicit type casts, leading wildcards like `LIKE '%abc'`, or operators incompatible with the index type can also prevent index usage.

## 6. Join algorithms

Joins are often the most expensive part of a query because the DBMS must match rows from two inputs. The best algorithm depends on input sizes, data ordering, indexes, and available memory.

### 6.1. Nested loop join

A nested loop iterates over each row of the outer input and searches for matching rows in the inner input. If the inner input has an index on the join key, the DBMS can perform fast lookups per outer row.

```text
for each row in outer_input:
    find matching rows in inner_input
    emit joined rows
```

Intuitive complexity is outer row count multiplied by inner lookup cost. For two large tables without suitable indexes, nested loops can generate huge comparison counts and I/O. With a tiny outer input and a good index on the inner table, it can be optimal.

### 6.2. Hash join

A hash join typically builds a hash table from one input (the build side) and scans the other input (the probe side) to find matching keys. It suits equality joins (`=`) and works well when one input fits in memory.

```text
hash_table = build_hash_table(build_input, join_key)
for each row in probe_input:
    for each match in hash_table[row.join_key]:
        emit joined row
```

If the hash table exceeds allocated memory, the DBMS partitions data and writes part of it to temporary files. This is called **spill**. The hash join can still finish, though extra I/O slows it down sharply.

### 6.3. Merge join

A merge join requires both inputs to be sorted on the join key. The DBMS advances through both sorted streams in parallel, matching equal keys. If inputs are already ordered by an index or earlier step, merge join avoids a large sort. If unsorted, sorting both inputs can be costly.

| Algorithm | Well suited when | Cost risks |
|---|---|---|
| Nested loop | One input is small; the other has a matching lookup index | Lookup count scales with outer row count |
| Hash join | Equality join on two relatively large sets; enough RAM for build side | Hash table spills to memory/disk temp files |
| Merge join | Both inputs are already sorted by join key or sorting aids later steps | Cost of sorting and processing large datasets |

No join algorithm is universally best. When inspecting plans, check actual row counts on both inputs, join conditions, data order, memory usage, and spill indicators.

## 7. Grouping, sorting, and intermediate operators

### 7.1. Hash aggregation and sort aggregation

For `GROUP BY`, a DBMS can use hash aggregation: hashing group keys and updating aggregates per group. This avoids sorting all data upfront, though it needs memory for groups. If group counts grow too large, the hash structure can spill to disk.

Sort aggregation sorts rows by grouping keys and processes consecutive rows with the same key. If data is already ordered appropriately, the DBMS saves sort work. When sorting large datasets, memory and I/O become critical factors.

### 7.2. In-memory vs. external sorting

If data to sort fits in allocated memory, the DBMS completes the sort in RAM. If not, the DBMS splits data into smaller chunks, sorts each chunk, writes them to temporary files, and merges them. This is external merge sort.

External sorting handles datasets larger than RAM, yet reading and writing temp files increases I/O. Queries with `ORDER BY` over many rows, `DISTINCT`, `GROUP BY`, or order-dependent joins can trigger sorting.

### 7.3. Pipelining and materialization

In a pipelined model, lower operators stream rows upward as soon as each row is ready. This reduces the need to store full intermediate results. Some operations like sorting, hash building, or aggregation still must collect many rows before emitting output.

**Materialization** saves intermediate results in memory or temporary storage. It helps when results are reused multiple times or execution boundaries are needed, yet increases memory and I/O usage. When reading plans, watch for sort, spool, materialize, or temporary table nodes depending on DBMS terminology.

## 8. CPU: per-row processing cost

The CPU executes comparisons, expression evaluation, type decoding, predicate checks, key hashing, aggregate updates, and execution control flow. A query can be CPU-bound even without reading much from storage devices.

Common causes of high CPU cost include:

- Processing too many rows due to weak or late-applied filters.
- Heavy per-row calculations, complex expressions, or expensive functions.
- Long string comparisons, repeated type conversions, or parsing large JSON/XML payloads.
- Hash joins, hash aggregations, or sorts over massive datasets.
- High per-row operator call overhead instead of batched execution.
- Lock contention or thread scheduling overhead under high query concurrency.

A common way to reduce CPU usage is shrinking row and column counts as early as possible. Avoid `SELECT *` when the application only needs a few columns. Filters can be pushed down near data sources whenever transformations preserve results.

DBMSs may use vectorized execution, SIMD, and optimized type paths. These improve execution efficiency but do not replace choosing a sound plan: processing rows quickly is still expensive if a query unnecessarily scans billions of rows.

## 9. Memory: buffer pools, work memory, and spills

### 9.1. Buffer pool and page caching

DBMSs typically maintain a buffer pool to retain data and index pages read from storage. When a query needs a page:

1. The DBMS checks whether the page is in the buffer pool.
2. If present, the query reads from RAM (buffer hit).
3. If absent, the DBMS reads the page from storage into memory (buffer miss) and continues.

RAM is vastly faster than persistent storage, so the same query can run dramatically faster when data is cached. Distinguish the DBMS buffer pool from the OS page cache; some DBMSs use direct I/O or other mechanisms so the relationship between the two cache layers varies by system.

### 9.2. Working memory for sorting and hashing

Beyond the buffer pool, the DBMS needs temporary memory for operators such as sorts, hash joins, and hash aggregations. Memory grants may be configured per query, per operator, or by system policy.

If working memory is too small, the DBMS spills intermediate data to disk. If too much memory is granted per query, many concurrent queries can contend for RAM, causing OS swapping or out-of-memory failures.

Therefore, increasing working memory does not always improve performance. Account for per-query memory usage, concurrent query counts, parallel workers, and total available RAM.

### 9.3. Why can returning little data still use lots of memory?

A query returning only 20 rows may still need to sort millions of rows before picking the top 20. If the DBMS cannot use an index to read in order and stop early, temporary memory can be large. Similarly, `DISTINCT` or `GROUP BY` may maintain state for many distinct values even when the final output is small.

When optimizing, inspect how many rows enter each operator, not just how many rows return to the application.

## 10. I/O: data pages, storage, and temporary files

### 10.1. Page reads and locality

DBMSs usually read data in pages or blocks rather than reading individual fields. Page sizes and storage layouts depend on the DBMS. A sequential scan can read contiguous pages, leveraging read-ahead and device bandwidth. An index scan may jump across disparate pages, generating random I/O.

Random I/O typically has higher latency than sequential reads, especially on devices with high seek costs. SSDs narrow the gap compared to spinning disks, though they remain bounded by latency, throughput, queue depth, and IOPS limits. Once most pages reside in RAM, device costs may no longer be the primary bottleneck.

### 10.2. Reading more than necessary

A query can trigger **read amplification** if it reads many pages to extract small amounts of useful data. For instance, an index may find many rows that sit on different pages. An index that does not cover all needed columns also forces the DBMS back to the table for additional reads.

Ways to reduce reads include:

- Filtering on appropriately indexed keys.
- Selecting only needed columns.
- Using covering indexes when read savings outweigh maintenance costs.
- Partitioning to prune irrelevant data regions.
- Keeping query bounds clear and data types properly matched.

### 10.3. Partitioning and partition pruning

Partitioning splits a large table into multiple partitions by key or rule. When a query's predicate aligns with the partition key, the DBMS can skip irrelevant partitions (**partition pruning**), reducing pages read.

For example, an events table partitioned by month may only read partitions within the queried time window. If conditions cannot be inferred from the partition key, the DBMS may still scan many or all partitions. Partitioning also adds administrative complexity and does not replace indexes for lookups inside each partition.

### 10.4. Write I/O and data updates

Read queries can generate indirect write I/O when the DBMS writes sort or hash spills to temporary files. For write queries, an `UPDATE` statement may update the table, multiple indexes, and the transaction log; write cost depends on affected structures and durability settings. Long read queries can also pin old data versions or hinder maintenance in MVCC systems.

## 11. Where can a query bottleneck occur?

| Symptom | Possible bottleneck | What to check |
|---|---|---|
| High CPU, low I/O | Many rows, expensive expressions, hash/sort, or type casts | Actual rows, operator timing, filter conditions, and expressions |
| High read I/O | Scanning many pages, cache misses, random accesses | Pages read, buffer hits/reads, indexes, and partition pruning |
| Rising RAM, temp files | Sort/hash exceeding work memory | Spills, group counts, build-side size, concurrent queries |
| Returns few rows yet slow | Many intermediate rows or sorting before `LIMIT` | Per-node row counts, execution order, and index usability |
| Wide timing variance across runs | Warm vs. cold cache, concurrent load, shifting stats/plans | Repeat runs, cache state, plans, and system load |
| Waiting despite low CPU and I/O | Waiting on locks, connections, resources, or network | Wait events, locks, connection pools, and transaction state |

Observed query duration can include CPU time, I/O wait, lock wait, resource wait, network transfer, and application consumption time. A plan with fast server-side execution can still feel slow if it returns huge payloads or faces network constraints.

## 12. Reading and interpreting EXPLAIN

`EXPLAIN` asks the DBMS to display its execution plan. Exact syntax and output columns vary by DBMS. In PostgreSQL, you can run:

```sql
EXPLAIN
SELECT order_id, created_at, total_amount
FROM orders
WHERE customer_id = 42
  AND created_at >= TIMESTAMP '2026-01-01 00:00:00';
```

`EXPLAIN ANALYZE` actually executes the query and reports observed metrics:

```sql
EXPLAIN (ANALYZE, BUFFERS)
SELECT order_id, created_at, total_amount
FROM orders
WHERE customer_id = 42
  AND created_at >= TIMESTAMP '2026-01-01 00:00:00';
```

With `EXPLAIN ANALYZE`, remember the statement actually runs. When analyzing `INSERT`, `UPDATE`, or `DELETE`, use a test environment or a rollbackable transaction per DBMS behavior; certain side effects or non-transactional commands may not roll back as expected.

### 12.1. Fields to inspect

- **Node type:** running operator, such as Seq Scan, Index Scan, Hash Join, Sort, or Aggregate.
- **Estimated rows:** row count predicted by the optimizer.
- **Actual rows:** actual rows produced per node execution.
- **Loops:** how many times the node executed. With multiple loops, interpret `actual rows` together with `loops` to gauge total rows processed.
- **Startup/total cost:** estimated cost to start and finish the node; not wall-clock time.
- **Actual time:** observed execution time during that run, affected by caching and current load.
- **Buffers:** pages found in cache vs. read from disk, depending on DBMS formatting.
- **Sort method / memory / disk:** sorting algorithm, memory used, and temporary disk spill indicators.

Simplified example:

```text
Hash Join  (cost=120.00..950.00 rows=5000 width=32)
            (actual time=8.1..45.7 rows=62000 loops=1)
  Hash Cond: (o.customer_id = c.customer_id)
  -> Seq Scan on orders o
       (cost=0.00..700.00 rows=50000 width=24)
       (actual time=0.2..20.0 rows=620000 loops=1)
  -> Hash
       (cost=80.00..80.00 rows=4000 width=16)
       (actual time=2.0..2.0 rows=3900 loops=1)
       -> Seq Scan on customers c
```

In this example, the `orders` input actually had 620,000 rows while estimated rows were only 50,000. Join output was 62,000 rows vs. 5,000 estimated. That gap suggests reviewing statistics or join conditions. You cannot conclude hash join is wrong from a snippet alone: inspect the full tree, timings, buffers, data skew, and alternative plans.

### 12.2. Systematic analysis workflow

1. Run the query with parameters and conditions close to production load.
2. Identify nodes with the highest row counts and significant time or I/O.
3. Compare estimated rows with actual rows to spot cardinality errors.
4. Inspect pages read, cache hits, sort/hash spills, and loop counts.
5. Check whether filters can leverage indexes or partitions.
6. Change one factor, re-run under comparable measurement conditions, and compare results.

Do not simply look at the node with the largest `actual time` and blame it as the root cause. Parent node timings often include wait times or child node execution times depending on how the DBMS measures and displays them. Read the tree structure and know how your DBMS aggregates timings.

## 13. Optimizing queries from a practical example

Suppose an application displays a customer's 20 most recent orders:

```sql
SELECT *
FROM orders
WHERE customer_id = 42
ORDER BY created_at DESC
LIMIT 20;
```

If the table has tens of millions of rows and no suitable index, the DBMS might scan many rows, sort results, and pick 20 rows. We can inspect the plan and consider a composite index:

```sql
CREATE INDEX idx_orders_customer_created_desc
    ON orders (customer_id, created_at DESC);
```

Then query only the columns the application needs:

```sql
SELECT order_id, created_at, total_amount, status
FROM orders
WHERE customer_id = 42
ORDER BY created_at DESC
LIMIT 20;
```

With an appropriate index, the DBMS can locate the customer's key range, read in timestamp order, and stop after 20 rows. Still measure in practice: if a customer has very few orders, scanning a small table can already be fast; if the index inflates write costs too much, the overall trade-off might not pay off.

### 13.1. Deep pagination

Paginating with large `OFFSET` forces the DBMS to walk past many rows before returning the next page:

```sql
SELECT order_id, created_at
FROM orders
WHERE customer_id = 42
ORDER BY created_at DESC, order_id DESC
LIMIT 20 OFFSET 100000;
```

For infinite scrolling interfaces, **keyset pagination** can be much more efficient by filtering from the last row's key on the previous page:

```sql
SELECT order_id, created_at
FROM orders
WHERE customer_id = 42
  AND (created_at, order_id) < (:last_created_at, :last_order_id)
ORDER BY created_at DESC, order_id DESC
LIMIT 20;
```

Tuple comparison syntax must match the DBMS. Stable ordering is required, usually by appending a unique key to `ORDER BY`, so rows sharing the same `created_at` are neither skipped nor duplicated across pages.

## 14. Concurrent load and resource limits

An individual query may run fast, yet the system can still bog down when hundreds of queries run concurrently. Queries compete for CPU, RAM, storage bandwidth, buffers, locks, and connections.

If each query is granted 256 MB of working memory and 100 concurrent queries use the maximum, theoretical demand reaches 25 GB—excluding the buffer pool, DBMS processes, OS, and other services. That is why memory configuration must be evaluated under concurrent load rather than on a single sample query.

Some DBMSs enforce memory limits per query, per user, or per workload group. Connection pools cap active concurrent connections, though setting limits too low can queue requests in the application. Monitor both query execution time in the DBMS and wait time acquiring connections.

Long transactions can hold locks or data versions longer, increasing contention and blocking cleanup. In MVCC systems, long read queries force older versions to be retained longer. Thus, execution time, transaction duration, and lock wait time are distinct metrics to track.

## 15. Useful practical techniques

- Write clear filter predicates with matching data types that can utilize indexes.
- Fetch only required columns; avoid shipping excess data over the network.
- Choose indexes based on queries, filter/sort order, and update frequency.
- Keep statistics updated appropriately so the optimizer has realistic estimates.
- Use partitioning when query patterns prune most data by partition key.
- Bound result set sizes and use stable pagination.
- Benchmark on datasets whose skew and scale match production environments.
- Compare execution plans and observed metrics before and after changes.
- Monitor slow queries, high-I/O queries, spills, and resource wait times.

Do not force the DBMS to use a specific index or join algorithm just because one test run looked faster. Hints can help in special cases, but often make plans brittle as data and load evolve. Before reaching for hints, check statistics, query phrasing, indexes, and DBMS version.

## 16. Common misconceptions

| Misconception | Accurate understanding |
|---|---|
| Sequential scans are always slow | Sequential scans can be optimal when most of a table is needed or the table is small |
| Adding an index guarantees fast queries | Indexes incur write overhead; the DBMS uses them only when estimated beneficial |
| `LIMIT 20` means only 20 rows are processed | The DBMS may still read, filter, or sort huge row sets beforehand |
| Small query results mean low memory usage | Sorts, hashes, and aggregates can buffer massive intermediate data |
| Low CPU proves a query is optimal | The query may be stalled waiting on I/O, locks, connections, or other resources |
| Cost in `EXPLAIN` is milliseconds | Cost is usually an internal relative estimate, not wall-clock time |
| Increasing memory speeds up every query | Over-allocating memory can cause concurrent queries to thrash RAM |

## 17. Synthesis scenario: customer revenue report

A report aggregating customer revenue for the latest quarter is running slowly. Before adding indexes, answer these questions:

1. How many rows is the query reading from `orders`? How many did the optimizer estimate?
2. Can the time condition prune partitions or use an index?
3. Is `customers` joined on a suitable key and much smaller in size?
4. Is the join using nested loop, hash join, or merge join? Does the build side fit in RAM?
5. Are grouping and sorting spilling to temporary files?
6. Is time spent primarily in CPU, page reads, temp file writes, or resource waits?

An improvement workflow might look like:

- Verify the query and output match business requirements.
- Read `EXPLAIN ANALYZE` and buffer metrics to identify actual read volume.
- Refresh statistics if cardinality estimates are markedly off.
- Evaluate indexes or partitioning against real filter predicates.
- Trim intermediate columns, filter early, and check join ordering.
- Inspect memory grants and spills under representative concurrent load.
- Re-measure on the same dataset, parameters, and comparable cache state.

The goal is reducing the total work the DBMS must perform to produce accurate results. A plan processing fewer intermediate rows, reading fewer pages, and avoiding spills generally has better potential, though final conclusions must rest on measurements and real load requirements.

## 18. Key takeaways

- SQL describes desired results; the optimizer selects a physical plan to produce them.
- Cardinality and statistics strongly sway choices between table scans, indexes, join orders, and join algorithms.
- CPU evaluates expressions and processes rows; RAM holds pages, hash tables, groups, and sort buffers; I/O reads pages and writes data or temp files.
- Indexes accelerate selective lookups while increasing storage and write costs.
- Nested loop, hash join, and merge join suit different data shapes and predicates.
- Sort/hash spills indicate operators exceeded allocated memory; memory tuning must consider concurrency.
- `EXPLAIN ANALYZE` compares predictions to reality, requiring inspection of row counts, loops, buffers, timings, and tree structure.
- Query optimization must be measured on representative data and load while preserving SQL semantics.

When a query is slow, trace data from the read source through each intermediate operator to the final output. Determine how many rows are read, buffered in memory, spilled temporarily, and transmitted; only then choose targeted changes. This connects SQL syntax to how the DBMS consumes CPU, memory, and I/O in real systems.
