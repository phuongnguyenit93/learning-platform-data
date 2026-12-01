# CASE in SQL Filtering, Sorting, and Aggregation

A SQL query does not always process every row using the same rule. Sometimes you need to categorize orders by value, prioritize one status when sorting, sum revenue only from paid orders, or apply different filter thresholds depending on the record type. The **`CASE`** expression lets you express these conditional branches directly inside SQL.

`CASE` is **an expression that returns a single value**, not a procedural control-flow construct like an `if` statement in Java. Its result can appear in `SELECT`, `WHERE`, `ORDER BY`, `GROUP BY`, `HAVING`, or inside aggregate functions such as `SUM` and `COUNT`.

This lesson focuses on three key applications:

1. **Filtering:** selecting rows under rules that vary by scenario.
2. **Sorting:** constructing custom business-priority sort keys.
3. **Aggregation:** computing conditional counts, sums, averages, and multiple metrics in a single query.

Primary examples use PostgreSQL, while core SQL `CASE` syntax is broadly supported across MySQL, SQL Server, Oracle, and SQLite. Boolean types, date/time operators, advanced aggregate syntax, and optimization behavior can vary by DBMS.

## 1. Two forms of the CASE expression

### 1.1. Searched CASE: checking independent conditions

The most flexible form is:

```sql
CASE
    WHEN condition_1 THEN result_1
    WHEN condition_2 THEN result_2
    WHEN condition_3 THEN result_3
    ELSE default_result
END
```

The DBMS chooses **the result of the first `WHEN` branch whose condition evaluates to `TRUE`**. If no branch matches, it uses `ELSE`; if `ELSE` is omitted, the default result is `NULL`. Therefore, branch order matters, especially when conditions overlap.

Price-band example:

```sql
SELECT
    CASE
        WHEN 1200 >= 1000 THEN 'HIGH'
        WHEN 1200 >= 500  THEN 'MEDIUM'
        ELSE 'LOW'
    END AS price_band;
-- HIGH
```

The value 1200 satisfies both conditions, yet **only the first branch** is selected. If you swap the two branches, the result becomes `MEDIUM`; thus, for `>=` thresholds, you normally check from highest down to lowest.

### 1.2. Simple CASE: comparing one expression against multiple values

The second form is used when each branch checks **equality** with a specific value:

```sql
CASE expression
    WHEN value_1 THEN result_1
    WHEN value_2 THEN result_2
    ELSE default_result
END
```

Example:

```sql
SELECT
    CASE 'PENDING'
        WHEN 'PENDING'   THEN 'Pending'
        WHEN 'PAID'      THEN 'Paid'
        WHEN 'CANCELLED' THEN 'Cancelled'
        ELSE 'Other status'
    END AS status_label;
-- Pending
```

Simple `CASE` fits mapping status codes to labels or sort ranks well. It cannot directly express an inequality branch like `amount >= 1000` or multiple predicates joined with `AND`; for those, use searched `CASE`.

### 1.3. CASE is neither a loop nor a control statement

The example below computes one classification string for **each row**:

```sql
SELECT
    amount,
    CASE WHEN amount >= 1000 THEN 'LARGE' ELSE 'SMALL' END AS size_label
FROM orders;
```

It does not spawn two separate queries, alter table structure, or run an `UPDATE`/`DELETE` inside each `THEN` branch. Each `THEN` branch returns **a value expression** compatible with the other branches.

## 2. Practice dataset used throughout

Create a temporary `demo_orders` table in PostgreSQL so you can run examples independently of production systems:

```sql
CREATE TEMP TABLE demo_orders (
    order_id INTEGER PRIMARY KEY,
    customer_id INTEGER NOT NULL,
    region VARCHAR(20) NOT NULL,
    status VARCHAR(20) NOT NULL,
    amount NUMERIC(12, 2) NOT NULL,
    priority INTEGER,
    shipped_on DATE
);

INSERT INTO demo_orders
    (order_id, customer_id, region, status, amount, priority, shipped_on)
VALUES
    (101, 1, 'NORTH',   'PAID',      1200, 1, DATE '2026-11-01'),
    (102, 2, 'SOUTH',   'PENDING',    400, 2, NULL),
    (103, 1, 'NORTH',   'CANCELLED',  900, NULL, NULL),
    (104, 3, 'SOUTH',   'PAID',       700, 3, DATE '2026-11-03'),
    (105, 4, 'CENTRAL', 'PAID',       300, NULL, DATE '2026-11-04'),
    (106, 2, 'SOUTH',   'REFUNDED',   200, 2, DATE '2026-11-05'),
    (107, 5, 'NORTH',   'PENDING',   1500, 1, NULL),
    (108, 5, 'CENTRAL', 'PAID',       600, 2, DATE '2026-11-06'),
    (109, 6, 'NORTH',   'PAID',      1000, 2, NULL),
    (110, 7, 'CENTRAL', 'CANCELLED',  500, NULL, NULL);
```

| order_id | customer_id | region | status | amount | priority | shipped_on |
|---:|---:|---|---|---:|---:|---|
| 101 | 1 | NORTH | PAID | 1200 | 1 | 2026-11-01 |
| 102 | 2 | SOUTH | PENDING | 400 | 2 | `NULL` |
| 103 | 1 | NORTH | CANCELLED | 900 | `NULL` | `NULL` |
| 104 | 3 | SOUTH | PAID | 700 | 3 | 2026-11-03 |
| 105 | 4 | CENTRAL | PAID | 300 | `NULL` | 2026-11-04 |
| 106 | 2 | SOUTH | REFUNDED | 200 | 2 | 2026-11-05 |
| 107 | 5 | NORTH | PENDING | 1500 | 1 | `NULL` |
| 108 | 5 | CENTRAL | PAID | 600 | 2 | 2026-11-06 |
| 109 | 6 | NORTH | PAID | 1000 | 2 | `NULL` |
| 110 | 7 | CENTRAL | CANCELLED | 500 | `NULL` | `NULL` |

