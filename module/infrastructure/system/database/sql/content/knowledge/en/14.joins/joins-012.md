# Checking Row Multiplicity and Avoiding Double-Counting Metrics

When joining multiple tables with `JOIN`, one row in the left table can match **zero, one, or many rows** in the right table. This is natural behavior for one-to-many and many-to-many relationships in SQL. However, if you proceed to `COUNT`, `SUM`, or compute metrics on the JOIN output without knowing **what each result row represents**, reports can double-count orders, multiply revenue severalfold, or misstate entity counts.

For example: an order has two product line items and two payment records. Simultaneously joining the orders table to both the line-items table and the payments table on `order_id` can produce **4 rows**, because each line item pairs with each payment record. Summing `item_amount` directly over those 4 rows adds item amounts **twice**; summing `payment_amount` adds payment amounts **twice**. The query runs cleanly without errors, yet financial KPIs are wrong.

To prevent such bugs, you must understand **row multiplicity**, **data granularity (grain)**, **JOIN fanout**, unique keys, relationships among child tables, and how to inspect results **before aggregating**. Essential techniques include pre-aggregating by key, separating one-to-many branches, using `EXISTS` when only existence is needed, applying `COUNT(DISTINCT ...)` with sound semantics, and never treating `SUM(DISTINCT amount)` as a fix for double-counting.

This lesson belongs to **Database SQL**, chapter **Table Joins**. Main hands-on examples use **PostgreSQL** with self-contained temporary tables; row multiplicity principles apply to relational DBMSs in general. Dialect-specific syntax such as `FILTER` and `LATERAL` is noted where used.

## 1. Before Joining, Define What "One Row" Means

Suppose a sales system has these tables:

| Table | One row represents | Identifying key | Relationship |
| --- | --- | --- | --- |
| `customers` | One customer | `customer_id` | One customer can have many orders |
| `orders` | One order | `order_id` | One order belongs to one customer |
| `order_items` | One product line in an order | `item_id` | One order has many lines |
| `payments` | One payment record/attempt | `payment_id` | One order can have many payments |

A table's **grain** answers the question: **at what level of detail does one row describe an entity or event?**

- In `orders`, one row is **one order**.
- In `order_items`, one row is **one product line**, not an order.
- In `payments`, one row is **one payment record**, neither an order nor a product line.

When joining `orders` with `order_items`, the result grain becomes **one row per product line attached to an order**. When also joining `payments` independently on the same `order_id`, the result becomes **one row per `(item, payment)` pair**. That is the root cause of metric multiplication.

### 1.1. A Table's Primary Key Does Not Make a JOIN One-to-One

`orders.order_id` is a primary key, so each `order_id` has only one row in `orders`. Yet `order_items.order_id` is a **foreign key**; multiple valid product lines can reference the same order.

```text
orders
  101
    |
    +------ order_items 1001
    |
    +------ order_items 1002
```

Joining on `order_id` produces two output rows for order 101. Neither row is erroneous or duplicated source data; that is valid one-to-many multiplicity. Bugs arise only when we **forget that order 101 is now represented by two rows in the result set** and compute a metric meant to be counted once per order.

### 1.2. Multiplicity Is a Property of the JOIN Condition

Two tables can both have completely valid primary keys and a JOIN can still multiply rows if **the column or column set used to JOIN is non-unique on the matched side**. Whenever reviewing a JOIN, ask yourself:

1. How many **rows in the right table** can each row in the left table match?
2. Is the JOIN column truly a unique key on the side expected to have at most one row?
3. Is any JOIN condition missing, such as tenant, effective version, or event type?
4. When joining multiple child tables, are they related **to each other** or do they merely share a parent table?
5. After the JOIN, does one row represent an **order**, a **line item**, a **payment**, or a **line-item–payment pair**?

## 2. Creating Verifiable PostgreSQL Practice Data

Create the temporary tables in a single PostgreSQL connection session:

```sql
CREATE TEMP TABLE demo_join_customers (
    customer_id INTEGER PRIMARY KEY,
    customer_name TEXT NOT NULL
);

CREATE TEMP TABLE demo_join_orders (
    order_id INTEGER PRIMARY KEY,
    customer_id INTEGER NOT NULL
        REFERENCES demo_join_customers(customer_id),
    order_status TEXT NOT NULL,
    created_on DATE NOT NULL
);

CREATE TEMP TABLE demo_join_order_items (
    item_id INTEGER PRIMARY KEY,
    order_id INTEGER NOT NULL
        REFERENCES demo_join_orders(order_id),
    sku TEXT NOT NULL,
    quantity INTEGER NOT NULL CHECK (quantity > 0),
    unit_price NUMERIC(12, 2) NOT NULL
        CHECK (unit_price >= 0)
);

CREATE TEMP TABLE demo_join_payments (
    payment_id INTEGER PRIMARY KEY,
    order_id INTEGER NOT NULL
        REFERENCES demo_join_orders(order_id),
    payment_status TEXT NOT NULL,
    payment_amount NUMERIC(12, 2) NOT NULL
        CHECK (payment_amount >= 0),
    recorded_at TIMESTAMPTZ NOT NULL
);

INSERT INTO demo_join_customers (customer_id, customer_name)
VALUES (1, 'An'), (2, 'Binh'), (3, 'Chi');

INSERT INTO demo_join_orders
    (order_id, customer_id, order_status, created_on)
VALUES
    (101, 1, 'PAID',    DATE '2026-09-01'),
    (102, 1, 'PENDING', DATE '2026-09-02'),
    (103, 2, 'PAID',    DATE '2026-09-03'),
    (104, 2, 'DRAFT',   DATE '2026-09-04');

INSERT INTO demo_join_order_items
    (item_id, order_id, sku, quantity, unit_price)
VALUES
    (1001, 101, 'PEN',     1, 25.00), -- 25
    (1002, 101, 'NOTE',    5,  5.00), -- 25
    (1003, 102, 'BAG',     1, 40.00), -- 40
    (1004, 103, 'BOOK',    3, 15.00); -- 45

INSERT INTO demo_join_payments
    (payment_id, order_id, payment_status, payment_amount, recorded_at)
VALUES
    (501, 101, 'COMPLETED', 30.00,
        TIMESTAMPTZ '2026-09-01 10:00:00+07'),
    (502, 101, 'COMPLETED', 20.00,
        TIMESTAMPTZ '2026-09-01 11:00:00+07'),
    (503, 102, 'PENDING',   10.00,
        TIMESTAMPTZ '2026-09-02 12:00:00+07'),
    (504, 103, 'COMPLETED', 45.00,
        TIMESTAMPTZ '2026-09-03 13:00:00+07');
```

The model contains:

- **3 customers**: An has orders 101–102; Binh has orders 103–104; Chi has no orders yet.
- **4 orders**: order 101 has two line items and two completed payments; order 102 has one line and one PENDING payment attempt; order 103 has one line and one completed payment; order 104 has no line items or payments yet.
- **4 line items** and **4 payment records**, with payment status separate from order status.
- Both product lines in order 101 **share the same line total of 25**, even though they are two distinct valid lines. This case exposes the `SUM(DISTINCT ...)` trap.

### 2.1. Ground-Truth Numbers from Each Source Table

Line amount:

```sql
quantity * unit_price
```

