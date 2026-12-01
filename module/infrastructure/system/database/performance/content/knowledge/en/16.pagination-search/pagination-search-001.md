# The Cost of OFFSET When Navigating to Deep Pages

Paginating with OFFSET and LIMIT is a simple way to split query results into pages. On the first few pages, this approach usually works well because the database only needs to read and skip a small number of rows before returning results. However, when users navigate to deep pages, the cost can grow with the number of rows that must be skipped. A query requesting page 10,000 may have to scan through hundreds of thousands of rows before returning a few dozen rows to display.

In database performance tuning, it is important to understand that LIMIT caps the number of returned rows, while OFFSET specifies how many leading rows to skip in the result order. A large OFFSET does not mean the database engine can jump directly to that position in every execution plan. Depending on indexes, sort order, filter predicates, and the database engine, it may have to scan, check, sort, or read many rows before discarding the leading portion.

This lesson analyzes the cost of OFFSET on deep pages, how to read execution plans, the impact of indexes and row width, alternatives such as keyset pagination, deferred join, and cursors, as well as how to maintain stable ordering and validate performance under realistic workloads.

## 1. How LIMIT and OFFSET Work

A common pagination query:

~~~sql
SELECT order_id, created_at, total_amount
FROM orders
WHERE customer_id = 42
ORDER BY created_at DESC, order_id DESC
LIMIT 20 OFFSET 0;
~~~

LIMIT 20 requests at most 20 rows. OFFSET 0 skips no rows. When moving to the second page with a page size of 20:

~~~sql
SELECT order_id, created_at, total_amount
FROM orders
WHERE customer_id = 42
ORDER BY created_at DESC, order_id DESC
LIMIT 20 OFFSET 20;
~~~

The query skips the first 20 rows in the sorted order and returns the next 20 rows. Page 1,000 with a page size of 20 needs to skip 19,980 rows:

~~~sql
SELECT order_id, created_at, total_amount
FROM orders
WHERE customer_id = 42
ORDER BY created_at DESC, order_id DESC
LIMIT 20 OFFSET 19980;
~~~

Logically, the database engine must determine the result order, discard the leading portion, and return the remainder. For a plan based on a scan or an ordered index scan, the minimum number of rows to process can be roughly:

\[
N_{processed}\approx OFFSET+LIMIT
\]

This is a conceptual model for understanding the trend, not a guarantee of exact physical row counts for every plan. Filters, joins, sorts, parallelism, and how the database engine implements LIMIT/OFFSET can change the row counts at each operator.

With OFFSET 500,000 and LIMIT 20, the query may have to process over half a million rows to return 20 rows. If each row requires a table lookup or a join, the cost can be much higher than reading only a small slice of an index.

## 2. Why Is Deep OFFSET Often Slow?

### 2.1. Having to Traverse Skipped Rows

OFFSET represents the number of rows to discard from the result after establishing the order. With a B-tree index scan in a matching order, the database can avoid sorting the entire dataset, yet it may still have to walk through index entries to skip OFFSET rows before fetching the next LIMIT rows.

For example, an index may provide the order created_at DESC, order_id DESC. The query does not need a separate sort, but as OFFSET increases from 0 to 500,000, the iterator still has to advance through a larger number of entries before returning results.

### 2.2. Sorting May Have to Process a Large Dataset

If there is no index supporting ORDER BY, the database engine may need to read all matching rows and then sort them to determine the result slice. Some optimizers use a top-N sort or memory-bounded algorithms to retain only a subset of candidates, but when OFFSET is large, the number of rows to retain or examine can still approach OFFSET + LIMIT.

If the sort exceeds the memory budget, data may be spilled to temporary storage. In that case, the query consumes both CPU for sorting and temporary I/O.

### 2.3. Unnecessary Table Accesses for Discarded Rows

A query may read multiple columns from a table while most rows are discarded by OFFSET. If the index does not cover the returned columns, the database engine may have to perform heap/table lookups for a large number of entries before reaching the final 20 rows.

