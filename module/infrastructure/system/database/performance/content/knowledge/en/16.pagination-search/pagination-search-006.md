# Combining Search Filters, Sorting, and Index Design

## Why Should Search Be Designed as a Complete Access Path?

A search screen typically combines multiple requirements: scoping data by tenant or user, filtering by status and category, searching by keyword, sorting by time or relevance, and returning only a small page. Each piece looks simple in isolation, yet together they determine how many rows must be read, how many pages must be accessed, how much data must be sorted, and what index maintenance costs are incurred.

A query returning 20 rows does not mean the database only reads 20 rows. The engine may scan hundreds of thousands of entries, discard most of the data, sort a large intermediate set, and only then take the top 20 rows. When a user moves to a deep page, OFFSET can additionally force the engine to read and skip every row from preceding pages.

Search optimization must therefore consider three components together:

- **Filters:** narrow the dataset using business predicates and keywords.
- **Sorting:** define a deterministic order suited to how users browse results.
- **Pagination:** limit returned rows and determine the continuation position.

A composite index can support multiple components within a single access path, provided the column order matches the query pattern. There is no single index optimal for every filter and sort combination. Decisions must rely on common query patterns, selectivity, data distribution, execution plans, and real read/write workloads.

This lesson covers analyzing search patterns, designing composite and covering indexes, choosing between OFFSET and keyset pagination, handling keywords and optional filters, and measuring to verify improvements.

## Modeling Search Patterns Before Creating Indexes

### Identify Mandatory and Optional Conditions

Document the conditions that regularly appear in queries:

- Always-present data-scoping predicates, such as `tenant_id`, `organization_id`, or `owner_id`.
- Common filter conditions, such as `status`, `category_id`, `type`, or `created_at`.
- Search keywords on names, codes, emails, or content.
- Date ranges, numeric bounds, or active/validity states.
- Default sort order and user-selectable sort orders.
- Page size, navigation mode, and whether arbitrary page jumping is required.

Distinguish mandatory predicates from optional ones. For example, `tenant_id` may always be applied, `status` may be omitted, `category_id` may have one or multiple values, and `keyword` may be empty. These combinations produce distinct query shapes that may require different plans or indexes.

### Define Grain and Result Set

Before optimizing, define what entity each result row represents. If a query joins a products table with an images or tags table having multiple rows per product, results can multiply before pagination. Then `LIMIT 20` may return fewer than 20 unique products or cause duplicate entries across pages.

If the screen needs one row per product, ensure the query preserves that grain before paginating. You can use `EXISTS` to check tag presence, aggregate child rows before joining, or pick one representative image deterministically. Paginating after a row-multiplying JOIN yields unpredictable results.

### Build a Representative Query Matrix

A compact matrix prevents designing indexes around a single isolated SQL query:

| Query Pattern | Filters | Order | Access Path to Consider |
|---|---|---|---|
| Default list | tenant, status | newest `created_at` | Composite index on tenant/status/timestamp |
| Category search | tenant, category, status | newest `created_at` | Index including category and chronological order |
| Exact code lookup | tenant, `product_code` | Unsorted or by code | Lookup via unique/composite key |
| Prefix name search | tenant, name prefix | ascending name | B-tree aligned with collation and prefix |
| Full-text search | tenant, content | relevance or date | Full-text/trigram index and matching sort strategy |
| Date-range filter | tenant, `created_at` range | `created_at` | Range scan on timestamp |
| Deep pages | Fixed filters | `created_at`, id | Keyset pagination where appropriate |

Build the matrix from telemetry, query fingerprints, or real traces. Do not optimize a rare filter combination if doing so significantly raises write overhead and index storage while common queries stay slow.

## How Composite Indexes Support Filtering and Sorting

### The B-Tree Leftmost Prefix Rule

With a composite B-tree index on `(A, B, C)`, many database engines can search efficiently along leftmost prefixes: `A`, `A` combined with `B`, or `A` combined with `B` and `C`. A predicate only on `C` usually cannot seek a contiguous range via the leading part of the index, though some optimizers have supplementary strategies such as skip scan.

