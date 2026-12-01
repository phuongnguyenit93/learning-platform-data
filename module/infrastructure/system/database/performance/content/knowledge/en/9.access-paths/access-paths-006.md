# Bitmap Scans and Combining Multiple Indexes Across DBMSs

A query with multiple filter predicates does not necessarily have to rely on a single composite index. Some DBMSs can read multiple separate indexes, combine the resulting row sets using `AND` or `OR`, and then access the table to retrieve the data. This approach is commonly referred to as index combination, index merge, or a bitmap access path.

The exact mechanism differs across DBMSs. PostgreSQL can construct bitmaps from one or more index scans and then perform a `Bitmap Heap Scan`; MySQL provides the `Index Merge` strategy; Oracle supports bitmap indexes and bitmap operations within query plans. These terms are related, though they do not always refer to the same physical structure.

Within **DATABASE_PERFORMANCE**, database performance tuning must rely on workload measurements, execution plans, statistics, and data access mechanics. This lesson explains how bitmap scans work, how DBMSs combine multiple indexes, when this approach is beneficial, when a composite index or sequential scan is preferable, and how to verify outcomes using execution plans.

## 1. Data Access Paths and the Role of Bitmaps

When executing a `WHERE` clause, the optimizer has multiple ways to locate matching rows:

- **Table scan / sequential scan:** sequentially read table pages and evaluate conditions.
- **Index seek / index range scan:** use an index structure to locate a key or key range, then fetch matching rows.
- **Index-only / covering access:** return results from the index when it contains all needed data and the DBMS can verify validity without reading the table for each row.
- **Bitmap access:** build a set of row locations to read, optionally combining multiple location sets, and then visit data pages in an order that reduces redundant accesses.
- **Partition pruning:** eliminate partitions guaranteed not to contain matching rows before scanning or using indexes within remaining partitions.

A bitmap is one way of representing a set of row or data-page locations. Instead of following each index entry immediately to the table, the DBMS can collect needed locations first, merge them, and then read data pages in physical order or in a way that minimizes repeated visits.

Key point: bitmap access does not mean the returned data itself lives in the bitmap. Bitmaps usually only identify where to read; the DBMS may still have to visit the table to fetch missing columns and recheck conditions.

## 2. How Bitmaps Represent Row Sets

Imagine the `orders` table stored across many data pages. One index on `status` can locate rows with `status = 'PAID'`. Another index on `region` can locate rows with `region = 'NORTH'`.

Each index scan produces a set of row locations (row identifiers or tuple identifiers). Conceptually, this can be illustrated with bitmaps:

~~~text
Row position:   1 2 3 4 5 6 7 8 9 10
status = PAID:  1 0 1 1 0 1 0 0 1  0
region = NORTH: 0 1 1 1 0 0 1 0 1  0

AND:            0 0 1 1 0 0 0 0 1  0
OR:             1 1 1 1 0 1 1 0 1  0
~~~

- The `AND` operation keeps rows satisfying both conditions.
- The `OR` operation keeps rows satisfying at least one condition.
- After combining, the DBMS fetches data from the remaining positions and may re-evaluate predicates.

This is a conceptual model. Actual bitmap storage may use bitsets, compressed location lists, page-oriented structures, or hybrid representations. Some DBMSs build temporary bitmaps from B-tree indexes; other DBMSs store bitmap indexes as a distinct index type.

### Why Collect Locations Before Reading the Table?

If a query needs thousands of rows scattered across many pages, visiting the table immediately after each key lookup can cause many random reads or repeated visits to the same page. Collecting positions and sorting by page allows the DBMS to:

1. Deduplicate row locations found across multiple indexes.
2. Group rows by data page.
3. Read each page once to extract multiple needed rows on that page.
4. Reduce back-and-forth jumping between pages and improve I/O locality.

A bitmap is not guaranteed to beat an index scan. If only a few rows match and they sit on few pages, a direct index lookup can be cheaper than building a bitmap. If most of the table matches, a sequential scan can be the better choice.