This is one reason why queries with a deep OFFSET and many SELECT columns become more expensive. You must distinguish the cost of reading index entries from the cost of fetching row payloads from the table.

### 2.4. Joins and Filters Can Amplify Work

If a query joins multiple tables before paginating, the database may produce or process a large intermediate set before sorting and skipping rows. If filter predicates are not pushed down early or a join increases row multiplicity, the cost can far exceed OFFSET + LIMIT.

For a pagination query, inspect where LIMIT/OFFSET is applied in the execution tree. If a lower operator has to generate millions of join rows before Limit receives data, the bottleneck may lie in join order, cardinality, or predicates rather than OFFSET alone.

### 2.5. Cost Grows with Page Depth

With a fixed page size, OFFSET grows nearly linearly with page number. If each page has 50 rows, page 1 skips 0 rows, page 1,000 skips 49,950 rows, and page 100,000 skips nearly 5 million rows. Actual latency does not necessarily scale in a strictly linear way because caching, I/O, sorting, and the plan can change, but the number of rows traversed typically increases with depth.

## 3. ORDER BY Must Define a Unique Order

Pagination requires deterministic ordering. If ORDER BY only uses a non-unique column, rows with the same sort value can appear in different orders across runs.

For example:

~~~sql
SELECT order_id, created_at
FROM orders
ORDER BY created_at DESC
LIMIT 20 OFFSET 20;
~~~

If multiple orders share the same created_at, the order among them is not fully determined. The database may return tied rows in a different sequence when the plan, data, or physical state changes. This can cause duplicate or missing rows across pages.

Add a unique key as a tie-breaker:

~~~sql
SELECT order_id, created_at
FROM orders
ORDER BY created_at DESC, order_id DESC
LIMIT 20 OFFSET 20;
~~~

If order_id is a unique key, the ordering combination uniquely determines each row's position. This rule is also critical for keyset pagination because the next-page predicate must compare all columns in the ordering.

A unique order ensures stability when data does not change. It does not by itself guarantee consistent pages under concurrent INSERT, DELETE, or UPDATE operations. Cross-page consistency must be addressed separately.

## 4. Reading the Execution Plan of an OFFSET Query

When investigating a pagination query, collect both the estimated plan and the actual execution plan in an appropriate environment. Focus on the following points:

- **Scan:** how many rows or pages does the engine read from the table/index?
- **Sort:** is there a sort step, how many rows does it process, and does it spill to temporary storage?
- **Filter:** are many rows discarded after being read?
- **Join:** are many intermediate rows produced before Limit?
- **Limit/Top:** how many rows does the operator receive and how many does it emit?
- **Buffers/I/O:** how do block counts or logical reads grow with OFFSET?
- **Actual rows and loops:** the actual row count and execution loop count of each operator.

Conceptual plan example:

~~~text
Limit
  -> Index Scan using orders_customer_created_idx
       Index Cond: (customer_id = 42)
       actual rows=200020
       Rows Removed/consumed before output: approximately 200000
~~~

If the index scan already provides the right order, the query may avoid a Sort. Yet to return a deep page with OFFSET 200,000 and LIMIT 20, it still has to advance through many entries. Compare scan actual rows, buffers, and elapsed time as OFFSET increases.

Another plan:

~~~text
Limit
  -> Sort
       Sort Key: created_at DESC, order_id DESC
       -> Seq Scan on orders
            Filter: (customer_id = 42)
~~~

This plan shows the query must read matching rows and then sort them before Limit can determine the slice to return. If the sort spills to disk, the cost can be very high. Check suitable indexes, the selectivity of customer_id, statistics, and the number of retrieved columns.

Do not mechanically add up the timings of all operators because a parent node's time may include its children's time. Use total query time and per-operator metrics to pinpoint where the work happens.

## 5. What Costs Can an Index Reduce?

A suitable index can eliminate the sort step and narrow the range of data that must be read. For example:

~~~sql
CREATE INDEX orders_customer_created_id_idx
ON orders (customer_id, created_at DESC, order_id DESC);
~~~

Query:

~~~sql
SELECT order_id, created_at, total_amount
FROM orders
WHERE customer_id = 42
ORDER BY created_at DESC, order_id DESC
LIMIT 20 OFFSET 200000;
~~~

The equality predicate on customer_id restricts the key range, while created_at and order_id provide the sort order. Depending on the database engine and index design, the scan can read in the required order without a separate sort.

However, an index does not eliminate the cost of skipping OFFSET rows. The engine may still have to scan through 200,000 entries within the customer_id range before retrieving the next 20 entries.

### 5.1. Covering Indexes

If the query needs the total_amount column in addition to the key columns, the engine may have to access the table to fetch its value. Some database engines support included columns or covering index mechanisms:

~~~sql
-- PostgreSQL example
CREATE INDEX orders_customer_created_id_cover_idx
ON orders (customer_id, created_at DESC, order_id DESC)
INCLUDE (total_amount);
~~~

A covering index can reduce heap/table lookups when visibility conditions and other factors allow. However, adding columns to an index increases index size, write overhead, and cache pressure. Do not put every SELECT column into an index without measuring the benefit.

### 5.2. Index Scope and Filter Predicates

If queries always filter by open status, you can consider a partial or filtered index when supported by the database engine:

~~~sql
CREATE INDEX orders_open_customer_created_idx
ON orders (customer_id, created_at DESC, order_id DESC)
WHERE status = 'OPEN';
~~~

The query predicates must match the index predicate and the optimizer must be able to prove compatibility. A smaller index can reduce the number of entries traversed, but it still does not fully solve the cost of skipping a deep OFFSET.

## 6. Keyset Pagination (Seek Method)

Keyset pagination, also known as the seek method or cursor-based pagination, uses the values from the last row of the current page as a boundary to find the next page. Instead of counting and skipping leading rows, the query searches for rows that come after the boundary in the chosen order.

Given the order:

~~~sql
ORDER BY created_at DESC, order_id DESC
~~~

Suppose the last row on the current page has:

- created_at = 2026-11-19 10:30:00
- order_id = 8450

The next page uses the predicate:

~~~sql
SELECT order_id, created_at, total_amount
FROM orders
WHERE customer_id = 42
  AND (
      created_at < TIMESTAMP '2026-11-19 10:30:00'
      OR (
          created_at = TIMESTAMP '2026-11-19 10:30:00'
          AND order_id < 8450
      )
  )
ORDER BY created_at DESC, order_id DESC
LIMIT 20;
~~~

This condition requests rows whose created_at is earlier than the boundary; if the timestamp is equal, order_id must be smaller than the last key on the page. It preserves the descending order and gives the B-tree a starting point to locate the next key range.

With the index:

~~~sql
CREATE INDEX orders_customer_created_id_idx
ON orders (customer_id, created_at DESC, order_id DESC);
~~~

the query can seek close to the boundary and read roughly the next 20 rows, instead of traversing hundreds of thousands of preceding rows. The cost generally depends on the number of returned rows and predicate selectivity, rather than growing with the number of pages already traversed.

### 6.1. Using Row-Value Comparison When Appropriate

Some database engines support tuple comparisons:

~~~sql
SELECT order_id, created_at, total_amount
FROM orders
WHERE customer_id = 42
  AND (created_at, order_id) < (
      TIMESTAMP '2026-11-19 10:30:00',
      8450
  )
ORDER BY created_at DESC, order_id DESC
LIMIT 20;
~~~

With descending order on both columns, the less-than tuple condition represents rows that come after the boundary. Support for tuple comparisons and how the optimizer maps them to an index range scan depend on the database engine, data types, and NULLs. Inspect the execution plan rather than assuming all DBMSs optimize this identically.

### 6.2. Mixed ASC and DESC Ordering

If the ordering mixes ascending and descending directions, the keyset condition must accurately reflect the lexicographical order of each component. For example:

~~~sql
ORDER BY priority ASC, created_at DESC, ticket_id ASC
~~~

The next-page condition must include the comparison branches:

- priority is greater than the boundary.
- Or priority equals the boundary and created_at is less than the boundary.
- Or the first two columns equal the boundary and ticket_id is greater than the boundary.

~~~sql
WHERE priority > :last_priority
   OR (
       priority = :last_priority
       AND created_at < :last_created_at
   )
   OR (
       priority = :last_priority
       AND created_at = :last_created_at
       AND ticket_id > :last_ticket_id
   )
~~~

This condition is longer, but it accurately expresses the mixed ordering. Verify index usage and actual row counts in the execution plan.

## 7. Edge Cases in Keyset Pagination

### 7.1. Nullable Sort Columns

NULL does not participate in standard comparisons the same way regular values do. If a sort column can contain NULL, less-than/greater-than predicates may skip NULL rows or fail to produce the expected continuation order.

Options include:

- Choosing a NOT NULL column as the sort key.
- Normalizing NULL into a meaningful sentinel value via an expression and a matching expression index, if business semantics are preserved.
- Handling the NULL group separately with explicit predicates.
- Using NULLS FIRST or NULLS LAST if supported by the database engine, and writing cursor logic to match.

You must clearly establish your database engine's NULL ordering and ORDER BY expression behavior. Do not assume default NULL ordering is identical across PostgreSQL, MySQL, SQL Server, and Oracle.

### 7.2. Mutable Sort Values

If created_at, priority, or another sort column is updated while the user is paginating, a row can move across the cursor boundary. A previously displayed row may reappear, or an unseen row may be skipped.

Keyset pagination reduces the impact of inserts/deletes at the top of the list compared to OFFSET, but it does not guarantee a consistent snapshot if sort columns change. You can use immutable sort keys, an appropriate snapshot transaction, or a business-defined fixed data boundary.

### 7.3. Composite Key Must Be Uniquely Identifying

If created_at is not unique, storing only created_at in the cursor is insufficient. Add a unique key such as order_id. If the combination is still not unique, add tie-breakers until a deterministic order is established.

### 7.4. Filters Changing Between Requests

A cursor is only valid for the same filter conditions and the same sort order. If the user changes customer_id, status, tenant, or sort direction, the old cursor no longer describes a valid position in the new result set.

The API should bind the cursor to a query version or the required filter parameters. You can sign or encode the token to prevent users from tampering with boundary values and accessing out-of-scope data. A token does not replace data access authorization checks.

## 8. OFFSET and Keyset Solve Different Needs

| Criterion | OFFSET/LIMIT | Keyset pagination |
|---|---|---|
| Navigating to the first page | Simple and fast if the query has a matching index | Simple; cursor starts from the beginning |
| Navigating to deep pages | Cost of traversing skipped rows typically grows with OFFSET | Seeks by boundary values, usually more stable |
| Jumping directly to page N | Natively supported | Not directly supported without an existing cursor for that position |
| Displaying total page count | Can be paired with COUNT, though COUNT also has a cost | Typically does not require knowing the total page count |
| Data changes at the top of the list | Can cause duplicates or skipped rows across pages | Less prone to position shifts from inserts at the top, though still affected if sort keys change |
| API | page/size or offset/limit | cursor/next token |
| Suitable use cases | Small tables, shallow pages, explicit page-number jumping | Feeds, timelines, large lists, infinite scroll |

OFFSET remains sensible for small datasets, initial pages, or UIs that require jumping to an arbitrary page. Keyset is generally a better fit for large lists where users browse sequentially across pages.

Do not replace all pagination with keyset if the product requires entering arbitrary page numbers and knowing absolute positions. You can combine both approaches: OFFSET for shallow pages or page jumping, and keyset for continuous browsing flows.

## 9. Deferred Join: Paginate Keys First, Fetch Payloads Later

One way to reduce the cost of OFFSET is to paginate only over a narrow index first, and then fetch wide columns only for the rows that actually need to be returned. This technique is commonly called a deferred join or late row lookup.

Direct query:

~~~sql
SELECT order_id, created_at, total_amount, customer_note
FROM orders
WHERE customer_id = 42
ORDER BY created_at DESC, order_id DESC
LIMIT 20 OFFSET 200000;
~~~

