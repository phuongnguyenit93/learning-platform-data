# Keyset Pagination and Continuation Predicates

## Lesson Objectives

When an API or screen needs to display data page by page, the familiar approach is using `LIMIT` combined with `OFFSET`. This is simple, yet as you navigate to deeper pages, the database typically has to read and skip more and more rows before returning the requested page. Data inserted or deleted while the user pages through can also cause rows to repeat or be skipped.

**Keyset pagination** (also known as seek pagination) uses the key values of the last row on the current page to determine the starting position of the next page. The query continues using a comparison predicate on the sort columns, rather than counting and skipping a large number of rows.

In the **Pagination and Search** chapter of the **DATABASE_PERFORMANCE** module, this lesson guides you through designing a deterministic sort order, constructing a continuation predicate, choosing indexes, and handling data mutations between page requests. The module teaches a database performance tuning methodology grounded in load measurement, execution plans, statistics, and data access paths; therefore, you must verify keyset pagination using `EXPLAIN`, rows read, latency, and correctness when data changes.

After this lesson, you will be able to:

- Explain the performance and consistency limitations of `OFFSET`-based pagination.
- Design keyset pagination with a deterministic sort order and a unique tie-breaker key.
- Write continuation predicates for single keys, composite keys, and mixed ascending/descending sort orders.
- Choose indexes aligned with filter predicates and pagination ordering.
- Design secure, stable cursors bound to the query context.
- Handle backward pagination, concurrent data mutations, and nullable sort columns.
- Measure and compare before/after performance on representative data.

## 1. OFFSET Pagination and Its Limitations

A traditional pagination query can be written as follows:

```sql
SELECT order_id, created_at, status, total_amount
FROM orders
WHERE customer_id = 42
ORDER BY created_at DESC, order_id DESC
LIMIT 20 OFFSET 100000;
```

The query requests 20 rows after skipping the first 100,000 rows in order. `order_id` serves as a tie-breaker so pagination ordering remains deterministic when multiple orders share the same `created_at`. To locate the exact position, the database engine typically has to traverse or process a large number of rows before returning results. An index can assist with ordering and filtering, yet a large `OFFSET` still generally increases work because the skipped rows must be accounted for.

### 1.1. Cost Grows with Page Depth

Assume each page contains 20 rows:

| Page | OFFSET | Rows to skip before fetching 20 rows |
|---:|---:|---:|
| 1 | 0 | 0 |
| 10 | 180 | 180 |
| 1,000 | 19,980 | 19,980 |
| 5,000 | 99,980 | 99,980 |

This is the logical number of rows that must be skipped per the request, not the exact number of disk reads. Caching, indexes, filters, and the execution plan determine the actual physical pages read. Even so, as OFFSET grows large, processing time and resource consumption typically increase accordingly.

### 1.2. Data Mutating Between Pages

Suppose the first page returns rows sorted newest-first. Before the user requests the second page, a new row is inserted at the top of the list. When querying page two with `OFFSET 20`, the positions of existing rows have shifted; a row from the end of the first page can appear again. Conversely, if a row is deleted, a row can be skipped.

OFFSET is appropriate when:

- The dataset is small or page depth is bounded.
- Users need to jump directly to an arbitrary page number.
- Data rarely changes or the application tolerates drift when data mutates.
- You have measured and confirmed that the cost at actual page depths still meets the SLA.

For sequential browsing flows such as feeds, transaction histories, or event lists, keyset pagination is generally a better fit.

## 2. Principles of Keyset Pagination

Keyset pagination relies on the sort values of the last returned row. The next-page query only requests rows that come after those keys in the same order.

A prerequisite is that the ordering must be **deterministic and unique**. If you sort only by `created_at` and multiple rows share the same timestamp, the database lacks enough information to disambiguate the order among concurrent rows. Add a unique key, usually the primary key, as a tie-breaker.

For example, sorting orders newest-first:

```sql
ORDER BY created_at DESC, order_id DESC
```

`created_at` defines the business order; the unique `order_id` makes the order stable when multiple orders share the same timestamp.

### 2.1. The First Page

The first page does not need a continuation predicate:

```sql
SELECT order_id, created_at, status, total_amount
FROM orders
WHERE customer_id = 42
ORDER BY created_at DESC, order_id DESC
LIMIT 21;
```

This example uses a page size of 20 and fetches one extra row (21) to determine whether a next page exists. If 21 rows are returned, the application returns the first 20 rows and sets `has_next = true`. If at most 20 rows are returned, there are no further rows at the time of the query.

