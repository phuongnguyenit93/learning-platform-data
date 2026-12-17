# Column Order, Prefixes, and Filter Conditions in Composite Indexes

## 1. Why Does Column Order in an Index Matter?

An e-commerce system has a `shop.orders` table with millions of orders. The admin dashboard regularly runs the query:

```sql
SELECT order_id, created_at, total_vnd
FROM shop.orders
WHERE tenant_id = 42
  AND status = 'PAID'
ORDER BY created_at DESC, order_id DESC
LIMIT 50;
```

The engineering team creates a composite index:

```sql
CREATE INDEX idx_orders_tenant_status_created
ON shop.orders (tenant_id, status, created_at DESC);
```

The query has filter conditions and sorting, yet the index lacks `order_id` at the end to break ties among orders with the same timestamp. Another query might filter by customer, while another filters only by status; no single composite index will serve every query pattern well.

With a composite index (*multicolumn index*), **the order of columns in the index definition defines the key ordering of the index structure**. That order determines:

- Which filter conditions can narrow the index region to scan.
- Which column prefixes can be reused across multiple queries.
- Whether the index can supply result ordering for `ORDER BY`.
- Whether the query needs an extra sort, heap reads, or scanning many entries.
- Write overhead and index storage size.

This lesson belongs to the **Indexes** chapter of **DATABASE_FUNDAMENTALS**. The program provides foundations in database management systems, relational and non-relational models, table structures, keys, integrity constraints, normalization, SQL, transactions, concurrency, indexing, and data repository operations. Accordingly, the content focuses on designing indexes from real queries and data.

After this lesson, learners can:

1. Explain that composite indexes store keys in lexicographic order.
2. Understand the *leftmost prefix* rule of B-trees.
3. Distinguish equality conditions, range conditions, and conditions on columns trailing a range.
4. Choose column order based on filter predicates, sorting, joins, and supported queries.
5. Distinguish index key columns from `INCLUDE` columns.
6. Read `Index Cond`, `Filter`, `Sort`, and scan types in PostgreSQL plans.
7. Recognize limitations of composite indexes, partial indexes, expression indexes, and skip scans.
8. Evaluate trade-offs across read latency, write overhead, storage space, and maintainability.

SQL examples use **PostgreSQL**, mainly with **B-tree indexes**. Column-ordering rules for B-trees are broadly applicable, though optimizations, supported operators, and plan output may vary across DBMSs and versions.

---

## 2. What Is a Composite Index?

### 2.1. One index holding multiple key columns

Single-column index:

```sql
CREATE INDEX idx_orders_customer
ON shop.orders(customer_id);
```

Composite index:

```sql
CREATE INDEX idx_orders_tenant_status
ON shop.orders(tenant_id, status);
```

The second index has two key columns ordered `tenant_id` then `status`. It is not two independent single-column indexes bundled together. It is **a single ordered index structure over value tuples** `(tenant_id, status)`.

Example of how keys are ordered:

| tenant_id | status |
| ---: | --- |
| 10 | CANCELLED |
| 10 | PAID |
| 10 | PENDING |
| 20 | PAID |
| 20 | PENDING |

Values are sorted **by the first column first**. When first-column values match, the second column is compared. This is *lexicographic order*, similar to sorting a directory by last name then first name.

### 2.2. Column order is not WHERE clause order

These two queries have identical logical predicates:

```sql
SELECT *
FROM shop.orders
WHERE tenant_id = 42
  AND status = 'PAID';

SELECT *
FROM shop.orders
WHERE status = 'PAID'
  AND tenant_id = 42;
```

The order in which predicates are written in `WHERE` does not change semantics. The optimizer can organize execution in its own way.

Conversely, these two indexes have different ordering structures:

```sql
CREATE INDEX idx_a
ON shop.orders(tenant_id, status);

CREATE INDEX idx_b
ON shop.orders(status, tenant_id);
```

Both have the same set of columns yet **are not equivalent across query patterns**. `idx_a` leads with `tenant_id`; `idx_b` leads with `status`.

### 2.3. Composite indexes vs. single-column indexes

Index `(tenant_id, status)` can usually support queries filtering by `tenant_id` or by both `tenant_id` and `status`. A query filtering only `status` without a `tenant_id` predicate generally cannot exploit this index's prefix effectively.

A composite index can replace a single-column index in some workloads, though not always. Index `(tenant_id, status)` can support tenant-scoped queries, whereas a single-column `(status)` index might be needed for global reports filtering status without knowing the tenant.

---

## 3. The Leftmost Prefix Rule

### 3.1. Meaning of prefix

Suppose we have a B-tree index:

```sql
CREATE INDEX idx_orders_abc
ON shop.orders(a, b, c);
```

Contiguous prefixes starting from the left are:

- `(a)`
- `(a, b)`
- `(a, b, c)`

Visualized:

```text
Index keys: (a, b, c)

Prefix 1: (a)
Prefix 2: (a, b)
Prefix 3: (a, b, c)

Not prefixes:
(b)
(c)
(a, c)
(b, c)
```

With a B-tree, predicates on **leading columns** generally identify a contiguous slice in the index. Because the index is sorted by `a` first, you cannot automatically find all `b = ...` entries by jumping straight to a single contiguous spot without constraining `a`.

### 3.2. Prefix usability table

With index `(a, b, c)`:

| Query condition | Prefix usability |
| --- | --- |
| `WHERE a = 10` | Good: uses leading column |
| `WHERE a = 10 AND b = 20` | Good: uses first two leading columns |
| `WHERE a = 10 AND b = 20 AND c = 30` | Good: uses all three columns |
| `WHERE a = 10 AND c = 30` | Uses `a` to bound the region; `c` trails skipped column `b` |
| `WHERE b = 20` | Missing `a` prefix; usually not an effective access path |
| `WHERE c = 30` | Missing `a`, `b` prefixes; usually not an effective access path |
| `WHERE b = 20 AND c = 30` | Missing `a`; usually cannot leverage index order well |
| `WHERE a = 10 ORDER BY b` | Can use index order on `b` inside the `a=10` group |
| `WHERE a = 10 ORDER BY c` | Does not guarantee global order on `c` because `b` sits in between |

The word "can" is crucial: a matching index does not force the optimizer to pick it. Expected cost, row counts, statistics, cache, and other access paths still influence the choice.

### 3.3. Why is missing the leading column difficult?

Index `(a,b,c)` can be imagined as nested sorted groups:

```text
a = 1
  b = 10
    c = ...
  b = 20
    c = ...
a = 2
  b = 10
    c = ...
  b = 30
    c = ...
a = 3
  b = 10
    c = ...
```

If only `a=2` is needed, the B-tree can locate the `a=2` group and traverse that region. If only `b=10` is needed, `b=10` values are scattered across many different `a` groups rather than forming one contiguous segment in `(a,b,c)` order.

That is the intuition behind **leftmost prefix**.

### 3.4. Leftmost prefix does not mean "trailing columns are totally useless"

With `WHERE a=10 AND c=30`, column `a` still locates the index slice. Column `c` may be checked directly from index entries to filter out non-matching tuples without reading the heap for every row, depending on the plan. However, because `b` is unconstrained, the condition on `c` generally cannot narrow the B-tree scan interval as effectively as a condition on the next consecutive column.

In execution plans, a trailing column condition may still appear in `Index Cond`; that **does not by itself prove** it shrunk the scanned index interval. Check `EXPLAIN (ANALYZE, BUFFERS)`, actual rows, and scan behavior.

### 3.5. Skip scan is a conditional exception

Some DBMS versions can use **skip scan**: stepping across distinct values of a leading column to exploit predicates on a subsequent column. Modern PostgreSQL versions include related B-tree optimizations.

However, skip scan depends on distinct value counts, statistics, selectivity, and estimated cost. If the leading column has too many distinct values, stepping through each group may be costlier than another scan. Therefore:

- Do not design indexes assuming skip scan will rescue every prefix-missing query.
- Check your running PostgreSQL version.
- Inspect execution plans and representative data.
- If a query frequently filters `b` independently, consider an index with `b` leading or another suitable structure.

---

## 4. Running Example: Orders Table

### 4.1. Create the table

The examples below use a multi-tenant orders table:

```sql
CREATE SCHEMA IF NOT EXISTS shop;

CREATE TABLE shop.orders (
    order_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    tenant_id BIGINT NOT NULL,
    customer_id BIGINT NOT NULL,
    status TEXT NOT NULL
        CHECK (status IN ('PENDING', 'PAID', 'CANCELLED')),
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    total_vnd NUMERIC(18, 0) NOT NULL
        CHECK (total_vnd >= 0),
    deleted_at TIMESTAMPTZ
);
```

Meaning:

- `tenant_id`: customer/organization scope using the system.
- `customer_id`: customer within the tenant.
- `status`: order status.
- `created_at`: creation timestamp.
- `total_vnd`: order total amount.
- `deleted_at`: soft-deletion timestamp if applicable.

In multi-tenant systems, the tenant condition matters for both performance and data isolation. All queries and indexes must align with how the application scopes tenants and authorization.

### 4.2. Illustrative data

```sql
INSERT INTO shop.orders
    (tenant_id, customer_id, status, created_at, total_vnd)
VALUES
    (42, 1001, 'PAID',      '2026-12-01 09:00+07', 500000),
    (42, 1001, 'PENDING',   '2026-12-02 09:00+07', 250000),
    (42, 1002, 'PAID',      '2026-12-03 10:00+07', 750000),
    (42, 1002, 'CANCELLED', '2026-12-04 10:00+07', 100000),
    (42, 1003, 'PAID',      '2026-12-05 11:00+07', 900000),
    (77, 2001, 'PAID',      '2026-12-01 08:00+07', 350000),
    (77, 2002, 'PENDING',   '2026-12-03 08:00+07', 450000),
    (77, 2001, 'PAID',      '2026-12-06 08:00+07', 600000);
```

Few rows are shown for readability. When evaluating real indexes, use sufficiently large datasets with production-like distributions; a handful of rows in a test table normally leads the optimizer to choose sequential scan.

### 4.3. Target query

The application needs the 50 newest paid orders for tenant 42:

```sql
SELECT order_id, customer_id, created_at, total_vnd
FROM shop.orders
WHERE tenant_id = 42
  AND status = 'PAID'
ORDER BY created_at DESC, order_id DESC
LIMIT 50;
```

The query pattern has two equality predicates, descending timestamp order, unique tie-breaker `order_id`, and `LIMIT 50`.

An index matching this sequence:

```sql
CREATE INDEX idx_orders_tenant_status_created_id
ON shop.orders (
    tenant_id,
    status,
    created_at DESC,
    order_id DESC
);
```

The first two columns isolate the tenant and status group. The last two columns supply newest-first order within that group, even when multiple orders share the same timestamp.

---

## 5. Equality, Range, and Trailing Filter Conditions

For multi-column B-trees, an important practical guideline is:

- Equality conditions on leading columns narrow the index region.
- An inequality/range condition on the first non-equality-bound column defines the continuing scan interval.
- Conditions on columns trailing the range column can be evaluated from the index or after fetching tuples, yet usually do not narrow the B-tree interval to scan further.

