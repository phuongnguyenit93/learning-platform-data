# ORDER BY, Limiting Results, and Deterministic Ordering Requirements

## 1. The Problem: Are the “10 Newest Orders” Always the Same 10 Orders?

An e-commerce platform has an `orders` table storing orders by creation timestamp. The product team wants to display **the three newest orders** on page 1, and the next three orders on page 2.

A developer writes:

```sql
SELECT order_id, created_at, total_vnd
FROM orders
ORDER BY created_at DESC
LIMIT 3;
```

The statement has `ORDER BY` and `LIMIT`, so it looks complete. However, **multiple orders can share the exact same `created_at`**, especially when the system stores timestamps with limited precision, creates batches simultaneously, or imports bulk data. When two orders tie on the sort value, SQL **does not guarantee which comes first** unless another criterion is specified.

Practical consequences:

- An order can appear at the bottom of page 1 in one query and at the top of page 2 in the next.
- As users paginate, some orders can be **duplicated or skipped**.
- A `LIMIT 1` query can return either of two tied newest orders.
- If data changes between page requests, merely adding a secondary key is still **not enough** to freeze the entire result set over time.

Within the **SQL Foundations** chapter of **DATABASE_FUNDAMENTALS**, this lesson analyzes three distinct yet tightly connected questions:

1. How does **ORDER BY** determine row order?
2. How do **LIMIT/OFFSET/FETCH** select a subset of results?
3. What constitutes a **fully deterministic total order**, and how do you paginate reliably when data is large or changing?

This knowledge connects directly to basic SQL querying, keys and unique constraints, indexes, transactions, concurrency, and principles of reading data from a DBMS.

**After this lesson, learners will be able to:**

- Write `ORDER BY` with one or multiple columns, `ASC`, `DESC`, and expressions.
- Explicitly handle `NULL` values, ties, and string comparison rules.
- Distinguish **unordered**, **partially ordered**, and **totally ordered** queries.
- Use `LIMIT`, `OFFSET`, `FETCH FIRST`, and `WITH TIES` accurately for each goal.
- Design offset pagination and *keyset/cursor pagination* with tie-breakers.
- Explain why a total order can still shift between **two data snapshots**.
- Understand basic performance impacts of sorting and indexes.
- Write top-N queries after aggregation or per group without distorting data grain.

Examples use **PostgreSQL**. `ORDER BY` is standard SQL syntax, whereas `LIMIT`, `NULLS FIRST/LAST`, and some row-limiting options differ among DBMSs.

---

## 2. SQL Does Not Guarantee Row Order by Default

In the relational model, a relation is not a list with first, second, and third positions. A `SELECT` result likewise **has no guaranteed order** unless the outermost query has an appropriate `ORDER BY`.

Example:

```sql
SELECT order_id, total_vnd
FROM orders;
```

The DBMS might return rows appearing to follow primary key order, physical layout, or insertion order across several runs. Yet those observations are **not an ordering contract** of the statement. Order can change due to:

- The DBMS picking a different execution plan.
- Adding/dropping indexes, updating statistics, or upgrading versions.
- Parallel execution, `JOIN`, `GROUP BY`, or query transformations.
- Updating, deleting, inserting rows, changing partitions, or physical storage layout.

**Having no `ORDER BY` does not mean “random sampling”**; it simply means SQL **does not guarantee** order. Observing the same order several times does not turn it into a rule.

### 2.1. ORDER BY Is a Request on the Query Result

```sql
SELECT order_id, total_vnd
FROM orders
ORDER BY total_vnd DESC;
```

This states: return results sorted by `total_vnd` **descending**. However, if multiple orders tie in total amount, no rule decides the order **among them**.

### 2.2. Do Not Confuse Display Order with Storage Order

`ORDER BY` governs how **rows are returned**; it does not rearrange physical storage in the table or cause other queries to inherit the same order automatically. To guarantee order in another query, that query must also specify its own ordering.

A `PRIMARY KEY` uniquely identifies rows, but **does not mean** “`SELECT` automatically defaults to sorting by primary key”.

## 3. Illustrative Dataset Used Throughout

We create an orders table to test cases with identical timestamps, identical totals, multiple statuses, and missing shipping timestamps.

### 3.1. Creating the Table

```sql
CREATE TABLE orders (
    order_id   BIGINT PRIMARY KEY,
    customer_id BIGINT NOT NULL,
    created_at TIMESTAMPTZ NOT NULL,
    status     TEXT NOT NULL
               CHECK (status IN ('PENDING', 'PAID', 'CANCELLED')),
    total_vnd  NUMERIC(14, 0) NOT NULL
               CHECK (total_vnd >= 0),
    shipped_at TIMESTAMPTZ
);
```

Meaning:

- `order_id` is the primary key—**unique, non-NULL**.
- `created_at` is the creation instant, which can **tie across multiple orders**.
- `total_vnd` is a precomputed illustrative order total; not an accounting revenue calculation.
- `status` belongs to a valid domain.
- `shipped_at` allows `NULL` when no handoff timestamp to the carrier has been recorded. This is a **missing value**, not timestamp zero.
- `customer_id` here is an illustrative reference code; we omit the customers table to focus on sorting. Production designs need an FK to an appropriate customers table.

### 3.2. Loading Data

```sql
INSERT INTO orders (
    order_id, customer_id, created_at,
    status, total_vnd, shipped_at
) VALUES
    (1001, 1, '2026-12-01 09:00:00+07', 'PAID',
        285000, '2026-12-02 08:00:00+07'),
    (1002, 2, '2026-12-01 09:00:00+07', 'PAID',
        285000, NULL),
    (1003, 1, '2026-12-02 12:00:00+07', 'PENDING',
             0, NULL),
    (1004, 3, '2026-12-02 12:00:00+07', 'PAID',
        450000, '2026-12-04 10:30:00+07'),
    (1005, 2, '2026-12-03 08:30:00+07', 'CANCELLED',
        150000, NULL),
    (1006, 1, '2026-12-03 08:30:00+07', 'PAID',
        150000, NULL),
    (1007, 4, '2026-12-04 10:00:00+07', 'PAID',
         60000, '2026-12-05 09:00:00+07'),
    (1008, 2, '2026-12-04 10:00:00+07', 'PAID',
         60000, NULL),
    (1009, 3, '2026-12-05 11:15:00+07', 'PAID',
        350000, NULL),
    (1010, 4, '2026-12-05 11:15:00+07', 'PAID',
        350000, NULL);
```

Illustrative timestamps are entered with `+07` offset; type `TIMESTAMPTZ` stores **absolute instants in time**. PostgreSQL may display `created_at` in the querying session's time zone, yet comparisons still use the underlying absolute instants.

Summary table:

| order_id | Created At (+07 time) | status | total_vnd | shipped_at |
| ---: | --- | --- | ---: | --- |
| 1001 | 01/12 09:00 | PAID | 285000 | Present |
| 1002 | 01/12 09:00 | PAID | 285000 | NULL |
| 1003 | 02/12 12:00 | PENDING | 0 | NULL |
| 1004 | 02/12 12:00 | PAID | 450000 | Present |
| 1005 | 03/12 08:30 | CANCELLED | 150000 | NULL |
| 1006 | 03/12 08:30 | PAID | 150000 | NULL |
| 1007 | 04/12 10:00 | PAID | 60000 | Present |
| 1008 | 04/12 10:00 | PAID | 60000 | NULL |
| 1009 | 05/12 11:15 | PAID | 350000 | NULL |
| 1010 | 05/12 11:15 | PAID | 350000 | NULL |

**Intentionally constructed cases:**

- `1009` and `1010` share both `created_at` and `total_vnd`.
- `1007` and `1008` also share timestamp and total.
- `1005` and `1006` share timestamp yet **differ in status**.
- One `PENDING` order has total 0: **0 is not NULL**.
- Several orders have `shipped_at IS NULL` to test NULL ordering.

Examples assume **data remains unchanged** unless a section explicitly notes otherwise.

