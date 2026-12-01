# Subqueries in SELECT, WHERE, and HAVING

When writing SQL, a query often needs **the result of another query** to compute a column, filter rows, or decide whether to keep an aggregated group. For instance, you may want to display each customer's order count alongside their row, find orders larger than the average, or keep only customers whose order count exceeds a statistical threshold. **Subqueries** let you nest a `SELECT` inside another SQL statement to solve these tasks.

Three common positions for a subquery are:

- **In `SELECT`:** computes **a single value** to display alongside each output row, such as a customer's order count.
- **In `WHERE`:** uses the subquery result to decide **which rows** to keep, such as customers with paid orders or orders exceeding the average.
- **In `HAVING`:** uses the subquery result to decide **which groups** to keep after aggregation, such as customer groups whose average order value beats the system-wide average.

This lesson belongs to **Database SQL → Subqueries** and uses **PostgreSQL** consistently for hands-on practice. Most core syntax such as nested `SELECT`, `IN`, `EXISTS`, `NOT EXISTS`, `GROUP BY`, and `HAVING` is standard across SQL engines.

## 1. What Is a Subquery?

A subquery is a `SELECT` statement nested inside an expression or a larger SQL query. For example:

~~~sql
SELECT order_id, amount
FROM lab_sq195_orders
WHERE amount > (
    SELECT AVG(amount)
    FROM lab_sq195_orders
);
~~~

In this query:

1. The subquery `SELECT AVG(amount) ...` returns **one average value**.
2. The outer query reads the orders.
3. The predicate `WHERE amount > (...)` compares each order's amount against that average.

Parentheses `(...)` mark the subquery's boundaries when used as an expression. A subquery is not a pre-stored table, nor does it modify data on its own; it is a logical part of the SQL statement being executed.

### Three Result Shapes to Distinguish

| Subquery result shape | Example | Commonly used with |
| --- | --- | --- |
| **Single value** (*scalar*) | A single `AVG(amount)` value | Expression column in `SELECT`; `=`, `>`, `<` comparisons in `WHERE`/`HAVING` |
| **Single column, multiple rows** | List of `customer_id`s from PAID orders | `IN`, `NOT IN`, `ANY`, `ALL` |
| **Row-existence check** | "Is there at least one order matching this customer?" | `EXISTS`, `NOT EXISTS` |

A subquery can also return **multiple columns** when placed in `FROM` as a derived table, or when using row-value comparisons. However, **a subquery in a single-expression position inside `SELECT` must satisfy the single-value requirement**—it cannot arbitrarily return multiple rows or multiple columns.

### Independent vs. Correlated Subqueries

An **uncorrelated** subquery does not reference any column from the outer query:

~~~sql
SELECT AVG(amount)
FROM lab_sq195_orders;
~~~

A **correlated** subquery references a column or alias from the outer query:

~~~sql
SELECT COUNT(*)
FROM lab_sq195_orders AS o
WHERE o.customer_id = c.customer_id;
~~~

The second expression assumes `c` is declared in the outer query. **Semantically**, it counts orders for each outer customer row under evaluation. The SQL optimizer may transform how it executes; never assume the DBMS literally executes the subquery physically once per row.

## 2. Preparing Sample Data

Examples in this lesson use two tables: **customers** and **orders**. Run the script below **once** in a practice PostgreSQL database where neither table exists yet:

~~~sql
CREATE TABLE lab_sq195_customers (
    customer_id INTEGER PRIMARY KEY,
    customer_name VARCHAR(80) NOT NULL,
    region VARCHAR(20) NOT NULL
);

CREATE TABLE lab_sq195_orders (
    order_id INTEGER PRIMARY KEY,
    customer_id INTEGER NOT NULL
        REFERENCES lab_sq195_customers(customer_id),
    order_status VARCHAR(12) NOT NULL
        CHECK (order_status IN ('NEW', 'PAID', 'CANCELLED')),
    amount NUMERIC(12, 2) CHECK (amount >= 0),
    ordered_on DATE NOT NULL
);

INSERT INTO lab_sq195_customers
    (customer_id, customer_name, region)
VALUES
    (1, 'An',   'North'),
    (2, 'Binh', 'South'),
    (3, 'Chi',  'Central'),
    (4, 'Dung', 'North'),
    (5, 'Em',   'South');

INSERT INTO lab_sq195_orders
    (order_id, customer_id, order_status, amount, ordered_on)
VALUES
    (101, 1, 'PAID',      120.00, DATE '2026-10-01'),
    (102, 1, 'PAID',       80.00, DATE '2026-10-02'),
    (103, 1, 'NEW',        40.00, DATE '2026-10-03'),
    (104, 2, 'PAID',      200.00, DATE '2026-10-04'),
    (105, 2, 'CANCELLED', 300.00, DATE '2026-10-05'),
    (106, 3, 'PAID',       70.00, DATE '2026-10-06'),
    (107, 3, 'PAID',       50.00, DATE '2026-10-07'),
    (108, 4, 'NEW',        90.00, DATE '2026-10-08'),
    (109, 4, 'PAID',        NULL,  DATE '2026-10-09'),
    (110, 2, 'PAID',       40.00, DATE '2026-10-10');
~~~

`lab_sq195_customers` has **5 customers**; customer **Em** has no orders yet. `lab_sq195_orders` has **10 orders** across three statuses; order **109** is marked PAID with `amount IS NULL` to illustrate how aggregates and comparisons handle missing values. This is practice data, not a complete payment domain model.

Inspect both tables:

~~~sql
SELECT customer_id, customer_name, region
FROM lab_sq195_customers
ORDER BY customer_id;

SELECT order_id, customer_id, order_status, amount, ordered_on
FROM lab_sq195_orders
ORDER BY order_id;
~~~

| customer_id | customer_name | region |
| ---: | --- | --- |
| 1 | An | North |
| 2 | Binh | South |
| 3 | Chi | Central |
| 4 | Dung | North |
| 5 | Em | South |

| order_id | customer_id | order_status | amount |
| ---: | ---: | --- | ---: |
| 101 | 1 | PAID | 120.00 |
| 102 | 1 | PAID | 80.00 |
| 103 | 1 | NEW | 40.00 |
| 104 | 2 | PAID | 200.00 |
| 105 | 2 | CANCELLED | 300.00 |
| 106 | 3 | PAID | 70.00 |
| 107 | 3 | PAID | 50.00 |
| 108 | 4 | NEW | 90.00 |
| 109 | 4 | PAID | `NULL` |
| 110 | 2 | PAID | 40.00 |

Useful numbers to keep in mind:

- **10 orders** total: **7 PAID**, **2 NEW**, and **1 CANCELLED**.
- **9 orders have a non-`NULL` `amount`**. Known amounts sum to **990.00**, so the average of priced orders is **110.00**.
- Known **PAID amounts** sum to **560.00** across **6 non-`NULL` PAID amounts**, giving a PAID average of roughly **93.33**.
- Order counts per customer: An **3**, Binh **3**, Chi **2**, Dung **2**, Em **0**.

