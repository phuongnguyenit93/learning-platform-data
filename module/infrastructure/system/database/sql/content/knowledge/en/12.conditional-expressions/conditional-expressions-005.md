# Creating Flag Columns from Business Conditions

In an order-management application, database tables typically store raw facts such as order status, total amount due, amount paid, and due date. However, user interfaces and reports often need concise answers:

- Is the order **fully paid**?
- Is the order **overdue**?
- Is the order **cancelled**?
- Is the order **missing a due date**?
- Does the order belong to the **high-value** tier?

We can turn these business conditions into **flag columns** directly in the SQL result set. For example, `is_overdue = 1` indicates an overdue order, while `is_overdue = 0` indicates not overdue according to a defined rule.

The most common tool is the **`CASE WHEN ... THEN ... ELSE ... END`** expression. This lesson shows how to define clear flags, handle `NULL`, combine multiple conditions, prioritize business rules, use flags in filtering and aggregations, and decide when to compute flags dynamically versus store them persistently.

## 1. What is a flag column?

A **flag column** is a value used to represent the outcome of a condition or business decision. Flags commonly have two states:

| Flag value | Common meaning |
| --- | --- |
| `1` or `TRUE` | Condition is true |
| `0` or `FALSE` | Condition is false |

Example:

| order_id | total_amount | paid_amount | is_fully_paid |
| ---: | ---: | ---: | ---: |
| 101 | 1200000 | 1200000 | 1 |
| 102 | 300000 | 100000 | 0 |
| 103 | 500000 | 0 | 0 |

Here, the rule is **fully paid if `paid_amount >= total_amount`**.

A flag is the **result of evaluating data against a rule**, not necessarily a column physically stored in the table. SQL can produce it at query time:

```sql
SELECT
    order_id,
    total_amount,
    paid_amount,
    CASE
        WHEN paid_amount >= total_amount THEN 1
        ELSE 0
    END AS is_fully_paid
FROM shop_orders;
```

Distinguish these elements:

- **Source data:** `paid_amount`, `total_amount`, `order_status`, `due_date`.
- **Business condition:** `paid_amount >= total_amount`.
- **Derived flag column:** `is_fully_paid`, carrying `1` or `0`.
- **Multi-state business label:** `'PAID'`, `'OVERDUE'`, `'CANCELLED'`; still buildable with `CASE`, though no longer a simple binary flag.

### 1.1. Flags do not replace business rules

An “overdue” condition can be interpreted in several ways:

- Due date has passed and the order is **not fully paid**.
- Due date has passed, regardless of payment.
- Count only **active** orders.
- Exclude **cancelled or completed** orders.
- If there is no due date yet, is it **not overdue** or **undetermined**?

Before writing SQL, you must confirm the intended meaning. Two queries can both be syntactically valid yet return different flags because they reflect two different business interpretations.

## 2. Preparing the table and sample data

Primary examples use standard relational SQL syntax with **PostgreSQL** as the practice environment. Use a test database to create the `shop_orders` table:

```sql
CREATE TABLE shop_orders (
    order_id INTEGER PRIMARY KEY,
    customer_id INTEGER NOT NULL,
    order_status VARCHAR(20) NOT NULL
        CHECK (order_status IN (
            'NEW', 'CONFIRMED', 'COMPLETED', 'CANCELLED'
        )),
    total_amount NUMERIC(12, 2) NOT NULL
        CHECK (total_amount >= 0),
    paid_amount NUMERIC(12, 2) NOT NULL
        CHECK (paid_amount >= 0),
    due_date DATE,
    shipped_at TIMESTAMP
);
```

Insert nine orders:

```sql
INSERT INTO shop_orders (
    order_id, customer_id, order_status,
    total_amount, paid_amount, due_date, shipped_at
)
VALUES
    (101, 10, 'CONFIRMED', 1200000, 1200000, '2026-11-10', NULL),
    (102, 10, 'CONFIRMED',  300000,  100000, '2026-11-20', NULL),
    (103, 11, 'CANCELLED',  500000,       0, '2026-11-01', NULL),
    (104, 12, 'COMPLETED',  900000,  900000, '2026-11-12',
        '2026-11-12 16:00:00'),
    (105, 13, 'NEW',        250000,       0, NULL, NULL),
    (106, 14, 'CONFIRMED',  700000,       0, '2026-11-05', NULL),
    (107, 15, 'CONFIRMED',       0,       0, '2026-11-14', NULL),
    (108, 16, 'CONFIRMED',  700000,  700000, '2026-11-14', NULL),
    (109, 17, 'CONFIRMED',  450000,       0, NULL, NULL);
```

So that lab outputs do not change with the date you run them, we use a **fixed evaluation date of 2026-11-14** in overdue examples.

Summary of the data:

| order_id | order_status | total_amount | paid_amount | due_date | shipped_at |
| ---: | --- | ---: | ---: | --- | --- |
| 101 | CONFIRMED | 1200000 | 1200000 | 2026-11-10 | `NULL` |
| 102 | CONFIRMED | 300000 | 100000 | 2026-11-20 | `NULL` |
| 103 | CANCELLED | 500000 | 0 | 2026-11-01 | `NULL` |
| 104 | COMPLETED | 900000 | 900000 | 2026-11-12 | Non-null |
| 105 | NEW | 250000 | 0 | `NULL` | `NULL` |
| 106 | CONFIRMED | 700000 | 0 | 2026-11-05 | `NULL` |
| 107 | CONFIRMED | 0 | 0 | 2026-11-14 | `NULL` |
| 108 | CONFIRMED | 700000 | 700000 | 2026-11-14 | `NULL` |
| 109 | CONFIRMED | 450000 | 0 | `NULL` | `NULL` |

Cases intentionally embedded in the sample data: fully paid orders, partial payments, overdue, cancelled, missing due date, zero amount, and due date equal to the evaluation date.

## 3. CASE WHEN: the most common way to build flag columns

Basic form of **searched CASE**:

```sql
CASE
    WHEN condition_1 THEN value_1
    WHEN condition_2 THEN value_2
    ...
    ELSE default_value
END
```

SQL checks `WHEN` branches in logical order. The `CASE` expression returns **the value of the first `THEN` branch whose condition is `TRUE`**. If no branch matches, it returns `ELSE`; if `ELSE` is omitted, the result is `NULL`.

For a binary flag column:

```sql
CASE
    WHEN condition THEN 1
    ELSE 0
END AS flag_name
```

### 3.1. Example: fully-paid flag

```sql
SELECT
    order_id,
    total_amount,
    paid_amount,
    CASE
        WHEN paid_amount >= total_amount THEN 1
        ELSE 0
    END AS is_fully_paid
FROM shop_orders
ORDER BY order_id;
```

