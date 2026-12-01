# Reading and Verifying Queries Step by Step with Sample Data

Being able to write a `SELECT` statement does not mean you truly understand it. A query can execute without error and still **return the wrong rows**, **count the wrong entities**, **multiply totals several times over**, or **drop records containing `NULL`**. When reading SQL, you need to know which rows each predicate eliminates, how each `JOIN` changes row counts, and how `GROUP BY`, `ORDER BY`, and `LIMIT` shape the final output.

An effective way to learn is using a **small dataset with known answers**, then executing and verifying the query layer by layer. This lesson walks through that workflow in Database SQL's **Basic Queries** chapter, from simple `SELECT` queries to multi-table joins and aggregate reports.

The examples use **PostgreSQL**. Concepts such as `SELECT`, `WHERE`, `JOIN`, `GROUP BY`, and `HAVING` apply broadly across SQL; date/time syntax, row-limiting clauses, and verification utilities may vary across DBMSs.

## 1. Goal: Read SQL as a Sequence of Data Transformations

For any query, be able to answer six questions:

1. **Where is the data coming from?** Which table, subquery, or intermediate result set?
2. **What does each input row represent?** One customer, one order, or one order line item?
3. **Which rows are kept or filtered out?** How does each predicate in `WHERE` or `ON` affect rows?
4. **Does the row count change?** Does `JOIN` multiply rows, `GROUP BY` collapse rows, or `DISTINCT` remove duplicates?
5. **How is each output column computed?** Base column, arithmetic expression, aggregate function, or alias?
6. **Is the output deterministic enough to verify?** Is `ORDER BY` present when ordering matters? Are boundary cases and `NULL`s included for testing?

A query can be viewed as a transformation pipeline:

```mermaid
flowchart TD
    A["Source table or dataset"] --> B["FROM / JOIN: determine input rows"]
    B --> C["WHERE: keep rows matching conditions"]
    C --> D["GROUP BY: form groups when needed"]
    D --> E["HAVING: filter groups when needed"]
    E --> F["SELECT: choose and compute output columns"]
    F --> G["DISTINCT: remove duplicate result rows if requested"]
    G --> H["ORDER BY: sort"]
    H --> I["LIMIT / OFFSET: slice output"]
```

This is the **logical processing order for understanding semantics**. The database optimizer may execute steps differently physically while preserving exact SQL results. When verifying step by step, trace the **logical row set**, rather than guessing the physical row-reading order of the server.

## 2. Create a Sample Dataset Small Enough to Calculate by Hand

The retail dataset has three tables: `demo_customers`, `demo_orders`, and `demo_order_items`. We use PostgreSQL temporary tables so practice data never affects operational tables; temporary tables persist for the current connection session.

### 2.1. Schema and Relationships

```mermaid
erDiagram
    demo_customers ||--o{ demo_orders : "places"
    demo_orders ||--o{ demo_order_items : "contains"
    demo_customers {
        integer customer_id PK
        text full_name
        text city
    }
    demo_orders {
        integer order_id PK
        integer customer_id FK
        timestamp placed_at
        text status
    }
    demo_order_items {
        integer order_id PK,FK
        integer product_id PK
        integer quantity
        numeric unit_price
    }
```

Each row of `demo_customers` is **one customer**; each row of `demo_orders` is **one order**; each row of `demo_order_items` is **one product line item in an order**. Here line items are identified by the composite key `(order_id, product_id)`. Every order in the sample data has at least one line item, though a foreign key alone does not enforce that every order in real systems always has line items.

### 2.2. Table Creation Statements

```sql
CREATE TEMP TABLE demo_customers (
    customer_id INTEGER PRIMARY KEY,
    full_name   TEXT NOT NULL,
    city        TEXT
);

CREATE TEMP TABLE demo_orders (
    order_id    INTEGER PRIMARY KEY,
    customer_id INTEGER NOT NULL
        REFERENCES demo_customers(customer_id),
    placed_at   TIMESTAMP NOT NULL,
    status      TEXT NOT NULL
        CHECK (status IN ('paid', 'pending', 'cancelled'))
);

CREATE TEMP TABLE demo_order_items (
    order_id   INTEGER NOT NULL
        REFERENCES demo_orders(order_id),
    product_id INTEGER NOT NULL,
    quantity   INTEGER NOT NULL CHECK (quantity > 0),
    unit_price NUMERIC(12, 2) NOT NULL CHECK (unit_price >= 0),
    PRIMARY KEY (order_id, product_id)
);
```

The sample dataset stores `unit_price` in the line item as the **transaction unit price at the time the order was placed**. That lets us compute line amounts via `quantity * unit_price` without depending on a current price catalog.

### 2.3. Insert Sample Data

```sql
INSERT INTO demo_customers (customer_id, full_name, city) VALUES
    (1, 'An',   'Ha Noi'),
    (2, 'Binh', 'TP HCM'),
    (3, 'Chi',  'Ha Noi'),
    (4, 'Dung', NULL);

INSERT INTO demo_orders (order_id, customer_id, placed_at, status) VALUES
    (101, 1, TIMESTAMP '2025-03-01 09:00:00', 'paid'),
    (102, 1, TIMESTAMP '2025-03-05 11:00:00', 'pending'),
    (103, 2, TIMESTAMP '2025-03-06 15:00:00', 'paid'),
    (104, 3, TIMESTAMP '2025-03-06 15:00:00', 'paid'),
    (105, 2, TIMESTAMP '2025-04-02 10:00:00', 'cancelled'),
    (106, 2, TIMESTAMP '2025-04-03 18:00:00', 'paid');

INSERT INTO demo_order_items
    (order_id, product_id, quantity, unit_price)
VALUES
    (101, 10, 1, 100.00),
    (101, 12, 2,  20.00),
    (102, 11, 1,  50.00),
    (103, 11, 2,  50.00),
    (103, 12, 1,  20.00),
    (104, 10, 1, 100.00),
    (105, 10, 1, 100.00),
    (106, 12, 3,  20.00);
```

### 2.4. Ground-Truth Reference Sheet

**Customers**

| `customer_id` | `full_name` | `city` |
| ---: | --- | --- |
| 1 | An | Ha Noi |
| 2 | Binh | TP HCM |
| 3 | Chi | Ha Noi |
| 4 | Dung | `NULL` |

**Orders**

