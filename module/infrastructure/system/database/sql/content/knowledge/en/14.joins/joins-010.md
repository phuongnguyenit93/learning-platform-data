# USING, NATURAL JOIN, and Risks When Schemas Change

In SQL, a **JOIN** connects rows from two data sources based on a matching condition. The most common form is **JOIN ... ON**, where we explicitly specify which two columns must be equal. Additionally, many DBMSs support **JOIN ... USING** and **NATURAL JOIN**. These two forms can be more concise, especially when tables share identically named key columns, yet they differ in **output columns** and in their degree of **dependency on the schema**.

For example, if both **customers** and **orders** have a **customer_id** column, **JOIN ... USING (customer_id)** clearly states that the two tables join on customer ID. By contrast, **NATURAL JOIN** automatically finds **every column with the same name** in both sources and turns them into equality conditions. That sounds convenient, yet it can cause subtle bugs: **merely adding a new column with the same name to both tables can silently alter a NATURAL JOIN's condition even though the SQL query did not change**.

This lesson belongs to the **Table Joins** chapter of the **Database SQL** module. Main examples run on **PostgreSQL 15 or later**, using temporary tables so they can be studied standalone. Dialect differences—particularly for **MySQL, SQLite, Oracle, and SQL Server**—are covered near the end.

## 1. Lesson Objectives

After this lesson, you will be able to:

1. Distinguish **ON**, **USING**, and **NATURAL JOIN** in terms of join conditions and returned columns.
2. Write **INNER, LEFT, RIGHT, and FULL JOIN ... USING** when columns share the same name.
3. Understand why **SELECT \*** can return different columns between **ON** and **USING**.
4. Understand the value of the coalesced key column in **OUTER JOIN ... USING**, including unmatched rows.
5. Recognize how **NULL**, one-to-many relationships, and **WHERE** conditions affect result row counts.
6. Explain the **NATURAL JOIN** mechanism and demonstrate the risk when **ALTER TABLE** introduces a new shared column name.
7. Replace NATURAL JOIN with **JOIN ... USING (explicit key list)** or **JOIN ... ON** to protect query semantics.
8. Choose JOIN styles that remain controllable and maintainable when schemas evolve or queries move across DBMSs.

## 2. Recap: JOIN Produces Row Pairs Satisfying a Condition

Suppose the **customers** table stores customers and the **orders** table stores orders. A customer can place multiple orders; there may also be customers who have not placed any orders yet. The linking key is **customer_id**.

~~~text
customers                         orders
---------                         ------
customer_id   (PK) ◄───────────── customer_id
customer_name                       order_id (PK)
region                              order_status
                                    amount_vnd

One customer ──────── can have many orders
~~~

With **INNER JOIN**, only row pairs satisfying the join condition are kept:

~~~sql
SELECT
    c.customer_id,
    c.customer_name,
    o.order_id
FROM customers AS c
INNER JOIN orders AS o
    ON c.customer_id = o.customer_id;
~~~

The condition after **ON** is:

~~~sql
c.customer_id = o.customer_id
~~~

This is an explicit comparison between two columns, independent of whether the two columns share the same name. If the orders table used **buyer_id** instead of customer_id, we could still write **ON c.customer_id = o.buyer_id**.

Meanwhile, the syntax:

~~~sql
INNER JOIN orders AS o USING (customer_id)
~~~

applies only when **both JOIN sources have a column named customer_id**. USING lists identically named columns to compare for equality when joining.

**NATURAL JOIN** is even shorter:

~~~sql
NATURAL JOIN orders AS o
~~~

yet it **does not list join columns**. SQL chooses the list automatically based on **existing column names** in both sources. Therefore, NATURAL JOIN is safe only when that automatic selection is genuinely what you accept, even after future schema changes.

## 3. Preparing a Self-Contained Practice Dataset

Create two temporary tables **join_demo_customers** and **join_demo_orders** in PostgreSQL. To demonstrate the different JOIN types, the orders table intentionally contains an order with a non-existent customer_id and an order with a NULL customer_id. For that reason, the sample dataset **omits FOREIGN KEY** constraints. In real systems, foreign keys are normally used to enforce this relationship.

~~~sql
CREATE TEMP TABLE join_demo_customers (
    customer_id   INTEGER PRIMARY KEY,
    customer_name TEXT NOT NULL,
    region        TEXT NOT NULL
);

CREATE TEMP TABLE join_demo_orders (
    order_id     INTEGER PRIMARY KEY,
    customer_id  INTEGER,
    order_status TEXT NOT NULL,
    amount_vnd   NUMERIC(12, 2) NOT NULL
);

INSERT INTO join_demo_customers
    (customer_id, customer_name, region)
VALUES
    (1, 'An',   'Bac'),
    (2, 'Binh', 'Nam'),
    (3, 'Chi',  'Trung'),
    (4, 'Dung', 'Bac');

INSERT INTO join_demo_orders
    (order_id, customer_id, order_status, amount_vnd)
VALUES
    (101, 1,    'paid',    500000),
    (102, 1,    'pending', 200000),
    (103, 2,    'paid',    300000),
    (104, 99,   'paid',    400000),
    (105, NULL, 'pending', 100000);
~~~

Inspect the data:

~~~sql
SELECT * FROM join_demo_customers ORDER BY customer_id;
SELECT * FROM join_demo_orders ORDER BY order_id;
~~~

The customers table has **4 rows**; the orders table has **5 rows**. The data intentionally sets up these cases:

- Customer **1** has **two** orders: 101 and 102.
- Customer **2** has **one** order: 103.
- Customers **3** and **4** have no orders yet.
- Order **104** references customer_id **99**, which has no matching customer.
- Order **105** has customer_id **NULL**, meaning no customer ID is available to join.

> Temporary tables exist only for the current connection session. If you need to re-run CREATE TEMP TABLE in the same session, drop this lesson's temp tables individually or open a new session; never drop real system tables.

## 4. INNER JOIN: Comparing ON vs. USING

### 4.1. Writing with ON

~~~sql
SELECT
    c.customer_id,
    c.customer_name,
    o.order_id,
    o.amount_vnd
FROM join_demo_customers AS c
INNER JOIN join_demo_orders AS o
    ON c.customer_id = o.customer_id