Flag results:

| order_id | is_fully_paid | Explanation |
| ---: | ---: | --- |
| 101 | 1 | Paid in full |
| 102 | 0 | Balance remaining |
| 103 | 0 | Unpaid |
| 104 | 1 | Paid in full |
| 105 | 0 | Unpaid |
| 106 | 0 | Unpaid |
| 107 | 1 | Both total and paid amounts are 0 |
| 108 | 1 | Paid in full |
| 109 | 0 | Unpaid |

**Boundary point:** under `paid_amount >= total_amount`, order `107` has `0 >= 0`, so its flag is `1`. If business rules do not treat zero-amount orders as “paid”, update the **condition definition**, for instance:

```sql
CASE
    WHEN total_amount > 0
         AND paid_amount >= total_amount
    THEN 1
    ELSE 0
END AS is_fully_paid
```

Do not casually switch from `>=` to `>`, because `paid_amount > total_amount` would only flag orders where the customer paid **more** than owed.

### 3.2. CASE is an expression, not an application control-flow statement

`CASE` can be placed wherever SQL accepts an **expression**: in `SELECT`, `ORDER BY`, a valid `GROUP BY`, `WHERE` conditions, or `UPDATE ... SET` assignments.

Example:

```sql
SELECT
    order_id,
    CASE
        WHEN order_status = 'CANCELLED' THEN 'Cancelled'
        ELSE 'Not cancelled'
    END AS cancellation_label
FROM shop_orders;
```

The expression does not modify `order_status` or create a new physical column. It only determines **values in the query's result set**.

### 3.3. Searched CASE vs. simple CASE

Besides `CASE WHEN condition`, SQL has **simple CASE**:

```sql
CASE order_status
    WHEN 'CANCELLED' THEN 1
    ELSE 0
END AS is_cancelled
```

The simple form compares one expression against specific values. **Searched CASE** is more flexible when combining multiple conditions:

```sql
CASE
    WHEN order_status = 'CANCELLED'
         OR order_status = 'COMPLETED'
    THEN 1
    ELSE 0
END AS is_closed
```

For flags driven by compound business rules, **searched CASE** is usually easier to read and extend.

## 4. Choosing a data type for flag columns: numeric, Boolean, or text?

The same condition can produce several representations.

### 4.1. Numeric 0/1 flags

```sql
SELECT
    order_id,
    CASE
        WHEN order_status = 'CANCELLED' THEN 1
        ELSE 0
    END AS is_cancelled
FROM shop_orders;
```

**Strength:** easy to display and supports conditional counting/aggregation with `SUM` across many DBMSs. `CASE THEN 1 ELSE 0` expressions are also relatively portable across SQL engines.

### 4.2. Boolean flags

In PostgreSQL:

```sql
SELECT
    order_id,
    CASE
        WHEN order_status = 'CANCELLED' THEN TRUE
        ELSE FALSE
    END AS is_cancelled
FROM shop_orders;
```

This can be written concisely as a logical expression:

```sql
SELECT
    order_id,
    (order_status = 'CANCELLED') AS is_cancelled
FROM shop_orders;
```

In the sample table, `order_status` is declared `NOT NULL`, so the direct expression yields `TRUE` or `FALSE`. If the source column can be `NULL`, `=` can evaluate to **`UNKNOWN`**, represented by SQL `NULL`. Use `CASE ... ELSE FALSE` when business logic treats any unconfirmed case as false.

### 4.3. Text flags

```sql
SELECT
    order_id,
    CASE
        WHEN paid_amount >= total_amount THEN 'YES'
        ELSE 'NO'
    END AS payment_flag
FROM shop_orders;
```

This style suits certain reports or data-exchange formats, though `'YES'`/`'NO'` strings can suffer inconsistent casing or spelling. In application code, Booleans usually express two-state logic better.

### 4.4. When a decision cannot be made: use a third state

If data is insufficient to decide, forcing `0` and `1` can lose information. You can keep `NULL` or use an explicit state such as `'UNKNOWN'`.

Example when due date is missing:

```sql
SELECT
    order_id,
    CASE
        WHEN due_date IS NULL THEN 'UNKNOWN'
        WHEN due_date < DATE '2026-11-14' THEN 'PAST_DUE_DATE'
        ELSE 'NOT_PAST_DUE_DATE'
    END AS due_date_state
FROM shop_orders;
```

This is a **three-state label**. It distinguishes “not enough data to evaluate” from “evaluated and not past due”.

## 5. Combining AND, OR, and NOT to build business flags

A flag does not have to rely on a single comparison.

### 5.1. Cancelled order flag

```sql
CASE
    WHEN order_status = 'CANCELLED' THEN 1
    ELSE 0
END AS is_cancelled
```

In the sample data, only order `103` gets `is_cancelled = 1`.

### 5.2. Closed order flag

Suppose business rules define “closed” as `COMPLETED` or `CANCELLED`:

```sql
CASE
    WHEN order_status IN ('COMPLETED', 'CANCELLED') THEN 1
    ELSE 0
END AS is_closed
```

In the sample data, orders `103` and `104` have `is_closed = 1`.

### 5.3. High-value order flag

Suppose orders of **1,000,000 or more** are “high value”:

```sql
CASE
    WHEN total_amount >= 1000000 THEN 1
    ELSE 0
END AS is_high_value
```

Only order `101` meets this condition in the sample table.

**Boundary rule:** `>= 1000000` includes exactly 1,000,000, whereas `> 1000000` excludes it. Query authors must align boundary operators with business specifications.

### 5.4. Shipped flag

If business rules treat a non-null `shipped_at` as proof the order was handed over to the carrier:

```sql
CASE
    WHEN shipped_at IS NOT NULL THEN 1
    ELSE 0
END AS is_shipped
```

Order `104` receives `is_shipped = 1`.

Distinguish **handed to carrier** from **delivered to customer**. `shipped_at` only proves what the system defines it to record. If you want an `is_delivered` flag, you need delivery status or delivery timestamp data—do not simply rename the flag and assume identical meaning.

## 6. Building an overdue flag from multiple conditions

Let us construct a fairly complete rule:

> An order is considered **overdue for payment** as of 2026-11-14 if its due date is before that date, the amount paid is less than the total amount due, and the order is not in `CANCELLED` or `COMPLETED` status.

Expression:

```sql
CASE
    WHEN order_status NOT IN ('CANCELLED', 'COMPLETED')
         AND due_date < DATE '2026-11-14'
         AND paid_amount < total_amount
    THEN 1
    ELSE 0
END AS is_overdue
```

Full query:

```sql
SELECT
    order_id,
    order_status,
    due_date,
    total_amount,
    paid_amount,
    CASE
        WHEN order_status NOT IN ('CANCELLED', 'COMPLETED')
             AND due_date < DATE '2026-11-14'
             AND paid_amount < total_amount
        THEN 1
        ELSE 0
    END AS is_overdue
FROM shop_orders
ORDER BY order_id;
```

In the sample data, only order **`106`** has `is_overdue = 1`.

| order_id | is_overdue | Reason |
| ---: | ---: | --- |
| 101 | 0 | Fully paid |
| 102 | 0 | Not yet due |
| 103 | 0 | Cancelled |
| 104 | 0 | Completed and fully paid |
| 105 | 0 | No due date; `ELSE` branch applies |
| 106 | 1 | Due before Nov 14, unpaid, still active |
| 107 | 0 | No unpaid balance; due exactly Nov 14 |
| 108 | 0 | Fully paid; due exactly Nov 14 |
| 109 | 0 | No due date; `ELSE` branch applies |

### 6.1. Why use a fixed date instead of CURRENT_DATE?

When learning or writing retrospective reports, the condition:

```sql
due_date < CURRENT_DATE
```

produces results that change depending on the execution date and the DBMS/session current-date semantics.

To keep practice results predictable, this lesson uses:

```sql
due_date < DATE '2026-11-14'
```

In a real application, pass the **evaluation date** as a business parameter, such as `:as_of_date` in libraries supporting named parameters, rather than hardcoding a date in SQL:

```sql
-- :as_of_date is an application-layer parameter,
-- not a universal bind syntax across all SQL drivers.
CASE
    WHEN due_date < :as_of_date
         AND paid_amount < total_amount
         AND order_status NOT IN ('CANCELLED', 'COMPLETED')
    THEN 1
    ELSE 0
END AS is_overdue
```

### 6.2. “Overdue” by date vs. by timestamp differs

If business rules define overdue **after a specific instant**, a timezone-aware `TIMESTAMP`/`TIMESTAMPTZ` column may fit better than `DATE`.

For example:

- “Overdue only after the end of Nov 14 in Vietnam time” differs from
- “Overdue past 17:00 UTC on Nov 14”.

With `DATE`, `due_date < as_of_date` means the due date is **strictly before** the evaluation date; it carries no concept of a specific hour of the day. Choose data types and comparisons that match business rules on deadlines, timezones, and boundaries.

## 7. How NULL and three-valued logic affect flags

In SQL, comparisons involving `NULL` typically do not return `TRUE` or `FALSE`, but **`UNKNOWN`**.

```sql
SELECT
    NULL = NULL        AS null_equals_null,
    NULL < DATE '2026-11-14' AS null_date_compare;
-- Both expressions yield NULL/UNKNOWN under SQL semantics.
```

With `CASE WHEN condition THEN 1 ELSE 0 END`, the `THEN` branch is taken only when the condition is **`TRUE`**. If the condition is `FALSE` **or `UNKNOWN`**, evaluation moves to the next branch or `ELSE`.

Therefore:

```sql
CASE
    WHEN due_date < DATE '2026-11-14' THEN 1
    ELSE 0
END AS is_past_due
```

returns `0` when `due_date IS NULL`. That is an **implicit decision in the formula**, which may or may not match business intent.

### 7.1. Distinguishing false from unknown

If you need to preserve the distinction:

```sql
CASE
    WHEN due_date IS NULL THEN NULL
    WHEN due_date < DATE '2026-11-14' THEN 1
    ELSE 0
END AS is_past_due
```

Possible values are:

- `1`: definitely past due date.
- `0`: definitely not past due date.
- `NULL`: due date is unknown, so it cannot be evaluated.

Omitting `ELSE` also causes `CASE` to return `NULL` when no `WHEN` branch is true. That can be useful when intentionally building a three-state flag, but error-prone if consumers expect only `0` and `1`.

### 7.2. Using IS NULL and IS NOT NULL properly

**Do not write:**

```sql
CASE
    WHEN due_date = NULL THEN 1
    ELSE 0
END AS has_missing_due_date
```

Because `due_date = NULL` never yields `TRUE`, even when `due_date` is `NULL`.

**Write:**

```sql
CASE
    WHEN due_date IS NULL THEN 1
    ELSE 0
END AS is_due_date_missing
```

In the sample data, orders `105` and `109` have `is_due_date_missing = 1`.

### 7.3. Use COALESCE carefully

`COALESCE` returns the first non-`NULL` value:

```sql
SELECT
    order_id,
    COALESCE(paid_amount, 0) AS paid_amount_for_display
FROM shop_orders;
```

However, **replacing missing data with 0** is a business choice, not merely a formatting tweak. If `paid_amount` can be `NULL` meaning “unknown how much was paid”, treating `NULL` as 0 can produce false unpaid flags.

In the sample table, `paid_amount` is `NOT NULL`, so `COALESCE` is unnecessary for this column. In real datasets, distinguish “unpaid” (`0`) from “no payment information” (`NULL`).

## 8. Creating multiple flags at once in a single SELECT

A report may need several independent answers per order:

```sql
SELECT
    order_id,
    CASE
        WHEN paid_amount >= total_amount THEN 1
        ELSE 0
    END AS is_fully_paid,
    CASE
        WHEN order_status = 'CANCELLED' THEN 1
        ELSE 0
    END AS is_cancelled,
    CASE
        WHEN shipped_at IS NOT NULL THEN 1
        ELSE 0
    END AS is_shipped,
    CASE
        WHEN due_date IS NULL THEN 1
        ELSE 0
    END AS is_due_date_missing,
    CASE
        WHEN order_status NOT IN ('CANCELLED', 'COMPLETED')
             AND due_date < DATE '2026-11-14'
             AND paid_amount < total_amount
        THEN 1
        ELSE 0
    END AS is_overdue
FROM shop_orders
ORDER BY order_id;
```

Results on the sample data:

| order_id | is_fully_paid | is_cancelled | is_shipped | is_due_date_missing | is_overdue |
| ---: | ---: | ---: | ---: | ---: | ---: |
| 101 | 1 | 0 | 0 | 0 | 0 |
| 102 | 0 | 0 | 0 | 0 | 0 |
| 103 | 0 | 1 | 0 | 0 | 0 |
| 104 | 1 | 0 | 1 | 0 | 0 |
| 105 | 0 | 0 | 0 | 1 | 0 |
| 106 | 0 | 0 | 0 | 0 | 1 |
| 107 | 1 | 0 | 0 | 0 | 0 |
| 108 | 1 | 0 | 0 | 0 | 0 |
| 109 | 0 | 0 | 0 | 1 | 0 |

