# Table Scans vs. Index Lookups: Basic Cost Model

A log table has several million rows. A report needs to find a user's events within a short time window. The DBMS can either read the entire table sequentially and keep matching rows, or traverse an index to locate the rows to read. For another query that needs to return almost the entire table, scanning sequentially from start to finish may be faster than looking up the index and jumping to many scattered locations.

Therefore, **having an index does not mean queries are always faster**. The query optimizer must estimate how many pages need to be read, how many rows need to be processed, whether data is likely in cache, how scattered matching rows are, and the cost of remaining operations. This lesson builds a basic cost model to understand why a DBMS chooses a **sequential/table scan**, an **index scan**, or a hybrid approach.

This lesson belongs to the **Indexes** chapter of the **DATABASE_FUNDAMENTALS** module. Its content connects table structures, keys, SQL, query optimization, data page storage, and DBMS operations. Command examples and execution plan node names focus on **PostgreSQL**; data-reading principles apply more broadly, though algorithms and cost calculations vary across DBMSs.

## 1. Learning Objectives

After this lesson, learners can:

1. Explain that tables are stored as data pages and why page count is often more important than looking only at row count.
2. Distinguish sequential scan, index scan, bitmap heap scan, and index-only scan.
3. Describe the roles of **selectivity**, estimated row count, row width, locality, and cache in query cost.
4. Use an approximate model to compare the cost of reading an entire table against traversing an index and reading matching rows.
5. Understand why an index can help with highly selective conditions yet lose its advantage when fetching most of a table.
6. Read `EXPLAIN` and `EXPLAIN ANALYZE` to inspect plans, estimated rows, actual rows, and scan types.
7. Recognize cases where an index-only scan cannot avoid heap fetches, or a bitmap scan can reduce random page reads.
8. Evaluate write overhead, storage space, and index maintenance before adding a new index.

## 2. A Table Is Not a Free-to-Read List of Rows

### 2.1. Data pages (page/block)

A DBMS stores data on storage devices in block units called **pages** (or **blocks**). A page holds multiple rows along with management metadata and free space for updates. Page size depends on the DBMS; PostgreSQL commonly uses 8 KB pages in standard builds, though this size should not be assumed as a rule for every DBMS.

Suppose a table has 800,000 rows. If a page holds roughly 80 rows on average, the approximate number of data pages is:

\[
P_{table}\approx\frac{800\,000}{80}=10\,000\text{ pages}.
\]

This is only a model-learning estimate. Actual page count also depends on row size, headers, alignment, fill factor, update/delete churn, and unused free space.

**Important point:** reading 800,000 rows from 10,000 pages does not mean the DBMS performs 800,000 device reads. It can read by page, use read-ahead and cache, and process multiple rows in memory once a page is loaded.

### 2.2. Sequential scan

A sequential scan reads the table's pages in storage order, checks the condition on rows, and returns those that satisfy it:

~~~sql
SELECT event_id, user_id, event_type, occurred_at
FROM events
WHERE event_type = 'LOGIN';
~~~

If no suitable index exists, or most of the table needs to be returned, sequential reading can be a sensible option. Page reads often have good locality, and the DBMS can prefetch multiple pages.

In PostgreSQL, the plan typically shows:

~~~text
Seq Scan on events
  Filter: (event_type = 'LOGIN'::text)
~~~

`Seq Scan` is not a sign of a bad query. For small tables, cached tables, or queries needing most rows, a sequential scan is often the right choice.

### 2.3. Indexes store paths to rows

An index is an auxiliary data structure that helps locate key values and record positions faster. In a B-tree, key values are organized in order across index pages; the DBMS traverses pages from root to leaf to locate matching entries.

Example:

~~~sql
CREATE INDEX idx_events_user_time
ON events (user_id, occurred_at);
~~~

Query:

~~~sql
SELECT event_id, user_id, occurred_at
FROM events
WHERE user_id = 42
  AND occurred_at >= TIMESTAMPTZ '2026-12-01 00:00:00+00'
  AND occurred_at <  TIMESTAMPTZ '2026-12-02 00:00:00+00';
