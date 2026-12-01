# Revenue Reporting Without Double-Counting Order Line Items

> **Module:** Database SQL  
> **Chapter:** Hands-on Project  
> **Lesson:** Revenue Reporting Without Double-Counting Order Line Items

A revenue report can return totals two, three, or many times larger than reality even when the SQL executes with zero errors. The usual culprit is **JOINs multiplying rows before SUM**.

An order has one row in the orders table, multiple rows in the line-items table, multiple payments, and potentially multiple refunds. When joining all child tables in a single query, every line item can combine with every payment and every refund for that order. Parent-table totals get repeated; line totals get repeated; payment and refund totals also get multiplied by the row counts of the other child tables.

To report accurately, you must identify the **grain (the level of detail of a single row)**, understand one-to-one, one-to-many, and many-to-many relationships, and aggregate each source to the proper grain before combining them. You cannot fix every case with DISTINCT.

This lesson builds a sample report covering orders, line items, payments, and refunds; proves the double-counting bug using concrete fixture data; and then writes safe queries for total revenue by order, customer, product, and month. It also shows how to reconcile totals and handle statuses, discounts, taxes, shipping fees, currencies, recognition dates, and testing across multiple DBMSs.

---

## 1. Learning Objectives

After this lesson, you will be able to:

1. Identify the grain of order, line item, payment, and refund tables.
2. Explain why joining multiple one-to-many relationships inflates row counts.
3. Calculate how many times a parent-table value is duplicated after a JOIN.
4. Distinguish line-item revenue, order-level revenue, captured cash, and refunded amounts.
5. Recognize why `COUNT(DISTINCT order_id)` can fix order counts without fixing `SUM(order_total)`.
6. Explain why `SUM(DISTINCT order_total)` is not the right fix.
7. Aggregate line items to one row per order before joining to the parent table.
8. Aggregate payments and refunds independently before joining.
9. Use `EXISTS` when you only need to check for the existence of child rows.
10. Report revenue by customer, product, day, and month without multiplying numbers.
11. Distinguish gross merchandise total, discounts, taxes, shipping fees, and order total due.
12. Handle multiple payments, payment attempts, partial captures, and refunds.
13. Filter order statuses and revenue recognition timestamps accurately.
14. Handle multiple currencies without directly summing across currencies.
15. Use NULL, `COALESCE`, and `LEFT JOIN` intentionally.
16. Reconcile header totals against line totals and payment transactions.
17. Test edge cases such as orders with no lines, no payments, or multiple refunds.
18. Use CTEs/derived tables and indexes to write readable, efficient queries.
19. Verify queries using fixtures with explicit expected results.
20. Spot fan-out caused by auxiliary tables such as tags, promotions, shipments, and audit logs.

## 2. Start from the Definition of Revenue

“Revenue” does not always equal order total or total captured payments. Before writing SQL, clarify what the report is actually measuring.

Several commonly confused metrics:

| Metric | Meaning | Typical Data Source |
|---|---|---|
| Gross merchandise sales | Merchandise value before discounts | Order line items |
| Net merchandise sales | Merchandise value after discounts | Order line items |
| Order total | Total payable by customer, possibly including tax/shipping | Order header |
| Captured payments | Successfully captured/collected cash | Payment transactions |
| Refunded amount | Successfully refunded money | Refund transactions |
| Net cash collected | Captured payments minus refunds | Payment/refund ledger |
| Recognized revenue | Revenue recognized under accounting policy | Delivery/completion/recognition events |
| Outstanding balance | Remaining amount receivable | Receivables, payments, and credit adjustments |

A sales report may use net merchandise sales; a cash-flow report uses captured payments minus refunds; an accounting report uses recognized revenue under recognition rules. Those three numbers can legitimately differ without any data bug.

### 2.1. Metric Definition in This Lab

To make every example verifiable, this lesson uses the following contract:

**Net merchandise revenue** = sum of post-discount line amounts for completed orders, minus refunds allocated to merchandise.

- Excludes tax.
- Excludes shipping fees.
- Includes only orders with status `COMPLETED`.
- Reporting date is based on the order's `recognized_at`.
- Each order belongs to one `currency_code`; sum only within the same currency.
- Refunds are subtracted only when their status is `APPROVED`/`COMPLETED` per the sample policy.
- Order-level discounts must be allocated down to order lines before computing product-level metrics, or subtracted once at the order level. Never subtract them twice.

This is an illustrative definition. Production systems must align with accounting regarding recognition timing, refunds, taxes, fees, and return policies.

### 2.2. Write Down the Definition Before Writing SQL

A well-specified metric should state:
- Name and purpose.
- Output grain: per order, per customer, per product, per day, or per month.
- Source tables.
- Included and excluded statuses.
- Rules for discounts, taxes, shipping, and refunds.
- Currency and timezone.
- Date column used for grouping.
- Rules for handling NULLs and malformed rows.
- How to reconcile against the authoritative report.

Without agreeing on these points, two different SQL queries can both be “syntactically valid” while measuring completely different things.

## 3. Grain: What One Row Represents

Grain answers the question: **what does a single row in a table represent?**

In our example:

| Table | Grain | Relationship to Order |
|---|---|---|
| sales_order | One row per order | 1 |
| sales_order_line | One row per product line in an order | N |
| payment | One row per payment transaction | N |
| refund | One row per refund request/transaction | N |
| refund_line | One row per refund portion linked to a line item | N |
| shipment | One row per package/delivery shipment | N |
| order_tag | One row per tag attached to an order | N |

The key `order_id` appears in multiple rows across child tables. That is normal.

### 3.1. Parent Tables and Child Tables

A single order might have:
- 1 `sales_order` row.
- 3 `sales_order_line` rows.
- 2 `payment` rows.
- 1 `refund` row.
- 2 `shipment` rows.

Joining these tables on `order_id` no longer returns one row per order. It returns combinations of matching child rows.

### 3.2. The Output Grain Must Also Be Explicit

For example:
- System-wide total revenue report: one row per currency or one grand total row.
- Report by customer: one row per customer and currency.
- Report by product: one row per product and currency.
- Order detail report: one row per order.
- Daily report: one row per `business_date` and currency.

If a query mixes columns at different grains, clarify which metric is computed at which grain and whether allocation is required.

## 4. Hands-on Schema

The DDL below uses standard data types. Identity/auto-increment syntax may need adjustment for your DBMS; the essential parts of the example are foreign keys and grain.

~~~sql
CREATE TABLE sales_order (
    order_id BIGINT PRIMARY KEY,
    customer_id VARCHAR(30) NOT NULL,
    order_status VARCHAR(20) NOT NULL,
    ordered_at TIMESTAMP NOT NULL,
    recognized_at TIMESTAMP,
    currency_code CHAR(3) NOT NULL,
    subtotal_gross DECIMAL(14,2) NOT NULL,
    discount_total DECIMAL(14,2) NOT NULL,
    tax_total DECIMAL(14,2) NOT NULL,
    shipping_total DECIMAL(14,2) NOT NULL,
    order_total DECIMAL(14,2) NOT NULL
);

CREATE TABLE sales_order_line (
    line_id BIGINT PRIMARY KEY,
    order_id BIGINT NOT NULL,
    product_id VARCHAR(30) NOT NULL,
    quantity DECIMAL(12,3) NOT NULL,
    unit_price DECIMAL(14,2) NOT NULL,
    line_discount DECIMAL(14,2) NOT NULL,
    FOREIGN KEY (order_id) REFERENCES sales_order(order_id)
);

CREATE TABLE payment (
    payment_id BIGINT PRIMARY KEY,
    order_id BIGINT NOT NULL,
    payment_status VARCHAR(20) NOT NULL,
    payment_type VARCHAR(20) NOT NULL,
    amount DECIMAL(14,2) NOT NULL,
    occurred_at TIMESTAMP NOT NULL,
    FOREIGN KEY (order_id) REFERENCES sales_order(order_id)
);

CREATE TABLE refund (
    refund_id BIGINT PRIMARY KEY,
    order_id BIGINT NOT NULL,
    refund_status VARCHAR(20) NOT NULL,
    refund_total DECIMAL(14,2) NOT NULL,
    refunded_at TIMESTAMP,
    FOREIGN KEY (order_id) REFERENCES sales_order(order_id)
);

CREATE TABLE refund_line (
    refund_line_id BIGINT PRIMARY KEY,
    refund_id BIGINT NOT NULL,
    line_id BIGINT NOT NULL,
    refund_amount DECIMAL(14,2) NOT NULL,
    FOREIGN KEY (refund_id) REFERENCES refund(refund_id),
    FOREIGN KEY (line_id) REFERENCES sales_order_line(line_id)
);
~~~

### 4.1. Meaning of Monetary Columns

In this lesson:
- `line_gross = quantity × unit_price`.
- `line_discount` is the discount already allocated to the line item.
- `line_net = line_gross − line_discount`.
- `subtotal_gross` on the header = sum of `line_gross`.
- `discount_total` = sum of `line_discount`.
- `net merchandise = subtotal_gross − discount_total`.
- `order_total = net merchandise + tax_total + shipping_total`.