These flags represent **different attributes** and are not necessarily mutually exclusive. For instance, an order could be both **fully paid** and **cancelled** if the system allows cancelling after payment while awaiting a refund. Never assume `is_cancelled = 1` forces every other flag to `0` unless explicit rules and data constraints enforce that.

### 8.1. When should you use multiple flags?

Use multiple flags when users need answers to **several independent questions**:

- Is it fully paid?
- Is it overdue?
- Is data missing?
- Has it been handed to shipping?

Use a single status label when the UI wants to show **one prioritized conclusion**. The two approaches do not completely replace each other.

## 9. Independent flags vs. prioritized status labels

Consider this label-generation rule:

1. `CANCELLED` order → `'CANCELLED'`.
2. `COMPLETED` order → `'COMPLETED'`.
3. Fully paid order → `'PAID'`.
4. Missing due date → `'MISSING_DUE_DATE'`.
5. Underpaid and past due → `'OVERDUE'`.
6. Remaining cases → `'OPEN'`.

Using multiple `WHEN` branches:

```sql
SELECT
    order_id,
    order_status,
    CASE
        WHEN order_status = 'CANCELLED' THEN 'CANCELLED'
        WHEN order_status = 'COMPLETED' THEN 'COMPLETED'
        WHEN paid_amount >= total_amount THEN 'PAID'
        WHEN due_date IS NULL THEN 'MISSING_DUE_DATE'
        WHEN due_date < DATE '2026-11-14'
             AND paid_amount < total_amount
        THEN 'OVERDUE'
        ELSE 'OPEN'
    END AS business_state
FROM shop_orders
ORDER BY order_id;
```

Result:

| order_id | business_state |
| ---: | --- |
| 101 | PAID |
| 102 | OPEN |
| 103 | CANCELLED |
| 104 | COMPLETED |
| 105 | MISSING_DUE_DATE |
| 106 | OVERDUE |
| 107 | PAID |
| 108 | PAID |
| 109 | MISSING_DUE_DATE |

### 9.1. WHEN order decides which branch is selected

A row may satisfy **multiple conditions**. For example, order `104` is both `COMPLETED` and `paid_amount >= total_amount`. Because the `COMPLETED` branch comes first, it receives `'COMPLETED'`.

If you moved `paid_amount >= total_amount` earlier, order `104` would receive `'PAID'`. Both outputs are consistent with different priority rules, yet only one matches the confirmed business policy.

A binary flag:

```sql
CASE WHEN condition THEN 1 ELSE 0 END
```

usually needs only one condition. Conversely, a **multi-state label** should be accompanied by documentation of **priority order**, preventing accidental semantic shifts when branches are reordered.

### 9.2. Do not treat CASE as a promise about every evaluation side effect

`CASE` defines branch-selection semantics, yet how a DBMS optimizes, casts, and evaluates individual expressions can vary. In particular, do not rely on `CASE` to control functions with side effects or guarantee that dangerous expressions are never evaluated at any planning stage. For division, casting, or error-prone expressions, design safe inputs and guarded conditions explicitly.

## 10. Filtering by flags: SELECT, WHERE, and CTEs

A flag column in `SELECT` **displays** the evaluation result, but does not filter rows on its own.

### 10.1. Creating the flag only, keeping all orders

```sql
SELECT
    order_id,
    CASE
        WHEN total_amount >= 1000000 THEN 1
        ELSE 0
    END AS is_high_value
FROM shop_orders
ORDER BY order_id;
```

The query returns all nine rows, simply adding the `is_high_value` column.

### 10.2. Returning only rows meeting the condition

If you only want high-value orders:

```sql
SELECT order_id, total_amount
FROM shop_orders
WHERE total_amount >= 1000000
ORDER BY order_id;
```

This returns only `order_id = 101` in the sample data.

**Difference:**

- `CASE` in `SELECT`: **labels** the selected rows.
- Predicate in `WHERE`: **excludes** non-matching rows.

When you only need to filter rows, writing the condition directly in `WHERE` is usually shorter and clearer than computing a flag and then filtering on it.

### 10.3. To filter by flag name, use a CTE or derived table

In standard SQL, an alias `is_overdue` defined in `SELECT` **cannot be referenced directly in `WHERE` at the same level**:

```sql
-- Not portable syntax:
SELECT
    order_id,
    CASE
        WHEN due_date < DATE '2026-11-14'
             AND paid_amount < total_amount
        THEN 1 ELSE 0
    END AS is_overdue
FROM shop_orders
WHERE is_overdue = 1;
```

A cleaner way is using a **CTE**:

```sql
WITH order_flags AS (
    SELECT
        order_id,
        order_status,
        due_date,
        paid_amount,
        total_amount,
        CASE
            WHEN order_status NOT IN ('CANCELLED', 'COMPLETED')
                 AND due_date < DATE '2026-11-14'
                 AND paid_amount < total_amount
            THEN 1
            ELSE 0
        END AS is_overdue
    FROM shop_orders
)
SELECT order_id, due_date, is_overdue
FROM order_flags
WHERE is_overdue = 1
ORDER BY order_id;
```

Result: order `106`.

The advantage of a CTE is that flag definition and flag consumption can be read independently. A CTE is not inherently materialized and does not guarantee output order; an outer `ORDER BY` is still needed when row order matters.

### 10.4. Derived tables work similarly

```sql
SELECT f.order_id, f.is_cancelled
FROM (
    SELECT
        order_id,
        CASE
            WHEN order_status = 'CANCELLED' THEN 1
            ELSE 0
        END AS is_cancelled
    FROM shop_orders
) AS f
WHERE f.is_cancelled = 1;
```

This returns order `103`. It demonstrates a **derived table** exposing a computed column that the outer query can filter on.

## 11. Counting and calculating ratios from flag columns

Numeric `0`/`1` flags have an advantage: they can be **aggregated** with `SUM` or conditional counting.

### 11.1. Counting fully paid and overdue orders

```sql
SELECT
    COUNT(*) AS total_orders,
    SUM(
        CASE
            WHEN paid_amount >= total_amount THEN 1
            ELSE 0
        END
    ) AS fully_paid_orders,
    SUM(
        CASE
            WHEN order_status NOT IN ('CANCELLED', 'COMPLETED')
                 AND due_date < DATE '2026-11-14'
                 AND paid_amount < total_amount
            THEN 1
            ELSE 0
        END
    ) AS overdue_orders
FROM shop_orders;
```

Result on the sample data:

| total_orders | fully_paid_orders | overdue_orders |
| ---: | ---: | ---: |
| 9 | 4 | 1 |

Because `CASE` always returns `1` or `0` for each row, `SUM` totals the rows whose flag is `1`.

### 11.2. Why doesn't COUNT(flag) count flags equal to 1?

