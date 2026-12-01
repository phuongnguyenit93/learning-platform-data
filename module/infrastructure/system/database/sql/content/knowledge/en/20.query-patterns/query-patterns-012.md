# Customer Cohort Analysis and Retention Rates

## 1. The Problem: Beyond Counting Customers Who Bought Twice

A store has thousands of customers. The analytics team wants to know:

- Among customers who have purchased, **how many make a second purchase**?
- Do customers whose **first purchase was in January** come back to buy in February, March, or April?
- What percentage of customers place a second order **within 30 days of their first purchase**?
- In this month, are buyers **new customers** or **returning customers from prior months**?
- Are newer customer cohorts actually improving over time, or have older cohorts simply been observed longer?

These questions look similar, yet **they do not share the same metric definition**. A customer placing two orders on the same day qualifies as a **repeat customer** under “at least two orders,” yet does not necessarily count as **retained in the following month**. A customer whose first purchase happened just three days ago has not had a full 30-day observation window; putting them in the 30-day denominator artificially depresses the rate.

In SQL, solutions typically combine:

- `GROUP BY` to aggregate to **one row per customer** or **one row per cohort**.
- `MIN` or `ROW_NUMBER` to identify the **first purchase**.
- `DATE_TRUNC`/date functions to build weekly, monthly, or quarterly cohorts.
- `COUNT(DISTINCT customer_id)` to count **unique customers**, avoiding inflation from customers with multiple orders.
- `JOIN`/CTEs to align activity months with each customer's initial cohort month.
- `EXISTS` or window functions to detect the **second purchase**.
- Fixed observation windows to compare cohorts fairly.

This lesson implements a complete customer analytics pattern in **PostgreSQL**: starting from sample data with order statuses, moving to a cohort retention table, overall repeat customer rate, 30-day repurchase rate, new vs. returning customer classification, and practical production considerations.

---

## 2. Distinguishing Foundational Terms

| Concept | Meaning | Example |
| --- | --- | --- |
| **Customer** | A unique customer under a unified identifier | `customer_id = 1` |
| **First purchase** | A customer's **first valid purchase order** | Customer 1 buys on 01/05 |
| **Cohort** | A group of customers sharing a starting time or event | First-purchase cohort 01/2026 |
| **Repeat customer** | A customer with at least **two valid purchase orders** under the chosen definition | One customer orders on 01/05 and 01/20 |
| **Repeat customer rate** | Repeat customers / eligible customer base | 7 repeat customers / 10 paying customers |
| **Month M1 retention** | Within cohort M0, share of customers with valid activity in the **next calendar month** | First purchase in Jan, also buys in Feb |
| **30-day repurchase rate** | Share of customers placing a **subsequent order within 30 days** after first purchase, among customers with sufficient observation time | Second order 15 days later |
| **New customer in month T** | Customer whose **first valid purchase** falls in month T | First purchase on 03/10 |
| **Returning customer in month T** | Customer active in month T whose first purchase occurred **before month T** | First purchase in Jan, buys again in Mar |
| **Observation window** | Time span of data permitted when computing metrics | Through 2026-06-30 |
| **Right censoring** | Insufficient future time observed for the required period | June cohort cannot yet be observed in July |

**Terminology note:** In product analytics, “retention” is sometimes measured by **logins**, **app opens**, **orders placed**, **paid orders**, or another event. This lesson defines **activity = generating at least one valid `PAID` order**. Changing the activity event requires changing both the source filter and how metric names are interpreted.

## 3. Lock Down Definitions Before Writing SQL

A trustworthy report must answer at least six questions:

1. **Which orders are valid?** Here, only `order_status = 'PAID'` counts. `CANCELLED` and `REFUNDED` orders do not count as valid purchases.
2. **What is the customer unit?** One consistent `customer_id`, not email addresses or login counts.
3. **What event starts a cohort?** Here, the **first `PAID` purchase timestamp**, not account sign-up date.
4. **How is a month defined?** Calendar months in the business time zone. Main examples use a `TIMESTAMP` column normalized to one shared time zone.
5. **What is the as-of cutoff date?** Fix **`2026-06-30`** so every table in this lesson is reproducible regardless of when you run it.
6. **Are insufficiently observed customers included?** For the 30-day metric, count only customers who have reached at least **30 days since their first purchase**.

Never write SQL first and invent metric names afterward. Metric names, numerators, denominators, cutoff dates, and validity rules must be **agreed upfront**.

### 3.1. Data Flow Diagram

```mermaid
flowchart TD
    A["Raw orders"] --> B["Filter PAID and cutoff date"]
    B --> C["Valid purchase orders"]
    C --> D["First purchase per customer_id"]
    D --> E["Assign cohort by first purchase month"]
    C --> F["Customer activity by month"]
    E --> G["Cohort size"]
    E --> H["Join activity with cohort"]
    F --> H
    H --> I["Retention M0, M1, M2..."]
    C --> J["Valid orders per customer"]
    J --> K["Repeat customer rate"]
    D --> L["Check next purchase within 30 days"]
    C --> L
    L --> M["30-day repurchase rate"]
```

Each branch answers a **different question**. Do not collapse all three final branches into one generic metric.

---

## 4. Sample Dataset: 11 Customers, Diverse Purchase Cadences

Create two tables in PostgreSQL.

```sql
CREATE TABLE cohort_customers (
    customer_id INTEGER PRIMARY KEY,
    customer_name VARCHAR(80) NOT NULL,
    signed_up_on DATE NOT NULL
);

CREATE TABLE cohort_orders (
    order_id INTEGER PRIMARY KEY,
    customer_id INTEGER NOT NULL
        REFERENCES cohort_customers(customer_id),
    ordered_at TIMESTAMP NOT NULL,
    amount NUMERIC(12, 2) NOT NULL CHECK (amount >= 0),
    order_status VARCHAR(20) NOT NULL
);
```

Insert customers:

```sql
INSERT INTO cohort_customers
    (customer_id, customer_name, signed_up_on)
VALUES
    ( 1, 'An',    '2025-12-10'),
    ( 2, 'Bình',  '2026-01-10'),
    ( 3, 'Chi',   '2026-01-20'),
    ( 4, 'Dung',  '2026-01-30'),
    ( 5, 'Em',    '2026-02-01'),
    ( 6, 'Giang', '2026-02-11'),
    ( 7, 'Hòa',   '2026-03-01'),
    ( 8, 'Ích',   '2026-03-12'),
    ( 9, 'Khoa',  '2026-04-10'),
    (10, 'Lan',   '2026-04-12'),
    (11, 'Minh',  '2026-06-05');
```

Insert orders (`order_id` is strictly an identifier; **do not infer purchase dates from order IDs**):

```sql
INSERT INTO cohort_orders
    (order_id, customer_id, ordered_at, amount, order_status)
VALUES
    -- Customer 1: repeats within Jan; returns in Feb and Apr.
    ( 101,  1, '2026-01-05 09:00:00', 100, 'PAID'),
    ( 102,  1, '2026-01-20 10:00:00',  60, 'PAID'),
    ( 103,  1, '2026-02-10 11:00:00',  80, 'PAID'),
    ( 104,  1, '2026-04-03 12:00:00',  50, 'PAID'),

    -- Customer 2: second purchase after more than 30 days.
    ( 201,  2, '2026-01-20 09:00:00', 200, 'PAID'),
    ( 202,  2, '2026-02-22 14:00:00',  50, 'PAID'),
    ( 203,  2, '2026-03-11 15:00:00',  60, 'PAID'),

    -- Customer 3: only one PAID order;
    -- REFUNDED order does not count as returning.
    ( 301,  3, '2026-01-31 16:00:00',  80, 'PAID'),
    ( 302,  3, '2026-02-15 09:00:00',  20, 'REFUNDED'),

    -- Customer 4: two orders in Feb, one order in Apr.
    ( 401,  4, '2026-02-02 08:00:00', 120, 'PAID'),
    ( 402,  4, '2026-02-15 18:00:00',  30, 'PAID'),
    ( 403,  4, '2026-04-01 12:00:00',  90, 'PAID'),

    -- Customer 5: buys end of Feb then start of Mar;
    -- returns again in May.
    ( 501,  5, '2026-02-28 10:00:00', 150, 'PAID'),
    ( 502,  5, '2026-03-02 10:00:00', 100, 'PAID'),
    ( 503,  5, '2026-05-10 10:00:00',  70, 'PAID'),

    -- Customer 6: two orders at same timestamp and one later,
    -- yet all within the first month.
    ( 601,  6, '2026-03-10 09:00:00', 200, 'PAID'),
    ( 602,  6, '2026-03-10 09:00:00',  50, 'PAID'),
    ( 603,  6, '2026-03-17 12:00:00',  50, 'PAID'),

    -- Customer 7: Mar then returns in Apr.
    ( 701,  7, '2026-03-28 08:00:00',  90, 'PAID'),
    ( 702,  7, '2026-04-20 13:00:00', 110, 'PAID'),

    -- Customer 8: one PAID order and one cancelled order.
    ( 801,  8, '2026-04-10 10:00:00',  75, 'PAID'),
    ( 802,  8, '2026-05-14 09:00:00',  25, 'CANCELLED'),

    -- Customer 9: next purchase after 31 days.
    ( 901,  9, '2026-05-05 09:00:00',  60, 'PAID'),
    ( 902,  9, '2026-06-05 09:00:00',  90, 'PAID'),

    -- Customer 10: no PAID orders yet.
    (1001, 10, '2026-04-16 08:00:00',  40, 'CANCELLED'),

    -- Customer 11: June cohort is still very recent
    -- at cutoff 2026-06-30.
    (1101, 11, '2026-06-20 10:00:00',  45, 'PAID');
```

### 4.1. Key Cases

| Customer | First `PAID` Purchase | Activity Timeline | Validation Purpose |
| --- | --- | --- | --- |
| 1 — An | 01/05 | Jan, Jan, Feb, Apr | Repeats in M0 **and** retained in M1/M3 |
| 2 — Bình | 01/20 | Jan, Feb, Mar | Retained at M1, yet second order is **33 days** later |
| 3 — Chi | 01/31 | One `PAID`; one `REFUNDED` | Not a repeat customer by our definition |
| 4 — Dung | 02/02 | Two in Feb, returns Apr | Repeat customer, yet **M1 retention = 0** |
| 5 — Em | 02/28 | Feb, Mar, May | Second order only 2 days later despite crossing month boundary |
| 6 — Giang | 03/10 | Three orders all in Mar | Repeat customer, yet **not retained at M1** |
| 7 — Hòa | 03/28 | Mar, Apr | Retained at M1, within 30 days |
| 8 — Ích | 04/10 | One `PAID`, one `CANCELLED` | Does not count as returning since order was cancelled |
| 9 — Khoa | 05/05 | May, Jun | Repeat customer, yet **31 days** apart |
| 10 — Lan | None | Only `CANCELLED` | Not part of purchase cohorts |
| 11 — Minh | 06/20 | One `PAID` | Under 30 days observed as of 06/30 |

### 4.2. Cutoff Date Used Throughout the Lesson

Define the convention:

```sql
WITH params AS (
    SELECT DATE '2026-06-30' AS as_of_date
)
SELECT as_of_date
FROM params;
```

When filtering a `TIMESTAMP` column `ordered_at` to include **all of June 30**, use a half-open interval:

```sql
ordered_at < TIMESTAMP '2026-07-01 00:00:00'
```

Do not write:

```sql
ordered_at <= TIMESTAMP '2026-06-30 00:00:00'
```

because the latter includes only midnight at the start of June 30, dropping orders placed during the rest of the day.

---

## 5. Step One: Build the Valid Orders Source