| order_id | Line items | Line item total | COMPLETED payments | Total completed payments |
| ---: | --- | ---: | --- | ---: |
| 101 | 25 + 25 | **50.00** | 30 + 20 | **50.00** |
| 102 | 40 | **40.00** | None; 10 PENDING | **0.00** |
| 103 | 45 | **45.00** | 45 | **45.00** |
| 104 | No lines yet | **0.00** by zero-item convention | None | **0.00** |

Total merchandise value across real lines: **50 + 40 + 45 = 135.00**. Total `COMPLETED` payments: **50 + 45 = 95.00**. These two numbers **do not have to match**, because orders can be unpaid, refunded, credited, or unpriced depending on real systems.

Direct baseline checks on source tables:

```sql
SELECT SUM(quantity * unit_price) AS actual_item_total
FROM demo_join_order_items;
-- 135.00

SELECT SUM(payment_amount) AS actual_completed_payment_total
FROM demo_join_payments
WHERE payment_status = 'COMPLETED';
-- 95.00

SELECT
    (SELECT COUNT(*) FROM demo_join_orders) AS order_rows,
    (SELECT COUNT(*) FROM demo_join_order_items) AS item_rows,
    (SELECT COUNT(*) FROM demo_join_payments) AS payment_rows;
-- 4, 4, 4
```

These are baselines on **each metric's true source table**. In real problems, before aggregating across a complex JOIN, establish independent baselines to detect metric multiplication.

## 3. One-to-Many JOIN: Why Does One Order Appear Multiple Times?

Joining orders to product lines:

```sql
SELECT
    o.order_id,
    i.item_id,
    i.quantity,
    i.unit_price,
    i.quantity * i.unit_price AS line_amount
FROM demo_join_orders AS o
JOIN demo_join_order_items AS i
    ON i.order_id = o.order_id
ORDER BY o.order_id, i.item_id;
```

Result:

| order_id | item_id | line_amount |
| ---: | ---: | ---: |
| 101 | 1001 | 25.00 |
| 101 | 1002 | 25.00 |
| 102 | 1003 | 40.00 |
| 103 | 1004 | 45.00 |

There are **4 output rows**, matching the 4 line items. Order 101 appears twice because it has two lines. Order 104 does not appear because `INNER JOIN` keeps only orders with at least one line item.

### 3.1. Parent Table Columns Repeating Is Normal

If you also select `o.order_status` or `o.created_on`, they repeat on each line item too:

```sql
SELECT o.order_id, o.order_status, i.item_id
FROM demo_join_orders AS o
JOIN demo_join_order_items AS i
    ON i.order_id = o.order_id;
```

For order 101, `order_status = 'PAID'` repeats twice. You cannot sum an **order-level** field on this result as though each row were still one order. Identify the grain before running `COUNT(*)`, `SUM(...)`, or ratios.

### 3.2. LEFT JOIN Keeps Orders Without Lines, Yet Does Not Remove Multiplicity

```sql
SELECT
    o.order_id,
    i.item_id
FROM demo_join_orders AS o
LEFT JOIN demo_join_order_items AS i
    ON i.order_id = o.order_id
ORDER BY o.order_id, i.item_id;
```

Order 104 is preserved with `item_id = NULL`, yet order 101 still has two rows. LEFT JOIN **adds rows for unmatched cases**; it does not convert a one-to-many relationship into one-to-one.

Therefore, changing `JOIN` to `LEFT JOIN` **does not fix** metric multiplication; it only changes unmatched-row retention.

## 4. Fanout: How Two Independent Child Tables Multiply Rows

Now join **both** line items and payments:

```sql
SELECT
    o.order_id,
    i.item_id,
    i.quantity * i.unit_price AS line_amount,
    p.payment_id,
    p.payment_status,
    p.payment_amount
FROM demo_join_orders AS o
LEFT JOIN demo_join_order_items AS i
    ON i.order_id = o.order_id
LEFT JOIN demo_join_payments AS p
    ON p.order_id = o.order_id
ORDER BY o.order_id, i.item_id, p.payment_id;
```

Rows for order 101:

| order_id | item_id | line_amount | payment_id | payment_amount |
| ---: | ---: | ---: | ---: | ---: |
| 101 | 1001 | 25.00 | 501 | 30.00 |
| 101 | 1001 | 25.00 | 502 | 20.00 |
| 101 | 1002 | 25.00 | 501 | 30.00 |
| 101 | 1002 | 25.00 | 502 | 20.00 |

**Two line items × two payments = four JOIN rows.** Order 101 did not sell 4 lines or collect 100.00; SQL is simply outputting **every matching pair between two independent child branches sharing the same `order_id`**.

```text
                  orders: 101
                  /         \
                 /           \
       order_items            payments
       item 1001              payment 501
       item 1002              payment 502
                 \           /
                  \         /
             Result of two LEFT JOINs
            (1001, 501)
            (1001, 502)
            (1002, 501)
            (1002, 502)
```

When **two independent child branches are LEFT JOINed on the same parent key**, if an order has `m` line items and `n` payments, the JOIN row count for that order is typically:

\[
\max(m,1)\times\max(n,1)
\]

The `1` appears when a branch has zero child rows because LEFT JOIN keeps one padded row with NULLs in that child's columns. This formula assumes no cross-branch predicates or extra filters alter the match set and each child record matches one order. With `INNER JOIN` on both branches in this simple model, the pair count is `m × n`, and if either branch has 0 rows the order vanishes from the result.

### 4.1. Multiplicity of Each Order in the Sample Dataset

| order_id | Actual items `m` | Actual payments `n` | Rows after two LEFT JOINs |
| ---: | ---: | ---: | ---: |
| 101 | 2 | 2 | **4** |
| 102 | 1 | 1 | **1** |
| 103 | 1 | 1 | **1** |
| 104 | 0 | 0 | **1** |
| **Total** | **4** | **4** | **7** |

The output has 7 rows even though `orders` has 4 rows, `items` has 4, and `payments` has 4. **The output row count matches none of the source table counts**, because the grain changed.

### 4.2. Counting Query to Expose Fanout

```sql
SELECT
    o.order_id,
    COUNT(*) AS joined_rows,
    COUNT(i.item_id) AS item_mentions_after_join,
    COUNT(p.payment_id) AS payment_mentions_after_join,
    COUNT(DISTINCT i.item_id) AS distinct_items,
    COUNT(DISTINCT p.payment_id) AS distinct_payments
FROM demo_join_orders AS o
LEFT JOIN demo_join_order_items AS i
    ON i.order_id = o.order_id
LEFT JOIN demo_join_payments AS p
    ON p.order_id = o.order_id
GROUP BY o.order_id
ORDER BY o.order_id;
```

Illuminating result:

| order_id | joined_rows | item_mentions_after_join | payment_mentions_after_join | distinct_items | distinct_payments |
| ---: | ---: | ---: | ---: | ---: | ---: |
| 101 | 4 | 4 | 4 | 2 | 2 |
| 102 | 1 | 1 | 1 | 1 | 1 |
| 103 | 1 | 1 | 1 | 1 | 1 |
| 104 | 1 | 0 | 0 | 0 | 0 |

`COUNT(i.item_id)` counts **how many times a line-item ID appears post-JOIN**, not the number of source line items if each line got paired with multiple payments. `COUNT(DISTINCT i.item_id)` yields the **unique** line items—here 2 for order 101. Likewise for `payment_id`.

