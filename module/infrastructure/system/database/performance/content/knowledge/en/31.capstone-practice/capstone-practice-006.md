# Comparing OFFSET vs. Keyset Pagination on Growing Data

## Learning Objectives

After this lesson, you will be able to:

- Explain how `OFFSET` and keyset pagination determine the starting position of a page.
- Analyze why `OFFSET` cost typically grows as users navigate deeper into large datasets.
- Design a stable sort order with a unique tie-breaker to prevent duplicate or skipped rows.
- Write keyset queries for ascending, descending, and composite sort keys.
- Design a composite index matching pagination filters and ordering.
- Evaluate the impact of concurrent INSERT, DELETE, and UPDATE operations on cross-page consistency.
- Choose the right strategy for APIs, numbered-page UIs, continuous feeds, and fast-growing data.
- Benchmark both approaches using execution plans, logical reads, latency, and concurrent load.

## 1. Context: Growing Data Makes Deep Pages Increasingly Expensive

Suppose a system stores tens of millions of orders and ingests more every day. An API needs to display a list ordered by newest creation time, 50 orders per page. On the first page, both `OFFSET` and keyset pagination typically return results quickly. When a user navigates to page 10,000, the two approaches begin to incur vastly different costs.

OFFSET asks the database to skip a given number of rows preceding the target slice before returning a page. With a page size of 50 and an offset of 499,950, the engine generally still has to walk through a large number of entries before returning the final 50 rows. Keyset pagination uses the key values of the last row on the previous page as a bookmark, then seeks subsequent rows in index order.

In the DATABASE_PERFORMANCE module, this is an access path problem: how predicates are written, sort order, composite indexes, cardinality, and time-growing data determine how much work the database must do. Pagination also affects bytes transferred, connection hold times, and Java-side latency.

## 2. How Does OFFSET Pagination Work?

OFFSET pagination selects a slice by specifying the number of rows to skip and the number of rows to return. Common syntax:

```sql
SELECT order_id, created_at, status, total_amount
FROM orders
WHERE tenant_id = :tenant_id
ORDER BY created_at DESC, order_id DESC
LIMIT 50 OFFSET 100;
```

This query asks to skip 100 rows in the specified order, then return the next 50 rows. In PostgreSQL and MySQL, `LIMIT ... OFFSET ...` is common syntax. SQL Server uses `ORDER BY ... OFFSET ... ROWS FETCH NEXT ... ROWS ONLY`.

```sql
-- SQL Server
SELECT order_id, created_at, status, total_amount
FROM dbo.orders
WHERE tenant_id = @tenant_id
ORDER BY created_at DESC, order_id DESC
OFFSET 100 ROWS FETCH NEXT 50 ROWS ONLY;
```

OFFSET is convenient for numbered-page UIs: users click pages 1, 2, 3, or jump straight to page 500. It is also straightforward when total page counts are needed and results change infrequently.

### Why is deep OFFSET expensive?

The database still has to establish order and step past the skipped rows. If a query requests 50 rows at offset 500,000, the number of entries traversed can be roughly 500,050, even though only 50 rows are sent to the application. Depending on execution plan, indexes, filters, and engine, exact cost varies; however, skipping rows is usually not free.

On continuously growing data, deep pages tend to slow down with depth. If filters lack an appropriate index, the engine may even scan and sort huge amounts of data before applying OFFSET.

Do not describe every OFFSET as strictly O(n) via an absolute formula, as optimizers and access paths vary. Nevertheless, when scanning sequentially through an index, traversed entries typically scale with offset; that is the practical reason deep pagination degrades.

## 3. ORDER BY Must Define a Unique Order

Pagination requires a stable order. A query sorting only by `created_at` may leave ordering indeterminate among rows sharing the same timestamp.

Example:

```sql
ORDER BY created_at DESC
```

If 20 orders share the same `created_at`, the database may return them in different orders across runs, especially when plans or data shift. Combined with OFFSET, a row can appear on two pages or disappear from every page.

Add a unique tie-breaker, typically the primary key:

```sql
ORDER BY created_at DESC, order_id DESC
```

Here `order_id` breaks ties among rows with the same timestamp. Provided `order_id` is unique, the pair `(created_at, order_id)` defines a total order.

