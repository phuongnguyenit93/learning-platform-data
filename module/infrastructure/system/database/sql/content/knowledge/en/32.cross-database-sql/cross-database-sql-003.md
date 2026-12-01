# LIMIT, FETCH FIRST, TOP, and Pagination Strategies

When a query matches millions of rows, applications usually need to display only a slice: the first 20 products, the 50 most recent orders, page three of a customer list, or the top 10 highest-revenue records. SQL provides several ways to limit row counts, though syntax differs across database management systems: PostgreSQL/MySQL/SQLite commonly use `LIMIT`, the SQL standard defines `FETCH FIRST`, SQL Server provides `TOP` and `OFFSET ... FETCH`, and Oracle supports the row-limiting clause as well as `ROW_NUMBER()`.

This lesson belongs to the **Cross-Database SQL** chapter of the Database SQL module. Its goal is to cover both syntax and semantics so you can write queries with deterministic results, paginate accurately as data changes, and avoid queries getting progressively slower on deep pages.

The most important point:

> **Limiting row counts does not define which rows are returned.** To make results meaningful, define ordering with `ORDER BY` using a sufficiently deterministic sort key. To paginate large datasets, choose an appropriate strategy instead of defaulting to huge `OFFSET` values.

## 1. SQL Does Not Guarantee Order Without ORDER BY

A relational table is a set of rows; the database makes no promise to return rows in insertion order, primary-key order, physical disk order, or index order.

Example:

```sql
SELECT ticket_id, title
FROM tickets;
```

This query has no `ORDER BY`. The database may return rows in one order on this run and a different order on the next due to plan changes, indexes, vacuuming, parallel execution, or data updates.

Even if the query currently returns ascending IDs on a development machine, that is not an SQL guarantee.

### 1.1. LIMIT Does Not Automatically Pick the "First Rows"

```sql
SELECT ticket_id, title
FROM tickets
LIMIT 10;
```

This statement caps output at 10 rows, but without `ORDER BY`, there is no business definition of which 10 rows those are.

If the requirement is the 10 newest tickets:

```sql
SELECT ticket_id, title, created_at
FROM tickets
ORDER BY created_at DESC, ticket_id DESC
LIMIT 10;
```

`created_at DESC` puts the newest timestamps first; `ticket_id DESC` serves as a tie-breaker when multiple tickets share the same timestamp.

### 1.2. Ordering Must Be Unique Enough for Pagination

Suppose:

| ticket_id | created_at |
| ---: | --- |
| 10 | 2026-10-01 10:00:00 |
| 11 | 2026-10-01 10:00:00 |
| 12 | 2026-10-01 09:00:00 |

If you only write `ORDER BY created_at DESC`, rows 10 and 11 tie. The database may return them in any order within the tied group. When paginating with `LIMIT/OFFSET`, unstable tie ordering can cause a row to appear on two pages or be skipped between queries.

Clearer ordering:

```sql
ORDER BY created_at DESC, ticket_id DESC
```

If `ticket_id` is unique, the ordering across all rows is uniquely determined.

### 1.3. Where Does ORDER BY Actually Take Effect?

`ORDER BY` on the outermost query determines the order of results returned to the client. An `ORDER BY` inside a subquery does not guarantee the outer query preserves that order unless the ordering is used in an operation with well-defined semantics and the outer query also specifies the required order.

Example:

```sql
SELECT *
FROM (
    SELECT ticket_id, created_at
    FROM tickets
    ORDER BY created_at DESC
) AS recent_tickets;
```

Do not rely on subquery ordering for presentation. Write:

```sql
SELECT *
FROM (
    SELECT ticket_id, created_at
    FROM tickets
) AS recent_tickets
ORDER BY created_at DESC, ticket_id DESC;
```

## 2. LIMIT and OFFSET in PostgreSQL, MySQL, and SQLite

Familiar syntax:

```sql
SELECT columns
FROM table_name
ORDER BY sort_column
LIMIT row_count OFFSET row_to_skip;
```

- `LIMIT row_count`: maximum number of rows.
- `OFFSET row_to_skip`: how many rows to skip before returning results.
- `OFFSET` is 0-based: `OFFSET 0` skips no rows.

### 2.1. LIMIT Example

```sql
SELECT ticket_id, title, created_at
FROM tickets
ORDER BY created_at DESC, ticket_id DESC
LIMIT 20;
```

Retrieves at most the 20 newest tickets.

### 2.2. OFFSET Example

```sql
SELECT ticket_id, title, created_at
FROM tickets
ORDER BY created_at DESC, ticket_id DESC
LIMIT 20 OFFSET 40;
```

Skips the first 40 rows and returns up to the next 20 rows. This is page three when each page has 20 rows and pages are 1-indexed:

\[
OFFSET=(page-1)\times pageSize
\]

With `page=3` and `pageSize=20`, `OFFSET` is 40.

### 2.3. MySQL Compatibility Syntax

MySQL supports the form:

```sql
SELECT ticket_id, title
FROM tickets
ORDER BY ticket_id
LIMIT 40, 20;
```

`LIMIT offset, row_count` is equivalent to `LIMIT row_count OFFSET offset`. When writing cross-database code, the form with the explicit `OFFSET` keyword is more readable and less prone to parameter-order mistakes.

### 2.4. LIMIT ALL and LIMIT 0

In PostgreSQL:

```sql
SELECT * FROM tickets LIMIT ALL;
SELECT * FROM tickets LIMIT 0;
```

- `LIMIT ALL` places no cap on row count.
- `LIMIT 0` returns 0 rows, useful in certain schema/plan inspection scenarios or API checks.

Not all DBMSs support these variants. For broad compatibility, stick to basic forms supported by your target engines.

### 2.5. LIMIT and OFFSET Can Be Parameterized

PostgreSQL, MySQL, and SQLite commonly allow passing numeric values via parameter markers in prepared statements depending on the driver:

```sql
SELECT ticket_id, title
FROM tickets
ORDER BY ticket_id
LIMIT ? OFFSET ?;
```

Java example:

```java
PreparedStatement ps = conn.prepareStatement(
    "SELECT ticket_id, title " +
    "FROM tickets ORDER BY ticket_id LIMIT ? OFFSET ?"
);
ps.setInt(1, pageSize);
ps.setLong(2, offset);
```

Verify binding syntax and numeric types per driver/DBMS. Never concatenate `pageSize`/`offset` from raw input into SQL; parameter binding prevents injection and formatting bugs.

## 3. FETCH FIRST and OFFSET ... FETCH

`FETCH FIRST` is the SQL Standard row-limiting syntax supported by many DBMSs. Common structure:

```sql
SELECT columns
FROM table_name
ORDER BY sort_column
OFFSET offset_rows ROWS
FETCH NEXT fetch_rows ROWS ONLY;
```

Some engines allow `FETCH FIRST n ROWS ONLY` without `OFFSET`.

### 3.1. FETCH FIRST

```sql
SELECT ticket_id, title, created_at
FROM tickets
ORDER BY created_at DESC, ticket_id DESC
FETCH FIRST 10 ROWS ONLY;
```

Retrieves at most the top 10 rows after sorting.

`FIRST` and `NEXT` can be used per syntax context; `ROW` and `ROWS` are also accepted variants by DBMSs. For readability, `FETCH FIRST n ROWS ONLY` is typically used when there is no offset.

### 3.2. OFFSET ... FETCH NEXT

```sql
SELECT ticket_id, title, created_at
FROM tickets
ORDER BY created_at DESC, ticket_id DESC
OFFSET 40 ROWS
FETCH NEXT 20 ROWS ONLY;
```

This expresses offset-based pagination, equivalent to `LIMIT 20 OFFSET 40`.

### 3.3. FETCH FIRST in PostgreSQL

PostgreSQL supports:

```sql
SELECT ticket_id, title
FROM tickets
ORDER BY ticket_id
FETCH FIRST 5 ROWS ONLY;
```

