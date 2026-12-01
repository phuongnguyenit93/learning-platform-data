# Identifying Table Scans, Index Scans, Index Seeks, and Row Lookups

## The Role of Execution Plans

An execution plan describes how a database management system (DBMS) intends to retrieve—or has retrieved—data to return results for an SQL query. The plan shows whether the system chooses a table scan, index scan, key-based lookup, multi-source join, sort, aggregation, or additional row fetches from the base table. Reading a plan accurately identifies where data is read, how many rows are processed, and which costs dominate query duration.

In database performance tuning, you cannot conclude a query is slow merely from the length of its SQL text or the number of existing indexes. You must combine actual workload metrics, statistics, execution plans, data access mechanisms, memory usage, and I/O. A plan containing a scan operator is not inherently bad; a plan containing an index seek is not inherently good. Sound judgment depends on rows required, predicate selectivity, data size, access order, and row-fetch cost.

This lesson focuses on distinguishing four common categories of operations:

- **Table scan:** reads table data pages to find rows matching a predicate.
- **Index scan:** traverses part or all of an index structure in index order.
- **Index seek (or the equivalent seek operation in a given DBMS's terminology):** locates a specific key or key range within an index, then reads matching entries.
- **Row lookup (key lookup or bookmark lookup):** uses a key or row locator obtained from an index to fetch additional row columns from the primary storage structure.

Operator names vary across SQL Server, PostgreSQL, MySQL, and other engines. Interpret the meaning of an operation within your target DBMS rather than inferring solely from its label.

## How Data Is Organized and Accessed

### Tables and Data Pages

Databases typically store data in pages (or blocks). A table comprises many pages, each holding multiple rows. To read a row, the DBMS must locate the page containing it, bring the page into memory if not already cached, and find the row's position within that page.

A table scan generally traverses many pages of the table. If the table is small or the query needs most of the rows, sequential page reads can outperform fetching individual rows via an index. If the table is large and only a few rows are needed, a full table scan reads excessive unnecessary data.

Do not equate a table scan with always reading from physical disk. Pages may already reside in the buffer cache or OS page cache. A plan using a scan may still be served largely from memory. When analyzing cost, distinguish pages accessed, logical reads, physical reads, and I/O wait time according to your DBMS's observability metrics.

### B-Tree Indexes

Most relational indexes use a B-tree or B+ tree variant. This structure is organized into levels:

1. Root page, which directs searches.
2. Intermediate pages, which guide navigation toward the matching key range.
3. Leaf pages, which hold index keys and row locators—or additional payload columns depending on design.

Searching for a key usually traverses from the root down through intermediate pages to a leaf page. Once the key is found, the DBMS can return data directly from the index if it contains all required columns, or it must fetch the row from the base table.

Indexes are not free. Every index consumes storage, must be maintained on data modifications, and can slow down `INSERT`, `UPDATE`, and `DELETE` operations. Overly wide indexes also increase the number of pages that must be stored and read.

Some DBMSs support additional index types such as hash, bitmap, GiST, GIN, or full-text indexes. Their search mechanics and plan operators differ from B-trees. General principles of selectivity, read cost, and row fetching remain relevant, but check documentation for the specific index type.

### Row Location in Storage Structures

An index needs a reference to the corresponding table row. How that reference works depends on the DBMS and table organization:

- On a heap table, a secondary index may store a row identifier (RID) or physical tuple pointer to locate the row in the heap.
- On a table with a clustered index, the clustered index key determines row data location; secondary indexes typically store the clustered key as their row locator.
- In InnoDB, secondary index leaf pages store the index key and the primary key; fetching columns absent from the secondary index requires looking up the clustered index by primary key.
- PostgreSQL can use a heap tuple identifier (TID/CTID) from an index to access a row; an Index Only Scan still checks row-version visibility via MVCC mechanisms.

Therefore, when you see a row-fetch operator following an index operation, treat it as an extra step in the data path. Do not assume every DBMS uses the same row-locator mechanism.

## Distinguishing Access Operations

### Table Scan or Sequential Scan

A table scan reads table pages to check which rows satisfy predicates. Depending on the DBMS, the operator may be named Table Scan, Seq Scan, or Full Table Scan.

A table scan is often reasonable when:

- The table is small with few pages.
- The query needs most rows or most columns.
- Filter predicates have low selectivity, matching a large fraction of rows.
- Existing indexes do not align with filter predicates or access order.
- Sequential reading is cheaper than many random index lookups.
- Statistics indicate index access costs more than scanning.

Example:

~~~sql
SELECT order_id, customer_id, status, total_amount
FROM orders
WHERE status <> 'CANCELLED';
~~~

If most orders are not cancelled, the query may need to read nearly the entire table. An index solely on `status` may help little, especially when each matching row requires several other table columns. The DBMS may choose a table scan as the lower-cost path.

A table scan becomes suspect when the table is very large, the query returns only a tiny fraction of rows, and a suitable index exists that the plan ignores. In that case, examine filter predicates, data types, statistics, selectivity, partitioning, and actual costs before drawing conclusions.

### Index Scan

An index scan traverses entries within an index structure—either the full index or a contiguous section of it. Because an index is typically narrower than the base table and may contain needed columns, an index scan can sometimes be cheaper than a table scan.

An index scan can be appropriate when:

- The index is significantly narrower than the base table.
- The query requires columns already present in the index.
- The index order satisfies `ORDER BY` or aids a downstream step.
- Filter predicates allow skipping sections, even without pinpointing a single key.
- The DBMS can stream entries in the required order without an extra sort.

For example, an index on `(created_at, order_id)` can be scanned to retrieve orders chronologically over a broad range. If the query needs many columns absent from the index, the DBMS may still have to fetch rows from the table for each match.

The name Index Scan does not carry the exact same meaning across all products. In SQL Server, Index Scan typically scans the leaf pages of an index. In PostgreSQL, Index Scan typically denotes using index conditions to retrieve TIDs and fetch rows from the heap—it does not necessarily imply scanning the entire index. Inspect the index condition, row counts, pages read, and child operators rather than relying solely on the label.

### Index Seek

Index Seek is a common term—especially in SQL Server—for locating a specific key or key range in an index using a search predicate. PostgreSQL typically represents equivalent operations as an Index Scan with an `Index Cond`; MySQL uses access types such as `ref`, `range`, or `const` depending on the situation.

Example:

~~~sql
SELECT order_id, created_at, total_amount
FROM orders
WHERE order_id = 742018;
~~~

If `order_id` is the primary key or has a suitable index, the DBMS navigates the index levels to locate the target row. With a B-tree, finding an exact key scales logarithmically with key count thanks to its balanced tree structure.

Range searches can also use an index:

~~~sql
SELECT order_id, created_at
FROM orders
WHERE created_at >= TIMESTAMP '2026-10-01 00:00:00'
  AND created_at <  TIMESTAMP '2026-11-01 00:00:00';
~~~

If the index leads with `created_at`, the DBMS seeks to the start of the range and scans entries until the end of the range. Still, if that single month holds most of the dataset, an index range scan paired with heavy row lookups can cost more than a table scan.

**An Index Seek is not automatic proof that a query is optimal.** A seek can return hundreds of thousands of index entries and trigger massive lookup overhead. Always examine actual rows, loop counts, pages read, and total time.

### Row Lookup, Key Lookup, or Bookmark Lookup

When an index locates matching keys but lacks all columns required by the query, the DBMS must return to the primary storage structure to retrieve the missing columns. This step may be called Key Lookup, RID Lookup, Bookmark Lookup, or heap fetch depending on the product.

Example:

~~~sql
SELECT order_id, customer_id, created_at, total_amount, shipping_address
FROM orders
WHERE status = 'READY';
~~~

Suppose an index exists on `status` without including `shipping_address` and the remaining columns. The DBMS can locate `status = 'READY'` entries in the index and then fetch each corresponding row to assemble the full output.

Row lookups often carry significant cost when:

- The filter predicate matches many rows.
- Each matching row requires a separate access to the heap or clustered index.
- Matching rows are scattered across many pages, causing heavy random I/O.
- The buffer cache does not hold the needed pages in memory.
- The lookup operator executes repeatedly inside a Nested Loops join.

One lookup for a single row is rarely concerning. Tens of thousands of lookups in one query can generate heavy logical reads and substantial latency. Whenever lookups appear, check execution counts and the volume of extra data retrieved.

## Comparing Data Access Paths

| Operation | How Data Is Located | Typical Good Fit | What to Check |
|---|---|---|---|
| Table/Sequential Scan | Scans table data pages | Small tables or queries needing most rows | Pages read, rows read, rows returned |
| Index Scan | Traverses index entries in order | Narrow index, many entries needed, or leveraging sort order | Scan range, row count, whether lookups occur |
| Index Seek / Index Cond | Pinpoints key or key range via predicate | Selective predicate matching a key or tight range | Seek predicate, residual predicate, actual row count |
| Row/Key/Bookmark Lookup | Uses row locator to fetch extra row columns | Index finds rows but lacks required columns | Lookup count, logical reads, random access cost |
| Index Only / Covering Access | Returns results purely from index data when allowed | Index contains all columns and visibility allows | Index width, visibility map or consistency checks |

These operations can appear in combination. For instance, a plan may perform an index seek, use Nested Loops to perform repeated row lookups, and then sort the result. Evaluate the entire plan tree and data flow, not just a single prominent operator.

## Understanding Search Predicates vs. Residual Predicates

### Seek Predicate vs. Residual Predicate

One predicate may be used to narrow down the key range in an index; that is the access or seek predicate (`Index Cond`). Another predicate may only be checked after reading an index entry or table row; that is the residual predicate or filter (`Filter`).

For example, given a B-tree index on `(customer_id, created_at)`:

~~~sql
SELECT order_id, created_at, total_amount
FROM orders
WHERE customer_id = 315
  AND created_at >= TIMESTAMP '2026-10-01 00:00:00'
  AND created_at <  TIMESTAMP '2026-11-01 00:00:00'
  AND total_amount > 1000000;
~~~

The predicates on `customer_id` and the `created_at` range can locate a contiguous range of index keys. The `total_amount` predicate cannot narrow the seek range if that column is not part of the index; the DBMS must read matching entries or rows and filter them afterward.

If a query reads 50,000 rows but returns only 120, inspect whether the gap stems from a residual predicate, misestimation, or an unindexed condition. Adding more columns to the index can cut down row fetches, but also widens the index and raises write overhead. Evaluate against the actual workload.

### SARGable Predicates and Index Usability

A SARGable (Search ARGument Able) predicate is written in a form that enables efficient index seeking. Index usage also depends on index type, column order, data types, collation, statistics, and expression syntax.

Direct predicates on columns are typically easier to index:

~~~sql
-- Can use an index on created_at
WHERE created_at >= TIMESTAMP '2026-11-01 00:00:00'
  AND created_at <  TIMESTAMP '2026-12-01 00:00:00'
~~~

Applying a function to an indexed column can prevent standard B-tree index seeking:

~~~sql
-- Illustrative MySQL-style syntax; other DBMSs may use CAST or equivalent expressions
WHERE DATE(created_at) = '2026-11-19'
~~~

You can rewrite this as a half-open timestamp range like the first example, or create an expression/function-based index if supported by your DBMS and justified by the workload. Do not rewrite mechanically: ensure the rewrite preserves exact semantics, time zones, and boundary rules.

Common reasons a predicate fails to use an index as expected:

- Implicit type conversion between column and parameter, especially when the cast wraps the column.
- Functions or arithmetic expressions on columns without a matching expression index.
- Leading-wildcard string matching, such as `LIKE '%abc'`, on a standard B-tree.
- Mismatched collation or comparison operators incompatible with the index definition.
- Composite index column order misaligned with query predicates.
- `OR` expressions or complex predicates causing the optimizer to pick another path; some DBMSs can combine multiple indexes.
- Stale statistics causing the optimizer to misestimate row counts.

Not every function, `OR`, or `LIKE` disqualifies index usage. Verify using the actual operators and execution plan of your target DBMS.

## Designing Composite Indexes and Covering Indexes

### Column Order in Composite Indexes

With a composite B-tree index on `(A, B, C)`, most DBMSs can seek efficiently on a left prefix of the key, such as `A` or `A` combined with `B`. A predicate on `C` alone generally cannot use the leading portion of the index to locate a contiguous range, though some engines may choose strategies like skip scan depending on product and version.

Suppose a common query is:

~~~sql
SELECT order_id, created_at, total_amount
FROM orders
WHERE customer_id = 315
  AND status = 'READY'
ORDER BY created_at DESC;
~~~

A candidate composite index is `(customer_id, status, created_at)`, depending on data distribution and how the DBMS handles ordering. Equality columns often precede range or ordering columns in many cases, though the optimal column order must be validated against workload and plans. There is no universal "most selective column always comes first" rule across every query and DBMS.

Consider other queries sharing the same table and index. An index tailored for one statement may not help queries with different predicates or may impose excessive write overhead.

### Covering Indexes

A covering index includes all columns needed for search predicates, joins, sorting, and the `SELECT` list, enabling the DBMS to return results without touching the base table under eligible conditions.

For instance, if a query needs `customer_id`, `status`, `created_at`, `order_id`, and `total_amount`, you can design an index containing them according to your DBMS syntax:

~~~sql
-- Illustrative SQL Server-style syntax
CREATE INDEX IX_orders_customer_status_created
ON orders (customer_id, status, created_at DESC)
INCLUDE (order_id, total_amount);
~~~

In PostgreSQL, `INCLUDE` can store non-key payload columns on supported index types; other DBMSs handle extra columns differently. A covering index does not always eliminate table access completely. For example, PostgreSQL checks the visibility map to confirm row versions are visible to the current snapshot; if pages are not marked all-visible, the engine still visits the heap.

Benefits of covering indexes:

- Reduce row fetches from the base table structure.
- Reduce logical reads or random I/O on suitable workloads.
- Avoid repeated key/bookmark lookups.
- Can deliver rows in index order without an extra sort step.

Trade-offs:

- Wider indexes consume more disk space and buffer cache memory.
- Writes and updates cost more because more columns must be maintained.
- Frequently updated payload columns can increase page splits, write amplification, or reduce storage efficiency.
- Overly wide covering indexes raise maintenance costs and can hurt overall throughput.

Only include columns when evidence shows queries frequently need them and lookup cost is substantial. Do not copy every table column into an index just to remove a lookup operator from a plan.

## Reading Execution Plans with Estimates and Runtime Metrics

### Estimated Plan vs. Actual Plan

An estimated plan is generated by the optimizer based on SQL text, schema, indexes, statistics, and cardinality estimates. An actual plan is recorded when the statement runs, usually adding actual rows, loop counts, timings, and I/O metrics depending on the DBMS.

Focus on these metrics:

- **Estimated Rows:** rows the optimizer predicts the operator will produce.
- **Actual Rows:** rows the operator actually produced.
- **Rows Read:** rows or index entries read prior to filtering, if reported by the DBMS.
- **Loops/Executions:** number of times the operator executed.
- **Logical Reads and Physical Reads:** page reads from buffer cache vs. storage as reported by the DBMS.
- **Predicate/Filter:** which conditions were used to seek versus filtered afterward.
- **Actual Time:** timing measured at the operator; check whether your DBMS reports cumulative or self time.
- **Memory Grant, Sort/Hash Spill:** allocated memory and any temporary disk spill indicators.

If Estimated Rows diverges sharply from Actual Rows, the optimizer may select the wrong join strategy or access path. Causes include stale statistics, data skew, unmodeled column correlations, non-representative parameters, or hard-to-estimate expressions.

Do not look solely at cost percentage in a graphical plan viewer. Many tools display relative cost from the optimizer's internal model, not actual elapsed time, and costs cannot be compared across different engines. Cross-check row counts, pages read, timings, CPU, I/O, and execution counts.

### Detecting Excessive Lookups

Suppose a plan shows an Index Seek returning 40,000 keys, followed by a Key Lookup invoked 40,000 times to fetch missing columns. Even if the initial seek is fast, total lookup cost can exceed a table scan or a covering index scan.

Warning signs to watch for:

- Very high execution count on a lookup operator.
- High logical reads on the base table or clustered index being probed.
- Rows read far exceeding final rows returned.
- Latency scaling sharply as the number of matching rows grows.
- Lookups causing heavy random I/O or cache misses.
- Nested Loops repeatedly invoking an inner lookup branch.

Potential fixes include creating a covering index, filtering earlier before lookups, rewriting the query to select fewer columns, or accepting a scan when a large fraction of rows match. Measure write overhead and storage impact after any change.

### Bitmap and Multi-Index Combination Strategies

Some DBMSs combine multiple indexes to satisfy multi-predicate queries. PostgreSQL can pair Bitmap Index Scans with a Bitmap Heap Scan. This collects matching row locations first and then reads heap pages in physical order, which can be effective when individual predicates match many entries and page-sorted reads cut random I/O.

Do not treat Bitmap Heap Scan as an error indicator. Inspect heap pages read, rows removed by recheck, exact vs. lossy bitmap status if shown, and memory usage. If the bitmap turns lossy or forces extensive row rechecks, performance can suffer.

## Example: Reading and Improving a Plan

Suppose the `orders` table has tens of millions of rows. The application regularly queries ready orders for a customer within a date window:

~~~sql
SELECT order_id, created_at, total_amount, shipping_address
FROM orders
WHERE customer_id = 315
  AND status = 'READY'
  AND created_at >= TIMESTAMP '2026-11-01 00:00:00'
  AND created_at <  TIMESTAMP '2026-11-20 00:00:00'
ORDER BY created_at DESC;
~~~

Signs of a suboptimal plan might include:

- Scanning the entire table or scanning a wide index.
- Reading millions of entries to return only a few hundred rows.
- Performing a large sort before returning results.
- Repeatedly fetching table rows for many index entries.
- Estimated Rows far below Actual Rows.

Before creating an index, inspect statistics and data distribution. A high-volume customer might have hundreds of thousands of orders, whereas another customer has only a few dozen. Parameter `315` may not represent every workload case.

A candidate index might lead with `customer_id`, `status`, and then `created_at` to support equality predicates and the timestamp range. You could consider including `order_id`, `total_amount`, and `shipping_address` if workload evidence proves lookups are expensive. However, `shipping_address` may be wide; placing it in the index could substantially inflate index size. Depending on application requirements, fetching the address in a second step after paginating a small result set might be worth considering.

After adding an index or revising the query, verify:

1. Does the plan use the intended seek predicates on the target columns?
2. Are rows read and rows returned much closer together?
3. Was the sort eliminated or sharply reduced?
4. Did Key Lookups or heap fetches drop?
5. Are Estimated Rows closer to Actual Rows?
6. Did logical reads, CPU, and p95/p99 latency improve on a representative workload?
7. Did `INSERT`/`UPDATE`/`DELETE` operations slow down?
8. Are index footprint, cache impact, and effects on other queries acceptable?

A new plan with fewer operators is not automatically better. Outcomes must be verified with representative load and runtime metrics.

## Step-by-Step Diagnostic Workflow

When investigating a slow query, follow this sequence:

1. **Identify the query and workload.** Gather query fingerprint, frequency, representative parameters, read/write ratio, row count returned, and business criticality.
2. **Capture a baseline.** Record p50/p95/p99 latency, throughput, CPU, logical reads, physical reads, I/O wait, and lock wait under appropriate load.
3. **Inspect execution plans.** Use an estimated plan to understand optimizer choices; use an actual plan or execution statistics to confirm actual row counts and executions.
4. **Spot anomalies.** Check scans, seeks, filters, sorts, lookups, joins, cardinality estimates, page reads, and memory spills.
5. **Determine the mechanism.** Identify whether the query reads too much data, performs unselective seeks, triggers excessive lookups, waits on locks, or waits on I/O.
6. **Propose one hypothesis-backed change.** For instance, making a predicate SARGable, adjusting composite index column order, adding covering columns, updating statistics, or trimming rows fetched.
7. **Measure the impact.** Re-run the same workload, compare plans and metrics, and check write overhead, storage, and other queries.
8. **Monitor post-deployment.** Observe long enough to catch regressions caused by data growth, cache shifts, or competing workloads.

### When Should You Accept a Table Scan?

Do not try to eliminate every Table Scan or Sequential Scan. A sequential scan can be the optimal choice when a query needs most of the data, the table is small, or an index would trigger excessive row lookups. Forcing an index in those cases can increase execution time, I/O, and CPU.

Treat a scan as a problem only when evidence shows it reads far more data than necessary relative to the result and another access path reduces total cost. Check matching row percentage, pages read, row size, cache residency, and data distribution.

## Terminology Differences Across DBMSs

| Concept | SQL Server | PostgreSQL | MySQL/InnoDB |
|---|---|---|---|
| Table scan | Table Scan, or Clustered Index Scan depending on structure | Seq Scan | Table scan, commonly access type `ALL` in `EXPLAIN` |
| Index lookup/seek | Index Seek | Index Scan with `Index Cond`, or Index Only Scan | `ref`, `range`, `const`, and similar access types |
| Index scan | Index Scan | Index Scan (may scan a range of index entries) | Index scan or access type `index` depending on plan |
| Row fetch from secondary index | Key Lookup or RID Lookup | Heap Fetch in certain access paths | Clustered index lookup by primary key |
| Data satisfied from index | Included columns enabling a covering index | Index Only Scan when visibility allows | Covering index when required columns are in secondary index |

The table above is a conceptual mapping guide, not a substitute for version-specific documentation. Displayed names and plan details change across versions, table types, index types, and plan-viewing tools.

## Common Mistakes

- **Assuming scans are always bad:** a scan can be the cheapest path when many rows are needed or the table is small.
- **Assuming seeks are always good:** a seek can trigger massive lookups or match most of the table.
- **Reading only operator names:** inspect predicates, row counts, loop counts, pages read, and child operators.
- **Conflating Index Scan across engines:** identical names can represent different underlying access paths.
- **Relying solely on Estimated Cost:** cost reflects an optimizer model, not actual runtime duration.
- **Ignoring residual predicates:** the engine may seek an index range yet still read and discard huge numbers of rows.
- **Adding every column to an index:** wide indexes inflate write cost, storage, and memory usage.
- **Skipping statistics checks:** the optimizer can make poor choices due to inaccurate row estimates.
- **Using a single parameter to represent all workloads:** skewed data and parameter sensitivity can yield very different plans.
- **Benchmarking a single query in isolation:** concurrency, caching, locking, and background tasks can make production behave very differently.

## Data Access Plan Reading Checklist

- [ ] Identified exact DBMS engine, version, and table/index structure.
- [ ] Distinguished table scans, index scans, index seeks, and row lookups.
- [ ] Inspected both seek predicates and residual filter predicates.
- [ ] Compared Estimated Rows against Actual Rows.
- [ ] Checked Rows Read, loop counts, and logical/physical reads.
- [ ] Verified whether lookups repeat excessively or trigger random I/O.
- [ ] Checked sorts, joins, spills, and utilization of index ordering.
- [ ] Evaluated selectivity, column order, and covering-index suitability.
- [ ] Checked statistics, data distribution, and parameter sensitivity.
- [ ] Re-measured under a representative workload and checked effects on writes, storage, cache, and other queries.

## Practice: Tracing a Query's Access Path

Using the order lookup query from the example above, carry out the following steps in a test environment or on a representative dataset copy:

1. Run the query for a customer with few orders and for a customer with many orders.
2. Capture both the estimated and actual execution plans using your DBMS tools.
3. Record estimated rows, actual rows, rows read, lookup counts, logical reads, and elapsed time.
4. Identify which step consumes the most cost: scan, seek, lookup, sort, or resource waits.
5. Propose one testable change, such as a tailored composite index or trimming returned columns.
6. Re-run both parameter cases and compare read performance as well as write overhead.

Do not assume the same plan is optimal for every parameter value. If two data segments have different selectivity, inspect plans and actual row counts for each. The goal of this exercise is to explain why the optimizer chose its access path and which metrics prove the new path performs better.

Understanding the interplay among scans, seeks, and lookups enables engineers to see precisely how the database reads data. Combining execution plans with workload statistics, selectivity, actual row counts, and resource costs supports sound index design and SQL tuning while avoiding redundant indexes or forcing inefficient access paths.
