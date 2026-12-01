# Offset Pagination and Its Limits When Data Changes

When an SQL query returns thousands or millions of rows, an application rarely displays everything at once. **Offset pagination** splits results into fixed-size pages: skip a leading number of rows and fetch up to a specified number of subsequent rows. This approach is easy to understand, lets users jump directly to page 2, page 3, or any arbitrary page, and is widely supported across database management systems (DBMSs).

However, pagination is not merely writing `LIMIT` and `OFFSET`. If rows are **inserted, deleted, or updated between two page loads**, previously seen rows can reappear, unseen rows can be skipped, and the total page count can change. Even when nobody modifies data, a query lacking a sufficiently explicit `ORDER BY` can still return unstable pages.

This lesson explains how offset pagination works, how to choose a deterministic sort order, its limitations under changing data, snapshot mechanisms, and alternatives when you need consistent traversal over a result set.

## 1. How Do OFFSET and LIMIT Work?

Logically, to display one page of results, SQL needs to:

1. Identify rows matching the `WHERE` condition.
2. Sort them according to `ORDER BY`.
3. **Skip** the number of rows specified by `OFFSET`.
4. **Return** up to the number of rows specified by `LIMIT`.

Example on **PostgreSQL**, MySQL/MariaDB, and SQLite:

```sql
SELECT product_id, product_name, created_at
FROM products
ORDER BY created_at DESC, product_id DESC
LIMIT 10 OFFSET 20;
```

Meaning: sort newest products first; skip the **first 20 rows of the sorted result**; take at most the **next 10 rows**. With 1-based page numbering and 10 rows per page, this is **page 3**.

`OFFSET` is not “the ID of the first row”. `OFFSET 20` means skipping 20 **rows in the current query order**, not `WHERE product_id > 20`.

### Small List Example

Suppose rows are sorted by `id ASC`:

```text
1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11
```

With `LIMIT 3`:

| Page (1-based) | OFFSET | Returned IDs |
| ---: | ---: | --- |
| 1 | 0 | 1, 2, 3 |
| 2 | 3 | 4, 5, 6 |
| 3 | 6 | 7, 8, 9 |
| 4 | 9 | 10, 11 |
| 5 | 12 | No rows |

If fewer than `LIMIT` rows remain, the DBMS returns **fewer than the limit**. If `OFFSET` is greater than or equal to the result set's row count, the page can be **empty**. That is not automatically an SQL error.

### Offset Calculation Formula

For a **1-based** paging system:

\[
\text{offset} = (\text{page} - 1) \times \text{pageSize}
\]

For example, `page = 4`, `pageSize = 25`:

\[
(4 - 1) \times 25 = 75
\]

SQL query to fetch page 4:

```sql
SELECT product_id, product_name
FROM products
ORDER BY product_id ASC
LIMIT 25 OFFSET 75;
```

If an API uses **0-based** page numbering, the formula is `offset = pageIndex * pageSize`. Clarify the API input convention upfront to avoid **off-by-one** page errors.

| Convention | First page | Second page | OFFSET at page size 25 |
| --- | ---: | ---: | --- |
| 1-based pages | `page=1` | `page=2` | 0, 25 |
| 0-based pages | `pageIndex=0` | `pageIndex=1` | 0, 25 |

## 2. ORDER BY Is Necessary for Meaningful Pagination

In SQL, without `ORDER BY`, **row order is not guaranteed**. Data might happen to appear in primary key or on-disk order, yet the DBMS is free to switch execution plans, use a different index, or run parallel scans; thus each page can vary across runs.

**Avoid writing:**

```sql
SELECT product_id, product_name
FROM products
LIMIT 10 OFFSET 10;
```

This SQL may run on some DBMSs, but does not define which rows belong on page 2. Physical storage order, auto-increment IDs, or the fact that the previous run returned the same rows **do not replace** `ORDER BY`.

**Write instead:**

```sql
SELECT product_id, product_name
FROM products
ORDER BY product_id ASC
LIMIT 10 OFFSET 10;
```

Here `product_id` is assumed to be a **unique primary key**. When data does not change, queries for different pages share the exact same sort rule with no ambiguity from duplicates.

### ORDER BY on a Non-Unique Column Can Still Be Unstable

Suppose rows share the same `created_at`:

| product_id | created_at | product_name |
| ---: | --- | --- |
| 15 | 2026-03-01 09:00:00 | A |
| 16 | 2026-03-01 09:00:00 | B |
| 17 | 2026-03-01 09:00:00 | C |

The query below sorts only by timestamp:

```sql
SELECT product_id, created_at
FROM products
ORDER BY created_at DESC
LIMIT 2 OFFSET 0;
```

When multiple rows share the same `created_at`, the database **is not required** to order tied rows by `product_id`. When the next page executes as a separate query, the relative order of tied rows can shift and cause duplicates or omissions **even when data has not changed**.

Add a unique **tie-breaker**:

```sql
SELECT product_id, created_at
FROM products
ORDER BY created_at DESC, product_id DESC
LIMIT 2 OFFSET 0;
```

The ordering `(created_at DESC, product_id DESC)` fixes every row's position when `product_id` is unique.

