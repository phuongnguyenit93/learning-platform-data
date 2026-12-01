# CREATE INDEX, DROP INDEX, and Multi-Column Indexes

A SQL query that returns the right result is not guaranteed to run fast. For example, to find the three newest paid orders for a tenant in a table containing millions of orders, the DBMS might have to read a large number of rows, filter, sort, and only then return three rows. If the table has a **suitable index**, the database gains an additional access structure that helps locate the required rows by key and order faster in many cases.

The two fundamental DDL commands for managing this structure are:

- **`CREATE INDEX`**: creates an index on one or more columns or expressions of a table.
- **`DROP INDEX`**: removes an index that is no longer needed, without deleting table data.

The key point of this lesson is not just memorizing syntax, but understanding **why the column order of a composite index determines which queries can leverage it**. The index `(tenant_id, status, ordered_at)` does not have the same effect as `(ordered_at, status, tenant_id)`, even though both contain the exact same three columns.

This lesson uses **PostgreSQL and B-tree indexes** as the primary examples, linking directly to `WHERE`, `ORDER BY`, `LIMIT`, `JOIN`, and `EXPLAIN`. Then, we expand to unique indexes, conditional/partial indexes, expression indexes, covering indexes, maintenance costs, safe index creation and removal, and syntax differences across MySQL, SQL Server, SQLite, and Oracle.

> **Practice Scope:** `CREATE INDEX` and `DROP INDEX` modify database structure and can consume CPU, memory, I/O, and locks. Run these examples only on a practice database or an authorized environment. On real systems, evaluate write load, maintenance windows, recovery plans, and execution plans before changing indexes.

## 1. What Is an Index and Why Can It Help Queries?

Imagine a book with thousands of pages. If you want to find the concept "transaction", you can:

1. Read every page from start to finish.
2. Look up the term in the alphabetical index and jump to the referenced pages.

An index in a database plays a role close to a **lookup structure**: it stores key values in an organized way so the DBMS can find or traverse rows faster. However, an index is not a full copy of the table in every case, and not every index type is stored like a book's index.

### 1.1. Table and Index Are Two Separate Structures

Suppose table `sales_orders_idx` has the columns:

```text
order_id | tenant_id | customer_id | status | ordered_at | total_amount
```

If you create a B-tree index:

```sql
CREATE INDEX idx_orders_tenant_status_time
ON sales_orders_idx (tenant_id, status, ordered_at DESC);
```

PostgreSQL creates a separate index structure based on the **key `(tenant_id, status, ordered_at)`**, along with information to locate table rows. The index can help queries quickly locate a key range, though queries may still need to fetch rows from the table to retrieve columns not stored in the index.

### 1.2. B-tree Indexes and Key Ordering

A B-tree is often useful for:

- Equality comparisons: `tenant_id = 10`.
- Range comparisons: `ordered_at >= ...` and `ordered_at < ...`.
- Ordering clauses: `ORDER BY ordered_at DESC` when preceding keys are appropriately constrained.
- Queries with `LIMIT` wanting to fetch a small number of top rows in order.
- Key lookups during a `JOIN`, if the optimizer finds it beneficial.

With a composite key:

```text
(tenant_id, status, ordered_at DESC)
```

the ordering is organized by **tenant first**, then **status within each tenant**, then **ordered_at within each tenant/status group**.

```text
tenant = 1
    status = CANCELLED -> timestamps
    status = NEW       -> timestamps
    status = PAID      -> descending timestamps
tenant = 2
    status = CANCELLED -> timestamps
    status = NEW       -> timestamps
    status = PAID      -> descending timestamps
...
```

This diagram only illustrates the **logical ordering of keys**, not the exact page counts or physical tree structure.

### 1.3. Indexes Do Not Make Every Query Faster

Benefits may be minimal or nonexistent if:

- The table is very small, making a full table scan cheaper than traversing an index.
- The condition matches most rows, so using an index and re-fetching the table costs more than a sequential scan.
- The query needs most columns that the index does not cover.
- The index column order does not match the query conditions.
- The optimizer estimates statistics and picks a different plan.
- The query transforms columns or uses comparison styles that a standard index cannot serve effectively.

Indexes also increase **storage space**, **INSERT/UPDATE/DELETE costs**, and maintenance time. Therefore, **there is no rule that "more indexes is always better"**.

## 2. Preparing the PostgreSQL Sample Dataset

The hands-on SQL statements in the main sections target **PostgreSQL**. To keep the examples independent of any existing system, we use a dedicated table `sales_orders_idx`.

### 2.1. Creating the Table

```sql
CREATE TABLE sales_orders_idx (
    order_id BIGINT PRIMARY KEY,
    tenant_id INTEGER NOT NULL,
    customer_id INTEGER NOT NULL,
    external_ref TEXT NOT NULL,
    status TEXT NOT NULL
        CHECK (status IN ('NEW', 'PAID', 'CANCELLED')),
    ordered_at TIMESTAMPTZ NOT NULL,
    total_amount NUMERIC(12, 2) NOT NULL
        CHECK (total_amount >= 0)
);
```

In this table:

- `order_id` is a **table-wide unique technical key**. The primary key already has a supporting index for the constraint; there is no need to create a redundant single-column index on `order_id`.
- `tenant_id` distinguishes multiple tenants sharing the same table.
- `customer_id` identifies a customer belonging to a tenant.
- `external_ref` is the order code from the source system; codes can repeat **across tenants** but by business rule must be unique **within a tenant**.
- `status` has only three values.
- `ordered_at` is the order placement timestamp with time zone.
- `total_amount` is the order total amount.

### 2.2. Inserting 18 Orders

```sql
INSERT INTO sales_orders_idx
    (order_id, tenant_id, customer_id, external_ref,
     status, ordered_at, total_amount)
VALUES
    (1001, 1, 11, 'SHARED-001', 'PAID',
     TIMESTAMPTZ '2025-09-01 08:00:00+00', 120.00),
    (1002, 1, 11, 'T1-002', 'NEW',
     TIMESTAMPTZ '2025-09-01 09:00:00+00', 80.00),
    (1003, 1, 12, 'T1-003', 'PAID',
     TIMESTAMPTZ '2025-09-02 10:00:00+00', 90.00),
    (1004, 1, 11, 'T1-004', 'PAID',
     TIMESTAMPTZ '2025-09-03 08:00:00+00', 200.00),
    (1005, 1, 13, 'T1-005', 'CANCELLED',
     TIMESTAMPTZ '2025-09-04 09:00:00+00', 60.00),
    (1006, 1, 12, 'T1-006', 'PAID',
     TIMESTAMPTZ '2025-09-04 11:00:00+00', 180.00),
    (1007, 1, 11, 'T1-007', 'PAID',
     TIMESTAMPTZ '2025-09-05 12:00:00+00', 110.00),
    (1008, 1, 13, 'T1-008', 'NEW',
     TIMESTAMPTZ '2025-09-05 14:00:00+00', 40.00),

    (2001, 2, 21, 'SHARED-001', 'PAID',
     TIMESTAMPTZ '2025-09-01 08:30:00+00', 100.00),
    (2002, 2, 22, 'T2-002', 'NEW',
     TIMESTAMPTZ '2025-09-01 10:00:00+00', 50.00),
    (2003, 2, 21, 'T2-003', 'PAID',
     TIMESTAMPTZ '2025-09-02 08:30:00+00', 150.00),
    (2004, 2, 23, 'T2-004', 'PAID',
     TIMESTAMPTZ '2025-09-03 13:00:00+00', 75.00),
    (2005, 2, 23, 'T2-005', 'CANCELLED',
     TIMESTAMPTZ '2025-09-04 15:00:00+00', 40.00),
    (2006, 2, 22, 'T2-006', 'PAID',
     TIMESTAMPTZ '2025-09-05 08:00:00+00', 190.00),

    (3001, 3, 31, 'T3-001', 'PAID',
     TIMESTAMPTZ '2025-09-01 08:00:00+00', 70.00),
    (3002, 3, 32, 'T3-002', 'PAID',
     TIMESTAMPTZ '2025-09-02 15:00:00+00', 210.00),
    (3003, 3, 32, 'T3-003', 'NEW',
     TIMESTAMPTZ '2025-09-03 15:00:00+00', 20.00),
    (3004, 3, 31, 'T3-004', 'PAID',
     TIMESTAMPTZ '2025-09-05 15:00:00+00', 140.00);
```

The fixed dataset has:

| Tenant | Total Orders | PAID | NEW | CANCELLED |
|---:|---:|---:|---:|---:|
| 1 | 8 | 5 | 2 | 1 |
| 2 | 6 | 4 | 1 | 1 |
| 3 | 4 | 3 | 1 | 0 |
| **Total** | **18** | **12** | **4** | **2** |

With only **18 rows**, PostgreSQL may still pick `Seq Scan` even after an index is created, because reading a tiny table is very cheap. The following examples illustrate **index structures capable of supporting a query pattern on large datasets**, and **do not guarantee** that the optimizer will use the index on this small table.

### 2.3. Target Query

Suppose tenant 1's screen wants the **three newest PAID orders since 2025-09-03**:

```sql
SELECT
    order_id,
    tenant_id,
    status,
    ordered_at,
    total_amount
FROM sales_orders_idx
WHERE tenant_id = 1
  AND status = 'PAID'
  AND ordered_at >= TIMESTAMPTZ '2025-09-03 00:00:00+00'
ORDER BY ordered_at DESC, order_id DESC
LIMIT 3;
```