ORDER BY o.order_id;
~~~

Result:

| customer_id | customer_name | order_id | amount_vnd |
| ---: | --- | ---: | ---: |
| 1 | An | 101 | 500000 |
| 1 | An | 102 | 200000 |
| 2 | Binh | 103 | 300000 |

Only three orders—**101, 102, 103**—match a customer. INNER JOIN drops the two orders lacking a corresponding customer record, as well as customers without orders.

### 4.2. Writing with USING

~~~sql
SELECT
    customer_id,
    c.customer_name,
    o.order_id,
    o.amount_vnd
FROM join_demo_customers AS c
INNER JOIN join_demo_orders AS o
    USING (customer_id)
ORDER BY o.order_id;
~~~

The result is **identical to the ON query above**. USING states: "join the two sources on **the identically named columns customer_id**".

In PostgreSQL, when using USING, you can reference **customer_id** without an alias because the column has been coalesced in the **JOIN output**. For the remaining uniquely named columns, you can still use aliases **c.** and **o.** to keep the query readable.

### 4.3. Difference When Using SELECT *

Try selecting **all columns** with ON:

~~~sql
SELECT *
FROM join_demo_customers AS c
JOIN join_demo_orders AS o
    ON c.customer_id = o.customer_id
ORDER BY o.order_id;
~~~

The output column list on the sample tables is:

~~~text
customer_id | customer_name | region |
order_id | customer_id | order_status | amount_vnd
~~~

There are **two columns named customer_id**: one from customers and one from orders. They hold equal values in matched rows, yet remain **two separate columns in the ON + SELECT \* output**.

With USING:

~~~sql
SELECT *
FROM join_demo_customers AS c
JOIN join_demo_orders AS o
    USING (customer_id)
ORDER BY o.order_id;
~~~

The output column list becomes:

~~~text
customer_id | customer_name | region |
order_id | order_status | amount_vnd
~~~

**customer_id appears only once** in the SELECT * result.

Under PostgreSQL's rule for JOIN USING, the general column order for SELECT * is:

1. Columns listed in **USING**, in the order listed.
2. Remaining columns from the **left** source.
3. Remaining columns from the **right** source.

In this example, customer_id moves to the front; customers' own columns follow, and then orders' own columns.

**Note:** collapsing columns in the JOIN result does not mean the database deletes or merges the two physical columns in the underlying tables. Only the **shape of the JOIN result** is projected differently.

### 4.4. When to Use ON Instead of USING

USING only fits when join columns on both sides share **the exact same name** and require **equality**. ON is more flexible:

~~~sql
-- If the orders side names it buyer_id:
FROM customers AS c
JOIN orders AS o
    ON c.customer_id = o.buyer_id
~~~

ON also allows additional predicates:

~~~sql
FROM join_demo_customers AS c
JOIN join_demo_orders AS o
    ON c.customer_id = o.customer_id
   AND o.order_status = 'paid'
~~~

This joins on customer_id **and** considers only orders with status 'paid'. For **INNER JOIN**, you could write USING(customer_id) and filter in WHERE, yet for **OUTER JOIN**, ON vs. WHERE placement can change result row counts; we examine that next.

## 5. USING with Multiple Key Columns

USING accepts a list of multiple identically named columns:

~~~sql
USING (customer_id, fiscal_year)
~~~

Two rows match only if **customer_id is equal and fiscal_year is equal**. This is how you join on a **composite key**.

Standalone CTE example:

~~~sql
WITH targets(customer_id, fiscal_year, target_vnd) AS (
    VALUES
        (1, 2025, 2000000),
        (1, 2026, 3000000),
        (2, 2026, 1500000)
),
actuals(customer_id, fiscal_year, actual_vnd) AS (
    VALUES
        (1, 2026, 2500000),
        (2, 2026, 1800000),
        (2, 2025,  900000)
)
SELECT
    customer_id,
    fiscal_year,
    target_vnd,
    actual_vnd
FROM targets
JOIN actuals USING (customer_id, fiscal_year)
ORDER BY customer_id, fiscal_year;
~~~

The result has only **two pairs**:

| customer_id | fiscal_year | target_vnd | actual_vnd |
| ---: | ---: | ---: | ---: |
| 1 | 2026 | 3000000 | 2500000 |
| 2 | 2026 | 1500000 | 1800000 |

If you wrote only USING(customer_id), data from **different years** would cross-join between a customer's targets and actuals, yielding wrong results. The USING list must include **all components identifying the relationship**.

For composite keys, USING corresponds in matching condition to:

~~~sql
ON targets.customer_id = actuals.customer_id
AND targets.fiscal_year = actuals.fiscal_year
~~~

Even if both tables share another column name such as **updated_at**, **USING(customer_id, fiscal_year) does not automatically add updated_at to the join condition**. This is a huge maintainability advantage over NATURAL JOIN.

## 6. LEFT JOIN ... USING: Keeping All Left-Side Rows

**LEFT JOIN** preserves every row from the left source, even when no matching row exists on the right source. On our sample tables, placing customers on the left:

~~~sql
SELECT
    customer_id,
    c.customer_name,
    o.order_id,
    o.order_status
FROM join_demo_customers AS c
LEFT JOIN join_demo_orders AS o
    USING (customer_id)
ORDER BY customer_id, o.order_id NULLS LAST;
~~~

Result:

| customer_id | customer_name | order_id | order_status |
| ---: | --- | ---: | --- |
| 1 | An | 101 | paid |
| 1 | An | 102 | pending |
| 2 | Binh | 103 | paid |
| 3 | Chi | NULL | NULL |
| 4 | Dung | NULL | NULL |

Orders 104 and 105 do not appear because **orders is the right table** and they fail to match any left-side customer. Customers 3 and 4 remain present with NULL in columns coming from orders.

### 6.1. Counting Orders Accurately with LEFT JOIN

~~~sql
SELECT
    customer_id,
    c.customer_name,
    COUNT(o.order_id) AS order_count,
    COALESCE(SUM(o.amount_vnd), 0) AS total_vnd
FROM join_demo_customers AS c
LEFT JOIN join_demo_orders AS o
    USING (customer_id)
GROUP BY customer_id, c.customer_name
ORDER BY customer_id;
~~~

Result:

| customer_id | customer_name | order_count | total_vnd |
| ---: | --- | ---: | ---: |
| 1 | An | 2 | 700000 |
| 2 | Binh | 1 | 300000 |
| 3 | Chi | 0 | 0 |
| 4 | Dung | 0 | 0 |

**COUNT(o.order_id)** counts actually matched orders. If changed to **COUNT(*)**, customers 3 and 4 would each be counted as **1** because LEFT JOIN emits a padded row with NULL on the orders side. **COALESCE(SUM(...), 0)** turns the NULL sum of zero-order groups into 0 per reporting convention.

Using USING does not alter **one-to-many** cardinality: customer 1 appears twice in detail output because customer 1 has two orders. Do not arbitrarily add DISTINCT to hide increased row counts; determine whether those are valid orders or a join bug.

### 6.2. Difference Between Filtering in ON vs. Filtering in WHERE

Requirement: **"Get all customers, with their paid orders if any."**

Written with LEFT JOIN ON:

~~~sql
SELECT c.customer_id, c.customer_name, o.order_id, o.order_status
FROM join_demo_customers AS c
LEFT JOIN join_demo_orders AS o
    ON c.customer_id = o.customer_id
   AND o.order_status = 'paid'
ORDER BY c.customer_id, o.order_id NULLS LAST;
~~~

The result keeps all **4 customers**: customer 1 has order 101; customer 2 has order 103; customers 3 and 4 have NULL order columns.

A visually similar query with a different meaning:

~~~sql
SELECT c.customer_id, c.customer_name, o.order_id, o.order_status
FROM join_demo_customers AS c
LEFT JOIN join_demo_orders AS o
    USING (customer_id)
WHERE o.order_status = 'paid'
ORDER BY c.customer_id, o.order_id;
~~~

Only customers **1 and 2** remain. **WHERE** eliminates rows with NULL `o.order_status`, dropping customers without paid orders. When the entire left side must be preserved, put the condition in the right place or structure the query clearly.

**Key point:** USING specifies **which keys must be equal**; ON can simultaneously hold extra predicates applied only during matching. Moving predicates from ON to WHERE does not preserve OUTER JOIN semantics in general.

## 7. RIGHT and FULL JOIN ... USING: The Coalesced Key Column

With **RIGHT JOIN**, SQL keeps all orders on the right side, even without a matching customer:

~~~sql
SELECT
    customer_id,
    c.customer_name,
    o.order_id
FROM join_demo_customers AS c
RIGHT JOIN join_demo_orders AS o
    USING (customer_id)
ORDER BY o.order_id;
~~~

The result includes all **5 orders**:

| customer_id | customer_name | order_id |
| ---: | --- | ---: |
| 1 | An | 101 |
| 1 | An | 102 |
| 2 | Binh | 103 |
| 99 | NULL | 104 |
| NULL | NULL | 105 |

Notice order **104**: **USING's coalesced customer_id column is 99**, even though there is no matching customer. That value comes from **orders**, the side preserved by RIGHT JOIN.

### 7.1. FULL JOIN Keeps Both Sides

~~~sql
SELECT
    customer_id,
    c.customer_id AS id_in_customers,
    o.customer_id AS id_in_orders,
    c.customer_name,
    o.order_id
FROM join_demo_customers AS c
FULL JOIN join_demo_orders AS o
    USING (customer_id)
ORDER BY customer_id NULLS LAST, o.order_id NULLS LAST;
~~~

Summary result:

| customer_id (USING) | id_in_customers | id_in_orders | customer_name | order_id |
| ---: | ---: | ---: | --- | ---: |
| 1 | 1 | 1 | An | 101 |
| 1 | 1 | 1 | An | 102 |
| 2 | 2 | 2 | Binh | 103 |
| 3 | 3 | NULL | Chi | NULL |
| 4 | 4 | NULL | Dung | NULL |
| 99 | NULL | 99 | NULL | 104 |
| NULL | NULL | NULL | NULL | 105 |

**FULL JOIN has 7 rows**: three matched pairs, two customers without orders, and two orders without valid customers.

In PostgreSQL, the **unqualified customer_id column** from JOIN USING represents the **coalesced value** from both sides. For FULL JOIN, you can picture it like:

~~~sql
COALESCE(c.customer_id, o.customer_id)
~~~

For rows having only customer 3 or 4, the coalesced value comes from customers. For order 104, it takes 99 from orders. For order 105, neither side has a defined customer_id, so the result stays NULL.

**Important when refactoring SQL:** do not carelessly replace the coalesced key column with **c.customer_id** in a FULL/RIGHT JOIN output, or you will lose the key values of rows present only on the right side.

### 7.2. Can Shared Columns in USING Still Be Accessed Individually?

In PostgreSQL, the example above can read both **c.customer_id** and **o.customer_id** using qualified names, as well as the coalesced **customer_id**. Yet with **SELECT \*** on a JOIN USING result, each column in the USING list appears **only once**.

If you need both **source values** for data auditing, list them explicitly as in the FULL JOIN query. If you only need one unified key for reporting, the coalesced value is usually cleaner.

Some dialects, such as Oracle, impose specific restrictions on **qualifying** columns listed in USING. Do not rely on PostgreSQL's aliasing behavior to assume every engine allows the same reference style.

## 8. NULL in USING and ON

**USING(customer_id)** is equivalent to standard equality between the two customer_id columns. It **does not treat NULL = NULL as TRUE**.

Example where both sources contain a row with a NULL key:

~~~sql
WITH left_side(k, left_label) AS (
    VALUES
        (1, 'L1'::TEXT),
        (NULL::INTEGER, 'L-missing'::TEXT)
),
right_side(k, right_label) AS (
    VALUES
        (1, 'R1'::TEXT),
        (NULL::INTEGER, 'R-missing'::TEXT)
)
SELECT
    k,
    l.left_label,
    r.right_label
FROM left_side AS l
FULL JOIN right_side AS r
    USING (k)
ORDER BY k NULLS LAST, l.left_label NULLS LAST;
~~~

The result has **3 rows**:

| k | left_label | right_label |
| --- | --- | --- |
| 1 | L1 | R1 |
| NULL | L-missing | NULL |
| NULL | NULL | R-missing |

