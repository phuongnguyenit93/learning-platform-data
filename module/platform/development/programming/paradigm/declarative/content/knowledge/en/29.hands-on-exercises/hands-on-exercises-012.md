# Diagnosing a Slow or Incorrect Specification Using Data, Plans, and Execution Evidence

## 1. Exercise Objectives

In this lab, you will investigate a customer revenue report. The original query runs slowly and returns incorrect amounts. Your task is to use data, execution plans, and runtime metrics to pinpoint each root cause, fix them verifiably, and record enough evidence for others to reproduce your conclusions.

After this lab, you will be able to:

- Build a small dataset with clear expected results and a larger dataset to observe performance.
- Distinguish semantic bugs from performance issues.
- Read estimated rows, actual rows, loops, buffers, and timings in execution plans.
- Identify JOIN fan-out caused by two one-to-many relationships.
- Write time-range predicates so indexes can be used.
- Fix queries with `EXISTS` when intent is an existence check.
- Reconcile fixed results against a reference calculation.
- Save an execution manifest for reruns and comparisons.

The lab uses PostgreSQL and SQL as the primary example. At the end, it connects these techniques to gathering corresponding evidence in Java Stream, logic/rules, constraint solvers, DSLs, and desired-state controllers.

## 2. Business Scenario

An analytics team needs a daily customer revenue report defined as follows:

- Include only orders belonging to tenant 7.
- Include only orders with status `PAID`.
- Include only orders on 2026-12-01 in the `Asia/Ho_Chi_Minh` timezone.
- The order must contain at least one `SKU-A` line item.
- The order must have at least one `CAPTURED` payment.
- Each order is counted exactly once, regardless of how many `SKU-A` items or `CAPTURED` payments it has.
- Revenue is `orders.total`. The lab assumes this is the canonical order amount; do not sum `payment.amount`.

This final definition is critical. If the business wanted total captured cash, the calculation would be based on `payment.amount` plus partial-capture/refund rules. In this lab, `payments` merely confirms the order has a successful payment.

## 3. Data Relationship Diagram

~~~text
orders
  id (PK)
  tenant_id
  customer_id
  status
  created_at
  total
    | 1
    +--------------------< order_items
    |                       id (PK)
    |                       order_id (FK)
    |                       sku
    |                       qty
    |                       unit_price
    |
    +--------------------< payments
                            id (PK)
                            order_id (FK)
                            status
                            amount
~~~

One order can have multiple `order_items` and multiple `payments`. Joining both relationships before aggregating can cause a single order to appear multiple times in the intermediate result set.

## 4. Environment Setup

Use a test database or an isolated schema; never run setup/cleanup scripts in a production schema. The statements below target PostgreSQL 12 or later.

~~~sql
CREATE SCHEMA IF NOT EXISTS declarative_diagnostic_lab;
SET search_path TO declarative_diagnostic_lab;

CREATE TABLE orders (
    id          bigint PRIMARY KEY,
    tenant_id   bigint NOT NULL,
    customer_id bigint NOT NULL,
    status      text NOT NULL
                CHECK (status IN ('PAID', 'PENDING', 'CANCELLED')),
    created_at  timestamptz NOT NULL,
    total       numeric(12, 2) NOT NULL CHECK (total >= 0)
);

CREATE TABLE order_items (
    id         bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    order_id   bigint NOT NULL REFERENCES orders(id),
    sku        text NOT NULL,
    qty        integer NOT NULL CHECK (qty > 0),
    unit_price numeric(12, 2) NOT NULL CHECK (unit_price >= 0)
);

CREATE TABLE payments (
    id      bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    order_id bigint NOT NULL REFERENCES orders(id),
    status  text NOT NULL CHECK (status IN ('CAPTURED', 'FAILED')),
    amount  numeric(12, 2) NOT NULL CHECK (amount >= 0)
);
~~~

If re-running the lab in a dedicated schema, drop only the lab-created tables before re-running setup. Never run `DROP` on a schema containing other applications' data.

## 5. Creating a Small Fixture with Expected Results

Start with five orders whose results can be calculated by hand.

~~~sql
INSERT INTO orders
    (id, tenant_id, customer_id, status, created_at, total)
VALUES
    (101, 7, 10, 'PAID',    TIMESTAMPTZ '2026-12-01 03:00:00+00', 100.00),
    (102, 7, 10, 'PAID',    TIMESTAMPTZ '2026-12-01 04:00:00+00',  80.00),
    (103, 7, 20, 'PAID',    TIMESTAMPTZ '2026-12-01 05:00:00+00',  50.00),
    (104, 7, 20, 'PAID',    TIMESTAMPTZ '2026-12-01 18:00:00+00', 200.00),
    (105, 7, 30, 'PENDING', TIMESTAMPTZ '2026-12-01 06:00:00+00',  70.00);

