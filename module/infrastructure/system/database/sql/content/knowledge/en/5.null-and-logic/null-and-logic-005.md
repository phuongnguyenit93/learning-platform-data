# How NULL Affects WHERE, JOIN, and CHECK

One of the key differences between SQL and ordinary comparisons in programming is how SQL handles **`NULL`**. For instance, if an orders table has an order with an unknown payment status, a query asking for "orders that are not `PAID`" might **not return that order**, even though its status is not the string `'PAID'`. When joining tables, keys containing `NULL` also fail to match each other with `=`. And a constraint `CHECK (amount > 0)` can still accept `amount = NULL`.

All three phenomena stem from the same principle: **SQL uses three-valued logic** with `TRUE`, `FALSE`, and **`UNKNOWN`**. To write accurate queries and constraints, you must understand the role of `UNKNOWN` in each context.

This lesson focuses on **how `NULL` affects `WHERE`, `JOIN ... ON`, and `CHECK`**, with self-contained SQL examples. Most syntax is standard SQL; certain specialized comparison capabilities may vary by DBMS.

## 1. What Is NULL and Why Is It Not Compared Like Ordinary Values?

In SQL, `NULL` marks a value that is **unknown, missing, or not applicable**. Its exact meaning depends on the data model:

- `orders.status = NULL`: the order status is unknown or not yet recorded.
- `orders.amount = NULL`: the order amount is unknown.
- `employees.termination_date = NULL`: the termination date has not occurred or is not applicable, depending on business definitions.

`NULL` is **distinct from** the number `0`, the empty string `''`, whitespace `' '`, the value `FALSE`, and the text string `'NULL'`. Do not mechanically replace `NULL` with `0`: "unknown amount" is different from "confirmed amount equal to 0".

Because `NULL` is not a known value, ordinary comparisons with it **do not return `TRUE` or `FALSE`**, returning `UNKNOWN` instead:

| Expression | Logical Result | Explanation |
|---|---|---|
| `5 = 5` | `TRUE` | Two known values are equal |
| `5 = 7` | `FALSE` | Two known values differ |
| `5 = NULL` | `UNKNOWN` | Right-hand value is unknown |
| `NULL = NULL` | `UNKNOWN` | Unknown whether two unknown values are equal |
| `NULL <> NULL` | `UNKNOWN` | Cannot conclude they differ either |
| `NULL > 0` | `UNKNOWN` | Cannot compare an unknown number against 0 |
| `NULL IS NULL` | `TRUE` | SQL's dedicated predicate for the `NULL` marker |
| `5 IS NULL` | `FALSE` | Value 5 is not `NULL` |

Operators `=`, `<>`, `<`, `>`, `<=`, and `>=` can all produce `UNKNOWN` if an operand being compared is `NULL`. To check whether a column is missing a value, use **`IS NULL`** or **`IS NOT NULL`**:

```sql
-- Correct: find rows without a status
WHERE status IS NULL

-- Correct: find rows that have a status
WHERE status IS NOT NULL

-- Wrong intent: fails to find NULL rows
WHERE status = NULL
```

**Do not confuse `UNKNOWN` with `FALSE`.** They are different outcomes, even though in some contexts both cause a row not to be kept.

## 2. Three-Valued Logic: TRUE, FALSE, UNKNOWN

Let `T = TRUE`, `F = FALSE`, and `U = UNKNOWN`. The operators `AND`, `OR`, and `NOT` follow three-valued logic:

| A | B | A `AND` B | A `OR` B |
|---|---|---|---|
| T | T | T | T |
| T | F | F | T |
| T | U | U | T |
| F | T | F | T |
| F | F | F | F |
| F | U | F | U |
| U | T | U | T |
| U | F | F | U |
| U | U | U | U |

For `NOT`:

| A | `NOT` A |
|---|---|
| T | F |
| F | T |
| U | U |

Two easy rules to remember:

1. `FALSE AND UNKNOWN = FALSE`: when one condition is definitely false, the entire `AND` expression is definitely false.
2. `TRUE OR UNKNOWN = TRUE`: when one condition is definitely true, the entire `OR` expression is definitely true.

However, `NOT UNKNOWN` remains `UNKNOWN`; negating an unknown condition **does not turn it into something known to be true**.

Example with `status = NULL`:

```sql
-- The inner comparison evaluates to UNKNOWN; NOT remains UNKNOWN
NOT (status = 'PAID')
```

When `status` is `NULL`, the expression above is **not `TRUE`**, so in `WHERE` that row will not be selected.

## 3. Running Sample Dataset

We will use two small tables to observe the results clearly. During practice, create and run the statements below in a **test database**:

```sql
CREATE TABLE customers (
    customer_id INTEGER PRIMARY KEY,
    full_name VARCHAR(50) NOT NULL
);

CREATE TABLE orders (
    order_id INTEGER PRIMARY KEY,
    customer_id INTEGER REFERENCES customers(customer_id),
    status VARCHAR(20),
    amount DECIMAL(10, 2) CHECK (amount >= 0)
);

INSERT INTO customers (customer_id, full_name)
VALUES
    (1, 'An'),
    (2, 'Binh'),
    (3, 'Chi'),
    (4, 'Dung');

INSERT INTO orders (order_id, customer_id, status, amount)
VALUES
    (101, 1,    'PAID',    120.00),
    (102, 1,    NULL,       80.00),
    (103, 2,    'PAID',     NULL),
    (104, NULL, 'PAID',     50.00),
    (105, 3,    'PENDING',   0.00);
```

Inspecting the sample data:

**`customers` table**

| customer_id | full_name |
|---:|---|
| 1 | An |
| 2 | Binh |
| 3 | Chi |
| 4 | Dung |

**`orders` table**

| order_id | customer_id | status | amount |
|---:|---:|---|---:|
| 101 | 1 | PAID | 120.00 |
| 102 | 1 | `NULL` | 80.00 |
| 103 | 2 | PAID | `NULL` |
| 104 | `NULL` | PAID | 50.00 |
| 105 | 3 | PENDING | 0.00 |

Cells displaying `NULL` in the table above are **SQL NULL values**, not the string `'NULL'`. We intentionally include:

- Order 102 has an unknown status.
- Order 103 has an unknown amount.
- Order 104 is not linked to any customer (`customer_id = NULL`).
- Customer Dung has no orders yet.
- Order 105 has an amount **equal to 0**, completely distinct from `NULL`.

The examples below assume the tables remain in this state unless noted otherwise.

## 4. WHERE Only Keeps Rows Whose Condition Is TRUE

Core rule:

> In the **`WHERE`** clause, only rows whose conditional expression evaluates to **`TRUE`** are retained. Rows evaluating to `FALSE` **or** `UNKNOWN` are excluded.

Consider:

```sql
SELECT order_id, status
FROM orders
WHERE status = 'PAID'
ORDER BY order_id;
```

Result: **101, 103, 104**. Order 105 is excluded because `'PENDING' = 'PAID'` is `FALSE`; order 102 is excluded because `NULL = 'PAID'` is `UNKNOWN`.

### 4.1. Why Do `<>` and `NOT` Not Automatically Find NULL?

```sql
SELECT order_id, status
FROM orders
WHERE status <> 'PAID'
ORDER BY order_id;
```

The result contains only **105**; order 102 **does not appear**. The condition "status differs from PAID" does not automatically include an unknown status.

Similarly:

```sql
SELECT order_id
FROM orders
WHERE NOT (status = 'PAID');
```

The result also contains only **105**. For order 102, `NOT (UNKNOWN) = UNKNOWN`.

If the business requires **all orders not having status PAID, including unknown status**, specify it explicitly:

```sql
SELECT order_id, status
FROM orders
WHERE status <> 'PAID'
   OR status IS NULL
ORDER BY order_id;
```

Result: **102 and 105**.

This reflects two different questions:

- **"Status is known to not be PAID"**: `status <> 'PAID'`.
- **"Not recorded as PAID"**: `status <> 'PAID' OR status IS NULL`.

Choose the expression based on business meaning rather than implicitly assuming `NULL` is a specific status.

### 4.2. NULL in Range Conditions

```sql
SELECT order_id, amount
FROM orders
WHERE amount >= 0
ORDER BY order_id;
```

Returns **101, 102, 104, 105**. Order 103 has `amount = NULL`, so `NULL >= 0` is `UNKNOWN` and it is excluded. Meanwhile, order 105 has `amount = 0` and **is retained** because `0 >= 0` is `TRUE`.

To find orders without an amount:

```sql
SELECT order_id
FROM orders
WHERE amount IS NULL;
-- 103
```

One way to write a condition allowing rows without an amount is:

```sql
WHERE amount >= 0 OR amount IS NULL
```

However, do not add `OR amount IS NULL` to every query: if the actual requirement is "only orders **with a defined amount** of 0 or more", the original `amount >= 0` condition is the accurate one.

### 4.3. AND and OR Can Behave Differently from Intuition

Get orders with status PAID **and** amount greater than 100:

```sql
SELECT order_id
FROM orders
WHERE status = 'PAID'
  AND amount > 100
ORDER BY order_id;
```

Only **101**:

- Order 101: `TRUE AND TRUE = TRUE`.
- Order 103: `TRUE AND UNKNOWN = UNKNOWN` because `amount` is missing.
- Order 104: `TRUE AND FALSE = FALSE` because `50 > 100` is false.

Conversely, with `status = 'PAID' OR amount > 100`, order 103 is kept because `TRUE OR UNKNOWN = TRUE`. Multi-part conditions must be evaluated as a complete three-valued expression.

### 4.4. CASE, COALESCE, and Fallback Values

`CASE WHEN` also evaluates conditions using SQL logic: a `WHEN` branch is selected if its condition is `TRUE`; if it is `FALSE` or `UNKNOWN`, evaluation proceeds to the next branch or `ELSE`.

```sql
SELECT
    order_id,
    CASE
        WHEN status = 'PAID' THEN 'Paid'
        WHEN status IS NULL THEN 'Unknown'
        ELSE 'Unpaid'
    END AS mo_ta
FROM orders
ORDER BY order_id;
```

`COALESCE(expression, fallback)` returns the first non-`NULL` expression:

```sql
SELECT order_id, COALESCE(amount, 0) AS amount_for_display
FROM orders;
```

This is useful when the UI wants to display 0 for a missing amount, though it **does not prove** order 103 actually has an amount of 0. Keep a clear separation between *raw stored data* and *substitute values for display or calculation*.

## 5. How Does NULL Affect JOIN?

`JOIN` pairs rows according to the `ON` condition. With `INNER JOIN`, only pairs of rows where `ON` evaluates to **`TRUE`** are matched. If key comparison returns `FALSE` or `UNKNOWN`, the pair does not match.

### 5.1. INNER JOIN Does Not Match NULL Keys with =

```sql
SELECT c.customer_id, c.full_name, o.order_id
FROM customers AS c
JOIN orders AS o
    ON o.customer_id = c.customer_id
ORDER BY c.customer_id, o.order_id;
```

Result:

| customer_id | full_name | order_id |
|---:|---|---:|
| 1 | An | 101 |
| 1 | An | 102 |
| 2 | Binh | 103 |
| 3 | Chi | 105 |

Order **104** does not appear because `o.customer_id = NULL`; comparisons with any customer ID evaluate to `UNKNOWN`. Customer **Dung** does not appear because no order matches.