Rules:

- Every paginated query must have an explicit `ORDER BY`.
- The sort order should end with a unique column or column combination.
- All pages must use identical sort expressions, collations, and NULL rules.
- The cursor must contain all values needed to resume after the last row.

## 4. Data Changing Between Page Fetches

OFFSET can drift when data changes between fetching the previous page and the next page.

Initial descending list example:

```text
Page 1: 100, 99, 98, 97, 96
Page 2:  95, 94, 93, 92, 91
```

The user viewed Page 1. Before they fetch Page 2, a new row with key 101 is inserted at the top of the list:

```text
New list: 101, 100, 99, 98, 97, 96, 95, ...
```

Querying Page 2 with `OFFSET 5` now returns 96, 95, 94, 93, 92. Row 96 is duplicated from Page 1. If a row is deleted before the offset boundary, a row can be skipped.

Even with a unique `ORDER BY`, OFFSET relies on positional counting at each request's point in time. Stable ordering does not freeze row positions when the underlying set mutates.

## 5. What Is Keyset Pagination?

Keyset pagination—also called seek pagination or cursor pagination—uses the key values of the last row on the current page as the condition to fetch the next page. Instead of asking the database to skip N rows, the application says: "fetch rows strictly after this marker in the chosen order."

Suppose the current page ends at:

```text
created_at = 2026-11-19 10:30:00
order_id  = 850120
```

With descending order `(created_at DESC, order_id DESC)`, the next page contains rows whose key pair is smaller than the cursor pair:

```sql
SELECT order_id, created_at, status, total_amount
FROM orders
WHERE tenant_id = :tenant_id
  AND (
       created_at < :last_created_at
       OR (created_at = :last_created_at AND order_id < :last_order_id)
  )
ORDER BY created_at DESC, order_id DESC
LIMIT 50;
```

This predicate expresses lexicographical ordering of the key pair in descending direction. The database can use an index to seek directly near the cursor and read the subsequent matching entries.

### The first page needs no cursor

The first page uses the same filters and `ORDER BY` without the cursor predicate:

```sql
SELECT order_id, created_at, status, total_amount
FROM orders
WHERE tenant_id = :tenant_id
ORDER BY created_at DESC, order_id DESC
LIMIT 50;
```

The application takes the `(created_at, order_id)` pair of the last row to build the cursor for the next request. Fetch one extra row beyond the page size to know whether a next page exists; e.g., request 51 rows, return 50, and use the 51st row to set `hasNext`.

## 6. Predicates for Ascending and Descending Orders

With a single unique key `id`:

```sql
-- Ascending: next page has id greater than cursor
SELECT id, created_at, payload
FROM events
WHERE id > :last_id
ORDER BY id ASC
LIMIT 50;

-- Descending: next page has id less than cursor
SELECT id, created_at, payload
FROM events
WHERE id < :last_id
ORDER BY id DESC
LIMIT 50;
```

With composite keys, compare according to exact precedence order.

Example `(created_at DESC, order_id DESC)`:

```sql
WHERE created_at < :last_created_at
   OR (created_at = :last_created_at AND order_id < :last_order_id)
```

Example `(score ASC, item_id DESC)` with mixed sort directions:

```sql
WHERE score > :last_score
   OR (score = :last_score AND item_id < :last_item_id)
ORDER BY score ASC, item_id DESC
```

Do not apply a single `>` or `<` uniformly to all columns when sort directions differ. The predicate must reflect the exact lexicographical order of each component.

### Row-value comparisons

Some DBMSs support concise row-value comparisons. PostgreSQL example:

```sql
WHERE (created_at, order_id) < (:last_created_at, :last_order_id)
ORDER BY created_at DESC, order_id DESC
LIMIT 50;
```

For columns sharing descending order, this expression is equivalent to the `OR` condition above when columns are non-NULL. Optimization capability and row comparison syntax vary across engines; inspect the execution plan and test on your exact version.

## 7. Designing a Composite Index for Keyset Pagination

Keyset pagination achieves high efficiency when an index supports both filters and sort order. For the query:

```sql
SELECT order_id, created_at, status, total_amount
FROM orders
WHERE tenant_id = :tenant_id
  AND status = :status
  AND (
       created_at < :last_created_at
       OR (created_at = :last_created_at AND order_id < :last_order_id)
  )
ORDER BY created_at DESC, order_id DESC
LIMIT 50;
```

A candidate index to evaluate could be:

```sql
CREATE INDEX idx_orders_tenant_status_created_id
ON orders (tenant_id, status, created_at DESC, order_id DESC);
```

Column order typically places equality predicates first, followed by sort/seek columns. This is a starting point, not an immutable rule: selectivity, range predicates, joins, include columns, and engine specifics may shift the optimal choice.

### Why does column order matter?

- `tenant_id` scopes down to a single tenant's data.
- `status` filters a status group within that tenant.
- `created_at` determines chronological position and page order.
- `order_id` disambiguates rows with identical timestamps.

If a query does not filter `status`, an index with `status` between `tenant_id` and `created_at` may not support global chronological order within the tenant as desired. With multiple query patterns, another index or a change in query contract may be needed.

### Covering indexes and write overhead

You can consider including small output columns to reduce base-table lookups if the engine supports it. However, wider indexes consume more storage, cache, and INSERT/UPDATE/DELETE overhead.

Do not stuff large payloads into an index just to avoid a lookup. Measure bytes read, logical reads, index size, and write throughput before/after.

## 8. OFFSET Still Has Appropriate Use Cases

OFFSET is not always wrong. It fits when:

- The dataset is small or strictly bounded.
- Only early pages are needed and offsets stay low.
- The UI requires jumping to arbitrary page numbers.
- Users need total page counts or specific page positions.
- Data rarely changes while users browse.
- Queries are indexed and workloads have proven deep offsets stay within budget.

Keyset fits when:

- Users step sequentially through large feeds or lists.
- Data grows rapidly over time.
- Consistent latency on deep pages is required.
- Sort keys can serve as a cursor.
- The API accepts next/previous cursor navigation instead of arbitrary page-number jumps.

In practice, you can combine them: OFFSET for initial or shallow pages, keyset for deep scrolling; or provide separate APIs for UI screens and data exports.

## 9. Keyset Does Not Automatically Create a Consistent Snapshot

Keyset mitigates position drift caused by inserts at the top of a list, but does not automatically guarantee all pages belong to a single data snapshot.

With descending time order:

- Newly inserted rows ahead of the cursor generally do not appear on subsequent pages, because the cursor only queries keys smaller than the seen boundary.
- Rows deleted before being reached will no longer be returned.
- If an unseen row's sort key updates from below the cursor to above the cursor, it can be skipped.
- If an already-seen row's sort key updates from above the cursor to below the cursor, it can reappear.

Keyset is typically far more stable than OFFSET on append-only data with immutable sort keys, yet is not equivalent to a transactional snapshot.

### High-water mark for growing data

On append-only tables with monotonically increasing IDs, the first page can record a maximum bound `max_id`. Subsequent pages add `id <= :high_water_mark` to exclude newer records:

```sql
SELECT id, created_at, event_type
FROM events
WHERE id <= :high_water_mark
  AND id < :last_id
ORDER BY id DESC
LIMIT 100;
```

This keeps a traversal from extending indefinitely due to incoming data. However, a high-water mark is only meaningful when keys reflect insertion order in a well-understood manner. With sequences where transactions allocate IDs and commit late, or backdated inserts, `max_id` is not necessarily an exact snapshot at start time.

### Consistent snapshots

If all pages must reflect the exact same data state, an appropriate snapshot mechanism is required:

- Hold a transaction/snapshot across the read pass if the database and duration allow.
- Use temporal/versioned data or application-level snapshot IDs.
- Use an immutable event stream and high-water marks with well-defined semantics.
- Export data to a separate snapshot set and paginate over that snapshot.

Keeping a transaction open while a user reads pages interactively holds snapshots open long, increasing version retention, vacuum/purge pressure, or connection usage. Do not use long-lived transactions for interactive pagination without evaluating the cost.

## 10. Sort Keys Should Be Immutable with Clear NULL Rules

Keyset pagination is most predictable when sort keys do not change after record creation. For instance, `created_at` and primary keys are usually more stable than `status`, `priority`, or `updated_at`.