If a system has order-level discounts, either allocate them into `line_discount` or store them separately and subtract them at the order level. Never subtract them both on the lines and again via `discount_total`.

### 4.2. Never Use FLOAT for Money

Use `DECIMAL`/`NUMERIC` with precision and scale chosen per business requirements. `FLOAT`/`REAL` are binary floating-point types that introduce rounding inaccuracies during addition/subtraction. In Java, use `BigDecimal` with explicit scale and rounding modes.

### 4.3. Business Constraints

You can add:
- `quantity > 0`.
- `unit_price >= 0`.
- `line_discount >= 0`.
- `refund_amount >= 0`.
- `order_total = subtotal_gross - discount_total + tax_total + shipping_total`.
- Total refunds must not exceed the permitted limit.
- Status columns accept only valid domain values.

`CHECK` syntax, computed columns, and NULL handling differ across DBMSs. Constraints should be implemented in the target dialect and backed by tests.

## 5. Sample Fixture and Expected Ground-Truth Numbers

Insert three orders:

~~~sql
INSERT INTO sales_order (
    order_id, customer_id, order_status,
    ordered_at, recognized_at, currency_code,
    subtotal_gross, discount_total, tax_total,
    shipping_total, order_total
) VALUES
(100, 'C01', 'COMPLETED',
 '2026-10-03 09:00:00', '2026-10-03 10:00:00', 'VND',
 100000, 10000, 9000, 5000, 104000),
(101, 'C01', 'COMPLETED',
 '2026-10-03 11:00:00', '2026-10-03 12:00:00', 'VND',
 50000, 0, 5000, 0, 55000),
(102, 'C02', 'CANCELLED',
 '2026-10-03 13:00:00', NULL, 'VND',
 20000, 0, 0, 0, 20000);
~~~

Line items:

~~~sql
INSERT INTO sales_order_line (
    line_id, order_id, product_id,
    quantity, unit_price, line_discount
) VALUES
(1001, 100, 'P-A', 2, 30000, 6000),
(1002, 100, 'P-B', 1, 40000, 4000),
(1011, 101, 'P-C', 1, 50000, 0),
(1021, 102, 'P-A', 1, 20000, 0);
~~~

Payments:

~~~sql
INSERT INTO payment (
    payment_id, order_id, payment_status,
    payment_type, amount, occurred_at
) VALUES
(5001, 100, 'CAPTURED', 'CARD', 60000, '2026-10-03 09:05:00'),
(5002, 100, 'CAPTURED', 'CARD', 44000, '2026-10-03 09:10:00'),
(5011, 101, 'CAPTURED', 'BANK', 55000, '2026-10-03 11:05:00');
~~~

Refunds:

~~~sql
INSERT INTO refund (
    refund_id, order_id, refund_status, refund_total, refunded_at
) VALUES
(7001, 100, 'APPROVED', 10000, '2026-10-04 08:00:00');

INSERT INTO refund_line (
    refund_line_id, refund_id, line_id, refund_amount
) VALUES
(7101, 7001, 1001, 10000);
~~~

### 5.1. Computing Line Revenue

| Order | Line | Gross | Discount | Net |
|---:|---:|---:|---:|---:|
| 100 | 1001 / P-A | 60,000 | 6,000 | 54,000 |
| 100 | 1002 / P-B | 40,000 | 4,000 | 36,000 |
| 101 | 1011 / P-C | 50,000 | 0 | 50,000 |
| 102 | 1021 / P-A | 20,000 | 0 | 20,000 |

Order 102 is cancelled and excluded from the defined revenue metric.

### 5.2. Exact Numbers Under the Sample Contract

| Metric | Calculation | Result |
|---|---|---:|
| Order 100 net merchandise | 54,000 + 36,000 | 90,000 |
| Order 101 net merchandise | 50,000 | 50,000 |
| Merchandise before refunds | 90,000 + 50,000 | 140,000 |
| Approved merchandise refunds | 10,000 | 10,000 |
| Net merchandise revenue | 140,000 − 10,000 | **130,000** |
| Order total of completed orders | 104,000 + 55,000 | 159,000 |
| Captured payments | 60,000 + 44,000 + 55,000 | 159,000 |
| Net cash after refunds | 159,000 − 10,000 | 149,000 |

The figures 130,000, 159,000, and 149,000 measure three distinct metrics. Never pick one number and label it “revenue” without defining the metric.

## 6. How Do JOINs Multiply Rows?

Order 100 has:
- 2 order lines.
- 2 payments.
- 1 refund.

If all three child tables are joined on `order_id`, the number of combinations is:

~~~text
2 lines × 2 payments × 1 refund = 4 rows
~~~

An abbreviated result table:

| Order | Line | Line net | Payment | Payment amount | Refund |
|---:|---:|---:|---:|---:|---:|
| 100 | 1001 | 54,000 | 5001 | 60,000 | 7001 |
| 100 | 1001 | 54,000 | 5002 | 44,000 | 7001 |
| 100 | 1002 | 36,000 | 5001 | 60,000 | 7001 |
| 100 | 1002 | 36,000 | 5002 | 44,000 | 7001 |

These four rows are not four orders. They are four `line × payment` combinations.

### 6.1. Fan-Out and General Formula

For an order with:
- L line items.
- P payment rows.
- R refund rows.

If all are independently LEFT JOINed by `order_id` and none are empty, the resulting row count for that order can be:

~~~text
L × P × R
~~~

If one child set is empty under a LEFT JOIN, it still produces one NULL-padded branch row, so the row count can be:

~~~text
max(1,L) × max(1,P) × max(1,R)
~~~

This is why parent-table values repeat multiple times after a JOIN.

### 6.2. Concrete Inflated Totals

For Order 100:
- `SUM(order_total)` on the joined result = 104,000 × 4 = 416,000.
- `SUM(line_net)` = (54,000 + 36,000) × 2 payments = 180,000.
- `SUM(payment.amount)` = (60,000 + 44,000) × 2 lines = 208,000.
- `SUM(refund_total)` = 10,000 × 4 = 40,000.

Every sum is multiplied by the cardinalities of the unrelated child tables.

## 7. Common Wrong Query

~~~sql
SELECT
    SUM(o.order_total) AS order_total,
    SUM(l.quantity * l.unit_price - l.line_discount) AS line_revenue,
    SUM(p.amount) AS captured_amount,
    SUM(r.refund_total) AS refund_amount
FROM sales_order o
LEFT JOIN sales_order_line l
    ON l.order_id = o.order_id
LEFT JOIN payment p
    ON p.order_id = o.order_id
   AND p.payment_status = 'CAPTURED'
LEFT JOIN refund r
    ON r.order_id = o.order_id
   AND r.refund_status = 'APPROVED'
WHERE o.order_status = 'COMPLETED';
~~~

On our fixture, this query produces completely wrong totals:
- `order_total` = 471,000 instead of 159,000.
- `line_revenue` = 230,000 instead of 140,000.
- `captured_amount` = 263,000 instead of 159,000.
- `refund_amount` = 40,000 instead of 10,000.

Where the distortion comes from:
- Order 100 is multiplied fourfold.
- Order 101 has one line and one payment, yielding one row.
- The child tables cross-multiply each other on Order 100.

### 7.1. COUNT(DISTINCT) Does Not Fix SUM

The following:

~~~sql
SELECT
    COUNT(DISTINCT o.order_id) AS order_count,
    SUM(o.order_total) AS order_total
FROM ...
~~~

may return the right order count while the monetary sum remains inflated.

`COUNT(DISTINCT order_id)` only counts each order key once inside that count aggregate. It does not change the rows fed into `SUM`.

### 7.2. SUM(DISTINCT order_total) Is Also Wrong

Suppose two distinct orders both have `order_total = 55,000`. `SUM(DISTINCT order_total)` adds 55,000 only once, even though there are two orders.

`DISTINCT` operates on **expression values**, not on “once per order”. Two orders with identical amounts are two separate transactions.

Similarly, `SUM(DISTINCT line_net)` would drop legitimate duplicate amounts across different line items.

### 7.3. Outer SELECT DISTINCT Cannot Fix It Automatically Either

`SELECT DISTINCT` removes rows that are identical across every selected column, yet if each row carries a different `payment_id` or `line_id`, the rows are not duplicates. Selecting only `order_total` with `DISTINCT` again collapses distinct orders that share the same total.

Fix the grain before aggregating; never use `DISTINCT` to paper over fan-out.

## 8. The Right Way: Pre-Aggregate Child Tables Before Joining

Build each CTE so it holds **at most one row per `order_id`**.

