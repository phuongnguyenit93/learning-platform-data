# Nested Views and Logic Traceability

A SQL report can look very short:

```sql
SELECT region, month_start, net_revenue, mom_pct
FROM lab_v_region_monthly_trend
ORDER BY region, month_start;
```

Yet `lab_v_region_monthly_trend` might not read the orders table directly. It may read an aggregate view, which reads a refund-adjusted view, which reads a view filtering valid orders. When a dashboard metric looks wrong, the crucial question is not just **"What SQL is in the final view?"** but also:

> **"Which transformation layers did this value pass through, which source rows produced it, and which conditions could cause it to appear, vanish, or double-count?"**

The lesson **"Nested Views and Logic Traceability"**, in the **Views and Intermediate Tables** chapter of the **Database SQL** module, explains how to organize interdependent views while preserving the ability to trace logic, verify metric provenance, assess schema-change impacts, and avoid hiding business bugs behind layers of queries.

We use **PostgreSQL** to build runnable examples from temporary tables up through four view layers. Then we practice both directions of traceability:

- **Backward lineage:** from a report cell → final view → intermediate views → base tables and source rows.
- **Forward impact:** from a changed table/column/filter → which views and reports could be affected.

In addition, this lesson distinguishes ordinary views from materialized views, CTEs, and intermediate tables; introduces reading `pg_get_viewdef`, `pg_rewrite`/`pg_depend`, dependency graphs, execution plans, access permissions, and view-modification scenarios in large systems.

## 1. What Is a View? What Does "Nested" Mean?

A **view** is a named database object representing a query. For an **ordinary view** in PostgreSQL, the database stores the **query definition**, not pre-saved individual result rows like a regular table.

Example:

```sql
CREATE VIEW active_customers AS
SELECT customer_id, customer_name
FROM customers
WHERE is_active = TRUE;
```

Then:

```sql
SELECT customer_id, customer_name
FROM active_customers;
```

looks like querying a table, but `active_customers` is determined by the `SELECT` behind the view definition.

**Nested views** (*view-on-view*) occur when one view references one or more other views:

```sql
CREATE VIEW customer_names AS
SELECT customer_id, customer_name
FROM active_customers;
```

Here `customer_names` depends on `active_customers`, and `active_customers` depends on `customers`.

```text
customer_names (VIEW)
       │
       ▼
active_customers (VIEW)
       │
       ▼
customers (TABLE)
```

### 1.1. Why do teams build multi-layered views?

Because each layer can address **one logical responsibility**:

| Layer | Example responsibility | Question to answer |
|---|---|---|
| Base tables | Store events, customers, transactions | Where do the actual data rows live? |
| Filtering view | Select qualifying rows | Why was this row kept or excluded? |
| Normalization view | Convert units, aggregate refunds, handle `NULL` | How is each output column computed? |
| Aggregation view | Group by region/month, compute metrics | What group does one row represent? |
| Presentation view | Compare periods, rename columns, build KPIs | What does the final report display? |

When layers have clear responsibilities, SQL can be easier to maintain than one giant query. When there are too many layers, vague names, or scattered hidden filters, backward traceability becomes difficult.

### 1.2. An ordinary view is not automatically a physically stored table

In PostgreSQL, the statement:

```sql
SELECT * FROM view_a;
```

does not imply the database reads a "precomputed copy" of `view_a`. The executor typically expands/rewrites the definition and optimizes the query plan. SQL predicates may be pushed down to base tables when valid, or intermediate steps may be chosen by the planner; do not assume each view runs as an independent scan.

A **materialized view** is a different concept: it stores computed results and must be refreshed by its own mechanism. We will compare them in a later section.

## 2. Two Kinds of Lineage: Logic Provenance and Object Dependencies

The word "traceability" or "lineage" spans at least two levels:

**Object dependency lineage**

```text
view_report
   → view_monthly
       → view_order_net
           → view_paid_orders
               → orders
               → customers
           → refunds
```

This answers: **Which tables/views does view A depend on?** It is essential when altering schemas, finding impacted components, and planning migrations.

**Row/column-level data lineage**

```text
report.net_revenue = 420
    = SUM(order_net.net_amount)
    = (300 - 80) + (200 - 0)
    = 2 orders + 2 refund events on one order
```

This answers: **Which specific rows and transformations produced this value?** It is essential for explaining reports, accounting reconciliation, and investigating wrong numbers.

### 2.1. Comparison table

| Question | Object dependency lineage | Data lineage |
|---|---|---|
| Which views read the `orders` table? | Yes | Not the main focus |
| If column `amount` changes, which reports are impacted? | Yes | Complementary |
| Why is July South equal to 420? | Only finds the dependency path | Needs rows, filters, and formulas |
| Where was a row filtered out? | Not enough | Must inspect `WHERE`, `JOIN`, `HAVING` per layer |
| Were rows multiplied after a `JOIN`? | Not enough | Must compare grain and row counts |
| Can the graph be built automatically? | Usually yes, from catalog | Only partially; requires SQL and domain knowledge |

**Catalog dependencies** alone cannot explain how a number was computed. They know "a dependency exists" but not the business semantics of `SUM`, `CASE`, timestamps, custom functions, or external data.

## 3. Reading the Multi-Layer Diagram Before Writing SQL

In this hands-on lab, the net-revenue report is structured as:

```text
                       ┌──────────────────────┐
                       │ lab_customers (TABLE)│
                       └──────────┬───────────┘
                                  │
┌────────────────────────┐        │
│ lab_orders (TABLE)     ├────────┤
└────────────────────────┘        ▼
                     ┌────────────────────────────┐
                     │ lab_v_paid_orders (VIEW)   │
                     │ PAID orders + region + mo. │
                     └──────────────┬─────────────┘
                                    │
┌────────────────────────┐          │
│ lab_refunds (TABLE)    ├──────────┤
└────────────────────────┘          ▼
                     ┌────────────────────────────┐
                     │ lab_v_order_net (VIEW)     │
                     │ sum refunds per order, net │
                     └──────────────┬─────────────┘
                                    │
                                    ▼
                     ┌────────────────────────────┐
                     │ lab_v_region_monthly       │
                     │ (VIEW): SUM by region/mo.  │
                     └──────────────┬─────────────┘
                                    │
                                    ▼
                     ┌────────────────────────────┐
                     │ lab_v_region_monthly_trend │
                     │ (VIEW): vs. prior period   │
                     └──────────────┬─────────────┘
                                    │
                                    ▼
                         Dashboard / API / SELECT
```

Reading **top-down** traces the data flow. Reading **bottom-up** traces the investigation: "Where did this dashboard number come from?"

### 3.1. The concept of grain

Before each layer, know **what one row represents**:

| Object | One row represents |
|---|---|
| `lab_orders` | One order |
| `lab_refunds` | One refund event |
| `lab_v_paid_orders` | One qualifying `PAID` order |
| `lab_v_order_net` | One `PAID` order with its **total** refunds |
| `lab_v_region_monthly` | One `(region, month_start)` pair |
| `lab_v_region_monthly_trend` | One `(region, month_start)` pair, plus prior-period figures |

If you misunderstand grain, a `JOIN` can multiply rows and cause `SUM` to report inflated numbers. This is a leading reason nested views become hard to trace.

## 4. Preparing the PostgreSQL Sample Dataset

Open a fresh PostgreSQL test session. All core tables and views in this lesson are created as `TEMP`, without touching real business tables.

### 4.1. Customers, orders, and refund events tables

```sql
CREATE TEMP TABLE lab_customers (
    customer_id INTEGER PRIMARY KEY,
    customer_name TEXT NOT NULL,
    region TEXT NOT NULL,
    is_active BOOLEAN NOT NULL DEFAULT TRUE
);

CREATE TEMP TABLE lab_orders (
    order_id INTEGER PRIMARY KEY,
    customer_id INTEGER NOT NULL
        REFERENCES lab_customers(customer_id),
    ordered_at TIMESTAMPTZ NOT NULL,
    order_status TEXT NOT NULL
        CHECK (order_status IN ('PAID', 'PENDING', 'REFUNDED')),
    amount NUMERIC(12, 2) NOT NULL CHECK (amount >= 0)
);

CREATE TEMP TABLE lab_refunds (
    refund_id INTEGER PRIMARY KEY,
    order_id INTEGER NOT NULL
        REFERENCES lab_orders(order_id),
    refund_amount NUMERIC(12, 2) NOT NULL
        CHECK (refund_amount > 0)
);
```

In this model, **the customers table is not a revenue table**; it simply supplies the `region` attribute. Refund events live in a separate table and can have **multiple events for the same order**.

### 4.2. Inserting data

```sql
INSERT INTO lab_customers
    (customer_id, customer_name, region, is_active)
VALUES
    (1, 'An',   'North', TRUE),
    (2, 'Bình', 'North', TRUE),
    (3, 'Chi',  'South', TRUE),
    (4, 'Dũng', 'South', TRUE),
    (5, 'Hà',   'North', FALSE);

INSERT INTO lab_orders
    (order_id, customer_id, ordered_at, order_status, amount)
VALUES
    (101, 1, TIMESTAMPTZ '2026-07-03 09:00:00+07', 'PAID',      500),
    (102, 1, TIMESTAMPTZ '2026-07-05 09:00:00+07', 'PENDING',   200),
    (103, 2, TIMESTAMPTZ '2026-07-06 09:00:00+07', 'PAID',      700),
    (104, 3, TIMESTAMPTZ '2026-07-10 09:00:00+07', 'PAID',      300),
    (105, 4, TIMESTAMPTZ '2026-08-01 09:00:00+07', 'PAID',      600),
    (106, 2, TIMESTAMPTZ '2026-08-02 09:00:00+07', 'REFUNDED',  100),
    (107, 3, TIMESTAMPTZ '2026-07-18 09:00:00+07', 'PAID',      200),
    (108, 1, TIMESTAMPTZ '2026-08-05 09:00:00+07', 'PAID',      400),
    (109, 2, TIMESTAMPTZ '2026-08-12 09:00:00+07', 'PAID',      300),
    (110, 4, TIMESTAMPTZ '2026-10-01 09:00:00+07', 'PAID',      900);

INSERT INTO lab_refunds
    (refund_id, order_id, refund_amount)
VALUES
    (1, 103, 100),
    (2, 104,  50),
    (3, 104,  30),
    (4, 108,  25),
    (5, 110, 100),
    (6, 106,  20);
```

