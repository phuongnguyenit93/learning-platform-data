# Replacing Row-by-Row Processing with Set-Based Operations When Appropriate

In many applications, the same business requirement can be implemented in two starkly different ways:

- **Row-by-row processing:** fetch one record, compute, update that record, and repeat for the next record. This pattern commonly appears in cursors, procedural loops, PL/pgSQL or T-SQL functions, and application code firing queries inside loops.
- **Set-based processing:** declare a single rule applying to **all matching rows as a set**, allowing the relational DBMS to choose appropriate plans for joins, aggregations, sorting, and updates.

For instance, instead of opening a cursor across thousands of orders to recalculate totals, a single `UPDATE ... FROM` paired with `GROUP BY` can compute and update rows in bulk. Rather than running `SELECT SUM(...)` per customer, one `GROUP BY customer_id` query returns aggregates for every customer in scope.

Yet **set-based does not mean every loop is wrong**, nor does **one giant statement automatically outperform batching**. If a workflow must invoke an external API, enforces strict sequential dependencies, requires per-row error reporting and auditing, or would hold locks far too long inside a massive transaction, a hybrid design combining **set-based SQL inside each batch** with **procedural orchestration outside** is often better.

> **Guiding principle:** express data transformations at the set level whenever rows follow the same rule; keep step-by-step or row-by-row logic **only when it enforces a genuine sequential or external constraint**. Before and after rewriting, always verify equivalence on the same data, scope, and business output before benchmarking execution plans.

This lesson belongs to **Database SQL → Procedures and Functions**. The core examples use **PostgreSQL** with self-contained datasets; later sections compare SQL Server, MySQL, Oracle, and SQLite, and cover cursors, stored procedures, UDFs, window functions, transactions, concurrency, and cases where collapsing everything into a single statement is undesirable.

## 1. Why Does Row-by-Row Processing Appear So Often?

Developers accustomed to imperative languages naturally start with logic like:

```text
for each order in orders:
    items = SELECT lines for that order
    gross = sum(items.quantity * items.price)
    discount = lookup customer tier
    net = round(gross * (1 - discount), 2)
    UPDATE order with net
```

That reads cleanly as "one order at a time," but at execution time it triggers:

1. One query fetching the list of orders.
2. **N queries** fetching order line items.
3. Potentially **N queries** looking up customer tiers/discounts.
4. **N statements** updating orders.
5. Hundreds or thousands of parameter bindings, function invocations, cursor opens, and context switches between the procedural layer and the SQL engine.

This anti-pattern is informally called **RBAR — Row By Agonizing Row**. Its cost lies not only in per-row CPU work, but in **network round-trips between application and database**, repeated statement parsing/execution, lock acquisitions, WAL/log writes, repeated index lookups, and depriving the optimizer of the full set-level picture.

### 1.1. "Having a Loop" Does Not Always Mean "Slow"

A loop processing 10 records where each step invokes an external API or obeys a sequential approval chain can be completely appropriate. Conversely, a single statement updating 100 million rows in one transaction can put severe strain on transaction logs, locks, replication, and I/O.

The goal is not blindly eliminating every `FOR`, `WHILE`, `LOOP`, or `CURSOR`. The real question is **whether per-row work can be expressed cleanly as a uniform set transformation** so the DBMS can optimize execution while preserving correctness.

### 1.2. Three Distinct Layers

| Layer | Example | Meaning |
| --- | --- | --- |
| **Logical specification** | `UPDATE orders SET ... WHERE ...` | Transformation rule over a set of rows |
| **Procedural orchestration** | `FOR`, `WHILE`, cursors, service loops | Step-by-step control flow |
| **Physical execution plan** | Seq Scan, Index Scan, Hash Join, Sort, Aggregate | How the DBMS executes underneath |

Even a **set-based** SQL statement may still use nested loops or tuple-by-tuple physical operators inside the engine—it does not guarantee server CPU touches every row only once. The difference is that SQL **does not force the client or procedural layer to micromanage one row at a time** when a rule applies uniformly across the set.

## 2. Thinking Through the Rewrite from Loop to Set-Based SQL

Before rewriting, ask five questions:

1. **What is the input set?** E.g., all `PAID`, unprocessed orders belonging to active customers in tenant 10.
2. **What does each output row represent (grain)?** One row per order, per customer, or per line item?
3. **Does the same rule apply to every row?** E.g., discount derived from customer tier.
4. **Do rows depend on one another's processing order?** If not, one set transformation can handle them together.
5. **Under errors or concurrent sessions, what are the transaction boundaries and idempotency guarantees?**

Then map the pattern:

| Procedural logic | Typical set-based SQL tool |
| --- | --- |
| Loop over rows to filter | `WHERE`, `EXISTS`, `JOIN` |
| Look up related rows per record | `JOIN`, CTE, properly planned subquery |
| Accumulate totals by group | `GROUP BY` and aggregates |
| Conditional summation | `SUM(CASE...)` or dialect `FILTER` |
| Pick latest row per group | `ROW_NUMBER() OVER (...)` |
| Compute running totals | `SUM(...) OVER (PARTITION BY ... ORDER BY ...)` |
| Update many rows from a rules/staging table | `UPDATE ... FROM` or DBMS-specific `MERGE` |
| Generate rows from SELECT output | `INSERT INTO ... SELECT` |
| Delete rows matching a relationship | `DELETE ... WHERE EXISTS`/`NOT EXISTS` or `DELETE USING` |
| Merge incoming and existing records | Keyed `UPSERT`/`MERGE` with conflict checks |
| Process huge datasets | **Batch** by key, using set-based SQL **within each batch** |

**Never apply a rewrite before proving equivalence**, especially around `NULL`s, ordering, duplicates, `LEFT JOIN`s, triggers, per-row errors, and external side effects.

## 3. Self-Contained PostgreSQL Dataset

We model a store with customers, orders, and line items. Requirement: **recalculate the net amount for unprocessed `PAID` orders belonging to active customers in tenant 10**.

Run the following statements in **a single PostgreSQL session**. The tables are `TEMP` so no production schema is needed.

```sql
CREATE TEMP TABLE demo_set_customers (
    customer_id INTEGER PRIMARY KEY,
    tenant_id INTEGER NOT NULL,
    full_name TEXT NOT NULL,
    tier TEXT NOT NULL CHECK (
        tier IN ('GOLD', 'SILVER', 'STANDARD')
    ),
    is_active BOOLEAN NOT NULL DEFAULT TRUE,
    UNIQUE (tenant_id, customer_id)
);

CREATE TEMP TABLE demo_set_orders (
    order_id INTEGER PRIMARY KEY,
    tenant_id INTEGER NOT NULL,
    customer_id INTEGER NOT NULL,
    status TEXT NOT NULL CHECK (
        status IN ('PAID', 'PENDING', 'CANCELED')
    ),
    created_at TIMESTAMPTZ NOT NULL,
    net_amount NUMERIC(14, 2),
    processed_at TIMESTAMPTZ,
    FOREIGN KEY (tenant_id, customer_id)
        REFERENCES demo_set_customers (tenant_id, customer_id)
);

CREATE TEMP TABLE demo_set_order_items (
    order_id INTEGER NOT NULL
        REFERENCES demo_set_orders (order_id),
    line_no INTEGER NOT NULL,
    sku TEXT NOT NULL,
    quantity INTEGER NOT NULL CHECK (quantity > 0),
    unit_price NUMERIC(12, 2) NOT NULL CHECK (unit_price >= 0),
    PRIMARY KEY (order_id, line_no)
);

INSERT INTO demo_set_customers
    (customer_id, tenant_id, full_name, tier, is_active)
VALUES
    (1, 10, 'An',     'GOLD',     TRUE),
    (2, 10, 'Bình',   'SILVER',   TRUE),
    (3, 10, 'Chi',    'STANDARD', TRUE),
    (4, 10, 'Dũng',   'GOLD',     FALSE),
    (5, 10, 'Hà',     'SILVER',   TRUE),
    (6, 20, 'Other-tenant customer', 'GOLD', TRUE);

INSERT INTO demo_set_orders
    (order_id, tenant_id, customer_id, status, created_at)
VALUES
    (101, 10, 1, 'PAID',     '2026-11-01 08:00:00+07'),
    (102, 10, 1, 'PENDING',  '2026-11-01 09:00:00+07'),
    (103, 10, 2, 'PAID',     '2026-11-02 08:00:00+07'),
    (104, 10, 3, 'PAID',     '2026-11-02 09:00:00+07'),
    (105, 10, 4, 'PAID',     '2026-11-03 08:00:00+07'),
    (106, 10, 5, 'PENDING',  '2026-11-03 09:00:00+07'),
    (107, 10, 5, 'PAID',     '2026-11-04 08:00:00+07'),
    (108, 20, 6, 'PAID',     '2026-11-04 09:00:00+07'),
    (109, 10, 2, 'PAID',     '2026-11-05 08:00:00+07'),
    (110, 10, 3, 'CANCELED', '2026-11-05 09:00:00+07');

INSERT INTO demo_set_order_items
    (order_id, line_no, sku, quantity, unit_price)
VALUES
    (101, 1, 'PEN', 2, 100.00),
    (101, 2, 'PAD', 1,  50.00),
    (102, 1, 'BOX', 1,  80.00),
    (103, 1, 'BOX', 2,  60.00),
    (104, 1, 'BAG', 1, 100.00),
    (104, 2, 'TAG', 2,  25.00),
    (105, 1, 'PEN', 1, 200.00),
    (107, 1, 'BOX', 1, 100.00),
    (107, 2, 'PEN', 1,  40.00),
    (108, 1, 'BAG', 1, 500.00),
    (109, 1, 'PAD', 1,  50.00),
    (110, 1, 'BOX', 1,  60.00);
```

Order 106 is a `PENDING` order **with no line items**. The dataset has two tenants; customer 4 is deactivated; order 110 is canceled. These cases help catch overly broad updates or join fanout bugs.

