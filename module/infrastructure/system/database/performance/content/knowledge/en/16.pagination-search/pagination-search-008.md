# Evaluating Pagination with Large Datasets and Realistic Parameter Distributions

Pagination often starts simply: sort the data, skip a certain number of rows, and fetch a fixed-size page. This works well when tables are small and users only view the first few pages. When data scales to tens or hundreds of millions of rows, deep pages can become dramatically slower. Even the same SQL query can behave very differently across small vs. large tenants, rare vs. common statuses, or short vs. long date ranges.

Within the scope of **DATABASE_PERFORMANCE**, database optimization must rely on load measurement, execution plans, statistics, and data access paths. Evaluating pagination must therefore examine page-fetching strategies, sort ordering, indexes, parameter selectivity, actual rows read, and data behavior under concurrent transactions.

This lesson explains how to compare offset pagination and keyset pagination, design indexes aligned with filters and ordering, test parameter cohorts with skewed distributions, handle total counts and joins, and build repeatable benchmarks on large datasets.

## 1. Pagination as a Data Access Pattern

A pagination query typically consists of three parts:

1. **Filters:** define the subset of data a user is permitted to view, such as tenant, status, record type, or date range.
2. **Ordering:** define a deterministic row order, usually based on creation timestamp, rank score, or name.
3. **Page boundary:** select a fixed-size slice of results.

Order list example:

~~~sql
SELECT order_id, created_at, status, total_amount
FROM orders
WHERE tenant_id = :tenant_id
  AND status = :status
ORDER BY created_at DESC, order_id DESC
LIMIT :page_size OFFSET :offset;
~~~

In this example:

- `tenant_id` and `status` narrow down the set of rows to inspect.
- `created_at DESC` defines the primary ordering.
- `order_id DESC` serves as a secondary key to disambiguate rows sharing the same `created_at`.
- `page_size` caps the number of returned rows.
- `offset` specifies how many leading rows to skip.

When evaluating performance, separate the cost of filtering, sorting, and paging. A page may return 50 rows while forcing the database to read, sort, or skip millions of rows before producing the result.

### Why Is Deterministic Ordering Required?

If `ORDER BY` does not establish a unique order, multiple rows sharing the same sort value can shift positions across executions. For instance, `ORDER BY created_at DESC` cannot distinguish two orders created at the exact same timestamp.

Add a unique key as a tie-breaker:

~~~sql
ORDER BY created_at DESC, order_id DESC
~~~

Deterministic ordering makes page boundaries clear, preventing rows from swapping places simply because the database engine picked a different internal order. It is especially critical for keyset pagination.

## 2. How Does Offset Pagination Work?

Offset pagination uses `LIMIT` and `OFFSET` or the engine's equivalent syntax. The application calculates the offset from the page number:

```text
offset = (page_number - 1) * page_size
```

Example with `page_size = 50`:

| Page | OFFSET | Rows to return |
|---:|---:|---|
| 1 | 0 | 1–50 |
| 2 | 50 | 51–100 |
| 10 | 450 | 451–500 |
| 1,000 | 49,950 | 49,951–50,000 |
| 20,000 | 999,950 | 999,951–1,000,000 |

Query:

~~~sql
SELECT order_id, created_at, total_amount
FROM orders
WHERE tenant_id = :tenant_id
ORDER BY created_at DESC, order_id DESC
LIMIT 50 OFFSET 999950;
~~~

The database must establish the ordered rows and skip nearly a million rows before returning the final 50 rows. With a suitable index, it can avoid sorting the entire dataset, yet it still has to walk through most entries before the offset. Without a suitable index, the engine may also have to filter and sort a massive dataset.

### Cost Grows with Page Depth

With a fixed `page_size`, the work of offset pagination generally grows with `offset`. The first page may read only a tiny slice; deep pages must traverse many more rows to discard prior results.

This is why a query can have low latency on page 1 yet very high latency on page 10,000, even though both return 50 rows.

Actual impact also depends on:

- Whether filters are selective.
- Whether an index satisfies the sort order.
- Whether data resides in cache or must be read from storage.
- How many rows must be checked after an index scan.
- Whether a Sort or disk spill occurs.
- The execution plan and DBMS version.

