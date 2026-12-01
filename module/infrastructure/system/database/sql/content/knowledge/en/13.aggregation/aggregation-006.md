# WHERE and HAVING in Two Filtering Stages

In a sales report, a requirement might say: **"Consider only paid orders, then find customers with two or more paid orders and a total value of at least 150."** This problem contains two kinds of conditions:

- **Row-level filtering before aggregation:** the order must have status `PAID`.
- **Group-level filtering after grouping:** each customer must have at least two qualifying orders and a total amount meeting the threshold.

SQL uses **`WHERE`** to filter **input rows** and **`HAVING`** to filter **groups after `GROUP BY`**. Both take Boolean predicates, yet they apply at **two different logical stages**. Placing a condition in the wrong clause can cause a SQL error or, worse, succeed silently while counting and summing the wrong set of rows.

This lesson belongs to **Database SQL → Data Aggregation**. The practice examples use **PostgreSQL**, with standard SQL `SELECT`, `WHERE`, `GROUP BY`, `HAVING`, `COUNT`, and `SUM`. Key differences across database systems are noted at the end.

## 1. Two Filtering Stages in One Query

Read this general SQL query:

~~~sql
SELECT
    customer_id,
    COUNT(*) AS paid_order_count,
    SUM(amount) AS paid_total
FROM orders
WHERE order_status = 'PAID'
GROUP BY customer_id
HAVING COUNT(*) >= 2
   AND SUM(amount) >= 150
ORDER BY paid_total DESC;
~~~

In this query:

1. `FROM orders` identifies the source row set.
2. `WHERE order_status = 'PAID'` retains only **paid orders**.
3. `GROUP BY customer_id` partitions the remaining orders into groups by customer.
4. `COUNT(*)` and `SUM(amount)` compute aggregate values over **each group**.
5. `HAVING COUNT(*) >= 2 AND SUM(amount) >= 150` retains only **groups** meeting both conditions.
6. `SELECT` builds the output columns and `ORDER BY` sorts the remaining groups.

Logical processing order diagram for a typical aggregation query:

~~~text
FROM / JOIN             Determines source data and table relationships
     |
     v
WHERE                   Filters individual rows before grouping
     |
     v
GROUP BY                Collects remaining rows into groups
     |
     v
AGGREGATION             Computes COUNT, SUM, AVG, MIN, MAX ... per group
     |
     v
HAVING                  Filters out groups failing the group condition
     |
     v
SELECT                  Selects output columns/expressions
     |
     v
ORDER BY / LIMIT        Sorts and limits the final output
~~~

This is a **logical model for understanding semantics**, not a promise that the database physically executes steps in this exact order. The query optimizer may reorder internal operations as long as it guarantees equivalent results.

| Criterion | `WHERE` | `HAVING` |
| --- | --- | --- |
| Target evaluated | Individual **rows** from the query source | Individual **groups** after aggregation |
| Typical placement | After `FROM`/`JOIN`, before `GROUP BY` | After `GROUP BY`, before `ORDER BY` |
| Can it directly use aggregates like `COUNT(*)` or `SUM(amount)`? | No, at the same query level | Yes |
| Example condition | `order_status = 'PAID'` | `COUNT(*) >= 2` |
| Effect on aggregate numbers | Determines **which rows enter the count/sum** | Selects **which group results are displayed** |
| Requires `GROUP BY`? | No | Usually paired with `GROUP BY`; whole-table aggregation can sometimes use `HAVING` without writing `GROUP BY` |

A tip for reading requirements: if a condition asks **"which orders are included?"**, it usually belongs in `WHERE`; if it asks **"which customers/groups reach a certain count or total?"**, it usually belongs in `HAVING`.

## 2. Creating Sample Data to Observe Both Stages

In a **dedicated PostgreSQL practice database**, run the following script once, provided no tables with these names already exist. The tables use the prefix `lab_wh_165_` to avoid colliding with other tables.

~~~sql
CREATE TABLE lab_wh_165_customers (
    customer_id INTEGER PRIMARY KEY,
    customer_name VARCHAR(80) NOT NULL
);

CREATE TABLE lab_wh_165_orders (
    order_id INTEGER PRIMARY KEY,
    customer_id INTEGER NOT NULL
        REFERENCES lab_wh_165_customers(customer_id),
    order_status VARCHAR(12) NOT NULL
        CHECK (order_status IN ('NEW', 'PAID', 'CANCELLED')),
    amount NUMERIC(12, 2)
        CHECK (amount >= 0),
    placed_on DATE NOT NULL
);

INSERT INTO lab_wh_165_customers (customer_id, customer_name)
VALUES
    (1, 'An'),
    (2, 'Binh'),
    (3, 'Chi'),
    (4, 'Dung'),
    (5, 'Em'),
    (6, 'Giang');

INSERT INTO lab_wh_165_orders
    (order_id, customer_id, order_status, amount, placed_on)
VALUES
    (101, 1, 'PAID',      120.00, DATE '2026-10-01'),
    (102, 1, 'PAID',       80.00, DATE '2026-10-02'),
    (103, 1, 'CANCELLED',  50.00, DATE '2026-10-03'),
    (104, 2, 'PAID',      200.00, DATE '2026-10-02'),
    (105, 2, 'NEW',       300.00, DATE '2026-10-04'),
    (106, 3, 'PAID',       50.00, DATE '2026-10-02'),
    (107, 3, 'PAID',       70.00, DATE '2026-10-07'),
    (108, 4, 'NEW',        90.00, DATE '2026-10-08'),
    (109, 4, 'CANCELLED',   NULL,  DATE '2026-10-09'),
    (110, 5, 'PAID',        0.00, DATE '2026-10-10'),
    (111, 2, 'PAID',       40.00, DATE '2026-09-29');
~~~

The customers table has **6 people**; **Giang** has no orders yet. The orders table has **11 orders** across three statuses: `PAID`, `NEW`, and `CANCELLED`. Order 109 has `amount IS NULL` so we can practice aggregating with missing values.

