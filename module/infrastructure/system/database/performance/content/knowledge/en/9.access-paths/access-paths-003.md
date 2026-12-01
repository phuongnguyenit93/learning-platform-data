# Point Lookups and Range Scans Using B-tree Indexes

A B-tree index enables the DBMS to locate data by key without reading the entire table. Two common access patterns are **point lookups**, using a condition that identifies a single key or a very small set of keys, and **range scans**, using a condition that specifies an interval of keys. Understanding the B-tree structure and how the optimizer translates SQL conditions into an access path helps engineers design effective indexes, reduce the amount of data read, and accurately assess query cost.

This lesson belongs to the **Access Paths** chapter of the **DATABASE_PERFORMANCE** module. The module teaches database performance optimization methodology grounded in workload measurement, execution plans, statistics, and data access mechanisms; related topics include index design, SQL tuning, identifying transaction contention, I/O bottlenecks, memory, and verifying outcomes after changes. Accordingly, the material focuses on how B-trees serve queries, how to interpret seek/scan indicators in execution plans, and how to measure both the benefits and operational costs of an index.

## 1. How Does a B-tree Store and Locate Keys?

A B-tree is a balanced tree index structure designed to minimize page accesses when searching across large datasets. In many relational DBMSs, indexes are implemented as B+trees: internal nodes hold separator keys and pointers to child nodes; leaf nodes contain index keys along with row-locating information or the row data itself; and leaf nodes are typically linked to support sequential traversal in key order. Implementation details may vary across products.

A B-tree has several important properties:

- **Balanced:** paths from root to leaves have equivalent depth, keeping search time stable as data grows.
- **High branching factor:** each page can hold many keys and pointers, so the tree generally has much smaller height than a typical binary tree.
- **Ordered keys:** keys in the tree are sorted in an order determined by data type and collation.
- **Leaf pages:** store index entries and row-locating details; in a B+tree, leaves typically support consecutive traversal in key order.
- **Page splits/merges:** when keys are inserted, deleted, or updated, the DBMS may need to split pages, redistribute entries, or update the tree structure.

The conceptual example below illustrates a tree with separator keys in the root node and key ranges in the leaf pages:

```text
                         [ 40 | 80 ]
                       /      |      \
                      /       |       \
             [10 20 30]  [50 60 70]  [90 100 110]
                 <------ leaf links ------>
```

This is a simplified diagram illustrating key ordering. Page structure, pointer storage, and duplicate key representation depend on the DBMS; do not treat the diagram as the exact physical format of any specific product.

## 2. Point Lookups

A point lookup accesses an index using a predicate that specifies a single key value, typically an equality comparison (`=`) on a unique key or a highly selective key.

Example:

```sql
SELECT customer_id, full_name, email
FROM customers
WHERE customer_id = 50128;
```

If a B-tree index exists on `customer_id`, the DBMS can start at the root page, traverse internal nodes by key range, reach the leaf page containing key `50128`, and then retrieve the corresponding row. For a unique key, the result is at most one row. For a non-unique key, a single key value may correspond to many rows, so the DBMS must read all matching entries.

The general cost of a lookup consists of:

1. Traversing tree levels to locate the key.
2. Reading the key entry on the leaf page.
3. If the index does not contain all requested columns, additionally accessing the row in the table or data-storing index.

For a tree of height `h`, positioning requires roughly `h` page accesses without caching; actual reads can be lower when the root and internal pages are already in memory. Cost also depends on the number of rows sharing the key, additional lookups, and the randomness of data accesses.

### 2.1. Point Lookups Are Not Always Cheap

An `Index Seek` or key lookup operation may look very targeted, yet it can still be expensive if:

- The predicate is not selective enough and a single value matches very many rows.
- The query performs a table lookup for every matching row found.
- The SQL statement is invoked at very high frequency, causing small per-call costs to accumulate into a large total.
- The needed data pages are not in cache and access triggers heavy random I/O.
- The index is large, has many levels, or suffers fragmentation that increases pages visited.

Therefore, inspect actual row counts, logical reads, physical reads, lookup counts, and query frequency rather than drawing conclusions from the operator name alone.

## 3. Range Scans