Every downstream metric must apply the **same valid-order filter**. This prevents computing cohorts from `PAID` orders while counting retention from `CANCELLED` orders too.

```sql
WITH params AS (
    SELECT DATE '2026-06-30' AS as_of_date
),
paid_orders AS (
    SELECT
        o.order_id,
        o.customer_id,
        o.ordered_at,
        o.amount
    FROM cohort_orders AS o
    CROSS JOIN params AS p
    WHERE o.order_status = 'PAID'
      AND o.ordered_at < p.as_of_date + INTERVAL '1 day'
)
SELECT
    COUNT(*) AS paid_order_count,
    COUNT(DISTINCT customer_id) AS paying_customers,
    SUM(amount) AS paid_amount
FROM paid_orders;
```

Result on the sample dataset:

| paid_order_count | paying_customers | paid_amount |
| ---: | ---: | ---: |
| 23 | 10 | 2010 |

Explanation:

- The raw table has **26** order rows, of which only **23** are `PAID`.
- **11 customers registered**, yet only **10 customers made a `PAID` purchase**.
- Customer 10 has one `CANCELLED` order and is excluded from paying customers.
- Total revenue `2010` sums `amount` across `PAID` orders.

**Business note:** Real systems must handle **partial** refunds, chargebacks, uncompleted checkouts, failed payments, or split orders. The `PAID`-only rule here is a simplification for learning SQL. If a system supports partial refunds, dropping every `REFUNDED` order may misstate *net revenue*; you would instead need a monetary-event model and explicit net-revenue definitions.

## 6. Choosing the Right Unit of Analysis: Customer Grain

**Grain** is the entity that **one output row** represents.

| Grain | One Row Represents | Used For |
| --- | --- | --- |
| Order grain | One unique order (`order_id`) | Purchase sequence, order counts, order revenue |
| Customer grain | One unique customer (`customer_id`) | Repeat customer rate |
| Customer-month grain | One customer in one month | Retention, new vs. returning buyers |
| Cohort-month grain | One cohort at a month offset from first purchase | Retention matrix |
| Cohort grain | One cohort | Cohort size and cohort repeat rate |

Using `COUNT(*)` at **order grain** to compute **customer** rates gives multi-order customers more weight than one-time buyers. This is the single most common bug in customer behavior analytics.

### 6.1. Checking Order Counts per Customer

```sql
SELECT
    o.customer_id,
    COUNT(*) AS paid_order_count,
    SUM(o.amount) AS total_paid_amount
FROM cohort_orders AS o
WHERE o.order_status = 'PAID'
  AND o.ordered_at < TIMESTAMP '2026-07-01'
GROUP BY o.customer_id
ORDER BY o.customer_id;
```

Result:

| customer_id | paid_order_count | total_paid_amount |
| ---: | ---: | ---: |
| 1 | 4 | 290 |
| 2 | 3 | 310 |
| 3 | 1 | 80 |
| 4 | 3 | 240 |
| 5 | 3 | 320 |
| 6 | 3 | 300 |
| 7 | 2 | 200 |
| 8 | 1 | 75 |
| 9 | 2 | 150 |
| 11 | 1 | 45 |

This is **one row per purchasing customer**. Customer 10 does not appear because they have zero `PAID` orders.

---

## 7. Finding the First Purchase with MIN

To assign cohorts by first purchase, compute `first_paid_at` per `customer_id`:

```sql
WITH paid_orders AS (
    SELECT customer_id, ordered_at
    FROM cohort_orders
    WHERE order_status = 'PAID'
      AND ordered_at < TIMESTAMP '2026-07-01'
)
SELECT
    customer_id,
    MIN(ordered_at) AS first_paid_at,
    DATE_TRUNC('month', MIN(ordered_at))::date AS cohort_month
FROM paid_orders
GROUP BY customer_id
ORDER BY customer_id;
```

Result:

| customer_id | first_paid_at | cohort_month |
| ---: | --- | --- |
| 1 | 2026-01-05 09:00 | 2026-01-01 |
| 2 | 2026-01-20 09:00 | 2026-01-01 |
| 3 | 2026-01-31 16:00 | 2026-01-01 |
| 4 | 2026-02-02 08:00 | 2026-02-01 |
| 5 | 2026-02-28 10:00 | 2026-02-01 |
| 6 | 2026-03-10 09:00 | 2026-03-01 |
| 7 | 2026-03-28 08:00 | 2026-03-01 |
| 8 | 2026-04-10 10:00 | 2026-04-01 |
| 9 | 2026-05-05 09:00 | 2026-05-01 |
| 11 | 2026-06-20 10:00 | 2026-06-01 |

**`MIN(ordered_at)` identifies the first timestamp**, not necessarily a unique first `order_id` if two orders share the exact same timestamp.

### 7.1. When You Need Exactly One “First Order” Row

Use `ROW_NUMBER` with a deterministic tie-breaker key:

```sql
WITH paid_orders AS (
    SELECT
        order_id,
        customer_id,
        ordered_at,
        amount
    FROM cohort_orders
    WHERE order_status = 'PAID'
      AND ordered_at < TIMESTAMP '2026-07-01'
),
numbered AS (
    SELECT
        order_id,
        customer_id,
        ordered_at,
        amount,
        ROW_NUMBER() OVER (
            PARTITION BY customer_id
            ORDER BY ordered_at ASC, order_id ASC
        ) AS purchase_sequence
    FROM paid_orders
)
SELECT
    customer_id,
    order_id AS first_order_id,
    ordered_at AS first_paid_at,
    amount AS first_order_amount
FROM numbered
WHERE purchase_sequence = 1
ORDER BY customer_id;
```

For customer 6, orders `601` and `602` share the **exact same timestamp**, so `order_id ASC` consistently picks `601` as the first order.

### 7.2. Why Not Use MIN(order_id) to Find the First Purchase Date?

Order IDs can come from distributed generators or backfilled imports. There is no guarantee a smaller `order_id` has an earlier `ordered_at`. Always order by the **defined business timestamp** first, using the unique ID only as a tie-breaker.

---

## 8. Assigning Customers to Cohorts

First-purchase monthly cohorts:

```sql
WITH first_purchases AS (
    SELECT
        customer_id,
        DATE_TRUNC('month', MIN(ordered_at))::date AS cohort_month
    FROM cohort_orders
    WHERE order_status = 'PAID'
      AND ordered_at < TIMESTAMP '2026-07-01'
    GROUP BY customer_id
)
SELECT
    cohort_month,
    COUNT(*) AS cohort_size
FROM first_purchases
GROUP BY cohort_month
ORDER BY cohort_month;
```

Result:

| cohort_month | cohort_size |
| --- | ---: |
| 2026-01-01 | 3 |
| 2026-02-01 | 2 |
| 2026-03-01 | 2 |
| 2026-04-01 | 1 |
| 2026-05-01 | 1 |
| 2026-06-01 | 1 |

**Cohort size** is the number of customers **whose first purchase occurred in that month**, not total orders placed in that month.

### 8.1. Sign-Up Cohort Differs from First-Purchase Cohort

If you take:

```sql
DATE_TRUNC('month', signed_up_on)::date
```

from `cohort_customers`, you are analyzing a **registration cohort**. It includes customer 10, who has never placed a valid purchase.

If you take:

```sql
DATE_TRUNC('month', MIN(ordered_at))::date
```

from `PAID` orders, you have a **purchase cohort**—only paying customers. Retention curves under these two definitions **cannot be compared directly** because both denominators and start events differ.

**Ask upfront:** Does “customer cohort” mean grouped by **sign-up date**, **first purchase date**, **acquisition channel**, **campaign**, or **value tier**? This lesson uses monthly purchase cohorts.

## 9. Attaching Each Order to Its Customer's Cohort

Cohorts are computed at customer grain, then joined back to each order to see when subsequent activity occurred.

```sql
WITH paid_orders AS (
    SELECT
        order_id,
        customer_id,
        ordered_at,
        amount
    FROM cohort_orders
    WHERE order_status = 'PAID'
      AND ordered_at < TIMESTAMP '2026-07-01'
),
first_purchases AS (
    SELECT
        customer_id,
        DATE_TRUNC('month', MIN(ordered_at))::date AS cohort_month
    FROM paid_orders
    GROUP BY customer_id
)
SELECT
    o.order_id,
    o.customer_id,
    f.cohort_month,
    DATE_TRUNC('month', o.ordered_at)::date AS activity_month,
    o.amount
FROM paid_orders AS o
JOIN first_purchases AS f
    ON f.customer_id = o.customer_id
ORDER BY o.customer_id, o.ordered_at, o.order_id;
```

Key rows:

| customer_id | order_id | cohort_month | activity_month | amount |
| ---: | ---: | --- | --- | ---: |
| 1 | 101 | 2026-01-01 | 2026-01-01 | 100 |
| 1 | 102 | 2026-01-01 | 2026-01-01 | 60 |
| 1 | 103 | 2026-01-01 | 2026-02-01 | 80 |
| 1 | 104 | 2026-01-01 | 2026-04-01 | 50 |
| 4 | 401 | 2026-02-01 | 2026-02-01 | 120 |
| 4 | 402 | 2026-02-01 | 2026-02-01 | 30 |
| 4 | 403 | 2026-02-01 | 2026-04-01 | 90 |
| 6 | 601 | 2026-03-01 | 2026-03-01 | 200 |
| 6 | 602 | 2026-03-01 | 2026-03-01 | 50 |

One customer can have **multiple rows in the same `activity_month`**. Those rows are needed for **order counts** or **revenue**, yet when measuring customer retention you must **count unique customers**.

---

## 10. Building Customer-Months: At Most One Active Entry per Customer per Month

This step prevents retention percentages from being inflated by order volume.

```sql
WITH paid_orders AS (
    SELECT
        customer_id,
        ordered_at
    FROM cohort_orders
    WHERE order_status = 'PAID'
      AND ordered_at < TIMESTAMP '2026-07-01'
)
SELECT DISTINCT
    customer_id,
    DATE_TRUNC('month', ordered_at)::date AS activity_month
FROM paid_orders
ORDER BY customer_id, activity_month;
```

Sample output for customer 1:

| customer_id | activity_month |
| ---: | --- |
| 1 | 2026-01-01 |
| 1 | 2026-02-01 |
| 1 | 2026-04-01 |

Even though customer 1 placed **two orders in January**, their January customer-month has **one row**.

Customer 6 placed **three orders in March**, yet their customer-month table holds **one March row**. That matters: customer 6 counts as **one M0 active customer**, not three.

### 10.1. Both DISTINCT and GROUP BY Create Customer-Months

Equivalent key set:

```sql
SELECT
    customer_id,
    DATE_TRUNC('month', ordered_at)::date AS activity_month
FROM cohort_orders
WHERE order_status = 'PAID'
  AND ordered_at < TIMESTAMP '2026-07-01'
GROUP BY
    customer_id,
    DATE_TRUNC('month', ordered_at)::date;
```

If you also want monthly order counts or spend, use `GROUP BY` with aggregates:

```sql
SELECT
    customer_id,
    DATE_TRUNC('month', ordered_at)::date AS activity_month,
    COUNT(*) AS orders_in_month,
    SUM(amount) AS amount_in_month
FROM cohort_orders
WHERE order_status = 'PAID'
  AND ordered_at < TIMESTAMP '2026-07-01'
GROUP BY
    customer_id,
    DATE_TRUNC('month', ordered_at)::date;
```

**Distinction:**

- `COUNT(*)` on the customer-month table = customer-months, **not** orders.
- `SUM(orders_in_month)` = orders.
- `COUNT(DISTINCT customer_id)` per `activity_month` = active customers in that month.

## 11. Metric One: Repeat Customer Rate

Definition in this lesson:

\[
\text{Repeat customer rate} =
\frac{\text{Customers with at least 2 PAID orders}}
     {\text{Customers with at least 1 PAID order}}
\times 100\%
\]

This measures **repeat purchases up to the cutoff date**, with **no** 30-day limit or cross-month requirement.

### 11.1. Per-Customer SQL

```sql
WITH paid_orders AS (
    SELECT customer_id, order_id
    FROM cohort_orders
    WHERE order_status = 'PAID'
      AND ordered_at < TIMESTAMP '2026-07-01'
),
customer_stats AS (
    SELECT
        customer_id,
        COUNT(DISTINCT order_id) AS paid_order_count
    FROM paid_orders
    GROUP BY customer_id
)
SELECT
    customer_id,
    paid_order_count,
    CASE
        WHEN paid_order_count >= 2 THEN 1
        ELSE 0
    END AS is_repeat_customer
FROM customer_stats
ORDER BY customer_id;
```

Result:

| customer_id | paid_order_count | is_repeat_customer |
| ---: | ---: | ---: |
| 1 | 4 | 1 |
| 2 | 3 | 1 |
| 3 | 1 | 0 |
| 4 | 3 | 1 |
| 5 | 3 | 1 |
| 6 | 3 | 1 |
| 7 | 2 | 1 |
| 8 | 1 | 0 |
| 9 | 2 | 1 |
| 11 | 1 | 0 |

There are **7 repeat customers** out of **10 paying customers**.

### 11.2. Overall Rate SQL

```sql
WITH customer_stats AS (
    SELECT
        customer_id,
        COUNT(*) AS paid_order_count
    FROM cohort_orders
    WHERE order_status = 'PAID'
      AND ordered_at < TIMESTAMP '2026-07-01'
    GROUP BY customer_id
)
SELECT
    COUNT(*) AS paying_customers,
    COUNT(*) FILTER (
        WHERE paid_order_count >= 2
    ) AS repeat_customers,
    ROUND(
        100.0 * COUNT(*) FILTER (
            WHERE paid_order_count >= 2
        ) / NULLIF(COUNT(*), 0),
        2
    ) AS repeat_customer_rate_pct
FROM customer_stats;
```

Result:

| paying_customers | repeat_customers | repeat_customer_rate_pct |
| ---: | ---: | ---: |
| 10 | 7 | 70.00 |

`NULLIF(COUNT(*), 0)` prevents division by zero if no customers have purchased yet. When the denominator is 0, returning `NULL` (displayed as **N/A**) avoids falsely claiming 0% unless business rules specify otherwise.

### 11.3. Why Not Use Order Count as the Denominator?

The dataset has **23 `PAID` orders**, yet only **10 paying customers**. Here we measure **customer rate**, not **order share**.

If you separately define “repeat order share” as orders after each customer's first order divided by total orders:

- Each paying customer has **one** first order: 10 orders.
- Second-and-subsequent orders: `23 - 10 = 13` orders.
- Repeat order share under that definition: `13 / 23 ≈ 56.52%`.

That is **not** the 70% repeat customer rate. Never use the two terms interchangeably.

## 12. Repeat Customer Rate by Cohort

You can compute the ever-repeat rate **per first-purchase month** up to the same cutoff date.

```sql
WITH paid_orders AS (
    SELECT customer_id, ordered_at, order_id
    FROM cohort_orders
    WHERE order_status = 'PAID'
      AND ordered_at < TIMESTAMP '2026-07-01'
),
customer_stats AS (
    SELECT
        customer_id,
        DATE_TRUNC('month', MIN(ordered_at))::date AS cohort_month,
        COUNT(DISTINCT order_id) AS paid_order_count
    FROM paid_orders
    GROUP BY customer_id
)
SELECT
    cohort_month,
    COUNT(*) AS cohort_size,
    COUNT(*) FILTER (
        WHERE paid_order_count >= 2
    ) AS repeat_customers,
    ROUND(
        100.0 * COUNT(*) FILTER (
            WHERE paid_order_count >= 2
        ) / NULLIF(COUNT(*), 0),
        2
    ) AS repeat_rate_pct
FROM customer_stats
GROUP BY cohort_month
ORDER BY cohort_month;
```

Result:

| cohort_month | cohort_size | repeat_customers | repeat_rate_pct |
| --- | ---: | ---: | ---: |
| 2026-01-01 | 3 | 2 | 66.67 |
| 2026-02-01 | 2 | 2 | 100.00 |
| 2026-03-01 | 2 | 2 | 100.00 |
| 2026-04-01 | 1 | 0 | 0.00 |
| 2026-05-01 | 1 | 1 | 100.00 |
| 2026-06-01 | 1 | 0 | 0.00 |

### 12.1. Warning on Comparing Cohorts of Different Ages

The January cohort has been observed for nearly six months, whereas the June cohort has only been observed from June 20 to June 30. June's 0% **cannot support concluding** that June customers are lower quality.

“Ever repurchased to date” gives older cohorts **more time to accumulate repeat orders**. To compare cohorts fairly, use a fixed window such as **30 days** or **60 days**, or compare equal **M1, M2** horizons across cohorts that have reached those ages.

## 13. Metric Two: Monthly Cohort Retention

Monthly cohort retention works by offset:

- **M0:** calendar month of first purchase.
- **M1:** calendar month immediately following M0.
- **M2:** two calendar months after M0.
- **M3:** three calendar months after M0.
- ...

For cohort `2026-01-01`:

| Activity Month | Offset |
| --- | --- |
| 01/2026 | M0 |
| 02/2026 | M1 |
| 03/2026 | M2 |
| 04/2026 | M3 |

Formula:

\[
\text{Retention}(c, m) =
\frac{\text{Customers in cohort } c \text{ with at least 1 PAID order in month } m}
     {\text{Total customers in cohort } c}
\times 100\%
\]

This is **period retention**, not cumulative retention.

### 13.1. A Customer Can Have M1 = 0 Yet M2 = 1

Customer 4 (Dung) bought in February, skipped March, and returned in April.

At **customer grain**:

```text
Cohort: Feb
M0: 1 (PAID in Feb)
M1: 0 (no PAID in Mar)
M2: 1 (PAID in Apr)
```

A customer can “drop” in M1 and “re-engage” in M2. Therefore, period retention is **not strictly monotonically decreasing** over time.

If you want a non-decreasing metric such as “repurchased at least once by the end of M2”, that is **cumulative repurchase**, not period retention.

### 13.2. A Calendar Month Is Not 30 Days

Customer 5 first bought on **02/28** and bought again on **03/02**:

- By calendar-month retention: retained in **M1**.
- By elapsed time: the second order was only **2 days** later.

Customer 2 first bought on **01/20**, then bought again on **02/22**:

- By calendar-month retention: active in **M1**.
- By a 30-day window: second order was **33 days** later—**failing** the 30-day threshold.

Hence you cannot replace `DATE_TRUNC('month', ...)` with “30 days” and keep the same metric name.

## 14. Computing month_index: Calendar Month Offset

In PostgreSQL, `DATE_TRUNC('month', timestamp)::date` normalizes timestamps to the first day of the month.

Month offset:

```sql
(
    (
        EXTRACT(YEAR FROM activity_month)::int
        - EXTRACT(YEAR FROM cohort_month)::int
    ) * 12
    +
    (
        EXTRACT(MONTH FROM activity_month)::int
        - EXTRACT(MONTH FROM cohort_month)::int
    )
) AS month_index
```

Examples:

| cohort_month | activity_month | month_index |
| --- | --- | ---: |
| 2026-01-01 | 2026-01-01 | 0 |
| 2026-01-01 | 2026-02-01 | 1 |
| 2026-01-01 | 2026-04-01 | 3 |
| 2026-02-01 | 2026-03-01 | 1 |
| 2026-03-01 | 2026-04-01 | 1 |

### 14.1. Why Must Year Be Included?

A classic mistake is:

```sql
EXTRACT(MONTH FROM activity_month)
- EXTRACT(MONTH FROM cohort_month)
```

If cohort **12/2025** has activity in **01/2026**, plain month subtraction returns `1 - 12 = -11` instead of **M1**.

Multiplying **year difference by 12** handles year rollovers cleanly.

### 14.2. Avoid Dividing Day Difference by 30 for month_index

An error-prone shortcut:

```sql
FLOOR((activity_date - first_purchase_date) / 30)
```

does not match calendar-month retention:

- February has 28 or 29 days.
- March has 31 days.
- Two orders 2 days apart can sit in two different calendar months.

Pick either **calendar months** or **days since first event**, and apply it consistently.

---

## 15. Complete Retention Query by Cohort and month_index

The query below builds each stage step by step:

1. `paid_orders`: valid orders through the cutoff date.
2. `first_purchases`: each customer's cohort.
3. `cohort_sizes`: customers in each cohort.
4. `customer_months`: one row per customer active in each month.
5. `indexed_activity`: month offset relative to cohort.
6. `retained_counts`: active customer counts at M0/M1/M2...
7. `cohort_grid`: generates **already-observed** months so **0-customer** periods appear without fabricating future months.

In PostgreSQL:

```sql
WITH
params AS (
    SELECT DATE '2026-06-30' AS as_of_date
),
paid_orders AS (
    SELECT
        o.order_id,
        o.customer_id,
        o.ordered_at,
        o.amount
    FROM cohort_orders AS o
    CROSS JOIN params AS p
    WHERE o.order_status = 'PAID'
      AND o.ordered_at < p.as_of_date + INTERVAL '1 day'
),
first_purchases AS (
    SELECT
        customer_id,
        DATE_TRUNC('month', MIN(ordered_at))::date AS cohort_month
    FROM paid_orders
    GROUP BY customer_id
),
cohort_sizes AS (
    SELECT
        cohort_month,
        COUNT(*) AS cohort_size
    FROM first_purchases
    GROUP BY cohort_month
),
customer_months AS (
    SELECT DISTINCT
        customer_id,
        DATE_TRUNC('month', ordered_at)::date AS activity_month
    FROM paid_orders
),
indexed_activity AS (
    SELECT
        f.cohort_month,
        cm.customer_id,
        (
            (
                EXTRACT(YEAR FROM cm.activity_month)::int
                - EXTRACT(YEAR FROM f.cohort_month)::int
            ) * 12
            +
            (
                EXTRACT(MONTH FROM cm.activity_month)::int
                - EXTRACT(MONTH FROM f.cohort_month)::int
            )
        ) AS month_index
    FROM first_purchases AS f
    JOIN customer_months AS cm
        ON cm.customer_id = f.customer_id
),
retained_counts AS (
    SELECT
        cohort_month,
        month_index,
        COUNT(DISTINCT customer_id) AS active_customers
    FROM indexed_activity
    GROUP BY cohort_month, month_index
),
cohort_grid AS (
    SELECT
        cs.cohort_month,
        cs.cohort_size,
        gs.month_index
    FROM cohort_sizes AS cs
    CROSS JOIN params AS p
    CROSS JOIN LATERAL GENERATE_SERIES(
        0,
        (
            (
                EXTRACT(YEAR FROM p.as_of_date)::int
                - EXTRACT(YEAR FROM cs.cohort_month)::int
            ) * 12
            +
            (
                EXTRACT(MONTH FROM p.as_of_date)::int
                - EXTRACT(MONTH FROM cs.cohort_month)::int
            )
        )
    ) AS gs(month_index)
)
SELECT
    g.cohort_month,
    g.cohort_size,
    g.month_index,
    COALESCE(r.active_customers, 0) AS active_customers,
    ROUND(
        100.0 * COALESCE(r.active_customers, 0)
        / NULLIF(g.cohort_size, 0),
        2
    ) AS retention_pct
FROM cohort_grid AS g
LEFT JOIN retained_counts AS r
    ON r.cohort_month = g.cohort_month
   AND r.month_index = g.month_index
ORDER BY g.cohort_month, g.month_index;
```