### 3.1. Net Amount Calculation Contract

Discounts:

| Tier | Discount rate | Multiplier |
| --- | ---: | ---: |
| GOLD | 10% | 0.90 |
| SILVER | 5% | 0.95 |
| STANDARD | 0% | 1.00 |

For an eligible order:

```text
gross = SUM(quantity * unit_price) across the order's line items
factor = 0.90 / 0.95 / 1.00 by tier
net_amount = ROUND(gross * factor, 2)
```

The **eligible** set must satisfy all of:

- `o.tenant_id = 10`.
- `o.status = 'PAID'`.
- `o.processed_at IS NULL`.
- Customer `c.is_active = TRUE` in the same tenant.
- Order has line items (in this sample, every eligible order has items).

Target orders are **101, 103, 104, 107, 109**.

| order_id | Gross | Tier | Expected Net |
| ---: | ---: | --- | ---: |
| 101 | 250.00 | GOLD | **225.00** |
| 103 | 120.00 | SILVER | **114.00** |
| 104 | 150.00 | STANDARD | **150.00** |
| 107 | 140.00 | SILVER | **133.00** |
| 109 | 50.00 | SILVER | **47.50** |
| **Total** | 710.00 | | **669.50** |

All `UPDATE` examples below can run inside `BEGIN ... ROLLBACK` so the sample data stays pristine. Choosing `COMMIT` causes `processed_at IS NULL` to exclude already-processed orders on subsequent runs—which is desirable for idempotency in production, but changes later practice outputs.

## 4. Row-by-Row Approach Using a PL/pgSQL Loop

First look at a straightforward procedural implementation. Inside a loop, read each eligible order, query gross from items, apply discount, and update the order:

```sql
BEGIN;

DO $$
DECLARE
    r RECORD;
    v_gross NUMERIC(14, 2);
    v_factor NUMERIC(4, 2);
BEGIN
    FOR r IN
        SELECT
            o.order_id,
            c.tier
        FROM demo_set_orders AS o
        JOIN demo_set_customers AS c
          ON c.customer_id = o.customer_id
         AND c.tenant_id = o.tenant_id
        WHERE o.tenant_id = 10
          AND o.status = 'PAID'
          AND o.processed_at IS NULL
          AND c.is_active = TRUE
        ORDER BY o.order_id
    LOOP
        SELECT SUM(i.quantity * i.unit_price)
        INTO v_gross
        FROM demo_set_order_items AS i
        WHERE i.order_id = r.order_id;

        IF v_gross IS NOT NULL THEN
            v_factor := CASE r.tier
                WHEN 'GOLD' THEN 0.90
                WHEN 'SILVER' THEN 0.95
                ELSE 1.00
            END;

            UPDATE demo_set_orders
            SET net_amount = ROUND(v_gross * v_factor, 2),
                processed_at = CURRENT_TIMESTAMP
            WHERE order_id = r.order_id
              AND tenant_id = 10
              AND processed_at IS NULL;
        END IF;
    END LOOP;
END;
$$;

SELECT order_id, net_amount
FROM demo_set_orders
WHERE order_id IN (101, 103, 104, 107, 109)
ORDER BY order_id;

ROLLBACK;
```

This clearly expresses intent, yet inside the loop it executes **one `SELECT SUM` and one `UPDATE` per order**. For N orders, that incurs repeated switches between the PL/pgSQL interpreter and SQL executor. If that loop lived in application code rather than a stored procedure, it would also pay a **network round-trip** for every single SQL statement.

### 4.1. Why Inspect the Loop Version First?

Only by understanding every detail of what the loop does can you build an exact set-based equivalent:

- The loop selects **eligible orders only**, not all orders.
- Gross is **`SUM` grouped by `order_id`**, not by `customer_id`.
- Discount comes from the tier of the **matching customer in the same tenant**.
- When an order has zero line items, the loop **skips** it because `v_gross IS NULL`.
- `processed_at IS NULL` in the `UPDATE` prevents overwriting already-processed rows.
- PostgreSQL's `CURRENT_TIMESTAMP` remains stable within a transaction; if business logic relies on a different clock function, semantics may differ.

A rewrite that merges everything into one statement while dropping even one condition is a **broken optimization**.

### 4.2. "Loop in a Stored Procedure" May Beat "Loop in Application Code"

Because stored procedures run close to data, they eliminate network round-trips, yet firing N separate queries with identical shapes still incurs per-statement overhead and forfeits holistic query optimization. Do not confuse "moving a loop into the database" with "rewriting into set-based operations."

## 5. Rewriting with GROUP BY, CASE, and UPDATE ... FROM

Instead of fetching items per order, aggregate gross for **all orders** with one `GROUP BY`, join customers for discounts, and bulk-update target orders:

```sql
BEGIN;

WITH gross_per_order AS (
    SELECT
        i.order_id,
        SUM(i.quantity * i.unit_price) AS gross_amount
    FROM demo_set_order_items AS i
    GROUP BY i.order_id
),
eligible AS (
    SELECT
        o.order_id,
        ROUND(
            g.gross_amount *
            CASE c.tier
                WHEN 'GOLD' THEN 0.90
                WHEN 'SILVER' THEN 0.95
                ELSE 1.00
            END,
            2
        ) AS new_net_amount
    FROM demo_set_orders AS o
    JOIN demo_set_customers AS c
      ON c.customer_id = o.customer_id
     AND c.tenant_id = o.tenant_id
    JOIN gross_per_order AS g
      ON g.order_id = o.order_id
    WHERE o.tenant_id = 10
      AND o.status = 'PAID'
      AND o.processed_at IS NULL
      AND c.is_active = TRUE
)
UPDATE demo_set_orders AS target
SET net_amount = e.new_net_amount,
    processed_at = CURRENT_TIMESTAMP
FROM eligible AS e
WHERE target.order_id = e.order_id
  AND target.tenant_id = 10
  AND target.processed_at IS NULL
RETURNING target.order_id, target.net_amount;

-- Verify 5 rows updated, total net 669.50 inside the transaction.
ROLLBACK;
```

Here there is **no procedural loop over individual orders**. SQL declares `gross_per_order`, joins it into `eligible`, and applies one bulk `UPDATE`.

### 5.1. Step-by-Step Mechanics

1. **`gross_per_order`:** strictly one row per order thanks to `GROUP BY i.order_id`.
2. **`eligible`:** joins orders and customers, keeping only tenant 10, `PAID`, unprocessed, active customers.
3. **`CASE`:** maps customer tier to the discount factor.
4. **`ROUND`:** rounds at the **order level** to two decimal places.
5. **`UPDATE ... FROM`:** updates each target order using `e.new_net_amount`.
6. **`RETURNING`:** reports affected rows and computed values for verification.
7. **`ROLLBACK`:** leaves sample tables clean for subsequent examples.

### 5.2. Guaranteeing at Most One Source Row Per Target Row

In PostgreSQL, `UPDATE ... FROM` becomes non-deterministic if **one target row joins to multiple source rows**, because PostgreSQL makes no guarantee about which source row wins.

Here:

- `gross_per_order` contains at most one row per `order_id`.
- `demo_set_orders.order_id` is a `PRIMARY KEY`.
- `demo_set_customers.customer_id` is a `PRIMARY KEY`.
- The keys and join conditions prove a 1:1 match per target order.

Never drop `GROUP BY` and join raw items directly into `UPDATE`:

```sql
-- Invalid for order net calculation: one order matches multiple items.
UPDATE demo_set_orders AS o
SET net_amount = i.quantity * i.unit_price
FROM demo_set_order_items AS i
WHERE i.order_id = o.order_id;
```

For order 101 (two items), there is zero guarantee of summing to 250. That is **broken equivalence**, not optimization.

### 5.3. Are CTEs Always Materialized?

No. In modern PostgreSQL, depending on query structure and engine version, CTEs may be inlined/folded into the main query or materialized per planner heuristics or hints. CTEs here clarify **grain per step**. Never assume "`WITH` always creates a temp table" or "`WITH` is always faster than a subquery"—always inspect the actual execution plan.

### 5.4. Aggregate All Items First or Filter Target Orders First?

`gross_per_order` above groups every row in `demo_set_order_items`, and `eligible` narrows it afterward. On huge tables, you can reduce wasted aggregation by **filtering target orders first** and joining only their items. That is another valid set-based rewrite—just ensure predicates and per-order grouping stay exact before benchmarking plans.

## 6. Logical Optimization: Filtering Targets Before Aggregating

The query below isolates `target_orders` first and aggregates only those orders:

```sql
WITH target_orders AS (
    SELECT
        o.order_id,
        c.tier
    FROM demo_set_orders AS o
    JOIN demo_set_customers AS c
      ON c.customer_id = o.customer_id
     AND c.tenant_id = o.tenant_id
    WHERE o.tenant_id = 10
      AND o.status = 'PAID'
      AND o.processed_at IS NULL
      AND c.is_active = TRUE
),
computed AS (
    SELECT
        t.order_id,
        ROUND(
            SUM(i.quantity * i.unit_price) *
            CASE t.tier
                WHEN 'GOLD' THEN 0.90
                WHEN 'SILVER' THEN 0.95
                ELSE 1.00
            END,
            2
        ) AS new_net_amount
    FROM target_orders AS t
    JOIN demo_set_order_items AS i
      ON i.order_id = t.order_id
    GROUP BY t.order_id, t.tier
)
SELECT order_id, new_net_amount
FROM computed
ORDER BY order_id;
```

Expect the five rows matching Section 3.1. Running this as a read-only `SELECT` lets you verify the math before touching any stored rows.

### 6.1. Never Blindly `SELECT *` Across Multi-Column CTEs for Updates

Extra columns in intermediate CTEs can sneak duplicates into a join. Define **each step's key/grain** explicitly and project only required columns. Every `order_id` in `computed` must produce **one `new_net_amount`**.

### 6.2. Item Join Behavior for Orders Without Items

