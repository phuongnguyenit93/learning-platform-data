# Adding Tie-Breakers for Deterministic Result Order

In SQL, many queries return **the exact right set of rows** yet **do not guarantee the order of those rows**. Even with `ORDER BY`, if multiple rows share the exact same values across all sort columns, the DBMS is still allowed to return tied rows in any order. This matters especially when displaying paginated lists, picking the “latest record”, ranking items, or exporting data to downstream systems.

The usual solution is to append a **tie-breaker** key to the end of the `ORDER BY` list: a column or combination of columns that distinguishes rows that are otherwise equal under business criteria. When the sort columns establish a **total order** over the result rows, page selection and picking a representative row from a group become predictable.

This lesson belongs to **Sorting and Pagination** in Database SQL, using order data as a running example. Queries primarily use PostgreSQL; the core `ORDER BY` syntax and tie-breaker principles apply broadly across relational DBMSs.

## 1. What Does `ORDER BY` Determine?

A `SELECT` query without an `ORDER BY` at the **outermost query level** makes no promise about display order:

```sql
SELECT order_id, placed_at
FROM orders;
```

Even if results happen to print in `order_id` order today, tomorrow the DBMS may choose a different access path or execution plan. Insertion order, primary keys, or physical table order **do not replace** an `ORDER BY` clause.

Adding a sort criterion:

```sql
SELECT order_id, placed_at
FROM orders
ORDER BY placed_at DESC;
```

Here we requested newer timestamps before older ones. However, if two orders share the **same `placed_at`**, this clause still does not say **which order comes first within the tied pair**.

Distinguish three concepts:

| Concept | Meaning | Question |
|---|---|---|
| **Result row set** | Which rows satisfy `FROM`, `JOIN`, `WHERE`, `GROUP BY`, etc. | “Which orders are returned?” |
| **Business criterion order** | Prioritizing time, score, revenue, etc. | “Do newer orders come first?” |
| **Tie-breaker** | How to order rows that tie on business criteria | “If the timestamp is the same, which order comes first?” |

`ORDER BY` can contain multiple expressions:

```sql
ORDER BY placed_at DESC, order_id DESC
```

The database compares `placed_at` first; **only when values tie** does it use `order_id`. Thus, the tie-breaker does not alter the “newer before older” rule; it merely clarifies the order **within each same-timestamp group**.

## 2. Sample Data: Multiple Records Sharing the Same Sort Key

Suppose the `orders` table has primary key `order_id` and the following rows:

| order_id | customer_id | placed_at | total_amount | status |
|---:|---:|---|---:|---|
| 101 | 1 | 2026-07-03 09:00:00 | 250000 | PAID |
| 102 | 2 | 2026-07-03 09:00:00 | 200000 | PAID |
| 103 | 1 | 2026-07-03 09:00:00 | 300000 | PAID |
| 104 | 3 | 2026-07-03 10:30:00 | 150000 | PAID |
| 105 | 2 | 2026-07-02 14:00:00 | 120000 | PAID |
| 106 | 4 | 2026-07-02 14:00:00 | 80000 | CANCELLED |
| 107 | 4 | 2026-07-01 12:00:00 | 200000 | PAID |
| 108 | 5 | 2026-07-01 12:00:00 | 180000 | PAID |
| 109 | 5 | 2026-06-30 08:00:00 | 90000 | PAID |
| 110 | 3 | 2026-07-03 10:30:00 | 160000 | PENDING |

We have tied groups on `placed_at`:

- 10:30 on Jul 3: `104`, `110`.
- 09:00 on Jul 3: `101`, `102`, `103`.
- 14:00 on Jul 2: `105`, `106`.
- 12:00 on Jul 1: `107`, `108`.
- 08:00 on Jun 30: only `109`.

If you run:

```sql
SELECT order_id, placed_at
FROM orders
ORDER BY placed_at DESC;
```

then the **time groups** are ordered, while the order inside each group is **unspecified**. For instance, `101`, `102`, `103` may appear in any permutation because all three share `placed_at = '2026-07-03 09:00:00'`.

On any single run, PostgreSQL still has to print rows in some sequence. Yet **an observed incidental order is not an SQL guarantee**. As data grows, indexes change, statistics update, plans shift, or queries run in parallel, the order of tied rows can change.

## 3. What Is a Tie-Breaker?

A **tie-breaker** is an additional sort expression used to resolve ties among preceding criteria. For example:

```sql
SELECT order_id, placed_at
FROM orders
ORDER BY placed_at DESC, order_id DESC;
```

Here:

1. `placed_at DESC`: newer orders come first.
2. `order_id DESC`: if two orders share the same timestamp, the larger ID comes first.

On the sample dataset, the deterministic order of order IDs is:

```text
110, 104, 103, 102, 101, 106, 105, 108, 107, 109
```

Visualizing the result:

```text
placed_at DESC             order_id DESC within tied group
2026-07-03 10:30:00   ──>  110, 104
2026-07-03 09:00:00   ──>  103, 102, 101
2026-07-02 14:00:00   ──>  106, 105
2026-07-01 12:00:00   ──>  108, 107
2026-06-30 08:00:00   ──>  109
```

Because `order_id` is the **primary key** of the sample table, no two orders share the same `order_id`. Hence the pair `(placed_at, order_id)` can never match across two distinct orders. The `ORDER BY` list establishes a **total order on the order row set** when each result row corresponds to one order.

### 3.1. Choosing a Tie-Breaker According to Business Rules

There is no requirement that you must use `order_id DESC`. Both queries below produce a deterministic order:

```sql
-- Same timestamp, larger ID first.
ORDER BY placed_at DESC, order_id DESC

-- Same timestamp, smaller ID first.
ORDER BY placed_at DESC, order_id ASC
```

What you need to decide is **which rule fits the product or report**. For event streams, a system might pick `(created_at DESC, event_id DESC)`; for a leaderboard, it might pick `(score DESC, participant_id ASC)` if the rule is “on a tied score, smaller participant ID ranks first”.

Do not assume a larger ID always means an event occurred later. Auto-incrementing IDs do not necessarily reflect event order when backfilling data, running concurrent transactions, using UUIDs, or ingesting out-of-order events. Here the ID serves to **break ties**, while the timestamp remains the primary criterion.

### 3.2. A Single Primary Key Suffices When It Uniquely Identifies Every Output Row

If `order_id` is the `PRIMARY KEY` of **each order row**, then:

```sql
ORDER BY total_amount DESC, placed_at DESC, order_id ASC
```

also establishes a total order: amount is compared first, then timestamp, then order ID breaks ties if both preceding attributes match.

However:

```sql
ORDER BY placed_at DESC, customer_id ASC
```

is **not necessarily sufficient**, because one customer can place multiple orders at the same timestamp. `customer_id` is not unique on the orders table, so `(placed_at, customer_id)` can still collide. A tie-breaker must distinguish **actual result rows**, not just “look like an ID”.

### 3.3. A Tie-Breaker Can Be a Composite of Multiple Columns

Not every table has a single-column unique ID. For example, `order_items` has a composite primary key `(order_id, line_no)`:

```sql
SELECT order_id, line_no, quantity
FROM order_items
ORDER BY quantity DESC, order_id ASC, line_no ASC;
```

Here `(order_id, line_no)` is a unique combination; when quantities tie, those two key columns determine the order.

If an added column **is still not unique**, keep appending columns. Ask: “Can two distinct rows have identical values across every `ORDER BY` expression?” If yes, ties still exist.

## 4. Deterministic Order vs. Stability: Know the Difference

A sort key set that distinguishes every row provides **deterministic ordering for a given data state and comparison rules**. It does not mean the list will **never change**.

Suppose at 09:00 you observe:

```text
110, 104, 103, 102, 101, ...
```

Later, the system inserts a new order with a larger `placed_at`; that new order appears at the top when the query runs again. The SQL is still valid and the order is still deterministic; **the underlying dataset changed**, so the positions of older orders shifted.

Therefore:

- **Deterministic order**: given the same set of rows, the same sort-key values, and the same comparison rules, sorting assigns one unambiguous position to each row.
- **Stable view/snapshot**: consecutive reads see the same data state; this depends on transactions, isolation levels, or data versioning strategies.
- **Pagination consistency**: users paging through results do not see duplicates or skipped rows due to data changing between requests; this requires proper pagination design beyond just adding a tie-breaker.

Adding `order_id` to `ORDER BY` resolves **ties within a result set**, rather than freezing the table while other users insert, update, or delete rows.

## 5. Why Missing a Tie-Breaker Causes Pagination Bugs

Suppose a UI shows **3 orders per page**, ordered “newest first”. Two SQL queries:

```sql
-- Page 1, PostgreSQL/MySQL:
SELECT order_id, placed_at
FROM orders
ORDER BY placed_at DESC
LIMIT 3 OFFSET 0;
```

```sql
-- Page 2:
SELECT order_id, placed_at
FROM orders
ORDER BY placed_at DESC
LIMIT 3 OFFSET 3;
```

When sorting only by `placed_at`, the tied group `101`, `102`, `103` sits right across the **page boundary**. The database can execute the two `LIMIT/OFFSET` queries with different plans, ordering those tied rows differently. Consequently, one ID can appear on both pages while another ID is skipped altogether, **even with zero data updates**, because SQL left their relative order unspecified.

### 5.1. Adding a Tie-Breaker to Every Page Query

```sql
-- Page 1.
SELECT order_id, placed_at
FROM orders
ORDER BY placed_at DESC, order_id DESC
LIMIT 3 OFFSET 0;
```

Result:

| Position | order_id |
|---:|---:|
| 1 | 110 |
| 2 | 104 |
| 3 | 103 |

Page 2:

```sql
SELECT order_id, placed_at
FROM orders
ORDER BY placed_at DESC, order_id DESC
LIMIT 3 OFFSET 3;
```

| Position | order_id |
|---:|---:|
| 4 | 102 |
| 5 | 101 |
| 6 | 106 |

Page 3 will be `105`, `108`, `107`; page 4 will be `109`. As long as **the dataset does not change between reads**, no two rows swap positions due to ties, because the two sort expressions distinguish every order.

### 5.2. Row-Limiting Syntax Varies by DBMS

`LIMIT ... OFFSET ...` is common in PostgreSQL, MySQL, and SQLite. Standard SQL uses `OFFSET ... ROWS FETCH NEXT ... ROWS ONLY`; SQL Server commonly uses `ORDER BY ... OFFSET ... ROWS FETCH NEXT ... ROWS ONLY`. In this lesson, the principle does not depend on how rows are limited:

```sql
-- Standard syntax example (widely supported):
SELECT order_id, placed_at
FROM orders
ORDER BY placed_at DESC, order_id DESC
OFFSET 3 ROWS FETCH NEXT 3 ROWS ONLY;
```

The core requirement is that `ORDER BY` specifies all criteria completely **before slicing a subset of results**.

### 5.3. `OFFSET` Is Still Affected When Data Changes

