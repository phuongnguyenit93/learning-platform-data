# LIMIT, OFFSET, FETCH FIRST, and TOP Across DBMSs

When querying a table with thousands or millions of rows, an application rarely needs to return the entire result set at once. An order list only needs the first 20 rows; an admin dashboard displays one page at a time; a report asks for the top 5 products by revenue. SQL provides several ways to **limit the number of returned rows** and **skip a number of rows before fetching results**, yet the clause names and syntax differ across database management systems (DBMSs).

The most common keywords are:

- **`LIMIT`**: limits row count, common in PostgreSQL and MySQL.
- **`OFFSET`**: skips a number of rows before returning results; how it pairs with `LIMIT` or `FETCH` depends on the DBMS.
- **`FETCH FIRST` / `FETCH NEXT`**: the SQL-standard row-limiting syntax family, supported in PostgreSQL, Oracle, and many other systems.
- **`TOP`**: Microsoft SQL Server's characteristic syntax for taking leading rows, with options like `PERCENT` and `WITH TIES`.

**Most important takeaway:** for “the first 3 rows”, “page two”, or “the 10 newest rows” to have a well-defined meaning, you must specify **`ORDER BY`**. `LIMIT`, `TOP`, or `FETCH` do not decide on their own what counts as *first*. Without an explicit order, results can shift due to indexes, execution plans, data changes, or DBMS internals.

This lesson uses PostgreSQL to build the practice dataset and compares syntax across **PostgreSQL, MySQL, SQL Server, and Oracle Database**. Some features depend on version; for instance, Oracle introduced `OFFSET ... FETCH` in Oracle Database 12c, and PostgreSQL added `FETCH ... WITH TIES` in version 13.

## 1. Distinguishing Sorting, Skipping, and Limiting

A pagination query typically involves three independent decisions:

1. **Sorting**: by what criteria are rows ordered—creation date, monetary amount, identifier?
2. **Skipping**: how many rows ahead of the desired position should be skipped?
3. **Returning**: at most how many subsequent rows should be returned?

Conceptual example:

```text
Filtered result set:
    10  9  8  7  6  5  4  3  2  1
    |-- sorted in deterministic order --|

OFFSET 3  -> skip 10, 9, 8
LIMIT 4   -> take 7, 6, 5, 4
```

In the **logical** processing model of SELECT, `WHERE` filters rows, aggregation and `HAVING` process groups if present, `SELECT` defines output columns, then `ORDER BY` establishes order, and finally the limiting/pagination clause selects a slice of results. However, the **physical execution plan** can read an index in order and stop early instead of sorting every row in a temporary buffer.

| Component | Question answered | What is NOT guaranteed |
| --- | --- | --- |
| `ORDER BY` | Which row precedes which? | Does not limit row count |
| `LIMIT n` or `FETCH FIRST n ROWS ONLY` | At most how many rows to fetch? | Does not create order when `ORDER BY` is missing |
| `OFFSET m` | How many rows to skip in result order? | Does not guarantee stable pages if order is not unique or data changes |
| SQL Server's `TOP (n)` | Fetch n rows from the start of results? | Has no built-in way to skip m rows inside `TOP` itself |
| `WITH TIES` | Include extra rows tying with the last row? | Does not guarantee returning exactly n rows |

## 2. Creating the Sample Table in PostgreSQL

For a self-contained example, open a PostgreSQL session and run:

```sql
CREATE TEMP TABLE demo_orders (
    order_id INTEGER PRIMARY KEY,
    customer_id INTEGER NOT NULL,
    created_at TIMESTAMPTZ NOT NULL,
    total_amount NUMERIC(12, 2) NOT NULL
        CHECK (total_amount >= 0),
    status TEXT NOT NULL
);

INSERT INTO demo_orders
    (order_id, customer_id, created_at, total_amount, status)
VALUES
    (101, 1, TIMESTAMPTZ '2026-06-01 09:00:00+07', 500.00, 'PAID'),
    (102, 2, TIMESTAMPTZ '2026-06-02 09:00:00+07', 400.00, 'PAID'),
    (103, 1, TIMESTAMPTZ '2026-06-03 09:00:00+07', 400.00, 'PAID'),
    (104, 3, TIMESTAMPTZ '2026-06-04 09:00:00+07', 400.00, 'PAID'),
    (105, 1, TIMESTAMPTZ '2026-06-05 09:00:00+07', 300.00, 'PENDING'),
    (106, 2, TIMESTAMPTZ '2026-06-06 09:00:00+07', 250.00, 'PAID'),
    (107, 4, TIMESTAMPTZ '2026-06-07 09:00:00+07', 200.00, 'PAID'),
    (108, 3, TIMESTAMPTZ '2026-06-08 09:00:00+07', 150.00, 'PENDING'),
    (109, 2, TIMESTAMPTZ '2026-06-09 09:00:00+07', 100.00, 'PAID'),
    (110, 4, TIMESTAMPTZ '2026-06-09 09:00:00+07',  50.00, 'PAID');
```

The table has **10 orders**, where `order_id` is a unique key, orders 109 and 110 share the same `created_at`, and orders 102–104 share `total_amount = 400`. These duplicate values help illustrate under-specified `ORDER BY` clauses and how `WITH TIES` works.

Try sorting:

```sql
SELECT order_id, created_at, total_amount
FROM demo_orders
ORDER BY created_at DESC, order_id DESC;
```

The `order_id` sequence sorted by descending date and descending ID is:

```text
110, 109, 108, 107, 106, 105, 104, 103, 102, 101
```

**Why add `order_id`?** Orders 109 and 110 share the same creation timestamp. `ORDER BY created_at DESC` alone leaves their relative order undefined. Appending a unique key establishes a total order and is better suited for pagination.

The SQL Server, Oracle, and MySQL examples below use a table named `orders` with columns `order_id`, `created_at`, `total_amount`, `status`; to run them on each DBMS, create a matching table using that engine's timestamp types and DDL syntax. PostgreSQL queries against `demo_orders` can run directly in the same session just created.

