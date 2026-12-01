# Defining the Expected Result Set and Row-Level Granularity

A query can run successfully and still return the wrong result. It may have extra rows, missing rows, duplicated orders, incorrect totals, or dropped rows that lack related data. Bugs often arise when we fail to clearly define **what one row in the result represents** and **exactly which rows must appear**.

For example, the requirement "list orders with their total amount" can be interpreted in several ways:

- One row per order.
- One row per product in the order.
- One row per payment.
- One row per order-and-product pair.

If a query JOINs three tables with one-to-many relationships, the result may have more rows than the number of orders. If testing only looks at the first few rows or only compares the total row count, duplication bugs can go unnoticed.

The **Database SQL → Testing and Debugging** lesson guides you on how to define a verifiable SQL result:

1. Write a result contract before writing the query: columns, data types, semantics, and inclusion criteria.
2. Determine the **grain** (level of detail) — which entity or combination of entities one row represents.
3. Predict cardinality and detect JOINs that duplicate or drop rows.
4. Build small datasets with clear expected results, including NULLs, duplicates, and edge cases.
5. Compare the actual result against the expected result by values, row count, uniqueness, and order when ordering is meaningful.
6. Distinguish SQL logic bugs from differences in data types, numeric precision, timestamps, transaction snapshots, and client display formatting.

The main examples use **PostgreSQL**, with notes for SQL Server, MySQL, Oracle, and SQLite. Object names start with `lab_r414_` to scope the lab exercises. Run the data-creation commands in a sandbox database.

## 1. The Expected Result Is a Contract

Before writing SQL, describe the result you need to receive. A good result contract answers:

| Component | Question to Define |
| --- | --- |
| Purpose | Which business requirement does the query solve? |
| Grain | Does each row represent an order, an order line, a customer, or a pair? |
| Columns | Which columns must be returned, and what are their names and meanings? |
| Types | What are the data types, nullability, and precision? |
| Row inclusion | Which rows must appear, and which rows must be excluded? |
| Uniqueness | Which key must be unique in the result? |
| Relationships | Are JOIN relationships one-to-one, one-to-many, or many-to-many? |
| Aggregation | Over which set of rows are sums, counts, and averages computed? |
| Ordering | Is a deterministic order required? If so, what is the tie-breaker? |
| Time boundary | Which timezone is the date/time range in, and are boundaries inclusive? |
| Error behavior | Is invalid data rejected, ignored, or does it return a specific error code? |

### 1.1. Example Order Report Contract

Requirement: "List orders along with customer information and the total value of order lines."

We make it concrete:

- **One row per order**, including orders with no order lines yet.
- Includes order ID, customer code, status, and total item amount.
- Total item amount equals the sum of quantity times unit price across each line.
- Orders with no order lines have a total of 0.
- Each order appears only once.
- Ordered ascending by order ID if the result is used for comparison or pagination.

This contract immediately catches a query returning two rows for an order with two products: that query is returning at the **order-line** grain, not the **order** grain.

### 1.2. A Plausible-Looking Result Is Not Necessarily Correct

A result can have the right row count but wrong contents; the right grand total but misallocated across orders; the right order IDs but duplicated; or the right first few rows while missing rows on later pages. Therefore, **a screenshot of the result is not a test specification**. Define testable invariants instead.

## 2. Grain — The Level of Detail of One Row

**Grain** is the unit of data represented by each row of a table or query result.

| Grain | Example Key Identifying One Row |
| --- | --- |
| One row per customer | customer_id |
| One row per order | order_id |
| One row per order line | order_id + line_id |
| One row per payment | payment_id |
| One row per product in an order | order_id + product_id, if a product appears only once |
| One row per customer per month | customer_id + month_start |

Without defining the grain, you cannot tell whether a duplicate row is a bug or valid. Two rows with the same `customer_id` are wrong in a one-row-per-customer report, but valid in a transaction history table.

### 2.1. Source Grain and Result Grain Can Differ

~~~text
order_items
  one row / product line
          |
          | GROUP BY order_id
          v
order_totals
  one row / order
~~~

`GROUP BY` transforms data from the order-line level to the order level. That is an intentional transformation; it must be documented and verified after the transformation.

### 2.2. Checking Uniqueness by Grain

If the grain is one row per order:

~~~sql
SELECT
    order_id,
    COUNT(*) AS row_count
FROM lab_r414_order_report
GROUP BY order_id
HAVING COUNT(*) > 1;
~~~

Expected is **zero rows**. If the grain is one row per order line, check the composite key `order_id` and `line_id`. Do not check uniqueness on a single column when the actual requirement uses a composite key.

## 3. Practice Dataset with One-to-Many Relationships

We create four tables to observe the difference between orders, order lines, and payments.

### 3.1. Create Schema and Tables

~~~sql
CREATE TABLE lab_r414_customers (
    customer_id INTEGER PRIMARY KEY,
    customer_code TEXT NOT NULL UNIQUE,
    customer_name TEXT NOT NULL
);

CREATE TABLE lab_r414_orders (
    order_id INTEGER PRIMARY KEY,
    customer_id INTEGER NOT NULL
        REFERENCES lab_r414_customers(customer_id),
    order_status TEXT NOT NULL,
    created_at TIMESTAMPTZ NOT NULL
);

CREATE TABLE lab_r414_order_items (
    line_id INTEGER PRIMARY KEY,
    order_id INTEGER NOT NULL
        REFERENCES lab_r414_orders(order_id),
    product_code TEXT NOT NULL,
    quantity INTEGER NOT NULL CHECK (quantity > 0),
    unit_price NUMERIC(12, 2) NOT NULL CHECK (unit_price >= 0)
);

CREATE TABLE lab_r414_payments (
    payment_id INTEGER PRIMARY KEY,
    order_id INTEGER NOT NULL
        REFERENCES lab_r414_orders(order_id),
    paid_amount NUMERIC(12, 2) NOT NULL CHECK (paid_amount >= 0),
    paid_at TIMESTAMPTZ NOT NULL
);
~~~

### 3.2. Load Customer and Order Data

~~~sql
INSERT INTO lab_r414_customers (
    customer_id, customer_code, customer_name
)
VALUES
    (1, 'C001', 'An Nguyen'),
    (2, 'C002', 'Binh Tran'),
    (3, 'C003', 'Chi Le');

INSERT INTO lab_r414_orders (
    order_id, customer_id, order_status, created_at
)
VALUES
    (101, 1, 'PAID',      TIMESTAMPTZ '2026-01-10 09:00:00+07'),
    (102, 1, 'NEW',       TIMESTAMPTZ '2026-01-11 10:00:00+07'),
    (103, 2, 'PAID',      TIMESTAMPTZ '2026-01-12 11:00:00+07'),
    (104, 3, 'CANCELLED', TIMESTAMPTZ '2026-01-13 12:00:00+07');
~~~

### 3.3. Load Order Lines

~~~sql
INSERT INTO lab_r414_order_items (
    line_id, order_id, product_code, quantity, unit_price
)
VALUES
    (1, 101, 'PEN',   2, 100.00),
    (2, 101, 'BOOK',  1,  50.00),
    (3, 102, 'PEN',   1, 100.00),
    (4, 103, 'MOUSE', 3,  40.00),
    (5, 104, 'PAD',   2,  30.00);
~~~

| line_id | order_id | product_code | quantity | unit_price | line_total |
| ---: | ---: | --- | ---: | ---: | ---: |
| 1 | 101 | PEN | 2 | 100.00 | 200.00 |
| 2 | 101 | BOOK | 1 | 50.00 | 50.00 |
| 3 | 102 | PEN | 1 | 100.00 | 100.00 |
| 4 | 103 | MOUSE | 3 | 40.00 | 120.00 |
| 5 | 104 | PAD | 2 | 30.00 | 60.00 |

