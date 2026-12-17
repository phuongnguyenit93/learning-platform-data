# Single-Column and Multi-Column Indexes

> **Chapter:** Indexes  
> **Scope:** `DATABASE_FUNDAMENTALS` — building foundations in database management systems, relational and non-relational models, table structures, keys, and integrity constraints; learners understand normalization, basic SQL, transactions, concurrency, indexing, and principles for choosing, connecting, and operating data repositories.

## 1. Why Are Indexes Needed?

An orders table may hold millions or hundreds of millions of rows. Applications frequently need to find an order by ID, list a customer's orders, filter orders by status and creation date, or display the newest orders. If the DBMS had to sequentially read the entire table for every query, I/O and CPU costs could grow with data size.

An **index** is an auxiliary data structure that helps the DBMS locate or sort rows more efficiently for specific access patterns. You can imagine an index like a book's table of contents: instead of reading every page to find a topic, you check the index to know where to open.

An index typically stores:
- Values of one or more columns (or expressions).
- Row-locating information, or data needed to access the row.
- An organizational structure enabling faster searching, sorting, or filtering.

An index **is not a full copy of the table** in all cases, nor does it automatically make every query faster. It consumes storage and increases write costs because the DBMS must maintain the index whenever data changes.

This lesson focuses on two foundational forms:

1. **Single-column index:** an index built on one column.
2. **Multi-column (composite) index:** an index built on two or more columns in a specific order.

### Learning Objectives

After this lesson, you can:

1. Explain the role and costs of indexes.
2. Create and inspect single-column indexes in PostgreSQL.
3. Explain composite indexes and why column order matters.
4. Apply the leftmost prefix rule to common queries.
5. Analyze equality conditions, range conditions, filtering, and sorting within the same query.
6. Distinguish regular, unique, covering, partial, and expression indexes.
7. Understand why a DBMS sometimes chooses a full-table scan despite an existing index.
8. Evaluate effectiveness using `EXPLAIN`, `EXPLAIN ANALYZE`, and real workloads.
9. Choose index count, column order, and index type based on frequent queries.
10. Avoid creating duplicate indexes or slowing down write throughput.

## 2. Sample Dataset

Examples use PostgreSQL. Basic index creation syntax exists across many DBMSs, though options such as `INCLUDE`, partial indexes, expression indexes, and execution plan output formats can differ.

Create the orders table:

```sql
CREATE TABLE sales_orders (
    order_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    customer_id BIGINT NOT NULL,
    status VARCHAR(16) NOT NULL,
    created_at TIMESTAMPTZ NOT NULL,
    total_amount NUMERIC(14, 2) NOT NULL,
    shipping_region VARCHAR(30) NOT NULL
);
```

Illustrative data:

```sql
INSERT INTO sales_orders
    (customer_id, status, created_at, total_amount, shipping_region)
VALUES
    (10, 'PAID',     TIMESTAMPTZ '2026-12-01 09:00:00+07', 350000, 'HCM'),
    (10, 'PENDING',  TIMESTAMPTZ '2026-12-02 10:00:00+07', 120000, 'HCM'),
    (20, 'PAID',     TIMESTAMPTZ '2026-12-03 11:00:00+07',  80000, 'HN'),
    (30, 'CANCELED', TIMESTAMPTZ '2026-12-04 12:00:00+07', 220000, 'DN'),
    (10, 'PAID',     TIMESTAMPTZ '2026-12-05 13:00:00+07', 510000, 'HCM');
```

In a real system, the table can be vastly larger. We care about queries such as:

```sql
-- Find one order by primary key.
SELECT *
FROM sales_orders
WHERE order_id = 1001;

-- Fetch all orders of a customer.
SELECT *
FROM sales_orders
WHERE customer_id = 10;

-- Fetch PAID orders of a customer within a time range.
SELECT order_id, created_at, total_amount
FROM sales_orders
WHERE customer_id = 10
  AND status = 'PAID'
  AND created_at >= TIMESTAMPTZ '2026-12-01 00:00:00+07'
  AND created_at <  TIMESTAMPTZ '2027-01-01 00:00:00+07'
ORDER BY created_at DESC;
```

Before creating an index, identify **which queries actually matter**, how many rows they return, how often they run, and latency requirements. Never create an index simply because a column "looks important."

## 3. How the DBMS Finds Data Without an Index

If a query lacks a suitable index, the DBMS may use a **sequential scan (table scan)**: reading table pages, testing every row against the filter condition, and keeping matching rows.

Example:

```sql
SELECT *
FROM sales_orders
WHERE customer_id = 10;
```

If the table has 10 million rows, a sequential scan may have to inspect a huge number of rows to find customer 10's orders. Cost depends on table size, cache, storage speed, selectivity, and execution plan.

### 3.1. Full-table scans are not always bad

If a query needs 70% of rows or reads most columns, sequentially reading pages can be cheaper than:
- Reading an index to locate many scattered positions.
- Then accessing many heap pages.
- Paying random I/O and index-processing overhead.

Therefore, a sequential scan is a valid optimizer choice, not a sign that the DBMS "doesn't know how to use indexes."

### 3.2. Indexes create an alternative access path

With a B-tree index on `customer_id`, the DBMS can:
1. Locate value 10 in the B-tree structure.
2. Identify matching index entries.
3. Obtain corresponding row locations.
4. Read needed rows from the heap, unless an index-only scan can be used.

If customer 10 accounts for a small fraction of the table, this access path is usually advantageous.

## 4. Single-Column B-Tree Indexes