Not every `OFFSET` is slow. A small offset over a moderate result set can be a simple and sensible choice.

### Advantages and Limitations

Offset pagination has several advantages:

- Users can jump directly to an arbitrary page number.
- UIs can easily display page numbers and total page counts.
- The SQL query is straightforward and widely supported across DBMSs.
- It fits small lists or first/shallow pages.

Limitations to evaluate:

- Cost can grow sharply on deep pages.
- Inserts or deletes between page loads can shift page boundaries.
- Counting total rows to display total pages can add an expensive separate query.
- A plan suited for small parameter values may perform poorly for parameters returning huge datasets.

## 3. Keyset Pagination (Seek Pagination)

Keyset pagination fetches the next page based on the key values of the last row on the current page. Rather than requesting to skip a row count, the query asks for rows coming after or before a boundary key.

Suppose the ordering is:

~~~sql
ORDER BY created_at DESC, order_id DESC
~~~

First page:

~~~sql
SELECT order_id, created_at, status, total_amount
FROM orders
WHERE tenant_id = :tenant_id
  AND status = :status
ORDER BY created_at DESC, order_id DESC
LIMIT 50;
~~~

The application saves the key pair from the last row, consisting of `last_created_at` and `last_order_id`. Next page:

~~~sql
SELECT order_id, created_at, status, total_amount
FROM orders
WHERE tenant_id = :tenant_id
  AND status = :status
  AND (
       created_at < :last_created_at
       OR (
           created_at = :last_created_at
           AND order_id < :last_order_id
       )
  )
ORDER BY created_at DESC, order_id DESC
LIMIT 50;
~~~

The continuation predicate searches for rows after the boundary in descending order. With an appropriate index, the engine can seek directly to the boundary key position and read the next `page_size` rows, instead of traversing every result from earlier pages.

Some database engines support tuple/row-constructor comparisons, such as:

~~~sql
AND (created_at, order_id) < (:last_created_at, :last_order_id)
~~~

Syntax and optimization support for tuple comparisons depend on the DBMS and version. The explicit `OR` expression above expresses the lexicographical rule directly and can be easier to verify.

### Keyset Requires a Unique Order

If you only use `created_at` as the cursor and multiple rows share the same timestamp, the next page can miss or duplicate rows. The secondary key must create a unique total order, usually the primary key:

~~~sql
ORDER BY created_at DESC, order_id DESC
~~~

The cursor must store all required sort values, not just a single column.

### Predicate for Ascending Order

If the ordering is:

~~~sql
ORDER BY created_at ASC, order_id ASC
~~~

then the next page uses a greater-than-boundary predicate:

~~~sql
AND (
     created_at > :last_created_at
     OR (
         created_at = :last_created_at
         AND order_id > :last_order_id
     )
)
ORDER BY created_at ASC, order_id ASC
LIMIT 50;
~~~

Comparison operators must match each column's sort direction. With mixed ordering—such as `created_at DESC` and `order_id ASC`—construct the matching lexicographical branches per column; you cannot apply a single operator across the entire tuple.

### Can Keyset Jump to an Arbitrary Page?

Keyset pagination fits continuing from a previous cursor. It does not natively support "go to page 10,000" without having a key boundary for that page. If business rules strictly require jumping directly to page numbers, you may need offset, boundary bookmark tables, separate pagination indexes, or an alternative search design.

## 4. Comparing Offset vs. Keyset

| Criterion | Offset pagination | Keyset pagination |
|---|---|---|
| How a page is defined | Number of leading rows to skip | Key values of the boundary row |
| First page | Generally simple | Generally simple |
| Deep pages | May have to walk through many rows before offset | Can seek from the cursor if a matching index exists |
| Jumping to a page number | Natively supported | Inconvenient without an existing cursor for the target page |
| Stability under inserts/deletes | Page boundaries shift easily | Less prone to shifting from new rows ahead of the cursor |
| Ordering requirements | Needs deterministic ORDER BY | Needs unique ORDER BY and cursor carrying all keys |
| Best suited for | Small lists, numbered pages, reports | Feeds, histories, large continuously browsed lists |
| Index requirements | Index supporting filters/order reduces scans/sorts | Needs index matching filters and cursor keys for efficient seeks |