### 15.1. Notable Output Rows

| cohort_month | cohort_size | month_index | active_customers | retention_pct |
| --- | ---: | ---: | ---: | ---: |
| 2026-01-01 | 3 | 0 | 3 | 100.00 |
| 2026-01-01 | 3 | 1 | 2 | 66.67 |
| 2026-01-01 | 3 | 2 | 1 | 33.33 |
| 2026-01-01 | 3 | 3 | 1 | 33.33 |
| 2026-01-01 | 3 | 4 | 0 | 0.00 |
| 2026-02-01 | 2 | 0 | 2 | 100.00 |
| 2026-02-01 | 2 | 1 | 1 | 50.00 |
| 2026-02-01 | 2 | 2 | 1 | 50.00 |
| 2026-02-01 | 2 | 3 | 1 | 50.00 |
| 2026-03-01 | 2 | 0 | 2 | 100.00 |
| 2026-03-01 | 2 | 1 | 1 | 50.00 |
| 2026-04-01 | 1 | 1 | 0 | 0.00 |
| 2026-05-01 | 1 | 1 | 1 | 100.00 |
| 2026-06-01 | 1 | 0 | 1 | 100.00 |

Customer 11 belongs to the June cohort; at the cutoff date, their M1 (July) **does not exist in output yet**. It is not **0% retention**.

### 15.2. Why Is cohort_grid Needed?

If you only `GROUP BY` months with orders, cohort-month pairs having **zero active customers** emit **no row**.

For instance, the January cohort has no buyers in May (M4). Without generating observed offsets, you cannot easily distinguish:

- **Elapsed month with zero activity:** **0%** retention.
- **Month not yet reached:** **N/A** retention, insufficient observation.

`GENERATE_SERIES` fills all offsets **up through the cutoff month**. In PostgreSQL, it generates integers from `0` up to the computed month offset.

**Caution:** A month having started does not mean it has **ended**. With cutoff `2026-06-30`, June is fully observed through month-end; in a mid-month snapshot, mark the current month **month-to-date** or compare only completed months.

## 16. Retention Matrix: Cohorts as Rows and M0/M1/... as Columns

The query from Section 15 can be pivoted into a classic retention triangle.

As of `2026-06-30`:

| Cohort | Customers | M0 | M1 | M2 | M3 | M4 | M5 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| **01/2026** | 3 | 100% | 66.67% | 33.33% | 33.33% | 0% | 0% |
| **02/2026** | 2 | 100% | 50% | 50% | 50% | 0% | N/A |
| **03/2026** | 2 | 100% | 50% | 0% | 0% | N/A | N/A |
| **04/2026** | 1 | 100% | 0% | 0% | N/A | N/A | N/A |
| **05/2026** | 1 | 100% | 100% | N/A | N/A | N/A | N/A |
| **06/2026** | 1 | 100% | N/A | N/A | N/A | N/A | N/A |

### 16.1. Reading the January Cohort

There are three customers: **1, 2, 3**.

- **M0 / Jan:** all three place first orders → `3/3 = 100%`.
- **M1 / Feb:** customers 1 and 2 buy → `2/3 = 66.67%`.
- **M2 / Mar:** only customer 2 buys → `1/3 = 33.33%`.
- **M3 / Apr:** only customer 1 buys → `1/3 = 33.33%`.
- **M4 / May:** zero buyers → `0%`.
- **M5 / Jun:** zero buyers → `0%`.

### 16.2. Reading the February Cohort

There are two customers: **4 and 5**.

- M0: both buy.
- M1 / Mar: only customer 5 buys → 50%.
- M2 / Apr: only customer 4 buys → 50%.
- M3 / May: only customer 5 buys → 50%.
- M4 / Jun: zero buyers → 0%.
- M5 / Jul: **not yet observed** → N/A.

M1, M2, and M3 are all 50%, yet **it is not the same customer active across all three months**.

### 16.3. Why Should Retention Rates Never Be Summed Across Columns?

Summing `66.67% + 33.33% + 33.33%` for the January cohort does not give a meaningful “total returning rate”: customer 1 appears in both M1 and M3, and customer 2 in M1 and M2, so the same customer gets double-counted across columns.

To measure **ever returned**, count **distinct customers placing at least one order after their first**. That is repeat customer rate, not the sum of retention columns.

## 17. Pivoting Retention in SQL

Assuming Section 15's output sits in a CTE `retention_rows` with columns:

```text
cohort_month, cohort_size, month_index,
active_customers, retention_pct
```

pivot with conditional aggregation:

```sql
-- retention_rows is an intermediate CTE / view holding
-- the retention query output from Section 15.
SELECT
    cohort_month,
    MAX(cohort_size) AS cohort_size,
    MAX(CASE WHEN month_index = 0 THEN retention_pct END) AS m0_pct,
    MAX(CASE WHEN month_index = 1 THEN retention_pct END) AS m1_pct,
    MAX(CASE WHEN month_index = 2 THEN retention_pct END) AS m2_pct,
    MAX(CASE WHEN month_index = 3 THEN retention_pct END) AS m3_pct,
    MAX(CASE WHEN month_index = 4 THEN retention_pct END) AS m4_pct,
    MAX(CASE WHEN month_index = 5 THEN retention_pct END) AS m5_pct
FROM retention_rows
GROUP BY cohort_month
ORDER BY cohort_month;
```

**Execution note:** this snippet is the **trailing `SELECT` step**; to run it standalone, define `retention_rows` as a CTE wrapping Section 15's query or create an appropriate view. No built-in `retention_rows` table exists in the sample schema.

### 17.1. Why Keep NULL for Unobserved Periods?

`MAX(CASE WHEN month_index = 5 THEN retention_pct END)` returns `NULL` when **no M5 row exists** for that cohort. Reporting tools can render that as **N/A**.

Writing:

```sql
COALESCE(
    MAX(CASE WHEN month_index = 5 THEN retention_pct END),
    0
)
```

turns N/A into 0%, **mislabeling an unreached future period as a failed period**.

Keep `NULL` for unobserved periods and `0` for observed periods with zero returning buyers.

---

## 18. Metric Three: 30-Day Repurchase Rate

Definition:

> Among customers whose first purchase occurred **at least 30 observation days before the cutoff**, how many placed **at least one additional `PAID` order** within **30 days of their first order timestamp**?

Half-open time interval:

```text
First purchase: first_paid_at

Next-order search window:
[first_paid_at, first_paid_at + INTERVAL '30 days')

Another order inside that interval → 30-day repurchaser.
```

Sufficient observation window condition:

```text
first_paid_at + INTERVAL '30 days'
    <= as_of_exclusive
```

Here, `as_of_exclusive = 2026-07-01 00:00:00`. Thus a customer whose first order was on June 20 **does not yet have 30 full days of observation**.

### 18.1. Expected Results on the Sample Dataset

| Customer | First Purchase | Second Purchase | Within 30 Days? | Full 30-Day Window? |
| --- | --- | --- | --- | --- |
| 1 | 01/05 | 01/20 | Yes | Yes |
| 2 | 01/20 | 02/22 | No — 33 days later | Yes |
| 3 | 01/31 | No second `PAID` order | No | Yes |
| 4 | 02/02 | 02/15 | Yes | Yes |
| 5 | 02/28 | 03/02 | Yes | Yes |
| 6 | 03/10 | 03/10 (another order, same timestamp) | Yes | Yes |
| 7 | 03/28 | 04/20 | Yes | Yes |
| 8 | 04/10 | No second `PAID` order | No | Yes |
| 9 | 05/05 | 06/05 | No — 31 days later | Yes |
| 11 | 06/20 | None yet | Undetermined | **No** |

Out of **9 eligible customers**, **5 customers** repurchased within 30 days:

\[
\text{30-day repurchase rate} =
\frac{5}{9}\times100\%\approx 55.56\%
\]

Customer 11 **is excluded from the denominator**, rather than marked “did not repurchase”.

### 18.2. Why Does Customer 6 Still Count?

Customer 6 placed orders `601` and `602` at the **same timestamp**, yet they are **two distinct `order_id`s**. Under “has a second valid order within 30 days”, order `602` counts as another purchase.

If the product defines “repurchase” as a **separate shopping session** or “must return after at least 24 hours”, update both the definition and SQL filter. Another order does not necessarily imply a separate site visit.

## 19. SQL for the 30-Day Repurchase Rate

To break ties cleanly when timestamps match, use `ROW_NUMBER` ordered by **`ordered_at` and `order_id`**. Column `purchase_sequence` identifies each customer's 1st, 2nd, 3rd... order.

```sql
WITH
params AS (
    SELECT
        TIMESTAMP '2026-07-01 00:00:00' AS as_of_exclusive
),
paid_orders AS (
    SELECT
        o.order_id,
        o.customer_id,
        o.ordered_at
    FROM cohort_orders AS o
    CROSS JOIN params AS p
    WHERE o.order_status = 'PAID'
      AND o.ordered_at < p.as_of_exclusive
),
numbered AS (
    SELECT
        order_id,
        customer_id,
        ordered_at,
        ROW_NUMBER() OVER (
            PARTITION BY customer_id
            ORDER BY ordered_at, order_id
        ) AS purchase_sequence
    FROM paid_orders
),
first_orders AS (
    SELECT
        customer_id,
        ordered_at AS first_paid_at
    FROM numbered
    WHERE purchase_sequence = 1
),
eligible_customers AS (
    SELECT
        f.customer_id,
        f.first_paid_at
    FROM first_orders AS f
    CROSS JOIN params AS p
    WHERE f.first_paid_at + INTERVAL '30 days'
          <= p.as_of_exclusive
),
flags AS (
    SELECT
        e.customer_id,
        CASE
            WHEN EXISTS (
                SELECT 1
                FROM numbered AS n
                WHERE n.customer_id = e.customer_id
                  AND n.purchase_sequence >= 2
                  AND n.ordered_at >= e.first_paid_at
                  AND n.ordered_at <
                      e.first_paid_at + INTERVAL '30 days'
            )
            THEN 1 ELSE 0
        END AS repurchased_within_30d
    FROM eligible_customers AS e
)
SELECT
    COUNT(*) AS eligible_customers,
    SUM(repurchased_within_30d) AS repurchasers_30d,
    ROUND(
        100.0 * SUM(repurchased_within_30d)
        / NULLIF(COUNT(*), 0),
        2
    ) AS repurchase_rate_30d_pct
FROM flags;
```

Result:

| eligible_customers | repurchasers_30d | repurchase_rate_30d_pct |
| ---: | ---: | ---: |
| 9 | 5 | 55.56 |

### 19.1. Why Use EXISTS?

`EXISTS` tests **whether at least one valid follow-up order falls in the 30-day window**. If a customer places two or three additional orders in that window, they still count as **one repurchasing customer**.

Joining customers directly to all subsequent orders and calling `COUNT(*)` would double-count multi-order customers. `EXISTS` expresses the exact Boolean predicate cleanly.

### 19.2. Why Is purchase_sequence >= 2 Required?

If you only check:

```sql
n.ordered_at >= e.first_paid_at
AND n.ordered_at < e.first_paid_at + INTERVAL '30 days'
```

then **the customer's own first order** satisfies the range, marking every eligible customer as a repurchaser. `purchase_sequence >= 2` excludes the first order.

### 19.3. Why Not Use Date Alone Instead of Timestamp?

Two orders can happen on the same date, and measuring 30 days from a **timestamp** differs from measuring by **calendar days**. Pick one explicitly:

- 30 × 24 hours from the first timestamp; or
- 30 calendar days from the first purchase date; or
- Day 0 through the end of day 30.

