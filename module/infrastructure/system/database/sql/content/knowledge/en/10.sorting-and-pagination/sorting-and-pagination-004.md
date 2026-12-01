# NULL Placement and NULLS FIRST or NULLS LAST Across SQL Dialects

When sorting with `ORDER BY`, learners are usually familiar with two directions: `ASC` (ascending) and `DESC` (descending). However, a column may contain **`NULL`**, representing an unknown or unprovided value. At that point, the question “Does `NULL` appear before or after known values?” has no single universal answer across all database management systems.

For example, a task-management UI might need to display tasks with the **soonest due date at the top**, and tasks **without a due date at the bottom**. `ORDER BY due_on ASC` looks sufficient at first glance, yet PostgreSQL and MySQL can place `NULL` in opposite positions. When the UI paginates, inconsistent ordering can even cause rows to show up on unexpected pages.

This lesson explains how SQL handles `NULL` during sorting, the `NULLS FIRST`/`NULLS LAST` syntax, dialect differences, and how to write portable queries across DBMSs. At the end, it covers pagination examples and index choices to keep results consistent.

> The primary examples use PostgreSQL. The comparison table covers PostgreSQL, Oracle Database, MySQL/MariaDB, SQL Server, and SQLite. **Always verify syntax and behavior against the exact DBMS version you are running**; never assume the same `ORDER BY` clause produces the same `NULL` placement across all engines.

## 1. `NULL` Is Neither the Smallest Nor the Largest Value

`NULL` does not stand for `0`, an empty string `''`, or a sentinel value such as `-1`. It indicates the **absence of a known value** for that column's meaning. Thus, its position in numeric or date order cannot be deduced from ordinary comparison operators.

Example:

```sql
-- PostgreSQL: comparing against NULL yields UNKNOWN,
-- typically displayed as boolean NULL.
SELECT
    10 < NULL::INTEGER AS less_than_null,
    10 > NULL::INTEGER AS greater_than_null,
    10 = NULL::INTEGER AS equal_to_null;
```

None of the three expressions evaluates to `TRUE` or `FALSE`; they produce the logical result **`UNKNOWN`**. To detect missing values, use `IS NULL`:

```sql
SELECT 10 IS NULL AS ten_is_null;
-- FALSE
```

Then how can `ORDER BY` still order rows containing `NULL`? Because **sorting uses its own placement rules for missing values**, rather than relying directly on `<`, `>`, or `=` comparisons with `NULL`. The DBMS applies a default or lets the query author specify it explicitly.

Keep three concepts separate:

- **Sort direction**: whether non-`NULL` values ascend or descend per `ASC`/`DESC`.
- **`NULL` placement**: whether rows with `NULL` appear before or after non-`NULL` values.
- **Order among tied rows**: when multiple rows share the same value—including multiple `NULL`s—a secondary sort key is needed if a deterministic order is required.

## 2. Sample Data Table

Suppose a task-tracking system has a `priority` level and a `due_on` date. A smaller priority number means higher importance; `NULL` means no priority has been assigned yet. `due_on IS NULL` means no due date has been set.

Create a temporary table and insert sample rows in PostgreSQL:

```sql
CREATE TEMP TABLE demo_tickets (
    ticket_id INTEGER PRIMARY KEY,
    title VARCHAR(80) NOT NULL,
    priority INTEGER,
    due_on DATE
);

INSERT INTO demo_tickets (ticket_id, title, priority, due_on)
VALUES
    (101, 'Fix login',       2, DATE '2026-11-17'),
    (102, 'Review copy',    NULL, NULL),
    (103, 'Patch outage',    1, DATE '2026-11-16'),
    (104, 'Update docs',     2, NULL),
    (105, 'Research idea', NULL, DATE '2026-11-19'),
    (106, 'Clean logs',      3, DATE '2026-11-14'),
    (107, 'Handle alert',    1, NULL),
    (108, 'Refine UI',       3, DATE '2026-11-15');
```

Original data:

| ticket_id | title | priority | due_on |
|---:|---|---:|---|
| 101 | Fix login | 2 | 2026-11-17 |
| 102 | Review copy | `NULL` | `NULL` |
| 103 | Patch outage | 1 | 2026-11-16 |
| 104 | Update docs | 2 | `NULL` |
| 105 | Research idea | `NULL` | 2026-11-19 |
| 106 | Clean logs | 3 | 2026-11-14 |
| 107 | Handle alert | 1 | `NULL` |
| 108 | Refine UI | 3 | 2026-11-15 |

There are 8 rows, where `priority` has **two `NULL` values** (IDs 102, 105) and `due_on` has **three `NULL` values** (IDs 102, 104, 107).

The examples append `ticket_id ASC` as the final criterion. This unique key ensures deterministic ordering when two tasks share the same priority or `NULL` status. Without a tie-breaker, the DBMS **does not guarantee** which ID appears first within a group sharing the same sort value.