Reading the orders data:

~~~sql
SELECT order_id, customer_id, order_status, amount, placed_on
FROM lab_wh_165_orders
ORDER BY order_id;
~~~

| order_id | customer_id | order_status | amount | placed_on |
| ---: | ---: | --- | ---: | --- |
| 101 | 1 | PAID | 120.00 | 2026-10-01 |
| 102 | 1 | PAID | 80.00 | 2026-10-02 |
| 103 | 1 | CANCELLED | 50.00 | 2026-10-03 |
| 104 | 2 | PAID | 200.00 | 2026-10-02 |
| 105 | 2 | NEW | 300.00 | 2026-10-04 |
| 106 | 3 | PAID | 50.00 | 2026-10-02 |
| 107 | 3 | PAID | 70.00 | 2026-10-07 |
| 108 | 4 | NEW | 90.00 | 2026-10-08 |
| 109 | 4 | CANCELLED | `NULL` | 2026-10-09 |
| 110 | 5 | PAID | 0.00 | 2026-10-10 |
| 111 | 2 | PAID | 40.00 | 2026-09-29 |

The examples below assume the **unmodified tables**. `ORDER BY` is included to ensure deterministic output ordering rather than relying on physical storage order.

## 3. WHERE: Filtering Individual Rows Before Aggregation

Suppose the requirement is "Consider only paid orders." Because the condition applies to **each individual order**, write it in `WHERE`:

~~~sql
SELECT order_id, customer_id, order_status, amount
FROM lab_wh_165_orders
WHERE order_status = 'PAID'
ORDER BY order_id;
~~~

The result contains orders **101, 102, 104, 106, 107, 110, 111** — **7 rows** in total. `NEW` and `CANCELLED` orders do not pass the filter.

If you then group by customer, `COUNT(*)` sees only **these seven PAID orders**, not all 11 original orders.

### 3.1. Filtering Rows with Multiple Conditions

Requirement: "Paid orders **from 2026-10-01 onward**":

~~~sql
SELECT order_id, customer_id, amount, placed_on
FROM lab_wh_165_orders
WHERE order_status = 'PAID'
  AND placed_on >= DATE '2026-10-01'
ORDER BY order_id;
~~~

Order **111** is excluded because its date is `2026-09-29`, even though its status is `PAID`. The remaining orders are **101, 102, 104, 106, 107, 110** — **6 rows** total.

`WHERE` conditions do not need to know which columns will later be used for grouping; they decide which rows qualify **right before the aggregation stage**.

### 3.2. WHERE Cannot Evaluate Same-Level Aggregates

The following example is **invalid**:

~~~sql
-- WRONG: COUNT(*) is an aggregate function and cannot be used in WHERE at the same level.
SELECT customer_id, COUNT(*) AS order_count
FROM lab_wh_165_orders
WHERE COUNT(*) >= 2
GROUP BY customer_id;
~~~

At the `WHERE` stage, groups do not exist yet for `COUNT(*)` to represent "each customer's order count." A post-grouping count condition must go in `HAVING`:

~~~sql
SELECT customer_id, COUNT(*) AS order_count
FROM lab_wh_165_orders
GROUP BY customer_id
HAVING COUNT(*) >= 2
ORDER BY customer_id;
~~~

Another distinction: `WHERE` **can use ordinary expressions** such as comparisons, `IN`, `BETWEEN`, `LIKE`, `IS NULL`, `AND`, and `OR`. What is disallowed here is directly referencing a **same-level aggregate value**, not any query that happens to contain a particular keyword or function name.

## 4. GROUP BY: Forming Groups from Rows That Passed WHERE

Before discussing `HAVING`, observe the aggregation result **without filtering by status**:

~~~sql
SELECT
    customer_id,
    COUNT(*) AS all_order_count,
    SUM(amount) AS all_order_amount
FROM lab_wh_165_orders
GROUP BY customer_id
ORDER BY customer_id;
~~~

| customer_id | all_order_count | all_order_amount |
| ---: | ---: | ---: |
| 1 | 3 | 250.00 |
| 2 | 3 | 540.00 |
| 3 | 2 | 120.00 |
| 4 | 2 | 90.00 |
| 5 | 1 | 0.00 |

Breaking down these numbers:

- Customer **1 (An)** has three orders 101, 102, 103; sum 120 + 80 + 50 = **250**.
- Customer **2 (Bình)** has three orders 104, 105, 111; sum 200 + 300 + 40 = **540**.
- Customer **3 (Chi)** has two orders 106, 107; sum **120**.
- Customer **4 (Dũng)** has two orders 108, 109; `SUM` ignores the `NULL` on order 109, giving **90**.
- Customer **5 (Em)** has one order with amount **0**, giving **0**.
- Customer **6 (Giang)** does not appear because `orders` has no row with `customer_id = 6`.

Here, `GROUP BY customer_id` creates **one group per customer ID present in the input**. `COUNT(*)` and `SUM(amount)` evaluate over the rows **inside each group**, not across the whole table at once.

### 4.1. WHERE Before GROUP BY Changes the Numbers

Add `WHERE order_status = 'PAID'`:

~~~sql
SELECT
    customer_id,
    COUNT(*) AS paid_order_count,
    SUM(amount) AS paid_total
FROM lab_wh_165_orders
WHERE order_status = 'PAID'
GROUP BY customer_id
ORDER BY customer_id;
~~~

Result:

| customer_id | paid_order_count | paid_total |
| ---: | ---: | ---: |
| 1 | 2 | 200.00 |
| 2 | 2 | 240.00 |
| 3 | 2 | 120.00 |
| 5 | 1 | 0.00 |

Compared with the previous table:

- An drops from **3 orders** to **2 PAID orders**; total drops from 250 to 200 because the CANCELLED order is excluded.
- Bình drops from **540** to **240** because the NEW order worth 300 is excluded.
- Chi still has two orders, both PAID, totaling 120.
- Dũng disappears from the result because Dũng has no PAID orders to form a group.
- Em still has one PAID order worth 0, so the group remains.