### 2.2. Next Page Using a Composite Key

Suppose the last row on the current page has:

- `created_at = '2026-10-15 10:30:00+00'`
- `order_id = 8500`

Because both columns are sorted descending, subsequent rows have a key pair smaller than the cursor key pair. PostgreSQL supports left-to-right row-value comparisons:

```sql
SELECT order_id, created_at, status, total_amount
FROM orders
WHERE customer_id = 42
  AND (created_at, order_id) <
      (TIMESTAMPTZ '2026-10-15 10:30:00+00', 8500)
ORDER BY created_at DESC, order_id DESC
LIMIT 21;
```

The predicate `(created_at, order_id) < (cursor_created_at, cursor_order_id)` means:

1. Fetch rows with `created_at` earlier than the cursor timestamp; or
2. If `created_at` equals the cursor timestamp, fetch rows with `order_id` smaller than the cursor.

That is the exact continuation order after the last row on the page when both keys are sorted DESC. If both columns use ASC, the continuation predicate uses `>`.

### 2.3. Building the Cursor from the Last Returned Row

The next cursor must be constructed from the last row among the **20 returned rows**, not from the 21st row used to check `has_next`. If you take keys from the 21st row, the next request will start after that row and skip a row that was never returned to the client.

Application-layer workflow:

1. Query `page_size + 1` rows.
2. If an extra row is present, set `has_next = true` and strip the extra row from the returned payload.
3. Extract the values of all sort columns from the last returned row.
4. Encode those values into a cursor for the next request.
5. If there is no extra row, no next cursor needs to be generated.

## 3. Constructing Continuation Predicates

A continuation predicate determines which rows come after the cursor in the exact `ORDER BY` sequence. The formula must accurately reflect every sort column, its ASC/DESC direction, NULL rules, and the tie-breaker key.

### 3.1. Single Sort Column

For ascending order:

```sql
ORDER BY created_at ASC
```

the next-page condition is:

```sql
WHERE created_at > :cursor_created_at
```

For descending order:

```sql
ORDER BY created_at DESC
```

the next-page condition is:

```sql
WHERE created_at < :cursor_created_at
```

However, if `created_at` is not unique, both conditions above can skip rows sharing the cursor timestamp. Therefore, in practice you usually need to add a unique key.

### 3.2. Multiple Columns with the Same Sort Direction

For the order:

```sql
ORDER BY created_at DESC, order_id DESC
```

the corresponding continuation predicate is:

```sql
(created_at, order_id) < (:cursor_created_at, :cursor_order_id)
```

For the order:

```sql
ORDER BY created_at ASC, order_id ASC
```

the continuation predicate is:

```sql
(created_at, order_id) > (:cursor_created_at, :cursor_order_id)
```

Row comparisons in PostgreSQL compare from left to right in lexicographical order. This concise syntax is especially useful when columns share the same sort direction and have clear NULL semantics.

### 3.3. Mixed Ascending/Descending Ordering

You cannot use a single simple tuple comparison with one operator when columns have different sort directions. For example:

```sql
ORDER BY score DESC, order_id ASC
```

Given cursor `(score = 95, order_id = 700)`, the subsequent rows are:

- Rows with `score` less than 95; or
- Rows with `score` equal to 95 and `order_id` greater than 700.

Corresponding predicate:

```sql
WHERE score < :cursor_score
   OR (score = :cursor_score AND order_id > :cursor_order_id)
```

This is the general lexicographical expansion: at each position, use the operator matching that column's sort direction; preceding columns must equal their cursor values.

With three columns `a ASC, b DESC, c ASC`, the continuation condition takes the form:

```sql
WHERE a > :a
   OR (a = :a AND b < :b)
   OR (a = :a AND b = :b AND c > :c)
```

When there are multiple columns, build the predicate strictly following the `ORDER BY` sequence, then test with cases where one or more columns have equal values. A single wrong comparison sign can cause duplicate or missing rows.

### 3.4. Handling Nullable Columns

Tuple comparisons can evaluate to UNKNOWN if any component is NULL. Consequently, writing `(sort_key, id) < (...)` is insufficient if `sort_key` can be NULL and the query uses `NULLS FIRST` or `NULLS LAST`.

The simplest solution is to use `NOT NULL` cursor columns. If business logic requires NULL values, you must incorporate NULL state into both the ordering and the predicate explicitly.

PostgreSQL example:

```sql
ORDER BY published_at DESC NULLS LAST, article_id DESC
```

