# Designing Small Test Datasets That Discriminate Bugs

An SQL query can execute successfully and still return the wrong result. For instance, a monthly revenue report might use `LEFT JOIN` while placing the order status filter in `WHERE`, causing customers without orders to vanish. Another query might JOIN `orders` with `order_items` and then `SUM` the order-level amount, multiplying the total by the number of detail lines. If the test dataset only has one customer, one order, and one order line, neither bug may ever surface.

Good test data design is not about generating huge volumes of records. The goal is creating **a small, intentional set**, where each record or pair of records distinguishes correct behavior from a plausible bug. A small dataset containing a customer without orders, a customer with multiple orders, different statuses, NULL values, zero amounts, boundary timestamps, and an order with multiple detail lines typically catches more bugs than thousands of random rows.

The lesson **"Designing Small Test Datasets That Discriminate Bugs"** belongs to the **Testing and Debugging** chapter of the **Database SQL** module. It uses a sample dataset for `customers`, `orders`, and `order_items` to build test cases that distinguish bugs in JOINs, LEFT JOINs, `COUNT`, `SUM`, date filtering, NULLs, `NOT IN`, constraints, and transactions. The focus is on deriving test data from the query contract, determining expected results, and keeping tests independent and repeatable.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Explain why test data must be designed around **bugs to detect**, not merely row volume.
2. Translate business requirements and query contracts into required data conditions.
3. Construct a **minimal counterexample**: the smallest set of records that exposes a specific bug.
4. Use control pairs to distinguish two nearly identical implementations.
5. Design fixtures covering NULLs, zeros, duplicates, missing relationships, multiple related rows, and boundaries.
6. Detect bugs in INNER/LEFT JOINs, `ON`/`WHERE` filter placement, `COUNT(*)`, `COUNT(column)`, `SUM`, and fan-out.
7. Test time intervals using half-open ranges and data right on the boundary.
8. Distinguish `NOT IN` from `NOT EXISTS` when a subquery returns NULL.
9. Verify constraints, foreign keys, uniqueness, and transaction behavior.
10. Write assertions comparing actual results against expected results, including row counts and duplicates.
11. Make tests independent, deterministic, repeatable, and order-independent.
12. Choose appropriately sized datasets for unit tests, integration tests, regression tests, and performance testing.

## 2. What Is Small, Bug-Discriminating Test Data?

A good fixture set has two properties:

- **Small:** easy enough to read, understand, and verify results by hand.
- **Bug-discriminating:** every important case forces the right implementation and at least one buggy implementation to produce different outputs.

For example, if you want to test a query fetching customers who have no orders yet, a dataset containing only customers with orders is useless. A buggy `INNER JOIN` query and a correct `LEFT JOIN` query would return the exact same result because no row forces them to diverge.

### 2.1. Fixtures Must Be Designed from Questions

Start with the question:

> What must the query or SQL logic get right, and how would a common mistake corrupt the result?

Example requirement:

"List all ACTIVE customers along with their count of PAID orders and total PAID amount in January 2026. Customers without PAID orders must still appear with an order count and total amount of 0."

From this contract, we derive the cases that must be present:

| Case to Discriminate | Why Is This Data Needed? |
| --- | --- |
| Customer with two PAID orders | Detects taking only one order or miscounting |
| Customer with a NEW order | Detects forgetting to filter by status |
| Customer with a CANCELLED order | Detects including cancelled orders |
| Customer with no orders | Distinguishes LEFT JOIN from INNER JOIN |
| INACTIVE customer with an order | Verifies ACTIVE customer filtering |
| Order with amount = 0 | Detects confusing zero with NULL/no rows |
| Order right at start date | Tests the lower boundary |
| Order right at end date | Tests half-open time intervals |
| One order with multiple order_items | Detects fan-out when JOINing multiple tables |
| Two orders with the same amount | Detects buggy SUM(DISTINCT amount) |

This is a **checklist of data conditions**, not a requirement to create hundreds of records. One row can simultaneously test multiple conditions, as long as its role remains clear.

### 2.2. Every Row Should Have a Reason to Exist

An easily reviewable fixture usually includes an explanation table:

| Record | Characteristics | Bugs It Can Catch |
| --- | --- | --- |
| Customer 1 | ACTIVE, multiple orders | COUNT/SUM across multiple orders |
| Customer 2 | ACTIVE, orders with same amount and one at boundary | SUM(DISTINCT amount), date filtering |
| Customer 3 | INACTIVE, only CANCELLED order | Customer and order status filtering |
| Customer 4 | ACTIVE, no orders, NULL email | LEFT JOIN, COUNT, NULL |
| Order 101 | Has two detail lines | Fan-out |
| Order 103 | Amount 0, right at end timestamp | Zero and boundary |

If you cannot explain what a row helps detect, that row may not belong in the minimal fixture.

### 2.3. Using Minimal Counterexamples

A **minimal counterexample** is the smallest dataset proving an implementation is wrong.

For example, to prove `COUNT(*)` is wrong under a `LEFT JOIN`:

~~~text
customers
id
1

orders
order_id | customer_id
(no rows)
~~~

Result:

- `COUNT(*)` = 1 because `LEFT JOIN` produces one row with NULLs for the `orders` columns.
- `COUNT(order_id)` = 0 because NULL `order_id` is not counted.

Just **one customer and zero orders** is enough to separate the two counting methods. You do not need 100 customers.

### 2.4. Control Pairs

A control pair is two records differing in only one key attribute so the test proves a filter condition works:

~~~text
order A: status = 'PAID'
order B: status = 'CANCELLED'
~~~

If a revenue query only includes PAID orders, A must be counted and B must be excluded. If both appear or both are excluded, you have a clear bug signal.

### 2.5. Separate Independent Tests When Needed

A single row can test status, date, NULL, and amount at once. However, if an assertion fails, you might not immediately know which condition triggered the bug. For complex tests:

- Keep a small integration fixture for end-to-end queries.
- Add dedicated fixtures for special boundaries.
- Create one small test per critical logic bug.

You do not need one giant dataset shared across every test.

## 3. Fixture Design Workflow

~~~text
SQL Requirement / Contract
          |
          v
List conditions that must hold
          |
          v
List plausible bugs
          |
          v
Select data distinguishing right from wrong
          |
          v
Create small fixture with stable keys
          |
          v
Compute expected result independently
          |
          v
Run query and assertions
          |
          v
ROLLBACK / cleanup / re-run
~~~

### 3.1. Write the Contract Before Writing INSERTs

Do not start by thinking "I need 20 rows of data." Write down the result specification:

- Which customers are included?
- Which order statuses are counted?
- Is the time interval closed or open at each end?
- Do customers without orders appear?
- How are NULLs handled?
- If there are multiple detail lines, are totals computed at order level or line level?
- Is result ordering part of the contract?

Until these questions are clear, test data cannot have a trustworthy expected result.

### 3.2. List Bugs First, Then Find Counterexamples

| Hypothesized Bug | Minimal Data Needed |
| --- | --- |
| INNER JOIN instead of LEFT JOIN | One customer with no orders |
| Status filter placed in WHERE drops orderless customers | One customer with no orders and one non-matching order |
| COUNT(*) instead of COUNT(order_id) | LEFT JOIN row with no matching order |
| Forgot to exclude CANCELLED | One CANCELLED order with positive amount |
| Forgot to exclude NEW | One NEW order with positive amount |
| Date range uses <= end date | One order right on the end boundary |
| JOIN order_items then SUM order.amount | One order with two detail lines |
| SUM(DISTINCT order.amount) | Two valid orders with the same amount |
| Using NOT IN with a set containing NULL | Subquery returning at least one NULL |