### 3.4. Load Payments

~~~sql
INSERT INTO lab_r414_payments (
    payment_id, order_id, paid_amount, paid_at
)
VALUES
    (1, 101, 100.00, TIMESTAMPTZ '2026-01-10 09:10:00+07'),
    (2, 101, 150.00, TIMESTAMPTZ '2026-01-10 09:20:00+07'),
    (3, 103, 120.00, TIMESTAMPTZ '2026-01-12 11:10:00+07');
~~~

Order 101 has **two order lines and two payments**. Orders 102 and 104 have no payments yet. This data is intentionally crafted to expose row-duplication bugs during JOINs.

### 3.5. Cardinality Map

~~~text
customers (1) ----< orders (N)
                       |
                       +----< order_items (N)
                       |
                       +----< payments (N)
~~~

One customer has many orders. One order has many order lines and may have many payments. Two one-to-many relationships branching out from the same order produce a Cartesian product of rows when JOINed directly.

## 4. Defining the Expected Result Before Querying

We want a report with **one row per order**, containing `order_id`, `customer_code`, `order_status`, `item_count`, and `item_total`.

Rules:

- `item_count` is the number of order lines, not the total product quantity.
- `item_total` is the sum of `quantity` times `unit_price`.
- Orders without order lines still appear with a count and total of 0.
- Each `order_id` appears only once.

### 4.1. Calculate the Expected Result by Hand

| order_id | customer_code | order_status | item_count | item_total |
| ---: | --- | --- | ---: | ---: |
| 101 | C001 | PAID | 2 | 250.00 |
| 102 | C001 | NEW | 1 | 100.00 |
| 103 | C002 | PAID | 1 | 120.00 |
| 104 | C003 | CANCELLED | 1 | 60.00 |

The expected set has **4 rows**. The grand total item amount across all orders is 530.00. This serves as a cross-check, but is not sufficient to prove each individual row is correct.

### 4.2. Write the Query at the Correct Grain

~~~sql
WITH item_totals AS (
    SELECT
        order_id,
        COUNT(*) AS item_count,
        SUM(quantity * unit_price) AS item_total
    FROM lab_r414_order_items
    GROUP BY order_id
)
SELECT
    o.order_id,
    c.customer_code,
    o.order_status,
    COALESCE(i.item_count, 0) AS item_count,
    COALESCE(i.item_total, 0.00::NUMERIC) AS item_total
FROM lab_r414_orders AS o
JOIN lab_r414_customers AS c
    ON c.customer_id = o.customer_id
LEFT JOIN item_totals AS i
    ON i.order_id = o.order_id
ORDER BY o.order_id;
~~~

We aggregate `order_items` to **one row per `order_id` before JOINing** with `orders`. The final JOIN therefore does not multiply orders by the number of order lines.

### 4.3. Why Is LEFT JOIN Needed?

If there is an order without order lines yet, the "one row per order" requirement means that order must still appear. `LEFT JOIN` preserves the row from `orders`; columns from `item_totals` are NULL if there is no aggregated row. `COALESCE` converts NULL to 0 per the business rule.

## 5. How Can JOINs Change the Row Count?

### 5.1. JOIN Orders with Order Lines

~~~sql
SELECT
    o.order_id,
    i.line_id,
    i.product_code,
    i.quantity,
    i.unit_price
FROM lab_r414_orders AS o
JOIN lab_r414_order_items AS i
    ON i.order_id = o.order_id
ORDER BY o.order_id, i.line_id;
~~~

The result has **5 rows**, not 4. This is the right result if the grain is **one row per order line**.

### 5.2. JOINing Both order_items and payments Simultaneously

~~~sql
SELECT
    o.order_id,
    i.line_id,
    p.payment_id,
    i.quantity * i.unit_price AS line_total,
    p.paid_amount
FROM lab_r414_orders AS o
LEFT JOIN lab_r414_order_items AS i
    ON i.order_id = o.order_id
LEFT JOIN lab_r414_payments AS p
    ON p.order_id = o.order_id
WHERE o.order_id = 101
ORDER BY i.line_id, p.payment_id;
~~~

For order 101 with 2 order lines and 2 payments, the JOIN produces **2 × 2 = 4 rows**:

| order_id | line_id | payment_id | line_total | paid_amount |
| ---: | ---: | ---: | ---: | ---: |
| 101 | 1 | 1 | 200.00 | 100.00 |
| 101 | 1 | 2 | 200.00 | 150.00 |
| 101 | 2 | 1 | 50.00 | 100.00 |
| 101 | 2 | 2 | 50.00 | 150.00 |

If you sum `line_total` after the JOIN, the total becomes 500.00 instead of 250.00. If you sum `paid_amount`, the total also becomes 500.00 instead of 250.00.

### 5.3. Aggregate Each Branch Before JOINing

~~~sql
WITH item_totals AS (
    SELECT
        order_id,
        SUM(quantity * unit_price) AS item_total
    FROM lab_r414_order_items
    GROUP BY order_id
),
payment_totals AS (
    SELECT
        order_id,
        SUM(paid_amount) AS paid_total
    FROM lab_r414_payments
    GROUP BY order_id
)
SELECT
    o.order_id,
    COALESCE(i.item_total, 0.00::NUMERIC) AS item_total,
    COALESCE(p.paid_total, 0.00::NUMERIC) AS paid_total
FROM lab_r414_orders AS o
LEFT JOIN item_totals AS i
    ON i.order_id = o.order_id
LEFT JOIN payment_totals AS p
    ON p.order_id = o.order_id
ORDER BY o.order_id;
~~~

Expected:

| order_id | item_total | paid_total |
| ---: | ---: | ---: |
| 101 | 250.00 | 250.00 |
| 102 | 100.00 | 0.00 |
| 103 | 120.00 | 120.00 |
| 104 | 60.00 | 0.00 |

Each CTE produces at most one row per `order_id`. Then each `LEFT JOIN` preserves the grain of `orders`.

### 5.4. Do Not Use DISTINCT to Mask JOIN Bugs

`DISTINCT` only eliminates duplicate rows across **the selected columns**. It does not fix row multiplication inside aggregations, nor does it restore orders without order lines. If you already JOINed at the wrong grain and ran `SUM` before `DISTINCT`, the amounts remain wrong.

Fix the cardinality of the query; do not use `DISTINCT` as a band-aid for duplicate bugs.

## 6. INNER JOIN, LEFT JOIN, and Filter Placement

A common bug is writing a `LEFT JOIN` but placing a filter on the right-hand table in `WHERE`, causing the result to behave like an `INNER JOIN`.

### 6.1. Condition in WHERE

~~~sql
SELECT
    o.order_id,
    p.payment_id
FROM lab_r414_orders AS o
LEFT JOIN lab_r414_payments AS p
    ON p.order_id = o.order_id
WHERE p.paid_amount > 0
ORDER BY o.order_id;
~~~

Rows with no payment have `p.paid_amount = NULL`. The `WHERE` condition does not evaluate to TRUE for those rows, so unpaid orders are dropped.

### 6.2. Condition in ON

~~~sql
SELECT
    o.order_id,
    p.payment_id
FROM lab_r414_orders AS o
LEFT JOIN lab_r414_payments AS p
    ON p.order_id = o.order_id
   AND p.paid_amount > 0
ORDER BY o.order_id, p.payment_id;
~~~