A range scan uses the B-tree to locate the starting point of a key interval, then traverses subsequent entries until passing the upper bound. Common predicates include:

- Greater than or greater than/equal comparisons (`>`, `>=`).
- Less than or less than/equal comparisons (`<`, `<=`).
- Intervals using `BETWEEN`.
- Certain string prefix patterns that can exploit B-tree ordering, depending on collation and DBMS.
- Predicates combined with `ORDER BY` and `LIMIT` to fetch a leading slice in key order.

Example fetching orders within a time range:

```sql
SELECT order_id, created_at, total_amount
FROM orders
WHERE created_at >= TIMESTAMP '2026-10-01 00:00:00'
  AND created_at <  TIMESTAMP '2026-11-01 00:00:00'
ORDER BY created_at;
```

With a B-tree index on `created_at`, the DBMS can locate the first leaf page with keys from the start timestamp and scan consecutive entries up to just before the end timestamp. Writing a half-open interval `[start, end)` avoids guessing the smallest time unit or fractional-second precision at the end of a day or month.

Range scan cost can be approximated as the cost of locating the starting point plus the cost of reading the entries/pages within the range. If the range contains `k` rows, post-positioning work grows with the amount of data to traverse. When the range covers a large fraction of the table, the optimizer may choose a table scan because sequential reading costs less than numerous random accesses.

### 3.1. Open Intervals, Closed Intervals, and Data Boundaries

Boundary predicates directly affect both results and the number of rows read:

| Predicate | Meaning |
|---|---|
| `x >= a AND x <= b` | Includes both endpoints |
| `x > a AND x < b` | Excludes both endpoints |
| `x >= a AND x < b` | Includes start endpoint, excludes end endpoint |
| `x BETWEEN a AND b` | Typically equivalent to including both `a` and `b` |

For temporal data, half-open intervals are usually preferable to avoid timestamp precision bugs. For example, fetch October data using `created_at >= first_day_of_october AND created_at < first_day_of_november`, rather than constructing a `23:59:59.999...` cutoff on the last day of the month.

Parameter data types should match the column type. Casting or wrapping the column in a predicate can prevent index usage or force the DBMS to process more rows. If conversion is needed, consider converting the parameter to the appropriate type instead of applying a function to the column, while verifying both semantics and the execution plan.

## 4. Point Lookups and Range Scans on Composite Indexes

A composite index sorts by multiple columns in the order they are declared. Example:

```sql
CREATE INDEX idx_orders_customer_created
ON orders (customer_id, created_at);
```

Key ordering establishes a lexicographical order: first by `customer_id`, then by `created_at` within each customer group. This index fits queries that locate one customer and then scan orders within a time window:

```sql
SELECT order_id, created_at
FROM orders
WHERE customer_id = 50128
  AND created_at >= TIMESTAMP '2026-10-01 00:00:00'
  AND created_at <  TIMESTAMP '2026-11-01 00:00:00'
ORDER BY created_at;
```

The DBMS can locate the `customer_id = 50128` group and then scan the `created_at` range within that group. This is the pattern combining equality on a prefix with a range on the next column.

### 4.1. Why Does Column Order Matter?

With an index on `(customer_id, created_at)`, rows are grouped by `customer_id` first. Queries filtering by customer and a time range generally utilize this structure effectively.

Queries filtering only by `created_at` may not leverage this composite index directly like an index starting with `created_at`, because timestamps are not globally sorted independently of customers. Some DBMSs offer skip scan or other optimizations under specific conditions, but you should not assume every DBMS can use an index suffix efficiently.

Design column order based on actual query patterns:

- Equality predicates are typically considered for leading columns.
- Range columns are usually placed after matching equality columns when queries combine them.
- Columns used for sorting can be included in the index if the key order supports `ORDER BY`.
- Selectivity, distinct value counts, data distribution, and other queries also influence the decision.

These are design guidelines, not absolute rules. The optimizer, query shapes, expressions, collations, partitioning, and data characteristics can all change what works best.

### 4.2. Equality on the Prefix, Range on the Next Column

A common pattern is:

```sql
WHERE tenant_id = :tenant
  AND event_time >= :from_time
  AND event_time < :to_time
```