## 4. ORDER BY ASC and DESC

Basic syntax:

```sql
SELECT <column_list>
FROM <table_or_source>
WHERE <condition>
ORDER BY <expression_1> [ASC | DESC],
         <expression_2> [ASC | DESC];
```

In this syntax template, angle/square brackets are **explanatory notation**, not literal SQL to execute directly.

- `ASC` (*ascending*): ascending order.
- `DESC` (*descending*): descending order.
- In PostgreSQL and many DBMSs, omitting the direction defaults to **`ASC`**.
- You can specify **different directions for each expression**.

### 4.1. Ascending

```sql
SELECT order_id, total_vnd
FROM orders
ORDER BY total_vnd ASC, order_id ASC;
```

Top of result:

| order_id | total_vnd |
| ---: | ---: |
| 1003 | 0 |
| 1007 | 60000 |
| 1008 | 60000 |
| 1005 | 150000 |
| 1006 | 150000 |

For `1007` and `1008`, totals tie, so the second criterion `order_id ASC` puts 1007 before 1008.

### 4.2. Descending

```sql
SELECT order_id, total_vnd
FROM orders
ORDER BY total_vnd DESC, order_id DESC;
```

Top of result:

| order_id | total_vnd |
| ---: | ---: |
| 1004 | 450000 |
| 1010 | 350000 |
| 1009 | 350000 |
| 1002 | 285000 |
| 1001 | 285000 |

`total_vnd DESC` puts larger amounts first. When totals tie, `order_id DESC` puts larger IDs first.

### 4.3. Sorting by Multiple Hierarchical Criteria

```sql
SELECT order_id, status, created_at
FROM orders
ORDER BY status ASC, created_at DESC, order_id DESC;
```

Comparison rules apply **from left to right**:

1. Compare `status`.
2. Within the same `status` group, compare `created_at` newest to oldest.
3. Within the same status and timestamp, compare `order_id` descending.

**Do not interpret this** as three independent sorts where later ones completely overwrite earlier ones. This is **lexicographic order** over the tuple of sort keys.

The order `CANCELLED`, `PAID`, `PENDING` under `ASC` follows DBMS string comparison/collation rules; if business logic wants `PENDING` before `PAID` before `CANCELLED`, do not rely on alphabetical order.

## 5. ORDER BY with Expressions, Aliases, and Business Rules

### 5.1. Sorting by Expression

```sql
SELECT
    order_id,
    total_vnd,
    total_vnd * 0.9 AS after_demo_discount
FROM orders
ORDER BY after_demo_discount DESC, order_id DESC;
```

`after_demo_discount` is an **illustrative expression**, not a real discounted price without valid business pricing policies. A result column alias can be used in `ORDER BY` in this query.

### 5.2. Sorting by Custom-Defined Status Order

A UI requirement:

> Display pending orders first, paid second, and cancelled last.

This order is not alphabetical. Use `CASE`:

```sql
SELECT order_id, status, created_at
FROM orders
ORDER BY
    CASE status
        WHEN 'PENDING'   THEN 1
        WHEN 'PAID'      THEN 2
        WHEN 'CANCELLED' THEN 3
        ELSE 4
    END ASC,
    created_at DESC,
    order_id DESC;
```

The first criterion encodes **business priority order**. The next two stabilize ordering within each group.

If status priority changes frequently under administration, you can store a status lookup table with a `display_priority` column and `JOIN` it, rather than hardcoding a long `CASE` in every query.

### 5.3. Column Position in ORDER BY

SQL/PostgreSQL permits in some contexts:

```sql
SELECT order_id, total_vnd
FROM orders
ORDER BY 2 DESC, 1 DESC;
```

`2` refers to the second column in `SELECT`, and `1` to the first. This shorthand is concise yet **fragile if columns are reordered**. In maintainable code, write `ORDER BY total_vnd DESC, order_id DESC`.

### 5.4. Identifiers and Query Parameters

Value parameters like `WHERE status = $1` can be bound from the application. However, **column names, `ASC`, and `DESC` are not ordinary data values** that can be substituted via bind parameters.

If users choose sort order in the UI, map from an **allowlist of permitted options** (e.g., `newest` → `created_at DESC, order_id DESC`; `highest_total` → `total_vnd DESC, order_id DESC`). Never concatenate raw `sort` strings sent by users into SQL: that introduces syntax, security, and semantic risks.

## 6. ORDER BY and NULL: Specify Where Missing Values Go

In PostgreSQL, default NULL behavior is:

- `ORDER BY expression ASC` defaults to **`NULLS LAST`**.
- `ORDER BY expression DESC` defaults to **`NULLS FIRST`**.

Other DBMSs can have different defaults. Therefore, if NULL placement matters, **state it explicitly**.

### 6.1. Orders Missing shipped_at

```sql
SELECT order_id, shipped_at
FROM orders
ORDER BY shipped_at ASC NULLS LAST, order_id ASC;
```

First come orders with a shipping timestamp, in order:

| order_id | shipped_at |
| ---: | --- |
| 1001 | 02/12/2026 08:00 +07 |
| 1004 | 04/12/2026 10:30 +07 |
| 1007 | 05/12/2026 09:00 +07 |
| ... | NULL, the remaining orders |

Orders with `shipped_at NULL` are pushed to the end. Within the NULL group, `order_id ASC` defines a unique order.

To place **unshipped** orders first:

```sql
SELECT order_id, shipped_at
FROM orders
ORDER BY shipped_at ASC NULLS FIRST, order_id ASC;
```

### 6.2. NULL Differs from Zero and Empty String

- `total_vnd = 0` is a valid numeric value sorted numerically.
- `shipped_at IS NULL` is not a specific timestamp.
- `status = ''` (if domain allowed) is an empty string, not NULL.

Do not default to `COALESCE(shipped_at, TIMESTAMPTZ '1970-01-01')` if business rules do not treat unshipped as a timestamp in the past. `NULLS FIRST/LAST` expresses **where to place missing values** far more clearly.

### 6.3. Combining Direction and NULL Placement Independently

```sql
ORDER BY shipped_at DESC NULLS LAST, order_id DESC
```

This means:

1. Present timestamps sorted **newest to oldest**.
2. `NULL` values placed **last**.
3. On ties, descending ID.

**Do not equate `DESC` with `NULLS LAST`.** In PostgreSQL, `DESC` puts NULLs first by default, so to achieve “newest known first, missing last”, write `NULLS LAST` explicitly.

### 6.4. Nullable Columns and Cursors

When building keyset pagination, using a nullable column as a cursor key causes `<` and `>` to evaluate to `UNKNOWN` for NULLs. You must design separate predicates for NULL groups or pick cursor keys that are **`NOT NULL`** with normalized semantics.

In this dataset, `created_at NOT NULL` and `order_id PRIMARY KEY` form a cleaner cursor pair than `shipped_at`.

## 7. Why Single-Column ORDER BY May Be Unstable

### 7.1. Rows with Equal Sort Keys (*Ties*)

Consider two orders:

| order_id | created_at |
| ---: | --- |
| 1009 | 05/12/2026 11:15 +07 |
| 1010 | 05/12/2026 11:15 +07 |

Query:

```sql
SELECT order_id, created_at
FROM orders
ORDER BY created_at DESC
LIMIT 1;
```

SQL permits returning **1009 or 1010**: both have the largest creation time. Nothing breaks the tie between them.

Even if an environment happens to return 1009 repeatedly, that is merely an **artifact of the current execution plan**, not a guarantee in the SQL contract.

### 7.2. Adding a Tie-Breaker

```sql
SELECT order_id, created_at
FROM orders
ORDER BY created_at DESC, order_id DESC
LIMIT 1;
-- 1010.
```

When timestamps match, ID 1010 is greater than 1009 and is always placed first **within the same data snapshot**.

To guarantee a **fully deterministic total order** over the result rows, you need a sequence of sort expressions such that **no two distinct rows can still tie**. Typically, append the **unique, non-NULL primary key** of the returned row unit as the final criterion.