INSERT INTO order_items (order_id, sku, qty, unit_price)
VALUES
    (101, 'SKU-A', 1, 60.00),
    (101, 'SKU-A', 1, 40.00),
    (101, 'SKU-B', 1, 10.00),
    (102, 'SKU-A', 1, 80.00),
    (103, 'SKU-A', 1, 50.00),
    (104, 'SKU-A', 1, 200.00),
    (105, 'SKU-A', 1, 70.00);

INSERT INTO payments (order_id, status, amount)
VALUES
    (101, 'CAPTURED', 60.00),
    (101, 'CAPTURED', 40.00),
    (101, 'FAILED',    0.00),
    (102, 'CAPTURED', 80.00),
    (103, 'CAPTURED', 50.00),
    (104, 'CAPTURED', 200.00),
    (105, 'CAPTURED', 70.00);
~~~

03:00 UTC on Dec 1 corresponds to 10:00 the same day in Vietnam. Order 104 at 18:00 UTC corresponds to 01:00 on Dec 2 in Vietnam. Order 105 has a successful payment, yet its order status remains `PENDING`.

Per the business contract, the qualifying orders are 101, 102, and 103. Exact expected output:

| customer_id | order_count | revenue |
| ---: | ---: | ---: |
| 10 | 2 | 180.00 |
| 20 | 1 | 50.00 |

Report grand total is 3 orders and 230.00. Order 104 falls outside the local day; order 105 does not have status `PAID`.

## 6. Generating Larger Data to Observe Query Plans

A small fixture confirms correctness, yet is insufficient for performance conclusions because the planner may choose sequential scans on tiny tables. Generate 200,000 more orders in November to increase table size while keeping the five December orders as the verification fixture.

~~~sql
INSERT INTO orders
    (id, tenant_id, customer_id, status, created_at, total)
SELECT
    g,
    1 + (g % 20),
    100 + (g % 5000),
    CASE WHEN g % 4 = 0 THEN 'PENDING' ELSE 'PAID' END,
    TIMESTAMPTZ '2026-11-01 00:00:00+00'
        + (g % 29) * INTERVAL '1 day'
        + (g % 24) * INTERVAL '1 hour',
    ((g % 100000) / 100.0)::numeric(12, 2)
FROM generate_series(1000, 200999) AS series(g);

INSERT INTO order_items (order_id, sku, qty, unit_price)
SELECT
    o.id,
    CASE WHEN n <= 2 THEN 'SKU-A' ELSE 'SKU-B' END,
    1,
    (o.total / 3)::numeric(12, 2)
FROM orders AS o
CROSS JOIN generate_series(1, 3) AS item_number(n)
WHERE o.id >= 1000;

INSERT INTO payments (order_id, status, amount)
SELECT
    o.id,
    'CAPTURED',
    CASE
        WHEN o.id % 11 = 0 AND payment_count.n = 1
            THEN round(o.total / 2, 2)
        WHEN o.id % 11 = 0
            THEN o.total - round(o.total / 2, 2)
        ELSE o.total
    END
FROM orders AS o
CROSS JOIN LATERAL generate_series(
    1,
    CASE WHEN o.id % 11 = 0 THEN 2 ELSE 1 END
) AS payment_count(n)
WHERE o.id >= 1000;
~~~

The bulk data spans Nov 1 through Nov 29 UTC. This bound guarantees no bulk row lands on Dec 1 Vietnam time after timezone conversion. Thus the target-day fixture stays isolated and repeatable with identical IDs and data distribution.

## 7. Creating Indexes and Refreshing Statistics

~~~sql
CREATE INDEX orders_tenant_status_created_idx
    ON orders (tenant_id, status, created_at);

CREATE INDEX order_items_sku_order_idx
    ON order_items (sku, order_id);

CREATE INDEX payments_order_status_idx
    ON payments (order_id, status);

ANALYZE orders;
ANALYZE order_items;
ANALYZE payments;
~~~

The `orders` index orders columns `(tenant_id, status, created_at)` to support equality filters on the first two columns and range filtering on the timestamp column. The `order_items` index aids finding orders with `SKU-A`; the `payments` index aids finding payments by order and status.

Having an index does not guarantee the planner will always pick an index scan. The choice depends on statistics, selectivity, table size, I/O costs, and configuration. Always inspect actual plans instead of assuming behavior solely from index existence.

## 8. Initial Specification: Slow and Incorrect

~~~sql
SELECT
    o.customer_id,
    COUNT(*) AS joined_rows,
    SUM(o.total) AS revenue
FROM orders AS o
JOIN order_items AS i
    ON i.order_id = o.id