Suppose a user loads page 1 at time A. Before loading page 2, a new order is inserted at the top of the list. Even though `ORDER BY placed_at DESC, order_id DESC` is completely deterministic, `OFFSET 3` on the updated dataset skips the **new top three rows**. A row previously on page 1 can be pushed down to page 2 and reappear; conversely, if a row near the top is deleted, the user can skip a row.

A tie-breaker handles **the order of existing rows**. To paginate while data is continuously changing, consider **keyset/cursor pagination** (*keyset/cursor pagination*) or a data-versioning/snapshot mechanism when business rules demand it.

## 6. Keyset Pagination: Using the Entire Sort Key Tuple

In keyset pagination, you record **the sort-key values of the last row on the previous page**, then request that the next page return only rows **strictly after those values**. This avoids counting how many rows sit ahead of the cursor.

With the ordering:

```sql
ORDER BY placed_at DESC, order_id DESC
```

the first page:

```sql
SELECT order_id, placed_at
FROM orders
ORDER BY placed_at DESC, order_id DESC
LIMIT 3;
```

Returns `110`, `104`, `103`. The last row is `103` with `placed_at = '2026-07-03 09:00:00'`.

The next page must receive both the **timestamp** and the **order ID**:

```sql
SELECT order_id, placed_at
FROM orders
WHERE placed_at < TIMESTAMP '2026-07-03 09:00:00'
   OR (
       placed_at = TIMESTAMP '2026-07-03 09:00:00'
       AND order_id < 103
   )
ORDER BY placed_at DESC, order_id DESC
LIMIT 3;
```

Result: `102`, `101`, `106`. If the condition were only `placed_at < '2026-07-03 09:00:00'`, both `102` and `101` would be skipped because they share the same timestamp as the previous page's last row. The tie-breaker therefore **both establishes deterministic order and must be included in the cursor**.

### 6.1. Explaining the “After the Cursor” Condition

With `DESC, DESC`, a row comes after the previous page's last row when:

1. `placed_at` is **less than** the previous page's last timestamp; or
2. `placed_at` **equals** that timestamp, while `order_id` is **less than** the previous page's last ID.

```text
Page 1                       End of Page 1
110, 104, 103                (2026-07-03 09:00, 103)
           │
           ▼
Next page evaluates only keys coming after:
102, 101, 106, 105, 108, 107, 109
```

In PostgreSQL, when types are non-`NULL` and both columns sort `DESC`, you can write this concisely with a row-value comparison:

```sql
SELECT order_id, placed_at
FROM orders
WHERE (placed_at, order_id)
      < (TIMESTAMP '2026-07-03 09:00:00', 103)
ORDER BY placed_at DESC, order_id DESC
LIMIT 3;
```

The row expression `(placed_at, order_id)` is compared lexicographically from left to right. This is concise, though support and optimizer handling of row-value comparisons vary across DBMSs. Explicit `OR` conditions are often easier to apply when learning the mechanics or writing cross-platform SQL.

### 6.2. If Two Sort Directions Differ, the Condition Must Change

Suppose competition results are sorted:

```sql
ORDER BY score DESC, participant_id ASC
```

Higher score comes first; on a tied score, smaller ID comes first. After cursor `(last_score, last_participant_id)`, the condition must be:

```sql
-- Illustrative application placeholder, not standard SQL literal:
WHERE score < :last_score
   OR (
       score = :last_score
       AND participant_id > :last_participant_id
   )
ORDER BY score DESC, participant_id ASC
```

The comparison operator on the tie-breaker flips to `>` because `participant_id` sorts **ascending**. Never mechanically use `<` on every component simply because the primary column is `DESC`.

### 6.3. What Should a Production Cursor Contain?

In real applications, a cursor needs enough information to reconstruct the sort condition:

- Values for **every `ORDER BY` expression needed** to break ties, such as `placed_at` and `order_id`.
- Active sort rules: `ASC`/`DESC`, `NULL` rules, timezone/data types, and filters if relevant.
- When required, a data version token or snapshot boundary to guarantee a consistent read scope.

A cursor can be encoded into an opaque server-generated string. Encoding alone does not protect against tampering; the API must validate cursor values, enforce bounds, and bind the cursor to the matching filter and sort configuration.

### 6.4. Keyset Alone Does Not Solve Every Concurrent Update

Keyset pagination usually prevents page-drift bugs when **rows are inserted or deleted ahead of the cursor**, but it has limits:

- If `placed_at` or another sort key is **updated**, a row can move from behind the cursor to ahead of it or vice versa, making multi-page reading inconsistent.
- New rows whose keys fall **ahead of the cursor** normally do not appear on subsequent pages of an in-progress browsing session.
- If you must read **an exact snapshot** across multiple requests, you also need an immutable data strategy, snapshot/versioning, or carefully designed transactions and isolation levels.

In other words, a tie-breaker key set is **necessary** for correctly ordered pagination, while consistency under concurrent writes is an additional concern.

## 7. `NULL`: Sort Keys Can Have Missing Values

In real data, columns like `published_at` or `last_seen_at` can contain `NULL`. Two rows that both have `NULL` on the primary criterion also need a tie-breaker if you want a deterministic order.

PostgreSQL example:

```sql
SELECT article_id, published_at
FROM articles
ORDER BY published_at DESC NULLS LAST, article_id DESC;
```

Here:

1. Articles with a publication time sort newest to oldest.
2. Unpublished articles (`published_at IS NULL`) appear **at the end**.
3. Within a group sharing the same timestamp or sharing `NULL`, `article_id DESC` breaks ties.