If a sort key mutates, a record can jump from behind the cursor to ahead of it or vice versa. This can cause records to be skipped or duplicated across pages.

### Nullable columns

SQL comparisons against NULL yield UNKNOWN rather than standard TRUE/FALSE. Thus, cursors over nullable columns require explicit NULL ordering rules.

Approaches:

- Use `NOT NULL` sort keys if the data model allows.
- Add a sort expression such as `CASE WHEN sort_value IS NULL THEN 1 ELSE 0 END` and include that value in the cursor.
- Use generated/computed columns or expression indexes suited to the engine.
- Write cursor predicates handling NULL and non-NULL branches separately.

For example, `priority ASC NULLS LAST, item_id ASC` requires the cursor to carry null rank, `priority`, and `item_id`. Never store only `priority` if values can be NULL.

### Collation and data types

For text-based pagination, order depends on collation, case sensitivity, and database comparison rules. Cursors must use the exact same collation and sort expressions as the initial query. If collation or column types change after a migration, old cursors may become invalid.

## 11. The Cursor Is an API Contract

A cursor typically holds the key values of the last row on the page, a format version, and potentially filter/sort context.

Example internal payload:

```json
{
  "v": 1,
  "createdAt": "2026-11-19T10:30:00Z",
  "orderId": 850120,
  "sort": "created_desc",
  "filterHash": "..."
}
```

The API can encode the payload with URL-safe Base64 for passing in query parameters. Base64 is not encryption and does not prevent users from tampering with the cursor.

### Signing and validating cursors

If a cursor influences data scope or query logic, sign the payload with HMAC or an equivalent authentication mechanism. When receiving a cursor:

1. Decode and verify the signature.
2. Check version and expiration if applicable.
3. Verify sort/filter context matches the request.
4. Validate tenant and access permissions from the authenticated identity.
5. Validate key types, ranges, and formatting.
6. Reject invalid cursors instead of silently falling back to defaults.

Never trust `tenant_id` or access rights solely because they sit inside a client-supplied cursor. Cursors do not replace authorization.

### Binding cursors to filters and sort order

A cursor created for `status=PAID` and `created_at DESC` must not be reused for `status=PENDING` or a different sort. If filters change, the cursor position no longer belongs to the same result set.

Include a hash of normalized filters, sort mode, tenant context, and schema/version inside the signed payload. You do not need to expose sensitive filter values inside the public cursor.

## 12. Keyset API Example in Java

The response DTO can contain the item list and next cursor:

```java
public record OrderRow(
    long orderId,
    Instant createdAt,
    String status,
    BigDecimal totalAmount
) {}

public record CursorPage<T>(
    List<T> items,
    String nextCursor,
    boolean hasNext
) {}
```

General processing flow:

```java
public CursorPage<OrderRow> findOrders(
        long tenantId, String cursorToken, int requestedSize) {
    int pageSize = Math.min(Math.max(requestedSize, 1), 100);

    Cursor cursor = cursorToken == null
        ? null
        : cursorCodec.verifyAndDecode(cursorToken);

    List<OrderRow> rows = repository.findNext(
        tenantId, cursor, pageSize + 1
    );

    boolean hasNext = rows.size() > pageSize;
    List<OrderRow> items = hasNext
        ? rows.subList(0, pageSize)
        : rows;

    String next = hasNext
        ? cursorCodec.encodeAndSign(items.get(items.size() - 1))
        : null;

    return new CursorPage<>(items, next, hasNext);
}
```

This is pseudocode. `cursorCodec` must verify signatures, filter context, and version. The repository must use seek predicates matching the sort direction and a query projection selecting only needed columns. Do not generate the cursor from the extra `pageSize + 1` row; the cursor must derive from the actual last row returned to the client.

## 13. Fetching the Previous Page with Keyset

Keyset naturally supports moving forward. To fetch the previous page, invert the comparison conditions and sort order, fetch a limited number of rows, and reverse the list in the application.

Suppose display order is `created_at DESC, order_id DESC`. The current page starts at `(first_created_at, first_order_id)`. Rows preceding the current page have pairs greater than the top cursor:

```sql
SELECT order_id, created_at, status
FROM orders
WHERE tenant_id = :tenant_id
  AND (
       created_at > :first_created_at
       OR (created_at = :first_created_at AND order_id > :first_order_id)
  )
ORDER BY created_at ASC, order_id ASC
LIMIT 50;
```

The query fetches the 50 nearest rows prior to the cursor in reverse order. The application reverses the result order to display in `DESC` again.

This can support a Previous button, though it does not offer arbitrary jumps to page 500. To return to previously visited pages, the client can retain start/end cursors for each page in navigation history.

## 14. Keyset with Dynamic Filters

Filters must remain consistent across pages. Example:

```sql
SELECT order_id, created_at, total_amount
FROM orders
WHERE tenant_id = :tenant_id
  AND status = :status
  AND created_at >= :from_time
  AND (
       created_at < :last_created_at
       OR (created_at = :last_created_at AND order_id < :last_order_id)
  )
ORDER BY created_at DESC, order_id DESC
LIMIT :page_size;
```

Index to evaluate:

```sql
CREATE INDEX idx_orders_tenant_status_created_id
ON orders (tenant_id, status, created_at DESC, order_id DESC);
```

If `status` has many values and filters can omit `status`, another index starting with `tenant_id` followed by `created_at` may be needed. A single index cannot optimize every combination of filters and sorts.

With dynamic filters, bind API cursors to a filter hash to prevent reusing an old cursor against a different dataset. Limit the supported sort/filter combinations to avoid index explosion.

## 15. Total Row Counts and COUNT

OFFSET pagination is often paired with `COUNT(*)` to show "page 3 of 2,000". However, counting on large tables can be an expensive query, especially with broad filters requiring index/table scans.

Keyset pagination typically only needs to know whether a next page exists. Requesting one extra row (`pageSize + 1`) determines `hasNext` without counting the whole set.

If the product strictly requires displaying a total count:

- Measure count query cost separately from page retrieval.
- Consider caching or maintaining summary counts if freshness permits.
- Consider displaying an approximate count or omitting exact totals on large feeds.
- Ensure count and page queries share identical filter semantics.

Do not run a full-table `COUNT` on every scroll just because a UI wants to display total page count. Confirm whether users truly need that number.

## 16. OFFSET and Keyset on Growing Data

On append-only data with increasing keys:

- Deep-page OFFSET must traverse many rows prior to the target slice.
- Keyset uses `id < :last_id` or `id > :last_id` to seek directly near the cursor.
- New INSERTs generally do not shift keyset cursors the way they shift offsets.
- If data is deleted or sort keys change, both methods can reflect mutated sets across requests.

Event table example:

```sql
CREATE INDEX idx_events_created_id
ON events (created_at DESC, event_id DESC);
```

Keyset:

```sql
SELECT event_id, created_at, event_type
FROM events
WHERE (created_at, event_id) < (:last_created_at, :last_event_id)
ORDER BY created_at DESC, event_id DESC
LIMIT 100;
```

For engines that do not optimize row comparisons or when portability is required, use the equivalent `OR` expression and inspect the execution plan.

### Increasing IDs do not always mean commit order

Sequences/identities can allocate IDs before transactions commit. A transaction assigned a smaller ID may commit later than one assigned a larger ID. If a traversal uses `max_id` as a high-water mark, a late-committing record with a lower ID can show up on a later page even though it did not exist when page one was read.

If strict snapshots are required, you need a commit-visibility mechanism or data snapshot rather than relying solely on sequences. For typical feeds, "read currently visible records after the cursor" semantics may suffice; document that contract clearly.

## 17. Timestamp and Precision Issues

Timestamps can have differing precisions across database, driver, and application. If a cursor serializes timestamps as truncated strings, next-page predicates may skip or duplicate rows.

For example, the database stores microseconds while the API serializes milliseconds. Two rows differing by microseconds can collapse to the same cursor value.

How to handle this:

- Preserve full data type precision when encoding/decoding cursors.
- Always append a unique secondary key such as ID.
- Use UTC and consistent timezone rules.
- Never parse and round timestamps when building cursors.
- Verify round-trip fidelity from JDBC types to cursor payloads.

With `TIMESTAMP WITH TIME ZONE` and equivalent types, understand how the engine normalizes timezones. Never embed locale-dependent timestamp strings in cursors.