JOIN payments AS p
    ON p.order_id = o.id
WHERE o.tenant_id = 7
  AND lower(o.status) = 'paid'
  AND date_trunc(
        'day',
        o.created_at AT TIME ZONE 'Asia/Ho_Chi_Minh'
      ) = TIMESTAMP '2026-12-01 00:00:00'
  AND i.sku = 'SKU-A'
  AND p.status = 'CAPTURED'
GROUP BY o.customer_id
ORDER BY o.customer_id;
~~~

The query has two independent flaws:

1. `lower` and `date_trunc` wrap the filter columns. Plain indexes on `status` and `created_at` do not directly index those expressions.
2. Joining `order_items` and `payments` together: an order with two `SKU-A` rows and two `CAPTURED` payments produces four intermediate rows. `SUM(o.total)` adds the order total four times.

Resist fixing both issues in one shot. Change one factor at a time and gather evidence after each step.

## 9. Predicting the Wrong Result Before Running

For order 101:
- 2 matching `order_items` rows for `SKU-A`.
- 2 matching `CAPTURED` payments.
- The JOIN produces 2 × 2 = 4 rows.
- `total` 100.00 gets summed four times into 400.00.

For order 102:
- 1 `SKU-A` row and 1 `CAPTURED` payment.
- The JOIN produces 1 row; `total` 80.00 is counted once.

For order 103:
- 1 `SKU-A` row and 1 `CAPTURED` payment.
- The JOIN produces 1 row; `total` 50.00 is counted once.

Hence the initial query returns:

| customer_id | joined_rows | revenue |
| ---: | ---: | ---: |
| 10 | 5 | 480.00 |
| 20 | 1 | 50.00 |

The wrong grand total is 530.00 instead of 230.00. The 300.00 discrepancy comes from order 101 being counted three extra times.

## 10. Capturing the Baseline Execution Plan

~~~sql
EXPLAIN (ANALYZE, BUFFERS, VERBOSE)
SELECT
    o.customer_id,
    COUNT(*) AS joined_rows,
    SUM(o.total) AS revenue
FROM orders AS o
JOIN order_items AS i ON i.order_id = o.id
JOIN payments AS p ON p.order_id = o.id
WHERE o.tenant_id = 7
  AND lower(o.status) = 'paid'
  AND date_trunc(
        'day',
        o.created_at AT TIME ZONE 'Asia/Ho_Chi_Minh'
      ) = TIMESTAMP '2026-12-01 00:00:00'
  AND i.sku = 'SKU-A'
  AND p.status = 'CAPTURED'
GROUP BY o.customer_id
ORDER BY o.customer_id;
~~~

`EXPLAIN ANALYZE` executes the `SELECT` and records actual runtime metrics. Run it in a lab environment; never use it carelessly on statements with side effects or heavy production workloads.

Record:
- Plan nodes and join strategies.
- Estimated rows versus actual rows.
- Loops at each node.
- Rows Removed by Filter.
- Shared hit/read buffers.
- Temp read/written blocks if any.
- Actual time and planning time.

Plans may vary across PostgreSQL versions or environments. The skill to learn is reading the evidence, not memorizing a fixed plan tree.

## 11. Reading Estimated Rows vs. Actual Rows

Estimated rows represent the planner's prediction; actual rows represent how many rows a node actually processed during that `EXPLAIN ANALYZE` run.

When they diverge widely:
- Statistics may be stale.
- Data may be skewed.
- Two columns may be correlated in ways current statistics do not capture.
- Predicates contain expressions or casts that hinder planner estimates.
- Parameters or data distributions differ from assumptions.

Cardinality misestimates can make the planner choose poor join orders or join methods. After modifying data, run `ANALYZE` and re-check before drawing conclusions.

## 12. Reading Loops and Actual Row Counts

A node with small actual rows yet huge loop counts can still do tremendous work. In a nested loop, the inner node may be invoked repeatedly for every row from the outer node.

When reading a plan:
- Read actual rows alongside loops, never as an isolated number.
- Spot which node emits more rows than expected.
- Locate fan-out points after joins.
- Compare row counts before and after filters.
- Look for `Rows Removed by Join Filter` or `Rows Removed by Filter`.

A scan processing many rows is not automatically a bug if the query legitimately needs most of the table. Evaluate against workload and selectivity.

## 13. Reading Buffers and Timings

`BUFFERS` reports block-level I/O activity:
- `shared hit`: blocks already present in shared buffers.
- `shared read`: blocks read into shared buffers.
- `temp read/written`: operations spilling to temporary files, often from sort/hash spills.

Actual time reflects that single run and varies with cache state, system load, I/O, and concurrency. Do not judge two queries from one measurement when differences are small.

