# Filtering Columns with NULL According to Business Requirements

An order without a delivery date could be an **undelivered** order, a **cancelled** order, or an order already delivered whose delivery date **has not yet been recorded** in the system. Similarly, an amount column equal to `0` differs from an amount column containing `NULL`: the number 0 is a known value, whereas `NULL` indicates no known value exists in the data context.

When filtering data in SQL, the key question is not merely "does this column have `NULL`?" but also **"what business meaning does `NULL` carry in this column, and which subset of records must be kept?"**. This lesson explains how to translate requirements such as "paid but not yet shipped", "missing price", "not yet reviewed", and "missing verification info" into `WHERE` conditions that behave accurately with `NULL` logic.

Hands-on examples use **PostgreSQL** and a temporary dataset. General principles like `IS NULL`, `IS NOT NULL`, and three-valued logic apply across other SQL database systems as well; syntax differences are noted in a dedicated section.

## 1. Distinguishing "no value" from a concrete value

SQL uses the special marker **`NULL`** to represent the absence of a SQL value. Depending on data rules, this can mean "unknown", "not entered", "not applicable", or "has not happened yet." `NULL` **does not have a single fixed business meaning by default**.

| Value in column | SQL-level meaning | Example business meaning |
| --- | --- | --- |
| `NULL` | No known value in the column | Shipping date not yet recorded |
| `0` | Has a numeric value of zero | Shipping fee is 0 |
| `''` | Has an empty string value in PostgreSQL | User left the code field blank |
| `'N/A'` | Three-character text string | Legacy system's "not applicable" convention |
| `FALSE` | Has a boolean value of false | Reviewed and concluded "failed" |
| `DATE '2026-03-01'` | Has a specific date value | Recorded ship date of 2026-03-01 |

For example, if a `reviewed` column has three states `TRUE`, `FALSE`, and `NULL`, a design might define:

- `TRUE`: staff reviewed and approved.
- `FALSE`: staff reviewed and rejected.
- `NULL`: no review outcome yet.

Under this data contract, "no review outcome yet" selects only `NULL`, while "rejected or no outcome yet" selects both `FALSE` and `NULL`. The two requirements must use different conditions.

**Before writing `WHERE`, define what `NULL` means for each column**, including the possibility of sentinel values like empty strings, `'N/A'`, or `-1`.

## 2. Creating a practice dataset with multiple missing states

The main examples are written for **PostgreSQL**. Run them in a practice database using an account permitted to create temporary tables. A `TEMP TABLE` exists only for the connection session. If a temporary table with the same name already exists in your session, open a new session or rename it before re-running.

```sql
CREATE TEMP TABLE orders_null_lab (
    order_id       INTEGER PRIMARY KEY,
    customer_name  TEXT NOT NULL,
    payment_status TEXT,
    shipped_at     DATE,
    delivered_at   DATE,
    cancelled_at   DATE,
    tracking_code  TEXT,
    order_total    NUMERIC(10, 2),
    reviewed       BOOLEAN
);

INSERT INTO orders_null_lab (
    order_id, customer_name, payment_status,
    shipped_at, delivered_at, cancelled_at,
    tracking_code, order_total, reviewed
)
VALUES
    (1, 'An',   'PAID',
        DATE '2026-03-01', DATE '2026-03-03', NULL,
        'DH001', 120.00, TRUE),

    (2, 'Bình', 'PAID',
        NULL, NULL, NULL,
        NULL, 80.00, NULL),

    (3, 'Chi',  'PENDING',
        NULL, NULL, NULL,
        NULL, 50.00, FALSE),

    (4, 'Dũng', NULL,
        NULL, NULL, NULL,
        '', 40.00, NULL),

    (5, 'Hà',   'PAID',
        DATE '2026-03-02', NULL, NULL,
        ' DH005 ', NULL, FALSE),

    (6, 'Lan',  'CANCELLED',
        NULL, NULL, DATE '2026-03-04',
        NULL, 0.00, TRUE),

    (7, 'Minh', 'PAID',
        DATE '2026-03-05', DATE '2026-03-06', NULL,
        NULL, 95.00, NULL),

    (8, 'Nga',  'PENDING',
        NULL, NULL, NULL,
        'N/A', NULL, NULL);
```

Inspect the data:

```sql
SELECT order_id,
       customer_name,
       payment_status,
       shipped_at,
       delivered_at,
       cancelled_at,
       tracking_code,
       order_total,
       reviewed
FROM orders_null_lab
ORDER BY order_id;
```

The cases are intentionally varied:

| Order | Key state |
| --- | --- |
| 1 – An | Paid, has ship and delivery dates |
| 2 – Bình | Paid, but ship date not recorded; `reviewed` is `NULL` |
| 3 – Chi | Unpaid; `reviewed = FALSE` |
| 4 – Dũng | Unknown payment status; tracking code is an empty string |
| 5 – Hà | Shipped, delivery date not recorded; missing `order_total` |
| 6 – Lan | Cancelled; total amount is `0`; reviewed as `TRUE` |
| 7 – Minh | Delivered, but no tracking code in data |
| 8 – Nga | Unpaid; tracking code holds `'N/A'`; missing `order_total` |

The dates and states in this table are **sample data only**. In a real system, "ship date not recorded" is not enough by itself to prove a parcel has not physically shipped; conclusions must follow rules about data sources and order states.