Order 104's `COUNT(*)` is 1 because a padded row exists; `COUNT(i.item_id)` and `COUNT(p.payment_id)` are 0 because child columns are NULL.

## 5. Double-Counting Bug: Valid SUM Syntax with Wrong Meaning

A report query that looks plausible:

```sql
SELECT
    o.order_id,
    SUM(i.quantity * i.unit_price) AS item_total,
    SUM(
        CASE
            WHEN p.payment_status = 'COMPLETED'
            THEN p.payment_amount
            ELSE 0
        END
    ) AS completed_payment_total
FROM demo_join_orders AS o
LEFT JOIN demo_join_order_items AS i
    ON i.order_id = o.order_id
LEFT JOIN demo_join_payments AS p
    ON p.order_id = o.order_id
GROUP BY o.order_id
ORDER BY o.order_id;
```

Both `SUM` calls run **after the JOIN**, across the multiplied rows. For order 101:

```text
Wrong item_total:
25 + 25 + 25 + 25 = 100
Right for two real items:
25 + 25 = 50

Wrong completed_payment_total:
30 + 20 + 30 + 20 = 100
Right for two real payments:
30 + 20 = 50
```

| order_id | JOIN-computed item_total | True item_total | JOIN-computed completed_payment_total | True completed_payment_total |
| ---: | ---: | ---: | ---: | ---: |
| 101 | **100.00** | 50.00 | **100.00** | 50.00 |
| 102 | 40.00 | 40.00 | 0.00 | 0.00 |
| 103 | 45.00 | 45.00 | 45.00 | 45.00 |
| 104 | NULL | 0.00 by convention | 0.00 | 0.00 |

Total item value computed directly over the JOIN is **185.00**, vs. **135.00** from source items. Total COMPLETED payments computed over the JOIN is **145.00**, vs. **95.00** from source payments.

**`SUM` is not broken**; it accurately summed the rows it received. The bug is in the **input grain**: each item and each payment got multiplied when joining two independent branches. Changing `GROUP BY` to `GROUP BY o.order_id, o.customer_id` will not fix it either if `SUM` still runs over multiplied rows.

### 5.1. COUNT Can Be Wrong Too

```sql
SELECT
    o.order_id,
    COUNT(*) AS row_count,
    COUNT(i.item_id) AS item_count,
    COUNT(p.payment_id) AS payment_count
FROM demo_join_orders AS o
LEFT JOIN demo_join_order_items AS i
    ON i.order_id = o.order_id
LEFT JOIN demo_join_payments AS p
    ON p.order_id = o.order_id
GROUP BY o.order_id;
```

For order 101, all three COUNTs return 4, despite only 2 real items and 2 real payments. For order 104, `COUNT(*)` is 1 despite **zero items and payments**. When counting child entities, use `COUNT(child_primary_key)` or `COUNT(DISTINCT child_primary_key)` depending on source grain and JOIN branches.

### 5.2. CASE or FILTER Does Not Eliminate Fanout

```sql
-- PostgreSQL: valid syntax, yet amounts are still repeated.
SELECT
    o.order_id,
    SUM(p.payment_amount)
        FILTER (WHERE p.payment_status = 'COMPLETED') AS completed_amount
FROM demo_join_orders AS o
LEFT JOIN demo_join_order_items AS i
    ON i.order_id = o.order_id
LEFT JOIN demo_join_payments AS p
    ON p.order_id = o.order_id
GROUP BY o.order_id;
```

FILTER keeps only JOIN rows with COMPLETED payments. It **has no idea that two occurrences of payment 501 came from two different line items**. Rewriting FILTER as `SUM(CASE WHEN ... THEN payment_amount END)` does not restore the original multiplicity either.

**Right aggregation filter** and **right input grain** are two separate requirements; both must be satisfied.

## 6. Why Isn't `SUM(DISTINCT amount)` a Cure-All?

A common knee-jerk reaction to multiplied data:

```sql
SELECT
    o.order_id,
    SUM(DISTINCT i.quantity * i.unit_price) AS item_total
FROM demo_join_orders AS o
LEFT JOIN demo_join_order_items AS i
    ON i.order_id = o.order_id
LEFT JOIN demo_join_payments AS p
    ON p.order_id = o.order_id
GROUP BY o.order_id;
```

For order 101, post-JOIN `line_amount` values are **25, 25, 25, 25**. `SUM(DISTINCT ...)` keeps **only one value of 25**, returning **25.00**. Yet order 101 has **two real items**, each worth 25, so the true sum is **50.00**.

`DISTINCT` inside `SUM` deduplicates **expression values**, not **records or line-item IDs**.

```text
Two valid items:
  item 1001 -> line_amount 25
  item 1002 -> line_amount 25

SUM(DISTINCT line_amount) -> 25    (wrong)
SUM(line_amount across both items) -> 50 (right)
```

Likewise, if two different orders both have revenue 100, `SUM(DISTINCT order_total)` adds 100 only once, despite **two independent orders**. You cannot use DISTINCT on a measurement value to replace identifying the unique key of the measured unit.

### 6.1. When Can COUNT DISTINCT Be Right?

```sql
COUNT(DISTINCT i.item_id)
```

counts **distinct items** when `item_id` is a unique key and counting items is the goal. This returns the right count even when JOIN repeats items. However, never infer from `COUNT(DISTINCT id)` working that `SUM(DISTINCT amount)` also works.

To sum once per **record ID**, reshape the input so each ID appears **exactly once before SUM**. That is why pre-aggregating by key is far more reliable than DISTINCT tricks on amounts.

## 7. Primary Solution: Aggregate Each Child Table Separately Before Joining

If a report needs **one row per order**, produce **one row per `order_id`** from items and from payments **before joining them together**.

### 7.1. Aggregating Line Items to One Row per Order

```sql
SELECT
    order_id,
    COUNT(*) AS item_line_count,
    SUM(quantity * unit_price) AS item_total
FROM demo_join_order_items
GROUP BY order_id
ORDER BY order_id;
```

Result:

| order_id | item_line_count | item_total |
| ---: | ---: | ---: |
| 101 | 2 | 50.00 |
| 102 | 1 | 40.00 |
| 103 | 1 | 45.00 |

Order 104 has no items yet, so it **has no group in this result**. When LEFT JOINed to orders, we can display 0 via `COALESCE(...)` if the rule "zero items means current total 0" is confirmed.

### 7.2. Aggregating Payments to One Row per Order

In PostgreSQL:

```sql
SELECT
    order_id,
    COUNT(*) FILTER (
        WHERE payment_status = 'COMPLETED'
    ) AS completed_payment_count,
    COALESCE(
        SUM(payment_amount) FILTER (
            WHERE payment_status = 'COMPLETED'
        ),
        0
    ) AS completed_payment_total
FROM demo_join_payments
GROUP BY order_id
ORDER BY order_id;
```

Result:

| order_id | completed_payment_count | completed_payment_total |
| ---: | ---: | ---: |
| 101 | 2 | 50.00 |
| 102 | 0 | 0.00 |
| 103 | 1 | 45.00 |

Order 102 has **one PENDING payment** yet zero COMPLETED payments, so its completed payment total is 0 per reporting rules. If PENDING payment counts are also needed, compute a separate metric on **the same payments table** before joining.

