# Row Multiplicity, Cardinality Estimation, and Causes of Large Intermediate Results

A SQL query may return only a few dozen rows in its final output yet still run slowly, consume large amounts of memory, or spill temporary data to disk. The cause often lies not in the number of **final output rows**, but in the number of rows **generated and processed midway through the execution plan**.

For example: a business has 6 orders, 9 payment transactions, and 8 shipments. If you join all three tables to build a per-order report, the intermediate result can be **16 rows**, not 6, 9, or 8. Afterward, `GROUP BY` may collapse them back into just 6 groups, yet the database engine still had to process all of those multiplied rows.

At larger data scales, multiplying a few rows into tens of millions of rows can:

- Increase CPU cost and the number of join loop iterations.
- Increase the volume of data fed into `SORT`, `GROUP BY`, `DISTINCT`, or window functions.
- Increase hash table size, potentially forcing operations into multi-batch execution or spilling to temporary files.
- Cause the query planner to choose an unsuitable strategy if its **cardinality estimate** diverges significantly from reality.
- Even more importantly: produce **incorrect business results** if `SUM` or `COUNT` is computed over duplicated rows.

This lesson belongs to the **Indexes and Query Plans** chapter of Database SQL and focuses on three questions:

1. Why does a join produce **more rows than expected**?
2. Why can the row count **estimated by the planner** differ from the **actual execution row count**?
3. How can you control **grain** and reduce intermediate results while still answering the business question accurately?

The main examples use **PostgreSQL**, with a fixed dataset so you can calculate row counts by hand and verify them against `EXPLAIN (ANALYZE, BUFFERS)`. The numbers in the example tables are the logical results of the sample dataset; physical plans, execution times, and specific index choices depend on the DBMS version, statistics, and runtime environment.

## 1. Cardinality Is Row Count, Not Byte Size

In the context of execution plans, **cardinality** usually refers to the number of rows produced by an operation. For example:

```text
Scan orders                  → 6 rows
Join orders × payments       → 9 rows (INNER JOIN, sample dataset)
Join orders × payments ×
shipments                    → 14 rows (INNER JOIN both)
GROUP BY order_id            → 4 groups (with INNER JOIN both)
```

If you use `LEFT JOIN` to keep unpaid or unshipped orders, the row counts at those join steps will differ. We will compute them precisely once the dataset is created.

Distinguish these terms:

| Term | Explanation |
| --- | --- |
| **Cardinality** | The number of rows output by an operation |
| **Row width** | The average size of a single row in the plan |
| **Intermediate result** | The row set produced by one step before the next step |
| **Estimated rows** | The row count predicted by the optimizer |
| **Actual rows** | The actual number of rows returned by the operator during measurement |
| **Selectivity** | The predicted or actual fraction of rows remaining after a filter condition |
| **Fanout** | The average number of output rows per input row during a join or expansion |
| **NDV** | The number of distinct values of a column or expression |

Row count and byte size are related, but not identical. One million rows containing two integers differ greatly from one million rows containing large JSON payloads or text. The planner must estimate both row count and row width to determine the cost of sorting, hashing, I/O, and data movement.

## 2. SQL Usually Operates on Multisets, Not Deduplicated Sets by Default

In mathematics, a **set** contains no duplicate elements. Standard SQL operates with semantics closer to a **multiset/bag**: multiple rows with identical values can appear repeatedly unless you explicitly apply an appropriate deduplication mechanism.

```sql
SELECT 1 AS x
UNION ALL
SELECT 1 AS x;
```

Returns **2 rows** with `x=1`.

```sql
SELECT 1 AS x
UNION
SELECT 1 AS x;
```

Returns **1 row** because `UNION` deduplicates rows across the output columns by default.

Similarly, `JOIN` does not automatically eliminate duplicate combinations over the displayed columns. If an order has two payments, joining it with the payments table produces **two output rows carrying the same `order_id`**.

### 2.1. Row Multiplicity in a JOIN

Suppose key `K` appears:

- \(m_A(K)\) times in table A.
- \(m_B(K)\) times in table B.

With an equi-`INNER JOIN` on K, the number of output rows for key K is:

\[
m_{\mathrm{join}}(K)=m_A(K)\times m_B(K)
\]

The total number of joined rows is:

\[
|\mathrm{A\ JOIN\ B}| = \sum_K m_A(K)m_B(K)
\]

For example, key `ORD-101` appears once in `orders` and three times in `shipments`:

\[
1\times3 = 3\ \text{rows}
\]

If the same key appears **twice in A** and **three times in B**, the join produces:

\[
2\times3=6\ \text{rows}
\]

This is the mathematically and SQL-correct result, not the database duplicating data due to an internal bug. The error lies in **the expectation about grain** when the author wanted one row per order but joined multiple detail rows.

### 2.2. DISTINCT Does Not Fix the Wrong Grain

`SELECT DISTINCT order_id` can collapse multiple joined rows back down to one order ID. However, if you need `SUM(amount)`, placing `DISTINCT` on the outside may not fix totals that were already over-counted in an earlier step.

Nor should you blindly use `SUM(DISTINCT order_total)`: two **different orders that happen to share the same total of 90** must **both** be summed, whereas `SUM(DISTINCT ...)` counts the value 90 only once.

**The first question before writing a JOIN:** "What single entity should each row of the final result represent?"

## 3. PostgreSQL Practice Dataset

The commands below create a dedicated schema `demo_cardinality_331` with five tables: customers, orders, order items, payments, and shipments.

**Run this only on a learning/sandbox database.** The schema is created with `CREATE SCHEMA`; do not run it in a production database where a schema with the same name might already exist.

### 3.1. Creating the Schema and Tables

```sql
CREATE SCHEMA demo_cardinality_331;

CREATE TABLE demo_cardinality_331.customers (
    customer_id INTEGER PRIMARY KEY,
    customer_name TEXT NOT NULL
);

CREATE TABLE demo_cardinality_331.orders (
    order_id INTEGER PRIMARY KEY,
    customer_id INTEGER NOT NULL
        REFERENCES demo_cardinality_331.customers(customer_id),
    ordered_on DATE NOT NULL,
    status TEXT NOT NULL
        CHECK (status IN ('paid', 'pending', 'cancelled')),
    order_total NUMERIC(12,2) NOT NULL
        CHECK (order_total >= 0)
);

CREATE TABLE demo_cardinality_331.order_items (
    item_id INTEGER PRIMARY KEY,
    order_id INTEGER NOT NULL
        REFERENCES demo_cardinality_331.orders(order_id),
    line_amount NUMERIC(12,2) NOT NULL
        CHECK (line_amount >= 0)
);

CREATE TABLE demo_cardinality_331.payments (
    payment_id INTEGER PRIMARY KEY,
    order_id INTEGER NOT NULL
        REFERENCES demo_cardinality_331.orders(order_id),
    paid_amount NUMERIC(12,2) NOT NULL
        CHECK (paid_amount >= 0)
);

CREATE TABLE demo_cardinality_331.shipments (
    shipment_id INTEGER PRIMARY KEY,
    order_id INTEGER NOT NULL
        REFERENCES demo_cardinality_331.orders(order_id),
    shipped_on DATE NOT NULL
);
```

The constraints guarantee:

- Each customer has a unique `customer_id`.
- Each order has a unique `order_id`.
- Every row in `order_items`, `payments`, and `shipments` references an existing order.
- **There is no `UNIQUE(order_id)` on the three child tables**, because business rules allow one order to have multiple line items, multiple payments, and multiple shipments.

Relationships:

```text
customers  1 ──< N orders
orders     1 ──< N order_items
orders     1 ──< N payments
orders     1 ──< N shipments
```

The `1 ──< N` notation means a single parent row can relate to multiple child rows.

### 3.2. Inserting Four Customers

```sql
INSERT INTO demo_cardinality_331.customers
    (customer_id, customer_name)
VALUES
    (1, 'An'),
    (2, 'Binh'),
    (3, 'Chi'),
    (4, 'Dung');
```

Customer `Dung` has no orders, to illustrate `NULL`-extended rows in a `LEFT JOIN`.

### 3.3. Inserting Six Orders

```sql
INSERT INTO demo_cardinality_331.orders
    (order_id, customer_id, ordered_on, status, order_total)
VALUES
    (101, 1, DATE '2025-06-01', 'paid',    120),
    (102, 1, DATE '2025-06-01', 'paid',     50),
    (103, 1, DATE '2025-06-02', 'pending',  20),
    (104, 2, DATE '2025-06-02', 'paid',     90),
    (105, 3, DATE '2025-06-03', 'paid',     60),
    (106, 3, DATE '2025-06-03', 'paid',     90);
```

Total across all six orders:

\[
120+50+20+90+60+90=430
\]

Total across the **five `paid` orders**:

\[
120+50+90+60+90=410
\]

Orders `104` and `106` both have `order_total=90`, demonstrating why you cannot use `SUM(DISTINCT order_total)` to "fix" a join that multiplies rows.

### 3.4. Inserting 11 Order Items

```sql
INSERT INTO demo_cardinality_331.order_items
    (item_id, order_id, line_amount)
VALUES
    (1001, 101, 70),
    (1002, 101, 50),
    (1003, 102, 20),
    (1004, 102, 20),
    (1005, 102, 10),
    (1006, 103, 20),
    (1007, 104, 40),
    (1008, 104, 50),
    (1009, 105, 60),
    (1010, 106, 50),
    (1011, 106, 40);
```

Each order has one or more line items, and the per-order sum of `line_amount` equals `order_total` in this training dataset.

| Order | Line count | Line sum |
| ---: | ---: | ---: |
| 101 | 2 | 120 |
| 102 | 3 | 50 |
| 103 | 1 | 20 |
| 104 | 2 | 90 |
| 105 | 1 | 60 |
| 106 | 2 | 90 |
| **Total** | **11** | **430** |

### 3.5. Inserting 9 Payments

```sql
INSERT INTO demo_cardinality_331.payments
    (payment_id, order_id, paid_amount)
VALUES
    (501, 101, 70),
    (502, 101, 50),
    (503, 102, 50),
    (504, 104, 40),
    (505, 104, 50),
    (506, 105, 60),
    (507, 106, 20),
    (508, 106, 30),
    (509, 106, 40);
```

Order 103 is `pending` and has no payments yet. The remaining paid orders have between one and three payments each.

### 3.6. Inserting 8 Shipments

```sql
INSERT INTO demo_cardinality_331.shipments
    (shipment_id, order_id, shipped_on)
VALUES
    (601, 101, DATE '2025-06-02'),
    (602, 101, DATE '2025-06-03'),
    (603, 101, DATE '2025-06-04'),
    (604, 102, DATE '2025-06-03'),
    (605, 103, DATE '2025-06-04'),
    (606, 104, DATE '2025-06-03'),
    (607, 104, DATE '2025-06-05'),
    (608, 106, DATE '2025-06-05');
```

Order 105 has not been shipped yet. A single order can be shipped multiple times; `shipments.order_id` is **not unique**.