and the offset form:

```sql
SELECT ticket_id, title
FROM tickets
ORDER BY ticket_id
OFFSET 5 ROWS
FETCH NEXT 5 ROWS ONLY;
```

PostgreSQL also supports `FETCH FIRST ... WITH TIES` in modern versions. `WITH TIES` requires `ORDER BY` and may return more rows than requested if subsequent rows match the sort key of the last selected row.

### 3.4. FETCH FIRST in Oracle

Oracle Database 12c and later support the row-limiting clause:

```sql
SELECT ticket_id, title, created_at
FROM tickets
ORDER BY created_at DESC, ticket_id DESC
FETCH FIRST 10 ROWS ONLY;
```

Pagination:

```sql
SELECT ticket_id, title, created_at
FROM tickets
ORDER BY created_at DESC, ticket_id DESC
OFFSET 20 ROWS
FETCH NEXT 10 ROWS ONLY;
```

Oracle also supports variants such as `FETCH FIRST n PERCENT ROWS ONLY` and `WITH TIES` within the row-limiting clause. Always verify the Oracle version and exact query syntax.

### 3.5. FETCH FIRST in DB2 and Other Engines

DB2 and several other DBMSs support `FETCH FIRST n ROWS ONLY`; newer versions may support `OFFSET/FETCH` with specific syntax. Do not infer that every product with the `FETCH` keyword supports every variant—especially `WITH TIES`, `PERCENT`, bind parameters, and clause placement.

### 3.6. FETCH vs. LIMIT: Which to Choose?

| Criterion | LIMIT/OFFSET | FETCH FIRST/OFFSET FETCH |
| --- | --- | --- |
| Familiarity | Common in PostgreSQL/MySQL/SQLite | Closer to SQL Standard |
| Engine support | Depends on DBMS | Common in enterprise engines |
| Readability | Concise | Explicit |
| Cross-engine portability | Not universal | Broader, still requires dialect checks |
| WITH TIES | Not in basic `LIMIT` | Supported by some DBMSs |
| PERCENT | Not in basic `LIMIT` | Supported by some DBMSs |

No single pagination SQL query runs verbatim on every DBMS. If an application supports multiple dialects, use a dialect-aware query builder/abstraction or write dedicated adapters.

## 4. TOP in SQL Server

SQL Server commonly uses `TOP`:

```sql
SELECT TOP (10)
    ticket_id,
    title,
    created_at
FROM dbo.tickets
ORDER BY created_at DESC, ticket_id DESC;
```

`TOP (10)` caps results at 10 rows.

### 4.1. TOP Accepts Parameters

SQL Server allows an expression in parentheses, which can be a variable:

```sql
DECLARE @row_count int = 10;

SELECT TOP (@row_count)
    ticket_id, title
FROM dbo.tickets
ORDER BY ticket_id DESC;
```

With JDBC, a parameter marker can be placed appropriately depending on the SQL Server driver:

```java
PreparedStatement ps = conn.prepareStatement(
    "SELECT TOP (?) ticket_id, title " +
    "FROM dbo.tickets ORDER BY ticket_id DESC"
);
ps.setInt(1, pageSize);
```

Test on the exact driver and SQL Server version. Table names, column names, and sort directions cannot be bound with `?` as values; those choices must come from an allowlist.

### 4.2. TOP PERCENT

SQL Server supports:

```sql
SELECT TOP (10) PERCENT
    ticket_id, title
FROM dbo.tickets
ORDER BY created_at DESC, ticket_id DESC;
```

`PERCENT` requests a percentage of the top rows, with the actual row count rounded according to SQL Server rules. It is not the same as `LIMIT 10` (10 rows).

If the total row count changes, the number of returned rows changes too. Never use `TOP PERCENT` for fixed 20-row-per-page pagination.

### 4.3. TOP WITH TIES

```sql
SELECT TOP (5) WITH TIES
    ticket_id, title, score
FROM dbo.search_results
ORDER BY score DESC;
```

If the 5th row has score 90 and more rows also have score 90, all rows tying on the `ORDER BY` expression are returned as well.

**The result may contain more than 5 rows.** Do not add a unique tie-breaker column to `ORDER BY` if your goal is to keep all tied scores; doing so breaks ties and defeats `WITH TIES`. If your goal is deterministic pagination, add a unique tie-breaker and omit `WITH TIES`.

### 4.4. TOP in UPDATE and DELETE

SQL Server permits `TOP` in DML, for example:

```sql
DELETE TOP (100)
FROM dbo.expired_sessions;
```

Without a deterministic order, you cannot tell which 100 rows get deleted. `TOP` in `DELETE`/`UPDATE` does not permit a direct `ORDER BY` the way `SELECT` does.

If business logic requires deleting the 100 oldest sessions, select the keys via an ordered CTE or subquery:

```sql
;WITH oldest AS (
    SELECT TOP (100) session_id
    FROM dbo.expired_sessions
    ORDER BY expires_at, session_id
)
DELETE s
FROM dbo.expired_sessions AS s
JOIN oldest AS o
  ON o.session_id = s.session_id;
```

This is a SQL Server pattern; consider locks, triggers, foreign keys, and concurrency under real workloads. Never use `TOP` to delete rows without a clearly defined business condition.

## 5. Legacy Oracle: ROWNUM and ROW_NUMBER

Prior to Oracle 12c, row limiting was typically implemented using `ROWNUM` or the analytic function `ROW_NUMBER()`.

### 5.1. ROWNUM Is Assigned Before ORDER BY in the Same Query Block

A classic mistake:

```sql
SELECT ticket_id, created_at
FROM tickets
WHERE ROWNUM <= 10
ORDER BY created_at DESC;
```

In Oracle, `ROWNUM` is assigned as rows are selected within the query block; `ROWNUM <= 10` may pick 10 arbitrary rows first and then sort them. Thus the result is not necessarily the 10 newest rows in the entire table.

### 5.2. Put ORDER BY Inside an Inline View

```sql
SELECT ticket_id, created_at
FROM (
    SELECT ticket_id, created_at
    FROM tickets
    ORDER BY created_at DESC, ticket_id DESC
)
WHERE ROWNUM <= 10;
```

The subquery sorts first; the outer query block limits rows after receiving that ordering.

### 5.3. Two-Level ROWNUM Pagination

To fetch rows 21 through 30:

```sql
SELECT ticket_id, created_at
FROM (
    SELECT ordered_rows.*, ROWNUM AS rn
    FROM (
        SELECT ticket_id, created_at
        FROM tickets
        ORDER BY created_at DESC, ticket_id DESC
    ) ordered_rows
    WHERE ROWNUM <= 30
)
WHERE rn > 20
ORDER BY rn;
```

The innermost layer sorts; the middle layer caps at row 30 and assigns row numbers; the outer layer skips the first 20 rows. This is a common historical technique in legacy Oracle applications.

### 5.4. ROW_NUMBER Is More General

```sql
SELECT ticket_id, created_at
FROM (
    SELECT
        ticket_id,
        created_at,
        ROW_NUMBER() OVER (
            ORDER BY created_at DESC, ticket_id DESC
        ) AS rn
    FROM tickets
)
WHERE rn BETWEEN 21 AND 30
ORDER BY rn;
```

`ROW_NUMBER()` numbers rows according to the window order. This pattern is also useful for top-N-per-group, not just pagination.

With Oracle 12c+, `OFFSET ... FETCH` is usually cleaner and easier to read. Still, when maintaining legacy systems, understanding `ROWNUM` and `ROW_NUMBER()` remains essential.

## 6. Top-N and Top-N-Per-Group Are Not the Same

Limiting total rows differs from fetching N rows **within each group**.

### 6.1. Top 10 Products Overall

```sql
SELECT product_id, product_name, revenue
FROM product_sales
ORDER BY revenue DESC, product_id
FETCH FIRST 10 ROWS ONLY;
```

Returns at most 10 products across the entire table.