### 3.3. Do Not Turn Fixtures into Random Data

Random data is useful for fuzz or property-based testing, but should not be the sole way to test an SQL rule. When a test fails, you need to know which row caused it and what the expected result is. With an intentional fixture, every ID and meaningful value can be documented in a table.

## 4. Sample Dataset: customers, orders, and order_items

We build a fixture with **4 customers, 7 orders, and 6 detail lines**. The dataset intentionally includes:

- An ACTIVE customer with no orders.
- An INACTIVE customer with a CANCELLED order.
- Customers with multiple valid PAID orders in the month.
- Two orders with the same amount to expose `SUM(DISTINCT amount)`.
- One order with two detail lines to expose JOIN duplication.
- One order with amount 0 right at the interval end timestamp.
- One NEW order near the end of the day to expose missing status filters.
- A NULL email to test NULL handling.

### 4.1. Create Tables

The examples use syntax close to ANSI SQL, run on a learning database. `TEMP` table syntax and lifecycle vary slightly across engines; if your engine does not support this syntax, use dedicated fixture tables in a test schema and clean up afterward.

~~~sql
CREATE TEMP TABLE customers (
    customer_id      INTEGER PRIMARY KEY,
    display_name     VARCHAR(80) NOT NULL,
    customer_status  VARCHAR(20) NOT NULL,
    email            VARCHAR(120)
);

CREATE TEMP TABLE orders (
    order_id      INTEGER PRIMARY KEY,
    customer_id   INTEGER NOT NULL,
    amount        DECIMAL(12,2) NOT NULL CHECK (amount >= 0),
    status        VARCHAR(20) NOT NULL,
    created_at    TIMESTAMP NOT NULL,
    FOREIGN KEY (customer_id)
        REFERENCES customers(customer_id)
);

CREATE TEMP TABLE order_items (
    item_id       INTEGER PRIMARY KEY,
    order_id      INTEGER NOT NULL,
    line_amount   DECIMAL(12,2) NOT NULL CHECK (line_amount >= 0),
    FOREIGN KEY (order_id)
        REFERENCES orders(order_id)
);
~~~

The three tables represent three data grains:

- **customers:** one row per customer.
- **orders:** one row per order.
- **order_items:** one row per order detail line.

When JOINing multiple grains, you must know what each row represents. That is essential for accurate aggregation.

### 4.2. Load Customers

~~~sql
INSERT INTO customers
    (customer_id, display_name, customer_status, email)
VALUES
    (1, 'An Nguyen',  'ACTIVE',   'an@example.test'),
    (2, 'Binh Tran',  'ACTIVE',   'binh@example.test'),
    (3, 'Chi Le',     'INACTIVE', 'chi@example.test'),
    (4, 'Dung Pham',  'ACTIVE',   NULL);
~~~

### 4.3. Load Orders

~~~sql
INSERT INTO orders
    (order_id, customer_id, amount, status, created_at)
VALUES
    (101, 1, 100.00, 'PAID',
        TIMESTAMP '2026-01-01 00:00:00'),
    (102, 1, 100.00, 'NEW',
        TIMESTAMP '2026-01-31 23:59:59.500'),
    (103, 2,   0.00, 'PAID',
        TIMESTAMP '2026-02-01 00:00:00'),
    (104, 3,  50.00, 'CANCELLED',
        TIMESTAMP '2026-01-15 12:00:00'),
    (105, 2, 100.00, 'PAID',
        TIMESTAMP '2026-01-31 12:00:00'),
    (106, 1, 100.00, 'PAID',
        TIMESTAMP '2026-01-20 09:00:00'),
    (107, 2, 100.00, 'PAID',
        TIMESTAMP '2026-01-31 23:59:59.500');
~~~

For application-level tests, you can use timestamp bind parameters to avoid depending on each engine's literal format.

### 4.4. Load Detail Lines

~~~sql
INSERT INTO order_items
    (item_id, order_id, line_amount)
VALUES
    (1, 101, 60.00),
    (2, 101, 40.00),
    (3, 102, 100.00),
    (4, 105, 100.00),
    (5, 106, 100.00),
    (6, 107, 100.00);
~~~

Order 101 has **two detail lines**, whose line sum = 100. Orders 101 and 106 both have `amount = 100` but are **two distinct orders**. This data discriminates multiple aggregation bugs.

### 4.5. Relationship Diagram

~~~text
customers (1)
   | customer_id
   | 1:N
   v
orders (1)
   | order_id
   | 1:N
   v
order_items
~~~

If you JOIN `customers` → `orders` → `order_items`, a customer can repeat across multiple orders and an order can repeat across multiple detail lines. This is normal behavior for 1:N relationships; the bug lies in aggregating at the wrong level.

## 5. Inventory Table: What Does Each Record Discriminate?

### 5.1. Customers

| customer_id | Name | Status | Email | Purpose |
| ---: | --- | --- | --- | --- |
| 1 | An Nguyen | ACTIVE | Present | Two PAID orders in month; detects count/sum bugs |
| 2 | Binh Tran | ACTIVE | Present | Two PAID orders, one amount-0 order at boundary |
| 3 | Chi Le | INACTIVE | Present | Has CANCELLED order; tests customer & status filters |
| 4 | Dung Pham | ACTIVE | NULL | No orders; tests LEFT JOIN, COUNT, and NULL |

### 5.2. Orders

| order_id | customer_id | amount | status | created_at | Purpose |
| ---: | ---: | ---: | --- | --- | --- |
| 101 | 1 | 100 | PAID | 2026-01-01 00:00 | Lower boundary, has two items |
| 102 | 1 | 100 | NEW | 2026-01-31 23:59:59.500 | Near month end but not PAID |
| 103 | 2 | 0 | PAID | 2026-02-01 00:00 | Right on upper boundary, amount 0 |
| 104 | 3 | 50 | CANCELLED | 2026-01-15 12:00 | Cancelled status, inactive customer |
| 105 | 2 | 100 | PAID | 2026-01-31 12:00 | Valid PAID near month end |
| 106 | 1 | 100 | PAID | 2026-01-20 09:00 | An's second order with same amount |
| 107 | 2 | 100 | PAID | 2026-01-31 23:59:59.500 | PAID very close to month end |

### 5.3. Detail Lines

| item_id | order_id | line_amount |
| ---: | ---: | ---: |
| 1 | 101 | 60 |
| 2 | 101 | 40 |
| 3 | 102 | 100 |
| 4 | 105 | 100 |
| 5 | 106 | 100 |
| 6 | 107 | 100 |

The fixture has few rows, yet every row plays a role. It is sufficient to catch buggy `INNER JOIN`s, misplaced filters, miscounts, fan-out, and buggy `SUM(DISTINCT)`.

## 6. Computing the Expected Result Before Running the Query

Report requirement:

> List ACTIVE customers and summarize their PAID orders from the start of 2026-01-01 to before 2026-02-01. ACTIVE customers with no PAID orders must still appear with order count = 0 and total = 0.

The time interval is:

~~~text
[2026-01-01 00:00, 2026-02-01 00:00)
~~~