## 3. `LIMIT`: Common Limiting Syntax in PostgreSQL and MySQL

In PostgreSQL:

```sql
SELECT order_id, created_at
FROM demo_orders
ORDER BY created_at DESC, order_id DESC
LIMIT 3;
```

The result is orders **110, 109, 108**. `LIMIT 3` caps the output at three rows; if the source query only matches two rows, the result returns two rows rather than padding a third.

In MySQL, the common syntax is similar:

```sql
SELECT order_id, created_at
FROM orders
ORDER BY created_at DESC, order_id DESC
LIMIT 3;
```

In MySQL and PostgreSQL, `LIMIT` goes at the end of `SELECT` (after `ORDER BY`, if present). You cannot move `LIMIT` right after `SELECT` like SQL Server's `TOP`.

### 3.1. `LIMIT 0`, Negative Limits, and Invalid Counts

```sql
-- PostgreSQL: intentionally return 0 rows.
SELECT order_id
FROM demo_orders
LIMIT 0;
```

`LIMIT 0` is useful when you only want column metadata or to validate output structure without fetching rows. Never pass negative numbers, non-numeric strings, or huge unvalidated user-supplied limits; DBMSs differ in error behavior and numeric expression rules.

In PostgreSQL, `LIMIT ALL` is equivalent to **no row limit**:

```sql
SELECT order_id
FROM demo_orders
ORDER BY order_id
LIMIT ALL;
```

This is PostgreSQL-specific syntax and should not be assumed across all DBMSs. When no limit is needed, the simplest and most portable choice is to **omit LIMIT altogether**.

### 3.2. `LIMIT` Does Not Replace `ORDER BY`

```sql
SELECT order_id
FROM demo_orders
LIMIT 3;
```

You cannot reliably conclude that the three returned rows have the smallest IDs, earliest creation dates, or newest dates. The engine may scan the table or an index under one plan today, then return rows in another order after statistics, indexes, or data change.

When asking for “the three newest orders”, write explicitly:

```sql
ORDER BY created_at DESC, order_id DESC
LIMIT 3
```

When asking for “the three highest-value orders”, use another appropriate key:

```sql
ORDER BY total_amount DESC, order_id DESC
LIMIT 3
```

These two queries express **two different definitions of “first”**.

## 4. `OFFSET`: Skipping Rows to Fetch a Page

In PostgreSQL and MySQL, the familiar syntax is:

```sql
SELECT order_id, created_at
FROM demo_orders
ORDER BY created_at DESC, order_id DESC
LIMIT 3 OFFSET 3;
```

`OFFSET 3` skips orders 110, 109, 108; `LIMIT 3` returns the next three orders:

| Position in ORDER BY | order_id | Page at 3 rows per page |
| ---: | ---: | --- |
| 1 | 110 | Page 1 |
| 2 | 109 | Page 1 |
| 3 | 108 | Page 1 |
| 4 | 107 | Page 2 |
| 5 | 106 | Page 2 |
| 6 | 105 | Page 2 |
| 7 | 104 | Page 3 |
| 8 | 103 | Page 3 |
| 9 | 102 | Page 3 |
| 10 | 101 | Page 4 |

Therefore, the SQL query with `LIMIT 3 OFFSET 3` returns **107, 106, 105**.

### 4.1. OFFSET Is 0-Based

The first element sits at offset **0**. Common formula when UI page numbers start at 1:

\[
\text{offset} = (\text{page} - 1) \times \text{pageSize}
\]

With `pageSize = 3`:

| UI Page | OFFSET | LIMIT | IDs in sample data |
| ---: | ---: | ---: | --- |
| 1 | 0 | 3 | 110, 109, 108 |
| 2 | 3 | 3 | 107, 106, 105 |
| 3 | 6 | 3 | 104, 103, 102 |
| 4 | 9 | 3 | 101 |
| 5 | 12 | 3 | No rows |

If the UI uses 0-based page indexing, the formula becomes `offset = pageIndex * pageSize`. The key is that **API and UI must agree on the convention**, without arbitrary off-by-one adjustments.

### 4.2. Two Ways to Write It in MySQL

In MySQL, two `LIMIT/OFFSET` forms are common:

```sql
-- Readable form: count to return, then rows to skip.
SELECT order_id
FROM orders
ORDER BY created_at DESC, order_id DESC
LIMIT 3 OFFSET 6;

-- Comma form: rows to skip first, count to return second.
SELECT order_id
FROM orders
ORDER BY created_at DESC, order_id DESC
LIMIT 6, 3;
```

**Both queries are equivalent in row count and page position.** This is also a classic trap: in `LIMIT 6, 3`, **6 is the offset** and 3 is the row count to return—not “take 6 rows and skip 3”.

To avoid confusion, prefer the explicit **`LIMIT count OFFSET offset`** form in new SQL whenever your DBMS supports it.

### 4.3. OFFSET Without a Deterministic Order

```sql
-- No ORDER BY: row positions are not guaranteed.
SELECT order_id
FROM demo_orders
LIMIT 3 OFFSET 3;
```

Even if the table has a PRIMARY KEY and the application usually sees rows in ID order, this is **not reliable pagination**. The DBMS may return rows in any convenient physical order if you omit ORDER BY.

Moreover, an `ORDER BY` that **does not fully distinguish rows** also makes pagination unstable:

```sql
ORDER BY created_at DESC
```

Because orders 109 and 110 share the same `created_at`, those two rows can swap positions. Add `order_id DESC` to establish a deterministic order on the sample dataset:

```sql
ORDER BY created_at DESC, order_id DESC
```

## 5. `FETCH FIRST` / `FETCH NEXT`: SQL-Standard Style

Many DBMSs support this phrasing:

```sql
ORDER BY ...
FETCH FIRST 3 ROWS ONLY
```