### 6.2. Top 3 Products per Category

```sql
SELECT category_id, product_id, revenue
FROM (
    SELECT
        category_id,
        product_id,
        revenue,
        ROW_NUMBER() OVER (
            PARTITION BY category_id
            ORDER BY revenue DESC, product_id
        ) AS rn
    FROM product_sales
) ranked
WHERE rn <= 3
ORDER BY category_id, rn;
```

`PARTITION BY category_id` resets the counter per category. The result contains at most 3 products for each group.

### 6.3. ROW_NUMBER, RANK, and DENSE_RANK

| Function | Tie Behavior | Example scores 100, 90, 90, 80 |
| --- | --- | --- |
| `ROW_NUMBER` | Always assigns a distinct number per row | 1, 2, 3, 4 |
| `RANK` | Same rank on ties, skips subsequent numbers | 1, 2, 2, 4 |
| `DENSE_RANK` | Same rank on ties, no gaps in subsequent numbers | 1, 2, 2, 3 |

Use `ROW_NUMBER()` when you need at most N rows per group and want each row deterministically identified via a unique tie-breaker.

Use `RANK()`/`DENSE_RANK()` when the business rule asks for every row ranked in the top N. In that case, the actual row count can exceed N.

### 6.4. Including All Tied Scores in the Top 3

```sql
SELECT category_id, product_id, revenue
FROM (
    SELECT
        category_id,
        product_id,
        revenue,
        RANK() OVER (
            PARTITION BY category_id
            ORDER BY revenue DESC
        ) AS revenue_rank
    FROM product_sales
) ranked
WHERE revenue_rank <= 3
ORDER BY category_id, revenue_rank, product_id;
```

Do not include `product_id` inside `RANK()`'s `ORDER BY` if products with identical revenue should share the same rank; adding a unique key there forces distinct ordering and eliminates revenue ties.

### 6.5. Why TOP/LIMIT Cannot Solve Top-N-Per-Group

`LIMIT 3` or `TOP (3)` only limits the **entire result set**. Fetching N rows per group requires window functions, `LATERAL`/`APPLY`, or an engine-specific equivalent.

## 7. WITH TIES and What Ties Mean

Some DBMSs allow returning extra rows that tie with the last selected row:

```sql
SELECT ticket_id, score
FROM search_results
ORDER BY score DESC
FETCH FIRST 5 ROWS WITH TIES;
```

If the 5th row has score 80 and 4 more rows also have score 80, the result can contain 9 rows.

### 7.1. ORDER BY Defines Ties Across the Entire Expression List

If you write:

```sql
ORDER BY score DESC, ticket_id
FETCH FIRST 5 ROWS WITH TIES;
```

Two rows are considered tied only if they match on both `score` and `ticket_id`. If `ticket_id` is unique, there will normally be no ties.

Therefore:

- To rank by score and keep all tied scores: `ORDER BY score DESC` with `WITH TIES`.
- To return an exact, deterministically ordered set of rows: add a unique key and use `ONLY`/`LIMIT`/standard `TOP`.

### 7.2. WITH TIES Is Not Stable Pagination

`WITH TIES` fits leaderboards, top scores, or reports that must keep tied groups intact. It does not solve pagination by itself: a page's row count can exceed the limit, and you would need explicit rules to define page boundaries across tied groups.

## 8. OFFSET Pagination: Calculating Page Offsets

With `pageSize` rows per page and 1-based page numbering:

\[
offset=(page-1)\times pageSize
\]

Examples:

| page | pageSize | offset | Requested rows |
| ---: | ---: | ---: | --- |
| 1 | 20 | 0 | 1–20 |
| 2 | 20 | 20 | 21–40 |
| 3 | 20 | 40 | 41–60 |
| 10 | 20 | 180 | 181–200 |

### 8.1. Formula in Java

```java
long offset = Math.multiplyExact(
    (long) page - 1L,
    (long) pageSize
);
```

`Math.multiplyExact` detects integer overflow rather than silently computing a wrong offset. Before this, validate that `page >= 1`, `pageSize` is within reasonable bounds, and inputs are non-negative.

### 8.2. Always Cap pageSize on the Server

Never trust a client to always send `pageSize=10`. A user can send `1,000,000` or an enormous number, overloading the database, network transfer, and memory.

Example:

```java
int normalizedPageSize = Math.min(
    Math.max(requestedPageSize, 1),
    100
);
```

The cap of 100 is an example policy; real systems choose limits based on payload size, SLAs, and workload.

### 8.3. Out-of-Range Pages

If there are 47 rows total and `pageSize=20`, page 4 has offset 60 and returns empty. The API should decide whether to return an empty list, an out-of-range error, or clamp to the last page.

Never let the UI assume the database automatically turns page 4 into page 3.

### 8.4. COUNT(*) for Total Pages

```sql
SELECT COUNT(*)
FROM tickets
WHERE status = 'open';
```

Total pages:

\[
totalPages=\left\lceil\frac{totalRows}{pageSize}\right\rceil
\]

If `totalRows=47` and `pageSize=20`, `totalPages=3`.

`COUNT(*)` can be expensive on large datasets and may not reflect the exact same snapshot as the page query if executed in separate transactions/snapshots. For infinite-scroll UIs, you often do not need an exact page count—only whether more rows exist.

## 9. OFFSET Pagination Costs Grow on Deep Pages

Example:

```sql
SELECT ticket_id, title
FROM tickets
ORDER BY created_at DESC, ticket_id DESC
LIMIT 20 OFFSET 500000;
```

The database still has to locate and skip a large number of rows before returning the next 20. An appropriate index helps find the ordering faster, yet large offsets still typically require scanning past all preceding entries.

At `OFFSET 0`, the cost is usually low. The deeper you paginate, the more rows must be skipped.

### 9.1. Advantages of OFFSET

- Simple syntax.
- Easy to jump directly to page N.
- Works well for small tables or shallow page depths.
- Easy to pair with UIs showing page numbers and total pages.
- Straightforward for rarely changing reports or snapshots.

### 9.2. Disadvantages

- Deep pages can be slow due to skipping many rows.
- Inserts or deletes between requests shift row positions.
- Each page depends on data state at query time.
- Total `COUNT` queries can be expensive.
- Non-unique ordering causes duplicate or skipped rows even when data does not change.

### 9.3. Data Changes Between Requests Cause Duplicates or Skips

Suppose page 1 returns rows 1–20 ordered newest-first. Before page 2 loads, a new row is inserted at the top of the list. When querying `OFFSET 20`, the previous 20th row shifts down to position 21 and appears again on page 2.

Conversely, if a row before the offset is deleted, another row gets skipped.

This is a consequence of **positional** pagination while the dataset mutates between requests.

### 9.4. Isolation Alone Does Not Fix Multi-Request Pagination

Reading two pages inside a single transaction/snapshot can preserve a consistent view. However, each HTTP request normally opens a new transaction; you cannot assume page 1 and page 2 share the same snapshot.

Keeping a transaction/snapshot open while a user browses many pages ties up connections, holds snapshots open too long, and interferes with MVCC maintenance. Consider snapshot tokens, versioning, or keyset pagination rather than long-lived transactions.

## 10. Keyset Pagination (Seek Pagination)

Keyset pagination does not skip rows by position. It uses values from the last row of the previous page as a **continuation marker**.

Suppose newest-first ordering:

```sql
ORDER BY created_at DESC, ticket_id DESC
```

First page:

```sql
SELECT ticket_id, title, created_at
FROM tickets
ORDER BY created_at DESC, ticket_id DESC
FETCH FIRST 20 ROWS ONLY;
```

Suppose the last row on page 1 has:

```text
created_at = 2026-10-01 09:30:00+07
ticket_id = 501
```

The next page fetches rows appearing **after that marker** in the same order:

```sql
SELECT ticket_id, title, created_at
FROM tickets
WHERE (created_at, ticket_id) < (
    TIMESTAMPTZ '2026-10-01 09:30:00+07',
    501
)
ORDER BY created_at DESC, ticket_id DESC
FETCH FIRST 20 ROWS ONLY;
```