~~~

can use the B-tree to locate the key range for `user_id = 42` and the matching `occurred_at` interval. An index typically stores keys alongside row-locating info; to retrieve columns not present in the index, the DBMS also needs to read table (heap) pages.

In PostgreSQL, a plan might be:

~~~text
Index Scan using idx_events_user_time on events
  Index Cond: ((user_id = 42) AND (occurred_at >= ...) AND (occurred_at < ...))
~~~

**An index scan involves at least two cost ideas:** finding entries in the index, and then accessing corresponding rows in the table if the query needs data from the heap.

## 3. Three Main Components of Cost

### 3.1. Page I/O

Reading pages from memory or storage is often a significant part of a query. We can distinguish:

- **Sequential I/O:** reading nearby pages in order; often makes good use of read-ahead.
- **Random I/O:** accessing pages at scattered locations; can incur many separate reads.
- **Cache hit:** the page is already in memory cache; no re-read from storage is needed.

An index scan may read far fewer pages than a full-table scan, yet if matching rows are scattered across thousands of pages, the number of heap accesses can still be large.

### 3.2. CPU for row and condition processing

Once a page is in memory, the DBMS still needs to:

- Read and decode tuples.
- Evaluate `WHERE` conditions.
- Check visibility/MVCC or appropriate access rules.
- Perform column projection, expressions, joins, sorts, or aggregates.

Thus, queries do not only spend I/O. A complex predicate over millions of rows can consume significant CPU even when data is already in cache.

### 3.3. Startup cost and total cost

A plan node has:

- **Startup cost:** cost before the first row can be returned.
- **Total cost:** estimated cost to run the plan node to completion.

For example, an index scan can return the first row early, whereas a sort or hash aggregate needs to read much data before emitting results. If a query has `LIMIT 10`, startup cost and early termination capability can matter more than total cost for the full result set.

In PostgreSQL, `EXPLAIN` displays cost pairs as `cost=startup..total`. These are **relative internal cost units**, not milliseconds and not absolute wall-clock predictions.

## 4. Selectivity: How Much Data Does a Condition Filter?

### 4.1. Definition

**Selectivity** of a condition is the ratio of rows satisfying the condition to the total number of rows considered:

\[
Selectivity=\frac{\text{matching rows}}{\text{total rows}}.
\]

For example, a table with 800,000 rows:

- Condition returning 800 rows: selectivity = 800 / 800,000 = **0.1%**.
- Condition returning 80,000 rows: selectivity = **10%**.
- Condition returning 640,000 rows: selectivity = **80%**.

In common usage, a condition returning very few rows is called **highly selective**. A condition returning most rows has low selectivity.

### 4.2. Why does selectivity affect scan choice?

When a condition matches only 0.1% of rows, an index lookup can skip most table pages. When a condition matches 80%, the DBMS may have to read almost all heap pages via the index; jumping between scattered locations can be more expensive than a sequential scan.

There is no fixed selectivity threshold like 5%, 10%, or 20% that applies to every table. The crossover point depends on:

- Number of table pages and index pages.
- Matching row count and how many heap pages must actually be accessed.
- Whether matching rows are clustered together or scattered.
- Cache, storage speed, and I/O costs assumed by the planner.
- Row width, number of columns to retrieve, and additional filter conditions.
- Whether early termination via `LIMIT` is possible.

### 4.3. Matching row count does not equal pages to read

Suppose 8,000 rows match:

- If they are concentrated within 100 pages, heap access can be relatively compact.
- If each row sits on a different page, nearly 8,000 pages might have to be accessed.

This is why **locality/correlation** matters. Two tables with the same row count and same selectivity can have vastly different index scan costs.

## 5. Basic Cost Model

The model in this section is simplified for reasoning, not a reproduction of the planner's full formula.

### 5.1. Sequential scan cost

Let:

- \(P_T\): number of table pages.
- \(N_T\): number of rows in the table.
- \(C_{seq}\): relative cost of reading one page sequentially.
- \(C_{tuple}\): CPU cost to process one row.
- \(C_{filter}\): CPU cost to evaluate the filter condition for one row.

