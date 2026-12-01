# Index Column Order and Filter Patterns in SQL

When a table grows large, creating an index is not merely picking **the columns that appear frequently in `WHERE`**. With a multi-column index, **column order** determines which queries can narrow the lookup range effectively, support sorting, and which queries still have to read many index entries or re-sort results.

Consider two B-tree indexes:

~~~sql
CREATE INDEX ix_a
ON don_hang (customer_id, status, created_at);

CREATE INDEX ix_b
ON don_hang (status, created_at, customer_id);
~~~

Both indexes contain the exact same three columns, yet they are **not equivalent**.

- For `WHERE customer_id = 10 AND status = 'PAID' AND created_at >= ...`, `ix_a` has two consecutive leading equality conditions followed by a time range.
- For `WHERE status = 'PAID' AND created_at >= ...`, `ix_b` has two matching leading conditions, whereas `ix_a` lacks a condition on its leading `customer_id` column.
- For `WHERE customer_id = 10 ORDER BY created_at DESC`, `ix_a` does not automatically return global `created_at` order within customer 10 because `status` sits in between.

This lesson focuses on **"Index Column Order and Filter Patterns"** in the **Indexes and Query Plans** chapter of the **Database SQL** module. You will learn how to read queries, propose column orders, verify with `EXPLAIN`, and avoid mechanical rules such as "always put the most selective column first".

The examples use **PostgreSQL** and B-tree, the default index type for standard `CREATE INDEX`. Optimizer behavior can vary by version, data distribution, statistics, correlation, row counts, and I/O cost. The principles below represent **methods of analysis and verification**, not a guarantee that the optimizer will always pick a specific index.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Explain the meaning of a **multi-column index key** and physical/logical ordering in a B-tree.
2. Recognize the roles of **equality (`=`)**, **range (`<`, `>`, `BETWEEN`)**, and **`IN`** conditions on leading columns.
3. Understand the **leftmost prefix** rule in determining which portion of an index can narrow a scan.
4. Know when a filtered column appears in an index yet **cannot significantly narrow the scan range**.
5. Choose column order for queries with `WHERE`, `ORDER BY`, `LIMIT`, `JOIN`, and pagination.
6. Distinguish indexes with the same column set in **different orders**, and single-column vs. composite indexes.
7. Understand why "most selective column first" **is not an absolute rule**.
8. Know when to consider **partial indexes**, **expression indexes**, and **covering indexes with INCLUDE**.
9. Handle patterns with `OR`, `IS NULL`, `LIKE`, and functions wrapped around columns.
10. Read key indicators in `EXPLAIN (ANALYZE, BUFFERS)`: `Index Cond`, `Filter`, `Sort`, `Bitmap Index Scan`.
11. Evaluate trade-offs among read speed, index count, storage size, and write cost.
12. Apply these concepts to exercises choosing column order for diverse workloads.

## 2. Visualizing a Multi-Column B-tree as a Sorted List

A B-tree index on:

~~~sql
(customer_id, status, created_at)
~~~

can be visualized from left to right:

~~~text
customer_id    status       created_at
--------------------------------------
10             CANCELLED    ...
10             NEW          ...
10             PAID         2026-10-05 ...
10             PAID         2026-10-12 ...
20             CANCELLED    ...
20             NEW          ...
20             PAID         2026-10-04 ...
20             PAID         2026-10-09 ...
30             NEW          ...
30             PAID         ...
...
~~~

This is a **conceptual model**, not an exact snapshot of index pages on disk. A B-tree organizes keys so it can seek to a position and scan entries in index-key order.

Comparison order runs **from the first column, then to subsequent columns**:

1. Compare `customer_id`.
2. If `customer_id` ties, compare `status`.
3. If both tie, compare `created_at`.

The key takeaway: `created_at` values across **different statuses** do not necessarily form a single unified chronological sequence for a customer.

### 2.1. A Memory Aid

~~~text
INDEX(a, b, c)

Major groups: a
  └── Within each a, subgroups: b
        └── Within each (a,b), sorted by: c
~~~

Therefore:

- Knowing `a = ?` jumps into one major group.
- Knowing `a = ? AND b = ?` jumps into a smaller subgroup.
- Also knowing a range on `c` can further bound the read range.
- Knowing only `c = ?` without `a` or `b` generally lacks the same contiguous-prefix advantage.

However, this describes standard B-tree lookup mechanics. Some versions/optimizers have options such as **skip scan**, full index scans, or bitmap combinations, so you should never claim "without the leading column, an index cannot be used at all".

## 3. Preparing the Practice Table

The SQL statements below use PostgreSQL. The table is created as a `TEMP TABLE` so it exists only for the **current connection session**; if you open a new connection, recreate it.

### 3.1. Creating the Orders Table

~~~sql
CREATE TEMP TABLE idx324_don_hang (
    id INTEGER PRIMARY KEY,
    customer_id INTEGER NOT NULL,
    status TEXT NOT NULL
        CHECK (status IN ('NEW', 'PAID', 'CANCELLED')),
    created_at TIMESTAMP NOT NULL,
    total NUMERIC(12,2) NOT NULL
        CHECK (total >= 0),
    region TEXT,
    archived_at TIMESTAMP,
    code TEXT NOT NULL UNIQUE
);
~~~

Each row represents **one order**:

- `id`: primary key.
- `customer_id`: customer identifier.
- `status`: order status.
- `created_at`: order creation timestamp, using timezone-naive TIMESTAMP for practice convenience.
- `total`: order total amount.
- `region`: geographic region, nullable.
- `archived_at`: archive timestamp, NULL when not archived.
- `code`: unique order code, e.g. `ORD-00005`.

PRIMARY KEY and UNIQUE automatically create the appropriate index mechanisms in PostgreSQL. We will deliberately add indexes for **business query patterns**, rather than treating the PK index on `id` as the answer to every query.

### 3.2. Inserting 25 Sample Orders

~~~sql
INSERT INTO idx324_don_hang
    (id, customer_id, status, created_at, total, region, code)
SELECT
    v.id,
    v.customer_id,
    v.status,
    v.created_text::TIMESTAMP,
    v.total,
    v.region,
    'ORD-' || LPAD(v.id::TEXT, 5, '0')
FROM (
    VALUES
        ( 1, 10, 'NEW',       '2026-10-01 09:00:00', 120, 'BAC'),
        ( 2, 10, 'PAID',      '2026-10-05 15:00:00', 200, 'BAC'),
        ( 3, 10, 'PAID',      '2026-10-05 15:00:00', 300, 'BAC'),
        ( 4, 10, 'CANCELLED', '2026-10-06 12:00:00',  80, 'BAC'),
        ( 5, 10, 'PAID',      '2026-10-12 09:00:00', 500, 'BAC'),

        ( 6, 20, 'NEW',       '2026-10-01 11:00:00',  90, 'NAM'),
        ( 7, 20, 'PAID',      '2026-10-04 08:00:00', 300, 'NAM'),
        ( 8, 20, 'PAID',      '2026-10-09 09:00:00', 180, 'NAM'),
        ( 9, 20, 'PAID',      '2026-10-20 14:00:00', 230, 'NAM'),
        (10, 20, 'CANCELLED', '2026-11-02 17:00:00',  60, 'NAM'),

        (11, 30, 'NEW',       '2026-10-07 10:00:00', 110, 'TRUNG'),
        (12, 30, 'PAID',      '2026-10-10 10:00:00', 130, 'TRUNG'),
        (13, 30, 'PAID',      '2026-10-18 18:00:00', 350, 'TRUNG'),
        (14, 30, 'PAID',      '2026-11-03 10:00:00', 220, 'TRUNG'),

        (15, 40, 'NEW',       '2026-10-13 10:00:00', 150, 'BAC'),
        (16, 40, 'PAID',      '2026-10-15 10:00:00', 400, 'BAC'),
        (17, 40, 'PAID',      '2026-10-21 10:00:00', 310, 'BAC'),
        (18, 40, 'PAID',      '2026-11-01 09:00:00', 700, 'BAC'),

        (19, 50, 'PAID',      '2026-10-11 10:00:00',  40, 'NAM'),
        (20, 50, 'PAID',      '2026-10-16 10:00:00', 450, 'NAM'),
        (21, 50, 'NEW',       '2026-10-22 10:00:00', 200, 'NAM'),
        (22, 50, 'PAID',      '2026-11-04 12:00:00', 600, 'NAM'),

        (23, 60, 'NEW',       '2026-10-03 10:00:00', 100, 'TRUNG'),
        (24, 60, 'PAID',      '2026-10-30 10:00:00', 270, 'TRUNG'),
        (25, 60, 'PAID',      '2026-11-08 10:00:00', 390, NULL)
) AS v(id, customer_id, status, created_text, total, region);
~~~

Intentional traits built into the dataset:

- Customer `10` has two PAID orders with the **exact same timestamp**: IDs 2 and 3. We will use `id` as a tie-breaker for sorting and pagination.
- Customer `20` has NEW, PAID, and CANCELLED orders.
- Several orders fall in November to test October range boundaries.
- Order ID 25 has `region IS NULL` to practice NULL conditions.
- `status` has only a few distinct values, while `customer_id` has more grouping values.

### 3.3. Marking Two Orders as Archived

~~~sql
UPDATE idx324_don_hang
SET archived_at = TIMESTAMP '2026-11-10 00:00:00'
WHERE id IN (4, 10);
~~~

Thus, initially only **two rows have non-NULL archived_at**. The partial index section will filter unarchived orders using `archived_at IS NULL`.

### 3.4. Updating Statistics

~~~sql
ANALYZE idx324_don_hang;
~~~

PostgreSQL needs statistics to estimate row counts and choose plans. For **temporary tables**, run ANALYZE explicitly in your practice session when inspecting the planner; auto-analyze does not process temporary tables like regular tables.

### 3.5. Checking the Data Overview

~~~sql
SELECT
    status,
    COUNT(*) AS so_don