Conditions:

- `customer_status = 'ACTIVE'`
- `status = 'PAID'`
- `created_at >= start`
- `created_at < end`

Calculated by hand:

| Customer | PAID Orders in Jan | Order Count | Total Amount |
| --- | --- | ---: | ---: |
| An Nguyen | 101, 106 | 2 | 200 |
| Binh Tran | 105, 107 | 2 | 200 |
| Dung Pham | None | 0 | 0 |
| Chi Le | Excluded: INACTIVE | — | — |

This is the **expected result**. We must keep this result independent of the actual SQL query to avoid writing the same bug in both the query and the test oracle.

## 7. Correct Query for the Report

~~~sql
SELECT
    c.customer_id,
    c.display_name,
    COUNT(o.order_id) AS paid_order_count,
    COALESCE(SUM(o.amount), 0) AS paid_total
FROM customers AS c
LEFT JOIN orders AS o
    ON o.customer_id = c.customer_id
   AND o.status = 'PAID'
   AND o.created_at >= TIMESTAMP '2026-01-01 00:00:00'
   AND o.created_at <  TIMESTAMP '2026-02-01 00:00:00'
WHERE c.customer_status = 'ACTIVE'
GROUP BY
    c.customer_id,
    c.display_name
ORDER BY c.customer_id;
~~~

Result:

| customer_id | display_name | paid_order_count | paid_total |
| ---: | --- | ---: | ---: |
| 1 | An Nguyen | 2 | 200.00 |
| 2 | Binh Tran | 2 | 200.00 |
| 4 | Dung Pham | 0 | 0.00 |

### 7.1. Why Are Order Conditions Inside ON?

We want to keep ACTIVE customers even when they have no PAID orders. `LEFT JOIN` creates a row with NULLs on the right side when no qualifying order is found. Moving status/date filters into `WHERE` would drop customers without matching orders.

### 7.2. Why COUNT(o.order_id)?

For customer Dung, `LEFT JOIN` produces one row with NULLs in the `orders` columns:

- `COUNT(*)` counts that joined row as 1.
- `COUNT(o.order_id)` skips NULL and returns 0.

### 7.3. Why COALESCE(SUM(...), 0)?

With no matching orders, `SUM` returns NULL. The report contract specifies displaying a total of 0, so we use `COALESCE`. If the business needs to distinguish "no data" from "total equals 0," keep NULL instead of coercing to 0.

## 8. Fixture Detecting INNER JOIN and WHERE Bugs

### 8.1. Bug 1: Using INNER JOIN

~~~sql
SELECT
    c.customer_id,
    COUNT(o.order_id) AS order_count
FROM customers AS c
INNER JOIN orders AS o
    ON o.customer_id = c.customer_id
   AND o.status = 'PAID'
   AND o.created_at >= TIMESTAMP '2026-01-01 00:00:00'
   AND o.created_at <  TIMESTAMP '2026-02-01 00:00:00'
WHERE c.customer_status = 'ACTIVE'
GROUP BY c.customer_id;
~~~

The result loses customer 4. If the fixture had no orderless customer, this buggy query would still pass the test.

### 8.2. Bug 2: Placing Right-Table Filters in WHERE

~~~sql
SELECT
    c.customer_id,
    COUNT(o.order_id) AS order_count
FROM customers AS c
LEFT JOIN orders AS o
    ON o.customer_id = c.customer_id
WHERE c.customer_status = 'ACTIVE'
  AND o.status = 'PAID'
  AND o.created_at >= TIMESTAMP '2026-01-01 00:00:00'
  AND o.created_at <  TIMESTAMP '2026-02-01 00:00:00'
GROUP BY c.customer_id;
~~~

The condition `o.status = 'PAID'` eliminates rows where `o.status` is NULL, making `LEFT JOIN` behave like `INNER JOIN` with respect to that predicate. Customer 4 vanishes.

### 8.3. Tests Must Check Both Presence and Values

Do not only assert total revenue = 400. A buggy query could return the right total while dropping an orderless customer. You must verify:

- Result row count is 3.
- `customer_id` 4 is present.
- Dung has `paid_order_count = 0`.
- Dung has `paid_total = 0`.
- An and Binh each have the right order count and total.

A single assertion checking only the overall `SUM` cannot discriminate these bugs.

## 9. Fixture Detecting COUNT(*) vs. COUNT(column)

With `LEFT JOIN`:

~~~sql
SELECT
    c.customer_id,
    COUNT(*) AS rows_after_join,
    COUNT(o.order_id) AS matched_orders
FROM customers AS c
LEFT JOIN orders AS o
    ON o.customer_id = c.customer_id
   AND o.status = 'PAID'
   AND o.created_at >= TIMESTAMP '2026-01-01 00:00:00'
   AND o.created_at <  TIMESTAMP '2026-02-01 00:00:00'
WHERE c.customer_id = 4
GROUP BY c.customer_id;
~~~

Result:

| customer_id | rows_after_join | matched_orders |
| ---: | ---: | ---: |
| 4 | 1 | 0 |

This is a very useful minimal test: just one customer without orders separates `COUNT(*)` from `COUNT(order_id)`.

### 9.1. COUNT(column) Also Skips True NULLs

~~~sql
SELECT
    COUNT(*) AS customer_count,
    COUNT(email) AS email_count
FROM customers;
~~~

Expected: `customer_count = 4`, `email_count = 3`. Dung's row has a NULL email.

Do not use `COUNT(email)` when the business needs to count customers; likewise, do not use `COUNT(*)` when counting how many emails have been entered.

## 10. Fixture Detecting Fan-Out Bugs in Multi-Table JOINs

An order has multiple `order_items`. If you JOIN `orders` with `order_items`, order-level amounts repeat per detail line.

~~~sql
SELECT
    o.customer_id,
    COUNT(o.order_id) AS order_count_wrong,
    SUM(o.amount) AS total_wrong
FROM orders AS o
JOIN order_items AS i
    ON i.order_id = o.order_id
WHERE o.status = 'PAID'
  AND o.created_at >= TIMESTAMP '2026-01-01 00:00:00'
  AND o.created_at <  TIMESTAMP '2026-02-01 00:00:00'
GROUP BY o.customer_id
ORDER BY o.customer_id;
~~~

For An:

- Order 101 has two item lines, so amount 100 appears twice.
- Order 106 has one line, so amount 100 appears once.
- Wrong sum = 100 + 100 + 100 = **300**, whereas the correct sum is 200.
- Wrong COUNT = 3, whereas the correct order count is 2.

The fixture only needs **one order with two detail lines** to expose duplication; adding a second order with the same amount exposes a flawed "fix."

### 10.1. Why Doesn't SUM(DISTINCT amount) Fix It?

~~~sql
SELECT
    o.customer_id,
    SUM(DISTINCT o.amount) AS distinct_total
FROM orders AS o
JOIN order_items AS i
    ON i.order_id = o.order_id
WHERE o.status = 'PAID'
  AND o.created_at >= TIMESTAMP '2026-01-01 00:00:00'
  AND o.created_at <  TIMESTAMP '2026-02-01 00:00:00'
GROUP BY o.customer_id;
~~~

An has two distinct orders of 100 each. `SUM(DISTINCT amount)` adds the value 100 only once, yielding **100**, which is still wrong. `DISTINCT` on amount is not equivalent to `DISTINCT` on order.