### 3.7. Overview of Sizes and Multiplicities per Order

| Order | Customer | Order total | Line items | Payments | Shipments |
| ---: | ---: | ---: | ---: | ---: | ---: |
| 101 | 1 | 120 | 2 | 2 | 3 |
| 102 | 1 | 50 | 3 | 1 | 1 |
| 103 | 1 | 20 | 1 | 0 | 1 |
| 104 | 2 | 90 | 2 | 2 | 2 |
| 105 | 3 | 60 | 1 | 1 | 0 |
| 106 | 3 | 90 | 2 | 3 | 1 |
| **Total** | | **430** | **11** | **9** | **8** |

This table is the key to calculating row counts after each `JOIN` by hand **without depending on the optimizer**.

## 4. A Single 1:N Relationship Repeats Parent Rows

### 4.1. INNER JOIN customers → orders

```sql
SELECT
    c.customer_id,
    c.customer_name,
    o.order_id,
    o.order_total
FROM demo_cardinality_331.customers AS c
JOIN demo_cardinality_331.orders AS o
  ON o.customer_id = c.customer_id
ORDER BY c.customer_id, o.order_id;
```

The result has **6 rows**:

| Customer | Order | Order total |
| --- | ---: | ---: |
| An | 101 | 120 |
| An | 102 | 50 |
| An | 103 | 20 |
| Binh | 104 | 90 |
| Chi | 105 | 60 |
| Chi | 106 | 90 |

Customer `Dung` has no orders and therefore does not appear in an `INNER JOIN`.

Notice that customer `An` has three orders, so An's customer details appear **three times**. That is a **fanout of 3** from customer An to orders.

### 4.2. LEFT JOIN Preserves Customers Without Orders

```sql
SELECT
    c.customer_id,
    c.customer_name,
    o.order_id,
    o.order_total
FROM demo_cardinality_331.customers AS c
LEFT JOIN demo_cardinality_331.orders AS o
  ON o.customer_id = c.customer_id
ORDER BY c.customer_id, o.order_id;
```

The result has **7 rows**: the same six order rows above, plus one row for Dung with `NULL` in all columns from `o`.

Why is it 7 rather than 6 or 4?

- Customer An: 3 rows.
- Binh: 1 row.
- Chi: 2 rows.
- Dung: 1 null-extended row because Dung has no orders.

Total:

\[
3+1+2+1=7
\]

### 4.3. Counting Correctly After LEFT JOIN

```sql
SELECT
    COUNT(*) AS joined_rows,
    COUNT(o.order_id) AS real_orders,
    COUNT(DISTINCT c.customer_id) AS distinct_customers
FROM demo_cardinality_331.customers AS c
LEFT JOIN demo_cardinality_331.orders AS o
  ON o.customer_id = c.customer_id;
```

Result:

| `joined_rows` | `real_orders` | `distinct_customers` |
| ---: | ---: | ---: |
| 7 | 6 | 4 |

`COUNT(*)` counts the null-extended row for the customer without orders. `COUNT(o.order_id)` does not count that row because the right-side order key is `NULL`. `COUNT(DISTINCT c.customer_id)` counts unique customers.

Do not call all three numbers "number of customers" or "number of orders" without specifying the exact grain being counted.

## 5. Two Independent Child Tables Multiply Each Other's Multiplicity

This is the most common cause of bloated intermediate results in reporting: joining **two different 1:N relationships** onto the same parent table.

```sql
SELECT
    o.order_id,
    p.payment_id,
    p.paid_amount,
    s.shipment_id
FROM demo_cardinality_331.orders AS o
LEFT JOIN demo_cardinality_331.payments AS p
  ON p.order_id = o.order_id
LEFT JOIN demo_cardinality_331.shipments AS s
  ON s.order_id = o.order_id
ORDER BY o.order_id, p.payment_id, s.shipment_id;
```

### 5.1. Why Does Order 101 Produce Six Rows?

Order 101 has:

```text
Payments: 501, 502       → 2 rows
Shipments: 601, 602, 603 → 3 rows
```

When both are joined on `order_id=101`, every payment combines with every shipment:

| order_id | payment_id | shipment_id |
| ---: | ---: | ---: |
| 101 | 501 | 601 |
| 101 | 501 | 602 |
| 101 | 501 | 603 |
| 101 | 502 | 601 |
| 101 | 502 | 602 |
| 101 | 502 | 603 |

The row count is:

\[
2 \times 3=6
\]

There is no business relationship in the schema saying "payment 501 belongs specifically to shipment 601"; SQL only knows both belong to order 101, so it generates every combination that satisfies the join conditions.

### 5.2. LEFT JOIN Formula per Order

If an order has:

- \(p\) payments.
- \(s\) shipments.

With two independent `LEFT JOIN`s where either child table may have zero matching rows, the number of rows generated for that order is:

\[
\max(p,1)\times\max(s,1)
\]

Because an unmatched side still produces **one `NULL`-extended row**, not 0.

Applying this to our dataset:

| Order | `p` | `s` | Rows after two LEFT JOINs |
| ---: | ---: | ---: | ---: |
| 101 | 2 | 3 | 6 |
| 102 | 1 | 1 | 1 |
| 103 | 0 | 1 | 1 |
| 104 | 2 | 2 | 4 |
| 105 | 1 | 0 | 1 |
| 106 | 3 | 1 | 3 |
| **Total** | 9 | 8 | **16** |

From **6 orders**, the join produces **16 rows**—an overall average fanout of \(16/6\approx2.67\).

Some orders generate only 1 row, while orders with multiple payments **and** multiple shipments inflate the intermediate result.

### 5.3. Checking Step by Step

```sql
SELECT COUNT(*) AS orders_count
FROM demo_cardinality_331.orders;
-- 6

SELECT COUNT(*) AS after_payments
FROM demo_cardinality_331.orders AS o
LEFT JOIN demo_cardinality_331.payments AS p
  ON p.order_id = o.order_id;
-- 10: 9 real payments + 1 unpaid order

SELECT COUNT(*) AS after_payments_and_shipments
FROM demo_cardinality_331.orders AS o
LEFT JOIN demo_cardinality_331.payments AS p
  ON p.order_id = o.order_id
LEFT JOIN demo_cardinality_331.shipments AS s
  ON s.order_id = o.order_id;
-- 16
```

If you only look at the 6 rows of `orders` and the 6 rows produced by a final `GROUP BY order_id`, you can easily overlook the 16-row intermediate result.

### 5.4. INNER JOIN of Two Child Tables

```sql
SELECT COUNT(*) AS joined_rows
FROM demo_cardinality_331.orders AS o
JOIN demo_cardinality_331.payments AS p
  ON p.order_id = o.order_id
JOIN demo_cardinality_331.shipments AS s
  ON s.order_id = o.order_id;
```

Returns **14 rows**:

\[
(2\times3)+(1\times1)+(2\times2)+(3\times1)
=6+1+4+3=14
\]

Order 103 has no payments and order 105 has no shipments, so both disappear from the `INNER JOIN` result.

This join does not produce "one row per order"; it produces "one row per **payment–shipment pair** belonging to the same order." Distinguish whether that is an **intended business relationship** or merely a side effect of SQL join semantics.

## 6. Large Intermediate Results Can Corrupt SUM

After two `LEFT JOIN`s, each `o.order_total` repeats as many times as there are payment–shipment combinations.

```sql
SELECT
    SUM(o.order_total) AS wrong_order_total,
    SUM(p.paid_amount) AS wrong_payment_total,
    COUNT(s.shipment_id) AS wrong_shipment_count
FROM demo_cardinality_331.orders AS o
LEFT JOIN demo_cardinality_331.payments AS p
  ON p.order_id = o.order_id
LEFT JOIN demo_cardinality_331.shipments AS s
  ON s.order_id = o.order_id;
```

Result:

| Metric | Result after JOIN | Correct figure at original grain |
| --- | ---: | ---: |
| Sum of `order_total` | 1480 | 430 |
| Sum of `paid_amount` | 740 | 410 |
| Count of `shipment_id` | 15 | 8 |

### 6.1. Why Did Order Total Become 1480 Instead of 430?

Each order is repeated according to the last column of the table in Section 5.2:

```text
101: 120 × 6 = 720
102:  50 × 1 =  50
103:  20 × 1 =  20
104:  90 × 4 = 360
105:  60 × 1 =  60
106:  90 × 3 = 270
------------------
Incorrect total 1480
```

Each order's value did not change, but **the number of times it was added into the sum increased**.

### 6.2. Why Did Payment Total Become 740 Instead of 410?

Each payment is repeated by the number of shipments matching its order:

```text
101: (70 + 50) × 3 = 360
102:  50       × 1 =  50
104: (40 + 50) × 2 = 180
105:  60       × 1 =  60  (no shipment, LEFT JOIN still keeps one row)
106: (20+30+40)× 1 =  90
-----------------------
Incorrect total      740
```

### 6.3. Do Not "Fix" This with SUM(DISTINCT)

```sql
SELECT
    SUM(DISTINCT o.order_total) AS tempting_but_wrong
FROM demo_cardinality_331.orders AS o
LEFT JOIN demo_cardinality_331.payments AS p
  ON p.order_id = o.order_id
LEFT JOIN demo_cardinality_331.shipments AS s
  ON s.order_id = o.order_id;
```

The result is:

\[
20+50+60+90+120=340
\]

because orders 104 and 106 both have a total of 90, yet `SUM(DISTINCT ...)` counts **the value 90 only once**. The true sum is 430.

`DISTINCT` on a **monetary amount** does not mean "once per order." To sum each order once, you must preserve or restore the grain of **one row per `order_id`**.

### 6.4. When Is COUNT(DISTINCT) Valid?

If you need to count unique orders in an already-joined result:

```sql
SELECT
    COUNT(DISTINCT o.order_id) AS unique_orders,
    COUNT(DISTINCT p.payment_id) AS unique_payments,
    COUNT(DISTINCT s.shipment_id) AS unique_shipments
FROM demo_cardinality_331.orders AS o
LEFT JOIN demo_cardinality_331.payments AS p
  ON p.order_id = o.order_id
LEFT JOIN demo_cardinality_331.shipments AS s
  ON s.order_id = o.order_id;
```

Returns **6, 9, 8**. This is a valid way to count **distinct identifiers**, but it does not fix monetary totals and **does not reduce the join work that already happened before `DISTINCT` was evaluated**.

If the goal is merely to count orders, you usually do not need to join multiple child tables in the first place.

## 7. Reducing Intermediate Results by Pre-Aggregating Child Tables

When you need one row per order with total payments and shipment count, aggregate each child table to the **exact `order_id` grain** before joining.