Here the orders are kept, and only payments matching the condition are joined. If there is no matching payment, the payment columns are NULL.

### 6.3. Choosing the Join Type by Requirement

| Requirement | Typically Appropriate JOIN/Condition |
| --- | --- |
| Only orders with at least one payment | INNER JOIN or EXISTS |
| All orders, possibly unpaid | LEFT JOIN |
| All orders, joining only valid payments | LEFT JOIN with condition in ON |
| Orders with no payment yet | LEFT JOIN checking payment key IS NULL, or NOT EXISTS |

If you only want to check existence, `EXISTS` usually avoids row duplication:

~~~sql
SELECT
    o.order_id,
    o.order_status
FROM lab_r414_orders AS o
WHERE EXISTS (
    SELECT 1
    FROM lab_r414_payments AS p
    WHERE p.order_id = o.order_id
);
~~~

An order with 2 or 20 payments still appears exactly once because `EXISTS` only checks whether at least one matching row exists.

## 7. NULL and Counting Rules

NULL is not synonymous with 0, an empty string, or false. It represents an unknown/missing value in SQL semantics.

### 7.1. COUNT(*) and COUNT(column)

~~~sql
SELECT
    COUNT(*) AS joined_rows,
    COUNT(p.payment_id) AS payment_rows,
    SUM(p.paid_amount) AS payment_sum
FROM lab_r414_orders AS o
LEFT JOIN lab_r414_payments AS p
    ON p.order_id = o.order_id
WHERE o.order_id = 102;
~~~

Order 102 has no payments yet:

| joined_rows | payment_rows | payment_sum |
| ---: | ---: | --- |
| 1 | 0 | NULL |

`LEFT JOIN` produces one row with NULLs on the payment side. Therefore `COUNT(*)` is 1, while `COUNT(payment_id)` is 0. `SUM` over a set with no non-NULL values returns NULL.

### 7.2. COALESCE Must Follow Business Semantics

~~~sql
SELECT
    o.order_id,
    COALESCE(SUM(p.paid_amount), 0.00::NUMERIC) AS paid_total
FROM lab_r414_orders AS o
LEFT JOIN lab_r414_payments AS p
    ON p.order_id = o.order_id
GROUP BY o.order_id
ORDER BY o.order_id;
~~~

Here converting NULL to 0 makes sense if the report defines "no payments yet" as having a paid total of 0. However, not every NULL column should be converted to 0. An unknown inventory quantity is different from an inventory quantity of 0.

### 7.3. Null-Safe Comparisons

In SQL, the expression `NULL = NULL` does not return TRUE; it returns UNKNOWN. PostgreSQL supports:

~~~sql
actual_value IS DISTINCT FROM expected_value
~~~

This expression treats two NULLs as equal, and NULL vs. non-NULL as different. It is very useful when testing actual results against expected results.

## 8. GROUP BY and Post-Aggregation Granularity

`GROUP BY` defines a new grain via the grouping columns.

### 8.1. One Row per Status

~~~sql
SELECT
    order_status,
    COUNT(*) AS order_count
FROM lab_r414_orders
GROUP BY order_status
ORDER BY order_status;
~~~

Expected:

| order_status | order_count |
| --- | ---: |
| CANCELLED | 1 |
| NEW | 1 |
| PAID | 2 |

The result grain is **one row per `order_status`**, no longer one row per order.

### 8.2. One Row per Customer and Status

~~~sql
SELECT
    customer_id,
    order_status,
    COUNT(*) AS order_count
FROM lab_r414_orders
GROUP BY customer_id, order_status
ORDER BY customer_id, order_status;
~~~

The grain is **`customer_id + order_status`**. Customer C001 has two result rows because they have both PAID and NEW orders. This must not be called a duplicate simply because `customer_id` appears twice.

### 8.3. COUNT(*) After LEFT JOIN Can Miscount

~~~sql
SELECT
    o.order_id,
    COUNT(*) AS count_rows,
    COUNT(i.line_id) AS line_count
FROM lab_r414_orders AS o
LEFT JOIN lab_r414_order_items AS i
    ON i.order_id = o.order_id
GROUP BY o.order_id
ORDER BY o.order_id;
~~~

For an order with no order lines, `COUNT(*)` can be 1 because the NULL-extended row from `LEFT JOIN` still exists, whereas `COUNT(line_id)` is 0. When counting entities from the right-hand table, count a non-NULL key column of that table.

### 8.4. HAVING Filters Groups, WHERE Filters Rows Before Grouping

~~~sql
SELECT
    customer_id,
    COUNT(*) AS order_count
FROM lab_r414_orders
WHERE order_status <> 'CANCELLED'
GROUP BY customer_id
HAVING COUNT(*) >= 2
ORDER BY customer_id;
~~~

`WHERE` excludes CANCELLED orders before grouping. `HAVING` keeps only groups with at least two orders after filtering. Swapping the two conditions changes the result set or makes the SQL invalid.

## 9. Window Functions Preserve Source Grain

Window functions compute over a window of rows while typically **preserving the input row count**. This is how they differ from `GROUP BY`.

### 9.1. Ranking Orders per Customer

~~~sql
SELECT
    order_id,
    customer_id,
    created_at,
    ROW_NUMBER() OVER (
        PARTITION BY customer_id
        ORDER BY created_at, order_id
    ) AS order_number_for_customer
FROM lab_r414_orders
ORDER BY customer_id, created_at, order_id;
~~~

The result still has 4 rows, one row per order. `order_id` is a tie-breaker making the order deterministic when `created_at` values match.

### 9.2. Getting the Latest Order per Customer

~~~sql
WITH ranked AS (
    SELECT
        o.*,
        ROW_NUMBER() OVER (
            PARTITION BY customer_id
            ORDER BY created_at DESC, order_id DESC
        ) AS rn
    FROM lab_r414_orders AS o
)
SELECT
    order_id,
    customer_id,
    order_status,
    created_at
FROM ranked
WHERE rn = 1
ORDER BY customer_id;
~~~

The grain shifts to **one row per customer who has at least one order**. Customers with no orders will not appear; if all customers including those without orders are required, start from `customers` and `LEFT JOIN` the `ranked` result.

### 9.3. Ties Must Be Handled According to Requirements

If two orders share the same `created_at`, `ROW_NUMBER` still requires a tie-breaking rule. If the business requires keeping **all tied latest orders**, use `RANK` or `DENSE_RANK` and filter for rank 1. Do not use `ROW_NUMBER` when all tied cases must be preserved.

## 10. Row Ordering: No ORDER BY Means No Guarantee

SQL returns a set of rows. Without an `ORDER BY` on the outermost `SELECT`, the application must not rely on whatever order happens to be observed.

~~~sql
SELECT order_id, order_status
FROM lab_r414_orders;
~~~

The database may return rows in a different order after index changes, execution plan changes, version upgrades, or data updates.

### 10.1. ORDER BY Must Have Enough Criteria

~~~sql
SELECT order_id, order_status, created_at
FROM lab_r414_orders
ORDER BY created_at, order_id;
~~~

If you only `ORDER BY created_at` and two rows share the same timestamp, the relative order between them remains undefined. Add a unique key as a tie-breaker.

### 10.2. ORDER BY Inside a CTE/Subquery Does Not Guarantee Outer Output Order

An `ORDER BY` inside a subquery may serve `LIMIT`, a window function, or specific processing, but the outermost `SELECT` still needs an `ORDER BY` if the caller requires ordering. Never treat the internal ordering of an intermediate step as a presentation contract.

### 10.3. NULLS FIRST and NULLS LAST