`COUNT(expression)` counts **non-`NULL`** values, not just non-`0` values.

```sql
SELECT COUNT(
    CASE
        WHEN order_status = 'CANCELLED' THEN 1
        ELSE 0
    END
) AS misleading_count
FROM shop_orders;
-- 9, because every row returns 1 or 0, with no NULL.
```

If you want to use `COUNT`, let unmatched rows return `NULL`:

```sql
SELECT COUNT(
    CASE
        WHEN order_status = 'CANCELLED' THEN 1
        ELSE NULL
    END
) AS cancelled_count
FROM shop_orders;
-- 1
```

You can omit `ELSE NULL` since that is `CASE`'s default when no branch matches. However, when producing a **display flag** expected to contain only `0` and `1`, keep `ELSE 0` explicit.

### 11.3. PostgreSQL: COUNT FILTER

PostgreSQL supports conditional aggregation syntax:

```sql
SELECT
    COUNT(*) AS total_orders,
    COUNT(*) FILTER (
        WHERE order_status = 'CANCELLED'
    ) AS cancelled_orders,
    COUNT(*) FILTER (
        WHERE paid_amount >= total_amount
    ) AS fully_paid_orders
FROM shop_orders;
```

`FILTER` is very readable, though not every popular DBMS supports the exact same syntax. `SUM(CASE WHEN ... THEN 1 ELSE 0 END)` is usually the go-to choice when broad compatibility is required.

### 11.4. Calculating percentages

In PostgreSQL:

```sql
SELECT
    COUNT(*) AS total_orders,
    SUM(
        CASE WHEN paid_amount >= total_amount THEN 1 ELSE 0 END
    ) AS fully_paid_orders,
    100.0 * SUM(
        CASE WHEN paid_amount >= total_amount THEN 1 ELSE 0 END
    ) / NULLIF(COUNT(*), 0) AS fully_paid_percent
FROM shop_orders;
```

With nine rows and four fully paid orders, the rate is roughly **44.44%**.

Key notes:

- `100.0` ensures decimal arithmetic rather than accidental integer division in some DBMSs.
- `NULLIF(COUNT(*), 0)` prevents division by zero when the filtered dataset is empty; the percentage can be `NULL` if the denominator is 0.
- Rounding, numeric types, and percentage formatting depend on the DBMS or presentation layer.

### 11.5. Aggregating by customer

```sql
SELECT
    customer_id,
    COUNT(*) AS order_count,
    SUM(
        CASE WHEN paid_amount >= total_amount THEN 1 ELSE 0 END
    ) AS fully_paid_count
FROM shop_orders
GROUP BY customer_id
ORDER BY customer_id;
```

This produces **one row per customer** instead of one row per order. `CASE` is evaluated per order within each group, and `SUM` adds up the flags.

## 12. Flags based on data in another table: EXISTS and NOT EXISTS

Sometimes a business condition depends on **the existence of related records**, not just columns of a single table.

Suppose we have a risk-review table:

```sql
CREATE TABLE risk_review (
    review_id INTEGER PRIMARY KEY,
    order_id INTEGER NOT NULL REFERENCES shop_orders(order_id),
    review_status VARCHAR(20) NOT NULL
);

INSERT INTO risk_review (review_id, order_id, review_status)
VALUES
    (1, 102, 'OPEN'),
    (2, 102, 'OPEN'),
    (3, 106, 'RESOLVED'),
    (4, 108, 'OPEN');
```

To build a flag for **has at least one open risk review**, use `EXISTS`:

```sql
SELECT
    o.order_id,
    CASE
        WHEN EXISTS (
            SELECT 1
            FROM risk_review AS r
            WHERE r.order_id = o.order_id
              AND r.review_status = 'OPEN'
        ) THEN 1
        ELSE 0
    END AS has_open_risk_review
FROM shop_orders AS o
ORDER BY o.order_id;
```

Result: `102` and `108` get `1`; all others get `0`. Even though order `102` has **two** open reviews, it appears as **one row** in the outer result with flag `1`.

### 12.1. Why is EXISTS well suited for existence flags?

If you used `LEFT JOIN` directly:

```sql
SELECT o.order_id, r.review_id
FROM shop_orders AS o
LEFT JOIN risk_review AS r
    ON r.order_id = o.order_id
   AND r.review_status = 'OPEN';
```

order `102` appears in **two rows** because two `risk_review` rows match. If you build a flag while counting orders over the joined result, row multiplication can distort counts.

`EXISTS` asks a single question: **does at least one related row satisfy the condition?** It does not duplicate outer rows just to produce a flag.

### 12.2. Non-existence flags

`NOT EXISTS` is the natural choice for **no related records exist**:

```sql
SELECT
    o.order_id,
    CASE
        WHEN NOT EXISTS (
            SELECT 1
            FROM risk_review AS r
            WHERE r.order_id = o.order_id
        ) THEN 1
        ELSE 0
    END AS has_no_risk_review
FROM shop_orders AS o
ORDER BY o.order_id;
```

`NOT EXISTS` checks that **no row satisfies the condition**, so its behavior stays clear even when child rows have `NULL` in other columns. Still, verify the semantics of columns used in the correlation predicate, especially if a foreign key is nullable.

## 13. Direct Boolean flags vs. CASE: when to use which?

In PostgreSQL, comparison expressions have a Boolean type, so you can write:

```sql
SELECT
    order_id,
    paid_amount >= total_amount AS is_fully_paid,
    order_status = 'CANCELLED' AS is_cancelled,
    due_date IS NULL AS is_due_date_missing
FROM shop_orders;
```

This is a concise way to produce Boolean flags when **the predicate completely matches the business condition**.

Use `CASE` when you need:

- Numeric `0`/`1` flags for report compatibility.
- Changing return values to `'YES'`/`'NO'`.
- Explicit handling of `NULL`/`UNKNOWN`.
- Multiple prioritized branches.
- Expressing exceptions or policy overrides.

| Need | Pattern to consider |
| --- | --- |
| Simple Boolean in PostgreSQL | `paid_amount >= total_amount AS is_fully_paid` |
| Explicit 0/1 integer | `CASE WHEN paid_amount >= total_amount THEN 1 ELSE 0 END` |
| Return NULL when unknown | `CASE WHEN due_date IS NULL THEN NULL WHEN ... THEN 1 ELSE 0 END` |
| Exception policies | `CASE WHEN order_status = 'CANCELLED' THEN 0 WHEN ... THEN 1 ELSE 0 END` |
| Multi-state labels | `CASE WHEN ... THEN 'CANCELLED' WHEN ... THEN 'PAID' ELSE 'OPEN' END` |

**Do not shorten SQL at the expense of meaning.** A brief Boolean expression that forgets to exclude cancelled orders can emit wrong flags.