`PAID` orders: `101, 103, 104, 105, 107, 108, 109, 110` (**8 orders**). Order `102` is `PENDING`; order `106` has status `REFUNDED`, so it **does not participate in the sample metric when Layer 1 selects only `PAID`**.

> **Lesson business rule:** "Net value of orders currently in status `PAID`, grouped by order month in `Asia/Ho_Chi_Minh`, equals order amount minus the sum of recorded refund events." This is an **illustrative** metric; it does not automatically match accounting revenue or net value in every real system. If `REFUNDED` represents a previously paid order that should be included in revenue-minus-refunds, the actual status filter would have to be redefined.

### 4.3. Inspecting raw data

```sql
SELECT order_id, customer_id, order_status, amount
FROM lab_orders
ORDER BY order_id;

SELECT order_id, COUNT(*) AS refund_events,
       SUM(refund_amount) AS total_refunded
FROM lab_refunds
GROUP BY order_id
ORDER BY order_id;
```

For order `104`, the refunds table has **2 rows**: `50` and `30`; total refunded is `80`. If you join order `104` directly to refunds without pre-aggregating, **the order amount 300** will appear **twice** in the joined result. We will intentionally handle this in Layer 2.

## 5. Layer 1: View Filtering Valid Orders and Attaching Period Keys

Each row of Layer 1 still represents **one order**, enriched with region and month.

```sql
CREATE TEMP VIEW lab_v_paid_orders AS
SELECT
    o.order_id,
    o.customer_id,
    c.customer_name,
    c.region,
    DATE_TRUNC(
        'month',
        o.ordered_at AT TIME ZONE 'Asia/Ho_Chi_Minh'
    )::date AS month_start,
    o.ordered_at,
    o.amount AS gross_amount
FROM lab_orders AS o
JOIN lab_customers AS c
    ON c.customer_id = o.customer_id
WHERE o.order_status = 'PAID';
```

Test reading it:

```sql
SELECT order_id, region, month_start, gross_amount
FROM lab_v_paid_orders
ORDER BY order_id;
```

Expected output:

| order_id | region | month_start | gross_amount |
|---:|---|---|---:|
| 101 | North | 2026-07-01 | 500 |
| 103 | North | 2026-07-01 | 700 |
| 104 | South | 2026-07-01 | 300 |
| 105 | South | 2026-08-01 | 600 |
| 107 | South | 2026-07-01 | 200 |
| 108 | North | 2026-08-01 | 400 |
| 109 | North | 2026-08-01 | 300 |
| 110 | South | 2026-10-01 | 900 |

### 5.1. Decisions "hidden" inside Layer 1

This view embeds three logical decisions:

1. `WHERE o.order_status = 'PAID'`: keeps only `PAID` orders; `PENDING` and `REFUNDED` are excluded.
2. `JOIN lab_customers`: fetches `region` from customers via `customer_id`.
3. `DATE_TRUNC` after `AT TIME ZONE`: buckets timestamps into **months in Vietnam time**, rather than defaulting to the database session's time zone.

When a report is missing an order, **Layer 1** is the first place to check: Is the order `PAID`? Does the customer match the foreign key? Which month/region was it assigned to?

### 5.2. Grain and row count

Because `lab_orders.order_id` is a primary key, `lab_customers.customer_id` is a primary key, the `JOIN` matches one valid customer per order, and the view has no `GROUP BY`, Layer 1 preserves **one row per `PAID` order**.

```sql
SELECT
    COUNT(*) AS row_count,
    COUNT(DISTINCT order_id) AS distinct_orders
FROM lab_v_paid_orders;
-- 8 and 8.
```

In a real system, if a `JOIN` to an attribute table has **multiple rows per customer**, the row count can grow. A view named "paid orders" does not self-enforce one row per order; you must verify keys and relationships.

### 5.3. Why not filter `c.is_active = TRUE`?

An inactive customer may still have valid historical orders. Adding `c.is_active = TRUE` to a revenue view could **erase historical revenue** simply because an account was later deactivated.

If the business truly wants "revenue from active customers," state that explicitly in the metric definition and distinguish **current status** from **status at order time**.

## 6. Layer 2: View Normalizing Net Amount per Order

Layer 2 builds on Layer 1 and the refund events table. Because an order can have multiple refund events, we must **aggregate refunds to one row per `order_id`** before joining.

```sql
CREATE TEMP VIEW lab_v_order_net AS
WITH refund_totals AS (
    SELECT
        order_id,
        SUM(refund_amount) AS refunded_amount
    FROM lab_refunds
    GROUP BY order_id
)
SELECT
    p.order_id,
    p.customer_id,
    p.customer_name,
    p.region,
    p.month_start,
    p.ordered_at,
    p.gross_amount,
    COALESCE(r.refunded_amount, 0::numeric) AS refunded_amount,
    p.gross_amount
        - COALESCE(r.refunded_amount, 0::numeric) AS net_amount
FROM lab_v_paid_orders AS p
LEFT JOIN refund_totals AS r
    ON r.order_id = p.order_id;
```

### 6.1. Responsibilities of Layer 2

- **Does not** decide which orders are `PAID`: Layer 1 already handles that.
- **Does** decide how refunds are totaled: `SUM` all refund events per `order_id`.
- **Does** decide what happens when there are no refund events: use **0** via `COALESCE`.
- **Does** define net value: `net_amount = gross_amount - refunded_amount`.
- **Preserves** the one-row-per-`PAID`-order grain, provided `refund_totals` has at most one row per `order_id`.

### 6.2. Concrete results

```sql
SELECT
    order_id, region, month_start,
    gross_amount, refunded_amount, net_amount
FROM lab_v_order_net
ORDER BY order_id;
```

| order_id | region | month | gross | refunded | net |
|---:|---|---|---:|---:|---:|
| 101 | North | 2026-07 | 500 | 0 | 500 |
| 103 | North | 2026-07 | 700 | 100 | 600 |
| 104 | South | 2026-07 | 300 | 80 | 220 |
| 105 | South | 2026-08 | 600 | 0 | 600 |
| 107 | South | 2026-07 | 200 | 0 | 200 |
| 108 | North | 2026-08 | 400 | 25 | 375 |
| 109 | North | 2026-08 | 300 | 0 | 300 |
| 110 | South | 2026-10 | 900 | 100 | 800 |

### 6.3. Tracing `net_amount = 220` for order 104 backward

```text
lab_v_order_net.net_amount for order 104
      = gross_amount - refunded_amount
      = 300 - (50 + 30)
      = 220

gross_amount 300 → lab_orders(order_id=104)
refund 50       → lab_refunds(refund_id=2, order_id=104)
refund 30       → lab_refunds(refund_id=3, order_id=104)
region South    → lab_customers(customer_id=3)
month July      → lab_orders.ordered_at + Asia/Ho_Chi_Minh
```

This is **value-level lineage**, not merely a table-view diagram.

## 7. The Row-Multiplication Trap When Joining One-to-Many Tables

This is an extremely common bug in multi-layer views. If you skip the `refund_totals` CTE and join directly:

```sql
-- Illustrates broken logic if you later SUM(gross_amount) after joining.
SELECT
    p.order_id,
    p.gross_amount,
    r.refund_amount
FROM lab_v_paid_orders AS p
LEFT JOIN lab_refunds AS r
    ON r.order_id = p.order_id
WHERE p.order_id = 104
ORDER BY r.refund_id;
```

Result:

| order_id | gross_amount | refund_amount |
|---:|---:|---:|
| 104 | 300 | 50 |
| 104 | 300 | 30 |

If you continue with:

```sql
SELECT
    p.order_id,
    SUM(p.gross_amount) AS wrong_gross,
    SUM(r.refund_amount) AS refund_total
FROM lab_v_paid_orders AS p
LEFT JOIN lab_refunds AS r
    ON r.order_id = p.order_id
WHERE p.order_id = 104
GROUP BY p.order_id;
-- wrong_gross = 600; refund_total = 80.
```

The refund total `80` is right, but `gross = 600` is wrong because **300 was counted twice**. A downstream dashboard taking `SUM(wrong_gross - refund_total)` reports wrong numbers with zero SQL errors.

### 7.1. Diagnosing the source of the bug

| Symptom | Possible cause |
|---|---|
| Order totals jump unexpectedly | Joining one order to multiple line items/refunds |
| `COUNT(*)` exceeds `COUNT(DISTINCT order_id)` | Grain shifted from "one order" to "one order × event" |
| `SUM(DISTINCT amount)` seems to fix some cases | **Not** a general solution; two distinct orders with the same amount get collapsed |
| Bug affects only certain orders | Only orders with multiple child rows get multiplied |
| Final view is wrong while Layer 1 is right | Inspect step-by-step where joins and aggregations occur |

**Sustainable fix:** define the **target grain**, aggregate many-side tables to the matching key before joining, and verify uniqueness of intermediate keys.

## 8. Layer 3: View Aggregating by Region and Month

Layer 3 raises the grain from **one order** to **one region–month pair**:

```sql
CREATE TEMP VIEW lab_v_region_monthly AS
SELECT
    region,
    month_start,
    COUNT(*) AS paid_orders,
    SUM(gross_amount) AS gross_revenue,
    SUM(refunded_amount) AS refunded_amount,
    SUM(net_amount) AS net_revenue
FROM lab_v_order_net
GROUP BY region, month_start;
```

Inspect results:

```sql
SELECT
    region, month_start, paid_orders,
    gross_revenue, refunded_amount, net_revenue
FROM lab_v_region_monthly
ORDER BY region, month_start;
```

Expected output:

| region | month_start | paid_orders | gross_revenue | refunded_amount | net_revenue |
|---|---|---:|---:|---:|---:|
| North | 2026-07-01 | 2 | 1200 | 100 | 1100 |
| North | 2026-08-01 | 2 | 700 | 25 | 675 |
| South | 2026-07-01 | 2 | 500 | 80 | 420 |
| South | 2026-08-01 | 1 | 600 | 0 | 600 |
| South | 2026-10-01 | 1 | 900 | 100 | 800 |

### 8.1. Meaning of each column

`paid_orders` is the **count of `PAID` order rows** in the group, not distinct customers.

`gross_revenue` is `SUM(gross_amount)` of orders retained from Layer 1.