On DBMSs without `FILTER`, use CASE inside COUNT/SUM:

```sql
SELECT
    order_id,
    COUNT(CASE
        WHEN payment_status = 'COMPLETED' THEN 1
    END) AS completed_payment_count,
    SUM(CASE
        WHEN payment_status = 'COMPLETED' THEN payment_amount
        ELSE 0
    END) AS completed_payment_total
FROM demo_join_payments
GROUP BY order_id;
```

If the source payments table allows `payment_amount NULL`, decide whether NULL counts as 0 or flags a data error. In our sample dataset, `payment_amount` is `NOT NULL`, so values are unambiguous.

### 7.3. Joining Two Pre-Aggregated Sets at Exactly One Row per Order

```sql
WITH items_by_order AS (
    SELECT
        order_id,
        COUNT(*) AS item_line_count,
        SUM(quantity * unit_price) AS item_total
    FROM demo_join_order_items
    GROUP BY order_id
),
payments_by_order AS (
    SELECT
        order_id,
        COUNT(*) FILTER (
            WHERE payment_status = 'COMPLETED'
        ) AS completed_payment_count,
        SUM(payment_amount) FILTER (
            WHERE payment_status = 'COMPLETED'
        ) AS completed_payment_total
    FROM demo_join_payments
    GROUP BY order_id
)
SELECT
    o.order_id,
    o.customer_id,
    o.order_status,
    COALESCE(i.item_line_count, 0) AS item_line_count,
    COALESCE(i.item_total, 0) AS item_total,
    COALESCE(p.completed_payment_count, 0)
        AS completed_payment_count,
    COALESCE(p.completed_payment_total, 0)
        AS completed_payment_total
FROM demo_join_orders AS o
LEFT JOIN items_by_order AS i
    ON i.order_id = o.order_id
LEFT JOIN payments_by_order AS p
    ON p.order_id = o.order_id
ORDER BY o.order_id;
```

Accurate result:

| order_id | item_line_count | item_total | completed_payment_count | completed_payment_total |
| ---: | ---: | ---: | ---: | ---: |
| 101 | 2 | 50.00 | 2 | 50.00 |
| 102 | 1 | 40.00 | 0 | 0.00 |
| 103 | 1 | 45.00 | 1 | 45.00 |
| 104 | 0 | 0.00 | 0 | 0.00 |

**Why doesn't this multiply numbers?** `items_by_order` guarantees **at most one row per `order_id`** via GROUP BY. `payments_by_order` also guarantees at most one row per `order_id`. Each order joins to **at most one row** from each branch. Item–payment cross-pairing no longer happens.

A practical rule of thumb: **bring every child branch down to the parent table's grain before joining those branches to compute parent-level KPIs**.

### 7.4. Why Isn't GROUP BY After JOIN Equivalent to GROUP BY Before JOIN?

The two processing orders produce different inputs:

```text
UNSAFE (both branches are 1:N):

orders -- JOIN items -- JOIN payments -- GROUP BY order_id -- SUM
                    |
                    +-- items and payments cross-multiply before SUM

SAFE FOR ORDER-LEVEL KPIs:

items ---- GROUP BY order_id -> one row/order --+
                                               +-- JOIN orders -> one row/order
payments - GROUP BY order_id -> one row/order --+
```

The DBMS optimizer can transform physical execution plans, yet the SQL itself must **express the right semantics** from the start. Putting `GROUP BY order_id` at the **end** does not undo amounts already repeated during the JOIN.

## 8. Aggregating Further to Customers Without Re-Multiplying Amounts

From one-row-per-order sets, you can safely compute **one-row-per-customer** metrics:

```sql
WITH items_by_order AS (
    SELECT
        order_id,
        SUM(quantity * unit_price) AS item_total
    FROM demo_join_order_items
    GROUP BY order_id
),
payments_by_order AS (
    SELECT
        order_id,
        SUM(payment_amount) FILTER (
            WHERE payment_status = 'COMPLETED'
        ) AS completed_payment_total
    FROM demo_join_payments
    GROUP BY order_id
)
SELECT
    c.customer_id,
    c.customer_name,
    COUNT(o.order_id) AS order_count,
    COALESCE(SUM(i.item_total), 0) AS merchandise_total,
    COALESCE(SUM(p.completed_payment_total), 0)
        AS completed_payment_total
FROM demo_join_customers AS c
LEFT JOIN demo_join_orders AS o
    ON o.customer_id = c.customer_id
LEFT JOIN items_by_order AS i
    ON i.order_id = o.order_id
LEFT JOIN payments_by_order AS p
    ON p.order_id = o.order_id
GROUP BY c.customer_id, c.customer_name
ORDER BY c.customer_id;
```

Result:

| customer_id | customer_name | order_count | merchandise_total | completed_payment_total |
| ---: | --- | ---: | ---: | ---: |
| 1 | An | 2 | 90.00 | 50.00 |
| 2 | Binh | 2 | 45.00 | 45.00 |
| 3 | Chi | 0 | 0.00 | 0.00 |

An has two orders: merchandise total `50 + 40 = 90`; completed payments `50`. Binh has order 103 worth 45 and draft order 104 with no items: merchandise total 45, completed payments 45. Chi has no orders: order count is 0, totals displayed as 0 per `COALESCE`.

**Metric note:** `merchandise_total` here sums product lines across **all order statuses**, not automatically **recognized revenue**. If the business counts only PAID orders as revenue, filter or conditionally aggregate by `order_status` **at the aggregated order grain**, rather than just renaming the column.

## 9. Counting Accurately: `COUNT(*)`, `COUNT(key)`, `COUNT(DISTINCT key)`

These three expressions look similar syntactically yet answer different questions.

| Expression | What does it count? | Warning |
| --- | --- | --- |
| `COUNT(*)` | Every row in the current result set | After JOIN, rows may be multiplied; LEFT JOIN adds padded rows |
| `COUNT(child.id)` | Occurrences of non-NULL `child.id` after JOIN | Child ID can appear multiple times if joined to another branch |
| `COUNT(DISTINCT child.id)` | Number of **distinct non-NULL child IDs** | Valid only if `id` truly identifies the unit you intend to count |

### 9.1. When There Are Zero Child Records

```sql
SELECT
    o.order_id,
    COUNT(*) AS joined_rows,
    COUNT(i.item_id) AS real_item_rows
FROM demo_join_orders AS o
LEFT JOIN demo_join_order_items AS i
    ON i.order_id = o.order_id
WHERE o.order_id = 104
GROUP BY o.order_id;
```

Result: `joined_rows = 1`, `real_item_rows = 0`. To count **real line items**, use a non-NULL child key, not `COUNT(*)` after LEFT JOIN.

### 9.2. Counting Orders per Customer

```sql
SELECT
    c.customer_id,
    COUNT(DISTINCT o.order_id) AS order_count
FROM demo_join_customers AS c
LEFT JOIN demo_join_orders AS o
    ON o.customer_id = c.customer_id
LEFT JOIN demo_join_order_items AS i
    ON i.order_id = o.order_id
GROUP BY c.customer_id
ORDER BY c.customer_id;
```

`COUNT(DISTINCT o.order_id)` ensures each order is counted once despite having multiple items. In **this query**, joining items is unnecessary for counting orders when there is no item filter; dropping unnecessary JOINs is simpler:

```sql
SELECT
    c.customer_id,
    COUNT(o.order_id) AS order_count
FROM demo_join_customers AS c
LEFT JOIN demo_join_orders AS o
    ON o.customer_id = c.customer_id
GROUP BY c.customer_id
ORDER BY c.customer_id;
```

Both answer the same order-counting question, yet the second involves fewer joins and avoids needless row multiplication.

### 9.3. DISTINCT Does Not Substitute for Establishing Grain

```sql
SELECT DISTINCT o.order_id, o.order_status
FROM demo_join_orders AS o
JOIN demo_join_order_items AS i
    ON i.order_id = o.order_id;
```

The output has one row per order that has items, because `(order_id, order_status)` functionally depends on `order_id`. Yet if you add `i.item_id` to SELECT, rows become distinct again and DISTINCT will not collapse them. Moreover, DISTINCT on output **never repairs amounts already mis-summed in an earlier aggregation**.

Use DISTINCT when you genuinely need to deduplicate values in the **requested output set**, never as a blanket cover over JOIN mistakes.

## 10. When You Only Need Existence: Use `EXISTS` Instead of JOIN

Suppose you want **the list of orders with at least one COMPLETED payment**. If you JOIN:

```sql
SELECT o.order_id
FROM demo_join_orders AS o
JOIN demo_join_payments AS p
    ON p.order_id = o.order_id
WHERE p.payment_status = 'COMPLETED';
```

Order 101 appears **twice** because it has payments 501 and 502. When the goal is strictly **"is there at least one completed payment?"**, JOIN brings unwanted multiplicity.

Use `EXISTS`:

```sql
SELECT
    o.order_id,
    o.order_status
FROM demo_join_orders AS o
WHERE EXISTS (
    SELECT 1
    FROM demo_join_payments AS p
    WHERE p.order_id = o.order_id
      AND p.payment_status = 'COMPLETED'
)
ORDER BY o.order_id;
```

The result has only orders **101 and 103**, each **once**, because each row in `orders` is tested by EXISTS once. `EXISTS` does not bring payment rows out to multiply lines.

### 10.1. `NOT EXISTS` for Unmatched Cases

To fetch orders **without any COMPLETED payment**:

```sql
SELECT o.order_id
FROM demo_join_orders AS o
WHERE NOT EXISTS (
    SELECT 1
    FROM demo_join_payments AS p
    WHERE p.order_id = o.order_id
      AND p.payment_status = 'COMPLETED'
)
ORDER BY o.order_id;
```

Result: **102 and 104**. Order 102 has a PENDING payment but no COMPLETED payment; order 104 has no payments yet. Both satisfy *no completed payment exists*.

Do not assume `NOT IN (SELECT order_id ...)` is always equivalent to `NOT EXISTS`: if the subquery column can be NULL, `NOT IN`'s three-valued logic can unexpectedly drop all rows. `NOT EXISTS` directly expresses the absence of matching rows.

### 10.2. Choosing JOIN vs. EXISTS?

- **Need detail columns from each child row**: JOIN fits, accepting multiple rows at the child grain.
- **Need only presence/absence of child records**: `EXISTS` or `NOT EXISTS` usually states intent more clearly.
- **Need totals across child records**: aggregate the child table first and JOIN the result, or use a properly scoped aggregated subquery.
- **Need one specific child record by criteria such as latest**: pick the record via `ROW_NUMBER()` or a deterministic ordered pattern; that is selecting a single record, not fixing a multiplicity bug.

## 11. Selecting One Child Record: "Latest" Differs from Summing All Records

An API may need each order's **most recent payment**, rather than the **sum of payments**. Here the right logic is *selecting one exact payment by order*, not summing amounts.

```sql
WITH ranked_payments AS (
    SELECT
        p.*,
        ROW_NUMBER() OVER (
            PARTITION BY p.order_id
            ORDER BY p.recorded_at DESC, p.payment_id DESC
        ) AS rn
    FROM demo_join_payments AS p
)
SELECT
    o.order_id,
    p.payment_id AS latest_payment_id,
    p.payment_status AS latest_payment_status,
    p.payment_amount AS latest_payment_amount
FROM demo_join_orders AS o
LEFT JOIN ranked_payments AS p
    ON p.order_id = o.order_id
   AND p.rn = 1
ORDER BY o.order_id;
```

For order 101, the most recent payment is payment **502**, amount **20.00**, whereas the sum of both COMPLETED payments is **50.00**. The two answers differ because the business questions differ. For order 104, payment columns are NULL because no payment exists yet.

**Only use `ROW_NUMBER() = 1` when the goal is selecting one record**, such as last payment, active profile version, or latest event. If the business needs **the sum of all payments**, picking one payment to "deduplicate" **drops real data**.

### 11.1. A Deterministic Tie-Breaker Order Is Needed

`recorded_at` can tie across payments. Adding `payment_id DESC` provides a unique tie-breaker so row selection is deterministic. Do not blindly use `MAX(payment_id)` as a proxy for time unless the system guarantees IDs strictly reflect event timestamps.

## 12. Many-to-Many Links and Bridge Tables

Not all fanout comes from joining two child tables of an order. For example:

- One student enrolls in many courses.
- One course has many students.
- One product belongs to many categories.
- One promotion applies to many products.

Many-to-many relationships are typically modeled with a **bridge/junction table**. Suppose:

```text
students --< enrollments >-- courses
              |
              +-- (student_id, course_id) is an enrollment pair
```

If you JOIN students to enrollments and then courses, a student taking three courses appears in **three rows**. That is right for a **student-course listing**, yet wrong if you read `COUNT(*)` as unique students.

### 12.1. Adding a Many-to-Many Table to Monetary Reports

If an order has three tags and two items, joining both `order_tags` and `order_items` produces **3 × 2 = 6 rows for that same order**. Summing item amounts directly over that set triples line-item revenue.

To report by tag, you must decide an **allocation** rule:

1. **Attribute full revenue to each tag** when an order has multiple tags — tag-level totals will **not add up** to the system-wide total.
2. **Allocate weights** across tags — define weights and allocation rules so per-order weights sum appropriately.
3. **Pick a primary tag** — valid only when the business defines a unique primary tag attribute.

No `DISTINCT` clause can automatically invent the right financial allocation policy when one transaction belongs to multiple groups.

### 12.2. Valid Relationships Do Not Mean Every Sum Is Additive

An analytics dataset might display revenue by **product**, **region**, and **campaign**. If one order links to multiple products and multiple campaigns, you cannot unconditionally sum order-level amounts across all product–campaign combinations. This is commonly called a **fan trap / chasm trap** in report design: joining multiple valid relationships introduces multiplicity that corrupts measures.

The fix depends on the **grain of the measure** and **how measures allocate across dimensions**, not merely JOIN syntax.

## 13. Missing JOIN Conditions Can Also Create Unwanted Multiplicity

Another error—distinct from legitimate fanout—is **joining without all key columns**.

Suppose a multi-tenant system has an invoices table:

```text
invoices:
  (tenant_id=1, invoice_no='INV-001')
  (tenant_id=2, invoice_no='INV-001')

invoice_lines:
  (tenant_id=1, invoice_no='INV-001', line_no=1)
  (tenant_id=2, invoice_no='INV-001', line_no=1)
```