Because both sort keys are `DESC`, `<` selects pairs smaller than the last row's marker. Tuple comparison syntax is supported by PostgreSQL; other DBMSs may require writing the equivalent condition explicitly.

### 10.1. Equivalent Condition Without Tuple Comparison

```sql
SELECT ticket_id, title, created_at
FROM tickets
WHERE created_at < TIMESTAMPTZ '2026-10-01 09:30:00+07'
   OR (
        created_at = TIMESTAMPTZ '2026-10-01 09:30:00+07'
        AND ticket_id < 501
   )
ORDER BY created_at DESC, ticket_id DESC
FETCH FIRST 20 ROWS ONLY;
```

This logic is explicit and easily ported to DBMSs that do not support row-value comparisons in the required form.

### 10.2. Why Keyset Is Usually Faster on Deep Pages

The database can seek directly to the continuation position using the key values and a matching index, then read the next 20 rows. It does not need to skip 500,000 rows to reach a deep page.

Keyset pagination works best when:

- There is a clear, deterministic sort order.
- There is a unique continuation key or unique composite key.
- An index supports both filter and sort order.
- Users navigate forward/backward rather than jumping arbitrarily to page 500.

### 10.3. Keyset Does Not Create an Immutable Snapshot

If a new row is inserted **ahead of** the continuation marker, subsequent pages do not shift positions like `OFFSET`; that new row simply does not appear as you continue browsing toward older records.

However, if sort key values of already-read rows are updated, or new rows are inserted behind the marker, results can still change. If the business requires a strictly frozen result set, use snapshots, versioning, or materialize the ID list at the start.

### 10.4. The Sort Key Needs a Tie-Breaker

If you only write:

```sql
WHERE created_at < :last_created_at
ORDER BY created_at DESC
```

then rows sharing the exact same timestamp as the last row on the page will be skipped, because `<` excludes remaining rows with equal timestamps.

Use a composite key:

```sql
WHERE created_at < :last_created_at
   OR (created_at = :last_created_at AND ticket_id < :last_ticket_id)
ORDER BY created_at DESC, ticket_id DESC
```

The final key should be unique so every row has an unambiguous continuation position.

## 11. Keyset with Multiple Columns and Mixed Sort Directions

Keyset pagination must faithfully mirror the exact ordering produced by `ORDER BY`. With a `DESC` column and a `DESC` tie-breaker, use `<` as shown earlier. When sort directions are mixed, the comparison operators must adapt per column.

### 11.1. One ASC Column, One DESC Column

Suppose:

```sql
ORDER BY priority ASC, created_at DESC, ticket_id DESC
```

The next page after marker `(last_priority, last_created_at, last_ticket_id)` must select:

- Priority greater than the marker, since priority sorts `ASC`.
- Or priority equal to the marker and `created_at` smaller, since `created_at` sorts `DESC`.
- Or both equal to the marker and `ticket_id` smaller.

```sql
SELECT ticket_id, priority, created_at
FROM tickets
WHERE priority > :last_priority
   OR (
        priority = :last_priority
        AND created_at < :last_created_at
   )
   OR (
        priority = :last_priority
        AND created_at = :last_created_at
        AND ticket_id < :last_ticket_id
   )
ORDER BY priority ASC, created_at DESC, ticket_id DESC
FETCH FIRST 20 ROWS ONLY;
```

You cannot use a simple tuple `<` for mixed sort directions without transforming the keys appropriately.

### 11.2. NULLs in Sort Keys

`NULL` adds complexity because `NULL = value` and `NULL < value` do not evaluate to `TRUE`/`FALSE`; they yield `UNKNOWN`. DBMSs also differ in default `NULLS FIRST`/`NULLS LAST` behavior.

PostgreSQL allows specifying explicitly:

```sql
ORDER BY due_at ASC NULLS LAST, ticket_id ASC
```

If `due_at` is part of the cursor, encode its NULL state explicitly and structure the seek predicate to handle the two groups separately. For example, with `NULLS LAST`:

```sql
-- Next page when last_due_at is NOT NULL:
WHERE due_at > :last_due_at
   OR (due_at = :last_due_at AND ticket_id > :last_id)
   OR due_at IS NULL
```

When the marker is already inside the `NULL` group:

```sql
-- Next page when last_due_at IS NULL:
WHERE due_at IS NULL
  AND ticket_id > :last_id
```

This pattern matches `due_at ASC NULLS LAST, ticket_id ASC`. DBMSs differ in default NULL ordering; for cross-database work, define NULL ordering explicitly and test each dialect.

### 11.3. Avoid Mutable Cursor Keys

If you sort by a frequently updated column such as `priority` or `status`, a row can jump from behind the cursor to ahead of it (or vice versa) between requests, causing skips or duplicates while paging.

For stable event-stream traversal, prefer immutable keys such as an unchanging `created_at` plus a unique ID, or use an explicit snapshot/version.

## 12. Next Page and Previous Page with Keyset

Keyset is most natural for "Next" navigation. You can implement "Previous" by reversing the sort direction, fetching N rows near the cursor, and reversing the list before returning it.

Suppose the primary order is:

```sql
ORDER BY created_at DESC, ticket_id DESC
```

### 12.1. Next Page

Use `<` as in Section 10 to fetch rows older than the end-of-page marker.

### 12.2. Previous Page

Suppose the first row of the current page is `(first_created_at, first_ticket_id)`. To fetch rows newer than this marker, query in reverse:

```sql
SELECT ticket_id, title, created_at
FROM tickets
WHERE (created_at, ticket_id) > (
    :first_created_at,
    :first_ticket_id
)
ORDER BY created_at ASC, ticket_id ASC
FETCH FIRST 20 ROWS ONLY;
```

This query returns the 20 rows closest to the marker in reverse direction. The application must reverse the list before displaying it in the original `DESC` order.

If the DBMS does not support tuple comparisons, write the equivalent `OR` condition as in Section 10.1.

### 12.3. Keyset Does Not Easily Jump Arbitrarily to Page 500

`OFFSET` can jump straight to an arbitrary position if you accept the cost. Keyset requires knowing the previous page's cursor. Jumping to an arbitrary page requires precomputed cursor checkpoints or a different pagination strategy.

This is not a flaw in keyset: it is designed for stable, efficient sequential traversal, not random Nth-position access.

## 13. Cursor Tokens in Pagination APIs

A keyset API usually avoids asking clients to pass individual sort columns manually. The server can return an encoded `nextCursor` built from the last row of the page.

Example response:

```json
{
  "items": [
    {
      "ticketId": 501,
      "title": "Not receiving email",
      "createdAt": "2026-10-01T09:30:00+07:00"
    }
  ],
  "nextCursor": "eyJjcmVhdGVkQXQiOiIyMDI2LTEwLTAxVDA5OjMwOjAwKzA3OjAwIiwidGlja2V0SWQiOjUwMX0",
  "hasMore": true
}
```

A cursor can contain:

- Values of the last row's sort columns.
- The filter or a filter fingerprint.
- Cursor/API version.
- Snapshot timestamp or watermark if required by design.
- Expiration metadata.

### 13.1. Base64 Is Not Security

Base64 only encodes representation; it provides neither confidentiality nor tamper protection. If a client can alter `ticket_id` inside a cursor to read arbitrary data, the server must validate the cursor.

Use an HMAC/signature to detect cursor tampering, or authenticated encryption if the cursor carries sensitive fields. Even with a signed cursor, the server must still enforce user/tenant access controls on every request.

### 13.2. Bind Cursors to Filters and Sort Order

A cursor generated for `status=open` must not be reused with `status=done` if the seek condition assumes a different dataset. Likewise, a cursor for `created_at DESC` is invalid for `priority ASC`.