`refunded_amount` is `SUM` of **per-order refund totals** from Layer 2, not `SUM` of refund events over an unnormalized join.

`net_revenue` equals:

```text
SUM(net_amount)
= SUM(gross_amount - refunded_amount)
= gross_revenue - refunded_amount
```

In this example all columns are non-`NULL` `NUMERIC` values per order row. In real systems with missing values, define what `NULL` means; do not blindly assume addition and subtraction behave identically.

### 8.2. Tracing `South / July / net_revenue = 420`

```text
lab_v_region_monthly
  region = South
  month_start = 2026-07-01
  net_revenue = 420
             │
             ▼
SUM(net_amount) of 2 rows in lab_v_order_net
  order 104: gross 300 - refund (50+30) = 220
  order 107: gross 200 - refund 0       = 200
             │
             ▼
                          220 + 200 = 420
```

To verify row by row:

```sql
SELECT
    order_id, customer_id, region, month_start,
    gross_amount, refunded_amount, net_amount
FROM lab_v_order_net
WHERE region = 'South'
  AND month_start = DATE '2026-07-01'
ORDER BY order_id;
```

### 8.3. What about a region–month pair with zero orders?

`GROUP BY` over existing rows **does not synthesize empty groups**. For example, North had no `PAID` orders in October, so no `('North', '2026-10-01')` row exists in this view.

If a report must show **0** for every valid month, you need a **calendar spine** combined with a region catalog and data-completeness flags. Do not try to paper over missing months with `LAG()` alone.

## 9. Layer 4: View Comparing Each Month with the Prior Period

The final layer retrieves the prior month's revenue **only if it is the immediately preceding calendar month**. Be careful: `LAG()` grabs the **preceding row**, which does not guarantee it is the **previous calendar month** when months are missing.

```sql
CREATE TEMP VIEW lab_v_region_monthly_trend AS
WITH ordered_months AS (
    SELECT
        m.region,
        m.month_start,
        m.paid_orders,
        m.gross_revenue,
        m.refunded_amount,
        m.net_revenue,
        LAG(m.month_start) OVER (
            PARTITION BY m.region
            ORDER BY m.month_start
        ) AS previous_observed_month,
        LAG(m.net_revenue) OVER (
            PARTITION BY m.region
            ORDER BY m.month_start
        ) AS previous_observed_net
    FROM lab_v_region_monthly AS m
)
SELECT
    region,
    month_start,
    paid_orders,
    gross_revenue,
    refunded_amount,
    net_revenue,
    previous_observed_month,
    CASE
        WHEN previous_observed_month =
             (month_start - INTERVAL '1 month')::date
        THEN previous_observed_net
        ELSE NULL::numeric
    END AS previous_calendar_net,
    CASE
        WHEN previous_observed_month =
             (month_start - INTERVAL '1 month')::date
        THEN net_revenue - previous_observed_net
        ELSE NULL::numeric
    END AS mom_change,
    CASE
        WHEN previous_observed_month =
             (month_start - INTERVAL '1 month')::date
         AND previous_observed_net <> 0
        THEN ROUND(
            100.0 * (net_revenue - previous_observed_net)
            / previous_observed_net,
            2
        )
        ELSE NULL::numeric
    END AS mom_pct
FROM ordered_months;
```

View the report:

```sql
SELECT
    region, month_start, net_revenue,
    previous_observed_month, previous_calendar_net,
    mom_change, mom_pct
FROM lab_v_region_monthly_trend
ORDER BY region, month_start;
```

Expected output:

| region | month | net | previous observed | previous calendar net | MoM change | MoM % |
|---|---|---:|---|---:|---:|---:|
| North | 2026-07 | 1100 | `NULL` | `NULL` | `NULL` | `NULL` |
| North | 2026-08 | 675 | 2026-07 | 1100 | -425 | -38.64 |
| South | 2026-07 | 420 | `NULL` | `NULL` | `NULL` | `NULL` |
| South | 2026-08 | 600 | 2026-07 | 420 | +180 | +42.86 |
| South | 2026-10 | 800 | 2026-08 | `NULL` | `NULL` | `NULL` |

### 9.1. Why does October South have `previous_calendar_net = NULL`?

South has no September row in the aggregate view. `LAG` sees the preceding row as **August**, whereas the previous calendar month for October is **September**.

```text
South:
2026-07 → net 420
2026-08 → net 600
2026-09 → no row
2026-10 → net 800

LAG at October       → August (previous row)
Calendar MoM         → September (missing)
```

The final view explicitly checks:

```sql
previous_observed_month =
    (month_start - INTERVAL '1 month')::date
```

If that fails, `mom_change` and `mom_pct` return `NULL`, preventing us from **labeling an October-vs-August comparison as "month-over-month."**

### 9.2. `NULL` here does not necessarily mean September revenue was 0

Distinguish two cases:

- September data is finalized and **had zero `PAID` orders** → if the metric is defined over transactions, a calendar spine can fill **0**.
- September **has not been loaded / data is incomplete** → it must remain **unknown**.
- The current aggregate view contains only observed groups and lacks completeness metadata → we cannot blindly treat missing groups as 0.

To compute accurate MoM across every month, add a calendar spine and period-status metadata, then run `LAG` over **a complete grid of one row per region–month pair**.

### 9.3. Why not put an outer `ORDER BY` inside the final view?

Let consumers decide presentation order:

```sql
SELECT *
FROM lab_v_region_monthly_trend
ORDER BY region, month_start;
```

Ordering inside `OVER (ORDER BY month_start)` determines **the neighboring row for `LAG`**, whereas final output order requires `ORDER BY` in the consumer's `SELECT`. A view cannot guarantee callers see rows in a given order unless they sort in the outer query.

## 10. Reading the Dependency Chain Systematically

After running the four `CREATE TEMP VIEW` statements, the object graph is:

```text
lab_v_region_monthly_trend
            │
            ▼
lab_v_region_monthly
            │
            ▼
lab_v_order_net ───────────→ lab_refunds
            │
            ▼
lab_v_paid_orders ─────────→ lab_customers
            │
            ▼
        lab_orders
```

Arrows here mean **"the definition on the left reads/references the object on the right."** They do not promise the optimizer executes each layer sequentially into physical intermediate tables.

### 10.1. Which change at which layer affects which columns?

| Change | Potentially affected columns/results |
|---|---|
| Changing `lab_orders.order_status` from `PAID` to `PENDING` | Order dropped at Layer 1; all downstream totals may change |
| Changing `lab_customers.region` | Order may move to another region; both regions' totals change |
| Changing `lab_orders.amount` | `gross_amount`, `net_amount`, all related totals and MoM change |
| Adding a `lab_refunds` row for a `PAID` order | `refunded_amount`, `net_amount`, region/month metrics change |
| Changing the `PAID` filter in Layer 1 | Order counts and totals from Layer 2 upward may change |
| Changing the `net_amount` formula in Layer 2 | `net_revenue` in Layer 3 and MoM in Layer 4 change |
| Changing the grouping key in Layer 3 | Grain, row counts, and Layer 4 windows may change |
| Changing `PARTITION BY`/`ORDER BY` in Layer 4 | MoM may pair wrong regions/periods even while Layer 3 totals stay correct |

The **dependency graph** narrows down the affected paths, while the **formulas and data at each layer** tell you the exact impact.

## 11. Tracing a Value Backward from the Dashboard

Suppose a user asks:

> "Why does South in July 2026 have net revenue 420 instead of 500?"

Diagnostic workflow should proceed **outside-in**.

### Step 1 — Confirm the value in the final view

```sql
SELECT region, month_start, gross_revenue,
       refunded_amount, net_revenue
FROM lab_v_region_monthly_trend
WHERE region = 'South'
  AND month_start = DATE '2026-07-01';
-- gross=500, refund=80, net=420.
```

### Step 2 — Check the preceding aggregate view

```sql
SELECT region, month_start, paid_orders,
       gross_revenue, refunded_amount, net_revenue
FROM lab_v_region_monthly
WHERE region = 'South'
  AND month_start = DATE '2026-07-01';
-- paid_orders=2, gross=500, refund=80, net=420.
```

If Layer 3 already reports 420, there is no need to suspect `LAG` in Layer 4 for **the month's net value**; `LAG` only computes period-comparison columns.

### Step 3 — Inspect individual normalized orders

```sql
SELECT order_id, gross_amount,
       refunded_amount, net_amount
FROM lab_v_order_net
WHERE region = 'South'
  AND month_start = DATE '2026-07-01'
ORDER BY order_id;
-- 104: 300 - 80 = 220
-- 107: 200 -  0 = 200
```

### Step 4 — Inspect source refund events

```sql
SELECT refund_id, order_id, refund_amount
FROM lab_refunds
WHERE order_id IN (104, 107)
ORDER BY order_id, refund_id;
-- Refund 2: 50 for order 104
-- Refund 3: 30 for order 104
```

### Step 5 — Document the calculation

```text
South, July 2026
  order 104: 300 - 50 - 30 = 220
  order 107: 200            = 200
  total net                 = 420
```

That gives an **explainable lineage chain**: identifying both the formulas and the **source rows**.

## 12. Tracing Forward When a Source Row Changes

Suppose someone updates `lab_refunds.refund_amount` for `refund_id = 3` from 30 to 40. The logical impact path is:

```text
lab_refunds.refund_id=3
      │ +10 refund
      ▼
lab_v_order_net.order_id=104
      │ net drops from 220 to 210
      ▼
lab_v_region_monthly(South, July)
      │ net drops from 420 to 410
      ▼
lab_v_region_monthly_trend
      ├── South July net = 410
      └── South August MoM changes because July baseline changed
```

To test without persisting data:

```sql
BEGIN;

UPDATE lab_refunds
SET refund_amount = 40
WHERE refund_id = 3
RETURNING refund_id, order_id, refund_amount;

SELECT region, month_start, net_revenue, mom_change, mom_pct
FROM lab_v_region_monthly_trend
WHERE region = 'South'
ORDER BY month_start;

ROLLBACK;
```

Inside a transaction, an ordinary view reads source data within the current transaction context, so it reflects uncommitted changes made by that transaction. After `ROLLBACK`, values return to the original sample dataset.

**Ripple effect:** a change in July does not just change **July**—it also alters **August MoM**. That is a **prior-period value dependency**, not merely a view-to-view dependency.