FROM idx324_don_hang
GROUP BY status
ORDER BY status;
~~~

Expected:

| status | so_don |
|---|---:|
| CANCELLED | 2 |
| NEW | 6 |
| PAID | 17 |

~~~sql
SELECT
    customer_id,
    COUNT(*) AS so_don
FROM idx324_don_hang
GROUP BY customer_id
ORDER BY customer_id;
~~~

Expected: customer 10 has 5 orders, 20 has 5, 30 has 4, 40 has 4, 50 has 4, 60 has 3; total **25 orders**.

~~~sql
SELECT COUNT(*) AS so_don_thang_10
FROM idx324_don_hang
WHERE created_at >= TIMESTAMP '2026-10-01'
  AND created_at <  TIMESTAMP '2026-11-01';
~~~

Expected: **20 orders** in October.

**Note on plans:** 25 rows is far too small to reliably compare performance across indexes. PostgreSQL may pick `Seq Scan` because reading the entire table costs less than traversing a B-tree. We use the small table to **understand logical results**, while the EXPLAIN and larger-dataset sections illustrate how to **verify performance**.

## 4. Start from Query Patterns, Not from "Which Columns Need an Index?"

Suppose the system has these requirements:

**Pattern A:** a customer's PAID order history, newest first:

~~~sql
SELECT id, created_at, total
FROM idx324_don_hang
WHERE customer_id = 10
  AND status = 'PAID'
ORDER BY created_at DESC, id DESC
LIMIT 10;
~~~

**Pattern B:** all PAID orders in October:

~~~sql
SELECT id, customer_id, created_at
FROM idx324_don_hang
WHERE status = 'PAID'
  AND created_at >= TIMESTAMP '2026-10-01'
  AND created_at <  TIMESTAMP '2026-11-01'
ORDER BY created_at DESC, id DESC;
~~~

**Pattern C:** all statuses for one customer, sorted by creation time:

~~~sql
SELECT id, status, created_at
FROM idx324_don_hang
WHERE customer_id = 10
ORDER BY created_at DESC, id DESC;
~~~

**Pattern D:** querying by creation time regardless of customer or status:

~~~sql
SELECT id, customer_id, status, created_at
FROM idx324_don_hang
WHERE created_at >= TIMESTAMP '2026-11-01'
ORDER BY created_at DESC;
~~~

These four patterns are not served equally well by a single index. You **must know which patterns truly matter, their frequency, volume, latency requirements, and data ratios** before choosing indexes.

### 4.1. Query Matrix

| Pattern | Equality Conditions | Range Conditions | Sort | Suggested Key Order |
|---|---|---|---|---|
| A | `customer_id`, `status` | None or `created_at` | `created_at DESC, id DESC` | `(customer_id, status, created_at DESC, id DESC)` |
| B | `status` | `created_at` | `created_at DESC, id DESC` | `(status, created_at DESC, id DESC)` |
| C | `customer_id` | None | `created_at DESC, id DESC` | `(customer_id, created_at DESC, id DESC)` |
| D | None | `created_at` | `created_at DESC` | `(created_at DESC)` or another form by workload |

These are **candidates to test**, not a requirement to create all four indexes. On a system with heavy INSERT/UPDATE/DELETE traffic, four new indexes can incur substantial write and storage overhead.

## 5. Composite Indexes: Equality Conditions in the Left Prefix

Create the candidate index for pattern A:

~~~sql
CREATE INDEX idx324_customer_status_created
ON idx324_don_hang (
    customer_id,
    status,
    created_at DESC,
    id DESC
);
~~~

A matching query:

~~~sql
SELECT
    id,
    customer_id,
    status,
    created_at,
    total
FROM idx324_don_hang
WHERE customer_id = 10
  AND status = 'PAID'
  AND created_at >= TIMESTAMP '2026-10-01'
  AND created_at <  TIMESTAMP '2026-11-01'
ORDER BY created_at DESC, id DESC;
~~~

Result on the sample dataset:

| id | customer_id | status | created_at |
|---:|---:|---|---|
| 5 | 10 | PAID | 2026-10-12 09:00:00 |
| 3 | 10 | PAID | 2026-10-05 15:00:00 |
| 2 | 10 | PAID | 2026-10-05 15:00:00 |

### 5.1. Reading the Query Structure

~~~text
INDEX(customer_id, status, created_at DESC, id DESC)
      │             │          │               │
      =10           ='PAID'    >= and <       ORDER BY tie-breaker
      └── two leading equality conditions ──┘
~~~

- `customer_id = 10` selects one customer group.
- `status = 'PAID'` selects the status subgroup within that customer.
- `created_at >= ... AND created_at < ...` bounds the time range within the subgroup.
- `ORDER BY created_at DESC, id DESC` matches the direction of the remaining sort keys.

With suitable data distribution, the index can both **filter and return ordered rows** without a large sort.

### 5.2. Why Does ID Come Last?

Creation dates and times can tie (IDs 2 and 3). If you only write `ORDER BY created_at DESC`, two rows with identical timestamps have no deterministic order per application requirements.

Adding `id DESC` provides:

- Deterministic ordering among rows sharing the same `created_at`.
- More stable cursor-based pagination.
- Alignment with the index key ordering.

Do not treat an index as implicitly establishing an "arbitrary but good enough" order for tied keys if ORDER BY omits the tie-breaker rule.

### 5.3. Column Order in WHERE Need Not Match Index Order

Two logically equivalent WHERE clauses:

~~~sql
WHERE customer_id = 10
  AND status = 'PAID'
~~~

and:

~~~sql
WHERE status = 'PAID'
  AND customer_id = 10
~~~

Typically the optimizer recognizes them as the exact same equality conditions. **The order of AND predicates in WHERE does not alter index structure**. What matters is which column appears at **which position in CREATE INDEX** and its predicate type.

## 6. Leftmost Prefix Rule

With a B-tree:

~~~sql
(customer_id, status, created_at)
~~~

broadly speaking, these cases have different lookup advantages:

| Predicate | Prefix Usable Under the Basic Rule |
|---|---|
| `customer_id = 10` | First column |
| `customer_id = 10 AND status = 'PAID'` | First two columns |
| `customer_id = 10 AND status = 'PAID' AND created_at >= ...` | Two equalities, then third-column range |
| `status = 'PAID'` | Missing first column, less favorable under standard prefix model |
| `created_at >= ...` | Missing first two columns, less favorable under standard prefix model |
| `customer_id = 10 AND created_at >= ...` | Uses `customer_id` prefix; skips middle `status` column |

In PostgreSQL, a more precise description is: **equality constraints on leading columns** and the first inequality on the next column typically define the contiguous range that can be scanned. Conditions on trailing columns can still be evaluated during the index scan, though they do not necessarily narrow the scanned range significantly.

### 6.1. Missing a Middle Column

~~~sql
SELECT id, status, created_at
FROM idx324_don_hang
WHERE customer_id = 10
  AND created_at >= TIMESTAMP '2026-10-05'
ORDER BY created_at DESC;
~~~

With index `(customer_id, status, created_at)`:

- `customer_id = 10` is useful.
- There is no fixed constraint on `status`.
- Customer 10's rows are still grouped by `status` before sorting by `created_at`.
- Therefore, this index **does not automatically satisfy ORDER BY created_at DESC** across all of customer 10.

If this query runs frequently, an index `(customer_id, created_at DESC)` may be more suitable.

### 6.2. Important Exception: Skip Scan and Optimizer Choices

Certain PostgreSQL versions/mechanisms can use **skip scan** on multi-column B-trees: iterating lookups across distinct values of an unconstrained leading column to leverage conditions on trailing columns. Feasibility and benefit depend on version, distinct value count, distribution, and cost.

Additionally, the planner can scan the entire index and filter, or choose `Bitmap Index Scan`/`Seq Scan`. Therefore, understand the leftmost prefix rule as **a design principle for narrowing access ranges**, not a rigid law saying "without the leading column, PostgreSQL can never use the index".

### 6.3. Why Does the Distinct Count of the Leading Column Matter?

If the leading column has very few distinct values, skipping across groups may be viable. If it has millions of distinct values, repeating lookups per group may not be economical.

This is one reason you need **statistics and EXPLAIN on real data**, rather than mechanically applying a single trick to every database.

## 7. Equality Conditions, Range Conditions, and Column Order

Common pattern:

~~~sql
WHERE a = ?
  AND b = ?
  AND c >= ?
  AND c < ?
~~~

A natural candidate:

~~~sql
(a, b, c)
~~~

Because the leading equality conditions pinpoint the group, and the range on `c` bounds the slice within that group.

### 7.1. Comparison Example

Suppose a frequent query is:

~~~sql
SELECT id, created_at
FROM idx324_don_hang
WHERE customer_id = 20
  AND status = 'PAID'
  AND created_at >= TIMESTAMP '2026-10-01'
  AND created_at <  TIMESTAMP '2026-11-01';
~~~

Result set: IDs **7, 8, 9** (ignoring order since SELECT has no ORDER BY).

Candidate:

~~~sql
(customer_id, status, created_at)
~~~

usually aligns well with **equality–equality–range** conditions.

Changing it to:

~~~sql
(created_at, customer_id, status)
~~~

places the time range on the first column; if October accounts for a huge share of data, the index may have to inspect many orders in that range before filtering down to the target customer and status.

### 7.2. Putting a Range Condition Before an Equality Column Can Reduce Filtering Efficiency

Consider:

~~~sql
(customer_id, created_at, status)
~~~

with:

~~~sql
WHERE customer_id = 20
  AND created_at >= TIMESTAMP '2026-10-01'
  AND created_at <  TIMESTAMP '2026-11-01'
  AND status = 'PAID'
~~~

The B-tree can still check `status = 'PAID'` inside the index. However, because `created_at` varies over a range, the trailing `status` usually cannot narrow the scan range the same way an equality `status` preceding the range would.