### 5.1. Equality first, range second

Index:

```sql
CREATE INDEX idx_orders_tenant_status_time
ON shop.orders(tenant_id, status, created_at);
```

Query:

```sql
SELECT order_id, created_at
FROM shop.orders
WHERE tenant_id = 42
  AND status = 'PAID'
  AND created_at >= TIMESTAMPTZ '2026-12-01 00:00+07'
  AND created_at <  TIMESTAMPTZ '2027-01-01 00:00+07';
```

Predicates on `tenant_id` and `status` fix a prefix group. The range predicate on `created_at` bounds the index slice within that group.

This pattern commonly suits `(tenant_id, status, created_at)`.

### 5.2. A range on a middle column reduces trailing column scan narrowing

Index:

```sql
CREATE INDEX idx_orders_tenant_created_status
ON shop.orders(tenant_id, created_at, status);
```

Query:

```sql
SELECT order_id, created_at
FROM shop.orders
WHERE tenant_id = 42
  AND created_at >= TIMESTAMPTZ '2026-12-01 00:00+07'
  AND status = 'PAID';
```

`tenant_id` is equality at the front. `created_at` is a range in the middle. `status` trails the range. The DBMS can check `status` from index entries or heap tuples, yet `status` typically does not bound the B-tree interval the way the first two predicates do.

If this query is very frequent and `status` is highly selective, test alternative index designs; do not just count how many columns appear in `WHERE`.

### 5.3. Skipping a middle column

Index:

```sql
CREATE INDEX idx_orders_tenant_status_time
ON shop.orders(tenant_id, status, created_at);
```

Query:

```sql
SELECT order_id, created_at
FROM shop.orders
WHERE tenant_id = 42
  AND created_at >= TIMESTAMPTZ '2026-12-01 00:00+07';
```

`tenant_id` narrows the index region. Without a `status` predicate, however, `created_at` does not form a single contiguous interval inside the tenant group: timestamps are split per status group.

Do not misread the prefix rule as "the third column is completely useless"; it can still be checked inside the index, though it lacks the range-narrowing benefit obtained when preceding columns are constrained.

### 5.4. Filtering only the second column

```sql
SELECT order_id
FROM shop.orders
WHERE status = 'PAID';
```

Index `(tenant_id, status, created_at)` lacks the `tenant_id` prefix in this query. Normally, the index is not an efficient fit because `PAID` entries are scattered across tenant groups.

If system-wide status reports are frequent, consider a dedicated index leading with `status`, weighing frequency, selectivity, write cost, and other queries.

### 5.5. Multiple equality conditions

If a query always sets both `tenant_id` and `status` equal to constants, both are equalities. Considering that query in isolation, the ordering between the two equality columns may matter less than placing both before range/sort columns.

Still, order matters for **other queries reusing prefixes**:

- `(tenant_id, status, created_at)` supports tenant-only queries well.
- `(status, tenant_id, created_at)` supports status-only queries well.

Therefore, avoid blindly applying "highest-selectivity column must always go first." Choose ordering to support actual query sets and reusable prefixes.

---

## 6. Column Order and ORDER BY

### 6.1. Equality on prefix, ORDER BY on the rest

Index:

```sql
CREATE INDEX idx_orders_tenant_status_created_id
ON shop.orders(
    tenant_id,
    status,
    created_at DESC,
    order_id DESC
);
```

Query:

```sql
SELECT order_id, created_at, total_vnd
FROM shop.orders
WHERE tenant_id = 42
  AND status = 'PAID'
ORDER BY created_at DESC, order_id DESC
LIMIT 50;
```

Because the first two columns are fixed by equality, the remainder of the index is already sorted by `created_at DESC, order_id DESC`. PostgreSQL can scan the index in order and stop at 50 rows if the optimizer judges it the best plan.

This is why composite index column order is commonly designed around the pattern:

**query equality columns → range/sort columns → tie-breaker key if needed.**

This is a starting guideline, not a rigid formula for every workload.

### 6.2. An index cannot provide desired order if a leading column is unconstrained

With the same index `(tenant_id, status, created_at DESC)`, the query:

```sql
SELECT order_id, created_at
FROM shop.orders
WHERE tenant_id = 42
ORDER BY created_at DESC;
```

has no condition fixing `status`. Inside tenant 42, index order is grouped by `status` first, then timestamp. It is not a global timestamp order across all statuses.

PostgreSQL may have to sort results or pick a different index. Having `created_at` inside an index is not enough to satisfy every `ORDER BY created_at`.

### 6.3. Mixed ASC and DESC ordering

PostgreSQL B-trees can be scanned forward or backward. An index `(a ASC, b ASC)` can serve `(a ASC, b ASC)` forward and `(a DESC, b DESC)` backward.

However, a mixed order like `(a ASC, b DESC)` differs from reversing the entire index. Directions can be declared per column:

```sql
CREATE INDEX idx_orders_tenant_time_mixed
ON shop.orders(tenant_id ASC, created_at DESC, order_id ASC);
```

For the query:

```sql
SELECT order_id, created_at
FROM shop.orders
WHERE tenant_id = 42
ORDER BY created_at DESC, order_id ASC;
```

the index has matching directions after the tenant prefix. If `order_id DESC` were needed instead of `ASC`, verify whether the index can be scanned backward completely or needs a different mixed direction.

### 6.4. NULLS FIRST and NULLS LAST

PostgreSQL defaults:

- `ASC` places `NULL` last (`NULLS LAST`).
- `DESC` places `NULL` first (`NULLS FIRST`).