We include `ORDER BY` in outer queries so results appear in a predictable order for checking. **A query without `ORDER BY` has no guaranteed row order**, even right after `INSERT`.

## 3. Subqueries in SELECT: Producing One Value per Row

`SELECT` usually picks base columns. However, an item in the `SELECT` list can also be a **single-value subquery** (*scalar subquery*).

General structure:

~~~sql
SELECT
    base_column,
    (
        SELECT single_expression
        FROM other_table
        WHERE condition
    ) AS computed_column
FROM base_table;
~~~

Crucial requirement: in this position, the subquery must return **at most one row and one column** per evaluation. Zero rows yields `NULL`; returning multiple rows makes PostgreSQL raise an error.

### 3.1. Correlated Subquery: Counting Orders per Customer

Requirement: "List **every customer**, along with each person's order count."

~~~sql
SELECT
    c.customer_id,
    c.customer_name,
    (
        SELECT COUNT(*)
        FROM lab_sq195_orders AS o
        WHERE o.customer_id = c.customer_id
    ) AS order_count
FROM lab_sq195_customers AS c
ORDER BY c.customer_id;
~~~

Result:

| customer_id | customer_name | order_count |
| ---: | --- | ---: |
| 1 | An | 3 |
| 2 | Binh | 3 |
| 3 | Chi | 2 |
| 4 | Dung | 2 |
| 5 | Em | 0 |

How to read this:

1. The outer query `FROM lab_sq195_customers AS c` produces the customer rows.
2. **Semantically**, for each row, `o.customer_id = c.customer_id` inside the subquery selects that customer's orders.
3. `COUNT(*)` returns a count. Even with zero matching orders, an ungrouped aggregate query still returns **one row with `COUNT(*) = 0`**.
4. `AS order_count` names the output column; no physical column is added to the customers table.

`c.customer_id` is the **correlated reference** to the outer row. Without that filter, every customer would receive **10** rather than their own order count.

### 3.2. SELECT Can Contain Multiple Scalar Subqueries

Suppose you want both order count and **total PAID spend**:

~~~sql
SELECT
    c.customer_id,
    c.customer_name,
    (
        SELECT COUNT(*)
        FROM lab_sq195_orders AS o
        WHERE o.customer_id = c.customer_id
    ) AS order_count,
    (
        SELECT SUM(o.amount)
        FROM lab_sq195_orders AS o
        WHERE o.customer_id = c.customer_id
          AND o.order_status = 'PAID'
    ) AS paid_total
FROM lab_sq195_customers AS c
ORDER BY c.customer_id;
~~~

| customer_id | customer_name | order_count | paid_total |
| ---: | --- | ---: | ---: |
| 1 | An | 3 | 200.00 |
| 2 | Binh | 3 | 240.00 |
| 3 | Chi | 2 | 120.00 |
| 4 | Dung | 2 | `NULL` |
| 5 | Em | 0 | `NULL` |

An easy point of confusion is that **`COUNT(*)` and `SUM(amount)` treat empty sets differently**:

- `COUNT(*)` with zero matching orders returns **0**.
- `SUM(amount)` with zero matching rows returns **`NULL`**.
- `SUM(amount)` over rows whose amounts are **all `NULL`** also returns **`NULL`**. Dung has one PAID order (109) whose amount is unknown, so `paid_total` is `NULL`, not a confirmed total of 0.

If reporting **rules specify** "display 0 when no total can be computed," use `COALESCE`:

~~~sql
SELECT
    c.customer_id,
    COALESCE(
        (
            SELECT SUM(o.amount)
            FROM lab_sq195_orders AS o
            WHERE o.customer_id = c.customer_id
              AND o.order_status = 'PAID'
        ),
        0
    ) AS paid_total_display
FROM lab_sq195_customers AS c
ORDER BY c.customer_id;
~~~

Displaying 0 should be agreed upon with stakeholders, because it **merges two distinct situations**: having no PAID orders vs. having PAID orders whose amounts are all missing.

### 3.3. Uncorrelated Subquery in SELECT

Without referencing `c`, the subquery computes a single shared value:

~~~sql
SELECT
    c.customer_id,
    c.customer_name,
    (SELECT COUNT(*) FROM lab_sq195_orders) AS all_order_count
FROM lab_sq195_customers AS c
ORDER BY c.customer_id;
~~~

Every output row gets `all_order_count = 10`, because the subquery counts **all orders in the system**. This is handy when each row needs a global benchmark for comparison.

Uncorrelated means the subquery result **does not vary across customer rows** within the snapshot observed by the statement. Actual execution strategy is decided by the optimizer.

## 4. Multi-Row Scalar Subquery: Errors and How to Pick One Row

Suppose you write:

~~~sql
-- WRONG: a customer can have multiple orders.
SELECT
    c.customer_id,
    (
        SELECT o.amount
        FROM lab_sq195_orders AS o
        WHERE o.customer_id = c.customer_id
    ) AS one_amount
FROM lab_sq195_customers AS c;
~~~

An has three orders and Binh has three; the correlated subquery returns **multiple rows**. In PostgreSQL, a scalar subquery cannot reduce multiple rows to a single value and raises an error like "more than one row returned by a subquery used as an expression."

There are several fixes, **depending on the business question**:

| Question | Approach |
| --- | --- |
| What is the customer's total spend? | `SELECT SUM(o.amount) ...` |
| What is the customer's largest order amount? | `SELECT MAX(o.amount) ...` |
| What is the amount of the customer's latest order? | `ORDER BY o.ordered_on DESC, o.order_id DESC LIMIT 1` |
| Want to see **every** order and amount per customer | Use a `JOIN` or a query at one row per order; **do not force** a scalar subquery |

Example fetching the amount of the **latest order by date, breaking date ties by larger ID**:

~~~sql
SELECT
    c.customer_id,
    c.customer_name,
    (
        SELECT o.amount
        FROM lab_sq195_orders AS o
        WHERE o.customer_id = c.customer_id
        ORDER BY o.ordered_on DESC, o.order_id DESC
        LIMIT 1
    ) AS newest_order_amount
FROM lab_sq195_customers AS c
ORDER BY c.customer_id;
~~~

| customer_id | newest_order_amount | Why? |
| ---: | ---: | --- |
| 1 | 40.00 | Order 103 is An's latest |
| 2 | 40.00 | Order 110 is Binh's latest |
| 3 | 50.00 | Order 107 is Chi's latest |
| 4 | `NULL` | Dung's latest order 109 has NULL amount |
| 5 | `NULL` | Em has no orders yet |

The two `NULL` cells on rows 4 and 5 have **different causes**. For Dung, the subquery **found a row** whose `amount` is `NULL`; for Em, the subquery **found zero rows**, so the scalar expression evaluates to `NULL`.