## 3. `ASC` and `DESC` Alone Do Not Fully Define Sort Order

`ASC` orders *non-`NULL`* values ascending, such as priority `1, 2, 3`. `DESC` orders them descending, such as `3, 2, 1`.

Consider these two statements:

```sql
SELECT ticket_id, priority
FROM demo_tickets
ORDER BY priority ASC, ticket_id ASC;

SELECT ticket_id, priority
FROM demo_tickets
ORDER BY priority DESC, ticket_id ASC;
```

The relative order of known value groups is clear. However, the two rows ID 102 and 105 with `priority IS NULL` may appear at the beginning or at the end **depending on the DBMS**.

The same holds true for `DATE`, `TIMESTAMP`, text types, and any other nullable type. `NULL` placement is not determined by treating it as the earliest date or an empty string.

### 3.1. Common Defaults Across SQL Dialects

| DBMS | `ORDER BY col ASC` | `ORDER BY col DESC` | Supports `NULLS FIRST / NULLS LAST` syntax? |
|---|---|---|---|
| **PostgreSQL** | `NULL` **last** | `NULL` **first** | Yes |
| **Oracle Database** | `NULL` **last** | `NULL` **first** | Yes |
| **MySQL** | `NULL` **first** | `NULL` **last** | Not directly supported in mainstream MySQL versions |
| **MariaDB** | `NULL` **first** | `NULL` **last** | Typically uses alternative expressions instead of PostgreSQL syntax |
| **SQL Server** | `NULL` **first** | `NULL` **last** | Typically simulated with `CASE` |
| **SQLite** | `NULL` **first** | `NULL` **last** | Yes, since SQLite **3.30.0** |

With `ASC`, PostgreSQL/Oracle generally treat `NULL` as sorting after regular values, whereas MySQL/SQL Server/SQLite put it before. With `DESC`, the defaults generally reverse.

**Important:** This is **DBMS-specific behavior**, not a rule that `NULL` compares greater or less than numbers or dates. Always verify your exact version/edition and consult DBMS documentation during deployment, especially with new features or releases.

### 3.2. Same Data, Different Default Orders

For the query:

```sql
SELECT ticket_id, priority
FROM demo_tickets
ORDER BY priority ASC, ticket_id ASC;
```

- **PostgreSQL/Oracle**: `103, 107, 101, 104, 106, 108, 102, 105`. The `NULL` group comes last.
- **MySQL/MariaDB/SQL Server/SQLite**: `102, 105, 103, 107, 101, 104, 106, 108`. The `NULL` group comes first.

With `priority DESC, ticket_id ASC`:

- **PostgreSQL/Oracle**: `102, 105, 106, 108, 101, 104, 103, 107`.
- **MySQL/MariaDB/SQL Server/SQLite**: `106, 108, 101, 104, 103, 107, 102, 105`.

The next section rewrites these queries with **explicit `NULL` placement** to unify results.

## 4. `NULLS FIRST` and `NULLS LAST` Syntax

On supporting DBMSs, place `NULLS FIRST` or `NULLS LAST` **immediately after the sort direction of the corresponding expression**:

```sql
ORDER BY expression ASC  NULLS FIRST
ORDER BY expression ASC  NULLS LAST
ORDER BY expression DESC NULLS FIRST
ORDER BY expression DESC NULLS LAST
```

- `NULLS FIRST`: `NULL` values appear **before** all non-`NULL` values of that expression.
- `NULLS LAST`: `NULL` values appear **after** all non-`NULL` values of that expression.
- `ASC`/`DESC`: determines the order **within the group of known values**.
- An `ORDER BY` list with multiple expressions can set `NULL` rules **per expression**, where the dialect supports it.

### 4.1. Ascending, `NULL` Last

Goal: priority `1`, then `2`, then `3`; tasks without an assigned priority at the end.

```sql
-- PostgreSQL, Oracle, or SQLite >= 3.30.0
SELECT ticket_id, title, priority
FROM demo_tickets
ORDER BY priority ASC NULLS LAST, ticket_id ASC;
```

Result by `ticket_id`:

```text
103, 107, 101, 104, 106, 108, 102, 105
```

| Order | ticket_id | priority |
|---:|---:|---:|
| 1 | 103 | 1 |
| 2 | 107 | 1 |
| 3 | 101 | 2 |
| 4 | 104 | 2 |
| 5 | 106 | 3 |
| 6 | 108 | 3 |
| 7 | 102 | `NULL` |
| 8 | 105 | `NULL` |

`ticket_id ASC` only orders within groups sharing the same `priority`. The two `priority = 1` rows appear as 103 then 107; the two `NULL` rows appear as 102 then 105.