If the index does not cover all columns, the engine may have to access the table for many rows while scanning through the skipped range.

Rewrite to fetch keys first:

~~~sql
SELECT o.order_id, o.created_at, o.total_amount, o.customer_note
FROM (
    SELECT order_id, created_at
    FROM orders
    WHERE customer_id = 42
    ORDER BY created_at DESC, order_id DESC
    LIMIT 20 OFFSET 200000
) AS page
JOIN orders AS o
  ON o.order_id = page.order_id
ORDER BY page.created_at DESC, page.order_id DESC;
~~~

The subquery can be served from a narrow index containing customer_id, created_at, and order_id. After identifying the 20 keys for the page, the outer query fetches the payload columns for only those 20 rows. This can reduce table reads, even though it still must traverse the index entries skipped by OFFSET.

Deferred join does not eliminate the cost of deep OFFSET. It reduces the work of accessing wide rows or performing unnecessary table lookups for discarded rows. Verify whether the optimizer preserves this strategy or rewrites the query differently.

## 10. Total Row COUNT and Its Associated Cost

Pagination UIs often display "page 1 of 12,345" and need the total row count:

~~~sql
SELECT COUNT(*)
FROM orders
WHERE customer_id = 42;
~~~

COUNT may have to read the entire matching range to compute an exact count, even when the current page returns only 20 rows. On large tables, an exact COUNT can incur significant time and I/O separate from the page query itself.

Options:

- Show only a "Next" button if more data exists, by fetching page_size + 1 rows.
- Compute the total count asynchronously or cache the result if freshness requirements allow.
- Use an approximate count if the product accepts it and a suitable statistics source is available.
- Maintain a business-level counter if it can be updated consistently and write overhead is acceptable.
- Execute COUNT only when the user actually needs the total page count.

Do not present an estimated COUNT as an exact number. If the count may be stale, the UI should accurately communicate the nature of the metric.

### The Fetch-One-Extra-Row Technique

With either keyset or OFFSET, the query can request page_size + 1 rows:

~~~sql
SELECT order_id, created_at
FROM orders
WHERE customer_id = 42
ORDER BY created_at DESC, order_id DESC
LIMIT 21;
~~~

If 21 rows are returned, you can display the first 20 rows and use the 21st row to determine that a next page exists. There is no need to count the entire table just to know whether the user can continue.

## 11. Data Consistency Across Pages

Multi-request pagination involves separate queries. If data changes between requests, the result set can shift.

### With OFFSET

Suppose the first page retrieves rows 1 through 20. Before the user requests page two, a new row is inserted at the top of the list. With OFFSET 20, a row that was already seen can be pushed to position 21 and appear again. Conversely, if an earlier row is deleted, an unseen row can shift up and be skipped.

### With Keyset

The cursor marks the last read key. New rows inserted before the boundary typically do not shift the next position, though new rows whose keys fall after the boundary can appear on subsequent pages. If a sort key is updated, a row may cross the boundary.

### Snapshots and Watermarks

If business requirements demand browsing a consistent dataset, consider:

- Snapshot isolation or repeatable read within a long-lived transaction, if supported by the engine and the transaction duration is acceptable.
- A fixed timestamp or sequence boundary, such as fetching only rows with created_at <= snapshot_time.
- A cursor containing a watermark or data version to bound the result set.
- A dedicated export/snapshot mechanism for workflows that must traverse an entire dataset.

Keeping a database transaction open across multiple HTTP requests is usually inappropriate because it holds connections, snapshots, and resources open for a long time. Evaluate true consistency requirements and choose a mechanism with acceptable operational cost.

## 12. Pagination in APIs

An API may support two patterns:

**Offset-based:**

~~~http
GET /orders?customerId=42&page=5&size=20
~~~

The server translates page/size into OFFSET and LIMIT. Validate page and size, enforce a maximum page size, and check for integer overflow when computing the offset.

**Cursor-based:**

~~~http
GET /orders?customerId=42&limit=20&after=eyJjcmVhdGVkQXQiOi...
~~~