If `cursor_published_at` is non-NULL, rows after the cursor include earlier timestamps, equal timestamps with a smaller `article_id`, and all rows where `published_at IS NULL`:

```sql
WHERE published_at < :cursor_published_at
   OR (published_at = :cursor_published_at
       AND article_id < :cursor_article_id)
   OR published_at IS NULL
```

If the cursor is already in the trailing NULL group at the end of the order, only NULL rows with a smaller ID remain:

```sql
WHERE published_at IS NULL
  AND article_id < :cursor_article_id
```

The application can choose between the two query forms based on the cursor's state. For more complex NULL orderings or multiple nullable columns, represent NULL ordering as an explicit secondary key (e.g., an `is_null` flag) or write branched predicates and test thoroughly. Never replace NULL with an arbitrary sentinel value if that value could occur in real data.

## 4. Index Design for Keyset Pagination

Keyset pagination pays off when the database can seek to the cursor position via an index and read subsequent rows in the required order. Simply replacing `OFFSET` with a `WHERE` predicate without an appropriate access path will not necessarily improve performance.

### 4.1. Composite Index Aligned with Filters and Ordering

For the query:

```sql
SELECT order_id, created_at, status, total_amount
FROM orders
WHERE customer_id = :customer_id
  AND (created_at, order_id) < (:cursor_created_at, :cursor_order_id)
ORDER BY created_at DESC, order_id DESC
LIMIT 21;
```

a PostgreSQL B-tree index can be considered:

```sql
CREATE INDEX idx_orders_customer_created_order
ON orders (customer_id, created_at DESC, order_id DESC)
INCLUDE (status, total_amount);
```

Design rationale:

- `customer_id` comes first because the query filters on a specific customer.
- `created_at` and `order_id` follow the exact pagination order.
- `INCLUDE` can allow returning some columns without fetching them from the heap when index-only scan conditions are met; this is a trade-off against write cost and storage size.

This is only a candidate to test. If the workload also filters by status, time range, or tenant, the column order may need adjustment. Do not put every output column into `INCLUDE` if doing so makes the index overly wide.

### 4.2. Equality Filters and Sort Keys

A common design guideline is to place stable equality predicates first, followed by range/sort columns matching the query pattern. However, you must consider multiple queries sharing the index and actual selectivity.

For example, if all queries restrict `tenant_id` and `status`, and then paginate chronologically:

```sql
CREATE INDEX idx_orders_tenant_status_page
ON orders (tenant_id, status, created_at DESC, order_id DESC);
```

This index can support queries filtering by `tenant_id`, `status`, and continuing by the key pair. If `status` is not always present, placing it there may reduce the index's usefulness for other queries. Design around the actual query set rather than mechanically applying a "filter columns always go first" rule.

### 4.3. ASC/DESC Direction in Indexes

A B-tree can be scanned forward or backward. When columns share the same direction, an index can support the reverse order via a backward scan. With mixed ordering, individual column directions in the index can matter. For instance, `score DESC, order_id ASC` may require an index like:

```sql
CREATE INDEX idx_orders_score_page
ON orders (score DESC, order_id ASC);
```

When equality filters precede the sort, prepend those filter columns to the index based on the workload. Verify whether the planner uses the index both to filter and to provide order, or still has to sort.

### 4.4. Verifying with EXPLAIN

In PostgreSQL:

```sql
EXPLAIN (ANALYZE, BUFFERS)
SELECT order_id, created_at, status, total_amount
FROM orders
WHERE customer_id = 42
  AND (created_at, order_id) <
      (TIMESTAMPTZ '2026-10-15 10:30:00+00', 8500)
ORDER BY created_at DESC, order_id DESC
LIMIT 21;
```

Check:

- `Index Cond`: whether the cursor predicate is used to seek within the B-tree.
- `Index Scan` or `Index Only Scan`: the chosen access path.
- `Sort`: whether an extra sort is required; if so, check the row count before sorting.
- `actual rows` and `loops`: how many rows are actually read/returned and how many times the node runs.
- `Buffers: shared hit/read`: buffer cache hits and reads.
- `Planning Time` and `Execution Time`: planning and execution cost.

A well-tuned keyset query typically starts at the cursor key position and reads a number of rows close to the page size, though that also depends on predicates, indexes, selectivity, and the plan. If another filter is highly selective or an expression prevents index usage, the engine may still have to examine many rows.

## 5. Application-Layer Cursor Design