### 4.2. Ascending, `NULL` First

Goal: bring **unassigned-priority** tasks to the top so staff can fill them in, then show `1, 2, 3`.

```sql
SELECT ticket_id, title, priority
FROM demo_tickets
ORDER BY priority ASC NULLS FIRST, ticket_id ASC;
```

Order: **102, 105, 103, 107, 101, 104, 106, 108**.

`NULLS FIRST` is especially useful in **data-quality review screens**, where records missing a value need attention first. Putting `NULL` first is a business requirement here, not a sorting bug.

### 4.3. Descending, `NULL` Last

Goal: display `3, 2, 1`, followed by the unassigned group:

```sql
SELECT ticket_id, title, priority
FROM demo_tickets
ORDER BY priority DESC NULLS LAST, ticket_id ASC;
```

Order: **106, 108, 101, 104, 103, 107, 102, 105**.

Even though `DESC` orders regular values from largest to smallest, `NULLS LAST` still keeps the `NULL` group at the end. **Numeric direction and `NULL` placement are two independent decisions**.

### 4.4. Descending, `NULL` First

```sql
SELECT ticket_id, title, priority
FROM demo_tickets
ORDER BY priority DESC NULLS FIRST, ticket_id ASC;
```

Order: **102, 105, 106, 108, 101, 104, 103, 107**.

Summary table of all four combinations on the sample dataset:

| Sort specification | Groups in order | IDs in order |
|---|---|---|
| `ASC NULLS FIRST` | `NULL`, 1, 2, 3 | 102, 105, 103, 107, 101, 104, 106, 108 |
| `ASC NULLS LAST` | 1, 2, 3, `NULL` | 103, 107, 101, 104, 106, 108, 102, 105 |
| `DESC NULLS FIRST` | `NULL`, 3, 2, 1 | 102, 105, 106, 108, 101, 104, 103, 107 |
| `DESC NULLS LAST` | 3, 2, 1, `NULL` | 106, 108, 101, 104, 103, 107, 102, 105 |

If `ASC` and `DESC` are omitted, `ASC` is typically the default; however, when controlling `NULL` explicitly, writing both the direction and the `NULL` rule makes the query immediately clear to readers.

## 5. Multiple Columns in `ORDER BY`: Specifying `NULL` per Key

A real-world query often sorts by multiple factors, for example:

1. Soonest due date first.
2. Tasks **without a due date** at the end.
3. If due dates tie, smaller priority number first.
4. If both due date and priority tie, ascending ID.

In PostgreSQL, this can be written as:

```sql
SELECT ticket_id, title, due_on, priority
FROM demo_tickets
ORDER BY
    due_on ASC NULLS LAST,
    priority ASC NULLS LAST,
    ticket_id ASC;
```

ID order on the sample dataset: **106, 108, 103, 101, 105, 107, 104, 102**.

Explanation:

- Non-`NULL` dates appear from Nov 14 to Nov 19: 106, 108, 103, 101, 105.
- Tasks without a due date (107, 104, 102) move to the end.
- Within the `due_on IS NULL` group, priority `1` (ID 107) precedes `2` (ID 104), followed by `priority IS NULL` (ID 102).
- `ticket_id` is the final key breaking ties across all preceding keys.

The `NULLS LAST` after `due_on` **does not automatically carry over** to `priority`; to apply that rule to `priority`, write it there as well. Each item in the `ORDER BY` list is independent regarding direction and `NULL` placement policy.

Another variation: “tasks without a due date must be handled first, then smaller priority numbers chosen first”:

```sql
SELECT ticket_id, title, due_on, priority
FROM demo_tickets
ORDER BY
    due_on ASC NULLS FIRST,
    priority ASC NULLS LAST,
    ticket_id ASC;
```

Here, the `due_on IS NULL` group appears before all known dates; within that group, rows still sort by `priority`. **Priority between sort keys outweighs how each individual column places `NULL`.**

### 5.1. `ORDER BY` Without `WHERE` Does Not Filter Out `NULL`

`ORDER BY due_on ASC NULLS LAST` keeps every task and only changes display **position**.

By contrast:

```sql
SELECT ticket_id, due_on
FROM demo_tickets
WHERE due_on IS NOT NULL
ORDER BY due_on ASC, ticket_id ASC;
```

is a query that **excludes undated rows** from the result. These are two distinct business decisions:

- “Undated tasks sit at the bottom of the list” → sort with `NULLS LAST`.
- “Show only tasks that have a due date” → filter with `WHERE due_on IS NOT NULL`.

Do not use `WHERE` to solve a pure display-ordering requirement when rows with missing data still need to appear.

## 6. Dialects Without `NULLS FIRST/LAST`: Using `CASE`

