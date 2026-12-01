# Simple CASE and Searched CASE

In many SQL queries, the value to display or compute depends on a rule: an order with status `NEW` is displayed as “New”, an order with a value of 500 or more is placed in the “Large” group, and orders without an amount yet need to be recorded separately. To express such choices **directly within a single SQL expression**, we use `CASE`.

SQL has **two ways to write CASE**:

1. **Simple `CASE`**: compares **one expression** against each `WHEN` value.
2. **Searched `CASE`**: evaluates **multiple Boolean conditions** that can use comparison operators, `AND`, `OR`, `IS NULL`, value ranges, and multiple columns.

Both return **a single value** per row or per expression evaluation. They do not create control-flow statements like `IF/ELSE` in an application; SQL continues processing the result set according to query semantics.

This lesson belongs to **Database SQL → Conditional Branching in SQL**, using PostgreSQL as the practice environment. The core `CASE` syntax is part of standard SQL and is supported by many DBMSs, although data type details and some accompanying functions may vary.

## 1. General syntax and how to read it

### 1.1. Simple CASE

~~~sql
CASE expression
    WHEN value_1 THEN result_1
    WHEN value_2 THEN result_2
    ...
    ELSE default_result
END
~~~

First, SQL evaluates `expression`. Then it compares that value sequentially against `value_1`, `value_2`, ... using the corresponding equality comparison semantics. The first matching branch is selected; the value following `THEN` in that branch becomes the result.

Example of a complete expression:

~~~sql
CASE order_status
    WHEN 'NEW' THEN 'New'
    WHEN 'PAID' THEN 'Paid'
    ELSE 'Other'
END
~~~

If `order_status = 'NEW'`, the result is `'New'`; if `order_status = 'PAID'`, it is `'Paid'`; other cases use `ELSE`.

### 1.2. Searched CASE

~~~sql
CASE
    WHEN condition_1 THEN result_1
    WHEN condition_2 THEN result_2
    ...
    ELSE default_result
END
~~~

In this form, each `WHEN` contains **an independent condition**. SQL chooses the result in `THEN` of the **first condition that evaluates to TRUE**.

Example:

~~~sql
CASE
    WHEN amount IS NULL THEN 'No amount'
    WHEN amount >= 500 THEN 'Large'
    WHEN amount >= 100 THEN 'Medium'
    ELSE 'Small'
END
~~~

The searched form is suitable when you need to check **thresholds**, **ranges**, **multiple columns**, **NULL**, or combined rules.

### 1.3. Common components

| Component | Role |
| --- | --- |
| `CASE` | Starts the conditional expression |
| `WHEN` | Value to compare (simple form) or Boolean condition (searched form) |
| `THEN` | Value returned if the corresponding branch is selected |
| `ELSE` | Value returned when no branch matches; optional |
| `END` | Ends the **CASE expression**, required |
| `AS alias` | Names the result column when using `CASE` in `SELECT` |

If `ELSE` is omitted and no `WHEN` matches, the `CASE` expression returns **`NULL`**. `END` closes the expression, while the semicolon `;` normally terminates **the entire SQL statement**; you do not add `;` after each `THEN`.

## 2. Creating sample data to test both CASE forms

Use the **practice PostgreSQL** database with table creation privileges. Run the following script **once** in a database that does not yet have the `lab_case_orders_151` table:

~~~sql
CREATE TABLE lab_case_orders_151 (
    order_id INTEGER PRIMARY KEY,
    customer_name VARCHAR(80) NOT NULL,
    order_status VARCHAR(12)
        CHECK (order_status IN ('NEW', 'PAID', 'SHIPPED', 'CANCELLED')),
    amount NUMERIC(12, 2) CHECK (amount >= 0),
    due_on DATE
);

INSERT INTO lab_case_orders_151
    (order_id, customer_name, order_status, amount, due_on)
VALUES
    (101, 'An',   'NEW',       120.00, DATE '2026-11-20'),
    (102, 'Binh', 'PAID',      450.00, DATE '2026-11-12'),
    (103, 'Chi',  'CANCELLED',   0.00, DATE '2026-11-05'),
    (104, 'Dung', 'SHIPPED',   950.00, DATE '2026-11-09'),
    (105, 'Ha',   'NEW',        80.00, DATE '2026-11-11'),
    (106, 'Lan',  NULL,        300.00, DATE '2026-11-10'),
    (107, 'Minh', 'PAID',       NULL,  DATE '2026-11-13'),
    (108, 'Nga',  'NEW',      1000.00, NULL);
~~~

View the data in explicit ID order:

~~~sql
SELECT order_id, customer_name, order_status, amount, due_on
FROM lab_case_orders_151
ORDER BY order_id;
~~~

| order_id | customer_name | order_status | amount | due_on |
| ---: | --- | --- | ---: | --- |
| 101 | An | NEW | 120.00 | 2026-11-20 |
| 102 | Binh | PAID | 450.00 | 2026-11-12 |
| 103 | Chi | CANCELLED | 0.00 | 2026-11-05 |
| 104 | Dung | SHIPPED | 950.00 | 2026-11-09 |
| 105 | Ha | NEW | 80.00 | 2026-11-11 |
| 106 | Lan | `NULL` | 300.00 | 2026-11-10 |
| 107 | Minh | PAID | `NULL` | 2026-11-13 |
| 108 | Nga | NEW | 1000.00 | `NULL` |

From this table we can see:

- A status column with several **fixed values** is well suited for simple `CASE`.
- An amount column with **multiple thresholds** and possible `NULL` values is well suited for searched `CASE`.
- Due date, status, and amount can be combined to reach a **multi-column** conclusion.
- Row 106 has a `NULL` status, row 107 has a `NULL` amount, and row 108 has a `NULL` due date, which helps demonstrate the impact of three-valued logic.

The examples below assume the sample data has not been modified. In queries displaying results, we use `ORDER BY order_id` when we want to preserve a deterministic order.

## 3. Simple CASE: mapping codes to display labels

This is a classic use case: a column holds **status codes** and we want to translate them into human-readable labels.

~~~sql
SELECT
    order_id,
    customer_name,
    order_status,
    CASE order_status
        WHEN 'NEW' THEN 'New'
        WHEN 'PAID' THEN 'Paid'
        WHEN 'SHIPPED' THEN 'Shipped'
        WHEN 'CANCELLED' THEN 'Cancelled'
        ELSE 'Unspecified'
    END AS status_label
FROM lab_case_orders_151
ORDER BY order_id;
~~~

Result:

| order_id | order_status | status_label |
| ---: | --- | --- |
| 101 | NEW | New |
| 102 | PAID | Paid |
| 103 | CANCELLED | Cancelled |
| 104 | SHIPPED | Shipped |
| 105 | NEW | New |
| 106 | `NULL` | Unspecified |
| 107 | PAID | Paid |
| 108 | NEW | New |

Explanation:

1. `CASE order_status` specifies the expression to compare against the `WHEN` values.
2. Each `WHEN '...' THEN '...'` maps **one value** to **one result**.
3. `ELSE 'Unspecified'` is the fallback branch; in the sample data, the row with `order_status IS NULL` enters this branch.
4. `END AS status_label` closes `CASE` and names the result column. It **does not change** the name or data of the `order_status` column in the table.

`CASE` in `SELECT` only produces **returned values** during the query; running it does not update the underlying stored values.

### 3.1. The same idea can be written with searched CASE

~~~sql
SELECT
    order_id,
    CASE
        WHEN order_status = 'NEW' THEN 'New'
        WHEN order_status = 'PAID' THEN 'Paid'
        WHEN order_status = 'SHIPPED' THEN 'Shipped'
        WHEN order_status = 'CANCELLED' THEN 'Cancelled'
        ELSE 'Unspecified'
    END AS status_label
FROM lab_case_orders_151
ORDER BY order_id;
~~~

With the sample data and comparison semantics in PostgreSQL, the result matches the `CASE order_status WHEN ...` example. The difference lies in how it is expressed:

- The simple form writes the `order_status` expression **once** and then lists matching values.
- The searched form writes the **full comparison** in each `WHEN` and can be extended with `AND`, `OR`, `IS NULL`, `>=`, etc.

When all branches are simply “one column equals one of a few fixed codes”, simple `CASE` is usually easier to read. When branches follow different rules, searched `CASE` is clearer.

## 4. Searched CASE: classifying by thresholds and ranges

Requirement: group the amount values:

- Unknown amount: `amount IS NULL` → “No value”.
- **500 or more** → “Large”.
- **From 100 to under 500** → “Medium”.
- **Under 100** → “Small”.

Written with searched `CASE`:

~~~sql
SELECT
    order_id,
    customer_name,
    amount,
    CASE
        WHEN amount IS NULL THEN 'No value'
        WHEN amount >= 500 THEN 'Large'
        WHEN amount >= 100 THEN 'Medium'
        ELSE 'Small'
    END AS amount_group
FROM lab_case_orders_151
ORDER BY order_id;
~~~

Result:

| order_id | amount | amount_group |
| ---: | ---: | --- |
| 101 | 120.00 | Medium |
| 102 | 450.00 | Medium |
| 103 | 0.00 | Small |
| 104 | 950.00 | Large |
| 105 | 80.00 | Small |
| 106 | 300.00 | Medium |
| 107 | `NULL` | No value |
| 108 | 1000.00 | Large |

Here we see three characteristics of searched `CASE`:

1. `WHEN amount IS NULL` does not use equality comparison, but instead checks for **a missing value**.
2. Branches use range conditions `amount >= ...`, rather than merely comparing against a fixed code.
3. When evaluating the `amount >= 100` branch, rows with `amount >= 500` have already been handled by the **preceding** branch, so adding `AND amount < 500` is unnecessary in this example.

### 4.1. WHEN order changes the result

`CASE` selects **the first branch whose condition is TRUE**. Therefore, ordering branches from specific/high priority to low priority is critical:

~~~sql
-- Logically INCORRECT if you want to classify 500 or more as "Large".
CASE
    WHEN amount >= 100 THEN 'Medium'
    WHEN amount >= 500 THEN 'Large'
    ELSE 'Small'
END
~~~

With `amount = 950`, the first condition `amount >= 100` is already TRUE, so the result is **“Medium”**. The `amount >= 500` branch never gets a chance to be selected.

The right way is to check higher thresholds first:

~~~sql
CASE
    WHEN amount >= 500 THEN 'Large'
    WHEN amount >= 100 THEN 'Medium'
    ELSE 'Small'
END
~~~

This example still needs the `amount IS NULL` branch if the business logic requires distinguishing “no value” from the small group. Without that branch, `amount = NULL` satisfies neither `>= 500` nor `>= 100` and falls into `ELSE 'Small'`, misrepresenting the data.

### 4.2. WHEN can use AND, OR, and BETWEEN