## 3. Correct syntax for filtering NULL values

Two fundamental checks:

```sql
column_name IS NULL
column_name IS NOT NULL
```

Example: finding orders without a ship date:

```sql
SELECT order_id, customer_name
FROM orders_null_lab
WHERE shipped_at IS NULL
ORDER BY order_id;
```

The result is orders **2, 3, 4, 6, 8**. The SQL only determines that `shipped_at` lacks a value; the list still includes unpaid and cancelled orders. If the requirement is "paid but not yet shipped", we must add the business status conditions shown later.

Finding orders that already have a ship date:

```sql
SELECT order_id, customer_name, shipped_at
FROM orders_null_lab
WHERE shipped_at IS NOT NULL
ORDER BY order_id;
```

The result is orders **1, 5, 7**.

### Why is `= NULL` wrong?

The following syntax fails to filter `NULL` rows in PostgreSQL:

```sql
-- Wrong way to check for NULL
SELECT order_id
FROM orders_null_lab
WHERE shipped_at = NULL;
```

Similarly:

```sql
-- Wrong way to check for non-NULL values
SELECT order_id
FROM orders_null_lab
WHERE shipped_at <> NULL;
```

In standard SQL, ordinary comparisons with `NULL` return **UNKNOWN**. `WHERE` keeps only rows where the condition evaluates to **TRUE**, so neither query returns the intended rows.

To filter properly:

| Intent | Correct syntax |
| --- | --- |
| Value is missing | `column IS NULL` |
| Value is present | `column IS NOT NULL` |
| Concrete value equals `'PAID'` | `column = 'PAID'` |
| Value differs from `'PAID'` excluding `NULL` | `column <> 'PAID'` |
| Different from `'PAID'` or `NULL` | `column IS NULL OR column <> 'PAID'` |

PostgreSQL also offers `IS DISTINCT FROM` to compare while treating `NULL` as a distinct case; that is explained later.

## 4. Three-valued logic decides which rows pass WHERE

The `WHERE` clause evaluates conditions as **TRUE**, **FALSE**, or **UNKNOWN**. Only `TRUE` results are kept.

Suppose we are filtering `payment_status`:

| `payment_status` value | `payment_status = 'PAID'` | `payment_status <> 'PAID'` |
| --- | --- | --- |
| `'PAID'` | TRUE | FALSE |
| `'PENDING'` | FALSE | TRUE |
| `NULL` | UNKNOWN | UNKNOWN |

On the sample data:

```sql
SELECT order_id, payment_status
FROM orders_null_lab
WHERE payment_status <> 'PAID'
ORDER BY order_id;
```

The result includes **3, 6, 8**, excluding order **4** because order 4's `payment_status` is `NULL`.

Likewise, adding `NOT` does not turn UNKNOWN into TRUE:

```sql
SELECT order_id, payment_status
FROM orders_null_lab
WHERE NOT (payment_status = 'PAID')
ORDER BY order_id;
```

The result is still **3, 6, 8**. Logically:

| Condition `p` | `NOT p` |
| --- | --- |
| TRUE | FALSE |
| FALSE | TRUE |
| UNKNOWN | UNKNOWN |

If the requirement is **"retrieve all orders not recorded as paid, including unknown statuses"**, state it explicitly:

```sql
SELECT order_id, payment_status
FROM orders_null_lab
WHERE payment_status <> 'PAID'
   OR payment_status IS NULL
ORDER BY order_id;
```

Now the result includes **3, 4, 6, 8**.

**Pay attention to meaning:** "different from `PAID`" and "not confirmed as `PAID`" can be two distinct requirements. If `NULL` means "status not yet received from the payment gateway", do not blindly treat it as "payment failed"; it may belong in a separate inspection queue.

### Logical operations involving UNKNOWN

| `p` | `q` | Expression | Result |
| --- | --- | --- | --- |
| TRUE | UNKNOWN | `p AND q` | UNKNOWN |
| FALSE | UNKNOWN | `p AND q` | FALSE |
| TRUE | UNKNOWN | `p OR q` | TRUE |
| FALSE | UNKNOWN | `p OR q` | UNKNOWN |

How `AND`, `OR`, and `NULL` interact determines which rows are retained; conditions cannot be read like simple two-valued booleans in an ordinary programming language.

## 5. Turning business requirements into filter conditions

### 5.1. "Paid, but ship date not yet recorded"

Required conditions:

1. Payment status is confirmed as `PAID`.
2. No ship date yet (`shipped_at IS NULL`).
3. No cancellation date (`cancelled_at IS NULL`).

```sql
SELECT order_id, customer_name, payment_status
FROM orders_null_lab
WHERE payment_status = 'PAID'
  AND shipped_at IS NULL
  AND cancelled_at IS NULL
ORDER BY order_id;
```

The result is only **order 2 – Bình**.

Filtering only `shipped_at IS NULL` would pull unpaid and cancelled orders into the report. A `NULL` column must therefore be combined with related status fields to answer operational questions accurately.

### 5.2. "Payment unconfirmed or awaiting payment"

Suppose the review set includes only orders without a payment status and orders with `PENDING`, while excluding cancelled orders:

```sql
SELECT order_id, payment_status, cancelled_at
FROM orders_null_lab
WHERE cancelled_at IS NULL
  AND (
       payment_status IS NULL
       OR payment_status = 'PENDING'
  )
ORDER BY order_id;
```