Example:

~~~sql
CREATE INDEX ix_orders_tenant_status_created
ON orders (tenant_id, status, created_at DESC, order_id DESC);
~~~

This index can fit the query:

~~~sql
SELECT order_id, created_at, total_amount
FROM orders
WHERE tenant_id = :tenant_id
  AND status = :status
ORDER BY created_at DESC, order_id DESC
FETCH FIRST 50 ROWS ONLY;
~~~

When `tenant_id` and `status` are pinned by equality predicates, rows within the matching key range are ordered by `created_at` and `order_id`. The engine can read from the start of that index range in the desired order and stop after fetching enough rows, provided the plan and runtime conditions allow.

Row-limiting syntax differs across engines: PostgreSQL/MySQL typically use `LIMIT`, SQL Server uses `TOP` or `OFFSET/FETCH`, and `FETCH FIRST` appears in several products. The example above uses illustrative standard SQL syntax; adapt it to your engine.

### Column Order Has No Mechanical Rule

A common starting rule of thumb places equality columns before range or sort columns. Yet the final column order depends on the entire query mix:

- Always-present equality columns can lead to narrow the index slice.
- Range columns generally affect how subsequent columns can further narrow a seek range.
- `ORDER BY` columns must sit in positions and directions that avoid extra sorting.
- If an optional filter is omitted, having that column ahead of the sort columns can prevent the index from delivering the required global order.
- Selectivity helps estimate data volume, yet you should not blindly order columns purely by highest selectivity.

For instance, an index `(tenant_id, status, created_at)` works well when `status` is always specified. When `status` is omitted, a tenant's rows are grouped by `status` first and only then by `created_at`; the index cannot necessarily emit the entire tenant globally ordered by `created_at` without sorting.

If a screen has two common patterns—filtering tenant/status then sorting by date, and filtering tenant then sorting by date regardless of status—you may need two separate indexes or a different query strategy. Measure frequency and cost of both before deciding.

### Equality Predicates, Range Predicates, and ORDER BY

Suppose a query has:

~~~sql
WHERE tenant_id = :tenant
  AND status = :status
  AND created_at >= :from_time
  AND created_at < :to_time
ORDER BY created_at DESC, order_id DESC
~~~

A candidate index might be:

~~~sql
(tenant_id, status, created_at DESC, order_id DESC)
~~~

The first two columns are pinned by equality; `created_at` uses a range; `order_id` ensures deterministic order when timestamps tie. Depending on the engine, the index can satisfy both the range and the ordering. Verify the plan because support for trailing columns after a range condition and scan direction varies across DBMSs.

If `ORDER BY` uses columns absent from the index or an incompatible column order, the engine may have to sort. Sorting consumes CPU, memory, and temporary storage, especially when filters have low selectivity.

## Combining Search Keywords with Filters

### Exact Search

For normalized identifiers or emails, equality comparisons readily leverage a B-tree:

~~~sql
SELECT product_id, product_code, product_name
FROM products
WHERE tenant_id = :tenant_id
  AND product_code = :product_code;
~~~

If `product_code` is unique per tenant, a composite unique index on `(tenant_id, product_code)` both accelerates lookup and enforces data integrity. `UNIQUE` constraints must match business rules and the engine's `NULL` handling semantics.

### Prefix Search

Prefix searches look like:

~~~sql
WHERE product_name LIKE 'wireless%'
~~~

A B-tree can support prefix matching under certain conditions depending on collation, comparison semantics, operator class, and database engine. If the collation or comparison mode is incompatible, different configuration or index types may be required.

Substring or suffix searches:

~~~sql
WHERE product_name LIKE '%wireless%'
~~~

typically cannot seek efficiently in a standard B-tree because there is no fixed prefix. The engine may scan many rows or require specialized indexes such as trigram, full-text, or external search indexes.

Do not alter search semantics just to make a B-tree usable. Prefix matching and arbitrary substring matching are distinct product requirements.

### Full-Text Search and Fuzzy Search

When users search multi-word phrases, need stemming, relevance ranking, or fuzzy matching, standard B-trees are usually the wrong tool. Consider:

- Full-text indexes for tokenized word search and language-aware configuration.
- Trigram or similar indexes for substring and similarity matching where supported.
- Dedicated search engines when linguistic analysis, ranking, suggestions, or heavy search load offloading is needed.

These index types combine with filters and sorting differently. You may need to filter tenant/status after fetching candidates, or use structures that store filter metadata. Evaluate candidate counts, accuracy, latency, synchronization cost, and data consistency.

### String Normalization and Collations

If search is case-insensitive or accent-insensitive, define business rules and collations explicitly. Applying `LOWER(column)` or normalization functions in `WHERE` can prevent standard indexes from being used as expected. Use expression indexes, generated columns, or matching collations when supported.

PostgreSQL example:

~~~sql
CREATE INDEX ix_products_name_lower
ON products (lower(product_name));
~~~

Queries must use a compatible expression. Expression indexes increase write overhead and storage, so create them only when workload measurements prove a net benefit.

## Paginating with OFFSET and LIMIT

### How OFFSET Works

Offset pagination is commonly written as:

~~~sql
SELECT product_id, product_name, created_at
FROM products
WHERE tenant_id = :tenant_id
ORDER BY created_at DESC, product_id DESC
LIMIT 50 OFFSET 5000;
~~~

The engine must locate and skip roughly the first 5,000 rows in sort order before returning the next 50 rows. At large offsets, cost can grow with page depth even when an index provides the order. If the query also has to sort a large set before applying `LIMIT`, the cost climbs further.

OFFSET fits when:

- Result sets are small or page depth is shallow.
- Users need to jump to arbitrary page numbers.
- Data volume and latency remain within budget.
- UI requirements call for displaying exact total pages or record counts.

If deep pages on large tables are needed, measure latency across multiple offsets—such as page 1, page 20, page 200, and page 2,000. Never extrapolate deep-page performance from the first page.

### ORDER BY Must Be Uniquely Deterministic

Pagination requires a deterministic order. If you only `ORDER BY created_at` and multiple rows share the same timestamp, page boundaries can shift across runs. Add a unique key as a secondary criterion:

~~~sql
ORDER BY created_at DESC, product_id DESC
~~~

The secondary key establishes a total order. It does not guarantee a frozen snapshot when data is inserted, deleted, or updated between page requests; however, it eliminates ambiguity among tied sort values within the same data state.

### Issues When Data Mutates Between Pages

With OFFSET, if new rows are inserted before the offset position between two page fetches, rows can be duplicated or skipped. If rows are deleted, positions also shift.

You can use a transaction with snapshot isolation for a browsing session needing strong consistency, yet keeping transactions open for long periods strains version stores, MVCC cleanup, or locks depending on the engine. For standard paginated APIs, define an acceptable consistency level and avoid holding long transactions solely while users flip pages.

## Keyset Pagination (Seek Method)

### Concept

Keyset pagination uses the sort values of the previous page's last row as a cursor. The next page asks for rows after the cursor in the exact sort order, instead of skipping a large number of rows.

With descending order on `created_at` and `product_id`, first page:

~~~sql
SELECT product_id, product_name, created_at
FROM products
WHERE tenant_id = :tenant_id
ORDER BY created_at DESC, product_id DESC
LIMIT 50;
~~~

Suppose the last row has `created_at = :last_created_at` and `product_id = :last_product_id`. Next page:

~~~sql
SELECT product_id, product_name, created_at
FROM products
WHERE tenant_id = :tenant_id
  AND (
       created_at < :last_created_at
       OR (
           created_at = :last_created_at
           AND product_id < :last_product_id
       )
  )
ORDER BY created_at DESC, product_id DESC
LIMIT 50;
~~~

The cursor predicate matches the sort order. For ascending order, comparison operators flip. For multiple sort columns, construct the matching lexicographical predicate preserving each column's ASC/DESC direction.

Some engines support row-value comparisons like `(created_at, product_id) < (:last_created_at, :last_product_id)`, though index usage and mixed-direction support vary. The explicit `OR` form above is clearer, yet still requires inspecting the execution plan.