**Practical rule:** if a query has equality conditions on some columns and a range condition on one column, **try** placing the required equality columns first, then the range column. Afterward, check ORDER BY requirements and other queries before finalizing.

### 7.3. Not Every Comparison Reduces Simply to "= or range"

`IN`, `IS NULL`, `IS NOT DISTINCT FROM`, prefix `LIKE`, row comparisons, and complex expressions have distinct optimizer behaviors. When choosing column order, know **the operators and operator classes** supported by the index, rather than looking solely at column names.

## 8. Should the Most Selective Column Always Come First?

**No.** The advice "put the most selective column first" helps in some situations, but is not a universal optimization rule for composite B-trees.

### 8.1. What Is Selectivity?

A condition is highly selective when it retains **few rows** in the table.

Examples on the 25 sample orders:

- `status = 'PAID'` retains 17/25 orders → not very selective.
- `customer_id = 60` retains 3/25 orders → more selective on this small set.
- `id = 5` retains 1/25 orders → very selective, though PRIMARY KEY already has an index.

Selectivity depends on **specific values, distribution, and statistics**, not merely column data types.

### 8.2. Two Columns Both Using Equality

If a query **always** has:

~~~sql
WHERE customer_id = 10
  AND status = 'PAID'
~~~

both indexes:

~~~sql
(customer_id, status)
(status, customer_id)
~~~

have equality conditions on their first two columns, so both can isolate the matching key region. There is no simple reason to guarantee one order always wins based solely on single-column selectivity.

However:

- `(customer_id, status)` also supports **customer_id-only** filter patterns.
- `(status, customer_id)` also supports **status-only** filter patterns.
- If `created_at` and ORDER BY are involved, column placement becomes even more consequential.

### 8.3. The Right Question Is "Which Prefix Does the Workload Need?"

If the app almost always loads **orders for a customer**, putting `customer_id` first maximizes prefix reuse.

If the app frequently runs reports on **all recent PAID orders**, putting `status` or `created_at` first may fit better.

If both workloads are critical, you may need **two different indexes**, or rethink query structure, partial indexes, summary/reporting tables, etc., after weighing real costs.

### 8.4. Low-Cardinality Status Columns Are Not Inherently Useless

`status` has only three values yet can still be valuable in `(status, created_at)` when:

- The status condition identifies a reporting segment.
- The `created_at` condition sharply narrows the range within that segment.
- Results require `ORDER BY created_at`.
- The query runs frequently with a small `LIMIT`.

Conversely, a single-column index on `status` where PAID makes up the majority may not offer enough benefit for the planner to skip `Seq Scan`.

## 9. Pattern: Filter Status First, Time Second

For a report of all PAID orders in October without a customer filter:

~~~sql
SELECT
    id,
    customer_id,
    created_at
FROM idx324_don_hang
WHERE status = 'PAID'
  AND created_at >= TIMESTAMP '2026-10-01'
  AND created_at <  TIMESTAMP '2026-11-01'
ORDER BY created_at DESC, id DESC;
~~~

Result: **13 PAID orders** in October on the sample dataset.

Candidate:

~~~sql
CREATE INDEX idx324_status_created
ON idx324_don_hang (
    status,
    created_at DESC,
    id DESC
);
~~~

### 9.1. Why Is the Customer-First Index Not the Primary Candidate?

The index created earlier:

~~~sql
(customer_id, status, created_at DESC, id DESC)
~~~

sorts by customer first. Within each customer, status and timestamp are ordered; aggregating PAID orders across **all customers** leaves `customer_id` unconstrained, so dates do not form a single global contiguous sequence.

Index `(status, created_at DESC, id DESC)` fits customer-agnostic queries better because after `status = 'PAID'`, the timestamp keys are contiguous.

### 9.2. Should customer_id Be Added at the End?

If the query always returns `customer_id`, you can consider:

~~~sql
CREATE INDEX idx324_status_created_cover
ON idx324_don_hang (
    status,
    created_at DESC,
    id DESC
)
INCLUDE (customer_id);
~~~

`customer_id` in `INCLUDE` is a **payload column**. It can enable index-only scans if other conditions align, yet **does not become a key column for searching/sorting**. Later sections analyze this further.

### 9.3. Do Not Duplicate Every Candidate Index in Production

The `CREATE INDEX` statements in this lesson are comparison examples. Keeping both `idx324_status_created` and `idx324_status_created_cover` simultaneously on a small table is unnecessary in a real application; evaluate, pick the right structure, and remove overlapping indexes that add no benefit.

## 10. Pattern: Filter by Customer, All Statuses, Sorted by Time

Consider a history request for **all orders of customer 10**:

~~~sql
SELECT
    id,
    status,
    created_at,
    total
FROM idx324_don_hang
WHERE customer_id = 10
ORDER BY created_at DESC, id DESC;
~~~

Result set (in desired order):

| id | status | created_at |
|---:|---|---|
| 5 | PAID | 2026-10-12 09:00 |
| 4 | CANCELLED | 2026-10-06 12:00 |
| 3 | PAID | 2026-10-05 15:00 |
| 2 | PAID | 2026-10-05 15:00 |
| 1 | NEW | 2026-10-01 09:00 |

### 10.1. Why Might (customer_id, status, created_at) Need a SORT?

After `customer_id = 10`, that index sorts rows by `status` first, and only then by `created_at` within each status group.

Yet the query needs all statuses **interleaved and sorted by created_at**. Hence, the index order does not automatically satisfy ORDER BY.

A better candidate:

~~~sql
CREATE INDEX idx324_customer_created
ON idx324_don_hang (
    customer_id,
    created_at DESC,
    id DESC
);
~~~

For a given customer, the trailing two keys directly represent the display order needed.

### 10.2. Two Indexes Sharing Columns Serve Two Different Patterns

| Index | Best For Which Pattern? |
|---|---|
| `(customer_id, status, created_at DESC, id DESC)` | Customer + specific status + time |
| `(customer_id, created_at DESC, id DESC)` | All statuses for a customer + time |

If pattern A is rare while pattern C is very frequent, keeping the first index just because it "has more columns" is not a sound default.

### 10.3. Extra Columns Do Not Always Help

An index with an extra `status` column inserted in the middle can **lose the ability to directly satisfy ordering by created_at** for queries that do not filter on status.

This is a classic illustration that **more columns does not equal more benefit**. Column order is at least as important as which columns are included.

## 11. ORDER BY Combined with LIMIT: Indexes Also Support Early Stopping

A UI query often fetches only the ten newest orders:

~~~sql
SELECT
    id,
    created_at,
    total
FROM idx324_don_hang
WHERE customer_id = 10
  AND status = 'PAID'
ORDER BY created_at DESC, id DESC
LIMIT 10;
~~~

If an index matches both filtering and ordering, PostgreSQL can walk the index and **stop as soon as enough matching rows are gathered**, instead of scanning/filtering and sorting the entire result set first.

### 11.1. When Extra Filters Exist

Suppose:

~~~sql
WHERE customer_id = 10
  AND status = 'PAID'
  AND total >= 300
ORDER BY created_at DESC, id DESC
LIMIT 10
~~~

With index `(customer_id, status, created_at DESC, id DESC)`, `total` is not in the key. PostgreSQL may have to read/check additional rows before accumulating 10 orders with `total >= 300`.

If `total` is a frequent and highly selective filter, a different structure might be needed, though placing `total` before `created_at` interferes with serving `ORDER BY created_at`. Index selection must balance **strong filtering** against **sorting/early stopping**.

### 11.2. Without ORDER BY, LIMIT Does Not Mean "Newest"

~~~sql
SELECT *
FROM idx324_don_hang
WHERE customer_id = 10
LIMIT 3;
~~~

This query does not guarantee the three newest orders; return order can change depending on the plan. To get "newest", you must include `ORDER BY created_at DESC, id DESC`.

## 12. ASC, DESC, NULLS FIRST/LAST, and Composite Indexes

PostgreSQL B-trees can be traversed forward or backward. With a **single sort column**, an ascending index can support both ascending and descending orders via appropriate scan direction.

However, with **multiple columns having mixed sort directions**, key order and direction selection can matter.

### 12.1. Two Columns in the Same Direction

~~~sql
ORDER BY created_at DESC, id DESC
~~~

Candidate:

~~~sql
(customer_id, created_at DESC, id DESC)
~~~

after `customer_id = ?` can return the exact order, and uniformly reversed index configurations can also be scanned backward to satisfy it.

### 12.2. Two Columns in Opposite Directions

~~~sql
ORDER BY created_at DESC, id ASC
~~~

If this is an important pattern, a specific index:

~~~sql
CREATE INDEX idx324_customer_mixed_sort
ON idx324_don_hang (
    customer_id,
    created_at DESC,
    id ASC
);
~~~

can help. A backward scan over `(created_at ASC, id ASC)` generally flips **both directions**, rather than turning into `created_at DESC, id ASC`.

### 12.3. Nullable Columns

`created_at` in our dataset is NOT NULL, while `region` is nullable. If a report uses:

~~~sql
ORDER BY region ASC NULLS LAST
~~~

you must know the DBMS's NULL ordering rules. In PostgreSQL, default NULL placement ties to ASC/DESC direction; an index can explicitly declare:

~~~sql
CREATE INDEX idx324_region_order
ON idx324_don_hang (region ASC NULLS LAST);
~~~

If a query requests `DESC NULLS LAST` alongside multiple columns, verify the exact order/index directions. Still, NULL ordering does not change the core nature: **leftmost key columns still group before trailing columns**.

## 13. WHERE IN, Multiple Equality Groups, and Global Ordering

A predicate:

~~~sql
WHERE status IN ('NEW', 'PAID')
~~~

amounts to selecting **multiple values** of the status column. With index:

~~~sql
(status, created_at DESC)
~~~

the NEW and PAID rows live in **two separate status groups**.

If the query is:

~~~sql
SELECT id, status, created_at
FROM idx324_don_hang
WHERE status IN ('NEW', 'PAID')
ORDER BY created_at DESC, id DESC;
~~~

it requires merging both groups by date. An index grouped by status first does not automatically guarantee global date order; PostgreSQL may need a Sort or a plan merging streams as appropriate.

### 13.1. IN on a Leading Column Can Still Help

An IN condition does not render an index useless. The planner can perform appropriate lookups/range scans for values in the IN list, or use a bitmap/other plan.

However, when **ORDER BY excludes status**, remember that results across multiple status values must be re-sorted.

### 13.2. Customer Example

~~~sql
SELECT id, customer_id, created_at
FROM idx324_don_hang
WHERE customer_id IN (10, 20)
ORDER BY created_at DESC, id DESC;
~~~

Index `(customer_id, created_at DESC)` can help locate the two customer groups, yet rows across the two groups **do not automatically** form a single globally ordered `created_at` sequence. Do not confuse "having an ORDER BY column in the index structure" with "the index satisfies every ORDER BY regardless of multiple values on leading columns".

## 14. Time-Range Conditions and Columns Wrapped in Functions

A common pattern:

~~~sql
WHERE created_at >= TIMESTAMP '2026-10-01'
  AND created_at <  TIMESTAMP '2026-11-01'
~~~

This is a **half-open interval**: covering from the start of October up to just before the start of November.

### 14.1. Why Not Just Use BETWEEN with the End Date?

~~~sql
WHERE created_at BETWEEN
      TIMESTAMP '2026-10-01'
  AND TIMESTAMP '2026-10-31'
~~~

For a TIMESTAMP column containing hours and minutes, the bound `2026-10-31 00:00:00` misses almost all of October 31. A half-open interval up to `2026-11-01` is far safer and fits range scans on timestamp indexes.

### 14.2. Functions Applied to Columns Can Hinder Regular Index Usage

~~~sql
WHERE created_at::DATE = DATE '2026-10-05'
~~~

A regular index on `created_at` stores timestamp values, not `created_at::DATE` directly. The planner may have to scan and evaluate the expression or pick a different plan.

Rewriting as:

~~~sql
WHERE created_at >= TIMESTAMP '2026-10-05'
  AND created_at <  TIMESTAMP '2026-10-06'
~~~

usually works much better with a B-tree on `created_at` because it compares directly against the column.

### 14.3. If Business Logic Always Filters by Date, Consider an Expression Index

On a **timezone-naive** TIMESTAMP column as in our dataset:

~~~sql
CREATE INDEX idx324_created_day_expr
ON idx324_don_hang ((created_at::DATE));
~~~

Then a query using the matching expression can leverage the index:

~~~sql
SELECT id, created_at
FROM idx324_don_hang
WHERE created_at::DATE = DATE '2026-10-05';
~~~

However, expression indexes add storage and write cost. If the expression appears only occasionally, writing a time range on the raw column index is often cleaner.

**Note:** casting `TIMESTAMPTZ` to DATE depends on the session timezone, and does not share the same immutability properties as casting timezone-naive TIMESTAMP. Do not blindly copy this expression index for arbitrary column types without verifying immutability and business date semantics.

## 15. OR and Combining Multiple Indexes

Consider the query:

~~~sql
SELECT id, customer_id, status
FROM idx324_don_hang
WHERE customer_id = 10
   OR status = 'CANCELLED';
~~~

Two conditions sit on **two different columns** joined by OR.

PostgreSQL may consider:

- `Seq Scan` followed by filtering.
- A bitmap plan combining multiple indexes, such as `BitmapOr` over bitmap index scans when suitable indexes exist.
- Another plan depending on statistics and cost.

### 15.1. A Composite Index Does Not Automatically Solve Every OR

An index:

~~~sql
(customer_id, status)
~~~

is well-organized for `customer_id = ? AND status = ?`, whereas OR ("customer 10 **or** any CANCELLED order") is the union of two distinct data regions.

Two single-column indexes or two candidates matching the two branches may be needed, though if most of the table is selected, Seq Scan can still win.

### 15.2. Never Turn OR into AND

~~~sql
WHERE customer_id = 10
  AND status = 'CANCELLED'
~~~

differs completely from:

~~~sql
WHERE customer_id = 10
   OR status = 'CANCELLED'
~~~

The first selects only customer 10's CANCELLED orders; the second selects **all orders of customer 10 plus all CANCELLED orders of every customer**. Changing logic "to use an index faster" is wrong if it alters business requirements.

### 15.3. OR on the Same Column

~~~sql
WHERE status = 'NEW'
   OR status = 'PAID'
~~~

can be written concisely as:

~~~sql
WHERE status IN ('NEW', 'PAID')
~~~

This cleanly expresses a value set, though index usage and plans still need measuring. Do not assume rewriting OR to IN yields identical plans or always runs faster across all DBMSs.

## 16. IS NULL and IS NOT NULL

The `region` column allows NULL. Order ID 25 has a NULL region.

~~~sql
SELECT id, customer_id, region
FROM idx324_don_hang
WHERE region IS NULL;
~~~

Result: **ID 25**.

### 16.1. PostgreSQL B-trees Can Store and Search NULLs

In PostgreSQL, B-trees can support `IS NULL` conditions depending on index structure and plan. Do not assume "indexes exclude NULLs" as a universal rule across all DBMSs.

Candidate example:

~~~sql
CREATE INDEX idx324_region_created
ON idx324_don_hang (region, created_at DESC);
~~~

With:

~~~sql
WHERE region IS NULL
ORDER BY created_at DESC
~~~

the leading column narrows to the NULL group, and `created_at` can support ordering within that group.

### 16.2. IS NOT NULL Is Usually Broad

If 24/25 orders have non-NULL region, the condition:

~~~sql
WHERE region IS NOT NULL
~~~

selects nearly the entire table. The planner may find `Seq Scan` more economical than going through an index. **Able to use an index** does not mean **should use an index**.

### 16.3. Partial Indexes for Nullable Data

If the system frequently processes unarchived orders:

~~~sql
WHERE archived_at IS NULL
~~~

you can build a partial index containing only rows matching that predicate. This pattern is useful when the active subset is much smaller than historical data, as covered in Section 18.

## 17. LIKE, ILIKE, and String Prefixes

The `code` column holds values such as `ORD-00001`, `ORD-00005`.

### 17.1. Exact Code Lookup

~~~sql
SELECT id, code
FROM idx324_don_hang
WHERE code = 'ORD-00005';
~~~

`code` has a UNIQUE constraint, so PostgreSQL already has an index for exact lookups; creating an identical extra B-tree is usually unnecessary.

### 17.2. LIKE with a Fixed Prefix

~~~sql
SELECT id, code
FROM idx324_don_hang
WHERE code LIKE 'ORD-0001%';
~~~

This pattern has a known leading string prefix. In PostgreSQL, whether a B-tree serves prefix LIKE depends on **collation/operator class**. With non-C collations, a pattern operator class may be needed:

~~~sql
CREATE INDEX idx324_code_pattern
ON idx324_don_hang (code text_pattern_ops);
~~~

This is an **additional candidate** index if the real workload frequently runs prefix searches and the existing UNIQUE index does not satisfy that condition/collation well.

### 17.3. LIKE with a Leading Wildcard

~~~sql
WHERE code LIKE '%0005'
~~~

String B-trees generally **cannot jump straight to a contiguous range from a suffix alone**. If substring/suffix search is a common requirement, PostgreSQL can use the `pg_trgm` extension and suitable GIN/GiST indexes when the extension is available and conditions use supported operators.

Do not add extensions and multiple indexes just to optimize a rare query, especially on small tables.

### 17.4. ILIKE and LOWER

~~~sql
WHERE code ILIKE 'ord-00005'
~~~

performs case-insensitive matching under appropriate semantics. A standard UNIQUE B-tree index on `code` does not automatically optimize arbitrary ILIKE queries.

For exact yet case-insensitive lookups:

~~~sql
SELECT id, code
FROM idx324_don_hang
WHERE LOWER(code) = 'ord-00005';
~~~

an expression index can help:

~~~sql
CREATE INDEX idx324_code_lower
ON idx324_don_hang (LOWER(code));
~~~

Still check whether normalizing the code, column type, or collation is cleaner. An expression index solves a specific expression pattern, not every arbitrary LIKE/ILIKE query.

## 18. Partial Indexes: Indexing Only Rows Matching a Common Condition

A **partial index** contains only rows satisfying a fixed condition defined when creating the index.

Suppose the system displays **unarchived** PAID orders for a customer:

~~~sql
SELECT
    id,
    created_at,
    total
FROM idx324_don_hang
WHERE customer_id = 10
  AND status = 'PAID'
  AND archived_at IS NULL
ORDER BY created_at DESC, id DESC;
~~~

You can consider:

~~~sql
CREATE INDEX idx324_paid_active_customer_date
ON idx324_don_hang (
    customer_id,
    created_at DESC,
    id DESC
)
WHERE status = 'PAID'
  AND archived_at IS NULL;
~~~

### 18.1. Why Omit status from the Key?

Every row **present** in this partial index already has `status = 'PAID'` and `archived_at IS NULL`. Hence, for queries restricted by that exact predicate, you do not need to reserve a leading key column for status.

The B-tree inside the partial index is organized primarily by:

~~~text
customer_id → created_at DESC → id DESC
~~~

within the **unarchived PAID subset**, not the entire table.

### 18.2. When Is a Partial Index Worth Considering?

When the predicate selects a **small and heavily queried subset**, a partial index can:

- Take less disk space than a full index.
- Reduce entries scanned for matching queries.
- Reduce maintenance overhead on rows outside the predicate, depending on update patterns.

In our lesson dataset, 17/25 orders are PAID and 23/25 are unarchived; a partial index does not prove dramatic savings here. Its real value must be verified on real data distributions.

### 18.3. The Query Must Imply the Partial Index Predicate