**Rule:** whenever sort columns can contain duplicate values, append one or more columns to establish a **total order**, usually ending with the unique primary key. A total order guarantees determinism for **the same dataset and comparison rules**, though it cannot freeze pages when the dataset itself changes.

### NULLs and Collation Also Affect Order

If `created_at` allows `NULL`, the position of `NULL` rows in `ORDER BY` depends on the DBMS, sort direction, and syntax such as `NULLS FIRST`/`NULLS LAST` where supported. For text columns, **collation** governs capitalization, diacritics, and many string comparison details.

Therefore, for repeatable pagination:

- Use the exact same `ORDER BY` on every page.
- Specify `NULL` placement if data can be missing and the dialect supports it.
- Understand the active collation, especially when switching environments.
- Append a unique tie-breaking column at the end of the sort list.
- Keep `WHERE`, sort order, and filters identical across page loads.

## 3. Pagination Syntax Across DBMSs

Database engines differ in syntax while sharing the same concept: sort, skip `offset` rows, and return up to `pageSize` rows.

| DBMS | Example: take 10 rows, skip 20 rows | Notes |
| --- | --- | --- |
| **PostgreSQL** | `LIMIT 10 OFFSET 20` | Supports both `LIMIT`/`OFFSET` and `OFFSET ... FETCH` |
| **MySQL/MariaDB** | `LIMIT 10 OFFSET 20` | Also `LIMIT 20, 10`: first number is offset, second is row count |
| **SQLite** | `LIMIT 10 OFFSET 20` | Also `LIMIT 20, 10` per SQLite rules |
| **SQL Server 2012+** | `OFFSET 20 ROWS FETCH NEXT 10 ROWS ONLY` | Must follow `ORDER BY` |
| **Oracle Database 12c+** | `OFFSET 20 ROWS FETCH NEXT 10 ROWS ONLY` | Should pair with a deterministic `ORDER BY` |

### PostgreSQL, MySQL/MariaDB, and SQLite

```sql
SELECT product_id, product_name, created_at
FROM products
ORDER BY created_at DESC, product_id DESC
LIMIT 10 OFFSET 20;
```

MySQL/MariaDB and SQLite also support a shorthand form:

```sql
-- MySQL/MariaDB/SQLite: offset comes first, row count comes second.
SELECT product_id, product_name, created_at
FROM products
ORDER BY created_at DESC, product_id DESC
LIMIT 20, 10;
```

Both syntaxes mean “skip 20 rows, return at most 10 rows” on engines that support both. However, `LIMIT 20, 10` does **not** mean take 20 rows and skip 10.

### SQL Server

```sql
-- SQL Server 2012+:
SELECT product_id, product_name, created_at
FROM dbo.products
ORDER BY created_at DESC, product_id DESC
OFFSET 20 ROWS
FETCH NEXT 10 ROWS ONLY;
```

`OFFSET` is part of `ORDER BY` in this T-SQL syntax. Never write `FETCH NEXT` standalone without `ORDER BY`.

### Oracle Database

```sql
-- Oracle Database 12c+:
SELECT product_id, product_name, created_at
FROM products
ORDER BY created_at DESC, product_id DESC
OFFSET 20 ROWS
FETCH NEXT 10 ROWS ONLY;
```

Older Oracle releases used `ROWNUM` or `ROW_NUMBER()` for pagination. On modern versions, the `OFFSET ... FETCH` row-limiting clause is usually cleaner. Still, do not take PostgreSQL's `LIMIT` syntax and assume Oracle supports it verbatim.

### Do Not Mix Dialects When Porting

Queries in multi-DBMS docs or apps should state the target dialect explicitly. `LIMIT` and `OFFSET ... FETCH` are not interchangeable keyword-by-keyword. Some ORMs/query builders generate engine-specific SQL, yet developers must still verify **sort ordering and data consistency**; an ORM cannot prevent duplicates or gaps caused by concurrent writes.

## 4. LIMIT and OFFSET Always Apply to the Same Filter

Paginating a filtered list requires placing `WHERE` in **the same query** as `ORDER BY`, `LIMIT`, and `OFFSET`:

```sql
SELECT product_id, product_name, status, created_at
FROM products
WHERE status = 'ACTIVE'
ORDER BY created_at DESC, product_id DESC
LIMIT 10 OFFSET 20;
```

Here `OFFSET 20` skips 20 **sorted ACTIVE products**, not 20 arbitrary rows from the table before looking for ACTIVE products.

A common mistake is applying `WHERE status = 'ACTIVE'` on one page while dropping or altering that filter on another page. The two pages then come from different result sets, making duplicate/gap analysis under a single order impossible.

When a user changes filters (for example, from ACTIVE to SOLD) or changes sort order (from newest to price ascending), the application should usually **reset to page 1**. Reusing `OFFSET 100` from the previous filter can produce an empty page or an unexpected slice.

## 5. Biggest Limitation: INSERT Ahead of Current Position Causes Duplicates

Suppose a table has 10 records sorted by **descending ID**:

```text
Before insert:
110, 109, 108, 107, 106, 105, 104, 103, 102, 101

Page 1: LIMIT 3 OFFSET 0
        [110, 109, 108]

Page 2 if data does not change:
        [107, 106, 105]
```