Two rows with NULL `k` **do not match each other**; FULL JOIN keeps each row on its own side.

If the business **intentionally treats two NULL values as a matching key**, PostgreSQL supports:

~~~sql
ON l.k IS NOT DISTINCT FROM r.k
~~~

Then two rows with NULL keys can match. This is **not** what USING generates. Never treat two NULLs as the same customer if NULL merely indicates an **unidentified customer ID**.

**Warning:** if both tables have many NULL-key rows, joining with **IS NOT DISTINCT FROM** can produce **many row pairs** equal to the product of NULL counts on both sides. Turning NULL into a join key must be evaluated very carefully.

## 9. NATURAL JOIN Automatically Picks All Identically Named Columns

**NATURAL JOIN** automatically detects columns sharing **identical names across both sources**, and uses them as equality conditions. Conceptually:

~~~text
A NATURAL JOIN B
    ≈
A JOIN B USING (all shared column names of A and B)
~~~

The set of shared columns is determined from **the schema at query parse time**, not from a fixed key list written in the SQL query.

In our initial practice dataset:

~~~text
join_demo_customers:
    customer_id, customer_name, region

join_demo_orders:
    order_id, customer_id, order_status, amount_vnd

Shared column by name:
    customer_id
~~~

Thus, initially these two queries have the exact same join condition:

~~~sql
SELECT customer_id, customer_name, order_id
FROM join_demo_customers
NATURAL JOIN join_demo_orders
ORDER BY order_id;
~~~

~~~sql
SELECT customer_id, customer_name, order_id
FROM join_demo_customers
JOIN join_demo_orders USING (customer_id)
ORDER BY order_id;
~~~

Both return orders **101, 102, 103**. Yet this equivalence **only holds because the two tables currently share just one column name**.

### 9.1. NATURAL INNER, LEFT, RIGHT, and FULL

In systems that support them, you can write variants like:

~~~sql
-- PostgreSQL:
SELECT * FROM join_demo_customers NATURAL JOIN join_demo_orders;
SELECT * FROM join_demo_customers NATURAL LEFT JOIN join_demo_orders;
SELECT * FROM join_demo_customers NATURAL FULL JOIN join_demo_orders;
~~~

**NATURAL JOIN** without LEFT/RIGHT/FULL is interpreted as **NATURAL INNER JOIN**. The **NATURAL** modifier only specifies how join columns are chosen; **INNER/LEFT/RIGHT/FULL** still controls which unmatched rows are kept.

Do not write **NATURAL JOIN ... ON** or **NATURAL JOIN ... USING** to add keys: those syntax forms are **mutually exclusive** ways to specify join conditions, not parts combined together.

### 9.2. NATURAL JOIN Can Join on Non-Key Columns

Matching names **do not guarantee matching meanings**. For instance, suppose both customers and orders have a **region** column:

- **customers.region** may be the customer's registered region.
- **orders.region** may be the order's shipping region.

With NATURAL JOIN, SQL would require **both customer_id equal AND region equal**, even though a customer is allowed to ship an order to another region. Valid data could silently disappear from reports.

**USING(customer_id)** or **ON c.customer_id = o.customer_id** states the exact customer–order relationship without dragging in `region` merely due to a naming collision.

## 10. ALTER TABLE Experiment: NATURAL JOIN Silently Changes Meaning

This is the centerpiece scenario of the lesson. To avoid altering the two main temp tables used by other examples, we create **a separate pair of tables**.

### 10.1. Initial Schema

~~~sql
CREATE TEMP TABLE natural_demo_customers (
    customer_id   INTEGER PRIMARY KEY,
    customer_name TEXT NOT NULL
);

CREATE TEMP TABLE natural_demo_orders (
    order_id    INTEGER PRIMARY KEY,
    customer_id INTEGER NOT NULL,
    amount_vnd  NUMERIC(12, 2) NOT NULL
);

INSERT INTO natural_demo_customers
    (customer_id, customer_name)
VALUES
    (1, 'An'),
    (2, 'Binh');

INSERT INTO natural_demo_orders
    (order_id, customer_id, amount_vnd)
VALUES
    (201, 1, 100000),
    (202, 1, 200000),
    (203, 2, 300000);
~~~

Before any schema change, only **customer_id** is a shared column:

~~~sql
SELECT
    customer_id,
    customer_name,
    order_id,
    amount_vnd
FROM natural_demo_customers
NATURAL JOIN natural_demo_orders
ORDER BY order_id;
~~~

Result:

| customer_id | customer_name | order_id | amount_vnd |
| ---: | --- | ---: | ---: |
| 1 | An | 201 | 100000 |
| 1 | An | 202 | 200000 |
| 2 | Binh | 203 | 300000 |

So far, NATURAL JOIN looks super convenient and accurate.

### 10.2. A Seemingly Unrelated Schema Change

Suppose the development team wants to store a temporary metric for **a customer's expected transaction value**, and accidentally names it **amount_vnd**, colliding with the actual order amount column in orders:

~~~sql
ALTER TABLE natural_demo_customers
ADD COLUMN amount_vnd NUMERIC(12, 2);
~~~

The newly added column has no values for the two existing customers yet, so both default to **NULL**. Not a single order row changed, and the NATURAL JOIN query **did not change by a single character**.

Yet now the two tables have **two columns with matching names**:

~~~text
natural_demo_customers:
    customer_id, customer_name, amount_vnd

natural_demo_orders:
    order_id, customer_id, amount_vnd

New shared columns:
    customer_id, amount_vnd
~~~

Re-running the exact same NATURAL JOIN query:

~~~sql
SELECT
    customer_id,
    customer_name,
    order_id,
    amount_vnd
FROM natural_demo_customers
NATURAL JOIN natural_demo_orders
ORDER BY order_id;
~~~

**The result is now 0 rows.** Because NATURAL JOIN is now equivalent to:

~~~sql
SELECT
    c.customer_id,
    c.customer_name,
    o.order_id,
    o.amount_vnd
FROM natural_demo_customers AS c
JOIN natural_demo_orders AS o
    ON c.customer_id = o.customer_id
   AND c.amount_vnd = o.amount_vnd
ORDER BY o.order_id;
~~~