## 3. Combining Multiple Indexes with AND and OR

Suppose the `orders` table has `tenant_id`, `status`, `region`, and `created_at` columns. The application frequently searches for orders by tenant, status, and region.

~~~sql
SELECT order_id, created_at, total_amount
FROM orders
WHERE tenant_id = 42
  AND status = 'PAID'
  AND region = 'NORTH';
~~~

If separate indexes exist on `tenant_id`, `status`, and `region`, the DBMS may:

- Scan each index to locate matching position sets.
- Combine the position sets using `AND`.
- Visit the table to fetch `order_id`, `created_at`, and `total_amount`.
- Re-evaluate predicates if required.

For an `OR` condition:

~~~sql
SELECT order_id, customer_id, status
FROM orders
WHERE status = 'PENDING'
   OR region = 'NORTH';
~~~

the DBMS can union position sets from the `status` index and the `region` index. Rows appearing in both sets must be deduplicated to avoid returning duplicate results.

### AND and OR Differ in Selectivity

With `AND`, each additional predicate typically narrows the result set. If individual predicates are selective, the intersection of position sets can be significantly smaller than each individual set.

With `OR`, each additional predicate typically expands the result set. If one branch already matches most of the table, the union bitmap may cover nearly the whole table and lose any advantage over a scan.

Selectivity also depends on data correlation. For instance, `tenant_id = 42` and `region = 'NORTH'` may be strongly correlated if that tenant operates exclusively in the North. You cannot always multiply the probabilities of two predicates as if they were independent. Statistics and actual row counts help the optimizer estimate intersection or union sizes.

## 4. PostgreSQL: Bitmap Index Scan, BitmapAnd, and Bitmap Heap Scan

PostgreSQL features a temporary bitmap access path built from index scan results. A plan may include the following nodes:

- **Bitmap Index Scan:** reads an index and builds a bitmap of matching tuple identifiers.
- **BitmapAnd:** computes the intersection of multiple bitmaps.
- **BitmapOr:** computes the union of multiple bitmaps.
- **Bitmap Heap Scan:** uses the bitmap to visit table pages and retrieve required tuples.

### Example: Combining Multiple Indexes with AND

Suppose two separate indexes exist:

~~~sql
CREATE INDEX idx_orders_tenant
ON orders (tenant_id);

CREATE INDEX idx_orders_status
ON orders (status);
~~~

Query:

~~~sql
SELECT order_id, created_at, total_amount
FROM orders
WHERE tenant_id = 42
  AND status = 'PAID';
~~~

PostgreSQL may choose a conceptual plan like:

~~~text
Bitmap Heap Scan on orders
  Recheck Cond: (tenant_id = 42 AND status = 'PAID')
  -> BitmapAnd
       -> Bitmap Index Scan on idx_orders_tenant
       -> Bitmap Index Scan on idx_orders_status
~~~

The `BitmapAnd` node combines the two bitmaps. `Bitmap Heap Scan` reads the pages of `orders` that contain matching rows. Actual plans may vary based on statistics, data, indexes, and estimated costs.

### Example: Combining with OR

~~~sql
SELECT order_id, status, region
FROM orders
WHERE status = 'PENDING'
   OR region = 'NORTH';
~~~

If suitable indexes exist on both columns, PostgreSQL may choose `BitmapOr`:

~~~text
Bitmap Heap Scan on orders
  Recheck Cond: (status = 'PENDING' OR region = 'NORTH')
  -> BitmapOr
       -> Bitmap Index Scan on idx_orders_status
       -> Bitmap Index Scan on idx_orders_region
~~~

`BitmapOr` merges row locations from both branches. A row satisfying both predicates is returned only once.

### Reading Bitmap Heap Scan Metrics

When using `EXPLAIN (ANALYZE, BUFFERS)`, PostgreSQL can display information such as:

- **Heap Blocks: exact:** number of heap pages where the bitmap identifies exact tuple offsets to read.
- **Heap Blocks: lossy:** number of pages tracked only at the page level, forcing the DBMS to inspect tuples on the page and recheck conditions.
- **Rows Removed by Index Recheck:** number of rows discarded during the condition recheck step.
- **Buffers:** buffer access counts, distinguishing hits and reads according to the plan format.
- **Actual rows and loops:** actual rows emitted and how many times the node executed.

A bitmap can turn lossy when the detailed bitmap structure no longer fits within allocated memory. At that point, the DBMS marks whole pages instead of storing individual tuple identifiers. `Bitmap Heap Scan` must then recheck the predicate on tuples within those pages; the number of rows examined can exceed the rows ultimately returned.

The `work_mem` parameter affects memory available to operations such as bitmaps, sorts, and hashes. Raising `work_mem` can reduce lossy bitmaps for a workload, yet you must account for concurrent operations and active sessions. Setting it too high globally can push total RAM usage beyond server capacity.

### Why Does Recheck Cond Appear?

`Recheck Cond` is the predicate used to verify rows when the bitmap requires rechecking. This matters especially for lossy bitmaps, though seeing a `Recheck Cond` line in the plan does not by itself prove the bitmap went lossy. Inspect `Heap Blocks` exact/lossy and `Rows Removed by Index Recheck` to see the real metrics.

### Does a Bitmap Scan Preserve Index Order?

`Bitmap Heap Scan` typically reads heap pages in page order rather than preserving the key order of the original index. If the query requires `ORDER BY`, the DBMS may need to add a `Sort`. A single index scan can have an advantage if it returns rows in the required order and needs to read only a small amount of data.

This is a key trade-off: bitmaps can reduce random page accesses, yet they lose the inherent ordering of a B-tree.

## 5. MySQL: Index Merge

MySQL InnoDB includes an `Index Merge` strategy that combines results from multiple range scans on indexes of the same table. This is an optimizer-level index combination mechanism; do not assume it behaves identically to PostgreSQL's `Bitmap Heap Scan`.

Common `Index Merge` variants:

- **Intersection:** intersects row identifier sets, typically applicable to `AND` predicates.
- **Union:** unions row identifier sets, typically applicable to `OR` predicates.
- **Sort-union:** collects row identifiers from branches, sorts, and deduplicates them before accessing rows.

### Example: Index Merge Intersection

Suppose separate indexes exist:

~~~sql
CREATE INDEX idx_orders_tenant
ON orders (tenant_id);

CREATE INDEX idx_orders_status
ON orders (status);
~~~

Query:

~~~sql
SELECT order_id, created_at
FROM orders
WHERE tenant_id = 42
  AND status = 'PAID';
~~~

MySQL may choose `Index Merge` intersection if its estimated cost is lower than other access paths. In traditional `EXPLAIN`, you may see:

- `type = index_merge`.
- `key` listing multiple indexes.
- `Extra` containing text such as `Using intersect(...)`.

### Example: Index Merge Union

~~~sql
SELECT order_id, status
FROM orders
WHERE status = 'PENDING'
   OR region = 'NORTH';
~~~

If both branches have suitable index access paths, MySQL may use `Index Merge` union. `EXPLAIN` may show `type = index_merge` and `Extra` such as `Using union(...)`.

With `sort_union`, the DBMS must collect and sort row identifiers before merging. Sort overhead can be significant when branches return many positions.

### Checking Plans in MySQL

You can start with:

~~~sql
EXPLAIN
SELECT order_id, created_at
FROM orders
WHERE tenant_id = 42
  AND status = 'PAID';
~~~

Depending on the version and `EXPLAIN` format, check:

- `type`: whether it is `index_merge`.
- `key`: which indexes are used.
- `rows`: estimated row count.
- `filtered`: estimated percentage of rows remaining after conditions.
- `Extra`: `Using intersect`, `Using union`, or `Using sort_union`.