Mainstream versions of MySQL/MariaDB and SQL Server **do not directly accept** `ORDER BY priority ASC NULLS LAST` like PostgreSQL, Oracle, or newer SQLite. A widely portable approach across DBMSs is to build a **secondary sort key** with `CASE` to distinguish “has a value” from “`NULL`”.

### 6.1. `NULL` Last, Values Ascending

```sql
SELECT ticket_id, title, priority
FROM demo_tickets
ORDER BY
    CASE WHEN priority IS NULL THEN 1 ELSE 0 END ASC,
    priority ASC,
    ticket_id ASC;
```

Explanation of order:

1. The `CASE` expression returns `0` for known values and `1` for `NULL`.
2. `ORDER BY ... ASC` on `CASE` puts group `0` before group `1`, so **all `NULL`s go last**.
3. Within the known group (`0`), sort `priority ASC`.
4. Within each group sharing the same `priority`, sort `ticket_id ASC`.

The ID order is **103, 107, 101, 104, 106, 108, 102, 105**, matching the intent of `ASC NULLS LAST`.

This pattern transfers easily across DBMSs because it uses standard SQL `CASE WHEN` and `IS NULL`.

### 6.2. `NULL` First, Values Ascending

Swap `0` and `1`:

```sql
SELECT ticket_id, title, priority
FROM demo_tickets
ORDER BY
    CASE WHEN priority IS NULL THEN 0 ELSE 1 END ASC,
    priority ASC,
    ticket_id ASC;
```

Order: **102, 105, 103, 107, 101, 104, 106, 108**.

You could keep `CASE WHEN ... THEN 1 ELSE 0 END` and sort `DESC` instead of swapping values, though sticking to one consistent convention improves readability.

### 6.3. `NULL` Last, Values Descending

```sql
SELECT ticket_id, title, priority
FROM demo_tickets
ORDER BY
    CASE WHEN priority IS NULL THEN 1 ELSE 0 END ASC,
    priority DESC,
    ticket_id ASC;
```

Order: **106, 108, 101, 104, 103, 107, 102, 105**.

Be careful **not to change `CASE` to `DESC` just because `priority ASC` changed to `DESC`**. `CASE` still keeps `NULL` last; `priority`'s direction controls the numeric order.

### 6.4. `NULL` First, Values Descending

```sql
SELECT ticket_id, title, priority
FROM demo_tickets
ORDER BY
    CASE WHEN priority IS NULL THEN 0 ELSE 1 END ASC,
    priority DESC,
    ticket_id ASC;
```

Order: **102, 105, 106, 108, 101, 104, 103, 107**.

Every `CASE` variant controls **`NULL` placement independently of data sort direction**. Even without `NULLS FIRST/LAST` syntax, applications can still express intent clearly.

### 6.5. Multi-Column Replacement

For the requirement: ascending due date with `NULL` last; ascending priority with `NULL` last; ascending ID:

```sql
SELECT ticket_id, title, due_on, priority
FROM demo_tickets
ORDER BY
    CASE WHEN due_on IS NULL THEN 1 ELSE 0 END,
    due_on ASC,
    CASE WHEN priority IS NULL THEN 1 ELSE 0 END,
    priority ASC,
    ticket_id ASC;
```

This query has the exact same meaning as `ORDER BY due_on ASC NULLS LAST, priority ASC NULLS LAST, ticket_id ASC` on supporting DBMSs.

Notice where each `CASE` expression sits: the `CASE` for `due_on` comes **before** due date, while the `CASE` for `priority` comes **after** due date and **before** priority. Putting all `CASE` expressions at the front—for example prioritizing all non-`NULL` `priority` rows before considering `due_on`—would alter column priority and yield different results.

## 7. Shorthand Syntax per DBMS

### 7.1. PostgreSQL

PostgreSQL explicitly supports `NULLS FIRST`/`NULLS LAST` in `ORDER BY`:

```sql
-- Ascending priority, unknown values last.
SELECT ticket_id, priority
FROM demo_tickets
ORDER BY priority ASC NULLS LAST, ticket_id ASC;

-- Descending priority, unknown values last.
SELECT ticket_id, priority
FROM demo_tickets
ORDER BY priority DESC NULLS LAST, ticket_id ASC;
```

By default, PostgreSQL places `NULL` last on `ASC` and first on `DESC`. Writing the rule explicitly remains helpful so the query documents intent and ports cleanly.

You can also use a boolean expression for grouping:

```sql
-- PostgreSQL supports boolean sorting: FALSE precedes TRUE under ASC.
SELECT ticket_id, priority
FROM demo_tickets
ORDER BY (priority IS NULL) ASC, priority ASC, ticket_id ASC;
```

This puts `NULL` last, though it is not the most portable syntax across all DBMSs; `CASE` works more consistently when older SQL Server or Oracle compatibility is needed.

### 7.2. Oracle Database