This lesson uses **30 × 24 hours on normalized `TIMESTAMP`s** with `[start, start + 30 days)`. Different boundary rules change outcomes for orders near the 30-day mark.

## 20. M1 Retention Is Not 30-Day Repurchase

Consider three customers:

| Customer | First Order | Next Order | Calendar M1? | Within 30 Days? |
| --- | --- | --- | --- | --- |
| Customer 2 | 01/20 | 02/22 | Yes | No — 33 days |
| Customer 5 | 02/28 | 03/02 | Yes | Yes — 2 days |
| Customer 6 | 03/10 | 03/10 | No activity in Apr | Yes — second order same day |

Therefore:

- **M1 retention** asks whether a customer ordered in the **next calendar month**.
- **30-day repurchase** asks whether another order happened within **30 days of the first event**.
- **Repeat customer rate** asks whether at least **two orders exist by the cutoff date**, with no time limit.

Dashboards must state exact metric names. Never display “retention rate” without specifying event, window, and denominator.

## 21. Monthly New vs. Returning Buyers

Operations teams frequently ask:

> In each month, how many buyers are purchasing for the first time, and how many are returning buyers from earlier months?

Convention:

- **New buyer in month T:** `cohort_month = T`.
- **Returning buyer in month T:** `cohort_month < T` with at least one `PAID` order in T.
- A customer placing **two orders in their first month** remains **one new buyer**, never promoted to returning buyer within that same month under this definition.

### 21.1. Customer-Month Classification SQL

```sql
WITH paid_orders AS (
    SELECT
        customer_id,
        ordered_at
    FROM cohort_orders
    WHERE order_status = 'PAID'
      AND ordered_at < TIMESTAMP '2026-07-01'
),
first_purchases AS (
    SELECT
        customer_id,
        DATE_TRUNC('month', MIN(ordered_at))::date AS cohort_month
    FROM paid_orders
    GROUP BY customer_id
),
customer_months AS (
    SELECT DISTINCT
        customer_id,
        DATE_TRUNC('month', ordered_at)::date AS activity_month
    FROM paid_orders
),
classified AS (
    SELECT
        cm.customer_id,
        cm.activity_month,
        f.cohort_month,
        CASE
            WHEN cm.activity_month = f.cohort_month
                THEN 'NEW'
            ELSE 'RETURNING'
        END AS customer_type
    FROM customer_months AS cm
    JOIN first_purchases AS f
        ON f.customer_id = cm.customer_id
)
SELECT
    activity_month,
    COUNT(*) AS active_buyers,
    COUNT(*) FILTER (
        WHERE customer_type = 'NEW'
    ) AS new_buyers,
    COUNT(*) FILTER (
        WHERE customer_type = 'RETURNING'
    ) AS returning_buyers,
    ROUND(
        100.0 * COUNT(*) FILTER (
            WHERE customer_type = 'RETURNING'
        ) / NULLIF(COUNT(*), 0),
        2
    ) AS returning_share_pct
FROM classified
GROUP BY activity_month
ORDER BY activity_month;
```

Result:

| activity_month | active_buyers | new_buyers | returning_buyers | returning_share_pct |
| --- | ---: | ---: | ---: | ---: |
| 2026-01-01 | 3 | 3 | 0 | 0.00 |
| 2026-02-01 | 4 | 2 | 2 | 50.00 |
| 2026-03-01 | 4 | 2 | 2 | 50.00 |
| 2026-04-01 | 4 | 1 | 3 | 75.00 |
| 2026-05-01 | 2 | 1 | 1 | 50.00 |
| 2026-06-01 | 2 | 1 | 1 | 50.00 |

### 21.2. Interpreting April

Four customers had `PAID` orders in April:

- Customer 1: first purchase in Jan → returning.
- Customer 4: first purchase in Feb → returning.
- Customer 7: first purchase in Mar → returning.
- Customer 8: first purchase in Apr → new.

Thus **3/4 = 75%** of April's active buyers had already purchased in an earlier month.

**Note:** That 75% is the **returning buyer share among April's buyers**, not “75% of March buyers returned in April”. The denominators are completely different.

### 21.3. A Customer Returning After Several Inactive Months Is Still RETURNING

Customer 1 skipped March yet bought again in April. Under monthly **returning buyer**, they still count as returning because their first purchase predates April.

To measure **continuous month-over-month activity** or **re-engagement after N inactive months**, define distinct metrics:

- Consecutive retention.
- Reactivation.
- Win-back.
- Product-specific resurrection/churn.

Never lump all of those under a single ambiguous “returning” label.

---

## 22. Cohort Retention vs. Returning Share: Two Different Denominators

Suppose we ask about April 2026.

**April returning share:**

\[
\frac{\text{3 customers who bought before April and also bought in April}}
     {\text{4 customers who bought in April}}
= 75\%
\]

**March cohort M1 retention:**

\[
\frac{\text{1 customer from March cohort who bought in April}}
     {\text{2 customers whose first purchase was in March}}
= 50\%
\]

These two numbers do not contradict each other—they answer two different questions.

| Metric | Numerator Customer Set | Denominator Customer Set |
| --- | --- | --- |
| Repeat customer rate | Customers with ≥2 valid orders by cutoff | All customers with ≥1 valid order |
| Cohort M1 retention | Cohort customers with `PAID` in month after M0 | All customers in that cohort |
| 30-day repurchase rate | Eligible customers with 2nd order within 30 days | Customers with ≥30 observation days |
| Month T returning share | Month T buyers whose first purchase was before T | All active buyers in month T |

### 22.1. Metrics Need Explicit Labels

On a dashboard, prefer clear titles such as:

- **Ever-repeat customers as of 2026-06-30**.
- **First purchase cohort — M1 purchase retention**.
- **30-day second-purchase rate — fully observed cohorts only**.
- **Returning buyer share of monthly active buyers**.

These names are longer than “retention”, yet drastically reduce misinterpretation.

## 23. Weekly or Daily Retention

Monthly cohorts do not suit every business. When purchase cycles span just a few days, weekly or daily cohorts give faster feedback.

### 23.1. Weekly Cohorts

In PostgreSQL:

```sql
SELECT
    customer_id,
    DATE_TRUNC('week', MIN(ordered_at))::date AS cohort_week
FROM cohort_orders
WHERE order_status = 'PAID'
  AND ordered_at < TIMESTAMP '2026-07-01'
GROUP BY customer_id
ORDER BY customer_id;
```

PostgreSQL `DATE_TRUNC('week', ...)` starts weeks on Monday (ISO week). Some DBMSs or BI systems start weeks on Sunday or follow fiscal calendars.

### 23.2. Daily Cohorts

```sql
SELECT
    customer_id,
    MIN(ordered_at)::date AS cohort_day
FROM cohort_orders
WHERE order_status = 'PAID'
  AND ordered_at < TIMESTAMP '2026-07-01'
GROUP BY customer_id;
```

With daily cohorts, you can track activity on **D1, D7, D30** as calendar days since the first day.

Still, **D30 calendar retention** (active specifically on day 30) differs from **repurchasing at least once at any point within 30 days**.

### 23.3. Match Granularity to Purchase Cadence

- Food delivery / fast-moving consumables: weekly cohorts or 7/14/30-day windows work well.
- Monthly retail: monthly cohorts.
- Quarterly/annual subscriptions: quarterly cohorts or longer cycles.
- High-value B2B: “retention” may mean renewals, expansion seats, or second contracts—not monthly orders.

Choose periods from **actual customer cadence**, not BI tool defaults.

## 24. Cumulative Repurchase by Cohort

Another useful question:

> By the end of month M2 since first purchase, how many customers in the cohort have placed at least two valid orders?

This differs from period retention:

- **Period retention M2:** at least one order **during month M2**.
- **Cumulative repurchase by M2:** placed a **second order anytime from first purchase through the end of M2**.

A customer placing two orders immediately in M0 has:

- Cumulative repurchase at M0 = **1**.
- Period retention at M1 = **0** if they place no order next month.

### 24.1. SQL Finding Second-Purchase Month Offset

```sql
WITH paid_orders AS (
    SELECT
        order_id,
        customer_id,
        ordered_at
    FROM cohort_orders
    WHERE order_status = 'PAID'
      AND ordered_at < TIMESTAMP '2026-07-01'
),
numbered AS (
    SELECT
        order_id,
        customer_id,
        ordered_at,
        ROW_NUMBER() OVER (
            PARTITION BY customer_id
            ORDER BY ordered_at, order_id
        ) AS purchase_sequence
    FROM paid_orders
),
first_second AS (
    SELECT
        customer_id,
        MIN(ordered_at) FILTER (
            WHERE purchase_sequence = 1
        ) AS first_paid_at,
        MIN(ordered_at) FILTER (
            WHERE purchase_sequence = 2
        ) AS second_paid_at
    FROM numbered
    GROUP BY customer_id
)
SELECT
    customer_id,
    DATE_TRUNC('month', first_paid_at)::date AS cohort_month,
    CASE
        WHEN second_paid_at IS NULL THEN NULL
        ELSE (
            (
                EXTRACT(YEAR FROM second_paid_at)::int
                - EXTRACT(YEAR FROM first_paid_at)::int
            ) * 12
            +
            (
                EXTRACT(MONTH FROM second_paid_at)::int
                - EXTRACT(MONTH FROM first_paid_at)::int
            )
        )
    END AS second_purchase_month_index
FROM first_second
ORDER BY customer_id;
```

Key results:

| customer_id | cohort_month | second_purchase_month_index |
| ---: | --- | ---: |
| 1 | 2026-01-01 | 0 |
| 2 | 2026-01-01 | 1 |
| 3 | 2026-01-01 | `NULL` |
| 4 | 2026-02-01 | 0 |
| 5 | 2026-02-01 | 1 |
| 6 | 2026-03-01 | 0 |
| 7 | 2026-03-01 | 1 |
| 8 | 2026-04-01 | `NULL` |
| 9 | 2026-05-01 | 1 |
| 11 | 2026-06-01 | `NULL` |

### 24.2. Calculating Cumulative Repurchase

For the January cohort:

- By end of M0, customer 1 has a second order → `1/3 = 33.33%`.
- By end of M1, customer 2 also has a second order → `2/3 = 66.67%`.
- By end of M2/M3, no new customer reaches a second order → stays `66.67%`.

Once a customer in the cohort reaches a second order, they stay in the numerator at every subsequent horizon. Thus cumulative repurchase **never decreases**, provided the cohort population and order validity rules aren't retroactively rewritten.

If orders are later cancelled/refunded and history is restated, past cohort figures can change; version reported snapshots clearly.

## 25. Revenue Retention vs. Customer Retention

Beyond asking **how many customers return**, businesses ask **how much revenue a cohort generates over time**.

Revenue per `cohort_month` and `activity_month`:

```sql
WITH paid_orders AS (
    SELECT customer_id, ordered_at, amount
    FROM cohort_orders
    WHERE order_status = 'PAID'
      AND ordered_at < TIMESTAMP '2026-07-01'
),
first_purchases AS (
    SELECT
        customer_id,
        DATE_TRUNC('month', MIN(ordered_at))::date AS cohort_month
    FROM paid_orders
    GROUP BY customer_id
)
SELECT
    f.cohort_month,
    DATE_TRUNC('month', o.ordered_at)::date AS activity_month,
    COUNT(DISTINCT o.customer_id) AS active_customers,
    COUNT(*) AS paid_orders,
    SUM(o.amount) AS revenue
FROM paid_orders AS o
JOIN first_purchases AS f
    ON f.customer_id = o.customer_id
GROUP BY
    f.cohort_month,
    DATE_TRUNC('month', o.ordered_at)::date
ORDER BY f.cohort_month, activity_month;
```