We have an approximate model:

\[
C_{seqscan}\approx
P_T\times C_{seq}
+N_T\times(C_{tuple}+C_{filter}).
\]

A sequential scan must go through the table's pages and evaluate the condition on examined rows. Even if only a few columns are projected, the DBMS still must read the pages containing rows, though it does not necessarily process/output all columns.

### 5.2. Index lookup cost

Let:

- \(P_I\): number of index pages to read.
- \(P_H\): number of heap pages to access for matching rows.
- \(C_{rand}\): relative cost of accessing one random page.
- \(N_M\): number of matching rows.
- \(C_{idx}\): CPU cost to process an index entry.

Simplified model:

\[
C_{index}\approx
P_I\times C_{rand}
+P_H\times C_{heap}
+N_M\times(C_{idx}+C_{tuple}).
\]

In a very rough model, `C_heap` can be treated as close to a data-page access cost; in practice, not every heap fetch is a random disk I/O. Pages may already be cached, multiple rows may share a page, and key order may correlate with physical order.

Modern planners also estimate startup cost, cache effects, correlation, row counts, page counts, multi-column predicates, visibility, and other plan nodes. Therefore, the formulas above are only for **understanding direction**, not for computing exact PostgreSQL costs.

### 5.3. When is an index scan advantageous?

An index scan is usually advantageous when:

1. The search condition matches a small portion of the data.
2. The index is much smaller than the table.
3. Needed rows sit on few pages or have good locality.
4. The query only needs columns already in the index or a few extra columns.
5. Execution can stop early after a few rows.

### 5.4. When is a sequential scan advantageous?

A sequential scan is usually advantageous when:

1. The query needs most of the rows.
2. The table is small and can be read quickly in full.
3. Matching rows are scattered across many pages, forcing an index scan to jump to many locations.
4. The index does not filter strongly enough or the predicate does not fit the index structure.
5. The query needs many columns/rows, so heap access via the index saves little.

## 6. Numerical Estimation Examples

Suppose the `events` table has:

- 800,000 rows.
- Roughly 80 rows/page.
- Approximately 10,000 data pages.
- A small B-tree index of 200 pages.

For illustration, suppose one sequential page costs 1 unit and one random page access costs 4 units. These values are purely problem assumptions, **not wall-clock timings and not recommended configuration settings**.

### 6.1. Highly selective query

Condition matches 0.1%:

\[
800\,000\times0.001=800\text{ rows}.
\]

Suppose the 800 rows sit across roughly 600 distinct heap pages. Illustrative I/O cost:

| Approach | Approximate calculation | Cost |
|---|---:|---:|
| Sequential scan | 10,000 pages × 1 | **10,000** |
| Index scan | (200 index pages + 600 heap pages) × 4 | **3,200** |

Under these assumptions, the index scan has an advantage. In a real system, the index might only need to read a fraction of those 200 pages, heap pages could be in cache, and the planner uses much more sophisticated estimates.

### 6.2. Low-selectivity query

Condition matches 30%:

\[
800\,000\times0.30=240\,000\text{ rows}.
\]

Suppose these rows are scattered across 9,000 heap pages:

| Approach | Approximate calculation | Cost |
|---|---:|---:|
| Sequential scan | 10,000 pages × 1 | **10,000** |
| Index scan | (200 index pages + 9,000 heap pages) × 4 | **36,800** |

In this simple example, sequential scan is cheaper. Reading the index and then accessing almost every table page erases the index's advantage.

### 6.3. What changes the outcome?

If the 240,000 matching rows sit contiguously in a small region, the number of heap pages to read may be much lower than 9,000. If nearly the entire table is already in cache, page access costs also change. If only `COUNT(*)` or a few indexed columns are needed, an index-only plan may be beneficial.

**Do not conclude that index scan is always slow at 30% selectivity or always fast at 0.1% selectivity.** The numbers above only demonstrate that cost depends on the number of pages accessed, not just the resulting row count.

## 7. Types of Index-Based Scan Plans

### 7.1. Index Scan

The DBMS traverses the index to find matching entries, then accesses corresponding rows in the table if columns outside the index are needed.