`LIMIT 1` guarantees at most one row in PostgreSQL, yet it needs `ORDER BY` matching the business definition of "latest." Without `ORDER BY`, an arbitrary row is picked depending on the execution plan and cannot meaningfully be called the latest order. Other SQL dialects use `FETCH FIRST 1 ROW ONLY` or `TOP 1`.

## 5. Subqueries in WHERE: Comparing Against Aggregated Values

`WHERE` filters **rows** of the outer query. A scalar subquery can provide a **dynamic threshold** instead of a hardcoded constant.

### 5.1. Finding Orders Above the Table-Wide Average

~~~sql
SELECT o.order_id, o.customer_id, o.amount
FROM lab_sq195_orders AS o
WHERE o.amount > (
    SELECT AVG(o2.amount)
    FROM lab_sq195_orders AS o2
)
ORDER BY o.order_id;
~~~

The subquery returns **110.00** across the nine non-`NULL` amounts, so the result is:

| order_id | customer_id | amount |
| ---: | ---: | ---: |
| 101 | 1 | 120.00 |
| 104 | 2 | 200.00 |
| 105 | 2 | 300.00 |

`AVG(amount)` skips order 109's `NULL`. For order 109, `NULL > 110` evaluates to **UNKNOWN**, so `WHERE` excludes it.

Order 105 (`CANCELLED`) remains in the output because the query only checks `amount` and **did not filter by status**. If the intent is "PAID orders above the average of PAID orders," state both filters explicitly:

~~~sql
SELECT o.order_id, o.amount
FROM lab_sq195_orders AS o
WHERE o.order_status = 'PAID'
  AND o.amount > (
      SELECT AVG(o2.amount)
      FROM lab_sq195_orders AS o2
      WHERE o2.order_status = 'PAID'
  )
ORDER BY o.order_id;
~~~

The average of known PAID amounts is `560 / 6 ≈ 93.33`; only **101 (120.00)** and **104 (200.00)** remain. Filters on the outer query and the subquery must align with the target dataset definition.

### 5.2. Correlated Subquery in WHERE: Comparing Against the Customer's Own Average

Requirement: "Find orders larger than the average order amount of **the same customer**."

~~~sql
SELECT
    o.order_id,
    o.customer_id,
    o.amount
FROM lab_sq195_orders AS o
WHERE o.amount > (
    SELECT AVG(o2.amount)
    FROM lab_sq195_orders AS o2
    WHERE o2.customer_id = o.customer_id
)
ORDER BY o.order_id;
~~~

Result:

| order_id | customer_id | amount |
| ---: | ---: | ---: |
| 101 | 1 | 120.00 |
| 104 | 2 | 200.00 |
| 105 | 2 | 300.00 |
| 106 | 3 | 70.00 |

Why:

- An has three orders totaling 240, average **80**; only order 101 (120) is higher.
- Binh has three orders totaling 540, average **180**; orders 104 and 105 are higher.
- Chi has two orders averaging **60**; order 106 (70) is higher.
- Dung has 90 and `NULL`, averaging **90** across known values; no order exceeds 90.

The difference comes from `o2.customer_id = o.customer_id`, which changes the comparison threshold per **customer of the current order** rather than using one global threshold.

## 6. WHERE ... IN (subquery): Checking Membership in a Result Set

When a subquery returns **one column with multiple rows**, you cannot place it after `=` as a scalar subquery. When the goal is checking **set membership**, use `IN`:

~~~sql
SELECT
    c.customer_id,
    c.customer_name
FROM lab_sq195_customers AS c
WHERE c.customer_id IN (
    SELECT o.customer_id
    FROM lab_sq195_orders AS o
    WHERE o.order_status = 'PAID'
)
ORDER BY c.customer_id;
~~~

Result: **An, Binh, Chi, Dung**. Em has no orders and is omitted.

The subquery returns `customer_id` values of PAID orders, where an ID can appear multiple times. `IN` tests **set membership**—it does not duplicate customers when multiple orders match. Thus you do not need `DISTINCT` inside the subquery solely for `IN` correctness.

Compare:

~~~sql
-- Use IN because the subquery can return multiple rows.
WHERE c.customer_id IN (
    SELECT o.customer_id
    FROM lab_sq195_orders AS o
)
~~~

and:

~~~sql
-- WRONG when multiple rows exist: = expects a single value.
WHERE c.customer_id = (
    SELECT o.customer_id
    FROM lab_sq195_orders AS o
)
~~~

The second form fails on the sample data because the subquery returns many rows. Adding `LIMIT 1` would change the question from "is in the set of buying customers?" to "equals one arbitrarily chosen ID?", which is almost never the real intent.

## 7. EXISTS and NOT EXISTS: Testing Existence

`EXISTS (subquery)` returns **TRUE if the subquery produces at least one row** and FALSE if it produces zero rows. The values selected inside do not matter.

### 7.1. Customers with at Least One NEW Order

~~~sql
SELECT
    c.customer_id,
    c.customer_name
FROM lab_sq195_customers AS c
WHERE EXISTS (
    SELECT 1
    FROM lab_sq195_orders AS o
    WHERE o.customer_id = c.customer_id
      AND o.order_status = 'NEW'
)
ORDER BY c.customer_id;
~~~

Result: **An** and **Dung**. An has NEW order 103, and Dung has NEW order 108. Binh has a CANCELLED order but no NEW order; Chi has only PAID orders; Em has no orders.

This is a **correlated subquery**: `c.customer_id` comes from the outer customer row. `SELECT 1` is simply a standard idiom emphasizing that we care only about **row existence**, not column values.

Logically, `EXISTS` does not require the subquery to return just one row: **one or many rows** both evaluate to TRUE.

### 7.2. Customers Who Have Never Placed an Order

~~~sql
SELECT
    c.customer_id,
    c.customer_name
FROM lab_sq195_customers AS c
WHERE NOT EXISTS (
    SELECT 1
    FROM lab_sq195_orders AS o
    WHERE o.customer_id = c.customer_id
)
ORDER BY c.customer_id;
~~~

Result: **Em (ID 5)**. `NOT EXISTS` matches the question "no related record exists."

To find customers **with no PAID order** (even if they have other orders), put the status condition **inside** the subquery:

~~~sql
SELECT c.customer_id, c.customer_name
FROM lab_sq195_customers AS c
WHERE NOT EXISTS (
    SELECT 1
    FROM lab_sq195_orders AS o
    WHERE o.customer_id = c.customer_id
      AND o.order_status = 'PAID'
)
ORDER BY c.customer_id;
~~~

On the sample data, only Em qualifies because An, Binh, Chi, and Dung each have at least one PAID order. Changing the condition to `o.order_status = 'NEW'` yields **Binh, Chi, and Em**.

### 7.3. How IN and EXISTS Differ in Expression