On the sample data, the result is:

| order_id | tenant_id | status | ordered_at (UTC) | total_amount |
|---:|---:|---|---|---:|
| 1007 | 1 | PAID | 2025-09-05 12:00 | 110.00 |
| 1006 | 1 | PAID | 2025-09-04 11:00 | 180.00 |
| 1004 | 1 | PAID | 2025-09-03 08:00 | 200.00 |

This is the running query used throughout the lesson to explain column order, equality filters, time ranges, sorting, and row limits.

## 3. CREATE INDEX on a Single Column

Basic PostgreSQL syntax:

```sql
CREATE INDEX index_name
ON table_name (column_name);
```

Example index for tenant lookup:

```sql
CREATE INDEX idx_orders_tenant
ON sales_orders_idx (tenant_id);
```

Or an index serving time-based filtering:

```sql
CREATE INDEX idx_orders_ordered_at
ON sales_orders_idx (ordered_at);
```

A B-tree index on `tenant_id` can support:

```sql
SELECT order_id, status
FROM sales_orders_idx
WHERE tenant_id = 2;
```

However, if tenant 2 accounts for most of the table, reading most of the data directly can still be cheaper than using an index and accessing the table repeatedly.

### 3.1. Index Names Should Clearly State Table and Keys

A simple convention:

```text
idx_<table>_<key1>_<key2>_...
```

Examples:

- `idx_orders_tenant`: `tenant_id` key.
- `idx_orders_tenant_status_time`: tenant, status, time keys.
- `uq_orders_tenant_ref`: unique index for tenant and external reference.

Naming helps maintenance, though it **does not directly affect filter logic**. Never name an index to imply uniqueness if it is not declared `UNIQUE`.

### 3.2. USING btree

PostgreSQL creates a B-tree by default when no index method is specified in common syntax:

```sql
CREATE INDEX idx_orders_status
ON sales_orders_idx USING btree (status);
```

B-tree is not the only type. PostgreSQL also has access methods such as GIN, GiST, BRIN, and hash for suitable query styles. This lesson focuses on **B-tree and composite indexes**, and does not assume B-tree usage rules apply unchanged to all other index structures.

### 3.3. IF NOT EXISTS

```sql
CREATE INDEX IF NOT EXISTS idx_orders_tenant
ON sales_orders_idx (tenant_id);
```

If an index with that name already exists, PostgreSQL can skip creation and emit a notice. **`IF NOT EXISTS` does not verify that the existing index has the exact desired definition**. An index with a matching name but different column order or conditions is still a deployment bug; manage schemas via migrations and inspect catalogs when appropriate.

## 4. Multi-Column CREATE INDEX: Composite Indexes

A multi-column index, also called a **composite/multicolumn index**, stores keys from multiple columns in **the declared order**.

```sql
CREATE INDEX idx_orders_tenant_status_time
ON sales_orders_idx (
    tenant_id,
    status,
    ordered_at DESC,
    order_id DESC
);
```

This index has four **key columns** in order:

1. `tenant_id`.
2. `status`.
3. `ordered_at` descending.
4. `order_id` descending.

### 4.1. Why Does Column Order Matter?

In a B-tree, key ordering can be pictured like a sorted directory:

```text
(tenant_id, status, ordered_at DESC, order_id DESC)

(1, CANCELLED, ...)
(1, NEW,       ...)
(1, PAID,      2025-09-05 12:00, 1007)
(1, PAID,      2025-09-04 11:00, 1006)
(1, PAID,      2025-09-03 08:00, 1004)
(1, PAID,      2025-09-02 10:00, 1003)
(1, PAID,      2025-09-01 08:00, 1001)
(2, CANCELLED, ...)
(2, NEW,       ...)
(2, PAID,      ...)
...
```

With `tenant_id = 1 AND status = 'PAID'`, the matching keys form a **contiguous range** in the index. Inside that range, `ordered_at DESC, order_id DESC` is already in the desired order.

That is why this index is especially suited for the query in Section 2.3: the first two columns match by equality; time follows with a range condition and order; the final key breaks ties among orders with identical timestamps.

### 4.2. Column Order Is Not Commutative

Compare:

```sql
-- Geared toward queries knowing tenant and status, wanting the newest timestamps.
CREATE INDEX idx_orders_tenant_status_time
ON sales_orders_idx (tenant_id, status, ordered_at DESC, order_id DESC);

-- Same columns, different key order.
CREATE INDEX idx_orders_time_tenant_status
ON sales_orders_idx (ordered_at DESC, tenant_id, status, order_id DESC);
```

In the second index, keys are organized by **time first**, so tenant 1 / PAID orders can be scattered across many time regions. It may be useful for a different query, such as "all newest orders system-wide", but lacks the same ability to isolate a tenant/status slice.

**Containing the same set of columns does not mean two indexes are equivalent.**

### 4.3. A Composite Index Differs from Multiple Single-Column Indexes

The commands:

```sql
CREATE INDEX idx_orders_tenant ON sales_orders_idx (tenant_id);
CREATE INDEX idx_orders_status ON sales_orders_idx (status);
CREATE INDEX idx_orders_time ON sales_orders_idx (ordered_at);
```

do not produce the same structure as:

```sql
CREATE INDEX idx_orders_tenant_status_time
ON sales_orders_idx (tenant_id, status, ordered_at DESC);
```

PostgreSQL can **combine multiple indexes** via bitmap scans in some queries, but that combination has its own overhead and does not automatically preserve the composite order needed for `ORDER BY ... LIMIT`. A well-chosen composite B-tree is sometimes more efficient; other times single-column indexes are more flexible across varied queries.

There is no rule requiring both sets of indexes. The choice depends on the **workload** and measured execution plans.

## 5. Leftmost Prefix Principle

With a multi-column B-tree index:

```sql
(tenant_id, status, ordered_at DESC, order_id DESC)
```

conditions constraining the **leftmost key columns** generally narrow the index range most effectively.

### 5.1. Condition Patterns

| Query Condition | Typical Suitability |
|---|---|
| `tenant_id = 1` | Uses the first prefix |
| `tenant_id = 1 AND status = 'PAID'` | Uses the first two key columns |
| `tenant_id = 1 AND status = 'PAID' AND ordered_at >= ...` | Uses two equality conditions, then time range |
| `tenant_id = 1 AND ordered_at >= ...` | Has tenant, but skips `status` in the middle; time struggles to form a single contiguous range in the index |
| `status = 'PAID'` | Does not constrain the leading column; generally unfavorable for prefix seeking |
| `ordered_at >= ...` | Skips the first two columns; this index is not a natural fit for system-wide time ranges |

Practical rule of thumb:

> **Equality columns on the left → range or sort columns next → trailing columns depending on the query.**

This is a **design heuristic**, not a law the optimizer always obeys rigidly. PostgreSQL and some DBMSs can consider techniques such as **skip scan**, partial/full index scans, bitmap index combinations, or table scans even when the leading column is unconstrained. Saying "a composite index can *never* be used if the leading column is missing" is overly absolute.

### 5.2. Two Equality Conditions Then a Range Condition

Query:

```sql
SELECT order_id, ordered_at
FROM sales_orders_idx
WHERE tenant_id = 1
  AND status = 'PAID'
  AND ordered_at >= TIMESTAMPTZ '2025-09-03 00:00:00+00'
ORDER BY ordered_at DESC, order_id DESC
LIMIT 3;
```

with index:

```sql
(tenant_id, status, ordered_at DESC, order_id DESC)
```

can help the optimizer:

1. Jump to the key region for tenant 1.
2. Within tenant 1, jump to the `PAID` group.
3. Traverse in descending timestamp order.
4. Only examine records meeting the time cutoff.
5. Stop early after three rows if the plan and conditions allow.

**A time range does not mean an index always handles everything in one single seek** in every DBMS. How `Index Cond` is represented and which keys bound vs. filter depend on the optimizer.

### 5.3. Columns After a Range Column Can Still Help

Suppose the index is:

```sql
(tenant_id, ordered_at, status)
```

and the query has:

```sql
WHERE tenant_id = 1
  AND ordered_at >= TIMESTAMPTZ '2025-09-01 00:00:00+00'
  AND status = 'PAID'
```

The `status` column sits **after a range condition** on `ordered_at`. In a B-tree, it usually **cannot narrow a single contiguous time range the way leading equality columns do**, yet it can still be checked within the index data or help reduce table reads, depending on the DBMS and plan.

Do not interpret the rule as "columns after a range are completely useless". More accurately: **scan-range narrowing effectiveness typically drops once a range key precedes trailing keys**.

### 5.4. The EQ – Range – Sort Priority Model

A starting approach for design:

1. Identify frequently occurring **equality** conditions.
2. Identify **range** or set-membership conditions.
3. Identify `ORDER BY` and `LIMIT`.
4. Identify returned columns to consider covering.
5. Measure with `EXPLAIN` on representative data.

For a workload with many query shapes, optimal column order may differ from "equality before range". For instance, you might prioritize an index on **time** if a dashboard mainly pulls the 20 newest orders globally, even if a tenant filter appears occasionally. Do not optimize one query at the expense of slowing down the entire workload.

## 6. Composite Indexes and ORDER BY