**WHERE does more than drop rows from the output; it determines which rows are allowed to contribute to subsequent counts, sums, and averages.**

## 5. HAVING: Filtering Groups After COUNT, SUM, AVG… Are Computed

Requirement: "Among customers with orders, show only those with **at least 2 orders of any status**."

~~~sql
SELECT
    customer_id,
    COUNT(*) AS order_count
FROM lab_wh_165_orders
GROUP BY customer_id
HAVING COUNT(*) >= 2
ORDER BY customer_id;
~~~

Result:

| customer_id | order_count |
| ---: | ---: |
| 1 | 3 |
| 2 | 3 |
| 3 | 2 |
| 4 | 2 |

Customer 5 is excluded for having only one order. Customer 6 never formed a group because there were no source rows; `HAVING` does not synthesize groups for absent keys.

### 5.1. HAVING with Multiple Group Conditions

Returning to our main requirement: "Consider only PAID orders, then select customers with **at least 2 PAID orders** and **PAID total at least 150**."

~~~sql
SELECT
    customer_id,
    COUNT(*) AS paid_order_count,
    SUM(amount) AS paid_total
FROM lab_wh_165_orders
WHERE order_status = 'PAID'
GROUP BY customer_id
HAVING COUNT(*) >= 2
   AND SUM(amount) >= 150
ORDER BY customer_id;
~~~

Final result:

| customer_id | paid_order_count | paid_total |
| ---: | ---: | ---: |
| 1 | 2 | 200.00 |
| 2 | 2 | 240.00 |

Reason:

- An has 2 PAID orders totaling 200 → passes both conditions.
- Bình has 2 PAID orders totaling 240 → passes both conditions.
- Chi has 2 PAID orders totaling 120 → fails the 150 threshold.
- Em has 1 PAID order totaling 0 → fails.
- Dũng has no PAID orders → no group exists after `WHERE`.

Read this query **from data input to output**: `WHERE` picks **which orders are evaluated**, `GROUP BY` forms **customers**, and `HAVING` picks **customers meeting the aggregate criteria**.

### 5.2. HAVING Can Evaluate AVG, MIN, and MAX

For example, selecting customers with at least two PAID orders and an average PAID order value of at least 100:

~~~sql
SELECT
    customer_id,
    COUNT(*) AS paid_order_count,
    AVG(amount) AS average_paid_amount
FROM lab_wh_165_orders
WHERE order_status = 'PAID'
GROUP BY customer_id
HAVING COUNT(*) >= 2
   AND AVG(amount) >= 100
ORDER BY customer_id;
~~~

An's average is `(120 + 80)/2 = 100`, Bình's is `(200 + 40)/2 = 120`, and Chi's is `(50 + 70)/2 = 60`. Only An and Bình qualify.

Similarly, `HAVING MAX(amount) >= 200` can find groups with at least one PAID order of 200 or more, remembering that `MAX` ignores `NULL` like standard arithmetic aggregates.

## 6. Combining WHERE and HAVING with Date Conditions

Adding a date constraint: "Consider only PAID orders **from 2026-10-01 onward**, and keep customers with PAID total of 200 or more."

~~~sql
SELECT
    customer_id,
    COUNT(*) AS paid_order_count,
    SUM(amount) AS paid_total
FROM lab_wh_165_orders
WHERE order_status = 'PAID'
  AND placed_on >= DATE '2026-10-01'
GROUP BY customer_id
HAVING SUM(amount) >= 200
ORDER BY customer_id;
~~~

Result:

| customer_id | paid_order_count | paid_total |
| ---: | ---: | ---: |
| 1 | 2 | 200.00 |
| 2 | 1 | 200.00 |

Bình has two PAID orders **across all time** (orders 104 and 111) totaling 240, but only one PAID order from October 1 onward (order 104). Therefore, the sum in the new scope is **200**, no longer 240.

If you change `HAVING` to:

~~~sql
HAVING COUNT(*) >= 2
   AND SUM(amount) >= 200
~~~

only **An** remains, because Bình has only one PAID order during that period. This illustrates how changing a **`WHERE`** condition alters the rows in each group and thereby changes **`HAVING`**'s decision.

### Two Different Business Questions

Distinguish between:

1. "Customers whose **total of PAID orders since date X** is at least 200?" → filter the date in `WHERE`, then `SUM` and `HAVING`.
2. "Customers who have **at least one PAID order since date X**, with total spend across **all orders** at least 200?" → you cannot simply strip out earlier orders before summing everything. You need conditional aggregation or separate datasets.

Depending on the data, the two requirements may select the same or different customers. Understanding **the scope of each aggregate** matters more than memorizing keyword positions.

## 7. When Both WHERE and HAVING Involve Status, Are They Equivalent?

Consider two easily confused requirements:

**Requirement A:** "Find customers with at least **two PAID orders**, and display their **PAID order count**."

~~~sql
SELECT
    customer_id,
    COUNT(*) AS paid_order_count
FROM lab_wh_165_orders
WHERE order_status = 'PAID'
GROUP BY customer_id
HAVING COUNT(*) >= 2
ORDER BY customer_id;
~~~

Result:

| customer_id | paid_order_count |
| ---: | ---: |
| 1 | 2 |
| 2 | 2 |
| 3 | 2 |

**Requirement B:** "Find customers with at least **two PAID orders**, and display their **total order count across all statuses**."

~~~sql
SELECT
    customer_id,
    COUNT(*) AS all_order_count
FROM lab_wh_165_orders
GROUP BY customer_id
HAVING SUM(
    CASE WHEN order_status = 'PAID' THEN 1 ELSE 0 END
) >= 2
ORDER BY customer_id;
~~~

Result:

| customer_id | all_order_count |
| ---: | ---: |
| 1 | 3 |
| 2 | 3 |
| 3 | 2 |

Both queries select the same three customers, yet the count columns **mean different things**:

- In A, `WHERE` **removes non-PAID orders before `COUNT(*)`**, so only PAID orders are counted.
- In B, **all orders remain in the input** to `COUNT(*)`. The `SUM(CASE WHEN ... THEN 1 ELSE 0 END)` expression counts PAID orders **solely to evaluate the HAVING condition**, without removing other orders from `COUNT(*)`.

This is a critical lesson: **moving a condition from WHERE to HAVING is not merely shifting syntax around**; it depends on whether the condition selects **input rows** or tests **a group statistic**.

### 7.1. Conditional Aggregation with FILTER

PostgreSQL provides `FILTER` syntax to write an aggregate that considers only matching rows:

~~~sql
SELECT
    customer_id,
    COUNT(*) AS all_order_count,
    COUNT(*) FILTER (WHERE order_status = 'PAID') AS paid_order_count
FROM lab_wh_165_orders
GROUP BY customer_id
HAVING COUNT(*) FILTER (WHERE order_status = 'PAID') >= 2
ORDER BY customer_id;
~~~

Result:

| customer_id | all_order_count | paid_order_count |
| ---: | ---: | ---: |
| 1 | 3 | 2 |
| 2 | 3 | 2 |
| 3 | 2 | 2 |

**`FILTER (WHERE ...)` is a filter inside a single aggregate function**, not a query-level `WHERE`. It allows multiple counts or sums with different conditions to coexist over the same grouped set.

Example:

~~~sql
SELECT
    customer_id,
    COUNT(*) FILTER (WHERE order_status = 'PAID') AS paid_count,
    COUNT(*) FILTER (WHERE order_status = 'NEW') AS new_count,
    COUNT(*) FILTER (WHERE order_status = 'CANCELLED') AS cancelled_count
FROM lab_wh_165_orders
GROUP BY customer_id
ORDER BY customer_id;
~~~

| customer_id | paid_count | new_count | cancelled_count |
| ---: | ---: | ---: | ---: |
| 1 | 2 | 0 | 1 |
| 2 | 2 | 1 | 0 |
| 3 | 2 | 0 | 0 |
| 4 | 0 | 1 | 1 |
| 5 | 1 | 0 | 0 |

Some SQL dialects do not support `FILTER` directly; in those, `SUM(CASE WHEN ... THEN 1 ELSE 0 END)` is the standard choice. Do not confuse the two filter types just because both use the word `WHERE` in their syntax.

## 8. HAVING Does Not Strictly Require GROUP BY

In SQL, if a query uses aggregate functions without declaring `GROUP BY`, the entire input set is treated as **a single aggregate group**. `HAVING` can decide whether to keep or discard that single summary row.

~~~sql
SELECT COUNT(*) AS total_paid_orders
FROM lab_wh_165_orders
WHERE order_status = 'PAID'
HAVING COUNT(*) >= 5;
~~~

With our sample data, there are **7** PAID orders, so the query returns **one row** with `total_paid_orders = 7`.

Change the threshold:

~~~sql
SELECT COUNT(*) AS total_paid_orders
FROM lab_wh_165_orders
WHERE order_status = 'PAID'
HAVING COUNT(*) >= 8;
~~~

Because `7 >= 8` is FALSE, the query returns **zero rows**, rather than one row with value 0. If you omit `HAVING`, `COUNT(*)` returns one row with 7.

On an empty input set, `COUNT(*)` returns 0 while `SUM(amount)` typically returns `NULL`. With `HAVING`, the group condition can cause that summary row to disappear altogether.

Do not take "HAVING without GROUP BY" to mean you can freely select any unaggregated column. In PostgreSQL, when the entire query is a single aggregate group, columns in `SELECT` or `HAVING` still must obey grouping/aggregation rules; referencing an ungrouped, unaggregated column is rejected.

## 9. WHERE and HAVING with NULL: COUNT(*) vs. COUNT(column)

A common trap in group filtering is that aggregate functions treat `NULL` differently.

Counting all orders, orders with non-`NULL` `amount`, and total amount:

~~~sql
SELECT
    customer_id,
    COUNT(*) AS all_orders,
    COUNT(amount) AS orders_with_amount,
    SUM(amount) AS total_amount
FROM lab_wh_165_orders
GROUP BY customer_id
ORDER BY customer_id;
~~~

| customer_id | all_orders | orders_with_amount | total_amount |
| ---: | ---: | ---: | ---: |
| 1 | 3 | 3 | 250.00 |
| 2 | 3 | 3 | 540.00 |
| 3 | 2 | 2 | 120.00 |
| 4 | 2 | 1 | 90.00 |
| 5 | 1 | 1 | 0.00 |

Dũng's order 109 has `amount = NULL`:

- `COUNT(*)` still **counts that row**.
- `COUNT(amount)` **does not count** the `NULL` value.
- `SUM(amount)` ignores the `NULL` and sums only rows with values.

Therefore, these two conditions are **not equivalent**:

~~~sql
HAVING COUNT(*) >= 2

HAVING COUNT(amount) >= 2
~~~

On our sample data, Dũng satisfies `COUNT(*) >= 2` but **not** `COUNT(amount) >= 2`. If the business requires "two orders with a recorded amount," you must use the second criterion or a clearly defined equivalent.

### 9.1. WHERE Removes NULLs Before Grouping

~~~sql
SELECT customer_id, COUNT(*) AS order_count
FROM lab_wh_165_orders
WHERE amount IS NOT NULL
GROUP BY customer_id
HAVING COUNT(*) >= 2
ORDER BY customer_id;
~~~

The `amount IS NULL` row is removed **before `GROUP BY`**, leaving customers **1, 2, 3** and excluding customer 4.

If you only want **customers who have at least two priced orders** while still reporting **their total order count across all orders**, use conditional/column-specific counting rather than filtering NULL-amount rows out of the entire input:

~~~sql
SELECT
    customer_id,
    COUNT(*) AS all_order_count,
    COUNT(amount) AS priced_order_count
FROM lab_wh_165_orders
GROUP BY customer_id
HAVING COUNT(amount) >= 2
ORDER BY customer_id;
~~~

