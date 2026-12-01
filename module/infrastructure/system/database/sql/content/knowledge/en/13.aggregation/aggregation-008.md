# Counting Entities After JOIN and Preventing Metric Duplication in SQL

A query can run cleanly, raise zero errors, and still return **the wrong numbers**. For instance, a system has 2 orders yet a report counts 5 "orders"; actual revenue is 320,000 VND, yet after a `JOIN` with order items and payments, the total inflates to 680,000 VND.

The root cause is usually not in `COUNT` or `SUM` itself, but in **the number of rows produced by joining tables (`JOIN`)**. When joining one record to multiple related records, data from the "one" side repeats across each resulting row. If you further join **two independent one-to-many relationships**, those repeated rows multiply against each other.

This lesson explains how to **count entities accurately** and **aggregate metrics safely** after a `JOIN`: identifying data *grain*, understanding `COUNT(*)` vs. `COUNT(DISTINCT ...)`, using `EXISTS` when you only need to check existence, *pre-aggregating* child tables before joining, and checking the effects of `LEFT JOIN`, `WHERE`, and filter conditions.

The examples use **PostgreSQL** so you can practice end to end. Most principles apply directly to MySQL, SQL Server, SQLite, and other SQL DBMSs, even if statistics or certain function syntaxes differ.

## 1. Before Running COUNT or SUM, Know What You Are Counting

Look at three questions:

1. **How many customers are there?**
2. **How many orders are there?**
3. **How many order line items are there?**

These three questions are answered at three different levels of data:

| Entity | Identifying key | One row represents | Counting unit |
|---|---|---|---|
| Customer | `customer_id` | One customer | Customer |
| Order | `order_id` | One order | Order |
| Order item | `item_id` | One product line in an order | Line item |
| Payment | `payment_id` | One payment transaction | Payment |

**Grain** is the level of detail that a single row represents. For example, `orders` has a grain of **one row per order**, while `order_items` has a grain of **one row per order line item**.

Joining customers with orders typically produces a grain of **one row per customer order**. A customer with two orders appears twice. This is **not a JOIN bug**; the join faithfully represents a one-to-many relationship. A bug arises when you take `COUNT(*)` and call it "customer count," or sum an order-level amount across those multiplied rows.

### 1.1. Counting Rows Differs from Counting Entities

Example `JOIN` result:

| customer_id | customer_name | order_id |
|---:|---|---:|
| 1 | An | 101 |
| 1 | An | 102 |
| 2 | Bình | 103 |

The result has **3 rows**, **2 customers**, and **3 orders**. Thus:

- `COUNT(*) = 3`: counts rows after `JOIN`.
- `COUNT(DISTINCT customer_id) = 2`: counts distinct customers.
- `COUNT(order_id) = 3`: counts non-`NULL` `order_id` values, matching the order count in this example because each order appears once.

If you subsequently join `order_items`, each order can appear multiple times, and `COUNT(order_id)` will no longer equal the actual order count.

### 1.2. One-to-One, One-to-Many, and Many-to-Many Relationships

| Join relationship | Effect on row count | Example |
|---|---|---|
| One-to-one (`1:1`) | Each row matches at most one row on the other side | Order ↔ unique extended details |
| One-to-many (`1:N`) | One parent record can generate N rows | Customer ↔ orders |
| Many-to-many (`N:M`) | Row count can grow significantly via a junction table | Products ↔ product tags |
| Joining independent `1:N` branches | Multipliers multiply against each other | Order ↔ items and Order ↔ payments |

When the goal is to count **customers**, the row count after joining **orders** no longer maps 1-to-1 to customers. When the goal is to sum **order totals**, each `order_total` must be counted **exactly once per order**, not once per detail line.

## 2. Setting Up the PostgreSQL Practice Dataset

To see exactly where metrics get multiplied, create four tables with explicit primary and foreign keys. Run these table-creation statements in a **practice database** where you have permissions to create objects, once per practice run.

### 2.1. Customers and Orders

```sql
CREATE TABLE lesson167_customers (
    customer_id INTEGER PRIMARY KEY,
    customer_name VARCHAR(100) NOT NULL
);

CREATE TABLE lesson167_orders (
    order_id INTEGER PRIMARY KEY,
    customer_id INTEGER NOT NULL
        REFERENCES lesson167_customers(customer_id),
    order_total NUMERIC(12, 2) NOT NULL,
    order_status VARCHAR(20) NOT NULL
);

INSERT INTO lesson167_customers (customer_id, customer_name)
VALUES
    (1, 'An'),
    (2, 'Bình'),
    (3, 'Chi'),
    (4, 'Dũng');

INSERT INTO lesson167_orders (
    order_id, customer_id, order_total, order_status
)
VALUES
    (101, 1, 120000.00, 'CONFIRMED'),
    (102, 1, 200000.00, 'CONFIRMED'),
    (103, 2,  80000.00, 'NEW'),
    (104, 3, 150000.00, 'CONFIRMED');
```

Each customer's orders are:

| Customer | Orders | Order count | Total order value |
|---|---|---:|---:|
| An | 101, 102 | 2 | 320,000 |
| Bình | 103 | 1 | 80,000 |
| Chi | 104 | 1 | 150,000 |
| Dũng | None | 0 | 0 in reports with a rule replacing `NULL` with 0 |

The `lesson167_orders` table has **4 rows** and **4 unique `order_id`s**.

### 2.2. Order Items and Payments

```sql
CREATE TABLE lesson167_order_items (
    item_id INTEGER PRIMARY KEY,
    order_id INTEGER NOT NULL
        REFERENCES lesson167_orders(order_id),
    quantity INTEGER NOT NULL CHECK (quantity > 0),
    unit_price NUMERIC(12, 2) NOT NULL
);

CREATE TABLE lesson167_payments (
    payment_id INTEGER PRIMARY KEY,
    order_id INTEGER NOT NULL
        REFERENCES lesson167_orders(order_id),
    paid_amount NUMERIC(12, 2) NOT NULL
);

INSERT INTO lesson167_order_items (
    item_id, order_id, quantity, unit_price
)
VALUES
    (1001, 101, 2, 30000.00),  -- 60,000
    (1002, 101, 1, 60000.00),  -- 60,000
    (1003, 102, 2, 100000.00), -- 200,000
    (1004, 103, 1, 80000.00),  -- 80,000
    (1005, 104, 3, 50000.00);  -- 150,000

INSERT INTO lesson167_payments (
    payment_id, order_id, paid_amount
)
VALUES
    (201, 101, 70000.00),
    (202, 101, 50000.00),
    (203, 102, 200000.00),
    (204, 103, 80000.00);
```

Key data structure:

- Order **101** has **2 item lines** and **2 payments**.
- Order **102** has **1 item line**, **1 payment**.
- Order **103** has **1 item line**, **1 payment**.
- Order **104** has **1 item line**, **no payments yet**.
- Customer **Dũng** has no orders.

`lesson167_order_items` has 5 rows; `lesson167_payments` has 4 rows. Item line totals happen to match `order_total` in this simulated dataset, though you should **never assume production systems always maintain this exact match** due to taxes, discounts, refunds, and payment states.