| Need | Common form |
| --- | --- |
| Outer row key belongs to a single-column list | `x IN (SELECT y ...)` |
| At least one related row satisfies multiple predicates | `EXISTS (SELECT 1 ... WHERE y = x ...)` |
| No related row exists | `NOT EXISTS (...)` |
| Comparing against a single scalar metric like average or max | `x > (SELECT AVG(...) ...)` |

With non-`NULL` keys and matching conditions, `IN` and `EXISTS` return the same result set. Never assert that one form is **universally faster** than the other: PostgreSQL and modern optimizers often compile both into equivalent execution plans depending on the query, data, and indexes.

## 8. The NULL Trap When Using NOT IN with a Subquery

`NOT IN` easily misleads when **the subquery result set contains `NULL`**. Consider this PostgreSQL example:

~~~sql
SELECT
    c.customer_id,
    c.customer_name
FROM lab_sq195_customers AS c
WHERE c.customer_id NOT IN (
    SELECT 1
    UNION ALL
    SELECT NULL::integer
)
ORDER BY c.customer_id;
~~~

The subquery returns `{1, NULL}`. The outer query returns **zero rows**, even though customer IDs 2, 3, 4, and 5 all differ from 1. Why?

- For ID 1, "not in set" is FALSE because 1 matches.
- For IDs 2, 3, 4, 5, no concrete value matches, yet comparing against `NULL` yields **UNKNOWN**. Thus `NOT IN` does not evaluate to TRUE.
- `WHERE` retains only TRUE rows, so every row is filtered out.

This is **SQL's three-valued logic**, not a syntax bug.

For "customers with no orders," `NOT EXISTS` is naturally safe under existence semantics:

~~~sql
SELECT c.customer_id, c.customer_name
FROM lab_sq195_customers AS c
WHERE NOT EXISTS (
    SELECT 1
    FROM lab_sq195_orders AS o
    WHERE o.customer_id = c.customer_id
)
ORDER BY c.customer_id;
~~~

In our **sample orders table**, `orders.customer_id` is declared `NOT NULL`, so `customer_id NOT IN (SELECT customer_id FROM lab_sq195_orders)` would also return **Em** as expected. However, if the subquery ever selects a **nullable** column or an expression that can produce `NULL`, `NOT IN` changes behavior silently. `NOT EXISTS` states "no related record exists" more robustly.

When `NOT IN` is genuinely needed, exclude `NULL` from the subquery if data rules permit:

~~~sql
WHERE c.customer_id NOT IN (
    SELECT some_nullable_id
    FROM some_table
    WHERE some_nullable_id IS NOT NULL
)
~~~

This snippet is a **syntax pattern** and will not run without `some_table`. Never strip `NULL`s mechanically if missing values carry business meaning that needs explicit handling.

## 9. Subqueries in HAVING: Filtering Groups by Aggregate Conditions

`WHERE` filters **rows before aggregation**; `HAVING` filters **groups after `GROUP BY`**. A subquery in `HAVING` often provides a **statistical threshold** to compare against `COUNT`, `SUM`, `AVG`, or another group aggregate.

### 9.1. Customers Whose Average Spend Exceeds the System Average

~~~sql
SELECT
    o.customer_id,
    COUNT(*) AS order_count,
    AVG(o.amount) AS customer_avg_amount
FROM lab_sq195_orders AS o
GROUP BY o.customer_id
HAVING AVG(o.amount) > (
    SELECT AVG(o2.amount)
    FROM lab_sq195_orders AS o2
)
ORDER BY o.customer_id;
~~~

The table-wide average is **110.00**, while per-customer averages are:

| customer_id | order_count | customer_avg_amount | Compared to 110.00 |
| ---: | ---: | ---: | --- |
| 1 | 3 | 80.00 | Below |
| 2 | 3 | 180.00 | Qualifies |
| 3 | 2 | 60.00 | Below |
| 4 | 2 | 90.00 | Below |

The `HAVING` query returns only **Binh (ID 2)** with `customer_avg_amount = 180.00`. Em has no orders and therefore forms no group when querying from `orders`.

This is a classic pattern: outer `AVG(o.amount)` computes **each customer group's average**, whereas inner `SELECT AVG(o2.amount)` computes the **overall order average** as the threshold.

### 9.2. Why Can't You Put the Group's AVG in WHERE?

The following query is **invalid**:

~~~sql
-- WRONG: an aggregate of the same query level does not belong in WHERE.
SELECT o.customer_id, AVG(o.amount)
FROM lab_sq195_orders AS o
WHERE AVG(o.amount) > (
    SELECT AVG(o2.amount)
    FROM lab_sq195_orders AS o2
)
GROUP BY o.customer_id;
~~~

`WHERE` processes individual rows **before `GROUP BY`**, so the group's `AVG(o.amount)` does not exist yet at the outer query level. Group aggregate conditions belong in `HAVING`.

Conversely, you *can* use **an aggregate subquery on the right-hand side of `WHERE`**, as in Section 5, because that `AVG(...)` is computed **inside its own inner query level**. What matters is which query level owns the aggregate, not simply where the letters `AVG` appear in the SQL text.

### 9.3. Combining Pre-Group WHERE with a Subquery in HAVING

Requirement: "Consider only **PAID orders**; among customers with such orders, keep those whose total PAID spend exceeds **twice the average amount of a PAID order**."

~~~sql
SELECT
    o.customer_id,
    COUNT(*) AS paid_order_count,
    SUM(o.amount) AS paid_total
FROM lab_sq195_orders AS o
WHERE o.order_status = 'PAID'
GROUP BY o.customer_id
HAVING SUM(o.amount) > (
    SELECT AVG(o2.amount) * 2
    FROM lab_sq195_orders AS o2
    WHERE o2.order_status = 'PAID'
)
ORDER BY o.customer_id;
~~~

The average of known PAID amounts is roughly **93.33**; twice that average is roughly **186.67**. PAID totals per customer:

| customer_id | paid_order_count | paid_total | Greater than 186.67? |
| ---: | ---: | ---: | --- |
| 1 | 2 | 200.00 | Yes |
| 2 | 2 | 240.00 | Yes |
| 3 | 2 | 120.00 | No |
| 4 | 1 | `NULL` | No total to compare |

Result: **An and Binh**.

Notice: `WHERE o.order_status = 'PAID'` determines **which orders are summed in each group**. The subquery also filters PAID so the threshold uses the **same population**. Finally, `HAVING` decides **which customer groups are retained**.

If the rule instead compared against "twice the average of **all orders**," you would drop the PAID filter **inside the subquery** and expect the result to change accordingly. Changing inner vs. outer scopes changes the report's business meaning, not merely syntax.

## 10. Subqueries in HAVING Can Also Be Correlated

A subquery in `HAVING` can reference the **outer query's grouping keys**. Example: "Which customers have an average order value **higher than the average of orders in that customer's own region**?"