Cost in `EXPLAIN` is an internal planner unit, not milliseconds. Never conclude a query is faster based purely on lower cost while ignoring actual time and buffers.

## 14. Inspecting Cardinality After Each JOIN

Run a diagnostic query per order:

~~~sql
SELECT
    o.id,
    COUNT(*) AS joined_rows,
    COUNT(DISTINCT i.id) AS matching_item_rows,
    COUNT(DISTINCT p.id) AS captured_payment_rows
FROM orders AS o
JOIN order_items AS i ON i.order_id = o.id
JOIN payments AS p ON p.order_id = o.id
WHERE o.tenant_id = 7
  AND o.status = 'PAID'
  AND o.created_at >= TIMESTAMPTZ '2026-11-30 17:00:00+00'
  AND o.created_at <  TIMESTAMPTZ '2026-12-01 17:00:00+00'
  AND i.sku = 'SKU-A'
  AND p.status = 'CAPTURED'
GROUP BY o.id
ORDER BY o.id;
~~~

Fixture results:

| order_id | joined_rows | matching_item_rows | captured_payment_rows |
| ---: | ---: | ---: | ---: |
| 101 | 4 | 2 | 2 |
| 102 | 1 | 1 | 1 |
| 103 | 1 | 1 | 1 |

The fan-out formula here is matching item count multiplied by matching payment count. `COUNT(DISTINCT)` in this diagnostic query serves only to inspect cardinality; it does not make `SUM` in the original query right.

## 15. First Change: Making Predicates Index-Friendly

The local day 2026-12-01 in `Asia/Ho_Chi_Minh` corresponds to:
- Inclusive start: `2026-11-30 17:00:00 UTC`.
- Exclusive end: `2026-12-01 17:00:00 UTC`.

Replace `lower(status)` with equality on the canonical value, and replace `date_trunc` with a half-open interval:

~~~sql
o.status = 'PAID'
AND o.created_at >= TIMESTAMPTZ '2026-11-30 17:00:00+00'
AND o.created_at <  TIMESTAMPTZ '2026-12-01 17:00:00+00'
~~~

A half-open interval avoids end-of-day boundary bugs and allows using the index on `created_at`. Avoid `BETWEEN` with same-day timestamps when an upper bound might miss sub-second timestamp precision.

This assumes `created_at` stores `timestamptz` and business dates are defined in `Asia/Ho_Chi_Minh`. If the business timezone varies, derive both boundaries from the supplied timezone instead of hardcoding UTC offsets by guesswork.

## 16. Intermediate Query: Improved Predicates, Original JOINs

~~~sql
SELECT
    o.customer_id,
    COUNT(*) AS joined_rows,
    SUM(o.total) AS revenue
FROM orders AS o
JOIN order_items AS i ON i.order_id = o.id
JOIN payments AS p ON p.order_id = o.id
WHERE o.tenant_id = 7
  AND o.status = 'PAID'
  AND o.created_at >= TIMESTAMPTZ '2026-11-30 17:00:00+00'
  AND o.created_at <  TIMESTAMPTZ '2026-12-01 17:00:00+00'
  AND i.sku = 'SKU-A'
  AND p.status = 'CAPTURED'
GROUP BY o.customer_id
ORDER BY o.customer_id;
~~~

Run `EXPLAIN ANALYZE` and compare against the initial query. With the fixture and created index, the planner has the opportunity to use `orders_tenant_status_created_idx` to scan a much narrower range.

The business result is still wrong: customer 10 still shows revenue 480.00. This is a central lesson of the lab: fixing predicate sargability solves a performance issue, not the JOIN semantics bug.

## 17. Second Change: Expressing Intent with EXISTS

The contract states that an order must have at least one `SKU-A` item and at least one `CAPTURED` payment. We do not need child rows projected into output; we only need to check existence.

~~~sql
SELECT
    o.customer_id,
    COUNT(*) AS order_count,
    SUM(o.total) AS revenue
FROM orders AS o
WHERE o.tenant_id = 7
  AND o.status = 'PAID'
  AND o.created_at >= TIMESTAMPTZ '2026-11-30 17:00:00+00'
  AND o.created_at <  TIMESTAMPTZ '2026-12-01 17:00:00+00'
  AND EXISTS (
      SELECT 1
      FROM order_items AS i
      WHERE i.order_id = o.id
        AND i.sku = 'SKU-A'
  )
  AND EXISTS (
      SELECT 1
      FROM payments AS p
      WHERE p.order_id = o.id
        AND p.status = 'CAPTURED'
  )
GROUP BY o.customer_id
ORDER BY o.customer_id;
~~~

`EXISTS` expresses semi-join semantics: an order is kept if at least one matching row exists. Multiple matching items or payments do not duplicate the order in the `orders` set.