The result includes **3, 4, 8**.

If you need to distinguish missing-data rows from pending rows:

```sql
SELECT order_id,
       CASE
           WHEN payment_status IS NULL THEN 'Status not received'
           WHEN payment_status = 'PENDING' THEN 'Awaiting payment'
           ELSE 'Other status'
       END AS payment_group
FROM orders_null_lab
WHERE cancelled_at IS NULL
  AND (
       payment_status IS NULL
       OR payment_status = 'PENDING'
  )
ORDER BY order_id;
```

The query uses `CASE` to display the two reasons separately. `payment_group` is a result column and does not modify the stored `payment_status`.

### 5.3. "Missing total amount" vs. "total amount equals 0"

```sql
-- Orders missing total-amount data
SELECT order_id, order_total
FROM orders_null_lab
WHERE order_total IS NULL
ORDER BY order_id;

-- Orders with total amount equal to 0
SELECT order_id, order_total
FROM orders_null_lab
WHERE order_total = 0
ORDER BY order_id;
```

The first query returns **5, 8**; the second returns **6**.

Even though a total of 0 may warrant business review, `0` is still a **recorded value**, unlike a missing value. Do not write `COALESCE(order_total,0) = 0` when the goal is distinguishing "missing price" from "zero price": that expression merges the two groups.

To filter **orders that have a positive total amount**:

```sql
SELECT order_id, order_total
FROM orders_null_lab
WHERE order_total IS NOT NULL
  AND order_total > 0
ORDER BY order_id;
```

The result is **1, 2, 3, 4, 7**. In this SQL query, `order_total > 0` already excludes `NULL` due to UNKNOWN, though adding `IS NOT NULL` can make the business intent clearer.

### 5.4. "Not yet reviewed" vs. "reviewed and rejected"

Using the `reviewed` definition from the start of the lesson:

```sql
-- Only orders with no review result yet
SELECT order_id, reviewed
FROM orders_null_lab
WHERE reviewed IS NULL
ORDER BY order_id;

-- Only orders whose review result is FALSE
SELECT order_id, reviewed
FROM orders_null_lab
WHERE reviewed IS FALSE
ORDER BY order_id;
```

Orders with no result yet are **2, 4, 7, 8**; orders rated `FALSE` are **3, 5**.

If the business requirement says **"continue processing all orders that have not passed approval, including unreviewed ones"**, PostgreSQL allows:

```sql
SELECT order_id, reviewed
FROM orders_null_lab
WHERE reviewed IS NOT TRUE
ORDER BY order_id;
```

The result includes **2, 3, 4, 5, 7, 8**. `IS NOT TRUE` accepts both `FALSE` and `UNKNOWN` (`NULL` column values). Equivalently for a boolean column:

```sql
WHERE reviewed IS FALSE
   OR reviewed IS NULL
```

Boolean support and `IS [NOT] TRUE` syntax vary across DBMSs. If an engine lacks a standalone SQL boolean type, a `0/1/NULL` convention must be documented and filtered according to the actual column type.

### 5.5. "Has a ship date, but lacks a valid tracking code"

A tracking code in the example can be `NULL`, an empty string, `'N/A'`, or a code with surrounding spaces.

Checking only `tracking_code IS NULL` misses empty-string entries. If business rules treat empty strings and `'N/A'` as "no usable code", PostgreSQL can filter:

```sql
SELECT order_id, shipped_at, tracking_code
FROM orders_null_lab
WHERE shipped_at IS NOT NULL
  AND NULLIF(
        NULLIF(UPPER(TRIM(tracking_code)), ''),
        'N/A'
      ) IS NULL
ORDER BY order_id;
```

The result is **order 7 – Minh**.

The expression runs in order:

- `TRIM` strips whitespace from both ends of the code.
- `UPPER` is used when `n/a` and `N/A` carry the same meaning.
- `NULLIF(..., '')` turns empty strings into `NULL`.
- `NULLIF(..., 'N/A')` turns the `'N/A'` marker into `NULL`.
- `IS NULL` filters the final rows lacking a usable code.

Uppercasing is only appropriate if **the code check is case-insensitive**. If `Ab12` differs from `AB12`, design missing-value detection rules so real codes never change meaning.

**Remember:** normalizing inside `WHERE` only changes how the check runs; it does not alter `tracking_code` stored in the table.

## 6. Parentheses when combining AND and OR

`AND` has higher precedence than `OR` in standard SQL. This is a frequent bug source when filtering rows that include `NULL`.

Requirement: "Orders **not cancelled** whose payment status is **pending or undetermined**".

Correctly written:

```sql
SELECT order_id
FROM orders_null_lab
WHERE cancelled_at IS NULL
  AND (payment_status = 'PENDING' OR payment_status IS NULL)
ORDER BY order_id;
```

Result: **3, 4, 8**.

If written without parentheses:

```sql
SELECT order_id
FROM orders_null_lab
WHERE cancelled_at IS NULL
  AND payment_status IS NULL
   OR payment_status = 'PENDING'
ORDER BY order_id;
```

SQL parses this as:

```text
(cancelled_at IS NULL AND payment_status IS NULL)
OR payment_status = 'PENDING'
```

In the current dataset, that query also returns 3, 4, 8 because there is no cancelled `PENDING` order. Yet tomorrow, if an order has `payment_status = 'PENDING'` and `cancelled_at IS NOT NULL`, the second query will wrongly select it. The two queries are not business-equivalent even though they happen to match on sample data.