Notice what each column measures:

- `active_customers`: unique customers.
- `paid_orders`: order count, which can exceed customer count.
- `revenue`: sum of order amounts; high-frequency buyers contribute more.

### 25.1. Revenue Retention Must Be Explicitly Defined

In SaaS/B2B, **Gross Revenue Retention (GRR)** and **Net Revenue Retention (NRR)** track recurring revenue, expansion, contraction, and churn against a fixed starting ARR/MRR base. Do not take retail `SUM(amount)` and label it NRR.

For transactional orders here, name it clearly as **cohort revenue in M1/M2** or **cohort revenue by activity month**. If computing a ratio, define the denominator explicitly—for example M1 revenue / M0 revenue for the same cohort; such ratios can **exceed 100%** and do not measure returning customer count.

### 25.2. Cohort LTV Also Differs from Retention

A customer's `SUM(amount)` up to cutoff represents **observed customer spend**, not automatically **predicted lifetime value (LTV)**. Older cohorts have had longer to spend than newer cohorts; compare at equal post-acquisition horizons or use an explicit forecasting model.

## 26. Repurchase Rates and Customer Segmentation

Once metrics are computed, you can assign segment labels for CRM outreach.

Illustrative segmentation:

- **NEW_BUYER:** exactly one `PAID` order by cutoff.
- **REPEAT_BUYER:** two or more `PAID` orders.
- **NOT_CONVERTED:** zero `PAID` orders.

```sql
WITH customer_stats AS (
    SELECT
        c.customer_id,
        c.customer_name,
        COUNT(o.order_id) AS paid_order_count
    FROM cohort_customers AS c
    LEFT JOIN cohort_orders AS o
        ON o.customer_id = c.customer_id
       AND o.order_status = 'PAID'
       AND o.ordered_at < TIMESTAMP '2026-07-01'
    GROUP BY c.customer_id, c.customer_name
)
SELECT
    customer_id,
    customer_name,
    paid_order_count,
    CASE
        WHEN paid_order_count = 0 THEN 'NOT_CONVERTED'
        WHEN paid_order_count = 1 THEN 'NEW_BUYER'
        ELSE 'REPEAT_BUYER'
    END AS buyer_segment
FROM customer_stats
ORDER BY customer_id;
```

Result:

- `REPEAT_BUYER`: customers 1, 2, 4, 5, 6, 7, 9.
- `NEW_BUYER`: customers 3, 8, 11.
- `NOT_CONVERTED`: customer 10.

### 26.1. Why Use COUNT(o.order_id) Instead of COUNT(*)?

`LEFT JOIN` preserves customer 10 with a placeholder row whose `o.*` columns are `NULL`. `COUNT(*)` counts that placeholder row as `1`, misclassifying non-buyers.

Because `order_id` is a non-`NULL` primary key on real orders, `COUNT(o.order_id)` returns **0** for customers without `PAID` orders.

### 26.2. Interpret the Label NEW_BUYER Carefully

In this query, `NEW_BUYER` means “has **one order** as of cutoff,” **not** “placed their first order in the current month.”

A customer who made a single purchase back in January and never bought again by June still falls under `NEW_BUYER` here.

In production systems, prefer clearer names like `ONE_TIME_BUYER` to avoid confusing it with **monthly new buyer**.

## 27. Detecting Customers “Returning After Absence”

An advanced requirement is identifying **reactivated customers**:

> A customer purchases this month, has purchased before, and had zero purchases across **N consecutive calendar months** immediately preceding this month.

For example, define “reactivated” as:

- Has a `PAID` order in month T.
- Has at least one `PAID` order prior to T.
- Has zero `PAID` orders in T-1 and T-2.

Using customer-months and `EXISTS`/`NOT EXISTS`:

```sql
WITH customer_months AS (
    SELECT DISTINCT
        customer_id,
        DATE_TRUNC('month', ordered_at)::date AS activity_month
    FROM cohort_orders
    WHERE order_status = 'PAID'
      AND ordered_at < TIMESTAMP '2026-07-01'
)
SELECT
    cm.customer_id,
    cm.activity_month
FROM customer_months AS cm
WHERE EXISTS (
    SELECT 1
    FROM customer_months AS older
    WHERE older.customer_id = cm.customer_id
      AND older.activity_month <
          cm.activity_month - INTERVAL '2 months'
)
AND NOT EXISTS (
    SELECT 1
    FROM customer_months AS recent
    WHERE recent.customer_id = cm.customer_id
      AND recent.activity_month >=
          cm.activity_month - INTERVAL '2 months'
      AND recent.activity_month < cm.activity_month
)
ORDER BY cm.activity_month, cm.customer_id;
```

In our sample dataset, customer 1 is active in Jan, Feb, and Apr: they do **not** qualify as absent for two months before April because they bought in February. The query illustrates the logic: prior history before the two-month gap, and zero activity during the two immediately preceding months.

**This is a complementary metric**, not a replacement for repeat customer rate or cohort retention. Reactivation can also use rolling 30/60/90-day inactivity rules instead of two calendar months.

## 28. Observation Windows and Right Censoring

When reporting cohorts, distinguish three states:

- **0%:** observation period completed, zero customers returned.
- **N/A:** period not yet sufficiently observed.
- **Month-to-date:** period still in progress with partial data.

Examples at cutoff `2026-06-30`:

| Cohort | M1 | Interpretation |
| --- | --- | --- |
| 2026-04 | 0% | May completed; no April cohort customer repurchased |
| 2026-05 | 100% | June observed through cutoff; customer 9 repurchased |
| 2026-06 | N/A | M1 falls in July, beyond cutoff 06/30 |

### 28.1. Mid-Month Reporting Cutoffs

Suppose the cutoff date is **June 15**. The May cohort's M1 is June, which is **incomplete**. Comparing May cohort's M1 against April cohort's M1 (completed May) is an unfair apples-to-oranges comparison.

Two options:

1. Show **only completed M1 months** in formal retention tables.
2. Keep the ongoing period, clearly badged **partial/MTD**, and avoid direct comparison against full months.

### 28.2. For 30-Day Metrics

A customer first purchasing on **06/20** must not be counted as “failed to repurchase within 30 days” on **06/30**.

Eligibility check:

```sql
first_paid_at + INTERVAL '30 days'
    <= as_of_exclusive
```

Apply this predicate to the **denominator** of the 30-day rate.

### 28.3. Survivor Bias and Truncating the Base

Never restrict your denominator to customers **still active in the final period** and trace backward: doing so omits churned customers and artificially inflates retention.

Denominators must stay anchored to the **full eligible cohort** defined by the start event, never filtered by future activity or recent spend.

---

## 29. Status Filtering and Refunds: Risks in Defining Valid Orders

Production tables often contain:

- `PENDING`: created, unpaid.
- `PAID`: paid.
- `CANCELLED`: cancelled before or after checkout.
- `REFUNDED`: fully refunded.
- `PARTIALLY_REFUNDED`: partially refunded.
- `CHARGEBACK`: disputed payment reversal.

Our examples filter `PAID` for clarity. However, if a business:

1. Dates purchases by **order creation time**.
2. Dates conversions by **payment settlement time**.
3. Records refunds as **negative ledger rows** instead of mutating status.
4. Splits one order across multiple payments.
5. Allows retroactive edits to `ordered_at`.

then querying a single `orders` table alone may **not** accurately capture purchase events.

### 29.1. One order_id Does Not Always Mean One Row

An order can join multiple line items, payment attempts, or retries. Joining `orders` with `order_items` and calling `COUNT(*)` multiplies rows by item count.

To count valid orders:

```sql
COUNT(DISTINCT o.order_id)
```

or aggregate/deduplicate to one row per `order_id` **before** joining child tables.

### 29.2. Refunds Can Shift Historical Cohorts

If a customer buys in January, that first order is later fully refunded, and policy **excludes refunded orders from valid purchases**, the customer's cohort month shifts to their next valid order in February.

Distinguish two reporting policies:

- **As-known-then:** freeze historical cohort snapshots as reported at past cutoffs.
- **Restated historical:** recompute all historical cohorts from latest order states.

Neither is universally “right”—pick one intentionally and document it so historical shifts don't surprise stakeholders.

### 29.3. Status and Cutoff Date Must Be Consistent

If an order was paid **after the cutoff date**, yet its current status reads `PAID`, filtering solely `ordered_at <= cutoff` without checking **`paid_at`** or status-history logs leaks future information (“look-ahead bias”).

In event-sourced systems, point-in-time reproducibility may require:

- Order creation timestamp.
- Payment settlement timestamp.
- Status transition log.
- Refund policy rules.

Our simplified examples assume `order_status` reflects valid state as of the cutoff date.

## 30. Customer Keys: Duplicate IDs and Account Merges

Retention metrics depend directly on how `customer_id` is keyed.

If one person buys twice using two different emails/accounts and the system sees two distinct IDs, repeat customer rate drops because it records two one-time buyers.

Conversely, if multiple people share one account, combined activity inflates repeat customer metrics.

### 30.1. Standardizing Identity Rules

You may need a **`canonical_customer_id`** produced by identity resolution. Clarify:

- Can one user own multiple accounts?
- Is *guest checkout* allowed?
- Can customer records merge or split?
- In B2B with multiple buyers under one company, is the unit **account** or **contact**?
- Are customer keys consistent across online, mobile, and POS channels?

You cannot safely patch broken identity via `COUNT(DISTINCT email)` or `COUNT(DISTINCT phone)` without checking data hygiene and privacy rules.

### 30.2. Multiple Orders at the Same Timestamp

Our sample has customer 6 placing two orders at the same timestamp. That's why:

```sql
ROW_NUMBER() OVER (
    PARTITION BY customer_id
    ORDER BY ordered_at, order_id
)
```

uses **`order_id`** as a tie-breaker. Do not assume identical timestamps mean duplicate records; check `order_id` and ingestion logs before deduplicating.

## 31. Time Zones: A One-Hour Shift Can Change Cohort Month

Suppose an order occurs at `23:30 UTC` on January 31, yet the business operates in Vietnam time (`UTC+7`), where it is already **`06:30` on February 1**.

Bucketing cohorts in **UTC** places the customer in January; bucketing in **Asia/Ho_Chi_Minh** places them in February.

### 31.1. Align Time Zones Across Cohort and Activity

In PostgreSQL, when storing `TIMESTAMPTZ`:

```sql
DATE_TRUNC(
    'month',
    ordered_at AT TIME ZONE 'Asia/Ho_Chi_Minh'
)::date
```

This converts timestamps to local time **before truncating to month**.

Apply the same time zone consistently to:

- First purchase timestamp.
- Activity month.
- As-of cutoff date.
- Reporting period start/end bounds.

If the source column is `TIMESTAMP WITHOUT TIME ZONE` already normalized to business local time, **do not apply a second time-zone conversion**.

### 31.2. 30 Elapsed Days vs. 30 Calendar Days

In zones with daylight saving time (DST), “30 local calendar days” can differ from “720 hours”. Decide whether fixed windows mean absolute elapsed intervals (`720 hours`) or local calendar dates.

Our main examples use naive `TIMESTAMP` in one unified time frame, avoiding DST/zone drift.

---

## 32. Dynamic Cutoff Dates and Scheduled Reporting

Never hardcode dates in scheduled production queries. Pass `as_of_date` from an application parameter, ETL job, or config table.

PostgreSQL example:

```sql
WITH params AS (
    SELECT CAST(:as_of_date AS DATE) AS as_of_date
)
SELECT
    o.order_id,
    o.customer_id,
    o.ordered_at
FROM cohort_orders AS o
CROSS JOIN params AS p
WHERE o.order_status = 'PAID'
  AND o.ordered_at < p.as_of_date + INTERVAL '1 day';
```