Expected result:

| customer_id | order_count | revenue |
| ---: | ---: | ---: |
| 10 | 2 | 180.00 |
| 20 | 1 | 50.00 |

## 18. Capturing the Plan After Fixing Semantics

~~~sql
EXPLAIN (ANALYZE, BUFFERS, VERBOSE)
SELECT
    o.customer_id,
    COUNT(*) AS order_count,
    SUM(o.total) AS revenue
FROM orders AS o
WHERE o.tenant_id = 7
  AND o.status = 'PAID'
  AND o.created_at >= TIMESTAMPTZ '2026-11-30 17:00:00+00'
  AND o.created_at <  TIMESTAMPTZ '2026-12-01 17:00:00+00'
  AND EXISTS (
      SELECT 1
      FROM order_items AS i
      WHERE i.order_id = o.id
        AND i.sku = 'SKU-A'
  )
  AND EXISTS (
      SELECT 1
      FROM payments AS p
      WHERE p.order_id = o.id
        AND p.status = 'CAPTURED'
  )
GROUP BY o.customer_id
ORDER BY o.customer_id;
~~~

The planner may execute `EXISTS` as a Nested Loop Semi Join, Hash Semi Join, SubPlan, or equivalent node. Exact node names depend on PostgreSQL version and cost estimates. What must be verified is that the semantics keeps each order once.

Compare:
- Order count after the main filter.
- Row counts from each existence branch.
- Actual rows and loops.
- Buffer reads.
- Total duration.
- Output against expected results.

## 19. Inspecting the Order List Before Aggregating

A readable way to construct an oracle is to inspect qualifying orders before aggregation:

~~~sql
SELECT
    o.id,
    o.customer_id,
    o.total
FROM orders AS o
WHERE o.tenant_id = 7
  AND o.status = 'PAID'
  AND o.created_at >= TIMESTAMPTZ '2026-11-30 17:00:00+00'
  AND o.created_at <  TIMESTAMPTZ '2026-12-01 17:00:00+00'
  AND EXISTS (
      SELECT 1 FROM order_items AS i
      WHERE i.order_id = o.id AND i.sku = 'SKU-A'
  )
  AND EXISTS (
      SELECT 1 FROM payments AS p
      WHERE p.order_id = o.id AND p.status = 'CAPTURED'
  )
ORDER BY o.id;
~~~

Expected order IDs: 101, 102, 103. Order totals are 100.00, 80.00, and 50.00 respectively.

From this list, you can sum by customer manually to verify the aggregate query. This independent check spots fan-out errors much more easily than staring at a single grand total.

## 20. Separating Performance Fixes from Correctness Fixes

Build a comparison table across the three variants:

| Variant | Predicate | Child relations | Outcome |
| --- | --- | --- | --- |
| Q0 | Functions wrapping columns | JOIN both tables | Wrong, has fan-out |
| Q1 | Range predicate | JOIN both tables | Potentially faster, still wrong |
| Q2 | Range predicate | Two EXISTS clauses | Correct per contract |

A change can reduce latency while preserving a bug. Conversely, fixing semantics with `EXISTS` may also improve the plan, though that must be measured rather than assumed.

During an investigation, document which hypothesis each change addresses and what evidence confirms it.

## 21. Recording Runtime Metrics

Fill out this table from actual `EXPLAIN ANALYZE` runs on your machine:

| Metric | Q0 | Q1 | Q2 |
| --- | ---: | ---: | ---: |
| Planning time |  |  |  |
| Execution time |  |  |  |
| Shared hit blocks |  |  |  |
| Shared read blocks |  |  |  |
| Temp blocks written |  |  |  |
| Actual rows at orders scan |  |  |  |
| Actual rows after join/semi-join |  |  |  |
| Pre-aggregate order count |  |  |  |
| Revenue total | 530.00 | 530.00 | 230.00 |

Timings and buffer counts have no fixed expected constants because they depend on hardware, cache state, PostgreSQL version, and load. Record only measurements you observed; never copy someone else's numbers.

## 22. Testing Cold Cache vs. Warm Cache

The first run may read blocks from storage; subsequent runs may hit shared buffers or the OS page cache. For fair comparisons:

1. Record the first run separately.
2. Re-run the same query several times under similar load conditions.
3. Report medians and ranges rather than cherry-picking the fastest run.
4. Do not drop OS caches on shared machines.
5. Do not run `VACUUM` or alter indexes between compared runs if the goal is comparing queries.

Never mix cold-cache numbers for Q0 with warm-cache numbers for Q2. If the environment prevents controlling cache state, document measurement limitations explicitly.

## 23. Testing the Impact of Statistics

Run `ANALYZE` and capture plans again. Compare estimated rows and actual rows before and after.