To illustrate the difference on a concrete row without editing the table, try:

```sql
WITH example(cancelled_at, payment_status) AS (
    VALUES (DATE '2026-03-04', 'PENDING'::TEXT)
)
SELECT
    cancelled_at IS NULL
      AND (payment_status = 'PENDING' OR payment_status IS NULL)
        AS correct_filter,
    cancelled_at IS NULL
      AND payment_status IS NULL
      OR payment_status = 'PENDING'
        AS filter_without_parentheses
FROM example;
```

The output has `correct_filter = FALSE` while `filter_without_parentheses = TRUE`. Parentheses should reflect **the grouping in the business requirement**, rather than relying on readers to mentally parse precedence.

## 7. Comparing inequality while accounting for NULL: IS DISTINCT FROM

In PostgreSQL, `IS DISTINCT FROM` compares two values and produces TRUE/FALSE even when `NULL` is involved:

```sql
SELECT order_id, payment_status
FROM orders_null_lab
WHERE payment_status IS DISTINCT FROM 'PAID'
ORDER BY order_id;
```

Result: **3, 4, 6, 8**. Semantically, this query is equivalent to:

```sql
WHERE payment_status <> 'PAID'
   OR payment_status IS NULL
```

Comparison table:

| Value `a` | Value `b` | `a <> b` | `a IS DISTINCT FROM b` |
| --- | --- | --- | --- |
| `'PAID'` | `'PAID'` | FALSE | FALSE |
| `'PENDING'` | `'PAID'` | TRUE | TRUE |
| `NULL` | `'PAID'` | UNKNOWN | TRUE |
| `NULL` | `NULL` | UNKNOWN | FALSE |

Similarly, `IS NOT DISTINCT FROM` expresses "equal when treating two `NULL`s as the same missing state":

```sql
SELECT NULL::TEXT IS NOT DISTINCT FROM NULL::TEXT
       AS two_missing_values_match;
```

The result is `TRUE`. This **does not change** the rule for `=`: `NULL = NULL` is still UNKNOWN.

`IS [NOT] DISTINCT FROM` comes from standard SQL and is supported by many modern DBMSs, though support varies by product and version. MySQL provides the `NULL`-safe equality operator `<=>`. When porting SQL, use the syntax supported by the target DBMS instead of assuming every engine accepts the same form.

## 8. Filtering after LEFT JOIN: NULL can come from two sources

In a single-table query, `NULL` can be a value stored in a row. With **`LEFT JOIN`**, there is a second case: the DBMS fills right-side columns with `NULL` when **no matching row is found**.

Create another temporary table tracking order verification flags:

```sql
CREATE TEMP TABLE order_flags_null_lab (
    order_id    INTEGER PRIMARY KEY,
    flag_status TEXT
);

INSERT INTO order_flags_null_lab (order_id, flag_status)
VALUES
    (1, 'VERIFIED'),
    (2, NULL),
    (3, 'REVIEW'),
    (5, 'VERIFIED'),
    (6, 'REVIEW');
```

Here:

- Orders **1, 5** have verification status `VERIFIED`.
- Order **2** **has a verification record**, yet `flag_status = NULL`.
- Orders **3, 6** have a `REVIEW` record.
- Orders **4, 7, 8** **have no row** in `order_flags_null_lab`.

### 8.1. A NULL right-side column does not prove "no record exists"

```sql
SELECT o.order_id, f.order_id AS matched_flag_id, f.flag_status
FROM orders_null_lab AS o
LEFT JOIN order_flags_null_lab AS f
  ON f.order_id = o.order_id
WHERE f.flag_status IS NULL
ORDER BY o.order_id;
```

The result includes **2, 4, 7, 8**:

- Order 2 has a real `f` row, but `flag_status` inside that row is `NULL`.
- Orders 4, 7, 8 have no matching `f` row; `LEFT JOIN` produces `NULL` on the right side.

If the requirement is **"orders with no verification record at all"**, check the non-nullable key of the right-hand table:

```sql
SELECT o.order_id
FROM orders_null_lab AS o
LEFT JOIN order_flags_null_lab AS f
  ON f.order_id = o.order_id
WHERE f.order_id IS NULL
ORDER BY o.order_id;
```

The result is only **4, 7, 8**. `f.order_id` is a `NOT NULL` primary key, so a `NULL` there after `LEFT JOIN` indicates no matching row existed.

### 8.2. Moving a condition from ON to WHERE changes the result

This query:

```sql
SELECT o.order_id, f.flag_status
FROM orders_null_lab AS o
LEFT JOIN order_flags_null_lab AS f
  ON f.order_id = o.order_id
WHERE f.flag_status = 'VERIFIED'
ORDER BY o.order_id;
```

returns only orders **1, 5**. `WHERE f.flag_status = 'VERIFIED'` discards unmatched rows because their right-side column is `NULL`, making the result in this case behave like an inner join keeping only verified rows.

Meanwhile:

```sql
SELECT o.order_id, f.flag_status
FROM orders_null_lab AS o
LEFT JOIN order_flags_null_lab AS f
  ON f.order_id = o.order_id
 AND f.flag_status = 'VERIFIED'
ORDER BY o.order_id;
```