| `order_id` | `customer_id` | `placed_at` | `status` |
| ---: | ---: | --- | --- |
| 101 | 1 | 2025-03-01 09:00 | paid |
| 102 | 1 | 2025-03-05 11:00 | pending |
| 103 | 2 | 2025-03-06 15:00 | paid |
| 104 | 3 | 2025-03-06 15:00 | paid |
| 105 | 2 | 2025-04-02 10:00 | cancelled |
| 106 | 2 | 2025-04-03 18:00 | paid |

**Order Line Items**

| `order_id` | `product_id` | `quantity` | `unit_price` | Line Amount |
| ---: | ---: | ---: | ---: | ---: |
| 101 | 10 | 1 | 100.00 | 100.00 |
| 101 | 12 | 2 | 20.00 | 40.00 |
| 102 | 11 | 1 | 50.00 | 50.00 |
| 103 | 11 | 2 | 50.00 | 100.00 |
| 103 | 12 | 1 | 20.00 | 20.00 |
| 104 | 10 | 1 | 100.00 | 100.00 |
| 105 | 10 | 1 | 100.00 | 100.00 |
| 106 | 12 | 3 | 20.00 | 60.00 |

From this data, we can calculate by hand before running SQL:

- **6 orders**: **4 paid**, **1 pending**, **1 cancelled**.
- Order totals: `101 = 140`; `102 = 50`; `103 = 120`; `104 = 100`; `105 = 100`; `106 = 60`.
- Counting only `paid` orders gives a total amount of `140 + 120 + 100 + 60 = 420`.
- March 2025 has **3 paid orders** (`101, 103, 104`) totaling **360**.
- April 2025 has **1 paid order** (`106`) totaling **60**.
- Customer `Dung` has no orders and has `city = NULL`.

This is our **manual verification oracle**: precomputed ground-truth values used to catch queries missing status filters, multiplying rows, or aggregating at the wrong grain. In this lesson, revenue is simply defined as the sum of `quantity * unit_price` for **paid orders**; real business systems may add taxes, refunds, discounts, and different recognition dates.

## 3. Reading a SELECT Statement from Structure to Meaning

Start with the simplest query:

```sql
SELECT order_id, customer_id, status
FROM demo_orders;
```

How to read it:

- `FROM demo_orders`: data source is the orders table, **6 rows**.
- `SELECT order_id, customer_id, status`: take 3 columns from each row, **with no filtering or grouping**.
- Without `ORDER BY`, there is **no guarantee on the order** of returned rows, even if they occasionally appear in insertion order.

To display in a deterministic ID order:

```sql
SELECT order_id, customer_id, status
FROM demo_orders
ORDER BY order_id;
```

In this statement, `ORDER BY` alters neither the row set nor values; it only requests display ordering. When checking results by hand, include `ORDER BY` in inspection queries so you do not mistake a change in row order for a change in data.

### 3.1. Distinguishing Source Columns, Expressions, and Aliases

```sql
SELECT
    order_id,
    quantity,
    unit_price,
    quantity * unit_price AS line_amount
FROM demo_order_items
ORDER BY order_id, product_id;
```

`line_amount` is not an existing table column. It is an **alias** for a per-row expression. `quantity * unit_price` is evaluated on each `demo_order_items` row, so each output row remains **one product line item**.

At this point we still do not have each order's total. To compute the total for order `101`, we must **sum order 101's two rows**; selecting a computed column does not automatically sum across rows.

### 3.2. Using Aliases to Identify Which Table Owns Each Column

```sql
SELECT
    o.order_id,
    o.customer_id,
    o.status
FROM demo_orders AS o
ORDER BY o.order_id;
```

`o` is an alias for `demo_orders` scoped to this statement. With a single table, aliases are optional; when joining multiple tables that share `customer_id`, writing `o.customer_id` and `c.customer_id` prevents ambiguity.

## 4. Reading WHERE Condition by Condition: What Stays, What Goes?

Consider a status-filter query:

```sql
SELECT order_id, status
FROM demo_orders
WHERE status = 'paid'
ORDER BY order_id;
```

Row-by-row trace table:

| `order_id` | `status` | `status = 'paid'` | Keep? |
| ---: | --- | --- | --- |
| 101 | paid | `TRUE` | Yes |
| 102 | pending | `FALSE` | No |
| 103 | paid | `TRUE` | Yes |
| 104 | paid | `TRUE` | Yes |
| 105 | cancelled | `FALSE` | No |
| 106 | paid | `TRUE` | Yes |

The result is `101, 103, 104, 106`. The verification technique is building a **row-by-row truth table**, rather than skimming the condition and guessing.

### 4.1. Adding an AND Condition

```sql
SELECT order_id, customer_id, status
FROM demo_orders
WHERE status = 'paid'
  AND customer_id = 2
ORDER BY order_id;
```

Retains only orders that are **both paid and belong to customer 2**, namely `103` and `106`. To verify step by step, run a query filtering `paid` first, then add `customer_id = 2` on the next run.

| Step | Set of `order_id`s |
| --- | --- |
| Source `demo_orders` | 101, 102, 103, 104, 105, 106 |
| After `status = 'paid'` | 101, 103, 104, 106 |
| After both `AND` conditions | 103, 106 |

This is a method for **reasoning about the result set**, not a claim that PostgreSQL must physically evaluate the left predicate before the right predicate at runtime.

### 4.2. OR, AND, and Parentheses Change Meaning

Compare:

```sql
-- A: all paid orders, plus pending orders of customer 1.
SELECT order_id
FROM demo_orders
WHERE status = 'paid'
   OR status = 'pending' AND customer_id = 1
ORDER BY order_id;
```

with:

```sql
-- B: only paid or pending orders belonging to customer 1.
SELECT order_id
FROM demo_orders
WHERE (status = 'paid' OR status = 'pending')
  AND customer_id = 1
ORDER BY order_id;
```

`AND` has higher precedence than `OR`. Consequently:

| Query | Logical Grouping | Result |
| --- | --- | --- |
| A | `paid OR (pending AND customer_id=1)` | 101, 102, 103, 104, 106 |
| B | `(paid OR pending) AND customer_id=1` | 101, 102 |

To verify multi-condition filters, **explicitly parenthesize each intended group** and evaluate on boundary rows like `103` and `102`. `103` is paid but does not belong to customer 1: it cleanly separates the two queries.