## 18. Mixed Sort Directions and Complex Predicates

When sorting across multiple columns with mixed directions, predicates must model the exact ordering.

Example:

```sql
ORDER BY priority ASC, created_at DESC, task_id ASC
```

With cursor `(p, t, id)`, the next-page condition is:

```sql
WHERE priority > :p
   OR (priority = :p AND created_at < :t)
   OR (priority = :p AND created_at = :t AND task_id > :id)
```

Each component uses the comparison operator matching its sort direction. With many columns, the `OR` expression can grow long; row-value comparisons cannot always directly express mixed directions.

In some systems, sort keys can be normalized into a single expression or computed/generated column, provided the expression preserves exact ordering and indexes support it. Avoid arithmetic transformations that risk overflow or alter semantics.

## 19. Execution Plans: Confirming the Database Is Seeking

Keyset is only fast when the database has a suitable access path. A query with a cursor predicate that still scans/sorts massive data loses most of its benefit.

When reading execution plans, check:

- Is the composite index used for both filters and sorting?
- Is there a range/seek condition on the cursor key?
- Are actual rows read close to page size?
- Is there a large sort or temporary table?
- Are estimated rows wildly off?
- Is there a base-table lookup per row?
- Are residual filters forcing the engine to read more entries than needed?

PostgreSQL example:

```sql
EXPLAIN (ANALYZE, BUFFERS)
SELECT order_id, created_at, status, total_amount
FROM orders
WHERE tenant_id = 42
  AND (
       created_at < TIMESTAMPTZ '2026-11-19 10:30:00+00'
       OR (
           created_at = TIMESTAMPTZ '2026-11-19 10:30:00+00'
           AND order_id < 850120
       )
  )
ORDER BY created_at DESC, order_id DESC
LIMIT 50;
```

Inspect actual rows, loops, buffers, sorts, and scan types. `EXPLAIN ANALYZE` executes the query; use appropriate data and environments.

In MySQL, use `EXPLAIN ANALYZE` in supported versions to inspect actual rows/loops and iterator times. In SQL Server, inspect actual execution plans, logical reads, and elapsed/CPU times. Operator names differ, yet the objective is identical: verify the engine seeks via index rather than doing work proportional to page depth.

## 20. Benchmarking OFFSET and Keyset Fairly

Do not benchmark the two methods on small data and extrapolate to production scale. Use a sufficiently large table and varied page positions.

### Preparing the data

- Data at or above expected scale.
- Indexes and statistics matching the target environment.
- Representative tenant/status/key distributions.
- Duplicate timestamps to exercise tie-breakers.
- Data growing during the benchmark to simulate concurrent inserts.
- Deletes/updates if the real workload allows sort key mutations.

### Positions to measure

| Position | Sample OFFSET | Corresponding Keyset |
| --- | ---: | --- |
| First page | 0 | No cursor |
| Page 10 | 450 | Cursor from last row of page 9 |
| Page 100 | 4,950 | Cursor from last row of page 99 |
| Page 1,000 | 49,950 | Cursor from last row of page 999 |
| Page 10,000 | 499,950 | Cursor from last row of page 9,999 |

With page size 50, the sample offsets above represent roughly equivalent positions. For keyset, obtain actual cursors from prior reads or prepare matching cursors via setup queries outside the measurement window.

### Metrics to collect

- p50/p95/p99 latency per page depth.
- Goodput/throughput and request rate.
- Logical reads, rows examined, and rows returned.
- CPU time, elapsed time, and temp/sort usage.
- Bytes transferred and JDBC ResultSet consumption time.
- Connection acquisition, pool pending counts, and transaction duration.
- Lock waits, deadlocks, and replication lag under concurrent writes.
- Correctness: no duplicates or skips beyond stated semantics.

### Concurrent write tests

Run writers inserting new records while clients read consecutive pages. Compare:

- How does OFFSET duplicate or skip rows as the dataset shifts?
- Does keyset preserve continuation position when inserts happen ahead of the cursor?
- Do sort key updates move rows across the cursor?
- Do results satisfy the product's consistency contract?

Do not compare latency alone. A fast pagination strategy returning wrong data or violating consistency contracts is not a good solution.

## 21. Example Interpretation of Benchmark Results

