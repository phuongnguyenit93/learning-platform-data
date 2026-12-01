# Distinguishing Row-Level Grain from Group-Level Grain

When writing SQL reports, seemingly simple questions — "How many orders does each customer have?", "What is the total amount of each order?", or "What is the monthly revenue?" — can lead to different results if we do not clearly define **what each row in the result represents**.

An `order_lines` table might store **one row per product in an order**; an `orders` table stores **one row per order**; and a `GROUP BY customer_id` report returns **one row per customer**. All three results relate to orders, yet they have different **levels of detail (*grain*)**. If we count orders on data that has been joined with multiple product lines without paying attention to grain, we can accidentally count an order twice.

In **Data Aggregation**, distinguishing **row-level grain** from **group-level grain** is the foundation for writing `GROUP BY` correctly, placing `WHERE` and `HAVING` in the right positions, choosing appropriate aggregate functions, and avoiding data multiplication bugs during `JOIN`s. This lesson explains the concept, uses a self-contained dataset, demonstrates common mistakes, and shows how to preserve the desired grain using subqueries, CTEs, or window functions.

## 1. What is Grain? What Entity Does Each Row Represent?

**Grain (level of detail / data granularity)** describes the meaning of **a single row** in a table or query result. A useful question to ask yourself is:

> "If I point to this single row, what **one thing** does it represent?"

| Grain | One row represents | Example identifying key |
|---|---|---|
| **Order line** (*line-item grain*) | One product in one order | `(order_id, sku)` |
| **Order** (*order grain*) | One order | `order_id` |
| **Customer** (*customer grain*) | One customer | `customer_id` |
| **Customer × status** | One combination of customer and status | `(customer_id, status)` |
| **Month** (*monthly grain*) | One calendar month | `year_month` or month-start date |
| **Customer × month** | One customer in one month | `(customer_id, month_start)` |

Grain is not synonymous with **the number of columns**. A result with 15 columns can still be **one row per customer**. Conversely, a result with only two columns `order_id` and `sku` has **multiple rows per order**.

Nor does grain necessarily match the primary key of the source table. After a `JOIN`, `GROUP BY`, or window function, the number of rows and the meaning of each row can change. Therefore, you must identify the grain at **input, each transformation step, and output**.

### 1.1. Two Common Levels in Reporting

- **Row-level grain:** calculations or conditions applied to each input record. For example, `quantity * unit_price` is the amount for **a single line item**.
- **Group-level grain:** combining multiple rows that share the same grouping key, then computing `SUM`, `COUNT`, `AVG`, `MIN`, `MAX`. For example, `SUM(quantity * unit_price) GROUP BY order_id` is the total amount of **one order**.

The deciding factor is the business question: "Do I want **one row per line item**, **one row per order**, or **one row per customer**?" Answering this question **before writing SQL** helps prevent many subtle bugs.

## 2. Practice Dataset: Customers, Orders, and Order Lines

The examples below use PostgreSQL-compatible SQL syntax. Create the tables in a **dedicated learning database**. Some date-formatting functions in later sections are PostgreSQL-specific; the concepts of grain and `GROUP BY` apply broadly.

### 2.1. Creating the Tables

```sql
CREATE TABLE customers (
    customer_id INTEGER PRIMARY KEY,
    customer_name VARCHAR(80) NOT NULL,
    region VARCHAR(20)
);

CREATE TABLE orders (
    order_id INTEGER PRIMARY KEY,
    customer_id INTEGER NOT NULL REFERENCES customers(customer_id),
    ordered_on DATE NOT NULL,
    status VARCHAR(20) NOT NULL
        CHECK (status IN ('PAID', 'NEW', 'CANCELLED'))
);

CREATE TABLE order_lines (
    order_id INTEGER NOT NULL REFERENCES orders(order_id),
    sku VARCHAR(30) NOT NULL,
    quantity INTEGER NOT NULL CHECK (quantity > 0),
    unit_price NUMERIC(12, 2) NOT NULL CHECK (unit_price >= 0),
    PRIMARY KEY (order_id, sku)
);
```

Relationships between the tables:

```text
customers
  customer_id PK
       | 1
       |
       | N
orders
  order_id PK, customer_id FK
       | 1
       |
       | N
order_lines
  (order_id, sku) PK, order_id FK
```

By definition:

- Each customer can have multiple orders.
- Each order belongs to exactly one customer.
- Each order can have multiple line items.
- In this example, a `sku` appears at most once in the same order because of the composite primary key `(order_id, sku)`.

`unit_price` is the unit price recorded at the time of purchase; `quantity * unit_price` is the value of **one line**. When an order total is needed, all lines belonging to the same `order_id` must be summed.

### 2.2. Loading Static Data

```sql
INSERT INTO customers (customer_id, customer_name, region)
VALUES
    (1, 'An',   'HN'),
    (2, 'Binh', 'HCM'),
    (3, 'Chi',  'HN'),
    (4, 'Dung', NULL);

INSERT INTO orders (order_id, customer_id, ordered_on, status)
VALUES
    (101, 1, DATE '2025-01-10', 'PAID'),
    (102, 1, DATE '2025-01-12', 'NEW'),
    (103, 2, DATE '2025-01-12', 'PAID'),
    (104, 2, DATE '2025-02-01', 'PAID'),
    (105, 3, DATE '2025-02-02', 'CANCELLED');

INSERT INTO order_lines (order_id, sku, quantity, unit_price)
VALUES
    (101, 'BOOK', 2, 100000.00),
    (101, 'PEN',  1,  50000.00),
    (102, 'NOTE', 3, 20000.00),
    (103, 'BOOK', 1, 100000.00),
    (103, 'NOTE', 2,  20000.00),
    (104, 'PEN',  4,  50000.00),
    (105, 'NOTE', 1,  20000.00);
```

We have **4 customers, 5 orders, and 7 line items**. Customer Dung has no orders yet. The grains of the three tables differ right from the start.

Line items and amounts:

| order_id | sku | quantity | unit_price | line_amount |
|---:|---|---:|---:|---:|
| 101 | BOOK | 2 | 100,000 | 200,000 |
| 101 | PEN | 1 | 50,000 | 50,000 |
| 102 | NOTE | 3 | 20,000 | 60,000 |
| 103 | BOOK | 1 | 100,000 | 100,000 |
| 103 | NOTE | 2 | 20,000 | 40,000 |
| 104 | PEN | 4 | 50,000 | 200,000 |
| 105 | NOTE | 1 | 20,000 | 20,000 |

The total value of all lines is **670,000**. This is the total amount from the sample data before applying any policy to exclude `NEW` or `CANCELLED` orders. If only `PAID` orders are counted, the total is **590,000**.

## 3. Row-Level Grain: Computing Without Grouping

The following query reads each line item and calculates its amount:

```sql
SELECT
    order_id,
    sku,
    quantity,
    unit_price,
    quantity * unit_price AS line_amount
FROM order_lines
ORDER BY order_id, sku;
```

The result has **7 rows**, corresponding directly to the 7 line items in the table above. The expression:

```sql
quantity * unit_price
```

is evaluated **independently for each row**. It does not collapse the two lines of order 101 into one row. Adding a computed column with `AS line_amount` does not change the grain.

### 3.1. WHERE is a Row-Level Filter

For example, selecting only lines with a quantity of at least 2:

```sql
SELECT order_id, sku, quantity
FROM order_lines
WHERE quantity >= 2
ORDER BY order_id, sku;
```

Result:

| order_id | sku | quantity |
|---:|---|---:|
| 101 | BOOK | 2 |
| 102 | NOTE | 3 |
| 103 | NOTE | 2 |
| 104 | PEN | 4 |

`WHERE` **excludes certain rows** but does not automatically turn the remaining rows into groups. The result remains at the grain of **one row per retained line item**.

This is a fundamental distinction: `WHERE quantity >= 2` does not mean "select orders with a total quantity of 2 or more." If an order has multiple lines each with quantity 1, the order's total quantity can be 2 or more even though no single line passes the `WHERE` condition.

### 3.2. Selecting Fewer Columns Does Not Change the Grain

```sql
SELECT order_id
FROM order_lines
ORDER BY order_id;
```

The result still has **7 rows**:

```text
101
101
102
103
103
104
105
```

Selecting only `order_id` does not make the result "one row per order." The two lines of order 101 remain two rows. To produce one row per order, you need **grouping**, or `DISTINCT` when you only want to list unique IDs.

```sql
SELECT DISTINCT order_id
FROM order_lines
ORDER BY order_id;
-- 101, 102, 103, 104, 105
```

`DISTINCT` removes duplicate records across **all expressions in the `SELECT` list**; it does not compute totals or solve all grain issues on its own. If you add `sku` to `SELECT DISTINCT order_id, sku`, the result goes back to 7 distinct pairs.

## 4. Group-Level Grain: GROUP BY Turns Multiple Rows into One

To calculate the total amount of **each order**, we group lines that share the same `order_id`:

```sql
SELECT
    order_id,
    SUM(quantity * unit_price) AS order_total
FROM order_lines
GROUP BY order_id
ORDER BY order_id;
```

| order_id | order_total |
|---:|---:|
| 101 | 250000.00 |
| 102 | 60000.00 |
| 103 | 140000.00 |
| 104 | 200000.00 |
| 105 | 20000.00 |

Now the result has only **5 rows**: each row represents **one order**. It is the same 7-row source dataset, but `GROUP BY order_id` has changed the grain from **order line** to **order**.

Breakdown:

```text
Before GROUP BY (7 rows):
101 BOOK  200000 ─┐
101 PEN    50000 ─┴──> 101  250000
102 NOTE   60000 ─────> 102   60000
103 BOOK  100000 ─┐
103 NOTE   40000 ─┴──> 103  140000
104 PEN   200000 ─────> 104  200000
105 NOTE   20000 ─────> 105   20000

After GROUP BY order_id (5 groups):
one row / one order_id
```

### 4.1. GROUP BY Defines the Group Key

For example:

```sql
GROUP BY order_id
```

means all rows with the same `order_id` belong to one group.

If replaced with:

```sql
GROUP BY order_id, sku
```

then each **`(order_id, sku)` pair** is a group. Since the table has a composite primary key on this pair, the result still has **7 groups**, returning to the line-item grain. Adding columns to `GROUP BY` can **make the grain finer**, increasing the number of groups.

Conversely:

```sql
GROUP BY sku
```

merges all rows with the same product code across multiple orders:

```sql
SELECT sku, SUM(quantity * unit_price) AS value_by_sku
FROM order_lines
GROUP BY sku
ORDER BY sku;
```

| sku | value_by_sku |
|---|---:|
| BOOK | 300000.00 |
| NOTE | 120000.00 |
| PEN | 250000.00 |

The result has **3 rows**, at a grain of **one row per SKU**, not per order. The grand total is still **670,000**, but the rows partition the data along an entirely different dimension.

### 4.2. Do Not Arbitrarily Select Columns Outside GROUP BY

Suppose someone writes:

```sql
-- Wrong intent and typically invalid in PostgreSQL:
SELECT order_id, sku, SUM(quantity * unit_price)
FROM order_lines
GROUP BY order_id;
```

An order can have multiple `sku` values. If you only group by `order_id`, SQL does not know **which `sku`** to display on the result row for order 101 (BOOK or PEN?). In PostgreSQL, referencing the ungrouped, unaggregated column `sku` causes an error in this case.

Options:

- Want **one row per order**: select only the grouping keys, aggregated values, and expressions valid under your DBMS's grouping rules.
- Want **one row per line item** alongside the order total: use a **window function** (Section 9).
- Want **each SKU within each order**: add `sku` to `GROUP BY`, accepting the different grain.

Some DBMSs have exceptions based on **functional dependencies** or permissive modes for ungrouped columns. Do not rely on the DBMS picking an arbitrary value for a column outside `GROUP BY` when multiple values are possible.

## 5. Same Data, Multiple Reporting Levels

The desired grain must match how the user asks the question.

### 5.1. One Row per Order