### Choosing Stable Cursor Keys

The cursor should include all `ORDER BY` columns required to determine a unique order. If sorting by `created_at DESC, product_id DESC`, the cursor must contain both values. Storing only `created_at` can drop or duplicate rows sharing a timestamp.

Prefer sort columns that:

- Are non-NULL or have explicit NULL rules.
- Rarely change after record creation.
- Compare consistently across requests.
- Have an index supporting both filters and ordering.
- Do not expose sensitive data when the cursor is sent over the API.

If a sort column can mutate between pages, a row can cross the cursor boundary. For strictly stable traversal, consider snapshot/version tokens or immutable sort keys.

### What Are the Limitations of Keyset?

Keyset pagination fits "Next" buttons and continuous browsing on large datasets very well. However:

- It is inconvenient for jumping directly to page 500 without a corresponding cursor.
- You must persist or pass the previous page's cursor.
- Cursors must be tamper-protected and bound to the active filters, tenant, and sort order.
- Changing filters or sort order requires resetting to a fresh cursor.
- Mutating data can still affect consistency unless paired with snapshots or appropriate rules.
- Complex cursor predicates with mixed ASC/DESC columns or NULLs require careful design.

Keyset eliminates deep-page row skipping, yet does not make every query free. If filters have very low selectivity or keywords require full-text ranking, the engine still has to find and score many candidates.

## Index Design for Filter + Sort + Pagination

### Product List Example

Suppose the `products` table has:

- `tenant_id`: data scope.
- `status`: product status.
- `category_id`: category.
- `created_at`: creation time.
- `product_id`: unique key.
- `product_name` and `price`: display fields.

A common screen filters by tenant and status, optionally category, sorted newest-first, 50 rows per page.

Candidate index when `category_id` is included:

~~~sql
CREATE INDEX ix_products_tenant_status_category_created
ON products (
    tenant_id,
    status,
    category_id,
    created_at DESC,
    product_id DESC
);
~~~

This index works well when the first three conditions are pinned by equality and the query needs chronological order within that scope. If category is optional, an index with `category_id` ahead of `created_at` cannot provide a global `created_at` order when category is omitted.

Another index for lists without a category filter could be:

~~~sql
CREATE INDEX ix_products_tenant_status_created
ON products (
    tenant_id,
    status,
    created_at DESC,
    product_id DESC
);
~~~

Each index carries its own storage and maintenance cost. Do not create both if one pattern is rare or write overhead is high. Use query stats to see which combinations consume the most time and executions.

### Covering Indexes

If a query only returns `product_id`, `created_at`, `product_name`, and `price`, consider covering those columns to reduce table lookups. Syntax depends on the database engine. PostgreSQL example:

~~~sql
CREATE INDEX ix_products_tenant_status_created_cover
ON products (tenant_id, status, created_at DESC, product_id DESC)
INCLUDE (product_name, price);
~~~

`INCLUDE` stores extra columns in the index leaf payload in PostgreSQL and SQL Server, subject to engine-specific syntax and limits. MySQL achieves covering indexes by having all needed columns inside the index; do not assume `INCLUDE` syntax is supported across all DBMSs.

Covering indexes reduce table lookups in certain scenarios, yet make indexes wider. `product_name` can be long; packing wide columns into indexes increases size, shrinks cache density, and raises `INSERT/UPDATE/DELETE` overhead. Include only necessary columns with measurable payoff.

### Indexes for Multiple Sort Options

If users can choose to sort by `created_at`, `price`, or `product_name`, one index cannot optimize all of them. Options include:

- One index for the most common default order.
- A dedicated index for sorting by price if frequency and latency justify it.
- Accepting an explicit sort step for rare sort choices.
- Limiting exposed sort options to avoid index proliferation.

Never let clients pass arbitrary column names or sort directions into SQL. Map supported options to an allowlisted set of columns in application code to prevent SQL injection and bound workload patterns.

## Optional Filters and Dynamic Queries

### The OR Pattern for Optional Parameters