Even when **both sides of the join condition are `NULL`**, `left_key = right_key` still returns `UNKNOWN`. Thus, never assume two missing values will "match each other automatically".

### 5.2. LEFT JOIN Keeps Left Rows and Pads NULL on the Right

```sql
SELECT c.customer_id, c.full_name, o.order_id
FROM customers AS c
LEFT JOIN orders AS o
    ON o.customer_id = c.customer_id
ORDER BY c.customer_id, o.order_id;
```

Result:

| customer_id | full_name | order_id |
|---:|---|---:|
| 1 | An | 101 |
| 1 | An | 102 |
| 2 | Binh | 103 |
| 3 | Chi | 105 |
| 4 | Dung | `NULL` |

`LEFT JOIN` preserves every customer on the left. When a customer has no matching order, SQL generates an **extended row whose right-table columns are `NULL`** to represent the absence of a match. This is called **null extension** (*outer join null-padding*).

Do not confuse the two sources of `NULL`:

- `orders.status` on order 102 is `NULL` **already stored in the data**: an actual order exists.
- `orders.order_id` shown for customer Dung is `NULL` **generated by LEFT JOIN**: no matching order exists.

Distinguishing these is crucial when checking "whether an order exists".

### 5.3. Placing a Filter in ON vs. WHERE Can Change Results

Suppose you need to **display all customers, along with paid orders if any**:

```sql
SELECT c.full_name, o.order_id, o.status
FROM customers AS c
LEFT JOIN orders AS o
    ON o.customer_id = c.customer_id
   AND o.status = 'PAID'
ORDER BY c.customer_id, o.order_id;
```

Result:

| full_name | order_id | status |
|---|---:|---|
| An | 101 | PAID |
| Binh | 103 | PAID |
| Chi | `NULL` | `NULL` |
| Dung | `NULL` | `NULL` |

The status condition is inside **`ON`**, so it decides **which orders qualify to match**; every left-side customer is still preserved. Order 102 (`NULL` status) and order 105 (`PENDING`) fail the match condition; Chi and Dung still appear with `NULL` order columns.

Compare with moving the filter to **`WHERE`**:

```sql
SELECT c.full_name, o.order_id, o.status
FROM customers AS c
LEFT JOIN orders AS o
    ON o.customer_id = c.customer_id
WHERE o.status = 'PAID'
ORDER BY c.customer_id, o.order_id;
```

The result shrinks to:

| full_name | order_id | status |
|---|---:|---|
| An | 101 | PAID |
| Binh | 103 | PAID |

`WHERE` runs **logically after the join result is formed**. Rows with `o.status = NULL` (including unmatched rows from the outer join) cause the comparison to evaluate to `UNKNOWN` and are dropped. This statement effectively keeps only rows with paid orders, losing the complete customer list.

**Practical rule:** if you want to keep all left rows of a `LEFT JOIN` while joining only right-side records meeting a criterion, generally place the right-table filter in `ON`. If your goal is to filter the final output, use `WHERE` as intended.

### 5.4. Finding Customers Without Orders Using LEFT JOIN

```sql
SELECT c.customer_id, c.full_name
FROM customers AS c
LEFT JOIN orders AS o
    ON o.customer_id = c.customer_id
WHERE o.order_id IS NULL;
```

The result contains only **Dung**. `orders.order_id` is a **`NOT NULL` primary key**, so it can never be `NULL` in a real order record; when it is `NULL` in a `LEFT JOIN` result, no matching order row exists.

Avoid checking a right-table column that **can inherently be `NULL`** to conclude "no match":

```sql
-- Do not use this to find customers with no orders:
SELECT c.full_name
FROM customers AS c
LEFT JOIN orders AS o ON o.customer_id = c.customer_id
WHERE o.status IS NULL;
```

This query returns **An** (because order 102 has `status = NULL`) **and Dung** (because she has no orders). It does not mean "two customers who have never placed an order".