For example:

```sql
ORDER BY created_at DESC, order_id DESC
```

yields a total order on `orders` because `order_id` is PK.

### 7.3. Partial Order vs. Total Order

| ORDER BY Clause | Status on `orders` | Why |
| --- | --- | --- |
| No `ORDER BY` | Unordered | SQL gives no ordering contract |
| `ORDER BY created_at DESC` | **Partial order** | Multiple orders share the same timestamp |
| `ORDER BY total_vnd DESC` | **Partial order** | Multiple orders share the same total |
| `ORDER BY status, created_at` | Still can tie | Two orders share status and timestamp |
| `ORDER BY created_at DESC, order_id DESC` | **Total order** on `orders` | `order_id` is unique and non-NULL |
| `ORDER BY customer_id, order_id` | **Total order** on `orders` | Final criterion is a unique key |

**A total order only guarantees** every row within **the same observed dataset** has a fixed position. It does **not** freeze data if others insert, delete, or update rows between two queries.

### 7.4. After JOIN, the Final ID Must Be Unique at the Output Grain

Suppose we `JOIN orders` with `order_items` and an order has multiple lines. In the post-JOIN output, `order_id` **repeats** per line; therefore:

```sql
ORDER BY o.created_at DESC, o.order_id DESC
```

is **not yet fully deterministic** among multiple lines of the same order. If each line has composite key `(order_id, line_no)`, append `line_no`:

```sql
ORDER BY o.created_at DESC, o.order_id DESC, i.line_no ASC
```

*This is a syntax illustration; the `order_items` table is not created in this lesson's `orders` dataset.*

Rule: **the tie-breaker must be unique at the exact grain of the output**—one order row, one line item, one event, or one enrollment.

## 8. LIMIT: Taking the Top N Rows of the Chosen Order

### 8.1. LIMIT Does Not Define “Top” by Itself

```sql
SELECT order_id, created_at
FROM orders
LIMIT 3;
```

This statement merely asks for at most **three rows**. Without `ORDER BY`, you cannot claim they are the three newest, three smallest, or first three inserted.

### 8.2. LIMIT Combined with a Total Order

```sql
SELECT order_id, created_at
FROM orders
ORDER BY created_at DESC, order_id DESC
LIMIT 3;
```

Result:

| Position | order_id | Timestamp (+07 time) |
| ---: | ---: | --- |
| 1 | 1010 | 05/12 11:15 |
| 2 | 1009 | 05/12 11:15 |
| 3 | 1008 | 04/12 10:00 |

Thanks to `order_id DESC`, the two orders sharing a timestamp are ordered deterministically.

### 8.3. Should You Always Use LIMIT?

`LIMIT` suits:

- Lists of a few newest records.
- First pages of search results.
- Top-N queries.
- APIs with explicit response-size caps.

However, if the goal is a **complete audit** or full export, limiting rows can omit data. Never put `LIMIT 100` and assume the table has at most 100 rows.

`LIMIT 0` returns zero rows, occasionally used to inspect schema metadata or plans; it does not retrieve actual data.

## 9. OFFSET: Skipping Rows Before the Current Page

### 9.1. Page-Number Pagination Formula

With `page_size = 3` and 1-based page numbers:

\[
\text{OFFSET}=(\text{page}-1)\times\text{page\_size}.
\]

| Page | LIMIT | OFFSET |
| ---: | ---: | ---: |
| 1 | 3 | 0 |
| 2 | 3 | 3 |
| 3 | 3 | 6 |
| 4 | 3 | 9 |

Page 2 example:

```sql
SELECT order_id, created_at
FROM orders
ORDER BY created_at DESC, order_id DESC
LIMIT 3 OFFSET 3;
```

Result when the table stays unchanged:

| Global Position | order_id |
| ---: | ---: |
| 4 | 1007 |
| 5 | 1006 |
| 6 | 1005 |

Page 1 has `1010, 1009, 1008`; page 2 has `1007, 1006, 1005`; page 3 has `1004, 1003, 1002`; page 4 has `1001`.

### 9.2. Ordering and Limiting Belong to the Same Query

In semantic result processing, `ORDER BY` establishes the order **before** `OFFSET` skips rows and `LIMIT` takes the remainder.

Visualize it as:

```text
Qualifying rows
      |
      v
ORDER BY created_at DESC, order_id DESC
      |
      v
OFFSET 3  (skip first three rows)
      |
      v
LIMIT 3   (take at most next three rows)
```

This is a **semantic model for understanding results**, not a promise the physical DBMS always runs separate sequential steps. PostgreSQL can choose index scans or top-N heap sorts to reduce cost.

### 9.3. Large OFFSET Can Be Expensive

To fetch a deep page:

```sql
SELECT order_id, created_at
FROM orders
ORDER BY created_at DESC, order_id DESC
LIMIT 20 OFFSET 100000;
```

The DBMS typically has to process or walk through a huge number of preceding rows even when returning only 20 rows. A suitable index can avoid full sorting, yet **skipping a large number of rows** still consumes time and resources.

There is no absolute rule that `OFFSET` is “always slow”: on small tables, shallow pages, and suitable indexes, it is simple and effective. For large data streams, consider keyset pagination.

## 10. OFFSET Pagination Can Still Duplicate or Skip Rows When Data Changes

**A tie-breaker resolves order indeterminacy within one snapshot, not changes between two snapshots.**

### 10.1. New Row Inserted

Suppose page 1 is read at time T1:

```text
Page 1 (T1): 1010, 1009, 1008
```

Then, before the user clicks page 2, order **1011** arrives with the newest creation time. The new order becomes:

```text
1011, 1010, 1009, 1008, 1007, 1006, ...
```

If you next run:

```sql
SELECT order_id
FROM orders
ORDER BY created_at DESC, order_id DESC
LIMIT 3 OFFSET 3;
```

page 2 will return:

```text
1008, 1007, 1006
```

`1008` already appeared on page 1, so the user sees a **duplicate row**. The DBMS did not ignore `ORDER BY`; **row positions shifted because the result set changed**.

### 10.2. Row Deleted or Filtered Out

If a row before the page boundary is deleted or changes status so it no longer satisfies `WHERE`, later rows shift upward. With a fixed `OFFSET`, the user can **miss** an unseen row.

### 10.3. Distinguishing Two Levels of Stability

| Requirement | Basic Solution | What Remains Unsolved |
| --- | --- | --- |
| Within one snapshot, no tied rows | Add a unique tie-breaker to `ORDER BY` | Does not freeze data between queries |
| No duplicates from new rows prepended while scrolling | Keyset pagination using last-row cursor keys | Rows whose sort keys/filter membership change can still shift |
| Need **the exact same dataset** across multiple pages | Consistent snapshot, frozen result set, or versioned/cutoff mechanism | Cost of storing, holding snapshots, and lifecycle management |

An API serving “live data page by page” has different requirements from a report exporting “a frozen set fixed at export start time”.

## 11. Keyset Pagination: Paginating by Sort Key

Instead of saying “skip 3 rows”, keyset pagination says:

> “Continue **after the last sort key** I just received.”

### 11.1. First Page

```sql
SELECT order_id, created_at, total_vnd
FROM orders
ORDER BY created_at DESC, order_id DESC
LIMIT 3;
```

First page result:

```text
1010 | 2026-12-05 11:15 +07
1009 | 2026-12-05 11:15 +07
1008 | 2026-12-04 10:00 +07  <-- last row on page
```

Take **both keys** of the last row as the cursor:

```text
last_created_at = 2026-12-04 10:00:00+07
last_order_id   = 1008
```

### 11.2. Next Page with Descending Key Pair

Because both criteria are descending, rows appearing **after the cursor** have key pairs **lexicographically smaller**.

In PostgreSQL:

```sql
SELECT order_id, created_at, total_vnd
FROM orders
WHERE (created_at, order_id)
    < (TIMESTAMPTZ '2026-12-04 10:00:00+07', 1008)
ORDER BY created_at DESC, order_id DESC
LIMIT 3;
```