PostgreSQL supports specifying the position of NULLs explicitly:

~~~sql
ORDER BY created_at DESC NULLS LAST, order_id DESC;
~~~

Default NULL ordering can vary across DBMSs or sort directions. If a column is nullable, state the expected placement explicitly so results stay consistent across dialects.

## 11. LIMIT, OFFSET, and Stable Pagination

### 11.1. LIMIT Without ORDER BY

~~~sql
SELECT order_id, order_status
FROM lab_r414_orders
LIMIT 2;
~~~

Which two rows the statement returns is not guaranteed. It is unsuitable as a fixed expected result.

### 11.2. OFFSET Can Skip or Duplicate Rows When Data Changes

~~~sql
SELECT order_id, created_at
FROM lab_r414_orders
ORDER BY created_at, order_id
LIMIT 2 OFFSET 2;
~~~

If a new order is inserted before the offset position between two page fetches, the next page can duplicate or skip a row compared to the set the user expects.

### 11.3. Keyset Pagination

~~~sql
SELECT order_id, created_at, order_status
FROM lab_r414_orders
WHERE (created_at, order_id) >
      (TIMESTAMPTZ '2026-01-11 10:00:00+07', 102)
ORDER BY created_at, order_id
LIMIT 2;
~~~

This fetches the next page after the last key pair read. Tuple comparison works well when the sort columns have consistent comparison direction and are non-NULL by design. For `DESC` ordering or nullable columns, adjust the predicate accordingly.

### 11.4. Expected Result for Pagination

Specify the full sort order, cursor key, whether the cursor boundary is `>` or `>=`, how newly inserted/modified rows are handled during pagination, and whether a consistent snapshot across pages is required. When testing multiple pages, verify that the union of pages has no duplicate keys and no missing rows within the same snapshot.

## 12. Data Types and Precision

A value can look identical in an SQL client while having a different type or precision.

### 12.1. NUMERIC and FLOAT

For monetary amounts, prefer fixed-precision decimal types such as `NUMERIC(12,2)` rather than relying on binary floating-point numbers.

~~~sql
SELECT
    SUM(quantity * unit_price) AS item_total
FROM lab_r414_order_items
WHERE order_id = 101;
~~~

The result is `NUMERIC` `250.00` for the sample data. If a client displays `250`, that is not necessarily a wrong value; clarify whether the contract requires scale 2 or merely an equivalent numeric amount.

### 12.2. Round at Line Level or After Summing?

~~~sql
SELECT SUM(ROUND(quantity * unit_price, 2))
FROM some_order_items;
~~~

and:

~~~sql
SELECT ROUND(SUM(quantity * unit_price), 2)
FROM some_order_items;
~~~

can differ if the input expressions have long fractional parts. The contract must state the rounding rule: per line, per total, by currency, or by business rule.

### 12.3. Aggregate Return Types

The data type of `COUNT`, `SUM`, `AVG`, and expressions may differ from the input column type. For example, PostgreSQL returns `COUNT` as `BIGINT`. When comparing against expected fixtures, specify the type/scale and do not cast in a lossy way just to make tests pass.

## 13. Dates, Times, and Time-Range Boundaries

Daily reports frequently fail because timezone and boundary handling are left unspecified.

### 13.1. Use Half-Open Intervals

With `TIMESTAMPTZ`, querying orders on 2026-01-10 in Vietnam time:

~~~sql
SELECT order_id, created_at
FROM lab_r414_orders
WHERE created_at >= TIMESTAMPTZ '2026-01-10 00:00:00+07'
  AND created_at <  TIMESTAMPTZ '2026-01-11 00:00:00+07'
ORDER BY created_at, order_id;
~~~

The interval **[start of day, start of next day)** avoids guessing the end-of-day instant such as `23:59:59.999999`. This approach works cleanly even when timestamps have varying sub-second precision.

### 13.2. Do Not Use BETWEEN If the Upper Bound Should Be Exclusive

`BETWEEN` is generally inclusive on both ends. If two adjacent date ranges use `BETWEEN` with a shared boundary timestamp, records right on the boundary can be counted twice. Half-open intervals create non-overlapping partitions.

### 13.3. TIMESTAMP and TIMESTAMPTZ Are Different

PostgreSQL:

- `TIMESTAMP WITHOUT TIME ZONE` stores date and time without an attached timezone.
- `TIMESTAMPTZ` represents an absolute instant in time and renders according to the session timezone.

If tests compare formatted display strings, two sessions with different timezones may show different text for the exact same instant. Compare point-in-time values with explicit rules or normalize the session timezone when producing output.

### 13.4. Current Time Makes Tests Hard to Reproduce

Queries using `CURRENT_TIMESTAMP` or `NOW()` can return different results on every run. To test time boundaries, pass the reference timestamp as a parameter, use fixed timestamp fixtures, specify the timezone, and test instants before, at, and after the boundary.

## 14. NULLs, Duplicates, and Empty Sets

A good fixture set does not contain only "clean" rows. You must create scenarios capable of exposing logic bugs.

### 14.1. Rows Without Related Records

Add an order with no order lines:

~~~sql
INSERT INTO lab_r414_orders (
    order_id, customer_id, order_status, created_at
)
VALUES (
    105, 3, 'NEW',
    TIMESTAMPTZ '2026-01-14 09:00:00+07'
);
~~~

The expected one-row-per-order report must include:

| order_id | customer_code | order_status | item_count | item_total |
| ---: | --- | --- | ---: | ---: |
| 105 | C003 | NEW | 0 | 0.00 |

If row 105 disappears, review `INNER JOIN`. If `item_count` becomes 1, check for `COUNT(*)` over a `LEFT JOIN` instead of `COUNT(line_id)`.

### 14.2. An Empty Result Set Can Still Be Valid

~~~sql
SELECT order_id
FROM lab_r414_orders
WHERE order_status = 'UNKNOWN';
~~~

An empty result can be the expected result. Do not assume a query returning 0 rows is a bug when the requirement allows no matching records.

### 14.3. NULL and Empty Strings

NULL and empty strings may carry different meanings. If the business treats both as "not entered":

~~~sql
WHERE phone IS NULL OR BTRIM(phone) = ''
~~~

If you only check `IS NULL`, an empty string is still treated as a provided value.

### 14.4. Valid Duplicates vs. Erroneous Duplicates

Two rows with the same `customer_id` in an order report are valid if the grain is per order; they are a bug if the grain is per customer. Always check the **grain key**, not merely columns that look repeated.

### 14.5. Edge Cases to Include in Fixtures

| Case | Reason to Test |
| --- | --- |
| No rows | Verifies empty result behavior |
| One row | Catches assumptions that multiple rows exist |
| Multiple child rows per parent | Catches fan-out bugs |
| No child rows | Catches INNER JOIN / COUNT bugs |
| NULL | Tests three-valued logic and aggregates |
| Zero value | Distinguishes 0 from NULL |
| Negative values if allowed | Checks sign handling and conditions |
| Two identical timestamps | Tests tie-breaker |
| Exactly on time boundary | Checks inclusive/exclusive behavior |
| Amounts with fractional parts | Checks scale and rounding |
| Large values near limits | Checks overflow/precision |

## 15. Comparing Actual Result and Expected Result

Do not rely solely on visual inspection. You can represent the expected result as a CTE or fixture table and perform a two-way comparison.

### 15.1. Expected Result with VALUES