### 4.3. IS NULL and Three-Valued Logic

`NULL` is neither an empty string nor zero. Customer `Dung`'s `city` column is `NULL`.

```sql
SELECT customer_id, full_name
FROM demo_customers
WHERE city = 'Ha Noi'
ORDER BY customer_id;
```

Result: `An` and `Chi`. When asking for customers **not in Ha Noi**, the query:

```sql
SELECT customer_id, full_name
FROM demo_customers
WHERE city <> 'Ha Noi'
ORDER BY customer_id;
```

returns only `Binh`, **not Dung**. For Dung, `NULL <> 'Ha Noi'` evaluates to `UNKNOWN`; `WHERE` keeps only `TRUE`.

If the requirement includes customers **with no city recorded**, state it explicitly:

```sql
SELECT customer_id, full_name
FROM demo_customers
WHERE city <> 'Ha Noi'
   OR city IS NULL
ORDER BY customer_id;
```

Result: `Binh` and `Dung`.

Reading SQL with `NULL` requires checking all three truth states: `TRUE`, `FALSE`, and `UNKNOWN`. Writing `city = NULL` or `city <> NULL` to test for missing values is semantically wrong; use `IS NULL` or `IS NOT NULL`.

## 5. Verifying Queries Over Time Ranges

Question: **Which paid orders were placed in March 2025?**

SQL:

```sql
SELECT order_id, customer_id, placed_at, status
FROM demo_orders
WHERE status = 'paid'
  AND placed_at >= TIMESTAMP '2025-03-01 00:00:00'
  AND placed_at <  TIMESTAMP '2025-04-01 00:00:00'
ORDER BY placed_at, order_id;
```

Read condition by condition:

1. `status = 'paid'` keeps orders `101, 103, 104, 106`.
2. `placed_at >= '2025-03-01'` keeps orders from the start of March onward (on this dataset, all four remain).
3. `placed_at < '2025-04-01'` removes April order `106`.
4. `ORDER BY placed_at, order_id` sorts the remaining three orders by timestamp, then by ID to break timestamp ties.

Expected result:

| `order_id` | `customer_id` | `placed_at` | `status` |
| ---: | ---: | --- | --- |
| 101 | 1 | 2025-03-01 09:00 | paid |
| 103 | 2 | 2025-03-06 15:00 | paid |
| 104 | 3 | 2025-03-06 15:00 | paid |

### Why Use Half-Open Time Intervals?

A common mistake is:

```sql
-- May miss rows with fractional seconds at the end of March 31.
WHERE placed_at BETWEEN TIMESTAMP '2025-03-01 00:00:00'
                    AND TIMESTAMP '2025-03-31 23:59:59'
```

`BETWEEN` includes both endpoints, yet `2025-03-31 23:59:59.500` exceeds the upper bound. With sub-second timestamps, this condition silently drops late-day records.

Using:

```sql
WHERE placed_at >= TIMESTAMP '2025-03-01 00:00:00'
  AND placed_at <  TIMESTAMP '2025-04-01 00:00:00'
```

covers all of March regardless of millisecond or microsecond precision. With time-zone-aware instants (`TIMESTAMPTZ`), determine the **reporting time zone** first before constructing the two boundary timestamps.

### Do Not Convert Timestamp Columns to Strings for Comparison

```sql
-- Avoid formatting as strings to define date ranges.
WHERE TO_CHAR(placed_at, 'YYYY-MM') = '2025-03'
```

In PostgreSQL, this may run on suitable data, but converting temporal values to strings makes both semantics and index usage less clear than direct range predicates. When verifying, compare **temporal values directly against temporal bounds**.

## 6. ORDER BY, LIMIT, and the "Two Most Recent Orders" Question

Question: **Which two paid orders are the most recent?**

```sql
SELECT order_id, placed_at
FROM demo_orders
WHERE status = 'paid'
ORDER BY placed_at DESC, order_id DESC
LIMIT 2;
```

Paid orders are `101, 103, 104, 106`. In descending time order, `106` is newest. Orders `103` and `104` share the **exact same timestamp** `2025-03-06 15:00`; `order_id DESC` puts `104` before `103`. So the result is `106` then `104`.

If you omit the tie-breaker:

```sql
ORDER BY placed_at DESC
LIMIT 2
```

the second row between the two tied timestamps **is not uniquely determined**: either `103` or `104` could be returned depending on the execution plan and data state. For stable results, include a final tie-breaking criterion such as the primary key.

**Distinction:** `ORDER BY` changes order, while `LIMIT` changes returned row count; `LIMIT` without `ORDER BY` is almost never valid for "newest" or "largest" questions.

### OFFSET and Pagination Stability

```sql
SELECT order_id, placed_at
FROM demo_orders
WHERE status = 'paid'
ORDER BY placed_at DESC, order_id DESC
LIMIT 2 OFFSET 2;
```

With unchanging sample data, the second page contains `103` and `101`. However, when rows are inserted or deleted between page reads, `OFFSET` can duplicate or skip rows. For large, actively changing datasets, consider *keyset pagination*; first and foremost, define a complete, deterministic ordering.

## 7. Reading JOINs: Why Does the Row Count Increase?

A query reading only `demo_orders` has 6 rows. When joining with `demo_order_items`, the row count grows because **one order can have multiple line items**.

```sql
SELECT
    o.order_id,
    o.status,
    oi.product_id,
    oi.quantity,
    oi.unit_price
FROM demo_orders AS o
JOIN demo_order_items AS oi
  ON oi.order_id = o.order_id
ORDER BY o.order_id, oi.product_id;
```

The result table has **8 rows**, because `demo_order_items` has 8 rows matching the 6 orders. Specifically:

| `order_id` | Line Item Count | Result Rows After JOIN |
| ---: | ---: | ---: |
| 101 | 2 | 2 |
| 102 | 1 | 1 |
| 103 | 2 | 2 |
| 104 | 1 | 1 |
| 105 | 1 | 1 |
| 106 | 1 | 1 |
| **Total** | **8** | **8** |

While reading a `JOIN`, ask: **How many rows on the right can match one row on the left?** If the answer is "many", one input row will appear across multiple output rows after joining.

### 7.1. Syntactically Valid Query That Miscounts Orders