### 9.2. HAVING When SUM or AVG Returns NULL

If a group contains only `amount IS NULL` values, `SUM(amount)` and `AVG(amount)` return `NULL`. The predicate:

~~~sql
HAVING SUM(amount) > 0
~~~

evaluates to Boolean **UNKNOWN** for that group; in `HAVING`, just like in `WHERE`, only **TRUE** conditions are kept.

If groups with missing totals need a dedicated category, define the rule explicitly and use `CASE` or `HAVING SUM(amount) IS NULL`. Never treat `NULL` as 0 by default, because "unknown total" and "total equals 0" are two distinct states.

## 10. JOIN, WHERE, HAVING, and Customers Without Orders

When aggregating across multiple tables, another stage matters: **which rows `JOIN` produces before `WHERE` and `GROUP BY` run**.

### 10.1. INNER JOIN Keeps Only Customers with Matching Orders

~~~sql
SELECT
    c.customer_id,
    c.customer_name,
    COUNT(*) AS paid_order_count
FROM lab_wh_165_customers AS c
JOIN lab_wh_165_orders AS o
    ON o.customer_id = c.customer_id
WHERE o.order_status = 'PAID'
GROUP BY c.customer_id, c.customer_name
HAVING COUNT(*) >= 2
ORDER BY c.customer_id;
~~~

The result is An, Bình, Chi (each with 2 PAID orders). Dũng has no PAID orders, and Giang has no orders at all; neither enters the groups after `INNER JOIN` and `WHERE`.

### 10.2. LEFT JOIN Followed by WHERE on the Right Table Drops Unmatched Rows

Suppose you want statistics for **every customer**, including those with no PAID orders. The following query **does not achieve that goal**:

~~~sql
-- WRONG if you need to keep customers with zero PAID orders.
SELECT
    c.customer_id,
    c.customer_name,
    COUNT(o.order_id) AS paid_order_count
FROM lab_wh_165_customers AS c
LEFT JOIN lab_wh_165_orders AS o
    ON o.customer_id = c.customer_id
WHERE o.order_status = 'PAID'
GROUP BY c.customer_id, c.customer_name
ORDER BY c.customer_id;
~~~

Even though `LEFT JOIN` is used, `WHERE o.order_status = 'PAID'` eliminates rows where `o.order_status` is not PAID or is `NULL` on the right side. Dũng and Giang are dropped, so the list **no longer includes all six customers**.

### 10.3. Put the Condition in ON to Keep All Customers

If the rule is "keep all customers, and match only PAID orders to count them," put the status predicate in `ON`:

~~~sql
SELECT
    c.customer_id,
    c.customer_name,
    COUNT(o.order_id) AS paid_order_count
FROM lab_wh_165_customers AS c
LEFT JOIN lab_wh_165_orders AS o
    ON o.customer_id = c.customer_id
   AND o.order_status = 'PAID'
GROUP BY c.customer_id, c.customer_name
ORDER BY c.customer_id;
~~~

| customer_id | customer_name | paid_order_count |
| ---: | --- | ---: |
| 1 | An | 2 |
| 2 | Binh | 2 |
| 3 | Chi | 2 |
| 4 | Dung | 0 |
| 5 | Em | 1 |
| 6 | Giang | 0 |

Choosing `COUNT(o.order_id)` is deliberate. With `LEFT JOIN`, a customer without PAID orders still produces **one joined row**, with `o.*` columns set to `NULL`. `COUNT(*)` would count that row as **1**, whereas `COUNT(o.order_id)` returns **0** because `order_id` from the right table is absent.

### 10.4. HAVING to Find Customers Without PAID Orders

After retaining all customers via `LEFT JOIN`, filter groups whose PAID order count is 0:

~~~sql
SELECT
    c.customer_id,
    c.customer_name,
    COUNT(o.order_id) AS paid_order_count
FROM lab_wh_165_customers AS c
LEFT JOIN lab_wh_165_orders AS o
    ON o.customer_id = c.customer_id
   AND o.order_status = 'PAID'
GROUP BY c.customer_id, c.customer_name
HAVING COUNT(o.order_id) = 0
ORDER BY c.customer_id;
~~~

The result contains **Dũng** and **Giang**. Dũng has orders, none PAID; Giang has no orders at all.

This example shows that `ON`, `WHERE`, and `HAVING` have three distinct roles to keep separate:

- `ON` defines **row-matching** rules.
- `WHERE` defines **which rows are retained** after `FROM`/`JOIN`.
- `HAVING` defines **which groups are retained** after aggregation.

Conditions applying solely to the right-hand table of a `LEFT JOIN` cannot be moved freely between `ON` and `WHERE` without changing the query's meaning.

## 11. SELECT Aliases, GROUP BY, and HAVING: Avoiding Scope Confusion

In PostgreSQL, a column alias in the `SELECT` list can be referenced in `ORDER BY`, but **cannot be referenced directly as an aggregate name in `HAVING` at the same query level**.

Here is an easy mistake to write:

~~~sql
-- WRONG in PostgreSQL: paid_order_count is a SELECT alias, not a source column.
SELECT
    customer_id,
    COUNT(*) AS paid_order_count
FROM lab_wh_165_orders
WHERE order_status = 'PAID'
GROUP BY customer_id
HAVING paid_order_count >= 2;
~~~

Write it correctly by repeating the aggregate expression:

~~~sql
SELECT
    customer_id,
    COUNT(*) AS paid_order_count
FROM lab_wh_165_orders
WHERE order_status = 'PAID'
GROUP BY customer_id
HAVING COUNT(*) >= 2
ORDER BY paid_order_count DESC, customer_id ASC;
~~~

This query is valid: `HAVING COUNT(*) >= 2` checks the aggregate, while `ORDER BY paid_order_count` uses the **output alias**.

### 11.1. Using a CTE to Filter by Aggregated Column Names

When multiple conditions depend on computed values, a **CTE** (`WITH ... AS (...)`) splits the query into two levels:

~~~sql
WITH paid_summary AS (
    SELECT
        customer_id,
        COUNT(*) AS paid_order_count,
        SUM(amount) AS paid_total
    FROM lab_wh_165_orders
    WHERE order_status = 'PAID'
    GROUP BY customer_id
)
SELECT
    customer_id,
    paid_order_count,
    paid_total
FROM paid_summary
WHERE paid_order_count >= 2
  AND paid_total >= 150
ORDER BY customer_id;
~~~

The result is **An (ID 1)** and **Bình (ID 2)**, identical to the `HAVING` example in Section 5.

Here, `paid_summary` is already an **intermediate result table with one row per customer**. Thus, in the **outer query level**, `paid_order_count` and `paid_total` are ordinary **columns**, and filtering them with `WHERE` is completely valid. There is no contradiction with "WHERE cannot use same-level aggregates": the aggregation happened in the **inner query level**.

The CTE pattern is useful when you have multiple calculations, want readable names, or want to inspect intermediate steps of a report.

## 12. Which Conditions Belong in WHERE, and Which in HAVING?

When both placements seem plausible, identify **what is being filtered**.

| Requirement | Usually right clause | Explanation |
| --- | --- | --- |
| Include only orders with status PAID | `WHERE order_status = 'PAID'` | Excludes non-PAID orders from input data |
| Include only orders placed in October | `WHERE placed_on >= ... AND placed_on < ...` | Filters each order's date before aggregation |
| Keep only customers with at least 2 PAID orders | `HAVING COUNT(*) >= 2` after `WHERE status='PAID'` | Counts orders within each filtered group |
| Keep only customers with PAID total at least 150 | `HAVING SUM(amount) >= 150` after `WHERE status='PAID'` | Compares threshold against group sum |
| Report only on customers with ID 3 or higher | `WHERE customer_id >= 3` | Direct predicate on each row/grouping key; filters early |
| Keep only groups with average amount above 100 | `HAVING AVG(amount) > 100` | Condition requires aggregated value |
| Show all customers while counting only PAID orders in LEFT JOIN | PAID condition in `ON` or conditional aggregation | Preserves customers without PAID orders |
| Count all customer orders, yet select only customers with >= 2 PAID orders | Conditional aggregate in `HAVING` | Cannot strip non-PAID orders with `WHERE` and still count "all" orders |

### 12.1. Can a Grouping-Key Condition Be Put in HAVING?

In PostgreSQL, a predicate on a **grouping key** can be written in `HAVING`:

~~~sql
SELECT customer_id, COUNT(*) AS order_count
FROM lab_wh_165_orders
GROUP BY customer_id
HAVING customer_id >= 3
ORDER BY customer_id;
~~~

However, if the goal is simply to exclude customers with ID less than 3 **before counting**, it is better to place that condition in `WHERE`:

~~~sql
SELECT customer_id, COUNT(*) AS order_count
FROM lab_wh_165_orders
WHERE customer_id >= 3
GROUP BY customer_id
ORDER BY customer_id;
~~~

For a predicate referencing only the **grouping key** with no complex interactions, the result in this example is equivalent. `WHERE` clearly expresses **input reduction** and helps the optimizer limit the rows processed. Never move `HAVING` conditions to `WHERE` indiscriminately, especially when they depend on `COUNT`, `SUM`, or `LEFT JOIN` outputs.

### 12.2. Conditions on Columns Not in GROUP BY

An easy mistake to make in PostgreSQL:

~~~sql
-- WRONG: order_status is neither in GROUP BY nor aggregated.
SELECT customer_id, COUNT(*) AS order_count
FROM lab_wh_165_orders
GROUP BY customer_id
HAVING order_status = 'PAID';
~~~

A customer can have both PAID and NEW/CANCELLED orders; after grouping, there is no single `order_status` value for `HAVING` to read as an ordinary column.

If you want to **count only PAID orders**, write `WHERE order_status = 'PAID'` before `GROUP BY`. If you want to **keep groups with at least one PAID order** while still counting all orders, use a conditional aggregate like `SUM(CASE WHEN order_status='PAID' THEN 1 ELSE 0 END) > 0`.

Some SQL dialects have permissive modes allowing ungrouped columns or functional-dependency rules; do not rely on non-deterministic engine behavior when writing portable reporting queries.

## 13. Performance: Filter Early When Conditions Truly Apply to Rows

Logically, `WHERE` runs before `GROUP BY`, so filtering out rows early reduces the volume of data to aggregate. For example:

~~~sql
SELECT
    customer_id,
    COUNT(*) AS paid_order_count
FROM lab_wh_165_orders
WHERE order_status = 'PAID'
  AND placed_on >= DATE '2026-10-01'
  AND placed_on < DATE '2026-11-01'
GROUP BY customer_id
HAVING COUNT(*) >= 2;
~~~

The date filter here uses a **half-open interval (inclusive start, exclusive end)**, expressing calendar periods cleanly; it also remains safe when moving from `DATE` columns to timestamp columns with hours and minutes.

On large tables, an appropriate index can speed up certain `WHERE` predicates:

~~~sql
-- Only create an index when there is a real need; this is an actual DDL statement.
CREATE INDEX lab_wh_165_orders_status_date_customer_idx
ON lab_wh_165_orders (order_status, placed_on, customer_id);
~~~

This index **may** help locate orders by status and date range. However, there is no guarantee the optimizer will choose it for every query: the plan depends on data distribution, table size, statistics, query selectivity, and I/O costs. On our 11-row practice table, a sequential scan is cheaper than an index lookup.

PostgreSQL lets you inspect the query plan without modifying data:

~~~sql
EXPLAIN
SELECT customer_id, COUNT(*) AS paid_order_count
FROM lab_wh_165_orders
WHERE order_status = 'PAID'
GROUP BY customer_id
HAVING COUNT(*) >= 2;
~~~

Do not assume moving any `HAVING` condition into `WHERE` always speeds up a query and yields the same numbers. An aggregate condition like `COUNT(*) >= 2` **cannot** be checked on individual rows before grouping. Optimization is only valid when it preserves the exact business semantics.