```sql
SELECT
    o.order_id,
    o.customer_id,
    o.status,
    SUM(l.quantity * l.unit_price) AS order_total
FROM orders AS o
JOIN order_lines AS l ON l.order_id = o.order_id
GROUP BY o.order_id, o.customer_id, o.status
ORDER BY o.order_id;
```

The result has **5 rows**. The input after `JOIN` has 7 rows because orders 101 and 103 each have two lines; `GROUP BY` brings it back to the grain of **one row per order**. `customer_id` and `status` are included in the grouping key for explicit display and portability across DBMSs.

### 5.2. One Row per Customer

If you want the total value of all orders per customer, you can group by customer directly after joining the tables:

```sql
SELECT
    c.customer_id,
    c.customer_name,
    COALESCE(SUM(l.quantity * l.unit_price), 0) AS total_amount
FROM customers AS c
LEFT JOIN orders AS o ON o.customer_id = c.customer_id
LEFT JOIN order_lines AS l ON l.order_id = o.order_id
GROUP BY c.customer_id, c.customer_name
ORDER BY c.customer_id;
```

| customer_id | customer_name | total_amount |
|---:|---|---:|
| 1 | An | 310000.00 |
| 2 | Binh | 340000.00 |
| 3 | Chi | 20000.00 |
| 4 | Dung | 0 |

**The result grain is one row per customer**. Dung still appears thanks to `LEFT JOIN` despite having no orders. `SUM(...)` for Dung is `NULL` because there are no order line values; `COALESCE(..., 0)` converts it to 0 **in the report**.

Here summing the amounts directly still works because each `order_lines` row contributes exactly once to one customer, and the two `LEFT JOIN`s have no other many-to-many branch causing row multiplication. However, counting orders directly on that joined result would be wrong; see Section 7.

### 5.3. One Row per Customer × Status Pair

```sql
SELECT
    o.customer_id,
    o.status,
    COUNT(*) AS order_count
FROM orders AS o
GROUP BY o.customer_id, o.status
ORDER BY o.customer_id, o.status;
```

Result:

| customer_id | status | order_count |
|---:|---|---:|
| 1 | NEW | 1 |
| 1 | PAID | 1 |
| 2 | PAID | 2 |
| 3 | CANCELLED | 1 |

Customer An has **two rows** because An has orders in two statuses. This is not a duplicate-customer bug: the query's grain is **each combination of customer and status**. Dung does not appear because Dung has no orders in the `orders` input table.

### 5.4. One Row per Month

In PostgreSQL:

```sql
SELECT
    DATE_TRUNC('month', ordered_on)::DATE AS month_start,
    COUNT(*) AS order_count
FROM orders
GROUP BY DATE_TRUNC('month', ordered_on)::DATE
ORDER BY month_start;
```

| month_start | order_count |
|---|---:|
| 2025-01-01 | 3 |
| 2025-02-01 | 2 |

The result now has **2 rows**, with a grain of **one row per month**. `DATE_TRUNC('month', ...)` maps every date in the same month to the same month-start timestamp; `::DATE` is PostgreSQL's cast syntax. Other DBMSs have different month functions or representations.

Note: if you only group by **month number** (`EXTRACT(MONTH FROM ordered_on)`) when the data spans multiple years, January 2025 and January 2026 will be merged into a single group. You must include the **year** in the grouping key as well, or use a **year-month** representation.

## 6. WHERE vs. HAVING: Filtering Rows vs. Filtering Groups

The two clauses serve **two levels of conditions**:

| Clause | Logical timing | Filter target | Example |
|---|---|---|---|
| **`WHERE`** | Before `GROUP BY` | Input rows | Consider only `PAID` orders |
| **`HAVING`** | After `GROUP BY` | Aggregated groups | Keep only customers with at least 2 `PAID` orders |

### 6.1. Filter Orders First, Then Count by Customer

```sql
SELECT
    o.customer_id,
    COUNT(*) AS paid_order_count
FROM orders AS o
WHERE o.status = 'PAID'
GROUP BY o.customer_id
ORDER BY o.customer_id;
```

Result:

| customer_id | paid_order_count |
|---:|---:|
| 1 | 1 |
| 2 | 2 |

`WHERE` filters out order 102 (`NEW`) and order 105 (`CANCELLED`) **before grouping**. Dung and Chi do not appear in the result because they have no `PAID` rows in the filtered input.

### 6.2. Keep Only Groups with at Least Two PAID Orders

```sql
SELECT
    o.customer_id,
    COUNT(*) AS paid_order_count
FROM orders AS o
WHERE o.status = 'PAID'
GROUP BY o.customer_id
HAVING COUNT(*) >= 2
ORDER BY o.customer_id;
```

The result has only **customer 2 (Binh), 2 orders**. `HAVING COUNT(*) >= 2` evaluates **the number of rows in each group after status filtering**.

Do not write `WHERE COUNT(*) >= 2` to filter groups: `WHERE` runs before `GROUP BY`, before the group's `COUNT(*)` value exists. Use `HAVING`, or compute the aggregate in a CTE and apply `WHERE` outside.

### 6.3. Filtering Partial Data Can Change Measure Semantics

Compare:

```sql
-- A: total amount of lines with quantity >= 2 in each order
SELECT order_id,
       SUM(quantity * unit_price) AS selected_lines_total
FROM order_lines
WHERE quantity >= 2
GROUP BY order_id
ORDER BY order_id;
```

Query A **sums only lines with `quantity >= 2`**. Order 101 retains only the BOOK line (200,000) and loses the PEN line (50,000), so the amount displayed for order 101 is **200,000**, not the order total of **250,000**.

If the requirement is **"select orders whose total item quantity is at least 2, then report the full order total"**, you must group all lines of each order first:

```sql
SELECT
    order_id,
    SUM(quantity) AS total_units,
    SUM(quantity * unit_price) AS order_total
FROM order_lines
GROUP BY order_id
HAVING SUM(quantity) >= 2
ORDER BY order_id;
```

The result includes orders 101 (3 items, 250,000), 102 (3, 60,000), 103 (3, 140,000), and 104 (4, 200,000). Order 105 has a total quantity of 1 and is excluded. This is the difference between:

- **Filtering lines** that have quantity 2 or more.
- **Filtering orders** that have a **total** quantity of 2 or more.

This is not merely a syntax issue: the two queries answer **two different questions**.

## 7. Common Pitfall: JOIN Multiplying Rows Before Aggregation

When joining `orders` (one row per order) with `order_lines` (multiple rows per order), each order is repeated according to its number of line items.

```sql
SELECT
    o.order_id,
    o.customer_id,
    l.sku
FROM orders AS o
JOIN order_lines AS l ON l.order_id = o.order_id
ORDER BY o.order_id, l.sku;
```

The result has **7 rows**, not 5. Order 101 appears **twice** because it has BOOK and PEN; order 103 also appears twice. The grain has shifted to **order line item**.

### 7.1. COUNT(order_id) After a JOIN May Count Lines, Not Orders

Here is a misleading query:

```sql
SELECT
    c.customer_id,
    c.customer_name,
    COUNT(o.order_id) AS wrong_order_count
FROM customers AS c
LEFT JOIN orders AS o ON o.customer_id = c.customer_id
LEFT JOIN order_lines AS l ON l.order_id = o.order_id
GROUP BY c.customer_id, c.customer_name
ORDER BY c.customer_id;
```

| customer_id | customer_name | wrong_order_count |
|---:|---|---:|
| 1 | An | 3 |
| 2 | Binh | 3 |
| 3 | Chi | 1 |
| 4 | Dung | 0 |

These are **not the customers' actual order counts**:

- An has **2 orders** (101, 102), but the total number of line items across both orders is **3**.
- Binh has **2 orders** (103, 104), but the total number of line items is **3**.
- Chi has 1 order with 1 line.
- Dung has no orders; `COUNT(o.order_id)` returns 0 because the `LEFT JOIN` extension row has `o.order_id = NULL`.

After the `JOIN`, `COUNT(o.order_id)` counts **the number of joined rows where `order_id` is not `NULL`**, rather than guaranteeing each order is counted once.

### 7.2. COUNT(DISTINCT ...) Handles Counting Unique Keys

If the goal is solely to count distinct orders after a join, you can write:

```sql
SELECT
    c.customer_id,
    c.customer_name,
    COUNT(DISTINCT o.order_id) AS order_count
FROM customers AS c
LEFT JOIN orders AS o ON o.customer_id = c.customer_id
LEFT JOIN order_lines AS l ON l.order_id = o.order_id
GROUP BY c.customer_id, c.customer_name
ORDER BY c.customer_id;
```

| customer_id | customer_name | order_count |
|---:|---|---:|
| 1 | An | 2 |
| 2 | Binh | 2 |
| 3 | Chi | 1 |
| 4 | Dung | 0 |

`COUNT(DISTINCT o.order_id)` counts each **order ID** once within each customer group. For counting unique keys, this is a valid expression.

However, **`DISTINCT` does not fix every bug caused by JOIN row multiplication**. For instance, if you also join a shipments table containing multiple events per order, both line items and shipment events multiply against each other. In that case:

- `COUNT(DISTINCT order_id)` can still count orders accurately.
- `SUM(l.quantity * l.unit_price)` gets **multiplied** by the number of shipment events.
- `SUM(DISTINCT l.quantity * l.unit_price)` is **not a general solution** because two distinct lines with the same valid amount would be collapsed into one.

For reliable aggregation, you must **align the data's grain before joining**.

### 7.3. A Safe Approach: Aggregate to Order Level Before Joining to Customers

Use a CTE (*common table expression*) to produce exactly **one row per order**:

```sql
WITH order_totals AS (
    SELECT
        order_id,
        SUM(quantity * unit_price) AS order_total
    FROM order_lines
    GROUP BY order_id
)
SELECT
    c.customer_id,
    c.customer_name,
    COUNT(o.order_id) AS order_count,
    COALESCE(SUM(ot.order_total), 0) AS total_amount
FROM customers AS c
LEFT JOIN orders AS o
    ON o.customer_id = c.customer_id
LEFT JOIN order_totals AS ot
    ON ot.order_id = o.order_id
GROUP BY c.customer_id, c.customer_name
ORDER BY c.customer_id;
```

| customer_id | customer_name | order_count | total_amount |
|---:|---|---:|---:|
| 1 | An | 2 | 310000.00 |
| 2 | Binh | 2 | 340000.00 |
| 3 | Chi | 1 | 20000.00 |
| 4 | Dung | 0 | 0 |

Grain flow:

```text
order_lines  (7 rows, one row / line item)
    |
    | GROUP BY order_id + SUM
    v
order_totals (5 rows, one row / order)
    |
    | JOIN orders (also one row / order)
    v
by order     (5 orders; keep customers without orders via LEFT JOIN)
    |
    | GROUP BY customer_id, customer_name
    v
by customer  (4 rows, one row / customer)
```

Because `order_totals` has **at most one row per `order_id`**, joining from `orders` to it does not multiply orders. This lets you compute both `COUNT(o.order_id)` and `SUM(ot.order_total)` in the same query without confusing line count with order count. If the business allows orders with no line items, you must decide whether that order's total should be 0 or unknown and handle `NULL` explicitly.

This technique is called **pre-aggregation**, and it is especially useful when one-to-many relationships exist across multiple branches.

## 8. LEFT JOIN, COUNT(*), and Groups with Count 0

To include customers with no orders in a report, we typically use `LEFT JOIN`. However, `COUNT(*)` and `COUNT(o.order_id)` have different meanings.

```sql
SELECT
    c.customer_id,
    c.customer_name,
    COUNT(*) AS rows_after_join,
    COUNT(o.order_id) AS actual_order_count
FROM customers AS c
LEFT JOIN orders AS o ON o.customer_id = c.customer_id
GROUP BY c.customer_id, c.customer_name
ORDER BY c.customer_id;
```

| customer_id | customer_name | rows_after_join | actual_order_count |
|---:|---|---:|---:|
| 1 | An | 2 | 2 |
| 2 | Binh | 2 | 2 |
| 3 | Chi | 1 | 1 |
| 4 | Dung | 1 | 0 |