```sql
WITH
payment_by_order AS (
    SELECT
        order_id,
        COUNT(*) AS payment_count,
        SUM(paid_amount) AS amount_paid
    FROM demo_cardinality_331.payments
    GROUP BY order_id
),
shipment_by_order AS (
    SELECT
        order_id,
        COUNT(*) AS shipment_count
    FROM demo_cardinality_331.shipments
    GROUP BY order_id
)
SELECT
    o.order_id,
    o.customer_id,
    o.order_total,
    COALESCE(p.payment_count, 0) AS payment_count,
    COALESCE(p.amount_paid, 0::numeric) AS amount_paid,
    COALESCE(s.shipment_count, 0) AS shipment_count
FROM demo_cardinality_331.orders AS o
LEFT JOIN payment_by_order AS p
    ON p.order_id = o.order_id
LEFT JOIN shipment_by_order AS s
    ON s.order_id = o.order_id
ORDER BY o.order_id;
```

Result:

| Order | Order total | Payments | Amount paid | Shipments |
| ---: | ---: | ---: | ---: | ---: |
| 101 | 120 | 2 | 120 | 3 |
| 102 | 50 | 1 | 50 | 1 |
| 103 | 20 | 0 | 0 | 1 |
| 104 | 90 | 2 | 90 | 2 |
| 105 | 60 | 1 | 60 | 0 |
| 106 | 90 | 3 | 90 | 1 |

There are **6 rows**, one per order. Each aggregated CTE has **at most one row per `order_id`**. The two `LEFT JOIN`s no longer multiply child rows against each other.

### 7.1. Why Is the Result Correct?

`payment_by_order` has a unique logical key `order_id` thanks to `GROUP BY`. For any given order, joining to that CTE returns at most one row.

Likewise, `shipment_by_order` has at most one row per order.

Therefore:

```text
6 orders
LEFT JOIN payment_by_order  → 6 rows
LEFT JOIN shipment_by_order → 6 rows
```

If no child rows exist, the right-side aggregated columns are `NULL`; `COALESCE` converts them to 0 under the convention "no payments/shipments."

**Be careful with `NULL`:** In the sample table, `paid_amount` is declared `NOT NULL`, so every sum is a known figure. If source data can contain unknown amounts, `SUM` returning `NULL` may mean something different from having zero payments; in such cases preserve known/unknown counts instead of applying `COALESCE` everywhere blindly.

### 7.2. Aggregating by Customer After Fixing the Grain

```sql
WITH payment_by_order AS (
    SELECT order_id, SUM(paid_amount) AS amount_paid
    FROM demo_cardinality_331.payments
    GROUP BY order_id
),
order_facts AS (
    SELECT
        o.order_id,
        o.customer_id,
        o.order_total,
        COALESCE(p.amount_paid, 0::numeric) AS amount_paid
    FROM demo_cardinality_331.orders AS o
    LEFT JOIN payment_by_order AS p
      ON p.order_id = o.order_id
)
SELECT
    c.customer_id,
    c.customer_name,
    COUNT(f.order_id) AS order_count,
    COALESCE(SUM(f.order_total), 0::numeric) AS all_order_total,
    COALESCE(SUM(f.amount_paid), 0::numeric) AS amount_paid
FROM demo_cardinality_331.customers AS c
LEFT JOIN order_facts AS f
  ON f.customer_id = c.customer_id
GROUP BY c.customer_id, c.customer_name
ORDER BY c.customer_id;
```

Result:

| Customer | Orders | Order total | Amount paid |
| --- | ---: | ---: | ---: |
| An | 3 | 190 | 170 |
| Binh | 1 | 90 | 90 |
| Chi | 2 | 150 | 150 |
| Dung | 0 | 0 | 0 |
| **Total** | **6** | **430** | **410** |

This performs two deliberate grain transitions:

1. Roll child metrics up to **one row per order**.
2. Aggregate from orders up to **one row per customer**.

### 7.3. Do Not Join Unused Data

If the report only needs `order_count` and `all_order_total`, do not reference `payments` or `shipments` at all:

```sql
SELECT
    c.customer_id,
    COUNT(o.order_id) AS order_count,
    COALESCE(SUM(o.order_total), 0::numeric) AS order_total
FROM demo_cardinality_331.customers AS c
LEFT JOIN demo_cardinality_331.orders AS o
  ON o.customer_id = c.customer_id
GROUP BY c.customer_id
ORDER BY c.customer_id;
```

Removing unnecessary JOINs typically reduces both execution cost and the risk of corrupting the grain. This is a query-design improvement, independent of indexing tricks.

## 8. EXISTS and NOT EXISTS Instead of JOIN for Existence Checks

Consider the question:

> Which customers have at least one paid order?

If written as:

```sql
SELECT c.customer_id, c.customer_name
FROM demo_cardinality_331.customers AS c
JOIN demo_cardinality_331.orders AS o
  ON o.customer_id = c.customer_id
WHERE o.status = 'paid'
ORDER BY c.customer_id;
```

customer An appears **twice** because An has two paid orders. Customer Chi also appears twice. The query returns **5 rows**, even though only **3 customers** satisfy the condition.

You could write `SELECT DISTINCT`, but if you only need **existence** of at least one order, `EXISTS` expresses the intent more directly:

```sql
SELECT c.customer_id, c.customer_name
FROM demo_cardinality_331.customers AS c
WHERE EXISTS (
    SELECT 1
    FROM demo_cardinality_331.orders AS o
    WHERE o.customer_id = c.customer_id
      AND o.status = 'paid'
)
ORDER BY c.customer_id;
```

Returns **3 customers**: An, Binh, Chi. There is no business reason to multiply customer rows when the question only checks existence.

Similarly, to find customers with no orders:

```sql
SELECT c.customer_id, c.customer_name
FROM demo_cardinality_331.customers AS c
WHERE NOT EXISTS (
    SELECT 1
    FROM demo_cardinality_331.orders AS o
    WHERE o.customer_id = c.customer_id
)
ORDER BY c.customer_id;
```

Returns only **Dung**.

### 8.1. Semi Join and Anti Join

The optimizer can execute `EXISTS` as a **semi join**: it checks whether the left-side row has at least one match, without returning all combinations from the right side.

`NOT EXISTS` typically maps to an **anti join**: keeping left-side rows that have no matches.

Do not assume every `WHERE EXISTS` optimizes to the exact same plan across every DBMS or when complex functions are involved; semantically, however, it never multiplies left-side rows the way an `INNER JOIN` returning every matched pair does.

### 8.2. What If Data from Every Payment Is Actually Needed?

When a report genuinely requires one row per **payment transaction**, joining `orders` to `payments` is appropriate:

```sql
SELECT
    p.payment_id,
    p.order_id,
    o.customer_id,
    p.paid_amount
FROM demo_cardinality_331.payments AS p
JOIN demo_cardinality_331.orders AS o
  ON o.order_id = p.order_id
ORDER BY p.payment_id;
```

The query returns **9 rows**, matching the intended grain of one row per payment. Fanout is not a bug when the required output grain actually is payment.

**Do not try to deduplicate legitimate detail rows just to force every SQL query to return one row per order.**

## 9. Row Multiplicity Explosion from Incorrect JOIN Keys

### 9.1. Missing the JOIN Condition

```sql
-- DO NOT use if the goal is to match customers with their own orders.
SELECT COUNT(*)
FROM demo_cardinality_331.customers AS c
CROSS JOIN demo_cardinality_331.orders AS o;
```

This yields 4 customers × 6 orders = **24 rows**. This is a Cartesian product:

\[
|\mathrm{CROSS\ JOIN}| = |C|\times|O| = 4\times6=24
\]

`CROSS JOIN` has legitimate uses, such as generating every date × store combination. It is only an error when the author **omitted the matching key condition** while still expecting a customer–order relationship.

The syntax:

```sql
FROM demo_cardinality_331.customers AS c,
     demo_cardinality_331.orders AS o
```

without a join predicate carries the same Cartesian product semantics. Do not mistake listing two tables in `FROM` for the engine automatically inferring foreign keys to join them properly.

### 9.2. Joining on a Non-Unique Key

If an order has multiple shipments and you join on `order_id`, you cannot expect one row per order: `order_id` is not unique in the child table.

A product or category dimension table can also hold **multiple historical versions** for the same product ID. If you join only on `product_id` and omit the effective-time condition, a single sale can match multiple dimension versions and multiply revenue.

Conceptual example:

```sql
-- Structural example only; these two tables were not created in the dataset.
SELECT f.sale_id, d.product_category
FROM sales AS f
JOIN product_dimension_history AS d
  ON d.product_id = f.product_id;
```

If `product_dimension_history` has three versions for the same product, one sale can appear three times. Typically you need:

```sql
ON d.product_id = f.product_id
AND f.sold_at >= d.valid_from
AND f.sold_at <  d.valid_to
```

and you must **ensure validity intervals for the same product do not overlap**. Adding time predicates alone is not enough if the dimension itself contains overlapping intervals.

### 9.3. Dropping Part of a Composite Key

Suppose the business key is:

```text
(tenant_id, external_order_id)
```

Two tenants both have order code `ORD-001`. If a `JOIN` matches only on `external_order_id`, rows from the two tenants cross-match, inflating row counts and potentially leaking metrics between tenants.

You must join on the complete key:

```sql
ON t.tenant_id = s.tenant_id
AND t.external_order_id = s.external_order_id
```

This is a **data correctness** issue, not just an optimization issue. No index can fix a join condition that omits part of the identifying key.

### 9.4. OR Inside a JOIN Condition

```sql
ON a.primary_key = b.key
OR a.alternate_key = b.key
```

can cause a single row in A to match **multiple rows in B**, even when multiple valid match paths exist. It can also make selectivity much harder for the optimizer to estimate.

When you need to prioritize the primary key before the alternate key, express the rule explicitly—for instance via separate branches, a key-mapping table, `LATERAL` with ordered candidate selection, or a reconciliation step. `OR` does not guarantee "pick only one row from the right side."

## 10. Other Sources of Fanout Beyond Two Child Tables

### 10.1. Many-to-Many JOINs

A product can belong to multiple promotions, and a promotion can cover multiple products. Without a carefully chosen grain, joining through the bridge table can generate many combinations.

Underlying structure:

```text
products 1 ──< product_promotions >── 1 promotions
```

Such a query is correct when you want **every product–promotion pair**, but wrong if you want **one row per product** and compute `SUM(product_price)` after the join.

### 10.2. Range JOINs or Inequality Predicates

```sql
ON e.occurred_at >= w.start_at
AND e.occurred_at < w.end_at
```

A single event can fall into **multiple overlapping windows**, yielding a one-to-many match. For rolling-window calculations this may be valid, but you need to anticipate the match multiplicity.

Wide intervals or densely overlapping ranges can create massive intermediate results even when neither input table is large on its own.

### 10.3. UNNEST, jsonb_array_elements, and generate_series

Intermediate row counts can grow **without joining another regular table**:

```sql
SELECT
    o.order_id,
    g.n
FROM demo_cardinality_331.orders AS o
CROSS JOIN generate_series(1, 5) AS g(n)
ORDER BY o.order_id, g.n;
```

Six orders × 5 values = **30 rows**.

Similarly, `UNNEST` expands an array into multiple rows, and `jsonb_array_elements` expands JSON array elements into rows. If you then join another 1:N child table afterward, rows multiply further.