Suppose page size is 50 with identical filters and indexes:

| Page | OFFSET p95 | Keyset p95 |
| --- | ---: | ---: |
| 1 | 12 ms | 12 ms |
| 10 | 18 ms | 13 ms |
| 100 | 65 ms | 13 ms |
| 1,000 | 410 ms | 14 ms |
| 10,000 | 2,800 ms | 15 ms |

Numbers are illustrative only. Results show OFFSET growing with depth while keyset remains nearly flat because queries start at the cursor key. Cross-check logical reads and execution plans to confirm the cause.

If keyset latency still increases on deep pages, check:

- Is the cursor predicate using the index?
- Do filters cause selectivity to drop sharply behind the cursor?
- Is there a large sort or residual filter?
- Does the index align with ordering and equality predicates?
- Is there data skew or a hot partition?
- Is there contention, cache misses, or storage pressure over time?

## 22. Spring Data and ORM Integration

Spring Data supports traditional pagination types like `Pageable`, which typically translates to OFFSET/LIMIT. Some Spring Data versions provide scrolling/keyset window APIs; capabilities and syntax depend on framework version and store module.

With JPA/Hibernate, write explicit keyset queries using predicates on cursor keys and return DTO projections. This preserves control over SQL and selected columns.

General repository method example:

```java
@Query("""
    select new com.example.api.OrderRow(
        o.id, o.createdAt, o.status, o.totalAmount
    )
    from Order o
    where o.tenantId = :tenantId
      and (
           o.createdAt < :lastCreatedAt
           or (o.createdAt = :lastCreatedAt and o.id < :lastId)
      )
    order by o.createdAt desc, o.id desc
    """)
List<OrderRow> findNextPage(
    long tenantId,
    Instant lastCreatedAt,
    long lastId,
    Pageable limit
);
```

This is illustrative JPQL; for the first page without a cursor, use a separate query omitting cursor conditions or a safely constructed predicate. `Pageable` may inject sorting/offsets depending on framework usage; do not pass a deep-offset `Pageable` into a keyset query and assume it became seek pagination. Apply appropriate limit/page size APIs and inspect generated SQL.

### Avoid loading entity graphs when only a list is needed

For listing endpoints, DTO projections avoid hydrating entire entities and associations. Queries retrieve only IDs, timestamps, statuses, and display fields.

Never serialize entities with `LAZY` associations inside a pagination loop; that can trigger N+1 queries and inflate ResultSet/JSON processing time.

## 23. API Design: Page Number or Cursor Token?

OFFSET typically maps to APIs like:

```http
GET /orders?page=12&size=50
```

Keyset typically maps to APIs like:

```http
GET /orders?limit=50&after=<cursor-token>
```

Cursor tokens should be opaque to clients. Clients only store and echo back tokens rather than editing sort key values.

The API should define:

- Default and maximum page size.
- Whether cursors expire.
- Which filters/sorts are supported.
- Behavior when a cursor is invalid or stale.
- Whether previous cursors are supported or only next.
- Whether new records appearing during traversal are included.
- Whether exact total counts are required.

Never let clients submit arbitrary column names or raw `ORDER BY` expressions. Map an allowlist of supported sort modes to fixed SQL to prevent SQL injection and uncontrolled query plans.

## 24. Cases Where Keyset Is Unsuitable or Needs Extra Design

- Users must jump to arbitrary page numbers without cursor history.
- Ordering relies on multiple continuously changing fields.
- Sort keys are non-unique with no stable tie-breaker.
- Filters/sorts use complex expressions difficult to index.
- The dataset requires a consistent snapshot without snapshot tokens/versions.
- Reports require exact totals and fixed positions over a static dataset.
- Data has many NULLs or special collations that cursors cannot cleanly model.

In these cases, consider:

- Using OFFSET for shallow pages with a strict max-offset cap.
- Creating a snapshot/report table and paginating over that fixed set.
- Using a search index suited to sorting/cursors.
- Using materialized views or read models for reports.
- Defining immutable sort keys or adding a dedicated sequence.

Do not force keyset into random-access use cases if doing so complicates the API without delivering measurable gains.

## 25. Common Implementation Mistakes