After the user loads page 1, another transaction inserts record ID `111` (which sorts **ahead** of older rows under `ORDER BY id DESC`):

```text
After insert:
111, 110, 109, 108, 107, 106, 105, 104, 103, 102, 101

Page 2: LIMIT 3 OFFSET 3
                      ↓
        [108, 107, 106]
```

**ID 108 appears on both page 1 and page 2.** Why? Because `OFFSET` always counts from the **start of the current list**. A new row inserted at the front shifts every older row back by one slot.

| Point in time | Page | OFFSET | Result |
| --- | ---: | ---: | --- |
| Before INSERT | 1 | 0 | 110, 109, 108 |
| After INSERT 111 | 2 | 3 | **108**, 107, 106 |
| Without INSERT | 2 | 3 | 107, 106, 105 |

In real applications, the same happens whenever a new order, article, transaction, or filter-matching row arrives. `ORDER BY id DESC` is unique and deterministic within **each data state**, yet it **cannot prevent duplicates across two different states**.

### Other INSERT Scenarios Can Produce Different Effects

- A new row sorting **before the page boundary**: can push a previously seen row onto the next page, causing a duplicate.
- A new row sorting **after the page boundary**: only affects later pages.
- A new row failing `WHERE`: has no effect on the paginated result set.
- A new row tying on sort keys with an old row: without a unique tie-breaker, order becomes non-deterministic too.

The root issue is that row positions inside the result set **are shifting**, while offset remains a static integer.

## 6. DELETE Ahead of Current Position Causes Skipped Rows

Starting from the original dataset again:

```text
110, 109, 108, 107, 106, 105, 104, 103, 102, 101

Page 1: [110, 109, 108]
```

After loading page 1, another transaction deletes record `110`. The data becomes:

```text
109, 108, 107, 106, 105, 104, 103, 102, 101

Page 2: LIMIT 3 OFFSET 3
        [106, 105, 104]
```

**ID 107 is skipped** as the user moves from page 1 to page 2. Before the deletion, it sat right after the viewed items; after deleting one leading row, it shifted up to position 3, right inside the slice skipped by `OFFSET 3`.

| Point in time | Page | OFFSET | Result |
| --- | ---: | ---: | --- |
| Before DELETE | 1 | 0 | 110, 109, 108 |
| After DELETE 110 | 2 | 3 | **106**, 105, 104 |
| Without DELETE | 2 | 3 | **107**, 106, 105 |

The user might never see ID 107 even though the record still exists. The same effect occurs when a row **no longer matches the filter predicate**, such as a status changing from `ACTIVE` to `ARCHIVED`.

### Why Can't ORDER BY Alone Fix This?

`ORDER BY id DESC` determines which row comes before or after within **each individual query**. Yet after a DELETE, whichever row stands at the 4th position (1-based) changes. No pure `OFFSET` arithmetic can know ahead of time that a row on an earlier page disappeared between two requests.

Therefore, pairing `ORDER BY` with a unique key is **necessary** but **not sufficient** when traversing an unchanging dataset across multiple queries is required.

## 7. UPDATE Can Also Move Rows Across Pages

INSERT and DELETE are not the only culprits. If `ORDER BY` uses a mutable field, an `UPDATE` can pull a record from deep pages up to the front, or push it further down.

For instance, a system sorts articles by `updated_at DESC`:

```sql
SELECT article_id, title, updated_at
FROM articles
WHERE status = 'PUBLISHED'
ORDER BY updated_at DESC, article_id DESC
LIMIT 20 OFFSET 20;
```

Suppose an article previously on page 3 is edited; its `updated_at` changes and it jumps to page 1. Other rows shift downward, so an `OFFSET` traversal can duplicate or skip rows even though **zero records were inserted or deleted**.

Distinguish two kinds of UPDATE:

1. **Updating a column outside `ORDER BY` and `WHERE`:** row positions normally stay put, though displayed content can differ between queries.
2. **Updating a column in `ORDER BY` or `WHERE`:** sort order or set membership changes, bringing duplicate/skip risk.

In high-churn datasets, sorting by `created_at` can be stabler than `updated_at` if creation time is immutable. Still, INSERT and DELETE continue to shift positions; changing the sort column **does not eliminate** the offset problem.

## 8. PostgreSQL Practice: Observing Duplicates and Skips

This section runs on **PostgreSQL** in a practice database. The `sql_offset_lab` table is purely for demonstration. INSERT/DELETE modifications are wrapped in a transaction ending with `ROLLBACK` to preserve initial data.

### 8.1. Creating Data with an Explicit Order

```sql
CREATE TABLE sql_offset_lab (
    id         INTEGER PRIMARY KEY,
    created_at TIMESTAMP NOT NULL,
    title      VARCHAR(100) NOT NULL
);

INSERT INTO sql_offset_lab (id, created_at, title)
VALUES
    (101, TIMESTAMP '2026-03-01 09:01:00', 'Item 101'),
    (102, TIMESTAMP '2026-03-01 09:02:00', 'Item 102'),
    (103, TIMESTAMP '2026-03-01 09:03:00', 'Item 103'),
    (104, TIMESTAMP '2026-03-01 09:04:00', 'Item 104'),
    (105, TIMESTAMP '2026-03-01 09:05:00', 'Item 105'),
    (106, TIMESTAMP '2026-03-01 09:06:00', 'Item 106'),
    (107, TIMESTAMP '2026-03-01 09:07:00', 'Item 107'),
    (108, TIMESTAMP '2026-03-01 09:08:00', 'Item 108'),
    (109, TIMESTAMP '2026-03-01 09:09:00', 'Item 109'),
    (110, TIMESTAMP '2026-03-01 09:10:00', 'Item 110');
```