Keyset does not make every query fast automatically. If filters are unselective, indexes are misaligned, or sort keys do not correlate with the access path, the query can still read large amounts of data.

## 5. Index Design for Pagination

A good pagination index typically must serve both filter predicates and sort order.

For the query:

~~~sql
SELECT order_id, created_at, status, total_amount
FROM orders
WHERE tenant_id = :tenant_id
  AND status = :status
ORDER BY created_at DESC, order_id DESC
LIMIT :page_size;
~~~

a candidate B-tree index can be considered:

~~~sql
CREATE INDEX idx_orders_tenant_status_created_id
ON orders (
    tenant_id,
    status,
    created_at DESC,
    order_id DESC
);
~~~

`tenant_id` and `status` are filtered by equality; `created_at` and `order_id` define page ordering. This index can serve both the first page and keyset continuation if the plan and DBMS exploit the ordering.

### Equality Filters and Sort Keys

A generally useful guideline places columns fixed by equality predicates ahead of sort columns. Once `tenant_id` and `status` are fixed, the trailing index columns supply `created_at, order_id` order within that scope.

However, do not apply this mechanically. Evaluate:

- Which columns have range predicates?
- Are there many distinct filter combinations?
- Do columns exhibit skewed distributions?
- Does the index serve other queries?
- Must mixed sort directions be supported?
- How does a wider index affect writes and cache usage?

### Range Filters and Ordering

Suppose a query filters by tenant, status, and a time range:

~~~sql
WHERE tenant_id = :tenant_id
  AND status = :status
  AND created_at >= :from_time
  AND created_at < :to_time
ORDER BY created_at DESC, order_id DESC
~~~

An index `(tenant_id, status, created_at DESC, order_id DESC)` can satisfy both the time range within tenant/status and the desired order. If a range filter sits on a different column ahead of the sort key, it can reduce the index's ability to provide global ordering along the sort key. Inspect the plan to verify whether a Sort occurs.

### Covering Indexes

If a query returns only a few columns, consider storing the extra read columns inside the index. PostgreSQL supports `INCLUDE`:

~~~sql
CREATE INDEX idx_orders_page_cover
ON orders (
    tenant_id,
    status,
    created_at DESC,
    order_id DESC
)
INCLUDE (total_amount);
~~~

`INCLUDE` columns are stored to enable index-only scans when visibility rules allow; they do not participate in key ordering. Other DBMSs have their own mechanisms for covering indexes.

Do not stuff every table column into an index. Overly wide indexes inflate storage, reduce page density, consume cache space, and make `INSERT/UPDATE/DELETE` more expensive.

### Avoid Redundant Indexes

Before adding an index, inspect existing indexes and their leading prefixes. An existing composite index may already serve queries on its leading columns. Conversely, an index with a different column order does not automatically replace an existing one. Evaluate based on workload and plans, not merely column names.

## 6. Realistic Parameter Distributions Change Pagination Cost

The same SQL statement can match vastly different row counts depending on parameters. On large datasets, test parameter cohorts rather than a single representative value.

### Small Tenants vs. Large Tenants

Suppose the `orders` table holds 100 million rows:

- Tenant A has 500 orders.
- Tenant B has 20 million orders.
- Thousands of small tenants share the remaining rows.

Querying Tenant A may read just a few pages. Querying Tenant B may span millions of rows unless further filtered. The exact same index and SQL can have dramatically different costs.

For offset pagination, large tenants cause deep pages to skip far more rows. For keyset, seeking from a cursor avoids repeated traversal, yet each page still reads data matching the filters.

### Rare Statuses vs. Common Statuses

For instance, `status = 'CANCELLED'` may represent 1% of rows while `status = 'PAID'` represents 80%. Querying `CANCELLED` is highly selective, whereas `PAID` may traverse most of a tenant's dataset.

An index access path ideal for a rare status may not be the cheapest option for a common status. The optimizer might pick an index scan for one cohort and a different scan for the other.

### Short Time Ranges vs. Long Time Ranges

A one-hour window may return a few hundred rows; a one-year window may return millions. A time-ordered keyset query can perform well when the cursor sits in a favorable slice, yet broad time filters can still lead to substantial reads.

### NULL, Empty, and Optional Parameters