### 2.3. Establishing a Baseline Before Complex JOINs

```sql
SELECT COUNT(*) AS customer_count
FROM lesson167_customers;

SELECT
    COUNT(*) AS order_count,
    SUM(order_total) AS all_order_amount
FROM lesson167_orders;

SELECT COUNT(*) AS item_line_count
FROM lesson167_order_items;

SELECT COUNT(*) AS payment_count
FROM lesson167_payments;
```

The four counts are **4 customers**, **4 orders**, **5 item lines**, and **4 payments**; the sum of `order_total` across all 4 orders is **550,000**. This is our business baseline for checking subsequent `JOIN` queries.

## 3. How Does a One-to-Many JOIN Increase Row Count?

Start by joining customers to orders:

```sql
SELECT
    c.customer_id,
    c.customer_name,
    o.order_id,
    o.order_total
FROM lesson167_customers AS c
JOIN lesson167_orders AS o
    ON o.customer_id = c.customer_id
ORDER BY c.customer_id, o.order_id;
```

Because `INNER JOIN` is used, customer Dũng has no orders and **does not appear**. Output rows:

| customer_id | customer_name | order_id | order_total |
|---:|---|---:|---:|
| 1 | An | 101 | 120,000 |
| 1 | An | 102 | 200,000 |
| 2 | Bình | 103 | 80,000 |
| 3 | Chi | 104 | 150,000 |

If you write:

```sql
SELECT COUNT(*) AS result_rows
FROM lesson167_customers AS c
JOIN lesson167_orders AS o
    ON o.customer_id = c.customer_id;
```

the result is **4** — the exact number of **rows after JOIN** and, in this case, also the number of **orders**, not the number of customers with orders.

Counting customers who placed at least one order:

```sql
SELECT
    COUNT(DISTINCT c.customer_id) AS customers_with_orders
FROM lesson167_customers AS c
JOIN lesson167_orders AS o
    ON o.customer_id = c.customer_id;
```

Result: **3** (An, Bình, Chi).

**Distinction:** `JOIN` does not automatically know whether you want to count "left-side records" or "right-side records." Specify **the key of the entity you want to count** and how many rows can match in the relationship.

## 4. COUNT(*), COUNT(column), and COUNT(DISTINCT ...)

These three expressions have different meanings:

| Expression | What does it count? | `NULL` handling |
|---|---|---|
| `COUNT(*)` | All rows in the result set | Counts rows even if columns are `NULL` |
| `COUNT(column)` | Rows where `column` is not `NULL` | Ignores `NULL` values |
| `COUNT(DISTINCT column)` | **Distinct, non-`NULL`** values of `column` | Deduplicates and ignores `NULL` |

### 4.1. LEFT JOIN and "Placeholder Rows" for Unmatched Entities

```sql
SELECT
    c.customer_id,
    c.customer_name,
    COUNT(*) AS joined_rows,
    COUNT(o.order_id) AS order_count
FROM lesson167_customers AS c
LEFT JOIN lesson167_orders AS o
    ON o.customer_id = c.customer_id
GROUP BY c.customer_id, c.customer_name
ORDER BY c.customer_id;
```

Result:

| Customer | joined_rows | order_count |
|---|---:|---:|
| An | 2 | 2 |
| Bình | 1 | 1 |
| Chi | 1 | 1 |
| Dũng | 1 | 0 |

Why does Dũng have `joined_rows = 1`? `LEFT JOIN` retains **one row from the left table** even with no matching right-side record, filling right-side columns with `NULL`. Therefore:

- `COUNT(*)` counts that **1 row**.
- `COUNT(o.order_id)` skips it because `o.order_id IS NULL`.

**Practical rule:** to count child records after a `LEFT JOIN` when no further multiplication exists, use `COUNT(child.primary_key)`, not `COUNT(*)`.

### 4.2. Joining Another Child Table Breaks COUNT(column) Too

Now join `order_items` as well:

```sql
SELECT
    c.customer_id,
    c.customer_name,
    COUNT(o.order_id) AS repeated_order_count,
    COUNT(DISTINCT o.order_id) AS actual_order_count,
    COUNT(i.item_id) AS item_line_count
FROM lesson167_customers AS c
LEFT JOIN lesson167_orders AS o
    ON o.customer_id = c.customer_id
LEFT JOIN lesson167_order_items AS i
    ON i.order_id = o.order_id
GROUP BY c.customer_id, c.customer_name
ORDER BY c.customer_id;
```

For customer An:

- Order 101 has 2 items, so `order_id = 101` appears on **2 rows**.
- Order 102 has 1 item, so `order_id = 102` appears on **1 row**.
- `COUNT(o.order_id) = 3` even though An actually has only **2 orders**.
- `COUNT(DISTINCT o.order_id) = 2`, the true order count.
- `COUNT(i.item_id) = 3`, the true line-item count **in this join**, because each `item_id` appears once until another one-to-many table is joined.

Thus, `COUNT(column)` only ignores `NULL`—it **does not eliminate duplicates introduced by JOIN**. `COUNT(DISTINCT entity_id)` is the standard tool when you need to count **distinct entities** after a multiplying join.

### 4.3. COUNT(DISTINCT) Only Works When You Pick the Right Key

```sql
COUNT(DISTINCT c.customer_id) -- Count customers.
COUNT(DISTINCT o.order_id)    -- Count orders.
COUNT(DISTINCT i.item_id)     -- Count line items.
COUNT(DISTINCT p.payment_id)  -- Count payments.
```

Do not use `COUNT(DISTINCT customer_name)` to count customers if names can collide; two people with the same name are still **two distinct customers**. Likewise, do not count orders by `order_total` because multiple orders can share the same amount.

Properly designed primary keys / business identifiers are the foundation for counting entities.

## 5. Joining Two One-to-Many Tables Creates a Row Product

This is the situation most prone to reporting errors: **an order has multiple item lines and multiple payments**.

Consider order 101:

| Line item | Line amount |
|---|---:|
| 1001 | 60,000 |
| 1002 | 60,000 |

| Payment | Paid amount |
|---|---:|
| 201 | 70,000 |
| 202 | 50,000 |

If you join `orders` with `order_items` and then `payments` **both on `order_id`**, order 101 produces:

```sql
SELECT
    o.order_id,
    i.item_id,
    p.payment_id
FROM lesson167_orders AS o
LEFT JOIN lesson167_order_items AS i
    ON i.order_id = o.order_id
LEFT JOIN lesson167_payments AS p
    ON p.order_id = o.order_id
WHERE o.order_id = 101
ORDER BY i.item_id, p.payment_id;
```

| order_id | item_id | payment_id |
|---:|---:|---:|
| 101 | 1001 | 201 |
| 101 | 1001 | 202 |
| 101 | 1002 | 201 |
| 101 | 1002 | 202 |

There are **2 × 2 = 4 rows** for order 101. Each item line appears twice (once per payment), and each payment also appears twice (once per item line).