The ordering `created_at DESC, id DESC` on the sample dataset matches descending ID order. Fetch two consecutive pages without modifications:

```sql
-- Page 1:
SELECT id, created_at, title
FROM sql_offset_lab
ORDER BY created_at DESC, id DESC
LIMIT 3 OFFSET 0;

-- Page 2:
SELECT id, created_at, title
FROM sql_offset_lab
ORDER BY created_at DESC, id DESC
LIMIT 3 OFFSET 3;
```

Expected result: page 1 has IDs `110, 109, 108`; page 2 has IDs `107, 106, 105`.

### 8.2. Simulating an INSERT Between Two Page Loads

```sql
BEGIN;

-- Simulate user loading page 1 first.
SELECT id
FROM sql_offset_lab
ORDER BY created_at DESC, id DESC
LIMIT 3 OFFSET 0;

-- A new record arrives at the top of the order.
INSERT INTO sql_offset_lab (id, created_at, title)
VALUES (111, TIMESTAMP '2026-03-01 09:11:00', 'New item');

-- Simulate user loading page 2 after data changed.
SELECT id
FROM sql_offset_lab
ORDER BY created_at DESC, id DESC
LIMIT 3 OFFSET 3;

-- Restore practice data.
ROLLBACK;
```

The two pages return `110, 109, 108` and `108, 107, 106`. ID 108 repeats.

**About this simulation:** here the INSERT happens on **the same connection inside the same transaction** for repeatability and `ROLLBACK`. In real apps, the change usually comes from **another committed transaction** between two page opens; under PostgreSQL's default `READ COMMITTED` isolation level, separate `SELECT` statements see different committed snapshots. This self-INSERT example only illustrates **position shifting**; do not infer from it that a `REPEATABLE READ` transaction would see an INSERT from another transaction (Section 10).

### 8.3. Simulating a DELETE Between Two Page Loads

After the `ROLLBACK` above, record `111` is gone and the table returns to its initial state:

```sql
BEGIN;

SELECT id
FROM sql_offset_lab
ORDER BY created_at DESC, id DESC
LIMIT 3 OFFSET 0;

DELETE FROM sql_offset_lab
WHERE id = 110;

SELECT id
FROM sql_offset_lab
ORDER BY created_at DESC, id DESC
LIMIT 3 OFFSET 3;

ROLLBACK;
```

Page 1 returns `110, 109, 108`; page 2 after deletion returns `106, 105, 104`. ID 107 is skipped while stepping from page 1 to page 2.

Note: `DELETE` statements here are strictly for **your self-created practice table**, and are rolled back with `ROLLBACK`. Never run them on real production data.

### 8.4. Cleaning Up the Table When Done

```sql
-- Only run if sql_offset_lab is a table you created for this lesson:
DROP TABLE sql_offset_lab;
```

If you plan to work through the exercises at the end of this document, keep the table and drop it only when no longer needed.

## 9. Why Does Large OFFSET Often Slow Queries Down?

Offset pagination's cost grows with the number of rows that must be skipped. This query:

```sql
SELECT id, created_at, title
FROM articles
WHERE status = 'PUBLISHED'
ORDER BY created_at DESC, id DESC
LIMIT 20 OFFSET 200000;
```

wants **20 rows**, yet must establish enough of the sort order to walk past the **preceding 200,000 rows**. A matching B-tree index lets the engine read in order without sorting the entire table, yet the engine usually still has to **traverse many entries** before skipping a large offset. Without a matching index, the DBMS may have to filter and sort a large volume of data.

Actual runtime cost depends on execution plan, indexes, predicates, caches, row width, heap lookups, and DBMS optimizer internals; there is no single universal runtime formula. Still, **deep OFFSET rarely “jumps instantaneously” to row N like indexing an array element**.

### Small LIMIT Does Not Mean a Cheap Query

Example:

```sql
-- First page:
SELECT id, created_at
FROM articles
ORDER BY created_at DESC, id DESC
LIMIT 20 OFFSET 0;

-- A very deep page:
SELECT id, created_at
FROM articles
ORDER BY created_at DESC, id DESC
LIMIT 20 OFFSET 500000;
```

Both **return at most 20 rows**, yet the deep page may read and inspect vastly more rows. If an app lets callers pass `page=1000000` with a large page size, a single request can consume heavy resources even though the UI displays only a few rows.

### Indexes for Filtering and Ordering

Suppose you frequently filter by `status` and sort by `created_at DESC, id DESC` in PostgreSQL:

```sql
CREATE INDEX ix_articles_status_created_id
ON articles (status, created_at DESC, id DESC);
```

This composite index can help queries with `WHERE status = 'PUBLISHED'` and `ORDER BY created_at DESC, id DESC`, depending on data distribution and the query plan. If the query selects only columns present in the index, the DBMS may even use an access path with fewer heap reads when conditions permit.