The table has **10 orders**: 5 `PAID`, 2 `PENDING`, 2 `CANCELLED`, and 1 `REFUNDED`. The total value of `PAID` orders is **3800** in the example's assumed currency units; do not interpret this as real accounting revenue when taxes, discounts, refunds, or mixed currencies exist.

Queries selecting rows use `ORDER BY order_id` whenever a deterministic display order is desired, because SQL does not guarantee row order without `ORDER BY`.

## 3. Using CASE in SELECT to derive classification values

### 3.1. Threshold-based grouping

Classify orders into three tiers: `HIGH` for 1000 or more; `MEDIUM` for 500 to under 1000; `LOW` otherwise.

```sql
SELECT
    order_id,
    amount,
    CASE
        WHEN amount >= 1000 THEN 'HIGH'
        WHEN amount >= 500  THEN 'MEDIUM'
        ELSE 'LOW'
    END AS amount_band
FROM demo_orders
ORDER BY order_id;
```

Grouped results:

| amount_band | order_id |
|---|---|
| HIGH | 101, 107, 109 |
| MEDIUM | 103, 104, 108, 110 |
| LOW | 102, 105, 106 |

Note that **`WHEN amount >= 1000` must come before `WHEN amount >= 500`**. If reversed, all high-value orders would also be classified as `MEDIUM` because they satisfy the first branch.

When tiers are defined by **non-overlapping** ranges, you can spell out each interval explicitly, though descending threshold ordering is usually easier to maintain:

```sql
CASE
    WHEN amount >= 1000 THEN 'HIGH'
    WHEN amount >= 500  THEN 'MEDIUM'
    ELSE 'LOW'
END
```

If `amount` can be `NULL`, neither `>=` condition evaluates to `TRUE`, so rows missing an amount enter `ELSE 'LOW'`. That is valid only if business rules treat “unknown amount” as `LOW`; otherwise, add `WHEN amount IS NULL THEN 'UNKNOWN'` before the comparison branches.

### 3.2. Labeling by status

```sql
SELECT
    order_id,
    status,
    CASE status
        WHEN 'PENDING'   THEN 'Pending'
        WHEN 'PAID'      THEN 'Paid'
        WHEN 'REFUNDED'  THEN 'Refunded'
        WHEN 'CANCELLED' THEN 'Cancelled'
        ELSE 'Other'
    END AS status_label
FROM demo_orders
ORDER BY order_id;
```

Labels are generated solely in the query output; the stored `status` column stays untouched. In production systems, translations and display labels may live in the application layer for multi-language support or in a metadata-backed status table; this example focuses on `CASE` syntax and semantics.

### 3.3. Combining multiple attributes

An order may need an attention label if it is pending with high priority or paid without shipping. Simple example not dependent on current date:

```sql
SELECT
    order_id,
    status,
    priority,
    CASE
        WHEN status = 'PENDING' AND priority = 1
            THEN 'PENDING_URGENT'
        WHEN status = 'PENDING'
            THEN 'PENDING_NORMAL'
        WHEN status = 'PAID' AND shipped_on IS NULL
            THEN 'PAID_NOT_SHIPPED'
        ELSE 'OTHER'
    END AS action_group
FROM demo_orders
ORDER BY order_id;
```

On the sample data, ID 107 falls into `PENDING_URGENT`, ID 102 into `PENDING_NORMAL`, and ID 109 into `PAID_NOT_SHIPPED`. Status and priority are combined directly inside each `WHEN` predicate.

## 4. CASE in WHERE: filtering by multiple rules

`WHERE` requires a logical condition deciding whether to keep or discard each row. `CASE` can **produce a value to compare** in `WHERE`, or return a Boolean directly in DBMSs supporting a Boolean type like PostgreSQL. However, when conditions can be expressed cleanly with `AND` and `OR`, direct predicates are usually easier to read and optimize.

### 4.1. Filtering by different thresholds per status

Requirement:

- For `PAID` orders, keep only `amount >= 500`.
- For `PENDING` orders, keep only `amount >= 1000`.
- For all other statuses, exclude.

You can use a searched `CASE` returning `1` or `0`:

```sql
SELECT order_id, status, amount
FROM demo_orders
WHERE
    CASE
        WHEN status = 'PAID' AND amount >= 500 THEN 1
        WHEN status = 'PENDING' AND amount >= 1000 THEN 1
        ELSE 0
    END = 1
ORDER BY order_id;
```

**Result:** IDs **101, 104, 107, 108, 109**.

- IDs 101, 104, 108, and 109 are `PAID` with amounts of at least 500.
- ID 107 is `PENDING` with an amount of at least 1000.
- ID 105 (`PAID`, 300) and ID 102 (`PENDING`, 400) are excluded; other statuses are excluded as well.

Logically, you can write it directly:

```sql
SELECT order_id, status, amount
FROM demo_orders
WHERE (status = 'PAID' AND amount >= 500)
   OR (status = 'PENDING' AND amount >= 1000)
ORDER BY order_id;
```

Both approaches return the exact same rows on this sample. The `AND`/`OR` form expresses filter predicates directly and helps the DBMS recognize indexable predicates. Use `CASE` when the rule genuinely needs to branch to a **value**, or when the conditional expression is reused deliberately.

### 4.2. Generating a threshold and comparing against a column

Another technique lets `CASE` select the **numeric threshold** instead of `1`/`0`:

```sql
SELECT order_id, status, amount
FROM demo_orders
WHERE status IN ('PAID', 'PENDING')
  AND amount >= CASE status
        WHEN 'PAID' THEN 500
        WHEN 'PENDING' THEN 1000
        ELSE 999999999
      END
ORDER BY order_id;
```

When `status = 'PAID'`, the threshold is 500; when `status = 'PENDING'`, it is 1000. `status IN (...)` blocks out-of-scope statuses. The large magic number in `ELSE` is just an example detail and should not be treated as a business rule. You can avoid a magic number by using `ELSE NULL`, since comparing against `NULL` never yields `TRUE`:

```sql
WHERE amount >= CASE status
    WHEN 'PAID' THEN 500
    WHEN 'PENDING' THEN 1000
    ELSE NULL
END
```