Versions supporting `EXPLAIN ANALYZE` can provide actual execution metrics. Verify your version's capabilities and remember that `EXPLAIN ANALYZE` executes the query.

### Limitations and Selectivity

`Index Merge` is not used for every `AND`/`OR` combination. The optimizer must identify conditions capable of producing compatible range scans and evaluate total cost. An unindexed predicate, implicit type casting, functions on columns, or an overly large result set can render this strategy unsuitable.

Do not try to force `Index Merge` merely because a table has multiple indexes. If a well-designed composite index can filter and return data more efficiently, it may be a better choice.

## 6. Oracle: Bitmap Indexes and Bitmap Operations

Oracle supports bitmap indexes as a dedicated index type. A bitmap index stores bitmap representations for key values and maps them to the `rowid`s of corresponding rows.

This index type typically fits read-heavy analytical workloads with low- or moderate-cardinality columns and low concurrent updates. For example, columns like `channel`, `region`, `gender_code`, or `status` may fit in certain data warehouses, depending on table size and query patterns.

### Combining Bitmap Indexes

Suppose a `sales` table has bitmap indexes on `channel` and `region`. Query:

~~~sql
SELECT product_id, sale_date, amount
FROM sales
WHERE channel = 'ONLINE'
  AND region = 'NORTH';
~~~

Oracle can combine bitmaps for `channel` and `region` with `AND`, then convert the result into `rowid`s to access the table. For `OR` conditions, the optimizer can use `OR` between bitmaps.

In execution plans, you may see operations such as:

- `BITMAP INDEX SINGLE VALUE` or `BITMAP INDEX RANGE SCAN`.
- `BITMAP AND`.
- `BITMAP OR`.
- `BITMAP CONVERSION TO ROWIDS`.
- `BITMAP CONVERSION FROM ROWIDS`.

Exact operation names depend on the plan, version, and chosen access path.

### When Are Bitmap Indexes Suitable?

Bitmap indexes are generally beneficial when:

- Columns have relatively few distinct values compared to total row count.
- Workloads combine multiple `AND`/`OR` filter conditions.
- Analytical queries touch many rows while still eliminating a substantial portion of data.
- Data is mainly batch-loaded or updated with low write concurrency.
- Storage footprint and bitmap maintenance overhead are acceptable.

### Limitations Under Concurrent Writes

Bitmap indexes can increase contention when multiple transactions update different rows that fall within the same bitmap segment. Modifying a bitmap can affect many `rowid`s, making locking and write concurrency far less favorable than standard B-tree indexes in OLTP workloads.

Therefore, do not casually create bitmap indexes on transaction tables with high concurrent updates. For OLTP workloads, B-tree indexes are usually the standard choice; decisions must still rest on data traits, Oracle version, and measurement.

### Bitmap Indexes Are Not the Same as Temporary Bitmap Scans

Distinguish two concepts:

- PostgreSQL can construct temporary bitmaps from B-tree indexes to collect tuple identifiers and visit the heap by page.
- Oracle bitmap indexes store bitmap structures as a separate index type.

Both use bitmaps to combine conditions, yet their storage structures, update costs, and concurrency properties differ.

## 7. Comparing Mechanisms Across DBMSs

| DBMS | Common mechanism | Combination method | What to watch |
|---|---|---|---|
| PostgreSQL | `Bitmap Index Scan` and `Bitmap Heap Scan` | `BitmapAnd`, `BitmapOr` from indexes | `Heap Blocks` exact/lossy, rechecks, buffers, sort |
| MySQL InnoDB | `Index Merge` | Intersection, union, sort-union | `type=index_merge`, `key`, `rows`, `Extra` |
| Oracle | Bitmap indexes and bitmap operations | Bitmap AND/OR, convert bitmap to rowid | Plan operations, cardinality, update cost, and concurrency |
| SQL Server | Can combine index accesses in plans; bitmap filters are typically runtime filters | Index intersection or bitmap filter depending on plan | Actual plan, residual predicates, row counts, and parallelism |