The query:

~~~sql
WHERE status = 'PAID'
  AND archived_at IS NULL
  AND customer_id = 10
~~~

clearly implies the partial index condition.

However:

~~~sql
WHERE customer_id = 10
~~~

says nothing about status or archived_at; the index holds only a subset of data, so it cannot serve as the sole source for all orders of customer 10.

Similarly:

~~~sql
WHERE status IN ('NEW', 'PAID')
~~~

does not imply PAID-only, so a partial index containing only PAID rows cannot cover the entire set by itself.

### 18.4. Prepared Statements and Generic Plans

In PostgreSQL, parameterized conditions:

~~~sql
WHERE status = $1
  AND archived_at IS NULL
~~~

may prevent the planner under a **generic plan** from proving that all values of `$1` satisfy `status = 'PAID'` in the partial index. A custom plan knowing the concrete value may behave differently.

Thus, a partial index that looks great on SQL with literals may still be skipped in some prepared statements, depending on plan mode and bound parameters. Always check plans **in the exact form the application executes**, not just EXPLAIN with hardcoded constants.

### 18.5. Do Not Use Volatile "NOW()" Bounds in Partial Index Definitions

A partial index predicate must satisfy index expression immutability requirements. A real-time shifting condition such as:

~~~sql
WHERE created_at >= NOW() - INTERVAL '7 days'
~~~

is not a valid way to create a partial index that continuously represents "the last seven days" in PostgreSQL, because `NOW()` is not immutable.

If you need time-window optimization, consider fixed policy-managed cutoffs, partitioning, BRIN, or another suitable design.

## 19. Covering Indexes and INCLUDE: Returned Columns Do Not Have to Be Keys

Suppose a screen frequently displays:

~~~sql
SELECT id, created_at, total, region
FROM idx324_don_hang
WHERE customer_id = 10
  AND status = 'PAID'
ORDER BY created_at DESC, id DESC;
~~~

We already have an index on:

~~~sql
(customer_id, status, created_at DESC, id DESC)
~~~

Yet `total` and `region` are absent from that index, so a standard Index Scan plan may need to fetch rows from the table (*heap*) to retrieve those two values.

### 19.1. INCLUDE Stores Payload Columns

~~~sql
CREATE INDEX idx324_customer_paid_cover
ON idx324_don_hang (
    customer_id,
    status,
    created_at DESC,
    id DESC
)
INCLUDE (total, region);
~~~

- Columns before `INCLUDE` are **B-tree keys** for searching and sorting.
- `total` and `region` are **payload columns** stored alongside, serving queries that read those columns without forcing them into B-tree sort order.
- `INCLUDE` **does not turn total into a range-filtering key** and does not support `ORDER BY total` simply because it is included.

### 19.2. Index-Only Scan Does Not Always Happen

Even when all SELECT columns are covered by an index, PostgreSQL must still respect **MVCC visibility**. `Index Only Scan` may have to visit the heap to check row visibility if the visibility map has not marked the corresponding pages all-visible.

On tables with frequent recent INSERT/UPDATEs or very small temporary tables, the optimizer may not pick Index Only Scan. Thus, INCLUDE **enables the possibility**, without guaranteeing "zero table reads".

### 19.3. Trade-Offs of INCLUDE

An index carrying extensive payload:

- Can become much larger.
- Consumes more I/O and buffer cache.
- Can add overhead to INSERT/UPDATEs.
- Not every column belongs in an index, especially wide or frequently updated columns.

Only INCLUDE columns that are read frequently and demonstrably pay off in `EXPLAIN` and benchmarks.

### 19.4. Do Not Confuse INCLUDE with Key Columns After a Range

Indexes:

~~~sql
(customer_id, status, created_at) INCLUDE (total)
~~~

and:

~~~sql
(customer_id, status, created_at, total)
~~~

are not equivalent. In the second index, `total` is a key column that can affect sorting/filtering structure; in the first, it is strictly payload.

## 20. Multiple Single-Column Indexes vs. One Composite Index?

Suppose we have:

~~~sql
CREATE INDEX idx324_customer_only
ON idx324_don_hang (customer_id);

CREATE INDEX idx324_status_only
ON idx324_don_hang (status);

CREATE INDEX idx324_created_only
ON idx324_don_hang (created_at);
~~~

PostgreSQL can consider **bitmap combinations** across indexes to satisfy AND/OR conditions, or scan one index and filter the rest.

### 20.1. BitmapAnd

A query:

~~~sql
WHERE customer_id = 10
  AND status = 'PAID'
~~~

can be executed via:

- An Index Scan on one suitable index.
- Bitmap Index Scans for customer and status, combined with `BitmapAnd` followed by heap access.
- A composite index `(customer_id, status)`.
- Seq Scan if cheap enough.

**There is no guarantee bitmaps always beat composites**. A matching composite index avoids combination overhead and preserves ORDER BY order, which a bitmap heap scan normally loses.

### 20.2. BitmapOr

A query:

~~~sql
WHERE customer_id = 10
   OR status = 'CANCELLED'
~~~

can use `BitmapOr` between two matching indexes. Yet if the result covers most of the table, Seq Scan may still win.

### 20.3. Composite Advantage for ORDER BY

An index:

~~~sql
(customer_id, status, created_at DESC, id DESC)
~~~

can satisfy the two-column filter and return results sorted by time, reducing Sort work.

A set of single-column indexes does not automatically preserve that order when combined via bitmaps. That is a major reason to pick a composite index when queries combine **filtering and sorting**.

### 20.4. When Might Single-Column Indexes Suffice?

- Many different queries each filter on just one column.
- Filter combinations vary unpredictably.
- The planner combines bitmaps effectively.
- Write load is high, making a proliferation of composite indexes for every WHERE variant too expensive.

**Base the choice on the workload**, rather than declaring one index style universally superior.

## 21. JOIN: Should the Join Key Lead the Index?

Consider an orders and customers model:

~~~sql
CREATE TEMP TABLE idx324_khach_hang (
    id INTEGER PRIMARY KEY,
    ten TEXT NOT NULL
);

INSERT INTO idx324_khach_hang (id, ten)
VALUES
    (10, 'An'),
    (20, 'Bình'),
    (30, 'Chi'),
    (40, 'Dũng'),
    (50, 'Hà'),
    (60, 'Lan');
~~~

Query:

~~~sql
SELECT
    kh.id,
    kh.ten,
    dh.id AS don_id,
    dh.created_at
FROM idx324_khach_hang AS kh
JOIN idx324_don_hang AS dh
    ON dh.customer_id = kh.id
WHERE kh.id = 10
  AND dh.status = 'PAID'
ORDER BY dh.created_at DESC, dh.id DESC;
~~~

Candidate `(customer_id, status, created_at DESC, id DESC)` fits well because the JOIN condition binds `customer_id = kh.id`, while status is also fixed.

### 21.1. Do Not Add Indexes to Every Column Just Because You See JOIN

- The customers table already has a PRIMARY KEY on `id`.
- The optimizer may choose nested loop, hash join, or merge join depending on row counts and filters.
- If a join scans most of both tables, an inner join-key index might not be used.
- Full-dataset aggregations or updates may access data differently from queries returning a handful of rows.

For queries starting from a specific customer, an index on `don_hang.customer_id` or a composite starting with that column is often worth considering. For reports spanning all customers, a customer-first index may not be the primary structure.

### 21.2. Foreign Keys Do Not Automatically Create Child-Table Indexes

In PostgreSQL, declaring a FOREIGN KEY on a child table **does not automatically create an index on the FK column**. If the app frequently joins, deletes parent rows, or looks up child rows by FK, consider adding an index on the child's FK column.

The sample `idx324_don_hang` table does not declare an FK on `customer_id`, yet the same reasoning for choosing JOIN indexes applies when real constraints are present.

## 22. Pagination: ORDER BY and Keyset Cursors

An orders UI may display multiple pages:

~~~sql
SELECT id, created_at, total
FROM idx324_don_hang
WHERE customer_id = 10
  AND status = 'PAID'
ORDER BY created_at DESC, id DESC
LIMIT 2 OFFSET 0;
~~~

On the sample data, the first page returns IDs **5, 3**. Next page:

~~~sql
SELECT id, created_at, total
FROM idx324_don_hang
WHERE customer_id = 10
  AND status = 'PAID'
ORDER BY created_at DESC, id DESC
LIMIT 2 OFFSET 2;
~~~

returns ID **2**.

### 22.1. Why Can Deep OFFSET Be Expensive?

Even with a good index, large OFFSETs can force PostgreSQL to walk and discard many rows before returning the requested page. If users frequently jump to deep pages, keyset/cursor pagination can often avoid much of that cost.

### 22.2. Keyset Pagination with Key (created_at, id)

Suppose the first page ends at:

~~~text
created_at = 2026-10-05 15:00:00
id = 3
~~~

The sort sequence is `created_at DESC, id DESC`. The next page only fetches rows whose key pair is **less than** the cursor:

~~~sql
SELECT id, created_at, total
FROM idx324_don_hang
WHERE customer_id = 10
  AND status = 'PAID'
  AND (created_at, id) <
      (TIMESTAMP '2026-10-05 15:00:00', 3)
ORDER BY created_at DESC, id DESC
LIMIT 2;
~~~

Result: **ID 2**. ID 2 shares the same timestamp as ID 3 yet has a smaller ID, so it appears after ID 3 in DESC order.

### 22.3. Suitable Index for the Cursor

~~~sql
(customer_id, status, created_at DESC, id DESC)
~~~

fits the two equality conditions followed by cursor order/pair comparison. B-trees support ordered tuple comparisons; exact performance still requires EXPLAIN.

Important conditions:

- `created_at` and `id` must uniquely determine order, with no unhandled ties.
- Both example columns are NOT NULL, so pair comparison avoids UNKNOWN from NULLs.
- When filters change between pages or rows are inserted/deleted, even keyset pagination requires an interface-level consistency policy.
- If sorted columns have opposite directions, the cursor comparison expression must be redesigned—never blindly copy the `<` from this example.