If a query requires explicit `NULL` positioning, specify it:

```sql
ORDER BY shipped_at DESC NULLS LAST, order_id DESC
```

B-tree indexes have direction and null ordering. An index can satisfy ordering when sort semantics match scan direction; otherwise, the DBMS may need an extra sort.

For nullable columns used in cursors or critical ordering, define `NULL` semantics explicitly rather than assuming.

### 6.5. LIMIT makes ordered indexes more valuable

When a query needs the top 20 rows in an order and an index provides that order, the DBMS can stop early once enough rows are fetched. Without a matching index, the DBMS may have to read many rows and sort to find the top 20.

Even so, if filters are very selective or the table is small, a sequential scan plus sort can be cheaper. There is no rule that "`ORDER BY + LIMIT` must always use an index."

---

## 7. IN, OR, and Multiple Equality Values

### 7.1. IN on a leading column

With index `(tenant_id, status, created_at)`:

```sql
SELECT order_id, status, created_at
FROM shop.orders
WHERE tenant_id = 42
  AND status IN ('PAID', 'PENDING');
```

`IN` logically corresponds to multiple equality options. PostgreSQL may perform multiple index probes or pick another suitable plan.

However, if the query demands a unified chronological order across both statuses:

```sql
SELECT order_id, status, created_at
FROM shop.orders
WHERE tenant_id = 42
  AND status IN ('PAID', 'PENDING')
ORDER BY created_at DESC, order_id DESC;
```

the index orders `status` before timestamp. `PAID` and `PENDING` rows sit in separate groups, so the index does not directly supply a merged global timestamp order across the two groups. A sort may be required, or another index starting with `(tenant_id, created_at DESC, order_id DESC)` depending on workload.

### 7.2. OR may use BitmapOr

Query:

```sql
SELECT order_id
FROM shop.orders
WHERE tenant_id = 42
   OR status = 'PENDING';
```

The optimizer may combine multiple indexes via bitmap operations if matching indexes exist, or pick a sequential scan. This is not a simple prefix lookup. Inspect execution plans rather than assuming one composite index resolves every `OR` branch.

### 7.3. IN vs. string prefixes

Distinguish two terms:

- **Composite index leftmost prefix:** contiguous leading columns such as `(tenant_id, status)`.
- **Text prefix:** matching strings starting with a substring, e.g., `email LIKE 'an%'`.

These are distinct concepts. B-tree can support certain text prefix queries depending on collation, operator class, and expression, without altering composite index column-order rules.

---

## 8. Key Columns and INCLUDE

### 8.1. INCLUDE columns are not sort-key columns

PostgreSQL allows storing additional columns in leaf entries of certain indexes via `INCLUDE`:

```sql
CREATE INDEX idx_orders_tenant_status_created_cover
ON shop.orders(
    tenant_id,
    status,
    created_at DESC,
    order_id DESC
)
INCLUDE (customer_id, total_vnd);
```

The first four are **key columns**: they participate in index order and can serve search conditions per B-tree rules.

`customer_id` and `total_vnd` are **included columns**: stored so certain queries can retrieve values without reading the heap, yet they do not participate in key order and do not narrow search ranges like key columns.

### 8.2. When is INCLUDE helpful?

Example query:

```sql
SELECT order_id, created_at, customer_id, total_vnd
FROM shop.orders
WHERE tenant_id = 42
  AND status = 'PAID'
ORDER BY created_at DESC, order_id DESC
LIMIT 50;
```

If the index holds all returned columns, PostgreSQL can consider an index-only scan. Still, the visibility map must confirm tuple visibility without reading the heap; if pages are not yet all-visible, heap fetches can still occur.

### 8.3. INCLUDE increases index size

Included columns occupy index space and add maintenance cost when their values change. For large JSON fields or long text, adding them to `INCLUDE` can bloat the index considerably.

Do not add every `SELECT` column into indexes. Consider only columns with measurable read benefits, reasonable size, and stable workloads.

### 8.4. Do not use INCLUDE to replace filter or sort columns

If a query filters `customer_id = 1001` yet the index is:

```sql
CREATE INDEX idx_orders_tenant_status_include_customer
ON shop.orders(tenant_id, status)
INCLUDE (customer_id);
```

`customer_id` is payload data only, not a key for B-tree lookups by customer. If customer is needed as a key condition, it must be in the key column list:

```sql
CREATE INDEX idx_orders_tenant_customer_status
ON shop.orders(tenant_id, customer_id, status);
```

---

## 9. Choosing Column Order: A Practical Process

### 9.1. Start from workload, not a column list

Before creating indexes, collect important queries:

- Which queries run most frequently?
- Which queries consume the most time or I/O?
- What are the equality conditions?
- What are the range conditions?
- Are there `ORDER BY`, `GROUP BY`, `DISTINCT`, `LIMIT`?
- Which keys are joined on?
- Are there patterns filtering only one column?
- What are data distributions and selectivity?
- Are pagination or multi-tenant isolation required?

A good index is designed to serve **a related group of queries**, not merely to cover every column in a table.

### 9.2. Identify prefixes to support

Example workload:

| Query | Filter / sort |
| --- | --- |
| A | `tenant_id = ? AND status = ? ORDER BY created_at DESC` |
| B | `tenant_id = ? AND customer_id = ? ORDER BY created_at DESC` |
| C | `status = ? AND created_at >= ?` |
| D | `tenant_id = ? ORDER BY created_at DESC` |

Query A suggests `(tenant_id, status, created_at)`. Query B suggests `(tenant_id, customer_id, created_at)`. Query C cannot automatically use either index well without matching leading prefixes. Query D may need `(tenant_id, created_at)`.