B-tree indexes are sorted by key. If the query's sort order aligns with the index order **after prefix constraints**, the database can avoid or reduce a separate `Sort` step.

### 6.1. Using the Same Index for Filtering and Sorting

```sql
CREATE INDEX idx_orders_tenant_status_time
ON sales_orders_idx (
    tenant_id,
    status,
    ordered_at DESC,
    order_id DESC
);
```

With:

```sql
WHERE tenant_id = 1
  AND status = 'PAID'
ORDER BY ordered_at DESC, order_id DESC
LIMIT 3
```

the first two columns are pinned; the remaining keys are already in the required return order.

### 6.2. Omitting a Middle Column Can Break Global Ordering

Suppose the query is:

```sql
SELECT order_id, status, ordered_at
FROM sales_orders_idx
WHERE tenant_id = 1
ORDER BY ordered_at DESC, order_id DESC
LIMIT 3;
```

If only the index:

```sql
(tenant_id, status, ordered_at DESC, order_id DESC)
```

exists, then within tenant 1 rows are grouped by **status first**, and by time **within each status**. Yet the query wants **descending time across all statuses**. Thus, the index does not naturally provide the required global ordering.

A more suitable index:

```sql
CREATE INDEX idx_orders_tenant_time
ON sales_orders_idx (
    tenant_id,
    ordered_at DESC,
    order_id DESC
);
```

This index serves "a tenant's newest orders **regardless of status**".

**Do not confuse:** Both indexes contain `tenant_id` and `ordered_at`, but having `status` **in between** in the first index changes the ordering semantics.

### 6.3. ASC, DESC, and Index Scan Direction

PostgreSQL example:

```sql
CREATE INDEX idx_orders_tenant_time
ON sales_orders_idx (
    tenant_id ASC,
    ordered_at DESC,
    order_id DESC
);
```

B-trees can be scanned forward or backward, so wanting `DESC` does not always require a separate index from `ASC`. However, for **multi-column indexes with mixed directions**, patterns like:

```sql
ORDER BY a ASC, b DESC
```

and:

```sql
ORDER BY a ASC, b ASC
```

cannot always be satisfied by the same index using a single scan direction. Especially when both `a` and `b` must be ordered in the output, check key directions and the execution plan.

### 6.4. NULLS FIRST/LAST and Collation

If a sort column allows `NULL`, ordering also depends on rules like:

```sql
ORDER BY ranked_at DESC NULLS LAST
```

In PostgreSQL, `DESC` places `NULL` first by default, so `NULLS LAST` has clear meaning. An index can declare:

```sql
-- Illustrative on another table with a nullable ranked_at column.
CREATE INDEX idx_example_ranked_at
ON example_table (ranked_at DESC NULLS LAST);
```

This snippet is a **syntax example**, not for running against `sales_orders_idx` because that table has no `ranked_at` column. Text sorting also depends on collation. When migrating DBMSs or changing collations, comparisons and index compatibility with `ORDER BY` can change.

### 6.5. Having an Index Does Not Mean SELECT Results Auto-Sort

Even when the optimizer uses a sorted index, the statement:

```sql
SELECT * FROM sales_orders_idx WHERE tenant_id = 1;
```

**does not guarantee display order** because it lacks a top-level `ORDER BY`. The optimizer may choose a table scan, bitmap heap scan, parallel scan, or another plan. To guarantee output order, **write `ORDER BY` explicitly**, never relying on storage order or index order.

## 7. Multiple Queries, Multiple Column Order Choices

Consider four screens:

| Screen | Core SQL | Candidate Index |
|---|---|---|
| A. Tenant's newest PAID orders | `tenant_id=? AND status='PAID' ORDER BY ordered_at DESC` | `(tenant_id,status,ordered_at DESC,order_id DESC)` |
| B. Tenant's newest orders, all statuses | `tenant_id=? ORDER BY ordered_at DESC` | `(tenant_id,ordered_at DESC,order_id DESC)` |
| C. Orders for one customer in a tenant | `tenant_id=? AND customer_id=? ORDER BY ordered_at DESC` | `(tenant_id,customer_id,ordered_at DESC,order_id DESC)` |
| D. System-wide newest orders | `ORDER BY ordered_at DESC` | `(ordered_at DESC,order_id DESC)` |

No single composite index defaults to optimizing all four. Before creating indexes, decide:

- Which screens run most often and consume the most time?
- How selective are tenant, status, and customer?
- Do the queries need to return many columns?
- What is the write frequency?
- Do existing indexes already serve part of the demand?

### 7.1. Should the "Most Selective" Column Always Come First?

Common advice says to place the column with the **most distinct values** first. That can help in some situations, but it is not a sufficient rule for designing composite indexes.

Example:

```sql
WHERE tenant_id = 1
  AND status = 'PAID'
```

If both conditions are **equality** and always appear together, both `(tenant_id,status)` and `(status,tenant_id)` can isolate the matching key region. However:

- `(tenant_id,status)` also supports queries filtering **only by tenant** better.
- `(status,tenant_id)` also supports queries filtering **only by status** better.
- Data distribution, tenant isolation patterns, actual queries, and `ORDER BY` needs determine which order is more useful.

Therefore, prioritize **real query patterns and prefix reuse**, rather than using a single cardinality metric to dictate every design.

### 7.2. Low-Cardinality Columns Are Not Automatically Useless

`status` has only three values, so a single-column index `(status)` might not help if nearly all rows are `PAID`. Yet in a composite index:

```sql
(tenant_id, status, ordered_at DESC)
```

`status` can be very useful because it creates a dedicated key region for `PAID` within **each tenant** and helps retrieve the newest rows after equality filters.

Saying "a low-cardinality status column should never be put in an index" is wrong.

## 8. Multi-Column CREATE UNIQUE INDEX

A **`UNIQUE`** index is not merely an optimization hint: it also **enforces a no-duplicate-keys rule** over the declared columns, with `NULL` handling details varying by DBMS.

In the sample data, `external_ref` can be identical across two tenants:

```text
tenant 1, external_ref = SHARED-001 -> order 1001
tenant 2, external_ref = SHARED-001 -> order 2001
```

Therefore you should **not** do:

```sql
-- Violates business rule by forbidding duplicate external_ref across tenants.
CREATE UNIQUE INDEX uq_orders_ref
ON sales_orders_idx (external_ref);
```

It would conflict with the sample data and violate the stated rule.

### 8.1. Unique Index Scoped by Tenant and Source Reference

```sql
CREATE UNIQUE INDEX uq_orders_tenant_ref
ON sales_orders_idx (tenant_id, external_ref);
```

It permits:

```text
(1, SHARED-001)
(2, SHARED-001)
```

while forbidding **two rows with the same `(tenant_id, external_ref)` pair**, such as two distinct orders both carrying `(1, T1-003)`.

### 8.2. Multi-Column UNIQUE Does Not Mean Each Column Is Unique

With `UNIQUE(tenant_id, external_ref)`:

- One `tenant_id` can appear in thousands of orders.
- One `external_ref` can appear across multiple tenants.
- The **pair of values** must be unique under the rule.

This is a very common pattern in multi-tenant systems: enforcing a business key within an organization/branch/warehouse scope rather than across the entire database.

### 8.3. UNIQUE and NULL

In standard PostgreSQL, unique indexes by default treat `NULL` values as **distinct** for uniqueness checks, so multiple rows with `NULL` in key columns may still be allowed. PostgreSQL 15+ provides the `NULLS NOT DISTINCT` option to adjust this behavior.

The sample table uses `external_ref TEXT NOT NULL`, so `NULL` does not occur. On other DBMSs, unique rules with `NULL` can differ. Do not rely on a blanket assumption that "a unique index forbids all duplicate NULLs" when designing across multiple DBMSs.

### 8.4. Unique Index vs. Unique Constraint

In PostgreSQL, you can create a table constraint:

```sql
ALTER TABLE sales_orders_idx
ADD CONSTRAINT uq_orders_tenant_ref_constraint
UNIQUE (tenant_id, external_ref);
```

This statement expresses an **integrity rule at the schema level**, and PostgreSQL creates a supporting index structure. Do not inadvertently create both an identical unique index and unique constraint, as that causes redundant overhead.

If you need to drop an index that **backs a PRIMARY KEY or UNIQUE constraint**, you cannot treat it like an ordinary auxiliary performance index. A simple `DROP INDEX` may be rejected due to constraint dependencies; changing a constraint requires a controlled migration rather than arbitrarily dropping constraints to "optimize speed".

## 9. Partial / Filtered Indexes

If most queries only care about paid orders, PostgreSQL can create an index **only on rows satisfying a condition**:

```sql
CREATE INDEX idx_orders_paid_tenant_time
ON sales_orders_idx (
    tenant_id,
    ordered_at DESC,
    order_id DESC
)
WHERE status = 'PAID';
```

Only rows with `status = 'PAID'` are included in this index structure. It can be **smaller** than an index covering all statuses and is useful for:

```sql
SELECT order_id, ordered_at
FROM sales_orders_idx
WHERE tenant_id = 1
  AND status = 'PAID'
ORDER BY ordered_at DESC, order_id DESC
LIMIT 3;
```

### 9.1. The status Column Does Not Necessarily Have to Be a Key

In the index above:

```sql
ON (tenant_id, ordered_at DESC, order_id DESC)
WHERE status = 'PAID'
```