## 23. EXPLAIN: Verifying Hypotheses About Column Order

After proposing an index, inspect what plan PostgreSQL actually chooses.

### 23.1. EXPLAIN Does Not Run the SELECT

~~~sql
EXPLAIN
SELECT id, created_at, total
FROM idx324_don_hang
WHERE customer_id = 10
  AND status = 'PAID'
ORDER BY created_at DESC, id DESC
LIMIT 10;
~~~

Default `EXPLAIN` outputs the **estimated plan** without executing the SELECT to measure real runtime.

### 23.2. EXPLAIN ANALYZE Executes the Query

~~~sql
EXPLAIN (ANALYZE, BUFFERS)
SELECT id, created_at, total
FROM idx324_don_hang
WHERE customer_id = 10
  AND status = 'PAID'
ORDER BY created_at DESC, id DESC
LIMIT 10;
~~~

For SELECT, the statement executes to measure performance. For DML, `EXPLAIN ANALYZE INSERT/UPDATE/DELETE` also **executes the write**, so use it only in test environments or controlled transactions if you genuinely need to measure DML.

### 23.3. Common Plan Indicators

| Indicator | Execution Meaning |
|---|---|
| `Seq Scan` | Scans the table and filters |
| `Index Scan using ...` | Traverses the index, may fetch rows from the heap |
| `Index Only Scan using ...` | Uses index data; may still need heap visibility checks |
| `Bitmap Index Scan` | Builds row location bitmap from an index |
| `Bitmap Heap Scan` | Fetches rows from the bitmap |
| `BitmapAnd`, `BitmapOr` | Combines bitmaps across conditions |
| `Sort` | Sorting required |
| `Limit` | Caps returned row count |
| `Index Cond` | Conditions used in index access |
| `Filter` | Additional filter applied after part of the access path |
| `Rows Removed by Filter` | Rows discarded by the filter at that node |

`Index Cond` does not automatically mean every listed column **narrows** the scan range maximally. In multi-column B-trees, conditions on trailing columns may be evaluated within the index without bounding the range like leading equalities + first range column.

### 23.4. Estimated Rows vs. Actual Rows

The planner computes estimated `rows` from statistics; `EXPLAIN ANALYZE` reports actual row counts at each node (and loop counts).

If estimates diverge sharply from actuals, causes may include:

- Stale statistics.
- Skewed data distributions.
- Strong correlation between columns.
- Varying query parameters.
- Complex predicates hard for the optimizer to estimate.

Run **ANALYZE** and check statistics before concluding the index order is wrong.

### 23.5. Why Does a 25-Row Table Usually Seq Scan?

To read 25 rows, a Seq Scan is often cheaper than entering a B-tree, reading TIDs, and fetching heap pages. Thus, not seeing an index in a tiny table's plan **does not prove the index is useless** on large tables.

Never use a 25-row plan to make claims about production speed at millions of rows.

### 23.6. Do Not Force the Planner to Substitute for Real Data

PostgreSQL has testing settings like `enable_seqscan` to compare plans in controlled environments, yet toggling a scan type **does not make an index good for a real workload**. Measure queries with representative data distributions, cache states, and parameters. Avoid pushing global planner overrides into production just to make a demo query display Index Scan.

## 24. Practicing EXPLAIN with Larger Data

The 25-row set shows logic clearly, but to observe prefix differences, create a separate test table with more rows. The PostgreSQL snippet below generates **synthetic** data, not real production figures:

~~~sql
CREATE TEMP TABLE idx324_don_hang_lon AS
SELECT
    g.n AS id,
    ((g.n * 7) % 10000) + 1 AS customer_id,
    CASE
        WHEN g.n % 20 < 15 THEN 'PAID'
        WHEN g.n % 20 < 19 THEN 'NEW'
        ELSE 'CANCELLED'
    END AS status,
    TIMESTAMP '2026-01-01'
        + (g.n % 320) * INTERVAL '1 day'
        + (g.n % 86400) * INTERVAL '1 second'
        AS created_at,
    (g.n % 5000)::NUMERIC AS total
FROM generate_series(1, 200000) AS g(n);

ANALYZE idx324_don_hang_lon;
~~~

The table has 200,000 deterministic rows. Modulo-generated distributions can create **artificial correlations** across customer/status/time; therefore, measurements here are simulations, not accurate benchmarks for production data.

### 24.1. Create a Candidate Index

~~~sql
CREATE INDEX idx324_lon_customer_status_date
ON idx324_don_hang_lon (
    customer_id,
    status,
    created_at DESC,
    id DESC
);

ANALYZE idx324_don_hang_lon;
~~~

### 24.2. Measure a Query with Full Prefix

~~~sql
EXPLAIN (ANALYZE, BUFFERS)
SELECT id, created_at
FROM idx324_don_hang_lon
WHERE customer_id = 100
  AND status = 'PAID'
  AND created_at >= TIMESTAMP '2026-07-01'
  AND created_at <  TIMESTAMP '2026-11-01'
ORDER BY created_at DESC, id DESC
LIMIT 20;
~~~

### 24.3. Measure a Query Missing the Leading Column

~~~sql
EXPLAIN (ANALYZE, BUFFERS)
SELECT id, customer_id, created_at
FROM idx324_don_hang_lon
WHERE status = 'PAID'
  AND created_at >= TIMESTAMP '2026-07-01'
  AND created_at <  TIMESTAMP '2026-11-01'
ORDER BY created_at DESC, id DESC
LIMIT 20;
~~~

Compare plans, rows scanned, timings, buffer hits/reads, and whether Sort appears. **Do not compare from a single run** because cache, system load, and parameter choice influence results.

### 24.4. Try Another Column Order

~~~sql
CREATE INDEX idx324_lon_status_date
ON idx324_don_hang_lon (
    status,
    created_at DESC,
    id DESC
);

ANALYZE idx324_don_hang_lon;
~~~

Re-run the query in Section 24.3. If the status-first index fits better, you may observe a different plan and fewer pages read.

Still, when both indexes coexist, the optimizer can pick among multiple access paths. For a fair evaluation on real data, consider index maintenance cost, query frequency, data types, and statistics—not just the latency of one SELECT.

## 25. Statistics, Correlation, and Index Plan Selection

The database does not read your business intent. The planner relies on **statistics and a cost model** to estimate row counts and candidate access paths.

### 25.1. High Distinct Count Does Not Guarantee High Selectivity

For instance, a column has 10,000 customers, yet one huge customer accounts for 40% of orders while the rest have few. `customer_id = big_customer` has vastly different selectivity from `customer_id = rare_customer`.

Thus, looking solely at the distinct count of `customer_id` is insufficient. Observe real distributions, skewed heavy hitters, and query parameters.

### 25.2. Correlation Between Columns

In real data, some customers may have almost exclusively PAID orders while others have all NEW orders. Two conditions:

~~~sql
WHERE customer_id = ?
  AND status = 'PAID'
~~~

are not probabilistically independent. If the planner treats them as independent, estimated row counts can be wrong.

PostgreSQL supports **extended statistics** to record multi-column relationships.

Experimental example:

~~~sql
CREATE STATISTICS idx324_stat_customer_status
    (dependencies, ndistinct)
ON customer_id, status
FROM idx324_don_hang;

ANALYZE idx324_don_hang;
~~~

Extended statistics can improve estimates for correlated conditions. They **do not replace indexes** and do not guarantee the planner will choose a specific index.

### 25.3. Difference Between Statistics and Index Structure

- **Statistics** help the optimizer estimate row counts and costs.
- **Indexes** provide an ordered access path and search structure.
- **EXPLAIN** shows which path is chosen.
- **EXPLAIN ANALYZE** shows actual runtime costs in the test environment.

If poor estimates are the problem, adding more indexes may fail to address the root cause; check statistics and optimizer assumptions.

### 25.4. Parameters and Generic Plans

A parameterized statement can be planned for concrete values or use a generic plan across many values. With heavily skewed data, the same SQL for a rare `customer_id` vs. a huge customer may benefit from different access paths.

Do not assume a plan generated from SQL with literals automatically represents every PreparedStatement invocation. Check actual prepare/bind behavior if performance issues appear in the application.

## 26. Column Order and Impact on Writes

Indexes are not free.

Every INSERT may have to write entries into associated indexes. UPDATEs on indexed columns can raise index maintenance costs and impact PostgreSQL HOT update eligibility; DELETEs also require storage and cleanup work.

### 26.1. Multiple Indexes with Overlapping Structures

If you create:

~~~sql
(customer_id)
(customer_id, status)
(customer_id, status, created_at)
(customer_id, status, created_at, id)
~~~

you may end up with heavily overlapping indexes. Still, a longer index does not always completely replace a shorter one:

- Shorter indexes are typically smaller and cheaper for certain lookups.
- Longer indexes can support deeper filters or ORDER BYs.
- ASC/DESC directions, uniqueness, INCLUDE, and partial predicates alter utility.
- Write and cache costs must be weighed.

Therefore, do not automatically drop a shorter index just because a longer index starts with the same column; check actual usage and workload traits.

### 26.2. Prioritize Key Queries

A practical workflow:

1. List critical SELECT/JOIN/UPDATE statements.
2. Record frequency, latency targets, returned row counts, and filter ranges.
3. Group queries sharing equality conditions and ORDER BYs.
4. Pick a small set of shared candidate indexes.
5. Measure via EXPLAIN ANALYZE with representative parameters and data.
6. Evaluate storage, insert/update throughput, VACUUM, and cache impact.
7. Keep or remove candidates based on measured evidence.

Do not list every column permutation and `CREATE INDEX` for all of them; permutations explode quickly as column count grows.

## 27. When Composite B-trees Are Not the Only Choice

This lesson centers on B-trees, yet some workloads call for other index types.