In customers, `c.amount_vnd` is NULL; comparisons **NULL = 100000**, **NULL = 200000**, and **NULL = 300000** all evaluate to UNKNOWN, so INNER JOIN keeps zero pairs. The result silently changed from **3 orders** to **0 orders**, even though order data and query intent never changed.

**This is the schema evolution / schema drift risk of NATURAL JOIN:** the set of join columns is re-derived from all current column names every time the query is parsed.

### 10.3. USING and ON Stay Stable After ALTER TABLE

Run queries that specify the key explicitly:

~~~sql
SELECT
    customer_id,
    c.customer_name,
    o.order_id,
    o.amount_vnd
FROM natural_demo_customers AS c
JOIN natural_demo_orders AS o
    USING (customer_id)
ORDER BY o.order_id;
~~~

The result **is still 201, 202, 203**. USING requires only customer_id to match; the new amount_vnd column is not automatically added to the condition.

Likewise, the following JOIN ON query does not change meaning:

~~~sql
SELECT
    c.customer_id,
    c.customer_name,
    o.order_id,
    o.amount_vnd
FROM natural_demo_customers AS c
JOIN natural_demo_orders AS o
    ON c.customer_id = o.customer_id
ORDER BY o.order_id;
~~~

If you run `SELECT *` after both tables have **amount_vnd**, JOIN USING will **keep both amount_vnd columns not listed in USING**, potentially causing duplicate output column names. Therefore, **JOIN USING protects the join condition, yet does not automatically protect `SELECT *` structure**. The durable choice is **explicitly listing output columns, with aliases where needed**.

### 10.4. Patching Data Temporarily Is Not a Design Fix

If you update `c.amount_vnd = 100000` for customer 1:

~~~sql
UPDATE natural_demo_customers
SET amount_vnd = 100000
WHERE customer_id = 1;
~~~

NATURAL JOIN might start returning order **201**, yet order **202** is still excluded because order 202's amount_vnd is 200000. That is no way to fix the query, because **a customer's expected value and each order's amount are two different concepts** that merely happened to share a column name.

The right fix is replacing NATURAL JOIN with an explicit key condition such as **USING(customer_id)** or **ON c.customer_id = o.customer_id**, and naming columns semantically to reduce ambiguity.

## 11. NATURAL JOIN When No Column Names Match: Cartesian Product Risk

Another situation occurs when two tables **share no column names**. Then NATURAL JOIN has an **empty list of join conditions**, and in PostgreSQL, **NATURAL INNER JOIN** behaves like **CROSS JOIN**.

Standalone CTE example:

~~~sql
WITH colors(color) AS (
    VALUES ('red'::TEXT), ('blue'::TEXT)
),
shapes(shape) AS (
    VALUES ('circle'::TEXT),
           ('square'::TEXT),
           ('triangle'::TEXT)
)
SELECT color, shape
FROM colors
NATURAL JOIN shapes
ORDER BY color, shape;
~~~

The two sources have **2 colors** and **3 shapes** with no shared column names. The result has **2 × 3 = 6 rows**:

~~~text
blue  circle
blue  square
blue  triangle
red   circle
red   square
red   triangle
~~~

The query runs without error, yet can multiply rows massively if both tables are large. Worse, if a column with the same name is ever added to both sides later, that exact NATURAL JOIN **suddenly starts filtering on the new column**, shrinking or emptying the result.

**NATURAL JOIN does not guarantee a valid linking key exists.** It relies solely on **matching column names**; when none match, the join has no pair-filtering condition at all.

## 12. NATURAL JOIN Can Also Alter SELECT * Output Structure

When a new shared column appears on both sides, not only the **join condition** but also the **output column list** can change.

Before adding amount_vnd to natural_demo_customers:

~~~text
SELECT * FROM natural_demo_customers NATURAL JOIN natural_demo_orders

customer_id | customer_name | order_id | amount_vnd
~~~

After adding amount_vnd to customers, that column becomes a **shared column of NATURAL JOIN** and gets coalesced in the result:

~~~text
customer_id | amount_vnd | customer_name | order_id
~~~

In PostgreSQL, shared columns move to the front per NATURAL JOIN rules, followed by each source's remaining columns. This can **change column positions**, row counts, and even the meaning of a column name read by an application.

Applications can break if they:

- Read columns by **ordinal position** instead of name.
- Use SELECT * to export CSV files expecting a fixed layout.
- Map results directly into DTOs or positional data structures.
- Use NATURAL JOIN inside a **VIEW**, report, or intermediate table query.
- Rely on column names without controlling colliding names.

**Practical conclusion:** avoid combining **NATURAL JOIN + SELECT \*** in critical queries. When a query serves as a data contract with an application, pin down **the JOIN keys and SELECT columns** explicitly with meaningful aliases.

## 13. Risks When Two Tables Share a Column Name with Different Meanings

Not every shared column name is a linking key. Several names commonly repeat across many tables:

| Column name | Example meaning in table A | Example meaning in table B | Risk with NATURAL JOIN |
| --- | --- | --- | --- |
| **status** | Customer status | Order status | Matches only when both statuses happen to be identical |
| **created_at** | Customer creation timestamp | Order creation timestamp | Almost never matches, even when customer ID matches |
| **region** | Customer registered region | Shipping region | Drops orders shipped outside registered region |
| **amount_vnd** | Customer limit or expected value | Order amount | Monetary comparison makes no relational sense |
| **source** | Customer acquisition channel | Order placement channel | Drops orders from another channel |
| **id** | Customer ID | Order ID | Joins two IDs from completely different identity domains |
| **updated_at** | Profile last updated | Order last updated | Results fluctuate with operational updates |

In particular, generic names like **id** or **status** appear easily in many tables. Using NATURAL JOIN between such tables does not make the system infer foreign keys. SQL does not read business intent from PRIMARY KEY/FOREIGN KEY metadata to decide NATURAL JOIN; it inspects **matching column names**.

When a shared column name has incompatible data types across tables, the DBMS may raise a **type/operator error** instead of returning results. Adding a column can trigger either an **explicit error** or a **silent result change**; both are maintenance hazards.

## 14. What Risks Does USING Still Have When Schemas Change?

**USING is safer than NATURAL JOIN for key selection** because the key list is written explicitly. However, USING does not eliminate every schema evolution risk:

1. If you **rename or drop** a column listed in USING, the query fails because the declared key is missing.
2. If you change a key's **data type** or comparison rules, the JOIN can fail or produce different matches.
3. If you add a colliding column **not listed in USING**, the join condition stays unchanged, yet **SELECT \*** may output two columns with the same name.
4. If keys are meant to match yet contain **NULL**, ordinary equality still does not match two NULLs.
5. With **LEFT/RIGHT/FULL JOIN**, you must understand coalesced columns so you do not read a value from only one side by mistake.
6. In **multi-table JOINs**, an unqualified shared column in SELECT can be ambiguous if it is not coalesced or lacks clear scope.

Example after both `natural_demo_*` tables have `amount_vnd`:

~~~sql
-- Join key remains strictly customer_id.
SELECT
    customer_id,
    c.customer_name,
    c.amount_vnd AS expected_amount_vnd,
    o.amount_vnd AS order_amount_vnd
FROM natural_demo_customers AS c
JOIN natural_demo_orders AS o
    USING (customer_id)
ORDER BY o.order_id;
~~~

This keeps **two semantically distinct values** in two clearly aliased output columns. Writing only SELECT * or unqualified `SELECT amount_vnd` risks duplicate or ambiguous columns.

For critical reports, **JOIN ON with explicit conditions and an explicit SELECT column list** is usually the most readable choice; **JOIN USING** is clean and concise when key names are standardized, whereas **NATURAL JOIN** should be treated with extreme caution.

## 15. Multi-Table JOIN Scenarios

### 15.1. USING Does Not Auto-Join All Shared Columns Across a JOIN Chain

Suppose three tables all have **customer_id**, and the third table also has **region**. To join strictly on customer_id, you can write:

~~~sql
-- Syntax illustration; third_source is a hypothetical table.
SELECT c.customer_id, c.customer_name, o.order_id, t.some_value
FROM customers AS c
JOIN orders AS o USING (customer_id)
JOIN third_source AS t USING (customer_id);
~~~

Each USING states only the key used at that specific JOIN step. `third_source`'s `region` column **is not automatically added to the condition** merely because it shares a name with an earlier source.

Conversely, a NATURAL JOIN in a multi-source chain examines **all shared column names of its two immediate JOIN operands**, one of which may already be the **joined output of several tables**. This makes join conditions even harder to spot by eye in long queries.

### 15.2. Use Aliases and Parentheses to Clarify Structure When Needed

SQL combines multiple JOINs according to deterministic syntactic structure; join order, join type, and ON placement can affect results, especially with OUTER JOINs. A maintainable example:

~~~sql
SELECT
    o.order_id,
    c.customer_name
FROM join_demo_orders AS o
LEFT JOIN join_demo_customers AS c
    ON o.customer_id = c.customer_id
ORDER BY o.order_id;
~~~

Aliases **o** and **c** disambiguate source columns even when names collide. With three or more tables, explicitly writing **ON for each relationship** makes business requirements easier to read and audit than letting NATURAL JOIN guess keys.

### 15.3. Do Not Use DISTINCT to Mask Join Mistakes

A customer can have multiple orders, so a JOIN producing multiple rows is **expected**. If row counts rise unexpectedly:

- Determine whether it is a **valid one-to-many relationship** or missing key columns in the JOIN.
- Check uniqueness of the key on the joined table side.
- Check whether a NATURAL JOIN with no shared columns caused a CROSS JOIN.
- Use **DISTINCT** only when the true goal is **deduplicating rows in the output set**.

DISTINCT can make output look tidy without fixing the broken relationship, while hiding revenue-summing errors caused by duplicated rows.

## 16. Monitoring Schema Changes to Protect JOIN Queries

In projects using migrations, every table alteration should be checked for impact on dependent queries.

### 16.1. Before Altering a Schema, List Columns That Could Collide

In PostgreSQL, you can inspect columns of the two temp tables via `INFORMATION_SCHEMA`:

~~~sql
SELECT
    table_name,
    column_name,
    ordinal_position,
    data_type
FROM information_schema.columns
WHERE table_schema LIKE 'pg_temp_%'
  AND table_name IN ('join_demo_customers', 'join_demo_orders')
ORDER BY table_name, ordinal_position;
~~~

Depending on the session/namespace and connection metadata visibility, locating temp tables may vary. For permanent tables in the **public** schema, adjust the `table_schema` filter to match your project schema.

To list **shared column names** between two known tables in PostgreSQL, you can use a CTE querying `INFORMATION_SCHEMA`:

~~~sql
WITH left_columns AS (
    SELECT column_name
    FROM information_schema.columns
    WHERE table_schema = 'public'
      AND table_name = 'customers'
),
right_columns AS (
    SELECT column_name
    FROM information_schema.columns
    WHERE table_schema = 'public'
      AND table_name = 'orders'
)
SELECT l.column_name
FROM left_columns AS l
JOIN right_columns AS r USING (column_name)
ORDER BY l.column_name;
~~~

This is an **illustrative query for two hypothetical permanent tables in public**. Do not run it as-is to inspect temp tables without updating the schema filter. For NATURAL JOIN queries, a new column appearing in this list can mean an **unintended new JOIN condition**.

### 16.2. Recommended Migration Checklist

1. **Identify active JOIN queries**: application code, VIEWs, reports, ETL jobs, and scheduled queries.
2. **Locate NATURAL JOIN and SELECT \*** in sensitive areas, as they depend heavily on column names and order.
3. **Document expected relationship keys** before and after the change: customer_id, (customer_id, fiscal_year), or other composite keys.
4. **Run queries against the new schema with representative data**: compare matched row counts, unmatched row counts, monetary totals, and output columns.
5. **Replace NATURAL JOIN with USING/ON** if a colliding column does not play a key role.
6. **List SELECT columns explicitly with aliases** so consumers receive a controlled output shape.
7. **Verify foreign keys and unique constraints** if present: they protect data integrity, yet cannot fix a NATURAL JOIN with the wrong condition.

**Do not treat error-free query execution as proof of correct data.** In the Section 10 experiment, NATURAL JOIN stayed syntactically valid yet returned **0 rows instead of 3**, enough to break reports if not cross-checked against source data.

## 17. Differences Across SQL Dialects