## 13. Reading a View Definition from the Catalog

A long-lived system may have hundreds of views written by people who have since left. Never guess internal SQL solely from a name like `v_report`.

### 13.1. `pg_get_viewdef`

PostgreSQL can display the query defining a view:

```sql
SELECT pg_get_viewdef(
    'pg_temp.lab_v_region_monthly_trend'::regclass,
    true
) AS view_sql;
```

`pg_temp` is a special schema alias referencing **the current session's temporary schema** in PostgreSQL. Since this lesson's views were created as `TEMP`, using `pg_temp` locates the right view in the hands-on session.

Passing `true` requests more readable formatting; the displayed formatting may differ from the original SQL input. This is the **definition currently stored by the database**, and it does not necessarily preserve original comments or indentation.

### 13.2. Listing temporary views and definitions

```sql
SELECT
    schemaname,
    viewname,
    definition
FROM pg_views
WHERE schemaname = (
    SELECT nspname
    FROM pg_namespace
    WHERE oid = pg_my_temp_schema()
)
ORDER BY viewname;
```

`pg_views` lists ordinary view definitions. In production, filter by your application schema (e.g., `reporting`) instead of scanning all schemas.

### 13.3. `information_schema.views`

A more standard-SQL approach:

```sql
SELECT
    table_schema,
    table_name,
    view_definition
FROM information_schema.views
WHERE table_schema = (
    SELECT nspname
    FROM pg_namespace
    WHERE oid = pg_my_temp_schema()
)
ORDER BY table_name;
```

`information_schema` is helpful for cross-DBMS metadata queries, but **does not expose all dependency details or PostgreSQL-specific options**. The contents of `view_definition` are also subject to visibility/permission rules.

### 13.4. Listing output columns

```sql
SELECT
    table_name,
    column_name,
    ordinal_position,
    data_type
FROM information_schema.columns
WHERE table_schema = (
    SELECT nspname
    FROM pg_namespace
    WHERE oid = pg_my_temp_schema()
)
  AND table_name LIKE 'lab_v_%'
ORDER BY table_name, ordinal_position;
```

Metadata queries may be restricted by tool/role permissions. They reveal the **output column contract**, but do not explain which formula produced `net_revenue`.

## 14. Tracing Direct Dependencies with `pg_rewrite` and `pg_depend`

In PostgreSQL, view dependencies are tied to **query rewrite rules**, typically the `_RETURN` rule. Scanning `pg_class` by view name without inspecting `pg_rewrite`/`pg_depend` misses key structure.

The following query finds **direct dependency edges** for the temporary views in this lesson:

```sql
SELECT DISTINCT
    view_ns.nspname AS view_schema,
    view_rel.relname AS view_name,
    ref_ns.nspname AS referenced_schema,
    ref_rel.relname AS referenced_object,
    CASE ref_rel.relkind
        WHEN 'r' THEN 'table'
        WHEN 'p' THEN 'partitioned table'
        WHEN 'v' THEN 'view'
        WHEN 'm' THEN 'materialized view'
        ELSE ref_rel.relkind::text
    END AS referenced_kind
FROM pg_rewrite AS rw
JOIN pg_class AS view_rel
    ON view_rel.oid = rw.ev_class
JOIN pg_namespace AS view_ns
    ON view_ns.oid = view_rel.relnamespace
JOIN pg_depend AS dep
    ON dep.classid = 'pg_rewrite'::regclass
   AND dep.objid = rw.oid
   AND dep.refclassid = 'pg_class'::regclass
   AND dep.deptype = 'n'
JOIN pg_class AS ref_rel
    ON ref_rel.oid = dep.refobjid
JOIN pg_namespace AS ref_ns
    ON ref_ns.oid = ref_rel.relnamespace
WHERE rw.rulename = '_RETURN'
  AND view_rel.relkind = 'v'
  AND view_ns.oid = pg_my_temp_schema()
  AND ref_rel.oid <> view_rel.oid
ORDER BY view_name, referenced_object;
```

### 14.1. Meaning of the system catalogs

| Catalog | Role |
|---|---|
| `pg_class` | Relation objects: tables, views, materialized views, etc. |
| `pg_namespace` | Object schemas |
| `pg_rewrite` | Rewrite rules; views are represented via query rules |
| `pg_depend` | Records dependencies between catalog objects/components |
| `pg_get_viewdef` | Reconstructs a view's query definition |

`dep.refobjid` identifies the **referenced** relation. `DISTINCT` collapses multiple per-column or per-expression dependency entries into **one object-level edge**.

### 14.2. Expected output structure

```text
lab_v_paid_orders          → lab_orders
lab_v_paid_orders          → lab_customers
lab_v_order_net            → lab_v_paid_orders
lab_v_order_net            → lab_refunds
lab_v_region_monthly       → lab_v_order_net
lab_v_region_monthly_trend → lab_v_region_monthly
```

These edges represent **direct dependencies**. For instance, `lab_v_region_monthly_trend` does not reference `lab_orders` directly in its SQL, yet it **depends on it indirectly** through the chain.

### 14.3. Catalogs are not business-logic explainers

The dependency query above has limitations:

- It builds **object-to-object relationships**, not formulas explaining why a metric equals 420.
- It cannot detect external data sources, HTTP-calling functions, dynamic SQL inside applications, or ETL pipelines.
- When a view calls a SQL/PLpgSQL function, dependencies on **tables queried inside that function** may not appear as simple view-to-table `FROM` edges.
- A view might depend on **functions/types/collations** in addition to tables in `FROM`.
- Catalog output depends on PostgreSQL version, visibility permissions, and object types.

Therefore, use catalogs to **narrow the scope**; use SQL definitions, schemas, domain rules, and actual data to **explain**.

## 15. Using a Recursive CTE to Walk All Layers

With dozens of nested views, reading each definition by hand is slow. You can **traverse the dependency graph recursively**.

The following example starts from `lab_v_region_monthly_trend` and walks referenced relations:

```sql
WITH RECURSIVE
edges AS (
    SELECT DISTINCT
        rw.ev_class AS from_oid,
        dep.refobjid AS to_oid
    FROM pg_rewrite AS rw
    JOIN pg_depend AS dep
        ON dep.classid = 'pg_rewrite'::regclass
       AND dep.objid = rw.oid
       AND dep.refclassid = 'pg_class'::regclass
       AND dep.deptype = 'n'
    WHERE rw.rulename = '_RETURN'
      AND rw.ev_class <> dep.refobjid
),
walk AS (
    SELECT
        'pg_temp.lab_v_region_monthly_trend'::regclass::oid
            AS object_oid,
        0 AS depth,
        ARRAY[
            'pg_temp.lab_v_region_monthly_trend'::regclass::oid
        ] AS visited

    UNION ALL

    SELECT
        e.to_oid,
        w.depth + 1,
        w.visited || e.to_oid
    FROM walk AS w
    JOIN edges AS e
        ON e.from_oid = w.object_oid
    WHERE NOT e.to_oid = ANY(w.visited)
)
SELECT
    w.depth,
    REPEAT('  ', w.depth)
        || FORMAT('%I.%I', n.nspname, c.relname) AS object_name,
    CASE c.relkind
        WHEN 'r' THEN 'table'
        WHEN 'p' THEN 'partitioned table'
        WHEN 'v' THEN 'view'
        WHEN 'm' THEN 'materialized view'
        ELSE c.relkind::text
    END AS object_kind
FROM walk AS w
JOIN pg_class AS c
    ON c.oid = w.object_oid
JOIN pg_namespace AS n
    ON n.oid = c.relnamespace
ORDER BY w.depth, object_name;
```

### 15.1. How to read it

`depth = 0`: the reporting view itself.

`depth = 1`: objects it uses directly—here `lab_v_region_monthly`.

`depth = 2`: objects used by depth 1—here `lab_v_order_net`.

This continues down to base tables. One object may appear along **multiple paths**, so recursive output is not guaranteed to be a strictly deduplicated list.

### 15.2. Why include `visited`?

```sql
WHERE NOT e.to_oid = ANY(w.visited)
```

prevents revisiting **an OID already present on the current traversal path**, guarding against cycles when walking complex dependency graphs. Normal view chains are dependency-checked by PostgreSQL, but graph-walking queries should still include cycle protection.

### 15.3. `depth` is not the physical execution order

This recursion walks the **definition structure**; it does not tell you:

- How many actual table scans occur.
- Which join executes first.
- Whether sorts/aggregates are actually materialized.
- Execution time or pages read.

To inspect performance, check the query plan using `EXPLAIN`.

### 15.4. Forward tracing (impact analysis)

In `edges` above:

```text
from_oid = dependent view
to_oid   = referenced object
```

To find which views **depend on a base table**, you must **reverse the traversal direction**:

```sql
-- Logical idea:
-- Start from the base table's OID.
-- At each step, match edges.to_oid = current_object_oid,
-- and collect edges.from_oid as the dependent view.
```

You can write a similar recursive CTE, flipping the join condition to:

```sql
JOIN edges AS e
    ON e.to_oid = w.object_oid
```

and stepping to `e.from_oid`. Do not use the backward-traversal direction when looking for **reports impacted** by a base table.

## 16. Column-Level Lineage: Knowing More Than Which Table a View Reads

Consider these column paths:

```text
lab_orders.amount
      ↓ renamed
lab_v_paid_orders.gross_amount
      ↓ passed through
lab_v_order_net.gross_amount
      ↓ SUM
lab_v_region_monthly.gross_revenue
      ↓ passed through
lab_v_region_monthly_trend.gross_revenue
```

This is **column lineage**. There is also another path:

```text
lab_refunds.refund_amount
      ↓ SUM by order_id
lab_v_order_net.refunded_amount
      ↓ SUM by (region, month_start)
lab_v_region_monthly.refunded_amount
      ↓ net = gross - refund
lab_v_region_monthly_trend.net_revenue
```

### 16.1. `refobjsubid` in the catalog

In `pg_depend`, relation dependencies can record the specific **column attribute number** via `refobjsubid`, which helps identify **which source columns** a view references.

However, catalog column dependencies are **not a complete expression-level mapping**. For example, if a view contains:

```sql
CASE
    WHEN status = 'PAID' THEN amount
    ELSE 0
END AS paid_amount
```