Use `EXPLAIN` or `EXPLAIN ANALYZE` in a test environment to observe:

- Does the query use an index scan, bitmap scan, or sequential scan?
- Is there a memory/disk-heavy sort?
- How many rows are actually scanned or discarded before returning the page?
- How does the plan change as `OFFSET` grows?
- What is the cost of any accompanying `COUNT(*)`?

Never run `EXPLAIN ANALYZE` on data-modifying statements outside a safe test environment, because it **executes the statement**; the examples here are `SELECT` only.

## 10. Snapshots and Isolation: How to Keep the Same Dataset?

Two page loads are **two separate queries**. If the system allows concurrent transactions to modify data between them, results can reflect **two different points in time**.

### READ COMMITTED

In PostgreSQL under `READ COMMITTED` isolation, each `SELECT` statement sees a snapshot of committed data as of the moment that statement starts (along with changes made by the current transaction itself, per engine rules). Hence, even when two `SELECT`s share a `READ COMMITTED` transaction, rows committed by another transaction between them **can appear in the second query**.

```sql
-- PostgreSQL:
BEGIN ISOLATION LEVEL READ COMMITTED;

SELECT id
FROM sql_offset_lab
ORDER BY created_at DESC, id DESC
LIMIT 3 OFFSET 0;

-- On another connection, an INSERT/DELETE might COMMIT right here.

SELECT id
FROM sql_offset_lab
ORDER BY created_at DESC, id DESC
LIMIT 3 OFFSET 3;

COMMIT;
```

The snippet above **only illustrates the scenario**; it does not spawn concurrent transactions on its own. Two connections are needed to test concurrent changes in practice.

### REPEATABLE READ / SNAPSHOT

In PostgreSQL, a `REPEATABLE READ` transaction uses a single consistent snapshot for ordinary reads throughout the transaction (aside from its own writes). Therefore, if two queries execute within **the same transaction** using the same total `ORDER BY`, INSERTs/DELETEs committed by other transactions after that snapshot will not shift the result set read by that transaction.

```sql
-- PostgreSQL, same connection; use when a consistent snapshot is needed:
BEGIN ISOLATION LEVEL REPEATABLE READ READ ONLY;

SELECT id
FROM sql_offset_lab
ORDER BY created_at DESC, id DESC
LIMIT 3 OFFSET 0;

SELECT id
FROM sql_offset_lab
ORDER BY created_at DESC, id DESC
LIMIT 3 OFFSET 3;

COMMIT;
```

**The critical requirement is sharing the same transaction/snapshot.** In web UIs, page 1 and page 2 are usually loaded by **two separate HTTP requests**, each opening its own transaction. Merely configuring `REPEATABLE READ` per request **does not ensure** they share the same snapshot.

Keeping a database transaction open for minutes while a user clicks “Next page” is usually expensive: it ties up a connection, holds back snapshot horizons, can delay dead-tuple cleanup, or impact operations depending on the engine. DBMSs offer specialized snapshot/cursor/export-snapshot features, yet there is no universal “keep all pages immutable across all HTTP requests” recipe using `LIMIT/OFFSET` alone.

### When You Need a Consistent Snapshot for Data Exports

For reports, reconciliations, or exports that require **every row exactly once** as of a point in time, you can choose:

- Run multiple queries inside **one consistent snapshot read transaction**, if DBMS/isolation and volume permit.
- Run a single query and read incrementally via a DBMS **cursor/streaming** within a valid session/transaction.
- Materialize a **fixed set of IDs or frozen results** into a temporary table, job table, or export file with a clear lifecycle, then paginate over that frozen set.
- Read against a system-designed immutable version/snapshot marker, if architecture and business rules support it.

**A timestamp cutoff `created_at <= :cutoff` does not automatically create a full snapshot.** It can filter out newly inserted rows with later creation times, yet older rows can still be deleted, change status, or have sort fields updated between pages; backdated timestamps can also break the assumption. Never treat a plain timestamp predicate as a guaranteed snapshot mechanism.

## 11. COUNT(*), Total Page Count, and Changing Data

A “Page 3 / 125” UI typically runs two queries:

```sql
-- Page data query:
SELECT id, title, created_at
FROM articles
WHERE status = 'PUBLISHED'
ORDER BY created_at DESC, id DESC
LIMIT 20 OFFSET 40;

-- Count query:
SELECT COUNT(*) AS total_items
FROM articles
WHERE status = 'PUBLISHED';
```

Both queries must share **identical filters**. Even so, if they run at different moments, `total_items` may not match the exact rows currently displayed. For instance, after fetching page 3, some articles might be deleted or change status, lowering the count, or new articles might arrive and raise the total.

### Computing Total Pages

Given `totalItems` and `pageSize > 0`:

\[
\text{totalPages} = \left\lceil
\frac{\text{totalItems}}{\text{pageSize}}
\right\rceil
\]

For example, `totalItems=103` and `pageSize=20` gives `totalPages=6`. When `totalItems=0`, total data pages is normally 0; UI display rules may vary, though they should stay consistent.