B-tree is the common index type for comparison conditions and sorting. In PostgreSQL, creating a regular index without specifying a type defaults to B-tree.

Create an index on `customer_id`:

```sql
CREATE INDEX idx_sales_orders_customer_id
ON sales_orders (customer_id);
```

Then query:

```sql
SELECT order_id, status, total_amount
FROM sales_orders
WHERE customer_id = 10;
```

The optimizer may consider an index scan or bitmap scan instead of a sequential scan.

### 4.1. Conditions B-tree commonly supports

B-tree can support:
- Equality: `=`.
- Less-than / greater-than comparisons: `<`, `<=`, `>`, `>=`.
- Range conditions: `BETWEEN` or two-sided bounds.
- Certain text prefix patterns depending on collation/operator class.
- Ordering by the index key's order.
- Finding first/last values such as `MIN`/`MAX` in some plans.

Example:

```sql
SELECT *
FROM sales_orders
WHERE customer_id >= 10
  AND customer_id < 30;
```

or:

```sql
SELECT order_id, created_at
FROM sales_orders
WHERE customer_id = 10
ORDER BY customer_id;
```

Whether an index can be used also depends on data types, operators, collation, query expressions, and statistics.

### 4.2. An index does not automatically include every column of the table

An index on `customer_id` does not store all of `status`, `created_at`, `total_amount`, ... as a full copy of the row.

Thus, for:

```sql
SELECT *
FROM sales_orders
WHERE customer_id = 10;
```

the DBMS can use the index to find locations, then read the heap to retrieve remaining columns. If many columns and many rows are needed, heap accesses may make a sequential scan cheaper.

### 4.3. Creating a single-column index on creation date

```sql
CREATE INDEX idx_sales_orders_created_at
ON sales_orders (created_at);
```

This index can support time-range filter queries:

```sql
SELECT order_id, customer_id, total_amount
FROM sales_orders
WHERE created_at >= TIMESTAMPTZ '2026-12-01 00:00:00+07'
  AND created_at <  TIMESTAMPTZ '2027-01-01 00:00:00+07';
```

Using half-open intervals `[start, end)` typically expresses month boundaries cleanly and avoids sub-second boundary errors at the end of a day or month.

## 5. What Is a Multi-Column Index?

A **multi-column index** is built on two or more columns in a specific order.

Example:

```sql
CREATE INDEX idx_orders_customer_status
ON sales_orders (customer_id, status);
```

This index has composite keys ordered as:
1. `customer_id`.
2. `status`.

You can picture index entries sorted first by `customer_id`; within each customer group, they are sorted by `status`.

```text
(customer_id, status)
(10, PAID)
(10, PENDING)
(20, PAID)
(30, CANCELED)
...
```

This illustrates logical ordering, not a dump of physical page layout.

### 5.1. Query matching both columns

```sql
SELECT order_id, created_at, total_amount
FROM sales_orders
WHERE customer_id = 10
  AND status = 'PAID';
```

Index `(customer_id, status)` fits because the query filters on both columns. The DBMS can locate the index range corresponding to the pair `(10, 'PAID')`.

### 5.2. Query filtering only the first column

```sql
SELECT order_id, status
FROM sales_orders
WHERE customer_id = 10;
```

The composite index on `(customer_id, status)` can also support this query because `customer_id` is the leading column.

### 5.3. Query filtering only the second column

```sql
SELECT order_id, customer_id
FROM sales_orders
WHERE status = 'PAID';
```

In a standard B-tree, index `(customer_id, status)` is usually **not an efficient choice** for a query filtering only `status`, because `status` values do not form a single contiguous global range when grouped under `customer_id`.

A single-column index on `status`, another index leading with `status`, or a different strategy may be needed. However, the decision depends on data distribution and execution plan; missing the leading prefix does not mean the DBMS is strictly incapable of using the index under all circumstances.

## 6. The Leftmost Prefix Rule

With a B-tree index:

```sql
CREATE INDEX idx_orders_customer_status_date
ON sales_orders (customer_id, status, created_at);
```

the key order is:
1. `customer_id`
2. `status`
3. `created_at`

Queries can exploit prefixes starting from the first column:

| Query condition | Index prefix usability |
|---|---|
| `customer_id = ?` | Yes, uses column 1 prefix |
| `customer_id = ? AND status = ?` | Yes, uses column 1–2 prefix |
| `customer_id = ? AND status = ? AND created_at >= ?` | Yes, uses all three columns |
| `customer_id = ? AND created_at >= ?` | Can use column 1; column 3 may not narrow search range effectively because column 2 is skipped |
| `status = ?` | Usually ineffective with this index |
| `created_at >= ?` | Usually ineffective with this index |

**Leftmost prefix** means the first column must participate to establish a contiguous key range; subsequent columns can continue narrowing when preceding columns are appropriately constrained.

Some DBMS versions include optimizations such as skip scan or specialized strategies. Do not take a simplified rule table and assume every optimizer version behaves identically. In basic design, prioritize index column ordering matching frequent query conditions.

### 6.1. Skipping a middle column

With index `(customer_id, status, created_at)`, the query:

```sql
SELECT *
FROM sales_orders
WHERE customer_id = 10
  AND created_at >= TIMESTAMPTZ '2026-12-01 00:00:00+07';
```

can use the `customer_id = 10` prefix, yet without a condition on `status`, `created_at` values do not form a single contiguous interval in index order across all statuses. It may have to inspect many more index entries.

If this query pattern is common, index `(customer_id, created_at)` may be more suitable.

### 6.2. One three-column index does not equal all single-column indexes