### 10.2. The Right Way: Pre-Aggregate at the Correct Grain

~~~sql
WITH order_totals AS (
    SELECT
        customer_id,
        COUNT(*) AS order_count,
        SUM(amount) AS amount_total
    FROM orders
    WHERE status = 'PAID'
      AND created_at >= TIMESTAMP '2026-01-01 00:00:00'
      AND created_at <  TIMESTAMP '2026-02-01 00:00:00'
    GROUP BY customer_id
),
item_totals AS (
    SELECT
        o.customer_id,
        SUM(i.line_amount) AS line_total
    FROM orders AS o
    JOIN order_items AS i
        ON i.order_id = o.order_id
    WHERE o.status = 'PAID'
      AND o.created_at >= TIMESTAMP '2026-01-01 00:00:00'
      AND o.created_at <  TIMESTAMP '2026-02-01 00:00:00'
    GROUP BY o.customer_id
)
SELECT
    c.customer_id,
    COALESCE(ot.order_count, 0) AS order_count,
    COALESCE(ot.amount_total, 0) AS amount_total,
    COALESCE(it.line_total, 0) AS line_total
FROM customers AS c
LEFT JOIN order_totals AS ot
    ON ot.customer_id = c.customer_id
LEFT JOIN item_totals AS it
    ON it.customer_id = c.customer_id
WHERE c.customer_status = 'ACTIVE'
ORDER BY c.customer_id;
~~~

This keeps each set aggregated at the **customer grain** before JOINing them back together. In a real system, clarify which orders have complete items; if items can be missing, order-level `amount` and `line_total` may differ by design rather than by bug.

## 11. Fixture Detecting Time-Interval Bugs

A solid rule for monthly reports is using a **half-open** interval:

~~~sql
created_at >= start_time
AND created_at < end_time
~~~

For January 2026:

~~~sql
created_at >= TIMESTAMP '2026-01-01 00:00:00'
AND created_at <  TIMESTAMP '2026-02-01 00:00:00'
~~~

### 11.1. Why Not Use BETWEEN?

`BETWEEN` includes both endpoints:

~~~sql
created_at BETWEEN
    TIMESTAMP '2026-01-01 00:00:00'
    AND TIMESTAMP '2026-02-01 00:00:00'
~~~

This would include order 103 at `2026-02-01 00:00:00`, even though that instant marks the start of February.

If you pick `end = 2026-01-31 23:59:59`, you risk missing values with fractional seconds after that, depending on the system's timestamp precision.

### 11.2. Boundary Data Pair

| Order | created_at | Expected for Jan |
| ---: | --- | --- |
| 101 | 2026-01-01 00:00:00 | Included |
| 105 | 2026-01-31 12:00:00 | Included |
| 107 | 2026-01-31 23:59:59.500 | Included |
| 103 | 2026-02-01 00:00:00 | Excluded |

Without order 103 right at the end timestamp, `BETWEEN` and a half-open interval would return identical results on the fixture; the boundary bug would go undetected.

### 11.3. Timezones

If columns store timezone-aware timestamps or UTC, fixtures should include instants right near the boundary in the business timezone:

- Pick the report timezone, e.g., `Asia/Ho_Chi_Minh`.
- Convert local start/end into corresponding instants.
- Bind timezone-aware timestamp values.
- Test instants immediately before, right at, and immediately after the boundary.

Do not use `CURRENT_DATE`, `NOW()`, or the test machine's timezone as fixed test data if expected results must stay stable. Freeze the clock or pass explicit timestamps.

## 12. Fixture Detecting NULL and NOT IN Bugs

SQL uses three-valued logic: TRUE, FALSE, and UNKNOWN. NULL does not mean an empty string, zero, or a default value.

Create a suppression list:

~~~sql
CREATE TEMP TABLE suppression_list (
    customer_id INTEGER
);

INSERT INTO suppression_list(customer_id)
VALUES (2), (NULL);
~~~

We want to find customers not in `suppression_list`.

### 12.1. NOT IN Is Vulnerable to NULL

~~~sql
SELECT c.customer_id
FROM customers AS c
WHERE c.customer_id NOT IN (
    SELECT s.customer_id
    FROM suppression_list AS s
)
ORDER BY c.customer_id;
~~~

The subquery contains NULL. For customers not matching 2, the expression `customer_id NOT IN (2, NULL)` evaluates to UNKNOWN rather than TRUE; thus the query can return **zero rows**.

### 12.2. NOT EXISTS

~~~sql
SELECT c.customer_id
FROM customers AS c
WHERE NOT EXISTS (
    SELECT 1
    FROM suppression_list AS s
    WHERE s.customer_id = c.customer_id
)
ORDER BY c.customer_id;
~~~

Result: **1, 3, 4**. NULL in `suppression_list` does not produce an equality match with any `customer_id`.

### 12.3. Tests Must Include NULL in the Subquery Set

If `suppression_list` only contained value 2, `NOT IN` and `NOT EXISTS` would give identical results. Only adding NULL distinguishes the bug. This is a classic example of **one intentional row** exposing a semantic difference.

If the business allows NULL `customer_id` in the source table, also define how outer NULLs should behave; `NOT EXISTS` alone does not decide whether a NULL ID counts as "not suppressed."

## 13. Fixtures for DISTINCT, GROUP BY, and Duplicates

Duplicates are not always bad data. You need to know at **which level** duplication exists:

- Two rows with identical values that are two distinct orders.
- One order repeated due to JOINing two items.
- Two customers with the same `display_name` but different `customer_id`s.
- Two imported rows sharing the same business key.

### 13.1. DISTINCT Can Mask JOIN Bugs

~~~sql
SELECT DISTINCT
    c.customer_id,
    c.display_name
FROM customers AS c
JOIN orders AS o
    ON o.customer_id = c.customer_id;
~~~

`DISTINCT` makes each customer appear once, but does not prove the JOIN is right. If the JOIN uses the wrong key, `DISTINCT` can hide part of the symptom while other aggregates remain wrong.

### 13.2. Two Customers with the Same Name

If you need to test primary keys and `GROUP BY`:

~~~sql
INSERT INTO customers
    (customer_id, display_name, customer_status, email)
VALUES
    (5, 'An Nguyen', 'ACTIVE', 'an2@example.test');
~~~

Two customers share the same name but have different IDs. If a query runs `GROUP BY display_name`, they get merged. If the business requires one row per customer, you must `GROUP BY customer_id` and the required attributes.

Only add this case when the query risks grouping by display name; fixtures do not need every variant in every test.

## 14. Fixtures for Constraints and Invalid Data

Test data does not only verify that queries return right results; it must also verify that the database rejects invalid states.

For the `orders` table:

- `amount` must be >= 0.
- `order_id` must be unique.
- `customer_id` must exist.
- `status` must be within the valid domain.

### 14.1. Attempting a CHECK Violation

~~~sql
INSERT INTO orders
    (order_id, customer_id, amount, status, created_at)
VALUES
    (999, 1, -1, 'PAID', TIMESTAMP '2026-01-10 00:00:00');
~~~

Expected: the database rejects it due to negative amount.

### 14.2. Attempting a FOREIGN KEY Violation

~~~sql
INSERT INTO orders
    (order_id, customer_id, amount, status, created_at)
VALUES
    (998, 9999, 10, 'PAID', TIMESTAMP '2026-01-10 00:00:00');