A `WHEN` condition can combine multiple checks:

~~~sql
CASE
    WHEN order_status = 'NEW' AND amount >= 500
        THEN 'New - High value'
    WHEN order_status = 'NEW' AND amount >= 100
        THEN 'New - Medium value'
    WHEN order_status IN ('PAID', 'SHIPPED')
        THEN 'Processed'
    ELSE 'Needs review'
END
~~~

If you use `BETWEEN 100 AND 499` on a `NUMERIC` column with two decimal places, the condition will **fail to cover 499.50**, because `BETWEEN` includes both endpoints but the upper bound is only 499. Prefer `amount >= 100 AND amount < 500` or the threshold ordering shown earlier to define ranges accurately.

**Do not treat `CASE` as something that infers intent automatically:** if a business rule changes from “≥500” to “>500”, you must update the corresponding operator and test the boundary value 500.

## 5. CASE and three-valued logic: TRUE, FALSE, UNKNOWN

In SQL, a Boolean condition can evaluate to **TRUE**, **FALSE**, or **UNKNOWN** due to `NULL`. With `CASE WHEN condition THEN ...`:

- `TRUE` → selects that branch (if no earlier branch was TRUE).
- `FALSE` → skips the branch.
- `UNKNOWN` → also skips the branch; it is not treated as TRUE.

Example:

~~~sql
SELECT
    order_id,
    order_status,
    CASE
        WHEN order_status = 'NEW' THEN 'New'
        WHEN order_status <> 'NEW' THEN 'Not new'
        ELSE 'Unknown'
    END AS status_check
FROM lab_case_orders_151
ORDER BY order_id;
~~~

Row 106 has `order_status IS NULL`, so both `order_status = 'NEW'` and `order_status <> 'NEW'` evaluate to **UNKNOWN**. The result for row 106 is **“Unknown”**, not “Not new”.

### 5.1. Why is CASE col WHEN NULL THEN ... incorrect?

A common mistake:

~~~sql
-- INCORRECT if you want to catch NULL values.
CASE order_status
    WHEN NULL THEN 'No status'
    ELSE 'Has status'
END
~~~

In PostgreSQL and standard SQL semantics, matching in simple `CASE` is based on equality comparison. `NULL = NULL` evaluates to **UNKNOWN**, so `WHEN NULL` **does not match** rows where `order_status IS NULL`. The expression above returns `'Has status'` even when the data is `NULL`.

Write it properly using searched `CASE`:

~~~sql
CASE
    WHEN order_status IS NULL THEN 'No status'
    ELSE 'Has status'
END
~~~

Or combine `IS NULL` with other status codes:

~~~sql
CASE
    WHEN order_status IS NULL THEN 'Unspecified'
    WHEN order_status = 'CANCELLED' THEN 'Cancelled'
    WHEN order_status = 'NEW' THEN 'New'
    ELSE 'Processed'
END
~~~

**Rule of thumb:** when you need to detect `NULL`, use `IS NULL` or `IS NOT NULL` in `CASE WHEN`. Do not use `= NULL`, `<> NULL`, or `CASE x WHEN NULL` to catch missing values.

### 5.2. What do you get when ELSE is omitted?

~~~sql
SELECT
    order_id,
    CASE order_status
        WHEN 'PAID' THEN 'Paid'
    END AS payment_label
FROM lab_case_orders_151
ORDER BY order_id;
~~~

Only orders 102 and 107 get `payment_label = 'Paid'`. The other six orders receive **`NULL`** in the result column.

That is the default behavior of a `CASE` expression when no branch matches and there is no `ELSE`. Here `NULL` is the **value of the query expression**, not the original table data being updated to `NULL`.

## 6. Multi-column CASE: processing status and payment due date

A common scenario is when rules depend on both **status** and **due date**. Suppose the reporting convention is as follows:

1. `CANCELLED` order → “Cancelled”, not checked for overdue.
2. `PAID` or `SHIPPED` order → “Processed”.
3. Unknown status → “Unspecified”.
4. No due date → “No due date”.
5. Due date **before the evaluation date** → “Overdue”.
6. Otherwise → “On time”.

To keep the lab results consistent regardless of the day you run it, use **a fixed reference date of 2026-11-14**, instead of `CURRENT_DATE`:

~~~sql
SELECT
    order_id,
    customer_name,
    order_status,
    due_on,
    CASE
        WHEN order_status = 'CANCELLED' THEN 'Cancelled'
        WHEN order_status IN ('PAID', 'SHIPPED') THEN 'Processed'
        WHEN order_status IS NULL THEN 'Unspecified'
        WHEN due_on IS NULL THEN 'No due date'
        WHEN due_on < DATE '2026-11-14' THEN 'Overdue'
        ELSE 'On time'
    END AS processing_label
FROM lab_case_orders_151
ORDER BY order_id;
~~~

| order_id | order_status | due_on | processing_label |
| ---: | --- | --- | --- |
| 101 | NEW | 2026-11-20 | On time |
| 102 | PAID | 2026-11-12 | Processed |
| 103 | CANCELLED | 2026-11-05 | Cancelled |
| 104 | SHIPPED | 2026-11-09 | Processed |
| 105 | NEW | 2026-11-11 | Overdue |
| 106 | `NULL` | 2026-11-10 | Unspecified |
| 107 | PAID | 2026-11-13 | Processed |
| 108 | NEW | `NULL` | No due date |