Applications often expose optional filters, such as `status` being `NULL` to match all statuses. SQL written as:

~~~sql
WHERE tenant_id = :tenant_id
  AND (:status IS NULL OR status = :status)
~~~

can make cardinality estimation or optimal index selection difficult for the optimizer in some DBMSs. If "filter one status" and "no status filter" behave very differently, consider two explicit SQL shapes or engine-appropriate parameter-sensitive plan features. Change designs only after measuring plans across each parameter cohort.

### Parameter Cohorts to Test

| Parameter Cohort | Examples | What to Measure |
|---|---|---|
| Tenant | Small, medium, very large | Rows scanned, rows returned, latency |
| Status | Rare, common, empty match | Selectivity, index/scan choice |
| Time range | One hour, one day, one month, one year | Range size, buffers, sort/spill |
| Keyword | Selective prefix, common prefix, no match | Search access path, rows examined |
| Cursor | First page, shallow cursor, very deep cursor | Rows read before returning the page |
| Page size | 20, 50, 100, 500 | Throughput, memory, response size |
| Concurrency | Low, normal, peak | p95/p99, CPU, I/O, queuing |

The goal is identifying cohorts with distinct execution behavior. You do not need to log raw parameter values in telemetry; bucket or normalize them to reduce storage and avoid logging sensitive data.

## 7. Parameter-Sensitive Plans and Pagination Plans

Some database engines reuse cached execution plans for prepared SQL statements. If the first execution uses parameters with vastly different selectivity from subsequent calls, the cached plan may not fit every cohort.

Example:

- First call uses a small tenant; the optimizer chooses an index seek and nested loop.
- Subsequent call uses a large tenant; the same plan loops heavily or reads excessive data.
- Alternatively, a scan plan chosen for a large tenant is wasteful for a small tenant.

Exact behavior and mitigations depend on the DBMS, version, and statement preparation method. Some engines provide parameter sniffing controls, adaptive plans, or parameter-sensitive plan optimization; do not assume all systems behave identically.

### How to Test

1. Select representative parameter cohorts: small/large tenant, rare/common status, short/long date range.
2. Capture execution plans and runtime metrics for each cohort.
3. Compare estimated rows versus actual rows.
4. Inspect index scans, table scans, sorts, loops, and filtered-out rows.
5. Check whether one plan is reused or multiple plan variants exist.
6. Evaluate p50, p95, and p99 per cohort instead of looking only at global averages.

Never conclude from a single run with one parameter value that an index or keyset query is always fast. A change can speed up one cohort while regressing another.

## 8. Paginating Over Concurrently Mutating Data

While users flip pages, rows may be inserted, deleted, or updated between requests. This affects the contents of subsequent pages.

### Offset Can Shift

Suppose page 1 shows rows 1–50. Before the user requests page 2, 5 new rows are inserted at the top of the list. With `OFFSET 50`, the engine skips the first 50 rows of the new state. Rows already viewed on page 1 can reappear on page 2.

If rows are deleted ahead of the offset, some rows can be skipped. This happens because each request evaluates the offset against the dataset state at its own point in time.

### Keyset Reduces Shifts from New Rows Ahead of the Cursor

Keyset resumes from the keys of the last viewed row. If new rows are inserted ahead of the cursor in the sort order, the continuation predicate still starts after the old boundary, so those new rows do not push existing rows across page boundaries.

However, keyset does not automatically guarantee a frozen snapshot:

- A row whose sort key is updated can cross the cursor.
- A row deleted before the next page is fetched will no longer appear.
- A new row inserted after the cursor can appear on a later page.
- Changing filters alters the result set.

If business rules require browsing a consistent point-in-time snapshot, evaluate appropriate transaction isolation/snapshots or establish a fixed data boundary. Keeping a snapshot transaction open across multiple web requests creates resource pressure and is unsuitable for many systems.

### Sort Keys Should Be Stable

Keyset works best when cursor columns rarely or never change after creation. Keys like `created_at` and the primary key are usually more stable than mutable fields like `status` or `priority`.

If ordering relies on a frequently changing column, a row can move from behind the cursor to ahead of it or vice versa. Define the desired business behavior and consider snapshots or immutable sort keys if needed.

## 9. What Should a Cursor Store?

A cursor for keyset pagination typically contains:

- Values of all `ORDER BY` columns from the last row on the page.
- Sort direction.
- Cursor format version.
- Optionally, a filter/sort mode identifier to validate the continuation query.

Logical cursor example:

~~~json
{
  "version": 1,
  "sort": "created_at_desc_order_id_desc",
  "last_created_at": "2026-04-18T09:30:00Z",
  "last_order_id": 845120
}
~~~

This illustrates the structure. In production applications, the cursor can be encoded as an opaque string. When clients send the cursor back, validate its contents or verify a signature so users cannot tamper with boundary values or query modes. Do not embed sensitive data inside cursors without adequate protection.

Cursors must be bound to query context. If the user changes tenant, filters, or sort order, the old cursor is no longer valid. The backend must re-verify authorization and filters on every request; never rely on a cursor to grant access.

## 10. NULLs and Mixed Ordering in Keyset Pagination

Sort columns may allow `NULL`. `NULLS FIRST/LAST` behavior and `NULL` comparisons differ across DBMSs. Standard comparisons against `NULL` evaluate to `UNKNOWN`, so naive cursor expressions can drop rows.

Handling approaches:

- Prefer `NOT NULL` sort columns when the data model allows.
- Explicitly specify `NULLS FIRST` or `NULLS LAST`.
- Split the continuation predicate into branches for `NULL` and non-`NULL` values.
- Use normalization expressions like `COALESCE` only when a safe sentinel exists that cannot collide with valid values, backed by an expression index if needed.

With mixed ordering, for example:

~~~sql
ORDER BY priority DESC, created_at ASC, order_id ASC
~~~

the keyset condition must compare lexicographically using each column's individual direction:

~~~sql
WHERE priority < :last_priority
   OR (
       priority = :last_priority
       AND created_at > :last_created_at
   )
   OR (
       priority = :last_priority
       AND created_at = :last_created_at
       AND order_id > :last_order_id
   )
~~~

This expression assumes columns are non-`NULL` and directions match `ORDER BY` exactly. If `NULL`s are possible, extend the condition according to the chosen null ordering rule.

## 11. Combining Pagination with Search

Lists often include search boxes for codes, names, or text content. Search predicates strongly influence selectivity and index access paths.

### Prefix Search

The predicate:

~~~sql
WHERE customer_name LIKE 'An%'
~~~

can leverage a B-tree index under certain collations and DBMSs if the expression aligns. Index usability depends on collation, data type, and configuration.

### Substring Search

The predicate:

~~~sql
WHERE customer_name LIKE '%anh%'
~~~

generally cannot use a standard B-tree for a prefix range seek because of the leading wildcard. It may require a full-text index, trigram index, or dedicated search mechanism depending on the DBMS.

### Full-Text Search

When searching text content, a full-text index enables token queries and relevance scoring. When paginating by relevance score, include a unique tie-breaker:

~~~sql
ORDER BY relevance_score DESC, document_id DESC
~~~

The cursor must store both `relevance_score` and `document_id`. Relevance scores can shift when content or indexes change, so consider snapshots or cursor expiration windows.

### Search Combined with Filters and Sorting

Example finding orders by tenant, order-code prefix, and timestamp:

~~~sql
WHERE tenant_id = :tenant_id
  AND order_code LIKE :prefix
ORDER BY created_at DESC, order_id DESC
~~~

One index does not always serve both prefix search and sorting well. Inspect matched row counts, access order, and execution plans. For complex search queries, a dedicated search engine may fit better, though data synchronization and eventual consistency lag must be weighed.

## 12. Pagination When JOINs Are Present

A pagination query may join a parent table with a child table:

~~~sql
SELECT
    o.order_id,
    o.created_at,
    i.item_id,
    i.product_id
FROM orders AS o
JOIN order_items AS i
    ON i.order_id = o.order_id
WHERE o.tenant_id = :tenant_id
ORDER BY o.created_at DESC, o.order_id DESC
LIMIT 50;
~~~

Here `LIMIT 50` applies to post-JOIN rows. A single order with many `order_items` can occupy multiple slots on the page. Consequently, the query may return fewer than 50 distinct orders, and page boundaries no longer correspond to `orders`.

If the goal is paginating orders, select the page at the `orders` level first, then fetch child rows for those selected orders:

~~~sql
WITH page_orders AS (
    SELECT order_id, created_at
    FROM orders
    WHERE tenant_id = :tenant_id
    ORDER BY created_at DESC, order_id DESC
    LIMIT 50
)
SELECT
    p.order_id,
    p.created_at,
    i.item_id,
    i.product_id
FROM page_orders AS p
LEFT JOIN order_items AS i
    ON i.order_id = p.order_id
ORDER BY p.created_at DESC, p.order_id DESC, i.item_id;
~~~

This guarantees 50 orders are selected before expanding into line items. Still, the final output can exceed 50 rows because each order has multiple items. If the application needs one order object containing an item list, group rows by `order_id` in the application layer or use an appropriate aggregation.

If filter predicates depend on the child table, preserve exact semantics. You can use `EXISTS` to select orders having at least one matching item before paginating `orders`. Never push `LIMIT` across a `JOIN` mechanically, as doing so can alter results.

## 13. Total Result Counts and COUNT Cost

Numbered pagination UIs often want to show "1–50 of 2,345,678 results." To get an exact total, systems frequently run `COUNT`:

~~~sql
SELECT COUNT(*)
FROM orders
WHERE tenant_id = :tenant_id
  AND status = :status;
~~~

`COUNT` may have to inspect every matching row. An index can avoid reading wide data columns, yet the engine must still count matching entries and check visibility per engine rules. On large result sets, `COUNT` can take substantial time.

### Options

- **Exact count per request:** appropriate when datasets are small or business rules require exact figures.
- **Separate count with short-term cache:** avoids redundant work, though totals may lag behind new writes.
- **Approximate count:** fits UIs that only need rough scale.
- **Omit total count:** show only "more results available" or a Next button when another page exists.
- **Use lookahead:** fetch `page_size + 1` rows to detect whether more data exists without counting everything.

Fetch-one-extra-row example:

~~~sql
SELECT order_id, created_at, total_amount
FROM orders
WHERE tenant_id = :tenant_id
  AND status = :status
ORDER BY created_at DESC, order_id DESC
LIMIT 51;
~~~

If 51 rows return, the application displays the first 50 and sets `has_next = true`. This works well for keyset pagination and feeds that do not require an exact total.

The next cursor must come from the 50th displayed row, not the 51st row used to detect `has_next`; using the lookahead row as the boundary skips that record on the next page.

### How Consistent Must COUNT and Pages Be?

If `COUNT` and the page query run in two separate snapshots, total counts and page contents can slightly disagree under concurrent writes. If business rules require a single consistent snapshot, evaluate transaction isolation and running both statements in the same snapshot. Avoid keeping long transactions open across multiple requests just to preserve page totals if doing so strains the database.

## 14. Page Size and Operational Limits

Too small a page size increases request counts, network round trips, and repeated overhead. Too large a page size increases:

- Rows read and transferred over the network.
- Application memory to hold results.
- Serialization and rendering time.
- Risk of slow queries or timeouts.
- Impact of a single request on concurrent queries.

Choose page sizes based on UI needs and measurements. Enforce a server-side maximum; never allow clients to arbitrarily request hundreds of thousands of rows in a single paginated request.

Test multiple page sizes, such as 20, 50, 100, and 500. An index access path optimal for page size 20 may cease to be optimal when requesting 10,000 rows.

## 15. Evaluating with Execution Plans and Real Metrics

You cannot judge pagination efficiency solely from the number of rows returned. Inspect the execution plan and determine how many rows the database engine actually has to process.

### Key Metrics

| Metric | Relevance to Pagination |
|---|---|
| Estimated rows / actual rows | How many rows the optimizer expected vs. actually matched |
| Rows read / rows returned | How many rows must be read to produce one page |
| Loops | How many times an index lookup or inner operation repeats |
| Sort method and sort spill | Whether large sorting or disk spilling occurs |
| Buffers hit/read | Cache vs. storage access levels |
| Temp read/write | Whether intermediate data spills to temporary space |
| CPU time | Cost of filtering, comparisons, sorting, and processing |
| p50/p95/p99 | Typical latency and tail latency |
| Throughput | Pages or requests completed per second |
| Pool wait / lock wait | Whether requests wait on connections or locks before/during execution |