~~~

Expected: the database rejects it because `customer_id` does not exist.

### 14.3. Attempting a Duplicate PRIMARY KEY

~~~sql
INSERT INTO orders
    (order_id, customer_id, amount, status, created_at)
VALUES
    (101, 1, 10, 'PAID', TIMESTAMP '2026-01-10 00:00:00');
~~~

Expected: the database rejects duplicate `order_id`.

### 14.4. Do Not Catch Any Error and Call It PASS

In automated tests, assert the exact expected error type, `SQLSTATE`, or constraint name. If a statement fails due to missing permissions, a missing table, or a syntax error, that is not proof that `CHECK`/`FK` works.

## 15. Writing Assertions Comparing Actual vs. Expected

A test query must verify **rows, columns, duplicates, and ordering if ordering is part of the contract**.

### 15.1. Expected Relation with VALUES

~~~sql
WITH actual AS (
    SELECT
        c.customer_id,
        COUNT(o.order_id) AS paid_order_count,
        COALESCE(SUM(o.amount), 0) AS paid_total
    FROM customers AS c
    LEFT JOIN orders AS o
        ON o.customer_id = c.customer_id
       AND o.status = 'PAID'
       AND o.created_at >= TIMESTAMP '2026-01-01 00:00:00'
       AND o.created_at <  TIMESTAMP '2026-02-01 00:00:00'
    WHERE c.customer_status = 'ACTIVE'
    GROUP BY c.customer_id
),
expected(customer_id, paid_order_count, paid_total) AS (
    VALUES
        (1, 2, 200.00),
        (2, 2, 200.00),
        (4, 0,   0.00)
),
missing_or_wrong AS (
    SELECT * FROM expected
    EXCEPT
    SELECT * FROM actual
),
unexpected AS (
    SELECT * FROM actual
    EXCEPT
    SELECT * FROM expected
)
SELECT 'missing_or_wrong' AS issue, *
FROM missing_or_wrong
UNION ALL
SELECT 'unexpected' AS issue, *
FROM unexpected;
~~~

If the result is empty, `actual` and `expected` match under set comparison here. For problems where duplicates might occur and need checking, use **EXCEPT ALL** on supporting engines or also compare counts/frequencies per key; plain `EXCEPT` deduplicates before comparing.

### 15.2. Comparing Row Count

~~~sql
SELECT COUNT(*) AS actual_rows
FROM (
    SELECT c.customer_id
    FROM customers AS c
    LEFT JOIN orders AS o
        ON o.customer_id = c.customer_id
       AND o.status = 'PAID'
       AND o.created_at >= TIMESTAMP '2026-01-01 00:00:00'
       AND o.created_at <  TIMESTAMP '2026-02-01 00:00:00'
    WHERE c.customer_status = 'ACTIVE'
    GROUP BY c.customer_id
) AS result_set;
~~~

Expected = **3**. Still, counting rows alone is insufficient; each value must be checked.

### 15.3. Assertions with Clear Messages

In PostgreSQL you can use a `DO` block:

~~~sql
DO $$
DECLARE
    v_count INTEGER;
    v_dung_total NUMERIC;
BEGIN
    SELECT COUNT(*)
    INTO v_count
    FROM customers
    WHERE customer_status = 'ACTIVE';

    IF v_count <> 3 THEN
        RAISE EXCEPTION
            'Expected 3 active customers, got %', v_count;
    END IF;

    SELECT COALESCE(SUM(o.amount), 0)
    INTO v_dung_total
    FROM customers AS c
    LEFT JOIN orders AS o
        ON o.customer_id = c.customer_id
       AND o.status = 'PAID'
       AND o.created_at >= TIMESTAMP '2026-01-01 00:00:00'
       AND o.created_at <  TIMESTAMP '2026-02-01 00:00:00'
    WHERE c.customer_id = 4;

    IF v_dung_total <> 0 THEN
        RAISE EXCEPTION
            'Expected Dung total 0, got %', v_dung_total;
    END IF;
END;
$$;
~~~

This is PostgreSQL syntax. Other systems have different assertion/procedural test mechanisms; the principle is that test failure messages must clearly state both expected and actual values.

## 16. Designing Test Data for NULL, Zero, and Empty String

These three cases are often conflated:

| Value | Meaning |
| --- | --- |
| NULL | Missing / unknown value |
| 0 | Numeric value equal to zero |
| '' | String present with zero characters (Oracle has special semantics) |

For example, `amount = 0` on order 103 is a valid order with value 0, not a missing order. Customer 4 has no orders, so `COUNT(order_id) = 0` and `SUM(amount) = NULL` before `COALESCE`. Dung's email is NULL because no email is recorded.

### 16.1. Why Do We Need Both Zero and No Rows?

If a fixture only contains orders with `amount > 0`, a query mixing up `SUM`/`COALESCE` or adding `amount > 0` could still pass. Having an `amount = 0` row distinguishes:

- Having a valid order with amount 0.
- Having no orders at all.
- Having an order with NULL amount (if the schema permits it).

Do not allow NULL `amount` if the business requires `NOT NULL`; instead, test that the constraint rejects NULL.

### 16.2. Testing NULL on a Nullable Column

~~~sql
SELECT
    COUNT(*) AS all_customers,
    COUNT(email) AS customers_with_email,
    COUNT(*) - COUNT(email) AS customers_without_email
FROM customers;
~~~

Expected: **4, 3, 1**.

## 17. Test Data for GROUP BY and Aggregations

When writing tests for `SUM`, `AVG`, `MIN`, `MAX`, `COUNT`, create data capable of distinguishing these bugs:

- A group with multiple rows.
- A group with no rows (when using `LEFT JOIN`).
- NULLs in the aggregated column if permitted by schema.
- Zero values.
- Two identical values from two separate events.
- Negative values if refunds/adjustments are allowed.
- Groups with distinct keys sharing the same display name.

### 17.1. AVG Can Fail When Averaging Averages

~~~text
Group A: 10, 20        → AVG = 15
Group B: 100           → AVG = 100
~~~

The average of the two averages = 57.5, whereas the overall average across all three rows = 43.333... . When an overall average is needed, sum totals and counts or compute `AVG` over the base set; do not average precomputed averages without weighting.

### 17.2. SUM(DISTINCT) Does Not Fix Fan-Out Generally

If two distinct orders share `amount = 100`, `SUM(DISTINCT amount)` only adds 100 once. Fixtures need **two orders with the same amount** to expose this flawed fix.

## 18. Test Data for JOINs and Relationships

A small relational fixture set should include:

1. A parent with no children.
2. A parent with exactly one child.
3. A parent with multiple children.
4. A child with a NULL attribute if allowed.
5. Two parents with identical display attributes but different keys.
6. An invalid foreign key to test constraints (run in a separate negative test case).
7. Multiple children sharing the same measurement value to expose bogus `DISTINCT`.

### 18.1. Choose Stable Keys

Use explicit IDs like 101, 102, 103 in fixtures instead of relying on auto-incrementing `IDENTITY`/`AUTO_INCREMENT`/sequences. Generated IDs may not roll back or may leave gaps depending on the engine.

### 18.2. Never JOIN on Display Columns

If two customers share the name `An Nguyen`, JOINing on `display_name` causes mis-joins or row multiplication. Use defined relational keys, typically `customer_id` or an appropriate tenant-scoped composite key.