This SQL query cannot be expressed cleanly using simple `CASE order_status WHEN ...`, because several branches compare **dates**, check `NULL`, and combine multiple conditions. Searched `CASE WHEN ...` is the right fit.

Branch order is also **business priority**: paid orders with past due dates are marked “Processed” before checking for overdue status. If `WHEN due_on < ...` were placed first, orders 102/104/107 would be flagged “Overdue” even though they are already processed, contradicting the convention shown here.

In a real system, concepts like “processed”, “paid”, and “overdue” must be defined according to real data; do not assume every `SHIPPED` status means paid if the application's business workflow does not guarantee that.

## 7. CASE returns a value, not a standalone control statement

`CASE` is placed wherever SQL expects **an expression**:

~~~sql
SELECT
    order_id,
    CASE WHEN amount >= 500 THEN 'Large' ELSE 'Other' END AS amount_group
FROM lab_case_orders_151;
~~~

Here, `CASE ... END` is an expression that produces the value for the `amount_group` column. It can be used in `SELECT`, `ORDER BY`, `GROUP BY`, `HAVING`, `UPDATE` expressions, aggregate functions, and other places where a valid expression is allowed.

You cannot write `CASE ... THEN UPDATE ... ELSE DELETE ... END` and treat the branches as standalone SQL statements. That confuses a **value-returning expression** with **procedural control flow**. DBMSs with their own stored procedure languages may offer `IF`/`ELSIF`/`ELSE` or other syntax for control flow, which is a separate topic.

### 7.1. Branches should have compatible result types

A `CASE` returns **a value with a defined data type**. In PostgreSQL, the expressions in `THEN` and `ELSE` must be convertible to a common type.

Valid example:

~~~sql
SELECT
    order_id,
    CASE
        WHEN amount >= 500 THEN 'Large value'
        ELSE 'Other value'
    END AS description,
    CASE
        WHEN amount >= 500 THEN amount * 0.90
        ELSE amount
    END AS suggested_amount
FROM lab_case_orders_151
ORDER BY order_id;
~~~

`description` has a string type, while `suggested_amount` has a numeric type because both numeric branches are compatible with `amount NUMERIC`. For the row where `amount IS NULL`, the condition `amount >= 500` is UNKNOWN, so the `ELSE amount` branch returns `NULL`.

Error-prone example:

~~~sql
-- INCORRECT data types in PostgreSQL.
SELECT
    CASE WHEN amount >= 500 THEN 'Large' ELSE 0 END AS mixed_value
FROM lab_case_orders_151;
~~~

`'Large'` is a text string while `0` is an integer. PostgreSQL may try to coerce to a numeric type and raise an error converting the string to a number. For a consistent label result, use:

~~~sql
SELECT
    CASE WHEN amount >= 500 THEN 'Large' ELSE '0' END AS value_label
FROM lab_case_orders_151;
~~~

In the second example, both branches are strings. Depending on the business goal, `ELSE 'Other'` may be clearer than `'0'`.

### 7.2. CASE and handling division by zero

When you need to compute a ratio, you might write:

~~~sql
SELECT
    CASE
        WHEN 0 = 0 THEN NULL
        ELSE 10.0 / 0
    END AS ratio;
~~~

However, **you should not rely on placing a failing calculation inside an unselected branch to guarantee every query is safe**. In PostgreSQL, the planner may eagerly evaluate certain constant expressions or functions even when you expect the `CASE` branch not to be reached. Nor does `CASE` give you full control over the evaluation order of side effects for all expressions/functions.

The clear way to handle a potentially zero denominator in arithmetic expressions is:

~~~sql
SELECT
    10.0 / NULLIF(0, 0) AS safe_ratio;
~~~

The `NULL` result represents an undefined ratio in the example. With real data, you can use `NULLIF(denominator, 0)`, combined with `CASE` to label the cause if needed. This section only illustrates a limitation of `CASE`; do not treat `CASE` as a substitute for data constraints or proper business logic.

## 8. CASE in ORDER BY: sorting by business priority

Standard `ORDER BY` sorts text according to collation rules or numbers by value. Sometimes, however, the requirement is **NEW before PAID, then SHIPPED, CANCELLED, and finally unknown status**; this order is not alphabetical.

Use `CASE` to generate a sort key:

~~~sql
SELECT
    order_id,
    order_status,
    CASE order_status
        WHEN 'NEW' THEN 1
        WHEN 'PAID' THEN 2
        WHEN 'SHIPPED' THEN 3
        WHEN 'CANCELLED' THEN 4
        ELSE 5
    END AS status_rank
FROM lab_case_orders_151
ORDER BY status_rank ASC, order_id ASC;
~~~

Resulting ID order:

~~~text
101, 105, 108, 102, 107, 104, 103, 106
~~~

| Group | status_rank | IDs in order |
| --- | ---: | --- |
| NEW | 1 | 101, 105, 108 |
| PAID | 2 | 102, 107 |
| SHIPPED | 3 | 104 |
| CANCELLED | 4 | 103 |
| `NULL` | 5 | 106 |

In PostgreSQL, `ORDER BY` can reference the `status_rank` alias defined in the `SELECT` list. `order_id ASC` serves as a tie-breaker for rows in the same status group, ensuring a stable order when data is unchanged.

You can place the `CASE ... END` expression directly inside `ORDER BY` without returning `status_rank` in the `SELECT` list:

~~~sql
SELECT order_id, customer_name, order_status
FROM lab_case_orders_151
ORDER BY
    CASE order_status
        WHEN 'NEW' THEN 1
        WHEN 'PAID' THEN 2
        WHEN 'SHIPPED' THEN 3
        WHEN 'CANCELLED' THEN 4
        ELSE 5
    END ASC,
    order_id ASC;
~~~

Both queries produce the same ID order in this example. Placing the expression in `ORDER BY` is appropriate when business priority is a **sorting rule**, not data that needs to be returned or stored in a table.

## 9. CASE and conditional aggregation

`CASE` is frequently placed **inside aggregate functions** to count or sum conditionally.

### 9.1. Counting orders by status

~~~sql
SELECT
    COUNT(*) AS total_orders,
    SUM(CASE WHEN order_status = 'NEW' THEN 1 ELSE 0 END) AS new_orders,
    SUM(CASE WHEN order_status = 'PAID' THEN 1 ELSE 0 END) AS paid_orders,
    SUM(CASE WHEN order_status = 'CANCELLED' THEN 1 ELSE 0 END) AS cancelled_orders,
    SUM(CASE WHEN order_status IS NULL THEN 1 ELSE 0 END) AS unknown_orders
FROM lab_case_orders_151;
~~~

Result:

| total_orders | new_orders | paid_orders | cancelled_orders | unknown_orders |
| ---: | ---: | ---: | ---: | ---: |
| 8 | 3 | 2 | 1 | 1 |

Each row contributes **1 if the condition is true**, and **0 if the condition is false or UNKNOWN**. The `SUM` function adds up those indicators.

Another way to count PAID orders:

~~~sql
SELECT
    COUNT(CASE WHEN order_status = 'PAID' THEN 1 END) AS paid_orders
FROM lab_case_orders_151;
~~~

The result is **2** because `CASE` without `ELSE` returns `NULL` for non-PAID rows, and `COUNT(expression)` only counts **non-`NULL`** values.

Do not confuse this with the following query:

~~~sql
-- INCORRECT if you want to count only PAID orders.
SELECT
    COUNT(CASE WHEN order_status = 'PAID' THEN 1 ELSE 0 END) AS count_result
FROM lab_case_orders_151;
~~~

The result is **8**: both `1` and `0` are non-`NULL`, so `COUNT(...)` counts **every row**, not just PAID rows. If you want the `ELSE 0` form, use `SUM(...)`.

### 9.2. Summing amounts conditionally

~~~sql
SELECT
    SUM(
        CASE
            WHEN order_status = 'PAID' THEN COALESCE(amount, 0)
            ELSE 0
        END
    ) AS paid_amount,
    SUM(
        CASE
            WHEN order_status = 'NEW' THEN COALESCE(amount, 0)
            ELSE 0
        END
    ) AS new_amount
FROM lab_case_orders_151;
~~~

Result: `paid_amount = 450.00` and `new_amount = 1200.00`.

- PAID includes order 102 with amount 450 and order 107 with `amount IS NULL`; here `COALESCE(amount, 0)` applies the convention that **a missing amount contributes 0 to the total**.
- NEW includes orders 101 (120), 105 (80), and 108 (1000); total `120 + 80 + 1000 = 1200`.

The convention of turning `NULL` into 0 is a **reporting choice**, not a mandatory business fact. If a missing amount means incomplete data, the system may need to report separately **how many orders lack an amount**, rather than hiding that information:

~~~sql
SELECT
    COUNT(*) AS missing_amount_count
FROM lab_case_orders_151
WHERE amount IS NULL;
~~~

The result is **1**.

In PostgreSQL, another way to write conditional counting/summing is the `FILTER` clause:

~~~sql
SELECT
    COUNT(*) FILTER (WHERE order_status = 'NEW') AS new_orders,
    COUNT(*) FILTER (WHERE order_status = 'PAID') AS paid_orders
FROM lab_case_orders_151;
~~~

`FILTER` is not supported uniformly across all DBMSs. `SUM(CASE WHEN ... THEN 1 ELSE 0 END)` is a portable pattern, though you should also consider the empty-input case: `SUM` can return `NULL` when there are no rows to aggregate, whereas `COUNT` returns 0.

## 10. CASE in GROUP BY and HAVING

If you want to group orders by **price tier**, you can use a `CASE` expression to generate the labels and then aggregate. A readable approach is to create the label in a subquery and then group in the outer query:

~~~sql
SELECT
    amount_group,
    COUNT(*) AS order_count
FROM (
    SELECT
        CASE
            WHEN amount IS NULL THEN 'No value'
            WHEN amount >= 500 THEN 'Large'
            WHEN amount >= 100 THEN 'Medium'
            ELSE 'Small'
        END AS amount_group
    FROM lab_case_orders_151
) AS classified_orders
GROUP BY amount_group
ORDER BY amount_group;
~~~

Grouped result:

| amount_group | order_count |
| --- | ---: |
| Large | 2 |
| Medium | 3 |
| No value | 1 |
| Small | 2 |

Groups are formed from the **output values of CASE**, without requiring the source table to actually have an `amount_group` column. The subquery is aliased `classified_orders` so the outer SQL query can reference its result columns.

If you only want groups with at least 3 orders, place `HAVING COUNT(*) >= 3` after `GROUP BY` in the outer query:

~~~sql
SELECT
    amount_group,
    COUNT(*) AS order_count
FROM (
    SELECT
        CASE
            WHEN amount IS NULL THEN 'No value'
            WHEN amount >= 500 THEN 'Large'
            WHEN amount >= 100 THEN 'Medium'
            ELSE 'Small'
        END AS amount_group
    FROM lab_case_orders_151
) AS classified_orders
GROUP BY amount_group
HAVING COUNT(*) >= 3
ORDER BY amount_group;
~~~