## 14. Differences and Compatibility Across DBMSs

The rule "`WHERE` filters rows; `HAVING` filters groups" is a universal SQL foundation supported across PostgreSQL, MySQL, SQL Server, SQLite, and Oracle Database. Still, a few differences deserve attention:

| Topic | PostgreSQL | Portability notes |
| --- | --- | --- |
| `WHERE` + `GROUP BY` + `HAVING` | Full support | Standard across major DBMSs |
| `HAVING COUNT(*) >= 2` | Valid | Standard aggregate pattern |
| Using `SELECT` alias in same-level `HAVING` | Typically **not** supported | MySQL and some others may allow it; repeat the expression or use a CTE for portability |
| `COUNT(*) FILTER (WHERE ...)` | Supported | SQL Server and some engines lack direct support; use `SUM(CASE WHEN ... THEN 1 ELSE 0 END)` |
| `HAVING` without `GROUP BY` on whole-table aggregation | Supported | Supported by many engines, with dialect-specific syntax/semantic nuances |
| Ungrouped/unaggregated columns in `SELECT`/`HAVING` | PostgreSQL checks strictly, with functional-dependency exceptions in certain cases | MySQL has `ONLY_FULL_GROUP_BY` and functional-dependency rules; SQLite may allow bare columns whose values should not be relied upon |
| Filtering and matching with `LEFT JOIN` | `ON` and `WHERE` can have different meanings | Same principle across common DBMSs |

Example of a query easily portable across many SQL dialects:

~~~sql
SELECT
    customer_id,
    COUNT(*) AS paid_count,
    SUM(amount) AS paid_total
FROM lab_wh_165_orders
WHERE order_status = 'PAID'
GROUP BY customer_id
HAVING COUNT(*) >= 2
   AND SUM(amount) >= 150
ORDER BY customer_id;
~~~

When porting, adjust table/schema names and literal types for your target environment; do not assume PostgreSQL's `FILTER` or alias scoping works everywhere. If cross-engine compatibility is a priority, stick to widely supported aggregate syntax and test on each target dialect.

## 15. Common Mistakes

| Pattern or assumption | Problem | How to fix |
| --- | --- | --- |
| `WHERE COUNT(*) >= 2` | `COUNT(*)` has no groups yet at the same-level `WHERE` stage | `GROUP BY ... HAVING COUNT(*) >= 2` |
| `WHERE SUM(amount) >= 150` | Total amount is a **post-group** value | `HAVING SUM(amount) >= 150` |
| `HAVING order_status = 'PAID'` when grouping only by customer | `order_status` has no single representative value per group | Use `WHERE` before grouping for PAID-only, or conditional aggregation |
| Using `WHERE order_status='PAID'` when needing to count **all** customer orders | NEW/CANCELLED orders were dropped before `COUNT(*)` | Keep all orders and use `SUM(CASE ...)` or `FILTER` for PAID checks in `HAVING` |
| `HAVING paid_count >= 2` at the same level as `SELECT COUNT(*) AS paid_count` (PostgreSQL) | Output alias is out of scope in `HAVING` | Write `HAVING COUNT(*) >= 2` or use a CTE |
| Using `COUNT(*)` in a `LEFT JOIN` and calling it "actual orders" | Unmatched customers still produce one row with NULL order columns | `COUNT(o.order_id)` |
| Putting `o.order_status='PAID'` in `WHERE` after `LEFT JOIN` while wanting to keep customers with zero PAID orders | Right-side NULL rows are removed by the filter | Put the predicate in `ON` or use conditional aggregation |
| `HAVING COUNT(*) = 0` on `orders` to find customers with no orders | Customers without source rows never form a group | Start from the customers table with `LEFT JOIN` or `NOT EXISTS` |
| Using `COUNT(amount)` as if it counted all orders | `COUNT(amount)` skips rows with `amount IS NULL` | Use `COUNT(*)` or count the proper order key |
| Using `SUM(amount) = 0` and treating all-NULL groups as zero total | `SUM` of an all-NULL group returns NULL, not 0 | Decide explicitly whether to preserve NULL or substitute 0 |
| Omitting `ORDER BY` while expecting groups sorted by ID | `GROUP BY` does not guarantee output order | Add explicit `ORDER BY customer_id` |
| Using `HAVING` solely to filter individual order dates/statuses | Harder to read, error-prone, or forces unnecessary group work | Use `WHERE` for row-level predicates |

## 16. Practice Exercises with Answers

The exercises below use the six customers and 11 orders from Section 2. First identify **which conditions belong to rows and which belong to groups**, then write the query. Verify your results on a practice database.

### Exercise 1 — At Least Two Orders of Any Status

**Requirement:** list customer IDs and order counts for customers with at least two orders, regardless of status.

**Answer:**

~~~sql
SELECT customer_id, COUNT(*) AS order_count
FROM lab_wh_165_orders
GROUP BY customer_id
HAVING COUNT(*) >= 2
ORDER BY customer_id;
~~~

Result: **(1,3), (2,3), (3,2), (4,2)**. No `WHERE` is needed because all statuses are included.

### Exercise 2 — Consider Only PAID Orders, Then Filter Groups by Total Amount

**Requirement:** each customer must have at least two PAID orders and a PAID total of 150 or more.

**Answer:**

~~~sql
SELECT
    customer_id,
    COUNT(*) AS paid_order_count,
    SUM(amount) AS paid_total
FROM lab_wh_165_orders
WHERE order_status = 'PAID'
GROUP BY customer_id
HAVING COUNT(*) >= 2
   AND SUM(amount) >= 150
ORDER BY customer_id;
~~~

Result: **ID 1 (2 orders, 200.00)** and **ID 2 (2 orders, 240.00)**.

### Exercise 3 — Restrict to October, Then Count

**Requirement:** include only PAID orders from 2026-10-01 up to (excluding) 2026-11-01; return customers with at least two orders in this window.

**Answer:**