`NULLS FIRST` and `NULLS LAST` exist in PostgreSQL and several other systems, though not with identical syntax on every platform. Where unsupported, you can express `NULL` placement with a `CASE` expression:

```sql
SELECT article_id, published_at
FROM articles
ORDER BY
    CASE WHEN published_at IS NULL THEN 1 ELSE 0 END ASC,
    published_at DESC,
    article_id DESC;
```

The example assumes `article_id` is unique and non-`NULL`. If you want keyset pagination across the boundary between the timestamp group and the `NULL` group, the “after cursor” predicate must **handle `NULL` explicitly**; you cannot simply reuse `(published_at, article_id) < (...)` because ordinary comparisons with `NULL` return `UNKNOWN`.

Consequently, when designing keyset pagination, non-`NULL` sort keys keep predicates much simpler. For optional columns, define the `NULL` rule upfront and test the boundary between both groups.

## 8. Multi-Column Ordering: Uniqueness Is What Decides Determinism

The number of columns in `ORDER BY` does not determine whether the order is deterministic. For example:

```sql
ORDER BY status ASC, total_amount DESC, placed_at DESC
```

has three criteria, yet two orders can still share the same `status`, `total_amount`, and `placed_at`. When one row per order is desired, append a unique key:

```sql
ORDER BY status ASC, total_amount DESC, placed_at DESC, order_id ASC
```

The tie-breaker is typically placed **last** so it never overrides business priorities. A quick logical check:

> Given any two distinct result rows, is there at least one `ORDER BY` expression that distinguishes them?

If the answer is “no”, ties remain. If the final key is a unique primary key for each result row, the answer is generally “yes”.

### 8.1. Do Not Assume Timestamp Columns Have Enough Resolution

Two events can share the exact same `created_at` because:

- An application assigns one timestamp to an entire batch.
- The column stores seconds while multiple transactions happen within the same second.
- The database rounds or truncates timestamp precision.
- Data is re-imported with identical original timestamps.

Even microsecond or nanosecond timestamps are not **unique keys by guarantee**. A tie-breaker whose uniqueness is declared and enforced by schema constraints is far safer.

### 8.2. Tie-Breaker Keys Differ from Grouping Keys

A key may work well for grouping yet fall short of distinguishing individual rows. For instance, `customer_id` groups orders by customer; however, a single customer has many orders. `ORDER BY customer_id, placed_at` can still tie on orders from the same customer at the same timestamp. Add `order_id` when the output is **one row per order**.

Conversely, after `GROUP BY customer_id`, each output row represents **one customer**, so `customer_id` can now distinguish the groups. Always identify the **granularity of the result** before selecting a tie-breaker.

## 9. With `JOIN`s, a Single Table's Unique Key May Not Suffice

Suppose an order has multiple line items in `order_items`. Query:

```sql
SELECT o.order_id, i.item_id, i.quantity
FROM orders AS o
JOIN order_items AS i ON i.order_id = o.order_id
ORDER BY o.placed_at DESC, o.order_id DESC;
```

After a one-to-many `JOIN`, **each order can appear across multiple rows**. Two item rows belonging to the same order share `o.placed_at` and `o.order_id`, leaving their relative order unspecified. If `item_id` uniquely identifies each line item, append it:

```sql
SELECT o.order_id, i.item_id, i.quantity
FROM orders AS o
JOIN order_items AS i ON i.order_id = o.order_id
ORDER BY o.placed_at DESC, o.order_id DESC, i.item_id ASC;
```

This illustrates a general rule: **a tie-breaker must be unique at the final granularity of the query**. After a `JOIN`, a key that was unique in the parent table can repeat across multiple result rows.

### 9.1. To Paginate Orders, Do Not Accidentally Paginate Line Items

If the requirement is “three **orders** per page”, select the three orders in a subquery or CTE first, then fetch their line items:

```sql
WITH page_orders AS (
    SELECT order_id, placed_at
    FROM orders
    ORDER BY placed_at DESC, order_id DESC
    LIMIT 3
)
SELECT
    p.order_id,
    p.placed_at,
    i.item_id,
    i.quantity
FROM page_orders AS p
LEFT JOIN order_items AS i ON i.order_id = p.order_id
ORDER BY p.placed_at DESC, p.order_id DESC, i.item_id ASC;
```

This query may return **more than three rows** when orders have multiple items; that is correct if the goal is **three orders** along with all of their line items. The outer `ORDER BY` is still required so the presentation order after the `JOIN` is well-defined.

This example assumes `order_items(item_id, order_id, quantity)` exists, with `item_id` identifying a line item. Depending on your schema design, the line-item key might be a composite `(order_id, line_no)` instead of `item_id`.

## 10. When `GROUP BY` or `DISTINCT` Changes Granularity

### 10.1. Ordering Groups by Aggregate Values

Requirement: “Order customers by their latest order time, newest first. If tied on timestamp, smaller customer ID first.”

```sql
SELECT
    customer_id,
    MAX(placed_at) AS latest_order_at,
    COUNT(*) AS order_count
FROM orders
GROUP BY customer_id
ORDER BY latest_order_at DESC, customer_id ASC;
```

Because each group returns **one row per `customer_id`**, `customer_id` serves as a valid unique tie-breaker here. You cannot add `order_id` directly to `ORDER BY` because a group can span many `order_id`s; under aggregation, pick expressions defined **per group**.

### 10.2. `DISTINCT` and Tie-Breakers

