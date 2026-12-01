# Conditional Aggregation with CASE and Dialect-Specific FILTER

In a SQL report, we often need **multiple metrics calculated over different row subsets** presented on the same result row. For instance: how many paid orders does each customer have, how many pending orders, what is the total amount of paid orders, and what percentage of orders are paid? Rather than running `COUNT(*)` or `SUM(amount)` over all records indiscriminately, we need **conditional aggregation**.

Two core techniques:

- **`CASE` inside an aggregate function**: uses `CASE WHEN ... THEN ... ELSE ... END` to feed only selected values into `SUM`, `COUNT`, `AVG`, `MAX`, `MIN`, or another aggregate function. This is a widely portable pattern across DBMSs.
- **`FILTER (WHERE ...)` attached to an individual aggregate**: directly specifies the row set that **one specific aggregate function** is allowed to see. PostgreSQL, SQLite, and several other engines support this syntax; others such as SQL Server or MySQL typically use `CASE` or specialized functions.

**Common point of confusion:** `SUM(CASE WHEN ... THEN 1 ELSE 0 END)` and `COUNT(CASE WHEN ... THEN 1 END)` both count matching rows **when input rows exist**, yet they are not equivalent in every situation—especially when **a group has no rows**, or when `NULL` values, `ELSE` branches, `DISTINCT`, and `LEFT JOIN` are involved. Choosing the right construct must be based on metric semantics, not merely SQL brevity.

This lesson belongs to the **Data Aggregation** chapter of Database SQL, using **PostgreSQL** for directly runnable examples and comparing against **SQL Server, MySQL, SQLite, BigQuery**, and other dialect differences. Dialect-specific syntax is clearly noted; never assume every function exists in every DBMS.

## 1. Practice Dataset: Customers and Orders

Create two temporary tables in **the same PostgreSQL session**, rich enough to demonstrate records with `NULL` status, zero amount, unknown amount, and a customer with no orders:

```sql
CREATE TEMP TABLE demo_customers (
    customer_id INTEGER PRIMARY KEY,
    customer_name TEXT NOT NULL,
    region TEXT NOT NULL
);

CREATE TEMP TABLE demo_orders (
    order_id INTEGER PRIMARY KEY,
    customer_id INTEGER NOT NULL
        REFERENCES demo_customers(customer_id),
    status TEXT NULL,
    amount NUMERIC(12, 2) NULL,
    payment_method TEXT NULL,
    created_on DATE NOT NULL
);

INSERT INTO demo_customers
    (customer_id, customer_name, region)
VALUES
    (1, 'An',   'NORTH'),
    (2, 'Binh', 'SOUTH'),
    (3, 'Chi',  'NORTH'),
    (4, 'Dung', 'SOUTH'),
    (5, 'Em',   'NORTH');

INSERT INTO demo_orders
    (order_id, customer_id, status, amount, payment_method, created_on)
VALUES
    (101, 1, 'PAID',      120.00, 'CARD',     DATE '2026-08-01'),
    (102, 1, 'PENDING',    80.00, 'CASH',     DATE '2026-08-02'),
    (103, 1, 'PAID',      200.00, 'CARD',     DATE '2026-08-03'),
    (104, 2, 'PAID',        0.00, 'TRANSFER', DATE '2026-08-01'),
    (105, 2, 'CANCELED',   50.00, 'CARD',     DATE '2026-08-04'),
    (106, 2, NULL,         70.00, NULL,      DATE '2026-08-05'),
    (107, 3, 'PAID',        NULL, 'CARD',     DATE '2026-08-02'),
    (108, 3, 'REFUNDED',   40.00, 'CARD',     DATE '2026-08-06'),
    (109, 4, 'PENDING',    60.00, 'CASH',     DATE '2026-08-03'),
    (110, 4, 'PAID',       90.00, 'TRANSFER', DATE '2026-08-06');
```

Source data:

| order_id | Customer | status | amount | payment_method |
| ---: | --- | --- | ---: | --- |
| 101 | An | PAID | 120.00 | CARD |
| 102 | An | PENDING | 80.00 | CASH |
| 103 | An | PAID | 200.00 | CARD |
| 104 | Binh | PAID | 0.00 | TRANSFER |
| 105 | Binh | CANCELED | 50.00 | CARD |
| 106 | Binh | NULL | 70.00 | NULL |
| 107 | Chi | PAID | NULL | CARD |
| 108 | Chi | REFUNDED | 40.00 | CARD |
| 109 | Dung | PENDING | 60.00 | CASH |
| 110 | Dung | PAID | 90.00 | TRANSFER |

Customer **Em** exists in `demo_customers` but has no orders in `demo_orders`.

From this data, we can verify by inspection:

- There are **10** orders: **5 PAID**, **2 PENDING**, **1 CANCELED**, **1 REFUNDED**, and **1 with NULL status**.
- The total `amount` of **PAID orders with known amounts** is **410.00**: `120 + 200 + 0 + 90`. Order 107 has status PAID but NULL amount, so an unknown value cannot be added to the sum.
- There are **5 PAID orders**, yet only **4 PAID orders have a non-NULL amount**.
- The sum of **all non-NULL amounts** is **710.00**, since one order has a NULL amount.
- There are **4 customers with at least one PAID order**; customer Em has no orders.

These varied cases of status, amount, and missing records are deliberately kept in the dataset to highlight the exact semantics of each aggregate function.

## 2. From Standard Aggregation to Conditional Aggregation

Whole-table aggregation:

```sql
SELECT
    COUNT(*) AS all_orders,
    COUNT(amount) AS orders_with_known_amount,
    SUM(amount) AS total_known_amount,
    AVG(amount) AS avg_known_amount
FROM demo_orders;
```

`COUNT(*)` counts **10 rows**. `COUNT(amount)` counts **9 rows** with non-NULL amount. `SUM(amount)` returns **710.00**. `AVG(amount)` uses the **9** known values, rather than dividing by 10.

If you write:

```sql
SELECT COUNT(*) AS paid_orders
FROM demo_orders
WHERE status = 'PAID';
```

you get **5**. However, this `WHERE` excludes all PENDING, CANCELED, REFUNDED, and NULL-status orders **from the entire query**. If the same report row also needs `pending_orders`, `canceled_orders`, and `paid_amount`, you can no longer compute them after `WHERE` has discarded those rows.

**Conditional aggregation** moves the condition inside **each individual aggregate function**, giving each metric its own filtering scope:

```sql
SELECT
    COUNT(*) AS all_orders,
    SUM(CASE WHEN status = 'PAID' THEN 1 ELSE 0 END) AS paid_orders,
    SUM(CASE WHEN status = 'PENDING' THEN 1 ELSE 0 END) AS pending_orders,
    SUM(CASE WHEN status = 'CANCELED' THEN 1 ELSE 0 END) AS canceled_orders
FROM demo_orders;
```

Result: `all_orders = 10`, `paid_orders = 5`, `pending_orders = 2`, `canceled_orders = 1`. All columns are produced in **a single aggregate result**, yet each column answers its own question.

### 2.1. Logical Structure

```text
                   10 rows of demo_orders
                           |
                           v
                    Group / input set
                           |
          +----------------+----------------+
          |                |                |
          v                v                v
      COUNT(*)      Aggregate PAID   Aggregate PENDING
          |                |                |
          +----------------+----------------+
                           |
                           v
          One row with multiple meaningful metrics
```

A condition **inside an aggregate function** differs from a query-wide `WHERE` clause. Physically, a DBMS can execute these aggregates in various ways; the diagram illustrates **logical semantics**, not a guarantee that data is scanned "strictly once" in every execution plan.

## 3. CASE Inside Aggregates: Two Common Counting Patterns

`CASE` typically takes the form:

```sql
CASE
    WHEN condition THEN value_when_true
    ELSE value_otherwise
END
```

If `ELSE` is omitted, rows that do not match any `WHEN` branch return **NULL**:

```sql
CASE WHEN status = 'PAID' THEN 1 END
```