or:

```sql
ORDER BY ...
OFFSET 3 ROWS
FETCH NEXT 3 ROWS ONLY
```

This is SQL's row-limiting clause family. `FIRST` vs. `NEXT` and `ROW` vs. `ROWS` are generally interchangeable syntax variants on supporting engines, though **you should not assume every combination exists on every DBMS version**.

### 5.1. PostgreSQL: Using FETCH FIRST or LIMIT

These two statements serve the same purpose:

```sql
SELECT order_id, created_at
FROM demo_orders
ORDER BY created_at DESC, order_id DESC
LIMIT 3;
```

```sql
SELECT order_id, created_at
FROM demo_orders
ORDER BY created_at DESC, order_id DESC
FETCH FIRST 3 ROWS ONLY;
```

To fetch page two:

```sql
SELECT order_id, created_at
FROM demo_orders
ORDER BY created_at DESC, order_id DESC
OFFSET 3 ROWS FETCH NEXT 3 ROWS ONLY;
```

In PostgreSQL, `OFFSET ... FETCH` and `LIMIT ... OFFSET` express the exact same skipping and limiting behavior. Pick one style consistently per team/project convention rather than mixing equivalent syntaxes unnecessarily.

### 5.2. Oracle Database: OFFSET/FETCH Since 12c

In Oracle Database 12c and later, fetching the three newest orders:

```sql
SELECT order_id, created_at
FROM orders
ORDER BY created_at DESC, order_id DESC
FETCH FIRST 3 ROWS ONLY;
```

Page two:

```sql
SELECT order_id, created_at
FROM orders
ORDER BY created_at DESC, order_id DESC
OFFSET 3 ROWS FETCH NEXT 3 ROWS ONLY;
```

Older Oracle versions prior to the row-limiting clause commonly used `ROWNUM` or nested queries with analytic `ROW_NUMBER()`. Using `ROWNUM` requires special care because `ROWNUM` is assigned as rows are selected, so placing it at the wrong query level will not give “top-N by ORDER BY”.

Legacy style for taking the top three rows after sorting:

```sql
-- Example for older Oracle: ORDER BY in the subquery,
-- then apply ROWNUM in the outer query.
SELECT order_id, created_at
FROM (
    SELECT order_id, created_at
    FROM orders
    ORDER BY created_at DESC, order_id DESC
)
WHERE ROWNUM <= 3;
```

In modern Oracle, `FETCH FIRST ... ROWS ONLY` usually expresses intent more cleanly. In real deployments, verify the limits and interactions of the row-limiting clause with views, complex queries, and your exact Oracle version.

### 5.3. FETCH Syntax Does Not Guarantee Universal Support

PostgreSQL and Oracle support `FETCH FIRST ... ROWS ONLY`; SQL Server uses **`ORDER BY ... OFFSET/FETCH`** with its own syntax rules; and MySQL primarily uses **`LIMIT`**. Porting SQL across DBMSs involves more than swapping a keyword—you must verify the complete syntax accepted by the target version.

## 6. `TOP`: Limiting Rows in Microsoft SQL Server

In SQL Server, you do not write `LIMIT 3` at the end of `SELECT` like PostgreSQL or MySQL. Instead, use **`TOP` right after `SELECT`**:

```sql
SELECT TOP (3)
    order_id,
    created_at
FROM orders
ORDER BY created_at DESC, order_id DESC;
```

`TOP (3)` returns the first three rows of the sorted result. Without ORDER BY, SQL Server also **makes no guarantee** about which three rows are returned.

SQL Server supports `TOP (expression)`; parenthesizing the row-count expression is clearer and recommended.

### 6.1. TOP Has No Built-In “Skip 20 Rows” Parameter

Plain `TOP` has no `OFFSET` clause. For pagination in modern SQL Server, use `ORDER BY ... OFFSET ... ROWS FETCH NEXT ... ROWS ONLY`:

```sql
SELECT
    order_id,
    created_at
FROM orders
ORDER BY created_at DESC, order_id DESC
OFFSET 3 ROWS FETCH NEXT 3 ROWS ONLY;
```

In SQL Server, **OFFSET/FETCH is part of the ORDER BY clause**: ORDER BY is required. `FETCH NEXT` requires a preceding `OFFSET` in this syntax; for the first page, use `OFFSET 0 ROWS FETCH NEXT 3 ROWS ONLY`, or use TOP (3) with ORDER BY.

```sql
-- Page 1 using SQL Server's OFFSET/FETCH form:
SELECT order_id, created_at
FROM orders
ORDER BY created_at DESC, order_id DESC
OFFSET 0 ROWS FETCH NEXT 3 ROWS ONLY;
```

Do not copy a standalone `FETCH FIRST 3 ROWS ONLY` from PostgreSQL/Oracle expecting SQL Server to accept it verbatim. SQL Server has its own OFFSET/FETCH syntax.

### 6.2. `TOP (n) PERCENT`

SQL Server also supports:

```sql
SELECT TOP (20) PERCENT
    order_id,
    total_amount
FROM orders
ORDER BY total_amount DESC, order_id DESC;
```

This requests **20% of the rows** in the result set, not 20 rows. When the computed count is fractional, it rounds up per TOP PERCENT rules; combined with `WITH TIES`, it may exceed the calculated percentage due to tied boundary rows.

Do not use `PERCENT` for a pagination API that always wants 20 records per page. When data grows from 100 to 10,000 rows, “TOP 20 PERCENT” grows from ~20 to ~2,000 rows—a completely different goal from “TOP 20”.

### 6.3. `TOP ... WITH TIES`

SQL Server supports:

```sql
SELECT TOP (2) WITH TIES
    order_id,
    total_amount
FROM orders
ORDER BY total_amount DESC;
```

If the value at position two is 400 and multiple rows share total_amount 400, all tied rows at the **boundary** are included as well. The output may exceed two rows. `WITH TIES` requires ORDER BY and is covered in detail in the next section.