If the goal is **customers with no paid orders**, use an appropriate condition:

```sql
SELECT c.customer_id, c.full_name
FROM customers AS c
WHERE NOT EXISTS (
    SELECT 1
    FROM orders AS o
    WHERE o.customer_id = c.customer_id
      AND o.status = 'PAID'
)
ORDER BY c.customer_id;
-- Chi, Dung
```

`NOT EXISTS` checks whether **no matching child row exists**, independent of whether an unrelated column happens to contain `NULL`.

### 5.5. RIGHT JOIN, FULL OUTER JOIN, and Null-Safe Comparisons

`RIGHT JOIN` preserves all right-side rows; `FULL OUTER JOIN` preserves unmatched rows from both sides (when supported by the DBMS). Columns on the side lacking a partner are filled with `NULL`. On the sample data, `FULL OUTER JOIN` can show both **customer Dung with no order** and **order 104 with no customer**, each having `NULL` for the opposite side's columns.

In certain cases where you truly want to compare **two `NULL` values as equal**, you can use a **null-safe** comparison if supported by the DBMS:

```sql
-- PostgreSQL and some DBMSs support this syntax:
SELECT *
FROM table_a AS a
JOIN table_b AS b
  ON a.optional_code IS NOT DISTINCT FROM b.optional_code;
```

`IS NOT DISTINCT FROM` returns `TRUE` when both are `NULL`, `FALSE` when only one side is `NULL`, and performs normal comparison when both have values. Syntax and equivalent features vary across DBMSs (for example, MySQL has the `<=>` operator).

However, **do not join unknown identifier keys together just because both are `NULL`**: two orders with unknown customers do not belong to the same customer for that reason. Only use null-safe comparison when the business rule genuinely treats "both missing" as a valid match.

## 6. NULL in CHECK: UNKNOWN Is Accepted

`CHECK (condition)` is a data constraint. It validates each row when data is inserted or updated according to DBMS rules. The critical difference from `WHERE` is:

| Condition Result | `WHERE` | `JOIN ... ON` in INNER JOIN | `CHECK` |
|---|---|---|---|
| `TRUE` | Keeps row | Matches pair | **Accepted** |
| `FALSE` | Excludes row | Does not match | **Rejected** |
| `UNKNOWN` | Excludes row | Does not match | **Accepted** |

For standard SQL `CHECK` constraints, **only a `FALSE` result violates the constraint**. If the condition is `UNKNOWN` due to `NULL`, the row is still allowed to exist. This behavior allows `CHECK` to be used on **optional** columns without forcing them to be populated.

### 6.1. CHECK (amount >= 0) Does Not Mean amount NOT NULL

The sample schema declared:

```sql
amount DECIMAL(10, 2) CHECK (amount >= 0)
```

Test values:

| `amount` | `amount >= 0` | CHECK Result |
|---:|---|---|
| 100.00 | `TRUE` | Accepted |
| 0.00 | `TRUE` | Accepted |
| -10.00 | `FALSE` | **Rejected** |
| `NULL` | `UNKNOWN` | **Accepted** |

Therefore, order 103 with `amount = NULL` remains valid despite `CHECK (amount >= 0)`. That constraint means: **if an amount is present, it must not be negative**.

If the business requires every order to have an amount, combine it with **`NOT NULL`**:

```sql
CREATE TABLE required_amounts (
    id INTEGER PRIMARY KEY,
    amount DECIMAL(10, 2) NOT NULL
        CHECK (amount >= 0)
);

-- Valid
INSERT INTO required_amounts (id, amount) VALUES (1, 0.00);

-- Invalid: NOT NULL
-- INSERT INTO required_amounts (id, amount) VALUES (2, NULL);

-- Invalid: CHECK
-- INSERT INTO required_amounts (id, amount) VALUES (3, -5.00);
```