~~~sql
SELECT customer_id, COUNT(*) AS paid_october_count
FROM lab_wh_165_orders
WHERE order_status = 'PAID'
  AND placed_on >= DATE '2026-10-01'
  AND placed_on < DATE '2026-11-01'
GROUP BY customer_id
HAVING COUNT(*) >= 2
ORDER BY customer_id;
~~~

Result: **ID 1 (2 orders)** and **ID 3 (2 orders)**. ID 2 has only one PAID order in October; September PAID order 111 is excluded.

### Exercise 4 — Count All Orders, Yet Select Customers with at Least Two PAID Orders

**Requirement:** the displayed column must be **total orders across all statuses**, selecting only customers with at least two PAID orders.

**Answer:**

~~~sql
SELECT
    customer_id,
    COUNT(*) AS all_order_count
FROM lab_wh_165_orders
GROUP BY customer_id
HAVING SUM(
    CASE WHEN order_status = 'PAID' THEN 1 ELSE 0 END
) >= 2
ORDER BY customer_id;
~~~

Result: **(1,3), (2,3), (3,2)**. You cannot add `WHERE order_status='PAID'` and still have `COUNT(*)` count all statuses.

### Exercise 5 — Customers Without PAID Orders

**Requirement:** include customers with zero orders; return only customers who have **0 PAID orders**.

**Answer:**

~~~sql
SELECT
    c.customer_id,
    c.customer_name,
    COUNT(o.order_id) AS paid_count
FROM lab_wh_165_customers AS c
LEFT JOIN lab_wh_165_orders AS o
    ON o.customer_id = c.customer_id
   AND o.order_status = 'PAID'
GROUP BY c.customer_id, c.customer_name
HAVING COUNT(o.order_id) = 0
ORDER BY c.customer_id;
~~~

Result: **Dũng (ID 4)** and **Giang (ID 6)**, both with `paid_count = 0`. In `LEFT JOIN`, use `COUNT(o.order_id)` instead of `COUNT(*)`.

### Exercise 6 — Distinguish Two Counts When NULL Is Present

**Requirement:** find customers with at least two orders **having a non-NULL amount**.

**Answer:**

~~~sql
SELECT
    customer_id,
    COUNT(*) AS all_count,
    COUNT(amount) AS priced_count
FROM lab_wh_165_orders
GROUP BY customer_id
HAVING COUNT(amount) >= 2
ORDER BY customer_id;
~~~

Result: customers **1, 2, 3**. Customer 4 has two orders, but only one has an amount, so customer 4 is excluded.

### Exercise 7 — Why Does WHERE with COUNT(*) Fail?

Someone writes:

~~~sql
SELECT customer_id, COUNT(*) AS order_count
FROM lab_wh_165_orders
WHERE COUNT(*) >= 2
GROUP BY customer_id;
~~~

**Requirement:** explain and fix it.

**Answer:** `WHERE` evaluates rows before aggregation; `COUNT(*)` is a per-group value that does not yet exist at that stage. Replace `WHERE COUNT(*) >= 2` with `HAVING COUNT(*) >= 2` after `GROUP BY`.

### Exercise 8 — Filtering by an Aggregate Alias

Someone writes in PostgreSQL:

~~~sql
SELECT customer_id, SUM(amount) AS total_amount
FROM lab_wh_165_orders
GROUP BY customer_id
HAVING total_amount >= 200;
~~~

**Requirement:** rewrite so it runs and sorts by ID ascending.

**Answer:**

~~~sql
SELECT customer_id, SUM(amount) AS total_amount
FROM lab_wh_165_orders
GROUP BY customer_id
HAVING SUM(amount) >= 200
ORDER BY customer_id;
~~~

Result: customers **1 (250.00)** and **2 (540.00)** across **all statuses**. If you want only PAID orders, add `WHERE order_status = 'PAID'`, which changes the totals.

### Exercise 9 — Groups with Zero PAID Orders While Keeping All Customers

**Requirement:** create a one-row-per-customer report with PAID order count, returning only groups with 0 PAID orders. Can `FILTER` replace the status predicate in `ON`?

**Answer (PostgreSQL):**

~~~sql
SELECT
    c.customer_id,
    c.customer_name,
    COUNT(o.order_id) FILTER (
        WHERE o.order_status = 'PAID'
    ) AS paid_count
FROM lab_wh_165_customers AS c
LEFT JOIN lab_wh_165_orders AS o
    ON o.customer_id = c.customer_id
GROUP BY c.customer_id, c.customer_name
HAVING COUNT(o.order_id) FILTER (
    WHERE o.order_status = 'PAID'
) = 0
ORDER BY c.customer_id;
~~~

The result is still **Dũng and Giang**. `LEFT JOIN` keeps all customers, while `FILTER` applies only to the `COUNT` function without removing joined rows from the query. This is a clean option when you need multiple conditional aggregates in the same query.

## 17. Key Takeaway: Choose the Right Filtering Stage

| What do you want to do? | Where to put the condition |
| --- | --- |
| Choose **which orders** are included | `WHERE` before `GROUP BY` |
| Choose **which customers/groups** meet count or total thresholds | `HAVING` after `GROUP BY` |
| Keep all left-side rows of `LEFT JOIN`, restricting only matched right-side rows | Appropriate condition in `ON` |
| Count multiple statuses **within the same group** | `CASE` inside aggregate functions, or `FILTER` where supported |
| Filter by **computed aggregate column names** at a new query level | CTE/subquery, then `WHERE` in the outer query |

Two questions to ask before writing SQL:

1. **"Which rows should enter the aggregation?"** — This is the job of `WHERE` or appropriate join predicates.
2. **"Which groups meet the criteria after aggregation?"** — This is the job of `HAVING`.

Clearly separating **pre-group filtering** from **post-group filtering** helps you avoid putting `COUNT(*)` in `WHERE`, confusing PAID order counts with total order counts, or accidentally dropping customers without orders in `LEFT JOIN` reports. That is the foundation for writing aggregation queries that are business-accurate and easy to verify.