### 6.4. TOP in UPDATE/DELETE: Watch Out for Ordering

SQL Server also permits `TOP` in certain write statements such as UPDATE and DELETE. However, never assume `UPDATE TOP (n)` or `DELETE TOP (n)` automatically targets “the newest n rows”: DML TOP clauses provide no meaningful order on their own. When a write operation must target specific rows in order, design a subquery or CTE with deterministic semantics, appropriate concurrency controls, and transactions.

This lesson focuses on `TOP` in **SELECT queries**; real data selection and modification workflows must be controlled separately.

## 7. Comparing Four DBMSs on the Same Problem

Suppose you need the **3 newest orders**, ordered by `created_at DESC, order_id DESC`:

| DBMS | Common syntax |
| --- | --- |
| PostgreSQL | `ORDER BY created_at DESC, order_id DESC LIMIT 3` |
| MySQL | `ORDER BY created_at DESC, order_id DESC LIMIT 3` |
| SQL Server | `SELECT TOP (3) ... ORDER BY created_at DESC, order_id DESC` |
| Oracle 12c+ | `ORDER BY created_at DESC, order_id DESC FETCH FIRST 3 ROWS ONLY` |

To fetch **page two** at 3 rows per page:

| DBMS | Page-two syntax |
| --- | --- |
| PostgreSQL | `ORDER BY ... LIMIT 3 OFFSET 3` or `ORDER BY ... OFFSET 3 ROWS FETCH NEXT 3 ROWS ONLY` |
| MySQL | `ORDER BY ... LIMIT 3 OFFSET 3` or `ORDER BY ... LIMIT 3, 3` |
| SQL Server | `ORDER BY ... OFFSET 3 ROWS FETCH NEXT 3 ROWS ONLY` |
| Oracle 12c+ | `ORDER BY ... OFFSET 3 ROWS FETCH NEXT 3 ROWS ONLY` |

All examples above must be paired with the actual business-appropriate **SELECT/FROM and ORDER BY**. The table focuses only on the limiting/pagination portion, not standalone runnable SQL statements.

### 7.1. Key Differences to Remember

- `LIMIT n OFFSET m`: n is **rows to take**, m is **rows to skip**.
- `LIMIT m, n` (MySQL): m is **rows to skip**, n is **rows to take**.
- `OFFSET m ROWS FETCH NEXT n ROWS ONLY`: skips m then takes n; in SQL Server it must follow ORDER BY.
- `TOP (n)`: placed after SELECT in SQL Server, with no inline OFFSET inside TOP.
- `FETCH FIRST n ROWS ONLY`: standard in PostgreSQL/Oracle and SQL standard, not directly supported that way in MySQL or SQL Server.
- `WITH TIES` sits in dialect-specific positions and **can return more than n rows**.

### 7.2. Semicolons and Table Names

Every example can end with `;`, yet table names, date/time types, and identifier quoting can vary. For example, PostgreSQL uses `TIMESTAMPTZ`, SQL Server often uses `datetimeoffset` or `datetime2`, and Oracle uses `TIMESTAMP`/`TIMESTAMP WITH TIME ZONE`. Changing the row-limiting clause alone does not automatically make the rest of the DDL and expressions compatible.

## 8. `WITH TIES`: Including All Tied Rows at the Boundary

Suppose we sort by descending total amount. In the sample dataset:

| Rank by total_amount | order_id | total_amount |
| ---: | ---: | ---: |
| 1 | 101 | 500.00 |
| 2 (tied) | 102 | 400.00 |
| 2 (tied) | 103 | 400.00 |
| 2 (tied) | 104 | 400.00 |
| 5 | 105 | 300.00 |
| 6 | 106 | 250.00 |

If you pick **2 rows** by total amount, `LIMIT 2` or `FETCH FIRST 2 ROWS ONLY` returns strictly 2 rows: order 101 and **one of the three** orders totaling 400, unless a secondary key distinguishes them. Yet the requirement “take the top two positions plus all orders tied with second place” must keep **all three** orders at 400.

### 8.1. PostgreSQL and Oracle

PostgreSQL 13+ and Oracle 12c+ support:

```sql
SELECT order_id, total_amount
FROM demo_orders
ORDER BY total_amount DESC
FETCH FIRST 2 ROWS WITH TIES;
```

This runs directly against `demo_orders` in PostgreSQL; on Oracle, use the corresponding `orders` table. The result has **4 rows**: 101 along with 102, 103, 104. The order among equal-amount orders is **undefined**, because ORDER BY only lists `total_amount`.

### 8.2. SQL Server

In SQL Server:

```sql
SELECT TOP (2) WITH TIES
    order_id,
    total_amount
FROM orders
ORDER BY total_amount DESC;
```

On corresponding data, this also returns all orders at the 400 boundary. `TOP WITH TIES` compares the **ORDER BY expressions**, rather than inferring business ties on its own.

### 8.3. Adding a Secondary Key Can Eliminate Ties

Look at this PostgreSQL query:

```sql
SELECT order_id, total_amount
FROM demo_orders
ORDER BY total_amount DESC, order_id DESC
FETCH FIRST 2 ROWS WITH TIES;
```

Because `order_id` is unique, no two rows share the **entire** ORDER BY key `(total_amount, order_id)`. As a result, only **2 rows** are returned. This is a trade-off:

- To **rank by revenue and include all revenue ties**, put only the revenue column in WITH TIES's ORDER BY (and accept undefined order inside the tied group).
- To **paginate consistently with unique row positions**, add a unique secondary key and use `ONLY`/LIMIT/TOP instead.

Do not mix “include all ties” with “strictly n rows per page” without explicitly designing display rules.

### 8.4. `WITH TIES` Does Not Mean Ranking All Groups