the catalog indicates the view uses `status` and `amount`, but explaining the exact conditions and `CASE` branches producing `paid_amount` requires reading/parsing the SQL expressions.

### 16.2. One output column can have multiple sources

`lab_v_order_net.net_amount` depends on both:

- `lab_orders.amount` via `gross_amount`.
- `lab_refunds.refund_amount` via `SUM` and `COALESCE`.

Moreover, **which rows contribute to that column** depends on:

- `order_status = 'PAID'`.
- Join key `lab_orders.customer_id = lab_customers.customer_id`.
- Refund join key on `order_id`.
- Period bucketing from `ordered_at`.

Hence, column lineage should document **formulas, filters, joins, and units/grain**, not merely a list of column names.

## 17. Filters at Each Layer Can Change Report Meaning

Suppose there is a request to "show only South." Two approaches carry two different meanings:

**Approach A — filter the aggregated output externally:**

```sql
SELECT *
FROM lab_v_region_monthly
WHERE region = 'South';
```

Only South rows are displayed. The view's aggregation logic remains defined across all regions.

**Approach B — edit Layer 1 view to select only South:**

```sql
-- Conceptual illustration; do not overwrite the lab view:
-- WHERE o.order_status='PAID' AND c.region='South'
```

If Layer 1 keeps only South, then **every dependent view** loses North data—not just one report.

### 17.1. Filtering early can be right or wrong

Pushing a filter into a source layer can:

- Reduce processed data volume.
- Clarify a **canonical curated dataset**.
- Or accidentally alter metrics shared by other reports.

When a view is reused in multiple places, **changing `WHERE` in a lower view** has a far wider blast radius than adding `WHERE` in one consumer query.

### 17.2. Filtering before vs. after `GROUP BY`

To calculate "total revenue from orders by active customers," you must decide when the active filter applies:

- At the time the order was placed?
- At the time the report runs?
- Or is it irrelevant to historical revenue altogether?

For event data whose status changes over time, a nested view checking **current** `customers.is_active` can cause last month's report to change retroactively when a customer is deactivated today.

A view cannot guarantee "historically accurate" interpretation if the source tables do not record state at the relevant point in time.

## 18. `LEFT JOIN`, `NULL`, and Hidden Filters

In Layer 2:

```sql
FROM lab_v_paid_orders AS p
LEFT JOIN refund_totals AS r
    ON r.order_id = p.order_id
```

`LEFT JOIN` preserves orders without refunds; `r.refunded_amount` is `NULL` and gets converted to 0.

### 18.1. A misplaced filter can turn a `LEFT JOIN` into an effective `INNER JOIN`

Example:

```sql
-- Illustrates the pitfall:
SELECT p.order_id, r.refunded_amount
FROM lab_v_paid_orders AS p
LEFT JOIN (
    SELECT order_id, SUM(refund_amount) AS refunded_amount
    FROM lab_refunds
    GROUP BY order_id
) AS r
    ON r.order_id = p.order_id
WHERE r.refunded_amount > 0;
```

The condition `WHERE r.refunded_amount > 0` drops every order without refunds because for them `r.refunded_amount IS NULL`. The result becomes **only orders with refunds**, despite using `LEFT JOIN` syntax.

If that view is used for total revenue, non-refunded orders **disappear**. This is a classic nested-view bug that is very hard to spot from the final dashboard alone.

### 18.2. `COALESCE` must have business meaning

In this lesson, having no refund events means **total refunded equals 0** for that `PAID` order, so:

```sql
COALESCE(r.refunded_amount, 0::numeric)
```

is a sound rule.

However, if refund data **has not been fully ingested yet**, `NULL` does not mean 0. In that case you need **data-completeness metadata** rather than letting `COALESCE` mask a pipeline failure.

### 18.3. `NULL` in aggregations

`SUM(column)` ignores `NULL` values and returns `NULL` if no non-`NULL` values exist in the input group. `COUNT(*)` counts rows, whereas `COUNT(column)` counts only **non-`NULL`** values.

An intermediate view converting `NULL` to 0 or filtering rows before aggregation alters upper-layer results. Accurate lineage must note **at which layer** that happens.

## 19. Why `SELECT *` Makes Nested Views Hard to Manage

A view might be written as:

```sql
CREATE VIEW v_next AS
SELECT *
FROM v_previous;
```

In PostgreSQL, the `*` column list is resolved at view definition time. When a new column is added to a source table or view, do not assume **the new column automatically propagates through existing nested views**.

### 19.1. Risks of wildcards

- Unclear which columns the view publishes.
- Column ordering can become an implicit contract with consumers.
- Reading the definition does not show which columns are actually needed.
- Sensitive columns can accidentally leak to upper layers when recreating views with uncontrolled `*`.
- Schema changes may require rebuilding dependent views in exact dependency order.

**Best practice:** declare output columns explicitly:

```sql
CREATE VIEW v_order_public AS
SELECT
    order_id,
    customer_id,
    amount
FROM orders;
```

This gives the view an explicit **column contract** and makes column lineage far easier to read.

### 19.2. Renaming a column is a contract change

If Layer 2 renames `net_amount` to `revenue_after_refund`, upper views referencing `net_amount` may need updates. A clearer name is an improvement, but not always backwards-compatible.

In shared systems, consider:

1. Adding the new column while temporarily keeping the old column during a transition period if appropriate.
2. Updating dependent views and consumers on a schedule.
3. Validating both logic and caller queries.
4. Dropping the old name only after all dependencies have migrated.

## 20. Modifying Views: `CREATE OR REPLACE`, `DROP`, and Dependencies

In PostgreSQL, `CREATE OR REPLACE VIEW` can update **the `SELECT` query defining a view** within the constraints of its existing output column structure.

### 20.1. `CREATE OR REPLACE VIEW` enforces column-contract limits

When replacing an existing view, PostgreSQL requires existing output columns to keep their **names, order, and data types**; **new columns may be appended at the end** where supported. You cannot arbitrarily rename, retype, or drop existing columns via `OR REPLACE` as a breaking migration.

For example, changing `lab_v_paid_orders`'s **order-selection rule** while preserving all columns, types, and order is compatible with `OR REPLACE`. However, **upper views immediately inherit the logical change** as soon as they query the updated lower view.

```sql
-- Conceptual illustration only; DO NOT run to avoid altering lab data:
-- CREATE OR REPLACE VIEW lab_v_paid_orders AS
-- SELECT ... (same existing columns)
-- FROM ...
-- WHERE ... (new logic);
```

### 20.2. `DROP VIEW` can be blocked by dependencies

In this lesson's chain, if you try:

```sql
-- DO NOT run during the lesson walkthrough:
DROP VIEW lab_v_paid_orders;
```

PostgreSQL refuses to drop a view that another view depends on without handling those dependencies.

### 20.3. The danger of `CASCADE`

```sql
-- VERY DANGEROUS on real systems; DO NOT run:
DROP VIEW lab_v_paid_orders CASCADE;
```

`CASCADE` can **delete dependent objects**, including upper-layer views. In a real reporting system, this can break APIs, dashboards, or objects the operator never intended to delete.

Never use `CASCADE` just to "make the command succeed." Before changing or dropping a view, build the **dependency graph and migration plan** first.

### 20.4. Base-table changes also affect views

If a view uses `lab_orders.amount`, dropping `amount` on the base table hits PostgreSQL's dependency rules. A `DROP COLUMN ... CASCADE` command can wipe out downstream dependent objects as well.

Always inspect **backward/forward lineage**, order your migrations, and keep old names or transitional columns while consumers still rely on them.

## 21. View Versioning and Contracts

Views often function as a **data API**. For example:

```text
reporting.v_orders_paid_v1
reporting.v_orders_paid_v2
reporting.v_revenue_monthly_v1
reporting.v_revenue_monthly_v2
```

If a logic change alters metric semantics, creating a new versioned view can be safer than silently editing a view used by multiple teams.

### 21.1. Changes considered "breaking"

It is not only column renames that break contracts. Watch out for:

- Switching from **one row per order** to **one row per order × refund event**.
- Replacing `INNER JOIN` with `LEFT JOIN` or vice versa.
- Adding a `WHERE` filter that excludes a business segment.
- Replacing `gross_revenue` with `net_revenue` under the same column name.
- Switching grouping time zone from UTC to `Asia/Ho_Chi_Minh`.
- Changing currency units from VND to **thousands of VND**.
- Changing how `REFUNDED`/`CANCELLED`/`PAID` statuses are treated.
- Dropping a calendar spine and letting MoM fall back to "nearest row with data."

A query that still runs **does not mean end users are getting the same metric as before**.

### 21.2. Recommended metadata

| Attribute | Example |
|---|---|
| `view_name` | `reporting.v_region_monthly` |
| `business_owner` | Team owning the revenue definition |
| `technical_owner` | Data/DBA team |
| `grain` | One row per `(region, month_start)` |
| `input_sources` | `v_order_net` |
| `output_columns` | `paid_orders`, `gross_revenue`, `net_revenue` |
| `filter_rules` | `PAID` orders only per agreed definition |
| `time_zone` | `Asia/Ho_Chi_Minh` |
| `currency/unit` | One specified currency unit |
| `freshness` | Depends on source pipeline or refresh |
| `data_quality` | Period completeness status |
| `change_log` | Logic version, change date, rationale |
| `consumers` | Dashboards, APIs, jobs |

Some metadata lives directly in SQL; some belongs in a catalog or external documentation. The goal is so newcomers never have to guess column meanings from names alone.

## 22. Access Permissions and Security with Nested Views

Views can provide a controlled subset of columns/rows to readers. Yet **a view is not automatically an absolute security barrier**.

### 22.1. Who needs permissions on base tables?

In PostgreSQL, view permission behavior depends on **view ownership**, configuration, and version. For ordinary views, access to underlying relations is normally checked using the **view owner's permissions**; with **`security_invoker`** in supported versions (PostgreSQL 15+), permissions on underlying relations are checked against the **caller**.

Do not assume granting `SELECT` on a view always safely hides all underlying data. Design:

- Which columns the view actually returns.
- Which rows can be seen.
- Who owns the views and tables.
- Whether Row-Level Security (RLS) applies in the right context.
- What privileges and behaviors called functions have.

### 22.2. Multi-layered views complicate permissions