### 10.4. Recursive CTEs

A recursive CTE traversing a tree or graph can produce multiple paths to the same node. With `UNION ALL`, each path produces a row that can repeat nodes, which is especially dangerous if the graph contains cycles and the query lacks proper termination controls.

Depth, branching factor, termination conditions, and cycle prevention determine the intermediate row count. Do not look only at the number of final vertices and assume a recursive CTE will be cheap.

### 10.5. UNION ALL

`UNION ALL` appends rows from all branches without deduplication. If multiple branches return the same entity, the output contains duplicate copies under bag semantics. `UNION` removes duplicates, but you must account for deduplication cost and ensure the comparison columns are right.

### 10.6. GROUPING SETS, ROLLUP, and CUBE

A dataset can be aggregated at **multiple levels** in a single SQL query. `GROUPING SETS`, `ROLLUP`, and `CUBE` produce multiple subtotal/total rows across levels; this is intentional, but if the application assumes every row shares the same grain, it will double-count detail rows alongside totals.

When output spans multiple aggregation levels, inspect `GROUPING(...)` or an explicit level label so totals are not added onto details.

## 11. Cardinality Estimation Is a Prediction, Not an Actual COUNT(*)

The query planner must choose join order and physical algorithms **before executing the query**. It cannot run every possible join combination by default just to measure exact row counts before picking a plan.

Therefore, the optimizer uses statistics, constraints, and selectivity models to predict:

- How many rows remain in each table after `WHERE`.
- How frequently each key value appears.
- How many matching pairs each `JOIN` is expected to emit.
- How many distinct groups `GROUP BY` will produce.
- How much memory sort/hash operators will need.
- Whether an index scan, sequential scan, nested loop, hash join, or merge join is more favorable.

### 11.1. Selectivity

If a table has one million orders and the predicate:

```sql
WHERE status = 'paid'
```

is estimated to retain 80% of the rows, then:

\[
\text{rows after filtering}
\approx 1\,000\,000 \times 0.8
=800\,000
\]

The **0.8** factor must come from appropriate statistics or models, not arbitrary guessing. If the true fraction of `paid` orders is 99%, the planner predicts 800,000 instead of 990,000; that error can propagate into subsequent JOINs.

### 11.2. Estimating Equi-JOINs via Number of Distinct Values

Under relatively uniform distributions and without complicating factors, a simple intuition formula is:

\[
|A\bowtie B|
\approx
\frac{|A|\times|B|}
{\max(NDV(A.k), NDV(B.k))}
\]

This is an **intuitive formula**, not PostgreSQL's sole algorithm. It does not automatically handle outer joins, NULLs, skewed data, multiple predicates, special constraints, or cross-column dependencies.

Applying it to `orders` and `payments` in our sample dataset:

- `orders` has 6 rows and 6 distinct `order_id` values.
- `payments` has 9 rows and 5 distinct `order_id` values.
- `9/6` is not a uniform payment count per order, since some orders have 0 payments and one has 3.

Simple estimate:

\[
\frac{6\times9}{\max(6,5)}=9
\]

For `INNER JOIN orders–payments`, the **actual result also happens to be 9 rows** because each payment references exactly one valid order. Still, this does not guarantee every other JOIN will be estimated accurately.

### 11.3. Skewed Data Breaks Uniform Distribution Assumptions

Consider a production system:

```text
10,000 customers
1,000,000 orders
```

The average is 100 orders per customer. Yet the actual distribution might be:

```text
1 large enterprise customer: 400,000 orders
Remaining 9,999 customers: 600,000 orders
```

If you filter specifically for the large enterprise customer, predicting "about 100 orders" is wildly off. An index-based strategy that works well for typical customers can perform poorly for a customer with hundreds of thousands of orders.

Values that occur unusually frequently are tracked as **most common values (MCVs)**. Good statistics need to capture that skew whenever possible.

### 11.4. Multiple Filter Predicates Can Be Correlated

Suppose in a system:

- Most `status='cancelled'` orders are very old.
- Most recent orders have `status='pending'`.

The predicate:

```sql
WHERE ordered_on >= DATE '2025-06-01'
  AND status = 'cancelled'
```

does not necessarily have selectivity equal to:

\[
P(\text{recent order})\times P(\text{cancelled})
\]

because the two columns **are correlated**. If the planner assumes independence, its post-filter row estimate can be significantly wrong.

Distinguish these cases:

- **Single-column skew:** one value is disproportionately common.
- **Multi-column correlation:** knowing column A helps predict column B.
- **Cross-table correlation:** matching rows cluster around particular keys or predicate pairs; harder to model.
- **Stale statistics:** data changed significantly since the last `ANALYZE`.

## 12. Reading Estimated Rows and Actual Rows from EXPLAIN

PostgreSQL provides:

```sql
EXPLAIN
SELECT
    o.order_id,
    p.payment_id,
    s.shipment_id
FROM demo_cardinality_331.orders AS o
LEFT JOIN demo_cardinality_331.payments AS p
  ON p.order_id = o.order_id
LEFT JOIN demo_cardinality_331.shipments AS s
  ON s.order_id = o.order_id;
```

`EXPLAIN` does not execute this read-only query; it displays the **predicted plan**: scan, join, and sort/aggregate nodes; estimated `rows=...` and `width=...`; and estimated `cost=...`.

To measure **actual** row counts, run:

```sql
EXPLAIN (ANALYZE, BUFFERS)
SELECT
    o.order_id,
    p.payment_id,
    s.shipment_id
FROM demo_cardinality_331.orders AS o
LEFT JOIN demo_cardinality_331.payments AS p
  ON p.order_id = o.order_id
LEFT JOIN demo_cardinality_331.shipments AS s
  ON s.order_id = o.order_id;
```

On the sample dataset, the logical output row count of the **final join** is **16**, while the specific plan shape (hash/nested loop/merge), estimated rows, and timings depend on the DBMS, version, and statistics.

### 12.1. An Illustrative Plan Reading Example

This is a **simulated diagram**, not fixed literal PostgreSQL stdout:

```text
Hash Left Join  (cost=... rows=12 width=...)
  (actual time=... rows=16 loops=1)
  Hash Cond: ...
  -> Hash Left Join  (... rows=9 ...)
       (actual ... rows=10 loops=1)
       -> Seq Scan on orders (...)
            (actual ... rows=6 loops=1)
       -> Hash ...
            -> Seq Scan on payments (...)
                 (actual ... rows=9 loops=1)
  -> Hash ...
       -> Seq Scan on shipments (...)
            (actual ... rows=8 loops=1)
```

The values `actual rows=6,9,8,10,16` match the dataset sizes and illustrated join order. The planner may choose a different join order and still emit 16 final rows.

### 12.2. Plan Fields to Read

| Field | Meaning |
| --- | --- |
| `cost=startup..total` | Optimizer's relative cost estimate, not milliseconds |
| `rows=...` | **Estimated** number of rows the node will emit per execution |
| `width=...` | Estimated average row width in bytes |
| `actual time=...` | Measured execution time during `ANALYZE` |
| `actual rows=...` | Average number of rows the node returned **per execution** |
| `loops=...` | Number of times the node was executed |
| `Rows Removed by Filter` | Rows discarded by a filter predicate at that node |
| `Buffers: shared hit/read ...` | Buffer/page access statistics |
| `Sort Method` | Sort strategy, memory used, or temp disk spill |
| `Hash Batches` / `Memory Usage` | Hash table memory usage and batch splitting if any |

`cost` is an internal unit used to compare plans. It is **not money**, not a row count, and not an actual wall-clock duration.

### 12.3. Actual Rows and Loops: A Crucial Trap

For a node executed once:

```text
actual rows=16 loops=1
```

you get 16 output rows from that node.

In a nested loop, however, the inner node may run many times:

```text
Index Scan on payments (... actual rows=2 loops=1000)
```

`actual rows` is the **average per loop**, not the total rows across all loops. To approximate the total rows emitted by the node, multiply:

\[
\text{actual rows per loop}\times\text{loops}
\]

In the example above: roughly \(2\times1000=2000\) rows. Some plan numbers are rounded, so this product can be an approximation.

**Do not mechanically compare `actual rows=2` on the inner node with `rows=2` and conclude the whole join is cheap**: 1,000 iterations can still incur substantial I/O or CPU work.

### 12.4. Spotting Where Row Counts Expand

A helpful way to read a plan is to trace the row flow:

```text
Scan orders:            6 rows
Left join payments:    10 rows
Left join shipments:   16 rows
Aggregate by order:     6 rows
```

The final result has 6 groups, yet 16 rows flowed into the aggregate. On large tables, this ratio can be orders of magnitude higher.

In multi-level plans, locate the first node where `actual rows` jumps unexpectedly relative to its inputs or expected grain, or where `actual rows` diverges sharply from estimated `rows`. That is usually where you should investigate join conditions, statistics, and how the query answers the business question.

### 12.5. EXPLAIN ANALYZE Actually Executes the SQL

`EXPLAIN (ANALYZE)` **executes the query** to measure it. For a read-only `SELECT`, it consumes resources without modifying table rows. For `INSERT`, `UPDATE`, `DELETE`, or `MERGE`, it **will modify data**.

Never run `EXPLAIN ANALYZE UPDATE ...` in production just to "inspect the plan" without transaction controls, trigger awareness, and side-effect safeguards. For write statements, use plain `EXPLAIN` (without `ANALYZE`) for the predicted plan, or test safely in an isolated environment.

### 12.6. What About Parallel Nodes?

In parallel plans, `loops`, worker counts, `Gather`, and per-worker statistics require extra care when interpreting totals. Never arbitrarily sum `actual rows` across all plan nodes, because the same logical row passes through multiple layers and gets counted at each node.

The goal is to track **data flow at each step**, not to sum `actual rows` across every node into a "total query rows" figure.

## 13. Nested Loop, Hash Join, and Merge Join Must Still Emit Every Match

A JOIN can be executed using several physical algorithms. However, **the join algorithm cannot change SQL semantics**: if the two sides have 2 and 3 rows with the same key, an equi-join must emit all 6 combinations under bag semantics unless the SQL query itself contains conditions or operations that filter or reduce them.

### 13.1. Nested Loop Join

Intuitive model:

```text
for each outer row:
    find all inner rows matching the JOIN condition
    emit each matching pair
```

When the outer side is small and the inner side has a suitable index, a nested loop can be very efficient. But if the planner estimates 100 outer rows when there are actually 100,000, the inner scan may run hundreds of thousands of times.

Illustrative simulated plan:

```text
Nested Loop (...)
  -> Seq Scan on filtered_orders (... actual rows=100000 loops=1)
  -> Index Scan on payments (... actual rows=3 loops=100000)
```

The inner scan emits an average of 3 rows per loop, yet **100,000 loops** means roughly 300,000 rows returned from the inner side and 100,000 index lookups. Never look solely at `actual rows=3` and assume the node is small.