`WITH TIES` only extends rows **tying with the last row inside the selected cutoff**. It does not enumerate all rank tiers across the dataset, nor distinguish `RANK`, `DENSE_RANK`, and `ROW_NUMBER`. If a requirement asks for “all products in the top 3 revenue tiers”, you may need a `DENSE_RANK` window function in a subquery rather than limiting to three rows.

## 9. Stable ORDER BY: A Prerequisite for Pagination

Some learners look at:

```sql
SELECT order_id, created_at
FROM demo_orders
ORDER BY created_at DESC
LIMIT 5;
```

and assume results are stable because ORDER BY is present. However, orders 109 and 110 share the same `created_at`. When a LIMIT/OFFSET boundary lands between tied rows, the DBMS can pick different orders across runs. That leads to two types of pagination bugs:

1. A row already shown on page 1 reappears on page 2.
2. A row inside the tied group disappears from every page across consecutive requests.

A clearer query:

```sql
ORDER BY created_at DESC, order_id DESC
```

With unique `order_id` and non-NULL `created_at` in this dataset, every row gets a deterministic position under the two keys.

**However, a unique ORDER BY is not an absolute guarantee across separate HTTP requests.** If the table undergoes inserts, deletes, or updates between page transitions, row positions can still shift; OFFSET counts against **the data state at each query's execution time**. Deterministic order within a single database state is distinct from a frozen result set across an entire pagination session.

### 9.1. Example of Duplicate Rows Caused by a New Order

Suppose page 1 (size = 3) returns 110, 109, 108. Then a new order **111 newer than all others** is inserted before page 2 is requested.

The new order becomes:

```text
111, 110, 109, 108, 107, 106, 105, ...
```

If page 2 uses `OFFSET 3 LIMIT 3`, it returns **108, 107, 106**. Order 108 already appeared on page 1, so the user sees a duplicate. This is caused by data changing between two queries, even though `ORDER BY created_at DESC, order_id DESC` is completely unambiguous.

### 9.2. Transactions and Snapshots

In workflows that must inspect an exact dataset as of one point in time, you can use a **consistent snapshot** or a frozen reporting mechanism designed around transactions and your DBMS. Yet holding open long-running read transactions while users browse multiple pages incurs resource and operational overhead. Never assume “just open a transaction” is free: consider isolation levels (`READ COMMITTED`, `REPEATABLE READ`, etc.), snapshot semantics, session duration, and data volume.

Cursor-based pagination (*keyset/cursor pagination*) is usually a better fit for sequential screens reading live-changing data, as explained in Section 11.

## 10. The Cost of Large OFFSET and How DBMSs Execute It

A query like:

```sql
SELECT order_id, created_at
FROM demo_orders
ORDER BY created_at DESC, order_id DESC
LIMIT 20 OFFSET 100000;
```

logically asks to skip **100,000 preceding rows**, then return up to 20 rows. The DBMS cannot locate that exact position without identifying the preceding rows in the requested order. Even with a matching B-tree index, the engine typically still has to walk through a large number of index entries or rows to skip them, rather than “jumping straight to row 100,001” in constant time.

The cost of deep OFFSET can show up as:

- Increasing numbers of rows read, compared, or discarded as page depth grows.
- Higher sort or index-traversal cost, depending on the plan.
- Higher latency on deep pages compared to page 1, plus greater CPU/I/O usage.
- Page drift whenever rows are inserted or deleted.

Database engines apply various optimizations (ordered index scans, top-N heapsorts, early termination), yet **deep OFFSET remains something to measure**—never assume an engine skips a million rows instantaneously.

### 10.1. Indexes Matching ORDER BY

In PostgreSQL, for a newest-orders query:

```sql
CREATE INDEX idx_demo_orders_recent
ON demo_orders (created_at DESC, order_id DESC);
```

An index can help the DBMS read rows in the desired order without sorting the entire table. When the query adds an equality filter on status:

```sql
SELECT order_id, created_at, total_amount
FROM demo_orders
WHERE status = 'PAID'
ORDER BY created_at DESC, order_id DESC
LIMIT 20;
```

another candidate index can be considered:

```sql
CREATE INDEX idx_demo_orders_status_recent
ON demo_orders (status, created_at DESC, order_id DESC);
```

Because `status` uses an equality filter, the trailing columns of the index can assist sorting orders within that status. Not every index is worth creating: storage, write amplification, and actual plans must be evaluated on representative data volumes.

### 10.2. Read EXPLAIN Instead of Guessing

```sql
EXPLAIN
SELECT order_id, created_at
FROM demo_orders
ORDER BY created_at DESC, order_id DESC
LIMIT 3 OFFSET 3;
```

PostgreSQL displays the **estimated** plan. In an appropriate test environment:

```sql
EXPLAIN (ANALYZE, BUFFERS)
SELECT order_id, created_at
FROM demo_orders
ORDER BY created_at DESC, order_id DESC
LIMIT 3 OFFSET 3;
```

`EXPLAIN (ANALYZE, BUFFERS)` **actually executes the SELECT**, reporting timing, row counts, and buffer/I/O statistics. Inspect the Limit node, Sort/Index Scan nodes, rows scanned, and any gap between estimated and actual counts. On a 10-row sample table, the plan will not reflect multi-million-row performance.

### 10.3. Is Returning Total Row Count Free?

A pagination API often needs both `items` and `totalCount` to render total page counts. Running `COUNT(*)` with the matching filter is a **separate computation** from fetching 20 rows:

```sql
SELECT COUNT(*)
FROM demo_orders
WHERE status = 'PAID';
```

The DBMS may need substantial work to compute the exact count depending on indexes, visibility/statistics, and selectivity. Never assume a `LIMIT 20` query knows the exact total matching row count for free. On large datasets, consider a **hasNextPage** indicator by fetching `pageSize + 1` rows, or use an appropriate counting strategy if the UX does not require exact page counts.

## 11. Keyset Pagination: Paginating by Key Instead of Position