`:as_of_date` is an illustrative client/tool bind placeholder, not universal driver syntax (`pg`/JDBC drivers use `$1` or `?` via prepared statements).

### 32.1. Avoid Calling NOW() Repeatedly Across CTEs

Computing cohort size as of one timestamp and 30-day repurchase as of a slightly later `NOW()` call can cause subtle mismatches.

Pass **one single cutoff parameter** into every CTE, or run within an appropriate snapshot/transaction isolation level when multiple queries read live tables.

### 32.2. Closed-Period Cutoffs

When running on November 14 to report completed October performance, set `as_of_date = 2026-10-31`. You don't have to use today's date when reporting a **closed period**.

This lesson fixes `2026-06-30` solely so every number can be verified by hand.

## 33. Performance: Planning for Large Scale

Across hundreds of millions of orders, finding first purchases, building customer-months, and running `COUNT(DISTINCT)` by cohort can become expensive.

### 33.1. Suggested Indexing

In PostgreSQL, when reports primarily read `PAID` orders by customer and time:

```sql
CREATE INDEX idx_cohort_orders_paid_customer_time
ON cohort_orders (
    customer_id,
    ordered_at,
    order_id
)
WHERE order_status = 'PAID';
```

This partial index supports looking up valid orders by customer and timestamp. Actual benefit depends on cardinality, statistics, plans, and filter structure.

If reports filter a narrow date range first across all customers, an index leading with `ordered_at` may fit better. No single index optimizes every cohort query.

### 33.2. Materializing Clean Intermediate Grain Tables

At scale, warehouses typically materialize staged models:

```text
fact_paid_orders
  one row / order_id

dim_customer_first_purchase
  one row / customer_id
  first_paid_at
  cohort_month

fact_customer_month_activity
  one row / customer_id / activity_month

mart_cohort_retention
  one row / cohort_month / month_index
```

Enforce a **unique key at each table's grain**. If `fact_customer_month_activity` accidentally stores two rows for one customer-month, `COUNT(*)` silently inflates retention.

### 33.3. Incremental Updates When Late Events Arrive

If an order placed in January syncs late—after a report already assigned the customer to the February cohort—you must update **first purchase** and recompute downstream activity.

Robust incremental pipelines handle:

- Late-arriving events.
- Backfills.
- Order status transitions.
- Customer merges.
- Recomputing affected cohorts.

Never blindly append new rows into a cohort mart without checking whether **`cohort_month` changed**.

### 33.4. Inspecting Execution Plans

PostgreSQL example:

```sql
EXPLAIN
SELECT
    customer_id,
    MIN(ordered_at) AS first_paid_at
FROM cohort_orders
WHERE order_status = 'PAID'
  AND ordered_at < TIMESTAMP '2026-07-01'
GROUP BY customer_id;
```

Inspect `EXPLAIN` to understand scans, hashes, and sorts. Run `EXPLAIN ANALYZE` only in safe environments because it actually executes the query.

## 34. Portability Across SQL Dialects

Cohort concepts are universal, while date functions and aggregate syntax differ across engines.

| Need | PostgreSQL | MySQL 8+ | SQL Server | SQLite | Oracle |
| --- | --- | --- | --- | --- | --- |
| Month start from timestamp | `DATE_TRUNC('month', ts)` | `DATE_FORMAT(ts, '%Y-%m-01')` or date function | `DATEFROMPARTS(YEAR(ts), MONTH(ts), 1)` | `DATE(ts, 'start of month')` | `TRUNC(ts, 'MM')` |
| Purchase order sequence | `ROW_NUMBER() OVER (...)` | Window functions 8.0+ | `ROW_NUMBER() OVER (...)` | Window functions in supported versions | Analytic functions |
| Conditional count | `COUNT(*) FILTER (WHERE ...)` or `SUM(CASE ...)` | `SUM(CASE ...)` | `SUM(CASE ...)` | `SUM(CASE ...)` / `FILTER` when supported | `SUM(CASE ...)` |
| Add 30 days | `ts + INTERVAL '30 days'` | `DATE_ADD(ts, INTERVAL 30 DAY)` | `DATEADD(day, 30, ts)` | `DATETIME(ts, '+30 days')` | Appropriate date/interval arithmetic |
| Generate month series | `GENERATE_SERIES` | Recursive CTE or calendar table | Numbers/calendar table or recursive CTE | Recursive CTE | `CONNECT BY` / recursive query |
| Calendar month difference | Year × 12 + month diff | `TIMESTAMPDIFF(MONTH,...)` only after normalizing to month start | `DATEDIFF(month, ...)` on month starts | Compute year/month via `STRFTIME` | `MONTHS_BETWEEN` on month starts |

### 34.1. SQL Server

Older SQL Server versions lack PostgreSQL's `DATE_TRUNC('month', ...)::date`. Compute month starts using:

```sql
-- SQL Server
DATEFROMPARTS(
    YEAR(ordered_at),
    MONTH(ordered_at),
    1
)
```

Once `cohort_month` and `activity_month` hold month-start dates:

```sql
DATEDIFF(month, cohort_month, activity_month)
```

computes calendar-month boundaries, not day-count divided by 30.

### 34.2. MySQL 8+

Month-start example:

```sql
-- MySQL: formats YYYY-MM-01 string.
DATE_FORMAT(ordered_at, '%Y-%m-01')
```

Wrap with `CAST(... AS DATE)` to keep a proper `DATE` type. When calling `TIMESTAMPDIFF(MONTH, cohort_month, activity_month)`, normalize both inputs **to the first of the month** first so day-of-month differences don't skew results.

### 34.3. SQLite

SQLite offers modifier-based date functions:

```sql
DATE(ordered_at, 'start of month')
```

For month offsets, extract year and month via `STRFTIME('%Y', ...)` and `STRFTIME('%m', ...)`, cast to integers, and compute `12 × year_diff + month_diff`.

### 34.4. Oracle

Oracle provides:

```sql
TRUNC(ordered_at, 'MM')
```

to truncate to the start of the month. `MONTHS_BETWEEN` on two month-start dates gives exact integer month differences; for 30-day windows, use date/interval arithmetic matching your column type (`DATE` vs. `TIMESTAMP`).

### 34.5. Window Functions and COUNT(DISTINCT)

Most modern engines support `ROW_NUMBER`, whereas support for `COUNT(DISTINCT ...) OVER (...)`, `FILTER`, `QUALIFY`, or series generators varies. The main queries in this lesson use `COUNT(DISTINCT customer_id)` **inside `GROUP BY` aggregates**, avoiding reliance on `DISTINCT` inside window functions.

---

## 35. Common Mistakes in Retention Analytics

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Counting orders instead of customers | Multi-order customers count multiple times | `COUNT(DISTINCT customer_id)` or unique customer-months |
| Including cancelled/refunded orders | Cohorts and retention get inflated | Filter valid orders first |
| Using sign-up date while labeling “first purchase” | Wrong cohort assignment | `MIN(paid_at/ordered_at)` per business rule |
| Using final-period active users as denominator | Survivor bias, artificially high retention | Lock denominator to initial cohort size |
| Treating every absent cell as 0% | Unobserved future months show 0 instead of N/A | Build a time grid distinguishing observed vs. future |
| Comparing M1 before the month ends | Apples-to-oranges comparison with finished months | Flag MTD or compare completed months only |
| Subtracting month numbers `MONTH(ts1)-MONTH(ts0)` | Breaks across year boundaries | Add `12 × year_diff` |
| Using day diff / 30 instead of calendar months | Wrong around month boundaries | `DATE_TRUNC('month')` on calendar months |
| Counting two orders in M0 as retained M1 | Confuses repeat purchase with monthly retention | Require `activity_month = cohort_month + 1` |
| Including first order in 30-day repurchase match | Every eligible buyer looks like a repurchaser | Exclude `purchase_sequence = 1` |
| Putting 10-day-old buyers in 30-day denominator | Artificially lowers rate due to censoring | Filter `first_paid_at + 30 days <= cutoff` |
| Joining `orders` with `order_items` then `COUNT(*)` | One order expands to multiple rows | Deduplicate to `order_id` grain first |
| Applying `COALESCE(..., 0)` to future periods | Hides unobserved data | Preserve `NULL` / N/A |
| Reusing “returning rate” for two different metrics | Stakeholders misread numerator/denominator | Name metrics specifically and state definitions |
| Ignoring time zones | Monthly cohorts shift around midnight boundaries | Convert to business time zone before truncating |
| Filtering source table from Jan 1 before finding first purchase | Returning customers misclassified as new | Inspect full history prior to cutoff |
| Using `order_id` as a proxy for time | IDs aren't guaranteed chronological | `ORDER BY ordered_at, order_id` |
| Using `SUM(DISTINCT amount)` to fix join inflation | Distinct orders of equal value get collapsed | Fix join grain instead of deduplicating amounts |

## 36. Cohort Dashboard Design Checklist

A production dashboard should display **metric definitions** right alongside charts.

Recommended labels/fields to surface:

- **Event definition:** `PAID order` or chosen action.
- **Customer identity:** `canonical_customer_id` key.
- **Cohort basis:** first purchase in business time zone.
- **Cohort interval:** month/week/day.
- **As-of date:** data snapshot cutoff.
- **Cohort size:** customers entering each cohort.
- **Period retention:** M1, M2, M3, ...
- **Missing periods:** distinguish N/A and partial/MTD from 0%.
- **Repeat customer rate:** ≥2 `PAID` orders as of cutoff.
- **Fixed-window repurchase:** e.g., 30-day rate excluding under-observed customers.
- **New/returning mix:** monthly buyer classification.
- **Cohort revenue:** kept separate from customer-count retention.
- **Source & freshness:** last ETL/sync timestamp.

Even a polished chart leads to bad decisions if it blurs **cohort size**, **denominator eligibility**, **unobserved horizons**, and **valid event definitions**.

---

## 37. Practice Exercises

These exercises use the two sample tables from Section 4, filtering `PAID` orders before `2026-07-01` and **excluding `CANCELLED`/`REFUNDED`**.

### Exercise 1. Count Paying Customers and PAID Orders

```sql
SELECT
    COUNT(*) AS paid_orders,
    COUNT(DISTINCT customer_id) AS paying_customers
FROM cohort_orders
WHERE order_status = 'PAID'
  AND ordered_at < TIMESTAMP '2026-07-01';
```

**Answer:** `23` `PAID` orders and `10` paying customers.

### Exercise 2. Compute Overall Repeat Customer Rate

```sql
WITH per_customer AS (
    SELECT customer_id, COUNT(*) AS n
    FROM cohort_orders
    WHERE order_status = 'PAID'
      AND ordered_at < TIMESTAMP '2026-07-01'
    GROUP BY customer_id
)
SELECT
    COUNT(*) AS buyers,
    COUNT(*) FILTER (WHERE n >= 2) AS repeat_buyers,
    ROUND(
        100.0 * COUNT(*) FILTER (WHERE n >= 2)
        / NULLIF(COUNT(*), 0), 2
    ) AS pct
FROM per_customer;
```

**Answer:** `7/10 = 70%`.

### Exercise 3. Find Customers with Zero Valid Purchases

```sql
SELECT c.customer_id, c.customer_name
FROM cohort_customers AS c
WHERE NOT EXISTS (
    SELECT 1
    FROM cohort_orders AS o
    WHERE o.customer_id = c.customer_id
      AND o.order_status = 'PAID'
      AND o.ordered_at < TIMESTAMP '2026-07-01'
)
ORDER BY c.customer_id;
```

**Answer:** customer `10 — Lan`. A `CANCELLED` order does not count as `PAID`.

