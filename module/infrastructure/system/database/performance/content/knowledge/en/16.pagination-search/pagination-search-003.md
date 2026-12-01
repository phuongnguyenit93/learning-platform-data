# Composite Sort Keys, Duplicate Values, and Deterministic Ordering

Pagination usually starts with a query that includes an `ORDER BY` clause and a limit on the number of rows returned. However, if the sort column contains many duplicate values, the order among rows with the same value is not fully determined. In that case, two executions of the same query may return rows at a page boundary in different sequences. Users may see a record appear on two pages or get skipped when moving between pages.

For stable pagination, a query requires a **total order**: every row in the result set must have a uniquely determined position. The standard approach is using a composite sort key, where business columns define the primary ordering and a unique key acts as the final *tie-breaker*. This design also underpins keyset pagination—also known as seek pagination—which fetches the next page by key position rather than skipping a large number of rows.

In the **DATABASE_PERFORMANCE** module, it is important to understand how duplicate values affect pagination, how to construct a deterministic order, how to write continuation predicates for composite keys, and how to align ordering with indexes. You must also account for `NULL`s, collations, ascending/descending directions, one-to-many joins, and data changes between page requests. Deterministic ordering solves sort determinism; full-dataset consistency still depends on transactions and snapshots.

## 1. Why Single-Column ORDER BY May Not Guarantee Deterministic Order

Suppose an orders page is sorted by newest creation time:

```sql
SELECT order_id, customer_id, created_at
FROM orders
ORDER BY created_at DESC
FETCH FIRST 20 ROWS ONLY;
```

If multiple orders share the same `created_at`, the statement only defines the order between timestamp groups. It does not define which order comes first within the same group. The database engine may return tied rows in different sequences depending on the execution plan, index scan direction, parallelism, data modifications, or engine version.

This becomes visible at page boundaries. Suppose row 20 and row 21 share the same timestamp. If the internal order of the tied group changes between two executions, a row can shift from the first page to the next page or vice versa. When an application uses `OFFSET` to fetch the next page, the result can duplicate or miss rows.

### Example with Duplicate Values

| order_id | created_at | Position when sorted only by created_at |
|---:|---|---|
| 105 | 2026-11-19 10:00:00 | Same group |
| 108 | 2026-11-19 10:00:00 | Same group |
| 111 | 2026-11-19 10:00:00 | Same group |
| 117 | 2026-11-19 09:59:00 | Next group |

If the page boundary falls among the first three rows, `created_at DESC` alone is insufficient to determine which row belongs on the earlier page. Add `order_id` as a tie-breaker key:

```sql
SELECT order_id, customer_id, created_at
FROM orders
ORDER BY created_at DESC, order_id DESC
FETCH FIRST 20 ROWS ONLY;
```

Assuming `order_id` is unique, each row has a unique position defined by the `(created_at, order_id)` pair. When timestamps match, `order_id DESC` determines the order within the group.

## 2. Total Order and Composite Sort Keys

A total order must establish a before/after relationship for every distinct pair of rows. In SQL, you can establish this order using multiple expressions in `ORDER BY`:

```sql
ORDER BY business_priority DESC,
         created_at DESC,
         order_id DESC
```

Columns are evaluated from left to right:

1. Compare `business_priority`; higher priority values come first.
2. If two rows are equal on the first column, compare `created_at`.
3. If both leading columns are equal, compare `order_id`.

If `order_id` is unique across the entire result set, the composite order is unique. If the final key is only unique within a tenant or a parent table, you must include the missing scope columns so the full tuple is genuinely unique.

### Choosing a Tie-Breaker

A good tie-breaker is typically:

- The primary key of the paginated row.
- A unique, stable key that does not change over the record's lifecycle.
- A combination of columns forming a unique key if no single column suffices.

Do not use a non-unique column as the final criterion and assume the ordering is deterministic. For example, `created_at, status` can still tie on both columns. If multiple rows match across the entire sort key, the order is still not total.

If a query produces one result row per parent-child combination, the parent table's primary key can repeat. In that case, include the child key—such as `(order_id, order_item_id)`—so every result row has a unique position. If the goal is to paginate by orders, paginate the list of orders first and then fetch the line items for those orders.

### Never Rely on Physical Order as a Tie-Breaker

Do not rely on on-disk storage order, page position, index scan return order, or implicit order when `ORDER BY` is omitted. These details can change after updates, vacuuming, index rebuilds, parallel execution, or plan changes. Only the expressions in `ORDER BY` constitute the ordering contract of a query.