Result:

| order_id | created_at |
| ---: | --- |
| 1007 | 04/12/2026 10:00 +07 |
| 1006 | 03/12/2026 08:30 +07 |
| 1005 | 03/12/2026 08:30 +07 |

Comparing the tuple `(created_at, order_id)` expresses the equivalent condition:

```sql
WHERE
    created_at < TIMESTAMPTZ '2026-12-04 10:00:00+07'
    OR (
        created_at = TIMESTAMPTZ '2026-12-04 10:00:00+07'
        AND order_id < 1008
    )
```

Here both `created_at` and `order_id` are **NOT NULL**. If a cursor component can be NULL, comparisons can return `UNKNOWN` and require different rules.

**Why not just `WHERE created_at < last_created_at`?** That would drop `1007`, which shares `created_at` with `1008` yet comes **after** `1008` because of its smaller ID.

### 11.3. Using Parameters in Applications

In application code, replace constants with parameters, e.g.:

```sql
SELECT order_id, created_at, total_vnd
FROM orders
WHERE (created_at, order_id) < ($1::TIMESTAMPTZ, $2::BIGINT)
ORDER BY created_at DESC, order_id DESC
LIMIT $3;
```

`$1` is the last timestamp, `$2` is the last ID, `$3` is max rows. This uses PostgreSQL parameter notation; applications must **bind values** through the driver instead of concatenating user strings into SQL.

An API cursor can encode these fields into a versioned string alongside filters and sort metadata. **Base64 is only encoding, not security or authentication.** If a cursor contains sensitive data or must not be tampered with, sign/encrypt it and verify permissions as needed.

### 11.4. Always Keep the Same WHERE and ORDER BY Across Pages

Suppose you only want `PAID` orders:

```sql
-- First page: PAID orders.
SELECT order_id, created_at
FROM orders
WHERE status = 'PAID'
ORDER BY created_at DESC, order_id DESC
LIMIT 3;
```

First rows: `1010, 1009, 1008`. Next page:

```sql
SELECT order_id, created_at
FROM orders
WHERE status = 'PAID'
  AND (created_at, order_id)
      < (TIMESTAMPTZ '2026-12-04 10:00:00+07', 1008)
ORDER BY created_at DESC, order_id DESC
LIMIT 3;
```

Next rows: `1007, 1006, 1004`. `1005` is excluded because it is `CANCELLED`, matching the `PAID` filter.

**Common error:** page 1 filters `status = 'PAID'`, while page 2 forgets the filter or flips `DESC` to `ASC`. A cursor belongs to **the exact same query contract**, not an arbitrary ID.

### 11.5. Cursor Predicates Depend on Sort Directions

| Order | Continuation Predicate (Non-NULL Fields) |
| --- | --- |
| `ORDER BY created_at DESC, order_id DESC` | `(created_at, order_id) < (last_time, last_id)` |
| `ORDER BY created_at ASC, order_id ASC` | `(created_at, order_id) > (last_time, last_id)` |

If directions **differ**, e.g., `created_at DESC, order_id ASC`, you cannot use a simple `<` tuple comparison on both components because the second criterion goes in the opposite direction. The post-cursor condition is:

```sql
WHERE
    created_at < $1::TIMESTAMPTZ
    OR (
        created_at = $1::TIMESTAMPTZ
        AND order_id > $2::BIGINT
    )
ORDER BY created_at DESC, order_id ASC
```

The keyset predicate must match **the exact comparison semantics of the entire `ORDER BY`**, including directions and NULL placement.

### 11.6. What Keyset Solves and What It Does Not

**Advantages:**

- Avoids skipping large volumes of preceding rows via `OFFSET`.
- Can often leverage an index matching filter/sort keys.
- A new row inserted **before the cursor** does not shift later pages the way `OFFSET` does.
- Naturally models “load more” feeds after the last item seen.

**Limitations:**

- Inconvenient for **jumping directly to page 100** without a corresponding cursor.
- Usually supports sequential navigation or requires bidirectional cursor logic.
- If a row's sort key **is updated** between pages, the row can move across the boundary and repeat or be skipped depending on direction.
- If rows are deleted or change filter eligibility, the result set changes.
- If you need the entire set guaranteed as an immutable snapshot, keyset alone **is not enough**.

Choose based on requirements: interactive lists, continuous feeds, or reports exporting a frozen set.

## 12. Ordering Stability Differs from Dataset Stability

### 12.1. Two Concepts Often Confused

**Deterministic ordering**: Given **the same set of rows, same sort values, and same comparison rules**, the order is uniquely determined—e.g., `ORDER BY created_at DESC, order_id DESC`.

**Consistent snapshot**: Multiple queries observe **the same data state** per DBMS isolation rules, so rows do not change unexpectedly between reads within the guaranteed scope.

An application can have deterministic ordering yet still **lack a shared snapshot** across two HTTP requests.

### 12.2. READ COMMITTED vs. REPEATABLE READ in PostgreSQL

In PostgreSQL at `READ COMMITTED`, standalone `SELECT` statements normally take their own per-statement snapshot. By contrast, a `REPEATABLE READ` transaction uses a stable snapshot with respect to other transactions' changes for the duration of that transaction.

Conceptual example:

```sql
BEGIN ISOLATION LEVEL REPEATABLE READ READ ONLY;

SELECT order_id
FROM orders
ORDER BY created_at DESC, order_id DESC
LIMIT 3 OFFSET 0;

SELECT order_id
FROM orders
ORDER BY created_at DESC, order_id DESC
LIMIT 3 OFFSET 3;

COMMIT;
```

Within this read transaction, both queries observe data consistent with the transaction's snapshot, preventing concurrent inserts/deletes from shifting pages between statements.

**Do not hold a snapshot transaction open for minutes or hours while a user clicks through pages.** Long-lived transactions consume resources and hinder MVCC vacuuming and operations. Across separate requests, consider “as-of” bounds, short-lived cached/stored result sets, or dedicated export architectures.

### 12.3. A Cutoff Timestamp Does Not Create a Complete Snapshot

A common technique records:

```text
cutoff_created_at = 2026-12-05 11:15:00+07
```

and adds:

```sql
WHERE created_at <= TIMESTAMPTZ '2026-12-05 11:15:00+07'
```

This can **block new orders with later `created_at`**, yet does not guarantee an immutable set:

- Late-arriving orders can be inserted with a `created_at` **older than the cutoff**.
- Status, total amount, or timestamps on older orders can be updated.
- Deleted rows or rows changing filter match still alter the set.
- If multiple orders tie at the cutoff, a tie-breaker is still required.

Thus, a cutoff condition **is not equivalent** to a full MVCC snapshot. To “export the exact rows existing at time T”, the system needs mechanisms to store or reconstruct state as of T.

### 12.4. Choosing a Policy by Business Need

| Need | Reasonable Design Direction |
| --- | --- |
| Live order list updating continuously, user clicks "load more" | Total `ORDER BY` + keyset cursor |
| Small table, jumping to pages 1, 2, 3 | Total `ORDER BY` + `LIMIT/OFFSET` |
| Fixed reconciliation report inside one short transaction | Consistent snapshot + total ordering |
| Large multi-task/multi-hour export | Freeze ID list, snapshot/versioned data, or suitable consistent export |
| Newly created record must appear immediately in UI | Read from source satisfying read-your-writes or proper versioning/sync |
| Reading from an asynchronous read replica | Account for replication lag beyond sorting |

Distinguishing **ordering** requirements from **freshness** requirements is a key part of reliable data design.

## 13. FETCH FIRST, Standard OFFSET, and WITH TIES

### 13.1. FETCH FIRST ... ROWS ONLY

In PostgreSQL, an equivalent to `LIMIT 3` can be written:

```sql
SELECT order_id, created_at
FROM orders
ORDER BY created_at DESC, order_id DESC
FETCH FIRST 3 ROWS ONLY;
```