Oracle supports `NULLS FIRST` and `NULLS LAST`, with defaults similar to PostgreSQL:

```sql
-- In Oracle, assume a tickets table with the same column structure exists.
SELECT ticket_id, priority
FROM tickets
ORDER BY priority ASC NULLS LAST, ticket_id ASC;
```

Do not assume PostgreSQL's `CREATE TEMP TABLE` DDL applies verbatim to Oracle; the snippet above illustrates `ORDER BY` syntax only.

### 7.3. MySQL and MariaDB

In MySQL/MariaDB, `NULL` normally sorts first with `ASC` and last with `DESC`. To place `NULL` last **when ascending**, you can use an `IS NULL` test expression:

```sql
-- MySQL / MariaDB; tickets has the same columns.
SELECT ticket_id, priority
FROM tickets
ORDER BY (priority IS NULL) ASC, priority ASC, ticket_id ASC;
```

In this context, `priority IS NULL` evaluates to a boolean treated as 0/1 when sorting: known values are in group 0, and `NULL` values are in group 1.

To put `NULL` first when descending:

```sql
SELECT ticket_id, priority
FROM tickets
ORDER BY (priority IS NULL) DESC, priority DESC, ticket_id ASC;
```

You can also use `CASE WHEN priority IS NULL THEN ... ELSE ... END` to express the same intent. Do not copy PostgreSQL's `NULLS LAST` verbatim into MySQL if your version does not support it.

### 7.4. SQL Server

SQL Server normally puts `NULL` before other values on `ASC` and after them on `DESC`. Use `CASE` to customize the behavior:

```sql
-- T-SQL; assume dbo.tickets already exists.
SELECT ticket_id, priority
FROM dbo.tickets
ORDER BY
    CASE WHEN priority IS NULL THEN 1 ELSE 0 END,
    priority ASC,
    ticket_id ASC;
```

When paginating with T-SQL syntax, for example:

```sql
SELECT ticket_id, priority
FROM dbo.tickets
ORDER BY
    CASE WHEN priority IS NULL THEN 1 ELSE 0 END,
    priority ASC,
    ticket_id ASC
OFFSET 0 ROWS FETCH NEXT 3 ROWS ONLY;
```

`OFFSET ... FETCH` requires `ORDER BY` in this pagination syntax. PostgreSQL/MySQL/SQLite's `LIMIT 3 OFFSET 0` syntax cannot be used verbatim in SQL Server.

### 7.5. SQLite

SQLite puts `NULL` first on `ASC` and last on `DESC` by default; starting in **3.30.0**, SQLite supports `NULLS FIRST`/`NULLS LAST`:

```sql
-- SQLite 3.30.0 or later.
SELECT ticket_id, priority
FROM tickets
ORDER BY priority ASC NULLS LAST, ticket_id ASC;
```

On older versions, use `CASE WHEN priority IS NULL THEN 1 ELSE 0 END` or an equivalent sort expression. If your application embeds SQLite, verify the version **actually bundled in the application or driver**, not just the CLI installed on a development machine.

## 8. Why Can `COALESCE` and Sentinel Values Cause Wrong Ordering?

Some people push `NULL` to the end by replacing it with a “very large” value:

```sql
-- Looks convenient, but only works if 9999999 can never be
-- a valid priority value.
SELECT ticket_id, priority
FROM demo_tickets
ORDER BY COALESCE(priority, 9999999) ASC, ticket_id ASC;
```

This approach carries several risks:

- **Sentinel values can collide with real value domains**. If `priority` can ever reach or exceed 9,999,999, `NULL` rows are no longer guaranteed to land last.
- **Flipping `ASC` to `DESC`** also flips the sentinel value's position, even when requirements still call for `NULL` last.
- For `DATE`, picking a sentinel date like `9999-12-31` may exceed a DBMS/driver's supported range or mislead readers into thinking a real due date exists.
- `NULL` means missing information, whereas a sentinel means “a known value”. Using `COALESCE` in reports or UIs can confuse readers about the actual data.
- Wrapping a column in a function can affect query plans and index usage, depending on the DBMS.

Prefer approaches that state **placement rules** explicitly:

```sql
-- Native syntax on supporting engines.
ORDER BY priority ASC NULLS LAST, ticket_id ASC

-- Portable across DBMSs.
ORDER BY CASE WHEN priority IS NULL THEN 1 ELSE 0 END,
         priority ASC,
         ticket_id ASC
```

`COALESCE` still makes sense when the business rule **genuinely treats a missing value as a default value**, though at that point it is no longer just repositioning `NULL`.

## 9. Pagination: Why Does `NULL` Placement Affect Stability?

When there are thousands of tasks, interfaces usually display one page at a time. For predictable pagination, you need a **total order**, meaning that among rows sharing the same primary sort value there is a disambiguating key, typically the primary key.