still returns **all eight orders**; only orders with a `VERIFIED` record have a non-`NULL` `f.flag_status`. Conditions inside `ON` restrict **which right-hand rows are allowed to match**, while `LEFT JOIN` still preserves every left-hand row.

To find orders **without a VERIFIED record**, including orders with no flag row and orders with another flag:

```sql
SELECT o.order_id
FROM orders_null_lab AS o
LEFT JOIN order_flags_null_lab AS f
  ON f.order_id = o.order_id
 AND f.flag_status = 'VERIFIED'
WHERE f.order_id IS NULL
ORDER BY o.order_id;
```

Result: **2, 3, 4, 6, 7, 8**. This is a form of **anti-join**: excluding orders that have a `VERIFIED` record.

## 9. Using NOT EXISTS to find rows without a matching relation

`NOT EXISTS` fits when the business requirement is about **the existence of a related record**, such as "orders without a verification record."

```sql
SELECT o.order_id, o.customer_name
FROM orders_null_lab AS o
WHERE NOT EXISTS (
    SELECT 1
    FROM order_flags_null_lab AS f
    WHERE f.order_id = o.order_id
)
ORDER BY o.order_id;
```

Result: **4, 7, 8**.

`EXISTS` and `NOT EXISTS` care only **whether the subquery returns at least one row**, regardless of whether other columns inside that row are `NULL`. This makes them a natural way to express **missing related records**.

### Watch out for NOT IN with a NULL value in the list

Suppose an exclusion list accidentally contains `NULL`:

```sql
SELECT order_id
FROM orders_null_lab
WHERE order_id NOT IN (1, NULL)
ORDER BY order_id;
```

In PostgreSQL, this query **returns no rows**. For any `order_id` other than 1, `order_id IN (1, NULL)` evaluates to UNKNOWN because of the comparison with `NULL`; negating UNKNOWN stays UNKNOWN, so `WHERE` drops the row. Order 1 is excluded because it is in the list.

To filter rows lacking a matching record, use `NOT EXISTS` as shown above. If you still use `NOT IN (subquery)`, ensure the subquery column cannot yield `NULL` and understand the comparison semantics.

Do not generalize that `NOT IN` is always broken: when the list contains **non-NULL** values and the left-hand value is handled properly, it works as intended. The risk enters when `NULL` is involved.

## 10. Normalizing missing values before filtering

There are two common sources of "missing":

1. The column genuinely holds `NULL`.
2. The column holds a sentinel value representing "missing", such as `''`, `'   '`, `'N/A'`, or `-1`.

`IS NULL` detects only the first case. To group sentinel values under "missing", identify **the column's normalization rules**.

### Empty strings and whitespace

In PostgreSQL:

```sql
-- Detect only genuine NULL
WHERE tracking_code IS NULL

-- Detect NULL, empty string, and whitespace-only strings
WHERE NULLIF(TRIM(tracking_code), '') IS NULL
```

`TRIM(NULL)` returns `NULL`; `TRIM('   ')` returns an empty string; `NULLIF('', '')` returns `NULL`. Thus the second clause captures both cases.

### N/A markers

```sql
SELECT order_id, tracking_code
FROM orders_null_lab
WHERE NULLIF(
        NULLIF(UPPER(TRIM(tracking_code)), ''),
        'N/A'
      ) IS NULL
ORDER BY order_id;
```

On the sample data, the result includes **2, 3, 4, 6, 7, 8**. Order 1 has `DH001`; order 5 has `' DH005 '`, which after `TRIM` is a valid code.

The `'N/A'` rule should only be applied when the source data truly uses that token to mean missing. If a system permits `N/A` as a valid item code, you cannot blindly convert it to `NULL`.

### COALESCE can erase distinctions

`COALESCE(expression, fallback)` returns the first non-`NULL` value:

```sql
SELECT order_id,
       COALESCE(order_total, 0) AS display_total
FROM orders_null_lab
ORDER BY order_id;
```

This creates a **display value** when a report needs a number. Yet if you filter with:

```sql
SELECT order_id
FROM orders_null_lab
WHERE COALESCE(order_total, 0) = 0
ORDER BY order_id;
```

the result includes **5, 6, 8**, because orders 5 and 8 have `NULL` replaced with 0 while order 6 has a true 0. If the requirement is "missing price", use `order_total IS NULL`. If the requirement is "price equals 0", use `order_total = 0`.

**Principle:** use `COALESCE` to replace `NULL` only when the business accepts merging missing values into a fallback value.

## 11. Optional filter parameters: "all", "missing", or "present"

A search screen often has a status filter. Users may select:

- **All**: no status filter.
- **Missing status**: only rows with `payment_status IS NULL`.
- **Has status**: only rows with `payment_status IS NOT NULL`.
- **Equals a specific status**: e.g. `'PAID'`.

These four intents should not be encoded with a single `NULL` parameter alone, because `NULL` in a **filter parameter** may mean "do not filter", whereas `NULL` in a **data column** means "no value yet."

PostgreSQL example simulating a filter with an explicit mode:

```sql
WITH filter_params AS (
    SELECT 'missing'::TEXT AS filter_mode,
           NULL::TEXT AS wanted_status
)
SELECT o.order_id, o.payment_status
FROM orders_null_lab AS o
CROSS JOIN filter_params AS p
WHERE p.filter_mode = 'all'
   OR (p.filter_mode = 'missing'
       AND o.payment_status IS NULL)
   OR (p.filter_mode = 'present'
       AND o.payment_status IS NOT NULL)
   OR (p.filter_mode = 'equals'
       AND o.payment_status = p.wanted_status)
ORDER BY o.order_id;
```