The result is `1010, 1009, 1008`.

You can use `OFFSET ... ROWS FETCH NEXT ... ROWS ONLY`:

```sql
SELECT order_id, created_at
FROM orders
ORDER BY created_at DESC, order_id DESC
OFFSET 3 ROWS FETCH NEXT 3 ROWS ONLY;
```

Page 2 returns `1007, 1006, 1005` on an unchanged dataset.

`FETCH FIRST`/`FETCH NEXT` originate in standard SQL; `LIMIT` is popular syntax supported by PostgreSQL and several DBMSs. Other systems use `TOP` or custom syntax; never copy limiting clauses verbatim across DBMSs without checking.

### 13.2. WITH TIES — Including Rows Tied at the Boundary

A different requirement from “take exactly two rows” is:

> “Get the top two positions by total amount; if multiple orders tie with the last included order, return all tied orders.”

```sql
SELECT order_id, total_vnd
FROM orders
ORDER BY total_vnd DESC
FETCH FIRST 2 ROWS WITH TIES;
```

In the sample data, highest totals in order are:

- `1004`: 450000.
- `1009` and `1010`: 350000, tied at the next rank.

Because the second row has `total_vnd = 350000`, `WITH TIES` retains **both** orders totaling 350000. The result contains **three rows**, even though `FETCH FIRST 2 ROWS` was requested.

To present tied rows in a stable order, wrap in an outer query sorting the output, because adding `order_id` to **the `ORDER BY` used to define ties** alters what counts as tied:

```sql
-- The two rows no longer tie on the ENTIRE ORDER BY key tuple.
SELECT order_id, total_vnd
FROM orders
ORDER BY total_vnd DESC, order_id DESC
FETCH FIRST 2 ROWS WITH TIES;
-- Only two rows: 1004 and 1010.
```

**Rule:** `WITH TIES` checks rows sharing **the exact entire relevant `ORDER BY` key values at the boundary**, not just the first column if a tie-breaker was added.

### 13.3. Returning Tied Groups with Stable Presentation Order

If business rules want the top two **total-amount** ranks (including all ties) and then stable ordering by ID, use a subquery:

```sql
SELECT t.order_id, t.total_vnd
FROM (
    SELECT order_id, total_vnd
    FROM orders
    ORDER BY total_vnd DESC
    FETCH FIRST 2 ROWS WITH TIES
) AS t
ORDER BY t.total_vnd DESC, t.order_id DESC;
```

Result:

| order_id | total_vnd |
| ---: | ---: |
| 1004 | 450000 |
| 1010 | 350000 |
| 1009 | 350000 |

The inner layer determines **which rows belong to top-N with ties**, and the outer layer determines **presentation order among those chosen rows**.

In SQL, many ranking variations can also be written using window functions; pick the method matching whether “top two positions” or “top two distinct values” is required.

## 14. TOP-N After GROUP BY and HAVING

`ORDER BY` and limiting frequently appear in aggregate reports.

### 14.1. Which Customers Have the Highest Total Order Value?

```sql
SELECT
    customer_id,
    COUNT(*) AS order_count,
    SUM(total_vnd) AS total_order_value_vnd
FROM orders
GROUP BY customer_id
ORDER BY total_order_value_vnd DESC, customer_id ASC
LIMIT 3;
```

From the sample data:

| customer_id | order_count | total_order_value_vnd |
| ---: | ---: | ---: |
| 3 | 2 | 800000 |
| 2 | 3 | 495000 |
| 1 | 3 | 435000 |

Customer 4 has two orders totaling 410000, placing behind the three above.

**Attention:** `SUM(total_vnd)` here sums **all statuses**, including `CANCELLED` and `PENDING`. That is **recorded order total** in this example, **not collected revenue**. To report “PAID orders”, add `WHERE status = 'PAID'` before aggregating:

```sql
SELECT
    customer_id,
    SUM(total_vnd) AS paid_order_value_vnd
FROM orders
WHERE status = 'PAID'
GROUP BY customer_id
ORDER BY paid_order_value_vnd DESC, customer_id ASC;
```

Even for `status = 'PAID'`, real accounting systems still require rules for revenue recognition, fees, taxes, refunds, and reconciliation timing; never equate `PAID` directly with accounting revenue.

### 14.2. GROUP BY Order Is Not Guaranteed

`GROUP BY customer_id` does not promise groups appear in ascending `customer_id` order. The DBMS may use hash aggregation or intermediate sorts.

To guarantee output order of an aggregate query, place `ORDER BY` **on the outermost query**.

### 14.3. HAVING Filters Groups, ORDER BY Sorts Surviving Groups

```sql
SELECT
    customer_id,
    COUNT(*) AS order_count,
    SUM(total_vnd) AS total_order_value_vnd
FROM orders
GROUP BY customer_id
HAVING COUNT(*) >= 3
ORDER BY total_order_value_vnd DESC, customer_id ASC
LIMIT 2;
```

- `GROUP BY` creates groups per customer.
- `HAVING COUNT(*) >= 3` keeps customers with at least three orders.
- `ORDER BY` sorts the remaining groups.
- `LIMIT 2` takes at most the top two groups.

In the example, two customers qualify: customer 2 then customer 1.

## 15. Top-N per Group: ROW_NUMBER, RANK, and DENSE_RANK

“Get the three newest orders system-wide” differs from “get **the one newest order for each customer**”.

### 15.1. ROW_NUMBER with a Tie-Breaker

PostgreSQL supports window functions:

```sql
WITH ranked_orders AS (
    SELECT
        order_id,
        customer_id,
        created_at,
        total_vnd,
        ROW_NUMBER() OVER (
            PARTITION BY customer_id
            ORDER BY created_at DESC, order_id DESC
        ) AS rn
    FROM orders
)
SELECT
    customer_id, order_id, created_at, total_vnd
FROM ranked_orders
WHERE rn = 1
ORDER BY customer_id ASC;
```

Result on illustrative data:

| customer_id | order_id | Reason |
| ---: | ---: | --- |
| 1 | 1006 | Customer 1's newest order |
| 2 | 1008 | Customer 2's newest order |
| 3 | 1009 | Customer 3's newest order |
| 4 | 1010 | Customer 4's newest order |

`PARTITION BY customer_id` creates partitions for numbering; `ORDER BY created_at DESC, order_id DESC` inside the window identifies the newest row **within each customer**.

**Important note:** `ORDER BY` **inside `OVER (...)`** computes window order/numbering; it **does not guarantee final result row order**. Hence the outer query still includes `ORDER BY customer_id ASC`.

### 15.2. RANK and DENSE_RANK for Tied Rows

When ranking solely by `total_vnd DESC`:

- `ROW_NUMBER()` assigns distinct sequential numbers to every row, even on equal totals.
- `RANK()` gives tied rows the same rank, leaving a **gap** before the next rank.
- `DENSE_RANK()` gives tied rows the same rank, leaving **no gaps** between distinct rank levels.

For example, highest total 450000 gets rank 1; two orders at 350000 get rank 2; the next value 285000 gets rank 4 under `RANK` but rank 3 under `DENSE_RANK`.

```sql
SELECT
    order_id,
    total_vnd,
    RANK() OVER (ORDER BY total_vnd DESC) AS rank_number,
    DENSE_RANK() OVER (ORDER BY total_vnd DESC)
        AS dense_rank_number
FROM orders
ORDER BY total_vnd DESC, order_id DESC;
```

To get the top two **distinct value tiers**, you can use `DENSE_RANK() <= 2`, returning one 450000 order and two 350000 orders. That differs from “take exactly two rows” using `ROW_NUMBER`.

When breaking ties to **pick exactly one row**, add a unique key to `ORDER BY` inside `ROW_NUMBER`. When **keeping all tied rows by total amount**, omit the unique key from the ranking window's `ORDER BY`, since including it would break the tie.

## 16. Sorting Text, Codes, and Timestamps: Beware of Comparison Rules

### 16.1. Numbers vs. Text Representations of Numbers Differ