```sql
SELECT COUNT(*) AS row_count
FROM demo_orders AS o
JOIN demo_order_items AS oi
  ON oi.order_id = o.order_id
WHERE o.status = 'paid';
```

The result is **6**, because paid orders have these line-item counts:

- `101`: 2 lines;
- `103`: 2 lines;
- `104`: 1 line;
- `106`: 1 line.

That totals 6 **product lines**, not 4 **orders**. If the question is "how many paid orders?", count directly from `demo_orders`:

```sql
SELECT COUNT(*) AS paid_order_count
FROM demo_orders
WHERE status = 'paid';
-- 4
```

Or when the `JOIN` is needed for another reason:

```sql
SELECT COUNT(DISTINCT o.order_id) AS paid_order_count
FROM demo_orders AS o
JOIN demo_order_items AS oi
  ON oi.order_id = o.order_id
WHERE o.status = 'paid';
-- 4
```

`COUNT(DISTINCT ...)` works when counting **unique order keys** in a joined result. Still, always verify why rows multiplied before adding `DISTINCT`; if a broken join condition caused unintended row explosion, `DISTINCT` can mask the bug.

### 7.2. Missing Join Conditions Can Produce a Cartesian Product

```sql
-- Intentionally illustrates a wrong query when intending to join by order_id:
SELECT o.order_id, oi.product_id
FROM demo_orders AS o
CROSS JOIN demo_order_items AS oi;
```

With 6 orders and 8 line items, `CROSS JOIN` creates **6 × 8 = 48** pairs. `CROSS JOIN` is valid when all combinations are genuinely desired, but wrong when each order should match only its own line items.

Verification habits:

- Identify the **join key(s)** between both tables.
- Predict one-to-one, one-to-many, or many-to-many cardinality.
- Predict row counts before and after `JOIN`.
- Spot-check a multi-row case, such as order `101`.
- Never use `DISTINCT` to patch a missing join condition.

## 8. INNER JOIN vs. LEFT JOIN: Which Side's Rows Are Preserved?

Question: **Display every customer, including customers with no purchases, along with their count of paid orders.**

With `INNER JOIN`:

```sql
SELECT c.customer_id, c.full_name, o.order_id
FROM demo_customers AS c
JOIN demo_orders AS o
  ON o.customer_id = c.customer_id
WHERE o.status = 'paid'
ORDER BY c.customer_id, o.order_id;
```

Customer `Dung` disappears because they have no matching order. Customers with multiple paid orders appear on multiple rows.

To keep customers without orders, use `LEFT JOIN` and place the status filter inside `ON`:

```sql
SELECT
    c.customer_id,
    c.full_name,
    COUNT(o.order_id) AS paid_order_count
FROM demo_customers AS c
LEFT JOIN demo_orders AS o
  ON o.customer_id = c.customer_id
 AND o.status = 'paid'
GROUP BY c.customer_id, c.full_name
ORDER BY c.customer_id;
```

Result:

| `customer_id` | `full_name` | `paid_order_count` |
| ---: | --- | ---: |
| 1 | An | 1 |
| 2 | Binh | 2 |
| 3 | Chi | 1 |
| 4 | Dung | 0 |

Read piece by piece:

1. `FROM demo_customers AS c`: start with all 4 customers; each must be preserved.
2. `LEFT JOIN demo_orders AS o ... AND o.status='paid'`: attach only paid orders; customers without paid orders still keep one result row with `o.*` columns set to `NULL`.
3. `GROUP BY c.customer_id, c.full_name`: collapse into one group per customer.
4. `COUNT(o.order_id)`: count only non-`NULL` `order_id` values, so Dung gets **0**.

If `o.status = 'paid'` is moved from `ON` to `WHERE`:

```sql
-- Fails to keep customers without paid orders:
SELECT c.customer_id, c.full_name, COUNT(o.order_id)
FROM demo_customers AS c
LEFT JOIN demo_orders AS o
  ON o.customer_id = c.customer_id
WHERE o.status = 'paid'
GROUP BY c.customer_id, c.full_name;
```

`Dung`'s row has `o.status = NULL`, so `WHERE` eliminates it. Here, moving the condition to `WHERE` **alters the semantics** of `LEFT JOIN`.

### COUNT(*) vs. COUNT(column) on LEFT JOIN

```sql
SELECT
    c.customer_id,
    COUNT(*) AS joined_rows,
    COUNT(o.order_id) AS paid_orders
FROM demo_customers AS c
LEFT JOIN demo_orders AS o
  ON o.customer_id = c.customer_id
 AND o.status = 'paid'
GROUP BY c.customer_id
ORDER BY c.customer_id;
```

For customer `Dung`, `COUNT(*) = 1` because `LEFT JOIN` produced one **output row** to preserve the customer, whereas `COUNT(o.order_id) = 0` because the order-side key is `NULL`. This is a great test case when auditing counting reports.

## 9. GROUP BY: Do Not Confuse Data Granularity

To compute each order's total, group **line items by `order_id`**:

```sql
SELECT
    order_id,
    SUM(quantity * unit_price) AS order_total
FROM demo_order_items
GROUP BY order_id
ORDER BY order_id;
```

Result:

| `order_id` | `order_total` |
| ---: | ---: |
| 101 | 140.00 |
| 102 | 50.00 |
| 103 | 120.00 |
| 104 | 100.00 |
| 105 | 100.00 |
| 106 | 60.00 |

This transforms **8 line-item rows → 6 per-order total rows**. Selecting an ungrouped, unaggregated column like `product_id` would be ambiguous for an order with multiple products. In PostgreSQL, the query is rejected if a selected column violates `GROUP BY` rules.

### 9.1. WHERE vs. HAVING

Question: **Which paid orders have a total amount of at least 100?**

```sql
SELECT
    o.order_id,
    SUM(oi.quantity * oi.unit_price) AS order_total
FROM demo_orders AS o
JOIN demo_order_items AS oi
  ON oi.order_id = o.order_id
WHERE o.status = 'paid'
GROUP BY o.order_id
HAVING SUM(oi.quantity * oi.unit_price) >= 100
ORDER BY order_total DESC, o.order_id;
```

Layer by layer:

- `WHERE o.status = 'paid'` drops line items belonging to pending/cancelled orders before grouping.
- `GROUP BY o.order_id` forms one row per paid order.
- `SUM(...)` sums line amounts within each group.
- `HAVING SUM(...) >= 100` keeps only order groups meeting the threshold.
- `ORDER BY ...` orders the output.