Consider this statement:

```sql
SELECT ticket_id, priority
FROM demo_tickets
ORDER BY priority ASC NULLS LAST
LIMIT 3 OFFSET 0;
```

If multiple rows share the same `priority`, SQL does not require the DBMS to return them in `ticket_id` order. A later execution or different plan can reorder tied rows, making pagination unstable. Always add a unique sort key:

```sql
SELECT ticket_id, priority
FROM demo_tickets
ORDER BY priority ASC NULLS LAST, ticket_id ASC
LIMIT 3 OFFSET 0;
```

On PostgreSQL (or supporting SQLite), pages of size 3 for the sample dataset are:

| Page | `LIMIT` / `OFFSET` | ticket_id |
|---:|---|---|
| 1 | `LIMIT 3 OFFSET 0` | 103, 107, 101 |
| 2 | `LIMIT 3 OFFSET 3` | 104, 106, 108 |
| 3 | `LIMIT 3 OFFSET 6` | 102, 105 |

**If running on MySQL or SQL Server**, use the corresponding `CASE` form to preserve the exact same `NULL` placement; pagination syntax must also match the dialect. Making `NULLS LAST` explicit—natively or via `CASE`—prevents the boundary between pages 2 and 3 from flipping unexpectedly.

### 9.1. Changing Sort Direction Does Not Have to Flip `NULL` Placement

An interface with an `ASC`/`DESC` toggle usually wants to reverse known values while still **keeping missing data at the end**. Therefore, define two explicit rules:

```sql
-- Smaller priority first, NULL always last.
ORDER BY priority ASC NULLS LAST, ticket_id ASC

-- Larger priority first, NULL still always last.
ORDER BY priority DESC NULLS LAST, ticket_id ASC
```

If you simply change `ASC` to `DESC` without `NULLS LAST`, PostgreSQL moves `NULL` to the top while MySQL may leave it at the bottom by default. The UI can easily produce surprising orders when users toggle sort direction.

Note: `ticket_id ASC` in the example keeps tied `priority` groups ordered by ascending ID in **both directions**. If the UI expects reversing the *entire* list when toggling direction, secondary keys may also need to flip per UI policy. That is a separate decision from `NULL` placement.

### 9.2. Cursor/Keyset Pagination with `NULLS LAST`

`OFFSET` is simple to use, but when rows are inserted or deleted between page loads, positions shift and cause duplicates or skipped rows. For large lists with stable ordering, you can paginate using **the last key of the previous page** (*keyset/cursor pagination*).

Suppose the order is:

```sql
ORDER BY priority ASC NULLS LAST, ticket_id ASC
```

When the previous page's last row has a **non-`NULL`** `priority`, such as cursor `(priority = 2, ticket_id = 104)`, subsequent rows must satisfy one of:

1. `priority > 2`;
2. Or the same `priority = 2` with `ticket_id > 104`;
3. Or `priority IS NULL`, because all `NULL`s come last.

PostgreSQL:

```sql
-- Parameters :last_priority and :last_id are supplied by the application.
-- Case where last_priority IS NOT NULL.
SELECT ticket_id, priority
FROM demo_tickets
WHERE priority > :last_priority
   OR (priority = :last_priority AND ticket_id > :last_id)
   OR priority IS NULL
ORDER BY priority ASC NULLS LAST, ticket_id ASC
LIMIT 3;
```

With cursor `(2, 104)`, the remaining rows in order are IDs **106, 108, 102, 105**; `LIMIT 3` returns **106, 108, 102**.

However, once the cursor enters the `NULL` group, such as `(priority = NULL, ticket_id = 102)`, you **cannot write** `priority > NULL` or `priority = NULL` to find subsequent rows. Use a dedicated branch instead:

```sql
-- Case where last_priority IS NULL.
SELECT ticket_id, priority
FROM demo_tickets
WHERE priority IS NULL
  AND ticket_id > :last_id
ORDER BY priority ASC NULLS LAST, ticket_id ASC
LIMIT 3;
```

With `last_id = 102`, only ID **105** remains in the sample table.

Key points to remember when writing cursors:

- **The cursor predicate must mirror `ORDER BY` exactly**, including sort directions, `NULL` placement, and tie-breaking keys.
- Switching `ASC` to `DESC` or `NULLS LAST` to `NULLS FIRST` requires updating the cursor condition to match.
- When additional `WHERE` filters exist (by user, status, tenant, date range, etc.), every page must apply the **exact same filters** and bind the cursor to that sort rule.
- Keyset pagination avoids several `OFFSET` pitfalls and performs well on deep pages, yet **does not automatically provide an immutable snapshot** when sort values can be updated between page loads. When strict cross-page consistency is required, combine it with snapshot/transaction strategies or data versioning.