In `WHERE`, an `UNKNOWN` result is filtered out. Even so, if predicates without `CASE` are easier to read and use indexes better, prefer the direct form.

### 4.3. Optional filter parameters

Suppose a UI allows entering `:min_amount` or leaving it blank to skip amount filtering. You could write:

```sql
-- :min_amount is a parameter bound by the application.
SELECT order_id, amount
FROM demo_orders
WHERE CASE
        WHEN :min_amount IS NULL THEN 1
        WHEN amount >= :min_amount THEN 1
        ELSE 0
      END = 1;
```

If no threshold is given (`NULL` parameter), every row passes. If given, only rows meeting it pass. A shorter and usually clearer alternative:

```sql
SELECT order_id, amount
FROM demo_orders
WHERE :min_amount IS NULL
   OR amount >= :min_amount;
```

Placeholders like `:min_amount` merely represent application-bound parameters; not every direct SQL client accepts that parameter syntax. Never concatenate raw user input into SQL strings.

### 4.4. CASE does not replace safe parenthesization

Suppose the application restricts visibility to a single region:

```sql
-- Region filter applies to ALL filter branches.
SELECT order_id
FROM demo_orders
WHERE region = :authorized_region
  AND (
       (status = 'PAID' AND amount >= 500)
       OR (status = 'PENDING' AND amount >= 1000)
  );
```

Whether using `CASE` or `AND`/`OR`, ensure access-scope filters apply across the entire result set. Parentheses do not just improve readability—they prevent an `OR` branch from escaping a region or tenant guard.

## 5. CASE in ORDER BY: sorting by business priority

By default, `ORDER BY` sorts by expression value—alphabetically or numerically ascending/descending. Yet business workflow order for statuses rarely **matches alphabetical order**.

Suppose the UI requires this priority:

1. `PENDING` — awaiting action.
2. `PAID` — payment received.
3. `REFUNDED` — refunded.
4. `CANCELLED` — cancelled.
5. Any other status last.

### 5.1. Custom ordering with simple CASE

```sql
SELECT order_id, status, priority
FROM demo_orders
ORDER BY
    CASE status
        WHEN 'PENDING'   THEN 0
        WHEN 'PAID'      THEN 1
        WHEN 'REFUNDED'  THEN 2
        WHEN 'CANCELLED' THEN 3
        ELSE 4
    END ASC,
    order_id ASC;
```

On the sample data, the `order_id` sequence is:

```text
PENDING   : 102, 107
PAID      : 101, 104, 105, 108, 109
REFUNDED  : 106
CANCELLED : 103, 110

All: 102, 107, 101, 104, 105, 108, 109, 106, 103, 110
```

Numbers 0–4 are strictly **temporary sort keys inside the query** and do not modify `status` data. Adding `order_id` at the end ensures deterministic ordering among rows with the same status, which is vital for `LIMIT`/`OFFSET` pagination.

### 5.2. Combining status order, priority, and NULLs

Advanced requirement:

- Group statuses in the order above.
- Within each group, smaller `priority` comes first.
- `priority IS NULL` goes at the end of the group.
- When previous keys tie, sort by ascending `order_id`.

Use an additional `CASE` to place `NULL` explicitly instead of relying on DBMS defaults:

```sql
SELECT order_id, status, priority
FROM demo_orders
ORDER BY
    CASE status
        WHEN 'PENDING' THEN 0
        WHEN 'PAID' THEN 1
        WHEN 'REFUNDED' THEN 2
        WHEN 'CANCELLED' THEN 3
        ELSE 4
    END,
    CASE WHEN priority IS NULL THEN 1 ELSE 0 END,
    priority ASC,
    order_id ASC;
```

ID order:

```text
107, 102, 101, 108, 109, 104, 105, 106, 103, 110
```

In `PENDING`, ID 107 (priority 1) precedes ID 102 (priority 2). In `PAID`, priority 1 (101) comes first, then 2 (108, 109), then 3 (104), and finally `NULL` (105). `CANCELLED` has two rows with `priority NULL`, which are ordered by ID.

**Why use `CASE WHEN priority IS NULL THEN 1 ELSE 0 END`?** PostgreSQL and Oracle normally place `NULL` last on `ASC`, whereas SQL Server, MySQL, and SQLite default to placing `NULL` first. The `CASE` expression states the intent consistently across dialects. On DBMSs supporting `NULLS LAST`, you can write `priority ASC NULLS LAST` instead of the `NULL`-ordering `CASE`.

### 5.3. Promoting a special subset within a group

Suppose you want **pending orders with priority 1** before everything else, followed by other pending orders, then remaining statuses:

```sql
SELECT order_id, status, priority
FROM demo_orders
ORDER BY
    CASE
        WHEN status = 'PENDING' AND priority = 1 THEN 0
        WHEN status = 'PENDING' THEN 1
        WHEN status = 'PAID' THEN 2
        WHEN status = 'REFUNDED' THEN 3
        WHEN status = 'CANCELLED' THEN 4
        ELSE 5
    END,
    order_id;
```

The special branch must appear **before** `WHEN status = 'PENDING'`. If swapped, priority-1 pending orders would match the general branch and never reach the special branch.

### 5.4. CASE in ORDER BY and pagination

`CASE` only orders groups; it does not stabilize ties within a group. When paginating by status and priority without a unique tie-breaker key, the DBMS can return tied rows in different orders across requests.

```sql
-- With a unique tie-breaker key.
SELECT order_id, status
FROM demo_orders
ORDER BY
    CASE status
        WHEN 'PENDING' THEN 0
        WHEN 'PAID' THEN 1
        ELSE 2
    END,
    order_id
LIMIT 5 OFFSET 0;
```

`LIMIT/OFFSET` works in PostgreSQL/MySQL/SQLite; SQL Server uses `OFFSET ... FETCH` with its own syntax. Even with deterministic ordering for a static snapshot, offset pagination can still shift if rows are inserted, deleted, or change status between page fetches.

### 5.5. Sorting by shipped date with unshipped last