The server can embed a filter/sort fingerprint inside the cursor or structure cursors per query type. If the fingerprint mismatches, return an invalid/expired cursor error and require starting fresh.

### 13.3. Never Rely on the Cursor Alone for Authorization

A cursor never replaces authorization. A client may switch tenants/filters or replay another user's cursor. The server must always derive tenant/user identity from authenticated credentials and apply access predicates independently.

## 14. Indexes Supporting LIMIT, OFFSET, and Keyset

Limiting rows does not make a query fast by itself. A suitable index allows the database to locate rows in the required order and stop early once enough rows are found.

Suppose the query is:

```sql
SELECT ticket_id, title, created_at
FROM tickets
WHERE status = 'open'
ORDER BY created_at DESC, ticket_id DESC
LIMIT 20;
```

A PostgreSQL index could be:

```sql
CREATE INDEX idx_tickets_status_created_id
ON tickets (status, created_at DESC, ticket_id DESC);
```

The index leads with the equality filter `status`, followed by the sort columns. The DBMS can locate `open` rows in the exact order needed and stop early after 20 rows.

### 14.1. Index Column Order Matters

When filtering on `status` and sorting by `created_at`, `(status, created_at)` is often better than `(created_at, status)` for certain workloads. Yet there is no single rule: selectivity/cardinality, filter predicates, sort order, data distribution, and other queries all matter.

### 14.2. Indexes Can Support Both ASC and DESC

B-trees can be scanned forward or backward in many DBMSs. An index `(created_at ASC, ticket_id ASC)` can serve a `DESC` sort via backward scan when both columns flip direction together. For mixed sort directions, index column directions and DBMS scan capabilities must be checked carefully.

### 14.3. Keyset Needs an Index Matching the Seek Predicate

The query:

```sql
WHERE created_at < :last_created_at
   OR (
        created_at = :last_created_at
        AND ticket_id < :last_ticket_id
   )
ORDER BY created_at DESC, ticket_id DESC
FETCH FIRST 20 ROWS ONLY
```

is normally supported by an index on `(created_at, ticket_id)` in matching order. If there is also an equality filter like `status='open'`, consider `(status, created_at, ticket_id)`.

### 14.4. Partial Indexes

PostgreSQL can use a partial index when queries frequently filter on a specific subset:

```sql
CREATE INDEX idx_open_tickets_created
ON tickets (created_at DESC, ticket_id DESC)
WHERE status = 'open';
```

The index stores only rows with `status = 'open'`, making it smaller than a full-table index. Query predicates must match the index predicate for the planner to use it.

### 14.5. SELECT Only Needed Columns

Avoid `SELECT *` when a page only displays a few fields. Wide rows increase I/O, memory, and network payload. If you only need title and date, select only those columns; index-only scans can also help in some cases, depending on visibility maps, the DBMS, and index coverage.

### 14.6. Inspect Execution Plans

PostgreSQL:

```sql
EXPLAIN (ANALYZE, BUFFERS)
SELECT ticket_id, title, created_at
FROM tickets
WHERE status = 'open'
ORDER BY created_at DESC, ticket_id DESC
LIMIT 20;
```

SQL Server has Actual Execution Plan; MySQL has `EXPLAIN`/`EXPLAIN ANALYZE` depending on version; Oracle has execution plans and runtime statistics. Watch for large sorts, heavy scans, high rows removed, or expensive deep offsets.

`EXPLAIN ANALYZE` actually executes the query. Use it carefully with expensive queries or DML in production environments.

## 15. COUNT and Page Data: Two Queries Can See Different States

A numbered-page UI often runs two queries:

```sql
SELECT COUNT(*)
FROM tickets
WHERE status = 'open';
```

and:

```sql
SELECT ticket_id, title
FROM tickets
WHERE status = 'open'
ORDER BY created_at DESC, ticket_id DESC
LIMIT 20 OFFSET 40;
```

If inserts or deletes occur between the two statements or requests, total count and page data may reflect different states.

### 15.1. Is Exact COUNT Necessary?

For an admin table with a "Last page" button, an exact page count may matter. For feeds or infinite scroll, knowing `hasMore` is often enough.

One technique is fetching `pageSize + 1` rows:

```sql
SELECT ticket_id, title, created_at
FROM tickets
WHERE status = 'open'
ORDER BY created_at DESC, ticket_id DESC
LIMIT 21;
```

If 21 rows come back, return the first 20 and set `hasMore=true`; if 20 or fewer come back, there is no next page in that query's snapshot.

This avoids running a full-set `COUNT` on every request, though it does not provide exact `totalRows`/`totalPages`.

### 15.2. COUNT(*) OVER()

Some DBMSs support window counts:

```sql
SELECT
    ticket_id,
    title,
    COUNT(*) OVER () AS total_rows
FROM tickets
WHERE status = 'open'
ORDER BY created_at DESC, ticket_id DESC
OFFSET 40 ROWS
FETCH NEXT 20 ROWS ONLY;
```

Each returned row carries the total filtered count. However, the query still has to compute the total over the filtered set, and if the page is empty, no rows return to carry `total_rows`. Never assume this is cheaper than a separate `COUNT`.

### 15.3. Approximate Counts

For very large dashboards, approximate counts or cached/materialized summaries may be acceptable. Clearly label them as approximate or delayed; never label them "exact" unless guaranteed.

## 16. Filtering, DISTINCT, GROUP BY, and LIMIT

`LIMIT` applies to the result of a query block after its relevant logical operations; placing `LIMIT` inside a subquery can alter the result.

### 16.1. Filter First, Then Limit

```sql
SELECT ticket_id, title
FROM tickets
WHERE status = 'open'
ORDER BY created_at DESC, ticket_id DESC
LIMIT 20;
```

This returns the 20 newest `open` tickets.

### 16.2. Limit First, Then Filter Outside: Different Result

```sql
SELECT *
FROM (
    SELECT ticket_id, title, status, created_at
    FROM tickets
    ORDER BY created_at DESC, ticket_id DESC
    LIMIT 20
) AS newest
WHERE status = 'open';
```

This takes the 20 newest tickets overall first, then filters for `open`. It may return fewer than 20 rows and does not match the query in Section 16.1.

### 16.3. DISTINCT and LIMIT

```sql
SELECT DISTINCT customer_id
FROM orders
ORDER BY customer_id
LIMIT 10;
```

Returns at most 10 distinct customer IDs. Limiting rows in a subquery before applying `DISTINCT` can leave fewer distinct values and produce a different result.

### 16.4. GROUP BY and LIMIT

```sql
SELECT customer_id, SUM(total_amount) AS revenue
FROM orders
GROUP BY customer_id
ORDER BY revenue DESC, customer_id
FETCH FIRST 10 ROWS ONLY;
```

Here `LIMIT`/`FETCH` caps the **aggregated customer groups**, not 10 raw source orders.

### 16.5. UNION and Final Ordering

To fetch the top 10 rows from the union of two sets:

```sql
SELECT id, label
FROM (
    SELECT id, label FROM source_a
    UNION ALL
    SELECT id, label FROM source_b
) AS combined
ORDER BY id
FETCH FIRST 10 ROWS ONLY;
```

The final `ORDER BY` defines the ordering of the combined result. Placing `LIMIT` inside individual branches changes semantics unless pushing limits down is proven equivalent for your requirements.


## 17. One Application, Multiple SQL Dialects

If an application must run on PostgreSQL, MySQL, SQL Server, and Oracle, do not scatter string-concatenated SQL snippets everywhere hoping every dialect interprets them identically.

A data access layer should know the active dialect and construct SQL for the configured DBMS. Values like page size and offset are still bound via `PreparedStatement`; sort column names must come from an allowlist.

### 17.1. Practical Syntax Table