Index `(customer_id, status, created_at)` does not automatically replace:
- `(status)`
- `(created_at)`
- `(status, created_at)`

It can support prefix queries, yet lacks the same global ordering or access efficiency for other patterns.

Do not create many indexes immediately; list your queries and identify which indexes are genuinely needed.

## 7. Choosing Column Order in a Multi-Column Index

Column order determines:
- Which queries can use an index prefix.
- How values are sorted.
- Whether `ORDER BY` can be satisfied.
- Which parts of predicates can narrow the scan range.
- Whether the index can be reused across multiple query patterns.

Suppose the main workload has two queries:

```sql
-- Query A: orders of a customer by status.
SELECT *
FROM sales_orders
WHERE customer_id = 10
  AND status = 'PAID';

-- Query B: all PAID orders across the whole system.
SELECT *
FROM sales_orders
WHERE status = 'PAID';
```

There are two choices:

```sql
CREATE INDEX idx_customer_status
ON sales_orders (customer_id, status);

CREATE INDEX idx_status_customer
ON sales_orders (status, customer_id);
```

- `(customer_id, status)` fits Query A and queries starting from customer.
- `(status, customer_id)` fits Query B and queries starting from status.

### 7.1. High-selectivity columns

**Selectivity** describes how strongly a filter narrows a dataset. A column with many distinct values whose filter usually returns few rows can have high selectivity.

For example:
- `order_id` is virtually unique.
- `customer_id` may have thousands or millions of values.
- `status` may have only a few values.

A rule of thumb is to consider placing higher-selectivity columns first. However, **this is not an absolute law**. In a composite B-tree, if conditions are all equalities, both columns help locate the key pair; order should be driven by prefix query patterns, sort order, ranges, and reuse.

### 7.2. Equality usually precedes range

A common pattern:

```sql
WHERE customer_id = 10
  AND status = 'PAID'
  AND created_at >= TIMESTAMPTZ '2026-12-01 00:00:00+07'
  AND created_at <  TIMESTAMPTZ '2027-01-01 00:00:00+07'
```

A matching index is usually:

```sql
CREATE INDEX idx_orders_customer_status_created
ON sales_orders (customer_id, status, created_at);
```

The first two columns use equality conditions; the date column uses a range condition. In a B-tree, equality conditions on the prefix identify the key group, and then the range on the next column narrows the segment to scan.

If a range appears on a middle column, trailing columns usually contribute less to narrowing the scan range in the same way, though they may still be checked inside the index or used for sorting/reading depending on the plan.

### 7.3. Do not choose column order based on a single query

An index optimized for Query A may not help Query B. Collect the workload:
- Most frequent queries.
- Slowest queries.
- Queries with strict latency requirements.
- Which prefixes queries filter by.
- Which `ORDER BY`/`GROUP BY` clauses appear.
- Read-to-write ratio.

The goal is a compact set of indexes supporting critical workloads at acceptable total cost.

## 8. Multi-Column Indexes Combined with ORDER BY

B-tree indexes store keys in sorted order, so they can support sorting when column order and sort directions align.

Example query fetching a customer's newest orders:

```sql
SELECT order_id, created_at, status
FROM sales_orders
WHERE customer_id = 10
ORDER BY created_at DESC
LIMIT 20;
```

A suitable index:

```sql
CREATE INDEX idx_orders_customer_created_desc
ON sales_orders (customer_id, created_at DESC);
```

The DBMS can:
1. Locate the `customer_id = 10` group.
2. Scan entries in `created_at DESC` order.
3. Stop once 20 rows are retrieved if the plan fits.

### 8.1. ASC and DESC

PostgreSQL B-trees can be scanned in either direction. An ascending index can satisfy certain descending sort queries via backward scan. However, with multiple columns, mixed sort directions, `NULLS FIRST`/`LAST`, and collations, index order must be examined carefully.

Example:

```sql
CREATE INDEX idx_orders_customer_date_amount
ON sales_orders (customer_id ASC, created_at DESC, total_amount ASC);
```

This can support the matching order or the completely reversed order under suitable conditions. Not every combination of sort directions can be satisfied merely by scanning backward; compare `ORDER BY` against the index order.

### 8.2. LIMIT and top-N queries

An index matching `WHERE + ORDER BY + LIMIT` can help the DBMS find the top 20 rows without sorting all matching rows.

However, if the filter condition is unselective or sort columns mismatch the index, the engine may still have to scan/sort substantial data. Inspect the actual plan.

## 9. Range Scans and Multi-Column Filter Conditions

Composite indexes are often helpful when queries combine equality and range conditions.

Example:

```sql
SELECT order_id, created_at, total_amount
FROM sales_orders
WHERE customer_id = 10
  AND created_at >= TIMESTAMPTZ '2026-12-01 00:00:00+07'
  AND created_at <  TIMESTAMPTZ '2027-01-01 00:00:00+07'
ORDER BY created_at DESC;
```

Index:

```sql
CREATE INDEX idx_orders_customer_created
ON sales_orders (customer_id, created_at DESC);
```

The DBMS can locate the key range starting with `customer_id = 10`, then scan the date portion within the matching interval.

### 9.1. BETWEEN and time intervals

`BETWEEN` is inclusive at both ends in SQL. For timestamps, the condition:

```sql
WHERE created_at BETWEEN
      TIMESTAMPTZ '2026-12-01 00:00:00+07'
  AND TIMESTAMPTZ '2026-12-31 23:59:59+07'
```

can miss values with fractional seconds past `23:59:59`. Depending on timestamp precision, a half-open interval is generally safer:

```sql
WHERE created_at >= TIMESTAMPTZ '2026-12-01 00:00:00+07'
  AND created_at <  TIMESTAMPTZ '2027-01-01 00:00:00+07'
```

This phrasing is also friendly for utilizing an index on `created_at`.

### 9.2. Avoid transforming indexed columns without an expression index

Example:

```sql
-- Can be difficult to leverage a regular B-tree index on created_at:
WHERE DATE(created_at) = DATE '2026-12-15'
```

A phrasing preserving the raw column in a range condition:

```sql
WHERE created_at >= TIMESTAMPTZ '2026-12-15 00:00:00+07'
  AND created_at <  TIMESTAMPTZ '2026-12-16 00:00:00+07'
```

Or consider an expression index if that expression filter pattern is common and timezone/cast semantics are well-defined.

## 10. Single or Multi-Column Indexes: Choosing by Query

Suppose we have queries:

```sql
-- Q1
WHERE customer_id = 10

-- Q2
WHERE status = 'PAID'

-- Q3
WHERE customer_id = 10 AND status = 'PAID'

-- Q4
WHERE customer_id = 10 ORDER BY created_at DESC LIMIT 20
```

A candidate design might include:
- Index `(customer_id, status)` for Q1 and Q3.
- Index `(status)` or `(status, ...)` if Q2 is critical and has suitable selectivity.
- Index `(customer_id, created_at DESC)` for Q4.

You do not necessarily create all of them. If Q2 returns most of the table, a sequential scan may be cheaper. If Q1 is rare or already covered by another index, an extra index may not be worth the cost.

### 10.1. Can two single indexes replace one composite index?

You could create:

```sql
CREATE INDEX idx_orders_customer ON sales_orders(customer_id);
CREATE INDEX idx_orders_status ON sales_orders(status);
```

PostgreSQL can combine multiple indexes via bitmap scans in certain queries:

```sql
SELECT *
FROM sales_orders
WHERE customer_id = 10
  AND status = 'PAID';
```

However:
- Combining bitmaps has its own cost.
- Bitmap heap scan still usually has to access the heap.
- Two single indexes do not provide the same key order as a composite index.
- They do not necessarily support `ORDER BY`/`LIMIT` the way a composite index does.
- Two separate indexes must be maintained instead of one.

### 10.2. A composite index does not always replace single indexes

Index `(customer_id, status)` can support queries starting from `customer_id`, but generally does not replace a `status` index for queries filtering only by status. If the application requires multiple independent access patterns, more than one index may be needed.

The trade-off is storage space and write cost. Decide based on workload rather than rules like "always create one index per column" or "one composite index suffices for everything."

## 11. UNIQUE Indexes and Uniqueness Constraints

A *unique index* not only aids searching but also prevents duplicate index keys per DBMS semantics.

Example:

```sql
CREATE UNIQUE INDEX uq_customer_external_code
ON customers (external_code);
```

If business rules require each external code to belong to at most one customer, a unique index ensures the DBMS rejects duplicates even when two transactions write concurrently.

In relational design, a constraint can be declared:

```sql
ALTER TABLE customers
ADD CONSTRAINT uq_customers_external_code
UNIQUE (external_code);
```

PostgreSQL typically implements a unique constraint using a backing unique index. The constraint expresses the integrity rule; the index is the corresponding enforcement structure.

### 11.1. Multi-column UNIQUE

For example, a learner has at most one enrollment per course per term:

```sql
CREATE UNIQUE INDEX uq_enrollment_learner_course_term
ON enrollments (learner_id, course_id, term_code);
```

The three-column combination must be unique per index semantics. This is a composite unique index; it both supports matching queries and protects a data invariant.

### 11.2. NULL and unique in PostgreSQL

By default, PostgreSQL allows multiple rows with `NULL` in a unique column because `NULL` is not treated as equal to another `NULL` in default unique constraint/index semantics. PostgreSQL 15+ supports the `NULLS NOT DISTINCT` option to treat `NULL`s as indistinct in uniqueness checks.

Example:

```sql
CREATE UNIQUE INDEX uq_customer_optional_code
ON customers (optional_code)
NULLS NOT DISTINCT;
```

Use only when business rules truly allow at most one row with `NULL`. Verify DBMS version before using it.

### 11.3. Unique constraints differ from regular lookup indexes

Never create a unique index just because you think it is "faster." It enforces a data constraint. If duplicates are allowed, do not choose unique. If business rules require uniqueness, declaring a constraint makes schema intent clearer.

## 12. Covering Indexes and INCLUDE in PostgreSQL

A query may filter by one column while returning several other columns. Regular indexes store only index keys and row locations; the DBMS may need to access the heap for remaining data.

A **covering index** is an index containing enough columns needed by a query, including key columns and additionally stored columns.

PostgreSQL supports `INCLUDE`:

```sql
CREATE INDEX idx_orders_customer_status_cover
ON sales_orders (customer_id, status)
INCLUDE (order_id, created_at, total_amount);
```

Query:

```sql
SELECT order_id, created_at, total_amount
FROM sales_orders
WHERE customer_id = 10
  AND status = 'PAID';
```

Columns in `INCLUDE` do not participate in search-key ordering like columns inside the key parentheses. They are stored in the index to supply output data.

### 12.1. Index-only scan

If an index contains all queried columns and visibility conditions permit, PostgreSQL can use an **Index Only Scan**. However, due to MVCC, the DBMS still must determine whether a tuple is visible to the snapshot. The visibility map allows skipping heap reads for pages confirmed all-visible.