When users mainly **page forward** through a chronological list (newsfeeds, transaction history, recent orders), an important alternative is **keyset pagination** or *cursor-based pagination*. Instead of asking to “skip 100,000 rows”, the application asks for “rows **following the last seen record** in sort order”.

### 11.1. First Page

```sql
SELECT order_id, created_at, total_amount
FROM demo_orders
ORDER BY created_at DESC, order_id DESC
LIMIT 3;
```

The first page returns **110, 109, 108**. Save the last row's keys: order 108 has `created_at = 2026-06-08 09:00:00+07` and `order_id = 108`.

### 11.2. Next Page Using Key Conditions

In PostgreSQL, when both keys are non-NULL, you can compare a row-value tuple:

```sql
SELECT order_id, created_at, total_amount
FROM demo_orders
WHERE (created_at, order_id) <
      (TIMESTAMPTZ '2026-06-08 09:00:00+07', 108)
ORDER BY created_at DESC, order_id DESC
LIMIT 3;
```

The next result is **107, 106, 105**—with no OFFSET. The query locates rows whose key pair is **strictly smaller lexicographically from left to right**; with both columns sorted DESC, `<` advances to older rows.

Equivalent logical expression, easier to adapt across DBMSs:

```sql
WHERE created_at < :last_created_at
   OR (
       created_at = :last_created_at
       AND order_id < :last_order_id
   )
ORDER BY created_at DESC, order_id DESC
```

Here `:last_created_at` and `:last_order_id` are merely placeholder parameter symbols for explanation, **not literal SQL syntax runnable verbatim on every DBMS**. In real code, bind parameters via your API/driver.

### 11.3. Why Is Keyset Pagination Useful?

- **Resumes directly from a real key position**, rather than counting and discarding every preceding row.
- Can leverage indexes on filter and sort columns to seek directly to the next range.
- When new orders arrive **ahead of the cursor**, the next page is not shifted right by OFFSET, avoiding many duplicate-row issues.
- Ideal for “Load more”, infinite scroll, and chronological logs.

Even so, keyset pagination is no silver bullet:

- **Hard to jump straight to page 500** when you only hold page 1's cursor.
- Requires **stable, unique sort keys**; using only a timestamp when multiple rows share timestamps causes cursors to skip rows. Append a unique ID.
- If a sort column is mutable, a row can move across the cursor between calls. Consider filters, concurrency policies, and snapshots when strict consistency is required.
- When keys contain `NULL`, mixed ASC/DESC directions, or custom collations, build matching cursor predicates; never apply `<` blindly to every ORDER BY shape.
- Cursors sent to clients must be designed and validated securely; encode key values along with filter metadata or signatures to prevent tampering, and always validate server-side.

### 11.4. When to Use OFFSET vs. Keyset

| Criterion | OFFSET pagination | Keyset pagination |
| --- | --- | --- |
| Jumping straight to page n | Easy: compute offset | Hard without a cursor near that region |
| First page | Usually simple and fast | Equally simple |
| Very deep pages | Can incur high cost skipping rows | Often much better with proper index/keys |
| New rows inserted ahead of current page | Can cause duplicates or skipped rows | Much less affected by inserts ahead of cursor |
| Exact total page count | Can pair with COUNT | Does not inherently provide total pages |
| API complexity | page, pageSize | cursor, limit, ordering & filter conditions |
| Best-fit UX | Admin tables with numbered page links | Feeds, transaction logs, “Load more” |

Not every project needs keyset pagination. Choose based on UX requirements, pagination depth, data churn, and measured query plans.

## 12. Pagination in APIs: Parameter Validation and Security

Suppose an API accepts `page` and `pageSize`. Before building SQL:

1. Define whether `page` is **1-based** or **0-based** and align frontend and backend.
2. Validate `page` as a valid integer matching convention (non-negative / >= 1); validate `pageSize` as positive and capped at a strict application maximum.
3. Compute `offset` in a sufficiently wide integer type, checking for overflow in `(page - 1) * pageSize`.
4. Choose `ORDER BY` **fixed or from an allowlist of permitted sort options**; append a unique tie-breaker.
5. Bind row count and offset as **value parameters**, never raw string concatenation.
6. Never expose sensitive rows just because pagination is active: `SELECT` columns and authorization checks must still be enforced.

Prepared statement example in PostgreSQL:

```sql
PREPARE paged_orders(INTEGER, INTEGER) AS
SELECT order_id, created_at, total_amount
FROM demo_orders
ORDER BY created_at DESC, order_id DESC
LIMIT $1 OFFSET $2;

-- pageSize = 3, page = 2 -> offset = 3.
EXECUTE paged_orders(3, 3);
```

Production applications should pass values via `PreparedStatement` or driver equivalents rather than interpolating user input strings. Parameter binding syntax differs across PostgreSQL, SQL Server, and Oracle; furthermore, sort column and table names **cannot simply be swapped with value placeholders** like numbers. When letting users pick “newest”, “highest amount”, or “name A–Z”, map that input to a **predefined allowlisted ORDER BY clause**.

### 12.1. Example API Contract

```text
GET /orders?page=2&pageSize=3&sort=newest

Policy:
- page starts at 1
- max pageSize is 100
- sort accepts only: newest, oldest, amount_desc
- newest -> ORDER BY created_at DESC, order_id DESC
- offset = (2 - 1) * 3 = 3
- returns at most 3 records the user/organization is authorized to view
```

Limiting returned rows cannot serve as **access control**. For instance, `LIMIT 10` does not mean only ten sensitive records are exposed if `WHERE` omits tenant/user authorization; repeated API calls can still enumerate the entire table. Scope authorization must execute before or alongside row limiting as a mandatory security filter.

### 12.2. Pagination Must Filter by Organization/User Before Limiting

```sql
SELECT order_id, created_at, total_amount
FROM orders
WHERE tenant_id = :authorized_tenant_id
ORDER BY created_at DESC, order_id DESC
LIMIT :page_size OFFSET :offset;
```