Advantages:

- Good when the query matches few rows.
- Can support equality, value ranges, and B-tree ordering.
- Can return the first rows early, especially with `LIMIT`.

Costs:

- Must read index pages.
- May have to read many scattered heap pages.
- Each heap fetch can add overhead, especially when cache is ineffective.

### 7.2. Bitmap Index Scan and Bitmap Heap Scan

When many rows match, PostgreSQL can use a bitmap:

1. Find matching row locations in the index.
2. Group locations by heap page.
3. Read heap pages in page order to reduce random access.

Example plan:

~~~text
Bitmap Heap Scan on events
  Recheck Cond: (event_type = 'LOGIN'::text)
  -> Bitmap Index Scan on idx_events_type
       Index Cond: (event_type = 'LOGIN'::text)
~~~

Bitmap scan is often an intermediate strategy between a row-by-row index scan and a full-table scan. When memory is insufficient for the bitmap, PostgreSQL can degrade to a page-level lossy bitmap and must recheck the condition on rows (`Recheck Cond`).

### 7.3. Index Only Scan

If a query only needs columns present in the index, PostgreSQL can use an **Index Only Scan** to avoid heap reads for most rows:

~~~sql
CREATE INDEX idx_events_type_time
ON events (event_type, occurred_at);

SELECT event_type, occurred_at
FROM events
WHERE event_type = 'LOGIN';
~~~

However, PostgreSQL still needs to verify row-version visibility under MVCC. It relies on the **visibility map** to know which heap pages are marked all-visible. If visibility info is insufficient, an `Index Only Scan` plan may still have to access the heap; `EXPLAIN ANALYZE` shows the `Heap Fetches` count.

Therefore, the name `Index Only Scan` does not guarantee zero heap fetches. Vacuuming and table update activity affect how well this plan can be used.

### 7.4. Quick comparison

| Plan | How data is retrieved | Usually advantageous when |
|---|---|---|
| `Seq Scan` | Reads table pages sequentially. | Table is small or most rows are needed. |
| `Index Scan` | Looks up in index then fetches matching rows. | Few matching rows, good heap access locality. |
| `Bitmap Heap Scan` | Collects TIDs by page then reads heap in groups. | Many matching rows, yet still skips many pages. |
| `Index Only Scan` | Reads columns from index, uses visibility map to skip heap when possible. | Query only needs covered columns and visibility map is favorable. |

## 8. PostgreSQL Practice: Creating Tables and Indexes

### 8.1. Create a sample table

The following commands are intended for a fresh practice schema:

~~~sql
CREATE TABLE events (
    event_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    user_id BIGINT NOT NULL,
    event_type TEXT NOT NULL,
    occurred_at TIMESTAMPTZ NOT NULL,
    payload TEXT
);
~~~

The table has primary key `event_id`. No separate indexes exist yet on `user_id`, `event_type`, or `occurred_at`.

### 8.2. Load test data

To observe plans on a sufficiently large table, you can generate synthetic data:

~~~sql
INSERT INTO events (user_id, event_type, occurred_at, payload)
SELECT
    (g % 10000) + 1,
    CASE
        WHEN g % 100 = 0 THEN 'PURCHASE'
        WHEN g % 10 = 0 THEN 'LOGIN'
        ELSE 'VIEW'
    END,
    TIMESTAMPTZ '2026-12-01 00:00:00+00'
        + (g % 86400) * INTERVAL '1 second',
    'sample payload ' || g
FROM generate_series(1, 500000) AS g;

ANALYZE events;
~~~

In this dataset, `PURCHASE` accounts for roughly 1%, `LOGIN` roughly 9%, and `VIEW` the remainder. `user_id` and timestamps have cyclic distributions for practice; this does not fully simulate a production workload.

`ANALYZE` collects statistics so the planner can estimate row counts. If omitted, estimates may rely on stale or default statistics, leading to suboptimal scan choices.

### 8.3. Observe before creating an index

~~~sql
EXPLAIN
SELECT event_id, user_id, occurred_at
FROM events
WHERE event_type = 'PURCHASE';
~~~