## 14. Using flags in ORDER BY, GROUP BY, and reports

### 14.1. Prioritizing overdue orders first

You can compute flags in a CTE and then sort:

```sql
WITH flagged AS (
    SELECT
        order_id,
        total_amount,
        due_date,
        CASE
            WHEN order_status NOT IN ('CANCELLED', 'COMPLETED')
                 AND due_date < DATE '2026-11-14'
                 AND paid_amount < total_amount
            THEN 1 ELSE 0
        END AS is_overdue
    FROM shop_orders
)
SELECT order_id, total_amount, due_date, is_overdue
FROM flagged
ORDER BY is_overdue DESC, due_date ASC NULLS LAST, order_id ASC;
```

This example uses PostgreSQL's `NULLS LAST`. Rows with overdue flag `1` come first, then sorted by due date and order ID.

If running on a DBMS without identical `NULLS LAST` syntax, replace it with a `CASE` expression inside `ORDER BY` to control `NULL` placement.

### 14.2. Grouping by a flag

```sql
WITH flagged AS (
    SELECT
        CASE
            WHEN order_status = 'CANCELLED' THEN 1
            ELSE 0
        END AS is_cancelled
    FROM shop_orders
)
SELECT is_cancelled, COUNT(*) AS number_of_orders
FROM flagged
GROUP BY is_cancelled
ORDER BY is_cancelled;
```

Result:

| is_cancelled | number_of_orders |
| ---: | ---: |
| 0 | 8 |
| 1 | 1 |

This produces a “how many orders in each group” summary. When grouping or aggregating across multiple flags, remember one order can contribute to **multiple independent metrics**; never add independent flag counts together and assume the sum equals total orders.

### 14.3. Flags and row limits

To fetch up to three underpaid orders, prioritizing largest amounts:

```sql
SELECT order_id, total_amount, paid_amount
FROM shop_orders
WHERE paid_amount < total_amount
ORDER BY total_amount DESC, order_id ASC
LIMIT 3;
```

In PostgreSQL/MySQL/SQLite, `LIMIT 3` selects at most three rows after filtering and sorting. Other DBMSs use equivalents like `TOP` (SQL Server) or `FETCH FIRST` (Oracle and PostgreSQL).

Do not apply `LIMIT` before filtering the target subset if the requirement is “top 3 among underpaid orders”. When sort keys can tie, add a unique tie-breaker column so top-N selection is deterministic.

## 15. Computed flags, VIEW flags, and physically stored flags

There are three common implementation approaches:

| Approach | Where does flag data live? | Characteristics |
| --- | --- | --- |
| **SELECT/CTE expression** | Only in query results | Creates no stored column, uses live data; logic can be duplicated across queries if unmanaged |
| **VIEW** | Query definition stored, computed when querying a standard view | Reuses rules across SQL statements; requires managing view definition changes |
| **Stored column or generated column** | Column exists in schema, stored or computed by the DBMS | Convenient for lookups/indexes, but requires understanding update rules, consistency, and expression limits |

### 15.1. VIEW for reusing flag definitions

In PostgreSQL:

```sql
CREATE VIEW shop_order_flags AS
SELECT
    order_id,
    customer_id,
    order_status,
    total_amount,
    paid_amount,
    due_date,
    CASE
        WHEN paid_amount >= total_amount THEN 1
        ELSE 0
    END AS is_fully_paid,
    CASE
        WHEN order_status = 'CANCELLED' THEN 1
        ELSE 0
    END AS is_cancelled
FROM shop_orders;
```

You can then query the flags:

```sql
SELECT order_id, is_fully_paid, is_cancelled
FROM shop_order_flags
WHERE is_fully_paid = 1
ORDER BY order_id;
```

A **standard view** stores the query definition rather than copying data like a physical table. When `paid_amount` in `shop_orders` changes and the DBMS runs a query against the view over live data, `is_fully_paid` is recomputed per the definition.

### 15.2. Generated columns when the expression qualifies

PostgreSQL supports generated columns for expressions meeting certain constraints. Example **on a separate test table**:

```sql
-- PostgreSQL 12+:
CREATE TABLE payment_summary_demo (
    order_id INTEGER PRIMARY KEY,
    total_amount NUMERIC(12, 2) NOT NULL,
    paid_amount NUMERIC(12, 2) NOT NULL,
    is_fully_paid BOOLEAN
        GENERATED ALWAYS AS (paid_amount >= total_amount) STORED
);
```

`is_fully_paid` is derived from columns on the same row. In `STORED` mode, the DBMS stores and updates the value whenever dependent columns change, instead of requiring the application to rewrite the flag manually.

Not every condition can go into a generated column, however. In particular, an “overdue relative to **current date**” flag depends on time and can change **even when the row itself is untouched**. You cannot write `CURRENT_DATE` in a stored generated column and expect it to flip automatically from `0` to `1` at midnight. PostgreSQL enforces *immutability* restrictions on generated column expressions.

### 15.3. When should you avoid storing flags manually?

If a row stores:

```text
total_amount = 300000
paid_amount  = 300000
is_fully_paid = 0
```

the data **contradicts** the rule `paid_amount >= total_amount`. Every monetary update must also synchronize the flag, and every write path must get it right.

For flags purely derived from source columns, computing them in queries, views, or generated columns makes consistency far easier to preserve. If the business genuinely needs to **record a historical point-in-time decision** (such as an approved risk-review outcome), that is an **independently recorded event/state**, no longer a simple derived flag.

### 15.4. Time-dependent flags vs. snapshots

Compare:

- `is_overdue_now`: depends on evaluation time; compute against the current date/time or a parameter.
- `was_overdue_at_close`: state at period close; may require storing the result, evaluation timestamp, and rule version to reproduce history.

Naming a physical column `is_overdue` without recording when it was evaluated easily misleads applications into treating stale values as current truth.

## 16. Performance and index usage

Computing flags in `SELECT` is usually straightforward, but on large tables with complex predicates, consider where computation happens and how filtering is written.

### 16.1. Filter directly on source columns when only matching rows are needed

If you only need high-value orders:

```sql
SELECT order_id, total_amount
FROM shop_orders
WHERE total_amount >= 1000000;
```

This direct predicate gives the optimizer a clear chance to use an appropriate index on `total_amount`.

Compare with:

```sql
SELECT order_id
FROM shop_orders
WHERE CASE
    WHEN total_amount >= 1000000 THEN 1
    ELSE 0
END = 1;
```

The second form expresses the same intent on the sample table, but wraps the column in an expression; optimization and index usage can differ by DBMS. When you do not need to project the flag, `WHERE total_amount >= 1000000` is much easier to read.

### 16.2. Indexes supporting overdue flags