Therefore, having a covering index does not guarantee 100% that a query avoids heap access. Inspect `Heap Fetches` in `EXPLAIN ANALYZE` plans.

### 12.2. INCLUDE columns are not key columns

With:

```sql
CREATE INDEX idx_orders_customer_created
ON sales_orders (customer_id, created_at)
INCLUDE (status, total_amount);
```

- `customer_id` and `created_at` determine B-tree ordering.
- `status` and `total_amount` are stored to return data or evaluate filters in some cases.
- You cannot use `status` as a search-prefix column equivalent to `(customer_id, created_at, status)`.

Do not put too many columns into `INCLUDE`: the index grows larger, uses more cache/storage, and increases update costs.

## 13. Partial Indexes: Indexing a Subset of Data

A **partial index** stores only rows satisfying a predicate. It is useful when a small subset of a table is queried frequently.

For example, a system has many completed orders yet only a small fraction pending processing:

```sql
CREATE INDEX idx_orders_pending_created
ON sales_orders (created_at)
WHERE status = 'PENDING';
```

Query:

```sql
SELECT order_id, customer_id, created_at
FROM sales_orders
WHERE status = 'PENDING'
ORDER BY created_at;
```

can leverage the partial index because the query condition implies the predicate `status = 'PENDING'`.

### 13.1. Partial indexes are smaller but have usage conditions

Because the index holds only a subset of rows, it can:
- Be smaller than a full-table index.
- Reduce maintenance costs for rows outside the predicate.
- Suit job queues or rare statuses.
- Support filtering/sorting for a specific data slice.

However, the optimizer must prove that the query condition satisfies the predicate. A query that does not restrict status, or uses an expression the DBMS cannot prove equivalent, may fail to use the index.

### 13.2. Partial unique index example

A user may have at most one active session:

```sql
CREATE UNIQUE INDEX uq_one_active_session_per_user
ON user_sessions (user_id)
WHERE revoked_at IS NULL;
```

This is both a partial index and a unique index. It enforces uniqueness across the active-session subset per predicate. Revoked sessions are not constrained for uniqueness by this index.

### 13.3. The predicate must reflect business semantics accurately

If pending status changes frequently, a partial index still must insert/delete index entries as rows enter or leave the predicate. A partial index does not make status transitions free; it only shrinks the stored entry set.

## 14. Expression Indexes: Indexing Computed Expressions

If queries frequently search by an expression, an index can be built directly on that expression.

Example of case-insensitive email lookup:

```sql
CREATE INDEX idx_users_lower_email
ON users (LOWER(email));
```

Queries must use a matching expression:

```sql
SELECT user_id, email
FROM users
WHERE LOWER(email) = LOWER('User@example.com');
```

The DBMS can use the expression index to look up results by precomputed values.

### 14.1. Expressions and stability

PostgreSQL requires index expressions to use functions/operators meeting stability requirements (typically `IMMUTABLE`). You cannot arbitrarily create an index on an expression depending on current time or mutable external state.

### 14.2. Expression indexes have maintenance costs

When input columns change, the DBMS must recompute the expression value and update the index. Therefore, create them only when the query pattern offers high enough payoff and the expression is stable.

### 14.3. Expression indexes are not always required

Queries or data normalization can sometimes be adjusted depending on semantics. Do not manually store duplicate transformed values without clear synchronization rules. Expression indexes let the DBMS manage derived values inside the index structure.

## 15. Indexes and JOINs

An index on a foreign key column often helps join queries, yet declaring a `FOREIGN KEY` does not mean every DBMS automatically creates an index on the referencing side.

Example:

```sql
CREATE TABLE customers (
    customer_id BIGINT PRIMARY KEY,
    customer_name VARCHAR(100) NOT NULL
);

CREATE TABLE orders (
    order_id BIGINT PRIMARY KEY,
    customer_id BIGINT NOT NULL REFERENCES customers(customer_id),
    created_at TIMESTAMPTZ NOT NULL
);

CREATE INDEX idx_orders_customer_id
ON orders (customer_id);
```

Query:

```sql
SELECT c.customer_name, o.order_id, o.created_at
FROM customers AS c
JOIN orders AS o
  ON o.customer_id = c.customer_id
WHERE c.customer_id = 10;
```

Index `orders(customer_id)` can help find customer 10's orders. The PK index on `customers.customer_id` supports looking up the customer.

### 15.1. Should every foreign key be indexed?

There is no absolute rule. Consider:
- Do queries frequently join from parent to child table?
- Are parent rows frequently deleted/updated requiring referencing-row checks?
- Is the child table large enough that a full-table scan is expensive?
- Does the FK column have suitable selectivity?
- What are the index's write overhead and storage cost?

FK indexes are frequently useful, though workload and DBMS must be evaluated. For a tiny child table, sequential scan may be fast enough.

## 16. Indexes and ORDER BY / GROUP BY

Indexes can help queries return rows in key order or reduce sort costs in certain cases.

Example:

```sql
CREATE INDEX idx_orders_customer_date
ON sales_orders (customer_id, created_at DESC);
```

Query:

```sql
SELECT order_id, created_at
FROM sales_orders
WHERE customer_id = 10
ORDER BY created_at DESC
LIMIT 20;
```

The index has ordering matching the filter and sort, so a separate sort step can be avoided.

With `GROUP BY`:

```sql
SELECT customer_id, COUNT(*)
FROM sales_orders
GROUP BY customer_id;
```