### Exercise 4. Compute Cohort Sizes

```sql
WITH first_purchases AS (
    SELECT
        customer_id,
        DATE_TRUNC('month', MIN(ordered_at))::date AS cohort_month
    FROM cohort_orders
    WHERE order_status = 'PAID'
      AND ordered_at < TIMESTAMP '2026-07-01'
    GROUP BY customer_id
)
SELECT cohort_month, COUNT(*) AS cohort_size
FROM first_purchases
GROUP BY cohort_month
ORDER BY cohort_month;
```

**Answer:** Jan: 3; Feb: 2; Mar: 2; Apr: 1; May: 1; Jun: 1.

### Exercise 5. Why Does Customer 6 Count as Repeat Yet Have M1 = 0?

**Question:** Customer 6 placed three `PAID` orders in March and none in April. Do they count in the repeat customer rate? Do they count in March cohort M1 retention?

**Answer:** Yes for repeat customer rate (≥2 valid orders). No for M1 retention, because M1 is **April** and they had zero orders in April.

### Exercise 6. Compute January Cohort M1 Retention

```sql
WITH first_purchases AS (
    SELECT
        customer_id,
        DATE_TRUNC('month', MIN(ordered_at))::date AS cohort_month
    FROM cohort_orders
    WHERE order_status = 'PAID'
      AND ordered_at < TIMESTAMP '2026-07-01'
    GROUP BY customer_id
)
SELECT
    COUNT(*) AS cohort_size,
    COUNT(*) FILTER (
        WHERE EXISTS (
            SELECT 1
            FROM cohort_orders AS o
            WHERE o.customer_id = f.customer_id
              AND o.order_status = 'PAID'
              AND o.ordered_at >= TIMESTAMP '2026-02-01'
              AND o.ordered_at <  TIMESTAMP '2026-03-01'
        )
    ) AS retained_m1
FROM first_purchases AS f
WHERE f.cohort_month = DATE '2026-01-01';
```

**Answer:** `cohort_size = 3`, `retained_m1 = 2`; rate `66.67%`.

### Exercise 7. Compute February Cohort M1 Retention

The February cohort consists of customers 4 and 5. Who ordered in March?

**Answer:** only customer 5. Thus M1 = `1/2 = 50%`. Customer 4 placed a second order in **February**, not in March.

### Exercise 8. Compute Active Buyers and Returning Share in April

```sql
WITH first_purchases AS (
    SELECT
        customer_id,
        DATE_TRUNC('month', MIN(ordered_at))::date AS cohort_month
    FROM cohort_orders
    WHERE order_status = 'PAID'
      AND ordered_at < TIMESTAMP '2026-07-01'
    GROUP BY customer_id
),
april_buyers AS (
    SELECT DISTINCT customer_id
    FROM cohort_orders
    WHERE order_status = 'PAID'
      AND ordered_at >= TIMESTAMP '2026-04-01'
      AND ordered_at <  TIMESTAMP '2026-05-01'
)
SELECT
    COUNT(*) AS april_buyers,
    COUNT(*) FILTER (
        WHERE f.cohort_month < DATE '2026-04-01'
    ) AS returning_buyers
FROM april_buyers AS a
JOIN first_purchases AS f
    ON f.customer_id = a.customer_id;
```

**Answer:** 4 buyers, of whom 3 are returning → `75%`.

### Exercise 9. Does 30-Day Repurchase Equal M1 Retention?

**Question:** Customer 2 first bought on `01/20` and again on `02/22`. Customer 5 first bought on `02/28` and again on `03/02`.

**Answer:**

- Customer 2: M1 **yes**, 30-day **no** (33 days).
- Customer 5: M1 **yes**, 30-day **yes** (2 days).

The two metrics define time horizons differently.

### Exercise 10. Why Exclude Customer 11 from the 30-Day Denominator?

**Question:** Cutoff is `06/30`, and customer 11 first bought on `06/20`. Should they be counted as “did not repurchase within 30 days”?

**Answer:** No. They have only been observed for ~10 days, under 30 days. Exclude them from the **eligible denominator** rather than recording a non-repurchase.

### Exercise 11. Compute the 30-Day Repurchase Rate by Hand

There are 9 eligible customers: 1–9. Those placing a second order within 30 days are `1, 4, 5, 6, 7`.

**Answer:** `5/9 ≈ 55.56%`.

### Exercise 12. Distinguish 0% from N/A

As of `06/30`:

- April cohort, M1 is May, zero buyers.
- June cohort, M1 is July, not yet reached.

**Answer:** April cohort M1 is **0%**; June cohort M1 is **N/A**.

### Exercise 13. Avoid Double-Counting Customers with Multiple Monthly Orders

```sql
SELECT
    DATE_TRUNC('month', ordered_at)::date AS month_start,
    COUNT(*) AS orders,
    COUNT(DISTINCT customer_id) AS active_customers
FROM cohort_orders
WHERE order_status = 'PAID'
  AND ordered_at < TIMESTAMP '2026-07-01'
GROUP BY DATE_TRUNC('month', ordered_at)::date
ORDER BY month_start;
```

**Answer:**

| Month | orders | active_customers |
| --- | ---: | ---: |
| 01/2026 | 4 | 3 |
| 02/2026 | 5 | 4 |
| 03/2026 | 6 | 4 |
| 04/2026 | 4 | 4 |
| 05/2026 | 2 | 2 |
| 06/2026 | 2 | 2 |

**Note:** In Section 4's dataset, `PAID` order counts are Jan: 4 (`101,102,201,301`); Feb: 5 (`103,202,401,402,501`); Mar: **6** (`203,502,601,602,603,701`); Apr: 4 (`104,403,702,801`); May: 2 (`503,901`); Jun: 2 (`902,1101`). Total orders = `4 + 5 + 6 + 4 + 2 + 2 = 23`; monthly active customers can be lower than orders because one customer places multiple orders.

### Exercise 14. First-Purchase Cohort vs. Registration Cohort

**Question:** Customer 1 signed up in `12/2025` yet made their first `PAID` purchase in `01/2026`; customer 10 signed up in `04/2026` with no `PAID` purchases yet.

**Answer:** By **purchase cohort**, customer 1 belongs to **`01/2026`** and customer 10 **has no purchase cohort**. By **registration cohort**, customer 1 belongs to **`12/2025`** and customer 10 to **`04/2026`**.

### Exercise 15. Repeat Customer Rate vs. Repeat Order Share

The sample has 10 paying customers and 23 `PAID` orders; 7 customers placed at least two orders.

**Answer:**

- Repeat customer rate: `7/10 = 70%`.
- Share of **second-and-subsequent orders** under our example definition: `(23-10)/23 = 13/23 ≈ 56.52%`.

Both rates are valid, yet measure **different units**.

### Exercise 16. Finding the Highest M1 Cohort

From Section 16's retention matrix, which cohort has the highest observed M1?

**Answer:** Cohort **05/2026** has M1 = 100%, yet its size is **1 customer**. Small sample sizes fluctuate wildly; never declare a cohort “best” from a single observation.

### Exercise 17. Handling a REFUNDED Order

Customer 3 has a `PAID` order in January and a `REFUNDED` order in February. Under this lesson's rules, do they count for M1 retention or as a repeat customer?

**Answer:** Neither. They have only one `PAID` order; the `REFUNDED` row is excluded from valid purchase events. If your business uses different refund semantics, redefine the valid order source accordingly.

### Exercise 18. Monthly Revenue

```sql
SELECT
    DATE_TRUNC('month', ordered_at)::date AS activity_month,
    COUNT(*) AS paid_orders,
    COUNT(DISTINCT customer_id) AS active_customers,
    SUM(amount) AS paid_amount
FROM cohort_orders
WHERE order_status = 'PAID'
  AND ordered_at < TIMESTAMP '2026-07-01'
GROUP BY DATE_TRUNC('month', ordered_at)::date
ORDER BY activity_month;
```

**Monthly revenue answers:** Jan **440**, Feb **430**, Mar **550**, Apr **325**, May **130**, Jun **135**; total **2010**.

## 38. Reusable Cohort Summary Query Pattern

If you need a clean starting point to build broader cohort reports, start from a **customer-grain** CTE:

```sql
WITH
params AS (
    SELECT TIMESTAMP '2026-07-01 00:00:00'
        AS as_of_exclusive
),
paid_orders AS (
    SELECT
        o.order_id,
        o.customer_id,
        o.ordered_at,
        o.amount
    FROM cohort_orders AS o
    CROSS JOIN params AS p
    WHERE o.order_status = 'PAID'
      AND o.ordered_at < p.as_of_exclusive
),
customer_summary AS (
    SELECT
        customer_id,
        MIN(ordered_at) AS first_paid_at,
        DATE_TRUNC('month', MIN(ordered_at))::date AS cohort_month,
        COUNT(*) AS paid_order_count,
        SUM(amount) AS total_paid_amount
    FROM paid_orders
    GROUP BY customer_id
)
SELECT
    cohort_month,
    COUNT(*) AS cohort_size,
    COUNT(*) FILTER (
        WHERE paid_order_count >= 2
    ) AS repeat_customers,
    ROUND(
        100.0 * COUNT(*) FILTER (
            WHERE paid_order_count >= 2
        ) / NULLIF(COUNT(*), 0),
        2
    ) AS ever_repeat_pct,
    SUM(total_paid_amount) AS observed_cohort_revenue
FROM customer_summary
GROUP BY cohort_month
ORDER BY cohort_month;
```

This produces **one row per cohort** with:

- `cohort_size`.
- `repeat_customers` as of cutoff.
- `ever_repeat_pct`.
- `observed_cohort_revenue` as of cutoff.

**Limitation:** `ever_repeat_pct` and observed revenue up to cutoff depend on **cohort age**. For fair cross-cohort quality comparisons, build **M1/M2 retention** or **fixed 30/60/90-day windows** as shown earlier.

## 39. Summary: Picking the Right “Retention Rate”

A broad question like “do customers come back?” must be pinned down before building a dashboard:

| Actual Question | Appropriate Metric |
| --- | --- |
| Among buyers, how many have bought at least twice? | **Repeat customer rate** |
| Did month X first-time buyers purchase again in month X+1? | **Cohort M1 purchase retention** |
| Did they place a second order within 30 days of first purchase? | **30-day repurchase rate**, eligible cohorts only |
| Among month T buyers, how many had bought prior to T? | **Returning buyer share** |
| Did previously inactive customers come back this month? | **Reactivation rate** per inactivity definition |
| How much revenue did a cohort generate in M1/M2? | **Cohort revenue by period** |
| By end of M2, how many cohort customers placed a second order? | **Cumulative repurchase by M2** |

Keep this SQL pipeline sequence in mind:

1. **Filter valid purchase events** against one consistent cutoff date.
2. **Identify unique customers** with a reliable key.
3. **Find each customer's first purchase** to assign cohorts.
4. **Build customer-months** so each customer counts once per active month.
5. **Compute M0/M1/M2 offsets** from cohort using year × 12 + month difference.
6. **Lock cohort denominators** and separate 0% from N/A periods.
7. **Compute repeat customer rate separately** from per-customer order counts.
8. **Compute 30-day rates separately**, excluding under-observed customers.
9. **Document metric definitions**, statuses, time zones, cutoff dates, and grain.
10. **Test edge cases** such as same-day repeat orders, zero-purchase users, refunds, timestamp ties, and young cohorts.

**Core principle:** In cohort analysis, correctness depends less on `JOIN` or `COUNT` syntax than on **who sits in the denominator, what counts as a valid purchase, what window is observed, and whether each row represents an order or a customer**. Once those rules are explicit, SQL cohort and retention queries become explainable, verifiable metrics teams can trust for decisions.