In SQL Server, a `Bitmap` filter is typically a runtime filter created in certain hash join or parallel query plans to prune non-matching rows early. It is not equivalent to stored bitmap indexes like Oracle's, nor should it be assumed equivalent to PostgreSQL's `Bitmap Index Scan`/`Bitmap Heap Scan` chain. When reading a SQL Server plan, clearly distinguish whether an operator is using a runtime bitmap filter or intersecting multiple indexes.

## 8. Combine Multiple Indexes or Create a Composite Index?

Suppose a common query is:

~~~sql
SELECT order_id, created_at, total_amount
FROM orders
WHERE tenant_id = 42
  AND status = 'PAID'
ORDER BY created_at DESC
LIMIT 50;
~~~

There are two design directions:

1. Keep separate indexes on `tenant_id` and `status` and let the optimizer combine them.
2. Create a composite index tailored to the query pattern, for example:

~~~sql
CREATE INDEX idx_orders_tenant_status_created
ON orders (tenant_id, status, created_at DESC);
~~~

There is no single right answer for every system. Weigh the following criteria:

| Criterion | Combining multiple indexes | Composite index |
|---|---|---|
| Filter predicates | Flexible when queries use varied predicate combinations | Optimal for designed column combinations and order |
| Index scans | May need to scan multiple indexes and merge | Can use a single range scan |
| Result ordering | Bitmaps typically lose key order; may require a sort | Can provide order matching index columns |
| Returned data | May still require numerous table visits | Can cover the query if it holds needed columns and visibility permits |
| Write cost | Maintaining multiple separate indexes | Maintaining one wider index; still incurs update costs |
| Storage size | Multiple separate indexes can add up noticeably | Composite index can be large depending on columns and width |
| Reusability | Can serve diverse predicate combinations | Depends on left-prefix and column ordering |

### When Is Combining Multiple Indexes Beneficial?

- Each predicate has its own selective index.
- Predicate combinations vary across queries.
- The resulting intersection or union is small.
- Creating and maintaining an extra composite index has not been justified.
- The DBMS has an efficient index-combination strategy for that workload.

### When Can a Composite Index Be Better?

- A critical query pattern frequently filters on the same column combination.
- Index column order aligns with filter predicates and `ORDER BY`.
- It reduces scan counts and bitmap merge overhead.
- The composite index supplies required columns or eliminates sorting.
- Prefix selectivity fits real parameter values.

For instance, an index `(tenant_id, status, created_at)` supports filtering by `tenant_id` and `status` while returning data ordered by `created_at` within fixed values of the first two columns. However, it does not automatically substitute well for queries filtering solely by `status` or `region`. Account for the leftmost prefix and all other queries in the workload.

## 9. Cases Where Bitmaps Perform Poorly

Bitmaps or index merges can perform poorly in the following situations:

### Low-Selectivity Predicates

If one branch returns most of the rows, the bitmap must track huge numbers of locations. Building and combining the bitmap can cost more than a sequential scan.

### Too Many Rows Spread Across Too Many Pages

If matching rows span most of the table, a bitmap heap scan still has to read very many pages. A sequential scan can read sequentially and utilize I/O more effectively.

### Queries Needing Index Order

A bitmap heap scan typically does not preserve B-tree index order. If the query uses `ORDER BY` with a small `LIMIT`, an ordered index scan can return results early without sorting.

### Lossy Bitmaps and Heavy Rechecks

When a bitmap falls back to a lossy representation, many rows on each flagged page must be rechecked. If lossy pages and rows discarded by recheck spike, CPU overhead can become substantial.

### Correlated Predicates or Estimation Errors

The optimizer may misestimate intersection/union size if statistics fail to reflect data correlation. A multi-index combination plan may be picked even when the actual combined row set is far larger than expected.

### High Bitmap Build or Merge Overhead

For a query returning only a few rows, a direct index lookup can be cheaper than scanning two indexes, constructing bitmaps, combining them, and visiting the heap.