```sql
SELECT order_id, shipped_on
FROM demo_orders
ORDER BY
    CASE WHEN shipped_on IS NULL THEN 1 ELSE 0 END,
    shipped_on DESC,
    order_id ASC;
```

Resulting IDs are **108, 106, 105, 104, 101, 102, 103, 107, 109, 110**. Present dates sort newest to oldest; `NULL` rows go last. This also shows how `CASE` in `ORDER BY` controls **missing-data placement** without substituting a fake date for `NULL`.

## 6. CASE in GROUP BY: creating computed buckets

`CASE` can classify each row before grouping. Using the tiers from section 3:

```sql
SELECT
    CASE
        WHEN amount >= 1000 THEN 'HIGH'
        WHEN amount >= 500 THEN 'MEDIUM'
        ELSE 'LOW'
    END AS amount_band,
    COUNT(*) AS order_count,
    SUM(amount) AS total_amount
FROM demo_orders
GROUP BY
    CASE
        WHEN amount >= 1000 THEN 'HIGH'
        WHEN amount >= 500 THEN 'MEDIUM'
        ELSE 'LOW'
    END
ORDER BY amount_band;
```

In many DBMSs, referencing the grouping expression in `ORDER BY` can be shortened with an alias or handled via a CTE. A clearer and more extensible pattern computes the label **once in an inner query layer**:

```sql
WITH classified AS (
    SELECT
        order_id,
        amount,
        CASE
            WHEN amount >= 1000 THEN 'HIGH'
            WHEN amount >= 500 THEN 'MEDIUM'
            ELSE 'LOW'
        END AS amount_band
    FROM demo_orders
)
SELECT
    amount_band,
    COUNT(*) AS order_count,
    SUM(amount) AS total_amount
FROM classified
GROUP BY amount_band
ORDER BY
    CASE amount_band
        WHEN 'HIGH' THEN 1
        WHEN 'MEDIUM' THEN 2
        ELSE 3
    END;
```

Result:

| amount_band | order_count | total_amount |
|---|---:|---:|
| HIGH | 3 | 3700 |
| MEDIUM | 4 | 2700 |
| LOW | 3 | 900 |

Verification sums: `HIGH = 1200 + 1500 + 1000 = 3700`; `MEDIUM = 900 + 700 + 600 + 500 = 2700`; `LOW = 400 + 300 + 200 = 900`. Total across all orders in the table is 7300.

**Note:** `GROUP BY` on a same-level `SELECT` alias behaves differently across SQL dialects; using a CTE as shown separates classification from aggregation cleanly. Moreover, if tier rules change, you only edit the expression once inside the CTE.

## 7. CASE inside SUM: conditional aggregation

This is one of the most valuable applications of `CASE`. `SUM` adds values passed to it; `CASE` decides how much each row contributes to the total.

### 7.1. Total amount of PAID orders

```sql
SELECT
    SUM(
        CASE WHEN status = 'PAID' THEN amount ELSE 0 END
    ) AS paid_amount
FROM demo_orders;
-- 3800
```

For each row:

- If `status = 'PAID'`, return `amount` to be summed.
- For any other status, return `0` so it contributes nothing to the total.
- Result: `1200 + 700 + 300 + 600 + 1000 = 3800`.

Read it as: “for each order, if paid take its amount, otherwise take 0; then sum everything”. This is **conditional aggregation**.

### 7.2. Summing multiple statuses in a single grouping pass

```sql
SELECT
    region,
    COUNT(*) AS all_orders,
    SUM(CASE WHEN status = 'PAID'
             THEN amount ELSE 0 END) AS paid_amount,
    SUM(CASE WHEN status = 'PENDING'
             THEN amount ELSE 0 END) AS pending_amount,
    SUM(CASE WHEN status = 'CANCELLED'
             THEN amount ELSE 0 END) AS cancelled_amount
FROM demo_orders
GROUP BY region
ORDER BY region;
```

Result:

| region | all_orders | paid_amount | pending_amount | cancelled_amount |
|---|---:|---:|---:|---:|
| CENTRAL | 3 | 900 | 0 | 500 |
| NORTH | 4 | 2200 | 1500 | 900 |
| SOUTH | 3 | 700 | 400 | 0 |

In this example, the `REFUNDED` order 106 is not added into any of the status amount columns above. To report net revenue, you need a **business definition** covering refunds, discounts, taxes, and currencies; the table above simply demonstrates splitting amounts by status code.

### 7.3. Difference between ELSE 0 and omitting ELSE

Compare:

```sql
SELECT
    SUM(CASE WHEN status = 'PAID'
             THEN amount ELSE 0 END) AS paid_sum_with_zero,
    SUM(CASE WHEN status = 'PAID'
             THEN amount END) AS paid_sum_without_else
FROM demo_orders;
```

Since the table has `PAID` orders, both return 3800. However, if a group has **no `PAID` orders at all**, the expression without `ELSE` yields all `NULL`s and `SUM` over all-`NULL` inputs returns **`NULL`**, whereas `ELSE 0` returns **0** when the group has at least one row.

Clear example:

```sql
SELECT
    SUM(CASE WHEN status = 'UNKNOWN'
             THEN amount ELSE 0 END) AS sum_zero,
    SUM(CASE WHEN status = 'UNKNOWN'
             THEN amount END) AS sum_null
FROM demo_orders;
-- sum_zero = 0; sum_null = NULL
```

On a **completely empty table**, both `SUM`s return `NULL` because there are no input rows to aggregate, even with `ELSE 0`. If you must always return 0 in that situation, wrap with `COALESCE(SUM(...), 0)` as appropriate for your report semantics.

## 8. CASE inside COUNT: conditional counting

`COUNT(*)` counts all rows, whereas `COUNT(expression)` counts only rows where the expression is **non-`NULL`**.

### 8.1. Counting paid orders

```sql
SELECT
    COUNT(*) AS total_orders,
    COUNT(CASE WHEN status = 'PAID' THEN 1 END) AS paid_orders,
    COUNT(CASE WHEN status = 'PENDING' THEN 1 END) AS pending_orders,
    COUNT(CASE WHEN status = 'CANCELLED' THEN 1 END) AS cancelled_orders
FROM demo_orders;
```