`status` is not a key column, yet the **partial index predicate** guarantees all rows inside the index are PAID. Hence, for queries filtering exclusively on PAID, the index both satisfies the business filter and provides ordering by tenant/time.

### 9.2. The Query Planner Must Recognize the Matching Condition

To use a partial index, the optimizer must be able to infer from the query conditions that the needed rows lie within the **set covered by the index predicate**.

For example, `WHERE status = 'PAID'` matches clearly. However, with a prepared statement:

```sql
WHERE status = $1
```

when generating a **generic plan** with an unknown parameter value, the optimizer cannot always prove `$1` will always be `'PAID'`. In that case, the partial index may not be chosen even if the application usually passes `'PAID'`.

Do not conclude "the index is broken" just because a prepared query does not use it. Inspect the actual plan and how PostgreSQL plans parameterized queries.

### 9.3. Partial Indexes Are Not Always Better

If an application also runs many queries for `NEW`, `CANCELLED`, or all orders, a `WHERE status = 'PAID'` index will not serve every screen. You may need another general index or accept table scans for infrequent queries.

In SQL Server, the closely corresponding concept is a **filtered index**. MySQL does not directly support PostgreSQL-style `CREATE INDEX ... WHERE predicate` syntax; SQLite supports partial indexes; Oracle has different techniques depending on version and design.

## 10. Expression / Function-Based Indexes

The query:

```sql
WHERE LOWER(email) = 'an@example.com'
```

will not necessarily make effective use of a standard B-tree index on the `email` column, because the query filters on the **value after calling `LOWER`**, rather than the raw stored value.

### 10.1. PostgreSQL Example

Suppose you have a table:

```sql
CREATE TABLE customer_email_idx (
    customer_id BIGINT PRIMARY KEY,
    email TEXT NOT NULL
);

INSERT INTO customer_email_idx (customer_id, email)
VALUES
    (1, 'An@Example.com'),
    (2, 'binh@example.com'),
    (3, 'chi@example.com');
```

Create an index on the expression:

```sql
CREATE INDEX idx_customer_email_lower
ON customer_email_idx (LOWER(email));
```

The query:

```sql
SELECT customer_id, email
FROM customer_email_idx
WHERE LOWER(email) = 'an@example.com';
```

can leverage the matching expression index if the optimizer estimates it is beneficial.

### 10.2. The Expression Must Match Query Semantics

An index on `LOWER(email)` does not automatically accelerate every string search:

- `email = 'An@Example.com'` is a different comparison.
- `LOWER(TRIM(email)) = ...` adds whitespace trimming; it may require the corresponding index expression.
- `LIKE '%example.com'` with a leading `%` usually does not leverage a regular B-tree for prefix lookup.
- Case folding and string ordering depend on collation.

In PostgreSQL, `LIKE 'abc%'` may require specific collation/operator class settings or specialized indexes to achieve expected performance. Do not assume simply creating `INDEX(email)` speeds up all `LIKE` and regex patterns.

### 10.3. Do Not Overuse Expression Indexes

Every time a row is inserted or a value affecting the expression changes, the database may have to compute and maintain the index key. Only use them when the transformed expression is queried frequently and provides substantial benefit relative to write and storage overhead.

## 11. Covering Indexes and INCLUDE

A query needs to locate matching rows **and return certain columns**. If all required columns exist in the index, some DBMSs can perform an **index-only scan / covering access** under suitable conditions.

### 11.1. PostgreSQL INCLUDE

Suppose a frequent query is:

```sql
SELECT order_id, ordered_at, total_amount
FROM sales_orders_idx
WHERE tenant_id = 1
  AND status = 'PAID'
ORDER BY ordered_at DESC, order_id DESC
LIMIT 3;
```

A candidate index:

```sql
CREATE INDEX idx_orders_tenant_status_time_inc
ON sales_orders_idx (
    tenant_id,
    status,
    ordered_at DESC,
    order_id DESC
)
INCLUDE (total_amount);
```

The difference:

- `tenant_id, status, ordered_at, order_id` are **key columns**: they participate in B-tree ordering and can support filtering/sorting.
- `total_amount` is an **included column**: stored to serve data retrieval, **does not participate in key order**, and is not used as a key column for value range searches.

Therefore, `INCLUDE(total_amount)` **is not the same** as placing `total_amount` at the start or end of the key list to alter sorting.

### 11.2. Index-Only Scan Is Not Guaranteed

PostgreSQL uses MVCC. To avoid reading the table during an index-only scan, it must still verify row **visibility**, usually relying on the **visibility map**. If table pages are not marked all-visible, PostgreSQL may still have to visit the heap to check visibility.

Therefore:

> Having all required columns in the index is a **supporting condition**, not a promise that the query will definitely avoid reading the table.

Index-only scans are not guaranteed to be cheapest either: included columns enlarge the index, increasing write, cache, and maintenance costs. On heavily updated tables, gains may fall short of expectations.

### 11.3. INCLUDE Differs from Unique Keys

When creating a **unique index** with `INCLUDE`, uniqueness is evaluated over the **key columns**, not the included columns. Do not use `INCLUDE` to add a column to a unique business key while expecting uniqueness semantics to cover it.

### 11.4. Dialect Differences

SQL Server also has `INCLUDE` on certain nonclustered index types. PostgreSQL supports `INCLUDE` for B-trees and other index methods that support it. MySQL and SQLite do not provide a general equivalent `INCLUDE (...)` syntax in standard `CREATE INDEX`; choose designs fitting each DBMS.

## 12. DROP INDEX: Removing the Index Structure, Not Table Data

In PostgreSQL:

```sql
DROP INDEX idx_orders_tenant;
```

This statement removes the **index** `idx_orders_tenant`. The rows in `sales_orders_idx` remain intact; queries still return accurate results unless something specifically depended on that index object.

### 12.1. Why Run DROP INDEX?

Common reasons:

- The index is no longer used by the current workload.
- Two indexes duplicate/overlap in functionality and maintenance cost outweighs benefit.
- An old index no longer fits after changing column order or query patterns.
- An index is very large without delivering proportional value.
- An invalid/failed index left over from an incomplete build needs cleanup.

**Do not** conclude an index is useless just because one `EXPLAIN` on a small table did not use it. It may serve other queries, data constraints, maintenance operations, or a different window in the load cycle.

### 12.2. DROP INDEX IF EXISTS

```sql
DROP INDEX IF EXISTS idx_orders_tenant;
```

If the index does not exist, PostgreSQL emits a notice and skips the "not found" error. This is helpful in carefully designed migrations, but **does not replace verifying the exact index and schema**.

In multi-schema environments, the name may need schema qualification:

```sql
DROP INDEX IF EXISTS public.idx_orders_tenant;
```

Use this example only if the index resides in the `public` schema. Do not guess the schema solely from the table name.

### 12.3. DROP INDEX Is Not DROP TABLE

| Command | Primary Effect |
|---|---|
| `DROP INDEX index_name` | Removes the index structure |
| `DROP TABLE table_name` | Removes the table and its data per DBMS rules |
| `DELETE FROM table WHERE ...` | Deletes rows matching the condition |
| `TRUNCATE TABLE ...` | Removes all rows in the table per its own semantics |

Do not confuse these commands. `DROP INDEX` does not lose data rows, though it can make queries **significantly slower** or affect uniqueness if the index enforces a constraint that cannot be dropped independently.

### 12.4. Constraint-Backing Indexes Have Dependencies

In PostgreSQL, an index automatically backing a `PRIMARY KEY` or `UNIQUE constraint` has a dependency on that constraint. The statement:

```sql
DROP INDEX sales_orders_idx_pkey;
```

may be rejected because the index backs the primary key. **Do not casually use `CASCADE`** to force deletion; it can cascade into dropping critical constraints or dependent objects.

Changing constraint design requires a planned migration, not lumping it into routine "index cleanup".

## 13. PostgreSQL: CREATE INDEX CONCURRENTLY and DROP INDEX CONCURRENTLY

Creating or dropping an index on a table actively serving application traffic can affect write transactions.

### 13.1. Standard CREATE INDEX

```sql
CREATE INDEX idx_orders_customer_time
ON sales_orders_idx (
    tenant_id,
    customer_id,
    ordered_at DESC,
    order_id DESC
);
```

On a large table receiving continuous writes, a standard index build can **block certain write operations** during creation. Exact lock modes and wait behavior depend on the DBMS, version, and build method.

### 13.2. CREATE INDEX CONCURRENTLY

PostgreSQL supports:

```sql
CREATE INDEX CONCURRENTLY idx_orders_customer_time
ON sales_orders_idx (
    tenant_id,
    customer_id,
    ordered_at DESC,
    order_id DESC
);
```

The goal of `CONCURRENTLY` is to build the index with **less disruption to normal write operations** compared to a standard build. However:

- It may require multiple table scans and take longer.
- It must still coordinate with running transactions and has waiting phases.
- It consumes I/O, CPU, and storage resources.
- It has restrictions when building indexes on partitioned tables or under special states.
- If the build fails, it can leave behind an **invalid index** that must be inspected and handled.

**Important syntax constraint:** `CREATE INDEX CONCURRENTLY` **cannot run inside an explicit transaction block** in PostgreSQL.