## 19. Test Data for NOT EXISTS, Anti-Joins, and NULLs

An anti-join query finding customers without orders:

~~~sql
SELECT c.customer_id
FROM customers AS c
WHERE NOT EXISTS (
    SELECT 1
    FROM orders AS o
    WHERE o.customer_id = c.customer_id
)
ORDER BY c.customer_id;
~~~

Expected: **4**.

To find customers with no PAID orders:

~~~sql
SELECT c.customer_id
FROM customers AS c
WHERE NOT EXISTS (
    SELECT 1
    FROM orders AS o
    WHERE o.customer_id = c.customer_id
      AND o.status = 'PAID'
)
ORDER BY c.customer_id;
~~~

Expected includes customers **3 and 4**:

- Customer 3 only has a CANCELLED order.
- Customer 4 has no orders.

These two different cases both satisfy "no PAID orders." If business logic needs to distinguish "never placed an order" from "placed orders but all were cancelled," the fixture already contains the data to do so.

## 20. Determinism: Fixed Data and Explicit Ordering

Tests must yield the same result when run repeatedly under identical conditions.

Avoid depending on:

- `CURRENT_DATE`, `NOW()`, or `SYSDATE` without freezing time.
- Unseeded `RANDOM()`/`RAND()`.
- `IDENTITY`/sequences assuming they start at 1.
- Default row order without `ORDER BY`.
- Default locale/collation of the test runner machine.
- Operating system timezone.
- Leftover data from a previous test run.
- Another earlier test mutating the table.

### 20.1. ORDER BY in Assertions

SQL does not guarantee result order without `ORDER BY`. If the contract requires sorting:

~~~sql
SELECT customer_id, display_name
FROM customers
ORDER BY display_name, customer_id;
~~~

Include the tie-breaker `customer_id` so ordering remains deterministic when two names match.

If a test only checks the result set, compare by key/set instead of assuming returned row order.

### 20.2. Do Not Use Current Time to Construct Boundaries

Do not `INSERT` data using `CURRENT_TIMESTAMP` and compare against "current month" in tests without controlling the clock. Tests can flip outcomes on the first day of a month, the last day of a month, or when run in a different timezone.

Use fixed timestamps like the fixture in Section 4, or pass start/end via bind parameters.

## 21. Independent Tests, Transactions, and Cleanup

One test must not rely on a previous test having inserted data or mutated state.

A pattern for PostgreSQL:

~~~sql
BEGIN;

-- Set up test fixture.
-- Run the query under test.
-- Assert results.

ROLLBACK;
~~~

If a test errors midway, the transaction rolls back so no changes remain. In PostgreSQL, after an error inside a transaction, you must roll back the entire transaction or roll back to a savepoint before running the next statement.

### 21.1. SAVEPOINT for Negative Tests

~~~sql
BEGIN;
SAVEPOINT before_invalid_insert;

-- Intentionally violate CHECK amount >= 0.
INSERT INTO orders
    (order_id, customer_id, amount, status, created_at)
VALUES
    (999, 1, -1, 'PAID', TIMESTAMP '2026-01-10 00:00:00');

-- After error, recover to savepoint on the same connection.
ROLLBACK TO SAVEPOINT before_invalid_insert;

SELECT COUNT(*) AS invalid_order_count
FROM orders
WHERE order_id = 999;

ROLLBACK;
~~~

The count result is 0. Some clients abort a script immediately when the `INSERT` errors; in that case, catch the error and send `ROLLBACK TO SAVEPOINT` over the same connection.

### 21.2. DDL and Transactions Differ Across Engines

Do not assume all DDL rolls back identically:

- PostgreSQL supports transactions for many DDL operations.
- MySQL performs implicit commits on many DDL statements.
- Oracle performs implicit commits on many DDL statements.
- SQL Server supports transactional DDL for many operations depending on the statement.
- SQLite allows many DDL statements to participate in transactions.

If fixtures create schemas/tables during tests, know how the engine and test framework manage DDL.

### 21.3. Avoid Arbitrary TRUNCATE Cleanup

`TRUNCATE` can trigger implicit commits or engine-specific restrictions, be blocked by foreign keys, reset identities/sequences differently, or affect shared data outside the fixture. In isolated test environments, pick an appropriate cleanup strategy. When using transaction rollback, per-row deletion after each test is usually unnecessary.

## 22. Splitting Fixtures by Test Type

| Test Type | Appropriate Fixture | Goal |
| --- | --- | --- |
| Query/function unit test | 1–10 intentional rows | Logic and boundaries |
| Integration test | Multiple tables, FKs, roles, transactions | Real component interaction |
| Regression test | Fixture reproducing a past bug | Prevent bug recurrence |
| Migration test | Old schema + representative data | Verify upgrades |
| Performance test | Large volume, realistic distribution | Latency, indexes, cardinality |
| Concurrency test | Multiple sessions and contended states | Locks, isolation, race conditions |

**Small datasets do not replace performance datasets.** Small sets make logic easy to verify; performance requires realistic volume and distribution.

### 22.1. Regression Fixtures

When a bug is found:

1. Record the query and minimal data that reproduce the bug.
2. Create an independent test with its expected result.
3. Run the test to confirm the bug fails before fixing if possible.
4. Fix the logic.
5. Re-run the test and related tests.
6. Keep the fixture in the repository alongside the corresponding migrations/schema.

A bug can often be reproduced with two or three rows; do not turn regression tests into full production clones.

## 23. Pairwise and Combinatorial Testing

When there are many data dimensions:

- `customer_status`: ACTIVE / INACTIVE.
- `order_status`: PAID / NEW / CANCELLED.
- `amount`: zero / positive.
- `email`: NULL / not NULL.
- `created_at`: before / inside / at end.

The full combinatorial product grows rapidly. You do not always need the Cartesian product of all values.

**Pairwise testing** picks test cases so that every pair of values across dimensions appears at least once. It works well when bugs typically arise from interactions between two factors.

However, pairwise testing does not guarantee catching bugs triggered only when three or more conditions combine. For critical boundaries, write dedicated, intentional test cases.

### 23.1. When Is Full Combination Needed?

Consider full combinations or stronger structured testing when:

- Sensitive authorization/permission logic is involved.
- Conditions are interdependent.
- A bug could leak data or corrupt transactions.
- There is a multi-step state machine.
- A specific combination caused a real incident.

## 24. Separating Expected Result from Implementation

A common mistake is using the same SQL expression to compute both `actual` and `expected`. If the expression has a bug, the test still passes.

Bad example:

~~~sql
WITH actual AS (
    SELECT SUM(amount) AS total
    FROM orders
    WHERE status = 'PAID'
),
expected AS (
    SELECT SUM(amount) AS total
    FROM orders
    WHERE status = 'PAID'
)
SELECT * FROM actual
EXCEPT
SELECT * FROM expected;
~~~

Both sides repeat the same implementation and provide no independent oracle.

Better approaches:

- Compute `expected` manually from requirements and fixtures on a small dataset.
- Write `expected` as `VALUES`/JSON/test assertions.
- Or use an independent implementation with simpler semantics.

For instance, the `expected` relation in Section 15 explicitly lists three rows: `(1,2,200)`, `(2,2,200)`, `(4,0,0)`.

## 25. Testing Arithmetic and Data Types

Numeric data also needs discriminating pairs:

- 0 and NULL.
- Negative and positive numbers.
- Values right at `DECIMAL` limits.
- Values exceeding precision/scale.
- Two values differing after rounding.
- Division with remainder.
- Sums exceeding data type range.

### 25.1. Using DECIMAL for Money

~~~sql
CREATE TEMP TABLE money_cases (
    case_id INTEGER PRIMARY KEY,
    amount DECIMAL(12,2) NOT NULL
);

INSERT INTO money_cases(case_id, amount)
VALUES
    (1, 0.00),
    (2, 0.01),
    (3, 1.005),
    (4, 999999999.99);
~~~

Note: whether literal `1.005` is stored as `1.01`, `1.00`, or rounded differently depends on the engine and type conversion rules. To test rounding, specify input precision, arithmetic operation, and rounding mode explicitly, then determine expected output for that exact engine.

### 25.2. Avoid Float for Exact Monetary Checks

`FLOAT`/`REAL` uses approximate binary representations for many decimal numbers. Exact-equality assertions can fail due to representation error. Use `DECIMAL`/`NUMERIC` or integer smallest-currency units per business rules; when using approximate types, choose a justified tolerance.

## 26. Testing Collations and Strings

A small fixture can contain:

~~~text
An
AN
An 
Án
An (NFC)
An (NFD if combining characters exist)
~~~

These values test case-sensitivity/insensitivity, accent-sensitivity/insensitivity, trailing whitespace, Unicode normalization, and `UNIQUE` indexes.

Do not record results on one database and blindly apply them to another; collation and normalization differ by engine and version.

## 27. Testing NULL and Three-Valued Logic

The following conditions are not equivalent:

~~~sql
column = NULL
column IS NULL
column <> NULL
column IS NOT NULL
~~~

In SQL, `= NULL` and `<> NULL` generally evaluate to UNKNOWN, not a NULL check. Use `IS NULL`/`IS NOT NULL`.

A NULL fixture can discriminate:

~~~sql
SELECT customer_id
FROM customers
WHERE email IS NULL;
~~~

Expected: customer 4.

### 27.1. NULL in Comparisons

~~~sql
SELECT
    NULL = NULL AS equals_null,
    NULL <> NULL AS not_equals_null,
    NULL IS NULL AS is_null;
~~~

In standard SQL logic, the first two expressions evaluate to UNKNOWN/NULL; the last evaluates to TRUE.

### 27.2. NULL in Aggregates

`COUNT(column)`, `SUM`, and `AVG` generally ignore NULL values; `COUNT(*)` counts rows. Fixtures need NULLs whenever logic relies on counting non-missing values.

## 28. Testing Transactions and Concurrency

A single-session fixture does not catch all transaction bugs. When logic depends on concurrent sessions, design contention tests:

- Two transactions reading the same row and both updating it.
- Two requests creating the same business key.
- One transaction deleting a parent while another adds a child.
- Two transactions updating rows in opposite order, risking a deadlock.
- A request retrying when the client is unsure whether `COMMIT` succeeded.

### 28.1. Testing Race Conditions Requires Multiple Connections

~~~text
Session A: BEGIN
Session A: SELECT balance

Session B: BEGIN
Session B: SELECT balance

Session A: UPDATE balance = ...
Session A: COMMIT

Session B: UPDATE based on stale value
Session B: COMMIT
~~~

The expected result depends on isolation level and update strategy. Tests must assert invariants—such as non-negative balance or inventory never oversold—rather than only checking individual statements.

### 28.2. Do Not Simulate Concurrency Sequentially on One Connection

Running A then B on the same session is not equivalent to two genuinely concurrent transactions. Use two connections, synchronize their starting points, and verify engine-specific isolation and locking.

## 29. Multi-DBMS Testing

The same business fixture can compare PostgreSQL, MySQL, SQL Server, Oracle, and SQLite, provided you separate:

- **Business expected result:** which customers, which orders, which totals.
- **Dialect-specific expectations:** data types, NULL/empty string, timestamp precision, collation, and error codes.

### 29.1. Differences to Watch

| Topic | What to Verify When Porting Fixtures |
| --- | --- |
| TEMP table | Session scope, syntax, and lifecycle |
| Timestamp | Precision, timezone, literal and bind type |
| DECIMAL | Precision/scale and rounding |
| Empty string | Oracle treats empty string as NULL in many contexts |
| Boolean | Types/representations differ; SQLite commonly uses integer conventions |
| Identity/sequence | May have gaps after rollback |
| DDL transaction | Implicit commits and rollback support differ |
| EXCEPT/INTERSECT | Syntax and EXCEPT ALL support differ |
| Constraint error | SQLSTATE/error numbers and constraint names differ |
| Collation | Case/accent/padding/Unicode rules differ |

### 29.2. Do Not Expect Byte-for-Byte Identical Strings Across Systems

A numeric result can have the same value while displaying different scale: `200`, `200.0`, `200.00`. If scale is not part of the contract, compare numeric values instead of formatted output strings. If an API requires fixed scale, test types and serialization separately.

## 30. Synthetic Data, Production Data, and Privacy

Fixtures for unit/integration tests should prefer **synthetic data**:

- Fictional names.
- Emails under example-reserved domains such as `example.test`.
- IDs that do not collide with real records.
- No real national IDs, tokens, passwords, or customer notes.

If production-like data is needed for performance testing:

1. Use synthetic data with a matching statistical distribution.
2. Or apply risk-assessed masking/anonymization.
3. Never copy sensitive data onto personal laptops/CI merely for test convenience.
4. Protect test backups, logs, and artifacts.
5. Document data provenance and retention limits.

Well-designed small datasets rarely need real customer data.

## 31. Mental Checklist Before Adding a Record

Before adding each new row, ask:

1. Which requirement does it test?
2. Which bug does it separate from a correct implementation?
3. If this row were removed, which bug would go undetected?
4. Can its role be combined with another row while staying easy to understand?
5. Does it make the expected result harder to compute by hand?
6. Does it depend on insertion order or auto-generated IDs?
7. Does it introduce unintended duplicates?
8. Does it violate a constraint making the fixture impossible to load?
9. Could it interfere with other tests?
10. Should it live in a dedicated fixture to isolate a bug instead of the shared fixture?

More rows do not automatically make a better test; **every row must contribute test signal**.

## 32. Common Pitfalls When Designing Test Data