This is an **illustrative named-parameter template**: the `tenant_id` column and placeholder syntax must match your real system. Critically, the authorization filter **lives in the data-fetching query**, not merely in the UI. When users switch pages or sort options, that filter must never be dropped.

## 13. Patterns That Easily Break Result Semantics

### 13.1. Applying LIMIT Before Selecting the Largest Rows

Suppose you want the five highest-value orders. Correct query:

```sql
SELECT order_id, total_amount
FROM demo_orders
ORDER BY total_amount DESC, order_id DESC
LIMIT 5;
```

Error-prone query:

```sql
SELECT order_id, total_amount
FROM (
    SELECT order_id, total_amount
    FROM demo_orders
    LIMIT 5
) AS chosen
ORDER BY total_amount DESC, order_id DESC;
```

The outer query merely sorts **five rows chosen arbitrarily without ordering** by the inner query; there is no guarantee they are the five highest-value orders. Placing ORDER BY at the proper query level determines which rows enter LIMIT.

### 13.2. ORDER BY in a Subquery Does Not Replace Outer ORDER BY

A subquery/CTE with ORDER BY can use that order to pick which rows are fetched/limited inside. Yet you should not assume that order propagates automatically through every outer layer:

```sql
SELECT order_id, total_amount
FROM (
    SELECT order_id, total_amount
    FROM demo_orders
    ORDER BY total_amount DESC, order_id DESC
    LIMIT 5
) AS chosen
ORDER BY order_id ASC;
```

Here **the set of five orders** is chosen by descending amount in the inner query, while **the display order of those five orders** is decided by the outer `ORDER BY order_id ASC`. The two ORDER BY clauses serve distinct roles.

### 13.3. Limiting After GROUP BY Limits Groups, Not Source Rows

```sql
SELECT
    customer_id,
    COUNT(*) AS order_count,
    SUM(total_amount) AS total_amount
FROM demo_orders
GROUP BY customer_id
ORDER BY total_amount DESC, customer_id
LIMIT 2;
```

This returns **the two customers with the highest total order amounts** in the sample data—not “take two orders and sum by customer”. Moving `LIMIT 2` into a source subquery before GROUP BY would undercount each customer's revenue by summing only two chosen orders.

Similarly, with DISTINCT, LIMIT/FETCH applies to **output rows after set processing** in the logical model, rather than capping a fixed number of source rows prior to deduplication.

### 13.4. Paginating with NULL or Duplicate Sort Values

In PostgreSQL:

```sql
SELECT order_id, total_amount
FROM demo_orders
ORDER BY total_amount DESC NULLS LAST, order_id DESC
LIMIT 5;
```

In our sample table `total_amount` is NOT NULL, yet in real schemas sort columns can be nullable. Default NULL placement differs across DBMSs. PostgreSQL and Oracle support `NULLS FIRST`/`NULLS LAST` in ORDER BY; SQL Server typically needs `CASE` or an equivalent expression to enforce a specific NULL policy.

For consistent pagination across DBMSs, explicitly specify **NULL order, case sensitivity, and collation**, not just column names with ASC/DESC. Append a unique key at the end of ORDER BY to break any remaining ties.

### 13.5. Paginating with ROW_NUMBER

When you want an approach easily adapted across DBMSs supporting window functions, you can number rows and filter in an outer block:

```sql
WITH ranked_orders AS (
    SELECT
        order_id,
        created_at,
        ROW_NUMBER() OVER (
            ORDER BY created_at DESC, order_id DESC
        ) AS rn
    FROM demo_orders
)
SELECT order_id, created_at
FROM ranked_orders
WHERE rn BETWEEN 4 AND 6
ORDER BY rn;
```

The result matches page 2, size 3 (IDs 107, 106, 105) on the sample data. `ROW_NUMBER()` is **1-based**, so page 2 spans positions 4–6; by contrast, OFFSET counts skipped rows starting at **0**. You cannot put `WHERE rn BETWEEN 4 AND 6` inside **the same SELECT block** that defines `rn`; use a CTE or subquery so the outer block can filter on it.

`ROW_NUMBER` is not inherently faster than OFFSET; the DBMS still must order and number the relevant rows. This pattern is especially helpful when returning line numbers, picking top-N **per group**, or supporting older engines/versions with limited OFFSET/FETCH syntax.

## 14. Common Mistakes When Switching Between DBMSs

| Misconception or mistake | Problem | Solution |
| --- | --- | --- |
| Copying PostgreSQL `LIMIT 10` into SQL Server | SQL Server does not use that LIMIT syntax | Use `TOP (10)` or `OFFSET 0 ROWS FETCH NEXT 10 ROWS ONLY` |
| Copying SQL Server `TOP (10)` into PostgreSQL | TOP is not PostgreSQL limiting syntax | Use `LIMIT 10` or `FETCH FIRST 10 ROWS ONLY` |
| Using `FETCH FIRST 10 ROWS ONLY` directly in every MySQL version | MySQL commonly uses LIMIT; support differs | Use syntax supported by target MySQL version |
| Omitting OFFSET when writing SQL Server FETCH NEXT | SQL Server OFFSET/FETCH has strict syntax rules | Write `ORDER BY ... OFFSET 0 ROWS FETCH NEXT n ROWS ONLY` |
| Thinking `LIMIT 10, 20` takes 10 and skips 20 | In MySQL, the first number is offset | Read it as skip 10, take 20; prefer LIMIT 20 OFFSET 10 |
| Using LIMIT/TOP without ORDER BY | “First rows” has no defined meaning | Add business ordering |
| ORDER BY date only when multiple records share dates | Tied rows can swap across executions | Append a unique tie-breaker such as order_id |
| Assuming next page stays fixed when new data arrives | OFFSET counts against current state at query time | Consider keyset or snapshots based on goals |
| Using `WITH TIES` while demanding exact n rows per page | WITH TIES can return extra rows | Separate tie-inclusion needs from strict page sizing |
| Using `TOP 10 PERCENT` when wanting strictly 10 rows | PERCENT computes a ratio, not fixed row count | Use `TOP (10)` |
| Believing an index makes huge OFFSET free | Still typically traverses skipped entries | Measure with EXPLAIN and consider keyset |
| Computing `(page - 1) * size` without validation | Negative page, size 0, or integer overflow | Enforce bounds and safe numeric types |
| Concatenating user-supplied sort column names | Opens SQL injection in identifiers/clauses | Map to an allowlist of permitted ORDER BY clauses |
| Using LIMIT for access control | Only caps rows per call, does not authorize | Enforce tenant/user filters server-side |
| Using ROW_NUMBER with non-unique ORDER BY | Ranks can be unstable on tied values | Add a unique secondary key inside OVER |