If IDs are stored as text:

```text
'2', '10', '100'
```

**lexicographic string order** may differ from numeric order: depending on collation, `'10'` can sort before `'2'`. If the meaning is numeric quantities or numeric IDs, use an **appropriate data type** rather than casting in every query.

Illustrative example:

```sql
SELECT value_text
FROM (VALUES ('2'), ('10'), ('100')) AS t(value_text)
ORDER BY value_text COLLATE "C" ASC;
```

Under `"C"` collation, text order is `10, 100, 2`. If a query wants numeric interpretation:

```sql
SELECT value_text
FROM (VALUES ('2'), ('10'), ('100')) AS t(value_text)
ORDER BY value_text::INTEGER ASC;
-- 2, 10, 100
```

**Do not cast carelessly** on real data not guaranteed to be numeric: a value like `'A10'` will fail the cast. Choosing the right data type at design time is better.

### 16.2. Collation and Alphabetical Order

String sort order can depend on **collation**: linguistic rules, case sensitivity, and diacritics. For example, accented Vietnamese names may sort differently from raw character byte order.

Never assume a particular alphabetical order holds across every machine and DBMS. When text ordering must be stable in production:

- Specify an appropriate collation or normalization rule.
- Test with accented names, uppercase, and lowercase.
- Add a unique tie-breaker, because a collation may treat certain strings as equivalent during sorting.
- When upgrading DBMS or collation libraries, assess impacts on sort order and indexes.

### 16.3. Sorting by LOWER(...)

Example:

```sql
SELECT full_name
FROM (
    VALUES ('An'), ('an'), ('Bình'), ('bình')
) AS n(full_name)
ORDER BY LOWER(full_name), full_name;
```

`LOWER(full_name)` reduces case-sensitivity differences yet **does not resolve all accent/diacritic collation rules**. If two rows still tie, a final unique key remains necessary for pagination.

Wrapping a column in a function can affect regular index usage; PostgreSQL may require an appropriate **expression index** if workload demands it.

### 16.4. Timestamps and Time Zones

`TIMESTAMPTZ` can display differently depending on session settings. To view in Vietnam time:

```sql
SELECT
    order_id,
    created_at,
    created_at AT TIME ZONE 'Asia/Ho_Chi_Minh'
        AS created_at_vietnam
FROM orders
ORDER BY created_at DESC, order_id DESC;
```

Sorting by `created_at` preserves **absolute instant order**. If the requirement is “orders by **local business date**”, specify the time zone, date boundary rule, and corresponding expression. Do not merely reformat display strings and assume grouping or daily sorting is right.

## 17. ORDER BY in Subqueries, CTEs, VIEWs, and UNION

### 17.1. Inner ORDER BY Does Not Guarantee Final Order

Consider:

```sql
SELECT q.order_id, q.created_at
FROM (
    SELECT order_id, created_at
    FROM orders
    ORDER BY created_at DESC, order_id DESC
) AS q;
```

Do not rely on an inner subquery's ordering as an ordering contract for the **outer query**. In SQL, to guarantee final output order to callers, put `ORDER BY` at **the outermost result level**.

Clear form:

```sql
SELECT q.order_id, q.created_at
FROM (
    SELECT order_id, created_at
    FROM orders
) AS q
ORDER BY q.created_at DESC, q.order_id DESC;
```

### 17.2. ORDER BY with LIMIT Inside a Subquery Selects a **Top-N Set**

A subquery can use `ORDER BY ... LIMIT` to define **which rows belong to the top-N set**:

```sql
SELECT q.order_id, q.total_vnd
FROM (
    SELECT order_id, total_vnd
    FROM orders
    ORDER BY total_vnd DESC, order_id DESC
    LIMIT 3
) AS q
ORDER BY q.total_vnd ASC, q.order_id ASC;
```

The inner layer picks **the three highest-value orders under a total order**: `1004, 1010, 1009`. The outer layer displays **those three rows** in ascending order of total and ID: `1009, 1010, 1004`.

Therefore distinguish:

- `ORDER BY` **paired with `LIMIT` inside**: decides **which rows are selected**.
- `ORDER BY` **at the outermost level**: decides **final presentation order**.

### 17.3. CTEs and VIEWs Do Not Automatically Guarantee Outer Order

A CTE or view can contain a sorted query, yet consuming queries must not assume final order is inherited. When paginating over a view, place `ORDER BY` along with `LIMIT/OFFSET` on **the paginating query** using an appropriate unique key.

### 17.4. UNION / UNION ALL

When combining multiple sources:

```sql
SELECT order_id, created_at
FROM orders
WHERE status = 'PAID'

UNION ALL

SELECT order_id, created_at
FROM orders
WHERE status = 'PENDING'

ORDER BY created_at DESC, order_id DESC
LIMIT 5;
```

The trailing `ORDER BY` sorts **the combined result**. Here the two status predicates are mutually exclusive so no order appears in both branches; if branches overlap, `UNION ALL` can emit duplicate rows, and `order_id` ceases to be unique in **the merged output**. In that case, re-verify grain/tie-breakers or use `UNION`/disjoint filters if distinct rows are required.

Never rely on individual branch ordering to infer the merged result's order.

## 18. DISTINCT, GROUP BY, and Limiting Results

### 18.1. DISTINCT Does Not Create Ordering

```sql
SELECT DISTINCT customer_id
FROM orders;
```

The query returns distinct customer IDs without **guaranteeing** order.

To sort by ID:

```sql
SELECT DISTINCT customer_id
FROM orders
ORDER BY customer_id ASC;
```

### 18.2. Sorting DISTINCT by Columns Absent from Output

In PostgreSQL, a statement like this is invalid when `ORDER BY created_at` is absent from `SELECT DISTINCT`:

```sql
-- Error example:
SELECT DISTINCT customer_id
FROM orders
ORDER BY created_at DESC;
```

Even setting syntax aside, the question “sort **each distinct customer** by which order's `created_at`?” is **undefined**: each customer can have multiple orders.

You must specify a rule, such as “each customer by **latest** order time”:

```sql
SELECT
    customer_id,
    MAX(created_at) AS last_order_at
FROM orders
GROUP BY customer_id
ORDER BY last_order_at DESC, customer_id ASC;
```

Or “get **exactly one newest order per customer**” using `ROW_NUMBER` as in section 15.

**Core point:** Before achieving a stable order, first define **what each result row represents** and how its sort value is computed.

## 19. Indexes and the Cost of ORDER BY + LIMIT

### 19.1. Without a Matching Sort Index

With many rows, the DBMS may have to gather filtered rows and **sort** them to find top-N. Execution techniques include full sorts, top-N bounded sorts, or other optimizer choices.

Cost depends on:

- Number of rows surviving `WHERE`.
- Number of expressions and data types compared.
- Whether extra non-indexed columns must be fetched.
- Number of rows requested by `LIMIT`.
- Indexes, data distribution, and plan selection.
- Memory, I/O, parallelism, and DBMS version.

`LIMIT 10` does not guarantee fast queries if the DBMS must scan and sort huge amounts of data to identify the first 10 rows.

### 19.2. Indexes Aligned with Filter and Sort Columns

For the newest `PAID` orders list:

```sql
CREATE INDEX idx_orders_status_created_id
ON orders(status, created_at DESC, order_id DESC);
```

Combined with the query:

```sql
SELECT order_id, created_at, total_vnd
FROM orders
WHERE status = 'PAID'
ORDER BY created_at DESC, order_id DESC
LIMIT 20;
```

This index lets the DBMS locate `PAID` orders already in matching order without sorting the entire set, depending on the plan. The index places `status` first because it is an **equality** filter condition, followed by the two sort keys.

A keyset query with the same filter and sort keys can likewise use this index to resume from the cursor position.

**No guarantee:** PostgreSQL may choose another scan if the table is small, statistics differ, or selectivity is low. Indexes also add write and storage overhead.

### 19.3. Sort Directions in Indexes