The result is `101 (140)`, `103 (120)`, and `104 (100)`; order `106 (60)` is excluded by `HAVING`.

These are two different questions:

- `WHERE oi.quantity * oi.unit_price >= 100`: keeps only **product line items** of 100 or more, then sums those remaining lines.
- `HAVING SUM(oi.quantity * oi.unit_price) >= 100`: keeps **orders** whose total is 100 or more.

For example, order `101` has two lines: `100` and `40`. Using `WHERE line_amount >= 100` reduces its sum to `100` instead of `140`; that condition is not equivalent to "order total at least 100".

### 9.2. AVG Across Line Items vs. AVG Across Orders

```sql
-- Average line-item amount, not average order amount.
SELECT AVG(quantity * unit_price) AS average_line_amount
FROM demo_order_items
WHERE order_id IN (101, 103);
```

The values are `100, 40, 100, 20`, averaging `65`. Yet the totals of orders `101` and `103` are `140` and `120`, so the **average order value** is `130`.

To compute the average per order accurately, aggregate by order first:

```sql
WITH order_totals AS (
    SELECT order_id,
           SUM(quantity * unit_price) AS order_total
    FROM demo_order_items
    WHERE order_id IN (101, 103)
    GROUP BY order_id
)
SELECT AVG(order_total) AS average_order_value
FROM order_totals;
-- 130.00
```

Whenever checking an `AVG` function, always ask: **average across what entities?** Line items, orders, customers, or months?

## 10. End-to-End Verification Workflow for a Reporting Query

Problem: **Compute each customer's paid order count and total amount in March 2025, showing only customers who had a paid order in that month.**

Do not start by writing a massive `SELECT` and hunting for bugs in the final output. Verify each intermediate transformation.

### Step 1 — Define the Question and Rules

- Time window: from start of `2025-03-01` up to before `2025-04-01`.
- Status: `paid` only.
- An order can have multiple line items.
- Order count must be counted at **order** grain, not line-item grain.
- Each order's total is `SUM(quantity * unit_price)`.
- Final output: **one row per customer with at least one paid order in the month**.

### Step 2 — Retrieve Only Orders Within Scope

```sql
SELECT order_id, customer_id, placed_at, status
FROM demo_orders
WHERE status = 'paid'
  AND placed_at >= TIMESTAMP '2025-03-01'
  AND placed_at <  TIMESTAMP '2025-04-01'
ORDER BY order_id;
```

The intermediate result has exactly three rows:

| `order_id` | `customer_id` |
| ---: | ---: |
| 101 | 1 |
| 103 | 2 |
| 104 | 3 |

If `102` appeared, the `status` filter is missing; if `106` appeared, the end-of-month upper bound is missing.

### Step 3 — JOIN Line Items and Inspect Row Count

```sql
SELECT
    o.order_id,
    o.customer_id,
    oi.product_id,
    oi.quantity,
    oi.unit_price,
    oi.quantity * oi.unit_price AS line_amount
FROM demo_orders AS o
JOIN demo_order_items AS oi
  ON oi.order_id = o.order_id
WHERE o.status = 'paid'
  AND o.placed_at >= TIMESTAMP '2025-03-01'
  AND o.placed_at <  TIMESTAMP '2025-04-01'
ORDER BY o.order_id, oi.product_id;
```

The intermediate result has **5 rows**:

| `order_id` | `customer_id` | `product_id` | `line_amount` |
| ---: | ---: | ---: | ---: |
| 101 | 1 | 10 | 100.00 |
| 101 | 1 | 12 | 40.00 |
| 103 | 2 | 11 | 100.00 |
| 103 | 2 | 12 | 20.00 |
| 104 | 3 | 10 | 100.00 |

Expanding from **3 orders** to **5 product lines** is expected, not a bug. The sum of lines at this step is `100 + 40 + 100 + 20 + 100 = 360`.

### Step 4 — Aggregate Back to Exactly One Row per Order

```sql
SELECT
    o.order_id,
    o.customer_id,
    SUM(oi.quantity * oi.unit_price) AS order_total
FROM demo_orders AS o
JOIN demo_order_items AS oi
  ON oi.order_id = o.order_id
WHERE o.status = 'paid'
  AND o.placed_at >= TIMESTAMP '2025-03-01'
  AND o.placed_at <  TIMESTAMP '2025-04-01'
GROUP BY o.order_id, o.customer_id
ORDER BY o.order_id;
```

| `order_id` | `customer_id` | `order_total` |
| ---: | ---: | ---: |
| 101 | 1 | 140.00 |
| 103 | 2 | 120.00 |
| 104 | 3 | 100.00 |

This is the most critical intermediate table: **3 rows = 3 paid orders in March**.

### Step 5 — Group Orders by Customer and Attach Customer Names

Place step 4 inside a CTE for readability:

```sql
WITH paid_order_totals AS (
    SELECT
        o.order_id,
        o.customer_id,
        SUM(oi.quantity * oi.unit_price) AS order_total
    FROM demo_orders AS o
    JOIN demo_order_items AS oi
      ON oi.order_id = o.order_id
    WHERE o.status = 'paid'
      AND o.placed_at >= TIMESTAMP '2025-03-01'
      AND o.placed_at <  TIMESTAMP '2025-04-01'
    GROUP BY o.order_id, o.customer_id
)
SELECT
    c.customer_id,
    c.full_name,
    COUNT(*) AS paid_order_count,
    SUM(p.order_total) AS paid_amount
FROM paid_order_totals AS p
JOIN demo_customers AS c
  ON c.customer_id = p.customer_id
GROUP BY c.customer_id, c.full_name
ORDER BY c.customer_id;
```

Final result:

| `customer_id` | `full_name` | `paid_order_count` | `paid_amount` |
| ---: | --- | ---: | ---: |
| 1 | An | 1 | 140.00 |
| 2 | Binh | 1 | 120.00 |
| 3 | Chi | 1 | 100.00 |

Here `COUNT(*)` **truly counts orders**, because the CTE guarantees one row per order. Using the exact same `COUNT(*)` **before** aggregating to order level would have counted product lines. This is why you must track **each input row's grain** at every stage of a query.

### Step 6 — Reconcile Totals and Counts

The final report must satisfy two invariants of the sample dataset:

```text
Total orders in report = 1 + 1 + 1 = 3
Total amount in report = 140 + 120 + 100 = 360
```

At the same time, `360` must match the sum of the five line items after `JOIN` in step 3 and the sum of the three orders in step 4. If these numbers diverge, inspect each layer instead of blindly tweaking the outer `SUM`.

## 11. Verifying Cases Without Related Records

Change the question slightly: **Report paid revenue for all customers, including customers with no purchases or no paid orders; show `0` when revenue is absent.**

We cannot simply use step 5's query, because `paid_order_totals` omits `Dung`. To preserve every customer, start from `demo_customers`:

```sql
WITH paid_order_totals AS (
    SELECT
        o.order_id,
        o.customer_id,
        SUM(oi.quantity * oi.unit_price) AS order_total
    FROM demo_orders AS o
    JOIN demo_order_items AS oi
      ON oi.order_id = o.order_id
    WHERE o.status = 'paid'
    GROUP BY o.order_id, o.customer_id
)
SELECT
    c.customer_id,
    c.full_name,
    COUNT(p.order_id) AS paid_order_count,
    COALESCE(SUM(p.order_total), 0) AS paid_amount
FROM demo_customers AS c
LEFT JOIN paid_order_totals AS p
  ON p.customer_id = c.customer_id
GROUP BY c.customer_id, c.full_name
ORDER BY c.customer_id;
```

Result across the entire sample dataset:

| Customer | Paid Orders | Paid Amount |
| --- | ---: | ---: |
| An | 1 | 140.00 |
| Binh | 2 | 180.00 |
| Chi | 1 | 100.00 |
| Dung | 0 | 0.00 |

`COALESCE(SUM(...), 0)` is an **intentional display rule**: for customers without paid orders, `SUM` returns `NULL`, which is converted to `0`. In other problems, "no data yet" may not mean zero revenue; in those cases, preserve the distinction.

Checklist for empty/unmatched cases:

- Must customers with 0 orders appear?
- If `INNER JOIN` were used, which rows would vanish?
- Do `COUNT(*)` and `COUNT(p.order_id)` give the same value on unmatched rows?
- Do you need to distinguish `0`, `NULL`, and "no result row"?

## 12. Common Errors When Reading and Reconciling SQL

### 12.1. Confusing a SELECT Alias with a Source Column

```sql
-- Invalid in PostgreSQL: line_amount is not available in same-level WHERE.
SELECT quantity * unit_price AS line_amount
FROM demo_order_items
WHERE line_amount >= 100;
```

`WHERE` belongs to row filtering logically before the `SELECT` output list is formed; the `line_amount` alias does not automatically become a source column. A clear fix is repeating the expression:

```sql
SELECT quantity * unit_price AS line_amount
FROM demo_order_items
WHERE quantity * unit_price >= 100;
```

Or wrapping it in a CTE:

```sql
WITH lines AS (
    SELECT
        order_id,
        product_id,
        quantity * unit_price AS line_amount
    FROM demo_order_items
)
SELECT order_id, product_id, line_amount
FROM lines
WHERE line_amount >= 100
ORDER BY order_id, product_id;
```

In the outer query, `line_amount` is now a column of `lines`, so filtering works normally. `ORDER BY` has special rules allowing `SELECT` aliases in many DBMSs, but that does not mean aliases work in every clause.

### 12.2. Using DISTINCT to Mask a Wrong JOIN

```sql
SELECT DISTINCT o.customer_id
FROM demo_orders AS o
JOIN demo_order_items AS oi
  ON oi.order_id = o.order_id;
```

This returns customer IDs appearing in orders that have line items. If the goal is merely finding customers who placed orders, query `demo_orders` directly:

```sql
SELECT DISTINCT customer_id
FROM demo_orders
ORDER BY customer_id;
```

On the sample data, both return `1, 2, 3`. Still, never conclude the first JOIN is "correct" just because `DISTINCT` makes its output look clean. If a JOIN unexpectedly multiplies rows and the query also computes `SUM`, adding `DISTINCT` afterward will not fix the inflated sum.

### 12.3. Confusing Row Predicates with Group Predicates

```sql
-- Filter line items >= 100 before summing:
SELECT order_id, SUM(quantity * unit_price) AS total
FROM demo_order_items
WHERE quantity * unit_price >= 100
GROUP BY order_id;
```

Here order `101` loses its `40` line item, leaving a total of `100`. If the requirement is **order total >= 100**, group all lines of the order first and apply `HAVING`, or filter on a CTE that already computed `order_total`.

### 12.4. Writing = NULL Conditions

```sql
-- Does not find customers with NULL city as intended:
SELECT * FROM demo_customers WHERE city = NULL;

-- Correct:
SELECT * FROM demo_customers WHERE city IS NULL;
```

`WHERE city = NULL` evaluates to `UNKNOWN` on every row, so `Dung` is never returned. This is a logic error, not necessarily a syntax error.

### 12.5. Fetching "Latest" Without ORDER BY

```sql
SELECT order_id
FROM demo_orders
LIMIT 1;
```

You cannot deduce whether the result will be `101` or `106` from insertion order alone. For "latest", define both the time column and a tie-breaking rule:

```sql
SELECT order_id
FROM demo_orders
ORDER BY placed_at DESC, order_id DESC
LIMIT 1;
-- 106
```

### 12.6. Miscounting After LEFT JOIN

```sql
SELECT c.customer_id, COUNT(*) AS count_rows
FROM demo_customers AS c
LEFT JOIN demo_orders AS o
  ON o.customer_id = c.customer_id
GROUP BY c.customer_id;
```

Customer `Dung` gets `COUNT(*) = 1` because of the null-extended `LEFT JOIN` row. When counting orders, use `COUNT(o.order_id)`.

### 12.7. Failing to Verify Which Records Are Actually Included

```sql
-- Business logic error if the goal is paid revenue only:
SELECT SUM(oi.quantity * oi.unit_price)
FROM demo_orders AS o
JOIN demo_order_items AS oi
  ON oi.order_id = o.order_id;
```

This sums `pending` and `cancelled` orders too, returning `570` instead of paid revenue `420`. The SQL is syntactically valid yet **violates the lesson's revenue definition**. When verifying, the very first question should be "which records are eligible to be counted?"—not "is `SUM` syntactically valid?".