```sql
-- INVALID in PostgreSQL:
BEGIN;
CREATE INDEX CONCURRENTLY idx_orders_customer_time
ON sales_orders_idx (tenant_id, customer_id, ordered_at);
COMMIT;
```

This also matters for **migration frameworks** that wrap every DDL step in a transaction by default; you must configure the migration step to run outside a transaction block when using `CONCURRENTLY`.

### 13.3. DROP INDEX CONCURRENTLY

PostgreSQL provides:

```sql
DROP INDEX CONCURRENTLY IF EXISTS idx_orders_customer_time;
```

This command aims to reduce access disruption compared to a standard drop under supported conditions. It also has limitations:

- Cannot run inside an explicit transaction block.
- Cannot be used with `CASCADE` in this option's standard syntax.
- Must not be used arbitrarily to remove constraint-backing indexes.
- Requires consideration of running transactions and dependent objects.

Do not treat `CONCURRENTLY` as "zero locks, zero waits, zero risk"; it **reduces certain disruptions**, rather than eliminating deployment costs altogether.

### 13.4. When Should You Use Standard CREATE INDEX?

On small tables, development environments, or controlled maintenance windows, standard `CREATE INDEX` can be simpler and faster. On large production tables serving continuous writes, `CONCURRENTLY` is often worth considering, provided load and failure handling are evaluated.

## 14. Reading Query Plans with EXPLAIN

`CREATE INDEX` only creates an **option** for the optimizer; it does not force the optimizer to use it.

### 14.1. EXPLAIN Inspects the Plan Only

In PostgreSQL:

```sql
EXPLAIN
SELECT order_id, ordered_at
FROM sales_orders_idx
WHERE tenant_id = 1
  AND status = 'PAID'
ORDER BY ordered_at DESC, order_id DESC
LIMIT 3;
```

`EXPLAIN` returns the estimated plan. Common plan nodes include:

| Plan Node | General Meaning |
|---|---|
| `Seq Scan` | Reads table data sequentially |
| `Index Scan` | Uses an index to locate rows and may read the table |
| `Index Only Scan` | Potentially returns data from the index, though heap visibility checks may still occur |
| `Bitmap Index Scan` + `Bitmap Heap Scan` | Collects row locations via indexes then reads required table pages |
| `Sort` | Sorts data as requested |
| `Limit` | Caps the number of output rows |
| `Nested Loop`, `Hash Join`, `Merge Join` | Table join strategies that appear in multi-table queries |

With a suitable composite index and enough data, the plan **might** show `Index Scan` with `Limit` and no separate `Sort`. Yet on this lesson's 18-row table, `Seq Scan` plus `Sort` can be completely reasonable.

### 14.2. EXPLAIN ANALYZE Measures Real Execution

Plain `EXPLAIN` mainly displays **estimates**; whereas:

```sql
EXPLAIN (ANALYZE, BUFFERS)
SELECT order_id, ordered_at
FROM sales_orders_idx
WHERE tenant_id = 1
  AND status = 'PAID'
ORDER BY ordered_at DESC, order_id DESC
LIMIT 3;
```

actually executes the query and records measured metrics such as timing, actual row counts, buffers, and loop counts. When reading:

- Estimated `rows` differing widely from `actual rows` can point to statistics/distribution issues.
- `Buffers` shows recorded buffer activity, not just a single "speed" number.
- `Sort` can consume memory or disk I/O depending on size.
- An index can help reduce execution time or I/O reads, though it is not guaranteed to be chosen.

**Warning:** `EXPLAIN ANALYZE` **actually runs the statement**. With `UPDATE`, `DELETE`, or `INSERT`, it can modify real data. Do not run DML analysis on production without controlling transactions and consequences; even with rollback, out-of-transaction side effects must be considered.

### 14.3. Optimizer Statistics

PostgreSQL has:

```sql
ANALYZE sales_orders_idx;
```

to collect/update statistics so the optimizer can estimate distributions and row counts. Creating an index does not automatically guarantee column statistics and correlations are sufficient to pick good plans.

When data changes substantially or distributions skew across tenants, statistics and estimates can heavily impact index usage.

### 14.4. Do Not "Prove" an Index Is Good with a Single EXPLAIN

A solid evaluation typically checks:

1. Real queries with representative parameters.
2. Row counts, tenant/status skew, and real selectivity.
3. Plans and timings before/after changing indexes.
4. INSERT/UPDATE/DELETE costs and index size.
5. Impact on other queries.
6. Concurrency load and cache state under realistic conditions.

Do not try to force the optimizer to use an index just because you spent effort creating it; the goal is **better overall time and cost**, not "the plan must say Index Scan".

## 15. Indexes and JOIN

In a `JOIN`, a table may need to quickly look up related rows by foreign key or business key.

Suppose there is a customers table:

```sql
CREATE TABLE customers_index_lab (
    tenant_id INTEGER NOT NULL,
    customer_id INTEGER NOT NULL,
    customer_name TEXT NOT NULL,
    PRIMARY KEY (tenant_id, customer_id)
);
```

This table has a composite key `(tenant_id,customer_id)`. When reporting orders per customer:

```sql
SELECT
    c.customer_name,
    o.order_id,
    o.ordered_at
FROM customers_index_lab AS c
JOIN sales_orders_idx AS o
    ON o.tenant_id = c.tenant_id
   AND o.customer_id = c.customer_id
WHERE c.tenant_id = 1
  AND c.customer_id = 11
ORDER BY o.ordered_at DESC, o.order_id DESC;
```

An index on the orders table such as:

```sql
CREATE INDEX idx_orders_customer_time
ON sales_orders_idx (
    tenant_id,
    customer_id,
    ordered_at DESC,
    order_id DESC
);
```

can help locate a customer's orders and return them newest first.

### 15.1. Foreign Keys and Indexes Are Not the Same Thing

In PostgreSQL, a `FOREIGN KEY` **does not automatically create an index on all referencing foreign key columns on the child table**. Depending on workload, you may need a child-side index to:

- Locate child rows when querying by parent key.
- Support checking cascade/referential impact when deleting/updating parent keys.
- Reduce cost for certain JOINs.

However, not every foreign key needs its own standalone index in every design. If a composite index already has the right prefix, it may already cover the need; adding a redundant single-column index adds write cost.

### 15.2. Indexes Do Not Dictate the Entire JOIN Plan

The optimizer can choose **nested loop**, **hash join**, or **merge join** depending on sizes and conditions. A query joining two large tables to read most of the data will sometimes run faster with a hash join and table scans than row-by-row index lookups.

Do not assume "having an index means the JOIN must be a nested loop" or "a JOIN not using an index means an index is missing".

## 16. Index Costs and Signs of Overuse

Indexes improve read paths for **some queries**, at a cost to other operations.

### 16.1. Storage Cost

Every index occupies disk space and buffer cache. An index with many key columns, long text columns, or many `INCLUDE` columns is generally larger than a narrow index on compact keys.

### 16.2. Write Cost

When inserting an order:

```sql
INSERT INTO sales_orders_idx (...)
VALUES (...);
```

the database must update associated indexes alongside the table.

When updating `status`, `ordered_at`, or indexed columns:

```sql
UPDATE sales_orders_idx
SET status = 'PAID'
WHERE order_id = 1002;
```

the change may require maintaining the affected indexes. PostgreSQL also has update optimizations like **HOT updates** under specific conditions; adding an index on a frequently updated column can reduce opportunities for that optimization.

### 16.3. Overlapping Indexes

Suppose you already have:

```sql
CREATE INDEX idx_orders_tenant
ON sales_orders_idx (tenant_id);

CREATE INDEX idx_orders_tenant_status
ON sales_orders_idx (tenant_id, status);
```

The second index has the **`tenant_id` prefix**, so it can serve many tenant-only queries that the first index serves. Yet the single-column index is not automatically redundant: it is smaller, can save I/O for certain workloads, and optimizer choices may differ.

Before removing an index, evaluate:

- Queries and usage frequency over a representative period.
- Size and maintenance overhead.
- Ability to serve `ORDER BY`/covering and other conditions.
- Measured before/after timings in a proper test.
- Whether the index backs a constraint.

Do not drop an index solely because it shares **the same leading column**.

### 16.4. Avoid Uncontrolled "One Index Per Query"

If an application has hundreds of queries, creating a dedicated composite index for each one can:

- Increase write latency.
- Consume buffer cache and disk space.
- Complicate migrations and maintenance.
- Make plan selection less predictable.

Instead, group queries sharing **common filter/sort prefixes**, find a few indexes that serve critical paths well, and measure overall impact.

## 17. Syntax Across DBMSs

Multi-column index concepts appear widely, but creation/deletion syntax and extra features are not uniform.

### 17.1. PostgreSQL

```sql
-- Standard composite index:
CREATE INDEX idx_orders_tenant_status_time
ON sales_orders_idx (
    tenant_id,
    status,
    ordered_at DESC,
    order_id DESC
);

-- Unique index on key pair:
CREATE UNIQUE INDEX uq_orders_tenant_ref
ON sales_orders_idx (tenant_id, external_ref);

-- Partial index:
CREATE INDEX idx_orders_paid_time
ON sales_orders_idx (tenant_id, ordered_at DESC)
WHERE status = 'PAID';

-- Drop:
DROP INDEX IF EXISTS idx_orders_paid_time;
```