A cursor is the continuation point of a query, typically containing the sort key values from the last row on the page. It does not have to be just the last row's ID; if the ordering spans multiple columns, the cursor must contain all values required to reconstruct the continuation predicate.

Logical payload example:

```json
{
  "v": 1,
  "sort": "created_at_desc_order_id_desc",
  "created_at": "2026-10-15T10:30:00.000000Z",
  "order_id": 8500
}
```

This payload only illustrates the structure. In a real API, the cursor is typically encoded in URL-safe Base64 or an equivalent format so clients do not have to manipulate internal fields.

### 5.1. What Should a Cursor Contain?

- **Values of all sort columns:** missing a column can make the continuation order non-deterministic.
- **Cursor version:** supports future changes to the cursor structure.
- **Order identifier:** indicates the active sort direction and NULL ordering rules.
- **Filter context:** may contain a fingerprint or version of the filters to prevent using a cursor with a different query.
- **Time or snapshot constraint if required by business logic:** such as the upper data boundary of a browsing session.

There is no need to embed the entire row payload inside the cursor. Keep only the values needed to continue the query and verify context.

### 5.2. Opaque Cursors and Tamper Resistance

Clients should treat the cursor as an opaque string and never modify its values. If the payload can be altered by clients, users could submit arbitrary keys, trigger abnormal queries, or bypass navigation-level business constraints.

One implementation option is signing the payload with HMAC or using an authenticated token mechanism. Upon receiving a cursor:

1. Decode and verify the signature.
2. Validate the version, data types, and size limits.
3. Confirm the cursor belongs to the matching endpoint, filters, and sort order.
4. Reapply authorization and tenant filters for the current user.
5. Pass cursor values as typed SQL parameters; never concatenate them directly into SQL statements.

A cursor is not an authorization mechanism. Every next-page request must still enforce authentication and authorization against current data.

### 5.3. Bounding Page Size

Cap page size on the server side—for example, a maximum of 100 rows. Never blindly trust a `limit` value sent by the client, because a huge page size can spike memory, I/O, and connection hold times. Page size should also be bound to the cursor if the API requires consistent page sizing.

## 6. Data Mutating Between Page Requests

Keyset pagination reduces position shifting caused by `OFFSET`, but it does not automatically create a consistent snapshot across multiple HTTP requests.

### 6.1. Newly Inserted Rows

With newest-first ordering (`created_at DESC, id DESC`), after the first page returns a cursor, a new row with a timestamp greater than the cursor is inserted at the top of the list. The next-page query uses a less-than-cursor predicate, so that new row does not shift existing rows behind it. This is a major advantage over OFFSET.

If a new row is inserted with a sort key smaller than the cursor (e.g., late-arriving data with an older timestamp), it may appear on a subsequent page. This behavior fits "continue reading in current order," though it may not suit business rules requiring a frozen snapshot.

### 6.2. Deleted Rows

If an unread row is deleted before its page is reached, it will not appear. Keyset cannot return a deleted row, nor does it guarantee that every page reflects a point-in-time snapshot from the first page.

### 6.3. Updated Sort Keys

If `created_at`, `score`, or another sort column changes after a row has been returned, the row can move across the cursor boundary. This can cause duplicates or omissions. For stable browsing flows, prefer immutable or near-immutable sort keys, such as a write-once `created_at` and an immutable primary key.

If business logic strictly requires a consistent snapshot across multiple pages, a dedicated strategy is needed: holding a transaction/snapshot within an appropriate scope, using a data version or snapshot timestamp boundary, or materializing a fixed result set. Keeping long transactions open across multiple web requests typically strains connection pools, vacuum, and resources; do not do this without clearly designing lifecycle bounds and limits.

### 6.4. High-Water Mark for a Browsing Session

A lighter alternative to a full snapshot is recording the highest boundary when browsing begins. For example, with newest-first ordering, store `max_created_at` or a monotonic key as an upper bound:

```sql
SELECT order_id, created_at, status
FROM orders
WHERE customer_id = :customer_id
  AND created_at <= :session_high_water_mark
  AND (created_at, order_id) < (:cursor_created_at, :cursor_order_id)
ORDER BY created_at DESC, order_id DESC
LIMIT 21;
```

The high-water mark predicate prevents rows newer than the initial boundary from appearing mid-session. It does not prevent updates/deletes to older rows, nor does it create a full MVCC snapshot. If late data can be ingested with timestamps earlier than the boundary, those rows can still appear; choose a watermark key suited to your data characteristics.