### Continuously Updated Data

For DBMSs with stored bitmap indexes such as Oracle, write overhead and concurrency can become major issues. Account for `INSERT`/`UPDATE`/`DELETE` rates and concurrent transactions.

## 10. How to Read Execution Plans When Multiple Indexes Are Combined

When multiple index scans appear in one plan, identify where they combine and what total post-combination cost looks like.

### For PostgreSQL

Use:

~~~sql
EXPLAIN (ANALYZE, BUFFERS)
SELECT order_id, created_at, total_amount
FROM orders
WHERE tenant_id = 42
  AND status = 'PAID';
~~~

Inspect:

- Is there a `BitmapAnd` or `BitmapOr`?
- How many rows does each `Bitmap Index Scan` return?
- How many heap blocks does `Bitmap Heap Scan` read?
- What are `Heap Blocks` exact and lossy counts?
- Is `Rows Removed by Index Recheck` large?
- Is there a `Sort` after the bitmap scan?
- What do buffer hits/reads and node timings look like?
- Do actual rows diverge from estimated rows?

If multiple bitmap index scans yield a very small final set, combining them can make sense. If `Bitmap Heap Scan` reads nearly the whole table or causes heavy rechecks, compare against a sequential scan and a composite index.

### For MySQL

Use `EXPLAIN` or `EXPLAIN ANALYZE` if supported by your version. Check:

- Is `type` equal to `index_merge`?
- Which indexes are listed in `key`?
- Does `Extra` indicate `intersect`, `union`, or `sort_union`?
- Do `rows` and `filtered` align with actual data?
- Is there a significant sort or table-access step after merging?
- Does actual runtime improve over single-index access or a table scan?

If the optimizer does not choose `Index Merge`, that alone does not prove an index is missing. Another access path may simply have lower cost.

### For Oracle

Use `DBMS_XPLAN` to inspect the execution plan, for example:

~~~sql
SELECT *
FROM TABLE(DBMS_XPLAN.DISPLAY_CURSOR(NULL, NULL, 'ALLSTATS LAST'));
~~~

Depending on privileges and execution statistics configuration, you can inspect bitmap operations, estimated rows, actual rows, buffers, and rowid conversion steps. Check actual metrics for every operation and impacts on write queries.

### Distinguish Estimated Plans from Plans with Actual Metrics

Plain `EXPLAIN` may show only estimated plans. To verify whether a bitmap actually cuts down work, collect actual runtime metrics such as actual rows, block reads, buffers, elapsed time, and load levels. How execution statistics are gathered depends on the DBMS and may execute the query.

## 11. Workflow for Evaluating Bitmap and Index Combination

You can follow this sequence for queries with multiple filter conditions:

1. **Identify the workload:** record query fingerprint, call frequency, p50/p95/p99, common parameters, and result ratios.
2. **Inspect predicates:** check `AND`/`OR`, data types, `NULL`s, functions on columns, and which predicates can use an index.
3. **Review indexes:** list existing indexes, columns, column order, width, and write costs.
4. **Check statistics:** inspect distinct counts, histograms, most-common values, and correlations between predicates.
5. **Read the plan:** look for `BitmapAnd`/`BitmapOr`, `Bitmap Heap Scan`, `Index Merge`, or corresponding bitmap operations.
6. **Measure intermediate sets:** examine rows from each index, rows after merging, pages read, and rows rechecked.
7. **Compare alternatives:** bitmap, single-index scan, composite index, and sequential/table scan.
8. **Test one change:** composite index, statistics refresh, SQL rewrite, or DBMS-appropriate configuration tuning.
9. **Re-measure:** use the same parameters, data, load level, and time window.
10. **Check side effects:** write latency, index storage size, memory, temp I/O, sorting, and other queries.

When comparing plans, record the DBMS version, relevant settings, and statistics at measurement time. This helps explain plan shifts later if data or workloads evolve.