`NOT NULL` and `CHECK` complement each other: **`NOT NULL` enforces presence of a value**, while **`CHECK` enforces a condition on that value**.

### 6.2. Multi-Column CHECK Can Let Missing Data Slip Through

Consider an event schedule with start and end dates:

```sql
CREATE TABLE events (
    event_id INTEGER PRIMARY KEY,
    starts_on DATE,
    ends_on DATE,
    CHECK (ends_on >= starts_on)
);
```

Cases:

| starts_on | ends_on | CHECK Condition | Result |
|---|---|---|---|
| 2025-05-01 | 2025-05-02 | `TRUE` | Accepted |
| 2025-05-03 | 2025-05-02 | `FALSE` | Rejected |
| `NULL` | 2025-05-02 | `UNKNOWN` | Accepted |
| 2025-05-01 | `NULL` | `UNKNOWN` | Accepted |

If the business rule is that **an event always has both dates**, define:

```sql
CREATE TABLE scheduled_events (
    event_id INTEGER PRIMARY KEY,
    starts_on DATE NOT NULL,
    ends_on DATE NOT NULL,
    CHECK (ends_on >= starts_on)
);
```

If the end date **is allowed to remain undetermined**, omit `NOT NULL` on `ends_on`; the original constraint may be the right choice. What matters is specifying clearly which columns are required.

### 6.3. OR and UNKNOWN Can Let CHECK Pass Even When One Side Fails

Consider an independent example:

```sql
CREATE TABLE payments (
    payment_id INTEGER PRIMARY KEY,
    status VARCHAR(20),
    amount DECIMAL(10, 2),
    CHECK (status = 'PAID' OR amount > 0)
);
```

If you insert `status = NULL` and `amount = 0`:

- `status = 'PAID'` is `UNKNOWN`.
- `amount > 0` is `FALSE`.
- `UNKNOWN OR FALSE = UNKNOWN`.
- `CHECK` **accepts** that row.

If the true requirement is "status must be known; if not PAID, amount must be greater than 0", make the mandatory part explicit:

```sql
CREATE TABLE stricter_payments (
    payment_id INTEGER PRIMARY KEY,
    status VARCHAR(20) NOT NULL,
    amount DECIMAL(10, 2),
    CHECK (status = 'PAID' OR amount > 0)
);
```

In this example, `NOT NULL` blocks an unknown status. However, if `status = 'PENDING'` and `amount = NULL`, then `FALSE OR UNKNOWN = UNKNOWN` is still accepted; when **`amount` is also mandatory**, add `amount NOT NULL` or write the requirement logic explicitly. Constraint design must always flow from business semantics.

### 6.4. CHECK Can Control NULL If Written Explicitly

You can express "required and non-negative value" inside a single `CHECK`:

```sql
CHECK (amount IS NOT NULL AND amount >= 0)
```

With `amount = NULL`, the first side is `FALSE` and the second is `UNKNOWN`, so `FALSE AND UNKNOWN = FALSE` and `CHECK` rejects it. Nevertheless, when you simply need a column to be required, declaring **`NOT NULL` directly** is usually clearer and easier to read.

## 7. Two Related Traps: NOT IN and COUNT

### 7.1. NOT IN Can Return Unexpectedly Few Rows When the Subquery Contains NULL

Suppose you need to find customers **who have never placed an order**. A plausible-looking query:

```sql
SELECT customer_id, full_name
FROM customers
WHERE customer_id NOT IN (
    SELECT customer_id FROM orders
);
```

In the sample data, the subquery returns `1, 1, 2, NULL, 3`. For customer **Dung** (`customer_id = 4`), the expression is logically equivalent to:

```sql
4 <> 1 AND 4 <> 1 AND 4 <> 2 AND 4 <> NULL AND 4 <> 3
```

All comparisons against known values are `TRUE`, yet `4 <> NULL` is `UNKNOWN`. The overall result is `UNKNOWN`, so `WHERE` excludes Dung. Customers 1, 2, and 3 are also excluded because they have orders. Hence the query **returns zero rows**, even though Dung genuinely has no orders.