~~~sql
SELECT
    c.customer_id,
    c.customer_name,
    c.region,
    AVG(o.amount) AS customer_avg_amount
FROM lab_sq195_customers AS c
JOIN lab_sq195_orders AS o
    ON o.customer_id = c.customer_id
GROUP BY
    c.customer_id,
    c.customer_name,
    c.region
HAVING AVG(o.amount) > (
    SELECT AVG(o2.amount)
    FROM lab_sq195_orders AS o2
    JOIN lab_sq195_customers AS c2
        ON c2.customer_id = o2.customer_id
    WHERE c2.region = c.region
)
ORDER BY c.customer_id;
~~~

How to read it:

1. The outer query groups orders by customer and region; `AVG(o.amount)` is **the customer's order average**.
2. The subquery selects orders from customers in the **same region** as the current group via `c2.region = c.region`.
3. `HAVING` keeps only customer groups whose own average **exceeds** their region's order average.

On the sample data:

- **North** has known amounts from An and Dung: `120, 80, 40, 90`. Regional average is **82.50**. An averages 80 and Dung averages **90**, so only Dung beats the regional average.
- **South** has Binh's orders averaging **180**; Em has no orders and contributes nothing. Binh equals the threshold, not **higher**.
- **Central** has only Chi's orders averaging **60**, so Chi equals the threshold.

Result: **Dung (ID 4)** with `customer_avg_amount = 90.00`.

The correlation reference `c.region` appears in the outer `GROUP BY`, so using it to identify each group's region is completely well-defined. Never reference an outer column in `HAVING` that is **neither grouped nor aggregated**, because a group could contain multiple distinct values.

### 10.1. HAVING with a List-Returning Subquery

`HAVING` is not restricted to scalar subqueries. To filter groups against a list of keys, you can use `IN`:

~~~sql
SELECT
    o.customer_id,
    COUNT(*) AS order_count
FROM lab_sq195_orders AS o
GROUP BY o.customer_id
HAVING o.customer_id IN (
    SELECT c.customer_id
    FROM lab_sq195_customers AS c
    WHERE c.region = 'North'
)
ORDER BY o.customer_id;
~~~

Result: **An (3 orders)** and **Dung (2 orders)**. However, since this condition depends purely on the **grouping key**, filtering in `WHERE` or joining before grouping is usually clearer:

~~~sql
SELECT o.customer_id, COUNT(*) AS order_count
FROM lab_sq195_orders AS o
WHERE o.customer_id IN (
    SELECT c.customer_id
    FROM lab_sq195_customers AS c
    WHERE c.region = 'North'
)
GROUP BY o.customer_id
ORDER BY o.customer_id;
~~~

Both return the same output on the sample data. Distinguish **filtering on row/group keys** from **filtering on group aggregates (`SUM`, `AVG`)**; aggregate conditions must be evaluated after grouping.

## 11. HAVING Without GROUP BY Can Still Use a Subquery

If you omit `GROUP BY` while using aggregate functions, the entire row set acts as **a single group**:

~~~sql
SELECT COUNT(*) AS all_order_count
FROM lab_sq195_orders
HAVING COUNT(*) > (
    SELECT COUNT(*)
    FROM lab_sq195_orders
    WHERE order_status = 'PAID'
);
~~~

Total orders is **10**, total PAID orders is **7**; `10 > 7` is true, so the query returns **one row** with `all_order_count = 10`.

If you change the condition to `COUNT(*) > 20`, that single group fails the condition and the query **returns zero rows**. Do not confuse "zero rows because `HAVING` filtered out the sole group" with "returning one row whose count is 0."

In grouped queries, column references in `HAVING` must obey the engine's grouping and aggregation rules whether or not `HAVING` contains a subquery.

## 12. Nested Subqueries and Alias Scope

A subquery can contain **another subquery**. For instance, select customers whose order count **exceeds the average order count among customers who have placed at least one order**:

~~~sql
SELECT
    c.customer_id,
    c.customer_name
FROM lab_sq195_customers AS c
WHERE (
    SELECT COUNT(*)
    FROM lab_sq195_orders AS o
    WHERE o.customer_id = c.customer_id
) > (
    SELECT AVG(t.order_count)
    FROM (
        SELECT COUNT(*) AS order_count
        FROM lab_sq195_orders
        GROUP BY customer_id
    ) AS t
)
ORDER BY c.customer_id;
~~~

`FROM (SELECT ... GROUP BY customer_id) AS t` is a **derived table** holding four order counts for customers with orders: **3, 3, 2, 2**. Their average is **2.5**, so the outer query selects **An and Binh**, who each have 3 orders.

**Important note on statistical scope:** customer Em has no orders and thus **does not appear** in derived table `t`. Therefore 2.5 is the average across **customers with orders**, not across **all five customers**. If you want the average including zero-order customers, start from `customers` with a `LEFT JOIN` or equivalent counting method, giving `10 / 5 = 2` (which still picks An and Binh here, though with a different threshold).

In this query:

- `c` is the customer alias in the outermost query.
- `o` belongs to the scalar order-counting subquery.
- `t` is the derived-table alias inside the average-computing scalar subquery.

Aliases are valid only within their **query scope**; choose distinct names and write explicit correlation predicates to avoid accidentally binding to a column at the wrong level.

## 13. Comparing Subqueries with JOIN and CTEs

Subqueries are not the only way to solve these tasks. `JOIN` and **CTEs** (`WITH ... AS (...)`) can produce equivalent results and are sometimes easier to maintain.

### 13.1. Counting Orders: Scalar Subquery vs. LEFT JOIN + GROUP BY

Subquery-in-`SELECT` version:

~~~sql
SELECT
    c.customer_id,
    (
        SELECT COUNT(*)
        FROM lab_sq195_orders AS o
        WHERE o.customer_id = c.customer_id
    ) AS order_count
FROM lab_sq195_customers AS c
ORDER BY c.customer_id;
~~~

`LEFT JOIN` + aggregation version:

~~~sql
SELECT
    c.customer_id,
    COUNT(o.order_id) AS order_count
FROM lab_sq195_customers AS c
LEFT JOIN lab_sq195_orders AS o
    ON o.customer_id = c.customer_id
GROUP BY c.customer_id
ORDER BY c.customer_id;
~~~

Both return counts **3, 3, 2, 2, 0** by customer ID. In the `LEFT JOIN` version, you must use `COUNT(o.order_id)` instead of `COUNT(*)`, because Em (with zero orders) still produces an outer row whose right-hand columns are `NULL`.

Joining multiple one-to-many child tables in the same `JOIN` can multiply rows and inflate counts/sums unless you control granularity first. Scalar subqueries sometimes preserve a one-row-per-customer grain more cleanly, while `JOIN` shines when returning multiple columns or computing broad set aggregations.

### 13.2. Moving a HAVING Condition to an Outer WHERE Over a CTE