## 3. Composite Keys Operate in Lexicographic Order

A composite sort key is compared in *lexicographic order*. Given the ordering:

```sql
ORDER BY created_at DESC, order_id DESC
```

Row A comes before Row B if:

- `A.created_at` is newer than `B.created_at`; or
- the timestamps are equal and `A.order_id` is greater than `B.order_id`.

The predicate to retrieve rows after a cursor `(last_created_at, last_order_id)` must reflect this exact rule:

```sql
WHERE created_at < :last_created_at
   OR (created_at = :last_created_at
       AND order_id < :last_order_id)
ORDER BY created_at DESC, order_id DESC
```

The predicate uses `<` because both columns are sorted descending: the next row must have an earlier timestamp, or the same timestamp with a smaller ID. This is the keyset predicate for the next page after the current page's last row.

### Complete Example with Keyset Pagination

First page:

```sql
SELECT order_id, customer_id, created_at, total_amount
FROM orders
WHERE tenant_id = :tenant_id
ORDER BY created_at DESC, order_id DESC
FETCH FIRST 20 ROWS ONLY;
```

Suppose the last returned row has `created_at = '2026-11-19 10:00:00'` and `order_id = 108`. The next-page cursor stores both of these exact values.

Next page:

```sql
SELECT order_id, customer_id, created_at, total_amount
FROM orders
WHERE tenant_id = :tenant_id
  AND (
      created_at < :last_created_at
      OR (created_at = :last_created_at
          AND order_id < :last_order_id)
  )
ORDER BY created_at DESC, order_id DESC
FETCH FIRST 20 ROWS ONLY;
```

The query starts after the last key of the previous page. It does not need to count and skip the first 20 rows like `OFFSET 20`; the engine can seek to the corresponding key range and scan forward if a matching index exists.

`FETCH FIRST` is supported by many database engines, though row-limiting syntax varies by platform. SQL Server commonly uses `OFFSET ... FETCH NEXT`, PostgreSQL and MySQL commonly use `LIMIT`, and Oracle supports row-limiting syntax depending on version. The cursor predicate and `ORDER BY` are what define pagination semantics.

## 4. Mixed Sort Directions

Not all columns share the same sort direction. For example, high priority comes first (`priority DESC`), within the same priority older items come first (`created_at ASC`), followed by ascending ID:

```sql
ORDER BY priority DESC, created_at ASC, task_id ASC
```

The predicate to fetch rows after the cursor must invert or match comparisons column by column:

```sql
WHERE priority < :last_priority
   OR (priority = :last_priority
       AND created_at > :last_created_at)
   OR (priority = :last_priority
       AND created_at = :last_created_at
       AND task_id > :last_task_id)
```

Explanation:

- `priority` is descending, so smaller values come later.
- `created_at` is ascending, so larger values come later when priority is equal.
- `task_id` is ascending, so larger IDs come later when the first two columns are equal.

For multi-column keys, the continuation predicate is a chain of branches: the first column differs from the cursor in the forward direction, or the preceding columns match the cursor and the next column differs in the forward direction. You must preserve the exact order and direction of every expression in `ORDER BY`.

### Mistake of Using One Operator for All Columns

If a query sorts by `priority DESC, created_at ASC` but the cursor predicate uses `<` for both columns, rows with the same priority will be skipped or duplicated. Build the predicate from each column's sort direction, and test equality cases across one, two, and all key columns.

## 5. NULL Values in Sort Keys

`NULL` is not an ordinary value. Comparisons like `column = NULL`, `column < NULL`, or `column > NULL` do not return true; they typically evaluate to `UNKNOWN`. Therefore, a naive keyset predicate can mishandle rows with null keys.

Default `NULL` ordering also varies across database engines. Some engines place nulls first in ascending order while others place nulls last; descending order can also differ. Do not rely on defaults if pagination must behave consistently across environments.

### Simplest Approach: Use NOT NULL Sort Keys

When business rules allow, prefer `NOT NULL` sort columns and tie-breakers. For instance, both `created_at` and `order_id` are required to have values. This keeps the cursor predicate concise and easy to verify.

### Explicitly Defining NULL Placement

If a column can be null, you can include a null-grouping expression in the ordering:

```sql
ORDER BY
  CASE WHEN due_at IS NULL THEN 1 ELSE 0 END ASC,
  due_at ASC,
  task_id ASC
```

In this example, rows with non-null `due_at` come first; null rows come after. The cursor must store both the null state and the relevant key values. The continuation predicate must separate branches for null and non-null groups, because comparisons against `NULL` do not work like normal value comparisons.