## 7. Fetching Previous Pages (Backward Pagination)

Keyset can also fetch previous pages without OFFSET. Suppose the display order is:

```sql
ORDER BY created_at DESC, order_id DESC
```

The current page's backward cursor is the first row on the page—that is, the boundary for finding newer rows. Query in reverse order to fetch the rows closest to the cursor:

```sql
SELECT order_id, created_at, status
FROM orders
WHERE customer_id = :customer_id
  AND (created_at, order_id) >
      (:first_created_at, :first_order_id)
ORDER BY created_at ASC, order_id ASC
LIMIT 21;
```

The application takes at most 20 rows, discards any extra row, and reverses the list before returning it so it matches the original DESC display order. Use the cursor of the current page's first row, not the last row.

For mixed ordering or nullable columns, both the predicate and the reversed ordering must be constructed column by column. Test across boundaries where multiple rows share the same sort key value.

## 8. Keyset Pagination Across Joins

Pagination queries often join additional tables to retrieve names or display metadata. Identify which table owns the sort keys and ensure the join does not multiply rows before the limit is applied.

Example fetching orders along with customer name:

```sql
SELECT o.order_id, o.created_at, c.customer_name
FROM orders AS o
JOIN customers AS c
  ON c.customer_id = o.customer_id
WHERE o.customer_id = :customer_id
  AND (o.created_at, o.order_id) <
      (:cursor_created_at, :cursor_order_id)
ORDER BY o.created_at DESC, o.order_id DESC
LIMIT 21;
```

If `customers.customer_id` is unique, this join does not duplicate orders. However, if you join a table with multiple rows per order (such as status history), the limit can apply to multiplied rows instead of distinct orders. In that case, determine the page of order keys first before fetching details, or use `LATERAL`/a subquery to fetch one related record according to a clear rule.

A keys-first pattern:

```sql
WITH page_orders AS (
    SELECT order_id, created_at, customer_id
    FROM orders
    WHERE customer_id = :customer_id
      AND (created_at, order_id) <
          (:cursor_created_at, :cursor_order_id)
    ORDER BY created_at DESC, order_id DESC
    LIMIT 21
)
SELECT p.order_id, p.created_at, c.customer_name
FROM page_orders AS p
JOIN customers AS c
  ON c.customer_id = p.customer_id
ORDER BY p.created_at DESC, p.order_id DESC;
```

The CTE here clearly delineates the key-page boundary. The optimizer may inline the CTE depending on the database engine and query structure; what matters is ensuring `LIMIT` applies to the unique set of orders before any join that could multiply rows. If materialization is needed, measure the cost and inspect the plan.

## 9. Measuring and Comparing OFFSET vs. Keyset

Do not conclude keyset is faster based on theory alone. Measure using data whose size, distribution, and filter conditions approximate production.

### 9.1. Test Scenarios

Choose the same page size, filters, and sort order. Compare at least:

- First page.
- Medium-depth page.
- Very deep page.
- Cases where many rows share the same sort key.
- High-selectivity and low-selectivity filter cases.
- Concurrent load similar to peak hours.

With OFFSET:

```sql
EXPLAIN (ANALYZE, BUFFERS)
SELECT order_id, created_at
FROM orders
WHERE customer_id = 42
ORDER BY created_at DESC, order_id DESC
LIMIT 21 OFFSET 100000;
```

With keyset:

```sql
EXPLAIN (ANALYZE, BUFFERS)
SELECT order_id, created_at
FROM orders
WHERE customer_id = 42
  AND (created_at, order_id) <
      (TIMESTAMPTZ '2026-10-15 10:30:00+00', 8500)
ORDER BY created_at DESC, order_id DESC
LIMIT 21;
```

Both queries must use the same logical boundary when compared. If data changes during measurement, the results are no longer equivalent; use stable test data or control sampling timing.

### 9.2. Metrics to Monitor

| Metric | What to Observe |
|---|---|
| Execution Time | Query duration at different page depths |
| Actual rows | Rows scanned and rows returned |
| Buffers hit/read | Buffer accesses and cache reads |
| Rows Removed by Filter | Rows discarded after being read; high values may indicate a suboptimal access path |
| Sort Method / Disk | Whether a sort or disk spill occurs |
| Planning Time | Planning cost, especially for dynamic SQL with many variants |
| p50/p95/p99 | Latency at workload and user-experience levels |
| Throughput and CPU/I/O | Overall impact when many clients paginate concurrently |