Without an index on `event_type`, PostgreSQL usually chooses `Seq Scan` because it must check the condition across the table. Exact output depends on statistics, settings, and data in the runtime environment.

### 8.4. Create a B-tree index

~~~sql
CREATE INDEX idx_events_type
ON events (event_type);

ANALYZE events;
~~~

Run again:

~~~sql
EXPLAIN
SELECT event_id, user_id, occurred_at
FROM events
WHERE event_type = 'PURCHASE';
~~~

The planner may choose `Index Scan` or `Bitmap Heap Scan`. If the result ratio is high or heap fetch cost is large, it may still choose `Seq Scan`. That is a cost-estimation decision, not a sign the index is inactive.

### 8.5. Compare high- and low-selectivity conditions

~~~sql
EXPLAIN
SELECT event_id, user_id, occurred_at
FROM events
WHERE event_type = 'PURCHASE';

EXPLAIN
SELECT event_id, user_id, occurred_at
FROM events
WHERE event_type = 'VIEW';
~~~

Both queries filter on the same column, but resulting row counts differ drastically. Compare estimated `rows` and scan types to observe the effect of selectivity.

Do not use `SET enable_seqscan = off` as proof that an index scan is better. That setting is only useful in controlled diagnostic experiments; it alters planner decisions and does not represent natural plans.

## 9. Composite Indexes, Column Order, and Query Conditions

### 9.1. Multi-column B-tree

Create the index:

~~~sql
CREATE INDEX idx_events_user_time
ON events (user_id, occurred_at);
~~~

This index fits the query:

~~~sql
SELECT event_id, occurred_at
FROM events
WHERE user_id = 42
  AND occurred_at >= TIMESTAMPTZ '2026-12-01 00:00:00+00'
  AND occurred_at <  TIMESTAMPTZ '2026-12-02 00:00:00+00';
~~~

With B-tree, column order matters. Index `(user_id, occurred_at)` typically supports conditions starting with `user_id` and then narrowing the `occurred_at` range. It is not equivalent to `(occurred_at, user_id)` for every query.

### 9.2. Leftmost prefix

Index `(user_id, occurred_at)` is commonly useful for:

- `WHERE user_id = 42`
- `WHERE user_id = 42 AND occurred_at >= ...`
- Queries sorting by `user_id, occurred_at` under suitable conditions.

It is generally not comparably effective when filtering only:

~~~sql
SELECT *
FROM events
WHERE occurred_at >= TIMESTAMPTZ '2026-12-01 00:00:00+00';
~~~

because the leading column `user_id` is unconstrained. The planner may choose a full index scan, bitmap scan, or sequential scan depending on cost; do not assume this composite index will help that query.

### 9.3. Covering index

PostgreSQL lets you add non-key columns in an `INCLUDE` clause:

~~~sql
CREATE INDEX idx_events_user_time_cover
ON events (user_id, occurred_at)
INCLUDE (event_type);
~~~

A query selecting only `user_id`, `occurred_at`, `event_type` may get an index-only scan if visibility conditions allow:

~~~sql
SELECT user_id, occurred_at, event_type
FROM events
WHERE user_id = 42
  AND occurred_at >= TIMESTAMPTZ '2026-12-01 00:00:00+00'
  AND occurred_at <  TIMESTAMPTZ '2026-12-02 00:00:00+00';
~~~

Do not put every column into `INCLUDE`: the index gets larger, consumes more storage, and increases `INSERT`/`UPDATE` overhead. Choose covered columns based on real query workloads.

## 10. Reading EXPLAIN and EXPLAIN ANALYZE

### 10.1. EXPLAIN: inspect the estimated plan

~~~sql
EXPLAIN
SELECT event_id, user_id, occurred_at
FROM events
WHERE user_id = 42;
~~~

`EXPLAIN` shows how the planner intends to run the query without executing it normally. A plan node may look like:

~~~text
Index Scan using idx_events_user_time on events
  (cost=0.42..18.60 rows=50 width=24)
  Index Cond: (user_id = 42)
~~~

Important fields:

- `cost=startup..total`: estimated cost from startup to completing the node.
- `rows`: estimated number of rows returned by the node.
- `width`: estimated average size of an output row, in bytes.
- `Index Cond`: condition used to search inside the index.
- `Filter`: condition applied after rows are fetched at that node.

Cost numbers are relative planner units, not times in ms.

### 10.2. EXPLAIN ANALYZE: execute and measure actuals

~~~sql
EXPLAIN (ANALYZE, BUFFERS)
SELECT event_id, user_id, occurred_at
FROM events
WHERE user_id = 42;
~~~

In PostgreSQL, `ANALYZE` executes the query to gather actual timing and row counts. `BUFFERS` reports buffer activity at plan nodes.

For the `SELECT` query in the example, data is not modified. However, `EXPLAIN ANALYZE` **actually runs the query**, so on heavy queries or expensive functions it can still consume resources. For `INSERT`/`UPDATE`/`DELETE`, the query will execute write operations; run only on test data or wrap in a transaction and roll back when side effects can be controlled.

### 10.3. Comparing estimated rows vs. actual rows

Example:

~~~text
Index Scan ...
  (cost=0.42..18.60 rows=50 width=24)
  (actual time=0.030..0.080 rows=500 loops=1)
~~~

In this illustration, the planner estimated 50 rows while actually returning 500 rows. A 10x discrepancy can cause the planner to pick the wrong join order, scan type, or aggregation strategy.

When you see a large discrepancy:

1. Check whether data changed heavily without running `ANALYZE`.
2. Check if value distributions are skewed or columns are correlated.
3. Check whether statistics suffice for multi-column conditions; consider extended statistics when appropriate.
4. Check if filter expressions make planner estimation difficult.
5. Re-measure on representative data after updating statistics.

### 10.4. BUFFERS: read from cache or storage?

In `EXPLAIN (ANALYZE, BUFFERS)` output:

- `shared hit`: page was already in shared buffers.
- `shared read`: page was loaded into shared buffers during the query; not necessarily a physical device read because OS or storage caches may still serve it.
- `dirtied`/`written`: relates to pages dirtied or written as part of query activity.

Do not equate `shared read` directly to one physical disk read. It describes PostgreSQL's buffer activity; storage layers may have their own caches.

## 11. Why Does the Planner Choose a Table Scan Despite an Index?

Common reasons include:

1. **Small table:** reading the entire table may be cheaper than going through an index.
2. **Many matching rows:** heap access via the index would touch too many pages.
3. **Low estimated selectivity:** the planner predicts most of the table matches the condition.
4. **Stale or missing statistics:** row counts are misestimated.
5. **Query columns mismatch composite index order:** conditions do not constrain the leading column.
6. **Expression on column:** e.g., `LOWER(email) = ...` when only a plain index on `email` exists; an expression index may be needed if the workload justifies it.
7. **Data types or casts:** the condition prevents direct comparison matching with the index.
8. **Query needs many columns:** the index is non-covering, causing high heap fetch cost.
9. **Cache and correlation:** the planner estimates sequential/random page costs per configuration and statistics.
10. **LIMIT and ORDER BY:** a plan may be chosen for startup cost or early-exit capability.

Expression index example:

~~~sql
CREATE INDEX idx_users_lower_email
ON users (LOWER(email));

SELECT user_id
FROM users
WHERE LOWER(email) = LOWER('An@example.test');
~~~

An expression index is only helpful when the query's expression is compatible with the indexed expression. Creating separate indexes for every column transformation increases write and maintenance overhead.

## 12. Index Cost Is Not Just Read Cost

### 12.1. Storage space

Every index is a separate data structure occupying pages and space. A table with many indexes can consume significant extra storage beyond heap data.

### 12.2. INSERT, UPDATE, and DELETE cost

When inserting a row, the DBMS must update relevant indexes. When modifying an indexed column, index entries may need to change. When deleting a row, index entries must also be handled per DBMS mechanisms.

Therefore:

- Many indexes can slow down `INSERT`/`UPDATE`/`DELETE`.
- Rarely used indexes still consume storage and maintenance work.
- Updating `INCLUDE` columns in PostgreSQL can also affect HOT update eligibility and trigger index updates depending on the case.
- Indexes must be analyzed and maintained based on usage, not created once and forgotten.

### 12.3. An index is not a free copy of the table

If indexes cover every read query, heap fetches can drop, at the expense of higher storage and update costs. Balance carefully:

| Goal | Index benefit | Cost / limitation |
|---|---|---|
| Lookup by key | Avoids full-table scan. | Index must be maintained when data changes. |
| Range filtering | Traverses contiguous key ranges. | Effectiveness depends on leading column and selectivity. |
| Sorting | Can provide order from B-tree. | Sort direction, NULL order, and extra columns must match. |
| Index-only | Can avoid heap reads. | Needs sufficient columns and favorable visibility map. |
| Speeding up reports | Can reduce I/O and filter CPU. | Large indexes, write cost, and statistics updates. |

## 13. Practice Exercises and Self-Check

### Exercise 1. Calculate selectivity

A table has 2,000,000 rows. A query returns 4,000 rows. What is the selectivity?

**Answer:** \(4,000/2,000,000=0.002=0.2\%\). The condition matches a small fraction of the table.

### Exercise 2. Estimate page count

A table has 600,000 rows, averaging 100 rows/page. Estimate the number of data pages.

**Answer:** roughly \(600,000/100=6,000\) pages, before accounting for headers, row width, fill factor, and free space.

### Exercise 3. Simple cost comparison

A table has 8,000 pages. Assume sequential reads cost 1 unit/page. The index path reads 100 index pages and 500 heap pages, with each random page costing 4 units. Compare the I/O portion under the simplified model.

**Answer:** `Seq Scan` is roughly 8,000 units; the index path is roughly `(100+500)×4=2,400` units. Under these assumptions, the index path is cheaper; in reality it also depends on cache, locality, and CPU.

### Exercise 4. When is a sequential scan reasonable?

A report needs to read 90% of rows in a table and fetch many columns. Should you force an index scan by default?

**Answer:** No. A sequential scan may be cheaper because accessing most of the heap via an index causes many scattered page reads. Inspect the plan and measure on real data.

### Exercise 5. Reading a plan

In `EXPLAIN`, a node shows `rows=100`, while `EXPLAIN ANALYZE` gives `actual rows=20,000`. What does this suggest?

**Answer:** The planner significantly underestimated row count. Check statistics, data distribution, skew, filter conditions, expressions, and extended statistics if appropriate.

### Exercise 6. Index Scan or Index Only Scan?

A B-tree index has columns `(user_id, occurred_at)`. A query also fetches `payload`, which is not in the index. Can heap fetches be avoided completely with an index-only scan?

**Answer:** Not with the current index alone. The query needs `payload`, so the index is non-covering; the DBMS must read the heap or choose another plan. Adding `payload` to `INCLUDE` may help, though it enlarges the index and raises write cost.

### Exercise 7. Why Bitmap Heap Scan?

A condition matches many rows scattered across many pages. Why might PostgreSQL choose `Bitmap Heap Scan` instead of a row-by-row `Index Scan`?

**Answer:** A bitmap groups locations by heap page, allowing pages to be read in batches and reducing individual random accesses. If nearly the entire table must be read, `Seq Scan` can still be better.

### Exercise 8. Composite index

There is an index `(tenant_id, created_at)`. A query filters only `created_at >= ...`, without filtering `tenant_id`. Is the index guaranteed to be useful?

**Answer:** No. B-trees usually leverage leading columns best; omitting `tenant_id` may force the planner to scan most of the index or choose another path. Evaluate actual queries and column order.

### Exercise 9. Cache

Two runs of the same query show the second run is faster. Can you conclude the planner switched from `Seq Scan` to `Index Scan`?

**Answer:** No. The plan might be identical while data pages were already cached on the second run. Compare `EXPLAIN`/`EXPLAIN ANALYZE`, buffers, and test conditions.

### Exercise 10. Write cost

A table has 12 indexes, yet the application mainly performs `INSERT`s. Does adding indexes always improve the system?