In application integer arithmetic, you can compute this without floating-point math via `(totalItems / pageSize) + (totalItems % pageSize == 0 ? 0 : 1)` to avoid overflow risks in `totalItems + pageSize - 1` when numbers are very large.

### COUNT(*) Carries Its Own Cost

On very large tables, `COUNT(*)` with complex filters can be an expensive query. Returning a 20-row page does not make counting millions of rows free. Options to consider:

- Provide only `hasNext` instead of total page count when the UI only offers “Next / Load more”.
- Use estimated or cached totals clearly labeled **estimated** when business rules permit.
- Compute exact counts only on explicit user demand, or inside a report snapshot.
- Fetch `pageSize + 1` rows to detect whether **at that query's snapshot** a next row exists, while displaying only `pageSize` rows.

Example with page size 20, fetching 21 rows:

```sql
SELECT id, title
FROM articles
WHERE status = 'PUBLISHED'
ORDER BY created_at DESC, id DESC
LIMIT 21 OFFSET 40;
```

If 21 rows come back, the current page has at least one following row **in that query's snapshot**. Display at most 20 rows; use the 21st row only to set `hasNext`. Do not advance the next page's offset by 21: if keeping page size 20 under offset pagination, the next page still uses `OFFSET 60`.

While this avoids a full count query, `hasNext` can still change after an INSERT/DELETE. It does not turn offset pagination into an immutable snapshot traversal.

## 12. Using OFFSET in APIs and Avoiding Input Errors

Suppose an API uses 1-based `page` and `size` rows per page:

```text
GET /api/articles?page=3&size=20
```

The backend should validate:

- `page >= 1`.
- `size >= 1` and not exceeding a **maximum cap** set by the API, such as 100.
- `(page-1)*size` does not overflow integer bounds.
- `ORDER BY` uses a stable rule, preferring a unique tie-breaker.
- Filters and sort fields come from an allowlist; never concatenate raw client-supplied column names into SQL.
- For very deep pages, enforce depth limits or switch approaches if query cost becomes unacceptable.

### Java JDBC Example with PostgreSQL

This snippet assumes `connection` is an open `java.sql.Connection` to the database. The API uses 1-based pages:

```java
int page = 3;
int pageSize = 20;

if (page < 1 || pageSize < 1 || pageSize > 100) {
    throw new IllegalArgumentException("Invalid page or pageSize");
}

// Compute as long; multiplyExact detects overflow.
long offset = Math.multiplyExact((long) (page - 1), (long) pageSize);

String sql = """
    SELECT id, created_at, title
    FROM articles
    WHERE status = ?
    ORDER BY created_at DESC, id DESC
    LIMIT ? OFFSET ?
    """;

try (PreparedStatement ps = connection.prepareStatement(sql)) {
    ps.setString(1, "PUBLISHED");
    ps.setInt(2, pageSize);
    ps.setLong(3, offset);

    try (ResultSet rs = ps.executeQuery()) {
        while (rs.next()) {
            System.out.println(
                rs.getLong("id") + " | " + rs.getString("title")
            );
        }
    }
}
```

`PreparedStatement` separates **values** from SQL text, avoiding direct interpolation into SQL expressions. However, ordinary `?` parameters **cannot substitute column names or `ORDER BY` keywords**. If the API lets users pick a sort field, map valid choices to a predefined set of column names before constructing SQL.

In the example above, `page=3` and `pageSize=20` yield `offset=40`. An application policy may reject excessively large `offset` values or steer callers toward cursor/seek pagination on deep lists. Check the actual numeric type limits accepted by your driver and DBMS.

### UI and Pagination State

When a user modifies filters or sort order, reset back to page 1. In continuously updated apps, decide whether to show a prompt such as “List updated; reload from the beginning”. If an open page becomes empty after deletions, the UI can refresh totals and navigate to a valid page instead of treating it as a backend error.

**A page parameter is not a cursor:** `page=3` describes a numeric slot in *the current result*. It does not identify “the last row the user saw”.

## 13. Alternative: Keyset/Seek Pagination

When the goal is stepping sequentially through a continuously changing list, **keyset pagination** (also called **seek/cursor pagination**) often fits better than offset. Instead of counting and skipping every preceding row, the next query starts from **the sort values of the last row read**.

Suppose the sort order is:

```sql
ORDER BY created_at DESC, id DESC
```

First page:

```sql
-- PostgreSQL:
SELECT id, created_at, title
FROM articles
WHERE status = 'PUBLISHED'
ORDER BY created_at DESC, id DESC
LIMIT 20;
```

Suppose the last row of page 1 has `created_at = '2026-03-01 09:08:00'` and `id = 108`. The next page can use:

```sql
-- PostgreSQL, illustrative cursor from previous page's last row:
SELECT id, created_at, title
FROM articles
WHERE status = 'PUBLISHED'
  AND (
      created_at < TIMESTAMP '2026-03-01 09:08:00'
      OR (
          created_at = TIMESTAMP '2026-03-01 09:08:00'
          AND id < 108
      )
  )
ORDER BY created_at DESC, id DESC
LIMIT 20;
```

This is a **lexicographic** comparison over the sort pair. In PostgreSQL with compatible column types, it can be written concisely:

```sql
SELECT id, created_at, title
FROM articles
WHERE status = 'PUBLISHED'
  AND (created_at, id)
      < (TIMESTAMP '2026-03-01 09:08:00', 108)
ORDER BY created_at DESC, id DESC
LIMIT 20;
```

The tuple comparison above works when **both columns sort DESC**, are non-`NULL`, and have compatible comparison semantics. For mixed ASC/DESC or nullable columns, construct the seek predicate step-by-step rather than blindly using `<`.

### Why Does Keyset Reduce Duplicates from Leading INSERTs?

If a new row arrives after page 1 with a sort key **greater than** the last seen row, that row **does not satisfy** “key less than cursor”. It will not shift the next page boundary like `OFFSET`. The next query starts right **after the known key value**.

Keyset is advantageous for “Load more”, feeds, logs, and deep multi-page lists, especially with an index supporting the order and seek predicate. Still:

- Keyset **does not automatically create an immutable snapshot**. Unread rows can still be deleted, stop matching filters, or change sort keys; results can still change.
- If a previously read row is updated so it moves **past the cursor**, it can reappear; choose stable sort keys and suitable product rules.
- A cursor should never contain only `created_at` when rows can share timestamps; include the full sort key set, including a unique ID.
- Keyset is not convenient for **jumping directly to page 500** like offset.
- API cursors should bind to active filters/sorts, and be encoded and validated as needed so callers cannot corrupt semantics or abuse queries. Value placeholders must still be safely bound.

### Comparing Approaches

| Characteristic | OFFSET/LIMIT | Keyset/seek | Fixed snapshot |
| --- | --- | --- | --- |
| Jump to arbitrary page N | Easy | Not direct | Possible if results are materialized and numbered |
| Load next page | Easy | Easy with cursor | Easy within snapshot scope |
| Cost at very deep pages | Usually grows with offset | Usually independent of depth with proper index | Depends on how snapshot is stored/read |
| New leading INSERT duplicates seen rows | Possible | Usually avoided with stable sort keys | No, within the same snapshot |
| DELETE/UPDATE between requests | Can cause skips or duplicates | Can change traversed set; less sensitive to index shifts | Does not affect rows frozen in snapshot |
| Best suited for | Small/medium rarely changing lists needing page numbers | Feeds, “Load more”, large datasets | Exports/reconciliations needing consistent snapshots |

No single approach is always best. Choose based on **user requirements**, data scale, concurrent write rate, random page-jump needs, and consistency guarantees.

## 14. Real-World Application Scenarios

### Slowly Changing Product Catalog

An admin screen with a few thousand products, filtered by category, needing direct jump-to-page-N links and infrequent writes. `LIMIT/OFFSET` with a unique `ORDER BY`, appropriate index, and clear refresh behavior is usually sufficient.

### Notification List with Continuous New Events

New notifications constantly arrive at the top. If a user scrolls from page 1 to page 2 with offset, new arrivals between requests easily cause already-read notifications to appear again. **Keyset** on `(created_at DESC, id DESC)` usually fits “Load more” much better.

### End-of-Day Reconciliation Report

Every transaction as of a cutoff must be counted **exactly once**. Allowing concurrent writes while running independent `LIMIT/OFFSET` exports can skip or duplicate rows across page boundaries. You need a **snapshot or materialized fixed result set** for reporting; merely swapping `OFFSET` for keyset does not guarantee absolute consistency if rows are still updated or deleted.

### Changing Status Filter

A user browses orders with `status = 'PENDING'` while another staff member approves an order to `APPROVED`. The processed row disappears from the PENDING list, pulling subsequent rows forward by one slot. This is a **set-membership change effect**, equivalent to a DELETE for the filtered query even with no physical row deletion.

## 15. Common Errors and Fixes

| Symptom | Possible cause | Approach |
| --- | --- | --- |
| Page 2 repeats a row from page 1 | A new INSERT arrived ahead of the page boundary | Consider snapshot or keyset requirements; do not expect offset to stay frozen |
| An unseen row gets skipped | DELETE or filter/sort UPDATE shifted rows forward | Pick an appropriate consistency model; account for changing membership |
| Duplicates/skips even when data is unchanged | Missing `ORDER BY` or tied sort values without tie-breaker | Add a total order, typically ending with the primary key |
| `page=1` in API starts at row 11 | Confused 0-based with 1-based paging | Standardize `(page-1)*size` or `pageIndex*size` |
| Page N turns empty after deletions | Row count shrank, offset exceeded end of result | Refresh pagination state, totals, and navigation cleanly |
| Sort changed yet old offset kept | Page offset came from previous order | Reset to page 1 when sort/filter changes |
| `ORDER BY created_at` is non-deterministic | Multiple rows share timestamps | Append unique `id` as tie-breaker |
| Very deep pages run slowly | Engine must walk many rows to skip offset | Check indexes, cap depth, consider keyset |
| `COUNT(*)` and item list disagree | Two queries saw two different points in time | Accept eventual UI freshness or use a snapshot when needed |
| `REPEATABLE READ` still shows different pages | Two HTTP requests use two separate transactions | Review snapshot lifecycle; freeze results if strict consistency is required |
| Extreme `LIMIT/OFFSET` causes heavy load | Unvalidated input, huge page numbers | Enforce max size/offset and integer overflow checks |
| JOIN inflates row count before LIMIT | Non-1-to-1 JOIN duplicates parent entities | Define the **pagination unit**; paginate entity IDs first, then JOIN |