Here, an `INNER JOIN` with items omits zero-item orders from `computed`—matching Section 4's loop, which skipped `v_gross IS NULL`. However, if requirements ever specify "orders with no items get `gross = 0`," switch to `LEFT JOIN` + `COALESCE` and define explicitly whether zero-item orders are valid.

### 6.3. Propagate Tenant Scope Through Every Needed Key

In our lab schema, `order_id` is globally unique, so `i.order_id = t.order_id` is unambiguous. In production multi-tenant schemas where `order_id` is unique only **within a tenant**, joins must carry `tenant_id`, and item tables need matching tenant keys. Never relax join predicates just because a small sample works.

## 7. From Verified SELECT to Set-Based UPDATE

Once the `SELECT` output matches expectations, convert it into the `UPDATE` source:

```sql
BEGIN;

WITH target_orders AS (
    SELECT o.order_id, c.tier
    FROM demo_set_orders AS o
    JOIN demo_set_customers AS c
      ON c.customer_id = o.customer_id
     AND c.tenant_id = o.tenant_id
    WHERE o.tenant_id = 10
      AND o.status = 'PAID'
      AND o.processed_at IS NULL
      AND c.is_active = TRUE
),
computed AS (
    SELECT
        t.order_id,
        ROUND(
            SUM(i.quantity * i.unit_price) *
            CASE t.tier
                WHEN 'GOLD' THEN 0.90
                WHEN 'SILVER' THEN 0.95
                ELSE 1.00
            END, 2
        ) AS new_net
    FROM target_orders AS t
    JOIN demo_set_order_items AS i
      ON i.order_id = t.order_id
    GROUP BY t.order_id, t.tier
)
UPDATE demo_set_orders AS o
SET net_amount = c.new_net,
    processed_at = CURRENT_TIMESTAMP
FROM computed AS c
WHERE o.order_id = c.order_id
  AND o.tenant_id = 10
  AND o.processed_at IS NULL
RETURNING o.order_id, o.net_amount, o.processed_at;

-- Inside transaction: expect 5 rows.
SELECT COUNT(*) AS processed_orders,
       SUM(net_amount) AS total_net
FROM demo_set_orders
WHERE tenant_id = 10
  AND processed_at IS NOT NULL;

ROLLBACK;
```

From the baseline rows: `processed_orders = 5` and `total_net = 669.50`.

**Keep in mind:** checking affected row counts is part of the contract, not just checking for zero SQL errors. If the job expected five orders yet `UPDATE` returned three because a concurrent transaction processed two, the application must decide whether that concurrency outcome is benign or an error to alert on.

## 8. Verify Equivalence Before Benchmarking Speed

A query running in 20 ms that double-counts revenue is **wrong**. Before comparing execution plans between a loop and set-based SQL, verify:

1. Exact same target set: tenant, status, active flag, processed state.
2. Each order appears **exactly once** in output.
3. Net amounts match down to the agreed rounding rule.
4. Both treat zero-item orders identically.
5. `NULL`, zero, negative, and malformed records behave per spec.
6. Triggers, audit logs, constraints, and error modes are accounted for.
7. Under concurrency, transactions, isolation, and idempotency hold.

### 8.1. Comparing Two Formulations at the SELECT Level

To compare without modifying tables, build **two `SELECT` CTEs**: one using a per-order correlated subquery, and one using set-based `GROUP BY`.

```sql
WITH
eligible AS (
    SELECT o.order_id, c.tier
    FROM demo_set_orders AS o
    JOIN demo_set_customers AS c
      ON c.customer_id = o.customer_id
     AND c.tenant_id = o.tenant_id
    WHERE o.tenant_id = 10
      AND o.status = 'PAID'
      AND o.processed_at IS NULL
      AND c.is_active = TRUE
),
per_order_query AS (
    SELECT
        e.order_id,
        ROUND(
            (SELECT SUM(i.quantity * i.unit_price)
             FROM demo_set_order_items AS i
             WHERE i.order_id = e.order_id) *
            CASE e.tier
                WHEN 'GOLD' THEN 0.90
                WHEN 'SILVER' THEN 0.95
                ELSE 1.00
            END, 2
        ) AS new_net
    FROM eligible AS e
),
grouped_query AS (
    SELECT
        e.order_id,
        ROUND(
            SUM(i.quantity * i.unit_price) *
            CASE e.tier
                WHEN 'GOLD' THEN 0.90
                WHEN 'SILVER' THEN 0.95
                ELSE 1.00
            END, 2
        ) AS new_net
    FROM eligible AS e
    LEFT JOIN demo_set_order_items AS i
      ON i.order_id = e.order_id
    GROUP BY e.order_id, e.tier
),
a_minus_b AS (
    SELECT * FROM per_order_query
    EXCEPT ALL
    SELECT * FROM grouped_query
),
b_minus_a AS (
    SELECT * FROM grouped_query
    EXCEPT ALL
    SELECT * FROM per_order_query
)
SELECT 'PER_ORDER_ONLY' AS side, *
FROM a_minus_b
UNION ALL
SELECT 'GROUPED_ONLY' AS side, *
FROM b_minus_a;
```

Expect **0 rows** on the sample dataset. `EXCEPT ALL` catches discrepancies even in **duplicate row multiplicities**, unlike standard set-deduplicating `EXCEPT`.

**Note:** this `SELECT` comparison proves formula equivalence on the current snapshot; it does not automatically prove identical trigger, update, or concurrency behavior. Exhaustive equivalence still depends on schema invariants and boundary test cases.

### 8.2. Why Use `LEFT JOIN` in `grouped_query`?

The scalar subquery `SUM` returns `NULL` when an order has no items. Had `grouped_query` used `INNER JOIN`, a zero-item order would **vanish from the result**, producing a different row count. `LEFT JOIN` preserves the order with `SUM(...)` evaluating to `NULL`, matching the subquery semantics.

Both `UPDATE` implementations in Sections 4–7 intentionally skip zero-item orders. Keeping zero-item orders with `NULL` net inside the `SELECT` comparison verifies formula parity cleanly, while prior to running `UPDATE` you still enforce the contract on whether zero-item orders should be skipped or updated. Always **compare within identical scope**.

### 8.3. Rounding: Same Total Does Not Always Mean Same Formula

These two expressions:

```sql
ROUND(SUM(quantity * unit_price) * factor, 2)
```

and:

```sql
SUM(ROUND(quantity * unit_price * factor, 2))
```

do not always agree when line items produce fractional cents. Half-cent rounding across lines diverges from rounding the order sum. This lesson specifies **order-level rounding**; never "optimize" by pushing `ROUND` down into individual items unless the business contract mandates line-level rounding.

## 9. Replacing N Aggregate SELECTs with One GROUP BY

Applications commonly run:

```text
for customer in customers:
    SELECT COUNT(*) FROM orders WHERE customer_id = customer.id
    SELECT SUM(...) FROM orders WHERE customer_id = customer.id
```

With N customers, that triggers 2N `SELECT` queries and round-trips.

Replace it with:

```sql
SELECT
    o.customer_id,
    COUNT(*) AS order_count,
    COUNT(*) FILTER (WHERE o.status = 'PAID') AS paid_count
FROM demo_set_orders AS o
WHERE o.tenant_id = 10
GROUP BY o.customer_id
ORDER BY o.customer_id;
```

This summarizes all tenant-10 orders per customer in a single query. Confirm whether the business metric counts **all orders** or excludes canceled/soft-deleted records.

### 9.1. Preserving Customers With Zero Orders via `LEFT JOIN`

If the contract says "show every active customer, including those with 0 orders":

```sql
SELECT
    c.customer_id,
    c.full_name,
    COUNT(o.order_id) AS paid_order_count,
    COALESCE(
        SUM(o.net_amount) FILTER (WHERE o.status = 'PAID'),
        0
    ) AS paid_net_total
FROM demo_set_customers AS c
LEFT JOIN demo_set_orders AS o
  ON o.customer_id = c.customer_id
 AND o.tenant_id = c.tenant_id
 AND o.status = 'PAID'
WHERE c.tenant_id = 10
  AND c.is_active = TRUE
GROUP BY c.customer_id, c.full_name
ORDER BY c.customer_id;
```

Keeping `o.status = 'PAID'` inside the `ON` clause retains customers who have no paid orders. Because `net_amount` starts out `NULL` in our demo table, `SUM(o.net_amount)` returns `NULL` and `COALESCE` outputs `0`; once net calculation is committed, totals reflect actual amounts.

### 9.2. `COUNT(*)` After `LEFT JOIN` Is a Trap

A customer with zero `PAID` orders still produces **one NULL-extended row** from `LEFT JOIN`. `COUNT(*)` returns `1`, whereas `COUNT(o.order_id)` returns `0`. Never switch to `COUNT(*)` blindly based on rumors that it is "faster."

### 9.3. Conditional Aggregation Using `CASE`

In DBMSs without `FILTER` syntax:

```sql
SUM(CASE WHEN status = 'PAID' THEN 1 ELSE 0 END)
```

substitutes cleanly for `COUNT(*) FILTER (WHERE status = 'PAID')`. Watch out: omitting `ELSE 0` (`SUM(CASE ... THEN 1 END)`) returns `NULL` rather than `0` for groups without matches. Preserve exact `NULL` semantics when rewriting.

## 10. Replacing INSERT Loops with `INSERT ... SELECT`

A recurring task: generating summary snapshots across many customers. Instead of:

```text
for each customer:
    calculate totals
    INSERT summary row
```

use a single `INSERT INTO ... SELECT`.

Create a temporary summary table:

```sql
CREATE TEMP TABLE demo_set_customer_summary (
    tenant_id INTEGER NOT NULL,
    customer_id INTEGER NOT NULL,
    paid_order_count BIGINT NOT NULL,
    paid_gross NUMERIC(14, 2) NOT NULL,
    calculated_at TIMESTAMPTZ NOT NULL,
    PRIMARY KEY (tenant_id, customer_id)
);
```

Populate the snapshot in one statement from orders and line items:

```sql
BEGIN;

WITH order_gross AS (
    SELECT
        o.order_id,
        o.tenant_id,
        o.customer_id,
        o.status,
        COALESCE(SUM(i.quantity * i.unit_price), 0) AS gross
    FROM demo_set_orders AS o
    LEFT JOIN demo_set_order_items AS i
      ON i.order_id = o.order_id
    WHERE o.tenant_id = 10
    GROUP BY o.order_id, o.tenant_id, o.customer_id, o.status
)
INSERT INTO demo_set_customer_summary (
    tenant_id, customer_id,
    paid_order_count, paid_gross, calculated_at
)
SELECT
    c.tenant_id,
    c.customer_id,
    COUNT(g.order_id) FILTER (WHERE g.status = 'PAID'),
    COALESCE(
        SUM(g.gross) FILTER (WHERE g.status = 'PAID'),
        0
    ),
    CURRENT_TIMESTAMP
FROM demo_set_customers AS c
LEFT JOIN order_gross AS g
  ON g.customer_id = c.customer_id
 AND g.tenant_id = c.tenant_id
WHERE c.tenant_id = 10
  AND c.is_active = TRUE
GROUP BY c.tenant_id, c.customer_id;

SELECT *
FROM demo_set_customer_summary
ORDER BY customer_id;

ROLLBACK;
```

Here the snapshot generates **one row per active customer**, including customers without orders. Gross totals are aggregated to order grain first before rolling up to customer grain, preventing fanout across multi-line orders.

### 10.1. `INSERT ... SELECT` and Atomicity

In PostgreSQL, a single `INSERT ... SELECT` runs atomically inside the active transaction. To commit the snapshot together with updates to other tables, wrap all statements in one explicit transaction. A giant single statement never automatically makes downstream non-DB actions atomic.

### 10.2. Rerunning Snapshots

Because the table enforces a `PRIMARY KEY`, rerunning a plain `INSERT` after `COMMIT` triggers a unique violation. To support reruns, choose explicitly:

- Delete/refresh the full snapshot inside one controlled transaction.
- Use `INSERT ... ON CONFLICT DO UPDATE` on unique keys.
- Partition snapshots with `snapshot_date` in the primary key.
- Insert only missing customers via an anti-join with concurrency guards.

Never assume a batch job is "safe to rerun anytime" without explicit idempotency design.

## 11. Set-Based UPSERT Instead of Select-Then-Insert/Update Loops

A common procedural pattern:

```text
for each summary:
    SELECT exists?
    if exists:
        UPDATE
    else:
        INSERT
```

not only fires many round-trips, it also suffers from a **race condition** between `SELECT` and `INSERT` when two workers execute concurrently.

PostgreSQL supports `INSERT ... ON CONFLICT ... DO UPDATE`:

```sql
INSERT INTO demo_set_customer_summary (
    tenant_id, customer_id,
    paid_order_count, paid_gross, calculated_at
)
SELECT
    c.tenant_id,
    c.customer_id,
    COUNT(o.order_id) FILTER (WHERE o.status = 'PAID'),
    COALESCE(
        SUM(
            CASE
                WHEN o.status = 'PAID'
                THEN o.net_amount
            END
        ),
        0
    ),
    CURRENT_TIMESTAMP
FROM demo_set_customers AS c
LEFT JOIN demo_set_orders AS o
  ON o.customer_id = c.customer_id
 AND o.tenant_id = c.tenant_id
WHERE c.tenant_id = 10
  AND c.is_active = TRUE
GROUP BY c.tenant_id, c.customer_id
ON CONFLICT (tenant_id, customer_id)
DO UPDATE SET
    paid_order_count = EXCLUDED.paid_order_count,
    paid_gross = EXCLUDED.paid_gross,
    calculated_at = EXCLUDED.calculated_at;
```

**Semantic note:** this snippet aggregates **already-computed `net_amount`**. If net calculation was rolled back or not yet committed, `net_amount` is `NULL` and sums evaluate to `0`. It illustrates `UPSERT` syntax, not the gross item calculation from Section 10.

### 11.1. Requires a Real Unique Constraint

`ON CONFLICT (tenant_id, customer_id)` relies on an actual database `UNIQUE` or `PRIMARY KEY` index. Pre-checking existence with `SELECT` cannot stop two concurrent transactions from inserting conflicting summary rows.

### 11.2. UPSERT Does Not Automatically Remove Stale Rows

`UPSERT` inserts or updates keys present in the source query. If an active customer later becomes inactive and drops out of the `SELECT`, their old summary row remains in the table unless separately deleted, marked stale, or refreshed. **Full synchronization** requires more than upserting active keys alone.

### 11.3. The Source Must Contain No Duplicate Conflict Keys

A set-based `UPSERT` feeding multiple source rows with the same conflict key throws an error or behaves unpredictably depending on the DBMS. Group or deduplicate **by the exact conflict key** before upserting, using an explicit tie-breaking rule. Never slap `DISTINCT` onto differing rows indiscriminately.

## 12. Replacing DELETE Loops with `DELETE ... WHERE EXISTS`

Suppose you need to purge **summary rows that no longer belong to any active customer**. A loop reads each summary row and queries customers. Declaratively, express it as a set operation:

```sql
DELETE FROM demo_set_customer_summary AS s
WHERE s.tenant_id = 10
  AND NOT EXISTS (
      SELECT 1
      FROM demo_set_customers AS c
      WHERE c.tenant_id = s.tenant_id
        AND c.customer_id = s.customer_id
        AND c.is_active = TRUE
  );
```

Conceptually, this is an **anti-semi join**: delete any summary lacking a matching active customer.

### 12.1. `NOT EXISTS` Handles `NULL`s More Safely Than `NOT IN`

Writing:

```sql
WHERE customer_id NOT IN (SELECT customer_id FROM ...)
```

produces unintuitive empty results whenever the subquery emits even one `NULL`, due to SQL three-valued logic. Correlated `NOT EXISTS` expresses "no matching valid record exists" cleanly without the `NULL` trap.

### 12.2. `DELETE USING` in PostgreSQL

When deleting rows that **match** records in a driving table:

```sql
DELETE FROM target_table AS t
USING source_table AS s
WHERE t.business_key = s.business_key
  AND s.should_delete = TRUE;
```

Verify join predicates and tenant filters carefully. `DELETE USING` does not replace `NOT EXISTS` universally: `USING` targets matches, whereas `NOT EXISTS` handles non-matches naturally.

### 12.3. Bulk Deletes Also Need Operational Planning

Deleting 10 million rows in one transaction bloats WAL logs, retains locks, spikes replication lag, and strains `VACUUM`. Keep deletion logic set-based, yet execute in **controlled key-ordered batches with separate commits** when table size demands it.

## 13. Replacing Rules-Lookup Update Loops with UPDATE JOIN

Suppose a staging table arrives with updated catalog prices:

```sql
CREATE TEMP TABLE demo_set_catalog (
    sku TEXT PRIMARY KEY,
    current_price NUMERIC(12, 2) NOT NULL CHECK (current_price >= 0)
);

CREATE TEMP TABLE demo_set_price_stage (
    batch_id TEXT NOT NULL,
    sku TEXT NOT NULL,
    new_price NUMERIC(12, 2) NOT NULL CHECK (new_price >= 0),
    PRIMARY KEY (batch_id, sku)
);

INSERT INTO demo_set_catalog VALUES
    ('PEN', 95.00),
    ('PAD', 45.00),
    ('BOX', 65.00),
    ('BAG', 110.00);

INSERT INTO demo_set_price_stage VALUES
    ('batch-1', 'PEN', 100.00),
    ('batch-1', 'PAD',  50.00),
    ('batch-1', 'BOX',  60.00);
```

Instead of looping over each SKU:

```sql
BEGIN;

UPDATE demo_set_catalog AS p
SET current_price = s.new_price
FROM demo_set_price_stage AS s
WHERE s.batch_id = 'batch-1'
  AND s.sku = p.sku
RETURNING p.sku, p.current_price;

ROLLBACK;
```

One `UPDATE` refreshes all matching catalog entries from the stage table. `PRIMARY KEY (batch_id, sku)` enforces **at most one new price per SKU within a batch**, eliminating multi-match ambiguity.

### 13.1. What If Staging Allows Duplicate Keys?

If staging admits multiple prices for one SKU, `UPDATE FROM` has no well-defined choice. Enforce one of:

- Reject duplicate keys during staging validation.
- Select the latest `effective_at` row using a deterministic tie-breaker.
- Aggregate/resolve conflicts using explicit business precedence.
- Log conflicts to an audit/reject table and quarantine dirty batches.

Never mask duplicate keys with an unordered `LIMIT 1` subquery.

### 13.2. Never Retroactively Alter Historical Orders

Raising today's catalog price **does not** automatically mean recalculating prices on yesterday's paid orders. In our model, `demo_set_order_items.unit_price` captures the price at order time. Always confirm whether **historical financial columns are immutable** before running bulk price updates.

## 14. Window Functions Replace Many Stateful Loops

Loops often appear when searching for **each customer's most recent order**:

```text
for each customer:
    SELECT latest order ORDER BY created_at DESC LIMIT 1
```

In PostgreSQL, write:

```sql
SELECT customer_id, order_id, created_at
FROM (
    SELECT
        o.customer_id,
        o.order_id,
        o.created_at,
        ROW_NUMBER() OVER (
            PARTITION BY o.customer_id
            ORDER BY o.created_at DESC, o.order_id DESC
        ) AS rn
    FROM demo_set_orders AS o
    WHERE o.tenant_id = 10
) AS ranked
WHERE rn = 1
ORDER BY customer_id;
```

Each customer partition receives sequential row numbers, with `ORDER BY created_at DESC, order_id DESC` providing a unique **tie-breaker**.

### 14.1. `ROW_NUMBER` vs. `RANK`

If two orders share the exact same timestamp:

- `ROW_NUMBER() = 1` picks exactly one row per the deterministic order.
- `RANK() = 1` returns **all tied rows**.