~~~sql
WITH expected (
    order_id,
    customer_code,
    order_status,
    item_count,
    item_total
) AS (
    VALUES
        (101, 'C001'::TEXT, 'PAID'::TEXT, 2, 250.00::NUMERIC),
        (102, 'C001'::TEXT, 'NEW'::TEXT, 1, 100.00::NUMERIC),
        (103, 'C002'::TEXT, 'PAID'::TEXT, 1, 120.00::NUMERIC),
        (104, 'C003'::TEXT, 'CANCELLED'::TEXT, 1, 60.00::NUMERIC),
        (105, 'C003'::TEXT, 'NEW'::TEXT, 0, 0.00::NUMERIC)
)
SELECT *
FROM expected
ORDER BY order_id;
~~~

The `expected` CTE is a small, readable fixture that is independent of how the actual query is written.

### 15.2. Two-Way Comparison with EXCEPT

Put `expected` and the query under test into two CTEs:

~~~sql
WITH expected AS (
    SELECT *
    FROM (
        VALUES
            (101, 'C001'::TEXT, 'PAID'::TEXT, 2, 250.00::NUMERIC),
            (102, 'C001'::TEXT, 'NEW'::TEXT, 1, 100.00::NUMERIC),
            (103, 'C002'::TEXT, 'PAID'::TEXT, 1, 120.00::NUMERIC),
            (104, 'C003'::TEXT, 'CANCELLED'::TEXT, 1, 60.00::NUMERIC),
            (105, 'C003'::TEXT, 'NEW'::TEXT, 0, 0.00::NUMERIC)
    ) AS e(order_id, customer_code, order_status, item_count, item_total)
),
actual AS (
    WITH item_totals AS (
        SELECT
            order_id,
            COUNT(*) AS item_count,
            SUM(quantity * unit_price) AS item_total
        FROM lab_r414_order_items
        GROUP BY order_id
    )
    SELECT
        o.order_id,
        c.customer_code,
        o.order_status,
        COALESCE(i.item_count, 0)::BIGINT AS item_count,
        COALESCE(i.item_total, 0.00::NUMERIC) AS item_total
    FROM lab_r414_orders AS o
    JOIN lab_r414_customers AS c
        ON c.customer_id = o.customer_id
    LEFT JOIN item_totals AS i
        ON i.order_id = o.order_id
)
SELECT 'missing_from_actual' AS difference, d.*
FROM (
    SELECT * FROM expected
    EXCEPT
    SELECT * FROM actual
) AS d
UNION ALL
SELECT 'unexpected_in_actual' AS difference, d.*
FROM (
    SELECT * FROM actual
    EXCEPT
    SELECT * FROM expected
) AS d
ORDER BY difference, order_id;
~~~

If there are no differences, the query returns **0 rows**. `missing_from_actual` shows rows in `expected` missing from `actual`; `unexpected_in_actual` shows rows in `actual` not in `expected`.

### 15.3. EXCEPT and EXCEPT ALL

`EXCEPT` deduplicates using set semantics. If `actual` contains the exact same row twice while `expected` has it once, plain `EXCEPT` may not reveal the multiplicity discrepancy.

PostgreSQL supports `EXCEPT ALL`, which preserves row multiplicity during comparison:

~~~sql
SELECT * FROM expected
EXCEPT ALL
SELECT * FROM actual;
~~~

And the reverse direction:

~~~sql
SELECT * FROM actual
EXCEPT ALL
SELECT * FROM expected;
~~~

Combining two-way `EXCEPT ALL` catches missing rows, extra rows, and incorrect occurrence counts.

### 15.4. Different Column Types Must Be Normalized Intentionally

Both sides of `UNION`/`EXCEPT` must have compatible column counts and data types. If `expected` uses `INTEGER` while `actual` uses `BIGINT`, the database may resolve a common type. Do not cast down to a smaller type just to make a test run; define the type contract and cast safely where needed.

## 16. Null-Safe Comparison Using FULL OUTER JOIN

Another approach is joining `expected` and `actual` on the grain key and comparing column by column.

~~~sql
WITH expected AS (
    SELECT *
    FROM (
        VALUES
            (101, 'C001'::TEXT, 'PAID'::TEXT, 250.00::NUMERIC),
            (102, 'C001'::TEXT, 'NEW'::TEXT, 100.00::NUMERIC)
    ) AS e(order_id, customer_code, order_status, item_total)
),
actual AS (
    SELECT
        o.order_id,
        c.customer_code,
        o.order_status,
        COALESCE(SUM(i.quantity * i.unit_price), 0.00::NUMERIC)
            AS item_total
    FROM lab_r414_orders AS o
    JOIN lab_r414_customers AS c
        ON c.customer_id = o.customer_id
    LEFT JOIN lab_r414_order_items AS i
        ON i.order_id = o.order_id
    GROUP BY o.order_id, c.customer_code, o.order_status
)
SELECT
    COALESCE(e.order_id, a.order_id) AS order_id,
    e.customer_code AS expected_customer,
    a.customer_code AS actual_customer,
    e.order_status AS expected_status,
    a.order_status AS actual_status,
    e.item_total AS expected_total,
    a.item_total AS actual_total
FROM expected AS e
FULL OUTER JOIN actual AS a
    ON a.order_id = e.order_id
WHERE
       e.order_id IS NULL
    OR a.order_id IS NULL
    OR e.customer_code IS DISTINCT FROM a.customer_code
    OR e.order_status IS DISTINCT FROM a.order_status
    OR e.item_total IS DISTINCT FROM a.item_total
ORDER BY order_id;
~~~

The query returns missing/extra keys or differing columns. The example uses an `expected` subset for illustration; when testing the full result, `expected` must contain all rows required by the contract.

**IS DISTINCT FROM** provides deterministic NULL comparison. In dialects without this syntax, write the corresponding NULL-aware condition.

## 17. Checking Individual Invariants Instead of Only Comparing Whole Tables

A test suite is easier to debug when it verifies individual properties separately.

### 17.1. Row Count

~~~sql
SELECT COUNT(*) AS actual_rows
FROM (
    SELECT
        o.order_id,
        COALESCE(SUM(i.quantity * i.unit_price), 0.00::NUMERIC)
            AS item_total
    FROM lab_r414_orders AS o
    LEFT JOIN lab_r414_order_items AS i
        ON i.order_id = o.order_id
    GROUP BY o.order_id
) AS result;
~~~

After adding order 105, expected is 5 rows.

### 17.2. Uniqueness by Grain

~~~sql
WITH result AS (
    SELECT
        o.order_id,
        COALESCE(SUM(i.quantity * i.unit_price), 0.00::NUMERIC)
            AS item_total
    FROM lab_r414_orders AS o
    LEFT JOIN lab_r414_order_items AS i
        ON i.order_id = o.order_id
    GROUP BY o.order_id
)
SELECT order_id, COUNT(*)
FROM result
GROUP BY order_id
HAVING COUNT(*) <> 1;
~~~

Expected is 0 rows. This validates the one-row-per-order grain.

### 17.3. Global Total as a Cross-Check

~~~sql
SELECT SUM(quantity * unit_price) AS all_item_total
FROM lab_r414_order_items;
~~~

Expected is 530.00 for orders 101–104; order 105 has no lines so it does not change the sum. This total helps catch certain bugs, but does not replace per-order comparison.

### 17.4. Referential Integrity Check

~~~sql
SELECT
    i.order_id,
    COUNT(*) AS line_count
FROM lab_r414_order_items AS i
LEFT JOIN lab_r414_orders AS o
    ON o.order_id = i.order_id
WHERE o.order_id IS NULL
GROUP BY i.order_id;
~~~

With active FKs, expected is 0 rows. This check is useful when data is imported or constraints are disabled during special processes.

### 17.5. Allowed Status Check