Why does Dung have `COUNT(*) = 1`? Because `LEFT JOIN` preserves **one row representing customer Dung** and fills the `orders` columns with `NULL` when no order is found. `COUNT(*)` counts **rows output by the JOIN**, including this placeholder row. By contrast, `COUNT(o.order_id)` ignores `NULL`, so it returns 0.

Rules:

- **`COUNT(*)`:** counts all input rows to the aggregation, including rows containing `NULL` values in columns.
- **`COUNT(column)`:** counts only rows where the column expression **is not `NULL`**.
- **`COUNT(DISTINCT column)`:** counts distinct non-`NULL` values.

When counting child records across a `LEFT JOIN`, use a **non-`NULL` key from the child table**, such as `COUNT(o.order_id)`, instead of `COUNT(*)`.

### 8.1. Put the Status Condition in ON or WHERE?

To **show every customer along with their PAID order count**, place the right-table condition in `ON`:

```sql
SELECT
    c.customer_id,
    c.customer_name,
    COUNT(o.order_id) AS paid_orders
FROM customers AS c
LEFT JOIN orders AS o
    ON o.customer_id = c.customer_id
   AND o.status = 'PAID'
GROUP BY c.customer_id, c.customer_name
ORDER BY c.customer_id;
```

Result: **An 1, Binh 2, Chi 0, Dung 0**.

If replaced with:

```sql
-- Different meaning: WHERE removes rows without a PAID order.
SELECT
    c.customer_id,
    c.customer_name,
    COUNT(o.order_id) AS paid_orders
FROM customers AS c
LEFT JOIN orders AS o
    ON o.customer_id = c.customer_id
WHERE o.status = 'PAID'
GROUP BY c.customer_id, c.customer_name
ORDER BY c.customer_id;
```

only **An and Binh** remain. Chi and Dung are filtered out because no joined row has `o.status = 'PAID'`. When designing reports, "a customer has 0 PAID orders" and "a customer does not appear in the report" do not mean the same thing.

## 9. Window Functions: Knowing Group Metrics While Keeping Every Row

We do not always want to **collapse detail rows** when we need a group total. For example, a screen might need to display every product in an order while also showing that order's total next to each line.

Using `GROUP BY order_id` reduces the result to 5 rows and loses each line's `sku`. PostgreSQL and many modern DBMSs support **window functions** to compute metrics over logical groups **without collapsing the query's input rows**.

```sql
SELECT
    order_id,
    sku,
    quantity * unit_price AS line_amount,
    SUM(quantity * unit_price)
        OVER (PARTITION BY order_id) AS order_total
FROM order_lines
ORDER BY order_id, sku;
```

| order_id | sku | line_amount | order_total |
|---:|---|---:|---:|
| 101 | BOOK | 200000.00 | 250000.00 |
| 101 | PEN | 50000.00 | 250000.00 |
| 102 | NOTE | 60000.00 | 60000.00 |
| 103 | BOOK | 100000.00 | 140000.00 |
| 103 | NOTE | 40000.00 | 140000.00 |
| 104 | PEN | 200000.00 | 200000.00 |
| 105 | NOTE | 20000.00 | 20000.00 |

The row count remains **7**, and the output grain remains **one row per line item**. `PARTITION BY order_id` divides the lines into calculation windows per order without replacing them with a single summary row.

Direct comparison:

| Calculation method | Output rows | Grain | How is the order total displayed? |
|---|---:|---|---|
| `GROUP BY order_id` + `SUM(...)` | 5 | One row per order | Once per order |
| `SUM(...) OVER (PARTITION BY order_id)` | 7 | One row per line item | Repeated across every line of the order |

**Warning:** Because `order_total` appears twice across the two lines of order 101, if you take the window result and `SUM(order_total)` across all 7 rows, the total will be **double-counted**. An order-level metric column does not become a "per-line amount" just because it is displayed beside each line.

### 9.1. Customer-Level Statistics While Displaying Every Order

```sql
SELECT
    o.order_id,
    o.customer_id,
    o.status,
    COUNT(*) OVER (PARTITION BY o.customer_id) AS orders_by_customer,
    ROW_NUMBER() OVER (
        PARTITION BY o.customer_id
        ORDER BY o.ordered_on DESC, o.order_id DESC
    ) AS newest_first
FROM orders AS o
ORDER BY o.customer_id, newest_first;
```

| order_id | customer_id | status | orders_by_customer | newest_first |
|---:|---:|---|---:|---:|
| 102 | 1 | NEW | 2 | 1 |
| 101 | 1 | PAID | 2 | 2 |
| 104 | 2 | PAID | 2 | 1 |
| 103 | 2 | PAID | 2 | 2 |
| 105 | 3 | CANCELLED | 1 | 1 |

`COUNT(*) OVER (PARTITION BY customer_id)` shows the customer's order count **on each order row**. `ROW_NUMBER` numbers each order within the customer, newest first. The result still has **5 rows**, not 3 customer groups. Dung has no orders and does not appear in `orders`; if you want to include customers without orders, start from `customers` and design the `JOIN` accordingly.

**Window functions do not automatically fix data multiplied by a JOIN.** If you perform a one-to-many `JOIN` first and then compute `COUNT(*) OVER (...)`, the count will reflect **post-JOIN rows**, not the original records. Choosing the right input grain remains the first step.

## 10. AVG: Line-Level Average Can Differ from Order-Level Average

This mistake is subtler than a wrong `COUNT` after a `JOIN`.

Suppose we want to compute the **average value per order**. Two calculations look similar:

**A — Average of individual line items:**

```sql
SELECT AVG(quantity * unit_price) AS average_line_amount
FROM order_lines;
```

There are **7 lines** totaling 670,000, so:

```text
average_line_amount = 670000 / 7 ≈ 95714.29
```

**B — Average of order totals:**

```sql
WITH order_totals AS (
    SELECT
        order_id,
        SUM(quantity * unit_price) AS order_total
    FROM order_lines
    GROUP BY order_id
)
SELECT AVG(order_total) AS average_order_amount
FROM order_totals;
```

There are **5 orders** with the same total of 670,000:

```text
average_order_amount = 670000 / 5 = 134000
```