If estimates remain inaccurate:
- Inspect value distributions of `status` and `tenant_id`.
- Check for column correlations.
- Check for data skew.
- Consider appropriate extended statistics in PostgreSQL.
- Check whether casts or expressions prevent statistics matching.

Do not add extra indexes or crank up statistics targets reflexively. First pinpoint which node had the bad estimate and which plan decision it misled.

## 24. Verifying Stage-by-Stage Counts

You can split the query into counting stages to see where cardinality changes:

~~~sql
WITH eligible_orders AS (
    SELECT id, customer_id, total
    FROM orders
    WHERE tenant_id = 7
      AND status = 'PAID'
      AND created_at >= TIMESTAMPTZ '2026-11-30 17:00:00+00'
      AND created_at <  TIMESTAMPTZ '2026-12-01 17:00:00+00'
),
with_sku AS (
    SELECT o.*
    FROM eligible_orders AS o
    WHERE EXISTS (
        SELECT 1 FROM order_items AS i
        WHERE i.order_id = o.id AND i.sku = 'SKU-A'
    )
),
with_capture AS (
    SELECT o.*
    FROM with_sku AS o
    WHERE EXISTS (
        SELECT 1 FROM payments AS p
        WHERE p.order_id = o.id AND p.status = 'CAPTURED'
    )
)
SELECT 'eligible_orders' AS stage, COUNT(*) AS rows FROM eligible_orders
UNION ALL
SELECT 'with_sku', COUNT(*) FROM with_sku
UNION ALL
SELECT 'with_capture', COUNT(*) FROM with_capture;
~~~

With the fixture, the stages have 3, 3, and 3 orders respectively. CTEs are not guaranteed to materialize; the planner may inline them. Here CTEs aid logical clarity and cardinality checks rather than guaranteeing separate physical execution steps.

## 25. Adding Test Assertions for Results

An assertion check for the aggregate can run the query in a CTE and diff against expected rows:

~~~sql
WITH actual AS (
    SELECT
        o.customer_id,
        COUNT(*) AS order_count,
        SUM(o.total) AS revenue
    FROM orders AS o
    WHERE o.tenant_id = 7
      AND o.status = 'PAID'
      AND o.created_at >= TIMESTAMPTZ '2026-11-30 17:00:00+00'
      AND o.created_at <  TIMESTAMPTZ '2026-12-01 17:00:00+00'
      AND EXISTS (
          SELECT 1 FROM order_items AS i
          WHERE i.order_id = o.id AND i.sku = 'SKU-A'
      )
      AND EXISTS (
          SELECT 1 FROM payments AS p
          WHERE p.order_id = o.id AND p.status = 'CAPTURED'
      )
    GROUP BY o.customer_id
),
expected(customer_id, order_count, revenue) AS (
    VALUES
        (10::bigint, 2::bigint, 180.00::numeric),
        (20::bigint, 1::bigint,  50.00::numeric)
)
SELECT
    COALESCE(a.customer_id, e.customer_id) AS customer_id,
    a.order_count AS actual_count,
    e.order_count AS expected_count,
    a.revenue AS actual_revenue,
    e.revenue AS expected_revenue
FROM actual AS a
FULL JOIN expected AS e USING (customer_id)
WHERE a.order_count IS DISTINCT FROM e.order_count
   OR a.revenue IS DISTINCT FROM e.revenue
   OR a.customer_id IS NULL
   OR e.customer_id IS NULL;
~~~

Expected result of the assertion query is zero rows. Use `IS DISTINCT FROM` for null-safe comparisons. If any row is returned, that customer has a count or revenue mismatch.

## 26. Testing Properties and Edge Cases

Beyond the fixed fixture, expand tests:
- Add an `SKU-B` item: revenue stays unchanged.
- Add a second `SKU-A` item: revenue stays unchanged.
- Add a `FAILED` payment: revenue stays unchanged.
- Add a second `CAPTURED` payment: revenue stays unchanged.
- Change an order status from `PAID` to `PENDING`: order is excluded.
- Shift `created_at` right across the UTC day boundary: order shifts business days per timezone.
- Add an order for another tenant: tenant 7 output stays unchanged.
- Add a new valid order: revenue increases by that order's exact total.

These properties reflect the definition "each qualifying order is counted once." They would no longer hold if the business metric changed to summing individual payment captures.

## 27. Java Stream: Gathering Evidence at Each Stage

If the same logic is implemented with Java Stream, reviewers must inspect the pipeline and the cardinality of each transformation. A fan-out-prone style would `flatMap` orders to matching items and `flatMap` again to payments; every item-payment combination becomes an element.

To preserve "once per order" semantics, build two sets of qualifying order IDs first, then filter orders:

~~~java
Set<Long> orderIdsWithSkuA = items.stream()
    .filter(item -> item.sku().equals("SKU-A"))
    .map(OrderItem::orderId)
    .collect(Collectors.toSet());

Set<Long> orderIdsWithCapture = payments.stream()
    .filter(payment -> payment.status() == PaymentStatus.CAPTURED)
    .map(Payment::orderId)
    .collect(Collectors.toSet());

Map<Long, BigDecimal> revenueByCustomer = orders.stream()
    .filter(order -> order.tenantId() == 7)
    .filter(order -> order.status() == OrderStatus.PAID)
    .filter(order -> !order.createdAt().isBefore(startInclusive))
    .filter(order -> order.createdAt().isBefore(endExclusive))
    .filter(order -> orderIdsWithSkuA.contains(order.id()))
    .filter(order -> orderIdsWithCapture.contains(order.id()))
    .collect(Collectors.groupingBy(
        Order::customerId,
        Collectors.mapping(
            Order::total,
            Collectors.reducing(BigDecimal.ZERO, BigDecimal::add)
        )
    ));
~~~

Measure element counts after each stage using dedicated counts on the same fixture or proper instrumentation. Never rely on side effects in `peek` for formal evidence, especially when pipelines can be lazy or parallel.

## 28. Logic/Rules: Using Derivation Traces Instead of Query Plans

A rule engine might state the eligibility condition for an order as:

~~~text
eligible_order(OrderId) :-
    order(OrderId, Tenant, Customer, PAID, CreatedAt, Total),
    tenant_is(Tenant, 7),
    in_local_day(CreatedAt, "2026-12-01", "Asia/Ho_Chi_Minh"),
    has_sku(OrderId, "SKU-A"),
    has_capture(OrderId).
~~~

Required evidence:
- Rule ID and version.
- Order, item, and payment facts used.
- Input fact count per predicate.
- Derivation trace for each eligible order.
- How the engine handles duplicate facts and negation.

If the rule engine uses bag semantics or retains multiple derivations, verify whether downstream aggregation counts an order more than once. A valid logical derivation does not automatically guarantee downstream aggregation receives only one record.

## 29. Constraint Solvers: Witnesses and Solve Status

If the problem shifts to allocation or optimization, evidence differs from SQL:
- Model and constraint versions.
- `SAT`/`FEASIBLE`/`UNSAT`/`OPTIMAL`/`UNKNOWN` status.
- Returned witness/assignment.
- Objective value and bound.
- Unsat core if supported by the solver.
- Seed, time budget, and solver version.

A witness proves a solution satisfies the model; it does not prove the model accurately captures business rules. Use an independent evaluator to verify key invariants.

## 30. DSLs: Linking Source Locations to Plans

For a DSL, useful execution evidence links:
- File and line number of the expression.
- AST node or stable expression ID.
- Typed IR.
- Logical operator.
- Physical operator.
- Runtime counters and diagnostics.

When the optimizer rewrites trees, a single physical operator may originate from multiple expressions. Source mappings should retain multiple origins rather than picking one arbitrary line.

## 31. Desired State: Comparing Desired, Observed, and Actions

In desired-state controllers, you do not use `EXPLAIN SQL` to explain reconciliation. Equivalent evidence consists of:
- Desired generation and spec version.
- Observed resource version and timestamp.
- Diff between desired and observed states.
- Generated action plan.
- Apply results.
- Post-apply observation.
- Conditions and errors/retries.

An accepted action does not equate to converged state. Subsequent observations must confirm Ready conditions.

## 32. Execution Manifest for Reproducibility

Record the execution context alongside results:

~~~yaml
execution_id: lab-run-001
specification:
  id: paid-order-revenue
  version: 1
  query_variant: Q2
  source_hash: sha256:record-the-real-hash
data:
  fixture_version: 1
  generated_orders: 200000
  target_local_date: 2026-12-01
  timezone: Asia/Ho_Chi_Minh
database:
  engine: PostgreSQL
  version: record-the-installed-version
  schema: declarative_diagnostic_lab
  statistics_refreshed: true
indexes:
  - orders_tenant_status_created_idx
  - order_items_sku_order_idx
  - payments_order_status_idx
evidence:
  explain_analyze_file: record-the-plan-file
  result_checksum: record-the-result-checksum
~~~

Placeholder values starting with `record-the...` are where learners fill in real environment details. Never place credentials, passwords, or secrets in manifests. If using private data snapshots, record the snapshot ID and access controls rather than copying sensitive rows into evidence files.

## 33. Checklist When Comparing Two Runs