This is not an unconditional global `CROSS JOIN`; it is the result of **combining two one-to-many relationships pointing to the same parent record**. Within each order, child rows form every possible pair, **multiplying the row count**.

### 5.1. How Does Row Multiplication Affect COUNT?

```sql
SELECT
    o.order_id,
    COUNT(*) AS joined_rows,
    COUNT(i.item_id) AS repeated_item_rows,
    COUNT(p.payment_id) AS repeated_payment_rows,
    COUNT(DISTINCT i.item_id) AS actual_item_lines,
    COUNT(DISTINCT p.payment_id) AS actual_payments
FROM lesson167_orders AS o
LEFT JOIN lesson167_order_items AS i
    ON i.order_id = o.order_id
LEFT JOIN lesson167_payments AS p
    ON p.order_id = o.order_id
WHERE o.order_id = 101
GROUP BY o.order_id;
```

Result:

| joined_rows | repeated_item_rows | repeated_payment_rows | actual_item_lines | actual_payments |
|---:|---:|---:|---:|---:|
| 4 | 4 | 4 | 2 | 2 |

`COUNT(DISTINCT ...)` **counts each child entity accurately** when unique keys exist. Yet to **sum monetary amounts accurately**, you must solve a different problem: at what grain does each amount live?

### 5.2. Amounts Get Multiplied by the Other Table

```sql
SELECT
    o.order_id,
    SUM(o.order_total) AS wrong_order_total,
    SUM(i.quantity * i.unit_price) AS wrong_item_total,
    SUM(p.paid_amount) AS wrong_payment_total
FROM lesson167_orders AS o
LEFT JOIN lesson167_order_items AS i
    ON i.order_id = o.order_id
LEFT JOIN lesson167_payments AS p
    ON p.order_id = o.order_id
WHERE o.order_id = 101
GROUP BY o.order_id;
```

For order 101, this `JOIN` produces:

| Metric computed over 4 rows | Multiplied value |
|---|---:|
| `SUM(o.order_total)` | 480,000 |
| `SUM(i.quantity * i.unit_price)` | 240,000 |
| `SUM(p.paid_amount)` | 240,000 |

Whereas the figures in the **source tables** are:

- `order_total` of order 101 = **120,000** (one value per **one order**).
- Item total of order 101 = **120,000** (60,000 + 60,000).
- Payment total = **120,000** (70,000 + 50,000).

Because the `JOIN` emits 4 rows, `o.order_total` is summed 4 times; each item line is multiplied by 2 payments; and each payment is multiplied by 2 item lines.

**Principle:** an aggregate like `SUM` **does not know on its own which rows are mere duplicates generated by a JOIN**. It sums every value present in the row set passed to it.

## 6. Example of Inflated Figures When Aggregating by Customer

Joining all four tables and running `GROUP BY` customer:

```sql
SELECT
    c.customer_id,
    c.customer_name,
    COUNT(*) AS joined_rows,
    COUNT(o.order_id) AS repeated_order_rows,
    COUNT(DISTINCT o.order_id) AS distinct_orders,
    COALESCE(SUM(o.order_total), 0) AS wrong_order_sum,
    COALESCE(SUM(i.quantity * i.unit_price), 0) AS wrong_item_sum,
    COALESCE(SUM(p.paid_amount), 0) AS wrong_payment_sum
FROM lesson167_customers AS c
LEFT JOIN lesson167_orders AS o
    ON o.customer_id = c.customer_id
LEFT JOIN lesson167_order_items AS i
    ON i.order_id = o.order_id
LEFT JOIN lesson167_payments AS p
    ON p.order_id = o.order_id
GROUP BY c.customer_id, c.customer_name
ORDER BY c.customer_id;
```

For customer **An**, the post-join rows are:

- Order 101: **4 rows** from 2 items × 2 payments.
- Order 102: **1 row** from 1 item × 1 payment.
- Total: **5 rows** despite having only **2 orders**.

Thus for An:

| Metric | Result from query above | True value from source tables |
|---|---:|---:|
| Post-JOIN rows | 5 | 5 rows is expected for the JOIN structure |
| `COUNT(o.order_id)` | 5 | 2 orders |
| `COUNT(DISTINCT o.order_id)` | 2 | 2 orders |
| `SUM(o.order_total)` | 680,000 | 320,000 |
| `SUM(i.quantity * i.unit_price)` | 440,000 | 320,000 |
| `SUM(p.paid_amount)` | 440,000 | 320,000 |

Specifically, `SUM(o.order_total)` computes `120,000 × 4 + 200,000 = 680,000`. **`COUNT(DISTINCT o.order_id)` fixes the order count, but it does not fix the multiplied `SUM`s.**

For customer **Chi** (order 104 has no payments yet), `LEFT JOIN` still keeps a row with `NULL` payment columns. Thus `SUM(p.paid_amount)` before `COALESCE` is `NULL`, and after `COALESCE(...,0)` is 0. This must be understood per **reporting rules**, not mistaken for an actual zero-amount payment.

## 7. Why SUM(DISTINCT amount) Is Not a Cure for Duplication

A tempting fix is:

```sql
SUM(DISTINCT o.order_total)
```

However, `DISTINCT` in `SUM(DISTINCT expression)` deduplicates **numeric values**, not **order keys**. If two different orders happen to have the same total, it counts that value only once.

Standalone example:

```sql
WITH sample_orders (order_id, amount) AS (
    VALUES
        (1, 100000::NUMERIC),
        (2, 100000::NUMERIC),
        (3, 200000::NUMERIC)
)
SELECT
    SUM(amount) AS correct_total,
    SUM(DISTINCT amount) AS incorrect_distinct_total
FROM sample_orders;
```

Result:

| correct_total | incorrect_distinct_total |
|---:|---:|
| 400,000 | 300,000 |

Both order 1 and order 2 are worth 100,000, yet they are **two valid orders that must both be summed**. `SUM(DISTINCT amount)` is unaware of `order_id` and drops one 100,000.

Similarly, `SELECT DISTINCT` outside an aggregate query **cannot undo amounts already summed repeatedly inside `SUM`**. It only removes duplicate output rows after the totals have already been computed.

**Key lesson:** `COUNT(DISTINCT entity_id)` is a sound tool for **counting entities**; **`SUM(DISTINCT amount)` is not a general solution for summing per entity**.

## 8. Right Approach #1: Aggregate at the Source Table Level Before JOIN

If you want **order count and total `order_total` per customer**, the simplest method is joining only the necessary tables and aggregating from `orders` — where each order appears once:

```sql
SELECT
    c.customer_id,
    c.customer_name,
    COUNT(o.order_id) AS order_count,
    COALESCE(SUM(o.order_total), 0) AS order_amount
FROM lesson167_customers AS c
LEFT JOIN lesson167_orders AS o
    ON o.customer_id = c.customer_id
GROUP BY c.customer_id, c.customer_name
ORDER BY c.customer_id;
```

Result:

| Customer | order_count | order_amount |
|---|---:|---:|
| An | 2 | 320,000 |
| Bình | 1 | 80,000 |
| Chi | 1 | 150,000 |
| Dũng | 0 | 0 |