~~~sql
WITH line_totals AS (
    SELECT
        order_id,
        SUM(quantity * unit_price - line_discount) AS merchandise_net
    FROM sales_order_line
    GROUP BY order_id
),
payment_totals AS (
    SELECT
        order_id,
        SUM(amount) AS captured_amount
    FROM payment
    WHERE payment_status = 'CAPTURED'
    GROUP BY order_id
),
refund_totals AS (
    SELECT
        r.order_id,
        SUM(r.refund_total) AS refunded_amount
    FROM refund r
    WHERE r.refund_status = 'APPROVED'
    GROUP BY r.order_id
)
SELECT
    o.order_id,
    o.customer_id,
    o.currency_code,
    o.order_total,
    COALESCE(lt.merchandise_net, 0) AS merchandise_net,
    COALESCE(pt.captured_amount, 0) AS captured_amount,
    COALESCE(rt.refunded_amount, 0) AS refunded_amount
FROM sales_order o
LEFT JOIN line_totals lt
    ON lt.order_id = o.order_id
LEFT JOIN payment_totals pt
    ON pt.order_id = o.order_id
LEFT JOIN refund_totals rt
    ON rt.order_id = o.order_id
WHERE o.order_status = 'COMPLETED';
~~~

Now:
- `line_totals`: one row per order.
- `payment_totals`: one row per order.
- `refund_totals`: one row per order.
- `sales_order`: one row per order.

Each JOIN is a `1:0..1` relationship on `order_id`. It never multiplies orders.

### 8.1. Why Does Pre-Aggregation Work?

We transform:

~~~text
order 1 ── N lines
       ├── N payments
       └── N refunds
~~~

into:

~~~text
order 1 ── 0..1 line_totals
       ├── 0..1 payment_totals
       └── 0..1 refund_totals
~~~

The joined output preserves one row per order.

### 8.2. Crucial Requirement

The CTE/derived table must genuinely `GROUP BY` the right key. If you group by `order_id` and `payment_status`, an order with multiple statuses will produce multiple rows and reintroduce fan-out.

Unsafe example:

~~~sql
SELECT order_id, payment_status, SUM(amount)
FROM payment
GROUP BY order_id, payment_status;
~~~

If joined solely on `order_id`, one order can match multiple `payment_totals` rows. To preserve one row per order, filter statuses upfront or pivot statuses into columns on the same row.

## 9. Total Net Merchandise Revenue Report

By the definition in Section 2, we need the sum of line net amounts for completed orders minus approved merchandise refunds.

A header-level refund may include shipping, tax, or merchandise. Therefore, to compute **merchandise refunds** accurately, use `refund_line` allocated to order lines.

~~~sql
WITH line_totals AS (
    SELECT
        l.order_id,
        SUM(l.quantity * l.unit_price - l.line_discount) AS merchandise_net
    FROM sales_order_line l
    GROUP BY l.order_id
),
merchandise_refunds AS (
    SELECT
        r.order_id,
        SUM(rl.refund_amount) AS merchandise_refunded
    FROM refund r
    JOIN refund_line rl
        ON rl.refund_id = r.refund_id
    WHERE r.refund_status = 'APPROVED'
    GROUP BY r.order_id
)
SELECT
    o.currency_code,
    SUM(
        COALESCE(lt.merchandise_net, 0)
        - COALESCE(mr.merchandise_refunded, 0)
    ) AS net_merchandise_revenue
FROM sales_order o
LEFT JOIN line_totals lt
    ON lt.order_id = o.order_id
LEFT JOIN merchandise_refunds mr
    ON mr.order_id = o.order_id
WHERE o.order_status = 'COMPLETED'
GROUP BY o.currency_code;
~~~

Fixture result:

| currency_code | net_merchandise_revenue |
|---|---:|
| VND | 130,000 |

Each CTE has at most one row per order, so the final sum cannot be inflated.

### 9.1. What If Refunds Are Not Allocated to Order Lines?

If you only have refund headers with `refund_total`, you know the total refunded per order, not which specific products were returned. Accurate per-product refunds cannot be reported without `refund_line` mappings or an explicit allocation policy.

You can report net revenue at the order/customer grain; reporting by product requires line-level allocation data or an accounting-approved allocation rule.

### 9.2. Pending Refunds

If only `APPROVED` refunds count, filter the status before aggregating. Never sum every requested refund that was rejected or remains pending.

## 10. Order-Level Reporting Without Unnecessary Line JOINs

If you need total `order_total` by customer, `sales_order` alone suffices:

~~~sql
SELECT
    customer_id,
    currency_code,
    COUNT(*) AS order_count,
    SUM(order_total) AS order_total
FROM sales_order
WHERE order_status = 'COMPLETED'
GROUP BY customer_id, currency_code;
~~~

Do not join `sales_order_line` if the query needs no line attributes.

To restrict to orders having at least one line, use `EXISTS`:

~~~sql
SELECT
    o.customer_id,
    o.currency_code,
    COUNT(*) AS order_count,
    SUM(o.order_total) AS order_total
FROM sales_order o
WHERE o.order_status = 'COMPLETED'
  AND EXISTS (
      SELECT 1
      FROM sales_order_line l
      WHERE l.order_id = o.order_id
  )
GROUP BY o.customer_id, o.currency_code;
~~~

`EXISTS` checks existence without emitting a row per line.

### 10.1. Using DISTINCT Order IDs as an Intermediate Set

You can build a set of qualifying order IDs from the child table:

~~~sql
WITH eligible_orders AS (
    SELECT DISTINCT order_id
    FROM sales_order_line
    WHERE product_id = 'P-A'
)
SELECT
    o.customer_id,
    SUM(o.order_total) AS order_total
FROM sales_order o
JOIN eligible_orders e
    ON e.order_id = o.order_id
GROUP BY o.customer_id;
~~~

Here `DISTINCT` is used properly: producing a unique set of keys before joining. It is not used to patch `SUM` after fan-out has already occurred.

## 11. Revenue Reporting by Customer

When computing net merchandise revenue by customer, aggregate lines and refunds at the order grain first:

~~~sql
WITH line_totals AS (
    SELECT
        order_id,
        SUM(quantity * unit_price - line_discount) AS merchandise_net
    FROM sales_order_line
    GROUP BY order_id
),
refund_totals AS (
    SELECT
        r.order_id,
        SUM(rl.refund_amount) AS merchandise_refunded
    FROM refund r
    JOIN refund_line rl
        ON rl.refund_id = r.refund_id
    WHERE r.refund_status = 'APPROVED'
    GROUP BY r.order_id
),
order_revenue AS (
    SELECT
        o.order_id,
        o.customer_id,
        o.currency_code,
        COALESCE(lt.merchandise_net, 0)
          - COALESCE(rt.merchandise_refunded, 0) AS net_revenue
    FROM sales_order o
    LEFT JOIN line_totals lt
        ON lt.order_id = o.order_id
    LEFT JOIN refund_totals rt
        ON rt.order_id = o.order_id
    WHERE o.order_status = 'COMPLETED'
)
SELECT
    customer_id,
    currency_code,
    SUM(net_revenue) AS net_merchandise_revenue
FROM order_revenue
GROUP BY customer_id, currency_code;
~~~

Result:
- C01: 130,000 VND.
- C02: has no completed orders, so it does not appear in this report.

If customers with zero revenue must also appear, start from the customer table and LEFT JOIN a CTE already aggregated by customer; never join raw order lines to customers and sum header totals.

## 12. Reporting by Product

Product reporting has a different grain: one row per product/currency.

Line net can be summed at the line grain because each line item appears once when joined only with valid one-to-one or many-to-one tables.

~~~sql
SELECT
    l.product_id,
    o.currency_code,
    SUM(l.quantity * l.unit_price - l.line_discount) AS merchandise_net
FROM sales_order o
JOIN sales_order_line l
    ON l.order_id = o.order_id
WHERE o.order_status = 'COMPLETED'
GROUP BY l.product_id, o.currency_code;
~~~

Result before refunds:
- P-A: 54,000 VND.
- P-B: 36,000 VND.
- P-C: 50,000 VND.

This is **gross-after-discount line revenue before returns/refunds**. Order 102 is excluded because it is `CANCELLED`.

### 12.1. Subtracting Refunds by Product

To calculate net product revenue after refunds, refunds must be allocated per line. CTE `refund_by_line`:

~~~sql
WITH refund_by_line AS (
    SELECT
        rl.line_id,
        SUM(rl.refund_amount) AS refunded_amount
    FROM refund r
    JOIN refund_line rl
        ON rl.refund_id = r.refund_id
    WHERE r.refund_status = 'APPROVED'
    GROUP BY rl.line_id
)
SELECT
    l.product_id,
    o.currency_code,
    SUM(
        l.quantity * l.unit_price
        - l.line_discount
        - COALESCE(rbl.refunded_amount, 0)
    ) AS net_merchandise_revenue
FROM sales_order o
JOIN sales_order_line l
    ON l.order_id = o.order_id
LEFT JOIN refund_by_line rbl
    ON rbl.line_id = l.line_id
WHERE o.order_status = 'COMPLETED'
GROUP BY l.product_id, o.currency_code;
~~~

Result:
- P-A: 44,000 VND (54,000 − 10,000).
- P-B: 36,000 VND.
- P-C: 50,000 VND.