Two runs are comparable only when key factors match:
- Same input snapshot or same fixture generator/version.
- Same semantics and specification version.
- Same timezone, locale, and collation.
- Same indexes and schema.
- Statistics recorded.
- Engine and connector versions recorded.
- Cache state and concurrency recorded.
- Same query parameters.
- Same output comparison criteria.

If one factor differs, treat it as an independent variable in the experiment. Never claim an optimizer regression while simultaneously changing schema, data distribution, and database version.

## 34. Reading a Plan as Evidence, Not a Verdict

A plan is evidence of how the engine intends or chose to execute a query. It does not prove the query is business-correct.

A fast plan can still return wrong revenue. A plan containing a sequential scan is not automatically bad if the query must read most of the table. A nested loop is not automatically slow if the outer relation is small and the inner lookup uses an index.

Conclusions should combine:
1. Contract and expected results.
2. Data and cardinality.
3. Logical/physical plan.
4. Runtime metrics.
5. Test assertions.
6. Replay manifest.

## 35. Extension Exercises

Complete the following experiments and save outputs:

**A. Drop the index on orders**

Run a benchmark in the isolated lab schema/database without `orders_tenant_status_created_idx`. Compare Q1 and Q2. Record scan nodes, buffers, and actual times. Restore the index afterward.

**B. Change the query date**

Run for a November date containing bulk data. Compare selected row counts and plans. Observe how higher selectivity shifts planner scan choices.

**C. Replace EXISTS with DISTINCT**

Write a variant that joins and aggregates by order ID before aggregating by customer. Compare semantics and cost against `EXISTS`. Identify when detailed item/payment data is actually needed instead of mere existence checks.

**D. Test multiple currencies**

Add `currency` to `orders`. Demonstrate why USD and EUR amounts cannot simply be summed into one total revenue without conversion rules and transaction-time exchange rates.

**E. Add partial refunds**

Redefine the metric as net captured amount minus refunds. Write a new contract, new fixture, and new expected results. Never alter the old query without updating acceptance criteria.

## 36. Practice Lab Report Sheet

Submit a brief report covering:

| Item | Evidence to record |
| --- | --- |
| Contract | Exact definition of a qualifying order |
| Baseline | Q0 output and execution plan |
| Cardinality | Matching item/payment counts per order |
| Performance hypothesis | Predicate or operator causing excessive work |
| Q1 | Plan and output after fixing predicates |
| Q2 | Plan and output after replacing JOIN with EXISTS |
| Correctness | Expected vs. actual and assertion results |
| Performance | Actual time, buffers, rows, loops |
| Replay | Manifest and fixture version |
| Conclusion | Root causes, fixes, and remaining limitations |

Every conclusion must point to concrete evidence: a plan line, query output, test assertion, or manifest field.

## 37. Completion Criteria

The lab succeeds when:
- Fixture is created and expected results are verified by hand.
- You can explain why order 101 was multiplied four times.
- Slow predicates are distinguished from total-corrupting JOINs.
- `EXPLAIN ANALYZE` is captured for Q0, Q1, and Q2.
- You do not claim a fixed plan node will appear identically on every machine.
- Q1 is recognized as potentially faster yet still incorrect.
- Q2 returns the exact two groups: customer 10 with 2 orders and 180.00; customer 20 with 1 order and 50.00.
- The assertion query returns zero rows.
- The execution manifest contains sufficient versions and context to reproduce.
- The report states business assumptions and measurement limitations clearly.

## 38. Common Investigation Mistakes

- Inspecting only final totals without checking intermediate rows.
- Using `DISTINCT` to hide duplicates without identifying which relationship caused fan-out.
- Seeing an index exists and assuming the planner must use it.
- Comparing a cold-cache run against a warm-cache run.
- Reading cost as a unit of time.
- Looking only at estimated rows while ignoring actual rows and loops.
- Fixing performance and forgetting to re-verify expected results.
- Running `EXPLAIN ANALYZE` on statements with side effects without assessing impact.
- Recording results without saving snapshot, query version, or timezone.
- Treating matching row counts as sufficient even when keys and values differ.

## Conclusion

Investigating a slow or incorrect specification requires coordinating three layers of evidence. Data and expected results establish semantics; logical/physical plans show how the engine turns the specification into work; runtime metrics show what resources that work actually consumes. In this lab, range predicates fix index-unfriendly filters, while `EXISTS` fixes fan-out from joining two one-to-many relationships. The two changes test two separate hypotheses and must be verified individually.

This method applies well beyond SQL. Java Stream requires inspecting per-stage cardinality and purity; rule engines require derivation traces; solvers require witnesses with solve status; DSLs require source mappings to operators; desired-state controllers require desired/observed diffs and action histories. When expected results, execution evidence, and execution manifests are saved together, technical conclusions can be audited and reproduced instead of resting on a hunch that a query feels faster.