### 27.1. BRIN for Very Large Chronologically Correlated Tables

For massive append-only log/event tables, `created_at` may strongly correlate with physical page order. PostgreSQL offers **BRIN** to summarize page ranges using minimal disk space when suitable.

~~~sql
CREATE INDEX idx324_lon_brin_created
ON idx324_don_hang_lon
USING BRIN (created_at);
~~~

BRIN is generally a **lossy** access path that reads and rechecks rows within matching page ranges; it does not replace a B-tree for fast `ORDER BY created_at DESC LIMIT 20`. Choose based on data layout and queries.

### 27.2. GIN for Collection and Text Search

Queries searching inside JSONB/arrays or matching substrings via trigrams may need GIN/GiST indexes rather than rearranging B-tree columns.

### 27.3. Partitioning for Very Large Historical Tables

If data is split by month/year, partitioning enables **partition pruning** when WHERE matches partition bounds, working alongside per-partition indexes. However, partitioning carries operational overhead and alters key/index management.

### 27.4. Optimization Must Match the Question

- Need a few rows by key? B-tree is usually a solid candidate.
- Need an ordered slice with LIMIT? B-tree key order matters greatly.
- Need to scan wide time windows on sequentially stored data? Consider BRIN/partitioning too.
- Need substring search? Consider trigrams.
- Need to aggregate most of a table? Seq Scan / parallel scan may beat Index Scan.

You cannot cure every slow query simply by adding more columns to a B-tree.

## 28. Candidate Design Heuristics by WHERE Pattern

The table below gives a **starting point**:

| WHERE / ORDER BY Pattern | B-tree Candidate | Caveat |
|---|---|---|
| `a = ?` | `(a)` | If matching many rows, Seq Scan may win |
| `a = ? AND b = ?` | `(a,b)` or `(b,a)` | Pick order based on queries filtering only a or only b |
| `a = ? AND b BETWEEN ...` | `(a,b)` | Equality column first, range second |
| `a = ? AND b = ? AND c BETWEEN ...` | `(a,b,c)` | Consider ORDER BY and prefix reuse |
| `a = ? ORDER BY c DESC LIMIT n` | `(a,c DESC)` | Putting b in between can break c ordering |
| `a = ? AND b = ? ORDER BY c DESC, id DESC` | `(a,b,c DESC,id DESC)` | Tie-breaker needs matching direction |
| `b = ? AND c BETWEEN ...`, without a | `(b,c)` | `(a,b,c)` may fare poorly if a is unconstrained |
| `status = 'PAID' AND active` | Partial index on status/active | Predicate must be implied by query |
| `LOWER(code) = ?` | Expression index `(LOWER(code))` | Consider code normalization and collation |
| `a = ?`, SELECTing a few small columns | `(a) INCLUDE (...)` | INCLUDE does not create filter keys |
| `a = ? OR b = ?` | Two indexes + bitmap or Seq Scan | Composite index does not automatically optimize every OR |
| `created_at::DATE = ?` | Range on timestamp or expression index | TIMESTAMPTZ casts have timezone/immutability caveats |
| `code LIKE 'ABC%'` | B-tree/pattern_ops when appropriate | Depends on collation |
| `code LIKE '%ABC%'` | Trigram GIN/GiST if needed | Prefix B-tree does not optimize leading wildcards |

**Do not treat this table as the final answer**. Index selection must also weigh data distribution, write patterns, NULLs, JOINs, sort orders, isolation, hot/cold data, and optimizer capabilities.

## 29. Common Mistakes When Choosing Column Order

| Mistake | Why Can It Be Wrong? | Better Mindset |
|---|---|---|
| "Indexing each WHERE column individually is enough" | Multiple single indexes do not automatically serve multi-column ORDER BY | Consider composite when filtering + sorting together |
| "Most selective column always goes first" | Two equality conditions can work in either order; workloads differ in prefix reuse | Choose based on real query patterns |
| "Having created_at at the end of the index lets it sort by created_at" | Unconstrained preceding columns partition data into groups | Check ORDER BY against the suffix after equality prefixes |
| "Without the leading column, the index is completely useless" | Planner may scan index / skip scan / bitmap | Know standard prefix rules and inspect EXPLAIN |
| "Columns after a range are completely useless" | Can still filter inside the index, though narrowing bounds less than prefix | Distinguish bound scans from residual filters |
| "WHERE AND clauses must match index order to be fast" | Optimizer parses predicates, not literal AND text order | Index definition order in CREATE INDEX is what matters |
| "INDEX(a,b,c) always replaces INDEX(a,c)" | b in the middle disrupts c ordering within each a | Compare ORDER BY and filter needs |
| "More columns in an index is always better" | Larger index, extra write/cache overhead, may break ORDER BY | Keep just enough keys and INCLUDEs |
| "INCLUDE columns are search keys" | Payload does not participate in B-tree ordering | Use keys for filtering/ranging/sorting |
| "Partial indexes automatically apply to every query" | Query must imply predicate; generic plans may fail to prove it | EXPLAIN with exact query/parameters |
| "B-tree always handles LIKE" | Collation/operator class and leading wildcards matter | Check pattern_ops/trigrams |
| "B-tree cannot search NULLs" | PostgreSQL B-trees can store NULLs | Check data and plan |
| "Functions on columns have no effect" | May prevent matching raw-column indexes | Write ranges or expression indexes |
| "BETWEEN up to the end date covers the whole day" | End-date timestamps include time of day, risking missed data | Use half-open intervals |
| "With small COUNTs, indexes are always faster" | Small tables are often cheaper via Seq Scan | Measure on representative data |
| "Not seeing Index Scan on 25 rows means the index is wrong" | Planner picks the cheapest path for current stats | Check scale and ANALYZE |
| "One EXPLAIN run is enough" | Cache, parameters, and stats vary | Repeat runs on representative data |
| "ORDER BY id is unnecessary because the index has implicit order" | SQL guarantees no order without ORDER BY | Write full ORDER BY |
| "Deep OFFSET is still fast because of an index" | Still walks/skips many rows | Consider keyset cursors |
| "Create an index for every permutation" | Wastes disk and INSERT/UPDATE/DELETE throughput | Pick a small set guided by workload |

## 30. Practice Exercises with Solutions

Exercises use `idx324_don_hang` loaded with 25 rows. `CREATE INDEX` exercises create candidates on the practice table; if re-running, use new names or drop old indexes in your learning environment. Do not copy the lesson's total index count verbatim to production.

### Exercise 1. Choosing an Index for Customer + Status + Date Filtering

**Prompt:** Query:

~~~sql
SELECT id, created_at
FROM idx324_don_hang
WHERE customer_id = 20
  AND status = 'PAID'
  AND created_at >= TIMESTAMP '2026-10-01'
  AND created_at <  TIMESTAMP '2026-11-01'
ORDER BY created_at DESC, id DESC;
~~~

Which key order should you choose?

**Answer:** the natural candidate is `(customer_id, status, created_at DESC, id DESC)`. Two equality conditions lead, followed by the time range, then matching sort order. The sample data returns IDs **9, 8, 7** in DESC time order.

### Exercise 2. Filtering Only Status and Date

**Prompt:** For a report of October PAID orders across **all customers**, why might `(customer_id,status,created_at)` not fit as well as `(status,created_at)`?

**Answer:** the query does not fix `customer_id`, so the leading column of the customer-first index creates many customer groups; there is no single contiguous PAID timeline across the table like the status-first candidate. PostgreSQL could still use other scan techniques, but you should not design customer-first as the primary choice solely for this workload.

### Exercise 3. Total PAID Orders in October

~~~sql
SELECT COUNT(*) AS so_don
FROM idx324_don_hang
WHERE status = 'PAID'
  AND created_at >= TIMESTAMP '2026-10-01'
  AND created_at <  TIMESTAMP '2026-11-01';
~~~

**Answer:** **13** on the sample dataset. Whether few or many rows match on a real table depends on distribution; do not conclude an index will be chosen solely from a sample count.

### Exercise 4. Why Does an Index with status in the Middle Fail ORDER BY?

**Prompt:** Index `(customer_id,status,created_at DESC)`, query `WHERE customer_id=10 ORDER BY created_at DESC`.

**Answer:** within `customer_id`, the index groups by `status` first, so timestamps from different statuses do not sit in a single global `created_at DESC` sequence. A `(customer_id,created_at DESC)` candidate fits queries spanning all statuses of a customer better.

### Exercise 5. Filtering One Customer Without Status

~~~sql
SELECT id, status, created_at
FROM idx324_don_hang
WHERE customer_id = 10
ORDER BY created_at DESC, id DESC;
~~~

**Answer:** IDs in order **5, 4, 3, 2, 1**. Because `status` is unconstrained, `(customer_id,status,created_at)` may require a Sort.

### Exercise 6. Range Condition Before Equality

**Prompt:** Compare `(customer_id,status,created_at)` against `(created_at,customer_id,status)` when the query has equality on customer_id, equality on status, and a month-long time range.

**Answer:** the equality-first index can usually restrict to the exact customer/status group before scanning the time range. The date-first index may inspect many rows across all customers within that month. Measure on real distributions rather than declaring one index always wins in every case.

### Exercise 7. Must the More Selective Column Come First?

**Prompt:** Why can't you decide on `(customer_id,status)` solely because `customer_id` matches fewer rows than `status`?

**Answer:** if most of the workload filters only on status, a status-first index uses the prefix; if most filters only on customer, customer-first helps. When both equalities appear together, both orders can locate the right group. You must consider other queries, ORDER BY, and distribution.

### Exercise 8. IN and Ordering

~~~sql
SELECT id, status, created_at
FROM idx324_don_hang
WHERE status IN ('NEW', 'PAID')
ORDER BY created_at DESC, id DESC;
~~~

**Question:** Does index `(status,created_at DESC,id DESC)` automatically guarantee the ORDER BY result?