```text
Reporting role → v_dashboard → v_monthly → v_orders → orders
```

Changing an owner, `security_invoker`, view/table grants, or RLS at any layer can change what an end user can access at the top layer. **Permission lineage** matters just as much as data lineage.

### 22.3. `security_barrier` and predicate pushdown

PostgreSQL offers the `security_barrier` view option to restrict certain optimizer reorderings where user-supplied predicates could leak data. It helps in specific security models, but **does not replace** RLS, role grants, function security, and system-wide access policies.

Verify security decisions against your PostgreSQL version's documentation and real permission model. Never assume a `WHERE tenant_id = ...` inside a view suffices if tenant input can be manipulated by callers.

### 22.4. Logic debugging must also check access policies

When two users run the exact same `SELECT` on the same view and get different row counts, check:

- Does RLS filter by identity/role?
- Does the view reference `current_user`, `session_user`, or session settings?
- Does a called function depend on caller context?
- Are `security_invoker` or view owners different?
- Was there a timing/snapshot difference or committed data change between runs?

Do not immediately blame a bug in the view just because two users see different results.

## 23. Can Nested Views Be Updated?

**Not every view allows `INSERT`, `UPDATE`, or `DELETE`.** In PostgreSQL, some simple views are **automatically updatable** against their base table; views with aggregates, `DISTINCT`, complex joins, or non-updatable expressions generally are not automatically updatable under PostgreSQL's rules.

Simple example (assuming creation on the temporary customers table):

```sql
CREATE TEMP VIEW lab_v_north_customers AS
SELECT customer_id, customer_name, region
FROM lab_customers
WHERE region = 'North'
WITH CHECK OPTION;
```

Under supported conditions, this is a simple view over **a single table** and is updatable. `WITH CHECK OPTION` enforces that modifications through the view continue to satisfy the view's condition per the applicable rule.

```sql
BEGIN;

UPDATE lab_v_north_customers
SET customer_name = 'An Updated'
WHERE customer_id = 1
RETURNING customer_id, customer_name, region;

ROLLBACK;
```

### 23.1. Nested views and `CHECK OPTION`

You can build another simple view on top of `lab_v_north_customers`:

```sql
CREATE TEMP VIEW lab_v_north_customer_ids AS
SELECT customer_id, customer_name, region
FROM lab_v_north_customers
WHERE customer_id > 0
WITH CASCADED CHECK OPTION;
```

`LOCAL` and `CASCADED` determine whether **conditions on the current view and underlying views** are checked when modifying through a stack of auto-updatable views, subject to specific rules if an `INSTEAD OF` trigger/rule exists at any layer.

In practice, never assume stacking a simple view on top of an aggregate view like `lab_v_region_monthly` creates a reverse write path back to individual orders. One summary row represents many orders, so the database has no unambiguous way to translate "set `net_revenue` to 500" into base-order edits.

### 23.2. Risks of `INSTEAD OF` triggers/rules

PostgreSQL can use triggers/rules to handle DML through non-auto-updatable views. When present, **reading the view's SQL alone is no longer enough to understand write behavior**: you must trace the **trigger/rule**, target tables, privileges, and transactions.

For read-only reporting views, grant privileges accordingly so no unintended write paths exist.

## 24. Ordinary Views vs. Materialized Views

This distinction is critical because the word "view" appears in both names.

| Aspect | Ordinary view | Materialized view |
|---|---|---|
| Definition | Stores query definition | Stores query definition |
| Result data | Computed at read time per transaction context | **Stores physical computed results** |
| Freshness | Reflects source data and query snapshot | Reflects the most recent **refresh** |
| Maintenance | No separate periodic refresh step | Requires `REFRESH MATERIALIZED VIEW` or refresh job |
| Indexes | Created on base tables | Indexes can be created on the materialized view |
| Lineage | View → source tables/views | Materialized view → source definition **and snapshot timestamp** |
| Risk | Complex queries may be slow | Results become **stale** after source data changes |

### 24.1. Example materialized view over an aggregate view

In a dedicated test environment, you could create:

```sql
CREATE MATERIALIZED VIEW lab_mv_region_monthly AS
SELECT
    region,
    month_start,
    paid_orders,
    gross_revenue,
    refunded_amount,
    net_revenue
FROM lab_v_region_monthly;
```

However, because this lesson's main views reference **temporary tables**, creating a permanent materialized view over them is not an operational pattern for other users or sessions. **The snippet above is purely conceptual; for practical testing, create shared source tables/views in a dedicated test schema and build the materialized view on those.**

Refresh:

```sql
REFRESH MATERIALIZED VIEW lab_mv_region_monthly;
```

The refresh command updates the materialized view's snapshot under PostgreSQL's mechanism. It does not run automatically just because `lab_orders` receives a new order.

### 24.2. Lineage must include "refresh timestamp"

If a dashboard reads a materialized view, users need to know:

- Which refresh run produced the current numbers?
- Up to what cutoff was source data finalized?
- Were any refresh jobs delayed or failing?
- Are nested materialized views refreshed in **dependency order**?

Two reports querying the same schema can disagree if one reads an ordinary view and the other reads an unrefreshed materialized view.

### 24.3. `EXPLAIN` does not turn an ordinary view into a materialized view

In a query's plan, the optimizer may introduce a `Materialize` node or temporary materialization for execution reasons. That **does not mean** the SQL object is a `MATERIALIZED VIEW` storing persistent data across queries.

## 25. Nested Views vs. CTEs and Intermediate Tables

Three common ways to express a SQL pipeline:

**A. Nested views:**

```sql
CREATE VIEW v_a AS SELECT ... FROM base_table;
CREATE VIEW v_b AS SELECT ... FROM v_a;
SELECT ... FROM v_b;
```

**B. CTEs within one query:**

```sql
WITH a AS (
    SELECT ... FROM base_table
),
b AS (
    SELECT ... FROM a
)
SELECT ... FROM b;
```

**C. Intermediate/snapshot tables:**

```sql
CREATE TABLE stage_a AS SELECT ... FROM base_table;
CREATE TABLE stage_b AS SELECT ... FROM stage_a;
SELECT ... FROM stage_b;
```

### 25.1. Comparison table

| Criterion | Nested views | CTE | Intermediate table |
|---|---|---|---|
| Reusability | High across many queries | Usually within a single SQL statement | High if table is maintained |
| Logic stored in DB | Yes | Not as an independent view object | Table data is stored; creating query may not be |
| Independent permissions | Yes | Follows query and source relations | Yes |
| Data state | Reads sources at query time | Processed inside the query | Physical data from last load/update |
| Catalog dependency tracing | Possible across views | No persistent independent CTE objects | Requires pipeline metadata, not inferred from table alone |
| Performance | Depends on planner, SQL, and sources | Depends on planner and `MATERIALIZED`/`NOT MATERIALIZED` | Has write/refresh and storage costs |
| Staleness risk | No physical view-cache staleness | Per query snapshot | Can go stale without reload |

### 25.2. When do nested views fit best?

- Logic reused across multiple reports/APIs.
- Need a stable column contract with clear ownership.
- Want to avoid repeating business filters/transformations.
- Have versioning and impact-analysis processes.
- Stack is shallow, with clear grain and easy traceability.

### 25.3. When should you consider CTEs?

- Logic serves a single report only.
- Want to see all transformations in **one SQL file**.
- Avoid creating many single-use schema objects.
- Want to structure steps of one specific query without expanding the schema API.

In modern PostgreSQL, a CTE is not unconditionally materialized as a temp table; the optimizer may inline or materialize it based on query properties and hints.

### 25.4. When are intermediate tables useful?

- Batch ETL requiring point-in-time snapshot reconciliation.
- Heavy logic that is too expensive to recompute on every query.
- Need to retain inputs/snapshots to reproduce published reports.
- Need to separate ingestion, normalization, validation, and publishing stages.

Drawback: you must manage **load schedules, staleness, locking, idempotency, and partial-run failures**. An intermediate table cannot explain its own provenance without pipeline metadata.

## 26. Performance: The Planner Can See Through Multiple Views

Many people assume:

```text
SELECT v4
  → materialize all of v3 into a table
  → materialize all of v2 into a table
  → materialize all of v1 into a table
  → only then filter
```

That is **not PostgreSQL's mandatory default execution model** for ordinary views. The rewriter and optimizer can transform a query over views into an integrated plan of scans, joins, aggregates, window nodes, and filters.

### 26.1. Inspecting the execution plan

```sql
EXPLAIN (VERBOSE, COSTS OFF)
SELECT
    region, month_start, net_revenue
FROM lab_v_region_monthly_trend
WHERE region = 'South'
ORDER BY month_start;
```

Depending on PostgreSQL version, statistics, data size, and planner settings, the plan may contain:

- `Seq Scan` or `Index Scan` on base tables.
- `Hash Join`, `Nested Loop`, `Merge Join`.
- `HashAggregate`/`GroupAggregate` for aggregation.
- `WindowAgg` for `LAG`.
- `Sort` for partition keys and sorting.

**There is no requirement for every view name to appear as its own plan node.** Not seeing `lab_v_paid_orders` as a distinct node does not mean the optimizer skipped the view's filter.

### 26.2. Why can nested views still be slow?

Typical causes:

1. Huge base tables lacking indexes or selective filters.
2. Joins exploding row counts.
3. Aggregations/windows needing large sorts and memory.
4. Expensive functions or expressions preventing pushdown.
5. Filters applied after aggregates/windows when pushing earlier would alter semantics.
6. `security_barrier` or logical optimization barriers.
7. Query reading the **same logic multiple times** across separate branches.
8. View definitions containing redundant joins or filters.

Never collapse or delete view layers solely because "multiple layers must be slow." Check the actual execution plan and data grain first.

### 26.3. Be careful with `EXPLAIN ANALYZE`

```sql
EXPLAIN (ANALYZE, BUFFERS)
SELECT ...
FROM lab_v_region_monthly_trend;
```

On valid `SELECT` queries, `ANALYZE` **actually executes the query** to measure runtime. On `INSERT`, `UPDATE`, or `DELETE`, it executes data modifications too; to measure DML safely, wrap in a transaction and roll back. Never run `EXPLAIN ANALYZE` on production DML without controlling its effects.

### 26.4. Join keys and indexes

In this lesson:

- `lab_orders.customer_id` joins `lab_customers.customer_id`.
- `lab_refunds.order_id` is aggregated per order and joined to `lab_v_paid_orders.order_id`.

On large datasets, indexes on filter/join keys can help:

```sql
-- Example to consider on a test schema; unnecessary for a few sample rows.
CREATE INDEX idx_lab_orders_status_customer
    ON lab_orders (order_status, customer_id);

CREATE INDEX idx_lab_refunds_order_id
    ON lab_refunds (order_id);
```

However, index column order and usage depend on real queries, selectivity, and execution plans. On tiny tables, PostgreSQL choosing a sequential scan is completely normal.

## 27. Dependency Cycles and Designing Understandable Graphs

An ordinary view chain must have a resolvable dependency graph:

```text
v_a → table
v_b → v_a
v_c → v_b
```

If you try to design:

```text
v_a → v_b
v_b → v_a
```

that is a **circular dependency**, not "deeper nesting." PostgreSQL enforces object constraints and dedicated rules for `WITH RECURSIVE`; never try to create cycles between views to model a recursive algorithm.

### 27.1. Recursive views are a different concept

`WITH RECURSIVE` in SQL computes self-referential relations such as category trees or org charts. It is **not** a graph of distinct view objects referencing one another in a circle.

Using recursion to **walk metadata dependencies** in Section 15 is also distinct from defining a **recursive view** over business data.

### 27.2. Keeping depth reasonable

There is no single optimal layer count for every system. However, if explaining one metric requires reading 15 views—where each layer merely renames one column or runs `SELECT *`—that chain is hard to maintain.

Consider merging layers that **create no independent contract or logical responsibility**, while keeping genuinely meaningful layers such as:

- Permission and sensitive-data normalization.
- Valid-record filtering.
- One-to-many normalization to a clean grain.
- Business metric calculation.
- Aggregation and presentation.

The goal is **easy traceability and reuse**, not hitting an arbitrary view count.

## 28. Scenarios Where Logic Silently Shifts

### 28.1. Base data changes after a report was published

Ordinary views read base data under current query snapshots and permissions. If a July refund is backfilled in September, re-running the exact same `SELECT` can return **different July revenue**.

To reproduce a report "as published on August 1," a view definition alone is insufficient. You need **data snapshots**, `as_of` timestamps, logic versioning, and backdating policies.

### 28.2. Functions called inside a view change

A view can call a function:

```sql
SELECT normalize_region(region)
FROM some_table;
```

If the body of `normalize_region` changes, view results change even though the view's `SELECT` text looks identical. Lineage analysis must track **dependent functions** and their logic versions, not only tables/views.

### 28.3. Session-configuration dependencies

A view using `CURRENT_DATE`, `CURRENT_TIMESTAMP`, `current_setting(...)`, session collation rules, or session-dependent time zones can return different outputs depending on **execution time or session context**.

When dashboard numbers shift "for no apparent reason," check:

- Did underlying data change?
- Did the view definition change?
- Did called functions or session settings change?
- Did the connection's time zone differ?
- Are RLS or role-based predicates active?

### 28.4. Using `CURRENT_DATE` inside a reporting view

```sql
CREATE VIEW v_recent_orders AS
SELECT *
FROM orders
WHERE ordered_at >= CURRENT_DATE - INTERVAL '30 days';
```

Even when the base table never changes, the result set **drifts with the calendar date**. To make reports reproducible, pass an explicit **`as_of` boundary** from the query/application or store finalized snapshots.

### 28.5. `ORDER BY` in a lower view

Never rely on accidental ordering preserved from a lower view's `ORDER BY`. For final reports, only an `ORDER BY` on the outer query guarantees output order. When picking "the single latest row," use `ROW_NUMBER`, `DISTINCT ON`, or explicit tie-breaking logic rather than assuming a sorted source view.

## 29. Layered Investigation Pattern for View Bugs

When someone reports "July South numbers are wrong," follow this framework:

```text
1. Record the suspected value:
   final view, region, month_start, metric, query timestamp.

2. Check the live definition:
   pg_get_viewdef(final view).

3. Map the dependency chain:
   final view → aggregate view → order view → base tables.

4. Verify grain at every layer:
   one row per group? one row per order? any join multiplication?

5. Verify source columns and formulas:
   gross, refund, net; WHERE, JOIN, GROUP BY, window clauses.

6. Reconcile against raw records:
   order_id, refund_id, status, region, timestamps.

7. Check snapshot and environment:
   did data/logic change? role/RLS/timezone? refresh state?

8. Conclude:
   source bug, filter bug, join bug, aggregate bug, period bug,
   permission issue, or definition change.
```

### 29.1. Quick diagnostic SQL suite

```sql
-- Final layer:
SELECT *
FROM lab_v_region_monthly_trend
WHERE region = 'South'
  AND month_start = DATE '2026-07-01';

-- Aggregation layer:
SELECT *
FROM lab_v_region_monthly
WHERE region = 'South'
  AND month_start = DATE '2026-07-01';

-- Net-order layer:
SELECT order_id, gross_amount, refunded_amount, net_amount
FROM lab_v_order_net
WHERE region = 'South'
  AND month_start = DATE '2026-07-01'
ORDER BY order_id;

-- Base refunds table:
SELECT refund_id, order_id, refund_amount
FROM lab_refunds
WHERE order_id IN (104, 107)
ORDER BY refund_id;
```

This is a **divide-and-conquer** approach, avoiding having to debug a 200-line monolithic query from scratch every time.

### 29.2. Why logging `query_id` or version helps

Across multiple deployments, the same view name may hold different logic between staging/production or before/after a migration. When logging discrepancies:

```text
database / schema
view_name
view_definition_version
metric_name
grain / business_timezone
filters / as_of
observed_value
expected_value
query_execution_time
```

the data team can reproduce the issue reliably.

## 30. Self-Study Exercises

These exercises use **the data state after Section 4 and the four views from Sections 5–9**. Run each exercise in a clean test session or wrap modifications in `BEGIN ... ROLLBACK`. The goal is not just writing working SQL, but **explaining dependency paths and impact scope**.

### Exercise 1 — Identify the layers

List the four views in order from base tables to dashboard. What is the grain of each view? Which layer changes the grain from one order to one region–month?

### Exercise 2 — Count valid orders

Write a `SELECT` on `lab_v_paid_orders` counting orders per region. Why do orders 102 and 106 not appear?

### Exercise 3 — Trace order 104

Explain why `lab_v_order_net.net_amount` for order 104 equals `220`. State the primary keys in base tables to inspect.

### Exercise 4 — Row-multiplication trap

Run `lab_v_paid_orders LEFT JOIN lab_refunds` for order 104. How many rows are returned? If you compute `SUM(p.gross_amount)` directly after joining, what wrong total do you get?

### Exercise 5 — July North totals

Calculate `gross_revenue`, `refunded_amount`, `net_revenue`, and `paid_orders` for North in July 2026 from source orders.

### Exercise 6 — July South totals

Calculate South's July net revenue from orders 104 and 107. Write a SQL check querying Layer 2.

### Exercise 7 — Why does October have no MoM?

In `lab_v_region_monthly_trend`, what is `previous_observed_month` for South in October? Why are `previous_calendar_net`, `mom_change`, and `mom_pct` all `NULL`?

### Exercise 8 — Forward-trace a refund change

If `refund_id = 3` increases from 30 to 40, what does South's July net revenue become? Which direction does South's August MoM shift?

### Exercise 9 — Build direct dependency list

Write or adapt the `pg_rewrite`/`pg_depend` query to find which view directly reads `lab_v_order_net`, and which relations `lab_v_order_net` directly reads.

### Exercise 10 — Backward trace from the final layer

Run the recursive CTE starting at `lab_v_region_monthly_trend`. Distinguish `depth = 0` from deeper levels. Why does catalog output not automatically show the formula `420 = 220 + 200`?

### Exercise 11 — Column analysis

Trace the dependency path of the final `net_revenue` column back to `lab_orders.amount` and `lab_refunds.refund_amount`. Does it come from only one source column?

### Exercise 12 — Changing filter conditions

If `lab_v_paid_orders` changes from `WHERE order_status = 'PAID'` to `WHERE order_status IN ('PAID', 'REFUNDED')`, which views could be affected? Why is this a business-logic change rather than mere performance tuning?

### Exercise 13 — A view dropping non-refunded orders

In Layer 2, if someone adds `WHERE r.refunded_amount > 0` after the `LEFT JOIN`, what happens to orders 101 and 107? Why does total revenue become wrong?

### Exercise 14 — `SELECT *`

A view is created with `SELECT * FROM lab_v_order_net`. If a `tax_amount` column is added to the source view, can you assume it immediately appears in the child view? Explain.

### Exercise 15 — Predicting `DROP` impact

Why might `DROP VIEW lab_v_paid_orders` be rejected? Why should you avoid adding `CASCADE` just to force the command through?

### Exercise 16 — Finding a view definition

Write a PostgreSQL query to fetch `lab_v_region_monthly`'s definition in the temp session. Distinguish **reading the SQL definition** from **reading the execution plan**.

### Exercise 17 — Unrefreshed materialized view

A materialized view stores July revenue. A backdated refund is added to the base table, but the refresh job has not run yet. Does the materialized view output change immediately? What metadata is needed to trace it accurately?

### Exercise 18 — View or CTE?

You have an analytical query used in a single one-off report. When is a CTE more suitable than creating three new views? When does reuse across multiple reports favor views?

### Exercise 19 — Permissions and views

A user has `SELECT` on the final view but not on base tables. Can you conclude the user will always be denied when reading the view? List the PostgreSQL factors to check.

### Exercise 20 — Updatable views

Why can a view `SELECT customer_id, name FROM customers WHERE ...` be automatically updatable under suitable conditions, while `SELECT region, SUM(net) ... GROUP BY region` normally cannot update individual base rows automatically?

### Exercise 21 — Tracking timestamp and time-zone changes

If the reporting team changes month bucketing from Vietnam time to UTC in Layer 1, which orders could shift in Layer 3 reports? Why could this change Layer 4 MoM as well?

### Exercise 22 — Designing documentation for a new view

Suppose `v_customer_monthly_spend` returns one row per customer and month. List the minimum information needed for others to trace `monthly_spend`: grain, sources, filters, formula, time zone, currency/unit, data quality, and owner.