B-tree indexes can support scanning forward or backward depending on structure and DBMS. With multi-column keys having **mixed directions**, e.g., `created_at DESC, order_id ASC`, specifying matching directions in the index matters more than for single-column sorts.

When designing indexes, examine **the exact chain of `WHERE` and `ORDER BY` predicates**, rather than creating separate single-column indexes and assuming they combine into a composite order.

### 19.4. Inspecting Execution Plans

```sql
EXPLAIN
SELECT order_id, created_at
FROM orders
WHERE status = 'PAID'
ORDER BY created_at DESC, order_id DESC
LIMIT 5;
```

`EXPLAIN` shows the estimated plan. In a test environment with representative load, you can run:

```sql
EXPLAIN (ANALYZE, BUFFERS)
SELECT order_id, created_at
FROM orders
WHERE status = 'PAID'
ORDER BY created_at DESC, order_id DESC
LIMIT 5;
```

`EXPLAIN ANALYZE` **executes the query** to measure it; on write statements, that alters data unless controlled. Here it is a `SELECT`, though environment, load, and privileges should still be respected.

Inspect plans, latency, and I/O costs before concluding an index helps. **A fast query without a total order can still paginate wrong.**

## 20. Pagination in Applications: API Contracts

A list API often accepts requests like:

```text
GET /orders?status=PAID&limit=20&cursor=...
```

The server must define an explicit contract:

| Component | Example | What Must Be Guaranteed |
| --- | --- | --- |
| Filter | `status=PAID` | Kept consistent across pages |
| Order | `created_at DESC, order_id DESC` | Has a unique tie-breaker |
| Limit | `limit=20` | Sensible maximum cap to prevent abuse |
| Cursor | `last_created_at` + `last_order_id` | Matches filter and sort definition |
| Freshness | Live list, may change | Explicitly not a frozen snapshot |
| Authorization | Only orders user may view | Applied before limiting/pagination |
| Has-more signal | Fewer rows than limit, or fetch one extra row | Never infer from an unguaranteed order |

### 20.1. Fetching `limit + 1` to Know Whether a Next Page Exists

If the API wants a “load more” button, a common pattern fetches `page_size + 1` rows:

```sql
SELECT order_id, created_at
FROM orders
WHERE status = 'PAID'
ORDER BY created_at DESC, order_id DESC
LIMIT 4;
```

Suppose the advertised page size is 3. The server returns only **the first three rows**, using the fourth row to tell whether **more rows existed after that page at query time**. The returned cursor is built from **the third returned row**, not the withheld fourth row.

If rows are inserted or deleted afterward, the “has more” state can change. It is a signal for the current snapshot, not an eternal guarantee.

### 20.2. Authorization Filters Must Participate in the Query

If a user may only view orders for `customer_id = 2`:

```sql
SELECT order_id, created_at, total_vnd
FROM orders
WHERE customer_id = 2
ORDER BY created_at DESC, order_id DESC
LIMIT 20;
```

The application must derive `customer_id` from the authenticated user and permitted scope. Never fetch all orders, **paginate first**, and filter permissions in the UI afterward: that breaks page counts and leaks data.

In multi-tenant systems, tenant keys and permissions must participate in queries, indexes, and cursors appropriately. A key unique within a tenant may not be globally unique; when building tie-breakers, check the exact dataset and declared keys.

### 20.3. Do Not Confuse API Ordering with In-Memory JSON Reordering

A response containing an ordered array of orders comes from **the committed `ORDER BY`**. Do not let an ORM, serializer, or UI accidentally re-sort by name, status, or ID if the API advertises “newest” order.

If an API changes sort criteria from `created_at` to `updated_at`, old cursors become invalid; version cursors or reject incompatible ones.

## 21. Common Errors When Sorting and Limiting

| Error | Consequence | Fix |
| --- | --- | --- |
| `LIMIT 10` without `ORDER BY` for “10 newest” | Returns an arbitrary set of 10 rows per plan | Specify `ORDER BY created_at DESC` |
| Sorting by `created_at` with no tie-breaker | Orders with equal timestamps swap positions | Append unique key `order_id` |
| Assuming primary key makes `SELECT` ordered automatically | Observed order is unguaranteed | Explicit `ORDER BY` |
| `LIMIT/OFFSET` on actively inserted/deleted data | Later pages repeat or skip rows | Consider keyset/snapshot per requirement |
| Keyset comparing only `created_at < last_time` | Skips tied-timestamp orders after the cursor | Compare `(created_at, order_id)` together |
| Using `<` for every ORDER BY | Fails for ASC or mixed directions | Build predicate matching each direction |
| Using nullable columns in cursor without NULL handling | Comparisons evaluate to UNKNOWN | Use NOT NULL keys or explicit NULL-group predicates |
| Adding tie-breaker ID into `WITH TIES` | Prevents rows from tying on total amount | Separate `WITH TIES` set from display sort |
| Putting `ORDER BY` inside CTE thinking outer query stays sorted | Outer result has no ordering contract | Put `ORDER BY` on outermost query |
| `ROW_NUMBER() OVER (ORDER BY ...)` then forgetting final sort | Numbered right, yet output order unguaranteed | Add outermost `ORDER BY` |
| `DISTINCT customer_id ORDER BY created_at` | Undefined which customer order supplies sort value | `GROUP BY/MAX` or pick one order per customer |
| Sorting string IDs as numbers | `'10'` can precede `'2'` | Use numeric types; cast carefully |
| Omitting `NULLS FIRST/LAST` | NULLs land unexpectedly across DBMSs | State explicitly when meaningful |
| Changing collation without testing | Name order and cursors can change | Test and version sort contracts |
| `ORDER BY created_at, order_id` after joining multiple lines/order | `order_id` is no longer unique in output | Append line key or aggregate to order grain |
| Creating an index while ignoring query semantics | Fast query still returns wrong data | Fix semantics first, optimize second |
| Treating cutoff timestamp as an immutable snapshot | Backdated/modified rows still alter the set | Use proper snapshot/versioning mechanisms |
| Concatenating user `sort` strings into SQL | Injection risk or out-of-contract sorting | Allowlist sort names and directions |
| Reading from async replica expecting read-your-writes | Can read stale state despite right ORDER BY | Read-your-writes / appropriate sync |

## 22. Practice Exercises

Exercises below use the `orders` table created in section 3, unless noted otherwise.

### Exercise 1 — Three Newest Orders

**Requirement:** Write SQL returning `order_id`, `created_at` of the **three newest orders**, breaking timestamp ties by larger ID first.

**Hint:**

```sql
SELECT order_id, created_at
FROM orders
ORDER BY created_at DESC, order_id DESC
LIMIT 3;
```

Result: `1010, 1009, 1008`.

### Exercise 2 — Largest Totals and Ties

**Requirement:** Write SQL returning the three highest-total orders; when totals tie, larger ID comes first. Predict the IDs.

**Hint:** `ORDER BY total_vnd DESC, order_id DESC LIMIT 3`. Result: `1004, 1010, 1009`.

### Exercise 3 — OFFSET Pagination

With `page_size = 3`, write page 3 in newest-first order with tie-breaker. Predict the returned IDs.

**Hint:**

```sql
SELECT order_id
FROM orders
ORDER BY created_at DESC, order_id DESC
LIMIT 3 OFFSET 6;
```

Result: `1004, 1003, 1002`.

### Exercise 4 — Why Is LIMIT 1 Indeterminate?

Query:

```sql
SELECT order_id
FROM orders
ORDER BY created_at DESC
LIMIT 1;
```

**Question:** Can it return `1009` or `1010`? How do you fix it to always pick one order under a defined rule?

**Hint:** Yes, because both orders share the latest timestamp. Add `order_id DESC` to select `1010`.

### Exercise 5 — Keyset After a Cursor

Page 1 sorted by `created_at DESC, order_id DESC` ends with `1008` at `2026-12-04 10:00:00+07`.

**Requirement:** Write the condition to fetch the next three rows. Why is `created_at < last_time` alone incomplete?