A nested loop can still be the right choice even on large data if each lookup is very fast and the outer filter is selective enough. Always read `loops`, timings, buffers, and emitted rows together.

### 13.2. Hash Join

A hash join typically builds a hash table on one input and probes it using keys from the other input. With duplicate keys, a hash join still produces every matching combination.

If the build side exceeds available memory, PostgreSQL splits it into multiple batches using temporary disk files. In `EXPLAIN (ANALYZE, BUFFERS)`, watch `Buckets`, `Batches`, `Memory Usage`, and any temp read/write counters that appear.

A hash join does not automatically `DISTINCT`, does not sum amounts per order, and does not prevent many-to-many fanout.

### 13.3. Merge Join

A merge join is often advantageous when both inputs are already sorted by the join key or can be sorted cheaply. When both sides contain runs of duplicate keys, it must still emit the Cartesian pairs for each matching key group.

If A has 100 rows with key `HOT` and B has 200 rows with key `HOT`, the valid output for that key alone is **20,000 pairs**. Both merge join and hash join must pay the cost of that multiplicity.

### 13.4. Matching Algorithms to Workloads

| Algorithm | Typically Useful When | Plan Risks to Inspect |
| --- | --- | --- |
| Nested Loop | Small outer side, efficient indexed inner lookup | High `loops`, repeated lookups, per-key fanout |
| Hash Join | Equi-join over sizable datasets | Hash memory, multiple batches, temp files |
| Merge Join | Both inputs already suitably ordered | Sort cost, large runs of duplicate keys |
| Semi/Anti Join | Only existence or non-existence is needed | Cannot replace JOIN when all detail rows are needed |

**Changing the physical join algorithm cannot fix a logically wrong join.** First establish the correct grain, then optimize the execution path.

## 14. Estimation Errors Compound Across Multiple Plan Nodes

The planner chooses a plan based on **estimates** prior to execution. If an early scan or filter estimate is wrong, that flawed estimate feeds into the cost calculations of all subsequent JOINs.

Hypothetical scenario:

```text
Node                 Estimated rows     Actual rows
---------------------------------------------------
Scan/filter A              100             10,000
Join with B                200            100,000
Join next C                400          2,000,000
GroupAggregate              50                500
```

In the end there are only 500 groups, yet the query processed 2 million rows prior to aggregation.

### 14.1. Consequences of Underestimation

The planner may:

- Pick a nested loop thinking the outer side has only a handful of rows, when in reality there are very many.
- Underestimate the number of rows entering a sort or hash.
- Choose a join order that blows up intermediate row counts early.
- Mispredict `GROUP BY` group counts, `DISTINCT` costs, or window function costs.
- Assume little memory is required, causing execution to spill into batches or temp disk files.

Overestimation can also hurt: the planner might choose a sequential scan and hash join with high startup overhead when in fact only a few keys needed to be looked up via an index.

### 14.2. Error Factor

When both values are positive:

\[
\text{error factor}=
\max\left(
\frac{\text{actual rows}}{\text{estimated rows}},
\frac{\text{estimated rows}}{\text{actual rows}}
\right)
\]

If `rows=100` while `actual rows=50000 loops=1`, the estimate is off by roughly a factor of **500**.

When `loops` is large, normalize estimated and actual rows onto the same **per-execution** basis before comparing. When actual rows is 0, handle it separately instead of dividing by zero.

### 14.3. Investigate Where the Error Begins

| Symptom | Possible Cause |
| --- | --- |
| Single-column filter estimate wrong | Stale statistics or non-uniform value frequencies |
| Multi-column filter estimate wrong | Cross-column correlation, missing combined statistics |
| Unexpected row explosion at JOIN | 1:N / N:M relationship, hot keys, incomplete JOIN key |
| Node with huge inner loops | Larger-than-expected outer side or excessive inner lookups |
| Hash/Sort spilling to disk | Row count, row width, memory limit, or skew |
| Small final output row count | Aggregate/DISTINCT reduces rows **after** intermediate expansion |

Do not assume every slow SQL query simply means "missing an index": your query logic might legitimately be generating millions of combinations exactly as written.

## 15. Skewed Data Can Throw Off JOIN Estimates by Hundreds of Times

The NDV-based formula and uniform distribution assumption are only approximations. Suppose tables A and B each have **10,000 rows**:

- Each table has **9,000 rows** with `key='HOT'`.
- The remaining 1,000 rows in each table have distinct keys matching one-to-one.
- Each table has **1,001 distinct keys**.

Actual JOIN row count:

\[
9{,}000\times9{,}000 + 1{,}000 = 81{,}001{,}000
\]

Using the simplified uniform formula:

\[
\frac{10{,}000\times10{,}000}{1{,}001}\approx99{,}900
\]

The estimate underpredicts reality by about **811 times**.

This dataset has a **hot key** making up 90% of both tables. The Cartesian product of the two large matching groups produces 81 million rows, even though each table only has 10,000 rows.

### 15.1. MCVs Help the Planner Understand Skew

PostgreSQL records **most common values (MCVs)** so the planner does not always have to assume uniformity.

If the `HOT` key is recorded with accurate frequencies, the planner can pick a better plan. However, **statistics do not eliminate 81 million real matching pairs** if the SQL query genuinely asks to enumerate every pair.

If the goal is merely "which keys exist in both A and B?", a semi join or per-key aggregation avoids emitting all pairs; if the goal really is listing every `HOT` pair, generating them is inherent to the problem.

### 15.2. Correlation Between Multiple Predicates

As in the earlier production example, `status='cancelled'` orders mostly have very old dates. A condition like:

```sql
WHERE status = 'cancelled'
  AND ordered_on >= DATE '2025-06-01'
```

cannot always be estimated by multiplying two independent selectivities. When columns depend on one another, the independence assumption mispredicts row counts.

Distinguish **single-column skew**, **intra-table column correlation**, and **cross-table dependencies**; no single statistics setting fixes all three automatically.

## 16. PostgreSQL Statistics: ANALYZE, pg_stats, and Extended Statistics

### 16.1. Gathering Statistics for the Practice Dataset

```sql
ANALYZE demo_cardinality_331.customers;
ANALYZE demo_cardinality_331.orders;
ANALYZE demo_cardinality_331.order_items;
ANALYZE demo_cardinality_331.payments;
ANALYZE demo_cardinality_331.shipments;
```

`ANALYZE` collects statistical summaries for the planner. It does not modify order data, though it does consume I/O and CPU and must be scheduled appropriately on very large tables.

In PostgreSQL, autovacuum/autoanalyze typically refreshes statistics based on configured thresholds. After a large bulk load that shifts row counts or distributions substantially, verify that statistics are up to date.

### 16.2. Inspecting Single-Column Statistics

```sql
SELECT
    attname,
    null_frac,
    n_distinct,
    most_common_vals,
    most_common_freqs,
    correlation
FROM pg_stats
WHERE schemaname = 'demo_cardinality_331'
  AND tablename = 'orders'
ORDER BY attname;
```

Columns:

| Column | Meaning |
| --- | --- |
| `null_frac` | Estimated fraction of NULL values |
| `n_distinct` | Estimated number of distinct values using PostgreSQL's encoding |
| `most_common_vals` | Recorded frequent values |
| `most_common_freqs` | Frequencies of those common values |
| `histogram_bounds` | Histogram bucket boundaries used for range selectivity |
| `correlation` | Correlation between logical column order and physical row order in the table |

`n_distinct` can be negative by convention to represent a fraction of total rows rather than literally "negative distinct values."

**Note:** `pg_stats.correlation` is **not** the correlation between `status` and `ordered_on`. It describes how closely the column's logical sort order aligns with physical heap order, which influences certain index-scan cost estimates.

### 16.3. Checking Table Statistics Status

```sql
SELECT
    schemaname,
    tablename,
    n_live_tup,
    n_mod_since_analyze,
    last_analyze,
    last_autoanalyze
FROM pg_stat_user_tables
WHERE schemaname = 'demo_cardinality_331'
ORDER BY tablename;
```

`n_live_tup` is an **estimate**, not an exact real-time `COUNT(*)`. Looking at `n_mod_since_analyze` and the latest analyze timestamp helps identify cases where table contents have drifted far from the statistics the planner is relying on.

### 16.4. Extended Statistics for Multiple Columns

PostgreSQL supports multi-column statistics:

```sql
CREATE STATISTICS demo_331_orders_customer_status
    (dependencies, mcv, ndistinct)
ON customer_id, status
FROM demo_cardinality_331.orders;

ANALYZE demo_cardinality_331.orders;
```

Statistics kinds:

- `dependencies`: models statistical functional dependencies.
- `mcv`: records common multi-column value combinations.
- `ndistinct`: tracks distinct value counts across column combinations.

These can improve estimates for combined filter predicates or `GROUP BY` on **the same table**, depending on the query shape and PostgreSQL version.

**Important limitation:** single-table extended statistics do not fully model correlations **across separate tables**. Do not assume running `CREATE STATISTICS` guarantees accurate join estimates everywhere.

### 16.5. Increasing the Statistics Target for a Column

```sql
ALTER TABLE demo_cardinality_331.orders
ALTER COLUMN customer_id SET STATISTICS 500;

ANALYZE demo_cardinality_331.orders;
```

The number 500 merely illustrates the syntax. A higher target gives finer-grained MCV/histogram detail for complex distributions, at higher collection and maintenance cost. On a 6-row sample table, it has no meaningful performance impact.

If the bug is a **missing tenant predicate in a JOIN**, increasing statistics will not fix it; you must fix the JOIN itself.

## 17. Indexes Speed Up Lookups, Not Turn 1:N into 1:1

PostgreSQL does not automatically create indexes on **referencing foreign-key columns** just because a `FOREIGN KEY` constraint exists. You can add them explicitly:

```sql
CREATE INDEX idx_demo331_orders_customer
ON demo_cardinality_331.orders (customer_id);

CREATE INDEX idx_demo331_items_order
ON demo_cardinality_331.order_items (order_id);

CREATE INDEX idx_demo331_payments_order
ON demo_cardinality_331.payments (order_id);

CREATE INDEX idx_demo331_shipments_order
ON demo_cardinality_331.shipments (order_id);
```

These indexes accelerate joins and child lookups by key, especially when the outer input is small and the inner table is probed repeatedly.

Even so, order 101 still has 2 payments × 3 shipments = 6 combinations. Two `LEFT JOIN`s still return **16 rows**, and summing `order_total` after fanout still gives the wrong amount.

### 17.1. Unique Indexes vs. Non-Unique Indexes

`PRIMARY KEY(orders.order_id)` guarantees one row per order. A regular index on `payments(order_id)` does not forbid multiple payments per order.

Do not add `UNIQUE(payments.order_id)` purely as a "tuning" hack when the business allows multiple payments per order. Instead, build a **pre-aggregated set keyed by `order_id`**, which has at most one row per key.

### 17.2. Partial Indexes for Filtered Queries

For example:

```sql
CREATE INDEX idx_demo331_paid_orders_date
ON demo_cardinality_331.orders (ordered_on, order_id)
WHERE status = 'paid';
```

If the workload frequently filters paid orders by date range, this index can help. On very small tables, however, an index is not automatically useful; PostgreSQL may prefer a sequential scan because it is cheaper.

Practical index decisions should rest on actual `WHERE`/`JOIN` patterns, table size, data distribution, write rate, and measured plans on representative data.

### 17.3. Do Not Rely on Planner Flags as a Permanent Fix

PostgreSQL offers settings such as `enable_nestloop`, `enable_hashjoin`, and `enable_mergejoin` for investigating plan alternatives. Disabling a join type just to force another plan can mask stale statistics or a query written at the wrong grain.

Sustainable remediation follows: **correct SQL → fresh statistics → appropriate indexes → measured plan**, rather than toggling optimizer flags.

## 18. Filter Early While Preserving OUTER JOIN Semantics

### 18.1. Filtering the Target Set of Orders

Suppose we only want paid orders from June 1 to before June 3:

```sql
WITH filtered_orders AS (
    SELECT *
    FROM demo_cardinality_331.orders
    WHERE status = 'paid'
      AND ordered_on >= DATE '2025-06-01'
      AND ordered_on <  DATE '2025-06-03'
)
SELECT o.order_id, p.payment_id
FROM filtered_orders AS o
LEFT JOIN demo_cardinality_331.payments AS p
    ON p.order_id = o.order_id
ORDER BY o.order_id, p.payment_id;
```

The filtered orders are **101, 102, 104** (3 orders). `LEFT JOIN payments` returns **2+1+2=5 rows**, down from 10 rows when including all 6 orders.

This illustrates the benefit of **narrowing the input scope**. Still, writing a CTE does not guarantee PostgreSQL materializes the filtered set beforehand; the optimizer may inline it or push filters down as semantics permit. Inspect `EXPLAIN` to see the real physical plan.

### 18.2. Filtering the Right Table in WHERE After LEFT JOIN Drops Parent Rows

If you want to keep every order, including orders without any payment >= 50:

```sql
SELECT o.order_id, p.payment_id, p.paid_amount
FROM demo_cardinality_331.orders AS o
LEFT JOIN demo_cardinality_331.payments AS p
  ON p.order_id = o.order_id
 AND p.paid_amount >= 50
ORDER BY o.order_id, p.payment_id;
```

The predicate in `ON` determines which payments match, while `LEFT JOIN` preserves the left-side orders.

If moved into `WHERE`:

```sql
-- Different semantics: excludes orders without a matching payment.
SELECT o.order_id, p.payment_id, p.paid_amount
FROM demo_cardinality_331.orders AS o
LEFT JOIN demo_cardinality_331.payments AS p
  ON p.order_id = o.order_id
WHERE p.paid_amount >= 50
ORDER BY o.order_id, p.payment_id;
```

the `NULL`-extended rows are discarded. That is a **SQL logic bug** if the application needed all orders retained, not merely a performance consideration.

### 18.3. Filtering Does Not Eliminate Remaining Fanout

Even if you filter down to just order 101, it still has two payments and three shipments, so two `LEFT JOIN`s still produce six rows. If the report only needs payment totals and shipment counts, **pre-aggregation** or **choosing the right grain** is the proper solution to intermediate row inflation.

## 19. When You Only Need One Child Row: LATERAL or ROW_NUMBER

A very different requirement from "count all shipments" is:

> For each order, include only details of its **most recent shipment**.

Here, one row per order is the exact business intent, and you can pick a single shipment deterministically.

### 19.1. PostgreSQL LEFT JOIN LATERAL

```sql
SELECT
    o.order_id,
    recent.shipment_id,
    recent.shipped_on
FROM demo_cardinality_331.orders AS o
LEFT JOIN LATERAL (
    SELECT
        s.shipment_id,
        s.shipped_on
    FROM demo_cardinality_331.shipments AS s
    WHERE s.order_id = o.order_id
    ORDER BY
        s.shipped_on DESC,
        s.shipment_id DESC
    LIMIT 1
) AS recent ON TRUE
ORDER BY o.order_id;
```

Returns **6 rows**, one per order:

| order_id | Latest shipment_id |
| ---: | ---: |
| 101 | 603 |
| 102 | 604 |
| 103 | 605 |
| 104 | 607 |
| 105 | `NULL` |
| 106 | 608 |

`LIMIT 1` sits **inside the correlated subquery per order**, selecting at most one shipment for **each** `o.order_id`. `ORDER BY shipped_on DESC, shipment_id DESC` includes a tie-breaker so the choice remains deterministic if multiple shipments share the same date.

### 19.2. ROW_NUMBER Over the Child Table

```sql
WITH ranked_shipments AS (
    SELECT
        shipment_id,
        order_id,
        shipped_on,
        ROW_NUMBER() OVER (
            PARTITION BY order_id
            ORDER BY shipped_on DESC, shipment_id DESC
        ) AS rn
    FROM demo_cardinality_331.shipments
)
SELECT
    o.order_id,
    s.shipment_id,
    s.shipped_on
FROM demo_cardinality_331.orders AS o
LEFT JOIN ranked_shipments AS s
  ON s.order_id = o.order_id
 AND s.rn = 1
ORDER BY o.order_id;
```

Also returns 6 rows. Placing `s.rn=1` inside `ON` keeps order 105, which has no shipments.

### 19.3. What NOT to Do

- Putting `LIMIT 1` at the **end** of the entire joined query returns one row **for the whole query**, not one row per order.
- `ROW_NUMBER() OVER (PARTITION BY order_id ORDER BY random())` makes non-deterministic picks and silently drops valid alternatives.
- Picking an arbitrary single payment before summing totals drops the order's other payments.

**Select a single child row only when business rules truly call for a single row.** If you need the sum of all payments, aggregate all payments by `order_id` before joining.

## 20. DISTINCT, GROUP BY, and Window Functions Do Not Erase Upstream Intermediate Costs

A query might output only **4 customer rows** even though its joins generated many more rows along the way.

```sql
SELECT
    c.customer_id,
    COUNT(DISTINCT o.order_id) AS order_count
FROM demo_cardinality_331.customers AS c
LEFT JOIN demo_cardinality_331.orders AS o
  ON o.customer_id = c.customer_id
LEFT JOIN demo_cardinality_331.payments AS p
  ON p.order_id = o.order_id
LEFT JOIN demo_cardinality_331.shipments AS s
  ON s.order_id = o.order_id
GROUP BY c.customer_id
ORDER BY c.customer_id;
```

The final result has **4 rows**, yet logically:

- Six orders joined across two child tables produce **16 rows**.
- Customer Dung without orders is kept as one `NULL`-extended row.
- Total rows entering the customer aggregation: **17 rows**.

In a real system, 17 can easily become tens of millions. `COUNT(DISTINCT)` still has to process a huge volume of intermediate values.

### 20.1. Remove JOINs That Serve No Metric

If the query only asks for order count per customer:

```sql
SELECT
    c.customer_id,
    COUNT(o.order_id) AS order_count
FROM demo_cardinality_331.customers AS c
LEFT JOIN demo_cardinality_331.orders AS o
  ON o.customer_id = c.customer_id
GROUP BY c.customer_id
ORDER BY c.customer_id;
```

Now only **7 rows** feed into customer aggregation instead of 17. The result is still 4 customers with counts **3, 1, 2, 0**.

Removing two unnecessary JOINs is nearly always better than slapping `DISTINCT` onto a query that pulls in far too much data.

### 20.2. Window Functions Operate on the Already-Joined Grain

```sql
SELECT
    o.order_id,
    p.payment_id,
    s.shipment_id,
    COUNT(*) OVER (
        PARTITION BY o.order_id
    ) AS rows_for_order
FROM demo_cardinality_331.orders AS o
LEFT JOIN demo_cardinality_331.payments AS p
  ON p.order_id = o.order_id
LEFT JOIN demo_cardinality_331.shipments AS s
  ON s.order_id = o.order_id
ORDER BY o.order_id, p.payment_id, s.shipment_id;
```

Returns **16 rows**. `rows_for_order` is 6 on every row of order 101, 4 on order 104, 3 on order 106, and 1 on the remaining three orders.

Window functions **do not collapse rows**. Writing `SUM(p.paid_amount) OVER (PARTITION BY o.order_id)` after joining two child tables still adds order 101's payments repeatedly for every shipment.

### 20.3. Large Intermediate Sets Can Force Sort/HashAggregate to Disk

`ORDER BY`, `DISTINCT`, `GROUP BY`, and window functions process intermediate rows. When volume exceeds the operator's memory budget, a PostgreSQL plan may show:

```text
Sort Method: external merge  Disk: ...
HashAggregate  Batches: ...
Buffers: temp read=... written=...
```

Not every sort spills to disk, and not every hash aggregate creates temp files; these metrics serve as **diagnostic evidence when they appear in the plan**.

Blindly raising `work_mem` is not a universal fix: multiple sessions and multiple operators per query can consume memory concurrently. Reduce unnecessary fanout and row width first, then tune memory settings based on measurements and operational policy.

## 21. Workflow for Finding Where Intermediate Rows Inflate

When a query runs slowly or totals look suspiciously inflated, follow a verifiable sequence of checks.

### 21.1. Step 1 — State the Output Grain

For example:

> Each row in the report must represent exactly **one `order_id`**.

If the request is "list every payment," the grain must be `payment_id`. You cannot judge whether joined row counts are right or wrong until you state explicitly what each row represents.

### 21.2. Step 2 — Measure Key Multiplicities

```sql
SELECT
    order_id,
    COUNT(*) AS payment_count
FROM demo_cardinality_331.payments
GROUP BY order_id
ORDER BY payment_count DESC, order_id;
```

```sql
SELECT
    order_id,
    COUNT(*) AS shipment_count
FROM demo_cardinality_331.shipments
GROUP BY order_id
ORDER BY shipment_count DESC, order_id;
```

These show which keys have many payments and many shipments. Orders like 101 and 104 cause large fanout when joining both child tables.

### 21.3. Step 3 — Measure Row Count After Each Join

```sql
SELECT COUNT(*) AS orders_count
FROM demo_cardinality_331.orders;

SELECT COUNT(*) AS after_payments
FROM demo_cardinality_331.orders AS o
LEFT JOIN demo_cardinality_331.payments AS p
  ON p.order_id = o.order_id;

SELECT COUNT(*) AS after_both
FROM demo_cardinality_331.orders AS o
LEFT JOIN demo_cardinality_331.payments AS p
  ON p.order_id = o.order_id
LEFT JOIN demo_cardinality_331.shipments AS s
  ON s.order_id = o.order_id;
```

Result: **6 → 10 → 16**.

In production with billions of rows, running unbounded `COUNT(*)` across every combination can be very expensive. Test on a single tenant, narrow date range, or representative key sample alongside `EXPLAIN`/`EXPLAIN ANALYZE` following safe procedures.