Only the **Medium (3)** group remains. `HAVING` filters **groups after aggregation**; `WHERE` filters **rows before aggregation**. `CASE` can participate in both label generation and aggregate condition expressions, but you must understand the data processing level accurately.

## 11. CASE in UPDATE: choosing the value to write

Besides `SELECT`, `CASE` can appear in the `SET` clause of an `UPDATE` statement to compute the **new value** for a column. This is an operation that **modifies real data**, so be careful with `WHERE`.

Hypothetical business example: only `NEW` orders with an amount of 500 or more receive a 10% discount. We want to see how this affects order 108:

~~~sql
BEGIN;

UPDATE lab_case_orders_151
SET amount = CASE
    WHEN order_status = 'NEW' AND amount >= 500
        THEN ROUND(amount * 0.90, 2)
    ELSE amount
END
WHERE order_id = 108;

SELECT order_id, order_status, amount
FROM lab_case_orders_151
WHERE order_id = 108;

ROLLBACK;
~~~

Inside the transaction, row 108 initially has `amount = 1000.00`; after `UPDATE` it becomes **900.00**, and then `ROLLBACK` reverts the change back to 1000.00. This is a PostgreSQL example using test data; do not run price modifications on production tables without clear business authorization.

In the statement above:

- `CASE` determines **the value to assign** to `amount`.
- `WHERE order_id = 108` determines **which rows are updated**.
- `ELSE amount` preserves the old value if the discount condition is not met.

If `ELSE` is omitted and no branch matches, the `CASE` value can be `NULL`; updating a column to `NULL` can trigger a `NOT NULL` error or overwrite data you meant to keep. With `UPDATE`, it is usually best to specify a fallback branch explicitly.

Do not use `CASE` as a substitute for row-filtering conditions: an `UPDATE` without `WHERE` can touch every row, even if only some rows actually change value. That can still affect locks, triggers, or write-ahead logs depending on the DBMS.

## 12. CASE in WHERE and how to express conditions

Because `CASE` returns an expression, PostgreSQL allows using its Boolean result in `WHERE`:

~~~sql
SELECT order_id, customer_name, order_status, amount
FROM lab_case_orders_151
WHERE CASE
    WHEN order_status = 'NEW' AND amount > 100 THEN TRUE
    ELSE FALSE
END
ORDER BY order_id;
~~~

The result is orders **101** and **108**. For this requirement, a shorter and clearer way is to use a direct condition:

~~~sql
SELECT order_id, customer_name, order_status, amount
FROM lab_case_orders_151
WHERE order_status = 'NEW'
  AND amount > 100
ORDER BY order_id;
~~~

Both queries return the same result on the sample table. `CASE` is useful when you genuinely need to **choose among multiple values or rules**; a simple filter condition generally should not be wrapped in `CASE`. That keeps the query readable and makes it easier for the optimizer to recognize direct filter predicates.

## 13. CASE can be nested, but keep rules readable

A `THEN` branch can contain another `CASE` expression. For example:

~~~sql
SELECT
    order_id,
    CASE
        WHEN order_status = 'NEW' THEN
            CASE
                WHEN amount IS NULL THEN 'New - No amount'
                WHEN amount >= 500 THEN 'New - Large value'
                ELSE 'New - Regular value'
            END
        ELSE 'Not NEW'
    END AS label
FROM lab_case_orders_151
ORDER BY order_id;
~~~

In the example, order 108 gets the label `New - Large value`; orders 101 and 105 get `New - Regular value`. Non-NEW orders receive `Not NEW`, including when `order_status IS NULL`.

Each `CASE` is closed by its own `END`. If nested too deeply, queries become hard to read and priority order becomes error-prone. You can replace deep nesting with a single `CASE WHEN` using combined `AND` conditions, or extract the classification into a view or subquery when multiple reports share the same rule.

## 14. Common mistakes with CASE

| Symptom | Cause | How to fix |
| --- | --- | --- |
| `CASE amount WHEN amount >= 500 THEN ...` | The **simple** form expects a value to compare with `amount`; `amount >= 500` is a Boolean expression, not a matching value | Use `CASE WHEN amount >= 500 THEN ...` |
| `CASE status WHEN NULL THEN ...` fails to catch NULL | `NULL = NULL` evaluates to UNKNOWN, not TRUE | Use `CASE WHEN status IS NULL THEN ...` |
| Branch `amount >= 100` placed before `amount >= 500` | The first branch already captures values of 500 and above | Place higher thresholds / higher-priority branches first |
| Missing `ELSE` causes unexpected NULLs | No branch is TRUE/matched and `ELSE` defaults to NULL | Add an `ELSE` appropriate for the business logic |
| Assigning “Small” to `amount IS NULL` | Comparison with NULL gives UNKNOWN and falls into ELSE | Add `WHEN amount IS NULL` before threshold branches |
| `THEN 'VIP' ELSE 0` causes a type error in PostgreSQL | The two branches cannot share the intended common result type | Use strings in both branches, or numbers in both branches |
| `COUNT(CASE WHEN ... THEN 1 ELSE 0 END)` counts every row | `COUNT(expression)` counts 0 as well because it is non-NULL | Use `SUM(CASE WHEN ... THEN 1 ELSE 0 END)` or `COUNT(CASE WHEN ... THEN 1 END)` |
| Assuming `CASE` in `SELECT` modifies data | The expression only generates output values | Use an `UPDATE` with appropriate conditions if you actually want to write data |
| Assuming `CASE` always prevents errors in unselected branches | Some expressions may be evaluated early during query planning | Use appropriate safe operators/functions, e.g., `NULLIF` for division |
| Missing `END` or placing `;` between `WHEN` clauses | Incomplete expression syntax | Close each `CASE` with `END`; terminate the SQL statement at the end |
| Labeling every unmatched row as “Other” even when NULL | Loses the meaning of missing data | Separate an `IS NULL` branch or choose a clear fallback label |