Each line joins to at most one `refund_by_line` row because of `GROUP BY line_id`.

### 12.2. Do Not Join Raw Payments into Product Reports

Adding raw payments directly to a product query causes every line item to repeat per payment. Product revenue would get multiplied. If payment metrics are needed, aggregate payments per order or report them in a separate query/section.

## 13. Reporting by Month or Recognition Date

Suppose we report by `recognized_at`. Determine the reporting timezone and compute start/end bounds first. Then filter orders at the header grain:

~~~sql
WITH line_totals AS (
    SELECT
        order_id,
        SUM(quantity * unit_price - line_discount) AS merchandise_net
    FROM sales_order_line
    GROUP BY order_id
),
refund_totals AS (
    SELECT
        r.order_id,
        SUM(rl.refund_amount) AS merchandise_refunded
    FROM refund r
    JOIN refund_line rl
        ON rl.refund_id = r.refund_id
    WHERE r.refund_status = 'APPROVED'
    GROUP BY r.order_id
),
order_revenue AS (
    SELECT
        o.order_id,
        o.currency_code,
        o.recognized_at,
        COALESCE(lt.merchandise_net, 0)
          - COALESCE(rt.merchandise_refunded, 0) AS net_revenue
    FROM sales_order o
    LEFT JOIN line_totals lt
        ON lt.order_id = o.order_id
    LEFT JOIN refund_totals rt
        ON rt.order_id = o.order_id
    WHERE o.order_status = 'COMPLETED'
      AND o.recognized_at >= :start_instant
      AND o.recognized_at < :end_instant
)
SELECT
    currency_code,
    SUM(net_revenue) AS net_revenue
FROM order_revenue
GROUP BY currency_code;
~~~

To group by month, group by a month bucket after filtering the proper range. Month truncation functions differ across DBMSs; do not use one `date_trunc` syntax across all engines.

### 13.1. Do Not Use Order Placement Date When the Metric Uses Recognition Date

An order placed on 31/12 but delivered/recognized on 02/01 may belong to January's revenue period under policy. Using `ordered_at` instead of `recognized_at` shifts figures across reporting periods.

### 13.2. Refunds by Refund Date or Revenue Date?

Two different reports:
- Net revenue by recognition date: attributes refunds back to the original revenue period or an adjustment period per policy.
- Refunds by refund date: groups refunds by `refunded_at`.

Never merge both timelines into one metric without an explicit accounting policy.

## 14. Payments: Multiple Transactions Do Not Mean Multiple Revenue

One order can have:
- Authorization.
- Capture.
- Partial capture.
- Retries after failure.
- Void.
- Chargeback.
- Refund.
- Settlement adjustment.

Never `SUM` all `payment.amount` rows and call it collected cash.

For example:
- `AUTHORIZED` 104,000: holds funds only, not yet collected.
- `CAPTURED` 60,000.
- `CAPTURED` 44,000.
- `FAILED` 104,000 from an earlier attempt.
- `VOIDED` 104,000.

Sum only statuses and transaction types matching the cash collection definition. If the `payment` table stores an event ledger, know whether each row is an attempt, a state transition, or a final transaction; never sum multiple states of the same payment.

### 14.1. State-Updating Payment Row vs. Append-Only Event Log

If the table stores one row per payment and updates its status in place, filtering the current status may suffice.

If the table stores append-only events:
- `CREATED`.
- `AUTHORIZED`.
- `CAPTURED`.
- `REVERSED`.

summing all event amounts will inflate totals. Select the latest event, final state, or signed `+/-` ledger entries according to the accounting model.

### 14.2. Separate Cash Reports from Revenue Reports

A cash report can look like:

~~~sql
WITH captured AS (
    SELECT order_id, SUM(amount) AS captured_amount
    FROM payment
    WHERE payment_status = 'CAPTURED'
    GROUP BY order_id
),
refunded AS (
    SELECT order_id, SUM(refund_total) AS refunded_amount
    FROM refund
    WHERE refund_status = 'APPROVED'
    GROUP BY order_id
)
SELECT
    o.currency_code,
    SUM(COALESCE(c.captured_amount, 0)) AS captured,
    SUM(COALESCE(r.refunded_amount, 0)) AS refunded,
    SUM(COALESCE(c.captured_amount, 0)
      - COALESCE(r.refunded_amount, 0)) AS net_cash
FROM sales_order o
LEFT JOIN captured c ON c.order_id = o.order_id
LEFT JOIN refunded r ON r.order_id = o.order_id
GROUP BY o.currency_code;
~~~

Do not join raw order lines into a cash report unless line attributes are actually required.

## 15. Discounts, Taxes, and Shipping: Avoid Double-Counting or Double-Subtracting

An order total can typically be computed as:

~~~text
subtotal_gross
- discount_total
+ tax_total
+ shipping_total
= order_total
~~~

Real-world systems may also have:
- Line-level discounts.
- Order-level coupons.
- Store credit.
- Gift cards.
- Inclusive vs. exclusive tax.
- Shipping discounts.
- Shipping tax.
- Tips.
- Surcharges.
- Rounding adjustments.

### 15.1. Order-Level Discounts

If a 10,000 discount is stored on the header and `line_discount` has not been allocated:
- Line net merchandise = sum of line gross.
- Subtract the order discount once at the order grain.
- Do not subtract `discount_total` at the header and also subtract it on every line.

If reporting by product, apply an allocation rule—such as proportional to line gross with remainder handling. You cannot know exactly how much discount applied to each product if allocation data is not stored.

### 15.2. Tax

Tax is generally not counted as merchandise revenue in the sample metric. If `order_total` includes tax and a revenue report sums `order_total`, it is counting tax as revenue.

Taxes can also have multiple rows per jurisdiction/rate. Joining a `tax_line` table onto `order_line` introduces fan-out again. Aggregate taxes per order or per line before joining.

### 15.3. Shipping

Shipping is a fee charged to the customer, treated as revenue or contra-expense depending on accounting policy. Never automatically add `shipping_total` into merchandise revenue.

### 15.4. Rounding

When allocating discounts proportionally, per-line rounded amounts may differ by 0.01 from the order discount due to rounding. Define rules for:
- Internal calculation precision.
- Storage scale.
- Rounding mode.
- Which line absorbs the remainder.
- Header-to-line reconciliation.

## 16. Joining Auxiliary Tables Such as Tags, Shipments, and Promotions

Fan-out does not happen only with payments.

For example, an order has:
- 2 lines.
- 3 tags.
- 2 shipments.

Joining all three tables produces 2×3×2 = 12 rows. Summing line net afterward multiplies revenue 6-fold.

Tables that commonly introduce fan-out:
- Multi-level product categories.
- Tags.
- Promotion redemptions.
- Shipment packages.
- Audit events.
- Status history.
- Notes/attachments.
- Multiple addresses.
- Order-to-campaign mappings.

Before joining, ask:
1. How many rows can this table have per current key?
2. Is the join key UNIQUE on the side expected to be one-to-one?
3. Do I need child data, or only existence?
4. If metrics are needed, have I aggregated to the proper grain first?
5. If many-to-many, does the metric require allocation?

## 17. Use EXISTS Instead of JOIN When Only Checking Conditions

To sum `order_total` for orders that have at least one shipment:

~~~sql
SELECT SUM(o.order_total) AS shipped_order_total
FROM sales_order o
WHERE o.order_status = 'COMPLETED'
  AND EXISTS (
      SELECT 1
      FROM shipment s
      WHERE s.order_id = o.order_id
        AND s.shipment_status = 'SHIPPED'
  );
~~~

Even if an order has three shipments, `EXISTS` keeps that order once.

A direct JOIN:

~~~sql
SELECT SUM(o.order_total)
FROM sales_order o
JOIN shipment s ON s.order_id = o.order_id
WHERE s.shipment_status = 'SHIPPED';
~~~

adds `order_total` once for every matching shipment.

### 17.1. NOT EXISTS

To find orders with no approved refunds:

~~~sql
SELECT o.order_id, o.order_total
FROM sales_order o
WHERE NOT EXISTS (
    SELECT 1
    FROM refund r
    WHERE r.order_id = o.order_id
      AND r.refund_status = 'APPROVED'
);
~~~

There is no need for `LEFT JOIN` followed by `GROUP BY`/`HAVING` when you only want to check for the absence of child rows.

## 18. LEFT JOIN and NULL

`LEFT JOIN` preserves parent rows even when no child rows exist. Child columns become NULL.

Example of orders that may not have payments yet:

~~~sql
SELECT
    o.order_id,
    COALESCE(p.captured_amount, 0) AS captured_amount
FROM sales_order o
LEFT JOIN (
    SELECT order_id, SUM(amount) AS captured_amount
    FROM payment
    WHERE payment_status = 'CAPTURED'
    GROUP BY order_id
) p ON p.order_id = o.order_id;
~~~

### 18.1. Placing Conditions in ON vs. WHERE

These two queries are not equivalent:

~~~sql
SELECT o.order_id, p.amount
FROM sales_order o
LEFT JOIN payment p
    ON p.order_id = o.order_id
   AND p.payment_status = 'CAPTURED';
~~~

and:

~~~sql
SELECT o.order_id, p.amount
FROM sales_order o
LEFT JOIN payment p
    ON p.order_id = o.order_id
WHERE p.payment_status = 'CAPTURED';
~~~

In the second query, `WHERE` filters out rows where `p.payment_status` is NULL, making the `LEFT JOIN` behave like an `INNER JOIN` for that condition. To preserve unpaid orders, filter payments in `ON` or inside a pre-join subquery/CTE.

### 18.2. COALESCE Does Not Fix Fan-Out

`COALESCE(NULL,0)` only substitutes 0 for NULL. It does not reduce row counts or undo multiplication caused by JOINs.

### 18.3. COUNT(*) and COUNT(child_id)

After a `LEFT JOIN`:
- `COUNT(*)` counts parent rows without children (the NULL-extended row still exists).
- `COUNT(child_id)` ignores NULLs, counting actual child rows.

If multiple child tables are joined simultaneously, `COUNT(child_id)` can still be multiplied by the other child table.

## 19. Aggregating Multiple Child Tables at the Same Grain

A maintainable pattern:

~~~sql
WITH
line_by_order AS (
    SELECT order_id,
           SUM(quantity * unit_price - line_discount) AS line_net
    FROM sales_order_line
    GROUP BY order_id
),
payment_by_order AS (
    SELECT order_id,
           SUM(amount) AS captured
    FROM payment
    WHERE payment_status = 'CAPTURED'
    GROUP BY order_id
),
refund_by_order AS (
    SELECT order_id,
           SUM(refund_total) AS refunded
    FROM refund
    WHERE refund_status = 'APPROVED'
    GROUP BY order_id
),
shipment_by_order AS (
    SELECT order_id,
           COUNT(*) AS shipment_count
    FROM shipment
    WHERE shipment_status = 'SHIPPED'
    GROUP BY order_id
)
SELECT
    o.order_id,
    o.customer_id,
    o.currency_code,
    o.order_total,
    COALESCE(l.line_net, 0) AS line_net,
    COALESCE(p.captured, 0) AS captured,
    COALESCE(r.refunded, 0) AS refunded,
    COALESCE(s.shipment_count, 0) AS shipment_count
FROM sales_order o
LEFT JOIN line_by_order l ON l.order_id = o.order_id
LEFT JOIN payment_by_order p ON p.order_id = o.order_id
LEFT JOIN refund_by_order r ON r.order_id = o.order_id
LEFT JOIN shipment_by_order s ON s.order_id = o.order_id;
~~~

Every CTE has an explicit grain: one row per order. The final output also has one row per order.

When adding columns to a CTE, make sure `GROUP BY` does not split it into multiple rows per order. If a payment method breakdown is needed, use conditional aggregation to keep one row per order.

## 20. Conditional Aggregation

To report captured amounts split by CARD and BANK:

~~~sql
SELECT
    order_id,
    SUM(CASE WHEN payment_type = 'CARD'
             THEN amount ELSE 0 END) AS card_captured,
    SUM(CASE WHEN payment_type = 'BANK'
             THEN amount ELSE 0 END) AS bank_captured
FROM payment
WHERE payment_status = 'CAPTURED'
GROUP BY order_id;
~~~

One row per order, multiple metrics in columns.

You can join this CTE to `sales_order` without introducing fan-out.

If using PostgreSQL's `FILTER (WHERE ...)` or DBMS-specific syntax, you need a dialect adapter; `CASE WHEN` is generally more portable.

## 21. What Window Functions Can and Cannot Help With

Window functions compute over existing rows, but **they do not reduce row counts**.

For example:

~~~sql
SELECT
    o.order_id,
    o.order_total,
    SUM(o.order_total) OVER (PARTITION BY o.order_id) AS repeated_total
FROM sales_order o
JOIN sales_order_line l
    ON l.order_id = o.order_id;
~~~

For an order with two lines, `order_total` still appears on two rows. The partitioned window `SUM` even doubles it on each row. Summing `repeated_total` afterward compounds the error.

### 21.1. ROW_NUMBER to Pick a Single Representative

You can use `ROW_NUMBER` to number rows per order and pick `rn=1` before summing header totals, but be very careful:
- Partitioning and ordering must be deterministic.
- No other child table may multiply rows after that step.
- Header-grain and line-grain metrics must remain clearly separated.
- This does not replace clean, readable pre-aggregation.

### 21.2. Window Functions for Running Totals

Window functions shine once you already have one row per day or per customer:

~~~sql
WITH daily_revenue AS (
    SELECT business_date, currency_code, SUM(net_revenue) AS revenue
    FROM order_revenue_by_order
    GROUP BY business_date, currency_code
)
SELECT
    business_date,
    currency_code,
    revenue,
    SUM(revenue) OVER (
        PARTITION BY currency_code
        ORDER BY business_date
        ROWS BETWEEN UNBOUNDED PRECEDING AND CURRENT ROW
    ) AS running_revenue
FROM daily_revenue;
~~~

Here the window runs at the already-correct day/currency grain, not over a raw multi-child join.

## 22. Multiple Currencies: Do Not Add VND and USD

If a table contains multiple currencies, `GROUP BY currency_code`:

~~~sql
SELECT currency_code, SUM(order_total)
FROM sales_order
WHERE order_status = 'COMPLETED'
GROUP BY currency_code;
~~~

Never sum values in different currencies into a meaningless combined total.

If currency conversion is required:
- Store the exchange rate.
- Lock down the rate source.
- Fix the effective timestamp (order time, invoice time, recognition date).
- Fix the base currency.
- Fix rounding rules.
- Define which rate applies when a refund occurs on a different day from the sale.
- Store `amount_original`, `currency_original`, and `amount_reporting`/base currency if auditing is required.

Never join an exchange-rate table with multiple rows per day onto orders without selecting exactly one rate; matching multiple rates per order creates fan-out again.

## 23. Reports Combining Header Totals and Product Rows

A tricky requirement: display `order_total` on every product row, and then `SUM` `order_total` at the bottom of the report.

If an order has 3 products, `order_total` appears 3 times. There are three options:

1. Keep line-level reports strictly to line metrics; put order-level totals in a separate report.
2. Allocate `order_total` across lines using an explicit rule, such as line net share, so the allocated parts sum to `order_total`.
3. Display `order_total` repeated on lines, clearly labeled as an informational repeated value that must not be summed at the report layer.

You cannot both repeat the unallocated header total on every product line and sum that column as the order total.

### 23.1. Proportional Allocation Example

Order 100:
- Line P-A net 54,000.
- Line P-B net 36,000.
- Merchandise net 90,000.
- Order total 104,000.

If allocating `order_total` proportionally by line net:
- P-A: 104,000 × 54,000/90,000 = 62,400.
- P-B: 104,000 × 36,000/90,000 = 41,600.

Total = 104,000.

This is a reporting allocation—it does not mean P-A actually generated 62,400 in merchandise revenue, as the difference includes tax/shipping. Name the metric clearly as “allocated order total”.

### 23.2. Rounding Remainder

When allocating across lines with fractional remainders, per-line rounding can cause the sum to drift slightly. Assign the remainder to a specific line under a deterministic rule and verify that allocated sums equal the source total.

## 24. Reconciling Header Totals with Line Totals

An important check is finding orders whose header subtotal disagrees with their line items.

~~~sql
WITH line_totals AS (
    SELECT
        order_id,
        SUM(quantity * unit_price) AS gross_from_lines,
        SUM(line_discount) AS discount_from_lines,
        SUM(quantity * unit_price - line_discount) AS net_from_lines,
        COUNT(*) AS line_count
    FROM sales_order_line
    GROUP BY order_id
)
SELECT
    o.order_id,
    o.subtotal_gross,
    o.discount_total,
    COALESCE(lt.gross_from_lines, 0) AS gross_from_lines,
    COALESCE(lt.discount_from_lines, 0) AS discount_from_lines,
    COALESCE(lt.net_from_lines, 0) AS net_from_lines,
    COALESCE(lt.line_count, 0) AS line_count
FROM sales_order o
LEFT JOIN line_totals lt
    ON lt.order_id = o.order_id
WHERE o.subtotal_gross <> COALESCE(lt.gross_from_lines, 0)
   OR o.discount_total <> COALESCE(lt.discount_from_lines, 0);
~~~

If the schema allows NULLs in monetary fields, clarify whether NULL means unknown or zero before applying `COALESCE`. Never blindly treat NULL as 0 when data may be incomplete.

### 24.1. Valid Discrepancies

Headers may include:
- Unallocated order-level coupons.
- Rounding differences.
- Bundle discounts.
- Manual adjustments.
- Shipping/tax.
- Zero-priced promotional items.
- Point-in-time price snapshots.

Therefore, reconciliation queries must reflect the business contract; not every difference indicates a technical bug.