A general pattern is using `null_rank` as the first column of the composite key, then comparing `due_at` only when `null_rank` indicates a non-null value. Within the null group, continue using the tie-breaker `task_id`. If the null-rank expression is used frequently, consider a generated column or expression index if supported by the engine.

### NULLS FIRST and NULLS LAST

Some database engines support `NULLS FIRST` or `NULLS LAST` in `ORDER BY`. This clarifies display ordering, but it does not automatically solve the keyset predicate. The cursor predicate must still mirror the exact same null rule. When using this syntax, check version support and index compatibility.

## 6. Strings, Collations, and Equivalence

When sorting by strings, collation determines how uppercase/lowercase, accents, Unicode characters, and linguistic ordering are compared. Under a case-insensitive collation, `Alpha` and `alpha` may be treated as equal for sorting by name. If you only use `ORDER BY name`, the order among strings considered equivalent may not be deterministic.

Add a unique key as a tie-breaker:

```sql
ORDER BY customer_name COLLATE <suitable_collation> ASC,
         customer_id ASC
```

Exact collation names and syntax depend on the database engine; the placeholder above only indicates configuration placement, not a literal runnable collation name. The keyset predicate must use the same comparison rules as `ORDER BY`. If `ORDER BY` uses an accent-insensitive collation while the predicate uses a different collation, equality checks in the cursor may not group strings the same way the sort does.

If sorting by an expression such as `LOWER(customer_name)`, the cursor must store the evaluated expression value or be able to reconstruct it identically. The continuation predicate must also use the exact same expression, collation, and null rules.

## 7. Sort Keys Should Be Stable Over Time

A total order does not guarantee that a record stays in the same position across page loads. If a sort column changes, a row can cross the cursor boundary.

For example, suppose a page is sorted by `priority DESC, task_id DESC`. A user has already paged past a cursor with `priority = 5`. Later, a task on a subsequent page is raised to priority 9; it can move ahead of the cursor and disappear from later pages. Conversely, a row from before the cursor whose priority is lowered can drop past the cursor and appear again.

For lists requiring stable browsing, prefer keys that:

- Have a clear order and a unique tie-breaker.
- Rarely change after record creation, such as `created_at` and an immutable ID.
- Retain full precision and matching data types in the cursor.
- Share identical semantics between `ORDER BY` and the continuation predicate.

If business logic strictly requires sorting by mutable fields like status, priority score, or view count, accept that pages loaded at different times will reflect updated ordering. If a consistent point-in-time snapshot is required, you must use a snapshot or a session-scoped ID list strategy.

## 8. Deterministic Ordering vs. Consistency Under Mutating Data

Two distinct concerns must be separated:

1. **Order determinism:** the same set of rows is sorted into a total order, with no unresolved ties.
2. **Dataset consistency:** whether pages fetched at different times observe the same set of rows.

Adding a tie-breaker solves the first problem. It does not prevent new records from being inserted, old records from being deleted, or sort fields from being updated between two API calls.

### How Is OFFSET Affected?

Suppose the first page fetches 20 rows in deterministic order. After the first page is returned, a new row is inserted at the top of the list. When the application calls `OFFSET 20`, the new row occupies a leading slot and pushes an older row onto the next page. The user may see the last row of the first page repeated on page two. If a row is deleted before the offset position, a row can be skipped.

### Keyset Reduces Shifts from Inserts/Deletes Before the Cursor

With keyset, the next page is anchored by the last key read rather than an absolute positional offset. A new row inserted before the cursor typically does not shift the next query's boundary; a new row falling after the cursor may appear on a later page. A row deleted before the cursor likewise does not cause the system to skip an extra position as offset does.

Still, keyset does not create an automatic snapshot. If a row's sort key changes from after the cursor to before it, or vice versa, the row can still be skipped or duplicated. If a consistent snapshot is needed, add a transaction/snapshot mechanism or materialize the result set's keys.

### Snapshots and Transactions

Some database engines offer snapshot/MVCC-based isolation, but holding the same snapshot across multiple HTTP requests requires careful design. Keeping a transaction open for a long time can retain old row versions, increase version-store pressure, hold connection resources, and block vacuum/cleanup depending on the engine.

For long reports or exports, you can generate an ID list or business snapshot at start time and paginate over it. For ordinary interactive lists, keyset over immutable keys is usually more practical; the product should clearly define whether newly arriving records are allowed to appear on subsequent pages.