A query returning 50 rows while reading 500,000 rows likely needs optimization. The rows-read-to-rows-returned ratio reveals wasted work, though exact instrumentation varies by DBMS.

### PostgreSQL Example

Measuring offset:

~~~sql
EXPLAIN (ANALYZE, BUFFERS)
SELECT order_id, created_at, total_amount
FROM orders
WHERE tenant_id = 42
  AND status = 'PAID'
ORDER BY created_at DESC, order_id DESC
LIMIT 50 OFFSET 500000;
~~~

Measuring keyset:

~~~sql
EXPLAIN (ANALYZE, BUFFERS)
SELECT order_id, created_at, total_amount
FROM orders
WHERE tenant_id = 42
  AND status = 'PAID'
  AND (
       created_at < TIMESTAMP '2026-04-18 09:30:00'
       OR (
           created_at = TIMESTAMP '2026-04-18 09:30:00'
           AND order_id < 845120
       )
  )
ORDER BY created_at DESC, order_id DESC
LIMIT 50;
~~~

Compare:

- Scan nodes and chosen indexes.
- `Actual rows` and `Rows Removed by Filter`.
- `Buffers` hit/read.
- Whether a `Sort` occurs.
- `Execution Time`.
- Rows read before hitting `LIMIT`.

`EXPLAIN ANALYZE` actually executes the query. Run it only with safe queries in an environment capable of handling the load. Caching can heavily skew results; repeat measurements and document conditions clearly.

### Inspecting Plans Across Multiple Parameter Cohorts

Do not measure only `tenant_id = 42`. Test small tenants, large tenants, rare/common statuses, and short/long time windows. If the DBMS reuses plans, check whether plans change across parameter cohorts.

## 16. Designing Pagination Benchmarks on Large Datasets

A useful benchmark must mimic how users actually browse data. Repeatedly querying only page one fails to reflect deep-page costs or keyset cursors across different regions of the dataset.

### Preparing Representative Data

Test data should reflect:

- Table scale close to production.
- Skewed tenant distribution, including both small and very large tenants.
- Both common and rare statuses.
- Chronological data with hot recent ranges and older historical ranges.
- Row density across time windows.
- `INSERT/UPDATE/DELETE` rates occurring while users browse.
- Child-record ratios when queries include `JOIN`s.

Uniformly random data yields overly optimistic benchmarks if production has hot tenants or dominant values.

### Measurement Matrix

| Test Dimension | Cases to Measure |
|---|---|
| Strategy | Offset and keyset |
| Depth | First page, medium page, deep page |
| Tenant | Small, medium, large |
| Filter | Rare, common, empty match |
| Time range | Narrow and wide intervals |
| Page size | Small, default, large |
| Cache | Warm cache and controlled cache states |
| Concurrency | Single user, normal load, peak load |
| Mutating data | Read-only vs. concurrent inserts/deletes/updates |

### Running the Benchmark

1. Pick representative queries and parameter cohorts.
2. Record schema, indexes, statistics, DB version, and relevant configuration.
3. Warm up consistently according to a standard procedure.
4. Run multiple iterations and record p50, p95, and p99 rather than averages alone.
5. Capture rows read, buffers, I/O, sorts, and temp spills.
6. Compare offset and keyset using identical datasets, page sizes, and ordering.
7. Re-run under realistic concurrency.
8. Verify result correctness: zero unintended duplicates or missing rows relative to defined snapshot semantics.
9. Repeat after changing indexes or SQL.
10. Document side effects on writes, storage size, and neighboring queries.

Never compare a cold-cache run of approach A with a warm-cache run of approach B. Never compare a small tenant against a large tenant and attribute the difference to the pagination algorithm.

## 17. End-to-End Example: Multi-Tenant Order List

An order management application has an `orders` table with 200 million rows. Some tenants have a few thousand orders, while others have tens of millions. Users typically filter by status and view newest orders first.

Initial query:

~~~sql
SELECT order_id, created_at, status, total_amount
FROM orders
WHERE tenant_id = :tenant_id
  AND status = :status
ORDER BY created_at DESC
LIMIT 50 OFFSET :offset;
~~~

### Initial Observations