```sql
SELECT DISTINCT status
FROM orders
ORDER BY status ASC;
```

Each output row is **one distinct status**, so `status` alone suffices to distinguish every result row here. If the requirement is “exactly one row per customer”, specify which row represents the customer: latest order, highest amount, or customer-level aggregate. Never sprinkle `DISTINCT` just to hide duplicate rows produced by a `JOIN` without defining granularity.

Some DBMSs restrict `ORDER BY` expressions in `DISTINCT` queries. The clean solution is to identify the output columns and unique key at the **deduplicated granularity**, rather than blindly adding base-table keys to every `DISTINCT` query.

## 11. Tie-Breakers in `ROW_NUMBER()`, `RANK()`, and Picking Representative Rows

Tie-breakers matter not only for pagination, but also in **window functions** (*window functions*) and selecting a “best single row”.

### 11.1. `ROW_NUMBER()` Needs Sufficiently Granular Ordering

Suppose you want to number all orders from newest to oldest:

```sql
SELECT
    order_id,
    placed_at,
    ROW_NUMBER() OVER (
        ORDER BY placed_at DESC, order_id DESC
    ) AS row_no
FROM orders
ORDER BY placed_at DESC, order_id DESC;
```

`ROW_NUMBER()` assigns numbers 1, 2, 3... following the rule in `OVER`. If `OVER (ORDER BY placed_at DESC)` had only the timestamp column, orders sharing a timestamp could receive different row numbers across executions due to the lack of a tie-breaker.

Note: `ORDER BY` **inside `OVER`** computes the window function values; it **does not replace** an outer `ORDER BY` if you want the returned rows displayed in that order.

### 11.2. “Latest Order for Each Customer”

This requirement asks for **one row per customer**. You can partition `ROW_NUMBER()` by group:

```sql
WITH ranked_orders AS (
    SELECT
        order_id,
        customer_id,
        placed_at,
        ROW_NUMBER() OVER (
            PARTITION BY customer_id
            ORDER BY placed_at DESC, order_id DESC
        ) AS rn
    FROM orders
)
SELECT customer_id, order_id, placed_at
FROM ranked_orders
WHERE rn = 1
ORDER BY customer_id ASC;
```

In the sample data, the selected orders per customer are:

| customer_id | latest order_id |
|---:|---:|
| 1 | 103 |
| 2 | 102 |
| 3 | 110 |
| 4 | 106 |
| 5 | 108 |

Customer 1 has two orders `101` and `103` at the exact same timestamp; thanks to `order_id DESC`, **103** is chosen consistently per the stated rule. Without a tie-breaker, `WHERE rn = 1` still returns one row, yet **gives no guarantee which row is chosen** on a tie.

### 11.3. Distinguishing Deterministic Numbering from Preserving Ties

Suppose two participants have the **exact same score**:

- `ROW_NUMBER() OVER (ORDER BY score DESC, participant_id ASC)` produces a **one-to-one sequence**, giving one person 1 and the other 2.
- `RANK() OVER (ORDER BY score DESC)` allows both people to share **rank 1** when scores tie.
- `DENSE_RANK() OVER (ORDER BY score DESC)` also gives both rank 1, differing from `RANK` in the subsequent rank number.

If **business rules must recognize ties**, adding `participant_id` directly inside `RANK()`'s `ORDER BY` makes two tied-score participants with different IDs **no longer tie under the function's definition**. That changes **ranking semantics**, not just display polish.

Instead, you can write:

```sql
SELECT
    participant_id,
    score,
    RANK() OVER (ORDER BY score DESC) AS competition_rank
FROM participants
ORDER BY score DESC, participant_id ASC;
```

`RANK()` uses **score** to assign shared ranks, while the outer `ORDER BY` adds **ID** to display tied participants in a deterministic order. Separate “needing deterministic row display order” from “whether business ranking should break ties”.

## 12. String Ordering, Collation, and Normalization Expressions

A unique tie-breaker can be an ID, yet earlier ordering still depends on how values compare:

```sql
SELECT customer_id, full_name
FROM customers
ORDER BY full_name ASC, customer_id ASC;
```

In this query, `customer_id` ensures two people with identical names appear in a deterministic order. However, the order between **different** names depends on the database or expression collation: case sensitivity, accented Vietnamese characters, or special symbols can sort differently across two systems.

Thus, a deterministic order **within one environment** does not guarantee identical order across environments with different collations. If reports require a specific language ordering, specify the appropriate collation and verify how it treats linguistically equivalent strings.

Example of case-insensitive sorting:

```sql
SELECT customer_id, full_name
FROM customers
ORDER BY LOWER(full_name) ASC, customer_id ASC;
```

`LOWER` can cause names differing only in capitalization to tie on the first criterion. `customer_id` breaks those ties. Calling `LOWER` on a column can also affect normal index usage, so evaluate collation or expression index options when filtering or sorting this way frequently.

### 12.1. `ORDER BY` Does Not Mean “Always Return the Exact Same Rows as Before”

If rows change, collations change, query parameters differ, or sort keys get updated, display order legitimately changes. The goal is **a clear rule that distinguishes every row**, so queries given the same input and comparison semantics produce the same logical order.

### 12.2. Avoid Positional `ORDER BY` in Important Queries

Some engines allow:

```sql
SELECT order_id, placed_at
FROM orders
ORDER BY 2 DESC, 1 DESC;
```

This sorts by the second then first column in the `SELECT` list, yet breaks easily if output columns are reordered. Writing `ORDER BY placed_at DESC, order_id DESC` is self-documenting and far safer when editing reports.