| DBMS | Top N Rows | Offset Pagination |
| --- | --- | --- |
| PostgreSQL | `LIMIT ?` or `FETCH FIRST ? ROWS ONLY` | `LIMIT ? OFFSET ?` or `OFFSET ? ROWS FETCH NEXT ? ROWS ONLY` |
| MySQL | `LIMIT ?` | `LIMIT ? OFFSET ?` |
| SQLite | `LIMIT ?` | `LIMIT ? OFFSET ?` |
| SQL Server 2012+ | `TOP (?)` or `OFFSET/FETCH` from 0 | `ORDER BY ... OFFSET ? ROWS FETCH NEXT ? ROWS ONLY` |
| Oracle 12c+ | `FETCH FIRST ? ROWS ONLY` | `OFFSET ? ROWS FETCH NEXT ? ROWS ONLY` |
| Legacy Oracle | Inline view + `ROWNUM`/`ROW_NUMBER()` | `ROW_NUMBER()` or two-level `ROWNUM` |
| DB2 | `FETCH FIRST ? ROWS ONLY` per version | `OFFSET/FETCH` syntax per version |

This is a guide table. Verify DBMS version and JDBC driver support for parameter markers in row-limiting clauses, numeric types, and value limits.

### 17.2. Never Bind Column Names with Question Marks

This is wrong:

```sql
SELECT ticket_id, title
FROM tickets
ORDER BY ?;
```

A question mark binds a **value**; it does not turn it into a column name or `ASC`/`DESC` keyword. The database may treat it as a constant expression rather than sorting by the client's chosen column.

Use an allowlist:

```java
String sortColumn;

switch (requestedSort) {
    case "created":
        sortColumn = "created_at";
        break;
    case "priority":
        sortColumn = "priority";
        break;
    default:
        sortColumn = "ticket_id";
}
```

Direction must likewise be restricted to valid options:

```java
String direction = requestedDescending ? "DESC" : "ASC";
```

Only fragments chosen by the application from an allowlist may be appended to SQL. Page size, offset, and filter values always use bind parameters.

### 17.3. Java Example Building Dialect-Specific SQL

Illustrative pattern:

```java
enum DatabaseDialect {
    POSTGRESQL,
    MYSQL,
    SQLITE,
    SQL_SERVER,
    ORACLE_12C
}

static String pageSql(DatabaseDialect dialect, String sortColumn) {
    // sortColumn must come from an allowlist, never arbitrary input.
    String order = " ORDER BY " + sortColumn + " DESC, ticket_id DESC";

    switch (dialect) {
        case POSTGRESQL:
        case MYSQL:
        case SQLITE:
            return "SELECT ticket_id, title, created_at " +
                   "FROM tickets" + order + " LIMIT ? OFFSET ?";

        case SQL_SERVER:
        case ORACLE_12C:
            return "SELECT ticket_id, title, created_at " +
                   "FROM tickets" + order +
                   " OFFSET ? ROWS FETCH NEXT ? ROWS ONLY";

        default:
            throw new IllegalArgumentException("Unsupported dialect");
    }
}
```

Binding differs by dialect:

```java
try (PreparedStatement ps = conn.prepareStatement(sql)) {
    if (dialect == DatabaseDialect.POSTGRESQL
            || dialect == DatabaseDialect.MYSQL
            || dialect == DatabaseDialect.SQLITE) {
        ps.setInt(1, pageSize);
        ps.setLong(2, offset);
    } else {
        ps.setLong(1, offset);
        ps.setInt(2, pageSize);
    }

    try (ResultSet rs = ps.executeQuery()) {
        while (rs.next()) {
            // Map one result row.
        }
    }
}
```

This is a minimal skeleton. A production abstraction also handles identifier quoting, schemas, collation, NULL ordering, data types, and version-specific syntax. Never allow an untrusted query parameter to select the dialect directly.

### 17.4. Legacy Oracle Requires a Dedicated Adapter

You cannot replace `LIMIT ? OFFSET ?` with a single keyword in legacy Oracle versions. You can generate a query using `ROW_NUMBER()` and bind two bounds:

```sql
SELECT ticket_id, title, created_at
FROM (
    SELECT
        ticket_id,
        title,
        created_at,
        ROW_NUMBER() OVER (
            ORDER BY created_at DESC, ticket_id DESC
        ) AS rn
    FROM tickets
)
WHERE rn > ?
  AND rn <= ?
ORDER BY rn;
```

Bind `offset` to the first parameter and `offset + pageSize` to the second. Check for integer overflow when adding in Java.

## 18. JDBC: Implementing Pagination Queries

### 18.1. OFFSET Pagination with PreparedStatement

PostgreSQL/MySQL/SQLite example:

```java
public List<Ticket> findPage(
        Connection conn,
        int page,
        int pageSize
) throws SQLException {

    if (page < 1) {
        throw new IllegalArgumentException("page must be >= 1");
    }
    if (pageSize < 1 || pageSize > 100) {
        throw new IllegalArgumentException("pageSize out of range");
    }

    long offset = Math.multiplyExact(
        (long) page - 1L,
        (long) pageSize
    );

    String sql =
        "SELECT ticket_id, title, created_at " +
        "FROM demo_batch_393.tickets " +
        "ORDER BY created_at DESC, ticket_id DESC " +
        "LIMIT ? OFFSET ?";

    List<Ticket> result = new ArrayList<>();

    try (PreparedStatement ps = conn.prepareStatement(sql)) {
        ps.setInt(1, pageSize);
        ps.setLong(2, offset);

        try (ResultSet rs = ps.executeQuery()) {
            while (rs.next()) {
                result.add(mapTicket(rs));
            }
        }
    }

    return result;
}
```

`Ticket` and `mapTicket` represent the application's model and mapper. The example focuses on binding page size and offset; you do not need to create those exact classes to follow the syntax.

### 18.2. Keyset Pagination with PreparedStatement

In PostgreSQL, querying with two markers:

```java
String sql =
    "SELECT ticket_id, title, created_at " +
    "FROM demo_batch_393.tickets " +
    "WHERE (created_at, ticket_id) < (?, ?) " +
    "ORDER BY created_at DESC, ticket_id DESC " +
    "LIMIT ?";

try (PreparedStatement ps = conn.prepareStatement(sql)) {
    ps.setObject(1, lastCreatedAt);
    ps.setLong(2, lastTicketId);
    ps.setInt(3, pageSize + 1);

    try (ResultSet rs = ps.executeQuery()) {
        // Read up to pageSize + 1 rows to determine hasMore.
    }
}
```

Use the Java/JDBC type matching your schema's timestamp column, such as `OffsetDateTime` or `Timestamp` depending on driver. `setObject()` supports modern Java time types in compliant JDBC drivers; otherwise use the corresponding `setTimestamp`/`setObject` overload.

### 18.3. Never Accept Arbitrary Sort Expressions From Clients

Clients should only send a symbolic code such as `created` or `priority`. The server maps that code to a controlled SQL fragment. Never accept a raw `ORDER BY` clause from a request and append it to SQL.

### 18.4. Page Size + 1 to Determine hasMore

If page size is 20, fetch 21 rows:

- 21 rows returned: return the first 20 rows, `hasMore=true`.
- 20 or fewer rows returned: return all of them, `hasMore=false`.
- 0 rows returned: the current page has no data.

Never display the 21st row in the current page; it only signals that a next page exists.

## 19. Data and API Decisions to Make Upfront

### 19.1. Null Ordering

PostgreSQL supports `NULLS FIRST`/`NULLS LAST`; other DBMSs have different defaults. If an API supports multiple DBMSs, define NULL ordering explicitly and translate to the corresponding syntax.

### 19.2. Collation and Text Ordering

String sorting varies by collation, locale, accent/case sensitivity, and ICU/database versions. Paginating by product name can shift if collation or data changes.

For stable cursors, prefer normalized sort keys or deterministic technical keys, and define collation explicitly.

### 19.3. Timezones and Timestamp Precision

Timestamp cursors must preserve the database's full precision. If the database stores microseconds while the API serializes only milliseconds, the cursor marker can skip or duplicate rows with closely spaced timestamps.