A frequent pattern is:

~~~sql
WHERE tenant_id = :tenant_id
  AND (:status IS NULL OR status = :status)
  AND (:category_id IS NULL OR category_id = :category_id)
~~~

This is convenient in application code, yet `OR` predicates paired with `NULL` parameters can hinder the optimizer from estimating cardinality and selecting the best access path for every case. A plan suited for when `status` is provided may perform poorly when `status` is `NULL`.

Options:

- Write distinct query shapes for common filter combinations.
- Use parameterized dynamic SQL that emits only the conditions actually selected.
- Use stored procedures or engine-specific recompilation mechanisms when parameter sensitivity is proven.
- Keep a single generic query only if the optimizer handles it well and benchmarks confirm sufficient speed.

Dynamic SQL must use bind parameters for values. Column names and sort directions must come strictly from a fixed allowlist; never concatenate raw user input into SQL strings.

### Parameter Sniffing and Selectivity

One parameter value may match 5 rows, while another matches 500,000 rows. A plan compiled for one parameter value or average statistics may be poor for other executions. This is parameter sensitivity/parameter sniffing in several DBMSs.

When the same query fingerprint exhibits wide latency variance across parameters:

- Compare execution plans and actual row counts across parameter groups.
- Inspect histograms and data skew.
- Check Query Store or plan caches if supported by the engine.
- Consider splitting query shapes, updating statistics, or applying appropriate parameter-tuning mechanisms.
- Avoid forcing a fixed plan before understanding cardinality groups.

## Counting Total Results and Fetching the Next Page

### COUNT(*) Can Be a Separate Expensive Query

UIs often want to display "1–50 of 125,430 results." To get an exact figure, the application may run `COUNT(*)` with the same filters. The count query may have to scan many rows or index entries, even though the page query fetches only 50 rows.

Exact counts do not have to run on every load. Depending on UX, you can:

- Show only a "Next page" control.
- Fetch `page_size + 1` rows to detect whether more data exists.
- Display estimated counts or cached count results.
- Compute exact counts only on explicit user request.
- Use statistics or summary tables if slight staleness is acceptable.

If an exact count is required, measure the count query separately and verify whether indexes support the filter predicates. Never assume it is cheap simply because it returns no data columns.

### Fetching One Extra Row to Detect More Pages

A widespread pattern requests `page_size + 1` rows. If 51 rows return when `page_size` is 50, the application returns the first 50 rows and sets `has_more = true`. The 51st row is used solely to detect continuation.

With keyset pagination, the query still starts after the previous page's cursor and limits to 51 rows. This typically avoids running `COUNT(*)` over the entire result set.

## Common Performance and Correctness Pitfalls

- **Index misaligned with filters:** the query reads many rows only to discard them.
- **Index placing an optional column ahead of sort keys:** omitting that filter breaks global index ordering.
- **Non-unique ORDER BY:** pages can repeat or skip rows even when data barely changes.
- **Deep OFFSET:** the engine must traverse and discard many rows before returning the target page.
- **JOIN multiplying rows before LIMIT:** pages end up containing fewer distinct entities than expected.
- **Leading-wildcard LIKE:** standard B-trees usually cannot seek by prefix.
- **Functions on columns or implicit conversions:** prevent or degrade index usage.
- **`SELECT *`:** reads and transfers unnecessary data, making covering indexes harder.
- **Running `COUNT(*)` alongside every page query:** adds overhead even when the UI does not need exact totals.
- **Too many indexes:** increases write latency, storage, cache pressure, and maintenance.
- **Testing only small parameter values:** a plan that works for a tiny tenant can fail badly for a large tenant.
- **Cursor not bound to filters/sort:** the next page may resume from a position incompatible with the active query.

## Measurement and Verification Process

When optimizing a search screen, follow these steps:

1. **Collect workload profile.** Record query fingerprints, frequencies, selected filters, representative parameter values, page sizes, and page depths.
2. **Define SLIs.** Measure p50/p95/p99 latency, timeouts, throughput, and error rates; separate page queries from count queries.
3. **Capture baseline.** Record execution plans, estimated/actual rows, logical reads, physical/buffer reads, CPU, elapsed time, sorts, and spills.
4. **Analyze selectivity.** Identify which filters narrow data most, check for data skew, and spot parameters causing plan changes.
5. **Check ordering.** Verify whether `ORDER BY` is unique, matches an index prefix, and avoids extra sorts.
6. **Compare pagination methods.** Measure first and deep pages with OFFSET; compare against keyset under identical filters and ordering.
7. **Propose indexes by query shape.** Evaluate composite indexes, covering indexes, full-text/trigram indexes, or expression indexes where appropriate.
8. **Test one primary change at a time.** Use representative data and load while holding measurement conditions steady.
9. **Check side effects.** Measure `INSERT/UPDATE/DELETE` overhead, index size, cache impact, lock waits, and neighboring queries.
10. **Monitor post-deployment.** Observe peak hours and diverse parameter groups to catch regressions early.

Never conclude success just because a plan switched from Scan to Seek. Inspect rows read, pages accessed, sorts, elapsed time, CPU, and real latency. An Index Seek returning hundreds of thousands of entries can still be costlier than a sequential scan.

## End-to-End Example: Filtered and Paginated Order List

Suppose an API displays orders within a tenant, allowing filtering by status, sorted newest-first, 50 rows per page. The query looks like:

~~~sql
SELECT order_id, status, created_at, total_amount
FROM orders
WHERE tenant_id = :tenant_id
  AND status = :status
ORDER BY created_at DESC, order_id DESC
LIMIT 50;
~~~

A candidate index:

~~~sql
CREATE INDEX ix_orders_tenant_status_created
ON orders (tenant_id, status, created_at DESC, order_id DESC);
~~~

Next page using a cursor:

~~~sql
SELECT order_id, status, created_at, total_amount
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

If `status` is optional, queries omitting `status` may need a separate index starting with `tenant_id` followed by `created_at` and `order_id`. Base the decision on filter usage share and overall cost. If one tenant has far more orders than others, inspect skew and plans for both cohorts.

After applying changes, compare:

| Metric | Before | After |
|---|---:|---:|
| First-page p95 | 180 ms | 42 ms |
| Deep-page p95 | 1,250 ms | 55 ms |
| Logical reads | 24,000 | 1,100 |
| Rows read to return 50 rows | 80,000 | 52 |
| Sort spill | Yes | No |
| Write cost | Baseline | Increased due to new index |

These numbers merely illustrate how to present results. Measure against real tenants, statuses, time ranges, page sizes, and concurrency levels. If data mutates between calls, verify consistency and cursor behavior; if full-text ranking is used, evaluate relevance-score pagination separately.

## Search and Pagination Design Checklist

- [ ] Identified common query shapes along with mandatory vs. optional filters.
- [ ] Defined result grain so JOINs do not multiply entities before pagination.
- [ ] Chosen a deterministic sort order with a unique tie-breaker key.
- [ ] Verified leftmost prefix alignment and column order of composite indexes.
- [ ] Evaluated equality predicates, range predicates, and `ORDER BY` coverage.
- [ ] Selected B-tree, full-text, trigram, or expression indexes matching the search type.
- [ ] Verified collations, parameter types, and SARGability.
- [ ] Compared OFFSET vs. keyset for deep pages.
- [ ] Bound cursors to filters, sort order, and tenant scope.
- [ ] Considered `page_size + 1` instead of exact `COUNT(*)` where appropriate.
- [ ] Added covering columns only when read gains outweigh write and storage costs.
- [ ] Measured p95/p99 latency, rows read, logical reads, sorts, spills, and write workload impact.
- [ ] Verified result correctness and stability across pages.

Effective search design goes beyond creating one index per filter column. You must understand the combinations of filters, sort orders, and pagination patterns the application actually executes. Well-aligned composite indexes let the database locate the right slice, emit rows in order, and stop early; keyset pagination avoids skipping rows on deep pages. Combining execution plans with load metrics and correctness verification improves latency while keeping write cost, storage, and operational complexity under control.