The two numbers **differ** because the denominator is the number of **line items** in A, but the number of **orders** in B. Both calculations can be valid, yet they answer two different questions:

- **A:** What is the average value of a single line item?
- **B:** What is the average total value of a single order?

If you take `AVG(order_total)` after joining each order with its line items and duplicating the order total, orders with more lines unintentionally receive a **higher weight**. Do not try to fix this with `AVG(DISTINCT order_total)`, because two distinct orders with the same total amount must still count as **two orders**.

### 10.1. An Average of Group Averages Is Not Always the Overall Average

Suppose you compute the **average order value per customer**, and then take an unweighted average of those numbers. The result can differ from the average across **all orders**, because each customer has a different number of orders.

In our sample data: An's order average is `(250000 + 60000)/2 = 155000`; Binh's is `(140000 + 200000)/2 = 170000`; Chi's is `20000`. The average of those three values is:

```text
(155000 + 170000 + 20000) / 3 = 115000
```

Meanwhile, the average across all 5 orders is **134,000**. Neither number is "automatically right" for every requirement:

- **Equal weight per customer:** you can take the average of customer averages (across customers with orders).
- **Equal weight per order:** you must calculate over each order or divide total amount by total order count.

Before using `AVG` across multiple levels, identify **the unit being averaged** and **how each unit should be weighted**.

## 11. GROUP BY with NULL and Non-Existent Groups

A grouping key can be `NULL`. In `customers`, customer Dung has no `region`:

```sql
SELECT
    region,
    COUNT(*) AS customer_count
FROM customers
GROUP BY region
ORDER BY region NULLS LAST;
```

PostgreSQL result:

| region | customer_count |
|---|---:|
| HCM | 1 |
| HN | 2 |
| `NULL` | 1 |

**`GROUP BY` groups `NULL` values together into one group** under SQL grouping semantics. This differs from `NULL = NULL` comparisons in `WHERE`, which evaluate to `UNKNOWN`. If multiple customers lack a region, they belong to **one `NULL` group**.

In the query:

```sql
SELECT region,
       COUNT(*) AS total_customers,
       COUNT(region) AS known_regions
FROM customers
GROUP BY region
ORDER BY region NULLS LAST;
```

the `region IS NULL` group has `COUNT(*) = 1` but `COUNT(region) = 0`, because `COUNT(region)` ignores `NULL` values.

**Non-existent groups** are a separate matter. If you start from `orders` and group by `customer_id`, customer Dung has **no input rows at all**, so no "Dung with 0 orders" group is generated. To display groups with zero metrics, you must start from a **complete catalog of the reporting dimension**, such as the `customers` table, and `LEFT JOIN` to the fact data, or use a calendar table when reporting across months with no orders.

## 12. Grain in Multi-Dimensional Reports

Reports may need to combine multiple grouping keys, for example:

```sql
SELECT
    o.customer_id,
    DATE_TRUNC('month', o.ordered_on)::DATE AS month_start,
    COUNT(*) AS order_count
FROM orders AS o
GROUP BY
    o.customer_id,
    DATE_TRUNC('month', o.ordered_on)::DATE
ORDER BY o.customer_id, month_start;
```

Result:

| customer_id | month_start | order_count |
|---:|---|---:|
| 1 | 2025-01-01 | 2 |
| 2 | 2025-01-01 | 1 |
| 2 | 2025-02-01 | 1 |
| 3 | 2025-02-01 | 1 |

The grain is **each customer × month pair**, not simply "per customer" or "per month." Customer 2 appears twice because they have orders in two months. Customer 4 has no orders and does not appear.

If you only `GROUP BY o.customer_id`, months are collapsed. If you only `GROUP BY DATE_TRUNC('month', ...)`, customers are collapsed. **The list of `GROUP BY` keys is the exact list of dimensions defining the groups**.

### 12.1. Distinguishing Dimensions and Measures

When building reports, there are generally two types of fields:

- **Dimension:** attributes used to split groups, such as `customer_id`, `status`, `month_start`, `region`.
- **Measure:** values computed per group, such as `SUM` total amount, `COUNT` of orders, `AVG` price, or ratios.

Not every measure can be summed from a lower level to a higher level in the same way:

- **Sum of non-duplicated line amounts** can be summed from lines to orders, and from orders to customers.
- **Unique order count** requires counting `order_id` at the appropriate level; do not sum counts that were repeated across non-disjoint groups.
- **Averages** cannot be arbitrarily averaged from group averages; they typically require both the sum and the observation count.
- **Ratios**, such as "paid order ratio," require defining the numerator and denominator over the same scope; do not sum ratios directly across groups.
- **Point-in-time balances** or **month-end inventory** cannot simply be summed over time like revenue; you must choose an aggregation suited to the measure.

Example of paid order ratio per customer:

```sql
SELECT
    o.customer_id,
    COUNT(*) AS all_orders,
    SUM(CASE WHEN o.status = 'PAID' THEN 1 ELSE 0 END) AS paid_orders,
    SUM(CASE WHEN o.status = 'PAID' THEN 1 ELSE 0 END)
        * 1.0 / COUNT(*) AS paid_ratio
FROM orders AS o
GROUP BY o.customer_id
ORDER BY o.customer_id;
```

Result:

| customer_id | all_orders | paid_orders | paid_ratio |
|---:|---:|---:|---:|
| 1 | 2 | 1 | 0.5 |
| 2 | 2 | 2 | 1.0 |
| 3 | 1 | 0 | 0.0 |

Here **one row in `orders` is one order**, so `COUNT(*)` truly counts orders; if you ran this formula after joining `order_lines`, orders with more lines would inadvertently get higher weight. `* 1.0` expresses decimal division rather than relying on the DBMS's integer division behavior. Dung has no rows in `orders` and does not appear; to display a ratio for customers with no orders, you must decide by business rules whether it should be `NULL` (no denominator) or another display value.

## 13. Summary of Logical Processing Order for Aggregation Queries

A helpful mental model for a `SELECT` query with `JOIN` and `GROUP BY`:

```text
FROM / JOIN
    ↓  determines input rows, may multiply rows
WHERE
    ↓  filters out rows that fail the condition
GROUP BY
    ↓  forms groups by the chosen keys
Aggregate functions / HAVING
    ↓  computes SUM, COUNT, AVG... and filters groups
SELECT
    ↓  produces result columns
ORDER BY
    ↓  sorts the result
LIMIT / OFFSET (if present)
    ↓  selects the slice of results to display
```

This is a **logical processing model for learning and reasoning**, not a guarantee of the DBMS's physical execution order: the optimizer may transform the execution plan as long as semantics are preserved. Window functions are evaluated over the row set at the corresponding query stage (after filtering/grouping at the same query level), and the result can then be sorted at the end.

From the diagram, we can see:

1. `JOIN` can increase the row count **before** `COUNT` or `SUM` runs.
2. `WHERE` removes rows **before** grouping, affecting numerators, denominators, and totals.
3. `GROUP BY` defines the grain of the aggregated result.
4. `HAVING` selects groups based on aggregated values.
5. `ORDER BY` only sorts rows; it does not alter grain.

## 14. A Query Design Workflow from a Business Question

When given a reporting request, try following these steps:

**Step 1 — State the output grain clearly.** For example, "one row per customer" or "one row per customer per month." If you cannot state such a sentence, the reporting requirement may not yet be clear enough.

**Step 2 — Identify the grain of the source tables.** `orders` has one row per order; `order_lines` has one row per line item; `customers` has one row per customer.

**Step 3 — Map out JOIN relationships and potential row multiplication.** One-to-many JOINs can multiply rows. Joining two separate one-to-many branches can create a cross-product within the same parent key, duplicating measures.

**Step 4 — Choose the measures and counting units.** `COUNT(*)` counts rows at the current grain; `COUNT(DISTINCT order_id)` counts unique orders; `SUM(line_amount)` sums line amounts. Do not label every count as "order count."

**Step 5 — Decide between row filtering and group filtering.** "Count only PAID orders" is a row filter `WHERE status = 'PAID'`; "only customers with at least two PAID orders" is a group filter `HAVING COUNT(*) >= 2` after filtering.

**Step 6 — Aggregate at the right grain before joining if needed.** You can create a one-row-per-order CTE and then join it to customers; each CTE should have its grain clearly reflected in its name and keys.

**Step 7 — Choose GROUP BY or window functions.** If you only need one row per group, use `GROUP BY`. If you need to keep individual rows while showing group metrics, use `OVER (PARTITION BY ...)` and be careful not to re-sum the repeated group metrics.

**Step 8 — Check edge cases in the result.** Customers with no orders; orders with multiple lines; two orders with the same amount; `NULL` values; groups with count 0; multiple records at the same timestamp.

### Pre-SQL Checklist

| Self-check question | Why it matters |
|---|---|
| What does one result row represent? | Defines target grain |
| Does the source set have one or multiple rows per entity? | Avoids confusing orders with order lines |
| Does the JOIN multiply rows? | Prevents inflated `COUNT`/`SUM` |
| Do I want to count rows, unique IDs, or unit quantities? | Chooses between `COUNT(*)`, `COUNT(DISTINCT ...)`, or `SUM(quantity)` |
| Does the condition apply to rows or to groups? | Chooses `WHERE` or `HAVING` |
| Do groups with no data need to appear? | Chooses dimension table and appropriate `LEFT JOIN` |
| Do I need both detail rows and group metrics? | Considers window functions |
| Is the average per order or per line? | Determines the right denominator |

## 15. Common Mistakes

### Mistake 1 — Seeing order_id and assuming each row is one order

`order_id` can repeat in `order_lines` and in `JOIN` results. Always verify the **unique key of the current row set**, not just which column names appear.

### Mistake 2 — Using COUNT(*) on a LEFT JOIN and concluding a customer with no orders has one order

`LEFT JOIN` still emits a row with `NULL`s on the right side. `COUNT(*)` counts this row; `COUNT(o.order_id)` is appropriate for counting orders when `o.order_id` is a non-`NULL` key.

### Mistake 3 — Adding columns to GROUP BY without realizing it changes the grain

`GROUP BY customer_id` is one row per customer. Adding `status` to make `GROUP BY customer_id, status` allows a customer to have multiple rows. That is a change in **grain**, not merely extra display info.

### Mistake 4 — Using SUM(DISTINCT amount) to fix multiplied totals

Two distinct orders can have the **exact same amount**; `SUM(DISTINCT amount)` will add that value only once even when the business requires summing both orders. Fix the JOIN relationship or pre-aggregate at the proper grain instead.

### Mistake 5 — Filtering a subset of lines before summing an order

`WHERE quantity >= 2` drops lines with quantity 1 before `SUM`. If the goal is to select **orders with a total quantity of at least 2**, use `GROUP BY order_id HAVING SUM(quantity) >= 2`.

### Mistake 6 — Using AVG at the wrong level

`AVG(line_amount)` is the line-item average, not the average order total. Taking `AVG` of group averages may also require weighting to reflect the overall dataset.

### Mistake 7 — Forgetting that window functions preserve detail rows

`SUM(line_amount) OVER (PARTITION BY order_id)` repeats the order total across multiple lines. Never sum that column again without first reducing to **one row per order**.

### Mistake 8 — Assuming GROUP BY creates groups for every possible key

`GROUP BY` only forms groups from **existing input rows**. Customers without orders do not generate groups when querying only from `orders`. To get zero-count rows, join against the full customer catalog or reporting calendar.

### Mistake 9 — Using ORDER BY and thinking rows are grouped

`ORDER BY customer_id` only places rows for the same customer next to each other; it **does not sum amounts or collapse multiple rows into one**. To aggregate by customer, you must use `GROUP BY customer_id` or an equivalent aggregation.

### Mistake 10 — Failing to define a metric's scope clearly

"Customer total amount" could include all orders, only `PAID` orders, exclude `CANCELLED` orders, or cover only the reporting month. Even with the same output grain, different **conditions and scopes** yield different measures. Measure names should carry clear business meaning.

## 16. Practice Exercises

Predict the results using the data created in Section 2, then run the SQL to verify.