~~~sql
SELECT order_id, order_status
FROM lab_r414_orders
WHERE order_status NOT IN ('PAID', 'NEW', 'CANCELLED');
~~~

Expected is 0 rows if the status domain consists solely of those three values. If the column is nullable, check NULL separately because `NOT IN` with NULL evaluates to UNKNOWN.

## 18. Multi-Level Reconciliation

You should not rely on just one big test. Verify from the overall set down to individual entities:

1. **Total cardinality:** result row count.
2. **Uniqueness:** row count per grain key.
3. **Coverage:** whether all required keys appear.
4. **No extras:** whether any out-of-scope keys appear.
5. **Column values:** whether each attribute is accurate.
6. **Aggregate reconciliation:** whether detail sums match report totals.
7. **Nullability:** whether NULLs appear only where expected.
8. **Ordering:** whether ordering is deterministic when required.
9. **Type/precision:** whether types, scale, and formatting match expectations.

### 18.1. Avoid Tautological Tests

If `expected` is generated by calling the same function or using the same logical expression as `actual`, both can be wrong together while the test still passes. Expected results should be constructed independently using small fixtures, hand calculation, or an alternative expression.

## 19. Testing Data Changes and Transaction Snapshots

Running a query twice can return different results if data changes in between.

### 19.1. Testing Inside a Transaction

~~~sql
BEGIN;

INSERT INTO lab_r414_orders (
    order_id, customer_id, order_status, created_at
)
VALUES (
    106, 1, 'NEW',
    TIMESTAMPTZ '2026-01-15 09:00:00+07'
);

SELECT COUNT(*)
FROM lab_r414_orders;

ROLLBACK;
~~~

Transactions ensure temporary fixtures disappear after rollback. However, sequences/identities in PostgreSQL may not revert issued numbers; explicit IDs are used here so results remain reproducible.

### 19.2. Snapshots and Isolation

In PostgreSQL `READ COMMITTED`, each statement typically sees a new snapshot. Two `SELECT`s within the same transaction can observe newly committed data between statements. With `REPEATABLE READ`, the transaction holds a consistent snapshot according to isolation rules.

If a test counts rows and then queries details, another transaction may insert/delete rows between the two steps, causing the count and details to mismatch even though each query was accurate at its own snapshot.

When consistent comparison is needed, choose an appropriate transaction isolation level or run a single query producing the results under one snapshot. Do not assume all DBMSs share the same default isolation level.

### 19.3. Parallel Tests

Concurrent tests can collide on shared data: two tests inserting the same fixed ID, one test deleting fixtures while another reads them, or one test mutating state before another asserts.

Solutions: per-test isolated fixtures, transaction rollbacks, separate schemas/databases, or unique keys/identifiers per test run. Do not rely on test runner execution order unless explicitly guaranteed.

## 20. Debugging When Actual Differs from Expected

When you spot a discrepancy, isolate it in order:

### Step 1 — Verify the Fixture

~~~sql
SELECT * FROM lab_r414_orders ORDER BY order_id;
SELECT * FROM lab_r414_order_items ORDER BY line_id;
SELECT * FROM lab_r414_payments ORDER BY payment_id;
~~~

Confirm the right database, schema, test data, and transaction. A mismatch can come from unloaded fixtures or leftover stale data.

### Step 2 — Check Grain Before JOINs

~~~sql
SELECT order_id, COUNT(*) AS lines
FROM lab_r414_order_items
GROUP BY order_id
ORDER BY order_id;

SELECT order_id, COUNT(*) AS payments
FROM lab_r414_payments
GROUP BY order_id
ORDER BY order_id;
~~~

Seeing one-to-many relationships before JOINing helps predict the row count.

### Step 3 — Add JOINs Incrementally

Start from `orders`, add `customers`, then add one child branch. After each JOIN, inspect the total row count, distinct `order_id` count, dropped keys, and duplicated keys.

### Step 4 — Inspect WHERE and ON

Check whether a `WHERE` condition is filtering out NULL-extended rows from a `LEFT JOIN`. Verify conditions aren't mistakenly excluding valid statuses or date ranges.

### Step 5 — Inspect Aggregates

Ensure aggregates run at the proper grain. Count child keys instead of `COUNT(*)` where needed. Aggregate each one-to-many branch before joining multiple branches.

### Step 6 — Compare Keys First, Values Second

First identify missing or extra keys. Only then compare attribute columns on matched keys. This separates coverage bugs from calculation bugs.

### Step 7 — Check Types and Timestamps

Verify `NUMERIC`/`FLOAT`, rounding, timezone, inclusive/exclusive boundaries, NULLs, and client formatting.

### Step 8 — Inspect Execution Plans Once Logic Is Correct

`EXPLAIN` helps understand plans and costs. `EXPLAIN ANALYZE` actually executes the statement; use it carefully in a sandbox and within a rolled-back transaction when appropriate. Execution plans aid performance investigation, but do not replace defining the expected result.

## 21. A Structured SQL Test Suite

~~~text
Arrange
  Create fixture and expected result
       |
       v
Act
  Run the query under test
       |
       v
Assert
  Check schema / grain / keys / values / count / order
       |
       v
Cleanup
  Rollback or delete test fixture
~~~

### 21.1. Arrange

The fixture should include at least one order with multiple order lines, one order with multiple payments, one order with no payments, one order with no order lines, two orders for the same customer, and statuses that should and should not be filtered.

Small fixtures make hand-calculating expected results and observing fan-out easy.

### 21.2. Act

Place the query inside an `actual` CTE or test view so it can be reused across assertions.

### 21.3. Assert

~~~sql
SELECT NOT EXISTS (
    SELECT order_id
    FROM lab_r414_order_report
    GROUP BY order_id
    HAVING COUNT(*) > 1
) AS grain_ok;
~~~

Expected is TRUE if the report has one row per order. The `expected`/`actual` CTEs must be defined within the same statement if referenced directly.

### 21.4. Cleanup

If fixtures were created in a transaction, use `ROLLBACK`. If the test framework manages fixtures in dedicated schemas, clean up within the test scope. Never run `DELETE`/`TRUNCATE` on shared data just to clean up a lab exercise.

## 22. Automating Assertions with DO Blocks in PostgreSQL

For simple tests, PL/pgSQL can raise an exception if an invariant fails.

~~~sql
DO $do$
DECLARE
    v_order_count BIGINT;
BEGIN
    SELECT COUNT(*)
    INTO v_order_count
    FROM lab_r414_orders;

    IF v_order_count <> 5 THEN
        RAISE EXCEPTION
            'Expected 5 orders, got %',
            v_order_count;
    END IF;
END;
$do$;
~~~

This is an assertion for the fixture after order 105 has been added. In tests with sensitive data, do not include raw values in exception messages. With synthetic fixtures, printing a count is generally fine; in real environments, messages should still contain only necessary details.

For larger PostgreSQL projects, you can use a database testing framework like `pgTAP` or integrate SQL tests into a pipeline. Frameworks help organize assertions, pass/fail reporting, and fixtures. Regardless of the tool, you still need an independently defined grain and expected result.

## 23. Differences Across SQL Dialects

The principles of grain, cardinality, expected results, NULLs, and ordering apply broadly, though comparison syntax and data types differ.

### 23.1. PostgreSQL

PostgreSQL supports CTEs, `VALUES` for declaring expected fixtures, `EXCEPT` and `EXCEPT ALL` for set comparison, `IS DISTINCT FROM` for null-safe comparison, window functions, and standard JOIN operations.

### 23.2. SQL Server