## 12. Real-World Example: Filtering Orders by Multiple Predicates

An e-commerce system has a large `orders` table. The application has three query patterns:

- Find orders by `tenant` and `status`.
- Find orders by `status` or `region` for reporting.
- Find the newest orders for a `tenant` by `created_at`.

Initially, the system has separate indexes on `tenant_id`, `status`, and `region`.

For the `tenant AND status` query, PostgreSQL may use `BitmapAnd`; MySQL may use `Index Merge` intersection. If both predicates are selective, the merged row count can be small and the access path beneficial.

For the `status OR region` query, PostgreSQL may use `BitmapOr`; MySQL may use `Index Merge` union or `sort_union`. If either predicate matches most of the table, a scan may be cheaper.

For the query finding newest orders by tenant:

~~~sql
SELECT order_id, created_at
FROM orders
WHERE tenant_id = 42
ORDER BY created_at DESC
LIMIT 20;
~~~

a composite index on `tenant_id` and `created_at` may fit much better than merging a tenant index with another index and sorting afterward. Because the query requires order and a small `LIMIT`, reading in index order is highly valuable.

Operations teams must measure each query pattern independently. A bitmap strategy that works well for `AND`/`OR` reports does not mean it works well for ordered top-N queries.

## 13. Common Mistakes

- **Assuming bitmap scans are always faster than index scans:** bitmaps carry build overhead and may read many pages.
- **Treating bitmap indexes and temporary bitmap scans as identical:** Oracle bitmap indexes are a stored index type; PostgreSQL builds temporary bitmaps from B-tree indexes.
- **Assuming the optimizer will always combine multiple indexes:** the optimizer picks plans based on cost and engine-specific limitations.
- **Adding one index per column:** can bloat storage and write costs without improving the workload.
- **Ignoring ORDER BY:** bitmap access can lose index order and introduce a sort.
- **Overlooking lossy bitmaps:** inspect `Heap Blocks` lossy counts and rows discarded by recheck.
- **Raising `work_mem` excessively:** every concurrent operation and session can consume additional memory.
- **Using Oracle bitmap indexes on heavily updated OLTP tables:** can create contention and degrade write concurrency.
- **Comparing plans under different load levels:** benchmark results cease to be comparable.
- **Forcing index combination without measuring:** hints or forced settings can worsen plans as data changes.

## 14. Practice Checklist

When evaluating bitmap scans or combining multiple indexes, answer:

1. Does the query use `AND`, `OR`, or combinations of multiple condition groups?
2. Does each condition have a suitable index, and how selective is it?
3. Are predicates correlated or is data skewed?
4. Is the DBMS using temporary bitmap access, `Index Merge`, or stored bitmap indexes?
5. Which indexes are combined, and via `AND`, `OR`, intersection, or union?
6. How many rows come from each branch, and how many remain after merging?
7. Must many heap blocks or `rowid`s be read?
8. Do lossy bitmaps, rechecks, or sorts occur?
9. Does the query require ordering or `LIMIT` that a single index scan could serve better?
10. Could a composite index reduce scan count and preserve result order?
11. How do write cost, storage size, memory, and concurrency change?
12. After tuning, do latency, throughput, I/O, and related queries improve at the same load level?

## Conclusion

Bitmap scans and multi-index combination let the DBMS merge row-location sets from multiple filter conditions before accessing table data. PostgreSQL builds bitmaps from index scans and can combine them using `BitmapAnd` or `BitmapOr`; MySQL uses `Index Merge` with intersection, union, and sort-union; Oracle provides bitmap indexes with dedicated bitmap operations. These mechanisms differ in storage structure, table access mechanics, and update cost.

Bitmaps or index combinations can work well when conditions are selective, merged sets are small, and grouping locations reduces data accesses. Composite indexes or sequential scans may be better when queries require ordering, need many rows, or have different workload traits. Use execution plans and real metrics to compare alternatives, and verify read, write, memory, and I/O performance after tuning.