Query using `HAVING`:

~~~sql
SELECT customer_id, AVG(amount) AS avg_amount
FROM lab_sq195_orders
GROUP BY customer_id
HAVING AVG(amount) > (
    SELECT AVG(amount)
    FROM lab_sq195_orders
);
~~~

Rewritten with a CTE:

~~~sql
WITH customer_averages AS (
    SELECT customer_id, AVG(amount) AS avg_amount
    FROM lab_sq195_orders
    GROUP BY customer_id
)
SELECT customer_id, avg_amount
FROM customer_averages
WHERE avg_amount > (
    SELECT AVG(amount)
    FROM lab_sq195_orders
)
ORDER BY customer_id;
~~~

Both return **Binh** on the sample data. This does not contradict the rule "`WHERE` cannot use same-level aggregate functions":

- Inside CTE `customer_averages`, `AVG` is already computed **at the inner query level**.
- In the outer query, `avg_amount` is an **ordinary result column**, so `WHERE avg_amount > (...)` is valid.

### 13.3. Do Not Replace IN with JOIN Without Checking Row Multiplication

The query:

~~~sql
SELECT c.customer_id
FROM lab_sq195_customers AS c
WHERE c.customer_id IN (
    SELECT o.customer_id
    FROM lab_sq195_orders AS o
);
~~~

returns each ordering customer **once**. Replacing it with:

~~~sql
SELECT c.customer_id
FROM lab_sq195_customers AS c
JOIN lab_sq195_orders AS o
    ON o.customer_id = c.customer_id;
~~~

returns An and Binh **three times** each, and Chi and Dung **twice** each, emitting one row **per order**. `JOIN` is not equivalent to `IN` in row count across a one-to-many relationship. Depending on the question, use `DISTINCT`, aggregation, or `EXISTS`; prefer stating the desired **output granularity** cleanly from the start.

## 14. NULL Behavior Across SELECT, WHERE, and HAVING

`NULL` affects results differently depending on the **shape** of the subquery and the outer operator:

| Scenario | Result in PostgreSQL |
| --- | --- |
| Scalar subquery returns zero rows | `NULL` |
| Scalar subquery returns one row with a `NULL` column | `NULL` |
| Scalar subquery returns multiple rows | Error because a single value is required |
| `COUNT(*)` in an ungrouped aggregate subquery on empty input | One row with **0** |
| `SUM(amount)`/`AVG(amount)` when no non-`NULL` values exist | One row with `NULL` |
| `WHERE amount > (SELECT ... )`, right-hand side is `NULL` | Condition is UNKNOWN; row is dropped |
| `HAVING SUM(amount) > (SELECT ... )`, comparison side is `NULL` | UNKNOWN; group is dropped |
| `EXISTS (SELECT ... )` | TRUE/FALSE based on **row presence**, regardless of selected column values |
| `NOT IN (subquery)` with `NULL` in the list | Can yield UNKNOWN and drop rows you expected to keep |

Example when the subquery calculating `AVG` matches zero rows:

~~~sql
SELECT o.order_id, o.amount
FROM lab_sq195_orders AS o
WHERE o.amount > (
    SELECT AVG(o2.amount)
    FROM lab_sq195_orders AS o2
    WHERE o2.order_status = 'NOT_A_REAL_STATUS'
);
~~~

Because no order has that status, the aggregate subquery returns `AVG = NULL`; comparing against `NULL` yields UNKNOWN, so the outer query **returns zero rows**. This illustrates missing-data handling, not a valid status in the sample schema.

To distinguish **no orders**, **orders with missing amounts**, and **orders with amounts**, do not inspect `SUM` alone. Compute both `COUNT(*)` and `COUNT(amount)`:

~~~sql
SELECT
    c.customer_id,
    (
        SELECT COUNT(*)
        FROM lab_sq195_orders AS o
        WHERE o.customer_id = c.customer_id
          AND o.order_status = 'PAID'
    ) AS paid_order_count,
    (
        SELECT COUNT(o.amount)
        FROM lab_sq195_orders AS o
        WHERE o.customer_id = c.customer_id
          AND o.order_status = 'PAID'
    ) AS paid_orders_with_amount
FROM lab_sq195_customers AS c
ORDER BY c.customer_id;
~~~

| customer_id | paid_order_count | paid_orders_with_amount |
| ---: | ---: | ---: |
| 1 | 2 | 2 |
| 2 | 2 | 2 |
| 3 | 2 | 2 |
| 4 | 1 | 0 |
| 5 | 0 | 0 |

This keeps Dung (who has a PAID order with a missing amount) separate from Em (who has no orders at all).

## 15. Performance and Choosing the Query Form

Conceptually, correlated subqueries are explained as "inspect each outer row, then look up matching inner rows." Yet you should never assume **every correlated subquery is always slower than a JOIN**. Optimizers such as PostgreSQL's can transform `EXISTS`, `IN`, and many subqueries into joins or equivalent execution plans.

To write queries that scale well on large datasets:

1. **Pick the right result shape.** Need one value → scalar subquery; existence check → `EXISTS`; set membership → `IN`; compare groups to a threshold → `HAVING`.
2. **Scope the subquery to the business filter.** If only PAID orders matter, place `order_status = 'PAID'` in the relevant subquery.
3. **Link on clean keys.** `o.customer_id = c.customer_id` can typically leverage an index on the appropriate side depending on the plan.
4. **Avoid multi-row scalar subqueries.** Use aggregates, an intentional `ORDER BY ... LIMIT 1`, or switch to a multi-row construct.
5. **Avoid accidental row multiplication when replacing subqueries with JOIN.** Pre-aggregate detail tables if you need one row per customer or order.
6. **Inspect plans on realistic data.** On tables with a handful of rows, performance differences are negligible.

PostgreSQL example to inspect the query plan:

~~~sql
EXPLAIN
SELECT c.customer_id, c.customer_name
FROM lab_sq195_customers AS c
WHERE EXISTS (
    SELECT 1
    FROM lab_sq195_orders AS o
    WHERE o.customer_id = c.customer_id
);
~~~

`EXPLAIN` prints the estimated plan without needing `EXPLAIN ANALYZE` just to study syntax. On large real tables, foreign key `lab_sq195_orders.customer_id` may benefit from an index for looking up orders by customer:

~~~sql
-- Illustrative DDL: create only when justified by workload performance.
CREATE INDEX lab_sq195_orders_customer_idx
ON lab_sq195_orders (customer_id);
~~~

`CREATE INDEX` creates a real physical index if executed; it is not required for semantic correctness of subqueries. Indexes consume storage and add write maintenance overhead. Optimizers may still pick sequential scans on small tables or when another access path is cheaper.

### 15.1. Watch Comparison Semantics and Logical Execution Order

The **logical** evaluation order of an aggregate query is commonly described as `FROM/JOIN → WHERE → GROUP BY → HAVING → SELECT → ORDER BY`. However, that is a **semantic** model, not a mandatory physical schedule on the server.