SQL Server supports CTEs, `VALUES`, window functions, and `EXCEPT`, but lacks PostgreSQL's `EXCEPT ALL` syntax. To compare multiplicity, group by all columns and count occurrences, then `FULL OUTER JOIN` the two counted sets.

SQL Server uses `datetime`, `datetime2`, and `datetimeoffset` with different precision and timezone semantics than PostgreSQL. When comparing expected timestamps, specify the type and offset.

### 23.3. MySQL

MySQL supports CTEs and window functions in modern versions; `EXCEPT` is supported in newer versions, so check your version before using it. On versions lacking suitable set-difference operators, use two-way `LEFT JOIN`/`NOT EXISTS` with null-aware comparisons.

MySQL has its own NULL rules, collations, session timezones, and `DECIMAL` behavior to account for. String comparisons can depend on collation.

### 23.4. Oracle Database

Oracle supports CTEs, analytic/window functions, `MINUS` instead of `EXCEPT` for traditional set difference, and explicit handling for NULL comparisons. Null-safe comparison syntax depends on version; verify before use.

`NUMBER` and `TIMESTAMP` types have their own precision rules. Do not assume date/time display formatting matches PostgreSQL.

### 23.5. SQLite

SQLite supports CTEs, window functions in appropriate versions, and `EXCEPT` with set semantics. `EXCEPT` removes duplicates; to compare multiplicity, group and count rows. SQLite has flexible typing (type affinity) and does not share PostgreSQL's strict `NUMERIC`/`TIMESTAMPTZ` type system.

### 23.6. Comparison Table

| Feature | PostgreSQL | SQL Server | MySQL | Oracle | SQLite |
| --- | --- | --- | --- | --- | --- |
| CTE | Yes | Yes | Yes in modern versions | Yes | Yes |
| Window functions | Yes | Yes | Yes in modern versions | Yes | Yes in appropriate versions |
| EXCEPT | Yes | Yes | Depends on newer version | Typically uses MINUS | Yes |
| EXCEPT ALL | Yes | Not same syntax | Version-dependent/inconsistent | Not same syntax | No |
| NULL-safe equality | IS DISTINCT FROM | Version-dependent syntax/expression | <=> | Equivalent type-based expression | IS / IS NOT per SQLite semantics |
| Timezone-aware timestamp | TIMESTAMPTZ | datetimeoffset | Depends on TIMESTAMP/DATETIME | TIMESTAMP WITH TIME ZONE | No equivalent dedicated type |
| Exact decimal | NUMERIC/DECIMAL | DECIMAL/NUMERIC | DECIMAL | NUMBER | Flexible typing, requires control |

**Always check the DBMS and driver versions** when tests rely on specific syntax or result formatting.

## 24. Common Pitfalls

| Pitfall | Why It Happens | How to Fix |
| --- | --- | --- |
| Not stating what one row represents | Grain is implicit | Write down the grain and identifying key first |
| Counting source rows and expecting JOIN count to match | One-to-many JOIN expands rows | Calculate cardinality for each relationship |
| JOINing two child branches then SUMming | Fan-out multiplies rows | Aggregate each branch before JOINing |
| Using DISTINCT to fix duplicates | Only deduplicates selected columns | Fix the JOIN/grain |
| INNER JOIN dropping parentless/childless rows | Keeps only matching rows | Use LEFT JOIN when required to preserve parent |
| LEFT JOIN with right-table filter in WHERE | NULL-extended rows are dropped | Put appropriate filter in ON |
| COUNT(*) after LEFT JOIN | Counts NULL-extended rows too | COUNT the child table's key |
| SUM with no rows returning NULL | Aggregates ignore NULL | COALESCE if business defines 0 |
| Using NOT IN with a set containing NULL | UNKNOWN makes predicate unpredictable | Use NOT EXISTS or handle NULL explicitly |
| Comparing NULL with equals sign | NULL = NULL is not TRUE | Use IS NULL or IS DISTINCT FROM |
| Assuming GROUP BY preserves old grain | GROUP BY creates a new grain | Identify the grouping key |
| Confusing window functions with GROUP BY | Window functions keep source rows | Recount and document grain |
| Relying on natural order | SQL gives no guarantee without ORDER BY | Full ORDER BY with tie-breaker |
| LIMIT without ORDER BY | Selected row set is unstable | ORDER BY before LIMIT |
| ORDER BY without sufficient tie-breaker | Multiple rows tie on sort value | Add a unique key |
| OFFSET on mutating data | Pages can duplicate or skip rows | Use keyset pagination or appropriate snapshot |
| Expected is only a grand total | Misallocation can yield same total | Compare per grain key and per column |
| Expected duplicates actual logic | Both sides can share the same bug | Independent fixture / hand calculation |
| Using only EXCEPT | Fails to catch multiplicity in all cases | Use EXCEPT ALL or compare per-row counts |
| Not checking types/scale | Client formatting hides differences | Verify type, NUMERIC scale, and rounding |
| Comparing timestamps by display string | Timezone/session format differs | Compare instants and specify timezone |
| Using BETWEEN for adjacent intervals | Two intervals can overlap at boundary | Use half-open intervals |
| Test data only has happy-path cases | Boundary bugs stay hidden | Add NULL, empty, no-child, ties, empty set |
| Parallel tests sharing fixtures | Races and key collisions | Isolate fixtures/test schemas |
| Counting and querying details in different snapshots | Concurrent transactions mutate data | Use proper isolation/snapshot |
| Uncontrolled EXPLAIN ANALYZE on writes | Actually executes statement | Sandbox and transaction rollback when appropriate |

## 25. Practice Exercises with Answers

Exercises are based on the `lab_r414` data. Run them in a sandbox. If you already added order 105, keep that data for related exercises or reload the fixture from scratch in a new schema.

### Exercise 1 — Identify Grain

**Requirement:** a report with `order_id`, status, and total item amount. What does one row represent?

**Answer:** one row per **order**. The grain key is `order_id`; each `order_id` must appear exactly once.

### Exercise 2 — Count Order-Line Rows

**Requirement:** query the order lines of all orders.

**Answer:** the result has **5 rows** in the initial fixture; the grain is one row per `line_id`. It is not a one-row-per-order report.

### Exercise 3 — Compute Total for Order 101

~~~sql
SELECT SUM(quantity * unit_price) AS item_total
FROM lab_r414_order_items
WHERE order_id = 101;
~~~

Expected is **250.00**.

### Exercise 4 — Spot Fan-Out

**Scenario:** JOIN `order_items` and `payments` directly for order 101.

**Answer:** there are **4 rows**, from 2 order lines times 2 payments. If you `SUM(line_total)` after the JOIN, the result becomes 500.00, which is wrong.

### Exercise 5 — Fix Fan-Out

**Requirement:** return one row per order with `item_total` and `paid_total`.

**Answer:** aggregate `order_items` by `order_id` in one CTE; aggregate `payments` by `order_id` in another CTE; then `LEFT JOIN` both results—each having at most one row per `order_id`—onto `orders`.

### Exercise 6 — Preserve Unpaid Orders

**Requirement:** list all orders, including orders with no payments.

**Answer:** use `LEFT JOIN` from `orders` to `payments` or `payment_totals`. Do not filter payment columns in `WHERE` if you want to keep unpaid orders.

### Exercise 7 — Distinguish COUNT Variants

**Scenario:** order 102 has no payments, `LEFT JOIN` `payments`.

**Answer:** `COUNT(*)` is 1 because the `orders` row is present; `COUNT(payment_id)` is 0 because `payment_id` is NULL.

### Exercise 8 — Count Orders by Status

**Requirement:** with the initial fixture, count each status.