Replacing `ROW_NUMBER` with `RANK` changes cardinality and breaks equivalence. Omitting the tie-breaker makes the chosen row non-deterministic across ties.

### 14.2. Running Totals with `SUM OVER`

Replacing a procedural loop that accumulates totals chronologically:

```sql
SELECT
    o.customer_id,
    o.order_id,
    o.created_at,
    COALESCE(o.net_amount, 0) AS net_amount,
    SUM(COALESCE(o.net_amount, 0)) OVER (
        PARTITION BY o.customer_id
        ORDER BY o.created_at, o.order_id
        ROWS BETWEEN UNBOUNDED PRECEDING AND CURRENT ROW
    ) AS running_net
FROM demo_set_orders AS o
WHERE o.tenant_id = 10
ORDER BY o.customer_id, o.created_at, o.order_id;
```

Specify `ROWS BETWEEN ...` explicitly so running sums accumulate **row by row**, avoiding default `RANGE` frames that group peer timestamps together. With `net_amount` initially `NULL`, the sample outputs `0` until net calculation is committed.

### 14.3. Window Functions Preserve Grain

Window calculations keep all input rows rather than collapsing each customer into a single row like `GROUP BY`. When you need **one row per customer**, follow up with `WHERE rn = 1` or aggregate separately. Never replace `GROUP BY` with a window function and forget to reduce cardinality.

## 15. Using CASE Instead of Row-by-Row IF Logic

Imperative logic like:

```text
if tier == GOLD: factor = .90
else if tier == SILVER: factor = .95
else factor = 1
```

translates directly to:

```sql
CASE tier
    WHEN 'GOLD' THEN 0.90
    WHEN 'SILVER' THEN 0.95
    ELSE 1.00
END
```

`CASE` works inside `SELECT`, `UPDATE`, `ORDER BY`, and aggregates. Keep in mind:

- `CASE` is a **scalar expression**, not a loop or transaction control statement.
- If `tier` is `NULL` or an unexpected string, `ELSE` governs the fallback. Our schema enforces valid tiers with `CHECK`; without such a constraint, `ELSE 1.00` could mask invalid business data silently.
- Watch out for division-by-zero, invalid casts, or volatile expressions—optimizers do not always evaluate every SQL construct strictly lazily. Never rely solely on `CASE` as a substitute for proper types and validation.

### 15.1. Store Complex Dynamic Rules in Data Tables

If pricing involves 100 frequently changing tiers or campaigns, a giant `CASE` becomes unmaintainable. Move rules into a `discount_rules` table keyed by tier and effective dates, and join to it.

When joining rules, prove **each order matches at most one active rule**. Overlapping effective date ranges multiply rows and corrupt calculations.

## 16. Row-Wise Procedural Function Calls: Consider Set Expressions

Writing:

```sql
SELECT
    order_id,
    calculate_net_amount(order_id)
FROM orders;
```

looks concise, yet if `calculate_net_amount` (a hypothetical function) queries the items table per order, you are still executing **per-row queries inside the function**. Depending on engine and function volatility, the optimizer often cannot inline or optimize across the function boundary.

### 16.1. Pure SQL Functions vs. Querying Functions

Consider a pure value-mapping SQL function:

```sql
CREATE OR REPLACE FUNCTION pg_temp.demo_discount_factor(p_tier TEXT)
RETURNS NUMERIC
LANGUAGE sql
IMMUTABLE
AS $$
    SELECT CASE p_tier
        WHEN 'GOLD' THEN 0.90::NUMERIC
        WHEN 'SILVER' THEN 0.95::NUMERIC
        ELSE 1.00::NUMERIC
    END
$$;
```

It maps one scalar value without querying tables:

```sql
SELECT customer_id, tier,
       pg_temp.demo_discount_factor(tier) AS factor
FROM demo_set_customers
WHERE tenant_id = 10;
```

Whether a small `IMMUTABLE` SQL function inlines cleanly as `CASE` depends on language (`sql` vs. `plpgsql`), volatility, and PostgreSQL version. **Never claim every UDF is slow.** What you want to eliminate is issuing expensive per-row table queries inside functions when a single `JOIN`/`GROUP BY` handles the whole set.

### 16.2. Never Blindly Vectorize Functions With Side Effects

If a function emits events, advances sequences, writes autonomous/audit logs, or triggers external services, refactoring or reordering evaluations alters **side-effect counts and timing**. Only refactor pure functions with verified determinism, volatility, and permissions.

### 16.3. Stored Procedures Remain Valuable

A stored procedure works great orchestrating **a handful of set-based statements** inside explicit transaction boundaries:

```text
BEGIN business flow
    validate batch via set-based SELECT
    UPDATE ... FROM set
    INSERT ... SELECT audit/outbox
    verify affected row count
COMMIT / ROLLBACK
```

This strikes an ideal balance: procedures **coordinate workflow steps**, while set-based SQL avoids unneeded per-row loops.

## 17. One Giant Statement vs. Multiple Set-Based Batches?

Replacing N cursor iterations with one 50-million-row `UPDATE` removes per-statement overhead but introduces operational risks:

- Massive transaction log / WAL spikes.
- Long-held row locks and dead tuples.
- Increased replication lag.
- Huge CDC/stream bursts.
- Heavy strain on autovacuum/purge workers.
- Expensive, slow rollbacks on failure.
- Memory exhaustion or temp sort/hash spills.
- Statement timeouts and tied-up connections.

Often the most practical architecture is a **batch loop**, where each batch executes **one or more set-based SQL statements**.

### 17.1. Distinguish the Two Loop Shapes

```text
RBAR:
  for each order:
      SELECT items
      UPDATE order

SET-BASED BATCHING:
  for each batch of many orders:
      single set SELECT/GROUP BY
      UPDATE all orders in batch
      COMMIT batch
```

Batching still loops at the **batch level**, but avoids executing N separate SQL statements for N individual rows.

### 17.2. Size Batches by Measurement

There is no universal optimal batch size. Depending on row width, indexes, triggers, WAL throughput, replication lag, and SLAs, a batch may be a few hundred, a few thousand, or larger. Start conservatively, measure rows/sec, transaction duration, lock waits, and peer latency, then tune empirically.

### 17.3. Use Keyset Pagination Over `OFFSET` for Batching

When scanning monotonically keyed orders:

```sql
SELECT order_id
FROM demo_set_orders
WHERE tenant_id = 10
  AND status = 'PAID'
  AND processed_at IS NULL
  AND order_id > :last_order_id
ORDER BY order_id
LIMIT :batch_size;
```

(`:last_order_id` and `:batch_size` denote conceptual driver bind parameters, not literal `psql` syntax.) Claim the batch keys, run the set-based `UPDATE` on those keys, and advance the checkpoint to the **last successfully committed key**.

Using `OFFSET` while rows are concurrently modified or excluded shifts page boundaries and silently skips rows. Keyset batching is far easier to reason about.

### 17.4. Checkpointing Breaks Whole-Job Atomicity

When each batch commits separately, the overall job **is no longer all-or-nothing atomic**. You must design idempotency, persistent checkpoints, batch state tracking, and crash recovery. If business requirements strictly mandate "all 50 million rows confirm atomically together," splitting commits violates the contract.

## 18. Concurrent Workers: `FOR UPDATE SKIP LOCKED`

PostgreSQL supports `FOR UPDATE SKIP LOCKED`, valuable for task queues where parallel workers claim **uncontested rows**.

Batch-claiming pattern:

```sql
BEGIN;

WITH next_batch AS (
    SELECT order_id
    FROM demo_set_orders
    WHERE tenant_id = 10
      AND status = 'PAID'
      AND processed_at IS NULL
    ORDER BY order_id
    FOR UPDATE SKIP LOCKED
    LIMIT 100
)
SELECT order_id
FROM next_batch
ORDER BY order_id;

-- In production, the batch updates must execute
-- inside this same transaction/connection holding the locks.
ROLLBACK;
```

`FOR UPDATE` locks selected rows while `SKIP LOCKED` skips rows currently locked by peer workers, eliminating lock contention between workers.

### 18.1. Limitations of `SKIP LOCKED`

- Provides a **lock-time inconsistent view**, suited to queue processing—never use it for consistent point-in-time financial reports.
- Long-locked rows get skipped repeatedly, requiring fairness/starvation monitoring.
- Still demands proper claimed/processed state transitions and idempotency after worker crashes.
- Simply running `SELECT ... FOR UPDATE SKIP LOCKED` then `ROLLBACK` marks nothing processed.
- Batch key selection does not fix join fanout bugs in subsequent updates.

### 18.2. Updating Directly from the Claimed Batch

In production, fold `next_batch` directly into the `UPDATE` CTE with `RETURNING`, or compute and update within the same short transaction before committing. Never hold claimed locks across slow API calls or user waits.

### 18.3. Fewer Round-Trips Does Not Justify Long Locks

One short set-based batch transaction is a huge win. If a single update runs for minutes or hours, monitor lock contention, partitioning, and retry budgets closely.

## 19. Transactions and Atomicity When Replacing Loops

Compare the two error models:

```text
Loop committing per row:
    UPDATE 101; COMMIT
    UPDATE 103; COMMIT
    UPDATE 104; error
    -> 101 and 103 stay committed

Single set-based UPDATE in a transaction:
    BEGIN
    UPDATE 101, 103, 104 together
    -> constraint violation on 104
    ROLLBACK
    -> none of the uncommitted changes persist
```

They have **different failure and commit semantics**. When all-or-nothing atomicity is required, one transaction fits naturally. When partial success with per-row rejection is required, introduce staging, rejection tables, or controlled batches deliberately.

### 19.1. One Bad Row Fails the Whole Set Statement

In PostgreSQL, one row violating a constraint aborts the entire set `UPDATE` and leaves an open transaction in an aborted state. Do not expect the database to "skip bad rows and keep good ones." If partial acceptance is required, add pre-validation, staging tables, explicit `SAVEPOINT` handling, or smaller batches.