With `filter_mode = 'missing'`, the result is only **order 4**. Switching `filter_mode` to `'present'` returns the remaining seven orders. Switching to `'equals'` with `wanted_status = 'PAID'` returns orders **1, 2, 5, 7**.

A common application pattern is:

```sql
-- Conceptual pattern: a NULL parameter means do not apply the filter
WHERE (:status_filter IS NULL OR payment_status = :status_filter)
```

This is **not PostgreSQL syntax usable directly in psql**; `:status_filter` merely illustrates a named parameter in an application/framework layer. This works for the "all" choice, yet **you cannot use the same `NULL` parameter value to simultaneously ask for "only rows where the column is NULL"**. When both capabilities are needed, use a separate mode variable like the `filter_mode` example.

Queries with multiple parameter-dependent `OR` conditions may also warrant reviewing execution plans and index design on large datasets; clear semantics are the starting point before tuning.

## 12. Counting records by NULL status

Sometimes the requirement is not fetching individual rows, but **counting** rows with or without values.

### COUNT(*) vs. COUNT(column)

```sql
SELECT COUNT(*)             AS total_orders,
       COUNT(payment_status) AS known_payment_statuses,
       COUNT(order_total)    AS orders_with_total
FROM orders_null_lab;
```

On the sample data:

- `COUNT(*) = 8` because it counts all rows.
- `COUNT(payment_status) = 7` because it skips order 4 where `payment_status IS NULL`.
- `COUNT(order_total) = 6` because it skips orders 5 and 8 where `order_total IS NULL`.

Do not use `COUNT(column)` if you want to count **all rows** in a group regardless of whether that column is missing.

### Counting specific conditions

PostgreSQL supports the `FILTER` clause in aggregate functions:

```sql
SELECT
    COUNT(*) AS total_orders,
    COUNT(*) FILTER (WHERE payment_status IS NULL)
        AS missing_payment_status,
    COUNT(*) FILTER (WHERE order_total IS NULL)
        AS missing_order_total,
    COUNT(*) FILTER (WHERE reviewed IS NOT TRUE)
        AS not_confirmed_review,
    COUNT(*) FILTER (
        WHERE payment_status = 'PAID'
          AND shipped_at IS NULL
          AND cancelled_at IS NULL
    ) AS paid_without_shipped_date
FROM orders_null_lab;
```

The results are **8, 1, 2, 6, 1**, respectively. The condition inside `FILTER` counts only rows where the expression evaluates to TRUE.

If a DBMS does not support `FILTER`, use `SUM(CASE WHEN ... THEN 1 ELSE 0 END)`:

```sql
SELECT SUM(
           CASE WHEN order_total IS NULL THEN 1 ELSE 0 END
       ) AS missing_order_total
FROM orders_null_lab;
```

The result is **2** on this dataset. When counting by business state, name output columns after their real meaning, such as `paid_without_shipped_date`, rather than overly vague labels like `missing`.

## 13. Choosing filter conditions to match temporal meaning

A `NULL` date field can represent:

- An event that **has not happened yet**, e.g. order not yet shipped.
- An event that **happened but has not synced yet**, e.g. carrier delivered the parcel, but webhook callback has not arrived.
- An event that is **not applicable**, e.g. order cancelled before shipping.
- An **unknown** value due to missing historical data.

Therefore, the condition:

```sql
WHERE delivered_at IS NULL
```

expresses only "**no delivery date recorded yet**." It does not automatically mean "**in transit**" or "**will be delivered**."

The requirement **"shipped, delivery date not yet recorded, not cancelled"** should combine the relevant states:

```sql
SELECT order_id, shipped_at, delivered_at
FROM orders_null_lab
WHERE shipped_at IS NOT NULL
  AND delivered_at IS NULL
  AND cancelled_at IS NULL
ORDER BY order_id;
```

The result is **order 5**.

In real applications, if a `shipping_status` column or delivery-events table also exists, decide which source is the business source of truth. A `NULL` in a timestamp column proves only that **there is no timestamp recorded in this column**.

Likewise, if a system uses `deleted_at IS NULL` to represent "not soft-deleted", that condition holds only when that data convention is enforced consistently. Not every `NULL` date column means "still active."

## 14. Filter efficiency and readability

The first goal is **getting the right business dataset**. Only afterward should you optimize the query against real data.

### Writing direct conditions can help the DBMS use indexes

For example:

```sql
WHERE order_total IS NULL
```

references the filtered column directly. In PostgreSQL, B-tree indexes can support certain `IS NULL` / `IS NOT NULL` queries depending on data, selectivity, and execution plan.

Conversely:

```sql
WHERE COALESCE(order_total, 0) = 0
```

both changes semantics and wraps the column in a function. That can alter normal index usability; some DBMSs support expression indexes, yet you should not replace a clear condition with a complex expression unnecessarily.

An index targeting a frequent operational subset in PostgreSQL can be designed around real queries—such as a partial index on paid orders not yet shipped. That decision depends on table scale, `NULL` ratio, query patterns, and write overhead; there is no need to create indexes just for this lesson's exercises.

### Do not assume NOT NULL columns can never be missing from every source