| Design Mistake | Consequence | How to Improve |
| --- | --- | --- |
| Only one happy-path row | Boundary/NULL/duplicate bugs stay hidden | Add intentional control cases |
| Random data without clear expected output | Hard to tell what is right | Use fixed IDs/values and hand-computed expected |
| No parent without children | Buggy INNER JOIN still passes | Add one childless parent |
| All orders share the same status | Missing status filter goes undetected | Include PAID/NEW/CANCELLED |
| All amounts are distinct | Buggy SUM(DISTINCT) goes undetected | Two distinct orders with identical amount |
| Every order has only one item | Fan-out never occurs | One order with at least two items |
| No row right on boundary | Buggy BETWEEN still passes | Add a row right at end timestamp |
| No NULL in subquery set | NOT IN appears to work | Add a NULL to discriminate |
| Asserting only grand total | Missing rows can still produce right sum | Assert each key and each value |
| Asserting only COUNT(*) | Wrong column values stay hidden | Compare the full expected relation |
| Using DISTINCT to hide duplicates | JOIN bugs get masked | Verify grain and multiplicity |
| Using SUM(DISTINCT amount) | Merges two orders of equal amount | Pre-aggregate by order_id |
| Computing expected with same query | Same bug on both sides | Independent expected oracle |
| Test depends on prior test's data | Fails when run in isolation | Independent fixture setup/teardown |
| Relying on IDENTITY starting at 1 | Flaky after rollbacks/retries | Use explicit IDs or look up keys |
| Missing ORDER BY | Unstable result ordering | ORDER BY with tie-breaker |
| Using NOW/CURRENT_DATE | Tests break across dates/timezones | Fixed clock, explicit timestamps |
| Not testing negative constraints | Invalid data accepted silently | Negative tests for exact constraints |
| Treating any exception as PASS | Wrong error passes test | Assert specific SQLSTATE/constraint |
| Using small fixtures for performance conclusions | Does not reflect production | Dedicated performance dataset |
| Running concurrency tests on one session | Creates no real contention | Synchronized multiple connections |
| Using real customer data in tests | Privacy risk | Synthetic/masked data |

## 33. Practice Exercises

Use the fixture from Section 4. Write out the expected result before running each SQL statement under test.

1. Create the three tables `customers`, `orders`, `order_items` with PK/FK/CHECK constraints.
2. Load four customers and seven orders per the sample dataset.
3. Explain the purpose of each customer and each order.
4. Write a query counting January PAID orders per customer.
5. Write a query summing January PAID amounts per customer, preserving customers without orders.
6. Replace `LEFT JOIN` with `INNER JOIN`; identify which row disappears.
7. Move the status condition from `ON` to `WHERE`; explain the result.
8. Compare `COUNT(*)` and `COUNT(order_id)` for customer 4.
9. Compare `COUNT(*)` and `COUNT(email)` on `customers`.
10. Add a CANCELLED order with amount 50; verify it is excluded from PAID totals.
11. Add a NEW order right before month end; verify it is excluded.
12. Try `BETWEEN` up to `2026-02-01`; check whether order 103 is wrongly included.
13. Try the half-open interval `[2026-01-01, 2026-02-01)`; confirm order 103 is excluded.
14. JOIN `orders` with `order_items` then `SUM(order.amount)`; compute the fan-out for An.
15. Try `SUM(DISTINCT amount)`; explain why An's total is wrong.
16. Write a CTE aggregating `orders` by customer before JOINing.
17. Add `suppression_list` containing `customer_id` 2 and NULL; compare `NOT IN` vs. `NOT EXISTS`.
18. Write an anti-join test finding customers without PAID orders.
19. Add a customer with a duplicate `display_name` but distinct `customer_id`; test `GROUP BY` by name vs. by ID.
20. Write an actual/expected assertion using `VALUES` and `EXCEPT`.
21. Explain when `EXCEPT ALL` or multiplicity comparison is needed.
22. Write a PostgreSQL `DO` block asserting customer 4 has `paid_total = 0`.
23. Try `INSERT`ing a negative amount and verify `CHECK` rejects it.
24. Try `INSERT`ing a non-existent `customer_id` and verify `FK` rejects it.
25. Try `INSERT`ing a duplicate `order_id` and verify `PK` rejects it.
26. Run a negative test inside a `SAVEPOINT` and then `ROLLBACK TO SAVEPOINT`.
27. Write NULL/zero/empty-string tests for email/notes fields.
28. Design a fixture testing `AVG` across groups of different sizes.
29. Write a two-session test updating the same balance and state the invariant to preserve.
30. Create a minimal regression fixture for a bug you introduce yourself, and record the expected result.
31. Pick one test needing 10 rows and one test needing a large dataset; explain why.
32. Design a pairwise test across `customer_status`, `order_status`, `amount`, and `email`.
33. Write a test using fixed timestamps instead of `CURRENT_TIMESTAMP`.
34. Write an ordering test with a tie-breaker when two customers share a name.
35. Propose how to generate synthetic data for performance testing without using real data.

### Self-Check Questions

**Question 1.** Is the best test dataset the one with the most rows?

**Answer:** **No.** The best dataset is small yet discriminates important correct vs. buggy behaviors.

**Question 2.** To catch a buggy `INNER JOIN` when requirements ask to preserve parents without children, what kind of data is needed?

**Answer:** At least one parent with no matching children.

**Question 3.** When `LEFT JOIN`ing a customer with no orders, do `COUNT(*)` and `COUNT(order_id)` return the same result?

**Answer:** **No.** `COUNT(*)` counts the outer-joined row; `COUNT(order_id)` ignores NULL.

**Question 4.** Why do we need two distinct orders with the same amount when testing `SUM(DISTINCT amount)`?

**Answer:** Because `DISTINCT` on amount collapses two valid orders into a single value.

**Question 5.** Why do we need an order right at `2026-02-01 00:00:00`?

**Answer:** To distinguish a half-open January interval from `BETWEEN`, which includes the upper endpoint.

**Question 6.** Is `NOT IN` always safe when the subquery contains NULL?

**Answer:** **No.** NULL can turn the predicate into UNKNOWN; `NOT EXISTS` is usually more suitable for anti-joins.

**Question 7.** Does `SUM(DISTINCT order.amount)` fix fan-out when JOINing `order_items`?

**Answer:** **No.** Two separate orders with the same amount get collapsed; you must aggregate at the proper grain.

**Question 8.** Is a test that only asserts the grand total amount sufficient to catch missing customers from the result?

**Answer:** **No.** You must check each key/row and its corresponding values.

**Question 9.** Does using `NOW()` to build date fixtures guarantee deterministic tests?

**Answer:** **No.** Use fixed timestamps or a controlled clock.

**Question 10.** Is running two queries sequentially on the same connection equivalent to concurrency testing?

**Answer:** **No.** You need multiple genuinely contending sessions/connections.

**Question 11.** Does a small dataset replace performance testing on millions of records?

**Answer:** **No.** Logic tests and performance tests require datasets tailored to different goals.

**Question 12.** Should expected results be computed by repeating the exact query under test?

**Answer:** **No.** Doing so repeats the same bug; expected results must be independent.

## 34. Core Takeaways

**Design test data from the bugs you want to catch.** Write down the query contract, list plausible bugs, and craft minimal records that force right and wrong results to diverge.

A small yet effective SQL fixture set typically includes:

~~~text
1 parent without children
1 parent with one child
1 parent with multiple children
2 distinct records with the same measured value
1 NULL value
1 zero value
1 excluded status
1 row right before/at the boundary
1 1:N relationship causing fan-out
1 negative case violating a constraint
~~~

For aggregate queries, know the **grain** of each table and aggregate before JOINs multiply rows. For `LEFT JOIN`, check `ON`/`WHERE` filter placement and `COUNT(column)`. For anti-joins, test NULLs to catch `NOT IN`. For time ranges, use half-open intervals and boundary rows. For assertions, compare the row set, values, and multiplicity when relevant—not just row counts or grand totals.

Finally, fixtures must be **deterministic, independent, and safe**: fixed IDs/timestamps, `ORDER BY` for ordering assertions, no cross-test dependencies, clear rollback/cleanup, and synthetic data by default. Use small datasets to verify logic, representative datasets to measure performance, and multiple connections when testing concurrency. A handful of purposeful rows can uncover bugs that thousands of random rows will never touch.