Result:

| total_orders | paid_orders | pending_orders | cancelled_orders |
|---:|---:|---:|---:|
| 10 | 5 | 2 | 2 |

Why `COUNT(CASE WHEN ... THEN 1 END)` works: when the condition is false, `CASE` without `ELSE` returns `NULL`, so `COUNT` skips it.

**Common mistake:**

```sql
-- Do NOT use this form to count only PAID:
COUNT(CASE WHEN status = 'PAID' THEN 1 ELSE 0 END)
```

Because both `1` and `0` are **non-`NULL`**, `COUNT` counts **all 10 rows**, not 5. Use one of these two patterns:

```sql
COUNT(CASE WHEN status = 'PAID' THEN 1 END)
SUM(CASE WHEN status = 'PAID' THEN 1 ELSE 0 END)
```

When a group has at least one row and `status` is defined, both expressions normally yield the same count. However, on an **empty input set**, `COUNT` returns 0 while `SUM` returns `NULL` unless wrapped in `COALESCE`.

### 8.2. Counting distinct customers conditionally

You can combine `DISTINCT` with `CASE`:

```sql
SELECT
    COUNT(DISTINCT CASE
        WHEN status = 'PAID' THEN customer_id
    END) AS customers_with_paid_orders
FROM demo_orders;
-- 5
```

In the sample data, customers with `PAID` orders are IDs **1, 3, 4, 5, 6**. Customer 1 is counted once despite also appearing in another status; customer 5 is also counted once despite having multiple orders.

To count **all distinct customers who have ever placed an order**, use `COUNT(DISTINCT customer_id)`, which returns 7. Those are two different business questions answered by two different expressions.

### 8.3. Conditional aggregates involving NULL

Suppose you want to count orders **without an assigned priority**:

```sql
SELECT
    COUNT(CASE WHEN priority IS NULL THEN 1 END)
        AS orders_without_priority
FROM demo_orders;
-- 3
```

The three rows with `priority IS NULL` are 103, 105, and 110. You must use `IS NULL`, not `priority = NULL`, because equality comparison with `NULL` evaluates to `UNKNOWN`.

## 9. CASE inside AVG: averaging the exact target subset

This is a common place for denominator distortion.

Goal: “Average order value **of PAID orders**.”

```sql
SELECT
    AVG(CASE WHEN status = 'PAID' THEN amount END)
        AS avg_paid_amount
FROM demo_orders;
-- 760
```

There are 5 `PAID` orders totaling 3800, so the average is **3800 / 5 = 760**. Non-`PAID` orders produce `NULL`, which `AVG` ignores without adding them to the denominator.

If you write:

```sql
SELECT
    AVG(CASE WHEN status = 'PAID' THEN amount ELSE 0 END)
        AS paid_amount_per_all_order
FROM demo_orders;
-- 380
```

then the denominator becomes **10 rows** (non-`PAID` orders contribute 0), producing **3800 / 10 = 380**. That is valid if the metric is “average `PAID` amount across **all orders**”, but it is **not the average value of `PAID` orders**.

When using `AVG(CASE ...)`, decide explicitly:

- Should unmatched branches return `NULL` so they **are excluded from the average**, or `0` so they **enter the denominator as zero**?
- If `amount` itself can be `NULL`, should it be excluded from the denominator or treated as 0?
- If no qualifying rows exist, should `AVG` return `NULL` to signal “insufficient data”, or be turned into 0 at the reporting layer?

These choices determine statistical meaning, not just syntax.

## 10. Multi-dimensional conditional aggregation

### 10.1. Pivot-style summary reports

You can turn status codes across multiple rows into **metric columns** per region:

```sql
SELECT
    region,
    COUNT(*) AS total_orders,
    SUM(CASE WHEN status = 'PENDING' THEN 1 ELSE 0 END)
        AS pending_count,
    SUM(CASE WHEN status = 'PAID' THEN 1 ELSE 0 END)
        AS paid_count,
    SUM(CASE WHEN status = 'REFUNDED' THEN 1 ELSE 0 END)
        AS refunded_count,
    SUM(CASE WHEN status = 'CANCELLED' THEN 1 ELSE 0 END)
        AS cancelled_count
FROM demo_orders
GROUP BY region
ORDER BY region;
```

Result:

| region | total_orders | pending_count | paid_count | refunded_count | cancelled_count |
|---|---:|---:|---:|---:|---:|
| CENTRAL | 3 | 0 | 2 | 0 | 1 |
| NORTH | 4 | 1 | 2 | 0 | 1 |
| SOUTH | 3 | 1 | 1 | 1 | 0 |

If statuses are mutually exclusive and every status is listed, the sum of the status columns equals `total_orders`. If the system introduces a new status and the query is not updated, the sum can fall short of `total_orders`—which is why status code sets must be governed consistently.

### 10.2. Percentage of PAID orders out of all orders

```sql
SELECT
    region,
    COUNT(*) AS total_orders,
    SUM(CASE WHEN status = 'PAID' THEN 1 ELSE 0 END)
        AS paid_orders,
    100.0 * SUM(CASE WHEN status = 'PAID' THEN 1 ELSE 0 END)
        / NULLIF(COUNT(*), 0) AS paid_percentage
FROM demo_orders
GROUP BY region
ORDER BY region;
```

Approximate result:

| region | total_orders | paid_orders | paid_percentage |
|---|---:|---:|---:|
| CENTRAL | 3 | 2 | 66.67 |
| NORTH | 4 | 2 | 50.00 |
| SOUTH | 3 | 1 | 33.33 |

`100.0` ensures fractional division in DBMSs that distinguish integer division; `NULLIF(COUNT(*), 0)` prevents division by zero when a query structure can yield an empty group. Actual rounding and formatting depend on numeric types and the DBMS.

### 10.3. Filtering groups meeting targets with HAVING

Requirement: “Show only regions with **total PAID order value of at least 1000**.”