`NOT NULL` is a constraint on a table column, yet `LEFT JOIN`, `CASE` expressions, conversion functions, and data exchanged between systems can still introduce `NULL` values **in query results**. Always consider the source of `NULL` at the exact point where you filter, not just the base table definition.

## 15. Selected differences across DBMSs

| Topic | PostgreSQL | Porting notes |
| --- | --- | --- |
| Missing value check | `IS NULL`, `IS NOT NULL` | Standard foundational SQL syntax |
| Null-safe comparison | `IS [NOT] DISTINCT FROM` | Support depends on DBMS/version; MySQL offers `<=>` for null-safe equality |
| Boolean and UNKNOWN | `BOOLEAN`, `IS TRUE`, `IS FALSE`, `IS NOT TRUE` | SQL Server and some engines lack the same boolean type for columns or `SELECT` expressions |
| Empty string | `''` differs from `NULL` | Oracle Database generally treats empty strings as `NULL` in character contexts, requiring adjusted filters |
| Whitespace normalization | `TRIM(text)` | Character/Unicode/collation behavior can vary |
| Conditional counting | `COUNT(*) FILTER (WHERE condition)` | Some DBMSs use `SUM(CASE WHEN ... THEN 1 ELSE 0 END)` instead |
| Unmatched join rows | Right-side columns of `LEFT JOIN` become `NULL` | General SQL rule, yet must be distinguished from genuine `NULL` inside right-side rows |
| String comparison | Follows type/collation/configuration | Whether `'paid'` equals `'PAID'` depends on engine and collation |

Never assume `NULL` carries the same "business meaning" across systems. The DBMS defines how SQL logic evaluates; **the application decides whether a `NULL` field means "unknown", "not applicable", or "has not happened yet."**

## 16. Common mistakes

| Symptom or pattern | Possible discrepancy | Recommended fix or check |
| --- | --- | --- |
| `WHERE col = NULL` | Fails to select `NULL` rows as intended | Use `WHERE col IS NULL` |
| `WHERE col <> 'X'` while wanting to include `NULL` | Rows with `col IS NULL` are dropped due to UNKNOWN | Use `col <> 'X' OR col IS NULL` or null-safe comparison if supported |
| `WHERE NOT (col = 'X')` | `NOT UNKNOWN` remains UNKNOWN | Clarify policy for `NULL` rows |
| Using only `shipped_at IS NULL` for "orders needing shipment" | Pulls in unpaid and cancelled orders | Add payment and cancellation checks per business rules |
| `COALESCE(order_total,0) = 0` to find missing data | Merges missing prices with zero prices | Use `order_total IS NULL` if you only want missing data |
| `tracking_code IS NULL` | Misses empty strings or `'N/A'` tokens | Normalize per source rules before filtering |
| `LEFT JOIN ... WHERE right.status IS NULL` to find "no related row" | Also selects related rows whose `status` is genuinely `NULL` | Check a `NOT NULL` right-side key or use `NOT EXISTS` |
| Putting right-table filters of `LEFT JOIN` in `WHERE` | Can drop unmatched left-side rows | Decide clearly whether the filter belongs in `ON` or `WHERE` |
| `NOT IN` with a list containing `NULL` | Can wipe out all rows due to UNKNOWN | Consider `NOT EXISTS` when finding missing relations |
| Using `COUNT(column)` to count all rows | Rows with `column IS NULL` are skipped | Use `COUNT(*)` |
| Mixing `AND` and `OR` without parentheses | One branch may bypass exclusion filters | Parenthesize according to business requirements |

## 17. Self-practice exercises

Use the two temporary tables `orders_null_lab` and `order_flags_null_lab` created in this lesson. If practicing in a new connection session, recreate the tables and sample data first.

### Exercise 1. Paid but not yet shipped

Write a query returning `order_id` and `customer_name` for orders where:

- `payment_status = 'PAID'`;
- `shipped_at IS NULL`;
- `cancelled_at IS NULL`.

Predict the order count before running.

### Exercise 2. Distinguishing missing status from pending status

Write two separate queries: one retrieving orders with `payment_status IS NULL`, and one retrieving orders with `payment_status = 'PENDING'`. Then write one query retrieving both groups while **excluding cancelled orders**.

### Exercise 3. Distinguishing NULL, FALSE, and TRUE

For `reviewed`, answer three questions:

1. Which orders do not yet have a review result?
2. Which orders have been reviewed with result `FALSE`?
3. Which orders **do not yet have a `TRUE` result**, including both `FALSE` and `NULL`?

Do not use `COALESCE` if the distinction between `NULL` and `FALSE` must be preserved.

### Exercise 4. Missing total vs. zero total

Write a query returning orders missing `order_total`, and another returning orders with `order_total = 0`. Explain why `COALESCE(order_total,0) = 0` should not be used to answer both questions together.

### Exercise 5. Shipped, delivery date not yet recorded

Filter orders with `shipped_at IS NOT NULL`, `delivered_at IS NULL`, and `cancelled_at IS NULL`. Describe the result accurately as **"delivery date not yet recorded"** and explain why you should not assert with certainty that the parcel is currently in transit.

### Exercise 6. Missing verification record

Use `LEFT JOIN` or `NOT EXISTS` to find orders that **have no row** in `order_flags_null_lab`. Compare with the result of filtering `f.flag_status IS NULL` after `LEFT JOIN`.