### Exercise 1 — Identify the Grain

For each of the following queries, state **what one result row represents** and predict **the row count**:

```sql
-- A
SELECT order_id, sku FROM order_lines;

-- B
SELECT order_id, SUM(quantity * unit_price)
FROM order_lines
GROUP BY order_id;

-- C
SELECT sku, SUM(quantity * unit_price)
FROM order_lines
GROUP BY sku;

-- D
SELECT customer_id, status, COUNT(*)
FROM orders
GROUP BY customer_id, status;
```

**Answers:**

- A: **one row per line item**, 7 rows.
- B: **one row per order**, 5 rows.
- C: **one row per SKU**, 3 rows.
- D: **one row per customer × status pair**, 4 rows.

### Exercise 2 — Distinguish Line Count, Unit Quantity, and Order Count

Write a SQL query calculating for each order:

- Number of line items (`line_count`).
- Total units (`total_units`).
- Order total (`order_total`).

Hint:

```sql
SELECT
    order_id,
    COUNT(*) AS line_count,
    SUM(quantity) AS total_units,
    SUM(quantity * unit_price) AS order_total
FROM order_lines
GROUP BY order_id
ORDER BY order_id;
```

**Answer for order 101:** `line_count = 2`, `total_units = 3`, `order_total = 250000`. All three metrics are valid, yet they measure **three different things**.

### Exercise 3 — Count Orders per Customer

Write a query returning **An: 2, Binh: 2, Chi: 1, Dung: 0**. Do not join `order_lines` if you only need to count orders:

```sql
SELECT
    c.customer_id,
    c.customer_name,
    COUNT(o.order_id) AS order_count
FROM customers AS c
LEFT JOIN orders AS o ON o.customer_id = c.customer_id
GROUP BY c.customer_id, c.customer_name
ORDER BY c.customer_id;
```

Why would `COUNT(*)` cause customer Dung to have a result of 1?

### Exercise 4 — WHERE and HAVING

Requirement: find customers with **at least two paid orders**. Write a SQL query excluding `NEW` and `CANCELLED` orders:

```sql
SELECT
    o.customer_id,
    COUNT(*) AS paid_order_count
FROM orders AS o
WHERE o.status = 'PAID'
GROUP BY o.customer_id
HAVING COUNT(*) >= 2
ORDER BY o.customer_id;
```

**Answer:** only **customer_id = 2**, with 2 `PAID` orders.

### Exercise 5 — Order Totals and Average Order Value

Compute each order's total in a CTE, then take `AVG(order_total)`. Compare with `AVG(quantity * unit_price)` directly on `order_lines`.

**Answer:** average per **order** = **134,000**; average per **line** ≈ **95,714.29**. The two calculations have different denominators.

### Exercise 6 — Preserve Detail with a Window Function

Write a SQL query returning 7 rows with `order_id`, `sku`, `line_amount`, and `order_total`, where `order_total` repeats across lines of the same order without `GROUP BY`:

```sql
SELECT
    order_id,
    sku,
    quantity * unit_price AS line_amount,
    SUM(quantity * unit_price)
        OVER (PARTITION BY order_id) AS order_total
FROM order_lines
ORDER BY order_id, sku;
```

Explain why the result still has 7 rows and why you should not sum `order_total` across all 7 rows.

### Exercise 7 — One Customer in One Month

Write a query counting orders by **customer and month**, using `DATE_TRUNC('month', ordered_on)::DATE` if you are using PostgreSQL.

**Answer:** four groups: customer 1 month 1 (2 orders), customer 2 month 1 (1), customer 2 month 2 (1), customer 3 month 2 (1). Why does customer 2 appear in two rows and customer 4 not appear at all?

### Exercise 8 — Detect a JOIN Multiplying Total Amount

Suppose a new table `order_events` stores **multiple events** per order. Someone writes:

```sql
-- Illustrative example; the order_events table is not created in this lesson.
SELECT o.customer_id, SUM(l.quantity * l.unit_price)
FROM orders AS o
JOIN order_lines AS l ON l.order_id = o.order_id
JOIN order_events AS e ON e.order_id = o.order_id
GROUP BY o.customer_id;
```

Explain why the total amount can be multiplied when an order has multiple events. Propose a way to **aggregate `order_lines` to one row per order first**, and then if you only want to filter "orders that ever had an event of type X," consider `EXISTS` to avoid a JOIN producing multiple rows.

Example of filtering by event existence (assuming the table has an `event_type` column):

```sql
WITH order_totals AS (
    SELECT order_id,
           SUM(quantity * unit_price) AS order_total
    FROM order_lines
    GROUP BY order_id
)
SELECT o.customer_id, SUM(t.order_total) AS total_amount
FROM orders AS o
JOIN order_totals AS t ON t.order_id = o.order_id
WHERE EXISTS (
    SELECT 1
    FROM order_events AS e
    WHERE e.order_id = o.order_id
      AND e.event_type = 'SHIPPED'
)
GROUP BY o.customer_id;
```

`EXISTS` only checks whether **at least one matching event exists**, without duplicating orders by event count. This is a query-design example; to run it, you would need to create the `order_events` table according to your own application model.

## Conclusion

In aggregation queries, the first thing to determine is not `SUM` or `COUNT`, but **grain — what each input and output row represents**.

- **Row-level calculations** (like `quantity * unit_price`) do not change the grain on their own.
- **`WHERE`** filters rows before grouping.
- **`GROUP BY`** transforms rows into **one row per combination of grouping keys**; `SUM`, `COUNT`, and `AVG` compute measures over those groups.
- **`HAVING`** filters aggregated groups.
- **`JOIN`** can multiply rows, so always verify grain before counting or summing; pre-aggregation and `COUNT(DISTINCT key)` solve different problems.
- **Window functions** display group metrics while **preserving detail rows**, but you must avoid double-summing the repeated metrics.

Whenever a SQL result looks suspicious, check in this order: **what does one row represent → did a JOIN change the row count → are we filtering rows or groups → is the measure computed at the right grain**. This mindset makes reports by order, customer, status, month, and other dimensions easier to verify, business-meaningful, and reliable.