## 9. OFFSET Pagination vs. Keyset Pagination

| Criterion | OFFSET/LIMIT | Keyset/seek |
|---|---|---|
| How a page is determined | Skip N rows then take the next batch | Start after the last key of the previous page |
| Deep pages | Can be costly due to traversing many skipped rows | Typically more efficient with a matching index |
| Jumping to an arbitrary page number | Easier to express | Difficult without knowing the previous page's cursor |
| Inserts/deletes before the page | Can duplicate or skip rows | Less prone to boundary shifts from changes before the cursor |
| Ordering requirements | Needs deterministic order for correct paging | Needs total order and a cursor carrying all keys |
| Continuing traversal | Uses a new offset | Uses the current page's last key values |

### When OFFSET Is Still Appropriate

OFFSET is appropriate for small tables, first or shallow pages, UIs requiring arbitrary page jumping, or rarely changing data. When using offset, always include a total `ORDER BY`. Avoid relying on implicit table order.

### When Keyset Is Appropriate

Keyset is suited to large lists, infinite scrolling, sequential next-page APIs, data with stable sort keys, and workloads where a supporting index can be built. It is especially effective when users move sequentially from the current page to the next rather than jumping directly to very distant pages.

## 10. Index Design for Composite Sort Keys

A suitable B-tree index can support leading equality filters and the subsequent sort order. For the query:

```sql
SELECT order_id, customer_id, created_at, total_amount
FROM orders
WHERE tenant_id = :tenant_id
ORDER BY created_at DESC, order_id DESC
FETCH FIRST 20 ROWS ONLY;
```

a candidate index is:

```sql
CREATE INDEX ix_orders_tenant_created_id
ON orders (tenant_id, created_at DESC, order_id DESC);
```

`tenant_id` is filtered by equality, followed by the two sort keys. The database engine can seek to the tenant's range and read in the required order. If the index contains enough query columns, some engines can reduce table lookups; however, adding many columns to cover queries enlarges the index and increases write overhead.

### Column Ordering Guidelines

- Place frequent equality filter columns first if aligned with the workload.
- Place sort columns in the exact `ORDER BY` sequence after the equality group.
- Ensure the tie-breaker is included in the index key to support the total order.
- Consider `ASC`/`DESC` directions, especially when columns have mixed directions.
- Evaluate other queries sharing the index; do not build an overly wide dedicated index for one endpoint if a better option exists.

A B-tree can be scanned backward to satisfy a fully reversed sort order. However, when columns have mixed directions, per-column index directions can matter. Exact behavior depends on the database engine and version; inspect the actual plan.

### Multi-Value Filter Predicates

If a query has `status IN ('OPEN', 'PENDING')`, an index on `(tenant_id, status, created_at, order_id)` creates separate key ranges for each status. Combining those ranges into a single global chronological order may require a merge or sort. Never assume a composite index always returns rows ordered by `created_at` across multiple status values. Inspect the plan and measure.

### Covering Indexes

If a page returns only a few columns, consider INCLUDE columns or an equivalent mechanism to reduce lookups. Sort and filter columns belong in the key portion; display-only columns may go into the covering portion depending on the platform. INCLUDE does not replace sort keys and does not alter key uniqueness.

## 11. Paginating When Queries Contain JOINs

A common mistake is paginating after joining a parent table with a one-to-many child table:

```sql
SELECT o.order_id, o.created_at, i.order_item_id, i.product_id
FROM orders AS o
JOIN order_item AS i
  ON i.order_id = o.order_id
ORDER BY o.created_at DESC, o.order_id DESC
FETCH FIRST 20 ROWS ONLY;
```

The query is paginating post-join result rows, not 20 orders. An order with many line items can occupy multiple slots and get split across two pages. If the goal is to paginate orders, fetch the page of order IDs first and then retrieve line items:

```sql
WITH page_orders AS (
    SELECT o.order_id, o.created_at
    FROM orders AS o
    WHERE o.tenant_id = :tenant_id
    ORDER BY o.created_at DESC, o.order_id DESC
    FETCH FIRST 20 ROWS ONLY
)
SELECT p.order_id, p.created_at,
       i.order_item_id, i.product_id
FROM page_orders AS p
LEFT JOIN order_item AS i
  ON i.order_id = p.order_id
ORDER BY p.created_at DESC, p.order_id DESC,
         i.order_item_id ASC;
```

The inner query selects 20 orders using a deterministic composite key. The outer query fetches details for that exact set of orders. If the final result must paginate per line item, you must add `order_item_id` to the sort key and cursor so every output row has a unique position.