| DBMS | JOIN ... USING | NATURAL JOIN | Notes |
| --- | --- | --- | --- |
| **PostgreSQL 15+** | Yes | Yes | USING coalesces shared columns in output; supports INNER/OUTER JOIN and GROUPING/NULL per PostgreSQL rules |
| **MySQL 8.0** | Yes | Yes | Has NATURAL INNER/LEFT/RIGHT variants; watch ordering and coalesced column values in OUTER JOIN |
| **SQLite** | Yes | Yes | Supports USING/NATURAL; FULL/RIGHT JOIN only in newer SQLite versions |
| **Oracle Database** | Yes | Yes | Has specific restrictions on qualifying columns listed in USING; check version syntax |
| **SQL Server** | **Does not support USING syntax** like PostgreSQL | **Does not support NATURAL JOIN** | Use JOIN ... ON with explicit conditions |

### 17.1. PostgreSQL

~~~sql
SELECT customer_id, c.customer_name, o.order_id
FROM join_demo_customers AS c
JOIN join_demo_orders AS o USING (customer_id);
~~~

When you want shared columns to appear once, USING is handy. When you want to preserve both sides and distinguish source columns, list aliased columns explicitly.

### 17.2. MySQL

The same idea in MySQL:

~~~sql
SELECT customer_id, c.customer_name, o.order_id
FROM customers AS c
JOIN orders AS o USING (customer_id);
~~~

MySQL also supports NATURAL JOIN, so the risk of auto-expanding key lists by column name still exists. MySQL has specific rules for **coalesced columns** in USING/NATURAL OUTER JOINs; do not assume the coalesced value always comes from one fixed side.

### 17.3. SQLite

SQLite supports:

~~~sql
SELECT customer_id, c.customer_name, o.order_id
FROM customers AS c
JOIN orders AS o USING (customer_id);
~~~

and NATURAL JOIN, though RIGHT/FULL JOIN support depends on version; RIGHT and FULL OUTER JOIN were added in **SQLite 3.39.0**. When targeting older SQLite versions, check the version before using those OUTER JOIN types.

### 17.4. Oracle Database

Oracle supports **JOIN ... USING** and **NATURAL JOIN**, yet when referencing columns listed in USING, Oracle enforces rules forbidding table-alias qualification in several contexts. Therefore, a PostgreSQL query selecting both **c.customer_id** and **o.customer_id** inside a JOIN USING should not be copied verbatim to Oracle. Use **JOIN ... ON** whenever both source columns are needed.

### 17.5. SQL Server

SQL Server does not support:

~~~sql
-- Invalid in SQL Server:
FROM dbo.customers AS c
JOIN dbo.orders AS o USING (customer_id)
~~~

Replace it with:

~~~sql
SELECT
    c.customer_id,
    c.customer_name,
    o.order_id
FROM dbo.customers AS c
JOIN dbo.orders AS o
    ON c.customer_id = o.customer_id;
~~~

To produce one coalesced key column in a FULL JOIN, explicitly use:

~~~sql
SELECT
    COALESCE(c.customer_id, o.customer_id) AS customer_id,
    c.customer_name,
    o.order_id
FROM dbo.customers AS c
FULL OUTER JOIN dbo.orders AS o
    ON c.customer_id = o.customer_id;
~~~

This style states **both the join condition and output columns clearly**, fitting SQL Server cleanly.

## 18. Choosing ON, USING, or NATURAL JOIN in Projects

| Criterion | JOIN ... ON | JOIN ... USING | NATURAL JOIN |
| --- | --- | --- | --- |
| Explicitly names join columns in SQL | Yes | Yes | **No** |
| Requires matching key column names | No | Yes | Auto-selects all matching column names |
| Joins on non-equality conditions | Yes | Not directly | Not directly |
| Can hold filter predicates in OUTER JOIN matching | Yes | Not inside USING list | Not inside automatic list |
| SELECT * coalesces key columns | No | Yes, for columns in USING | Yes, for all identically named columns |
| Adding a new shared column name can change JOIN condition | No, if ON stays unchanged | No, if USING stays unchanged | **Yes** |
| Can change SELECT * output shape on schema change | Yes | Yes | **Yes, including coalesced column list** |
| Easy to port to SQL Server | Yes | Must rewrite to ON | Must rewrite to ON |
| Control over join-key semantics | High | High when key names are standardized | Low, schema-dependent |

**Selection guidelines:**

- **Use ON** when key names differ, conditions are compound, or you need explicit matching filters in OUTER JOINs.
- **Use USING** when both sources share **the same key names** and the relationship is simple **equality**. Write the full USING list explicitly.
- **Avoid NATURAL JOIN in critical production queries** unless you have a special reason and strict schema governance. Brevity does not offset the risk of a new column silently altering query semantics.
- **List SELECT columns explicitly** in stable data contracts; do not rely on SELECT * over evolving schemas.

## 19. Common Mistakes

| Mistake or misconception | Why it is wrong | Fix |
| --- | --- | --- |
| Thinking USING matches ON for SELECT * column lists | ON keeps both key columns; USING usually merges them into one | Check projection explicitly and add aliases |
| Using USING when key names differ | USING requires identical column names | Use ON with both explicit column names |
| Using USING(customer_id) when the real key is (customer_id, fiscal_year) | Cross-matches data across years | Use USING(customer_id, fiscal_year) |
| Thinking NATURAL JOIN reads FOREIGN KEYs | NATURAL inspects only shared column names | Write keys explicitly with ON/USING |
| Adding region/created_at to both tables breaks NATURAL JOIN | Join condition auto-expands to new shared column | Replace NATURAL with ON/USING |
| NATURAL JOIN with no shared columns returns huge rows | Empty join condition acts as Cartesian product | Identify real keys and use explicit JOIN |
| Reading c.customer_id in RIGHT/FULL JOIN as unified key | Can be NULL for right-only rows | Use USING's coalesced column or COALESCE with ON |
| Expecting NULLs on both sides to match in USING | NULL = NULL is not TRUE | Define NULL rules; consider IS NOT DISTINCT FROM in ON |
| LEFT JOIN followed by WHERE filtering right column | Can drop unmatched left rows | Put condition in ON if all left rows must remain |
| COUNT(*) to count orders after LEFT JOIN | Customers without orders still produce one row | Use `COUNT(o.order_id)` |
| Summing revenue after JOIN without checking 1–N | Rows can multiply | Check keys and aggregation grain |
| Using DISTINCT to hide row multiplication from wrong keys | Output looks neat while relationships remain wrong | Fix the JOIN condition instead of masking with DISTINCT |
| Keeping SELECT * as a data contract | New columns or NATURAL/USING can shift schema | Select explicit columns with clear aliases |
| Copying USING/NATURAL verbatim to SQL Server | SQL Server does not support those two syntaxes | Use `JOIN ... ON` |