```sql
SELECT
    region,
    SUM(CASE WHEN status = 'PAID' THEN amount ELSE 0 END)
        AS paid_amount
FROM demo_orders
GROUP BY region
HAVING SUM(CASE WHEN status = 'PAID' THEN amount ELSE 0 END) >= 1000
ORDER BY region;
```

**Result:** only `NORTH` with `paid_amount = 2200`. `CENTRAL` has 900 and `SOUTH` has 700, so neither meets the threshold.

`WHERE` filters **individual rows before grouping**, whereas `HAVING` filters **groups after aggregation**. Using `CASE` inside `SUM` computes a status-specific metric while still keeping all rows available for other metrics like `COUNT(*)`.

## 11. Distinguishing WHERE from CASE inside aggregate functions

The following two queries are often mistakenly treated as equivalent:

```sql
-- A: filter PAID before grouping.
SELECT
    region,
    COUNT(*) AS rows_after_filter,
    SUM(amount) AS paid_sum
FROM demo_orders
WHERE status = 'PAID'
GROUP BY region;

-- B: keep all orders to compute other metrics,
-- but sum amount only for PAID.
SELECT
    region,
    COUNT(*) AS all_orders,
    SUM(CASE WHEN status = 'PAID' THEN amount ELSE 0 END)
        AS paid_sum
FROM demo_orders
GROUP BY region;
```

In A, `COUNT(*)` is **the count of `PAID` orders** because other statuses were already dropped by `WHERE`. In B, `COUNT(*)` is **all orders** in the region, while `paid_sum` sums only `PAID` amounts.

Use `WHERE` when **every metric** applies to the same filtered subset of rows. Use `CASE` inside aggregates when computing **multiple metrics over different subsets** in a single grouped query.

Example computing both PAID revenue and pending order counts in one query:

```sql
SELECT
    region,
    COUNT(*) AS all_orders,
    SUM(CASE WHEN status = 'PAID' THEN amount ELSE 0 END)
        AS paid_amount,
    SUM(CASE WHEN status = 'PENDING' THEN 1 ELSE 0 END)
        AS pending_count
FROM demo_orders
GROUP BY region;
```

If you put `WHERE status = 'PAID'` on this query, `pending_count` would always be 0, breaking that metric.

## 12. FILTER vs. CASE in aggregations

Some DBMSs support `FILTER (WHERE ...)` per aggregate function, such as PostgreSQL:

```sql
-- PostgreSQL
SELECT
    region,
    COUNT(*) FILTER (WHERE status = 'PAID') AS paid_count,
    SUM(amount) FILTER (WHERE status = 'PAID') AS paid_amount
FROM demo_orders
GROUP BY region
ORDER BY region;
```

This syntax attaches the condition directly to the aggregate. Its two expressions correspond to:

```sql
COUNT(CASE WHEN status = 'PAID' THEN 1 END)

SUM(CASE WHEN status = 'PAID' THEN amount END)
```

**Note:** `SUM(amount) FILTER (...)` can return `NULL` when no matching values exist to sum, just like `SUM(CASE ... THEN amount END)`; it differs from `SUM(CASE ... THEN amount ELSE 0 END)` when a group has rows but zero `PAID` orders. When a report must show 0, wrap with `COALESCE(..., 0)`.

`FILTER` is supported in PostgreSQL and a few other engines, but **it is not portable across all MySQL or SQL Server versions**. `SUM(CASE WHEN ... THEN ... ELSE ... END)` is usually more portable across DBMSs. Do not assume either `FILTER` or `CASE` is universally faster; the optimizer and data layout determine the actual plan.

## 13. NULL and three-valued logic in CASE

### 13.1. WHEN selects a branch only if the condition is TRUE

In searched `CASE`, if a `WHEN` expression evaluates to `FALSE` **or `UNKNOWN`**, the DBMS moves to the next branch. Because `NULL` produces `UNKNOWN` in many comparisons, handle missing values explicitly.

```sql
SELECT
    order_id,
    priority,
    CASE
        WHEN priority = 1 THEN 'URGENT'
        WHEN priority > 1 THEN 'NORMAL'
        ELSE 'UNSPECIFIED'
    END AS priority_label
FROM demo_orders
ORDER BY order_id;
```

For IDs 103, 105, and 110 with `priority NULL`, both `priority = 1` and `priority > 1` evaluate to `UNKNOWN`, so they receive `UNSPECIFIED`.

This can be stated even more clearly:

```sql
CASE
    WHEN priority IS NULL THEN 'UNSPECIFIED'
    WHEN priority = 1 THEN 'URGENT'
    ELSE 'NORMAL'
END
```

If business logic distinguishes priority 0, negative values, or invalid levels, add explicit rules for those instead of letting them fall silently into `NORMAL`.

### 13.2. The CASE expression WHEN NULL trap

The following **fails to detect `NULL`** as intended:

```sql
SELECT
    priority,
    CASE priority
        WHEN NULL THEN 'UNKNOWN'
        ELSE 'KNOWN'
    END AS priority_state
FROM demo_orders;
```

Because simple `CASE` uses equality comparison equivalent to `=` between the expression and branch values, `NULL` does not match `WHEN NULL`. Rows with `priority NULL` fall into `ELSE 'KNOWN'`, opposite of what was intended.

The correct way is searched `CASE` with `IS NULL`:

```sql
SELECT
    priority,
    CASE
        WHEN priority IS NULL THEN 'UNKNOWN'
        ELSE 'KNOWN'
    END AS priority_state
FROM demo_orders;
```

### 13.3. Omitting ELSE produces NULL

```sql
SELECT
    order_id,
    CASE
        WHEN status = 'PAID' THEN amount
    END AS paid_only_amount
FROM demo_orders
ORDER BY order_id;
```

Non-`PAID` orders receive `paid_only_amount = NULL`. That is helpful inside `COUNT` or `AVG` to exclude rows from calculation, yet surprising if used as a default display amount in a UI. Add `ELSE 0` only when 0 is genuinely valid for the business rule.