If the child table is only used to filter for existence, consider `EXISTS` instead of a join to avoid multiplying parent rows. When child data is required, clearly define whether the pagination unit is the parent entity or the parent-child combination.

## 12. Keyset Pagination Cursors

A cursor identifies the last read position. With a composite key `(created_at DESC, order_id DESC)`, the cursor must store both the timestamp and the order ID. Storing only the timestamp is insufficient because multiple rows can share the same timestamp.

A logical cursor might contain:

```json
{
  "created_at": "2026-11-19T10:00:00.123456Z",
  "order_id": 108
}
```

This illustrates the structure; the API can encode the contents into an opaque string. Values must preserve the exact precision and data type of the keys in the database. If the timestamp has microsecond precision while the cursor only retains milliseconds, the continuation predicate can produce duplicates or omissions.

### A Cursor Must Faithfully Represent the Query

A cursor should be bound to:

- All sort key values, in the exact order and direction.
- A sort definition version if the API supports multiple sort modes.
- Required filters or query context to prevent applying a cursor from one dataset to another query.
- Null handling rules and collation if the keys rely on them.

Do not let clients arbitrarily modify cursor key values if doing so could alter the query scope. You can encode or sign the cursor to detect tampering; a cursor still does not replace server-side authorization and tenant checks.

### Handling First and Last Pages

The first page has no cursor, so it uses the query without a continuation predicate. Subsequent pages use the last key from the previous page. To determine whether more data exists, a common pattern is fetching `page_size + 1` rows; if an extra row exists, return `has_next = true` and emit only `page_size` rows. The next cursor is built from the last row actually returned, not the extra probe row.

For backward navigation to the previous page, construct the predicate for the reverse direction, reverse the `ORDER BY` directions in the data-fetching query, and then reverse the result list in the application layer if needed. Never simply flip `<` to `>` while forgetting to reverse `ORDER BY`.

## 13. Changing Filters and Ordering Between Pages

A cursor is only meaningful within the same query definition. If the first page filters `status = 'OPEN'` and the next page changes to `status = 'PENDING'`, the old cursor no longer represents a position in the same dataset. Likewise, changing `ORDER BY` or collation between calls can invalidate the continuation predicate.

The API should keep filters and ordering consistent throughout a traversal session. If the client changes search terms, sort order, or tenant, start a fresh pagination flow and discard the old cursor. The server can store a query session ID or sign filter/sort metadata inside the cursor to detect misuse.

If new data is inserted after the first page is returned, the product must decide whether new rows are allowed to appear on subsequent pages. With keyset on descending `created_at`, rows newer than the cursor typically sit ahead of the read position and do not appear in the remainder; rows with timestamps older than the cursor may appear. If a start-time snapshot is required, add a high-water mark boundary or an explicitly managed data snapshot.

## 14. Pagination Syntax Differences Across Database Engines

Keyset predicates are logically portable, while row-limiting syntax differs:

| Database Engine | Common Syntax | Page Limit Example |
|---|---|---|
| PostgreSQL | `LIMIT` / `FETCH FIRST` | `LIMIT 20` |
| MySQL | `LIMIT` | `LIMIT 20` |
| SQL Server | `OFFSET ... FETCH NEXT` or `TOP` in some cases | `OFFSET 0 ROWS FETCH NEXT 20 ROWS ONLY` |
| Oracle Database | `FETCH FIRST ... ROWS ONLY` or version-dependent row limiting | `FETCH FIRST 20 ROWS ONLY` |

PostgreSQL/MySQL keyset example:

```sql
SELECT order_id, created_at
FROM orders
WHERE tenant_id = ?
  AND (
      created_at < ?
      OR (created_at = ? AND order_id < ?)
  )
ORDER BY created_at DESC, order_id DESC
LIMIT 20;
```

SQL Server example using the same predicate:

```sql
SELECT order_id, created_at
FROM dbo.Orders
WHERE tenant_id = @tenant_id
  AND (
      created_at < @last_created_at
      OR (created_at = @last_created_at
          AND order_id < @last_order_id)
  )
ORDER BY created_at DESC, order_id DESC
OFFSET 0 ROWS FETCH NEXT 20 ROWS ONLY;
```

`OFFSET 0` in the SQL Server example is solely part of the row-limiting syntax; the keyset predicate still determines the starting position. Use parameter types compatible with the columns to avoid implicit conversions that degrade index usage.

## 15. Measuring Performance and Verifying Deterministic Order