Because **no other child tables are joined**, each customer order appears once. Both `COUNT(o.order_id)` and `SUM(o.order_total)` match the input grain.

Only join `order_items` if the query **genuinely needs item-level data**; only join `payments` if payment data is truly needed. Reducing the number of joined tables not only preserves accuracy but can also save processing work.

### 8.1. Aggregating by customer_id Before Joining Customer Details

You can also aggregate `orders` first, and then join `customers`:

```sql
WITH orders_by_customer AS (
    SELECT
        customer_id,
        COUNT(*) AS order_count,
        SUM(order_total) AS order_amount
    FROM lesson167_orders
    GROUP BY customer_id
)
SELECT
    c.customer_id,
    c.customer_name,
    COALESCE(o.order_count, 0) AS order_count,
    COALESCE(o.order_amount, 0) AS order_amount
FROM lesson167_customers AS c
LEFT JOIN orders_by_customer AS o
    ON o.customer_id = c.customer_id
ORDER BY c.customer_id;
```

Here `orders_by_customer` has **at most one row per `customer_id`**; when left-joined onto customers, it will not multiply rows as long as data and keys behave as expected.

This technique is **pre-aggregation**: reducing a multi-row source to **one row per join key** before joining it to another table.

## 9. Right Approach #2: Pre-Aggregate Each Child Table by Order Key

When you need to return all at once:

- Order count and order total.
- Line-item count and total item value.
- Payment count and total paid amount.

Do not join **two one-to-many tables** at raw row level and sum immediately. First aggregate **each child table down to one row per order**.

### 9.1. Aggregating order_items and payments Separately

```sql
WITH items_by_order AS (
    SELECT
        order_id,
        COUNT(*) AS item_line_count,
        SUM(quantity * unit_price) AS item_amount
    FROM lesson167_order_items
    GROUP BY order_id
),
payments_by_order AS (
    SELECT
        order_id,
        COUNT(*) AS payment_count,
        SUM(paid_amount) AS paid_amount
    FROM lesson167_payments
    GROUP BY order_id
)
SELECT
    o.order_id,
    o.customer_id,
    o.order_total,
    COALESCE(i.item_line_count, 0) AS item_line_count,
    COALESCE(i.item_amount, 0) AS item_amount,
    COALESCE(p.payment_count, 0) AS payment_count,
    COALESCE(p.paid_amount, 0) AS paid_amount
FROM lesson167_orders AS o
LEFT JOIN items_by_order AS i
    ON i.order_id = o.order_id
LEFT JOIN payments_by_order AS p
    ON p.order_id = o.order_id
ORDER BY o.order_id;
```

After these two CTEs:

- `items_by_order` has **at most one row per `order_id`**.
- `payments_by_order` also has **at most one row per `order_id`**.
- When joined with `orders`, every order remains **one row**.

Result:

| Order | order_total | item_line_count | item_amount | payment_count | paid_amount |
|---:|---:|---:|---:|---:|---:|
| 101 | 120,000 | 2 | 120,000 | 2 | 120,000 |
| 102 | 200,000 | 1 | 200,000 | 1 | 200,000 |
| 103 | 80,000 | 1 | 80,000 | 1 | 80,000 |
| 104 | 150,000 | 1 | 150,000 | 0 | 0 |

### 9.2. Rolling Up Further to Customer Level Without Multiplication

If the report requires one row per customer, continue grouping the **one-row-per-order** intermediate result:

```sql
WITH items_by_order AS (
    SELECT
        order_id,
        COUNT(*) AS item_line_count,
        SUM(quantity * unit_price) AS item_amount
    FROM lesson167_order_items
    GROUP BY order_id
),
payments_by_order AS (
    SELECT
        order_id,
        COUNT(*) AS payment_count,
        SUM(paid_amount) AS paid_amount
    FROM lesson167_payments
    GROUP BY order_id
),
orders_enriched AS (
    SELECT
        o.order_id,
        o.customer_id,
        o.order_total,
        COALESCE(i.item_line_count, 0) AS item_line_count,
        COALESCE(i.item_amount, 0) AS item_amount,
        COALESCE(p.payment_count, 0) AS payment_count,
        COALESCE(p.paid_amount, 0) AS paid_amount
    FROM lesson167_orders AS o
    LEFT JOIN items_by_order AS i
        ON i.order_id = o.order_id
    LEFT JOIN payments_by_order AS p
        ON p.order_id = o.order_id
)
SELECT
    c.customer_id,
    c.customer_name,
    COUNT(e.order_id) AS order_count,
    COALESCE(SUM(e.order_total), 0) AS order_amount,
    COALESCE(SUM(e.item_line_count), 0) AS item_line_count,
    COALESCE(SUM(e.item_amount), 0) AS item_amount,
    COALESCE(SUM(e.payment_count), 0) AS payment_count,
    COALESCE(SUM(e.paid_amount), 0) AS paid_amount
FROM lesson167_customers AS c
LEFT JOIN orders_enriched AS e
    ON e.customer_id = c.customer_id
GROUP BY c.customer_id, c.customer_name
ORDER BY c.customer_id;
```

Now the report for An shows:

- `order_count = 2`.
- `order_amount = 320000`.
- `item_line_count = 3`.
- `item_amount = 320000`.
- `payment_count = 3`.
- `paid_amount = 320000`.

Customer Dũng still gets a row with zeros thanks to `LEFT JOIN` and `COALESCE`. This matches our **sample report display convention**; in another system, decide whether missing figures should appear as 0 or `NULL`.

### 9.3. Deliberate Grain Transitions Across Steps

```text
order_items (one row / item_id)
          │
          ▼ GROUP BY order_id
items_by_order (one row / order_id)
          │
          ├─────┐
          │     │
payments (one row / payment_id)
          │     │
          ▼ GROUP BY order_id
payments_by_order (one row / order_id)
          │     │
          └──┬──┘
             ▼ JOIN with orders
orders_enriched (one row / order_id)
             │
             ▼ GROUP BY customer_id
customer_summary (one row / customer_id)
```

**The decisive factor is not CTEs or temp tables, but ensuring each child source has the right grain before JOIN.** CTEs are simply a readable way to express it; the same strategy works with subqueries or explicitly managed temporary tables.

## 10. Right Approach #3: Use EXISTS When You Only Need Relationship Existence

If the question is "How many customers have placed at least one order?", you do not need to join all orders onto customers.

A solution with `EXISTS`:

```sql
SELECT COUNT(*) AS customers_with_orders
FROM lesson167_customers AS c
WHERE EXISTS (
    SELECT 1
    FROM lesson167_orders AS o
    WHERE o.customer_id = c.customer_id
);
```

Result: **3**.

`EXISTS` evaluates to true/false based on whether the subquery produces **at least one row**. It does not emit a new outer row per customer order, so it never multiplies customers in the outer set.

To list customers with orders:

```sql
SELECT
    c.customer_id,
    c.customer_name
FROM lesson167_customers AS c
WHERE EXISTS (
    SELECT 1
    FROM lesson167_orders AS o
    WHERE o.customer_id = c.customer_id
)
ORDER BY c.customer_id;
```