A healthy keyset plan typically shows an index condition on the cursor keys, avoids large sorts, and reads a row count close to the page size. If actual rows or buffers remain very high, revisit index column order, filters, selectivity, and whether joins are multiplying rows.

## 10. Common Design Pitfalls

- **Sorting by a non-unique column:** rows sharing the same sort key lack a deterministic order; add a unique tie-breaker key.
- **Cursor missing a sort column:** the continuation predicate cannot faithfully reproduce the `ORDER BY` order.
- **Wrong comparison operator:** DESC requires less-than; ASC requires greater-than, evaluated per column in mixed ordering.
- **Ignoring NULLs:** row comparisons can return UNKNOWN; NULLs must be handled according to `NULLS FIRST/LAST`.
- **Taking the cursor from the extra row:** using the `page_size + 1` row as the cursor skips an unreturned row.
- **Sorting on mutable columns:** updating sort keys can shift rows across the cursor boundary.
- **Replacing OFFSET with a predicate without an index:** the query may still scan many rows.
- **Joins multiplying rows before LIMIT:** page size then counts joined rows rather than the intended business entities.
- **Reusing a cursor across different filters:** the same cursor values with different filters or sort orders can omit or duplicate data; bind the cursor to query context.
- **Trusting the cursor as authorization:** a cursor does not replace authentication, authorization, or tenant filters.
- **Expecting a fixed snapshot:** keyset reduces shifts from inserts at the top of the list, but it does not preserve an MVCC snapshot across multiple requests.

## 11. Process for Implementing Keyset Pagination

**Step 1 — Define the navigation experience.** Do users only move forward/backward sequentially, or must they jump to arbitrary pages? Keyset is best suited to sequential cursor navigation.

**Step 2 — Choose the total ordering.** Pick a business column with clear ordering, add a unique key as a tie-breaker, and decide on NULL rules.

**Step 3 — Write the continuation predicate.** Build the condition matching each column's ASC/DESC direction. Test duplicate sort keys, boundary values, and NULLs.

**Step 4 — Design the index.** Order equality filters and sort columns to match the workload. Weigh index width and write overhead.

**Step 5 — Design the cursor.** Include all sort key values, a version, and necessary filter/sort context. Encode/sign the token and validate input.

**Step 6 — Build first-page and next-page queries.** Fetch `page_size + 1`, generate the cursor from the last returned row, and enforce server-side page size limits.

**Step 7 — Handle data mutations.** Decide whether inserts/deletes between pages are acceptable; if a fixed set is required, design an appropriate high-water mark or snapshot.

**Step 8 — Verify joins.** Ensure LIMIT applies to the paginated entity before any join that could multiply rows.

**Step 9 — Measure and validate.** Compare OFFSET vs. keyset on deep pages, inspect EXPLAIN, and measure p95/p99, buffers, I/O, and throughput. Verify zero duplicates or omissions under representative data scenarios.

## 12. Keyset Pagination Checklist

- [ ] Confirmed keyset fits sequential navigation requirements.
- [ ] Defined deterministic `ORDER BY` with a unique tie-breaker key.
- [ ] Cursor contains all sort values with exact data types.
- [ ] Continuation predicate matches each column's ASC/DESC direction.
- [ ] Nullable columns are handled according to `NULLS FIRST/LAST` rules.
- [ ] Cursor is generated from the actual last returned row, not the extra probe row.
- [ ] Page size is bounded on the server.
- [ ] Cursor signature, version, and filter/sort context are validated.
- [ ] Authorization and tenant filters are reapplied on every request.
- [ ] Indexes supporting filters and pagination order are verified with EXPLAIN.
- [ ] Joins do not multiply entities before LIMIT is applied.
- [ ] Policies for inserts, deletes, and sort-key updates between pages are defined.
- [ ] Measured first page, deep pages, and concurrent load on representative data.

## Conclusion

Keyset pagination uses the last row's keys to locate the next slice of data, avoiding OFFSET's cost of skipping tens of thousands or millions of rows. To work correctly, the query needs a deterministic order, a unique tie-breaker, and a continuation predicate that accurately mirrors each column's sort direction.

Performance depends on indexes aligned with both filters and ordering, as well as the optimizer's ability to seek directly from the cursor. Cursors must carry complete key values, be bound to filters/ordering, and be validated in the application layer. Keyset reduces the impact of top-of-list insertions but does not establish a frozen snapshot across requests; choose a clear data-mutation policy based on business needs. Finally, validate with EXPLAIN, buffer metrics, latency, and concurrent load before deploying.