A more reliable formulation:

```sql
SELECT c.customer_id, c.full_name
FROM customers AS c
WHERE NOT EXISTS (
    SELECT 1
    FROM orders AS o
    WHERE o.customer_id = c.customer_id
);
-- 4, Dung
```

`NOT EXISTS` checks whether any row satisfies the condition; rows with `o.customer_id = NULL` do not affect the outcome for customer 4. In this simple example, you could also add `WHERE customer_id IS NOT NULL` to the `NOT IN` subquery, though `NOT EXISTS` usually conveys "no related row exists" more clearly.

### 7.2. COUNT(*) vs. COUNT(column)

```sql
SELECT
    COUNT(*) AS all_orders,
    COUNT(amount) AS known_amounts,
    SUM(amount) AS sum_known_amounts
FROM orders;
```

Result on the sample data:

| all_orders | known_amounts | sum_known_amounts |
|---:|---:|---:|
| 5 | 4 | 250.00 |

`COUNT(*)` counts every row, including rows with `NULL` columns; `COUNT(amount)` counts only rows where `amount` is **not `NULL`**. `SUM(amount)` ignores `NULL` and sums the four known values: `120 + 80 + 50 + 0 = 250`. Here the sum **does not mean order 103's missing amount equals 0**; it is the sum of known values.

If every row has `amount = NULL`, `SUM(amount)` returns `NULL`, whereas `COUNT(amount)` returns 0. These outcomes matter when building reports or filtering on aggregated data.

## 8. Right Query Patterns by Intent

| Goal | SQL Pattern | Note |
|---|---|---|
| Value is definitely NULL | `col IS NULL` | Do not use `col = NULL` |
| Value was provided | `col IS NOT NULL` | Does not guarantee the value is business-valid |
| Known status, not PAID | `status <> 'PAID'` | Excludes `NULL` |
| Status other than PAID or unknown | `status <> 'PAID' OR status IS NULL` | Includes `NULL` as requested |
| Orders with known, non-negative amount | `amount >= 0` in `WHERE` | `NULL` rows are excluded |
| Pair customers with paid orders, keeping all customers | `o.status = 'PAID'` inside `LEFT JOIN` `ON` | Customers without matching orders still appear |
| Find customers without orders | `NOT EXISTS` or `LEFT JOIN` + check right PK `IS NULL` | Avoid checking a nullable right column |
| Constrain value if present to be non-negative | `CHECK (amount >= 0)` | Still allows `NULL` |
| Require amount and enforce non-negative | `amount NOT NULL CHECK (amount >= 0)` | Enforces both presence and value domain |
| Compare two values treating NULL–NULL as equal | `IS NOT DISTINCT FROM` when supported by DBMS | Use only when backed by business meaning |

## 9. Common Conceptual Mistakes

**"NULL = NULL is definitely TRUE."** False under SQL's regular equality comparison: the result is `UNKNOWN`. Use `IS NULL` to detect missing data, or a null-safe comparison when genuinely required.

**"WHERE NOT (condition) selects every row that fails the condition."** Not always true. Rows where the condition is `UNKNOWN` normally remain `UNKNOWN` after `NOT` and are not selected by `WHERE`.

**"LEFT JOIN guarantees every left row remains in the final query result."** `LEFT JOIN` preserves left rows **at the join step**, but a subsequent `WHERE` clause can still filter them out, especially when checking a right-table column.

**"A NULL right-side column means there is no right-side record."** Only certain when checking a **column that cannot be NULL in a real record** (typically the primary key). A column like `status` can be `NULL` even when an order exists.

**"CHECK (x > 0) already forbids x from being NULL."** False; the expression evaluates to `UNKNOWN` and `CHECK` accepts it. Use `NOT NULL` if the value is required.