You do not necessarily build all four indexes. Weigh frequency, cost, selectivity, and whether one index can serve multiple queries.

### 9.3. Equality before range is a starting point

For the query:

```sql
WHERE tenant_id = 42
  AND status = 'PAID'
  AND created_at >= $1
```

a starting index is typically:

```sql
(tenant_id, status, created_at)
```

Two equality columns form the prefix, and the range column follows. Yet if another workload frequently queries tenant and `created_at` without `status`, this order may not serve that query well.

So balance across:

- Fixed filter conditions.
- Reusable prefixes.
- Ranges and result ordering.
- Other queries on the same table.
- Maintenance cost of extra indexes.

### 9.4. Selectivity is not the sole rule for the leading column

Selectivity measures how much a filter narrows row counts. A column with high distinctness can filter strongly, yet does not always have to come first.

If all target queries constrain both `tenant_id` and `status` by equality, both are fixed; deciding which leads depends on other queries filtering only one of them and subsequent sort order.

A low-selectivity column like `status` can still fit well as the second column after `tenant_id` in a multi-tenant system, forming `(tenant_id,status)` groups and preserving timestamp order within each group.

### 9.5. Avoid pointless duplicate indexes

If `(tenant_id, status, created_at)` exists, an index `(tenant_id)` may be redundant for many tenant-only queries, yet might still be helpful if it is substantially smaller, backs a constraint/maintenance task, or has different properties. Do not decide from prefix alone.

Check:

- Do the indexes share identical key columns and order?
- Do they differ in partial predicates, collations, operator classes, sort directions, or `INCLUDE`?
- Does a constraint depend on a separate index?
- Which queries actually use each index?
- What are the write costs and storage sizes?

### 9.6. Be selective with composite indexes

A 20-column table does not need a 20-column index. Overly wide indexes:

- Consume storage.
- Fit fewer entries in cache.
- Increase `INSERT`/`UPDATE`/`DELETE` overhead.
- Increase build, backup, and maintenance times.
- Can forfeit HOT update opportunities when indexed columns are modified.
- Create more choices that can complicate planner estimation if statistics are insufficient.

Choose just enough columns for critical query patterns and measure results.

---

## 10. Reading Execution Plans to Verify Indexes

### 10.1. EXPLAIN

Run:

```sql
EXPLAIN
SELECT order_id, created_at, total_vnd
FROM shop.orders
WHERE tenant_id = 42
  AND status = 'PAID'
  AND created_at >= TIMESTAMPTZ '2026-12-01 00:00+07'
ORDER BY created_at DESC, order_id DESC
LIMIT 50;
```

`EXPLAIN` outputs the projected plan. Nodes you may see:
- `Seq Scan`: sequential table scan.
- `Index Scan`: uses index and may read heap.
- `Index Only Scan`: can retrieve data from index when visibility permits.
- `Bitmap Index Scan` and `Bitmap Heap Scan`: builds location bitmap then reads heap by page.
- `Sort`: sorts results.
- `Limit`: caps returned rows.

No single node is universally better than another. A sequential scan can be valid and faster than an index when a query needs most of the table or the table is small.

### 10.2. EXPLAIN ANALYZE and BUFFERS

```sql
EXPLAIN (ANALYZE, BUFFERS)
SELECT order_id, created_at, total_vnd
FROM shop.orders
WHERE tenant_id = 42
  AND status = 'PAID'
  AND created_at >= TIMESTAMPTZ '2026-12-01 00:00+07'
ORDER BY created_at DESC, order_id DESC
LIMIT 50;
```

`ANALYZE` executes the `SELECT` to measure real timing and row counts. `BUFFERS` reports buffer activity, such as hit/read. In production, heavy queries still generate read load; choose timing and scope carefully.

### 10.3. Index Cond and Filter

For example, a plan might show:

```text
Index Cond: (tenant_id = 42)
Filter: (status = 'PAID')
```

`Index Cond` is the condition applied during the index lookup step. `Filter` is evaluated on rows after the node retrieves candidate rows.

With composite indexes, trailing column predicates may be checked inside the index without necessarily showing up as a heap filter; exact display depends on the plan. Read the whole plan and removed row counts rather than one isolated line.

### 10.4. Compare estimated rows vs. actual rows

If the optimizer estimates 100 rows while reality is 100,000 rows, index choices may be poor. Check statistics:

```sql
ANALYZE shop.orders;
```

`ANALYZE` gathers statistics for the optimizer. For correlated or skewed columns, increasing statistics targets or creating appropriate extended statistics may help. Do not rush to build new indexes when the root cause is stale statistics or data skew.

### 10.5. Check whether indexes are used

Inspect index statistics:

```sql
SELECT
    schemaname,
    relname AS table_name,
    indexrelname AS index_name,
    idx_scan,
    idx_tup_read,
    idx_tup_fetch
FROM pg_stat_user_indexes
WHERE schemaname = 'shop'
ORDER BY idx_scan DESC;
```

Statistics are cumulative counters that can be reset; they do not alone prove an index is useful or useless. An index with low scans might still serve a rare critical query or enforce a constraint.

---

## 11. Partial Indexes and Fixed Filter Conditions

### 11.1. Partial indexes cover only a subset of rows

If the system commonly queries non-soft-deleted orders:

```sql
CREATE INDEX idx_orders_active_tenant_created
ON shop.orders(tenant_id, created_at DESC, order_id DESC)
WHERE deleted_at IS NULL;
```

The index stores only rows satisfying `deleted_at IS NULL`. A query with a matching predicate:

```sql
SELECT order_id, created_at
FROM shop.orders
WHERE deleted_at IS NULL
  AND tenant_id = 42
ORDER BY created_at DESC, order_id DESC
LIMIT 50;
```

Partial indexes can be smaller than full-table indexes and reduce maintenance overhead for rows outside the predicate.

### 11.2. Query predicates must prove the partial condition

PostgreSQL uses a partial index only when the optimizer can prove that query conditions imply the index predicate. Writing clear, compatible predicates helps the optimizer recognize the match.

If the index has predicate `deleted_at IS NULL` yet the query does not filter `deleted_at`, the index cannot represent the full result set.

### 11.3. Partial index by status

Example index for paid orders:

```sql
CREATE INDEX idx_orders_paid_tenant_created
ON shop.orders(tenant_id, created_at DESC, order_id DESC)
WHERE status = 'PAID';
```

Query:

```sql
SELECT order_id, created_at, total_vnd
FROM shop.orders
WHERE status = 'PAID'
  AND tenant_id = 42
ORDER BY created_at DESC, order_id DESC
LIMIT 50;
```

This can be a strong choice if `PAID` is a critical workload and `PAID` rows do not represent nearly the whole table. If queries vary across statuses dynamically, a general composite index may fit better.

### 11.4. Partial indexes do not replace access control

A predicate like `tenant_id = 42` inside an index is not a tenant security mechanism. Never use indexes as replacements for authorization checks. Applications must enforce tenant filtering and authenticated access; where appropriate, PostgreSQL Row-Level Security (RLS) can be used.

---

## 12. Expression Indexes and Collations

### 12.1. Indexing an expression

Query:

```sql
SELECT customer_id
FROM shop.customers
WHERE lower(email) = lower('An@example.com');
```

A regular index on `email` may not directly satisfy the `lower(email)` expression. You can create an expression index:

```sql
CREATE INDEX idx_customers_lower_email
ON shop.customers(lower(email));
```

This index stores expression outcomes to serve matching queries. Ensure query expressions align compatibly with the index expression.

### 12.2. Expressions and composite column order

Expressions can be combined with other columns:

```sql
CREATE INDEX idx_customers_tenant_lower_email
ON shop.customers(tenant_id, lower(email));
```

The index has prefix `tenant_id`, followed by `lower(email)`. A query filtering only `lower(email)` without a tenant may not use the prefix effectively.

### 12.3. Collations and operator classes

String comparison and sorting depend on collation and operator class. An index built under one comparison rule does not necessarily satisfy queries using a different rule.

When working with names, emails, or text codes, verify collation, data types, operators, and query expressions. Do not assume string comparisons behave identically across all environments.

### 12.4. String prefix searches

Query:

```sql
SELECT customer_id
FROM shop.customers
WHERE email LIKE 'an%';
```

This searches for strings starting with `an`, which differs from a composite index's leftmost prefix. B-tree support for `LIKE 'prefix%'` depends on collation, operator class, and configuration; PostgreSQL may require a pattern operator class such as `text_pattern_ops` in certain environments.

Do not apply the `(a,b,c)` rule to infer that every `LIKE` prefix query automatically runs fast.

---

## 13. Composite Indexes for JOIN and GROUP BY

### 13.1. JOIN by key

Suppose a query fetches orders by customer:

```sql
SELECT o.order_id, o.created_at, o.total_vnd
FROM shop.orders AS o
JOIN shop.customers AS c
  ON c.customer_id = o.customer_id
WHERE c.customer_id = 1001
ORDER BY o.created_at DESC, o.order_id DESC;
```

Index:

```sql
CREATE INDEX idx_orders_customer_created_id
ON shop.orders(customer_id, created_at DESC, order_id DESC);
```

can assist locating orders by customer and providing ordering within that customer group.

### 13.2. Tenant and customer

In a multi-tenant environment, if `customer_id` is unique only within a tenant, indexes and join predicates should reflect the composite key:

```sql
CREATE INDEX idx_orders_tenant_customer_created
ON shop.orders(
    tenant_id,
    customer_id,
    created_at DESC,
    order_id DESC
);
```

Queries must filter both tenant and customer to exploit the first two columns. If only `customer_id` is provided without `tenant_id`, this index may not fit that query pattern.

### 13.3. GROUP BY

An index ordered by grouping columns can sometimes support aggregation strategies or reduce sort costs, though the optimizer is not guaranteed to use it. Example:

```sql
SELECT tenant_id, status, COUNT(*)
FROM shop.orders
GROUP BY tenant_id, status;
```

Index `(tenant_id, status)` has matching order, yet hash aggregate might be cheaper. Inspect real plans and data scale.

---

## 14. Multiple Composite Indexes Can Coexist, Yet Are Not Free

Suppose a system needs three workloads:

1. Orders by tenant and status, newest first.
2. Orders by tenant and customer, newest first.
3. System-wide reports by status.

Candidate indexes:

```sql
CREATE INDEX idx_orders_tenant_status_created
ON shop.orders(tenant_id, status, created_at DESC, order_id DESC);

CREATE INDEX idx_orders_tenant_customer_created
ON shop.orders(tenant_id, customer_id, created_at DESC, order_id DESC);

CREATE INDEX idx_orders_status_created
ON shop.orders(status, created_at DESC, order_id DESC);
```

Each index serves a query group. Yet all three must be maintained whenever orders are inserted, updated, or deleted. On write-heavy tables, total overhead can be large.

Monitor:

- Size of each index.
- Scan counts and tuples read/fetched.
- Share of queries benefiting.
- Write latency and WAL generated.
- Cache hit rate and memory usage.
- Duplicate or rarely used indexes.
- Related constraints and uniqueness rules.

Do not drop an index just because `idx_scan` is low over a short window; observe across full business cycles and inspect constraints first.

---

## 15. Index Maintenance and Changes

### 15.1. Regular index creation

```sql
CREATE INDEX idx_orders_tenant_status
ON shop.orders(tenant_id, status);
```

Creating an index can consume I/O, CPU, temporary disk space, and locks impacting writes. On large tables, plan deployment carefully.

### 15.2. CREATE INDEX CONCURRENTLY

PostgreSQL supports:

```sql
CREATE INDEX CONCURRENTLY idx_orders_tenant_created
ON shop.orders(tenant_id, created_at DESC);
```

This reduces write-blocking locks during index creation, at the expense of extra work and potentially longer execution. It cannot run inside a regular transaction block. If it fails, it may leave an invalid index that must be inspected and handled.

### 15.3. Changing column order is not a simple ALTER

There is no metadata-only alter operation to reorder key columns of an existing B-tree index. Typically you create a new index with the desired definition, verify usage, and then drop the old index once confirmed safe.

Example:

```sql
CREATE INDEX CONCURRENTLY idx_orders_status_tenant_created_v2
ON shop.orders(status, tenant_id, created_at DESC);

-- After verifying queries, constraints, and consumers:
-- DROP INDEX CONCURRENTLY shop.idx_orders_tenant_status_created;
```

`DROP INDEX CONCURRENTLY` must execute outside a transaction block. Do not drop the old index immediately after building the new one without verifying workloads and dependent constraints.

### 15.4. REINDEX

`REINDEX` rebuilds an existing index to address corruption, bloat, or maintenance. It **does not change column order in the index definition**.

To change `(a,b)` into `(b,a)`, a new index with a different definition is required; `REINDEX` only recreates the structure from its existing definition.

---

## 16. Common Design Mistakes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Looking only at column set, ignoring order | Index fails to serve query prefixes | Consider leftmost prefix and workload |
| Mechanically placing range column before equality | Trailing conditions struggle to narrow scan | Analyze equality, range, and `ORDER BY` |
| Assuming column 3 always narrows scans when column 2 is missing | Index may scan many entries in a large group | Check `Index Cond`, row counts, and plan |
| Creating `(tenant,status,time)` then querying only status | Missing tenant prefix | Dedicated index or redesign for workload |
| Thinking `WHERE` syntax order dictates index order | `WHERE` order does not determine index key order | Design from predicate sets and prefixes |
| Always putting highest-selectivity column first | Overlooks reusable prefixes and sort order | Balance workload, prefixes, ranges, sorting |
| Using `(a,b,c)` for `ORDER BY c` without filtering `a,b` | Index lacks global ordering on `c` | Build suitable index or accept a sort |
| Putting tie-breaker key after the wrong column | Index fails to provide expected output order | Match `ORDER BY` and granularity |
| Using `INCLUDE` for filter columns | `INCLUDE` does not participate in key ordering | Put column into key columns |
| Adding every `SELECT` column into index | Bloated index, slower writes | Selective `INCLUDE` and measure index-only scan |
| Indexing tiny tables without measuring | `Seq Scan` may be cheaper | Compare plans on representative data |
| Creating too many near-identical indexes | Increases write amplification and storage | Audit overlaps, usage, and constraints |
| Ignoring `NULL` ordering/collation | Index order may mismatch `ORDER BY` | Declare and test comparison rules |
| Assuming partial indexes apply to all queries | Queries not proving predicate cannot use index | Write compatible predicates |
| Believing composite index replaces every single index | Queries missing leading column still suffer | Review queries filtering trailing columns |
| Dropping an index merely for low scans | Can break constraints or rare critical workloads | Check dependencies and usage cycles |
| Concluding from `EXPLAIN` without real data | Plans change when data distribution differs | Use statistics and representative data |

---

## 17. Applied Exercises

Exercises use PostgreSQL and the `shop.orders` table from section 4, unless separate data is specified.

### Exercise 1 — Listing prefixes

Given index:

```sql
CREATE INDEX idx_example ON shop.orders(tenant_id, status, created_at);
```

**Task:** List contiguous prefixes and non-prefix combinations.

**Hint:** Prefixes: `(tenant_id)`, `(tenant_id,status)`, `(tenant_id,status,created_at)`. Not prefixes: `(status)`, `(created_at)`, `(tenant_id,created_at)`.

### Exercise 2 — Query missing the leading column

With index `(tenant_id,status,created_at)`, a query has only `WHERE status='PAID'`.

**Question:** Why is this index usually unsuitable? Propose a candidate index.

**Hint:** Missing `tenant_id`, so there is no leading prefix. If global status queries are common, test `(status, created_at)` and measure.

### Exercise 3 — Equality and range

A query filters `tenant_id = 42`, `status = 'PAID'`, `created_at >= ...`.

**Task:** Propose index column order and explain.

**Hint:** `(tenant_id,status,created_at)` is a starting candidate: equality on prefix followed by range.

### Exercise 4 — Column trailing a range

Index `(tenant_id,created_at,status)`, query filters tenant equality, `created_at` range, and status equality.

**Question:** What role does the `status` predicate play? Does it narrow the B-tree interval like `created_at`?

**Hint:** `status` can be checked from index entries or tuples, yet generally does not narrow the B-tree interval to scan further after the range column.

### Exercise 5 — ORDER BY

Index `(tenant_id,status,created_at DESC,order_id DESC)`. Query filters tenant and status by equality, then orders by time and ID descending.