### Exercise 23 — Forward dependency path analysis

If `lab_refunds.refund_amount` changes structure, which views must be reviewed? Why does the catalog only identify the impact path without proving how every value changes?

### Exercise 24 — `EXPLAIN` and multiple views

A colleague claims "four views definitely build four temp tables before returning results." Is this true for PostgreSQL ordinary views? Which tool checks the actual execution plan?

### Exercise 25 — A month with no data

In South's monthly report, September 2026 is missing. Can you use `COALESCE` to turn it into 0 and compute MoM? What extra information or structure is needed?

### Exercise 26 — Investigation workflow

A dashboard reports South July as 500, while business requirements specify net revenue after refunds. Describe how to trace backward from the reporting view to orders and refund events to pinpoint the mistake.

<details>
<summary>Answer hints and solutions</summary>

**Exercise 1:** Chain: `lab_v_paid_orders` (one PAID order) → `lab_v_order_net` (one PAID order minus refunds) → `lab_v_region_monthly` (one region–month) → `lab_v_region_monthly_trend` (one region–month with prior-period comparison). Layer 3 is where `GROUP BY` changes the grain.

**Exercise 2:**

```sql
SELECT region, COUNT(*) AS paid_orders
FROM lab_v_paid_orders
GROUP BY region
ORDER BY region;
-- North=4, South=4.
```

Order 102 is `PENDING` and 106 is `REFUNDED`, so both are excluded by `WHERE order_status = 'PAID'` in Layer 1.

**Exercise 3:** Order 104 has `lab_orders.amount = 300`, and two refund events `refund_id = 2` (50) and `refund_id = 3` (30); `net = 300 - (50 + 30) = 220`. Check `lab_orders.order_id = 104`, `lab_refunds.order_id = 104`, and `lab_customers.customer_id = 3` for South.

**Exercise 4:** Two rows because order 104 has two refund events. If you compute `SUM(p.gross_amount)` after joining, `300 + 300 = 600` is wrong; aggregate refunds per order before joining.

**Exercise 5:** North July has orders 101 (`500`, no refunds) and 103 (`700`, refund 100). `paid_orders = 2`, `gross = 1200`, `refund = 100`, `net = 1100`.

**Exercise 6:** South July has order 104 (net 220) and order 107 (net 200), totaling **420**.

```sql
SELECT SUM(net_amount) AS net_revenue
FROM lab_v_order_net
WHERE region = 'South'
  AND month_start = DATE '2026-07-01';
```

**Exercise 7:** `previous_observed_month = 2026-08-01`, because there is no September row. However, the calendar month immediately preceding October is September, so the one-month-gap check fails and MoM columns return `NULL`.

**Exercise 8:** Order 104's refund increases by 10, so order 104's net drops from 220 to 210; South July drops from 420 to **410**. South August stays 600, so August's absolute MoM increases from `600 - 420 = 180` to `600 - 410 = 190`; the MoM percentage increases too because the baseline shrank.

**Exercise 9:** `lab_v_region_monthly` directly reads `lab_v_order_net`. `lab_v_order_net` directly reads `lab_v_paid_orders` and `lab_refunds`. You can run the dependency query from Section 14.

**Exercise 10:** `depth = 0` is `lab_v_region_monthly_trend` itself; deeper levels are views/tables it uses directly or indirectly. The catalog only records dependency edges and cannot infer `SUM`, joins, or source rows; you need the SQL and data.

**Exercise 11:** `net_revenue` depends on `lab_v_order_net.net_amount`, where `gross_amount` comes from `lab_orders.amount` and `refunded_amount` from `SUM(lab_refunds.refund_amount)`; there are **two monetary sources** along with related filter/join/timestamp rules.

**Exercise 12:** All dependent views from Layer 2 through Layer 4 can change. Order 106 may now appear; the policy for fully refunded orders changed, requiring metric versioning/approval rather than treating it as pure query tuning.

**Exercise 13:** Non-refunded orders like 101 and 107 are dropped because `WHERE r.refunded_amount > 0` rejects `NULL`. Total revenue covers only refunded orders, which is wrong if the metric requires **all `PAID` orders**.

**Exercise 14:** No. In PostgreSQL, `SELECT *` in a view definition is expanded at creation time; adding a column to the source does not automatically propagate it through existing views. The view contract must be updated.

**Exercise 15:** `lab_v_order_net` depends on `lab_v_paid_orders`, and upper layers depend further. `DROP VIEW` without handling dependencies is rejected; `CASCADE` would drop dependent views as well, breaking dashboards/APIs.

**Exercise 16:**

```sql
SELECT pg_get_viewdef(
    'pg_temp.lab_v_region_monthly'::regclass,
    true
);
```

This returns the defining SQL. `EXPLAIN SELECT ... FROM lab_v_region_monthly` returns the execution plan chosen by the optimizer for that specific query.

**Exercise 17:** No. A materialized view retains its snapshot until refreshed; you need the refresh timestamp, source data cutoff, refresh status, logic version, and any upstream materialized view dependencies.

**Exercise 18:** CTEs fit best when logic belongs to a single query and you want fewer long-lived objects. Views fit best when multiple consumers share one managed, permissioned, and versioned logic contract.

**Exercise 19:** You cannot conclude that automatically. In PostgreSQL, check view owner, privileges on views/tables, `security_invoker` if set, RLS policies, called functions, and the actual role/session context.

**Exercise 20:** A simple view maps rows and columns directly to one table, permitting automatic DML paths. An aggregate view groups multiple rows into one summary row; there is no unique way to map an update on a total back to individual base rows.

**Exercise 21:** Orders near month-end/month-start boundaries under UTC vs. UTC+7 can shift months. That alters Layer 3 `GROUP BY` totals and Layer 4 MoM values/baselines.

**Exercise 22:** Document: grain `(customer_id, month_start)`; source tables/views; status filters; `monthly_spend` formula; `AT TIME ZONE` rule; currency unit; refund/`NULL` handling; freshness/completeness; business and technical owners; consumers and version.

**Exercise 23:** Review `lab_v_order_net` (directly uses refunds), plus `lab_v_region_monthly` and `lab_v_region_monthly_trend` (indirectly). The catalog finds dependent objects; actual value impact depends on expressions, data, and schema changes.

**Exercise 24:** No. PostgreSQL normally expands ordinary view definitions and optimizes a unified plan. Use `EXPLAIN`/`EXPLAIN (VERBOSE, COSTS OFF)` to inspect actual steps; never assume one physical temp table per view.

**Exercise 25:** You cannot treat a missing period as 0 without knowing whether ingestion is complete. You need a region–month calendar spine and period-completeness status, filling 0 only when the business confirms a complete period had zero activity.

**Exercise 26:** Read 500 in the final view, compare against the aggregate view, drill into `lab_v_order_net` to see net `220 + 200`, then inspect `lab_refunds` events `50 + 30` for order 104. If the dashboard shows 500, it is likely reading `gross_revenue` instead of `net_revenue`, or the refund-subtraction layer was bypassed/broken. Check both the column selected by the consumer and the deployed view definitions.

</details>

## 31. Checklist for Designing Traceable Views

Before publishing a new view or modifying a shared view, answer:

1. **What does one output row represent?** Is there a logical key defining the grain?
2. **What are the direct sources?** Which tables/views and join keys?
3. **What filter conditions apply?** Do they silently drop valid business segments?
4. **What are the computed column formulas?** `SUM`, `CASE`, `COALESCE`, rounding rules?
5. **Are there one-to-many joins?** Is there row-multiplication risk?
6. **What does `NULL` mean?** Zero activity, unknown, not applicable, or bad data?
7. **Are time and measurement units explicit?** Time zone, period boundary, currency, precision?
8. **Does the view depend on other views?** Can backward/forward lineage be traced from the catalog?
9. **When logic changes, which consumers are affected?** Is a new version or migration needed?
10. **Are permissions and RLS correct?** Prevent unintended exposure of sensitive columns/rows.
11. **Are materialized views or intermediate tables involved?** How stale can the data be?
12. **Can a single output cell be explained?** Traceable back to source rows and formulas?
13. **Is there a performance monitoring plan?** `EXPLAIN` and appropriate indexes?
14. **Are ownership and changes documented?** Business owner, technical owner, version, changelog?

### 31.1. Three SQL statements worth remembering

```sql
-- A. Read an existing view definition in a PostgreSQL session.
SELECT pg_get_viewdef(
    'pg_temp.lab_v_region_monthly_trend'::regclass,
    true
);
```

```sql
-- B. Value-level lineage for one aggregate cell:
-- drill from region-month down to net-calculated orders.
SELECT order_id, gross_amount, refunded_amount, net_amount
FROM lab_v_order_net
WHERE region = 'South'
  AND month_start = DATE '2026-07-01'
ORDER BY order_id;
```

```sql
-- C. Inspect how the optimizer executes a query across nested views.
EXPLAIN (VERBOSE, COSTS OFF)
SELECT region, month_start, net_revenue
FROM lab_v_region_monthly_trend
ORDER BY region, month_start;
```

## 32. Conclusion

**Nested views** help structure SQL into clean layers with distinct responsibilities: filtering valid records, normalizing to the right grain, aggregating metrics, and presenting reports. However, **each layer is a logical contract that can affect the entire chain**. A `WHERE` predicate in a lower view, a multiplying join, a `COALESCE` masking missing data, or a time-zone shift can all make final numbers wrong even when every SQL query executes without errors.

**Logic traceability** must work in both directions:

- **From results back to sources:** knowing which source rows produced a number, and through which filters, joins, aggregations, and formulas.
- **From sources out to results:** knowing which tables, columns, views, dashboards, and users could be impacted when data or logic changes.

Three core principles:

1. **Every view should have a clear responsibility, grain, and column contract**; never use layers to obscure data provenance.
2. **Catalogs build the dependency graph, but cannot replace understanding SQL and reconciling source rows**; explaining specific values requires both data and formulas.
3. **Modifying a shared view is modifying a data API**: review upstream dependents, permissions, data completeness, freshness, compatibility, and deployment plans.

When you can trace `net_revenue = 420` on a dashboard all the way back to **two orders, two refund events, the `PAID` filter, the region–month key, and `300 - 50 - 30 + 200`**, you have turned a stack of nested views from a "SQL black box" into a data system that is **explainable, verifiable, and maintainable**.