## 14. Data types of CASE branches

`THEN` and `ELSE` branches must produce **compatible result types** under the DBMS's type conversion rules. Never assume you can arbitrarily mix strings, numbers, dates, and Booleans inside the same `CASE`.

Valid example:

```sql
SELECT
    CASE
        WHEN amount >= 1000 THEN 0.10
        ELSE 0.05
    END AS discount_rate
FROM demo_orders;
```

Both branches are compatible numeric values representing rates. An error-prone or type-coercion example:

```sql
-- Avoid mixing numeric and string semantics in the same result column.
CASE
    WHEN amount >= 1000 THEN amount
    ELSE 'N/A'
END
```

PostgreSQL may try to coerce `'N/A'` to a number and fail. Another engine might coerce both branches to strings, breaking subsequent numeric comparisons or sums.

If you need both a numeric value and a missingness message, you can:

- Keep a numeric `amount` column allowing `NULL` when unknown.
- Create a separate display status column using `CASE`.
- Format numbers to strings only at the presentation layer if needed, with controlled formatting.

Example:

```sql
SELECT
    order_id,
    amount,
    CASE
        WHEN amount >= 1000 THEN 'HIGH_VALUE'
        ELSE 'STANDARD'
    END AS amount_category
FROM demo_orders;
```

Also be careful with `ELSE NULL`: the DBMS infers the type from the other branches or context; use `CAST` whenever explicit output types are required, especially in `UNION`, views, or strictly typed APIs.

## 15. CASE does not guarantee evaluation order of all expressions

A common assumption is that `CASE` completely “stops executing” after a matching branch and can safely wrap any dangerous operation. In DBMSs, choosing the **branch result** is guaranteed by `CASE` semantics, yet the optimizer may pre-evaluate **subexpressions**, constants, or aggregates before `CASE` selects a branch.

Example where `CASE` should not be treated as an absolute shield against division by zero in every case:

```sql
-- Semantic illustration; do not rely on CASE to guard
-- every pre-evaluated aggregate or expression.
SELECT
    CASE
        WHEN MIN(denominator) = 0 THEN 0
        ELSE SUM(numerator / denominator)
    END
FROM measurements;
```

In PostgreSQL, aggregate function values may be computed before the outer `CASE` picks a branch, so division by zero can still raise an error. A sound design guards **the division itself** when business logic rules out zero denominators:

```sql
SELECT
    SUM(numerator / NULLIF(denominator, 0))
        AS safe_ratio_sum
FROM measurements;
```

`NULLIF(denominator, 0)` produces `NULL` when the denominator is 0; division returns `NULL`, and `SUM` skips `NULL` values. That is appropriate only if business rules permit **skipping** zero denominators; otherwise, you may need to raise an error, count data-quality failures separately, or apply another rule.

Do not use `CASE` as a substitute for input validation, `CHECK` constraints, or safe casting rules. Similarly, regardless of how predicates are ordered in `WHERE`, the DBMS can reorder evaluation; never rely on implicit “short-circuiting” between predicates to avoid cast errors.

## 16. CASE and query performance

`CASE` is highly versatile, though it can add query complexity and affect index usage in certain situations.

### 16.1. Placing CASE in WHERE vs. writing direct predicates

Example filtering paid orders of at least 500:

```sql
-- With CASE:
SELECT order_id
FROM demo_orders
WHERE CASE
        WHEN status = 'PAID' AND amount >= 500 THEN 1
        ELSE 0
      END = 1;

-- Direct predicate:
SELECT order_id
FROM demo_orders
WHERE status = 'PAID'
  AND amount >= 500;
```

The second query is clearer and lets the optimizer consider indexes on `status` or `(status, amount)`. The first forces the DBMS to evaluate a `CASE` expression, potentially requiring an expression index or an extra evaluation step.

Do not claim that every query with `CASE` in `WHERE` is slow: performance depends on the DBMS, statistics, value distribution, indexes, and query plan. When tuning, inspect plans with tools like `EXPLAIN` on representative datasets.

### 16.2. CASE in ORDER BY may require a sort step

```sql
SELECT order_id, status
FROM demo_orders
ORDER BY
    CASE status
        WHEN 'PENDING' THEN 0
        WHEN 'PAID' THEN 1
        ELSE 2
    END,
    order_id;
```

The sort key is **derived from status**, not the alphabetical order of `status`. A standard index on `status` will not directly satisfy this custom order. In PostgreSQL, you could consider an expression index if the query runs very frequently on large tables, balancing index maintenance overhead against how often business ordering changes.

If status ordering is a shared or configurable rule, a lookup table `order_statuses(status_code, display_rank, ...)` with a `JOIN` is often better than duplicating the same `CASE` expression across many queries.

### 16.3. CASE in aggregations and scan counts

Multi-condition aggregation with `SUM(CASE ...)` computes several metrics in a single grouping pass, though many expressions can increase CPU cost and maintenance complexity. Good metrics also require clear definitions: are statuses mutually exclusive, how is `NULL` counted, and do you need grouping by region or currency?

If a report needs hundreds of dynamic statuses, hand-writing hundreds of `CASE` columns stops making sense. Consider row-wise reporting (`GROUP BY region, status`), controlled pivoting, or a dedicated reporting layer depending on requirements.