### 21.4. Step 4 — Identify Keys Causing the Biggest Expansion

```sql
SELECT
    o.order_id,
    COUNT(*) AS joined_rows,
    COUNT(DISTINCT p.payment_id) AS payment_count,
    COUNT(DISTINCT s.shipment_id) AS shipment_count
FROM demo_cardinality_331.orders AS o
LEFT JOIN demo_cardinality_331.payments AS p
  ON p.order_id = o.order_id
LEFT JOIN demo_cardinality_331.shipments AS s
  ON s.order_id = o.order_id
GROUP BY o.order_id
ORDER BY joined_rows DESC, o.order_id;
```

| Order | Joined rows | Payments | Shipments |
| ---: | ---: | ---: | ---: |
| 101 | 6 | 2 | 3 |
| 104 | 4 | 2 | 2 |
| 106 | 3 | 3 | 1 |
| 102 | 1 | 1 | 1 |
| 103 | 1 | 0 | 1 |
| 105 | 1 | 1 | 0 |

### 21.5. Step 5 — Inspect JOIN Conditions, Keys, and Data

Checklist questions:

- Are key components like `tenant_id`, `source_system`, or `line_id` missing?
- Is the dimension side genuinely unique on the JOIN key?
- Does a history table hold multiple versions per ID without an effective-date filter?
- Are two independent 1:N child tables being joined together?
- Are there `OR` predicates, overlapping range joins, `CROSS JOIN`s, or array/JSON expansions?
- Does a `WHERE` filter after a `LEFT JOIN` silently alter OUTER JOIN semantics?
- Are parent-level amounts being summed after fanout?

### 21.6. Step 6 — Read EXPLAIN and Statistics

Look for the first node showing:

- Sudden growth in `actual rows`.
- Large divergence between `estimated rows` and `actual rows`.
- Very high `loops`.
- Hash/sort spilling to temp files.
- A post-join filter discarding most rows.
- Excessive row width relative to output needs.

Check `ANALYZE` recency, MCVs, NDV, skew, and correlations. If the SQL uses the wrong join key, fix the SQL **first**—do not expect fresh statistics to make an incorrect query right.

### 21.7. Step 7 — Choose Semantically Correct Transformations

| Goal | Suitable Technique |
| --- | --- |
| Check only if child rows exist | `EXISTS` |
| Check only if no child rows exist | `NOT EXISTS` |
| Sum/count child rows per parent | `GROUP BY child.parent_id` before JOIN |
| Retrieve latest child row | `LATERAL ... ORDER BY ... LIMIT 1` or `ROW_NUMBER` |
| Keep orders within a date window | Range filter backed by appropriate index |
| Join versioned history dimension | Effective-time bounds and non-overlap verification |
| Report one row per customer | Roll metrics up to customer grain after fixing child grain |

Do not force every query down to one row per parent if the business really requires individual detail lines. Eliminate **rows that do not serve the question**, rather than dropping valid data arbitrarily.

## 22. How Estimates Affect JOIN Order and Memory

The planner evaluates different join plans for multi-table queries. When valid equivalent reorderings exist, it tries to minimize estimated cost—for instance, applying selective filters before joining huge tables.

Conceptual sketch:

```text
A has 1,000,000 rows
B has 10 rows after filtering
C has 5,000,000 rows

Plan X: JOIN A with C first → very large intermediate result
Plan Y: filter/join B with A first → smaller intermediate result, then JOIN C
```

If the planner estimates B will retain 900,000 rows instead of 10, it can underestimate the benefit of Plan Y.

Note, however, that with `LEFT JOIN` and non-commutative operations, not every join reordering preserves semantics. The optimizer may only choose among valid equivalent transformations.

### 22.1. Do CTEs Guarantee Top-Down Execution?

Not by default. Modern PostgreSQL can inline CTEs that do not require materialization, or materialize them when appropriate.

`WITH payment_by_order AS (...)` in Section 7 expresses a **logical grain guarantee**: `GROUP BY order_id` yields at most one row per key. Yet the physical execution plan need not mirror reading the SQL top-to-bottom.

When investigating materialization behavior, modern PostgreSQL supports `MATERIALIZED` / `NOT MATERIALIZED` hints on CTEs where appropriate. That is a measurement-driven optimization knob, not a fix for bad fanout.

### 22.2. Should Every Subquery Be Rewritten as a JOIN?

No. With `EXISTS`, the optimizer can use a semi join and avoid materializing every matching child row. Rewriting it as a regular `JOIN` with an outer `DISTINCT` can inflate intermediate rows with zero benefit.

Avoid blind slogans like "JOIN is always faster than a subquery"; compare semantically correct SQL and real execution plans instead.

## 23. Equivalents Across Other DBMSs

Row multiplicity and grain do not depend on PostgreSQL, though diagnostic tools and plan formats vary across engines.

| DBMS | Plan & Statistics Tools | Things to Watch |
| --- | --- | --- |
| PostgreSQL | `EXPLAIN`, `EXPLAIN (ANALYZE, BUFFERS)`, `ANALYZE`, `pg_stats` | `actual rows` is averaged per `loops` |
| MySQL 8.0+ | `EXPLAIN` and `EXPLAIN ANALYZE` in supported versions | Plan format and timing metrics differ from PostgreSQL |
| SQL Server | Estimated/Actual Execution Plan, statistics, `SET STATISTICS IO ON` | Compare actual vs. estimated row counts, memory grants, and cached/parameter-sensitive plans |
| Oracle Database | Execution plans, optimizer statistics, `DBMS_XPLAN` with runtime stats | Gathering and displaying actual row counts depends on settings/hints |
| SQLite | `EXPLAIN QUERY PLAN`, `ANALYZE` | Does not expose PostgreSQL-style rows/loops telemetry |

### 23.1. Parameter-Sensitive Plans

A query filtered by `customer_id` might finish instantaneously for a customer with 1 order yet crawl for a customer with 400,000 orders.

When a DBMS reuses a cached plan compiled for parameters with a very different distribution, its scan or join choice can become poor. SQL Server commonly discusses this under parameter sniffing; PostgreSQL similarly distinguishes generic vs. custom plans for prepared statements.

Remediation depends on engine and version—involving statistics, SQL design, plan strategy, or workload separation. No single hint universally fixes plan sensitivity across all engines.

### 23.2. Logical Results Do Not Change Across Engines

If order 101 has **2 payments and 3 shipments**, a join asking for all combinations produces **6 rows** whether you run PostgreSQL, MySQL, or SQL Server. Optimizers differ in execution cost, but none may omit valid output rows in the name of "optimization."

## 24. Common Pitfalls

| Pitfall | Consequence | Fix |
| --- | --- | --- |
| Assuming SQL deduplicates by default | Surprised when parent rows repeat in JOINs | Understand bag semantics and grain |
| Looking only at final row count | Missing huge intermediate sets before GROUP BY | Trace row flow across plan nodes |
| Omitting a JOIN condition | Unintended CROSS JOIN | Write complete join predicates |
| Joining on part of a composite key | Cross-tenant/cross-source multiplication | Join on the complete business key |
| Joining multiple child tables then summing parent columns | Inflated monetary totals | Pre-aggregate child tables to preserve parent grain |
| Using `SUM(DISTINCT order_total)` to mask duplicates | Collapses distinct orders sharing the same amount | Deduplicate by ID, never by amount |
| Using `COUNT(*)` after LEFT JOIN to count children | Counts `NULL`-extended rows | Use `COUNT(child_pk)` |
| Using `COUNT(DISTINCT)` everywhere | Expensive join still happens upstream | Use `EXISTS` or drop unnecessary JOINs |
| Picking an arbitrary child row blindly | Drops valid payments/shipments | Use explicit deterministic selection criteria |
| Putting `LIMIT 1` at the end of a joined query | Returns one row globally, not per parent | Use `LATERAL` or `ROW_NUMBER` per parent |
| Treating `LEFT JOIN` like `INNER JOIN` | Miscounts unmatched parent rows | Account for `max(count, 1)` per parent |
| Filtering right-side column in `WHERE` after `LEFT JOIN` | Drops `NULL`-extended parent rows | Place filter in `ON` or a CTE as intended |
| Expecting an index to reduce joined rows | Matching pair count remains identical | Fix grain/predicates; indexes only speed access |
| Stale stats after bulk load | Inaccurate cardinality estimates | Run `ANALYZE` and inspect planner stats |
| Assuming extended stats fix every JOIN | Does not model all cross-table correlations | Analyze limits and data distribution |
| Ignoring hot keys | Huge many-to-many pair explosion | Inspect MCV/skew and adjust query semantics if possible |
| Reading `actual rows` without `loops` | Underestimates inner scan work | Multiply per-loop rows × `loops` |
| Summing `actual rows` across all nodes | Double-counts rows flowing across layers | Follow row flow node by node |
| Raising `work_mem` without bounds | Total memory usage can exceed budget | Shrink intermediate data first, tune via measurement |
| Running `EXPLAIN ANALYZE` on DML in production | Actually mutates production data | Use plain `EXPLAIN` or isolated environment |
| Joining history dimension on ID alone | One fact matches multiple historical versions | Add effective-date predicates and prevent overlaps |
| Window `SUM` over multiplied rows | Partition/running totals also inflated | Fix grain before applying window functions |

## 25. Practice Exercises with Answers

Unless stated as a hypothetical example, questions use the `demo_cardinality_331` dataset from Section 3. Predict the answers by hand before running the SQL.

### Exercise 1 — Source Row Counts

How many customers, orders, order items, payments, and shipments are in the dataset?

**Answer:** 4 customers, 6 orders, 11 order_items, 9 payments, 8 shipments.

### Exercise 2 — INNER JOIN Customers and Orders

```sql
SELECT COUNT(*)
FROM demo_cardinality_331.customers c
JOIN demo_cardinality_331.orders o
  ON o.customer_id = c.customer_id;
```

**Answer:** **6 rows**, since every order belongs to a customer. Customer Dung has no orders and is excluded.

### Exercise 3 — LEFT JOIN Customers and Orders

How many rows are returned if switched to `LEFT JOIN`?

**Answer:** **7 rows**: six order rows plus one `NULL`-extended row for Dung.

### Exercise 4 — COUNT(*) vs. COUNT(order_id)

```sql
SELECT COUNT(*) AS joined_rows,
       COUNT(o.order_id) AS order_rows
FROM demo_cardinality_331.customers c
LEFT JOIN demo_cardinality_331.orders o
  ON o.customer_id = c.customer_id;
```

**Answer:** `joined_rows=7`, `order_rows=6`. `COUNT(*)` includes Dung's unmatched row.

### Exercise 5 — Combinations for Order 101

Order 101 has 2 payments and 3 shipments. When both independent child tables are joined by `order_id`, how many rows are produced for order 101?

**Answer:** \(2\times3=6\).

### Exercise 6 — LEFT JOIN Two Child Tables