### 19.2. Combining Multiple Set Statements in One Transaction

A workflow often runs:

```text
BEGIN
  UPDATE orders ... FROM computed
  INSERT audit ... SELECT ...
  INSERT outbox ...
COMMIT
```

Each statement operates on sets, and the transaction commits them atomically. To ensure audit/outbox rows reflect the **exact** updated orders, capture them via `RETURNING` or staging keys rather than re-running a second `SELECT` whose predicates could drift concurrently.

### 19.3. PostgreSQL `RETURNING` as an Audit Source

Conceptual example:

```sql
WITH changed AS (
    UPDATE demo_set_catalog AS p
    SET current_price = s.new_price
    FROM demo_set_price_stage AS s
    WHERE s.batch_id = 'batch-1'
      AND s.sku = p.sku
    RETURNING p.sku, p.current_price
)
SELECT COUNT(*) AS affected_products
FROM changed;
```

Running this outside `BEGIN`/`ROLLBACK` **commits the price updates**. When testing, wrap it:

```text
BEGIN;
... UPDATE ... RETURNING ...;
ROLLBACK;
```

`RETURNING` yields the exact rows modified by `UPDATE`/`INSERT`/`DELETE` for counts and auditing. Check your DBMS version/staging design if you need both before- and after-values rather than assuming `RETURNING current_price` emits both.

## 20. Concurrency: Set-Based SQL Does Not Eliminate Every Race

Suppose two workers simultaneously target `processed_at IS NULL`:

- The DBMS applies row locks and isolation rules.
- One worker may block waiting for the other.
- After lock release, isolation rules govern whether predicates re-evaluate or fail.
- Deadlocks or serialization errors still occur and require bounded retries.

### 20.1. Put State Guards Inside the `UPDATE` Predicate

```sql
UPDATE demo_set_orders
SET processed_at = CURRENT_TIMESTAMP
WHERE tenant_id = 10
  AND status = 'PAID'
  AND processed_at IS NULL
RETURNING order_id;
```

Compared to "`SELECT` unprocessed orders, think for seconds, then blindly `UPDATE` IDs," guarding state right inside `UPDATE` checks eligibility at write time. If calculations read other concurrently modified tables, verify snapshots, locks, and cross-table invariants too.

### 20.2. Idempotency

Checking `processed_at IS NULL` stops simple double-updates, yet complex pipelines still ask:

- What if net amounts committed, then the worker crashed before emitting an event?
- Could setting `processed_at` early skip a failed ledger step?
- If the job reruns under updated rules, should processed orders be skipped or version-recalculated?

Track `operation_id`/`batch_id`, explicit state columns, source snapshots, and use a transactional outbox inside the same commit when emitting external events.

### 20.3. Never Overwrite State Using Stale Application Reads

Two requests reading `balance = 100` and writing `90` and `80` suffer lost updates. Relative checked writes (`SET balance = balance - 10 WHERE balance >= 10`) enforce invariants atomically at write time; for multi-step flows, use row locks or optimistic `version` columns.

### 20.4. Deadlocks and Isolation

A set-based `UPDATE` can lock multiple rows. If two concurrent transactions touch overlapping rows in opposite orders, deadlocks still happen. Keep lock ordering consistent, transactions short, and retries bounded—never promise that "using one statement" prevents all deadlocks.

## 21. Indexes and Execution Plans: Measure After Proving Correctness

Set-based SQL unlocks optimizer strategies:

- Seq Scan / Index Scan / Bitmap Scan.
- Hash Join / Merge Join / Nested Loop.
- HashAggregate / GroupAggregate.
- Sort, window aggregation, and parallel workers depending on engine/query.

Optimal plan choice depends on table sizes, statistics, engine version, indexes, parameters, configuration, and selectivity. Nor is `GROUP BY` automatically faster than subqueries—modern optimizers frequently **decorrelate** subqueries into equivalent join/aggregate plans.

### 21.1. Indexing for Target Filtering and Joins

In our PostgreSQL lab, test:

```sql
CREATE INDEX idx_demo_set_orders_pending_paid
ON demo_set_orders (tenant_id, order_id)
WHERE status = 'PAID'
  AND processed_at IS NULL;

CREATE INDEX idx_demo_set_items_order
ON demo_set_order_items (order_id);
```

The partial index accelerates finding unprocessed `PAID` orders per tenant; the second index accelerates item lookups by `order_id`. On a tiny 10-row temp table, the planner rightly prefers Seq Scan—never conclude from toy tables that indexes fail to help at scale.

### 21.2. `EXPLAIN` for Net Calculation Queries

```sql
EXPLAIN
SELECT
    i.order_id,
    SUM(i.quantity * i.unit_price) AS gross
FROM demo_set_order_items AS i
GROUP BY i.order_id;
```

Plain `EXPLAIN` displays **estimated plans**. Use:

```sql
EXPLAIN (ANALYZE, BUFFERS)
SELECT
    i.order_id,
    SUM(i.quantity * i.unit_price) AS gross
FROM demo_set_order_items AS i
GROUP BY i.order_id;
```

to observe actual runtime, actual rows/loops, and buffer touches. Benchmark against representative production-like data volumes, never a 10-row scratch table.

### 21.3. `EXPLAIN ANALYZE` Actually Executes DML

Running:

```sql
EXPLAIN (ANALYZE, BUFFERS)
UPDATE demo_set_orders
SET ...;
```

actually **executes the modification** in PostgreSQL to measure runtime. Wrap test DML measurements safely:

```text
BEGIN;
EXPLAIN (ANALYZE, BUFFERS) UPDATE ...;
ROLLBACK;
```

Still, `ROLLBACK` does not revert sequence advances or external side effects—never run experimental DML `EXPLAIN ANALYZE` against production.

### 21.4. What to Measure

| Metric | Significance |
| --- | --- |
| End-to-end wall time | Includes client round-trips in loop designs |
| Statement & round-trip count | Detects N+1 patterns immediately |
| Actual rows and loops | Reveals hidden nested re-executions |
| Estimated vs. actual rows | Identifies stale stats / cardinality misestimates |
| Buffers / I/O | Total pages read, hit, dirtied, written |
| Sort/hash spills & temp files | Insufficient `work_mem` for large aggregates/sorts |
| WAL / transaction log & replication lag | Write amplification of large bulk updates |
| Lock waits, deadlocks, timeouts | Impact on concurrent transactions |
| CPU / DB time | Real overall efficiency gain under load |
| Affected row counts & business totals | Confirms output correctness |

### 21.5. N+1 Hiding in Application Code

ORMs frequently lazy-load `order_items` while iterating over `orders`:

```text
SELECT orders ...        -- 1 query
for order:
    order.items          -- N extra SELECT queries
```

Fix with eager/batch fetching, dedicated joins, or SQL aggregations. Remember one-to-many joins duplicate parent rows and break `LIMIT`/`OFFSET` pagination—design queries cleanly to match the API's data contract.

## 22. Equivalence Traps When Rewriting Procedural Logic to Sets

### 22.1. Update Order May Matter

If row-by-row logic states:

```text
Row 2 depends on Row 1's updated state
Row 3 depends on Row 2's updated state
```

a naive single `UPDATE` will not preserve sequential state propagation (e.g., priority-ordered inventory/payment allocation up to a running cap, or stateful tree traversals).

Window functions, recursive CTEs, or multi-step set queries can sometimes solve ordered problems cleanly, once proven equivalent; otherwise retain a controlled procedural algorithm.

### 22.2. Row-Level Triggers Still Fire Per Row

Updating 10,000 rows in one set statement **does not mean row triggers run only once**. In PostgreSQL, `FOR EACH ROW` triggers execute 10,000 times, unlike `FOR EACH STATEMENT` triggers. Expensive row triggers turn bulk updates into hidden per-row costs.

Also check ORM entity callbacks and audit hooks bypassed by bulk DML.

### 22.3. Row Processing Order Inside `UPDATE` Is Unspecified

Never write:

```sql
UPDATE table_name
SET sequence_like_value = some_function(...)
WHERE ...;
```

expecting "smaller IDs update first." Indexes or sorted subqueries do not guarantee row evaluation order during updates. Express order dependencies explicitly using window/ranking functions or ordered procedural code.

### 22.4. `NULL` and Aggregates

`SUM(x)` ignores `NULL`, `COUNT(*)` counts every row, and `COUNT(x)` ignores `NULL`s. A procedural accumulator initialized to `0` diverges from `SUM` returning `NULL` on empty sets. Apply `COALESCE` and zero-item contracts deliberately.

### 22.5. `LEFT JOIN` + `WHERE` Traps

Putting child-table predicates in `WHERE` turns a `LEFT JOIN` into an effective `INNER JOIN`:

```sql
SELECT c.customer_id, COUNT(o.order_id)
FROM demo_set_customers AS c
LEFT JOIN demo_set_orders AS o
  ON o.customer_id = c.customer_id
WHERE o.status = 'PAID'
GROUP BY c.customer_id;
```

To retain customers with zero `PAID` orders, move `o.status = 'PAID'` into `ON` alongside tenant filters.

### 22.6. `DISTINCT` Does Not Cure Fanout

Joining orders to items duplicates order rows. `SUM(DISTINCT amount)` is a dangerous hack: two distinct orders legitimately sharing the same amount get collapsed into one! Always aggregate to **order grain first** before summing revenue.

### 22.7. Per-Row Exceptions vs. Statement-Level Failure

Cursors can catch an exception on one row and keep going. A set-based `UPDATE` offers no automatic per-row try/catch. When bad records must be isolated rather than aborting valid records, use staging/reject tables and validation passes instead of silently switching to all-or-nothing.

### 22.8. External Side Effects Cannot Simply Be Dropped

Loops often send emails, write files, or call APIs per row. Pure `UPDATE` statements cannot emit external calls safely. Preserve side effects reliably using a transactional outbox populated alongside the set `UPDATE` and delivered by an idempotent worker.