`ORDER BY RANDOM()` in PostgreSQL (or an equivalent random function) intentionally produces a changing order; that is the opposite of deterministic results. Never use random ordering for pagination that must traverse every row without duplicates or omissions.

## 13. Choosing Safe, Practical Tie-Breakers

A good tie-breaker candidate usually has these traits:

1. **Unique** per row at the result granularity; prefer a primary key or `UNIQUE` key with appropriate `NOT NULL` rules.
2. **Stable** across multi-page reads. Avoid picking a frequently updated column as the final key when a better option exists.
3. **Unambiguous comparison type**; avoid fragile string concatenation or implicit type casts.
4. **Preserves business priority**; place the tie-breaker at the end of `ORDER BY`.
5. **Included in cursor queries** when using keyset pagination. Applications can keep the ID in internal cursor metadata even if the UI hides the ID column.

| Result type | Business sort keys | Practical tie-breaker |
|---|---|---|
| One row per order | `placed_at DESC` | `order_id DESC` |
| One row per product | `price ASC, rating DESC` | `product_id ASC` |
| One row per event | `occurred_at DESC` | `event_id DESC` |
| One row per customer after `GROUP BY customer_id` | `SUM(total_amount) DESC` | `customer_id ASC` |
| One row per line item after `JOIN` | `order_placed_at DESC, order_id DESC` | `item_id ASC` or composite line-item key |
| One row per leaderboard participant | `score DESC` | `participant_id ASC` for display; omit from rank function if ties must be kept |

### 13.1. `UNIQUE` Keys Must Account for `NULL`

In many DBMSs, a `UNIQUE` constraint can allow multiple rows with `NULL` in that column, depending on `NULL` handling rules and version. Therefore, for a column to truly break all ties, check **uniqueness on the result data** and `NULL` handling. A non-`NULL` primary key is usually simpler.

### 13.2. Tie-Breakers Do Not Have to Be Displayed

A UI might display only user names and scores:

```sql
SELECT display_name, score
FROM participants
ORDER BY score DESC, participant_id ASC;
```

In regular queries without `DISTINCT` or aggregation, sort expressions do not need to appear in `SELECT` on many DBMSs. Thus the ID can order rows without appearing on screen. When building cursor-based pagination APIs, however, the server still needs the full key set to construct and validate next-page cursors.

## 14. Optimizing `ORDER BY` with Tie-Breakers

Adding a tie-breaker also affects how the database sorts and limits results:

```sql
SELECT order_id, placed_at
FROM orders
ORDER BY placed_at DESC, order_id DESC
LIMIT 20;
```

On large tables, an index matching the sort keys can let the database read the top rows without sorting the entire table:

```sql
-- PostgreSQL, structural example:
CREATE INDEX idx_orders_page_order
ON orders (placed_at DESC, order_id DESC);
```

A B-tree index supports reading in key order, though the optimizer also considers `WHERE` filters, returned row counts, access paths, and statistics. Not every `ORDER BY` query warrants a dedicated index.

With keyset pagination, the condition:

```sql
WHERE placed_at < :last_placed_at
   OR (placed_at = :last_placed_at AND order_id < :last_order_id)
ORDER BY placed_at DESC, order_id DESC
```

can align with the same index key layout. In PostgreSQL, the row-value comparison `(placed_at, order_id) < (...)` can also be leveraged effectively by the optimizer in certain cases. Inspect the actual execution plan with `EXPLAIN`/`EXPLAIN ANALYZE` when tuning.

**Correct determinism comes first; performance optimization follows.** Never remove a tie-breaker simply because a test query ran faster without it if production needs consistent pagination.

## 15. An API Pagination Implementation Example

Suppose endpoint `GET /orders` accepts `pageSize` and `cursor`. The application defines:

- Orders sorted by `(placed_at DESC, order_id DESC)`.
- `pageSize` clamped to a valid server-enforced range.
- First page has no `cursor`.
- Subsequent pages extract `last_placed_at` and `last_order_id` from **the last row of the previous page**, after validating the cursor.

**First page**:

```sql
SELECT order_id, placed_at, total_amount
FROM orders
ORDER BY placed_at DESC, order_id DESC
LIMIT :page_size;
```

**Subsequent page**:

```sql
SELECT order_id, placed_at, total_amount
FROM orders
WHERE placed_at < :last_placed_at
   OR (
       placed_at = :last_placed_at
       AND order_id < :last_order_id
   )
ORDER BY placed_at DESC, order_id DESC
LIMIT :page_size;
```

Symbols like `:page_size`, `:last_placed_at`, and `:last_order_id` are illustrative named-parameter placeholders used by some tools or frameworks; they are not literal SQL accepted verbatim by every database. In application code, bind them through your driver with proper `TIMESTAMP`/`INTEGER` types.

If the API supports `status=PAID` or customer search filters, those filters must be applied **consistently on every page**. A cursor generated for `status=PAID` should never be reused on `status=PENDING`, as the dataset and traversal order differ.

To check whether a next page exists, a common pattern fetches up to `pageSize + 1` rows and returns the first `pageSize` rows; the extra row reveals whether more data existed beyond the current page at query time. Be careful to construct the cursor from **the last row actually returned to the user**, not from the lookahead extra row.

`OFFSET` still fits small, rarely changing datasets or UIs that must jump directly to page N. Keyset pagination shines when traversing deep pages in large sets or when new rows arrive continuously. Either way, **the tie-breaker remains the foundation of deterministic order**.

## 16. Common Mistakes Table