Before making changes, gather a baseline for both the first page and deep pages. For OFFSET, measure cost as the offset grows from small to large. For keyset, measure the first page as well as cursors positioned near the start, middle, and end of the data.

Metrics to inspect:

- Actual execution plan and index access paths.
- Estimated rows versus actual rows.
- Rows read or skipped to return one page.
- Logical reads, physical reads, CPU, and elapsed time.
- p95/p99 latency under concurrent pagination requests.
- Throughput and index maintenance overhead in write workloads.
- Sorts, memory grants, and spills if the engine must sort outside index order.

### Testing Pagination Correctness

Do not measure speed alone. Build a test dataset containing:

1. Many rows sharing the same value in the primary sort column.
2. Many rows matching across multiple leading columns of the composite key.
3. `NULL` values if permitted by the schema.
4. Strings differing in case, accents, and Unicode when sorting text.
5. Rows sharing the same parent key but different child keys when joins are present.
6. Timestamp values at the maximum precision stored by the system.

Iterate continuously across all pages and verify that no result key is duplicated or missing within a static snapshot. Then test inserting, deleting, and updating rows between calls to observe the exact behavior chosen by the product. If a snapshot is required, test the snapshot/high-water mark mechanism separately.

### Before-and-After Comparison

| Metric | Deep-Page OFFSET | Keyset with Matching Index |
|---|---|---|
| Skipped rows | Can grow with page count | No need to skip preceding pages |
| Access path | May scan many keys before returning results | Can seek/range scan from cursor |
| Deep-page latency | Typically grows as offset increases | Typically more stable given aligned distribution and index |
| Correctness under ties | Requires total order | Requires total order and cursor with all keys |
| Impact of mutating data | Inserts/deletes before offset easily shift positions | Less affected by changes before cursor; still sensitive to sort-key updates |

These are general trends, not guarantees for every workload. If filter predicates are very broad, indexes are misaligned, or pages return large payloads, keyset can still be expensive. Measure on realistic data and actual plans.

## 16. Common Mistakes

1. **ORDER BY on a non-unique column only:** tied rows have no deterministic order.
2. **Using a tie-breaker that can still duplicate:** the final key must make the entire sort tuple unique across the result set.
3. **Cursor storing only the first column:** cannot disambiguate positions among rows sharing the first column's value.
4. **Using the same operator for all columns:** breaks the keyset predicate when ASC/DESC directions are mixed.
5. **Ignoring NULLs:** standard comparisons with null yield UNKNOWN and default null ordering varies across engines.
6. **Inconsistent collations:** ORDER BY and the cursor predicate may group string values differently.
7. **Truncating timestamp precision in the cursor:** loss of precision can cause duplicate or skipped rows.
8. **Using mutable sort keys:** records can move across the cursor between two page requests.
9. **Paginating after a one-to-many join:** a single parent entity can take multiple slots or split across pages.
10. **Treating keyset as a snapshot:** keyset does not automatically freeze data across requests.
11. **Adding an index without measuring:** the optimizer may ignore it or write overhead may increase.
12. **Reusing a cursor with different filters/sorts:** the cursor position no longer matches the new result set.

## 17. Pre-Deployment Checklist

- [ ] Defined the pagination unit: table row, parent entity, or post-join combination.
- [ ] Created a total `ORDER BY` with a unique tie-breaker.
- [ ] Verified uniqueness of the key tuple across the entire result set.
- [ ] Specified ASC/DESC direction per column and wrote the matching cursor predicate.
- [ ] Defined `NULL` ordering and used identical rules in the cursor.
- [ ] Aligned collation, expressions, and data types between ORDER BY and predicate.
- [ ] Cursor preserves all key values and full precision.
- [ ] Filters and ordering remain consistent across pages within a traversal.
- [ ] Selected an index aligned with equality filters and composite sort keys.
- [ ] Tested duplicate values, nulls, Unicode, timestamps, and one-to-many joins.
- [ ] Measured deep pages, actual plans, logical reads, CPU, and p95/p99.
- [ ] Defined snapshot requirements when data changes between requests.

Composite sort keys resolve cases where multiple rows share the same value in the primary sort column by adding tie-breakers until every row has a unique position. The tie-breaker must be genuinely unique across the result set, and a keyset cursor must store every key component matching its sort direction. Explicitly handle `NULL`s, collations, data type precision, and one-to-many joins, then design indexes matching both filters and sort order. Total ordering makes sorting deterministic, while preserving an unchanged dataset across pages requires a separate snapshot strategy if business rules demand it.