## 17. Common mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| Putting `>= 500` before `>= 1000` | High values get classified as MEDIUM | Check more specific conditions first |
| Assuming simple `CASE col WHEN NULL` catches `NULL` | Missing-value rows fail to match | Use `CASE WHEN col IS NULL` |
| Omitting `ELSE` while assuming it defaults to 0 | `SUM` or display columns can return `NULL` | Define `ELSE` semantics explicitly |
| Using `COUNT(CASE ... THEN 1 ELSE 0 END)` for conditional counts | Counts every row because 0 is non-NULL | Use `COUNT(CASE ... THEN 1 END)` or `SUM(CASE ... THEN 1 ELSE 0 END)` |
| Using `AVG(CASE ... THEN amount ELSE 0 END)` for “average of matching group” | Unmatched rows enter the denominator, pulling the average down | Omit `ELSE` so unmatched rows return NULL |
| Putting `WHERE status='PAID'` in a report that also counts PENDING | PENDING rows are dropped before grouping | Use CASE inside SUM/COUNT |
| Using `CASE` for custom status sorting without a tie-breaker | Pagination order becomes unstable across tied rows | Add a unique key to ORDER BY |
| Mixing numbers and `'N/A'` in the same `CASE` | Type-casting error or unexpected result type | Separate value and label columns |
| Using `CASE` to hide fallible division or casts | Subexpressions may be evaluated before branching | Guard the operation itself and validate data |
| Wrapping an entire predicate in `CASE` when `AND`/`OR` is clear | Harder to read and may hinder index usage | Write direct predicates when appropriate |
| Treating SQL `CASE` like `switch` with `break` | Misunderstands value evaluation/flow | Remember CASE returns one value from the first matching branch |
| Hardcoding CASE ordering for frequently changing rules | Hard to keep synchronized across queries | Consider a ranking lookup table or shared expression layer |

## 18. Practice exercises

### Exercise 1. Amount bucketing

**Requirement:** create `amount_band` using: 1000 or more is `HIGH`; 500 to under 1000 is `MEDIUM`; under 500 is `LOW`.

**Answer:**

```sql
SELECT
    order_id,
    CASE
        WHEN amount >= 1000 THEN 'HIGH'
        WHEN amount >= 500 THEN 'MEDIUM'
        ELSE 'LOW'
    END AS amount_band
FROM demo_orders;
```

Counts per group: `HIGH = 3`, `MEDIUM = 4`, `LOW = 3`.

### Exercise 2. Counting PAID orders with CASE

**Requirement:** write two ways to count `PAID` orders.

**Answer:**

```sql
SELECT
    COUNT(CASE WHEN status = 'PAID' THEN 1 END) AS paid_count_1,
    SUM(CASE WHEN status = 'PAID' THEN 1 ELSE 0 END) AS paid_count_2
FROM demo_orders;
```

Both equal **5** on the sample table. On an empty table, `COUNT` returns 0 whereas `SUM` returns `NULL` unless wrapped in `COALESCE`.

### Exercise 3. PAID total by region

**Requirement:** compute total `PAID` value for each `region`, keeping regions that only have other statuses.

**Answer:**

```sql
SELECT
    region,
    SUM(CASE WHEN status = 'PAID' THEN amount ELSE 0 END)
        AS paid_total
FROM demo_orders
GROUP BY region
ORDER BY region;
```

`CENTRAL = 900`, `NORTH = 2200`, `SOUTH = 700`.

### Exercise 4. Conditional average

**Requirement:** compute the average value of **`PAID` orders only**.

**Answer:**

```sql
SELECT AVG(CASE WHEN status = 'PAID' THEN amount END)
    AS avg_paid_amount
FROM demo_orders;
-- 760
```

Do not use `ELSE 0` if non-`PAID` rows must be excluded from the denominator.

### Exercise 5. Custom status ordering

**Requirement:** `PENDING` before `PAID`, then `REFUNDED`, and `CANCELLED` last. Ties within a status sort by ascending `order_id`.

**Answer:**

```sql
SELECT order_id, status
FROM demo_orders
ORDER BY
    CASE status
        WHEN 'PENDING' THEN 1
        WHEN 'PAID' THEN 2
        WHEN 'REFUNDED' THEN 3
        WHEN 'CANCELLED' THEN 4
        ELSE 5
    END,
    order_id;
```

### Exercise 6. Fixing a counting bug

What is wrong with the following query?

```sql
SELECT COUNT(
    CASE WHEN status = 'CANCELLED' THEN 1 ELSE 0 END
) AS cancelled_count
FROM demo_orders;
```

**Answer:** it counts **10** because every row returns `1` or `0`, both non-`NULL`. Fix with `COUNT(CASE WHEN status='CANCELLED' THEN 1 END)` or `SUM(CASE WHEN status='CANCELLED' THEN 1 ELSE 0 END)` to get the correct result of **2**.

### Exercise 7. Selecting orders by status-specific thresholds

**Requirement:** get `PAID` orders of at least 500 or `PENDING` orders of at least 1000.

**Answer:**

```sql
SELECT order_id, status, amount
FROM demo_orders
WHERE (status = 'PAID' AND amount >= 500)
   OR (status = 'PENDING' AND amount >= 1000)
ORDER BY order_id;
```

Resulting IDs: **101, 104, 107, 108, 109**. You could express the same rule with searched `CASE` as in section 4; for pure filtering, direct predicates are usually clearer.

### Exercise 8. CASE and NULL

**Requirement:** orders with `priority IS NULL` must be labeled `'UNASSIGNED'`; priority 1 is `'URGENT'`; all other levels are `'NORMAL'`.

**Answer:**

```sql
SELECT
    order_id,
    CASE
        WHEN priority IS NULL THEN 'UNASSIGNED'
        WHEN priority = 1 THEN 'URGENT'
        ELSE 'NORMAL'
    END AS priority_label
FROM demo_orders
ORDER BY order_id;
```

`UNASSIGNED` orders are IDs **103, 105, 110**. Never use simple `CASE priority WHEN NULL` because equality comparison with `NULL` never matches.

## Conclusion

`CASE` turns branching rules into **a single value expression** that SQL can use in many clauses. In **filtering**, it can pick thresholds or compute conditional outcomes, though `AND`/`OR` is usually clearer for combining predicates directly. In **sorting**, `CASE` establishes business-priority status order and `NULL` placement. In **aggregation**, `SUM(CASE ...)` and `COUNT(CASE ...)` compute multiple conditional metrics within the same grouped query.

Three rules to remember: **the first matching `WHEN` branch decides the result; omitting `ELSE` returns `NULL` when no branch matches; and `COUNT`, `SUM`, and `AVG` treat `NULL` differently**. Choosing the right result per branch, writing priority order explicitly, and verifying denominators in reports will keep your `CASE` queries accurate, readable, and maintainable.