The cursor holds the end-of-page boundary, such as created_at and order_id, along with metadata needed to bind filters and ordering. The token should be encoded or signed if clients must not modify its contents. The server must still enforce authorization, tenant isolation, and filter checks on every request.

A valid cursor should:

- Be bound to the exact sort order and ASC/DESC directions.
- Contain enough tie-breaker columns to guarantee a unique ordering.
- Preserve the same data types and precision as the database columns.
- Be bound to relevant filters or reject requests when filters change.
- Include a version to support token schema evolution.
- Avoid containing unnecessary sensitive data.
- Support expiration if required by business rules.

Do not base a cursor on result row position or page number. A cursor must represent the actual sort key.

## 13. Syntax Differences Across Database Engines

Database engines support different pagination syntaxes:

| Database Engine | OFFSET/LIMIT or Equivalent | Notes |
|---|---|---|
| PostgreSQL | LIMIT ... OFFSET ... or FETCH FIRST ... OFFSET ... | EXPLAIN (ANALYZE, BUFFERS) helps inspect row counts and I/O |
| MySQL | LIMIT row_count OFFSET offset | Can also use LIMIT offset, row_count; inspect plans with EXPLAIN/EXPLAIN ANALYZE depending on version |
| SQL Server | ORDER BY ... OFFSET ... ROWS FETCH NEXT ... ROWS ONLY | ORDER BY is required for OFFSET/FETCH syntax; inspect Actual Execution Plan and logical reads |
| Oracle | OFFSET ... ROWS FETCH NEXT ... ROWS ONLY or version-compatible pagination patterns | Inspect execution plan, row source statistics, and workarea usage where available |

SQL Server example:

~~~sql
SELECT order_id, created_at, total_amount
FROM dbo.orders
WHERE customer_id = 42
ORDER BY created_at DESC, order_id DESC
OFFSET 200000 ROWS
FETCH NEXT 20 ROWS ONLY;
~~~

Oracle example:

~~~sql
SELECT order_id, created_at, total_amount
FROM orders
WHERE customer_id = 42
ORDER BY created_at DESC, order_id DESC
OFFSET 200000 ROWS
FETCH NEXT 20 ROWS ONLY;
~~~

Syntax does not dictate performance. The execution plan depends on indexes, statistics, parameters, data distribution, and engine version. Never assume a DBMS implements OFFSET by jumping directly to a row ordinal.

## 14. Benchmarking OFFSET vs. Keyset

To know which approach fits best, compare them on the same dataset and under the same load conditions.

### Test Scenarios

Choose a query with realistic filter predicates and ordering. Measure across multiple depths:

- First page: OFFSET 0.
- Shallow page: OFFSET 1,000.
- Medium page: OFFSET 50,000.
- Deep page: OFFSET 500,000 or an equivalent depth for realistic data.

For keyset, generate cursors at the corresponding positions and run queries past those boundaries. Ensure the cursors match the data and sort order.

### Metrics to Record

| Category | Metrics |
|---|---|
| Latency | p50, p95, p99, average duration |
| Throughput | Requests/minute or queries/second |
| I/O | Logical reads, buffer hits/reads, physical reads, temp reads/writes |
| CPU | CPU time and total elapsed time |
| Plan | Scan type, sort, join, actual rows, loops |
| Memory | Sort/hash memory, spills, and memory grants if applicable |
| Result quality | Row count, ordering, duplicate and missing rows |

Run multiple iterations to observe variance, separate warm-cache and cold-cache cases if required by the benchmark goal, and avoid uncontrolled contention with other workloads. Do not draw conclusions from a single run.

### Comparison Example

Assuming the same predicate customer_id = 42 and page size 20:

| Approach | Expected Work |
|---|---|
| OFFSET 0 | Traverse up to 20 rows |
| OFFSET 100,000 | May traverse around 100,020 entries/rows before returning results |
| OFFSET 1,000,000 | May traverse around 1,000,020 entries/rows |
| Keyset from cursor | Seek to the boundary and read roughly the next 20 rows if index and predicate align |
| Deferred join + OFFSET | Still traverses skipped index entries, but may read payloads for only the final 20 rows |