The query returns **An, Bình, Chi**, each once.

### 10.1. Finding Customers Without Orders Using NOT EXISTS

```sql
SELECT
    c.customer_id,
    c.customer_name
FROM lesson167_customers AS c
WHERE NOT EXISTS (
    SELECT 1
    FROM lesson167_orders AS o
    WHERE o.customer_id = c.customer_id
);
```

Result: **Dũng**.

`NOT EXISTS` expresses "no matching child record exists" clearly. On key columns that may contain `NULL`, `NOT IN` can suffer from three-valued logic and give unexpected results; `NOT EXISTS` is generally safer for checking the absence of related records.

### 10.2. When Does EXISTS Not Replace JOIN?

When you need:

- Order total amounts.
- Individual product names in orders.
- Payment transaction counts.
- Specific columns from the related table.

`EXISTS` alone cannot return those values. It excels when the goal is **filtering an entity by the existence of another entity**, not replacing all joins.

## 11. Conditional Counting After JOIN

Requirement: count **`CONFIRMED` orders** and **`NEW` orders** for each customer, including customers with no orders.

Because `lesson167_orders` has **one row per order**, we can group directly:

```sql
SELECT
    c.customer_id,
    c.customer_name,
    COUNT(o.order_id) AS all_orders,
    COUNT(o.order_id) FILTER (
        WHERE o.order_status = 'CONFIRMED'
    ) AS confirmed_orders,
    COUNT(o.order_id) FILTER (
        WHERE o.order_status = 'NEW'
    ) AS new_orders
FROM lesson167_customers AS c
LEFT JOIN lesson167_orders AS o
    ON o.customer_id = c.customer_id
GROUP BY c.customer_id, c.customer_name
ORDER BY c.customer_id;
```

`FILTER (WHERE ...)` is PostgreSQL syntax (and supported by compatible DBMSs) for filtering the input of a single aggregate function.

Result:

| Customer | all_orders | confirmed_orders | new_orders |
|---|---:|---:|---:|
| An | 2 | 2 | 0 |
| Bình | 1 | 0 | 1 |
| Chi | 1 | 1 | 0 |
| Dũng | 0 | 0 | 0 |

### 11.1. Writing with CASE for Multi-DBMS Compatibility

```sql
SELECT
    c.customer_id,
    c.customer_name,
    SUM(
        CASE
            WHEN o.order_status = 'CONFIRMED' THEN 1
            ELSE 0
        END
    ) AS confirmed_orders
FROM lesson167_customers AS c
LEFT JOIN lesson167_orders AS o
    ON o.customer_id = c.customer_id
GROUP BY c.customer_id, c.customer_name
ORDER BY c.customer_id;
```

With **one row per order**, `SUM(CASE ... THEN 1 ELSE 0 END)` accurately counts confirmed orders. However, if you join `order_items` and `payments` before that `SUM`, each order appears multiple times, and `SUM(CASE...)` **gets multiplied again**.

A way to count unique orders after joining multiple child tables is:

```sql
COUNT(DISTINCT CASE
    WHEN o.order_status = 'CONFIRMED' THEN o.order_id
END)
```

This counts **distinct confirmed order IDs**, not rows. In PostgreSQL you can also write `COUNT(DISTINCT o.order_id) FILTER (WHERE o.order_status = 'CONFIRMED')`.

**For monetary metrics, you still must aggregate at the proper grain**; do not use `SUM(DISTINCT order_total)` as a general workaround.

### 11.2. COUNT(CASE ... ELSE 0 END) Miscounts

```sql
COUNT(
    CASE
        WHEN o.order_status = 'CONFIRMED' THEN 1
        ELSE 0
    END
)
```

`COUNT(expression)` counts every **non-`NULL`** value; both 1 and 0 are non-`NULL`. Therefore, this counts **every row**, including non-`CONFIRMED` orders and unmatched `LEFT JOIN` rows.

When using conditional `COUNT`, a proper pattern is:

```sql
COUNT(
    CASE
        WHEN o.order_status = 'CONFIRMED' THEN o.order_id
    END
)
```

Remember: if the same `order_id` appears multiple times after a JOIN, that pattern **still double-counts**. When you need unique orders, use `DISTINCT` on the order key or change your aggregation strategy.

## 12. Placing Conditions in WHERE vs. ON with LEFT JOIN

Another cause of "missing customers" in reports is where right-table filters are placed in a `LEFT JOIN`.

Suppose you want to **show all customers** and count only `CONFIRMED` orders.

### 12.1. Put the Condition in ON to Keep Unmatched Customers

```sql
SELECT
    c.customer_id,
    c.customer_name,
    COUNT(o.order_id) AS confirmed_orders
FROM lesson167_customers AS c
LEFT JOIN lesson167_orders AS o
    ON o.customer_id = c.customer_id
   AND o.order_status = 'CONFIRMED'
GROUP BY c.customer_id, c.customer_name
ORDER BY c.customer_id;
```

Result:

| Customer | confirmed_orders |
|---|---:|
| An | 2 |
| Bình | 0 |
| Chi | 1 |
| Dũng | 0 |

Putting `o.order_status = 'CONFIRMED'` in `ON` means **only CONFIRMED orders count as matches**, yet customers without matching orders are still preserved by `LEFT JOIN`.

### 12.2. Moving the Condition to WHERE Drops Customers

```sql
SELECT
    c.customer_id,
    c.customer_name,
    COUNT(o.order_id) AS confirmed_orders
FROM lesson167_customers AS c
LEFT JOIN lesson167_orders AS o
    ON o.customer_id = c.customer_id
WHERE o.order_status = 'CONFIRMED'
GROUP BY c.customer_id, c.customer_name
ORDER BY c.customer_id;
```

Now **Bình** (who only has a `NEW` order) and **Dũng** (who has no orders) are dropped from the result. Because `WHERE` filters after `JOIN`, rows where `o.order_status` is non-matching or `NULL` are excluded.

The second query is not always wrong: if the requirement is **list only customers who have CONFIRMED orders**, it fits. But if the requirement is **all customers, including zero counts**, you must preserve unmatched rows via `ON` predicates or pre-aggregation.

### 12.3. Filter at the Right Data Level

If you want 2026 order counts while keeping customers with no orders, put the orders table's date filter in `ON` (or inside a CTE before `LEFT JOIN`), instead of filtering the right table in `WHERE` and losing customers without orders.

Example assuming a `created_at` column in `lesson167_orders`:

```sql
SELECT
    c.customer_id,
    COUNT(o.order_id) AS orders_in_period
FROM lesson167_customers AS c
LEFT JOIN lesson167_orders AS o
    ON o.customer_id = c.customer_id
   AND o.created_at >= TIMESTAMPTZ '2026-01-01 00:00:00+07'
   AND o.created_at <  TIMESTAMPTZ '2027-01-01 00:00:00+07'
GROUP BY c.customer_id;
```

**This query illustrates design**, and will not run directly against our sample table because `created_at` does not exist there. It demonstrates the goal of **preserving all customers** while counting only orders within the selected time window.