An index `(tenant_id, event_time)` can locate a single tenant and scan the time interval within that tenant. Reversing the order to `(event_time, tenant_id)` may cause the DBMS to scan the time interval across all tenants and then filter by tenant, depending on predicates and statistics. The right choice depends on tenant share, time-window width, data distribution, and the full set of queries to serve.

## 5. Combining B-trees with ORDER BY and LIMIT

A B-tree maintains key order, so a suitable index can return results in order without a separate sort. Example:

```sql
SELECT order_id, created_at, total_amount
FROM orders
WHERE customer_id = 50128
ORDER BY created_at DESC
LIMIT 20;
```

An index on `(customer_id, created_at)` can locate the customer's group and read backward or from the tail of the key range to retrieve the 20 newest rows. The ability to exploit ascending/descending directions and multi-column ordering depends on the DBMS and index definition.

The advantage is that the DBMS can stop early once 20 rows are found, instead of reading all of a customer's orders and sorting them. However, this benefit only materializes when index order matches the filter predicates and `ORDER BY`, with no expressions or collations altering the required sort order.

If a query requests:

```sql
ORDER BY created_at DESC, order_id DESC
```

and `created_at` can contain duplicates, adding secondary tie-breaker key `order_id` ensures a deterministic order. The index and SQL query must align on column directions if you want to avoid sorting or ensure consistent pagination.

## 6. Row Lookups and Covering Indexes

A B-tree index typically stores key columns plus a reference or locator for the row. If a query needs columns absent from the index, the DBMS may have to perform an extra lookup into the table or data-storing index. Depending on the product, this operation is called Key Lookup, Bookmark Lookup, or heap/table fetch.

Example index:

```sql
CREATE INDEX idx_orders_customer
ON orders (customer_id);
```

Query:

```sql
SELECT order_id, created_at, total_amount
FROM orders
WHERE customer_id = 50128;
```

If the index does not include `created_at` and `total_amount`, the DBMS may have to revisit the base row for every match. When the matching row count is large, many lookups can be expensive.

A covering index contains enough of the columns needed by a query that the DBMS can return results from the index without accessing the base row when applicable. Syntax for adding auxiliary columns varies across DBMSs. For example, SQL Server supports `INCLUDE`; PostgreSQL and MySQL have their own mechanisms and constraints.

Do not stuff every table column into an index just to cover a single query. Wider indexes take more storage, fit fewer entries per page, increase tree height or pages read, and raise write and maintenance costs. Select covering columns based on high-value workloads and measure the overall impact.

## 7. Conditions for B-trees to Support Queries Effectively

### 7.1. Predicates That Can Exploit Index Order

Query predicates must be compatible with key representation and ordering. Generally favorable patterns include:

```sql
WHERE customer_id = :id
```

```sql
WHERE created_at >= :start_time
  AND created_at < :end_time
```

```sql
WHERE customer_id = :id
  AND created_at >= :start_time
  AND created_at < :end_time
```

Conversely, applying a function to a column can prevent the optimizer from using a standard B-tree index:

```sql
-- May fail to utilize a standard B-tree index on created_at
WHERE DATE(created_at) = DATE '2026-10-15'
```

It can be rewritten as an equivalent time interval:

```sql
WHERE created_at >= TIMESTAMP '2026-10-15 00:00:00'
  AND created_at <  TIMESTAMP '2026-10-16 00:00:00'
```

The rewrite must preserve time zones, data types, precision, and business semantics. If the application must filter by an expression, some DBMSs support expression indexes or computed/generated columns; evaluate and measure those separately.

### 7.2. String Predicates

A prefix predicate such as:

```sql
WHERE product_code LIKE 'AB12%'
```

can exploit a B-tree in certain DBMSs and collations because strings sharing a prefix form a contiguous key range. A predicate with a leading wildcard:

```sql
WHERE product_code LIKE '%AB12'
```

usually cannot use standard B-tree ordering to locate the start of a useful range. Support also depends on collation, data type, operator class, and configuration. If substring search is needed, evaluate full-text indexes, trigrams, or specialized mechanisms instead of assuming a B-tree will handle it well.

### 7.3. NULLs, Collation, and Ascending/Descending Order