**"COALESCE(x, 0) clarifies that x truly equals 0."** No. It returns a fallback value when x is missing. Do not use it to hide undetermined data if that affects business meaning.

**"Empty result from NOT IN means every row has a match."** Not necessarily; a single `NULL` in the subquery can turn the comparison for remaining rows into `UNKNOWN`.

## 10. Self-Check Exercises

### Exercise 1 — Reading WHERE Logic

Using the five sample orders, predict which order IDs each query returns **before running it**:

```sql
-- A
SELECT order_id FROM orders WHERE status <> 'PAID' ORDER BY order_id;

-- B
SELECT order_id FROM orders
WHERE status <> 'PAID' OR status IS NULL ORDER BY order_id;

-- C
SELECT order_id FROM orders
WHERE amount > 0 AND status = 'PAID' ORDER BY order_id;
```

Answer: **A → 105; B → 102, 105; C → 101, 104**. Order 103 does not appear in C because `NULL` amount makes `amount > 0` evaluate to `UNKNOWN`.

### Exercise 2 — Comparing ON and WHERE

Run the two `LEFT JOIN` queries from Section 5.3 and explain why **Chi** and **Dung** appear only when `o.status = 'PAID'` is placed in `ON`. Try moving the condition to `WHERE` and compare the row counts.

Hint: check what `WHERE` evaluates `NULL = 'PAID'` to.

### Exercise 3 — Writing CHECK According to Requirements

Design a `scores` table with `score` between 0 and 100:

1. Version A allows **ungraded entries** (`NULL`).
2. Version B requires **every row to have a score**.

Suggested answer:

```sql
-- A: optional score
CREATE TABLE scores_optional (
    id INTEGER PRIMARY KEY,
    score INTEGER CHECK (score BETWEEN 0 AND 100)
);

-- B: required score
CREATE TABLE scores_required (
    id INTEGER PRIMARY KEY,
    score INTEGER NOT NULL CHECK (score BETWEEN 0 AND 100)
);
```

Try inserting `NULL`, `0`, `100`, `101`, and `-1` to observe the differences.

### Exercise 4 — Finding Customers Without Orders

Based on the sample tables, write two ways to find customers without orders:

1. `LEFT JOIN` then filter `o.order_id IS NULL`.
2. `NOT EXISTS` with a correlated subquery `o.customer_id = c.customer_id`.

Both should return **Dung**. Then try `NOT IN` with subquery `SELECT customer_id FROM orders` and explain why the result differs due to order 104 having `customer_id = NULL`.

### Exercise 5 — Real-World Business Rule

An invoices table allows `paid_at` to be `NULL` when unpaid. A user asks for "invoices paid this month". Should `paid_at IS NULL` be included in the filter? Describe the difference between **invoices without a payment date** and **invoices with a payment date outside the target month** before writing SQL.

## Conclusion

`NULL` causes SQL to use **three logical values: `TRUE`, `FALSE`, `UNKNOWN`**. A comparison involving `NULL` typically produces `UNKNOWN`, yet different SQL constructs handle that result differently:

- **`WHERE`:** keeps only rows whose condition is `TRUE`; both `FALSE` and `UNKNOWN` are excluded.
- **`JOIN ... ON`:** pairs rows only when the condition is `TRUE`; `LEFT/RIGHT/FULL OUTER JOIN` may supply `NULL` for the unmatched side. Placing a condition in `ON` vs. `WHERE` affects the output.
- **`CHECK`:** rejects only when the condition is `FALSE`; accepts both `TRUE` **and `UNKNOWN`**. Mandatory columns usually also require `NOT NULL`.

When encountering missing data, ask yourself: **"What business meaning does NULL carry in this column, and will the current condition evaluate to TRUE, FALSE, or UNKNOWN?"** Answering those two questions helps avoid subtle bugs when filtering data, joining tables, and designing database constraints.