## 13. Counting Across Multiple Columns and Composite Keys

`COUNT(DISTINCT order_id)` works cleanly when `order_id` is globally unique. Some systems use **composite keys**, where an invoice number is unique only **within each store**:

```text
store_id | invoice_number
---------+---------------
10       | 1001
10       | 1002
20       | 1001
```

Running `COUNT(DISTINCT invoice_number)` across the whole system gives **2**, whereas there are actually **3 invoices**.

In PostgreSQL, you can count distinct pairs using a row expression:

```sql
WITH invoices (store_id, invoice_number) AS (
    VALUES (10, 1001), (10, 1002), (20, 1001)
)
SELECT
    COUNT(DISTINCT (store_id, invoice_number)) AS invoice_count
FROM invoices;
```

Result: **3**.

For a pattern more portable across DBMSs, build the set of **unique key pairs** first and then count:

```sql
WITH invoices (store_id, invoice_number) AS (
    VALUES (10, 1001), (10, 1002), (20, 1001)
),
unique_invoices AS (
    SELECT DISTINCT store_id, invoice_number
    FROM invoices
)
SELECT COUNT(*) AS invoice_count
FROM unique_invoices;
```

Note that **`COUNT(DISTINCT a, b)` syntax, row expressions, and `NULL` handling in composite keys vary across DBMSs**. When an entity's identifying key has multiple columns, clarify uniqueness and whether `NULL`s are permitted, and avoid naively concatenating two fields into a plain string because of collisions—for example, `(1, 23)` and `(12, 3)` collide when concatenated without a safe delimiter.

## 14. Wrong JOIN Conditions Also Generate Extra Rows

Not all row multiplication comes from valid one-to-many relationships. Two other issues:

### 14.1. Joining on a Non-Unique Column

Suppose both tables have a `customer_name` column, and names are not unique. Joining by name instead of `customer_id` can match one order with **multiple people sharing the same name**.

```sql
-- Avoid if customer_name is not an appropriate unique key.
SELECT *
FROM lesson167_orders AS o
JOIN lesson167_customers AS c
    ON c.customer_name = 'An';
```

This snippet also omits the link predicate `o.customer_id = c.customer_id`, matching every order to customer An — a business-logic bug that multiplies rows and corrupts figures.

Correct:

```sql
SELECT
    o.order_id,
    c.customer_name
FROM lesson167_orders AS o
JOIN lesson167_customers AS c
    ON c.customer_id = o.customer_id;
```

### 14.2. Omitting Part of a Composite Key

If a detail table's key is `(store_id, order_id)` yet a query joins only on `order_id`, orders sharing the same number across different stores get cross-matched.

Standard pattern:

```sql
-- Assumes both tables have store_id and order_id.
JOIN order_items AS i
    ON i.store_id = o.store_id
   AND i.order_id = o.order_id
```

Include every column defining the relationship. `COUNT(DISTINCT ...)` is no substitute for **the right JOIN condition**. A broken join does not merely duplicate rows—it **links the wrong entities together**.

## 15. How to Diagnose a Reporting Query Suspected of Duplication

Before reaching for `DISTINCT`, pinpoint where row fanout occurs.

### Step 1: Write Down the Expected Output Grain

For example: "Each report row is **one customer**," or "each row is **one order**."

The intermediate row set must have a unique key at that grain. If you need one row per `order_id`, verify that the query truly yields at most one row per `order_id` before aggregating.

### Step 2: Measure How Many Rows Each JOIN Adds

```sql
-- One row per order in the source table.
SELECT COUNT(*) AS base_orders
FROM lesson167_orders;

-- After joining line items.
SELECT COUNT(*) AS order_item_rows
FROM lesson167_orders AS o
LEFT JOIN lesson167_order_items AS i
    ON i.order_id = o.order_id;

-- After also joining payments.
SELECT COUNT(*) AS order_item_payment_rows
FROM lesson167_orders AS o
LEFT JOIN lesson167_order_items AS i
    ON i.order_id = o.order_id
LEFT JOIN lesson167_payments AS p
    ON p.order_id = o.order_id;
```

With our sample data:

- `orders` has **4 rows**.
- After `LEFT JOIN order_items`: **5 rows**.
- After `LEFT JOIN payments`: **7 rows**: order 101 expands to 4 rows; 102, 103, and 104 each stay 1 row.

If you also left-join `customers` on the left to keep Dũng with no orders, the full join total becomes **8**. Measuring **step by step** pinpoints exactly where counts begin to inflate.

### Step 3: Compare Row Counts vs. Unique Keys per Group

```sql
SELECT
    o.order_id,
    COUNT(*) AS joined_rows,
    COUNT(DISTINCT i.item_id) AS distinct_items,
    COUNT(DISTINCT p.payment_id) AS distinct_payments
FROM lesson167_orders AS o
LEFT JOIN lesson167_order_items AS i
    ON i.order_id = o.order_id
LEFT JOIN lesson167_payments AS p
    ON p.order_id = o.order_id
GROUP BY o.order_id
ORDER BY joined_rows DESC, o.order_id;
```

Order 101 has `joined_rows = 4`, `distinct_items = 2`, and `distinct_payments = 2`. Orders with unusually high post-`JOIN` row counts are where to inspect relationships and join conditions.

### Step 4: Inspect Which Columns Repeat Before SUM

```sql
SELECT
    o.order_id,
    o.order_total,
    i.item_id,
    i.quantity * i.unit_price AS item_line_amount,
    p.payment_id,
    p.paid_amount
FROM lesson167_orders AS o
LEFT JOIN lesson167_order_items AS i
    ON i.order_id = o.order_id
LEFT JOIN lesson167_payments AS p
    ON p.order_id = o.order_id
WHERE o.order_id = 101
ORDER BY i.item_id, p.payment_id;
```

Seeing `order_total` appear four times and get summed four times makes the cause unmistakable: **the value's grain is one order, whereas the row grain entering the aggregate has become an item–payment pair**.

### Step 5: Fix by Grain Instead of Masking Symptoms

Choose one of these fixes:

- Remove unnecessary `JOIN`s.
- Use `EXISTS` when only checking if related records exist.
- Pre-aggregate child tables by their shared key before `JOIN`.
- Use `COUNT(DISTINCT entity_key)` when you genuinely need unique entity counts after a join.
- Fix join predicates missing key columns or joining on the wrong column.

### Step 6: Reconcile Metrics Against Source Tables

```sql
SELECT SUM(order_total) AS expected_order_amount
FROM lesson167_orders;
```

550,000 is the orders-table total. If a joined report produces a different sum without extra filters, check whether logic is altering the order set or multiplying values.

**Reconciliation must use identical business filters.** If a report includes only `CONFIRMED` orders, reconcile against the `CONFIRMED` total in the source table—never compare against all statuses and conclude the report is broken.

## 16. Is COUNT(DISTINCT) Always the Best Choice?

No. `COUNT(DISTINCT ...)` is very useful when counting unique entities on an already-joined row set, yet it has limits:

1. It **does not fix other aggregates** such as `SUM(amount)` or `AVG(amount)`.
2. You must pick **the right identifier**. Counting names, statuses, or amounts is not counting entities.
3. On large datasets, deduplication may require sorting or hash tables, consuming memory and CPU.
4. If the `JOIN` predicate is wrong, `COUNT(DISTINCT ...)` can hide duplicated rows without fixing the broken data relationship.
5. If the grain is already right from the start, `COUNT(*)` or `COUNT(child_id)` is simpler and usually clearer.

For example, to count orders per customer, query `orders GROUP BY customer_id` rather than joining all line items and payments only to run `COUNT(DISTINCT order_id)`.

### 16.1. Does Pre-Aggregating Before JOIN Help Performance?

Pre-aggregation can drastically shrink the number of rows being joined. For example, two child tables with thousands of rows per order would otherwise produce a huge pair product, whereas pre-aggregating each child table to **one row per order** avoids that unnecessary expansion.

Still:

- CTEs/subqueries are not always materialized as temporary tables; the optimizer may transform the plan.
- Data size, statistics, indexes, and filters govern performance.
- Multiple `GROUP BY` steps carry their own cost.

In PostgreSQL, inspect the query plan with `EXPLAIN`:

```sql
EXPLAIN
SELECT
    o.customer_id,
    COUNT(*) AS order_count
FROM lesson167_orders AS o
GROUP BY o.customer_id;
```

With `EXPLAIN ANALYZE`, the query is **actually executed**; use it only in appropriate environments and workloads. The primary goal is always **accurate numbers**, followed by performance tuning.

## 17. Common Mistakes

### Mistake 1: Using COUNT(*) After LEFT JOIN to Count Child Records

```sql
SELECT
    c.customer_id,
    COUNT(*) AS wrong_order_count
FROM lesson167_customers AS c
LEFT JOIN lesson167_orders AS o
    ON o.customer_id = c.customer_id
GROUP BY c.customer_id;
```

Customers without orders still get counted as 1. Use `COUNT(o.order_id)` when each order appears once, or `COUNT(DISTINCT o.order_id)` when further joins can multiply rows.

### Mistake 2: Treating COUNT(order_id) as Order Count After Joining Items

After `JOIN order_items`, each `order_id` repeats for each line item. `COUNT(o.order_id)` becomes **the count of rows containing an order ID**, not the count of unique orders.

### Mistake 3: Using SUM(DISTINCT amount) to Prevent Duplication

Two distinct orders can share the same total amount. `SUM(DISTINCT amount)` deduplicates by **value**, dropping legitimate revenue. Aggregate at the **one-row-per-order** grain, or design the query so each key's value is summed once.

### Mistake 4: Directly Joining Two One-to-Many Child Tables and Summing

```sql
SELECT
    o.order_id,
    SUM(i.quantity * i.unit_price) AS items_total,
    SUM(p.paid_amount) AS payments_total
FROM lesson167_orders AS o
LEFT JOIN lesson167_order_items AS i ON i.order_id = o.order_id
LEFT JOIN lesson167_payments AS p ON p.order_id = o.order_id
GROUP BY o.order_id;
```

Order 101 yields inflated totals for both columns. The solution is to **pre-aggregate items and payments separately by `order_id`**, then join to `orders`.

### Mistake 5: Putting Right-Table Predicates in WHERE and Losing LEFT JOIN Rows

`WHERE o.order_status = 'CONFIRMED'` drops customers with no matching orders. To keep all customers, put the filter in `ON` or pre-aggregate eligible orders before `LEFT JOIN`.

### Mistake 6: COUNT(DISTINCT name) Instead of COUNT(DISTINCT id)

Names can collide or change. Use the entity's true identifier key, such as `customer_id`.

### Mistake 7: Using COUNT(CASE ... ELSE 0 END) to Count TRUE Branches

`COUNT` counts 0 because 0 is not `NULL`. Use `SUM(CASE WHEN ... THEN 1 ELSE 0 END)` when the row grain is already right, or `COUNT(DISTINCT CASE WHEN ... THEN entity_id END)` when preventing entity double-counting.

### Mistake 8: Using Outer SELECT DISTINCT to "Fix" a Sum

If `SUM` already added values multiple times, an outer `SELECT DISTINCT` cannot change what `SUM` computed earlier.

### Mistake 9: Omitting Key Components in JOINs

If a table has a composite primary or foreign key, omitting a key column in `ON` creates cross-matches and multiplies rows. Never let `DISTINCT` mask an incomplete `ON` predicate.

### Mistake 10: Failing to Define Metric Scope

"Revenue per customer" could mean order total, total payments received, net amount after refunds, or line-item value. Each metric has its **own source and grain**. Before writing `SUM`, define the exact quantity being summed.

## 18. Practice Exercises with Solutions

These exercises use the `lesson167_...` tables created in Section 2. Predict the answers first and verify with SQL on your practice database.

### Exercise 1. Count Customers and Orders

**Requirement:** return the customer count and order count without joining tables.

```sql
SELECT
    (SELECT COUNT(*) FROM lesson167_customers)
        AS customer_count,
    (SELECT COUNT(*) FROM lesson167_orders)
        AS order_count;
```

**Answer:** 4 customers, 4 orders. When a question only needs row counts from each table and each primary key represents one entity, no `JOIN` is needed.

### Exercise 2. Why Does Customer Dũng Have COUNT(*) Equal to 1?

```sql
SELECT
    c.customer_id,
    COUNT(*) AS row_count,
    COUNT(o.order_id) AS order_count
FROM lesson167_customers AS c
LEFT JOIN lesson167_orders AS o
    ON o.customer_id = c.customer_id
WHERE c.customer_id = 4
GROUP BY c.customer_id;
```

**Answer:** `row_count = 1`, `order_count = 0`. `LEFT JOIN` keeps one row for Dũng despite having no orders; `order_id` on that row is `NULL`, so `COUNT(o.order_id)` does not count it.

### Exercise 3. Count Orders After Joining Line Items

**Requirement:** get **unique** order counts per customer after joining `order_items`.

```sql
SELECT
    c.customer_id,
    c.customer_name,
    COUNT(DISTINCT o.order_id) AS order_count
FROM lesson167_customers AS c
LEFT JOIN lesson167_orders AS o
    ON o.customer_id = c.customer_id
LEFT JOIN lesson167_order_items AS i
    ON i.order_id = o.order_id
GROUP BY c.customer_id, c.customer_name
ORDER BY c.customer_id;
```

**Answer:** An 2, Bình 1, Chi 1, Dũng 0. `DISTINCT` is applied to `order_id`, not customer name or amount.

### Exercise 4. Predict Order 101's Row Count After Two JOINs

```sql
SELECT COUNT(*) AS joined_rows
FROM lesson167_orders AS o
LEFT JOIN lesson167_order_items AS i
    ON i.order_id = o.order_id
LEFT JOIN lesson167_payments AS p
    ON p.order_id = o.order_id
WHERE o.order_id = 101;
```

**Answer:** **4 rows** = 2 items × 2 payments.

### Exercise 5. Calculate Order Total per Customer Accurately