**Hint:** Use `WHERE (created_at,order_id) < (TIMESTAMPTZ '2026-12-04 10:00:00+07',1008)`. Result `1007,1006,1005`; `1007` shares the timestamp yet has a smaller ID than `1008`.

### Exercise 6 — NULLS FIRST and NULLS LAST

Column `shipped_at` is NULL for several orders.

**Requirement:** Write two queries: one putting unshipped orders first, one putting them last; within each group, sort ID ascending.

**Hint:** `ORDER BY shipped_at ASC NULLS FIRST, order_id ASC` and `ORDER BY shipped_at ASC NULLS LAST, order_id ASC`.

### Exercise 7 — Two Directions in Keyset

For `ORDER BY created_at DESC, order_id ASC`, the end-of-page cursor has `created_at = t` and `order_id = x`.

**Question:** Why is `(created_at,order_id) < (t,x)` wrong here? Write the predicate.

**Hint:** Use `created_at < t OR (created_at = t AND order_id > x)`; the second criterion is ASC.

### Exercise 8 — WITH TIES vs. LIMIT

On `orders`, run:

```sql
SELECT order_id, total_vnd
FROM orders
ORDER BY total_vnd DESC
FETCH FIRST 2 ROWS WITH TIES;
```

**Question:** Why can this return three rows? If you add `order_id DESC` to `ORDER BY`, how does the result change?

**Hint:** Two orders share 350000 at the second position, so both are retained. Adding ID to the tie-defining key tuple leaves only two rows selected.

### Exercise 9 — Customer Totals

**Requirement:** Compute total `total_vnd` of `PAID` orders per customer. Sort by total descending, breaking ties by `customer_id ASC`.

**Hint:**

```sql
SELECT customer_id, SUM(total_vnd) AS paid_total_vnd
FROM orders
WHERE status = 'PAID'
GROUP BY customer_id
ORDER BY paid_total_vnd DESC, customer_id ASC;
```

Do not call this metric accounting revenue without accounting/refund rules.

### Exercise 10 — Top One Order per Customer

**Requirement:** Use `ROW_NUMBER` to get each customer's newest order, breaking ties by descending ID, then output sorted by `customer_id ASC`.

**Hint:** Use `PARTITION BY customer_id ORDER BY created_at DESC, order_id DESC` in the window, then filter `rn=1` in the outer query.

### Exercise 11 — Order Inserted Between Two Pages

Page 1 holds `1010,1009,1008`. An order newer than all existing ones is inserted before fetching page 2 with `OFFSET 3`.

**Question:** Why can `1008` repeat? Is adding `order_id` to `ORDER BY` enough to solve it?

**Hint:** List positions shifted by one row. A tie-breaker gives a total order within each snapshot, **not** identical snapshots across time. Consider keyset or result-freezing mechanisms.

### Exercise 12 — Checking Timestamp Expectations

Do these two timestamps represent the exact same absolute instant?

```text
2026-12-01 09:00:00+07
2026-12-01 02:00:00+00
```

**Hint:** Yes. With `TIMESTAMPTZ`, both strings represent the exact same instant, so sorting solely by the timestamp ties them. An ID/secondary key is needed for a total order.

### Exercise 13 — DISTINCT and Ranking Semantics

An analyst wants a list of **distinct customers** ranked by latest order date. They try:

```sql
SELECT DISTINCT customer_id
FROM orders
ORDER BY created_at DESC;
```

**Question:** Why is this invalid in PostgreSQL and semantically undefined? Write the right query.

**Hint:** Each customer has multiple creation timestamps; compute `MAX(created_at)` per customer and sort groups, or select the newest record using a window function. `SELECT DISTINCT` does not choose “each customer's latest order”.

### Exercise 14 — Tie-Breaker After JOIN

Table `order_items(order_id,line_no,product_id)` has two lines for order `1001`. A query joins `orders` and `order_items`, sorting by `created_at DESC, order_id DESC`.

**Question:** Is the order total at the **line-item** grain?

**Hint:** Not yet, because both lines share the same timestamp and `order_id`. Append `line_no` (assuming composite key `(order_id,line_no)` is unique) to order rows deterministically.

### Exercise 15 — Choosing an Appropriate Index

An API frequently runs:

```sql
SELECT order_id, created_at
FROM orders
WHERE status = 'PAID'
ORDER BY created_at DESC, order_id DESC
LIMIT 20;
```

**Requirement:** Propose an index, explain each column's role, and explain how to verify effectiveness.

**Hint:** `CREATE INDEX ... ON orders(status, created_at DESC, order_id DESC)`; inspect `EXPLAIN` or `EXPLAIN (ANALYZE, BUFFERS)` with representative data scale. There is no guarantee the optimizer always picks the index.

### Exercise 16 — Proposing a Load-More API

**Requirement:** Design an API returning 20 newest `PAID` orders per request, with a cursor, a has-more signal, and preventing customers from viewing others' orders.

**Hint:** Enforce authorization + status filters, use `ORDER BY created_at DESC, order_id DESC`, fetch 21 rows to detect a next page, return 20 rows and build the cursor from the 20th sent row. Bind the cursor to filters/direction and never trust client-claimed authorization fields.

## 23. Pre-Production Checklist for ORDER BY + LIMIT

| Self-Check Question | Desired Outcome |
| --- | --- |
| Does the outermost query have `ORDER BY`? | Yes, if users/APIs expect order |
| Is ascending vs. descending explicit for every key? | `ASC`/`DESC` matches requirements |
| Can rows tie on primary sort criteria? | Checked timestamps, totals, statuses |
| Is a unique tie-breaker added at the right grain? | No two output rows share the same sort key tuple |
| Are nullable columns used in sort/cursor? | NULL position and predicates explicitly defined |
| Is collation specified for critical text sorts? | Defined and tested |
| Distinguished “exact N rows” vs. “N with ties”? | Chose `LIMIT` vs. `FETCH ... WITH TIES` properly |
| Can pagination tolerate inserts/deletes/updates while scrolling? | Chose offset/keyset/snapshot per SLA |
| Is the cursor bound to the same filter, sort, and permissions? | Cannot fetch pages from a different query |
| Is there a freshness / read-your-writes contract? | Aligned with primary/replica and user expectations |
| Are suitable indexes and measured metrics available? | Not based on guesswork |
| After `JOIN`, is the tie-breaker still unique? | Verified output row grain |
| Need system-wide top or per-group top? | Used `LIMIT` or window function appropriately |
| Tested adding columns, status changes, and tied timestamps? | Edge cases covered |
| Avoided dynamic SQL from user-supplied sort strings? | Used allowlist and bound values |

## 24. Key Takeaways

- **Without `ORDER BY`, SQL does not guarantee order**. Neither `PRIMARY KEY` nor insertion order substitutes for requesting a sort.
- **`ORDER BY` may create only a partial order**. When rows share sort values, append an appropriate unique key, such as `ORDER BY created_at DESC, order_id DESC`.
- **`LIMIT`, `OFFSET`, and `FETCH` select a slice according to the defined order**. `WITH TIES` can return more than the requested count by keeping rows tied at the boundary.
- **Pagination needs both ordering and a consistency policy**. Offset can duplicate or skip rows when data changes; keyset using the page's final keys prevents shifts from rows inserted before the cursor, yet does not freeze the entire dataset.
- **Stable ordering within a snapshot differs from a stable snapshot across reads**. When fixed data exports are required, use suitable snapshot/versioning mechanisms.
- **Optimize with indexes only after semantics are right**. An index can accelerate `WHERE + ORDER BY + LIMIT`, yet cannot fix an ordering missing a tie-breaker or a flawed filter.

Mastering `ORDER BY`, result limiting, and fully deterministic ordering enables reliable lists, paginated APIs, top-N queries, and reports. This is a foundational step in **DATABASE_FUNDAMENTALS**, linking SQL with the relational model, keys and constraints, transactions, concurrency, indexing, and verifiable data operations.