If you JOIN only on `invoice_no`:

```sql
-- Wrong when invoice_no is only unique per tenant:
SELECT i.tenant_id, i.invoice_no, l.line_no
FROM invoices AS i
JOIN invoice_lines AS l
    ON l.invoice_no = i.invoice_no;
```

Each invoice matches lines from the other tenant too, multiplying rows and **mixing data across organizations**. You must join on the **complete identifying key**:

```sql
SELECT i.tenant_id, i.invoice_no, l.line_no
FROM invoices AS i
JOIN invoice_lines AS l
    ON l.tenant_id = i.tenant_id
   AND l.invoice_no = i.invoice_no;
```

These two snippets illustrate hypothetical tables, not the temp tables from Section 2. Beyond wrong numbers, omitting `tenant_id` in a JOIN can cause **security and data-leakage bugs**; applications must also enforce access isolation independently rather than relying solely on proper JOINs.

### 13.1. Effective-Time Conditions in History Tables

A price or address history table has multiple versions:

```text
product_price_history:
  product_id, valid_from, valid_to, unit_price
```

Joining purely on `product_id` matches a sale with **every historical price version**. To get the price at transaction time, add temporal bounds:

```sql
-- Illustrative pattern; requires half-open validity interval convention.
SELECT
    s.sale_id,
    s.product_id,
    h.unit_price
FROM sales AS s
JOIN product_price_history AS h
    ON h.product_id = s.product_id
   AND s.sold_at >= h.valid_from
   AND s.sold_at <  h.valid_to;
```

This works when `valid_to` is always populated and intervals are half-open and non-overlapping; if `valid_to NULL` represents infinity, add an explicit rule. If intervals **overlap**, a single sale still matches multiple prices and multiplies rows. Enforce **temporal uniqueness** with appropriate design and constraints.

### 13.2. Avoid Unintentional CROSS JOINs

Missing a join condition produces a Cartesian product:

```sql
-- Every customer paired with every order, ignoring customer-order links.
SELECT c.customer_id, o.order_id
FROM demo_join_customers AS c
CROSS JOIN demo_join_orders AS o;
```

3 customers × 4 orders = **12 rows**. CROSS JOIN is valid when all combinations are desired (e.g., schedules × catalogs), yet when customer–order links are needed you must use a JOIN with the right ON condition:

```sql
SELECT c.customer_id, o.order_id
FROM demo_join_customers AS c
JOIN demo_join_orders AS o
    ON o.customer_id = c.customer_id;
```

## 14. Diagnostic Checklist for Row Multiplicity

When a report shows "suspiciously high" amounts or counts, verify at multiple levels.

### 14.1. Count Rows Before and After Each JOIN

```sql
-- Base order count.
SELECT COUNT(*) AS orders_before_join
FROM demo_join_orders;
-- 4

-- After joining one child table.
SELECT COUNT(*) AS rows_after_item_join
FROM demo_join_orders AS o
LEFT JOIN demo_join_order_items AS i
    ON i.order_id = o.order_id;
-- 5: two rows for order 101, one row each for the other three (including 104)

-- After joining both child tables.
SELECT COUNT(*) AS rows_after_both_joins
FROM demo_join_orders AS o
LEFT JOIN demo_join_order_items AS i
    ON i.order_id = o.order_id
LEFT JOIN demo_join_payments AS p
    ON p.order_id = o.order_id;
-- 7
```

An increasing row count **is not always a bug**, yet it is a signal that must be explained by relationships. If the report expects **one row per order**, row counts growing from 4 to 5 to 7 mean **the result grain no longer matches the requirement**.

### 14.2. Check Multiplicity by Parent Key

```sql
SELECT
    o.order_id,
    COUNT(*) AS joined_row_count
FROM demo_join_orders AS o
LEFT JOIN demo_join_order_items AS i
    ON i.order_id = o.order_id
LEFT JOIN demo_join_payments AS p
    ON p.order_id = o.order_id
GROUP BY o.order_id
HAVING COUNT(*) > 1
ORDER BY joined_row_count DESC, o.order_id;
```

On the sample dataset, only order **101** has more than one row post-JOIN. This query pinpoints **where multiplicity occurs**, without assuming order 101's rows are duplicated source records.

### 14.3. Check Uniqueness on Sides Expected to Have One Row

Suppose you JOIN to `customer_profiles` and design expects **at most one profile per `customer_id`**. Check:

```sql
-- Check pattern on a hypothetical business table:
SELECT customer_id, COUNT(*) AS occurrences
FROM customer_profiles
GROUP BY customer_id
HAVING COUNT(*) > 1;
```

If rows return, the data violates the one-to-one expectation or the design lacks an active-version filter. Add `UNIQUE(customer_id)` if the rule is truly one profile per customer; if profiles have version history, unique constraints must reflect scope and version-selection rules.

**Do not run that check and claim `order_items.order_id` is broken:** one order having multiple lines is valid. Uniqueness is governed by the **data model**, not by report wishes.

### 14.4. Reconcile Metrics Against Independent Sources

```sql
WITH source_totals AS (
    SELECT
        (SELECT SUM(quantity * unit_price)
         FROM demo_join_order_items) AS item_total,
        (SELECT SUM(payment_amount)
         FROM demo_join_payments
         WHERE payment_status = 'COMPLETED') AS completed_total
),
joined_totals AS (
    SELECT
        SUM(i.quantity * i.unit_price) AS item_total,
        SUM(CASE
            WHEN p.payment_status = 'COMPLETED'
            THEN p.payment_amount ELSE 0
        END) AS completed_total
    FROM demo_join_orders AS o
    LEFT JOIN demo_join_order_items AS i
        ON i.order_id = o.order_id
    LEFT JOIN demo_join_payments AS p
        ON p.order_id = o.order_id
)
SELECT
    s.item_total AS source_item_total,
    j.item_total AS joined_item_total,
    s.completed_total AS source_completed_total,
    j.completed_total AS joined_completed_total
FROM source_totals AS s
CROSS JOIN joined_totals AS j;
```

Expected on sample data: **135 vs. 185** and **95 vs. 145**. This lets you observe discrepancies **when JOIN alters multiplicity**, not as a data-repair query.

In real systems, ensure both sides of the reconciliation share the exact same date, status, tenant, currency, and refund filters; if scopes differ, discrepancies need not come from JOINs.

### 14.5. Inspect Detail Rows for a Suspicious Key

```sql
SELECT
    o.order_id,
    i.item_id,
    p.payment_id,
    i.quantity * i.unit_price AS line_amount,
    p.payment_amount
FROM demo_join_orders AS o
LEFT JOIN demo_join_order_items AS i
    ON i.order_id = o.order_id
LEFT JOIN demo_join_payments AS p
    ON p.order_id = o.order_id
WHERE o.order_id = 101
ORDER BY i.item_id, p.payment_id;
```

Viewing individual `(item_id, payment_id)` pairs immediately reveals **whether records cross-multiplied**. Never stare at a wrong total and slap on `DISTINCT` without inspecting which records repeated and why.

## 15. Notes on GROUP BY, DISTINCT, and Multi-Group Results

### 15.1. Grouping by the Right Key Is Not Enough If Input Grain Is Already Wrong