**Answer:** No. Each index consumes space and maintenance overhead during writes. Identify which indexes serve real queries, measure read/write workloads, and safely remove redundant indexes.

### Exercise 11. Reading Heap Fetches

PostgreSQL chooses `Index Only Scan`, yet `EXPLAIN ANALYZE` shows `Heap Fetches: 500`. What does this mean?

**Answer:** The query still had to check the heap for some entries because the visibility map did not confirm all-visible status. `Index Only Scan` does not guarantee every row avoids heap access.

### Exercise 12. Designing an experiment

Describe how to compare `Seq Scan` and an index path for a filter condition on a large table.

**Suggested answer:** Use representative data; run `ANALYZE`; record the query and index definitions; inspect `EXPLAIN`; run `EXPLAIN (ANALYZE, BUFFERS)` multiple times in controlled conditions; compare estimated/actual rows, buffers, timings, cache state, and data scatter. Do not use `enable_seqscan=off` to conclude that an index plan is faster in production.

## 14. Checklist for Reading a Query Plan

When inspecting a plan, ask in order:

1. How many rows does the root node return, and is there a `LIMIT`?
2. Is the table-reading node `Seq Scan`, `Index Scan`, `Bitmap Heap Scan`, or `Index Only Scan`?
3. Are conditions in `Index Cond` or only in `Filter`?
4. Are estimated `rows` close to `actual rows`?
5. How many `loops` are there; is a node repeated many times inside a nested loop?
6. How many page hits/reads do `Buffers` report?
7. Does an index scan have many heap fetches or bitmap rechecks?
8. Does the query need more columns than the index provides?
9. Does a composite index have column order matching predicates and `ORDER BY`?
10. Are statistics fresh and detailed enough for skewed data?
11. Does the plan suit both read load and write load?
12. Have you measured multiple times using representative data?

## 15. Key Takeaways

1. **Sequential scan** reads table pages in order; often sensible for small tables or queries needing many rows.
2. **Index scan** locates keys in the index and may then read corresponding heap pages. Few matching rows do not guarantee few heap pages if rows are scattered.
3. **Selectivity** is the ratio of matching rows; selectivity, page count, row width, locality, cache, and CPU jointly determine cost.
4. The basic model compares full-table sequential read cost against reading index pages and necessary heap pages. It is a mental model, not the planner's complete formula.
5. **Bitmap Heap Scan** groups locations by page to reduce random access; **Index Only Scan** can avoid the heap when the index covers the query and the visibility map permits.
6. PostgreSQL `EXPLAIN` shows the plan and estimated cost; `EXPLAIN ANALYZE` executes the query to measure actual rows, timing, and buffers. Cost is not milliseconds.
7. The planner may pick `Seq Scan` despite an index due to selectivity, cache, table size, statistics, column conditions, or heap fetch cost.
8. Indexes speed up certain read queries but consume storage and increase `INSERT`/`UPDATE`/`DELETE` cost. Create indexes based on real workloads and measurements.

## 16. Official References

1. [PostgreSQL – Using EXPLAIN](https://www.postgresql.org/docs/current/using-explain.html): how to read plans, cost, startup/total cost, rows, and actual time.
2. [PostgreSQL – Planner Cost Constants](https://www.postgresql.org/docs/current/runtime-config-query.html#RUNTIME-CONFIG-QUERY-CONSTANTS): parameters such as `seq_page_cost`, `random_page_cost`, `cpu_tuple_cost`, and `effective_cache_size`.
3. [PostgreSQL – Indexes](https://www.postgresql.org/docs/current/indexes.html): overview of indexes and how the DBMS uses them.
4. [PostgreSQL – Index-Only Scans and Covering Indexes](https://www.postgresql.org/docs/current/indexes-index-only-scans.html): visibility map, `INCLUDE`, and heap fetches.
5. [PostgreSQL – Multicolumn Indexes](https://www.postgresql.org/docs/current/indexes-multicolumn.html): column order and using multi-column indexes.
6. [PostgreSQL – ANALYZE](https://www.postgresql.org/docs/current/sql-analyze.html): gathering statistics for the planner.