Use consistent temporal types, preserve timezone/offset explicitly, and avoid rounding cursors during serialization.

### 19.4. Filters Must Stay Consistent Across Pages

If page 1 filters `status='open'` and the next request omits the filter or reuses a cursor from another filter, the result set changes. Subsequent requests must apply identical business predicates and authorization rules.

### 19.5. Handling Deletes and Updates During Traversal

Keyset reduces shifting caused by inserts ahead of the cursor, yet does not guarantee an immutable snapshot. If a row is deleted before the client reaches its page, it simply no longer appears. If a sort column is updated, the row can move positions.

For audit reports requiring a fixed dataset, use snapshots, versions/watermarks, materialized result tables, or persist the ID list from the initial run.

### 19.6. Previous and Next Cursors Must Be Distinct

An API can return:

```json
{
  "items": [],
  "nextCursor": "...",
  "previousCursor": "...",
  "hasMore": true
}
```

`nextCursor` is normally built from the last row on the page; `previousCursor` is built from the first row on the page. The server decodes, verifies signatures, picks the right query direction, and reverses the rows when needed.

### 19.7. Protect Cursors and Filters From Abuse

- Sign cursors if clients could modify their contents.
- Set expiration if cursors should not remain valid indefinitely.
- Never embed secrets in plain Base64.
- Verify user/tenant permissions on every API call.
- Cap page size, timeouts, and request rates.
- Never allow clients to supply arbitrary SQL expressions, columns, or sort directions.

## 20. Choosing a Row-Limiting Strategy by Requirement

There is no single best method for every screen. Choose based on how users browse and how the data behaves.

| Requirement | Recommended Strategy | Reason |
| --- | --- | --- |
| Top 10 rows in a small report | `LIMIT`/`FETCH`/`TOP` with `ORDER BY` | Simple and clear |
| UI with page 1, 2, 3 buttons and jump to last page | OFFSET pagination | Direct access to arbitrary pages |
| Small table, rarely changing data | OFFSET pagination | Deep offset cost is negligible |
| Continuous feed, Load More button | Keyset pagination | Avoids skipping large numbers of rows |
| Browsing millions of events chronologically | Keyset + index | Seeks directly by timestamp/ID |
| Leaderboard retaining all tied scores | `WITH TIES` or `RANK` | Does not split tied groups |
| Top 3 products per category | `ROW_NUMBER`/`RANK` with `PARTITION BY` | Limits within each group |
| Report requiring a fixed snapshot | Snapshot/version/materialized result | Every page reflects the same dataset |
| Multi-DBMS system | Dialect-specific query adapter | Row-limiting syntax varies across engines |

### 20.1. Decision Questions

Before writing SQL, determine:

1. Do users need numbered pages or just "Load more"?
2. Do they need to jump directly to arbitrary pages?
3. Does the data change frequently?
4. Is an exact total count required?
5. Is the sort key unique and immutable?
6. Are there NULLs or multiple sort columns with mixed directions?
7. Does an index support both filters and ordering?
8. Which DBMSs and versions does the app run on?
9. Could clients tamper with cursors or mismatch filters?
10. Is an immutable snapshot required across multiple requests?

### 20.2. Practical Examples

- Small admin dashboard needing pages 1–20 and a "Last page" button: OFFSET is usually easy and sufficient.
- Live activity feed with continuous scrolling: keyset is usually the right fit.
- High-score leaderboard keeping all ties: use `WITH TIES`/`RANK`, accepting that row count may exceed the limit.
- Legal/audit report needing a frozen dataset: use explicit snapshots or materialize results; cursors alone do not guarantee immutability.
- Cross-database application: isolate row-limiting syntax per dialect while keeping filters, authorization, and data models unified.

## 21. Practice Exercises with Answers

Exercises use the SQL syntax and examples from this lesson. When a question names a specific DBMS, apply that DBMS's dialect.

### Exercise 1 — Missing ORDER BY

Does `SELECT * FROM tickets LIMIT 10` guarantee returning the 10 newest tickets?

**Answer:** No. `LIMIT` only caps the row count; you need an `ORDER BY` defining the order, e.g., `created_at DESC, ticket_id DESC`.

### Exercise 2 — Where Does OFFSET Start?

How many rows does `LIMIT 20 OFFSET 0` skip?

**Answer:** Zero rows; `OFFSET` is 0-based.

### Exercise 3 — Page Four

Page size is 25, pages are 1-indexed. What is `OFFSET` for page 4?

**Answer:** (4 - 1) × 25 = 75.

### Exercise 4 — MySQL Two-Argument LIMIT

What does `LIMIT 40, 20` mean?

**Answer:** Skip 40 rows and return at most 20 rows; equivalent to `LIMIT 20 OFFSET 40`.

### Exercise 5 — FETCH FIRST

Write a query returning 5 tickets in ascending ID order using `FETCH`.

**Answer:**

```sql
SELECT ticket_id, title
FROM tickets
ORDER BY ticket_id
FETCH FIRST 5 ROWS ONLY;
```

### Exercise 6 — SQL Server TOP

Write a query returning the 10 newest orders.

**Answer:**

```sql
SELECT TOP (10) order_id, created_at
FROM dbo.orders
ORDER BY created_at DESC, order_id DESC;
```

### Exercise 7 — TOP Without ORDER BY

Does `SELECT TOP (10) * FROM dbo.orders` guarantee the 10 most recent orders?

**Answer:** No. It requires `ORDER BY` with deterministic sort keys.

### Exercise 8 — Oracle ROWNUM

Why is `WHERE ROWNUM <= 10 ORDER BY created_at DESC` in the same query block unreliable for getting the 10 newest rows?

**Answer:** `ROWNUM` is assigned as rows are selected in that query block, so 10 rows may be picked before sorting. Put `ORDER BY` in an inline view and limit in the outer query.

### Exercise 9 — ROW_NUMBER

To fetch rows 21 through 30 ordered by newest `created_at` in legacy Oracle, what should you use?

**Answer:** Compute `ROW_NUMBER() OVER (ORDER BY created_at DESC, ticket_id DESC)` in a subquery, then filter `rn BETWEEN 21 AND 30`.

### Exercise 10 — Top-N-Per-Group

To get the top 3 highest-revenue products in each category, can you use a table-wide `LIMIT 3`?

**Answer:** No. Use `ROW_NUMBER() OVER (PARTITION BY category_id ORDER BY revenue DESC, product_id)` and filter `rn <= 3`.

### Exercise 11 — ROW_NUMBER and RANK

Scores are 100, 90, 90, 80. What does `RANK` produce?

**Answer:** 1, 2, 2, 4. `DENSE_RANK` produces 1, 2, 2, 3; `ROW_NUMBER` assigns unique numbers per row.

### Exercise 12 — WITH TIES

Can `FETCH FIRST 5 ROWS WITH TIES` return 7 rows?

**Answer:** Yes, if rows 6 and 7 tie with row 5 across all expressions in `ORDER BY`.

### Exercise 13 — Tie-Breaker

Why should paginating by `created_at` also include `ticket_id`?

**Answer:** Multiple rows can share the same timestamp. A unique key establishes a deterministic total order and prevents duplicates or skipped rows across pages.

### Exercise 14 — Deep OFFSET

Why can `OFFSET 500000` be much slower than `OFFSET 0`?

**Answer:** The database must typically locate and skip many rows/index entries before returning the page; cost grows with the offset.

### Exercise 15 — Inserts Between Pages

Page 1 fetches 20 rows, then a new row is inserted at the top. What problem can `OFFSET 20` cause?

**Answer:** The last row from old page 1 shifts down to position 21 and appears again on page 2. Positional `OFFSET` is sensitive to dataset mutations.

### Exercise 16 — Keyset Cursor

Sort is `created_at DESC, ticket_id DESC`. The last row on the page has `(T, 100)`. What is the predicate for the next page?

**Answer:**

```sql
WHERE (created_at, ticket_id) < (:T, 100)
ORDER BY created_at DESC, ticket_id DESC
```