**Answer:**

| order_status | order_count |
| --- | ---: |
| CANCELLED | 1 |
| NEW | 1 |
| PAID | 2 |

The grain is one row per status.

### Exercise 9 — Check Duplicate Keys

~~~sql
SELECT order_id, COUNT(*)
FROM report_result
GROUP BY order_id
HAVING COUNT(*) > 1;
~~~

Expected is 0 rows if the report's grain is one row per order. Replace `report_result` with the actual query or view.

### Exercise 10 — WHERE vs. ON

**Scenario:** `LEFT JOIN payments` but `WHERE p.paid_amount > 0`.

**Answer:** orders without payments are dropped. If you want to keep all orders and join only positive payments, move the condition into `ON`.

### Exercise 11 — EXISTS vs. JOIN

~~~sql
SELECT o.order_id
FROM lab_r414_orders AS o
WHERE EXISTS (
    SELECT 1
    FROM lab_r414_payments AS p
    WHERE p.order_id = o.order_id
);
~~~

`EXISTS` lists each order with at least one payment exactly once, regardless of how many payments it has.

### Exercise 12 — Add an Order Without Lines

**Requirement:** add order 105 with no `order_items`. What should `item_count` and `item_total` be in the one-row-per-order report?

**Answer:** **0 and 0.00**, if the contract specifies a total of 0 for orders without lines. Use `LEFT JOIN` and `COALESCE`.

### Exercise 13 — Compare NULLs

~~~sql
actual_value IS DISTINCT FROM expected_value
~~~

Returns TRUE when values differ, including when one side is NULL and the other is non-NULL.

### Exercise 14 — EXCEPT and Duplicates

**Question:** why is plain `EXCEPT` often insufficient to detect a duplicated row in `actual`?

**Answer:** `EXCEPT` uses set semantics and removes duplicates. Use two-way `EXCEPT ALL` or group by all columns and compare `COUNT` to verify multiplicity.

### Exercise 15 — Result Ordering

**Requirement:** sort orders by `created_at` ascending, deterministically when timestamps tie.

**Answer:**

~~~sql
ORDER BY created_at, order_id
~~~

`order_id` acts as the tie-breaker.

### Exercise 16 — Pagination

**Question:** does `LIMIT 2 OFFSET 2` guarantee the next page will not duplicate rows if a new insert occurs between two calls?

**Answer:** no. `OFFSET` depends on the current position in the sorted set. Consider keyset pagination or a consistent snapshot depending on requirements.

### Exercise 17 — Date Range

~~~sql
WHERE created_at >= TIMESTAMPTZ '2026-01-10 00:00:00+07'
  AND created_at <  TIMESTAMPTZ '2026-01-11 00:00:00+07'
~~~

A half-open interval capturing 2026-01-10 in the `+07` timezone.

### Exercise 18 — GROUP BY Changes Grain

**Question:** does `GROUP BY customer_id, order_status` produce one row per customer or one row per customer-status?

**Answer:** one row per **`customer_id + order_status` pair**.

### Exercise 19 — Window Functions

**Question:** does `ROW_NUMBER() OVER (PARTITION BY customer_id ...)` reduce the row count?

**Answer:** no. It attaches a sequence number to each row. Only when filtering `rn = 1` in an outer query does the result set shrink to one row per partition.

### Exercise 20 — Independent Expected Result

**Scenario:** `actual` and `expected` both call the same total-calculation function under test.

**Answer:** the test can pass even if both are wrong because they share the same logic. Create a small fixture and compute `expected` independently by hand or via an alternative expression.

### Exercise 21 — COUNT(*) After LEFT JOIN

**Requirement:** count the order lines of each order, including orders with no lines.

**Answer:** `COUNT(i.line_id)`, not `COUNT(*)`, because `line_id` is NULL on rows preserved by `LEFT JOIN`.

### Exercise 22 — Is a Grand Total Enough?

**Question:** `actual` and `expected` have the same `SUM(item_total)`. Can we conclude the report is correct?

**Answer:** no. One order could be overcounted and another undercounted while sharing the same overall sum. Compare per grain key and per column.

### Exercise 23 — Transaction Testing

**Requirement:** add temporary fixtures and leave nothing behind after the test.

**Answer:** run inside `BEGIN`, execute the `INSERT`s and assertions, then `ROLLBACK`. Note that sequences may not revert to their prior values.

### Exercise 24 — Investigating Row Count Mismatch

**Scenario:** a report returns 8 rows when expected is 4; each order has two order lines.

**Answer:** check the JOIN from `orders` to `order_items`. The query is likely at the order-line grain or has not aggregated to `order_id` before JOINing. Do not add `DISTINCT` before understanding the root cause.

## 26. Checklist for Defining the Expected Result Set

- [ ] Business purpose of the query.
- [ ] Grain: which entity/combination one row represents.
- [ ] Unique key of the grain.
- [ ] Output columns, types, nullability, and scale.
- [ ] Row inclusion/exclusion criteria.
- [ ] Cardinality of every JOIN and one-to-many branch.
- [ ] Handling of missing relationships, NULLs, empties, and duplicates.
- [ ] Rules for `GROUP BY`, `COUNT`, `SUM`, and rounding.
- [ ] Full ordering, tie-breakers, and pagination.
- [ ] Timezone, half-open intervals, and time boundaries.
- [ ] Independent expected fixture with edge-case data.
- [ ] Assertions for row count, uniqueness, coverage, values, and multiplicity.
- [ ] Snapshots/transactions and isolation for parallel tests.
- [ ] Cleanup/rollback so data is not polluted.

## 27. Key Takeaways

| Question | Principle |
| --- | --- |
| What does one row represent? | Grain must be defined upfront |
| What does a one-to-many JOIN do? | Can multiply row count according to cardinality |
| Two child branches both have many rows? | Can create a row product; aggregate each branch before JOIN |
| When to use LEFT JOIN? | When left-side rows must be kept even without matches |
| How does post-JOIN WHERE filter? | Can drop NULL-extended rows from LEFT JOIN |
| How does COUNT(*) differ from COUNT(child_id)? | COUNT(*) counts joined rows; COUNT(child_id) ignores NULL |
| What does SUM over an empty set return? | NULL; use COALESCE if business defines 0 |
| What does GROUP BY do to grain? | Creates a grain defined by the grouping columns |
| Do window functions preserve row count? | Usually yes; they add per-row computed values |
| Is there a default ORDER BY? | No ordering guarantee without an outermost ORDER BY |
| What does LIMIT require? | Deterministic ORDER BY with a tie-breaker |
| Does EXCEPT catch duplicates? | Not completely; use EXCEPT ALL or compare multiplicity |
| How to compare NULL in PostgreSQL? | IS DISTINCT FROM / IS NOT DISTINCT FROM |
| Is checking grand totals sufficient? | No; compare by grain key and per column |
| Where should expected results come from? | Independent fixtures that can be calculated/explained |
| What must be specified for dates/times? | Timezone, boundaries, and precision |
| What to watch for in multi-statement tests? | Snapshots/isolation and concurrent mutations |
| What do tests with temporary data need? | Transaction rollback or isolated cleanup |

**Core takeaway:** an SQL result can only be tested cleanly when you know **what each row represents**, **which rows must appear**, and **what values belong in each row**. Define the grain before JOINing, calculate cardinality per relationship, aggregate at the right level, control NULLs and ordering, and compare actual against expected by keys, values, and multiplicity. When the result contract is written clearly, debugging becomes a systematic search for the transformation step that corrupted the row set rather than guesswork based on a few plausible-looking rows.