**Answer:** not automatically, because results span **two status values** and must be interleaved globally by date. PostgreSQL may need a Sort or stream-merging plan.

### Exercise 9. Monthly Timestamps

**Prompt:** Why use:

~~~sql
WHERE created_at >= TIMESTAMP '2026-10-01'
  AND created_at < TIMESTAMP '2026-11-01'
~~~

instead of BETWEEN the start of the month and `2026-10-31 00:00:00`?

**Answer:** BETWEEN up to midnight on Oct 31 misses the rest of the last day of the month. A half-open interval captures every instant in October and aligns cleanly with TIMESTAMP range predicates.

### Exercise 10. Query with Function on Column

~~~sql
SELECT id
FROM idx324_don_hang
WHERE created_at::DATE = DATE '2026-10-05';
~~~

**Answer:** rewrite as `created_at >= TIMESTAMP '2026-10-05' AND created_at < TIMESTAMP '2026-10-06'` to suit a standard B-tree on `created_at`, or consider an expression index if querying by DATE is a core workload. Sample data matches IDs **2 and 3**.

### Exercise 11. IS NULL

~~~sql
SELECT id, region
FROM idx324_don_hang
WHERE region IS NULL;
~~~

**Answer:** ID **25**. PostgreSQL B-trees can serve IS NULL depending on index and plan; do not assume NULLs are excluded from every index.

### Exercise 12. Partial Index for Unarchived PAID Orders

**Prompt:** Choose an index for `customer_id = ? AND status = 'PAID' AND archived_at IS NULL ORDER BY created_at DESC,id DESC`.

**Answer:**

~~~sql
CREATE INDEX idx324_bt12_paid_active
ON idx324_don_hang (customer_id, created_at DESC, id DESC)
WHERE status = 'PAID'
  AND archived_at IS NULL;
~~~

Within the partial subset, `status` and `archived_at` are fixed by the predicate, so they do not need key slots. Queries must imply the exact partial index condition, and planner behavior may depend on prepared statements.

### Exercise 13. Why Doesn't the Partial Index Help All Orders?

**Prompt:** The index in Exercise 12 only holds unarchived PAID orders. Can it serve as the sole source for `SELECT ... WHERE customer_id=10`?

**Answer:** no, because that query also needs NEW/CANCELLED and archived orders, which are absent from the partial index.

### Exercise 14. INCLUDE Differs from Key Columns

**Prompt:** Does `(customer_id,created_at DESC) INCLUDE (total)` support `total >= 300` as a search range key equivalent to `(customer_id,total,created_at)`?

**Answer:** no. INCLUDE only stores payload and creates no search ordering on `total`. It can let some index-only plans read `total` without hitting the heap, without changing key semantics.

### Exercise 15. Prefix vs. Suffix LIKE

**Prompt:** Do `code LIKE 'ORD-0001%'` and `code LIKE '%0001'` have the same ability to use a B-tree prefix?

**Answer:** no. The first has a fixed prefix so B-tree/pattern_ops can help; the second has a leading wildcard, so a left-ordered B-tree cannot seek directly by suffix. For frequent substring search, consider `pg_trgm` where appropriate.

### Exercise 16. From WHERE to ORDER BY Candidates

**Prompt:** What index does `WHERE customer_id=? ORDER BY created_at DESC,id ASC LIMIT 20` need?

**Answer:** try `(customer_id, created_at DESC, id ASC)` because the sort directions are mixed. A backward scan of a two-column ASC index flips both directions, rather than giving `created_at DESC` with `id ASC`.

### Exercise 17. Pagination with Tied Timestamps

**Prompt:** Customer 10 has two PAID orders sharing `2026-10-05 15:00`, IDs 2 and 3. Page one returned 5 and 3. Cursor is at ID 3. Write the next-page condition.

~~~sql
SELECT id, created_at
FROM idx324_don_hang
WHERE customer_id = 10
  AND status = 'PAID'
  AND (created_at, id)
      < (TIMESTAMP '2026-10-05 15:00:00', 3)
ORDER BY created_at DESC, id DESC
LIMIT 2;
~~~

**Answer:** ID **2**. Comparing only `created_at` would drop ID 2 because its timestamp ties with the cursor.

### Exercise 18. Why Doesn't Seq Scan Prove an Index Is Wrong?

**Prompt:** EXPLAIN on the 25-row table returns Seq Scan even after CREATE INDEX.

**Answer:** the table is too small; reading it whole can be cheaper than traversing a B-tree and fetching the heap. Run ANALYZE, inspect plans, and measure on representative data; never force the planner just to see the words Index Scan.

### Exercise 19. JOIN Row Counts and Index Order

**Prompt:** Starting from the customers table, fetch PAID orders for one customer `kh.id=10` ordered by time. Which column should lead the orders index?

**Answer:** `customer_id` is the leading candidate because it is constrained by the JOIN key for a specific customer. `status` can come second, followed by `created_at DESC,id DESC`. Yet if joining all customers and scanning most orders, the plan and index needs may differ.

### Exercise 20. Two Single-Column Indexes or One Composite?

**Prompt:** Separate indexes exist on `customer_id` and `status`; `WHERE customer_id=10 AND status='PAID' ORDER BY created_at DESC` runs very frequently. Should you consider a composite index?

**Answer:** yes. Composite `(customer_id,status,created_at DESC,id DESC)` can combine filtering and sorting; bitmap combinations of two single indexes normally lose `created_at` order. Still measure cost and evaluate existing indexes.

### Exercise 21. Checking Plans Properly

**Prompt:** Which command actually measures the plan of a SELECT in PostgreSQL?

~~~sql
EXPLAIN (ANALYZE, BUFFERS)
SELECT id
FROM idx324_don_hang
WHERE customer_id = 10;
~~~

**Answer:** this command executes the SELECT and reports runtime/buffer reads in the plan. With UPDATE/DELETE, EXPLAIN ANALYZE executes modifications, so use a test environment or controlled transaction.

### Exercise 22. Mixed-Condition Workload

**Prompt:** A system has 80% queries `WHERE customer_id=? ORDER BY created_at DESC LIMIT 20`, 15% queries `WHERE customer_id=? AND status='PAID' ORDER BY created_at DESC`, and 5% reports `WHERE status='PAID' AND created_at BETWEEN ...`. Should you immediately create three indexes?

**Answer:** not enough to conclude yet. `(customer_id,created_at DESC,id DESC)` is a strong candidate for the 80% pattern; the 15% query may filter status afterward or need another index if rows per customer are huge; the 5% report may need status-first if latency matters critically. Measure with real distributions, frequencies, and write costs before choosing the combination.

## 31. Index Column Order Design Checklist

When starting to optimize a SQL statement, check:

1. **What is the actual query?** Never pick indexes from schema column names alone.
2. **How many rows are in the target table and how is data distributed?**
3. **Which WHERE conditions are equality, range, IN, OR, NULL, or expressions?**
4. **Which columns frequently appear together?**
5. **Are there patterns using only a 1- or 2-column prefix?**
6. **Is any unconstrained column sitting ahead of ORDER BY columns?**
7. **Where does the range condition sit in the index key?**
8. **Is there mixed ASC/DESC or NULLS FIRST/LAST ordering?**
9. **Is LIMIT small or does the query return most of the table?**
10. **Is there deep OFFSET or keyset cursor pagination?**
11. **Is a tie-breaker key needed for deterministic order?**
12. **Can a partial index target a frequently accessed subset?**
13. **Does the query apply functions like LOWER/CAST/DATE to columns?**
14. **Are returned columns worth putting in INCLUDE?**
15. **Does a composite index replace or overlap another index?**
16. **Should bitmap combinations of single-column indexes be considered?**
17. **Does B-tree fit operators like LIKE/ILIKE/JSON?**
18. **Has ANALYZE been run so planner statistics are up to date?**
19. **Have you inspected Index Cond, Filter, Sort, and estimated/actual rows in EXPLAIN?**
20. **Have you measured with representative datasets/parameters rather than one synthetic query?**
21. **Are INSERT/UPDATE/DELETE overhead, storage, and cache impact acceptable?**
22. **Do any other queries slow down or lose optimization when adding the index?**
23. **Do PostgreSQL version/driver details matter for skip scan or generic plans?**
24. **Are you blindly applying a "selective first" rule while ignoring the workload?**

## 32. Summary

**Column order in a multi-column index determines how effectively the index serves each filter and sort pattern.**

- In B-trees, keys are organized from **leftmost column to rightmost column**. Leading equality conditions followed by one range condition generally provide a favorable structure for bounding scans.
- Having a column inside an index **does not mean** every query filtering on that column exploits the index as effectively as when it leads the prefix.
- `(customer_id,status,created_at)` and `(status,created_at,customer_id)` serve different workloads; the order of AND predicates in WHERE does not alter the defined index key order.
- **There is no absolute rule that "the most selective column always goes first"**. Column order must weigh prefix-only queries, ORDER BY, LIMIT, JOINs, per-value selectivity, and statistics.
- For `ORDER BY` and pagination, the placement/direction of sort columns and tie-breakers like `id` are often just as important as filtering.
- `IN`, `OR`, `IS NULL`, `LIKE`, column expressions, and partial predicates each have distinct properties; they cannot be tuned merely by shuffling column order.
- **Partial indexes** restrict which rows are indexed; **INCLUDE** stores read payload without adding filter keys; **expression indexes** serve matching expression definitions.
- PostgreSQL offers multiple access paths: Index Scan, Index Only Scan, Bitmap, skip scan where supported, or Seq Scan. **The planner picking Seq Scan does not by itself prove an index is useless**.
- Indexes carry storage and write overhead, so select **the minimal set that genuinely serves the workload**, deciding with EXPLAIN/ANALYZE and representative data.

Start from **WHERE patterns → equality prefixes → range conditions → ORDER BY/LIMIT → column order candidates → EXPLAIN on real data → read and write cost measurement**, instead of creating indexes on a hunch just because certain columns appear in queries.