### A note on string comparison

`CASE order_status WHEN 'NEW'` depends on the database's string comparison semantics, including collation rules and case sensitivity. In PostgreSQL with `VARCHAR`/`TEXT` types and standard comparisons, `'NEW'` and `'new'` are normally distinct. Other DBMSs or collations may perform case-insensitive comparisons.

If status codes are critical data, use normalized values and appropriate constraints rather than relying on implicit type coercion or collation behavior. For example, the lab table uses `CHECK` to restrict allowed codes, though because `order_status` does not have `NOT NULL`, `NULL` values are still accepted.

## 15. Differences across SQL DBMSs

Both `CASE` forms belong to standard SQL constructs and can be used in PostgreSQL, MySQL, SQL Server, SQLite, and Oracle Database with very similar basic syntax:

~~~sql
-- Simple form
CASE status
    WHEN 'NEW' THEN 'New'
    WHEN 'PAID' THEN 'Paid'
    ELSE 'Other'
END

-- Searched form
CASE
    WHEN score IS NULL THEN 'No score'
    WHEN score >= 80 THEN 'Excellent'
    WHEN score >= 50 THEN 'Pass'
    ELSE 'Fail'
END
~~~

These are **two illustrative expressions**, not standalone SQL statements you can run directly without `SELECT` or a valid expression context.

| DBMS | Basic `CASE` | Points to note |
| --- | --- | --- |
| PostgreSQL | Both forms | Branch results must resolve to a common type; `CASE` can be used in `SELECT`, `ORDER BY`, `UPDATE`, etc.; supports `FILTER` as an aggregate option |
| MySQL | Both forms in expressions | Also has a `CASE` statement for stored programs with its own control-flow syntax and semantics; do not confuse it with the `CASE ... END` expression in `SELECT` |
| SQL Server | Both forms | `CASE` is **an expression**, not a control-flow statement replacing T-SQL's `IF...ELSE`; watch data type precedence/conversion rules |
| SQLite | Both forms | Provides helper functions like `iif(...)` in newer versions, but `CASE` is clearer and more portable when multiple branches are needed |
| Oracle Database | Both forms | Has the `DECODE` function for some equality-mapping cases, though searched `CASE` is more flexible; has its own type and NULL rules |

The examples in this lesson use PostgreSQL's `DATE '2026-11-14'` and `NUMERIC`. When moving to another DBMS, date literal syntax or type casting may differ, while **the meaning of both CASE forms** still rests on matching values or the first TRUE condition.

## 16. Practice exercises

The following exercises use the eight rows in `lab_case_orders_151` from section 2. Write the expressions yourself, predict the results, and then check against the answers. For commands that modify data, run them only in a test database.

### Exercise 1 — Simple CASE to map statuses

**Task:** display `order_id` and column `short_label`. `NEW` → `'N'`, `PAID` → `'P'`, `SHIPPED` → `'S'`, `CANCELLED` → `'C'`, others → `'?'`.

**Reference answer:**

~~~sql
SELECT
    order_id,
    CASE order_status
        WHEN 'NEW' THEN 'N'
        WHEN 'PAID' THEN 'P'
        WHEN 'SHIPPED' THEN 'S'
        WHEN 'CANCELLED' THEN 'C'
        ELSE '?'
    END AS short_label
FROM lab_case_orders_151
ORDER BY order_id;
~~~

Label results for IDs 101–108: **N, P, C, S, N, ?, P, N**.

### Exercise 2 — Searched CASE to group amounts

**Task:** if `amount` is `NULL`, return `'UNKNOWN'`; if `amount >= 500`, `'HIGH'`; if `amount >= 100`, `'MEDIUM'`; otherwise `'LOW'`.

**Answer:**

~~~sql
SELECT
    order_id,
    CASE
        WHEN amount IS NULL THEN 'UNKNOWN'
        WHEN amount >= 500 THEN 'HIGH'
        WHEN amount >= 100 THEN 'MEDIUM'
        ELSE 'LOW'
    END AS amount_band
FROM lab_case_orders_151
ORDER BY order_id;
~~~

Results by ID: **MEDIUM, MEDIUM, LOW, HIGH, LOW, MEDIUM, UNKNOWN, HIGH**.

### Exercise 3 — Why does reversing WHEN order produce wrong results?

~~~sql
CASE
    WHEN amount >= 100 THEN 'MEDIUM'
    WHEN amount >= 500 THEN 'HIGH'
    ELSE 'LOW'
END
~~~

**Question:** how is `amount = 950` classified? Why?

**Answer:** **MEDIUM**, because `950 >= 100` is already TRUE and appears as the first branch. To classify `950` as HIGH, move `WHEN amount >= 500` above it. If `NULL` is possible, add a dedicated branch to keep the UNKNOWN label.

### Exercise 4 — Catching NULL properly