Likewise, an uncorrelated scalar subquery may be evaluated once and reused, while a correlated subquery may be rewritten into a join. When reasoning about correctness, rely on **SQL semantics and allowed cardinality**, not on assumptions that the server physically "runs the inner query first and then the outer query once."

## 16. Differences Across SQL Dialects

All major SQL DBMSs support subqueries in `SELECT`, `WHERE`, and `HAVING`, though details differ around **limits, types, top-row syntax**, and optimization:

| Topic | PostgreSQL | Notes on other engines |
| --- | --- | --- |
| Scalar subquery in `SELECT` | `(SELECT ...) AS alias` | Supported in MySQL, SQL Server, SQLite, Oracle; must return at most one row in single-value contexts |
| Multi-row subquery in `WHERE` | `IN`, `EXISTS`, `ANY`/`ALL` | Broadly supported, though syntax and optimizer details differ |
| Subquery in `HAVING` | Supported, including valid correlated subqueries | Broadly supported; grouping-column / functional-dependency rules vary |
| Fetching one ordered row | `ORDER BY ... LIMIT 1` or `FETCH FIRST 1 ROW ONLY` | SQL Server uses `TOP (1)`/`OFFSET FETCH`; modern Oracle supports `FETCH FIRST` |
| `SELECT` alias in same-level `HAVING` | PostgreSQL forbids referencing aggregate output aliases directly the way MySQL can | Repeat the aggregate expression or use a CTE / outer query |
| `NULL` values and `NOT IN` | Three-valued logic | Universal SQL behavior, not specific to PostgreSQL |
| Shorthand cast `::numeric` | PostgreSQL syntax | Use `CAST(... AS ...)` for cross-engine portability |

In **SQL Server**, finding the latest order typically uses `TOP (1)`:

~~~sql
-- T-SQL example, assuming dbo.orders exists.
SELECT TOP (1) o.amount
FROM dbo.orders AS o
WHERE o.customer_id = 1
ORDER BY o.ordered_on DESC, o.order_id DESC;
~~~

In **PostgreSQL**, the corresponding syntax is:

~~~sql
SELECT o.amount
FROM lab_sq195_orders AS o
WHERE o.customer_id = 1
ORDER BY o.ordered_on DESC, o.order_id DESC
LIMIT 1;
~~~

These two snippets **do not use the same table names**—they merely compare single-row limiting syntax. Inside a scalar subquery, ensure both the **correlation predicate** and **ordering criteria** match business rules.

## 17. Common Mistakes

| Pattern or misconception | Problem | Solution |
| --- | --- | --- |
| `SELECT (SELECT amount FROM orders WHERE customer_id = c.customer_id)` | Each customer can have multiple orders → multi-row scalar error | Use `SUM`/`MAX`, `ORDER BY ... LIMIT 1`, or a `JOIN` matching desired granularity |
| `WHERE customer_id = (SELECT customer_id FROM orders)` | Right-hand side returns multiple IDs | Use `IN` or `EXISTS` for membership/existence |
| Forgetting `o.customer_id = c.customer_id` in a correlated subquery | Counts/aggregates all orders for every customer | Write the outer-alias link condition explicitly |
| `WHERE AVG(o.amount) > ...` at the same level as `GROUP BY` | `WHERE` cannot filter group aggregates | Move the condition to `HAVING` |
| `HAVING average_amount > ...` using a `SELECT` alias in PostgreSQL | Output alias is out of scope in `HAVING` | Repeat `AVG(amount)` or use a CTE |
| `NOT IN (subquery)` when the subquery contains `NULL` | UNKNOWN can cause zero rows to match | Prefer `NOT EXISTS` or filter `NULL` appropriately |
| Assuming `EXISTS (SELECT NULL ...)` is always FALSE | `EXISTS` checks **row count**, not NULL values | Rely on subquery `WHERE` predicates to define matching rows |
| Assuming `SUM(amount) IS NULL` always means zero orders | Orders may exist with all amounts NULL | Pair with `COUNT(*)`/`COUNT(amount)` to distinguish |
| Writing `LIMIT 1` without `ORDER BY` and calling it "latest order" | Choice of row is non-deterministic | Add `ORDER BY` on date plus a tie-breaker key |
| Replacing `IN` with `JOIN` and forgetting 1–N multiplicity | `JOIN` duplicates customers per order | Keep `IN`/`EXISTS` or pre-aggregate to control grain |
| Filtering PAID only in outer query while average includes CANCELLED | Two sides compare mismatched populations | Align dataset filters in both subquery and outer query |
| Assuming correlated subqueries are always slow | Plan depends on optimizer and data | Inspect `EXPLAIN`, indexes, and actual plan |

## 18. Practice Exercises with Answers

These exercises use the **5 customers and 10 orders** from Section 2. Try writing each SQL query yourself, identify whether the subquery returns **a single value, a list of values, or an existence check**, then compare answers. All queries are read-only.

### Exercise 1 — Counting Orders in SELECT

**Task:** display ID, customer name, and order count for every customer, including customers with zero orders.

**Answer:**

~~~sql
SELECT
    c.customer_id,
    c.customer_name,
    (
        SELECT COUNT(*)
        FROM lab_sq195_orders AS o
        WHERE o.customer_id = c.customer_id
    ) AS order_count
FROM lab_sq195_customers AS c
ORDER BY c.customer_id;
~~~

Counts for IDs 1–5 are **3, 3, 2, 2, 0**.

### Exercise 2 — Fetching the Latest Order's Amount

**Task:** get customer name and the amount of their latest order by `ordered_on`, breaking ties by larger `order_id`; include customers without orders.

**Answer:**

~~~sql
SELECT
    c.customer_name,
    (
        SELECT o.amount
        FROM lab_sq195_orders AS o
        WHERE o.customer_id = c.customer_id
        ORDER BY o.ordered_on DESC, o.order_id DESC
        LIMIT 1
    ) AS newest_amount
FROM lab_sq195_customers AS c
ORDER BY c.customer_id;
~~~

In order An, Binh, Chi, Dung, Em: **40.00, 40.00, 50.00, NULL, NULL**. Dung's latest order has a NULL amount; Em has no orders.

### Exercise 3 — Orders Above the System-Wide Average

**Task:** retrieve IDs of orders whose `amount` exceeds the average of **all known amounts**.

**Answer:**

~~~sql
SELECT o.order_id, o.amount
FROM lab_sq195_orders AS o
WHERE o.amount > (
    SELECT AVG(amount)
    FROM lab_sq195_orders
)
ORDER BY o.order_id;
~~~

The average is **110.00**; matching IDs are **101, 104, 105**.

### Exercise 4 — Finding Customers with PAID Orders Using IN

**Answer:**