A `WHEN` branch is taken only when the condition evaluates to **TRUE**; if it is FALSE or **UNKNOWN** (due to NULL), the `WHEN` branch is skipped.

### 3.1. Pattern A — SUM with 1 and 0

```sql
SELECT
    SUM(
        CASE
            WHEN status = 'PAID' THEN 1
            ELSE 0
        END
    ) AS paid_count
FROM demo_orders;
-- 5
```

Each PAID row contributes **1**, and each non-PAID row (including NULL status) contributes **0**. Summing those values gives the PAID order count.

| status | Condition `status = 'PAID'` | CASE returns |
| --- | --- | ---: |
| PAID | TRUE | 1 |
| PENDING | FALSE | 0 |
| CANCELED | FALSE | 0 |
| NULL | UNKNOWN | 0 |

`ELSE 0` explicitly states that **non-matching rows contribute zero**, not NULL.

### 3.2. Pattern B — COUNT with 1 and NULL

```sql
SELECT
    COUNT(
        CASE
            WHEN status = 'PAID' THEN 1
        END
    ) AS paid_count
FROM demo_orders;
-- 5
```

`COUNT(expression)` counts only **non-NULL** results. For PAID, CASE returns 1; for all other rows, CASE returns NULL and is ignored by COUNT. Thus it returns **5**.

Do not write:

```sql
-- Wrong if you want to count PAID orders.
SELECT COUNT(
    CASE WHEN status = 'PAID' THEN 1 ELSE 0 END
)
FROM demo_orders;
-- 10, because both 1 and 0 are NON-NULL.
```

This is a very common mistake. **COUNT does not add values together**; it counts whether an expression produced a defined (non-NULL) value. Zero is counted just like one.

### 3.3. Pattern C — SUM(CASE ... THEN 1 END)

```sql
SELECT
    SUM(CASE WHEN status = 'PAID' THEN 1 END) AS paid_count
FROM demo_orders;
-- 5 in the sample data containing PAID orders.
```

SUM ignores NULL, so when at least one PAID row exists, the result equals the matching row count. However, **if there are no PAID rows**, every CASE result is NULL and **SUM returns NULL**, not 0. Therefore, this form is not strictly equivalent to `COUNT(CASE...)` or `SUM(CASE ... ELSE 0 END)`.

When expressing a count metric that should always return 0 if nothing matches, **`COUNT(CASE WHEN ... THEN 1 END)`** is usually more direct, especially when the input set may be empty.

## 4. Distinguishing Non-Matching Rows from a Completely Empty Input Set

Here is the behavioral difference between **COUNT** and **SUM**:

```sql
SELECT
    COUNT(CASE WHEN status = 'RETURNED' THEN 1 END) AS count_case,
    SUM(CASE WHEN status = 'RETURNED' THEN 1 ELSE 0 END) AS sum_else_zero,
    SUM(CASE WHEN status = 'RETURNED' THEN 1 END) AS sum_without_else
FROM demo_orders;
```

No `RETURNED` status exists in the sample data:

| Expression | Result | Reason |
| --- | --- | --- |
| `COUNT(CASE WHEN ... THEN 1 END)` | **0** | No non-NULL values to count |
| `SUM(CASE WHEN ... THEN 1 ELSE 0 END)` | **0** | 10 rows exist; each contributes 0 |
| `SUM(CASE WHEN ... THEN 1 END)` | **NULL** | No non-NULL input values for SUM |

Now add a **`WHERE` condition that filters out every row**:

```sql
SELECT
    COUNT(CASE WHEN status = 'PAID' THEN 1 END) AS count_case,
    SUM(CASE WHEN status = 'PAID' THEN 1 ELSE 0 END) AS sum_case
FROM demo_orders
WHERE order_id < 0;
```

The input row set is now **completely empty**. `COUNT(...)` still returns **0**, whereas `SUM(...)` returns **NULL**, even when CASE has `ELSE 0`: **there are no rows to produce a 0**.

If business rules require a default of 0:

```sql
SELECT
    COALESCE(
        SUM(CASE WHEN status = 'PAID' THEN 1 ELSE 0 END),
        0
    ) AS paid_count
FROM demo_orders
WHERE order_id < 0;
-- 0
```

However, do not apply `COALESCE` unconditionally to aggregates where NULL carries vital meaning, such as distinguishing **known revenue** from **missing data**.

## 5. Conditional SUM: Summing Only Qualifying Group Values

Counting rows and summing amounts are two separate questions:

```sql
SELECT
    SUM(CASE
        WHEN status = 'PAID' THEN amount
    END) AS paid_amount,
    SUM(CASE
        WHEN status = 'PENDING' THEN amount
    END) AS pending_amount,
    SUM(CASE
        WHEN status = 'REFUNDED' THEN amount
    END) AS refunded_amount
FROM demo_orders;
```

Results on the sample data:

| Metric | Result | Explanation |
| --- | ---: | --- |
| paid_amount | 410.00 | Known PAID amounts: 120, 200, 0, 90; one PAID amount is NULL |
| pending_amount | 140.00 | 80 + 60 |
| refunded_amount | 40.00 | Amount of the REFUNDED order |

No `ELSE 0` is needed here: non-matching rows evaluate to NULL and are ignored by SUM. When **no orders match**, SUM returns NULL, which accurately expresses "no figures available to sum."

### 5.1. When to Use ELSE 0 in SUM?

```sql
SELECT
    SUM(CASE
        WHEN status = 'PAID' THEN amount
        ELSE 0
    END) AS paid_amount
FROM demo_orders;
```

On the current dataset, the result is still **410.00**. The difference appears when there are no PAID rows but non-PAID rows exist: `ELSE 0` supplies zero values so SUM returns **0** instead of NULL.

However, if a PAID order exists with **NULL `amount`**, that order's amount is still unknown; `ELSE 0` does not turn `THEN amount` into 0. When all PAID rows have NULL amounts yet non-PAID rows exist, the zeros from non-PAID rows cause the report to return **0**, potentially masking the missing monetary data on PAID orders.

**Recommended rule:** use `SUM(CASE WHEN predicate THEN amount END)` to select the values, and apply `COALESCE(..., 0)` only where you have explicitly decided "display 0 when no sum is defined."

### 5.2. Checking Data Completeness Alongside Monetary Totals

```sql
SELECT
    COUNT(CASE WHEN status = 'PAID' THEN 1 END) AS paid_order_count,
    COUNT(CASE WHEN status = 'PAID' THEN amount END)
        AS paid_orders_with_amount,
    COUNT(CASE WHEN status = 'PAID' AND amount IS NULL THEN 1 END)
        AS paid_orders_missing_amount,
    SUM(CASE WHEN status = 'PAID' THEN amount END)
        AS paid_known_amount
FROM demo_orders;
```

Result:

- `paid_order_count = 5`
- `paid_orders_with_amount = 4`
- `paid_orders_missing_amount = 1`
- `paid_known_amount = 410.00`

The monetary report reflects **410.00 from four orders with known amounts**. You must not claim this is definitely the complete revenue of all five PAID orders while one order is still missing its amount.

## 6. AVG, MIN, MAX, and Other Conditional Aggregates

### 6.1. Average Over Qualifying Rows

```sql
SELECT
    AVG(CASE WHEN status = 'PAID' THEN amount END)
        AS avg_known_paid_amount
FROM demo_orders;
```

AVG ignores NULL. The four PAID orders with known amounts contribute **410 / 4 = 102.50**. The PAID order with NULL amount does not enter the denominator.

If you accidentally write:

```sql
SELECT
    AVG(CASE
        WHEN status = 'PAID' THEN amount
        ELSE 0
    END) AS misleading_average
FROM demo_orders;
```

then the average is computed over **9 non-NULL values** because non-PAID orders contribute 0 and the NULL-amount PAID order is skipped. This is **no longer the average of PAID orders**, producing a completely different number.

If you want the average across **all PAID orders** while treating NULL amounts as 0 under an explicit policy, state that rule explicitly:

```sql
SELECT
    AVG(CASE
        WHEN status = 'PAID' THEN COALESCE(amount, 0)
    END) AS avg_paid_with_missing_assumed_zero
FROM demo_orders;
-- 410 / 5 = 82.00 assuming NULL amount equals 0.
```

That is a **different assumption**, not SQL's default behavior.

### 6.2. Maximum and Minimum of a Subset

```sql
SELECT
    MAX(CASE WHEN status = 'PAID' THEN amount END)
        AS largest_known_paid_order,
    MIN(CASE WHEN status = 'PAID' THEN amount END)
        AS smallest_known_paid_order
FROM demo_orders;
```

Results: `MAX = 200.00`, `MIN = 0.00`. Binh's PAID order with amount 0 is completely valid in the sample data and is treated by MIN as a numeric value, not confused with NULL.

Standard aggregate functions like SUM, AVG, MIN, and MAX filter out NULL inputs. Each handles the case of zero non-NULL inputs according to standard rules: those four normally return NULL, whereas COUNT returns 0.

## 7. FILTER (WHERE ...): Per-Aggregate Filtering

In **PostgreSQL**, the syntax:

```sql
aggregate_function(arguments) FILTER (WHERE condition)
```

lets each aggregate function process **only the rows where its condition is TRUE**. Other aggregates in the same `SELECT` can operate on different row subsets.

```sql
SELECT
    COUNT(*) AS all_orders,
    COUNT(*) FILTER (WHERE status = 'PAID') AS paid_orders,
    COUNT(*) FILTER (WHERE status = 'PENDING') AS pending_orders,
    COUNT(*) FILTER (WHERE status = 'CANCELED') AS canceled_orders,
    COUNT(*) FILTER (WHERE status IS NULL) AS missing_status_orders
FROM demo_orders;
```

The results are **10, 5, 2, 1, 1**, respectively.

**FILTER is not a second WHERE for the entire SELECT.** It restricts only the rows passed to **the single aggregate function immediately preceding FILTER**. An unfiltered `COUNT(*)` still sees all 10 rows.

### 7.1. Cleaner SUM/AVG Expressions

```sql
SELECT
    SUM(amount) FILTER (WHERE status = 'PAID') AS paid_amount,
    SUM(amount) FILTER (WHERE status = 'PENDING') AS pending_amount,
    AVG(amount) FILTER (WHERE status = 'PAID') AS avg_paid_amount,
    MAX(amount) FILTER (WHERE status = 'PAID') AS max_paid_amount
FROM demo_orders;
```

Results: **410.00**, **140.00**, **102.50**, **200.00**. In cases like this, `FILTER` is often much easier to read than nested `CASE` expressions because the filter predicate and the `amount` argument stay cleanly separated.

### 7.2. FILTER and NULL

```sql
SELECT
    COUNT(*) FILTER (WHERE status = 'PAID') AS paid_orders,
    COUNT(amount) FILTER (WHERE status = 'PAID')
        AS paid_orders_with_amount,
    SUM(amount) FILTER (WHERE status = 'PAID') AS paid_amount
FROM demo_orders;
```

`FILTER` first retains the **5 PAID rows**, and then:

- `COUNT(*)` counts all **5** rows;
- `COUNT(amount)` counts **4** rows because one amount is NULL;
- `SUM(amount)` sums the four known values to get **410.00**.

**FILTER does not alter an aggregate function's NULL-handling rules**. A `FILTER` condition evaluating to UNKNOWN due to NULL is rejected (just like `WHERE`); if a row passes `FILTER` yet the function's argument is NULL, `COUNT(column)`, `SUM`, and `AVG` still apply their own rules.

### 7.3. When Zero Rows Match FILTER

```sql
SELECT
    COUNT(*) FILTER (WHERE status = 'RETURNED') AS returned_count,
    SUM(amount) FILTER (WHERE status = 'RETURNED') AS returned_amount
FROM demo_orders;
```

Results: **0** and **NULL**, because:

- COUNT counts matching rows, returning 0 when none match.
- SUM has no values to sum, so it returns NULL.

If reporting policy treats "no RETURNED orders" as a total of **0**, write it explicitly:

```sql
SELECT
    COALESCE(
        SUM(amount) FILTER (WHERE status = 'RETURNED'),
        0
    ) AS returned_amount
FROM demo_orders;
```

Still distinguish **zero orders** from **orders whose amounts are all NULL** in workflows where missing data must raise a warning.

## 8. Comparing CASE and FILTER: When Are They Equivalent?

In PostgreSQL and engines supporting `FILTER`:

| Goal | CASE inside aggregate | FILTER |
| --- | --- | --- |
| Count PAID orders | `COUNT(CASE WHEN status = 'PAID' THEN 1 END)` | `COUNT(*) FILTER (WHERE status = 'PAID')` |
| Sum PAID amounts | `SUM(CASE WHEN status = 'PAID' THEN amount END)` | `SUM(amount) FILTER (WHERE status = 'PAID')` |
| Average PAID amount | `AVG(CASE WHEN status = 'PAID' THEN amount END)` | `AVG(amount) FILTER (WHERE status = 'PAID')` |
| Max PAID amount | `MAX(CASE WHEN status = 'PAID' THEN amount END)` | `MAX(amount) FILTER (WHERE status = 'PAID')` |
| Count distinct customers with PAID orders | `COUNT(DISTINCT CASE WHEN status = 'PAID' THEN customer_id END)` | `COUNT(DISTINCT customer_id) FILTER (WHERE status = 'PAID')` |

These pairs are semantically equivalent for the stated datasets and aggregates. The **implicit `ELSE NULL`** branch is crucial: never casually add `ELSE 0` and assume it still matches `FILTER`.

### 8.1. A Subtle Non-Equivalence That Easily Hides

```sql
SELECT
    COUNT(CASE WHEN status = 'PAID' THEN amount END) AS a,
    COUNT(*) FILTER (WHERE status = 'PAID') AS b
FROM demo_orders;
```

Result: `a = 4`, `b = 5`. Why? Because `a` requires **PAID status AND non-NULL amount**, whereas `b` requires only **PAID status** to count the row.

To match `COUNT(amount) FILTER (WHERE status = 'PAID')`, use:

```sql
COUNT(CASE WHEN status = 'PAID' THEN amount END)
```

To match `COUNT(*) FILTER (WHERE status = 'PAID')`, use:

```sql
COUNT(CASE WHEN status = 'PAID' THEN 1 END)
```

Return a **non-NULL constant in the TRUE branch** of `CASE` when counting rows, rather than using a nullable column.

### 8.2. Conditional COUNT DISTINCT

```sql
SELECT
    COUNT(DISTINCT customer_id)
        FILTER (WHERE status = 'PAID') AS paid_customers,
    COUNT(DISTINCT CASE
        WHEN status = 'PAID' THEN customer_id
    END) AS paid_customers_case
FROM demo_orders;
```

Both return **4**: An, Binh, Chi, Dung. Even if An has three PAID orders, An is counted only once in COUNT DISTINCT.

When defining metrics, always clarify whether you are **counting orders**, **counting customers with orders**, or **counting unique customers with PAID orders**. The same status filter yields different metrics at different entity grains.

### 8.3. FILTER Is Not Just for COUNT and SUM

In PostgreSQL, aggregates supporting `FILTER` include collection-building functions:

```sql
SELECT
    ARRAY_AGG(order_id ORDER BY order_id)
        FILTER (WHERE status = 'PAID') AS paid_order_ids
FROM demo_orders;
```

The result is an ordered array of PAID IDs: **101, 103, 104, 107, 110**. Unlike `COUNT`, `ARRAY_AGG` returns NULL when there are no input values. Attaching `FILTER` to aggregates depends on DBMS support; not every engine provides `ARRAY_AGG` or the same in-aggregate `ORDER BY` syntax.

## 9. GROUP BY: Multiple Metrics per Group

In practice, reports typically require **one row per customer**, per region, or per month. Combining `GROUP BY` with `CASE`:

```sql
SELECT
    customer_id,
    COUNT(*) AS total_orders,
    COUNT(CASE WHEN status = 'PAID' THEN 1 END) AS paid_orders,
    COUNT(CASE WHEN status = 'PENDING' THEN 1 END) AS pending_orders,
    SUM(CASE WHEN status = 'PAID' THEN amount END) AS paid_amount
FROM demo_orders
GROUP BY customer_id
ORDER BY customer_id;
```

In PostgreSQL, this can be written more concisely with `FILTER`:

```sql
SELECT
    customer_id,
    COUNT(*) AS total_orders,
    COUNT(*) FILTER (WHERE status = 'PAID') AS paid_orders,
    COUNT(*) FILTER (WHERE status = 'PENDING') AS pending_orders,
    SUM(amount) FILTER (WHERE status = 'PAID') AS paid_amount
FROM demo_orders
GROUP BY customer_id
ORDER BY customer_id;
```

Both produce the same output on the sample data:

| customer_id | total_orders | paid_orders | pending_orders | paid_amount |
| ---: | ---: | ---: | ---: | ---: |
| 1 | 3 | 2 | 1 | 320.00 |
| 2 | 3 | 1 | 0 | 0.00 |
| 3 | 2 | 1 | 0 | NULL |
| 4 | 2 | 1 | 1 | 90.00 |

Customer **5 (Em)** does not appear because `demo_orders` has no rows to form a `customer_id = 5` group. This is the expected behavior when grouping solely on the orders table.

### 9.1. Difference Between Zero Amount and Unknown Amount

Two special rows:

- Binh has a PAID order with **amount = 0**: `paid_amount` is **0.00**.
- Chi has a PAID order with **amount = NULL**: `paid_amount` is **NULL**.

These are not equivalent situations. If you blindly `COALESCE` both to 0 without a data-quality indicator, readers may wrongly believe Chi's order was confirmed at zero value. A reliable report can display `paid_orders_missing_amount` alongside it to distinguish them.

## 10. LEFT JOIN: Keeping Groups Without Child Records

To display **customers without orders as well**, start from `demo_customers` with a `LEFT JOIN`:

```sql
SELECT
    c.customer_id,
    c.customer_name,
    COUNT(o.order_id) AS total_orders,
    COUNT(o.order_id) FILTER (WHERE o.status = 'PAID')
        AS paid_orders,
    COUNT(o.order_id) FILTER (WHERE o.status = 'PENDING')
        AS pending_orders,
    SUM(o.amount) FILTER (WHERE o.status = 'PAID')
        AS paid_amount
FROM demo_customers AS c
LEFT JOIN demo_orders AS o
    ON o.customer_id = c.customer_id
GROUP BY c.customer_id, c.customer_name
ORDER BY c.customer_id;
```

Result:

| Customer | total_orders | paid_orders | pending_orders | paid_amount |
| --- | ---: | ---: | ---: | ---: |
| An | 3 | 2 | 1 | 320.00 |
| Binh | 3 | 1 | 0 | 0.00 |
| Chi | 2 | 1 | 0 | NULL |
| Dung | 2 | 1 | 1 | 90.00 |
| Em | 0 | 0 | 0 | NULL |

`LEFT JOIN` emits a **NULL-padded row** with `o.*` columns set to NULL for customer Em. Therefore:

- `COUNT(o.order_id)` returns **0**, because there is no real `order_id`.
- `COUNT(*)` would return **1** for Em's group, because the `LEFT JOIN` output row still exists.
- `SUM(o.amount) FILTER (WHERE o.status = 'PAID')` returns **NULL**, because there are no PAID amounts to sum.

### 10.1. The COUNT(*) Trap After LEFT JOIN

```sql
-- Wrong if the goal is counting each customer's orders:
SELECT
    c.customer_name,
    COUNT(*) AS order_count
FROM demo_customers AS c
LEFT JOIN demo_orders AS o
    ON o.customer_id = c.customer_id
GROUP BY c.customer_id, c.customer_name;
```

Customer Em receives `order_count = 1` despite having no orders. Fix this by using `COUNT(o.order_id)`, where `order_id` is the NOT NULL primary key of the orders table.

### 10.2. Counting NULLs in a Child Column Without Counting Placeholder Rows

```sql
SELECT
    c.customer_name,
    COUNT(o.order_id) FILTER (
        WHERE o.status IS NULL
    ) AS orders_with_missing_status
FROM demo_customers AS c
LEFT JOIN demo_orders AS o
    ON o.customer_id = c.customer_id
GROUP BY c.customer_id, c.customer_name
ORDER BY c.customer_id;
```

On the sample data, Binh has **1** order with NULL status (106), while Em has **0** orders with NULL status because Em has no actual orders. Using `COUNT(o.order_id)` avoids counting the placeholder row. If you wrote `COUNT(*) FILTER (WHERE o.status IS NULL)`, Em's placeholder row **also satisfies `o.status IS NULL`**, wrongly returning 1 for "orders with missing status."

Equivalent `CASE` expression:

```sql
COUNT(CASE
    WHEN o.order_id IS NOT NULL AND o.status IS NULL THEN 1
END)
```

This is an essential lesson: when combining NULL checks with `LEFT JOIN`, always distinguish **a NULL field on a real child record** from **NULLs caused by an unmatched join**.

### 10.3. WHERE on the Child Table Can Drop Empty Groups

```sql
-- Can cause customers without PAID orders to disappear:
SELECT c.customer_name, COUNT(o.order_id)
FROM demo_customers AS c
LEFT JOIN demo_orders AS o
    ON o.customer_id = c.customer_id
WHERE o.status = 'PAID'
GROUP BY c.customer_id, c.customer_name;
```

`WHERE o.status = 'PAID'` eliminates Em's NULL-padded row and any customers who only have non-PAID orders, effectively turning the `LEFT JOIN` into an `INNER JOIN` for that predicate. If the goal is to **keep all customers and count PAID orders**, use **`FILTER`** or **`CASE` inside `COUNT`** instead of pushing the status condition into `WHERE`.

Another option is putting the status predicate in `ON`:

```sql
SELECT
    c.customer_name,
    COUNT(o.order_id) AS paid_orders
FROM demo_customers AS c
LEFT JOIN demo_orders AS o
    ON o.customer_id = c.customer_id
   AND o.status = 'PAID'
GROUP BY c.customer_id, c.customer_name
ORDER BY c.customer_id;
```

This preserves all customers and counts PAID orders, yet because **the JOIN source now contains only PAID orders**, it no longer works if you also want to compute totals for **all orders**, PENDING, or REFUNDED from the same alias `o`. When multiple metrics require different conditions, `FILTER`/`CASE` inside aggregates expresses the structure much more cleanly.

## 11. Scope Differences Across CASE, FILTER, and WHERE/HAVING

These condition placements serve different scopes:

| Condition placement | Scope of effect | Example |
| --- | --- | --- |
| `WHERE` of SELECT | Excludes rows **before aggregation** | Consider only August orders |
| `FILTER (WHERE ...)` on aggregate | Selects rows for **a single aggregate function** | Count PAID while also computing `COUNT(*)` for all rows |
| `CASE` inside aggregate | Transforms the argument of **one function** conditionally | PAID contributes `amount`, others contribute NULL |
| `HAVING` | Keeps or drops **groups after aggregation** | Keep only customers with at least 2 PAID orders |

Example reporting August orders and filtering for customers with at least two PAID orders:

```sql
SELECT
    customer_id,
    COUNT(*) AS august_orders,
    COUNT(*) FILTER (WHERE status = 'PAID') AS august_paid_orders
FROM demo_orders
WHERE created_on >= DATE '2026-08-01'
  AND created_on <  DATE '2026-09-01'
GROUP BY customer_id
HAVING COUNT(*) FILTER (WHERE status = 'PAID') >= 2
ORDER BY customer_id;
```

On the sample data, only **An** has two PAID orders in this period. `WHERE` restricts the order set by month, `FILTER` counts PAID within that set, and `HAVING` drops groups below the threshold.

In SQL Server/MySQL, the `HAVING` expression can use:

```sql
HAVING SUM(CASE WHEN status = 'PAID' THEN 1 ELSE 0 END) >= 2
```

Dialects vary on whether aliases are allowed in `HAVING`; for portability, repeat the aggregate expression or use a CTE to filter in the outer query. Never confuse `HAVING` with `WHERE` just because both evaluate conditions.

## 12. Conditional Ratios and Safe Division

To compute the **ratio of PAID orders to all orders**, both metrics must share the same domain:

```sql
SELECT
    COUNT(*) AS all_orders,
    COUNT(*) FILTER (WHERE status = 'PAID') AS paid_orders,
    ROUND(
        100.0 * (COUNT(*) FILTER (WHERE status = 'PAID'))
        / NULLIF(COUNT(*), 0),
        2
    ) AS paid_percent
FROM demo_orders;
```

In our sample table, `5 / 10 * 100 = 50.00%`.

**Why use `100.0` and `NULLIF`?**

- `100.0` keeps the calculation in an appropriate decimal numeric type in the PostgreSQL example, avoiding truncation caused by integer division in DBMSs/type rules that perform integer division.
- `NULLIF(COUNT(*), 0)` returns NULL if the denominator is 0, preventing division-by-zero errors. On an empty dataset, the ratio is **undefined**, not automatically 0%.
- `ROUND(..., 2)` formats to two decimal places; rounding rules and numeric return types of `ROUND` can vary by DBMS.

### 12.1. Ratios per Customer, Including Customers Without Orders

```sql
SELECT
    c.customer_name,
    COUNT(o.order_id) AS total_orders,
    COUNT(o.order_id) FILTER (WHERE o.status = 'PAID')
        AS paid_orders,
    ROUND(
        100.0 * (
            COUNT(o.order_id) FILTER (WHERE o.status = 'PAID')
        ) / NULLIF(COUNT(o.order_id), 0),
        2
    ) AS paid_percent
FROM demo_customers AS c
LEFT JOIN demo_orders AS o
    ON o.customer_id = c.customer_id
GROUP BY c.customer_id, c.customer_name
ORDER BY c.customer_id;
```

Corresponding output:

| Customer | Total orders | PAID orders | paid_percent |
| --- | ---: | ---: | ---: |
| An | 3 | 2 | 66.67 |
| Binh | 3 | 1 | 33.33 |
| Chi | 2 | 1 | 50.00 |
| Dung | 2 | 1 | 50.00 |
| Em | 0 | 0 | NULL |

For Em, the **0/0 ratio is undefined**. If the product requires displaying "—", "No data", or 0 under a specific reporting convention, handle it in the presentation layer or with an explicit `CASE`, rather than silently claiming the mathematical ratio is 0.

### 12.2. Denominators Must Reflect Business Requirements

Remember there is one order with a NULL status. If the KPI is "PAID share among **orders with a known status**," the denominator must be `COUNT(status)` or `COUNT(*) FILTER (WHERE status IS NOT NULL)`, not `COUNT(*)`.

```sql
SELECT
    COUNT(*) FILTER (WHERE status = 'PAID') AS paid,
    COUNT(status) AS known_status_orders,
    ROUND(
        100.0 * (COUNT(*) FILTER (WHERE status = 'PAID'))
        / NULLIF(COUNT(status), 0),
        2
    ) AS paid_among_known_percent
FROM demo_orders;
```

In our sample data, 9 orders have a known status; this ratio is **5/9 ≈ 55.56%**, distinct from the 50% share across all orders. Both can be right depending on **the reporting question**. What matters is keeping the metric name and denominator consistent.

## 13. Conditional DISTINCT Counts and Multi-Dimensional Metrics

### 13.1. Customers Who Paid for at Least One Order

```sql
SELECT
    COUNT(DISTINCT customer_id)
        FILTER (WHERE status = 'PAID') AS paid_customers,
    COUNT(DISTINCT CASE
        WHEN status = 'PAID' THEN customer_id
    END) AS paid_customers_with_case
FROM demo_orders;
```

Both return **4**. If you only used `COUNT(*) FILTER (WHERE status='PAID')`, the result would be **5** because that counts orders, not customers.

### 13.2. Aggregating by Region

```sql
SELECT
    c.region,
    COUNT(o.order_id) AS total_orders,
    COUNT(o.order_id) FILTER (WHERE o.status = 'PAID')
        AS paid_orders,
    COUNT(DISTINCT c.customer_id) FILTER (
        WHERE o.status = 'PAID'
    ) AS paying_customers,
    SUM(o.amount) FILTER (WHERE o.status = 'PAID')
        AS paid_known_amount
FROM demo_customers AS c
LEFT JOIN demo_orders AS o
    ON o.customer_id = c.customer_id
GROUP BY c.region
ORDER BY c.region;
```

Interpretation:

- NORTH includes An, Chi, Em: 5 real orders, 3 PAID orders, 2 customers with PAID orders, known PAID total **320.00** (Chi's PAID amount is still NULL).
- SOUTH includes Binh, Dung: 5 real orders, 2 PAID orders, 2 customers with PAID orders, known PAID total **90.00**.

`COUNT DISTINCT` on `c.customer_id` avoids counting An twice for having two PAID orders. Always choose the proper identifier key (customer ID, not person name), because names can collide.

### 13.3. Monthly Aggregation Across Multiple Statuses

In PostgreSQL:

```sql
SELECT
    DATE_TRUNC('month', created_on)::DATE AS order_month,
    COUNT(*) AS all_orders,
    COUNT(*) FILTER (WHERE status = 'PAID') AS paid_orders,
    COUNT(*) FILTER (WHERE status = 'PENDING') AS pending_orders,
    SUM(amount) FILTER (WHERE status = 'PAID') AS paid_amount
FROM demo_orders
GROUP BY DATE_TRUNC('month', created_on)::DATE
ORDER BY order_month;
```

The sample dataset contains only August 2026, so the output has one row. In production data, if you want to display **months with zero orders** as 0, generate a month series (e.g., via `generate_series` in PostgreSQL) and `LEFT JOIN` the aggregated results, or join against a calendar table. Ordinary `GROUP BY` on orders **does not synthesize empty months**.

Timestamps with time zones must be converted to **the reporting time zone** before grouping by day or month; using `DATE` in our sample table avoids cross-timezone date shifts.

## 14. FILTER on Window Aggregates: A Useful Capability

PostgreSQL allows `FILTER` on **aggregate functions used as window aggregates**:

```sql
SELECT
    order_id,
    customer_id,
    status,
    COUNT(*) FILTER (WHERE status = 'PAID')
        OVER (PARTITION BY customer_id) AS paid_orders_of_customer
FROM demo_orders
ORDER BY customer_id, order_id;
```

The query does not collapse orders into one row per customer: **each order still appears**, along with a column showing that customer's total PAID orders in the partition. For An, all three order rows 101, 102, and 103 carry `paid_orders_of_customer = 2`.

An equivalent `CASE` approach:

```sql
SELECT
    order_id,
    customer_id,
    COUNT(CASE WHEN status = 'PAID' THEN 1 END)
        OVER (PARTITION BY customer_id) AS paid_orders_of_customer
FROM demo_orders
ORDER BY customer_id, order_id;
```

Note: `FILTER` attaches to **aggregates**, not arbitrarily to non-aggregate window functions like `ROW_NUMBER()`. Non-aggregate window functions have their own rules, and support for `FILTER`/`OVER` differs across DBMSs.

## 15. Choosing CASE or FILTER by SQL Dialect

Support is not uniform across engines:

| DBMS / dialect | `SUM/COUNT(CASE ...)` | `aggregate(...) FILTER (WHERE ...)` | Typical usage |
| --- | --- | --- | --- |
| **PostgreSQL** | Yes | Yes, since PostgreSQL 9.4 | `FILTER` for multiple metrics; `CASE` for complex value mapping |
| **SQLite** | Yes | Yes, since SQLite 3.30.0 | `FILTER` on aggregates; check type affinity and application's SQLite version |
| **DuckDB** | Yes | Yes | `FILTER` is convenient for conditional reports and pivots |
| **Microsoft SQL Server** | Yes | Not standard supported T-SQL syntax | `SUM`/`COUNT` with `CASE`, or `PIVOT` where suitable |
| **MySQL** | Yes | Standard `FILTER` clause not supported in typical aggregate syntax | `SUM`/`COUNT` with `CASE`; `IF()` is also available |
| **BigQuery (GoogleSQL)** | Yes | Do not assume standard `FILTER` syntax | `COUNTIF`, `IF`/`CASE` inside aggregates |
| **Oracle Database** | Yes | Support and syntax depend on version/target; check docs before use | `CASE` inside aggregates is clearly recognizable; pivot features also exist |

When designing an application across **multiple DBMSs**, `CASE` inside aggregates is usually the easiest idea to port. Still, full portability depends on numeric types, booleans, `COUNT`, `NULL`, identifier quoting, and supported functions. Never assume "using CASE means every query runs unchanged on every engine."

### 15.1. PostgreSQL: Concise, Readable FILTER

```sql
SELECT
    COUNT(*) FILTER (WHERE status = 'PAID') AS paid_count,
    COUNT(*) FILTER (WHERE status = 'PENDING') AS pending_count,
    SUM(amount) FILTER (WHERE status = 'PAID') AS paid_amount
FROM demo_orders;
```

Results: **5, 2, 410.00**.

PostgreSQL also supports standard `CASE` syntax:

```sql
SELECT
    COUNT(CASE WHEN status = 'PAID' THEN 1 END) AS paid_count,
    COUNT(CASE WHEN status = 'PENDING' THEN 1 END) AS pending_count,
    SUM(CASE WHEN status = 'PAID' THEN amount END) AS paid_amount
FROM demo_orders;
```

Choose a consistent team convention. `FILTER` shines when multiple distinct aggregates have their own conditions, while `CASE` is flexible for **multi-branch value transformations**, not just row filtering.

### 15.2. SQL Server: Using CASE

In SQL Server T-SQL:

```sql
SELECT
    COUNT(*) AS all_orders,
    SUM(CASE WHEN status = 'PAID' THEN 1 ELSE 0 END)
        AS paid_orders,
    COUNT(CASE WHEN status = 'PENDING' THEN 1 END)
        AS pending_orders,
    SUM(CASE WHEN status = 'PAID' THEN amount END)
        AS paid_amount
FROM dbo.orders;
```

`dbo.orders` is a **hypothetical SQL Server example table**, not the PostgreSQL temporary table from Section 1. On matching data, the metrics equal our earlier results.

SQL Server uses `BIT` for stored boolean-like columns; do not assume `SUM(status = 'PAID')` is valid arithmetic syntax as in some dialects. **`CASE` returning 1 or 0** is clearer and safer.

When many status-breakdown columns are needed, SQL Server also offers `PIVOT`, though `PIVOT` does not automatically handle **ratios, `DISTINCT`, `NULL` completeness checks, or mixed aggregate types**. `CASE` remains the most extensible foundation for diverse KPIs.

### 15.3. MySQL: CASE or IF()

MySQL supports:

```sql
SELECT
    COUNT(*) AS all_orders,
    SUM(CASE WHEN status = 'PAID' THEN 1 ELSE 0 END)
        AS paid_orders,
    SUM(CASE WHEN status = 'PENDING' THEN 1 ELSE 0 END)
        AS pending_orders,
    SUM(CASE WHEN status = 'PAID' THEN amount END)
        AS paid_amount
FROM orders;
```

MySQL also has `IF(condition, value_if_true, value_if_false)`:

```sql
SELECT
    SUM(IF(status = 'PAID', 1, 0)) AS paid_orders,
    SUM(IF(status = 'PAID', amount, NULL)) AS paid_amount
FROM orders;
```

For numeric/boolean expressions, MySQL sometimes allows `SUM(status = 'PAID')`; however, when `status` is NULL, the comparison expression itself evaluates to NULL, and summing all NULLs returns NULL. Using **`CASE ... ELSE 0`** or **`IF(..., 1, 0)`** when counting rows makes NULL handling explicit and reduces semantic surprises.

MySQL's `IF()` is not standard SQL `CASE` across other engines. When writing portable SQL, `CASE` is cleaner and less dialect-bound.

### 15.4. SQLite: Version-Dependent FILTER

SQLite 3.30.0 and newer support `FILTER` on aggregates:

```sql
SELECT
    COUNT(*) FILTER (WHERE status = 'PAID') AS paid_orders,
    SUM(amount) FILTER (WHERE status = 'PAID') AS paid_amount
FROM orders;
```

If an embedded application runs an older SQLite version, use `CASE`:

```sql
SELECT
    COUNT(CASE WHEN status = 'PAID' THEN 1 END) AS paid_orders,
    SUM(CASE WHEN status = 'PAID' THEN amount END) AS paid_amount
FROM orders;
```

Keep in mind SQLite's **flexible type affinity** and text/number conversion rules differ from PostgreSQL. To aggregate `amount` accurately, ensure values have consistent types and units; `FILTER` syntax cannot fix mistyped data.

### 15.5. BigQuery: COUNTIF and IF Inside Aggregates

In **BigQuery's GoogleSQL**, `COUNTIF` is often the most direct way to count TRUE conditions:

```sql
SELECT
    COUNT(*) AS all_orders,
    COUNTIF(status = 'PAID') AS paid_orders,
    COUNTIF(status = 'PENDING') AS pending_orders,
    SUM(IF(status = 'PAID', amount, NULL)) AS paid_amount
FROM `project.dataset.orders`;
```

``project.dataset.orders`` is an illustrative fully qualified BigQuery table name; substitute your own project/dataset/table. `COUNTIF` counts only rows where the condition is TRUE, never treating FALSE or NULL/UNKNOWN as TRUE. `IF` in GoogleSQL takes a condition, a true-value, and a false/other-value, letting you choose whether non-matching rows yield NULL or 0.

Count unique PAID customers using the pattern:

```sql
SELECT
    COUNT(DISTINCT IF(status = 'PAID', customer_id, NULL))
        AS paid_customers
FROM `project.dataset.orders`;
```

Do not try to use `COUNTIF(DISTINCT ...)` expecting it to replace `COUNT DISTINCT` over customer IDs; the two operations mean different things. `COUNT(DISTINCT IF(...))` makes the unique target explicit.

BigQuery has its own aggregate functions and NULL controls; when writing cross-engine SQL, never assume BigQuery supports verbatim `FILTER (WHERE ...)` just because PostgreSQL does.

### 15.6. Oracle: CASE as the Baseline Approach

An Oracle example using `CASE`:

```sql
SELECT
    SUM(CASE WHEN status = 'PAID' THEN 1 ELSE 0 END)
        AS paid_orders,
    SUM(CASE WHEN status = 'PAID' THEN amount END)
        AS paid_amount,
    COUNT(DISTINCT CASE
        WHEN status = 'PAID' THEN customer_id
    END) AS paid_customers
FROM orders;
```

Oracle also provides `DECODE` and `PIVOT` for appropriate tasks, yet `CASE` expresses complex predicates cleanly and translates easily across DBMSs. Always check `FILTER` support, function names, and aggregate syntax against your deployed Oracle version; **never replace all `CASE` expressions with `FILTER` without verifying support**.

## 16. Complex CASE: Multi-Branch Classification and Weights

`FILTER` selects rows for an aggregate, whereas `CASE` can **compute values across multiple rules** before feeding them to an aggregate. Suppose a business assigns weights:

- PAID: count 100% of `amount`.
- PENDING: count only 30% of `amount` for forecasting.
- CANCELED/REFUNDED: contribute 0.
- NULL status: unknown, exclude from forecast metric.

```sql
SELECT
    SUM(
        CASE
            WHEN status = 'PAID' THEN amount
            WHEN status = 'PENDING' THEN amount * 0.30
            WHEN status IN ('CANCELED', 'REFUNDED') THEN 0
            ELSE NULL
        END
    ) AS weighted_forecast
FROM demo_orders;
```

This is strictly an **illustrative rule to demonstrate `CASE`**, not a standard financial formula. The total depends on how NULL amounts and unknown statuses are handled; if missing data is material, accompany it with data-quality warnings.

You can combine `CASE` and `FILTER`:

```sql
SELECT
    SUM(
        CASE
            WHEN status = 'PAID' THEN amount
            WHEN status = 'PENDING' THEN amount * 0.30
            ELSE 0
        END
    ) FILTER (WHERE status IS NOT NULL) AS weighted_forecast
FROM demo_orders;
```

Here `FILTER` excludes all NULL-status rows, while `CASE` assigns weights to the remaining rows. Separating filtering from calculation helps readers follow the rules when data sources become complex.

### 16.1. Avoid Confusing COUNT with Weighted Sums

```sql
COUNT(CASE WHEN status = 'PAID' THEN amount END)
```

is **not** the PAID monetary total, nor is it the PAID order count if `amount` can be NULL; it counts only PAID rows where `amount` is non-NULL. When a metric represents revenue or a weighted score, use `SUM` on the appropriate numeric expression.

### 16.2. When to Combine WHERE with CASE?

If a report only cares about orders within a date range and breaks down multiple metrics by status:

```sql
SELECT
    COUNT(*) AS august_orders,
    SUM(CASE WHEN status = 'PAID' THEN 1 ELSE 0 END)
        AS august_paid_orders,
    SUM(CASE WHEN status = 'PAID' THEN amount END)
        AS august_paid_amount
FROM demo_orders
WHERE created_on >= DATE '2026-08-01'
  AND created_on <  DATE '2026-09-01';
```

`WHERE` filters out-of-range dates for **the overall report scope**; `CASE` filters for **each metric's individual scope**. They work naturally together rather than being an all-or-nothing choice between `WHERE` and `CASE`.

## 17. Prevent Duplicate Counting from JOINs Before Aggregating

Conditional aggregation **does not fix JOIN row multiplication on its own**. Suppose an order has two line items; joining `orders` with `order_items` repeats that order multiple times:

```text
orders:
  order 101, PAID, amount=120

order_items:
  (101, line=1)
  (101, line=2)

After JOIN:
  (101, PAID, 120, line=1)
  (101, PAID, 120, line=2)
```

If you run `SUM(CASE WHEN status='PAID' THEN o.amount END)` on the joined result, **120 gets summed twice**. Swapping `CASE` for `FILTER` does not fix this bug either:

```sql
-- Error-prone when an order has multiple lines:
SELECT
    SUM(o.amount) FILTER (WHERE o.status = 'PAID')
FROM orders AS o
JOIN order_items AS i
    ON i.order_id = o.order_id;
```

Determine **the unit of each row after the JOIN** before selecting metrics:

- If the KPI counts orders, compute it on `orders`, or use `COUNT(DISTINCT o.order_id)` when predicates and grain permit.
- If the KPI sums **order totals**, aggregate each order **once**, e.g., in a dedicated CTE before joining many-to-many data.
- If the KPI sums line-item amounts, use `line_amount` from the child table and control line-level grain instead of repeatedly summing `orders.amount`.

### 17.1. Distinguish COUNT DISTINCT from SUM DISTINCT

`COUNT(DISTINCT o.order_id)` can solve unique order counting, yet **`SUM(DISTINCT o.amount)` is not a general solution for deduplicating JOINs**. Two distinct orders that both have `amount = 120` would be summed only once by `SUM DISTINCT` because it deduplicates **amount values**, not **order records**.

To compute revenue accurately, fix the grain or aggregate by **order identifier key**, never by distinct monetary values.

## 18. Performance and Execution Plans

Putting multiple `CASE`/`FILTER` metrics in one `SELECT` is often convenient because they share the same input row set, though there is no guarantee a multi-aggregate SQL query is always faster than separate queries. Performance depends on:

1. Number of rows read after `WHERE`.
2. `GROUP BY` strategy and number of groups.
3. Volume and complexity of `CASE`/`FILTER` conditions.
4. Number of `DISTINCT` aggregates and distinct-value cardinality.
5. Indexes, partitioning, statistics, and optimizer choices.
6. Whether a `JOIN` multiplies rows.

### 18.1. FILTER Inside an Aggregate Does Not Replace an Index-Friendly WHERE

Example:

```sql
SELECT
    COUNT(*) FILTER (WHERE status = 'PAID')
FROM demo_orders;
```

Semantically, the aggregate still runs over the query's input row set and decides which rows enter the count. The DBMS may optimize it, yet **never assume** writing `FILTER` always reads as few rows as:

```sql
SELECT COUNT(*)
FROM demo_orders
WHERE status = 'PAID';
```

In the second query, `WHERE` restricts the query's input rows directly, potentially enabling an index on `status`. However, if a report needs **both PAID and PENDING** on the same row, splitting into two `COUNT` queries carries its own overhead and consistency considerations. Decide based on semantics and measured plans.

### 18.2. Indexes and Partitioning

An example index for date-and-status reporting in PostgreSQL:

```sql
CREATE INDEX idx_demo_orders_date_status
ON demo_orders (created_on, status);
```

An index can help queries filtering by date and/or status, depending on column order, selectivity, and how the DBMS uses indexes. On a 10-row table, a sequential scan (`Seq Scan`) is cheaper than an index scan.

PostgreSQL also supports **partial indexes**:

```sql
CREATE INDEX idx_demo_orders_paid_date
ON demo_orders (created_on)
WHERE status = 'PAID';
```

This index helps queries whose `WHERE` clause explicitly lets the optimizer infer `status = 'PAID'`. Do not assume a `COUNT FILTER` query without an overall `status` predicate in `WHERE` automatically uses a partial index just for the PAID portion. To verify, run `EXPLAIN`.

### 18.3. EXPLAIN and Representative Data

```sql
EXPLAIN
SELECT
    COUNT(*) AS all_orders,
    COUNT(*) FILTER (WHERE status = 'PAID') AS paid_orders,
    SUM(amount) FILTER (WHERE status = 'PAID') AS paid_amount
FROM demo_orders;
```

When testing in an appropriate environment:

```sql
EXPLAIN (ANALYZE, BUFFERS)
SELECT
    customer_id,
    COUNT(*) FILTER (WHERE status = 'PAID') AS paid_orders
FROM demo_orders
GROUP BY customer_id;
```

`EXPLAIN` shows the estimated plan; `EXPLAIN (ANALYZE, BUFFERS)` in PostgreSQL **actually executes the query** and reports timing, row counts, and buffer usage. On tiny datasets, this only lets you inspect operators like `Agg`/`GroupAggregate`/`HashAggregate` or `Scan`, not draw production performance conclusions.

### 18.4. Parameterizing Status Predicates

Instead of concatenating user-supplied status strings directly into SQL:

```sql
-- Avoid unchecked string concatenation:
-- "... FILTER (WHERE status = '" + input + "')"
```

bind parameters:

```sql
-- PostgreSQL:
PREPARE count_status(TEXT) AS
SELECT
    COUNT(*) FILTER (WHERE status = $1) AS selected_status_orders
FROM demo_orders;

EXECUTE count_status('PAID');
```

When an application selects **fixed business metrics** (PAID, PENDING, CANCELED), hardcode the fixed business predicates and bind date ranges, tenant IDs, or user parameters properly. If users can choose a dynamic set of statuses, validate against an allowlist of column names/SQL expressions; never inject unvalidated input as SQL identifiers or query logic.

## 19. Common Misconceptions and Mistakes

| Misconception | Consequence | Better pattern / explanation |
| --- | --- | --- |
| `COUNT(CASE WHEN p THEN 1 ELSE 0 END)` counts rows matching p | COUNT counts 0 too, so it counts every row | `COUNT(CASE WHEN p THEN 1 END)` |
| `SUM(CASE WHEN p THEN 1 END)` always returns 0 when nothing matches | Zero non-NULL values → SUM returns NULL | `COUNT(CASE WHEN p THEN 1 END)` or business-approved `COALESCE` |
| `SUM(CASE WHEN p THEN 1 ELSE 0 END)` always returns 0 even on an empty set | SUM over 0 rows returns NULL | `COUNT` or intentional `COALESCE` |
| `COUNT(CASE WHEN p THEN amount END)` counts all rows matching p | Rows with NULL `amount` are skipped | Use `THEN 1` to count rows |
| `SUM(... ELSE 0 END)` is always safe for revenue reports | Can hide missing/unknown amounts | Track missing amounts and separate display conventions |
| `AVG(CASE WHEN p THEN amount ELSE 0 END)` is the average of subset p | Non-matching rows add 0s to the denominator | Omit `ELSE` so they become NULL |
| `FILTER` strips NULLs from aggregate arguments in a special way | `FILTER` only selects rows; the aggregate's own NULL rules still apply | Distinguish `COUNT(*)` from `COUNT(amount)` |
| `FILTER` exists in every DBMS | Many dialects do not support it | Use `CASE` or native equivalents |
| Counting `status IS NULL` after `LEFT JOIN` using `COUNT(*) FILTER` | Also counts placeholder rows of customers with no orders | Use `COUNT(o.order_id)` or require a real ID |
| Putting `status = 'PAID'` in `WHERE` when wanting all customers | Drops customers without PAID orders | Put condition inside aggregate or `ON` as needed |
| `COALESCE`ing NULL `paid_amount` to 0 means all amounts are known | Blurs empty groups and unknown amounts | Add data-quality counts and reporting rules |
| `SUM(DISTINCT amount)` fixes JOIN row duplication | Two orders with equal amounts get undercounted | Aggregate by order key at the proper grain |
| `COUNT(order_id)` and `COUNT(DISTINCT customer_id)` are the same KPI | One customer can place multiple orders | Name metrics after the exact entity counted |
| `FILTER` is automatically faster than `CASE` | Optimizers handle them differently | Read execution plans and measure |
| `100 * paid / total` always gives an exact percentage | Risks integer division or division by zero | Use decimal arithmetic and `NULLIF(total, 0)` |

## 20. Practice Exercises

These exercises use the two temporary tables `demo_customers` and `demo_orders` from Section 1. **Predict the outputs before running them** to solidify the differences between `CASE`/`FILTER`, `COUNT`/`SUM`, and `NULL`.

### Exercise 1 — Count Across Three Statuses

Write a SQL query returning `all_orders`, `paid_orders`, `pending_orders`, and `canceled_orders`. Write:

1. A version using **only `CASE`** inside `COUNT` or `SUM`.
2. A PostgreSQL version **using `FILTER`**.

Expected result on the sample data: **10, 5, 2, 1**.

### Exercise 2 — COUNT and ELSE 0

Explain the difference between:

```sql
COUNT(CASE WHEN status = 'PAID' THEN 1 END)
```

and:

```sql
COUNT(CASE WHEN status = 'PAID' THEN 1 ELSE 0 END)
```

Why does the second expression evaluate to 10 instead of 5? If you replace `COUNT` with `SUM`, how do the results and empty-set behavior differ?

### Exercise 3 — Known Revenue and Missing Data

Write an aggregation query returning four figures: PAID order count, PAID orders with non-NULL amount, PAID orders missing amount, and known PAID total amount. Try both `CASE` and `FILTER`. On the sample data, the values are **5, 4, 1, 410.00**, respectively.

### Exercise 4 — Averages and Two Denominators

Compute conditional `AVG(amount)` for PAID orders. Explain why the result is **102.50**, not **82.00**. If the product wants to assume NULL amounts equal 0, what transformation is needed, and how should you document that assumption for report readers?

### Exercise 5 — Keep Customers Without Orders

Use `LEFT JOIN` to list all five customers, returning:

- `customer_name`
- `total_orders`
- `paid_orders`
- `pending_orders`
- `paid_amount`

Customer Em must have an order count of 0, not 1. Why does `COUNT(*)` after `LEFT JOIN` go wrong? If you want to detect orders with NULL status, why would `COUNT(*) FILTER (WHERE o.status IS NULL)` also be wrong for Em?

### Exercise 6 — Unique Paying Customers

Rewrite:

```sql
COUNT(DISTINCT customer_id)
    FILTER (WHERE status = 'PAID')
```

using `CASE` inside `COUNT DISTINCT`. Explain why the PAID customer count is **4** even though the PAID order count is **5**. If An places three more PAID orders, how do both metrics change?

### Exercise 7 — Percentage per Customer

Compute the percentage of PAID orders out of all orders per customer using `LEFT JOIN`. When a customer has zero orders, should the ratio be `NULL` or `0` per your requirement? Write an expression using `NULLIF` to avoid division by zero, and explain how display formatting should not alter mathematical meaning.

### Exercise 8 — Write in Two Dialects

Write a query computing `paid_orders`, `pending_orders`, and `paid_amount` for:

1. PostgreSQL using `FILTER`.
2. SQL Server or MySQL using `CASE`.

Pay attention to table names, data types, and each DBMS's assumed syntax. Do not write `FILTER` as if SQL Server supported PostgreSQL's syntax.

### Exercise 9 — BigQuery COUNTIF

Rewrite:

```sql
COUNT(*) FILTER (WHERE status = 'PAID')
```

using BigQuery's `COUNTIF`. To count unique PAID customers, use `COUNT(DISTINCT IF(...))`. Why can't you turn "order count" into "customer count" while keeping `COUNTIF` without changing what is being counted?

### Exercise 10 — JOIN Row Multiplication

An order has two line items, each joining to the same `orders` row with `amount = 120`. If you aggregate with `SUM(o.amount) FILTER (WHERE status='PAID')` after the JOIN, what happens? Why doesn't `SUM(DISTINCT o.amount)` solve every case? Propose aggregating by `order_id` or removing the unnecessary JOIN.

### Exercise 11 — Pick the Right Placement for WHERE/HAVING/FILTER

You need a report **for August 2026** showing each customer's total orders, PAID orders, keeping only customers with at least **two** PAID orders. Where does the date filter go? Where does the PAID filter in the count go? Does "at least two PAID orders" belong in `WHERE` or `HAVING`?

Hint: `WHERE` filters the date range, `FILTER` or `CASE` computes the metric, and `HAVING` restricts the aggregated groups.

### Exercise 12 — Design a Data-Quality Exercise Yourself

In a real report, if there are 10 PAID orders but 3 have unknown amounts, how should `SUM(amount)` be named so users do not mistake it for complete revenue? Add `paid_orders_missing_amount`, propose a display rule when a metric has missing data, and outline a process to resolve missing records.

## 21. Summary: Conditions Belong to Their Metrics

```text
Rows from FROM/JOIN
        |
        v
Overall WHERE: sets report scope (dates, tenant, permissions...)
        |
        v
GROUP BY: per customer / region / month / whole table
        |
        +------------------------------+
        |                              |
        v                              v
COUNT(*)                         Conditional Aggregates
Total rows in group              CASE or FILTER
                                       |
                           +-----------+-----------+
                           |           |           |
                           v           v           v
                        PAID count  PENDING count  PAID amount
                           |           |           |
                           +-----------+-----------+
                                       |
                                       v
                         HAVING / ORDER BY / result
```

**`CASE` inside aggregate functions** is a flexible technique widely portable across SQL dialects. **`FILTER (WHERE ...)`** makes per-aggregate conditions concise and readable in PostgreSQL, SQLite, and other supporting engines. `COUNT(*) FILTER (...)` and `COUNT(CASE WHEN ... THEN 1 END)` both count matching rows, whereas `COUNT(CASE WHEN ... THEN amount END)` requires non-NULL `amount`; `SUM` returns NULL when there are no values to sum. These are distinctions with real practical consequences.

Rule of thumb for writing reports: **define the single-row grain, the overall data scope, each KPI's specific filter, NULL handling, and statistical denominators, then pick the syntax matching your DBMS**. A multi-metric SQL query is trustworthy only when every figure measures exactly what the user needs—including empty groups and missing data.