In DBMSs without tuple comparison support, write the equivalent `OR` condition.

### Exercise 17 — Mixed Sort Directions

`ORDER BY priority ASC, created_at DESC`. For equal priority, should the next row have `created_at` greater or smaller than the marker?

**Answer:** Smaller than the marker because `created_at` sorts `DESC`; higher `priority` rows also follow because `priority` sorts `ASC`.

### Exercise 18 — NULLs in Keyset

Why can't you just write `due_at = :last_due_at` if `due_at` is nullable?

**Answer:** Comparing with `NULL` yields `UNKNOWN`. You must handle `IS NULL` branches separately and define `NULLS FIRST`/`LAST` explicitly.

### Exercise 19 — Base64 Cursors

Does Base64 prevent clients from modifying `ticket_id` inside a cursor?

**Answer:** No. Base64 is not a signature or security control; use HMAC/signatures or authenticated encryption when appropriate and still enforce authorization server-side.

### Exercise 20 — Index for Pagination

A query filters `status='open'` and sorts `created_at DESC, ticket_id DESC`. What index can help?

**Answer:** One PostgreSQL option is `(status, created_at DESC, ticket_id DESC)`; verify with the execution plan and real workload.

### Exercise 21 — COUNT vs. pageSize + 1

An infinite-scroll feed only needs to know whether more data exists. Must you run `COUNT(*)` on every request?

**Answer:** No. Fetch `pageSize + 1` rows; if an extra row comes back, `hasMore=true`. This does not return an exact `totalPages`.

### Exercise 22 — COUNT(*) OVER()

When the last page is empty, which row carries `total_rows` in a `COUNT(*) OVER()` query?

**Answer:** No row exists to carry `total_rows`. You may need a separate `COUNT` or another metadata strategy.

### Exercise 23 — Filter First or LIMIT First?

To get the 20 newest `open` tickets, which is right: filter `status` before `LIMIT`, or take the 20 newest overall and filter outside?

**Answer:** Filter `status` first, then `ORDER BY`/`LIMIT`. Limiting first and filtering outside can return fewer than 20 rows and produces a different set.

### Exercise 24 — GROUP BY

Does `GROUP BY customer_id ORDER BY SUM(total) DESC FETCH FIRST 10` limit 10 source rows or 10 groups?

**Answer:** 10 customer groups after aggregation.

### Exercise 25 — JDBC Parameters

Can `ORDER BY ?` bind a sort column name from a request?

**Answer:** No. Parameter markers bind values, not column names. Use an allowlist for sort fragments and bind data values.

### Exercise 26 — Invalid Page Size

A client sends `pageSize = 1,000,000`. What should the server do?

**Answer:** Validate and cap `pageSize` according to server policy; never let clients trigger queries returning unbounded rows.

### Exercise 27 — Timestamp Cursors

The database stores microsecond timestamps, while the API rounds cursors to milliseconds. What is the risk?

**Answer:** Rows with closely spaced timestamps can be skipped or duplicated because the cursor marker loses precision. Preserve full precision and timezone.

### Exercise 28 — Cursors and Authorization

A client submits a cursor belonging to another tenant. Is verifying the cursor signature alone enough?

**Answer:** No. The server must still authenticate the current user/tenant and apply access filters independently on every request.

### Exercise 29 — Snapshots Across Pages

Does keyset guarantee every page reflects an immutable snapshot while data is being updated?

**Answer:** No. Keyset avoids shifting from inserts ahead of the cursor, but does not freeze the result set. Use snapshots, versioning, or materialized results if immutability is required.

### Exercise 30 — Choosing a Strategy

A feed has millions of events, sorted by creation time and unique ID, and users only load more sequentially. What should you choose?

**Answer:** Keyset pagination with a matching index on the sort keys, a cursor preserving full timestamp/ID precision, and `pageSize + 1` for `hasMore`.

### Exercise 31 — Choosing OFFSET

An admin screen has 500 rows and users frequently jump straight to page 3. What should you choose?

**Answer:** `OFFSET` pagination is usually simple and fast enough at this scale, paired with deterministic `ORDER BY`.

### Exercise 32 — Keeping Ties

A leaderboard must include everyone tied in score with the 10th-place person. What should you choose?

**Answer:** `FETCH ... WITH TIES` or `RANK`, without adding a unique key to the tie-defining expression if tied scores must be kept together.

### Exercise 33 — Old vs. New Oracle

Can an Oracle 11g application use `FETCH FIRST` like Oracle 19c?

**Answer:** No. Oracle 11g typically uses `ROWNUM`/`ROW_NUMBER`; the `FETCH`/`OFFSET` row-limiting clause arrived in Oracle 12c.

### Exercise 34 — Cross-Database SQL

Does a `LIMIT` query run verbatim on PostgreSQL, MySQL, and SQL Server?

**Answer:** No. SQL Server uses `TOP` or `OFFSET/FETCH`; you need a dialect adapter.

### Exercise 35 — Mutating Data

An application needs a legal report with a fixed list even as live data changes. Is keyset alone enough?

**Answer:** No. You need a snapshot/version or materialized result set, because keyset does not guarantee an immutable snapshot across multiple requests.

## 22. Pagination Design Checklist

1. Is there an `ORDER BY` on the outermost query?
2. Is the ordering uniquely deterministic via a tie-breaker?
3. Do `LIMIT`/`FETCH`/`TOP` match the target DBMS dialect and version?
4. Is `OFFSET` calculated correctly from 1-based page numbers?
5. Are page sizes validated and capped on the server?
6. Are sort columns and directions chosen from an allowlist?
7. Do keyset seek conditions match each `ASC`/`DESC` direction?
8. Is `NULLS FIRST`/`LAST` explicitly defined?
9. Do timestamp cursors preserve full precision and timezone?
10. Are filters and authorization applied consistently across requests?
11. Are cursors bound to filters/sort order and signed when needed?
12. Are user/tenant permissions checked on every API call?
13. Does an index support both filters and sort order?
14. Have deep `OFFSET` pages been measured?
15. Do you actually need an exact total count or just `hasMore`?
16. Do `COUNT` and page data require the same snapshot?
17. Are out-of-range pages and empty results handled cleanly?
18. Is `WITH TIES` used appropriately when ties must be preserved?
19. Are table-wide Top-N and Top-N-per-group properly distinguished?
20. Have you tested inserts, updates, and deletes occurring between page loads?
21. Have collation and NULL behavior been tested on each DBMS?
22. Have execution plans been inspected with representative data?
23. Has parameter binding been tested with the real JDBC driver?
24. Have you avoided `SELECT *` and bounded payload sizes?
25. If an immutable snapshot is required, is there a snapshot/version/materialized result mechanism?

## 23. Summary

`LIMIT`, `FETCH FIRST`, `TOP`, `ROWNUM`, and `ROW_NUMBER()` can all limit row counts, yet they belong to different dialects and semantics. PostgreSQL/MySQL/SQLite commonly use `LIMIT`; SQL Server provides `TOP` and `OFFSET/FETCH`; Oracle 12c+ supports the row-limiting clause while older Oracle relies on `ROWNUM` or `ROW_NUMBER`.

**`ORDER BY` is essential for meaningful results.** When paginating, the ordering must be unique enough so rows are never duplicated or skipped due to ties. `OFFSET` is simple to implement and supports jumping to arbitrary pages, but deep offsets can get expensive and are sensitive to inserts/deletes between requests. Keyset uses the previous page's boundary keys as a marker, performing much better for sequential traversal of large datasets, though it requires proper cursors, matching indexes, and does not provide an immutable snapshot on its own.

A cross-database application should separate syntax by dialect, bind page size/offset/cursor values via `PreparedStatement`, allowlist sort columns, cap page sizes, and enforce authorization server-side. Choose a pagination approach based on user browsing patterns, data mutation rates, count/snapshot requirements, and real execution plans.