## 13. Designing Purposeful Sample Data to Catch Discrepancies

A strong verification dataset does not need thousands of rows. **A handful of well-chosen rows** catches bugs far faster than a huge random dataset.

| Case Type Needed | Represented in Sample Data | Bugs It Catches |
| --- | --- | --- |
| One parent with multiple children | Orders 101 and 103 have two line items | Miscounting after JOIN, multiplied SUM |
| Parent with zero children | Customer Dung has no orders | INNER vs. LEFT JOIN, COUNT(*) traps |
| Records to exclude by status | Pending 102, cancelled 105 | Missing status filter in WHERE |
| Rows straddling a month boundary | Order 101 in March, 106 in April | Broken date-range filter |
| Two records tied on sort key | Orders 103 and 104 share `placed_at` | LIMIT missing a tie-breaker |
| NULL values | Dung.city = NULL | Wrong comparisons and UNKNOWN handling |
| Order with mixed line-item sizes | Order 101 has 100 and 40 | Row-level WHERE mistaken for order-level HAVING |
| One customer with multiple paid orders | Binh has 103 and 106 | Wrong order count and customer grouping |

When real data lacks these edge cases, add **dedicated test rows in a test environment**. Never insert fake rows into production tables just to verify a query.

### 13.1. An Expected Result Set Is a Contract

Before running SQL, write down the expected output as a table or ID set. Example:

```text
Requirement: Paid orders in March
Expected IDs: {101, 103, 104}
Expected row count: 3
Expected amount from items: 360.00
Excluded: 102 (pending), 105 (cancelled), 106 (April)
```

Verify across multiple dimensions:

- **Row count**: how many exact rows does the query return?
- **ID set**: which keys must be present and which must be absent?
- **Column values**: is every amount and status accurate?
- **Reconciliation sum**: do grouped totals match the source sum?
- **Edge cases**: are `NULL`s, timestamp ties, date boundaries, and childless parents handled properly?

Getting the row count right **is not enough**: a query might return 3 rows yet have 1 wrong ID. Getting the grand total right is not enough either: errors can accidentally cancel out. Always check both keys and values.

## 14. Using SQL to Reconcile Two Sets of IDs

Beyond visual inspection, PostgreSQL supports the `EXCEPT` set operator. Example checking March paid orders:

```sql
WITH actual AS (
    SELECT order_id
    FROM demo_orders
    WHERE status = 'paid'
      AND placed_at >= TIMESTAMP '2025-03-01'
      AND placed_at <  TIMESTAMP '2025-04-01'
),
expected(order_id) AS (
    VALUES (101), (103), (104)
)
SELECT 'unexpected' AS issue, order_id
FROM (
    SELECT order_id FROM actual
    EXCEPT
    SELECT order_id FROM expected
) AS extra_rows

UNION ALL

SELECT 'missing' AS issue, order_id
FROM (
    SELECT order_id FROM expected
    EXCEPT
    SELECT order_id FROM actual
) AS missing_rows
ORDER BY issue, order_id;
```

When both sets match, the query returns **0 rows**: no unexpected IDs and no missing IDs.

This method compares **sets of key values**. By default, `EXCEPT` removes duplicates under set semantics. If you also need to check **multiplicities** (such as detecting row multiplication from a JOIN), count by key or use `EXCEPT ALL` where supported.

Another set-check query:

```sql
SELECT
    COUNT(*) AS row_count,
    COUNT(DISTINCT order_id) AS distinct_order_count
FROM (
    SELECT o.order_id
    FROM demo_orders AS o
    JOIN demo_order_items AS oi
      ON oi.order_id = o.order_id
    WHERE o.status = 'paid'
      AND o.placed_at >= TIMESTAMP '2025-03-01'
      AND o.placed_at <  TIMESTAMP '2025-04-01'
) AS joined_orders;
```

Expected output is `row_count = 5` and `distinct_order_count = 3`. That gap proves rows expanded due to the one-to-many relationship.

## 15. Habits That Make Long Queries Easy to Read

### 15.1. Annotate the Grain of Each Intermediate Set

When writing a multi-layer query, document the grain right on each section:

```sql
WITH paid_march_orders AS (
    -- Grain: 1 row / paid order in March
    SELECT order_id, customer_id
    FROM demo_orders
    WHERE status = 'paid'
      AND placed_at >= TIMESTAMP '2025-03-01'
      AND placed_at <  TIMESTAMP '2025-04-01'
),
totals_by_order AS (
    -- Grain: 1 row / paid order
    SELECT
        p.order_id,
        p.customer_id,
        SUM(oi.quantity * oi.unit_price) AS order_total
    FROM paid_march_orders AS p
    JOIN demo_order_items AS oi
      ON oi.order_id = p.order_id
    GROUP BY p.order_id, p.customer_id
)
-- Grain: 1 row / customer with at least one paid March order
SELECT
    customer_id,
    COUNT(*) AS order_count,
    SUM(order_total) AS total_amount
FROM totals_by_order
GROUP BY customer_id
ORDER BY customer_id;
```

*Grain* answers "what entity does one row of this set correspond to?". Without tracking grain, silent aggregation bugs are hard to spot.

### 15.2. Name CTEs After What They Contain

Names like `paid_march_orders`, `totals_by_order`, and `revenue_by_customer` communicate the result set far better than `t1`, `tmp`, or `data2`. Short table aliases like `o` and `oi` remain helpful inside join conditions.

### 15.3. Inspect Small Inputs Before Scaling Up

When a query misbehaves:

1. Run only the `FROM`/`JOIN` part with key columns.
2. Check which IDs `WHERE` retains.
3. Observe row counts and repeated keys after each `JOIN`.
4. Verify each calculation on one known row and one known order.
5. Add `GROUP BY`/`HAVING` only after confirming pre-grouping row counts.
6. Add `ORDER BY` and `LIMIT` last.

Never use `LIMIT` as a verification sample when the query lacks `ORDER BY`: you may see different rows across runs and mistake nondeterminism for a query bug.

### 15.4. Distinguish Semantic Correctness from Performance

A query that returns right results can still be slow; a fast query can still violate business rules. Verify **semantics and output** first. Once confirmed, use `EXPLAIN` to inspect the execution plan, indexes, and estimated/actual row counts.

In PostgreSQL:

```sql
EXPLAIN
SELECT order_id
FROM demo_orders
WHERE status = 'paid';
```