### Exercise 7. Missing VERIFIED verification

Filter orders **without a `VERIFIED` record**, including orders whose verification record has status `REVIEW` or `NULL`. Write it with `NOT EXISTS` using `f.flag_status = 'VERIFIED'`.

### Exercise 8. Normalizing tracking codes

Define `NULL`, `''`, whitespace-only strings, and `'N/A'` as **missing tracking code**. Write a query finding orders **with a ship date that are still missing a tracking code**, treating `'n/a'` the same as `'N/A'`.

### Exercise 9. Conditional counting

Return these result columns:

- `total_orders`;
- `missing_payment_status`;
- `missing_order_total`;
- `paid_without_shipped_date`.

Use `COUNT(*)` with `FILTER` or `SUM(CASE...)`.

### Exercise 10. Designing a UI filter

A filter offers choices `all`, `missing`, `present`, and `equals`. Explain why a single `NULL` parameter is insufficient to distinguish `all` from `missing`, then write a `WHERE` condition using a separate mode variable.

## 18. Answer hints

**Exercise 1:**

```sql
SELECT order_id, customer_name
FROM orders_null_lab
WHERE payment_status = 'PAID'
  AND shipped_at IS NULL
  AND cancelled_at IS NULL
ORDER BY order_id;
```

Result: **order 2**.

**Exercise 2:**

```sql
SELECT order_id
FROM orders_null_lab
WHERE payment_status IS NULL
ORDER BY order_id;

SELECT order_id
FROM orders_null_lab
WHERE payment_status = 'PENDING'
ORDER BY order_id;

SELECT order_id
FROM orders_null_lab
WHERE cancelled_at IS NULL
  AND (payment_status IS NULL OR payment_status = 'PENDING')
ORDER BY order_id;
```

Results respectively: **4**; **3, 8**; **3, 4, 8**.

**Exercise 3:**

```sql
SELECT order_id FROM orders_null_lab
WHERE reviewed IS NULL ORDER BY order_id;

SELECT order_id FROM orders_null_lab
WHERE reviewed IS FALSE ORDER BY order_id;

SELECT order_id FROM orders_null_lab
WHERE reviewed IS NOT TRUE ORDER BY order_id;
```

Results respectively: **2, 4, 7, 8**; **3, 5**; **2, 3, 4, 5, 7, 8**.

**Exercise 4:**

```sql
SELECT order_id FROM orders_null_lab
WHERE order_total IS NULL ORDER BY order_id;

SELECT order_id FROM orders_null_lab
WHERE order_total = 0 ORDER BY order_id;
```

Results: **5, 8** (missing amount) and **6** (amount equals 0). `COALESCE` merges the two states and is unsuitable when distinguishing them is required.

**Exercise 5:**

```sql
SELECT order_id, shipped_at
FROM orders_null_lab
WHERE shipped_at IS NOT NULL
  AND delivered_at IS NULL
  AND cancelled_at IS NULL
ORDER BY order_id;
```

Result: **order 5**. The SQL verifies that no delivery date has been recorded in the column, not that the physical parcel has not yet arrived.

**Exercise 6:**

```sql
SELECT o.order_id
FROM orders_null_lab AS o
WHERE NOT EXISTS (
    SELECT 1
    FROM order_flags_null_lab AS f
    WHERE f.order_id = o.order_id
)
ORDER BY o.order_id;
```

Result: **4, 7, 8**. Using `f.flag_status IS NULL` after `LEFT JOIN` also includes **order 2**, because its verification row exists yet holds `NULL` in its status column.

**Exercise 7:**

```sql
SELECT o.order_id
FROM orders_null_lab AS o
WHERE NOT EXISTS (
    SELECT 1
    FROM order_flags_null_lab AS f
    WHERE f.order_id = o.order_id
      AND f.flag_status = 'VERIFIED'
)
ORDER BY o.order_id;
```

Result: **2, 3, 4, 6, 7, 8**.

**Exercise 8:**

```sql
SELECT order_id, shipped_at, tracking_code
FROM orders_null_lab
WHERE shipped_at IS NOT NULL
  AND NULLIF(
        NULLIF(UPPER(TRIM(tracking_code)), ''),
        'N/A'
      ) IS NULL
ORDER BY order_id;
```

Result: **order 7**.

**Exercise 9:**

```sql
SELECT COUNT(*) AS total_orders,
       COUNT(*) FILTER (WHERE payment_status IS NULL)
           AS missing_payment_status,
       COUNT(*) FILTER (WHERE order_total IS NULL)
           AS missing_order_total,
       COUNT(*) FILTER (
           WHERE payment_status = 'PAID'
             AND shipped_at IS NULL
             AND cancelled_at IS NULL
       ) AS paid_without_shipped_date
FROM orders_null_lab;
```

Results: **8, 1, 2, 1**.

**Exercise 10:** Use a `filter_mode` variable so `all` applies no filter while `missing` applies `column IS NULL`. A single `NULL` parameter cannot express both intents; you can apply the `WITH filter_params` query from section 11.

Whenever you encounter a filtering requirement involving missing data, determine: **what `NULL` means for that column, whether missing-value markers besides `NULL` exist, whether unknown states should be retained under negation, and whether related business conditions are combined properly**. This approach keeps queries filtering the exact right records—especially as order states evolve over time and when data across multiple systems is not yet fully synchronized.