**Task:** distinguish missing statuses from present ones. Someone wrote:

~~~sql
CASE order_status
    WHEN NULL THEN 'MISSING'
    ELSE 'PRESENT'
END
~~~

**Corrected answer:**

~~~sql
SELECT
    order_id,
    CASE
        WHEN order_status IS NULL THEN 'MISSING'
        ELSE 'PRESENT'
    END AS state
FROM lab_case_orders_151
ORDER BY order_id;
~~~

Only order **106** gets the MISSING label. `CASE x WHEN NULL` does not match `NULL` under standard equality semantics.

### Exercise 5 — Counting NEW and PAID orders in a single SELECT

**Answer:**

~~~sql
SELECT
    SUM(CASE WHEN order_status = 'NEW' THEN 1 ELSE 0 END) AS count_new,
    SUM(CASE WHEN order_status = 'PAID' THEN 1 ELSE 0 END) AS count_paid
FROM lab_case_orders_151;
~~~

Result: **count_new = 3**, **count_paid = 2**. If you use `COUNT(CASE WHEN ... THEN 1 ELSE 0 END)`, remember that both `1` and `0` are counted.

### Exercise 6 — Sorting statuses by priority

**Task:** show `NEW` orders first, `PAID` second, and other statuses last; within each group sort by ascending ID.

**Answer:**

~~~sql
SELECT order_id, order_status
FROM lab_case_orders_151
ORDER BY
    CASE order_status
        WHEN 'NEW' THEN 1
        WHEN 'PAID' THEN 2
        ELSE 3
    END ASC,
    order_id ASC;
~~~

IDs in the first two groups: **101, 105, 108**, then **102, 107**. The remaining group contains **103, 104, 106** ordered by ID.

### Exercise 7 — What happens when ELSE is missing?

~~~sql
SELECT
    order_id,
    CASE
        WHEN amount >= 500 THEN 'HIGH'
    END AS amount_flag
FROM lab_case_orders_151
ORDER BY order_id;
~~~

**Answer:** orders **104** and **108** have `amount_flag = 'HIGH'`, while the remaining orders get **`NULL`**. When `ELSE` is omitted, SQL defaults the result to NULL if no branch evaluates to TRUE, including when `amount` has no value.

### Exercise 8 — Calculating discounted amounts with CASE without modifying data

**Task:** display `order_id`, `amount`, and `suggested_amount`, where NEW orders with `amount >= 500` get a 10% discount; all other cases keep their original value. Do not update the table.

**Answer:**

~~~sql
SELECT
    order_id,
    amount,
    CASE
        WHEN order_status = 'NEW' AND amount >= 500
            THEN ROUND(amount * 0.90, 2)
        ELSE amount
    END AS suggested_amount
FROM lab_case_orders_151
ORDER BY order_id;
~~~

Only order **108** has its amount changed in the **SELECT result**, from 1000.00 to **900.00**. Order 107 still has a `NULL` amount. No rows in the table are updated.

### Exercise 9 — Searched CASE with a fixed reference date

**Task:** for NEW orders only, classify `due_on IS NULL` → `'NO_DUE'`, dates before `DATE '2026-11-14'` → `'LATE'`, otherwise → `'ON_TIME'`. For statuses other than NEW, return `'NOT_NEW'`.

**Answer:**

~~~sql
SELECT
    order_id,
    CASE
        WHEN order_status IS DISTINCT FROM 'NEW' THEN 'NOT_NEW'
        WHEN due_on IS NULL THEN 'NO_DUE'
        WHEN due_on < DATE '2026-11-14' THEN 'LATE'
        ELSE 'ON_TIME'
    END AS due_label
FROM lab_case_orders_151
ORDER BY order_id;
~~~

`IS DISTINCT FROM` is PostgreSQL (and some other DBMSs') syntax for a deterministic comparison even when `NULL` is involved. On the sample table: order 101 is **ON_TIME**, 105 is **LATE**, 108 is **NO_DUE**; the rest are **NOT_NEW**, including order 106 with `order_status IS NULL`. If you want SQL that ports easily to systems without `IS DISTINCT FROM`, you can write `WHEN order_status <> 'NEW' OR order_status IS NULL THEN 'NOT_NEW'`.

## 17. Key takeaways

| Situation | Appropriate pattern |
| --- | --- |
| One column compared to multiple specific values | `CASE status WHEN 'NEW' THEN ... WHEN 'PAID' THEN ... END` |
| Multiple comparisons, ranges, multiple columns | `CASE WHEN amount >= 500 THEN ... WHEN ... END` |
| Checking for missing values | `WHEN col IS NULL THEN ...` |
| Multiple conditions are simultaneously TRUE | The **first TRUE** branch is selected |
| No branch matches and no ELSE is present | The result is **NULL** |
| Generating display labels | `CASE ... END AS label` in `SELECT` |
| Sorting by custom priority | `ORDER BY CASE ... END, id` |
| Conditional counting | `SUM(CASE WHEN ... THEN 1 ELSE 0 END)` |
| Computing values to write in UPDATE | `SET col = CASE ... END`, combined with `WHERE` |

The most important point is choosing the right **CASE form**: use the **simple form** when branches only match a single expression against multiple values; use the **searched form** when you need thresholds, combined logic, or `NULL` checks. Then read the `WHEN` branches **in exact order**, verify the result types of `THEN/ELSE`, and decide what value is needed when no branch matches. Clarifying these three points ensures your `CASE` expression performs the exact branching required by your business rules.