This is an explanatory work model. Actual plans may read more due to filters, joins, sorts, visibility checks, or table lookups.

## 15. Common Mistakes

- **Assuming LIMIT 20 means only 20 rows are read.** OFFSET, sorts, filters, and joins can force the engine to process many preceding rows.
- **Adding an index and assuming deep OFFSET is solved.** An index may eliminate sorting but still has to traverse the skipped entries.
- **Using ORDER BY on a non-unique column.** Tied rows can shift positions across runs.
- **Using keyset with only a single non-unique column.** The cursor can skip or duplicate rows sharing the same value.
- **Using tuple comparison with NULLs without handling them.** Comparisons can evaluate to UNKNOWN and drop rows.
- **Rewriting OFFSET to keyset while changing sort semantics.** You must preserve sort direction, tie-breakers, and filter predicates.
- **Assuming keyset provides a snapshot.** Newly inserted data or updated sort keys can still alter the result set.
- **Computing total pages with COUNT on every request.** An exact COUNT can be an expensive separate query.
- **Putting every column into a covering index.** Large indexes increase storage footprint and write overhead.
- **Benchmarking only on the first page.** This misses the cost growth as OFFSET increases.

## 16. Process for Selecting and Implementing a Pagination Strategy

1. **Define UI behavior.** Do users need to jump to arbitrary page numbers, or only move forward/backward in a list?
2. **Measure data size and access depth.** Determine matching row counts, page size, deep-page frequency, and p95/p99 targets.
3. **Inspect ORDER BY.** Add a unique tie-breaker and define NULL ordering rules.
4. **Read the execution plan.** Check scans, sorts, filters, joins, buffers, temp I/O, and rows traversed.
5. **Evaluate indexes.** Review filter predicates, column order, sort direction, and returned columns.
6. **Select the approach.** OFFSET for shallow pages/page jumping; keyset for sequential browsing; deferred join when payload lookup is costly; cursor or snapshot for matching consistency needs.
7. **Preserve semantics.** Verify NULLs, duplicates, sort direction, time zones, parameters, and concurrent data mutations.
8. **Benchmark across multiple depths.** Compare p95/p99, CPU, I/O, temp usage, rows read, and result correctness.
9. **Deploy with monitoring.** Track latency by page depth, cursor error rates, database load, and impact on writes.
10. **Harden the API.** Cap page size, validate offset, bind cursors to filters/sort order, and define behavior when a cursor expires or becomes invalid.

## 17. Verification Checklist

- [ ] The query has a deterministic ORDER BY and a unique tie-breaker.
- [ ] First, shallow, and deep pages have been measured.
- [ ] Scanned/actual rows were checked rather than looking only at LIMIT.
- [ ] Presence of Sort operators or spills to temporary storage was verified.
- [ ] Indexes were verified to support both filter predicates and sort order.
- [ ] Row width and the feasibility of deferred join/covering index were evaluated.
- [ ] If using keyset, the cursor includes sufficient keys and correct sort directions.
- [ ] NULL values and non-unique sort columns are handled.
- [ ] Consistency requirements when data changes between pages are defined.
- [ ] COUNT cost and the mechanism for indicating a next page were evaluated.
- [ ] Benchmarked under representative load comparing p95/p99, CPU, I/O, and memory.
- [ ] Write overhead and storage footprint of any new index were checked.
- [ ] API limits on page size, offset validation, and cursor verification were checked.

OFFSET/LIMIT is convenient for shallow pages and UIs that require jumping to page numbers, but its cost typically grows when many rows must be skipped. Indexes can eliminate sorting and reduce table lookups, yet they do not remove the number of entries that must be traversed. For large lists browsed sequentially, keyset pagination is usually more efficient because it seeks from the previous page's boundary key; deferred join can reduce payload fetching for skipped rows. Choose based on product behavior, maintain stable ordering, and measure using execution plans and realistic workloads to ensure performance improves without altering business results.