```sql
SELECT
    o.customer_id,
    SUM(i.quantity * i.unit_price) AS item_total
FROM demo_join_orders AS o
JOIN demo_join_order_items AS i
    ON i.order_id = o.order_id
JOIN demo_join_payments AS p
    ON p.order_id = o.order_id
GROUP BY o.customer_id;
```

Customer An gets order 101's value double-counted because that order has two payments. Grouping by `customer_id` produces **one row per customer**, yet `SUM` still receives duplicated item rows. **One output row per group after GROUP BY does not prove the measure was summed accurately from its source**.

### 15.2. Row-Wide DISTINCT Rarely Fixes Fanout

```sql
SELECT DISTINCT
    o.order_id,
    i.item_id,
    p.payment_id
FROM demo_join_orders AS o
JOIN demo_join_order_items AS i
    ON i.order_id = o.order_id
JOIN demo_join_payments AS p
    ON p.order_id = o.order_id;
```

For order 101, all four `(order_id, item_id, payment_id)` tuples are **distinct**, so DISTINCT keeps all four rows. Dropping `payment_id` from SELECT lets DISTINCT emit each item once, yet that **alters the result's structure and meaning**, discarding payment data needed by the report.

Never alter the SELECT column list just so DISTINCT happens to yield the row count you wanted; establish the right grain upfront and design proper JOIN/aggregation steps.

### 15.3. Counting Distinct Entities vs. Measuring Amounts Are Two Different Problems

`COUNT(DISTINCT order_id)` returns unique order counts in the joined row set. Yet `SUM(DISTINCT payment_amount)` fails to return true collected cash whenever multiple valid payments share the same amount. A monetary amount **is not an identifying key**; transactions cannot be distinguished by amount alone.

In accounting systems, you need an explicit measurement unit such as `payment_id`, `ledger_entry_id`, or `line_item_id`, plus valid business status filters. Aggregations must operate over **unique measurement records**, not merely distinct numeric values.

## 16. Dimension Tables, Historical Data, and One-to-One Expectations

Joining from a fact table to a dimension table **does not necessarily multiply rows** when the dimension has exactly one row per key:

```text
orders (many rows)
    |
    +-- customer_id -> customers.customer_id (PRIMARY KEY)
```

In this model, joining an order to its single customer via foreign key preserves **one row per order**. Yet if you join to a multi-version history table `customer_address_history`, the same `customer_id` can match multiple addresses. In that case:

1. Define **which address** applies to the order: address at order placement, current address, shipping address, or every historical address?
2. Use keys or temporal conditions to pick the exact relevant record.
3. If only checking whether a valid address exists, use `EXISTS`.
4. If reporting by address, determine whether an order can belong to multiple addresses and how metrics allocate.

**A table name containing "dimension" or "lookup" does not guarantee uniqueness.** Inspect keys, constraints, effective scopes, and data stability.

## 17. Performance: Reducing Fanout Usually Helps Both Correctness and Cost

JOINs producing wide or bloated intermediate results increase:

- Rows shuffled between execution operators;
- Hash join, sort, GROUP BY, or DISTINCT cost;
- Memory consumed by hash tables and grouping buckets;
- Disk I/O, temp spills, or network exchange in distributed engines;
- Serialization/network cost if applications pull detail rows.

Pre-aggregating each child table **can** shrink the rows entering a JOIN, especially when child tables are huge. Still, there is no universal rule that pre-aggregation is always faster: if a query targets a tiny slice of parent rows, scanning and aggregating the entire child table upfront can perform worse than selective index lookups.

### 17.1. Place Filters in the Right Spot Before Aggregating

If a report looks only at **one customer's orders** or **one month**, filter `orders` first to bound which items/payments get aggregated:

```sql
WITH selected_orders AS (
    SELECT order_id, customer_id
    FROM demo_join_orders
    WHERE customer_id = 1
),
items_for_selected_orders AS (
    SELECT
        i.order_id,
        SUM(i.quantity * i.unit_price) AS item_total
    FROM demo_join_order_items AS i
    JOIN selected_orders AS s
        ON s.order_id = i.order_id
    GROUP BY i.order_id
)
SELECT
    s.order_id,
    COALESCE(i.item_total, 0) AS item_total
FROM selected_orders AS s
LEFT JOIN items_for_selected_orders AS i
    ON i.order_id = s.order_id
ORDER BY s.order_id;
```

Because `selected_orders.order_id` is unique per `orders` and the predicate introduces no duplicates, joining items to `selected_orders` before GROUP BY **does not multiply items across duplicate parents**. Payments are not joined here, so there is no Cartesian product between two child branches.

This is a structural query pattern; the optimizer may still rewrite or push predicates down differently. Always measure final performance using execution plans and representative data.

### 17.2. Indexes on Foreign Key JOIN Columns

In PostgreSQL, declaring a FOREIGN KEY **does not automatically create an index on the child table's reference column**. For frequent item/payment lookups by `order_id`, consider:

```sql
CREATE INDEX idx_demo_join_items_order
ON demo_join_order_items (order_id);

CREATE INDEX idx_demo_join_payments_order
ON demo_join_payments (order_id);
```

Indexes speed up finding child rows by parent key, yet never alter the **semantic** row count of a JOIN. Joining 2 items × 2 payments still produces four rows even when both tables are indexed. **Indexes optimize lookup access**, while **grain and JOIN conditions determine row pairing**.

Before adding indexes in production, evaluate query frequency, table size, selectivity, and write overhead.

### 17.3. Using EXPLAIN to Watch Row Growth Across JOINs

```sql
EXPLAIN
SELECT
    o.order_id,
    i.item_id,
    p.payment_id
FROM demo_join_orders AS o
LEFT JOIN demo_join_order_items AS i
    ON i.order_id = o.order_id
LEFT JOIN demo_join_payments AS p
    ON p.order_id = o.order_id;
```

In PostgreSQL, `EXPLAIN (ANALYZE, BUFFERS)` actually executes the query and reports observed rows, timings, and buffer hits at every node. When reading a plan:

- Compare **estimated rows** vs. **actual rows** at JOIN nodes.
- Track how row counts grow after each branch.
- Check whether JOIN conditions include all keys and filters.
- Note whether Aggregate/HashAggregate runs before or after join steps.
- Do not assume a demo table with four rows gets the same plan as large production data.

A metric broken by multiplicity **is never fixed by a faster execution plan**. Fix semantics first, then tune cost.

## 18. Reliable Workflow for Designing Multi-Table Queries

When building summary reports across multiple tables, follow these steps:

1. **Specify KPIs precisely:** are you counting orders, lines, payments, or summing which amounts? Are unpaid, refunded, or failed transactions included?
2. **Specify target grain:** one row per order, per customer, per month, per product–channel pair, or per payment?
3. **Specify each source's grain:** which tables are one row per order, which are many rows per order? Are there version histories or multi-tenancy?
4. **Verify JOIN keys:** are tenant, composite keys, and temporal bounds complete? Is there a unique constraint on sides expected to have one row?
5. **Diagnose multiplicity:** measure COUNT before/after JOIN; GROUP BY parent key to expose repetition.
6. **Align each metric branch to a shared grain:** GROUP BY `order_id` for items and payments when KPIs are order-level.
7. **Pick constructs that fit intent:** `EXISTS` for presence/absence; `ROW_NUMBER` when genuinely picking the latest record; `COUNT(DISTINCT key)` for counting unique entities.
8. **Combine and roll up further:** join one-row-per-order sets, then GROUP BY customer/month if needed.
9. **Handle missing groups and NULLs:** distinguish no child records, existing records with NULL amount, and actual zero amounts.
10. **Reconcile against source tables:** totals and counts must align on scope, statuses, currencies, and reporting dates.
11. **Measure performance once the query is correct:** EXPLAIN, foreign key indexes, early filters, and realistic data.