`NULL` ordering, string comparison rules, case sensitivity, accents/diacritics, and ascending/descending sort order can differ across DBMSs or configurations. `IS NULL` predicates, string comparisons, and `ORDER BY` clauses must be verified on the target system. An index might assist filtering without necessarily providing the exact required sort order if collations or sort directions differ.

## 8. Choosing Between Index Seek, Index Range Scan, and Table Scan

Operator names in execution plans differ across products. Conceptually:

| Access method | When typically suitable | What to measure |
|---|---|---|
| Point lookup / seek | Finding a unique key or a few rows | Seek count, rows returned, additional lookups |
| Index range scan | Scanning a narrow or ordered key range | Range width, leaf pages read, rows discarded |
| Index scan | Reading most or all of an index | Index size, available columns, page count, and covering potential |
| Table/heap/clustered scan | Query needs most of the data or table is small | Pages read, sequential/random behavior, fraction of rows returned |

There is no fixed percentage threshold deciding when a seek beats a scan. The break-even point depends on table size, row size, selectivity, caching, storage speed, lookup overhead, access sequentiality, and concurrency.

A query finding 10 rows in a multi-million-row table usually benefits from a suitable index. A report needing 80% of rows may run faster with a table scan. A range scan on a small covering index can sometimes outperform a table scan even when returning a fairly large number of rows. Measure on real data and workloads.

## 9. Index Design and Verification Example

Suppose an application frequently queries orders by customer within a time range and fetches the newest first:

```sql
SELECT order_id, created_at, total_amount
FROM orders
WHERE customer_id = :customer_id
  AND created_at >= :from_time
  AND created_at < :to_time
ORDER BY created_at DESC
LIMIT 50;
```

We hypothesize that a composite index `(customer_id, created_at)` can locate the customer group, scan the time range in order, and stop once 50 rows are reached. Before creating the index, determine:

- Query frequency and share of the read/write workload.
- Average and maximum orders per customer.
- Typical width of the time range.
- Data distribution across customers and time.
- Current plan, estimated rows, actual rows, pages read, and sort operations.

Verification workflow:

1. Capture baselines using representative parameters: low-volume, average, and high-volume customers; short and long time ranges.
2. Save estimated and actual plans if safely obtainable.
3. Create the test index using the DBMS's syntax.
4. Update or verify statistics following administrative procedures.
5. Re-run under the same workload, data, load rate, and comparable cache state.
6. Check whether the plan uses the index, eliminates sorting, or reduces lookups.
7. Compare p50/p95/p99 latency, throughput, logical reads, physical reads, and CPU.
8. Also measure write cost, index size, creation time, and maintenance overhead.
9. Verify that returned results and row ordering remain unchanged before and after.

If the time range is wide or a customer has huge numbers of orders, the query may still read many entries. The optimizer might select a different plan, and that is not necessarily wrong. If lookup counts remain high, consider a covering index while weighing storage and write costs. If the plan ignores the index, inspect statistics, selectivity, column order, and data types before forcing a plan.

## 10. Write Impact and Maintenance of B-tree Indexes

Indexes speed up certain read paths, yet they must be maintained whenever data changes. On `INSERT`, `DELETE`, or key column updates, the DBMS must add, remove, or move index entries. Potential costs include:

- Extra I/O and CPU for every write.
- Increased storage footprint and cache memory pressure.
- Page splits when leaf pages run out of space.
- Fragmentation or reduced page sequentiality depending on write patterns and implementation.
- Longer backup, recovery, statistics update, and maintenance times.
- Increased lock/latch contention or internal synchronization when concurrent sessions modify related structures.

In composite indexes, every key column contributes to index entry size. Columns with large data types or long values reduce entries per page. Adding covering columns also widens the index. Therefore, do not create a dedicated index for every query without reviewing existing indexes and the write workload.

## 11. Reading Execution Plans to Identify B-tree Access

When inspecting an execution plan, locate index-related operators and identify exactly which part of the condition is used to position keys.

Key concepts to distinguish:

- **Seek condition / index condition:** the condition used to determine the key range to read.
- **Residual predicate / filter:** conditions still evaluated after entries are accessed; can cause the DBMS to read many entries and discard most of them.
- **Lookup:** additional access to the base row or another structure to fetch columns missing from the index.
- **Rows estimated/actual:** predicted vs. actual rows processed or emitted.
- **Loops:** how many times an operator is invoked; especially critical on the inner side of a nested loop.
- **Logical/physical reads:** pages retrieved from cache vs. storage reads as defined by the DBMS.

For example, a plan might seek on `customer_id` yet read hundreds of thousands of entries and filter `created_at` as a residual predicate. That differs from using both `customer_id` and the `created_at` range as positioning predicates. Inspect seek predicate/index condition details instead of looking only at the `Index Seek` label.

A range scan can read more entries than it returns if there are residual filters, join conditions, or rows filtered out post-access. The ratio between entries read and rows returned is a useful signal of access path quality.

## 12. Common Limitations and Design Mistakes

- **Misordered composite index:** an important filter column sits behind a column whose ordering does not match the query pattern.
- **Overly wide range:** a range scan reads too many entries, making a table scan or another plan more efficient.
- **Functions on columns:** predicates no longer align directly with standard B-tree key order.
- **Implicit casting:** type conversions can impair seek eligibility and cardinality estimates.
- **Large residual predicates:** the DBMS reads many entries only to discard most in a later step.
- **Repeated lookups:** a seek finds many rows, each requiring a table access, driving cost up sharply.
- **Overly wide indexes:** consume storage, cache, write overhead, and maintenance time.
- **Ignoring data skew:** the same predicate may be highly selective for one value yet unselective for another.
- **Assuming all DBMSs behave identically:** operator names, row storage, skip scan support, index-only scans, and `NULL` ordering can differ.
- **Evaluating from a single run:** caching, background load, and parameters can skew results.

## 13. Self-Check Exercises

### Exercise 1: Choosing Column Order for a Composite Index

An `events` table has a frequent query filtering `tenant_id` by a single value, then bounding `event_time` within an interval. Propose a column order for a B-tree index and explain.

**Suggested answer:** you can start testing `(tenant_id, event_time)` because the equality condition on tenant pinpoints a key group, followed by a range scan over time within that group. Verify other queries, selectivity, tenant distribution, and the actual plan before finalizing.

### Exercise 2: Point Lookup or Range/Table Scan?

A query filtering `status = 'OPEN'` returns 55% of the rows. A B-tree index on `status` exists, yet the plan chooses a table scan.

**Question:** can we conclude the optimizer made a mistake?

**Suggested answer:** no. Because the fraction of rows to read is large, a table scan may cost less than repeated index accesses and lookups. Measure pages, logical/physical reads, caching, and workload impact before deciding.

### Exercise 3: Analyzing a Residual Predicate

A plan uses an index seek on `customer_id`, reads 100,000 entries, then filters on `created_at` and returns only 40 rows.

**Question:** what should be checked to reduce the volume of data read?

**Suggested answer:** check whether the index structure can place `created_at` after `customer_id`, review statistics and selectivity, verify the time condition can serve as a range predicate, then re-measure entries read, rows returned, and write cost of the new index.

### Checklist for Designing and Evaluating B-trees

- [ ] Determined whether the query needs a single key lookup or a key range scan.
- [ ] Understood the index key order and sort directions.
- [ ] Checked equality, range, `ORDER BY`, and `LIMIT` conditions.
- [ ] Evaluated composite index column order against the workload.
- [ ] Distinguished seek conditions from residual predicates.
- [ ] Measured rows/pages read, lookups, loops, and latency.
- [ ] Considered covering indexes alongside the cost of wider indexes.
- [ ] Measured impact on writes, storage footprint, cache, and maintenance.
- [ ] Tested with multiple representative parameters and range widths.
- [ ] Confirmed returned data and ordering remain correct.

Point lookups and range scans are two ways to exploit B-tree ordering. Point lookups pinpoint a single key or small group of keys; range scans locate a starting point and traverse consecutive keys. When column order is designed well, SQL predicates are index-compatible, and results are verified on real workloads, B-trees can substantially reduce data read. The final decision must still balance read latency, throughput, write cost, memory, I/O, and maintainability.