## 25. Reconciling Order Total with Payments

You can aggregate captured payments per order:

~~~sql
WITH payment_totals AS (
    SELECT
        order_id,
        SUM(CASE WHEN payment_status = 'CAPTURED'
                 THEN amount ELSE 0 END) AS captured_total
    FROM payment
    GROUP BY order_id
)
SELECT
    o.order_id,
    o.order_total,
    COALESCE(p.captured_total, 0) AS captured_total,
    o.order_total - COALESCE(p.captured_total, 0) AS balance_difference
FROM sales_order o
LEFT JOIN payment_totals p
    ON p.order_id = o.order_id
WHERE o.order_status = 'COMPLETED';
~~~

Differences can stem from:
- Underpayment.
- Overpayment.
- Store credit/gift cards.
- Partial captures.
- Pending payments.
- Chargebacks/voids.
- Refunds recorded separately.

Never assume `order_total` always equals the sum of payment rows at every point in time.

## 26. Anti-Pattern: GROUP BY at the Wrong Grain

Example:

~~~sql
SELECT
    o.customer_id,
    o.order_id,
    SUM(o.order_total) AS total
FROM sales_order o
JOIN sales_order_line l ON l.order_id = o.order_id
GROUP BY o.customer_id, o.order_id;
~~~

Still wrong because `order_total` is duplicated per line item before `GROUP BY`. Grouping does not automatically eliminate duplicates.

Correct if you only need order totals:

~~~sql
SELECT customer_id, order_id, order_total
FROM sales_order;
~~~

Or aggregate at the order grain when grouping by customer:

~~~sql
SELECT customer_id, SUM(order_total)
FROM sales_order
WHERE order_status = 'COMPLETED'
GROUP BY customer_id;
~~~

### 26.1. Grouping by All Header Columns

`GROUP BY o.order_id, o.order_total, ...` still fails to fix `SUM` on header totals when joined to multi-row child tables; `SUM` still adds one copy per row inside each group.

If header fields are needed alongside aggregated child metrics, aggregate child tables first and then join.

## 27. Indexes and Performance

Pre-aggregation is not only correct—it often gives the query planner cleaner, structured datasets. Useful indexes depending on workload:

- `sales_order(order_status, recognized_at, currency_code)`.
- `sales_order_line(order_id)`.
- `sales_order_line(line_id)` as PK and `refund_line(line_id)` for lookups.
- `payment(order_id, payment_status)`.
- `refund(order_id, refund_status)`.
- `refund_line(refund_id, line_id)`.

Column order depends on filters, selectivity, joins, and DBMS. Do not create every index blindly just because it appears in an example.

### 27.1. Filter Before Aggregating

If a report covers orders in a specific period, filter qualifying order IDs first and then aggregate lines, payments, and refunds for those orders. This reduces scan volume on large tables.

One pattern:

~~~sql
WITH eligible_orders AS (
    SELECT order_id, customer_id, currency_code
    FROM sales_order
    WHERE order_status = 'COMPLETED'
      AND recognized_at >= :start_at
      AND recognized_at < :end_at
),
line_totals AS (
    SELECT
        l.order_id,
        SUM(l.quantity * l.unit_price - l.line_discount) AS line_net
    FROM sales_order_line l
    JOIN eligible_orders e ON e.order_id = l.order_id
    GROUP BY l.order_id
)
SELECT ...
~~~

CTEs do not necessarily materialize; the DBMS optimizer may inline or rewrite them. Read the execution plan rather than assuming a CTE is always a temporary table.

### 27.2. Inspecting EXPLAIN

Look for:
- Unintended full table scans.
- Inaccurate join cardinality estimates.
- Hash join or sort spills to disk.
- Aggregating huge row counts after fan-out.
- Appropriate index range scans.
- Partition pruning.
- Estimated vs. actual row counts.

Depending on your DBMS, use `EXPLAIN`, `EXPLAIN ANALYZE`, Actual Execution Plans, or equivalents. Test on production-like data volumes.

## 28. CTE or Derived Table?

Both approaches work for pre-aggregation.

CTE:

~~~sql
WITH line_totals AS (
    SELECT order_id, SUM(quantity * unit_price - line_discount) AS line_net
    FROM sales_order_line
    GROUP BY order_id
)
SELECT ...
~~~

Derived table:

~~~sql
SELECT ...
FROM sales_order o
LEFT JOIN (
    SELECT order_id,
           SUM(quantity * unit_price - line_discount) AS line_net
    FROM sales_order_line
    GROUP BY order_id
) lt
    ON lt.order_id = o.order_id;
~~~

Choose whichever makes the grain clearest to readers. CTEs help when aggregating multiple sources or reusing a subquery within the same statement. Derived tables are concise for a single aggregation.

## 29. Cross-DBMS Syntax

The CTE, `GROUP BY`, `SUM`, `CASE`, `EXISTS`, and `LEFT JOIN` examples in this lesson are widely supported across PostgreSQL, modern MySQL, SQL Server, Oracle, and modern SQLite. Keep in mind:

- MySQL requires a version supporting CTEs (8.0+).
- SQLite requires a runtime supporting CTEs/window features as used.
- Oracle may require `NUMBER`/`VARCHAR2` types and specific alias/CTE syntax rules.
- SQL Server uses `datetime2`/`decimal` and commonly prefixes schemas such as `dbo`.
- Identity/auto-increment DDL differs.
- Date bucketing functions differ.
- Parameter placeholders differ across JDBC/drivers; do not pass `:name` directly into `PreparedStatement` unless the driver supports named parameters.

### 29.1. Do Not Blindly Group by SELECT Aliases

Some DBMSs allow `GROUP BY` on SELECT aliases, while others restrict it or follow different scoping rules. For portability, repeat the expression or wrap it in a CTE/subquery first and group by the named column.

### 29.2. Booleans and Statuses

The examples use `order_status VARCHAR` for readability. If your DBMS/schema uses an ENUM, native boolean, or integer flag, adapt predicates to the real type; never compare strings against boolean or numeric columns.

## 30. Daily Reports: Filtering Exact Ranges and Timezones

When grouping revenue by day, define which date is meant:
- Order placement date.
- Completion date.
- Revenue recognition date.
- Payment capture date.
- Refund date.

Pick the timestamp column matching the metric. Compute start/end instants in the reporting timezone and filter with a half-open interval:

~~~sql
WHERE recognized_at >= :start_instant
  AND recognized_at < :end_instant
~~~

Never use `BETWEEN` with an end-of-day value like `23:59:59.999`, as column precisions vary and midnight boundaries risk double-counting.

If columns store timezone-less timestamps under a UTC convention, bind and read consistently in UTC. If columns carry timezone semantics, verify session timezone and driver behavior.

### 30.1. Grouping by Day

You can build an `order_revenue_by_order` CTE first, then group by an application-computed business date or a DBMS expression with an explicit timezone. Never let an implicit session timezone dictate reporting dates.

### 30.2. Refunds in a Subsequent Period

If an order is recognized in October and refunded in November:
- An October net lifetime revenue report may subtract the refund against the original order.
- A November adjustment report may record the refund in November.
- A cash report records it on the refund cash date.

This is an accounting policy decision; SQL simply implements the defined policy.

## 31. Edge Cases to Include in Test Fixtures

At a minimum, include:
1. Order with 1 line, 1 payment, 0 refunds.
2. Order with multiple lines, multiple payments, multiple refunds.
3. Order with lines but no payments yet.
4. Order with failed payment attempts plus one successful capture.
5. Cancelled order.
6. Fully refunded order.
7. Partially refunded order.
8. Order with shipping/tax refund but no merchandise refund.
9. Order with unallocated order-level discount.
10. Two orders with identical `order_total`.
11. Two lines with identical `line_net`.
12. Order missing lines due to dirty data.
13. Pending or rejected refunds.
14. Authorized, voided, or charged-back payments.
15. Orders in a different currency.
16. Orders right on reporting date boundaries.
17. One product appearing across multiple orders.
18. One order with multiple shipments, tags, or promotions.

Fixtures must state expected results for every metric, not merely verify that the query runs without error.

## 32. Debugging Workflow When Revenue Totals Spike Unexpectedly

When a report comes back doubled or worse:

**Step 1 — Check grain.** Count rows per `order_id` in each table.

~~~sql
SELECT order_id, COUNT(*) AS line_count
FROM sales_order_line
GROUP BY order_id;
~~~

Repeat for `payment`, `refund`, and `shipment`.

**Step 2 — Count after each JOIN.** Compare total rows and distinct `order_id` counts before and after every JOIN.

**Step 3 — Find high fan-out orders.** Inspect joined row counts grouped by `order_id`.

**Step 4 — Compute the multiplier.** For each order, compare joined rows against actual lines/payments/refunds.

**Step 5 — Reconcile each metric.** Compare line totals against headers, captured payments against the payment ledger, and refunds against the refund ledger.

**Step 6 — Decompose the query.** Aggregate each source at the proper grain before joining.