In PostgreSQL, you might consider an index on `due_date` for orders with an unpaid balance:

```sql
-- PostgreSQL-specific, example on test data:
CREATE INDEX idx_shop_orders_unpaid_due
ON shop_orders (due_date)
WHERE order_status NOT IN ('CANCELLED', 'COMPLETED')
  AND paid_amount < total_amount;
```

The query:

```sql
SELECT order_id, due_date
FROM shop_orders
WHERE order_status NOT IN ('CANCELLED', 'COMPLETED')
  AND paid_amount < total_amount
  AND due_date < DATE '2026-11-14';
```

can leverage this *partial index* if the optimizer finds it beneficial. Never claim a query will **always** use an index: plan selection depends on table size, statistics, configuration, and predicate matching.

The key point is that the index predicate relies on **row data and stable rules**, while the evaluation date appears **in the query filter**. Never embed `CURRENT_DATE` into a partial index predicate as though today's date were permanently immutable.

### 16.3. Avoid duplicating rules uncontrollably across queries

If Report A defines “overdue” as `due_date < CURRENT_DATE`, Report B adds an unpaid condition, and Report C excludes cancelled orders, the three metrics no longer mean the same thing.

Manage rules through:

- Shared views or CTEs within a query.
- Version-controlled SQL functions or data-access logic.
- Business contracts specifying exact conditions and evaluation timestamps.
- Data-level tests covering boundary values and `NULL` cases.

You do not need an abstraction for every tiny `CASE`; prioritize ensuring **the same flag name always carries the same business definition**.

## 17. Differences across DBMSs

`CASE` is standard SQL; most numeric `THEN 1 ELSE 0` examples apply broadly. However, **Boolean types and helper syntax** vary.

| DBMS | Creating 0/1 flags | Notes on Booleans and other syntax |
| --- | --- | --- |
| PostgreSQL | `CASE WHEN ... THEN 1 ELSE 0 END` | Has a `BOOLEAN` type and `TRUE`/`FALSE` literals; allows Boolean expressions directly as columns; supports `FILTER` on aggregates. |
| MySQL | `CASE WHEN ... THEN 1 ELSE 0 END` | `BOOLEAN`/`BOOL` are typically aliases for `TINYINT(1)`; has MySQL's `IF(condition, a, b)`, though `CASE` is more portable. |
| SQLite | `CASE WHEN ... THEN 1 ELSE 0 END` | Lacks a separate Boolean storage class like PostgreSQL; commonly uses `0`/`1`, with `TRUE`/`FALSE` literals in modern versions. |
| SQL Server | `CASE WHEN ... THEN 1 ELSE 0 END` | Has the `BIT` type for flags; cannot project arbitrary Boolean predicates directly in `SELECT` like PostgreSQL; has `IIF`, though `CASE` is more standard. |
| Traditional Oracle Database | `CASE WHEN ... THEN 1 ELSE 0 END` | Versions prior to Oracle 23c lacked a SQL `BOOLEAN` column/select type like PostgreSQL, using numbers or strings instead. Newer Oracle versions add SQL BOOLEAN support depending on version scope. |

### 17.1. SQL Server: casting numeric flags to BIT

```sql
-- SQL Server:
SELECT
    order_id,
    CAST(
        CASE
            WHEN order_status = 'CANCELLED' THEN 1
            ELSE 0
        END AS BIT
    ) AS is_cancelled
FROM shop_orders;
```

`BIT` fits well when an application expects SQL Server's flag type. If you only need counts, `SUM(CASE ... THEN 1 ELSE 0 END)` remains a simple way to aggregate.

### 17.2. MySQL: IF is a dialect convenience

```sql
-- MySQL-specific:
SELECT
    order_id,
    IF(paid_amount >= total_amount, 1, 0) AS is_fully_paid
FROM shop_orders;
```

This can be written equivalently with `CASE`:

```sql
SELECT
    order_id,
    CASE
        WHEN paid_amount >= total_amount THEN 1
        ELSE 0
    END AS is_fully_paid
FROM shop_orders;
```

When writing SQL across multiple DBMSs, `CASE` is a more reusable foundation than dialect-specific conditional functions like `IF` or `IIF`.

### 17.3. CASE return types

`THEN`/`ELSE` expressions must produce result types that the DBMS can resolve and convert compatibly. For example:

```sql
CASE WHEN condition THEN 1 ELSE 'NO' END
```

can hit type-casting errors or behave differently across DBMSs because it mixes numbers and text. When building flags, stay consistent:

- Numeric: `THEN 1 ELSE 0`.
- Boolean: `THEN TRUE ELSE FALSE` on supporting DBMSs.
- Text: `THEN 'YES' ELSE 'NO'`.

Consistency ensures drivers and applications receive stable column types.

## 18. Business boundaries and edge cases to verify

Before shipping a flag column in a report, check these cases:

| Case | Question to answer |
| --- | --- |
| Amount exactly equals threshold | Use `>=` or `>`? |
| Order with total amount 0 | Should it count as fully paid? |
| Paid more than total due | Does “paid” stay `1` or is an “overpaid” flag needed? |
| Cancelled order that had collected payment | Should “fully paid” remain `1`? |
| Missing `due_date` | Overdue = `0`, `NULL`, or a separate missing-data flag? |
| Due date equals evaluation date | Does it count as overdue immediately? |
| Due time includes hour/timezone | Which instant and timezone governs comparison? |
| Invalid business status | Do we need a `CHECK` or foreign key to a status table? |
| No related records | Use `EXISTS`/`NOT EXISTS` or another rule? |
| Persisted flag | Who updates it when source data changes or midnight passes? |

These edge cases are usually **the main reason** two nearly identical `CASE` queries return different numbers. SQL syntax alone cannot decide them for the business.

## 19. Practice exercises

The exercises below use the `shop_orders` table created in section 2. Predict the flag values before reading the answers.

### Exercise 1. High-value order flag

**Requirement:** Flag orders with `total_amount >= 1000000`.

```sql
SELECT
    order_id,
    CASE
        WHEN total_amount >= 1000000 THEN 1
        ELSE 0
    END AS is_high_value
FROM shop_orders
ORDER BY order_id;
```

**Answer:** Only `order_id = 101` receives `1`.

### Exercise 2. Closed order flag

**Requirement:** `is_closed = 1` if status is `COMPLETED` or `CANCELLED`.

```sql
SELECT
    order_id,
    CASE
        WHEN order_status IN ('COMPLETED', 'CANCELLED') THEN 1
        ELSE 0
    END AS is_closed
FROM shop_orders
ORDER BY order_id;
```

**Answer:** `103` and `104` receive `1`.

### Exercise 3. Missing due-date flag