An index on `customer_id` may support certain plans (such as ordered/group aggregation), though it does not guarantee the optimizer will pick the index. Sequential scan combined with hash aggregate is sometimes cheaper.

**Indexes can help `ORDER BY`/`GROUP BY`, though not every `GROUP BY` needs an index.**

## 17. Selectivity, Cardinality, and Statistics

The optimizer must estimate how many rows satisfy conditions to compare plan costs.

### 17.1. Cardinality and selectivity

- **Column cardinality** is often used to mean the number of distinct values or row count depending on context; state clearly which meaning is intended.
- **Selectivity** is the fraction of rows satisfying a condition out of total rows.
- A condition returning 1 row in a 1-million-row table has very low selectivity ratio (highly selective).
- A condition returning 900,000 rows in a 1-million-row table has a high fraction of selected rows, meaning a less selective filter.

A column with many distinct values does not automatically ensure every predicate on it is highly selective. Data distribution may be skewed.

### 17.2. Statistics influence index decisions

PostgreSQL stores statistics about data distribution. After loading or heavily modifying data, you may need:

```sql
ANALYZE sales_orders;
```

`ANALYZE` updates statistics so the planner estimates row counts more accurately. If statistics are stale or distribution is heavily skewed, the optimizer may select an unsuitable plan.

### 17.3. Low-cardinality columns are not useless

The `status` column has only a few values. If `PAID` makes up 95% of the table, a single-column `status` index may not help queries retrieving most data. Yet a partial index for the rare status `PENDING` can be very useful.

An index's usefulness depends on **specific conditions and row distribution**, not just the count of distinct values.

## 18. The Cost of Indexes

Indexes speed up reads for certain queries, yet they are not free.

### 18.1. Storage cost

Each index consumes pages and metadata. Composite indexes or indexes with many `INCLUDE` columns are typically larger than single-column indexes. Many indexes can:
- Increase database size.
- Reduce cache efficiency due to a larger working set.
- Increase backup/restore duration.
- Increase replication and storage costs.

### 18.2. Write cost

On `INSERT`, the DBMS may have to add entries to every relevant index. On `UPDATE` of indexed columns, the DBMS may have to update indexes or create new tuple/index entries under MVCC. `DELETE` also creates maintenance and cleanup work.

A table with 15 indexes is not necessarily better than a table with 4 well-chosen indexes. More writes and frequent updates can degrade throughput.

### 18.3. HOT updates in PostgreSQL

PostgreSQL has the Heap-Only Tuple (HOT) update optimization under certain conditions, avoiding index updates when modifications do not touch any indexed columns and space remains on the page. Creating indexes on too many columns reduces HOT update opportunities.

This shows how an index impacts write workloads even when applications rarely query that index directly.

### 18.4. Redundant and near-duplicate indexes

If `(customer_id, status)` already exists, a separate `(customer_id)` index may be redundant in some workloads because the composite index covers the `customer_id` prefix. Still, a smaller single-column index can be more efficient for certain operations; decide by measuring.

Do not drop indexes based solely on names or guesswork about duplication. Check constraints, query plans, usage statistics, a sufficiently long observation window, and operational needs first.

## 19. Reading Plans with EXPLAIN

In PostgreSQL, run:

```sql
EXPLAIN
SELECT order_id, status, total_amount
FROM sales_orders
WHERE customer_id = 10;
```

`EXPLAIN` displays the estimated plan chosen by the planner. Common nodes:
- `Seq Scan`: sequential scan.
- `Index Scan`: traverse index then access heap.
- `Index Only Scan`: read from index when visibility conditions permit.
- `Bitmap Index Scan` and `Bitmap Heap Scan`: build a bitmap of locations then read heap in page batches.
- `Sort`: sort results.
- `Nested Loop`, `Hash Join`, `Merge Join`: join algorithms.

### 19.1. EXPLAIN ANALYZE

```sql
EXPLAIN (ANALYZE, BUFFERS)
SELECT order_id, status, total_amount
FROM sales_orders
WHERE customer_id = 10;
```

`ANALYZE` runs the actual query and reports real timing/row counts; `BUFFERS` helps observe buffer activity.

Compare:
- Estimated rows vs. actual rows.
- Execution time.
- Shared hit/read blocks.
- Heap fetches if index-only scan.
- Whether sorts/hashes spill to disk.
- Whether index scan actually reduces I/O.

**Caution:** `EXPLAIN ANALYZE` executes the statement. For `SELECT`, it reads real data; for `INSERT`/`UPDATE`/`DELETE`, it performs real writes unless wrapped in a transaction and rolled back appropriately. Do not run heavy benchmarks in production without assessing impact.

### 19.2. Why does the planner still choose Seq Scan when an index exists?

Common reasons:
- Small table, full scan is cheaper.
- Predicate returns a large fraction of rows.
- Index does not match column order or expression.
- Inaccurate statistics.
- Data is cached so sequential cost is low.
- Query needs many columns and heap access via index is costlier.
- Condition contains casts/functions preventing normal index use.

Never force the planner to use an index before understanding the cause. Index scan is not inherently faster than sequential scan.

## 20. Process for Designing Single and Multi-Column Indexes

A practical process:

1. **Collect queries:** inspect query logs, endpoints, dashboards, and reports.
2. **Define goals:** reduce latency, increase read throughput, support sorting, or enforce uniqueness.
3. **Identify predicates:** equality columns, range columns, `JOIN`, `ORDER BY`, `LIMIT`.
4. **Determine frequency and selectivity:** how often queries run and how many rows they return.
5. **Choose minimal indexes:** single-column, composite, unique, partial, expression, or `INCLUDE`.
6. **Choose column order:** prioritize query prefixes, equality before range in common patterns, and consider `ORDER BY`.
7. **Create indexes in test:** use data close to production.
8. **Compare plans:** `EXPLAIN` before/after, estimated/actual rows, buffers, latency.
9. **Measure write impact:** `INSERT`/`UPDATE`/`DELETE` throughput, storage size, and cache impact.
10. **Monitor production:** index usage, query latency, write latency, bloat, and migration errors.
11. **Safely remove redundant indexes:** verify constraints and workloads before dropping.

### 20.1. Workload example

Suppose main APIs are:
- Look up an order by PK.
- Fetch orders by customer and newest date.
- Global `PAID` report by status and time.

Considerations:
- Automatic PK index on `order_id`.
- `(customer_id, created_at DESC)` for customer orders page.
- `(status, created_at)` or a partial index for reported status slices, depending on selectivity.
- No need to index every output column like `shipping_region` if nothing filters or sorts on it.

This is a starting point, not a rigid default index set. Measure with real data and real queries.

## 21. Common Mistakes

**"Every column should have its own index."** No. Indexes increase write overhead and storage; create them only for needed query patterns or constraints.

**"One composite index always replaces single-column indexes."** No. Composite indexes primarily support prefixes from the leading column; queries filtering only trailing columns may not be supported effectively.

**"High-cardinality columns must always come first."** No. Order also depends on query prefixes, equality/range, `ORDER BY`, data distribution, and other query patterns.

**"If a query uses all columns in a composite index, the index will definitely be used."** No. The optimizer still compares costs and may choose another scan.

**"An index on `customer_id` makes `SELECT *` read only the index."** No. If the index lacks output columns or visibility does not permit, the DBMS must access the heap.

**"`INCLUDE` is identical to index key columns."** No. `INCLUDE` stores payload to return data; it does not participate in search ordering like key columns.

**"A `UNIQUE` index is just for speed."** No. It enforces a uniqueness invariant; never use it when business logic permits duplicates.

**"Partial indexes work for every query on the table."** No. Query predicates must satisfy the index's predicate.

**"Expression indexes work for any logically equivalent expression."** Not necessarily. Expressions, types, collations, and semantics must align so the optimizer recognizes the match.

**"With indexes, `ANALYZE` is unnecessary."** No. The planner needs accurate statistics to estimate cardinality and choose plans.

**"Sequential scan means the index is broken."** No. A full-table scan can be cheaper on small tables or conditions returning many rows.

**"Adding indexes only affects disk space."** No. It increases `INSERT`/`UPDATE`/`DELETE` work, WAL, cache pressure, backups, and replication.

**"`EXPLAIN ANALYZE` only views the plan without running the query."** False. It actually executes the query. Be careful with DML and production load.

## 22. Practice Exercises

Use the `sales_orders` table from section 2. Predict which index can support each query before checking the solution.

### Exercise 1. Single-column index

Create an index on `customer_id`. Which query can leverage it?

```sql
SELECT *
FROM sales_orders
WHERE customer_id = 10;
```

*Answer:* A single-column B-tree index on `customer_id` can help find orders for customer 10 if selectivity/cost fits.

### Exercise 2. Composite index

Create index `(customer_id, status)`. Can a query filtering only `customer_id = 10` use the index?

*Answer:* Yes, potentially, because `customer_id` is the leading column (leftmost prefix).

### Exercise 3. Skipping the leading column

With index `(customer_id, status)`, is a query filtering only `status = 'PAID'` supported efficiently?

*Answer:* Usually not efficiently with a standard B-tree because the leading prefix `customer_id` is skipped. Consider an index starting with `status` or a partial index if the workload warrants it.

### Exercise 4. Choosing order

Two common queries: (A) `customer_id = ? AND status = ?`; (B) `status = ?` across the table. Which index supports both prefixes better?

*Answer:* `(status, customer_id)` supports B and queries with both columns; `(customer_id, status)` supports A yet generally does not support B well. Also weigh customer-only queries.

### Exercise 5. Equality and range

A query filters `customer_id = ?`, `status = ?`, and `created_at` within a range. Propose an index.

*Reference answer:* `(customer_id, status, created_at)`: two equality conditions form the prefix, followed by the range column on date.

### Exercise 6. ORDER BY and LIMIT

A query fetches customer 10's 20 newest orders. Which index fits?

*Reference answer:* `(customer_id, created_at DESC)`, allowing the customer group to be found and read in descending date order.

### Exercise 7. Two single indexes or one composite?

Both `(customer_id)` and `(status)` exist. Can PostgreSQL combine them for an `AND` query?

*Answer:* It can use combined bitmap index scans in some cases, though two single indexes do not provide the same composite ordering or `ORDER BY` advantages as one composite index.

### Exercise 8. Unique composite

Each learner may enroll at most once per course per term. Choose a unique index.

*Reference answer:*

```sql
CREATE UNIQUE INDEX uq_enrollment_once
ON enrollments (learner_id, course_id, term_code);
```

### Exercise 9. Partial index

Only 2% of orders are `PENDING`, and workers regularly fetch the oldest `PENDING` orders. Propose an index.

*Reference answer:*

```sql
CREATE INDEX idx_pending_orders_created
ON sales_orders (created_at)
WHERE status = 'PENDING';
```

Queries must include a matching predicate so the optimizer uses the partial index.

### Exercise 10. INCLUDE

A query filters by `customer_id, status` and returns `order_id, created_at, total_amount`. Propose a PostgreSQL covering index.