PostgreSQL supports `CONCURRENTLY` for more online index creation/deletion scenarios, `INCLUDE`, expression indexes, and multiple access methods. `DROP INDEX` takes the index name, **without** appending `ON table_name` as MySQL does.

### 17.2. MySQL / InnoDB

```sql
-- MySQL:
CREATE INDEX idx_orders_tenant_status_time
ON sales_orders_idx (
    tenant_id,
    status,
    ordered_at DESC,
    order_id DESC
);

-- Dropping an index must specify the table:
DROP INDEX idx_orders_tenant_status_time
ON sales_orders_idx;
```

MySQL also has:

```sql
ALTER TABLE sales_orders_idx
DROP INDEX idx_orders_tenant_status_time;
```

Key points to note:

- In InnoDB, the **PRIMARY KEY** is tied to clustered organization; secondary indexes store key information to locate rows. Index design therefore carries different costs/characteristics than PostgreSQL.
- MySQL 8.0 supports **descending index key parts** depending on version/engine; do not assume older versions handle `DESC` identically.
- Online index creation/deletion and locking use different DDL options such as `ALGORITHM`/`LOCK` depending on version and operation, **not PostgreSQL's `CONCURRENTLY`**.
- Function-based indexing, generated columns, and prefix length limits on strings depend on version/charset/engine.
- PostgreSQL's `CREATE INDEX ... WHERE status = 'PAID'` syntax **does not** translate verbatim to MySQL.

In MySQL, plans can be inspected with:

```sql
EXPLAIN
SELECT order_id
FROM sales_orders_idx
WHERE tenant_id = 1
  AND status = 'PAID';
```

### 17.3. SQL Server

```sql
-- SQL Server:
CREATE NONCLUSTERED INDEX idx_orders_tenant_status_time
ON dbo.sales_orders_idx (
    tenant_id,
    status,
    ordered_at DESC,
    order_id DESC
)
INCLUDE (total_amount);
```

SQL Server distinguishes **clustered indexes** and **nonclustered indexes** in a fundamental way: the clustered index defines how the table's data rows are organized by key, while nonclustered indexes are secondary lookup structures. Do not equate them with PostgreSQL secondary B-tree indexes just because key names look similar.

Dropping a non-constraint index:

```sql
DROP INDEX idx_orders_tenant_status_time
ON dbo.sales_orders_idx;
```

A filtered index in SQL Server looks like:

```sql
CREATE NONCLUSTERED INDEX idx_orders_paid
ON dbo.sales_orders_idx (tenant_id, ordered_at DESC)
WHERE status = 'PAID';
```

Options such as `ONLINE = ON` for index creation/rebuilds depend on version, edition, index type, and operation. **There is no guarantee every index operation can run online**.

Execution plans can be inspected using **Actual/Estimated Execution Plan** or corresponding tools; operator names and metrics differ from PostgreSQL.

### 17.4. SQLite

```sql
-- SQLite:
CREATE INDEX IF NOT EXISTS idx_orders_tenant_status_time
ON sales_orders_idx (
    tenant_id,
    status,
    ordered_at DESC,
    order_id DESC
);

DROP INDEX IF EXISTS idx_orders_tenant_status_time;
```

SQLite supports **multi-column indexes**, expression indexes, and partial indexes in versions supporting those features:

```sql
CREATE INDEX idx_orders_paid
ON sales_orders_idx (tenant_id, ordered_at DESC)
WHERE status = 'PAID';
```

In SQLite, data types, collations, matching rules, and query optimization differ; do not impose every PostgreSQL detail onto it.

Inspecting a plan:

```sql
EXPLAIN QUERY PLAN
SELECT order_id
FROM sales_orders_idx
WHERE tenant_id = 1
  AND status = 'PAID';
```

SQLite's `EXPLAIN QUERY PLAN` has its own format and lacks PostgreSQL options/operators such as `BUFFERS`.

### 17.5. Oracle Database

```sql
-- Oracle:
CREATE INDEX idx_orders_tenant_status_time
ON sales_orders_idx (
    tenant_id,
    status,
    ordered_at DESC,
    order_id DESC
);

DROP INDEX idx_orders_tenant_status_time;
```

Oracle has B-tree composite indexes, function-based indexes, index-organized tables, bitmap indexes, and online options depending on version. A bitmap index can help in some low-update analytical warehouses, but should not be used as a default substitute for B-trees in high-concurrency OLTP workloads.

Oracle provides execution plan tools such as `EXPLAIN PLAN` and `DBMS_XPLAN`, whose presentation differs from PostgreSQL.

### 17.6. Quick Comparison Table

| Need | PostgreSQL | MySQL | SQL Server | SQLite | Oracle |
|---|---|---|---|---|---|
| Composite index | `CREATE INDEX ... ON t(a,b)` | Similar | `CREATE INDEX ... ON dbo.t(a,b)` | Similar | Similar |
| Drop index | `DROP INDEX idx` | `DROP INDEX idx ON t` | `DROP INDEX idx ON dbo.t` | `DROP INDEX idx` | `DROP INDEX idx` |
| Descending key | Supported | MySQL 8.0+/suitable engine | Supported | Supported | Supported |
| Partial/filtered index | `WHERE predicate` | No direct equivalent syntax | Filtered index `WHERE` | Partial index `WHERE` | Requires other techniques/features |
| Included columns | `INCLUDE` | No common equivalent syntax | `INCLUDE` | No equivalent syntax | Different mechanism by version |
| Expression index | Supported | By version/engine | Computed column/index or equivalent | Supported | Function-based index |
| Reduced write-blocking | `CONCURRENTLY` | Online DDL options | `ONLINE` and other options | Own transaction locking model | Online index options |
| Inspect plan | `EXPLAIN` | `EXPLAIN` | Execution Plan | `EXPLAIN QUERY PLAN` | `EXPLAIN PLAN`/`DBMS_XPLAN` |

When porting SQL, verify the **exact DBMS, version, and index type**. An option sharing the same name does not necessarily provide the same locking level, `NULL` semantics, or cost profile.

## 18. Workflow for Designing and Managing Indexes

Instead of creating an index the moment you spot a slow query, follow a structured process:

### Step 1 — Identify the Query and Goal

Example:

> Return the three newest PAID orders for a tenant within a date range. The query runs thousands of times per minute; low latency is required.

Record `WHERE`, `JOIN`, `ORDER BY`, `LIMIT`, and returned columns.

### Step 2 — Identify Keys and Distributions

Check how many orders a tenant has, how common each status is, whether time ranges are usually wide or narrow, and how many writes per second the table receives.

### Step 3 — Propose Key Order

For the query:

```sql
WHERE tenant_id = ?
  AND status = 'PAID'
  AND ordered_at >= ?
ORDER BY ordered_at DESC, order_id DESC
LIMIT 3
```

reasonable candidates:

```sql
(tenant_id, status, ordered_at DESC, order_id DESC)
```

or a partial index containing only PAID rows:

```sql
(tenant_id, ordered_at DESC, order_id DESC)
WHERE status = 'PAID'
```

### Step 4 — Review Existing Indexes

Check primary keys, unique indexes, overlapping prefixes, and indexes serving other queries. Avoid creating redundant indexes simply because you forgot the existing schema.

### Step 5 — Measure Before Changing

Check plans and timings on sufficiently large data, row counts flowing through each step, table reads, sort overhead, and write load. An 18-row table only illustrates SQL mechanics, not production performance.

### Step 6 — Create/Modify Indexes via Approved Workflow

Choose standard vs. online/concurrent creation appropriately. Account for locks, build duration, resources, and handling invalid indexes if a build fails.

### Step 7 — Measure After Changing

Verify the target query, other queries, and write costs. If benefits are too small or write load spikes significantly, consider adjusting.

### Step 8 — Drop Old Indexes Safely

Drop only after confirming an index is no longer needed by the workload or constraints, with a rollback plan if performance degrades. Verify the exact name and schema, and avoid unnecessary `CASCADE`.

## 19. Common Mistakes

### Mistake 1 — Thinking Composite Index Column Order Doesn't Matter

`(tenant_id,status,ordered_at)` and `(ordered_at,status,tenant_id)` differ sharply in key ranges and sort order. Design them around `WHERE` and `ORDER BY`.

### Mistake 2 — Claiming a Composite Index Is Never Used Without the Leading Column

The leftmost prefix rule is an important heuristic, yet optimizers can use skip scans, bitmap combinations, or index scans in other ways. Do not turn a heuristic into an absolute claim.

### Mistake 3 — Believing Columns After a Range Condition Are Completely Useless

Trailing columns can still assist with in-index filtering, covering, or ordering within narrow ranges; they just generally do not restrict scan bounds as strongly as leading equality columns.

### Mistake 4 — Creating Single Indexes and Assuming They Equal One Composite Index

Index intersection can happen, but its cost and ability to preserve order differ from a composite index. Do not assume three single-column indexes replace a three-column B-tree.

### Mistake 5 — Putting status in the Middle While Expecting Global Tenant Time Sort

`(tenant_id,status,ordered_at DESC)` groups by status first. To support `ORDER BY ordered_at DESC` **across all statuses** of a tenant, consider `(tenant_id,ordered_at DESC)`.

### Mistake 6 — Assuming an Index Automatically Sorts SELECT Results

Without a final `ORDER BY`, SQL guarantees no order. An index scan can be replaced by a Seq Scan, Bitmap Scan, or another plan.