```sql
SELECT
    order_id,
    CASE
        WHEN due_date IS NULL THEN 1
        ELSE 0
    END AS is_due_date_missing
FROM shop_orders
ORDER BY order_id;
```

**Answer:** `105` and `109` receive `1`.

**Question:** Why can't `due_date = NULL` replace `IS NULL`? Because `= NULL` evaluates to `UNKNOWN`, not `TRUE`.

### Exercise 4. Overdue payment flag

**Requirement:** Overdue as of 2026-11-14 when underpaid, due date has passed, and the order is neither cancelled nor completed.

```sql
SELECT
    order_id,
    CASE
        WHEN order_status NOT IN ('CANCELLED', 'COMPLETED')
             AND due_date < DATE '2026-11-14'
             AND paid_amount < total_amount
        THEN 1
        ELSE 0
    END AS is_overdue
FROM shop_orders
ORDER BY order_id;
```

**Answer:** Only `106` receives `1`.

### Exercise 5. Fixing the “fully paid” rule for zero-amount orders

**Requirement:** Consider an order fully paid only when `total_amount > 0` and at least the total amount has been paid.

```sql
SELECT
    order_id,
    CASE
        WHEN total_amount > 0
             AND paid_amount >= total_amount
        THEN 1
        ELSE 0
    END AS is_fully_paid
FROM shop_orders
ORDER BY order_id;
```

**Answer:** `101`, `104`, `108` receive `1`; order `107` receives `0` under the revised rule.

### Exercise 6. Creating a three-state flag

**Requirement:** For `due_date`, create `is_past_due` = `1` if past due, `0` if not past due, and `NULL` if due date is missing.

```sql
SELECT
    order_id,
    CASE
        WHEN due_date IS NULL THEN NULL
        WHEN due_date < DATE '2026-11-14' THEN 1
        ELSE 0
    END AS is_past_due
FROM shop_orders
ORDER BY order_id;
```

**Answer:** `101`, `103`, `104`, `106` receive `1`; `102`, `107`, `108` receive `0`; `105` and `109` receive `NULL`.

**Note:** This is a “due date has passed” flag, **not** an “overdue payment” flag. Thus cancelled order `103` and fully paid order `104` still get `is_past_due = 1`.

### Exercise 7. Counting cancelled orders

```sql
SELECT
    SUM(
        CASE
            WHEN order_status = 'CANCELLED' THEN 1
            ELSE 0
        END
    ) AS cancelled_count
FROM shop_orders;
```

**Answer:** `1`.

**Follow-up question:** Does `COUNT(CASE WHEN ... THEN 1 ELSE 0 END)` return 1? No, on the sample data it returns **9** because both `0` and `1` are non-`NULL`.

### Exercise 8. Finding orders with open risk reviews

After creating `risk_review` in section 12:

```sql
SELECT
    o.order_id,
    CASE
        WHEN EXISTS (
            SELECT 1
            FROM risk_review AS r
            WHERE r.order_id = o.order_id
              AND r.review_status = 'OPEN'
        ) THEN 1 ELSE 0
    END AS has_open_risk_review
FROM shop_orders AS o
ORDER BY o.order_id;
```

**Answer:** `102` and `108` get flag `1`. Order `102` has two reviews yet still appears only once.

### Exercise 9. Creating a prioritized status label

**Requirement:** Prioritize `CANCELLED`, then `COMPLETED`, then `PAID`, then `OVERDUE`, and finally `OPEN`.

One solution:

```sql
SELECT
    order_id,
    CASE
        WHEN order_status = 'CANCELLED' THEN 'CANCELLED'
        WHEN order_status = 'COMPLETED' THEN 'COMPLETED'
        WHEN paid_amount >= total_amount THEN 'PAID'
        WHEN order_status NOT IN ('CANCELLED', 'COMPLETED')
             AND due_date < DATE '2026-11-14'
             AND paid_amount < total_amount
        THEN 'OVERDUE'
        ELSE 'OPEN'
    END AS business_state
FROM shop_orders
ORDER BY order_id;
```

**Question:** How does this differ from the example in section 9? It **lacks** the `MISSING_DUE_DATE` state; orders `105` and `109` receive `OPEN`. This shows how omitting an exception branch changes output semantics while remaining valid SQL.

### Exercise 10. Calculating the overdue order percentage

```sql
SELECT
    COUNT(*) AS total_orders,
    SUM(
        CASE
            WHEN order_status NOT IN ('CANCELLED', 'COMPLETED')
                 AND due_date < DATE '2026-11-14'
                 AND paid_amount < total_amount
            THEN 1 ELSE 0
        END
    ) AS overdue_count,
    100.0 * SUM(
        CASE
            WHEN order_status NOT IN ('CANCELLED', 'COMPLETED')
                 AND due_date < DATE '2026-11-14'
                 AND paid_amount < total_amount
            THEN 1 ELSE 0
        END
    ) / NULLIF(COUNT(*), 0) AS overdue_percent
FROM shop_orders;
```

**Answer:** `total_orders = 9`, `overdue_count = 1`, and the percentage is approximately **11.11%**.

## 20. Workflow for designing maintainable flag columns

When asked to “add a flag” in a report or API, follow this sequence:

1. **State the condition in business terms.** Example: “overdue when past due date, underpaid, and neither closed nor cancelled”.
2. **Identify data sources.** Which columns are needed, and is data from related tables required?
3. **Define boundaries.** Use `>` or `>=`? Which timezone defines “today”?
4. **Handle missing data.** Does `NULL` mean “false”, “unknown”, or a distinct state?
5. **Choose the flag type.** Boolean, `0`/`1` number, `YES/NO` string, or multi-state label?
6. **Set priority order if multiple branches exist.** In multi-`WHEN` `CASE`, the first true branch wins.
7. **Name clearly.** `is_fully_paid`, `is_overdue`, and `is_due_date_missing` are far clearer than `flag1` or `status2`.
8. **Decide computation scope.** Compute in `SELECT`, a CTE, a view, or persist? For time-dependent flags, make the evaluation timestamp explicit.
9. **Use properly in filters and aggregates.** `SUM(CASE ... THEN 1 ELSE 0 END)` counts matching rows; `COUNT(CASE ... THEN 1 ELSE 0 END)` does not.
10. **Keep definitions consistent.** The same flag name must mean the same thing across reports, APIs, and applications.

**Key takeaway:** `CASE WHEN ... THEN ... ELSE ... END` is a versatile way to express conditional branching in SQL. To create **flag columns from business conditions**, the most critical step is pinning down exact rules and edge cases before translating them into an expression. When missing values, timestamps, priority order, and return types are all specified explicitly, flags remain dependable across queries, reports, and inter-system integrations.