- **Non-unique `ORDER BY`.** Rows sharing sort keys can reorder across requests.
- **Cursor holding only part of the sort key.** Missing tie-breakers cause duplicates or skips.
- **Reversed comparison operators.** Next page walks backward or skips ranges.
- **Mixed sort directions using a naive predicate.** Conditions fail to reflect true ordering.
- **Truncating timestamps during serialization.** Cursors no longer match database keys.
- **Nullable sort columns without NULL handling.** SQL predicates fail to match expected rows.
- **Changing filters while reusing old cursors.** Cursor position belongs to a different result set.
- **Trusting client-supplied cursors.** Enables tampering with tenant/keys or bypassing authorization without verification.
- **Assuming keyset provides snapshots.** UPDATEs, DELETEs, or backdated inserts can still alter results.
- **Passing offset `Pageable` to keyset queries.** Frameworks may silently inject `OFFSET`.
- **No index supporting cursor predicates.** Database still scans/sorts many rows.
- **Overly wide indexes.** Faster reads come with higher write costs and storage bloat.
- **Benchmarking page 1 only.** Fails to expose deep `OFFSET` costs.
- **Comparing latency only.** Ignoring correctness, logical reads, and concurrent write behavior.

## 26. Workflow for Selecting and Implementing Pagination

1. **Describe the use case.** Determine needs for page jumping, continuous scrolling, total counts, or snapshots.
2. **Measure scale and growth.** Row counts, insert rate, common filters, and page depth.
3. **Choose a stable order.** Include a unique tie-breaker, low-churn sort keys, and clear NULL rules.
4. **Build the OFFSET baseline query.** Use identical filters, `ORDER BY`, and page size.
5. **Build the keyset predicate.** Construct direction-accurate seek conditions covering the full sort key.
6. **Design the composite index.** Equality filters first, followed by sort/cursor keys tailored to the workload.
7. **Inspect execution plans.** Verify index seek/range scan, rows read, sorts, and lookups.
8. **Define the consistency contract.** Address new inserts, deletes, sort key updates, and high-water marks.
9. **Design the cursor API.** Opaque tokens, signing, versioning, filter context, and page size caps.
10. **Benchmark shallow and deep pages.** Measure p50/p95/p99, reads, CPU, bytes, and concurrency.
11. **Test concurrent mutations.** Confirm zero unexpected duplicates/skips outside stated semantics.
12. **Deploy and monitor.** Track latency by page depth, query fingerprints, and index usage.

## 27. Pre-Release Checklist

- [ ] Use case clearly specifies whether random pages or next/previous cursors are required.
- [ ] Query has an `ORDER BY` establishing a total order.
- [ ] Sort key ends with a unique tie-breaker.
- [ ] Keyset predicate accurately reflects each column's sort direction.
- [ ] NULLs, collation, timestamp precision, and data types are handled.
- [ ] Composite index supports filters, cursor, and `ORDER BY`.
- [ ] Execution plan verified on representative-scale data.
- [ ] Cursor contains full keys and filter/sort context.
- [ ] Cursor is authenticated and does not replace authorization.
- [ ] Page size and max offset are capped.
- [ ] API defines clear semantics for concurrent inserts, deletes, and updates.
- [ ] High-water mark is not mistaken for a snapshot under late-committing/backdated data.
- [ ] Count query measured separately or omitted if unneeded.
- [ ] Benchmarks cover first, shallow, and deep pages.
- [ ] Correctness tested with duplicate sort keys and concurrent writes.
- [ ] Telemetry logs latency, rows, reads, and errors by query fingerprint.

## Conclusion

OFFSET is simple and fits small datasets, shallow pages, or UIs requiring arbitrary page-number jumps, yet its cost typically grows with skipped rows and page positions can drift as data changes. Keyset pagination uses the last row's key values as a cursor to seek directly to the next slice, generally keeping latency steady on large, continuously growing datasets. To be correct, it requires a total order with a unique tie-breaker, predicates matching all sort directions, a suitable composite index, and cursors bound to filter/sort context. Keyset does not automatically produce snapshots; UPDATEs, DELETEs, and late commits still require an explicit consistency contract. Benchmark both shallow and deep pages, inspect execution plans, logical reads, p95/p99, and correctness under concurrent writes before choosing an API pagination strategy.