### Paginating After JOIN: Watch the Result Unit

If an order has multiple line items, this SQL:

```sql
SELECT o.order_id, o.created_at, i.item_id
FROM orders AS o
JOIN order_items AS i ON i.order_id = o.order_id
ORDER BY o.created_at DESC, o.order_id DESC
LIMIT 20 OFFSET 0;
```

paginates **20 JOIN result rows**, not 20 distinct orders. One order with 10 items consumes 10 rows of the page. To paginate **20 orders**, normally select 20 order IDs in a sorted, limited CTE/subquery first, then fetch details for those IDs via a follow-up query or deliberate JOIN.

PostgreSQL example:

```sql
WITH page_orders AS (
    SELECT order_id, created_at
    FROM orders
    ORDER BY created_at DESC, order_id DESC
    LIMIT 20 OFFSET 0
)
SELECT p.order_id, p.created_at, i.item_id
FROM page_orders AS p
LEFT JOIN order_items AS i ON i.order_id = p.order_id
ORDER BY p.created_at DESC, p.order_id DESC, i.item_id;
```

The post-JOIN output **may exceed 20 rows**, yet belongs to **at most the 20 selected orders**. Still account for concurrent data changes if another page is loaded at a later time.

## 16. Practice Exercises

### Exercise 1 — Computing OFFSET

An API uses 1-based page numbering with 15 rows per page. Calculate `OFFSET` for pages 1, 2, 5, and 10. Write a PostgreSQL `SELECT` to fetch page 5 sorted by `id ASC`.

### Exercise 2 — Deterministic ORDER BY

Table `articles` has columns `id` (unique), `created_at` (may duplicate), and `title`. Why can `ORDER BY created_at DESC` produce inconsistent pages even with no INSERTs or DELETEs? Write a replacement `ORDER BY`.

### Exercise 3 — Detecting Duplicates from INSERT

Initially, IDs in `DESC` order are `9, 8, 7, 6, 5, 4, 3, 2, 1`. A user views page 1 with `LIMIT 3 OFFSET 0`. Then a new ID `10` is inserted at the top. Determine page 2 with `LIMIT 3 OFFSET 3` and which row repeats.

### Exercise 4 — Detecting Skips from DELETE

Start again from `9, 8, 7, 6, 5, 4, 3, 2, 1`. After viewing page 1, ID `9` is deleted. Determine page 2 and which row was skipped relative to the initial order.

### Exercise 5 — COUNT and Total Pages

A list has 101 rows, 20 rows per page. Calculate total pages and the last page's offset. If 2 rows are then deleted before the user opens the last page, what can happen? Can you assume the earlier count is still accurate?

### Exercise 6 — Choosing a Pagination Strategy

Choose and explain the best fit:

1. An admin catalog with 2,000 records needing direct navigation to page 8.
2. A feed receiving thousands of new posts per minute, mostly using “Load more”.
3. An accounting export where every row as of a cutoff must appear exactly once.
4. A live order-processing monitor where order statuses change continuously.

### Exercise 7 — Writing a Keyset Query

Table `articles` sorts by `created_at DESC, id DESC`. The last row of the current page has `created_at='2026-03-01 10:00:00'`, `id=500`. Write the `WHERE` condition to fetch rows **after** the cursor, assuming `created_at` and `id` are non-`NULL`.

### Solution Hints

1. Offsets are `0`, `15`, `60`, `135` respectively. Page 5: `SELECT * FROM articles ORDER BY id ASC LIMIT 15 OFFSET 60;` (assuming the table has an `id` column).
2. Duplicate timestamps leave relative order among tied rows unspecified; use `ORDER BY created_at DESC, id DESC`.
3. Page 1 before INSERT: `9,8,7`. After adding 10, page 2 at offset 3: `7,6,5`. ID `7` repeats.
4. Page 1: `9,8,7`. Deleting 9 leaves `8,7,6,5,4,3,2,1`. Page 2 at offset 3: `5,4,3`; ID `6` is skipped.
5. `CEIL(101/20)=6` pages; page 6 has `OFFSET 100`. After deleting 2 rows, only 99 remain and page 6 may return empty regardless of which rows were deleted; the earlier count no longer reflects the current state.
6. (1) OFFSET with unique `ORDER BY` and a matching index. (2) Keyset/cursor on stable sort keys. (3) Snapshot/frozen result set, streamed or paginated over the captured set. (4) Consider keyset or session-based refresh depending on operational needs and tolerance for live changes.
7. Condition: `WHERE created_at < TIMESTAMP '2026-03-01 10:00:00' OR (created_at = TIMESTAMP '2026-03-01 10:00:00' AND id < 500)`, combined with other filters via parentheses while keeping `ORDER BY created_at DESC, id DESC`.

Key takeaway: **OFFSET/LIMIT selects a positional slice of the result set at query execution time**. A total `ORDER BY` ensures deterministic order, yet does not freeze row positions when inserts, deletes, or updates occur. When traversing live-changing data without page drift, consider keyset pagination; when exporting exact point-in-time data, use an explicit snapshot or frozen result set.