~~~sql
SELECT c.customer_id, c.customer_name
FROM lab_sq195_customers AS c
WHERE c.customer_id IN (
    SELECT o.customer_id
    FROM lab_sq195_orders AS o
    WHERE o.order_status = 'PAID'
)
ORDER BY c.customer_id;
~~~

Result: **An, Binh, Chi, Dung**. Use `IN` because the subquery can return multiple `customer_id`s.

### Exercise 5 — Customers with NEW Orders Using EXISTS

**Task:** find customers who have at least one NEW order.

**Answer:**

~~~sql
SELECT c.customer_id, c.customer_name
FROM lab_sq195_customers AS c
WHERE EXISTS (
    SELECT 1
    FROM lab_sq195_orders AS o
    WHERE o.customer_id = c.customer_id
      AND o.order_status = 'NEW'
)
ORDER BY c.customer_id;
~~~

Result: **An** and **Dung**.

### Exercise 6 — Customers Without Orders Using NOT EXISTS

**Answer:**

~~~sql
SELECT c.customer_id, c.customer_name
FROM lab_sq195_customers AS c
WHERE NOT EXISTS (
    SELECT 1
    FROM lab_sq195_orders AS o
    WHERE o.customer_id = c.customer_id
)
ORDER BY c.customer_id;
~~~

Result: **Em (ID 5)**.

### Exercise 7 — HAVING with a Subquery Average

**Task:** group orders by customer, keeping only customers whose average `amount` exceeds the overall order average.

**Answer:**

~~~sql
SELECT o.customer_id, AVG(o.amount) AS customer_avg
FROM lab_sq195_orders AS o
GROUP BY o.customer_id
HAVING AVG(o.amount) > (
    SELECT AVG(o2.amount)
    FROM lab_sq195_orders AS o2
)
ORDER BY o.customer_id;
~~~

Sole result: **Binh (ID 2)** with average **180.00**.

### Exercise 8 — Pre-Group WHERE and Post-Group HAVING

**Task:** consider only PAID orders; find customers with at least **two PAID orders** and total PAID spend of **150** or more.

**Answer:**

~~~sql
SELECT
    o.customer_id,
    COUNT(*) AS paid_count,
    SUM(o.amount) AS paid_total
FROM lab_sq195_orders AS o
WHERE o.order_status = 'PAID'
GROUP BY o.customer_id
HAVING COUNT(*) >= 2
   AND SUM(o.amount) >= (
       SELECT 150::numeric
   )
ORDER BY o.customer_id;
~~~

Result: **An (2 orders, 200.00)** and **Binh (2 orders, 240.00)**. The `SELECT 150::numeric` subquery here **merely illustrates an expression inside HAVING** and is unnecessary for a constant threshold of 150: in real code, write `HAVING ... SUM(o.amount) >= 150` directly. Subqueries are genuinely useful when the threshold comes from other data.

### Exercise 9 — Finding and Fixing a Multi-Row Scalar Subquery Error

Someone writes:

~~~sql
SELECT c.customer_name
FROM lab_sq195_customers AS c
WHERE c.customer_id = (
    SELECT o.customer_id
    FROM lab_sq195_orders AS o
    WHERE o.order_status = 'PAID'
);
~~~

**Question:** why does PostgreSQL throw an error, and how do you fix it to get customers with PAID orders?

**Answer:** the subquery returns multiple rows, yet `=` requires a single scalar value. Change `=` to `IN`, or use `EXISTS` with `o.customer_id = c.customer_id`. The correct customer set is An, Binh, Chi, and Dung.

### Exercise 10 — NOT IN with NULL

**Task:** predict the query output:

~~~sql
SELECT c.customer_id
FROM lab_sq195_customers AS c
WHERE c.customer_id NOT IN (
    SELECT 1
    UNION ALL
    SELECT NULL::integer
);
~~~

**Answer:** **zero rows**. ID 1 definitely matches the list, while every other ID evaluates to UNKNOWN against `NULL`; `WHERE` drops both FALSE and UNKNOWN. To find customers without orders, use `NOT EXISTS` with proper key matching.

### Exercise 11 — Correlated Subquery in HAVING by Region

**Task:** find customers whose average order amount exceeds the average order amount of **their own region**.

**Answer:**

~~~sql
SELECT
    c.customer_id,
    c.customer_name,
    c.region,
    AVG(o.amount) AS avg_amount
FROM lab_sq195_customers AS c
JOIN lab_sq195_orders AS o
    ON o.customer_id = c.customer_id
GROUP BY c.customer_id, c.customer_name, c.region
HAVING AVG(o.amount) > (
    SELECT AVG(o2.amount)
    FROM lab_sq195_orders AS o2
    JOIN lab_sq195_customers AS c2
        ON c2.customer_id = o2.customer_id
    WHERE c2.region = c.region
)
ORDER BY c.customer_id;
~~~

Result: **Dung (ID 4)** with average **90.00**, exceeding North's regional average of **82.50**.

## 19. Quick Reference for Choosing Where to Place a Subquery

| Need | Syntax pattern | What to verify |
| --- | --- | --- |
| Compute a per-row derived column | `SELECT ..., (SELECT COUNT(*) ... WHERE inner.key = outer.key) AS n` | Correct key correlation; scalar subquery never returns multiple rows |
| Compare a value against a dynamic threshold | `WHERE amount > (SELECT AVG(amount) ...)` | Subquery returns one value; threshold dataset scope matches |
| Check whether a key is in a list | `WHERE id IN (SELECT id ...)` | Single-column subquery; understand `NULL` behavior |
| Check whether a relationship exists | `WHERE EXISTS (SELECT 1 ... WHERE inner.key = outer.key)` | Correct correlation condition; `SELECT 1` values do not matter |
| Check that no related record exists | `WHERE NOT EXISTS (SELECT 1 ... )` | Safe existence semantics when data columns may be `NULL` |
| Filter groups by dynamic average or sum | `GROUP BY key HAVING AVG(x) > (SELECT AVG(x) ...)` | Outer `AVG` computes per group; inner subquery computes the threshold |
| Compare a group against a related group's stats | `HAVING AVG(x) > (SELECT AVG(y) ... WHERE other.region = outer.region)` | Correlate only on valid grouping keys; scope matches |

Before writing a subquery, ask three questions:

1. **"Do I need the subquery to return a single value, a list of values, or row existence?"** — That decides between scalar subquery, `IN`, or `EXISTS`.
2. **"Does this condition filter individual rows or aggregated groups?"** — Row filtering belongs in `WHERE`; post-`GROUP BY` group filtering belongs in `HAVING`.
3. **"Does the subquery depend on the outer row or group?"** — If yes, use clear aliases and explicit correlation predicates.

Mastering **result shape**, **filtering stage**, and **correlation scope** lets you write accurate subqueries across `SELECT`, `WHERE`, and `HAVING`, avoiding subtle bugs from multi-row errors, `NULL`s, and mismatched datasets.