## 20. Practice Exercises

Use the temporary tables **join_demo_customers** and **join_demo_orders** from Section 3. Several exercises also use `natural_demo_*` tables from Section 10.

1. Write an INNER JOIN with **ON c.customer_id = o.customer_id**, listing customer_id, customer_name, and order_id. Predict the row count.
2. Rewrite Exercise 1 using **USING(customer_id)**. Compare the results.
3. Run **SELECT \*** with JOIN ON and JOIN USING. Record the output column counts and where customer_id appears.
4. Write **LEFT JOIN USING(customer_id)** from customers to orders. Identify which customers have NULL order_id.
5. After LEFT JOIN, compute **COUNT(o.order_id)** and **COUNT(*)** grouped by customer_id. Why do the two counts differ for customers without orders?
6. Write **RIGHT JOIN USING(customer_id)** to preserve all five orders. Explain the coalesced customer_id value for order 104.
7. Write **FULL JOIN USING(customer_id)**. Classify matched rows, customer-only rows, and order-only rows.
8. Use CTEs with NULL keys on both sides to compare **USING(k)** vs. **ON l.k IS NOT DISTINCT FROM r.k**.
9. Retrieve all customers and their **paid** orders if any, still keeping customers without paid orders. Compare putting `order_status = 'paid'` in ON vs. WHERE.
10. Use two CTEs containing **customer_id** and **fiscal_year**, joining with **USING(customer_id, fiscal_year)**. Then join only on customer_id and observe the wrongly matched year pairs.
11. Run NATURAL JOIN on the initial sample customers/orders tables. How many shared columns exist? How many rows are returned?
12. Create the two `natural_demo_*` tables from Section 10. Record the NATURAL JOIN result **before** adding amount_vnd to customers.
13. Run **ALTER TABLE ... ADD COLUMN amount_vnd** on `natural_demo_customers`, then re-run the exact same NATURAL JOIN. Explain why zero rows are returned.
14. Replace NATURAL JOIN in Exercise 13 with **USING(customer_id)**. Does the result recover to three orders?
15. Compare the column list of `SELECT * NATURAL JOIN` **before and after** adding the identically named `amount_vnd` column.
16. Create two CTEs with completely disjoint column names and run NATURAL JOIN. Predict and explain the resulting row count.
17. Suppose customers has registered region and orders has shipping region. Explain why NATURAL JOIN can drop orders shipped to another region.
18. Write a query using `INFORMATION_SCHEMA` to list shared columns of any two business tables in a practice database.
19. Explain why **JOIN USING** keeps the join condition stable when a non-USING shared column is added, while **SELECT \*** can still change.
20. Translate one USING query and one NATURAL JOIN query to **SQL Server** using ON with explicitly chosen keys.

### Self-Check Questions

**Question 1:** Does JOIN ... USING(customer_id) automatically add an equality condition on `created_at` if both tables happen to have that column?

**Answer:** **No.** USING uses only the columns explicitly listed—namely, `customer_id`.

**Question 2:** Which columns does NATURAL JOIN select automatically?

**Answer:** **Every column sharing the same name between the two JOIN operands at query parse time**, regardless of whether they are business keys.

**Question 3:** When using `SELECT *` with `JOIN ON c.id = o.id`, are the two `id` columns merged automatically?

**Answer:** **No.** ON keeps columns from both sides. USING(id) or NATURAL JOIN coalesces corresponding shared columns in the JOIN projection.

**Question 4:** Does NATURAL JOIN raise an error when no shared column names exist?

**Answer:** Not necessarily. In PostgreSQL, NATURAL INNER JOIN with no shared columns behaves like **CROSS JOIN**, producing all row pairs.

**Question 5:** Why can adding `amount_vnd` to `natural_demo_customers` make a working NATURAL JOIN return 0 rows?

**Answer:** Because NATURAL JOIN automatically adds **c.amount_vnd = o.amount_vnd**. The new column on customers is NULL, so equality comparisons are never TRUE.

**Question 6:** In `RIGHT JOIN USING(customer_id)`, for an order with `customer_id = 99` and no matching customer, is the coalesced `customer_id` column NULL or 99?

**Answer:** **99**, because RIGHT JOIN preserves the orders side and the coalesced key takes the value from the side that has data.

**Question 7:** Do NULLs on both sides of a key in USING automatically match each other?

**Answer:** **No.** Standard equality on NULL evaluates to UNKNOWN. An explicit NULL rule is required if two NULLs should be treated as matching.

**Question 8:** Can `JOIN ... USING` be used verbatim in SQL Server just like in PostgreSQL?

**Answer:** **No.** SQL Server uses `JOIN ... ON` to specify the corresponding join condition.

## 21. Core Takeaways

**JOIN ... USING** explicitly names **identically named columns** used for equality joining, while projecting **one coalesced column** per name in the USING list in the JOIN output. **JOIN ... ON** is more flexible, supporting differently named columns and complex conditions, while `SELECT *` keeps key columns from both sides.

**NATURAL JOIN automatically picks all identically named columns**, ignoring FOREIGN KEY definitions and business meanings. Consequently, a single **ALTER TABLE adding a colliding column name** can change both the JOIN condition and the `SELECT *` structure without changing the SQL text. With no shared columns, NATURAL INNER JOIN can turn into a **CROSS JOIN**; if a new column contains NULL or has a different meaning, the query can silently drop valid rows.

To build SQL resilient to schema evolution, **specify JOIN keys explicitly with ON or USING**, **list output columns with meaningful aliases**, understand **NULL and OUTER JOIN semantics**, and test dependent reports after every migration. Concise syntax is only helpful when it still **accurately expresses the data relationship**.