## 23. When to Keep Procedural Orchestration or Hybrid Designs

| Situation | Why loops/orchestration fit | Risk mitigation |
| --- | --- | --- |
| Calling an external API per entity | Cannot execute purely inside SQL | Batching, idempotency keys, outbox |
| True sequential row dependencies | Row N+1 depends on Row N output | Window/recursive CTE if equivalent; else procedural |
| Complex graph/tree algorithms | Stateful stopping and branching rules | Recursive CTE or bounded procedural loop |
| Multi-step gated workflows | Decisions between steps | Stored procedure orchestrating set statements |
| Independent per-row error reporting | Cannot abort entire batch on one bad row | Staging, reject tables, savepoints/batches |
| Multi-million-row updates under tight SLAs | Single transaction causes lock/WAL bloat | Keyset-ordered set-based batches |
| Emitting messages outside DB | SQL `COMMIT` cannot roll back external calls | Outbox/inbox + post-commit worker |
| Procedural math clumsy in SQL | Set SQL becomes unreadable/slow | Measure empirically; document rationale |
| Multi-stage approval/authorization | Cannot commit everything immediately | State machine tables + audit |

### 23.1. "Set-Based When Appropriate" Is an Engineering Guideline, Not Dogma

A clean production design often looks like:

```text
Stored procedure / service:
   validate batch
   INSERT ... SELECT staging
   UPDATE ... FROM computed
   INSERT ... SELECT audit/outbox
   COMMIT

Background worker:
   dispatch events in batches with retries/idempotency
```

The procedural layer **manages workflow control**, while SQL **transforms relational sets cleanly**.

## 24. Cross-DBMS Comparison

Logical goals remain identical, while syntax and edge semantics for join updates, `MERGE`, `RETURNING`/`OUTPUT`, procedures, and transactions vary by engine.

| Need | PostgreSQL | SQL Server | MySQL 8.x | Oracle | SQLite |
| --- | --- | --- | --- | --- | --- |
| Bulk update with join | `UPDATE ... FROM` | `UPDATE alias ... FROM ... JOIN` | `UPDATE ... JOIN ... SET` | `MERGE`/subquery/update by version | `UPDATE ... FROM` (supported versions) |
| Bulk insert from SELECT | `INSERT ... SELECT` | `INSERT ... SELECT` | `INSERT ... SELECT` | `INSERT ... SELECT` | `INSERT ... SELECT` |
| UPSERT / MERGE | `ON CONFLICT DO UPDATE`, `MERGE` (supported versions) | `MERGE` or guarded UPSERT pattern | `ON DUPLICATE KEY UPDATE` | `MERGE` | `ON CONFLICT DO UPDATE` (supported versions) |
| Capture modified rows | `RETURNING` | `OUTPUT INSERTED/DELETED` | Varies; usually affected row count | `RETURNING INTO` / version rules | `RETURNING` (supported versions) |
| Conditional aggregation | `FILTER` or `CASE` | `CASE` | `CASE` | `CASE` / version features | `FILTER` (supported versions) |
| Procedures / loops | PL/pgSQL | T-SQL | Stored programs | PL/SQL | Usually host-application orchestrated |
| Plan inspection | `EXPLAIN (ANALYZE, BUFFERS)` | Actual Execution Plan | `EXPLAIN` / `EXPLAIN ANALYZE` by version | `DBMS_XPLAN` / execution stats | `EXPLAIN QUERY PLAN` |

This table is a starting reference; verify exact semantics for your **specific engine version** before porting code.

### 24.1. SQL Server: `UPDATE FROM`

On hypothetical `dbo.Catalog` and `dbo.PriceStage`:

```sql
UPDATE p
SET p.CurrentPrice = s.NewPrice
FROM dbo.Catalog AS p
JOIN dbo.PriceStage AS s
  ON s.Sku = p.Sku
WHERE s.BatchId = @BatchId;
```

This is **T-SQL**, not PostgreSQL syntax. SQL Server offers `OUTPUT INSERTED...` and `DELETED...` to capture changed rows. Just like PostgreSQL, multiple source rows matching one target SKU produce non-deterministic updates—enforce source uniqueness first.

When using SQL Server `MERGE`, watch carefully for documented concurrency, trigger, and version quirks; never assume `MERGE` is inherently safer than separate guarded `UPDATE`/`INSERT` statements without testing on your target build.

### 24.2. MySQL: `UPDATE JOIN`

```sql
UPDATE catalog AS p
JOIN price_stage AS s
  ON s.sku = p.sku
SET p.current_price = s.new_price
WHERE s.batch_id = ?;
```

`?` is a standard driver parameter placeholder. In MySQL, InnoDB supports transactions, yet many DDL statements trigger implicit commits—never assume `ROLLBACK` undoes every operation across all engines.

### 24.3. Oracle: `MERGE`

```sql
MERGE INTO catalog p
USING (
    SELECT sku, new_price
    FROM price_stage
    WHERE batch_id = :batch_id
) s
ON (p.sku = s.sku)
WHEN MATCHED THEN UPDATE SET
    p.current_price = s.new_price;
```

Oracle requires at most one source row per matched target row in `MERGE`; duplicate SKUs raise errors (`ORA-30926`), so validate staging uniqueness beforehand.

### 24.4. SQLite and `UPDATE FROM`

Modern SQLite versions support `UPDATE ... FROM`, though `RETURNING`, constraint, locking, and single-writer concurrency behavior differ markedly from client–server databases. Set-based SQL still cuts round-trips significantly, while needing measurement against SQLite's journal/locking model.

### 24.5. PostgreSQL: Functions vs. Procedures

In PostgreSQL, `FUNCTION` and `PROCEDURE` differ in invocation, transaction control, and call context. PL/pgSQL functions cannot freely commit/rollback caller transactions, while procedures obey specific call-context transaction rules. Keep **clear transaction boundaries** rather than burying commits inside row loops without an explicit atomicity contract.

## 25. Common Mistakes When Switching from Row-by-Row to Set-Based

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Rewriting loop to `UPDATE` without preserving all `WHERE` predicates | Modifies wrong tenant, status, or inactive customers | Document full target-set contract upfront |
| `UPDATE FROM` with multiple source rows per target | Non-deterministic values persisted | Enforce unique/grouped source at target key |
| Joining orders directly to items before summing order totals | Fanout inflates sums | Pre-aggregate items to one row per order |
| Using `SUM(DISTINCT amount)` to hide fanout | Drops valid orders sharing identical amounts | Aggregate at exact order key grain |
| Grouping at wrong grain | Collapses to customer grain instead of order grain | Match `GROUP BY` to exact target entity key |
| Using `INNER JOIN` dropping childless parents | Missing zero-order groups | `LEFT JOIN` with explicit `NULL` handling |
| Filtering child columns in `WHERE` after `LEFT JOIN` | Silently converts into `INNER JOIN` | Move child predicates to `ON` to preserve parents |
| `COUNT(*)` instead of `COUNT(child_id)` | Counts NULL-extended rows as 1 | Pick the exact `COUNT` expression |
| Ignoring `NULL`s in `SUM`/`AVG` | Wrong zeroes or denominators | Specify `NULL`/`COALESCE` rules explicitly |
| Rounding per line item instead of per order | Net total drifts by cents | Round at the contractual grain |
| Bulk updating and committing without checking counts | Silent under- or over-updates | Inspect `RETURNING` and affected row counts |
| Changing per-row commits to single all-or-nothing commit | Breaks error/recovery contract | Align transaction/batch boundaries with requirements |
| Running massive single-transaction bulk `UPDATE` | WAL bloat, lock contention, replication lag | Process in keyset-ordered set-based batches |
| Batching with `OFFSET` over mutating rows | Skipped or double-processed rows | Use keyset/checkpoint batching |
| Multiple workers querying without locking/claiming | Duplicate processing races | `SKIP LOCKED`, status claims, idempotency |
| Using `SKIP LOCKED` for consistent reports | Omits currently locked rows | Restrict to queue/worker consumption |
| Refactoring UDFs having side effects | Changes side-effect counts/ordering | Restrict pure refactoring to deterministic functions |
| Querying child tables inside per-row scalar UDFs | Hidden N+1 inside the DB | Replace with `JOIN`/`GROUP BY` |
| Overlooking row-level triggers | Per-row costs and unintended audits remain | Check triggers and ORM callbacks |
| Assuming `UPDATE` executes in `order_id` sequence | Relies on unguaranteed execution order | Use window/ranking functions or ordered procedure |
| Running `EXPLAIN ANALYZE UPDATE` in production | Mutates live production data | Benchmark in sandbox or safe test transactions |
| Accepting faster execution without verifying output | Fast wrong numbers | Prove equivalence first, benchmark second |
| Applying PostgreSQL syntax in SQL Server / MySQL | Syntax errors or subtle semantic bugs | Check dialect and version docs |
| Upserting summaries without clearing stale rows | Inactive customers linger in summary | Add delete/stale-marking/full-refresh step |
| Recalculating historical orders on catalog price change | Corrupts historical invoices | Separate point-in-time prices from catalog prices |
| Dropping row counts and per-record validation | Silently accepts corrupt inputs | Validate in staging and isolate rejects |

## 26. Graded Practice Exercises

These exercises use Section 3's `TEMP` tables in a single PostgreSQL session. Wrap data-modifying exercises in `BEGIN ... ROLLBACK` to keep sample data intact for subsequent questions.

### Exercise 1 — Identifying RBAR

An application script reads 10,000 customers and executes two SQL queries per customer to count orders and sum totals. Excluding the initial customer list query, roughly how many SQL statements execute? Why do round-trips balloon? Write a single `GROUP BY customer_id` replacement.

### Exercise 2 — Defining the Target Set

From the lab dataset, write a `SELECT` listing eligible `order_id` values for net recalculation: tenant 10, `PAID`, unprocessed, active customer. Which IDs match? Why are orders 105 and 108 excluded?

### Exercise 3 — Order-Level Aggregation