**Requirement:** include customers without orders.

```sql
SELECT
    c.customer_id,
    c.customer_name,
    COALESCE(SUM(o.order_total), 0) AS total_amount
FROM lesson167_customers AS c
LEFT JOIN lesson167_orders AS o
    ON o.customer_id = c.customer_id
GROUP BY c.customer_id, c.customer_name
ORDER BY c.customer_id;
```

**Answer:** An 320,000; Bình 80,000; Chi 150,000; Dũng 0. Each order is summed once because no additional one-to-many tables were joined.

### Exercise 6. Why Is SUM(DISTINCT order_total) Unreliable?

```sql
WITH t (order_id, amount) AS (
    VALUES (1, 50000), (2, 50000), (3, 100000)
)
SELECT
    SUM(amount) AS actual_amount,
    SUM(DISTINCT amount) AS distinct_amount
FROM t;
```

**Answer:** `actual_amount = 200000`, whereas `distinct_amount = 150000`. Orders 1 and 2 both equal 50,000 yet must be summed **twice** because they are **two distinct entities**.

### Exercise 7. Count Customers with CONFIRMED Orders Without Duplicating Rows

```sql
SELECT COUNT(*) AS customers_with_confirmed_orders
FROM lesson167_customers AS c
WHERE EXISTS (
    SELECT 1
    FROM lesson167_orders AS o
    WHERE o.customer_id = c.customer_id
      AND o.order_status = 'CONFIRMED'
);
```

**Answer:** **2 customers**, An and Chi. `EXISTS` checks existence without multiplying customers by order count.

### Exercise 8. Count CONFIRMED Orders for All Customers

```sql
SELECT
    c.customer_id,
    COUNT(o.order_id) AS confirmed_order_count
FROM lesson167_customers AS c
LEFT JOIN lesson167_orders AS o
    ON o.customer_id = c.customer_id
   AND o.order_status = 'CONFIRMED'
GROUP BY c.customer_id
ORDER BY c.customer_id;
```

**Answer:** for `customer_id` 1, 2, 3, 4, the counts are **2, 0, 1, 0**, respectively. Putting the predicate in `ON` keeps customers without matching orders.

### Exercise 9. Count Payments Accurately While Joining Line Items

**Requirement:** retrieve payment transaction count per order, even when an order has multiple product lines.

```sql
SELECT
    o.order_id,
    COUNT(DISTINCT p.payment_id) AS payment_count
FROM lesson167_orders AS o
LEFT JOIN lesson167_order_items AS i
    ON i.order_id = o.order_id
LEFT JOIN lesson167_payments AS p
    ON p.order_id = o.order_id
GROUP BY o.order_id
ORDER BY o.order_id;
```

**Answer:** order 101 has 2; 102 has 1; 103 has 1; 104 has 0. `DISTINCT` on `payment_id` removes duplicates introduced by joining `order_items`.

### Exercise 10. Total Payment Amount for Order 101

**Requirement:** compute total payments accurately without being multiplied by item lines.

```sql
SELECT
    o.order_id,
    COALESCE(p.total_paid, 0) AS total_paid
FROM lesson167_orders AS o
LEFT JOIN (
    SELECT
        order_id,
        SUM(paid_amount) AS total_paid
    FROM lesson167_payments
    GROUP BY order_id
) AS p
    ON p.order_id = o.order_id
WHERE o.order_id = 101;
```

**Answer:** **120,000**, because `payments` was pre-aggregated to one row per order before joining. Joining `order_items` is unnecessary for this task.

### Exercise 11. Detect Row Multiplication Severity

**Requirement:** find orders with more rows than item lines after joining both items and payments.

```sql
SELECT
    o.order_id,
    COUNT(*) AS joined_rows,
    COUNT(DISTINCT i.item_id) AS item_lines,
    COUNT(DISTINCT p.payment_id) AS payments
FROM lesson167_orders AS o
LEFT JOIN lesson167_order_items AS i
    ON i.order_id = o.order_id
LEFT JOIN lesson167_payments AS p
    ON p.order_id = o.order_id
GROUP BY o.order_id
HAVING COUNT(*) > COUNT(DISTINCT i.item_id)
ORDER BY o.order_id;
```

**Answer on sample data:** only order **101** has `joined_rows = 4` greater than `item_lines = 2`. Note: this `HAVING` criterion only illustrates observing fanout in this example—it is not a general rule for detecting every bad join, especially when a child table has zero rows or sources have other complex relationships.

### Exercise 12. Choose a Query Strategy

Pick the best approach for each requirement:

1. Count customers with at least one order.
2. Total order value per customer.
3. Total paid amount and total item value per order.
4. Count unique orders in an already multi-table joined analytical result.

**Hints:**

1. `EXISTS`, or `COUNT(DISTINCT customer_id)` after `INNER JOIN` if joining is actually required; `EXISTS` best expresses filtering by existence.
2. Aggregate `orders GROUP BY customer_id` directly, then join to `customers` if zero-order customers must be kept.
3. Pre-aggregate **payments** and **order_items** separately by `order_id` before joining results, ensuring one row per order.
4. `COUNT(DISTINCT order_id)` is reasonable when the key is truly unique and the goal is counting distinct orders; never extend that pattern to `SUM(DISTINCT amount)`.

## 19. Quick Rules for Writing SQL Reports

| What you want to compute | Grain to guarantee | Typical right pattern |
|---|---|---|
| Total customers in table | One row/customer | `COUNT(*) FROM customers` |
| Customers with orders | One row/customer | `WHERE EXISTS (...)` or `COUNT(DISTINCT customer_id)` |
| Orders per customer | One row/order before grouping | `COUNT(o.order_id)` when only joining customer–orders; or `COUNT(DISTINCT o.order_id)` if fanout exists |
| Order total per customer | Each `order_total` once/order | Aggregate `orders` before joining multiple child tables |
| Line-item total | One row/`item_id` before summing | `GROUP BY order_id` on `order_items`, then join |
| Total amount paid | One row/`payment_id` before summing | `GROUP BY order_id` on `payments`, then join |
| Count child records after LEFT JOIN | One row/unit being counted | `COUNT(child_id)` without fanout; if fanout exists, fix grain |
| Count entities with composite key | One unique key tuple | `SELECT DISTINCT key1, key2 ...` then `COUNT(*)`, or DBMS-appropriate syntax |
| Keep entities with no child records | One row per left-side entity | `LEFT JOIN`, child predicates in `ON` when needed |
| Multi-metric report across multiple `1:N` relationships | Each source aggregated to shared key | CTE/subquery pre-aggregation before `JOIN` |

**The most memorable mental check:** every time you add a `JOIN`, ask **"how many right-side rows can match one left-side row?"**. Every time you add a `COUNT` or `SUM`, ask **"which entity am I counting/summing, and is that value repeated in the current row set?"**.

By preserving each metric's **grain**, selecting the right **identifying key**, and **aggregating each one-to-many branch before combining totals**, your SQL reports will avoid almost all **entity double-counting** and **duplicated revenue, quantity, or payment** bugs after `JOIN`.