```sql
SELECT COUNT(*)
FROM demo_cardinality_331.orders o
LEFT JOIN demo_cardinality_331.payments p
  ON p.order_id = o.order_id
LEFT JOIN demo_cardinality_331.shipments s
  ON s.order_id = o.order_id;
```

**Answer:** **16 rows**, broken down by order as 6+1+1+4+1+3.

### Exercise 7 — Order 103 with No Payments

Order 103 has 0 payments and 1 shipment. Why does it still produce one row after two `LEFT JOIN`s?

**Answer:** The first `LEFT JOIN` emits a `NULL` placeholder for the missing payment. `max(0,1) × max(1,1) = 1`.

### Exercise 8 — Order 105 with No Shipments

Order 105 has 1 payment and 0 shipments. How many rows?

**Answer:** `max(1,1) × max(0,1) = 1`, with shipment columns set to `NULL`.

### Exercise 9 — INNER JOIN Both Payments and Shipments

```sql
SELECT COUNT(*)
FROM demo_cardinality_331.orders o
JOIN demo_cardinality_331.payments p
  ON p.order_id = o.order_id
JOIN demo_cardinality_331.shipments s
  ON s.order_id = o.order_id;
```

**Answer:** **14 rows**, from orders 101 (6), 102 (1), 104 (4), and 106 (3).

### Exercise 10 — Inflated Order Total After JOIN

What does `SUM(o.order_total)` return after the two `LEFT JOIN`s?

**Answer:** **1480**, whereas the true sum from `orders` is only **430**.

### Exercise 11 — Does SUM(DISTINCT) Fix It?

What does `SUM(DISTINCT o.order_total)` return?

**Answer:** **340**, because orders 104 and 106 both have a total of 90 and `DISTINCT` counts 90 only once. The true total is 430.

### Exercise 12 — Inflated Payment Total

After two `LEFT JOIN`s, what is `SUM(p.paid_amount)`? What is the true payment total?

**Answer:** Post-JOIN sum is **740**; the true payment total is **410**.

### Exercise 13 — Inflated Shipment Count

What is `COUNT(s.shipment_id)` after two `LEFT JOIN`s? What is `COUNT(DISTINCT s.shipment_id)`?

**Answer:** **15** and **8**, respectively.

### Exercise 14 — Per-Customer Totals

After aggregating payments at the order grain before joining orders, what are the per-customer results?

| Customer | Orders | Order total | Amount paid |
| --- | ---: | ---: | ---: |
| An | 3 | 190 | 170 |
| Binh | 1 | 90 | 90 |
| Chi | 2 | 150 | 150 |
| Dung | 0 | 0 | 0 |

**Answer:** Total orders = 6, sum of `order_total` = 430, and total paid = 410. You can follow the query pattern in Section 7.2.

### Exercise 15 — CROSS JOIN

How many rows do 4 customers × 6 orders produce without any join condition?

**Answer:** **24 rows**.

### Exercise 16 — EXISTS Instead of JOIN

Which customers have at least one `paid` order?

**Answer:** **An, Binh, Chi** (3 customers). A plain `JOIN` without `DISTINCT` returns 5 rows because An and Chi each have two paid orders.

### Exercise 17 — NOT EXISTS for Customers Without Orders

```sql
SELECT c.customer_id, c.customer_name
FROM demo_cardinality_331.customers c
WHERE NOT EXISTS (
    SELECT 1
    FROM demo_cardinality_331.orders o
    WHERE o.customer_id = c.customer_id
);
```

**Answer:** **Dung**.

### Exercise 18 — Picking the Latest Shipment

How many rows does `LEFT JOIN LATERAL` with `ORDER BY shipped_on DESC, shipment_id DESC LIMIT 1` return? Which shipment is chosen for order 101?

**Answer:** **6 rows**; order 101 picks shipment **603**, and order 105 has no shipments so its right-side columns are `NULL`.

### Exercise 19 — Paid Orders Within a Date Range

Filter orders with `status='paid'` and date from June 1 to before June 3, then `LEFT JOIN` payments. How many orders and how many output rows result?

**Answer:** Orders 101, 102, 104 (3 orders), with payment counts 2, 1, 2, yielding **5 rows**.

### Exercise 20 — Selectivity

A table has 1,000,000 rows and a predicate's selectivity is 2%. What is the estimated post-filter row count?

**Answer:** Roughly **20,000 rows**, assuming the selectivity model fits.

### Exercise 21 — NDV and Equi-Join

A has 6 rows with 6 distinct keys. B has 9 rows with 5 distinct keys. What does the approximation formula \( |A||B|/\max(NDV_A,NDV_B)\) yield?

**Answer:** \(6\times9/6=9\) rows; this is an approximation, not a general guarantee.

### Exercise 22 — HOT Keys

Both tables have 9,000 `HOT` rows. How many rows do just the `HOT` pairs produce?

**Answer:** **81,000,000 pairs**.

### Exercise 23 — Actual Rows and Loops

A node reports `actual rows=3 loops=2000`. Roughly how many total rows does it emit?

**Answer:** Roughly **6,000 rows**; per-loop averages may be rounded.

### Exercise 24 — Estimation Error

A node shows `rows=100` while `actual rows=50000 loops=1`. By what factor was it underestimated?

**Answer:** **500x**.

### Exercise 25 — Does ANALYZE Change Match Count?

Order 101 still has 2 payments and 3 shipments. After running `ANALYZE`, does the JOIN still produce six rows for order 101?

**Answer:** Yes. Statistics improve planner estimates; they never alter join matching semantics.

### Exercise 26 — Do Indexes Remove Fanout?

You create indexes on `payments(order_id)` and `shipments(order_id)`. Does joining both child tables automatically drop from 16 rows to 6 rows?

**Answer:** No. Indexes improve access paths; they do not aggregate multiple child rows down to one row per parent.

### Exercise 27 — COUNT DISTINCT at the End

A query generates 10 million intermediate rows and then counts 10,000 IDs using `COUNT(DISTINCT id)`. Can we say the query only had to process 10,000 rows?

**Answer:** No. Upstream joins and the `DISTINCT` step itself still have to process huge row volumes; check whether `EXISTS`, dropping extra JOINs, or pre-aggregation applies.

### Exercise 28 — Row Width

Two plans both have 1 million intermediate rows, with row `width` of 16 bytes vs. 512 bytes. Are their sort/hash costs necessarily equal?

**Answer:** No. Row width impacts memory consumption and I/O; consider rows, width, algorithms, and resources together.

### Exercise 29 — WHERE vs. ON After LEFT JOIN

To keep all orders—including those with no payment >= 50—where should `p.paid_amount >= 50` be placed?

**Answer:** Inside the `ON` clause of the `LEFT JOIN`. Placing it in `WHERE` filters out orders without a qualifying payment.

### Exercise 30 — Investigating a High-Loop Plan

A plan has 100,000 outer rows, an inner index scan with `actual rows=20 loops=100000`, and a HashAggregate spilling to disk. How should you investigate?

**Answer:** Roughly **2 million rows are emitted by the inner scans**. Verify the output grain, JOIN keys/predicates, per-key multiplicities, estimated vs. actual counts, statistics, whether all JOINs are necessary, and opportunities for pre-aggregation or `EXISTS`; only then evaluate indexes, memory, and algorithm choices using measurements.

## 26. Checklist Before Tuning a Multi-JOIN Query

1. **What is the output row grain?** Customer, order, payment, shipment, or event pair?
2. **Is each table relationship 1:1, 1:N, or N:M?** Do not guess from column names.
3. **Do all JOIN predicates include every component of the identifying key?** Including tenant/source keys and effective timestamps if applicable.
4. **Is the right-hand table genuinely unique on the JOIN key?** If not, multiple rows can match.
5. **Are two or more independent child tables of the same parent being joined?** Fanout can multiply across them.
6. **Are there CROSS JOINs, `OR`s, range joins, UNNEST, JSON expansions, or recursive CTEs?** Estimate row expansion.
7. **At which step do row counts jump?** Trace from scans through each JOIN, not just final output.
8. **Are parent columns being summed after a 1:N JOIN?** They can be double-counted.
9. **Is `COUNT(*)` after a `LEFT JOIN` counting `NULL`-extended rows?** Count the right-side PK to count real matches.
10. **Is `DISTINCT` hiding a grain problem?** `SUM(DISTINCT amount)` is no substitute for deduplicating by ID.
11. **Do you only need existence, or every detail row?** `EXISTS`/`NOT EXISTS` may fit better than JOIN.
12. **Can child tables be pre-aggregated by parent key before joining?**
13. **If selecting a single child row, are priority criteria and tie-breakers explicit?**
14. **Does a `WHERE` filter break OUTER JOIN semantics?** Decide deliberately between filtering in `ON` vs. `WHERE`.
15. **How far apart are estimated rows and actual rows?** Check `loops` as well.
16. **Could hot keys or skewed data produce huge Cartesian groups?**
17. **Are filter columns correlated?** Single-column statistics may be insufficient.
18. **Are statistics stale after a bulk load?** Consider `ANALYZE`.
19. **Do extended statistics actually cover your predicate shape?** Do not assume they fix all JOINs.
20. **Do indexes support the filter and JOIN access paths?** Measure; indexes do not fix logic.
21. **Are hashes or sorts spilling to temp I/O?** Inspect Buffers, Batches, and Sort Method.
22. **Is row width unnecessarily large?** Carry only needed columns through heavy operators.
23. **Are nested loop inner scans executing too many times?** Multiply per-loop rows by `loops`.
24. **Did you verify totals, distinct IDs, and group counts after rewriting the SQL?**
25. **Did you distinguish `EXPLAIN` (estimated) from `EXPLAIN ANALYZE` (executed)?** Avoid running DML analysis plans on production.
26. **Did you benchmark on representative data on the target DBMS and version?**

## 27. Cleaning Up the Test Dataset

To drop the sample tables, run this only on the **sandbox database** where you created the lesson schema:

```sql
DROP SCHEMA demo_cardinality_331 CASCADE;
```

`CASCADE` deletes every dependent object inside the schema. Use it only after confirming this schema is **dedicated to practice** and holds nobody else's data. If you plan to rerun the lesson, use a fresh sandbox database rather than dropping a shared schema.

## 28. Summary

**Row multiplicity** describes how many matching combinations are produced per key. A single 1:N JOIN repeats parent rows, two independent 1:N JOINs multiply those multiplicities together, and a query outputting just a handful of rows after `GROUP BY` may still have pushed millions of intermediate rows through earlier operators.

**Cardinality estimation** enables the planner to choose join orders, algorithms, and memory allocations before execution; `EXPLAIN (ANALYZE)` reveals the real row counts flowing through each step. Stale statistics, hot keys, correlated columns, and complex join predicates can push estimated rows far away from actual rows.

To keep SQL **both accurate and fast**, define the target grain, inspect keys and multiplicities, drop unnecessary JOINs, use `EXISTS` for existence checks, **pre-aggregate child tables to the target grain before joining**, and read `actual rows` alongside `loops`. Indexes and statistics improve execution, but **they cannot substitute for a semantically sound JOIN**.