| Symptom | Cause | Fix |
|---|---|---|
| Same timestamp, yet rows swap across runs | `ORDER BY placed_at` leaves ties unbroken | Add a unique key such as `order_id` |
| Same ID appears on two pages even with static data | Two `LIMIT/OFFSET` queries order tied rows differently | Use a single `ORDER BY` giving a total order across all pages |
| Duplicates/skips appear despite `ORDER BY ... id` when new orders arrive | `OFFSET` shifts positions when dataset changes | Consider keyset or snapshot based on business needs |
| Keyset cursor stores only timestamp | Skips other rows sharing the previous page's last timestamp | Store the complete sort key tuple in the cursor |
| Sorting `score DESC, id ASC` but cursor uses `id < last_id` | Wrong comparison direction on the tie-breaker | With `id ASC`, subsequent tied-score rows require `id > last_id` |
| Adding ID to `RANK() OVER` stops tied scores from sharing a rank | Changed the business ranking definition | Rank by score; use ID in outer `ORDER BY` for display order |
| `ORDER BY o.order_id` still has ambiguous rows after `JOIN` | One order has multiple line items | Use a unique key at the post-`JOIN` row granularity |
| `ORDER BY` in CTE with none on the outer query | Outer result is not guaranteed to preserve that order | Place `ORDER BY` on the final query |
| `NULL` jumps to top/bottom across environments | Different default `NULL` sorting rules | Specify `NULLS FIRST/LAST` or use a `CASE` expression |
| Vietnamese names shift order across environments | Different collations | Choose and test the required collation |
| Selecting `ROW_NUMBER() = 1` without a tie-breaker | Tied rows have no deterministic representative rule | Add a tie-breaker inside the window `ORDER BY` |

## 17. Practicing on PostgreSQL

To run the examples yourself, create a **temporary** table with sample data. The script below uses `pagination_lab_orders` to avoid colliding with any real `orders` table in a project.

```sql
CREATE TEMP TABLE pagination_lab_orders (
    order_id INTEGER PRIMARY KEY,
    customer_id INTEGER NOT NULL,
    placed_at TIMESTAMP NOT NULL,
    total_amount NUMERIC(12, 2) NOT NULL,
    status VARCHAR(20) NOT NULL
);

INSERT INTO pagination_lab_orders
    (order_id, customer_id, placed_at, total_amount, status)
VALUES
    (101, 1, TIMESTAMP '2026-07-03 09:00:00', 250000, 'PAID'),
    (102, 2, TIMESTAMP '2026-07-03 09:00:00', 200000, 'PAID'),
    (103, 1, TIMESTAMP '2026-07-03 09:00:00', 300000, 'PAID'),
    (104, 3, TIMESTAMP '2026-07-03 10:30:00', 150000, 'PAID'),
    (105, 2, TIMESTAMP '2026-07-02 14:00:00', 120000, 'PAID'),
    (106, 4, TIMESTAMP '2026-07-02 14:00:00',  80000, 'CANCELLED'),
    (107, 4, TIMESTAMP '2026-07-01 12:00:00', 200000, 'PAID'),
    (108, 5, TIMESTAMP '2026-07-01 12:00:00', 180000, 'PAID'),
    (109, 5, TIMESTAMP '2026-06-30 08:00:00',  90000, 'PAID'),
    (110, 3, TIMESTAMP '2026-07-03 10:30:00', 160000, 'PENDING');
```

Because it is a temporary table, it disappears when the PostgreSQL session closes. If you rerun the script in the same connection, open a new session or pick a different table name. Other SQL snippets in this lesson use `orders` for generic illustration; when testing against the practice table, replace `orders` with `pagination_lab_orders`.

### 17.1. Querying All Results with a Tie-Breaker

```sql
SELECT order_id, placed_at
FROM pagination_lab_orders
ORDER BY placed_at DESC, order_id DESC;
```

Resulting order IDs:

```text
110, 104, 103, 102, 101, 106, 105, 108, 107, 109
```

### 17.2. Two Consecutive Pages Using `OFFSET`

```sql
-- Page 1: 110, 104, 103.
SELECT order_id, placed_at
FROM pagination_lab_orders
ORDER BY placed_at DESC, order_id DESC
LIMIT 3 OFFSET 0;

-- Page 2: 102, 101, 106.
SELECT order_id, placed_at
FROM pagination_lab_orders
ORDER BY placed_at DESC, order_id DESC
LIMIT 3 OFFSET 3;
```

### 17.3. Second Page Using Keyset Pagination

```sql
-- Assume the first page ended at order 103.
SELECT order_id, placed_at
FROM pagination_lab_orders
WHERE placed_at < TIMESTAMP '2026-07-03 09:00:00'
   OR (
       placed_at = TIMESTAMP '2026-07-03 09:00:00'
       AND order_id < 103
   )
ORDER BY placed_at DESC, order_id DESC
LIMIT 3;
-- 102, 101, 106.
```

### 17.4. Selecting the Latest Order per Customer

```sql
WITH ranked_orders AS (
    SELECT
        order_id,
        customer_id,
        placed_at,
        ROW_NUMBER() OVER (
            PARTITION BY customer_id
            ORDER BY placed_at DESC, order_id DESC
        ) AS rn
    FROM pagination_lab_orders
)
SELECT customer_id, order_id, placed_at
FROM ranked_orders
WHERE rn = 1
ORDER BY customer_id;
-- Customers 1..5 get orders 103, 102, 110, 106, 108 respectively.
```

## 18. Practice Exercises