*Reference answer:*

```sql
CREATE INDEX idx_orders_customer_status_cover
ON sales_orders (customer_id, status)
INCLUDE (order_id, created_at, total_amount);
```

Index-only scans still depend on the visibility map and execution plan.

### Exercise 11. Expression index

An application searches emails case-insensitively. Write the index and query condition.

*Answer:*

```sql
CREATE INDEX idx_users_lower_email
ON users (LOWER(email));

SELECT *
FROM users
WHERE LOWER(email) = LOWER('a@example.com');
```

### Exercise 12. Is Seq Scan a problem?

A table has only 20 rows and a query returns 18 rows. The planner chooses `Seq Scan` despite an index. Is this a bug?

*Answer:* Not necessarily. Scanning 20 rows can be cheaper than traversing an index and accessing the heap for 18 rows.

### Exercise 13. Indexes and writes

A table has 12 indexes, and inserts slow down after adding a 13th index. Why?

*Answer:* Every insert must maintain all relevant indexes, writing extra pages/WAL and consuming cache/storage. Measure read gains against write overhead.

### Exercise 14. Distinguishing INCLUDE and keys

With index `(customer_id, created_at) INCLUDE (status)`, can a query filtering only `status = 'PAID'` use `status` as a leading column to locate a B-tree range?

*Answer:* No. `INCLUDE` is payload and does not participate in key ordering like key columns.

### Exercise 15. Reading EXPLAIN

After creating an index, `EXPLAIN` still shows `Seq Scan`. State three possible reasons.

*Answer:* Small table or query returns many rows; index does not match expression/column order; inaccurate statistics; expensive heap fetches; cached data; planner estimates scan is cheaper. Inspect actual rows and buffers.

### Exercise 16. Foreign key index

`orders.customer_id` references PK `customers.customer_id`. Should you consider an index on `orders`?

*Answer:* Yes, if queries frequently join from customer to orders or deleting/updating parent rows requires checking child rows. An FK does not automatically mean every DBMS creates an index on the referencing side.

### Exercise 17. Index for time intervals

A query fetches orders by day written as `WHERE DATE(created_at) = DATE '2026-12-15'`. Why might a regular index on `created_at` not be used effectively? Propose a fix.

*Answer:* Applying a function to the column can prevent direct matching with a regular index. Use a range `created_at >= start AND created_at < next_day`, or an appropriate expression index.

### Exercise 18. Redundant index

`(customer_id, status)` already exists. Should you automatically drop `(customer_id)`?

*Answer:* Not automatically. The composite index covers the `customer_id` prefix, yet the single-column index is smaller and may be more efficient for some reads/writes. Inspect usage, constraints, plans, and a long enough workload before dropping.

## 23. Index Design Checklist

- [ ] Identified actual queries needing optimization and their frequency.
- [ ] Identified `WHERE`, `JOIN`, `ORDER BY`, `LIMIT`, and `GROUP BY` conditions.
- [ ] Evaluated returned row counts and selectivity of each condition.
- [ ] Chose single-column indexes when single-column query patterns fit.
- [ ] Chose composite indexes aligned with leftmost prefixes and query patterns.
- [ ] For B-trees, considered equality before range where applicable.
- [ ] Considered `ASC`/`DESC` sort order and `LIMIT` requirements.
- [ ] Distinguished key columns from `INCLUDE` payload.
- [ ] Used unique indexes/constraints only when matching business rules.
- [ ] Ensured partial indexes have predicates compatible with queries.
- [ ] Used stable expressions and semantics for expression indexes.
- [ ] Avoided creating duplicate or redundant indexes without measuring.
- [ ] Accounted for storage, cache, `INSERT`/`UPDATE`/`DELETE`, WAL, and backup costs.
- [ ] Updated statistics when needed with `ANALYZE`.
- [ ] Verified `EXPLAIN` and actual execution on representative data.
- [ ] Monitored impact on write workloads after deployment.
- [ ] Checked constraints and dependencies before modifying/dropping indexes.

## 24. Key Takeaways

- An **index** is an auxiliary structure that helps find, filter, or sort data; it speeds up some queries at the cost of storage and write maintenance.
- A **single-column index** is built on one column; a **multi-column index** is built on multiple columns in a specific order.
- With composite B-trees, **leftmost prefixes** matter greatly: index `(A, B, C)` generally supports queries starting with `A`, then `A+B`, then `A+B+C`.
- **Column order** must reflect query prefixes, equality/range, `ORDER BY`, selectivity, and workload—not cardinality alone.
- **Equality on prefix columns followed by range on the next column** is a common pattern that fits B-tree well.
- Composite indexes do not automatically replace all single-column indexes; two single-column indexes also do not provide the same ordering as a composite index.
- **`UNIQUE` indexes** enforce uniqueness; **`INCLUDE`** stores payload for covering/index-only scans; **partial indexes** store rows matching a predicate; **expression indexes** build on computed expressions.
- Having an index does not force the optimizer to use it. Sequential scans can be cheaper on small tables or queries returning many rows.
- **`EXPLAIN`/`EXPLAIN ANALYZE`** help evaluate plans and actual metrics; `EXPLAIN ANALYZE` executes the query.
- **Indexes increase `INSERT`/`UPDATE`/`DELETE` costs**, storage size, WAL, and cache pressure; create only indexes with measurable workload value.

Good index design starts from the questions the application actually asks, selects appropriate columns and ordering, inspects plans, measures both reads and writes, and removes structures no longer needed. The aim is improving overall performance while keeping data integrity and operational costs within acceptable bounds.