Write `SELECT ... SUM(quantity * unit_price) ... GROUP BY order_id`. What gross amounts do orders 101 and 104 have? What happens to an order lacking items?

### Exercise 4 — Discount `CASE`

Join orders with customers and gross totals, applying a `CASE` on tier for net amount. Verify the five expected outputs: 225, 114, 150, 133, and 47.50. Why must `ROUND` run at the order level?

### Exercise 5 — Loop vs. Set-Based Comparison

Run Section 4's PL/pgSQL block inside `BEGIN`/`ROLLBACK`. Then run Section 5's `UPDATE FROM` in another transaction and inspect `RETURNING`. Both must affect the exact same five orders with identical net amounts.

### Exercise 6 — `EXCEPT ALL`

Write two CTEs computing net amounts via correlated per-order subquery and via `GROUP BY`. Use bidirectional `EXCEPT ALL` to find discrepancies. Why aren't `COUNT(*)` and `SUM(net)` comparisons sufficient?

### Exercise 7 — Omitting `GROUP BY` Causes Fanout

Run a `SELECT` joining orders and items without `UPDATE`. How many rows appear for order 101? What goes wrong if raw item rows drive `UPDATE FROM` directly?

### Exercise 8 — `NULL` from `SUM`

Inspect itemless order 106. What does `SUM(...)` return with zero rows? How does `COALESCE(SUM(...), 0)` differ? When should zero items be treated as an error rather than `0`?

### Exercise 9 — Replacing an `INSERT` Loop

Create the summary table and run `INSERT ... SELECT` from joins/aggregates to generate one row per active customer. How do you retain zero-order customers? Contrast `COUNT(*)` and `COUNT(o.order_id)` after `LEFT JOIN`.

### Exercise 10 — UPSERT

Run `INSERT ... SELECT` to populate the summary table, then try running it a second time. What happens on key collision? Rewrite it with `ON CONFLICT (tenant_id, customer_id) DO UPDATE`. Does deactivating a customer later automatically delete them from the summary?

### Exercise 11 — `DELETE NOT EXISTS`

Write a `DELETE` removing summary rows whose customer is no longer active. Why is `NOT EXISTS` safer than `NOT IN` when subqueries can yield `NULL`?

### Exercise 12 — Updating Catalog from Staging

Create `demo_set_catalog` and `demo_set_price_stage`. Update `batch-1` in one `UPDATE FROM`. What must happen beforehand if staging contains two conflicting prices for the same SKU?

### Exercise 13 — Window Functions

Write a `ROW_NUMBER()` query returning each customer's latest order sorted by `created_at DESC, order_id DESC`. Why does omitting the `order_id` tie-breaker create unstable results?

### Exercise 14 — Running Totals

Use `SUM(net_amount) OVER (PARTITION BY customer_id ORDER BY created_at, order_id ROWS ...)` to compute running totals. How does this differ from `GROUP BY` collapsing rows to one per customer?

### Exercise 15 — Per-Row Functions

Analyze `calculate_net(order_id)` executing `SELECT SUM(items)` per invocation across 100,000 orders. Why is this still an N+1 pattern inside the database despite having zero loops in application code?

### Exercise 16 — Keyset Batching

To update one million orders, design batches using `order_id > last_id`. Why can `OFFSET` skip rows when underlying values change? When should the checkpoint advance?

### Exercise 17 — `SKIP LOCKED`

Two workers concurrently pick unprocessed `PAID` orders. How does `FOR UPDATE SKIP LOCKED` help? Why is it unsuitable for generating a consistent point-in-time total report?

### Exercise 18 — Transactions and Row Errors

A 1,000-row bulk `UPDATE` hits one row violating a `CHECK` constraint. What happens to the statement and PostgreSQL transaction? If the business wants the 999 valid rows kept and the bad row reported, sketch a staging/reject design.

### Exercise 19 — Audits and Outboxes

When recalculating net amounts for many orders, each actually updated order needs one event logged. How do `RETURNING`/staging and `INSERT ... SELECT` within the same transaction ensure the audit captures the exact modified set?

### Exercise 20 — Deadlocks

Two concurrent transactions update overlapping orders. Why can deadlocks still arise with set-based SQL? Outline mitigation via small batches, consistent lock ordering, indexes, and bounded retries.

### Exercise 21 — Performance Measurement

Explain why a 10-row table ignores a new index while a 10-million-row table uses it. Beyond `EXPLAIN ANALYZE` metrics (`actual rows`, `loops`, `buffers`, `sort spill`), which system-level metrics must you watch?

### Exercise 22 — Dialects

Translate the catalog-from-staging update into PostgreSQL, SQL Server T-SQL, MySQL `UPDATE JOIN`, and Oracle `MERGE`. Which source-uniqueness and transaction invariants stay identical across dialects?

### Exercise 23 — Sequential Dependencies

A workflow says "allocate the second order from inventory remaining after the first order is approved." Can a simple flat `UPDATE` handle this? Discuss window/recursive allocation or procedural handling when ordering alters state.

### Exercise 24 — External Side Effects

An old loop updated each order and sent an email per iteration. After switching to one bulk `UPDATE`, where should emails be sent? Outline a transactional outbox with an idempotent consumer.

### Exercise 25 — Capstone Design Problem

You must replace a stored procedure processing 500,000 orders/day that currently opens a cursor, commits per order, and calls a UDF querying items. Present:

1. Output contract, target set, order grain, and key assumptions.
2. Gross-aggregation CTE / set-based `UPDATE` with verified source uniqueness.
3. Handling missing items, `NULL`s, and order-level rounding.
4. Equivalence verification plan comparing loop vs. set-based via keys and `EXCEPT ALL` on the same snapshot.
5. Staging validation, reject capture, and per-batch error isolation.
6. Batch sizing, checkpoints, transaction boundaries, concurrency, and idempotency.
7. Outbox/auditing and isolating external side effects.
8. `EXPLAIN`, indexing, buffers, WAL, replication lag, peer latency, and reversible rollout strategy.

## 27. Decision Checklist for Adopting Set-Based Operations

### Business Correctness

- [ ] Clearly defined **what a single output row represents (grain)**?
- [ ] Locked down target predicates: tenant, status, active flag, time bounds?
- [ ] Guaranteed **at most one source row per target row** in `UPDATE JOIN`?
- [ ] Handled `NULL`s, zero-item rows, duplicates, rounding, `DISTINCT`, and `OUTER JOIN`s accurately?
- [ ] Checked for genuine sequential dependencies or per-row external side effects?
- [ ] Compared old and new implementations on identical input state?

### Transaction Safety

- [ ] Grouped statements requiring atomic commitment inside one transaction?
- [ ] Decided whether a single row error aborts the batch or enters a reject flow?
- [ ] Added `CHECK`/`FK`/`UNIQUE` constraints and affected row-count assertions?
- [ ] Built idempotency against duplicate execution on retries?
- [ ] Protected concurrent workers with locks, status claims, and idempotency?

### Performance Fit

- [ ] Reduced SQL statement counts and network round-trips?
- [ ] Run `EXPLAIN`/`ANALYZE` on representative data scale?
- [ ] Checked actual rows, loops, buffers, and sort/temp spills?
- [ ] Measured WAL volume, lock durations, replication lag, and peer workload impact?
- [ ] Assessed whether one transaction is too large and needs set-based batching?

### Operational Readiness

- [ ] Included `RETURNING`/`OUTPUT` or row counts for reconciliation?
- [ ] Emitted audit/outbox rows matching the exact changed rows?
- [ ] Implemented checkpoints, retries, and failed-batch recovery?
- [ ] Prepared remediation tools in case bad updates get committed?
- [ ] Documented maintainable SQL tailored to your exact DBMS and version?

## 28. Strategy Selection Flowchart

```text
                    REQUIREMENT TO PROCESS N ROWS
                                  |
                                  v
                   Do rows follow the same rule?
                          /             \
                        Yes              No
                         |                |
                         v                v
            Define key and grain    Sequential dependency or
            JOIN, CASE, aggregates   external side effects?
                         |                |
                         v                v
            Test set-based SELECT   Procedure/workflow +
                         |          set-based SQL per step
                         v
          Verify loop vs. set parity
          (NULL, duplicates, rounding)
                         |
               +---------+----------+
               |                    |
            Differs               Matches
               |                    |
               v                    v
           Fix logic         EXPLAIN / benchmark
                                    |
                                    v
                     Need batching / short locks?
                              /        \
                            Yes         No
                             |           |
                             v           v
                    Set-based per    Set-based inside
                    batch + commit   one transaction
                             \           /
                              v         v
                        Row counts + audit +
                        idempotency + monitoring
```

## 29. Summary

**Replacing row-by-row loops with set-based operations when appropriate** is one of the highest-leverage techniques in stored procedures, functions, and SQL-backed applications. Instead of issuing `SELECT`/`UPDATE` per record, describe target sets, join rules, aggregations, and updates declaratively using `GROUP BY`, `CASE`, `UPDATE ... FROM`, `INSERT ... SELECT`, `DELETE ... EXISTS`, window functions, or dialect-appropriate `UPSERT`/`MERGE`.

Performance gains stem from **cutting statement overhead and network round-trips** while empowering the DBMS optimizer to choose optimal execution plans. Still, faster SQL only counts when it **preserves exact grain, multiplicity, `NULL` semantics, rounding, filter predicates, security scopes, and transaction semantics**. One non-unique join, one misplaced `INNER JOIN`, or shifting silently from per-row commits to all-or-nothing can corrupt outcomes.

For massive datasets or multi-worker pipelines, the right answer is often **set-based SQL inside short, key-ordered batches**, paired with locking, checkpoints, row-count checks, idempotency, and auditing. Meanwhile, external API calls, side effects, true sequential algorithms, and isolated per-row error handling legitimately call for procedural orchestration. Mastery is not blindly outlawing every loop—it is **knowing what belongs in set operations, what belongs in procedural control, and proving both correctness and speed on real data**.