- First page is fast for small tenants.
- Deep pages are noticeably slow for large tenants.
- `status = 'PAID'` is far more common than `CANCELLED`.
- The plan uses an index scan, yet traversed rows scale with offset.
- Some parameter values yield actual rows much higher than estimated rows.

### Improvement Steps

1. Add tie-breaker `order_id` to `ORDER BY` for deterministic ordering.
2. Evaluate index `(tenant_id, status, created_at DESC, order_id DESC)`.
3. For continuous browsing flows, switch to keyset using the `created_at/order_id` pair.
4. Keep offset for UIs requiring page-number jumping over small or bounded datasets.
5. Use `page_size + 1` to determine `has_next` when an exact total is unnecessary.
6. Measure small/large tenants and rare/common statuses separately.
7. Inspect actual rows, buffers, sorts, and latency after changes.
8. Assess index impact on `INSERT/UPDATE` and other queries.

### Points to Confirm

Keyset reduces work spent skipping preceding pages when paired with a matching index. It does not shrink the total rows matching a common filter, does not replace indexes for search predicates, and does not create a fixed snapshot across requests. Those requirements must be evaluated independently.

## 18. Common Mistakes

- **Measuring only the first page:** misses offset costs that grow with depth.
- **Missing a unique tie-breaker:** rows sharing a sort key can swap positions and destabilize pages.
- **Switching to keyset without a matching index:** cursor predicates can still trigger large scans or sorts.
- **Using a single-column cursor:** skips or duplicates rows when sort values are non-unique.
- **Using keyset for arbitrary page-jump requirements:** keyset needs a cursor at the starting position.
- **Assuming keyset creates a snapshot:** mutating data and updated sort keys can still shift results.
- **Ignoring parameter distribution:** large tenants, common statuses, and wide date ranges create completely different workloads.
- **Running `COUNT(*)` on every request:** exact totals can cost more than fetching the page itself.
- **Placing `LIMIT` after a one-to-many `JOIN`:** paginates child rows rather than parent entities.
- **Using excessively large page sizes:** inflates memory, data transfer, and request duration.
- **Leaving offset unbounded:** clients can request deep pages causing heavy load.
- **Comparing benchmarks across mismatched cache states or loads:** results fail to compare approaches fairly.
- **Forcing fixed indexes or plans too early:** plans can break down as data and parameters evolve.

## 19. Checklist for Evaluating Pagination on Large Datasets

Before deploying or changing a pagination strategy, answer:

1. How many rows are in the dataset and how fast is it growing?
2. Do users need arbitrary page jumping, or primarily sequential continuation?
3. Does `ORDER BY` establish a unique order via a tie-breaker?
4. What is the largest realistic offset in production?
5. Do filters have skewed distributions across tenants, statuses, time windows, or keywords?
6. Do indexes support both filter predicates and sort order?
7. Does the keyset cursor include all sort columns with matching comparison directions?
8. Can sort columns contain `NULL` or be updated in ways that shift positions?
9. Do queries with `JOIN`s paginate at the right entity grain?
10. Is an exact `COUNT` truly necessary, or can lookahead/cached/estimated counts suffice?
11. What are p50, p95, p99, and rows read/returned across first pages, deep pages, and parameter cohorts?
12. Are there spills, sorts, heavy I/O, lock waits, or connection pool waits?
13. How do concurrent inserts/deletes/updates affect page continuity?
14. Are page size and offset capped on the server?
15. After changes, do throughput and latency improve under equal load without excessive write overhead?

## Conclusion

Offset pagination is straightforward to implement and supports jumping to page numbers, yet its cost can grow with the number of skipped rows. Keyset pagination continues from the last row's keys and can seek efficiently on deep pages when paired with a matching index and deterministic ordering. Each approach has distinct requirements and trade-offs regarding navigation, consistency, and cursor construction.

On large datasets, pagination performance also depends heavily on parameter distribution: large vs. small tenants, common vs. rare statuses, wide vs. narrow time ranges, as well as page size and concurrency. Design indexes around filters and `ORDER BY`, measure multiple parameter cohorts, read execution plans, and compare rows read, buffers, sorts, I/O, and p95/p99 latency. Keep changes only when repeatable benchmarks confirm gains and pagination correctness holds under mutating data.