**Step 7 — Verify status, time, and currency.** Ensure identical metric definitions.

**Step 8 — Test with concurrency and production-like data.** Inspect execution plans rather than checking totals on a tiny sample alone.

### 32.1. Fan-Out Diagnostic Query

~~~sql
SELECT
    order_id,
    COUNT(*) AS joined_rows,
    COUNT(DISTINCT line_id) AS distinct_lines,
    COUNT(DISTINCT payment_id) AS distinct_payments
FROM joined_order_result
GROUP BY order_id;
~~~

`joined_order_result` is the suspect query's CTE or view. If `joined_rows` far exceeds each individual distinct child count, a Cartesian cross-product between child relationships is likely occurring.

## 33. Practice Exercises with Answers

These exercises build on the fixture in Section 5 and the metric defined earlier. When practicing on your own schema, write down the grain and expected totals explicitly.

### Exercise 1 — Header Grain

What does one row in `sales_order` represent?

<details>
<summary>Answer</summary>

One order. Therefore `order_total` is at the order grain; each `order_id` should contribute at most once to order-level sums.

</details>

### Exercise 2 — Line Grain

An order has 4 distinct products. How many rows exist in `sales_order_line`?

<details>
<summary>Answer</summary>

Four rows if each product is represented as one line; product quantity does not change the grain.

</details>

### Exercise 3 — Simple Fan-Out

An order has 3 lines and 2 payments. Joining both child tables on `order_id` produces how many combinations?

<details>
<summary>Answer</summary>

3 × 2 = 6 rows when both child sets contain those rows.

</details>

### Exercise 4 — Inflated Header Total

Order total is 100,000, with 3 lines and 2 payments. What is `SUM(order_total)` after a raw JOIN?

<details>
<summary>Answer</summary>

600,000 because the header value repeats 6 times. The true order-grain total is 100,000.

</details>

### Exercise 5 — Inflated Line Total

Total line net is 90,000, and the order has 2 payments. Joining lines with payments and summing line net returns what value?

<details>
<summary>Answer</summary>

180,000, because each line appears once per payment. The true line total is 90,000.

</details>

### Exercise 6 — COUNT DISTINCT

Does `COUNT(DISTINCT order_id)` fix an inflated `SUM(order_total)`?

<details>
<summary>Answer</summary>

No. `DISTINCT` applies only to that count expression; `SUM` still sees every row produced by the JOIN.

</details>

### Exercise 7 — SUM DISTINCT

Two distinct orders both have `order_total` 50,000. What does `SUM(DISTINCT order_total)` return?

<details>
<summary>Answer</summary>

50,000 instead of 100,000. It collapses equal values even though they belong to two separate orders.

</details>

### Exercise 8 — Sample Data

What is the net merchandise of Order 100 before refunds?

<details>
<summary>Answer</summary>

54,000 + 36,000 = 90,000.

</details>

### Exercise 9 — Overall Net Revenue

Two COMPLETED orders have line nets of 90,000 and 50,000; approved merchandise refund is 10,000. What is net merchandise revenue?

<details>
<summary>Answer</summary>

90,000 + 50,000 − 10,000 = 130,000.

</details>

### Exercise 10 — Order Total

What is the order total of the two completed orders in the fixture?

<details>
<summary>Answer</summary>

104,000 + 55,000 = 159,000.

</details>

### Exercise 11 — Net Cash

Captured payments are 159,000 and refunds are 10,000. What is net cash?

<details>
<summary>Answer</summary>

149,000. This is a cash metric, not net merchandise revenue.

</details>

### Exercise 12 — Cancelled Order

Order 102 has line net 20,000 but status `CANCELLED`. Is it included in the sample metric?

<details>
<summary>Answer</summary>

No, because the metric specifies `COMPLETED` orders only. Always filter by the proper business status.

</details>

### Exercise 13 — Pre-Aggregation

To join `payment` to `orders` while keeping one row per order, which key must you `GROUP BY`?

<details>
<summary>Answer</summary>

`order_id`, after filtering the desired payment statuses. The resulting CTE has at most one row per `order_id`.

</details>

### Exercise 14 — Wrong GROUP BY

Is a payment CTE with `GROUP BY order_id, payment_status` safe when joined solely on `order_id`?

<details>
<summary>Answer</summary>

Not necessarily. An order with multiple payment statuses will have multiple CTE rows, reintroducing fan-out. Filter statuses first or pivot/conditionally aggregate to one row per order.

</details>

### Exercise 15 — EXISTS

You only need to know whether an order has a shipment. Should you use `JOIN` or `EXISTS`?

<details>
<summary>Answer</summary>

`EXISTS`, because it tests existence without multiplying the order by its number of shipments.

</details>

### Exercise 16 — LEFT JOIN Filter

Why can `WHERE payment_status='CAPTURED'` after a `LEFT JOIN` drop unpaid orders?

<details>
<summary>Answer</summary>

For orders with no payments, `payment_status` is NULL; the `WHERE` predicate is not true, so those rows are filtered out. Move the filter into `ON` or pre-aggregate payments first.

</details>

### Exercise 17 — COALESCE

Does `COALESCE(NULL,0)` remove duplicate rows?

<details>
<summary>Answer</summary>

No. It only replaces NULL with 0.

</details>

### Exercise 18 — COUNT(*) After LEFT JOIN

Can an order with zero payments still produce `COUNT(*) = 1` after a `LEFT JOIN`?

<details>
<summary>Answer</summary>

Yes. `LEFT JOIN` retains the order row with NULL payment columns. Only `COUNT(payment_id)` ignores that NULL row.

</details>

### Exercise 19 — Product Revenue Before Refunds

P-A has line net 54,000 on a completed order and 20,000 on a cancelled order. What is product revenue under the sample metric before refunds?

<details>
<summary>Answer</summary>

54,000. The line from the `CANCELLED` order is excluded.

</details>

### Exercise 20 — Product Revenue After Refunds

A 10,000 refund is allocated to the P-A line. What is P-A's net revenue?

<details>
<summary>Answer</summary>

44,000.

</details>

### Exercise 21 — Unallocated Refunds

If only a refund header exists, can you accurately determine which product was refunded?

<details>
<summary>Answer</summary>

No, unless an allocation rule or `refund_line` mapping exists. You can still report refunds at the order or customer grain.

</details>

### Exercise 22 — Payment Attempts

An order has `AUTHORIZED` 100,000, `CAPTURED` 100,000, and `FAILED` 100,000. Can you sum all three to 300,000?

<details>
<summary>Answer</summary>

No. Sum only events matching the metric, such as successful captures; understand whether the payment table represents current states or an event ledger.

</details>

### Exercise 23 — Tax

Order total consists of 90,000 merchandise, 9,000 tax, and 5,000 shipping. What should the sample net merchandise revenue be before refunds?

<details>
<summary>Answer</summary>

90,000. Tax and shipping are excluded by the sample metric definition.

</details>

### Exercise 24 — Order-Level Discounts

If `discount_total` is stored only on the header and not allocated to lines, what should a product report do?

<details>
<summary>Answer</summary>

Apply a documented allocation rule, or report line gross/net before order discounts and subtract the discount at the order grain. Never subtract the discount twice.

</details>

### Exercise 25 — Currency

Can you add 100 USD and 2,000,000 VND into a single revenue figure?

<details>
<summary>Answer</summary>

No. Group by currency or convert using an exchange rate with an explicit source, effective timestamp, and rounding policy.

</details>

### Exercise 26 — Recognition Date

An order is placed on 31/12 but recognized on 02/01. Under recognition-date reporting, which date does it belong to?

<details>
<summary>Answer</summary>

02/01, because the metric uses `recognized_at`, not `ordered_at`.

</details>

### Exercise 27 — Refunds in a Later Period

A refund occurs in the month following the original order. Can you arbitrarily decide whether to deduct it from the original month or the refund month?

<details>
<summary>Answer</summary>

No. Follow accounting policy; revenue, adjustment, and cash reports may use different dates.

</details>

### Exercise 28 — Shipment Fan-Out

An order has 2 lines and 3 shipments. Joining raw lines with shipments yields how many rows?

<details>
<summary>Answer</summary>

6 rows when every line combines with every shipment via `order_id`.

</details>

### Exercise 29 — Multiple Child Tables

An order has 2 lines, 2 payments, and 3 tags. How many rows result from joining all three?

<details>
<summary>Answer</summary>

2 × 2 × 3 = 12 rows when the relationships are independent on `order_id`.

</details>

### Exercise 30 — CTE Grain

What is the grain of CTE `line_totals` with `GROUP BY order_id`?

<details>
<summary>Answer</summary>

One row per `order_id` that has at least one line. When LEFT JOINed to orders, an order with no lines receives NULL from the CTE.

</details>

### Exercise 31 — Window Functions

Does `SUM(order_total) OVER(PARTITION BY order_id)` after joining lines fix fan-out by itself?

<details>
<summary>Answer</summary>