### 9.3. Multiple Nullable Sort Keys: More Complex Cursors

If sorting by:

```sql
ORDER BY
    due_on ASC NULLS LAST,
    priority ASC NULLS LAST,
    ticket_id ASC
```

the cursor must include all relevant keys: `due_on`, `priority`, and `ticket_id`. Because **both** keys can be `NULL`, a simple tuple comparison like `(due_on, priority, ticket_id) > (...)` will not automatically handle all `NULL` cases under `NULLS LAST`. SQL tuple comparisons containing `NULL` follow specific three-valued logic and can evaluate to `UNKNOWN`.

You can construct conditions using multiple `IS NULL` branches or dedicated intermediate sort keys with well-defined ordering. Before implementing, map out cursor rules for every combination of “date present/missing, priority present/missing” and tied values. In larger systems, encapsulating cursor rules in a unified query layer helps prevent mismatches between API logic and SQL.

## 10. Indexes and the Cost of `NULL` Sorting Strategies

`ORDER BY` may require the DBMS to sort many rows, consuming CPU/memory, or it may leverage an index if the index ordering matches.

### 10.1. Matching Indexes in PostgreSQL

For a frequent query:

```sql
SELECT ticket_id, priority
FROM demo_tickets
ORDER BY priority ASC NULLS LAST, ticket_id ASC
LIMIT 20;
```

you might consider an index:

```sql
CREATE INDEX idx_demo_tickets_priority_id
ON demo_tickets (priority ASC NULLS LAST, ticket_id ASC);
```

PostgreSQL lets you specify sort direction and `NULL` placement in B-tree index definitions. On large tables, this index can help an `ORDER BY` with matching order, especially when retrieving top rows. Even so, the DBMS may choose a table scan plus sort on small datasets or when that plan is cheaper; **an index does not guarantee it will be used**.

For multi-column indexes with mixed directions, each column's `NULL` placement and index scan direction matter. Scanning an index backward can invert all order components together, but does not automatically satisfy arbitrary mixed combinations of `ASC`/`DESC` or `NULLS FIRST`/`NULLS LAST`. Verify with `EXPLAIN` on actual queries and data.

### 10.2. Cost of `CASE` Expressions

The portable form:

```sql
ORDER BY
    CASE WHEN priority IS NULL THEN 1 ELSE 0 END,
    priority ASC,
    ticket_id ASC
```

can prevent an index on `priority` alone from matching the **sort key list** completely, because the query also sorts by the `CASE` expression. Depending on the DBMS, expression indexes, indexed computed columns, generated columns, or specialized indexes may be used to optimize it.

Still, do not add extra index structures merely because you see `CASE`: evaluate query frequency, table size, selectivity, and write overhead. A small table or infrequent query often runs fine without extra tuning.

### 10.3. Ordering Among Non-`NULL` Text Values

When sorting `name` or `category`, `NULL` placement is only part of the picture. The column or expression **collation** determines case comparison, accented character handling, and order among non-`NULL` strings. Two DBMSs both applying `NULLS LAST` can still sort a list of names differently if their collations differ.

Additionally, an empty string `''` is a distinct known value in many DBMSs, whereas traditional Oracle Database treats zero-length character strings as `NULL` for certain string types. Therefore, if business logic distinguishes “blank” from “unknown”, verify specifically how your DBMS stores and sorts text data.

## 11. Common Misconceptions and Mistakes

| Misconception or mistake | Consequence | Proper approach |
|---|---|---|
| “`NULL` is the smallest value.” | Wrong conclusions about ordering and comparisons | Treat `NULL` as missing; use explicit sort placement rules |
| “`ORDER BY col ASC` always puts `NULL` last.” | True by default in PostgreSQL/Oracle, false in MySQL/SQL Server/SQLite | Write `NULLS LAST` or use `CASE` |
| “`DESC` flips the entire list as the UI expects.” | `NULL` may jump between top and bottom unexpectedly | Specify `NULL` placement explicitly for each sort direction |
| “`NULLS LAST` works in every SQL DBMS.” | Syntax error in unsupported dialects | Use `CASE WHEN col IS NULL ...` when portability is required |
| “`NULLS LAST` on the first column applies to later columns.” | Other nullable columns still use their own defaults | Specify it on each expression you want to control |
| Using `WHERE col IS NOT NULL` just to push `NULL` last | Drops records that still need to be shown | Sort via `ORDER BY` if rows must remain visible |
| Arbitrarily using `COALESCE(col, 9999999)` | Sentinel collides/exceeds domain, breaks when reversing sort | Use `NULLS LAST` or a `CASE` sort key |
| Paginating without a unique secondary key | Tied rows can shift order, breaking pagination | Append a unique ID to `ORDER BY` |
| Cursor comparing `col > NULL` | Predicate never becomes `TRUE`, skipping rows after `NULL`s | Handle `IS NULL` and corresponding cursor branches |
| Running the same SQL string across all DBMSs | Different `NULL` placement or syntax errors | Adapt sort rules per SQL dialect |
| Assuming a `NULL`-ordered index is always faster | Write/index overhead increases, DBMS might ignore it | Measure with `EXPLAIN` and representative data |