`EXPLAIN` displays the planned execution without replacing result-set verification. `EXPLAIN ANALYZE` actually executes the query; never run it carelessly on data-modifying statements without understanding the impact.

## 16. Query-Reading Exercises with Answers

Predict each answer using the sample tables before running the SQL. After each exercise, explain **why each row is kept or excluded**.

### Exercise 1 — Reading a Single Predicate

```sql
SELECT order_id
FROM demo_orders
WHERE status = 'cancelled'
ORDER BY order_id;
```

**Answer:** `105`. Only this order has status `cancelled`.

### Exercise 2 — Two AND Conditions

```sql
SELECT order_id
FROM demo_orders
WHERE status = 'paid'
  AND customer_id = 2
ORDER BY order_id;
```

**Answer:** `103` and `106`. Order `105` also belongs to customer 2 but is cancelled, so it does not match.

### Exercise 3 — OR/AND Parentheses

```sql
SELECT order_id
FROM demo_orders
WHERE (status = 'paid' OR status = 'pending')
  AND customer_id = 1
ORDER BY order_id;
```

**Answer:** `101, 102`. The customer 1 filter applies to **both** accepted statuses.

### Exercise 4 — NULL Values

```sql
SELECT customer_id
FROM demo_customers
WHERE city <> 'Ha Noi'
ORDER BY customer_id;
```

**Answer:** `2`; customer `4` is excluded because `city = NULL` yields `UNKNOWN`. Adding `OR city IS NULL` yields `2, 4`.

### Exercise 5 — Two Most Recent Paid Orders

```sql
SELECT order_id
FROM demo_orders
WHERE status = 'paid'
ORDER BY placed_at DESC, order_id DESC
LIMIT 2;
```

**Answer:** `106, 104`. Orders `104` and `103` share the same timestamp; `order_id DESC` picks `104` first.

### Exercise 6 — Counting Orders vs. Counting Line Items

```sql
SELECT COUNT(*)
FROM demo_orders AS o
JOIN demo_order_items AS oi
  ON oi.order_id = o.order_id
WHERE o.status = 'paid';
```

**Answer:** `6` product line items belonging to paid orders. To count paid orders, the right answer is `4`; count directly from `demo_orders` or use `COUNT(DISTINCT o.order_id)` after joining.

### Exercise 7 — Total Amount of a Multi-Line Order

```sql
SELECT order_id, SUM(quantity * unit_price) AS order_total
FROM demo_order_items
WHERE order_id = 101
GROUP BY order_id;
```

**Answer:** `101, 140.00`, because `1 × 100 + 2 × 20 = 140`.

### Exercise 8 — Paid Orders Totaling 100 or More

```sql
SELECT o.order_id, SUM(oi.quantity * oi.unit_price) AS amount
FROM demo_orders AS o
JOIN demo_order_items AS oi
  ON oi.order_id = o.order_id
WHERE o.status = 'paid'
GROUP BY o.order_id
HAVING SUM(oi.quantity * oi.unit_price) >= 100
ORDER BY o.order_id;
```

**Answer:** `101 (140)`, `103 (120)`, `104 (100)`. Order `106` is excluded because its total is `60`; orders `102` and `105` are excluded by status.

### Exercise 9 — Customers Without Any Orders

```sql
SELECT c.customer_id, c.full_name
FROM demo_customers AS c
WHERE NOT EXISTS (
    SELECT 1
    FROM demo_orders AS o
    WHERE o.customer_id = c.customer_id
)
ORDER BY c.customer_id;
```

**Answer:** `4, Dung`. `NOT EXISTS` checks that no matching order rows exist; customers `1, 2, 3` all have at least one order.

### Exercise 10 — Monthly Reconciliation

Requirement: count and sum paid orders in March and April. Predict first, then use a per-order total CTE:

```sql
WITH paid_order_totals AS (
    SELECT
        o.order_id,
        o.placed_at,
        SUM(oi.quantity * oi.unit_price) AS order_total
    FROM demo_orders AS o
    JOIN demo_order_items AS oi
      ON oi.order_id = o.order_id
    WHERE o.status = 'paid'
    GROUP BY o.order_id, o.placed_at
)
SELECT
    DATE_TRUNC('month', placed_at)::date AS month_start,
    COUNT(*) AS paid_orders,
    SUM(order_total) AS paid_amount
FROM paid_order_totals
GROUP BY DATE_TRUNC('month', placed_at)::date
ORDER BY month_start;
```

**Answer:**

| Month | Paid Orders | Total Amount |
| --- | ---: | ---: |
| 2025-03-01 | 3 | 360.00 |
| 2025-04-01 | 1 | 60.00 |

`DATE_TRUNC` and `::date` are PostgreSQL syntax. `paid_order_totals` has one row per paid order, so `COUNT(*)` in the outer layer counts orders, not line items.

## 17. Workflow to Apply on Any New Query

When given a requirement like "compute the revenue of the top three spending customers in the most recent month", do not write the final SQL in one shot. Follow this workflow:

| Step | Question | Verification Artifact |
| --- | --- | --- |
| 1. Define business rules | Which orders count? Which time window and time zone? | Plain-language rule description |
| 2. Identify grain | What are one source row and one output row? | Key of each data level |
| 3. Build a tiny sample | Are normal, boundary, `NULL`, childless, and multi-child cases covered? | Precomputed answer table |
| 4. Filter source rows | Which exact IDs does `WHERE` keep/drop? | List of remaining IDs |
| 5. Join tables | How many rows increase/decrease after `JOIN`? | Join-key and row-count check |
| 6. Compute & aggregate | Which entity does each `SUM`/`COUNT` operate over? | Totals by order, customer, or month |
| 7. Sort & limit | Is ordering deterministic on ties? | Complete `ORDER BY` criteria |
| 8. Reconcile | Any missing IDs, extra IDs, total mismatches, or dropped empty cases? | Expected vs. actual comparison |
| 9. Optimize if needed | Where is the query slow once proven right? | Execution plan and benchmarks |

The most important habit is **knowing exactly what each row represents at every step**. By keeping intermediate result sets small and explainable, you will catch missing filters, multiplying `JOIN`s, wrong-grain `GROUP BY`s, and nondeterministic `LIMIT`s early. This forms the foundation for reading and verifying even far more complex SQL queries later on.