No. Window functions do not reduce row counts; they evaluate over the already-multiplied rows.

</details>

### Exercise 32 — Header and Product Rows

An `order_total` of 100,000 appears on three product lines. Can you sum the `order_total` column in a line-level report?

<details>
<summary>Answer</summary>

No. It is repeated three times. Split the reports or allocate the order total under controlled rules.

</details>

### Exercise 33 — Allocation

Line A represents 60% of net merchandise and Line B 40%; order total is 100,000. What is the proportional allocation?

<details>
<summary>Answer</summary>

A = 60,000; B = 40,000. Allocated total equals 100,000. This is allocated order total, not line merchandise revenue.

</details>

### Exercise 34 — Allocation Rounding

When allocating across rows with fractional cents/units, can the sum drift due to rounding?

<details>
<summary>Answer</summary>

Yes. Define a remainder-handling rule and verify the allocated sum matches the source total.

</details>

### Exercise 35 — Header-Line Reconciliation

Why compare `subtotal_gross` against `SUM(quantity*unit_price)`?

<details>
<summary>Answer</summary>

To catch missing/duplicate lines, price snapshot differences, unallocated discounts/coupons, or rounding. Understand business rules before concluding there is a bug.

</details>

### Exercise 36 — Grouping by Header

Does `GROUP BY order_id, order_total` after joining lines make `order_total` get summed only once?

<details>
<summary>Answer</summary>

No. `SUM` still adds one copy per line inside each group. Pre-aggregate lines first or skip the JOIN.

</details>

### Exercise 37 — Payment Filter

If you only need total `order_total` for orders with a `CAPTURED` payment, should you use `EXISTS` or join raw payments?

<details>
<summary>Answer</summary>

`EXISTS` to check for a capture without multiplying orders by payment count.

</details>

### Exercise 38 — Index

Which index typically helps when aggregating lines by `order_id`?

<details>
<summary>Answer</summary>

An index on `sales_order_line(order_id)`, in addition to the line primary key. Inspect query plans and workloads before finalizing.

</details>

### Exercise 39 — Date Queries

Why is filtering `recognized_at` with `>= start` and `< end` better than `BETWEEN` with end-of-day?

<details>
<summary>Answer</summary>

No need to guess sub-second precision, no double-counting at midnight, and friendly to index range scans.

</details>

### Exercise 40 — NULL Monetary Fields

Does a NULL subtotal always mean the subtotal is 0?

<details>
<summary>Answer</summary>

No. NULL can mean uncomputed or unknown. Only `COALESCE` to 0 when the contract specifies missing amounts are zero.

</details>

### Exercise 41 — Partial Payment

Order total is 100,000, while captured payment is 60,000. Must merchandise revenue always be recognized as 60,000?

<details>
<summary>Answer</summary>

Not by default. Revenue recognition and cash collection are distinct metrics; accounting policy dictates recognition.

</details>

### Exercise 42 — Pending Refunds

Is a 10,000 `PENDING` refund deducted from the sample net revenue?

<details>
<summary>Answer</summary>

No. The sample metric deducts only `APPROVED` refunds. Requested refunds can be tracked as a separate metric.

</details>

### Exercise 43 — DISTINCT Order IDs

When is `SELECT DISTINCT order_id` from a child table reasonable?

<details>
<summary>Answer</summary>

When constructing a unique key set of qualifying orders to join back to headers or filter before summing order-level measures.

</details>

### Exercise 44 — Test Fixture

Why include two orders with identical `order_total` in a fixture?

<details>
<summary>Answer</summary>

To catch the buggy `SUM(DISTINCT order_total)` workaround, which merges identical amounts from two separate orders.

</details>

### Exercise 45 — Synthesis

Outline a strategy to report net merchandise revenue by customer when both lines and refunds exist.

<details>
<summary>Answer</summary>

1. Filter orders by status and recognition period.
2. Aggregate line net to one row per order.
3. Aggregate approved merchandise refunds per order (or refund lines).
4. Join both `1:0..1` CTEs onto order headers.
5. Compute net revenue at the order grain.
6. `GROUP BY customer_id` and `currency_code`.
7. Reconcile the report total against total line net minus refunds for the same set of orders.

</details>

## 34. Pre-Release Checklist for Revenue Reports

- [ ] Clearly define the metric: merchandise, order total, cash, or recognized revenue.
- [ ] Identify the grain of every source table.
- [ ] Identify the grain of the output.
- [ ] Verify the cardinality of every JOIN.
- [ ] Never join multiple raw one-to-many tables and sum measures directly.
- [ ] Pre-aggregate each child table to the right grain before joining.
- [ ] Use `EXISTS` when only testing existence.
- [ ] Never use `COUNT(DISTINCT)` to pretend `SUM` is fixed.
- [ ] Never use `SUM(DISTINCT amount)` to remove duplicates.
- [ ] Filter proper order, payment, and refund statuses.
- [ ] Distinguish `ordered_at`, `recognized_at`, `captured_at`, and `refunded_at`.
- [ ] Verify whether discounts are already allocated or order-level.
- [ ] Separate tax and shipping from merchandise per metric definition.
- [ ] Group by currency or convert under an explicit policy.
- [ ] Handle NULLs according to contract.
- [ ] Reconcile headers against line totals.
- [ ] Reconcile payments and refunds against their ledgers.
- [ ] Include fixtures with 1:N, N:M, duplicate amounts, and missing child rows.
- [ ] Test orders with multiple lines × payments × refunds.
- [ ] Test partial, full, pending, and rejected refunds.
- [ ] Test multiple shipments, tags, and promotions.
- [ ] Test date/timezone boundaries when grouping by date.
- [ ] Inspect execution plans and indexes.
- [ ] Run against production-like DBMS/driver and data volumes.

## 35. Key Takeaways to Remember

1. **JOINs can multiply rows before SUM.** The SQL still executes cleanly, yet the monetary totals are wrong.
2. Always identify the **grain**: whether a row represents an order, a line item, a payment, or a refund.
3. For an order with L lines, P payments, and R refunds, raw JOINs can produce L×P×R combinations.
4. Header measures like `order_total` must be summed at the order grain, once per order.
5. Line measures must be summed at the line grain; never join raw payments that repeat lines.
6. Payments and refunds are independent one-to-many sources; aggregate each separately.
7. **Pre-aggregating to one row per order before joining** is the foundational, easily verifiable pattern.
8. `COUNT(DISTINCT order_id)` fixes only order counts, not duplicated `SUM`s.
9. `SUM(DISTINCT order_total)` fails whenever two distinct orders share the same total.
10. `SELECT DISTINCT` after a JOIN is no substitute for fixing the grain.
11. `EXISTS` is ideal when you only need to check if child rows exist.
12. `LEFT JOIN` retains parent rows without children; filtering in `WHERE` can accidentally drop them.
13. `COALESCE` handles NULLs, not fan-out.
14. Merchandise revenue, order total, captured cash, refunds, and net cash are distinct metrics.
15. Discounts, taxes, shipping, and refunds need explicit allocation/recognition rules; avoid subtracting or adding twice.
16. Reporting refunds by product requires line-level refund mappings or an allocation policy.
17. Never sum different currencies without converting under an exchange-rate policy.
18. Using recognition date vs. order date depends on the metric; refunds may belong to another period.
19. Window functions do not reduce row counts and cannot cure fan-out.
20. Header-line and payment-refund reconciliations catch mismatched data.
21. Build fixtures with multiple lines, payments, refunds, and tied order amounts to expose bugs.
22. Inspect execution plans and indexes once logic is verified.
23. Always ask: **“What does each row in the result represent, and at what grain is each monetary amount counted exactly once?”**

### Recommended References

- **PostgreSQL Documentation:** Table Expressions; Joins; Aggregate Functions; WITH Queries; EXISTS; Window Functions; EXPLAIN.
- **MySQL Reference Manual:** JOIN; Aggregate Functions; Common Table Expressions; Subqueries with EXISTS; EXPLAIN; DECIMAL.
- **Microsoft Learn — SQL Server:** FROM/JOIN; GROUP BY; Aggregate Functions; Common Table Expressions; EXISTS; Execution Plans; decimal and numeric.
- **Oracle Database SQL Language Reference:** SELECT; Joins; GROUP BY; Aggregate Functions; Subquery Factoring; EXISTS; Analytic Functions.
- **SQLite Documentation:** SELECT; Aggregate Functions; WITH Clause; EXPLAIN QUERY PLAN; Datatypes.
- **JDBC/Java Documentation:** PreparedStatement; BigDecimal; temporal binding and transaction handling.
- **Dimensional modeling references:** Fact table grain, additive/semi-additive measures, bridge tables and allocation rules.

**Final takeaway:** To build accurate revenue reports, define the metric and grain first, aggregate every child table to the right grain, and only then JOIN. Do not patch fan-out with DISTINCT. Validate with fixtures containing multiple line items, multiple payments, refunds, and orders with identical amounts; only when every monetary amount is counted exactly once per business definition can you trust the report.