Use the data in `pagination_lab_orders`. Before writing each query, identify: **what one result row represents; which columns can tie; which column or combination uniquely distinguishes all rows**.

### Exercise 1 — Full Deterministic Order

Fetch all orders, sorted by `total_amount` descending. If amounts tie, prefer newer `placed_at`. If still tied, smaller `order_id` first. Write the `ORDER BY` and explain why the key set distinguishes every order.

### Exercise 2 — Third Page

With ordering `(placed_at DESC, order_id DESC)` and `LIMIT 3`, which order IDs appear on page 3 (`OFFSET 6`)? If using keyset pagination, which row's keys are needed to fetch page 3?

### Exercise 3 — Fixing a Cursor Missing a Key

Someone wrote a next-page query:

```sql
SELECT order_id, placed_at
FROM pagination_lab_orders
WHERE placed_at < TIMESTAMP '2026-07-03 09:00:00'
ORDER BY placed_at DESC, order_id DESC
LIMIT 3;
```

Suppose the previous page ended at order `103`. Which orders does the query above miss? Rewrite the condition so same-timestamp rows are not dropped.

### Exercise 4 — Breaking Ties Across a `JOIN`

Suppose `order_items` can hold multiple items per order and has primary key `(order_id, line_no)`. If the result is **one row per item**, why is `ORDER BY o.placed_at DESC, o.order_id DESC` insufficient? Write the additional sort key.

### Exercise 5 — Ranking and Ties

Two participants have a score of 95 but different IDs. If the business rule wants them to **share the same rank**, should you use `RANK() OVER (ORDER BY score DESC, participant_id ASC)` or `RANK() OVER (ORDER BY score DESC)`? How do you display the two participants in ID order while keeping their shared rank?

### Exercise 6 — Data Changing Between Two Pages

Explain why duplicate rows can still occur across two `OFFSET` page loads even with `ORDER BY placed_at DESC, order_id DESC`. Give one scenario where keyset pagination mitigates the issue, and one scenario where keyset still needs an additional strategy.

### Exercise 7 — `NULL` in the Primary Criterion

Assume `articles(article_id PRIMARY KEY, published_at TIMESTAMPTZ NULL)`. Write the PostgreSQL ordering for “published articles first, newest first; unpublished articles at the end of the list; articles with identical timestamps sorted by ascending ID”.

<details>
<summary>Solution hints</summary>

**Exercise 1:**

```sql
SELECT order_id, total_amount, placed_at
FROM pagination_lab_orders
ORDER BY total_amount DESC, placed_at DESC, order_id ASC;
```

`order_id` is the primary key and sits last in the sort list, distinguishing rows that tie on amount and timestamp.

**Exercise 2:** Page three is `105`, `108`, `107`. To fetch page three with keyset pagination, you need the cursor from **the last row of page two**, namely `(2026-07-02 14:00:00, 106)`:

```sql
SELECT order_id
FROM pagination_lab_orders
WHERE placed_at < TIMESTAMP '2026-07-02 14:00:00'
   OR (
       placed_at = TIMESTAMP '2026-07-02 14:00:00'
       AND order_id < 106
   )
ORDER BY placed_at DESC, order_id DESC
LIMIT 3;
```

**Exercise 3:** Misses `102` and `101` because they share the same timestamp as `103`. Add:

```sql
WHERE placed_at < TIMESTAMP '2026-07-03 09:00:00'
   OR (
       placed_at = TIMESTAMP '2026-07-03 09:00:00'
       AND order_id < 103
   )
```

**Exercise 4:** After the `JOIN`, multiple rows share the same order ID; append `i.line_no` to break ties:

```sql
ORDER BY o.placed_at DESC, o.order_id DESC, i.line_no ASC
```

With one row per `(order_id,line_no)`, this combination creates a deterministic order.

**Exercise 5:** Use `RANK() OVER (ORDER BY score DESC)` to tie on score, and `ORDER BY score DESC, participant_id ASC` **in the outer query** to display ascending IDs within tied-score groups.

**Exercise 6:** For instance, a new order is inserted at the top between loading page 1 and page 2, causing page 2's `OFFSET` to shift and potentially repeat an already-seen row. Keyset continues **after the previous page's last key tuple**, so it is not shifted merely by new rows inserted ahead of it. However, if an order's `placed_at` is updated across the cursor boundary, keyset still does not guarantee a fixed snapshot.

**Exercise 7:**

```sql
SELECT article_id, published_at
FROM articles
ORDER BY published_at DESC NULLS LAST, article_id ASC;
```

</details>

## 19. Rules to Remember

**`ORDER BY` only makes ordering deterministic to the extent its expressions distinguish rows.** If two rows match across every active expression, SQL makes no promise which appears first. Therefore, when paginating, applying `LIMIT`, picking a single record with `ROW_NUMBER()`, or exporting ordered lists, add a **unique tie-breaker at the result's granularity**, usually a primary key or composite key.

For one row per order:

```sql
ORDER BY placed_at DESC, order_id DESC
```

is an intuitive pattern: timestamp sets priority, and ID breaks timestamp ties. With **keyset pagination**, the cursor must hold the **complete key tuple**, and the next-page predicate must follow each component's `ASC`/`DESC` direction. With **OFFSET**, a tie-breaker prevents arbitrary tie ordering, yet **does not lock data across page loads**. When truly consistent results are needed under continuous writes, pair it with snapshots or an appropriate pagination design.

Choosing tie-breakers based on **output granularity, uniqueness, and business rules** makes SQL results easy to explain, straightforward to verify, and far less prone to duplicates or gaps as users browse across pages.