## 15. Applied Exercises

Complete the exercises below using `demo_orders` created in Section 2; exercises asking for other DBMS syntax assume a logically equivalent `orders` table.

### Exercise 1 — Three Newest Orders

Write a SELECT retrieving the three newest orders by `created_at`, using descending `order_id` to break timestamp ties. Write two PostgreSQL versions: one with `LIMIT` and one with `FETCH FIRST`.

Hint: both use `ORDER BY created_at DESC, order_id DESC` and must return **110, 109, 108**.

### Exercise 2 — Third Page, Three Rows per Page

The API uses 1-based page numbering. Compute `OFFSET` for page 3 and write the PostgreSQL query. Predict the three returned `order_id`s. Then convert the limiting clause to MySQL's `LIMIT offset, count` and SQL Server/Oracle's `OFFSET ... FETCH`.

Hint: `OFFSET = (3 - 1) * 3 = 6`; on the sample data the result is **104, 103, 102**.

### Exercise 3 — How Do TOP and FETCH Differ in Placement?

Write a SQL Server query fetching the five highest-amount orders using `TOP (5)`. Then rewrite it using `ORDER BY ... OFFSET 0 ROWS FETCH NEXT 5 ROWS ONLY`. Why is `SELECT TOP (5) ... LIMIT 5` not a valid way to combine both syntaxes to “guarantee” five rows?

### Exercise 4 — Revenue Ties

By descending total amount, fetch “the top two positions and all orders tied with second place”. Use PostgreSQL `FETCH FIRST 2 ROWS WITH TIES` and SQL Server `TOP (2) WITH TIES`. Verify why **4 rows are returned**. If you add `order_id` to ORDER BY, why might only 2 rows come back?

### Exercise 5 — Data Changing Between Pages

Suppose page 1 returns **110, 109, 108**. Then order 111 is inserted with a newer timestamp than all existing orders before page 2 is queried with `OFFSET 3`. Show why **108 can appear a second time**. Write a page-2 query using order 108's `(created_at, order_id)` cursor to avoid being affected by a new order inserted ahead of it.

### Exercise 6 — Sorting with NULLs

Suppose table `products` has a nullable `rating`. You need to display highest-rated products first, unrated products last; multiple products can share the same rating. Design an `ORDER BY` handling NULLs with a unique secondary key. Why might `ORDER BY rating DESC` alone fail when switching DBMSs?

### Exercise 7 — Total Page Count

After filtering, a table has 101 rows, with 20 rows per page. How many pages are there? How many rows are on the last page? Why does querying the current page with LIMIT 20 not provide the total 101 for free?

Hint: total pages = `CEIL(101.0 / 20) = 6`; the last page has one row. Run `COUNT(*)` with the matching filter predicate if you truly need the total row count.

### Exercise 8 — Fixing Misplaced LIMIT Level

Someone wants the five highest-amount orders and writes `SELECT ... FROM (SELECT ... LIMIT 5) ... ORDER BY total_amount DESC`. Explain why this does not guarantee the right result set and fix it by putting ORDER BY at the appropriate level.

### Exercise 9 — Trying Pagination with ROW_NUMBER

Use `ROW_NUMBER() OVER (ORDER BY created_at DESC, order_id DESC)` and a CTE to fetch rows with `rn BETWEEN 4 AND 6`. Compare this with `LIMIT 3 OFFSET 3`. Which part is **1-based** position and which part is **0-based** skip count?

### Exercise 10 — Abuse-Resistant API

Propose validation rules for `page`, `pageSize`, and `sort`: max pageSize, offset overflow check, allowed sort list, and tenant filter. Write a parameterized SQL query for row count and offset. Why should you never concatenate `ORDER BY ` directly with an arbitrary sort string from the client?

## 16. Practical Summary

When turning a pagination requirement into SQL, follow this sequence:

```text
Identify permitted rows and filter predicates accurately
                     |
                     v
Choose business ORDER BY
  + unique secondary key for deterministic order
                     |
                     v
Pick the DBMS row-limiting syntax
  PostgreSQL/MySQL : LIMIT n OFFSET m
  PostgreSQL/Oracle: OFFSET m ROWS FETCH NEXT n ROWS ONLY
  SQL Server       : TOP (n) or ORDER BY ... OFFSET/FETCH
                     |
                     v
Validate page/pageSize/sort, bind parameters
                     |
                     v
Measure performance; for deep OFFSET, consider keyset
```

**`LIMIT`, `FETCH FIRST`, and `TOP` all select a slice of results, yet syntax and auxiliary features vary across DBMSs.** `OFFSET` paginates by position, but requires a distinguishing `ORDER BY` and can become costly on deep pages. `WITH TIES` solves boundary ties rather than enforcing fixed page sizes. For continuously changing lists, keyset pagination is often worth considering.

Final rule: **correct pagination starts with sort semantics and data scope, not with picking LIMIT or TOP**. Only after defining order, stability, access permissions, and page UX should you choose compatible syntax for PostgreSQL, MySQL, SQL Server, or Oracle and verify performance on real workloads.