### Mistake 7 — Indexing Every Column in WHERE

Every index carries overhead. An unselective column or a query reading most of the table may not benefit. Prioritize the workload and measure plans.

### Mistake 8 — Choosing Column Order by Cardinality Alone

Equality conditions, prefix reuse, ORDER BY, LIMIT, and data skew all matter. There is no single column order right for every query.

### Mistake 9 — Assuming Index-Only Scans Never Read the Table

PostgreSQL still has to check visibility. Included columns cover data, but do not guarantee zero heap fetches.

### Mistake 10 — Thinking INCLUDE Is Equivalent to a Key Column

`INCLUDE(total_amount)` stores payload for returning values; it does not establish search ordering by `total_amount` like a key column.

### Mistake 11 — Creating UNIQUE on a Business Code Without Tenant Scope

`UNIQUE(external_ref)` is wrong when the code is only unique **within each tenant**. Use the pair `(tenant_id,external_ref)` when that matches the rule.

### Mistake 12 — Assuming UNIQUE Handles NULL Identically Across All DBMSs

`NULL` rules in unique indexes/constraints differ by system and version. Explicitly define when a key may be missing and how missingness is represented.

### Mistake 13 — Dropping a PRIMARY KEY Index Like a Regular Index

Constraint-backing indexes have dependencies; `DROP INDEX` may be rejected. Never strip constraints for performance without an explicit migration.

### Mistake 14 — Thinking DROP INDEX Deletes Table Data

`DROP INDEX` deletes an access structure, not table rows. Queries may slow down; do not confuse it with `DROP TABLE` or `DELETE`.

### Mistake 15 — Thinking IF NOT EXISTS Verifies the Definition

`CREATE INDEX IF NOT EXISTS idx...` mainly checks existence **by name**; it does not verify that the existing index matches the intended keys, directions, predicates, or INCLUDE columns.

### Mistake 16 — Running CREATE INDEX CONCURRENTLY Inside BEGIN

In PostgreSQL, `CREATE INDEX CONCURRENTLY` cannot run inside an explicit transaction block. Migration frameworks must support non-transactional steps.

### Mistake 17 — Treating CONCURRENTLY as Lock-Free and Wait-Free

Concurrent builds still consume resources, can wait on active transactions, and can leave invalid indexes on failure. Monitor build status and prepare remediation steps.

### Mistake 18 — Believing EXPLAIN Must Show Index Scan to Be Good

On small tables or high-row-count queries, `Seq Scan` can be optimal. The goal is overall cost/latency, not forcing a specific operator to appear.

### Mistake 19 — Using EXPLAIN ANALYZE on DELETE Without Realizing It Executes

`EXPLAIN ANALYZE` runs the statement; with DML, data can actually change. Use a proper environment and transaction controls, never testing blindly on production.

### Mistake 20 — Copy-Pasting DROP INDEX Across DBMSs

PostgreSQL uses `DROP INDEX idx`; MySQL and SQL Server typically require `DROP INDEX idx ON table`; SQLite and Oracle have their own forms. Syntax is not verbatim-interchangeable.

### Mistake 21 — Creating an Index for One Query Without Checking Writes

Indexes can speed up SELECTs while slowing down INSERT/UPDATE/DELETE, consuming space, and reducing HOT update eligibility in PostgreSQL. Balance reads and writes.

### Mistake 22 — Creating a Partial Index and Wondering Why Prepared Queries Skip It

The planner must prove the query predicate implies the index predicate. With unknown parameters and a generic plan, that may not be provable.

### Mistake 23 — Creating Overlapping Indexes and Randomly Dropping One

Two indexes sharing a prefix may serve different queries, while a narrower index can save cost for narrow lookups. Inspect usage and real plans before dropping.

### Mistake 24 — Failing to Check Child-Side Foreign Key Indexes

In PostgreSQL, child-table foreign keys do not automatically get indexes on all referencing columns. For frequent joins or parent deletes/updates, evaluate adding a suitable child-side index.

## 20. Practice Exercises with Answers

The exercises below use `sales_orders_idx` and the 18 rows from Section 2. Performance exercises focus on **analyzing index structures that may help**, without expecting the DBMS to always pick `Index Scan` on a tiny table. When testing creations/deletions, practice in an isolated environment and track which indexes already exist from prior exercises to avoid name collisions.

### Exercise 1 — Create a Single-Column Index

Write an index for `WHERE tenant_id = ?`:

```sql
CREATE INDEX idx_orders_tenant
ON sales_orders_idx (tenant_id);
```

**Answer:** this is a single-column B-tree by default in PostgreSQL. It can assist tenant filtering, though on an 18-row table the optimizer may still pick `Seq Scan`.

### Exercise 2 — Create an Index for Newest PAID Orders

The query needs `tenant_id = 1`, `status = 'PAID'`, timestamps from Sept 03 onward, and `ORDER BY ordered_at DESC, order_id DESC LIMIT 3`.

```sql
CREATE INDEX idx_orders_tenant_status_time
ON sales_orders_idx (
    tenant_id, status, ordered_at DESC, order_id DESC
);
```

**Answer:** two equality keys come first, followed by timestamp and tie-breaker key. On the sample data, the query returns **1007, 1006, 1004**.

### Exercise 3 — Use Another Index for All Statuses

A new screen wants tenant 1's three newest orders, **without filtering status**. Proposal:

```sql
CREATE INDEX idx_orders_tenant_time
ON sales_orders_idx (
    tenant_id, ordered_at DESC, order_id DESC
);
```

**Answer:** within tenant 1, rows are ordered by time without being partitioned by status. The corresponding query returns IDs **1008, 1007, 1006** in descending timestamp order on the sample data.

### Exercise 4 — Why Does status in the Middle Change Sort Behavior?

Explain why `(tenant_id,status,ordered_at DESC)` is not ideal for `ORDER BY ordered_at DESC` **across all statuses of a tenant**.

**Answer:** the index divides a tenant's rows by `status` first, so each status group has its own timestamp ordering rather than one unified timestamp order across all statuses.

### Exercise 5 — Leftmost Prefix

Given index `(tenant_id,status,ordered_at DESC,order_id DESC)`, two queries:

```sql
-- A
WHERE tenant_id = 1 AND status = 'PAID'

-- B
WHERE status = 'PAID'
```

which query matches the prefix more favorably?

**Answer:** A clearly uses the tenant/status prefix. B omits the leading column; the optimizer may need a broad scan, skip scan/another strategy, or a different index.

### Exercise 6 — Range Condition After Equality Conditions

Write the query fetching tenant 1's PAID orders from 2025-09-03 onward and predict the row count:

```sql
SELECT order_id
FROM sales_orders_idx
WHERE tenant_id = 1
  AND status = 'PAID'
  AND ordered_at >= TIMESTAMPTZ '2025-09-03 00:00:00+00'
ORDER BY ordered_at DESC, order_id DESC;
```

**Answer:** **1007, 1006, 1004**, 3 rows total. The index `(tenant_id,status,ordered_at DESC,order_id DESC)` matches this filter and sort pattern well.

### Exercise 7 — Index for One Customer in a Tenant

Requirement: filter `tenant_id = 1 AND customer_id = 11`, return newest orders. Index:

```sql
CREATE INDEX idx_orders_tenant_customer_time
ON sales_orders_idx (
    tenant_id, customer_id, ordered_at DESC, order_id DESC
);
```

**Answer:** `tenant_id` and `customer_id` identify the group, then sort newest first. Customer 11 of tenant 1 has orders **1007, 1004, 1002, 1001** in descending timestamp order.

### Exercise 8 — Two Single Indexes or One Composite Index?

Compare `INDEX(tenant_id)` and `INDEX(status)` against `INDEX(tenant_id,status,ordered_at DESC)` for a query filtering both tenant/status and fetching the three newest orders.

**Answer:** two single indexes can be combined in some plans, but do not naturally form a timestamp-ordered range per tenant/status. A composite index is usually a strong candidate for this query, pending real measurement.

### Exercise 9 — Unique Per Tenant

Pick the right constraint when `SHARED-001` appears in both tenant 1 and tenant 2, yet must not repeat **within the same tenant**:

```sql
CREATE UNIQUE INDEX uq_orders_tenant_ref
ON sales_orders_idx (tenant_id, external_ref);
```

**Answer:** unique on the key pair, not unique on `external_ref` alone.

### Exercise 10 — Partial Index for PAID

```sql
CREATE INDEX idx_orders_paid_tenant_time
ON sales_orders_idx (
    tenant_id, ordered_at DESC, order_id DESC
)
WHERE status = 'PAID';
```

**Answer:** the index contains only PAID rows. `status` does not need to be in the key if the partial predicate isolates the exact group. A query not filtering for PAID cannot use this index to read all statuses.

### Exercise 11 — Expression Index

Task: the app searches emails case-insensitively via `LOWER(email) = ?`. Write an index on `customer_email_idx`:

```sql
CREATE INDEX idx_customer_email_lower
ON customer_email_idx (LOWER(email));
```

**Answer:** an index on `LOWER(email)` can be more suitable than an index on raw email for this exact condition shape. Also consider collation and selectivity.

### Exercise 12 — Included Column

A query fetches `order_id, ordered_at, total_amount` and filters by tenant/status. Write an index so `total_amount` can be read from the index without participating in key order:

```sql
CREATE INDEX idx_orders_tenant_status_time_inc
ON sales_orders_idx (
    tenant_id, status, ordered_at DESC, order_id DESC
)
INCLUDE (total_amount);
```

**Answer:** `total_amount` is an included column; PostgreSQL may still need heap fetches due to MVCC visibility.

### Exercise 13 — DROP INDEX with Correct PostgreSQL Syntax

Drop `idx_orders_tenant` without deleting rows:

```sql
DROP INDEX IF EXISTS idx_orders_tenant;
```

**Answer:** orders in `sales_orders_idx` remain intact. The optimizer simply loses one access option.

### Exercise 14 — Why Not DROP the PRIMARY KEY Index?

`order_id BIGINT PRIMARY KEY` created a supporting index structure. Should you run `DROP INDEX sales_orders_idx_pkey` to lower write cost?

**Answer:** no. A constraint-backing index has dependencies; removing it compromises primary key integrity and will likely be rejected by PostgreSQL. Changing constraints requires a dedicated migration.

### Exercise 15 — CONCURRENTLY and Transactions

Which is valid?

```sql
-- A: statement can be used outside an explicit transaction block.
CREATE INDEX CONCURRENTLY idx_orders_customer_time
ON sales_orders_idx (tenant_id, customer_id, ordered_at);

-- B: CREATE INDEX CONCURRENTLY must not be wrapped in BEGIN/COMMIT.
BEGIN;
CREATE INDEX CONCURRENTLY idx_orders_customer_time
ON sales_orders_idx (tenant_id, customer_id, ordered_at);
COMMIT;
```

**Answer:** A shows valid syntax if no index with the same name exists and conditions permit; B is invalid in PostgreSQL because `CREATE INDEX CONCURRENTLY` cannot run inside an explicit transaction block.

### Exercise 16 — Converting DROP INDEX Syntax to MySQL

Write the statement to drop `idx_orders_tenant_status_time` in MySQL:

```sql
DROP INDEX idx_orders_tenant_status_time
ON sales_orders_idx;
```

**Answer:** MySQL requires specifying the table in this form, unlike PostgreSQL's `DROP INDEX idx_orders_tenant_status_time;`.

### Exercise 17 — Why Does EXPLAIN Skip the Index on a Small Table?

PostgreSQL still picks `Seq Scan` after you create a composite index on an 18-row table. Does that mean the index is definitely wrong?

**Answer:** no. Small tables can be cheaper to scan sequentially. Evaluate using representative size, distribution, parameters, and workload.

### Exercise 18 — Does EXPLAIN ANALYZE Execute?

Someone proposes:

```sql
EXPLAIN (ANALYZE, BUFFERS)
DELETE FROM sales_orders_idx
WHERE tenant_id = 1;
```

Is it safe to run "just to check the plan" on production?

**Answer:** no. `ANALYZE` in `EXPLAIN ANALYZE` executes the statement. With `DELETE`, data can actually be deleted. To inspect the plan only, use `EXPLAIN` without `ANALYZE`, and still be mindful of the statement and potential side effects.

### Exercise 19 — Mixed-Direction Sorting

The app needs:

```sql
ORDER BY tenant_id ASC, ordered_at DESC
```

Proposal:

```sql
CREATE INDEX idx_orders_tenant_asc_time_desc
ON sales_orders_idx (tenant_id ASC, ordered_at DESC);
```

**Answer:** mixed directions matter in multi-column B-trees. Do not assume an index with both columns ASC can always satisfy mixed ASC/DESC order simply via backward scanning.

### Exercise 20 — Why Is a Low-Cardinality status Column Still Useful?

`status` has only three values. Should it be removed from `(tenant_id,status,ordered_at DESC)` because of "low cardinality"?

**Answer:** do not jump to that conclusion. If queries frequently filter `tenant_id = ? AND status = 'PAID'`, `status` groups keys within each tenant and pairs with timestamp ordering. Base the decision on actual queries.

### Exercise 21 — Child-Side Foreign Key Index

If an order-items table references `order_id` without an index on that column, what should be considered?

**Answer:** in PostgreSQL, foreign keys do not automatically add child-side indexes. For frequent joins or parent key deletes/updates, consider an index on the referencing column or a composite index with a fitting prefix. Do not add it blindly if the workload does not need it.

### Exercise 22 — Deciding Whether to Drop a Prefix-Overlapping Index

A table has two indexes `(tenant_id)` and `(tenant_id,status,ordered_at)`. Should the first index be dropped immediately?

**Answer:** not enough information. The composite index has the tenant prefix, yet the single-column index is smaller and may serve tenant-only lookups more efficiently. Measure usage, cost, and real plans before dropping; also check whether either backs a constraint.

### Exercise 23 — Two Requirements That Cannot Simply Merge

Screen A filters tenant/status and gets newest; screen B filters tenant only and gets newest **across all statuses**. Proposal:

```sql
-- Screen A:
(tenant_id, status, ordered_at DESC, order_id DESC)

-- Screen B:
(tenant_id, ordered_at DESC, order_id DESC)
```

**Answer:** two indexes can serve two distinct sorting requirements. Consider keeping both if measured benefits outweigh write/storage costs.

### Exercise 24 — Choosing Indexes by Workload Instead of Habit

A table has heavy writes per second, yet only one monthly report filters by a low-selectivity column. Should a new index be created immediately?

**Answer guideline:** not necessarily. Measure report cost, actual frequency, write overhead, table scan/partitioning options, and alternatives. Only create the index if net overall benefit makes sense.

## 21. Quick Reference Table

| Need | PostgreSQL Pattern | Key Takeaways |
|---|---|---|
| Create single-column index | `CREATE INDEX idx ON t(col);` | Helps some lookups, not guaranteed to be chosen |
| Create composite index | `CREATE INDEX idx ON t(a,b,c);` | **Column order matters** |
| Equality then range | `INDEX(a,b,c)` with `a=?,b=?,c>=?` | Equality conditions in the prefix are usually favorable |
| Newest by tenant/status | `(tenant_id,status,ordered_at DESC,order_id DESC)` | Can combine filtering, sorting, and LIMIT |
| Newest by tenant across all statuses | `(tenant_id,ordered_at DESC,order_id DESC)` | Do not put status in between if global time order is needed |
| UNIQUE per pair | `CREATE UNIQUE INDEX ... ON t(tenant_id,ref);` | Unique on the pair, not each column alone |
| Partial index | `CREATE INDEX ... ON t(...) WHERE status='PAID';` | Covers only rows matching the predicate |
| Expression index | `CREATE INDEX ... ON t(LOWER(email));` | Fits conditions using the matching expression |
| Covering | `CREATE INDEX ... ON t(keys) INCLUDE (payload);` | INCLUDE does not participate in key ordering |
| Drop index | `DROP INDEX IF EXISTS idx;` | Does not delete table rows |
| Reduce write-blocking creation | `CREATE INDEX CONCURRENTLY ...` | Not inside transaction blocks; still incurs cost/waits |
| Reduce disruption on drop | `DROP INDEX CONCURRENTLY ...` | Has limitations; not zero-lock |
| Inspect plan | `EXPLAIN SELECT ...` | Estimated; optimizer may choose Seq Scan |
| Measure execution | `EXPLAIN (ANALYZE, BUFFERS) SELECT ...` | Actually executes, especially dangerous with DML |
| DROP MySQL/SQL Server | `DROP INDEX idx ON table` | Differs from PostgreSQL |
| DROP SQLite/Oracle | `DROP INDEX idx` | Basic syntax similar, details differ |
| Optimization workflow | **Workload → candidate index → EXPLAIN → measure → decide** | Never create or drop indexes by guesswork |

## Conclusion

**`CREATE INDEX` and `DROP INDEX`** are two essential DDL tools for managing data access paths. However, their true value depends on understanding **query patterns and key order**:

- **Single-column indexes** can speed up filtering/lookups, though the optimizer may still scan the table when cheaper.
- **Multi-column indexes** organize keys in the declared order. The leftmost prefix typically plays a critical role; equality filters, range filters, and `ORDER BY` must be evaluated together.
- **`(tenant_id,status,ordered_at)` is not equivalent to `(tenant_id,ordered_at)`** for a query sorting by time across all statuses. The same set of columns in a different order or sort direction can make a huge difference.
- **`UNIQUE`, partial indexes, expression indexes, and `INCLUDE`** solve different problems: protecting business keys, indexing subsets, looking up transformed values, or reducing table reads.
- **`DROP INDEX` does not delete data**, though it can impact performance and must not be used recklessly to strip constraint-backing indexes.
- **PostgreSQL `CONCURRENTLY`** helps reduce disruption for some index builds/drops, yet carries limitations and cannot run inside an explicit transaction block.
- **`EXPLAIN` and real measurements** determine whether an index is worthwhile; no single index is optimal for every query and every workload.
- **Dialects differ**: PostgreSQL, MySQL, SQL Server, SQLite, and Oracle each have their own syntax for creating/dropping indexes, covering/partial/online features, and execution plans.

The most important habit is to **start from the query to optimize, specify the right prefix and key order, create indexes intentionally, inspect plans, and balance read vs. write costs before keeping or dropping them**. Done this way, indexes become an explainable and maintainable part of performance engineering rather than a pile of DDL statements added by guesswork.