**Question:** Why can the index provide the desired order?

**Hint:** The first two columns are fixed; the remainder is already ordered by `created_at` and `order_id` within that group.

### Exercise 6 — IN and global ordering

Index `(tenant_id,status,created_at DESC)`. Query filters tenant by one value, status `IN` two statuses, `ORDER BY created_at DESC`.

**Question:** Why might index order not satisfy global chronological order?

**Hint:** The index groups by `status` before time; timestamps between the two statuses are not interleaved in one unified time order.

### Exercise 7 — Choosing between two orders

Two workloads: one queries only tenant, one queries only status; the most important query filters both tenant and status.

**Task:** Compare `(tenant_id,status,created_at)` and `(status,tenant_id,created_at)`.

**Hint:** Both support queries with equality on both columns, yet single-column prefixes differ. Choose based on frequency, cost, sort, and selectivity of the remaining workloads.

### Exercise 8 — Key columns vs. INCLUDE

Index `(tenant_id,status,created_at) INCLUDE (total_vnd)`.

**Question:** Can `total_vnd` locate a B-tree range for `total_vnd > 100000`? Why?

**Hint:** Not as a key; `INCLUDE` stores attached payload only and does not participate in key ordering for range probing.

### Exercise 9 — Partial index

Only 15% of orders are `PAID`; queries mainly retrieve `PAID` orders by tenant and time.

**Task:** Propose a partial index and compatible query predicates.

**Hint:** `(tenant_id,created_at DESC,order_id DESC) WHERE status='PAID'`. Queries must include predicates proving `status` is `PAID`.

### Exercise 10 — Reading a plan

A plan shows `Index Scan`, `Index Cond: tenant_id=42`, `Filter: status='PAID'`, with many rows read yet few returned.

**Question:** Could the index lack `status` in the right position? Propose an experiment.

**Hint:** An index `(tenant_id,status,...)` may be needed; compare actual rows, `Rows Removed by Filter`, buffers, and latency before/after.

### Exercise 11 — JOIN by tenant and customer

Customer IDs are unique only within a tenant. Queries filter by tenant and customer, fetching newest orders.

**Task:** Propose an index and explain why `customer_id` follows `tenant_id`.

**Hint:** `(tenant_id,customer_id,created_at DESC,order_id DESC)` fits when queries provide both tenant and customer, reflecting the model's composite key.

### Exercise 12 — Index prefix vs. LIKE

Compare `WHERE status='PAID'` with `WHERE email LIKE 'an%'`.

**Question:** Do both cases use the same meaning of "prefix"?

**Hint:** No. One refers to leading columns in a composite index; the other is a prefix of a string value. B-tree `LIKE` depends on collation/operator class.

### Exercise 13 — Mixed-direction index

A query requires `ORDER BY created_at DESC, order_id ASC`.

**Task:** Propose an index following the equality column `tenant_id`.

**Hint:** `(tenant_id, created_at DESC, order_id ASC)`.

### Exercise 14 — Deciding whether to drop an index

A composite index has few scans in 7-day statistics, yet is used by a month-end reconciliation report.

**Question:** Should you drop it immediately?

**Hint:** No. Check workload cycles, dependencies/constraints, report schedules, execution plans, and replacement options.

## 18. Composite Index Design Checklist

| Question | Required outcome |
| --- | --- |
| Which real queries need support? | Prioritized workload list |
| What are the equality columns? | Candidate prefix |
| What is the first range column? | Considered range position |
| Are there `ORDER BY` and `LIMIT`? | Matching key order |
| Is a tie-breaker key needed? | Complete ordering at the right granularity |
| Are there queries filtering only a trailing column? | Determine separate index or alternative |
| Is any column skipped between predicates? | Evaluate impact on scan range |
| Are some columns only returned in output? | Consider `INCLUDE` instead of key |
| Is there a fixed predicate? | Consider partial index |
| Are there expressions/collations? | Compatible expression index/operator class |
| Does it duplicate existing indexes? | Audit overlaps and dependencies |
| What are size and write overhead? | Measure storage, WAL, and write latency |
| Does the optimizer pick the index? | `EXPLAIN` on representative data |
| Are estimated rows close to actual rows? | Sufficient and accurate statistics |
| Is concurrent creation needed? | Assess locks and migration workflow |
| Is post-deployment monitoring in place? | Track plans, usage, buffers, and errors |

## 19. Key Takeaways

- **A composite index is a single key ordering across multiple columns**, not a bundle of separate single-column indexes.
- **Column order creates leftmost prefixes.** For B-tree `(a,b,c)`, natural prefixes are `(a)`, `(a,b)`, and `(a,b,c)`.
- **Equality conditions on leading columns typically narrow the search region; a range on the first column not fixed by equality bounds the remaining range.** Columns trailing a range may still be checked yet typically do not shrink the scan interval similarly.
- **Equality → range/sort** is a useful starting guideline, though final order must reflect workloads, reusable prefixes, and output ordering.
- **`ORDER BY` must match index order once prefix columns are fixed.** Having sort columns inside an index does not automatically provide global ordering.
- **`INCLUDE` stores attached columns without participating in key order.** Partial indexes and expression indexes solve specialized query patterns.
- **`EXPLAIN` and real metrics confirm actual value.** Avoid creating too many indexes since each adds storage and write costs.

Designing proper column order, prefixes, and filter predicates enables B-tree indexes to efficiently serve SQL queries, joins, sorting, and pagination. This is an essential skill connecting data modeling, keys, transactions, concurrency, and reliable database operations in **DATABASE_FUNDAMENTALS**.