## 12. Practice Exercises with Answers

### Exercise 1. Predict the Order on Two DBMSs

Using `demo_tickets`, predict the IDs returned by:

```sql
SELECT ticket_id
FROM demo_tickets
ORDER BY priority ASC, ticket_id ASC;
```

**Answer:**

- On PostgreSQL: **103, 107, 101, 104, 106, 108, 102, 105**.
- On MySQL: **102, 105, 103, 107, 101, 104, 106, 108**.

The difference lies in the default placement of `NULL`; the order of non-`NULL` `priority` groups is `1, 2, 3` in both.

### Exercise 2. Ascending Priority, `NULL` Last

**Requirement:** using PostgreSQL, retrieve tasks ordered by `priority` ascending, with unassigned-priority tasks last; break all ties by ascending ID.

**Answer:**

```sql
SELECT ticket_id, title, priority
FROM demo_tickets
ORDER BY priority ASC NULLS LAST, ticket_id ASC;
```

### Exercise 3. Porting to SQL Server

**Requirement:** preserve the exact result of Exercise 2 against `dbo.tickets` in SQL Server.

**Answer:**

```sql
SELECT ticket_id, title, priority
FROM dbo.tickets
ORDER BY
    CASE WHEN priority IS NULL THEN 1 ELSE 0 END,
    priority ASC,
    ticket_id ASC;
```

`CASE` places the non-null group first, followed by the `NULL` group.

### Exercise 4. Reversing Sort Direction While Keeping `NULL` Last

**Requirement:** modify Exercise 2 to sort priority **descending**, while still placing tasks without a priority at the end.

**PostgreSQL Answer:**

```sql
SELECT ticket_id, priority
FROM demo_tickets
ORDER BY priority DESC NULLS LAST, ticket_id ASC;
```

ID order: **106, 108, 101, 104, 103, 107, 102, 105**. Only the direction of `priority` changed; `NULLS LAST` remains intact.

### Exercise 5. Due Dates with `NULL`

**Requirement:** display tasks by soonest due date, undated rows at the end, and ascending ID when dates tie.

**PostgreSQL Answer:**

```sql
SELECT ticket_id, due_on
FROM demo_tickets
ORDER BY due_on ASC NULLS LAST, ticket_id ASC;
```

Order: **106, 108, 103, 101, 105, 102, 104, 107**. Undated rows are ordered by ID: 102, 104, 107.

### Exercise 6. Identifying a Pagination Bug

An application has a `priority` column with many tied rows and runs:

```sql
SELECT ticket_id, priority
FROM demo_tickets
ORDER BY priority ASC NULLS LAST
LIMIT 3 OFFSET 3;
```

**Question:** why can the results be unstable across page loads even without changing sort direction?

**Answer:** `priority` is not unique; the order among rows sharing the same priority or sharing `NULL` is unspecified. Add `ticket_id ASC` (a unique key) as the final criterion. If data also changes between loads, `OFFSET` can still shift pages; consider keyset/cursor pagination and appropriate consistency strategies.

### Exercise 7. Writing Portable Syntax for Both MySQL and SQL Server

**Requirement:** sort `due_on` descending, `NULL` **first**, then ID ascending.

**Answer:**

```sql
SELECT ticket_id, due_on
FROM tickets
ORDER BY
    CASE WHEN due_on IS NULL THEN 0 ELSE 1 END,
    due_on DESC,
    ticket_id ASC;
```

This is a semantically portable `CASE` pattern. On SQL Server, the table name might be `dbo.tickets`; table names and sample-data DDL still depend on each DBMS.

## Conclusion

In `ORDER BY`, **the ascending/descending direction of known values** and **the placement of `NULL`** are two separate decisions. PostgreSQL and Oracle typically default `NULL` last for `ASC` and first for `DESC`; MySQL, MariaDB, SQL Server, and SQLite typically default the opposite way. PostgreSQL, Oracle, and recent SQLite versions support `NULLS FIRST`/`NULLS LAST`; dialects without that syntax can use `CASE WHEN ... IS NULL ... END` to express the exact same intent.

When displaying or paginating data, **specify `NULL` placement explicitly**, handle each `ORDER BY` key independently, and add a **unique secondary key** to break ties. If using cursors, ensure the next-page predicate accurately reflects both the `NULL` policy and sort directions. These small choices keep SQL results consistent, interfaces intuitive, and database migrations free of surprises.