Especially in financial reporting, **KPI accuracy matters far more than returning a number error-free or running fast**.

## 19. Practice Exercises

Exercises use the temporary tables from Section 2. Predict row multiplicity and numbers before running the SQL so you clearly separate **dirty duplicate source data** from **valid JOIN row repetition**.

### Exercise 1 — Two Items and Two Payments

Order 101 has items 1001, 1002 and payments 501, 502. Write a LEFT JOIN from orders to both child tables listing `(order_id, item_id, payment_id)`. How many rows appear? Why can't that row count be treated as the item count or payment count?

Hint: **4 rows**, corresponding to every item–payment pair.

### Exercise 2 — Counting Before and After JOIN

Write three COUNT queries:

1. Count base orders in `demo_join_orders`.
2. Count rows after LEFT JOIN items.
3. Count rows after LEFT JOIN both items and payments.

Explain why the results are **4, 5, 7**, even though the source tables have 4 orders, 4 items, and 4 payments.

### Exercise 3 — Wrong SUM Without Any Error

Sum `i.quantity * i.unit_price` over the JOIN of both items and payments. Explain why the total is **185.00** instead of **135.00**. Identify which order inflates the total and by how much.

Hint: order 101 has a true `item_total` of 50 yet gets summed as 100, inflated by **50.00**.

### Exercise 4 — Wrong Payment Total

Write `SUM(CASE WHEN payment_status='COMPLETED' THEN payment_amount ELSE 0 END)` after two LEFT JOINs. Why does it return **145.00** instead of **95.00**? Does switching CASE to PostgreSQL's FILTER fix the multiplicity?

### Exercise 5 — `SUM(DISTINCT ...)` Drops Money

Both items 1001 and 1002 have `line_amount = 25`. Why does `SUM(DISTINCT line_amount)` return only **25.00** for order 101 when the true total is 50? When is `COUNT(DISTINCT item_id)` actually a valid count?

### Exercise 6 — Pre-Aggregate Then JOIN

Create CTE `items_by_order` with `order_id`, `item_line_count`, `item_total`, and CTE `payments_by_order` with `order_id`, `completed_payment_count`, `completed_payment_total`. LEFT JOIN both CTEs to orders. Verify the four result rows sum to **135** in items and **95** in COMPLETED payments.

### Exercise 7 — Keeping Customers Without Orders

From the per-order aggregated CTEs, JOIN onward to customers and GROUP BY `customer_id`. Return `customer_name`, `order_count`, `item_total`, `completed_payment_total`. Customer Chi must have **0 orders**, not 1. Why can `COUNT(*)` after `customers LEFT JOIN orders` be wrong for Chi?

### Exercise 8 — EXISTS Instead of JOIN

Write queries retrieving orders with at least one COMPLETED payment using JOIN and using EXISTS. Why can JOIN without DISTINCT return order 101 twice while EXISTS returns it once? Use NOT EXISTS to retrieve orders without a COMPLETED payment and predict the result.

Hint: NOT EXISTS returns **102, 104**.

### Exercise 9 — Latest Payment Is Not Total Payments

Write `ROW_NUMBER` partitioned by `order_id`, ordered by `recorded_at DESC` and `payment_id DESC`, keeping `rn = 1`. For order 101, what is the latest payment's ID and amount? Why does using the latest payment's amount instead of SUMming COMPLETED payments distort "total collected"?

### Exercise 10 — Composite Keys and Multi-Tenancy

An invoices table uses `(tenant_id, invoice_no)` as its identifier, where `invoice_no` can repeat across tenants. Explain why joining only on `invoice_no` causes wrong matches and row multiplication. Rewrite the complete ON condition and state the authorization risk of omitting `tenant_id`.

### Exercise 11 — Reporting by Tag

An order has 2 items and 3 tags. How many rows does a query joining both items and tags return for that order if all combinations are allowed? To report revenue per tag, can you add the full order revenue to each tag and then sum tags to get system revenue? Propose an allocation policy or explicitly state the KPI is non-additive.

### Exercise 12 — When Is a Child Row Truly Duplicate Data?

A `customer_profiles` table is expected to have one active profile per `customer_id`, yet `GROUP BY customer_id HAVING COUNT(*) > 1` returns rows. Distinguish:

- Invalid data missing UNIQUE or an active-profile selection rule;
- Valid historical data with multiple versions;
- Valid multi-row child data such as `order_items`.

Only after confirming the data model should you decide whether to fix constraints, fix the JOIN, or fix version selection.

### Exercise 13 — Monetary Metrics and Business Statuses

Order 102 has a PENDING payment of 10.00 yet no COMPLETED payment. Why must 10.00 not be added into "collected cash"? If the system also has REFUNDED/FAILED statuses, how should status rules and sign conventions be designed so reports accurately mirror the ledger?

### Exercise 14 — Re-Choosing Grain for Performance

A dashboard views only customer 1's orders over 30 days. Compare aggregating all items/payments for every customer first and then filtering, vs. filtering `selected_orders` before aggregating each child table. How can the two differ in performance? When do indexes on `order_items(order_id)` or `payments(order_id)` help? Why can you not optimize if the JOIN's semantics remain wrong?

## 20. Conclusion: Verify Grain Before Summing

Keep this diagram in mind:

```text
Source datasets
       |
       +-- orders:       1 row / order_id
       +-- order_items:  N rows / order_id
       +-- payments:     M rows / order_id
       |
       +-- JOIN all directly
       |       |
       |       +-- Potentially N x M rows / order_id
       |       +-- COUNT/SUM on result easily gets multiplied
       |
       +-- Aggregate each branch first
               |
               +-- items_by_order:     1 row / order_id
               +-- payments_by_order:  1 row / order_id
               |
               +-- JOIN orders -> 1 row / order_id
               |
               +-- GROUP BY customer / month if needed
                       |
                       +-- KPIs not double-counted by two child branches
```

**A JOIN is not responsible for preserving source table row counts or monetary totals.** It builds row combinations strictly according to join conditions; therefore 1:N, many-to-many, or under-constrained joins can cause a single entity to repeat multiple times. `COUNT(*)`, `SUM`, `CASE`, `FILTER`, and `DISTINCT` all operate on **the exact row set they receive**; no function automatically knows whether an amount should be added once per order or once per payment.

To prevent double-counting, **define your measurement unit, check multiplicity before and after JOINs, use complete keys, aggregate each branch at the right grain, and reconcile totals against independent sources**. Use `EXISTS` when you only need presence checks, `COUNT(DISTINCT key)` when counting unique entities, and `ROW_NUMBER` when you genuinely want one ordered record. Never rely on `SUM(DISTINCT amount)` to fix a JOIN-induced summation bug.

A trustworthy report does not merely "run valid SQL"; it answers accurately **what each row represents and how many times each value is being counted**.
