# Comparing Data Before and After Joins to Detect Row Multiplication

## Learning Objectives

After this lesson, learners will be able to:

1. Identify the **fact table grain** and the **expected post-JOIN grain**, rather than assuming every row-count increase is wrong or treating `COUNT(DISTINCT id)` as sufficient proof that a JOIN is correct.
2. Explain the cases that increase row counts: non-unique right-side keys, SCD2 history without temporal filtering, joining multiple 1:N child tables, many-to-many JOINs, NULL keys, and JOIN conditions missing columns.
3. Measure **row counts, distinct keys, multiplication factor per key, monetary/quantity totals, unmatched rates, and provenance** before and after a join.
4. Write **PostgreSQL** to reproduce a dataset with 9 orders, 11 customer versions, and 11 payments; detect that an unconstrained JOIN produces 12 rows and joining payments as well produces 17 rows.
5. Properly evaluate the **half-open [valid_from,valid_to)** time predicate for an SCD2 dimension, distinguishing valid historical versions, currently active versions, and **invalid overlaps**.
6. Design a **fail-closed** mechanism when an order matches more than one customer version at the same point in time, instead of picking `ROW_NUMBER()=1` or `MIN(segment)` without authority.
7. Use **key-aligned child-table pre-aggregation**, `EXISTS`/semi-joins, `LATERAL` cardinality checks, uniqueness constraints, and evidence so fact values are not multiplied.
8. Distinguish `COUNT(*)` from `COUNT(d.reference_key)` in a LEFT JOIN, filtering effects in `WHERE`/`ON`, SQL NULLs, and missing references.
9. Create **golden tests/reconciliation gates** on before/after totals, per source/order, and per rule; reconcile Java 17 results with SQL fixtures.
10. Analyze impacts across six dimensions—**completeness, validity, accuracy, consistency, uniqueness, and timeliness**—along with error ledger recording, incidents, SLAs, and pipeline quality.
11. Understand how to analyze `EXPLAIN`, join estimates, skew, indexes, memory spills, and operate checks on large datasets without masking bugs using `DISTINCT`.
12. Apply these techniques in the **DATA_QUALITY** service through profiling, rules/metrics, SQL/Java queries, anomaly handling, and pipeline monitoring.

## 1. The Nature of Row Multiplication Errors: Valid SQL Syntax Does Not Guarantee the Right Grain

A JOIN is not wrong merely because it returns more rows than the source. **Row multiplication** becomes a quality issue when the output has **more rows than the expected grain/contract**, or when a fact-level measure aggregation is repeated across records on the right-hand side.

Business example:
- `orders`: one row per `order_id`; `order_amount` is the amount for the **entire order**.
- `customer_versions`: a customer can have multiple versions over time; an order at a specific point in time should have **at most one effective version**.
- `payments`: an order can have multiple payments; each has its own `payment_id`. **Two payments for one order are valid** at the payment grain.

If you join orders with both customer versions and payments, row multiplication can occur:

\[
\text{rows}_{o}=
\max(1,m_{\text{customer}}(o))\times
\max(1,m_{\text{payment}}(o))
\]

for two independent LEFT JOINs per order, when the right-hand sides have no additional conditions reducing matching pairs. That is a **per-order cross-product**, not a syntactically invalid JOIN.

### 1.1. Three Levels to Distinguish

| Level | Question | Example |
|---|---|---|
| **Grain/source contract** | What does each row represent? | Orders: 1 row/order_id |
| **Cardinality/relationship** | How many rows is each order allowed to match? | Customer version as-of: 0..1; payments: 0..N |
| **Consumer/output contract** | At what grain is the result expected? | Order summary: exactly 1 row/order_id |

A LEFT JOIN to payments producing two rows for one order is **not a payments error** if the intended output is transaction-level. It is a design error when you subsequently run SUM(order_amount) at the payment grain without eliminating repetition of the fact amount.

### 1.2. Why Reducing Row Counts Alone Does Not Prove Data Correctness

- `SELECT DISTINCT` can preserve **wrong totals** when duplicate rows carry pre-computed values; it can also drop genuinely distinct records.
- `COUNT(DISTINCT order_id)` before and after remains equal to 9, **even when the row count increases from 9 to 17**.
- `SUM(DISTINCT order_amount)` is not a general solution: two different orders may have the same amount, yet `SUM(DISTINCT)` only adds that value once.
- `ROW_NUMBER() OVER (...) =1` picks a customer version **without authoritative evidence** if the as-of data has two concurrent records.
- An output returning to 9 rows after grouping/dedup **does not yet prove** that attributes, reference matches, amounts, quantities, and lineage were preserved accurately.

You must compare **at the right grain**, classify **expected** vs. **unexpected** row multiplication cases, and retain source evidence.

## 2. Three Join Patterns That Commonly Cause Row Multiplication

### 2.1. Expected One-to-One Where the Reference Side Is Not Unique

For example, a `customer_current` table that is supposed to contain one row per C03 actually has two rows with the same key. The query:

~~~sql
SELECT *
FROM orders AS o
LEFT JOIN customer_current AS c
  ON o.customer_id = c.customer_id;
~~~

will produce two rows for an order with customer C03. There is no SQL engine error; the reference-side data violates the functional dependency `customer_id -> current_customer_row`.

### 2.2. Valid One-to-Many Used at the Wrong Aggregation Grain

An order may be paid in two installments. Joining orders–payments returns two rows to represent **two payment facts**. If the report expects one row/order, do one of the following:
- Group payments by order_id before the JOIN;
- or return the order fact and payment summary separately;
- or compute metrics on the proper base table, without summing `order_amount` on the joined payment-grain table.

Do not delete valid payments just to reduce the row count.

### 2.3. Many-to-Many Caused by Joining Two Child Tables

Order O1003 has two matching customer versions in a JOIN without temporal filtering, and also has two payments. Joining both produces **4 rows**, not just 2+2. If both child tables are 1:N, row counts can multiply **m×n** per key.

Even a query with appropriate filters can still multiply rows if each child table still has more than one row for the target grain. When multiple child tables are involved, **pre-aggregating each table by the exact fact key** before the JOIN is an essential technique.

## 3. Three Foundational Measurements Before and After a JOIN

### 3.1. Row-Count Conservation by Grain

For an expected output of one row per order:

\[
N_{\text{output}}\stackrel{?}{=}N_{\text{orders}}
\]

and check per-order:

\[
m(o)=\mathrm{COUNT}(\text{output rows for }o).
\]

A valid result for a one-row-per-order output has `m(o)=1` for every expected order, not just a matching total row count. Equal totals can hide one missing order and another duplicated order.

### 3.2. Key and Reference Conservation

- Are all **distinct primary keys** still present?
- Are there any source order IDs missing from the output?
- Are there any output order IDs not belonging to the source?
- How many times does each order appear?
- Is there **0/1/>1** reference match at the right point in time?
- Are there any `NULL join key` values? Does business policy treat NULL as missing, not applicable, or a validity error?
- Does the reference table have keys unused by any fact? Is it necessary to check for orphan/right-side excess?

### 3.3. Additive Measure Conservation

Since `order_amount` appears only once per order, the baseline is:

\[
A_{\text{source}}=\sum_{o\in orders}amount(o).
\]

If after the JOIN at the **order grain** the sum is higher, that is a signal of row multiplication. You must measure:

\[
\Delta A = A_{\text{joined}}-A_{\text{source}}
\]

and the per-order variance to clearly explain **which orders were counted twice or four times**. For `payment_amount`, compare against the **payment source grain** and group properly by payment_id/order_id, without assuming total payments always equal total order value (there may be unpaid, partial, or refunded orders).

### 3.4. Minimum Verification Rules Table

| SLI/Check | Grain | If Failed |
|---|---|---|
| Base rows vs post-join rows | Dataset/run | Investigate possible fanout |
| Output rows per order_id | Order | Detect m>1 or m=0 |
| Distinct order IDs | Run/partition | Detect missing IDs (but not sufficient alone) |
| Sum order amount before/after | Currency/run/cohort | Monetary fanout |
| Reference matches per order at booked_at | Order | 0=missing, >1=ambiguous |
| Payment rows/count/total per order | Order | Expected 0..N, not necessarily violation |
| LEFT unmatched and null keys | Order/field | Reference completeness/applicability |
| Join selectivity and skew | Source/cohort | Performance + hotspot |
| Evidence FINAL and source snapshots | Window/run | UNKNOWN vs proven PASS |
| Implementation/contract version | Run | Comparable diagnostics |

## 4. Synthetic Dataset: Facts, SCD2, and Payments

### 4.1. Dataset Contract

This is a **synthetic** dataset, unrelated to any company's production data.

- **9 orders** with unique keys; total order_amount **1,220 VND** (deliberately small unit for easy arithmetic).
- **11 customer dimension rows**, with `customer_version_id` as the unique surrogate key. `customer_id` is not unique across all time.
- **11 payment rows**, each with a unique payment ID; total source payment amount **1,100 VND**.
- Orders have `booked_at = 2026-12-09 12:00:00 UTC`.
- Dimension effective intervals are **[valid_from, valid_to)**; `valid_to=NULL` means open-ended, **not** that the version is NULL/invalid.
- `C02` has **two non-overlapping versions** over time; a JOIN without as-of still multiplies rows, whereas an as-of JOIN selects exactly one.
- `C03` and `C07` have **two concurrent effective versions** at booked_at, which is a cardinality anomaly requiring verification by business/source owners.
- `C05` has no reference; one order has a NULL customer_id; `C09` is a dimension key not referenced by any order.
- `O1001, O1003, O1008` have two real payments; having two payment rows is **not automatically** a duplicate/violation.
- All amounts/counters in this lesson use **PostgreSQL NUMERIC** or Java `BigDecimal` where needed; never use `double` for monetary reconciliation decisions.

### 4.2. Initial Orders

| Order | Customer | Amount | Dimension rows (unfiltered by time) | As-of matching versions | Payments |
|---|---|---:|---:|---:|---:|
| O1001 | C01 | 100 | 1 | 1 | 2 |
| O1002 | C02 | 200 | 2 | 1 | 1 |
| O1003 | C03 | 150 | 2 | 2 | 2 |
| O1004 | C04 | 300 | 1 | 1 | 1 |
| O1005 | C05 | 120 | 0 | 0 | 0 |
| O1006 | C06 | 80 | 1 | 1 | 1 |
| O1007 | NULL | 70 | 0 | 0 | 1 |
| O1008 | C07 | 90 | 2 | 2 | 2 |
| O1009 | C08 | 110 | 1 | 1 | 1 |
| **Total** | | **1,220** | **10 matched raw** | **9 matched as-of** | **11 payment rows** |

In the “matched raw/as-of” columns, we count **matching reference rows** (which can be more than one row per order), not distinct customers. Two orders, O1005 and O1007, have no reference match in the LEFT JOIN.

### 4.3. Data Flow Diagram

~~~mermaid
flowchart TD
    A["orders: 9 rows / 1,220 VND"] --> B["Baseline metrics by order_id"]
    A --> C["LEFT JOIN customer_versions by customer_id only"]
    D["customer_versions: 11 rows / SCD2"] --> C
    C --> E["12 joined rows / 1,660 VND if SUM(order_amount)"]
    E --> F["LEFT JOIN payments by order_id"]
    P["payments: 11 rows / 1,100 VND"] --> F
    F --> G["17 joined rows / 2,240 VND erroneous SUM(order_amount)"]
    A --> H["As-of reference cardinality per order"]
    D --> H
    H --> I["Status 0 / 1 / greater than 1"]
    P --> J["Preaggregate payments by order_id"]
    A --> K["Protected one-row-per-order result"]
    I --> K
    J --> K
    K --> L["9 rows / 1,220 VND retained; ambiguity flagged"]
    L --> M["Reconciliation, quality gate, ledger"]
~~~

Do not interpret the arrow to the 9-row output as meaning the reference data has been fixed. This lesson only **preserves the fact grain and attaches status flags**; the two customer keys C03/C07 still require investigation before publishing their respective segments.

## 5. PostgreSQL: Creating Reproducible Temporary Tables

### 5.1. How to Use

The queries below target **PostgreSQL 14+**. Run them sequentially in **a single database session** because they use `TEMP TABLE` and `TEMP VIEW`. Do not use real learner schemas or data. Do not modify data in production sources.

### 5.2. Creating Fact Orders

~~~sql
CREATE TEMP TABLE dqj_orders (
    order_id TEXT PRIMARY KEY,
    customer_id TEXT,
    order_amount NUMERIC(12,2) NOT NULL
        CHECK (order_amount>=0),
    booked_at TIMESTAMPTZ NOT NULL,
    CHECK (customer_id IS NULL OR customer_id<>'')
);

INSERT INTO dqj_orders (
    order_id,customer_id,order_amount,booked_at
) VALUES
 ('O1001', 'C01', 100, TIMESTAMPTZ '2026-12-09 12:00:00+00'),
 ('O1002', 'C02', 200, TIMESTAMPTZ '2026-12-09 12:00:00+00'),
 ('O1003', 'C03', 150, TIMESTAMPTZ '2026-12-09 12:00:00+00'),
 ('O1004', 'C04', 300, TIMESTAMPTZ '2026-12-09 12:00:00+00'),
 ('O1005', 'C05', 120, TIMESTAMPTZ '2026-12-09 12:00:00+00'),
 ('O1006', 'C06', 80, TIMESTAMPTZ '2026-12-09 12:00:00+00'),
 ('O1007', NULL, 70, TIMESTAMPTZ '2026-12-09 12:00:00+00'),
 ('O1008', 'C07', 90, TIMESTAMPTZ '2026-12-09 12:00:00+00'),
 ('O1009', 'C08', 110, TIMESTAMPTZ '2026-12-09 12:00:00+00');
~~~

### 5.3. Creating the SCD2 Dimension

~~~sql
CREATE TEMP TABLE dqj_customer_versions (
    customer_version_id TEXT PRIMARY KEY,
    customer_id TEXT NOT NULL,
    valid_from TIMESTAMPTZ NOT NULL,
    valid_to TIMESTAMPTZ,
    segment TEXT NOT NULL,
    source_system TEXT NOT NULL,
    CHECK (valid_to IS NULL OR valid_to>valid_from)
);

INSERT INTO dqj_customer_versions (
    customer_version_id,customer_id,valid_from,valid_to,
    segment,source_system
) VALUES
 ('DV01', 'C01', TIMESTAMPTZ '2026-01-01 00:00:00+00', NULL, 'RETAIL', 'crm'),
 ('DV02', 'C02', TIMESTAMPTZ '2026-01-01 00:00:00+00', TIMESTAMPTZ '2026-07-01 00:00:00+00', 'SMB', 'crm'),
 ('DV03', 'C02', TIMESTAMPTZ '2026-07-01 00:00:00+00', NULL, 'ENTERPRISE', 'crm'),
 ('DV04', 'C03', TIMESTAMPTZ '2026-01-01 00:00:00+00', NULL, 'RETAIL', 'crm'),
 ('DV05', 'C03', TIMESTAMPTZ '2026-11-01 00:00:00+00', NULL, 'VIP', 'migration'),
 ('DV06', 'C04', TIMESTAMPTZ '2026-01-01 00:00:00+00', NULL, 'RETAIL', 'crm'),
 ('DV07', 'C06', TIMESTAMPTZ '2026-01-01 00:00:00+00', NULL, 'RETAIL', 'crm'),
 ('DV08', 'C07', TIMESTAMPTZ '2026-01-01 00:00:00+00', NULL, 'RETAIL', 'crm'),
 ('DV09', 'C07', TIMESTAMPTZ '2026-10-01 00:00:00+00', NULL, 'LOYAL', 'migration'),
 ('DV10', 'C08', TIMESTAMPTZ '2026-01-01 00:00:00+00', NULL, 'SMB', 'crm'),
 ('DV11', 'C09', TIMESTAMPTZ '2026-01-01 00:00:00+00', NULL, 'ORPHAN', 'crm');
~~~

A primary key on `customer_version_id` **does not guarantee** that a customer has only one version at the same point in time. A unique constraint on `customer_id`, on the other hand, does not fit SCD2. A **no-overlap constraint** or validity-window check is required in production deployments.

### 5.4. Creating 1:N Payments

~~~sql
CREATE TEMP TABLE dqj_payments (
    payment_id TEXT PRIMARY KEY,
    order_id TEXT NOT NULL REFERENCES dqj_orders(order_id),
    paid_amount NUMERIC(12,2) NOT NULL
       CHECK (paid_amount>=0),
    paid_at TIMESTAMPTZ NOT NULL
);

INSERT INTO dqj_payments (
    payment_id,order_id,paid_amount,paid_at
) VALUES
 ('P01', 'O1001', 20, TIMESTAMPTZ '2026-12-09 12:05:00+00'),
 ('P02', 'O1001', 80, TIMESTAMPTZ '2026-12-09 12:05:00+00'),
 ('P03', 'O1002', 200, TIMESTAMPTZ '2026-12-09 12:05:00+00'),
 ('P04', 'O1003', 100, TIMESTAMPTZ '2026-12-09 12:05:00+00'),
 ('P05', 'O1003', 50, TIMESTAMPTZ '2026-12-09 12:05:00+00'),
 ('P06', 'O1004', 300, TIMESTAMPTZ '2026-12-09 12:05:00+00'),
 ('P07', 'O1006', 80, TIMESTAMPTZ '2026-12-09 12:05:00+00'),
 ('P08', 'O1007', 70, TIMESTAMPTZ '2026-12-09 12:05:00+00'),
 ('P09', 'O1008', 40, TIMESTAMPTZ '2026-12-09 12:05:00+00'),
 ('P10', 'O1008', 50, TIMESTAMPTZ '2026-12-09 12:05:00+00'),
 ('P11', 'O1009', 110, TIMESTAMPTZ '2026-12-09 12:05:00+00');
~~~

The FK to order protects against orphan child rows **in the fixture**. It does not enforce at most one payment per order; the payments for O1001/O1003/O1008 are valid 1:N data.

### 5.5. Measuring the Baseline Before Any JOIN

~~~sql
CREATE TEMP VIEW dqj_baseline AS
SELECT
    COUNT(*) AS source_rows,
    COUNT(DISTINCT order_id) AS distinct_orders,
    SUM(order_amount) AS source_order_amount
FROM dqj_orders;

SELECT * FROM dqj_baseline;
~~~

Expected:

~~~text
source_rows=9
distinct_orders=9
source_order_amount=1220.00
~~~

Source cross-check:
- 11 customer versions, of which one row (C09) is not referenced by any order.
- 11 payments totaling **1,100 VND**.
- All `order_id` uniqueness is protected by a PRIMARY KEY on the source table; however, JOIN output can still multiply to multiple rows per order.

## 6. JOIN Without Temporal Conditions: First Row Multiplication

### 6.1. A Dangerous Yet Very Common Query

~~~sql
CREATE TEMP VIEW dqj_join_customers_raw AS
SELECT
    o.order_id,o.customer_id,
    o.order_amount,o.booked_at,
    d.customer_version_id,d.segment
FROM dqj_orders AS o
LEFT JOIN dqj_customer_versions AS d
    ON d.customer_id=o.customer_id;

SELECT
    COUNT(*) AS joined_rows,
    COUNT(DISTINCT order_id) AS distinct_orders,
    SUM(order_amount) AS repeated_order_amount
FROM dqj_join_customers_raw;
~~~

Expected:

~~~text
joined_rows=12
distinct_orders=9
repeated_order_amount=1660.00
~~~

The two unmatched orders still have **one** LEFT JOIN output row each (with `d.*` NULL). Orders with 2 reference versions (C02, C03, C07) each produce one extra row.

### 6.2. Why Is the Total 12 Instead of 10?

The number of reference rows that actually match orders by customer ID (without time filtering) is **10**; the LEFT JOIN keeps **2 additional orders with no reference**:

\[
N_{\mathrm{left}}=10+2=12.
\]

However, the base has 9 rows, so there are **3 excess rows**. You cannot use `COUNT(*)` after a LEFT JOIN as the “number of reference matches”: it still counts the NULL rows for O1005/O1007.

Use:

~~~sql
SELECT
    COUNT(*) AS left_join_output_rows,
    COUNT(customer_version_id) AS matched_reference_rows,
    COUNT(*)-COUNT(customer_version_id) AS no_match_output_rows
FROM dqj_join_customers_raw;
~~~

Expected `12,10,2`. The `COUNT(d.customer_version_id)` form is accurate only because the right-side version ID is NOT NULL/PRIMARY KEY. If you count a nullable `d` column, it will falsely flag missing matches.

### 6.3. Where Is the Total Amount Multiplied?

~~~sql
SELECT
    order_id,
    COUNT(*) AS output_rows_for_order,
    SUM(order_amount) AS sum_after_join,
    MAX(order_amount) AS base_amount,
    SUM(order_amount)-MAX(order_amount) AS excess_amount
FROM dqj_join_customers_raw
GROUP BY order_id
HAVING COUNT(*)>1
ORDER BY order_id;
~~~

Expected:

| Order | Post-JOIN Rows | Base amount | Post-JOIN Sum | Excess |
|---|---:|---:|---:|---:|
| O1002 | 2 | 200 | 400 | 200 |
| O1003 | 2 | 150 | 300 | 150 |
| O1008 | 2 | 90 | 180 | 90 |
| **Total excess** | **3 rows** | | | **440** |

Therefore \(\Delta A=1660-1220=440\). **MAX(order_amount)** is only illustrative because source orders have exactly one amount/order; it is not a way to “fix” the true amount for a fact that is missing or internally inconsistent.

### 6.4. Computing Multiplicity Per Order Instead of Only Total Counts

~~~sql
SELECT
    o.order_id,
    o.customer_id,
    COUNT(d.customer_version_id)
      AS raw_dimension_matches,
    GREATEST(
      1,COUNT(d.customer_version_id)
    ) AS expected_left_rows_given_matches
FROM dqj_orders AS o
LEFT JOIN dqj_customer_versions AS d
  ON d.customer_id=o.customer_id
GROUP BY o.order_id,o.customer_id
ORDER BY o.order_id;
~~~

This result shows that O1002 has **two historical versions** (potentially valid under SCD2), while O1003/O1008 also have two versions but **must be evaluated for overlap at order booking time**. Do not label every two-version match as a source error; the bug may be missing as-of logic in SQL.

## 7. Joining Payments as Well: Multiple Child Tables Cross-Multiplying

### 7.1. Two Independent LEFT JOINs

~~~sql
CREATE TEMP VIEW dqj_join_customers_payments_raw AS
SELECT
    o.order_id,o.customer_id,
    o.order_amount,
    d.customer_version_id,
    p.payment_id,p.paid_amount
FROM dqj_orders AS o
LEFT JOIN dqj_customer_versions AS d
  ON d.customer_id=o.customer_id
LEFT JOIN dqj_payments AS p
  ON p.order_id=o.order_id;

SELECT
    COUNT(*) AS joined_rows,
    COUNT(DISTINCT order_id) AS distinct_orders,
    SUM(order_amount) AS repeated_order_amount,
    COUNT(payment_id) AS payment_row_occurrences,
    COUNT(DISTINCT payment_id) AS distinct_payment_ids,
    SUM(paid_amount) AS repeated_payment_amount
FROM dqj_join_customers_payments_raw;
~~~

Expected:

~~~text
joined_rows=17
distinct_orders=9
repeated_order_amount=2240.00
payment_row_occurrences=16
distinct_payment_ids=11
repeated_payment_amount=1540.00
~~~

`SUM(paid_amount)` ignores the NULL from O1005; in this example, the 16 row occurrences are summed as-is after cross-multiplication. Do not sum `order_amount` after the JOIN as if the output still had order grain.

### 7.2. Per-Order Breakdown

| Order | Matching customer versions (raw) | Payments | Output LEFT JOIN rows | Repeated order amount |
|---|---:|---:|---:|---:|
| O1001 | 1 | 2 | 2 | 200 |
| O1002 | 2 | 1 | 2 | 400 |
| O1003 | 2 | 2 | **4** | **600** |
| O1004 | 1 | 1 | 1 | 300 |
| O1005 | 0 | 0 | 1 | 120 |
| O1006 | 1 | 1 | 1 | 80 |
| O1007 | 0 | 1 | 1 | 70 |
| O1008 | 2 | 2 | **4** | **360** |
| O1009 | 1 | 1 | 1 | 110 |
| **Total** | | | **17** | **2,240** |

O1003 and O1008 have 2×2=4; if you apply DISTINCT to the entire SELECT, all four rows can still differ due to version/payment IDs. If you apply DISTINCT to only order_id/amount, you lose customer and payment details without solving the root cause.

### 7.3. Fanout Ceiling Analysis Formula

For two 0..N child joins with LEFT semantics:

\[
m_{\mathrm{left-both}}(o)=
\max(1,c(o))\cdot\max(1,p(o)).
\]

Therefore:

\[
\Delta N=\sum_o(m(o)-1)=17-9=8.
\]

\[
\Delta A=\sum_o amount(o)\cdot(m(o)-1)
=2240-1220=1020.
\]

Formula limitation: the two joins must be independent as in the demo query. If the JOIN condition between child tables or filters change, measure the actual result rather than mechanically applying the product formula.

### 7.4. Why Can SUM(paid_amount) Also Be Wrong?

The payment source has **11 payments, totaling 1,100**. Joining raw into customer versions multiplies the payment rows of O1002, O1003, and O1008:

\[
A_{\text{payment joined}}=1540,\quad
A_{\text{payment source}}=1100,\quad
\Delta=440.
\]

This is multiplication of **payment amount** caused by customer dimension fanout, distinct from order_amount being multiplied by both payment and dimension. Do not conclude “orders=1,220, payments=1,100, difference 120 so accuracy is wrong” when the data includes order O1005 without a payment and there is no contract requiring immediate full payment.

## 8. As-of JOIN: Fixing the Missing Time Condition, Yet Still Not Enough

### 8.1. Half-Open Interval Based on Order booked_at

~~~sql
CREATE TEMP VIEW dqj_join_customers_asof AS
SELECT
    o.order_id,o.customer_id,
    o.order_amount,o.booked_at,
    d.customer_version_id,d.segment
FROM dqj_orders AS o
LEFT JOIN dqj_customer_versions AS d
  ON d.customer_id=o.customer_id
 AND o.booked_at>=d.valid_from
 AND (
      d.valid_to IS NULL
      OR o.booked_at<d.valid_to
 );

SELECT
    COUNT(*) AS output_rows,
    COUNT(DISTINCT order_id) AS distinct_orders,
    SUM(order_amount) AS repeated_order_amount
FROM dqj_join_customers_asof;
~~~

Expected:

~~~text
output_rows=11
distinct_orders=9
repeated_order_amount=1460.00
~~~

The temporal condition eliminates the inactive historical C02 record: O1002 returns to one reference row. However, C03 and C07 **overlap at booked_at**, so the output still multiplies O1003/O1008.

### 8.2. How to Identify As-of Overlaps

~~~sql
SELECT
    order_id,
    COUNT(customer_version_id) AS active_version_count,
    STRING_AGG(
      customer_version_id,',' ORDER BY customer_version_id
    ) AS matched_version_ids
FROM dqj_join_customers_asof
GROUP BY order_id
HAVING COUNT(customer_version_id)>1
ORDER BY order_id;
~~~

Expected:
- O1003 → 2 active versions (DV04,DV05).
- O1008 → 2 active versions (DV08,DV09).

**Conclusions must be distinguished:**
- C02 has two historical versions with **no as-of overlap**; the bug was the JOIN query missing the time condition.
- C03/C07 have two valid versions at the same booked_at, **requiring verification by the source/steward**.

### 8.3. Temporal JOIN Conditions Belong in ON, Not WHERE

Here is an anti-pattern:

~~~sql
-- Wrong for preserving all orders (LEFT semantics):
SELECT *
FROM dqj_orders AS o
LEFT JOIN dqj_customer_versions AS d
  ON d.customer_id=o.customer_id
WHERE o.booked_at>=d.valid_from
  AND (
      d.valid_to IS NULL OR o.booked_at<d.valid_to
  );
~~~

`WHERE o.booked_at>=d.valid_from` evaluates to UNKNOWN when d is NULL and filters out O1005/O1007. In effect, the output no longer preserves all 9 orders, even though the author still used the LEFT JOIN keyword. Conditions restricting the right-hand side belong in `ON` if the goal is to preserve unmatched orders.

## 9. Checking Cardinality Before Bringing Attributes into the Fact

### 9.1. Counting Matches with a LATERAL Scalar Aggregate

Instead of joining all reference rows and then trying to apply DISTINCT, **count cardinality per order**:

~~~sql
CREATE TEMP VIEW dqj_customer_match_status AS
SELECT
    o.order_id,
    o.customer_id,
    o.order_amount,
    o.booked_at,
    m.active_versions,
    CASE
      WHEN o.customer_id IS NULL THEN 'NULL_KEY'
      WHEN m.active_versions=0 THEN 'NO_REFERENCE'
      WHEN m.active_versions=1 THEN 'MATCHED_UNIQUE'
      ELSE 'AMBIGUOUS'
    END AS reference_status,
    CASE WHEN m.active_versions=1
         THEN m.sole_version_id END AS selected_version_id,
    CASE WHEN m.active_versions=1
         THEN m.sole_segment END AS selected_segment
FROM dqj_orders AS o
LEFT JOIN LATERAL (
    SELECT
       COUNT(*) AS active_versions,
       MIN(d.customer_version_id) AS sole_version_id,
       MIN(d.segment) AS sole_segment
    FROM dqj_customer_versions AS d
    WHERE d.customer_id=o.customer_id
      AND o.booked_at>=d.valid_from
      AND (
          d.valid_to IS NULL
          OR o.booked_at<d.valid_to
      )
) AS m ON TRUE;
~~~

Because the subquery uses an aggregate **without GROUP BY**, each order produces exactly one row m even when COUNT=0. `MIN(...)` here is only displayed when active_versions=1; for >1, the output attributes are NULL and status is AMBIGUOUS. **Do not** use MIN to arbitrarily select one of two concurrently valid versions.

### 9.2. Golden Classification Results

| Order | active_versions | reference_status | selected_segment |
|---|---:|---|---|
| O1001 | 1 | MATCHED_UNIQUE | RETAIL |
| O1002 | 1 | MATCHED_UNIQUE | ENTERPRISE |
| O1003 | 2 | **AMBIGUOUS** | NULL |
| O1004 | 1 | MATCHED_UNIQUE | RETAIL |
| O1005 | 0 | **NO_REFERENCE** | NULL |
| O1006 | 1 | MATCHED_UNIQUE | RETAIL |
| O1007 | 0 | **NULL_KEY** | NULL |
| O1008 | 2 | **AMBIGUOUS** | NULL |
| O1009 | 1 | MATCHED_UNIQUE | SMB |

There are **5 MATCHED_UNIQUE orders**, **2 AMBIGUOUS**, **1 NO_REFERENCE**, **1 NULL_KEY**. Total order amounts:
- Matched unique: **790 VND**.
- Ambiguous: **240 VND** (150+90).
- No reference: **120 VND**.
- Null key: **70 VND**.

Total across all four groups = **1,220 VND**. Do not treat 790 as “total period revenue” since it excludes orders with reference issues.

### 9.3. Checking Output Totals After Classification

~~~sql
SELECT
    reference_status,
    COUNT(*) AS orders,
    SUM(order_amount) AS amount_at_order_grain
FROM dqj_customer_match_status
GROUP BY reference_status
ORDER BY reference_status;
~~~

The table above must have 4 groups with total counts=9 and amount=1,220. If the organization enforces a hard gate on `AMBIGUOUS` or `NO_REFERENCE`, publication may be BLOCKED; **retaining 9 fact rows for evaluation does not mean publication is permitted**.

## 10. Pre-Aggregating Child Tables to Return Exactly One Row Per Order

### 10.1. Payments Have a Different Grain from Orders

Payments are facts at the `payment_id` grain. An order can be paid multiple times, so the right definitions at the order grain are:

\[
payment\_count(o)=\#\{payment\_id\mid order\_id=o\}
\]

\[
payment\_total(o)=\sum_{\text{payments of }o}paid\_amount
\]

Do not JOIN raw payment rows into an order-level table and then compute `SUM(order_amount)`.

### 10.2. Pre-Aggregate Before the JOIN

~~~sql
CREATE TEMP VIEW dqj_payment_totals AS
SELECT
    order_id,
    COUNT(*) AS payment_count,
    SUM(paid_amount) AS payment_total
FROM dqj_payments
GROUP BY order_id;

SELECT
    COUNT(*) AS orders_with_payments,
    SUM(payment_count) AS original_payment_rows,
    SUM(payment_total) AS total_paid_amount
FROM dqj_payment_totals;
~~~

Expected:

~~~text
orders_with_payments=8
original_payment_rows=11
total_paid_amount=1100.00
~~~

O1005 has no payment, but that should not make the order “non-existent”. If the business involves **payment refunds, reversals, captures, currencies**, a different metric definition is needed along with handling of signs, statuses, and currencies; this fixture uses only positive amounts and a single synthetic currency.

### 10.3. Protected One-Row-Per-Order Result

~~~sql
CREATE TEMP VIEW dqj_protected_orders AS
SELECT
    m.order_id,
    m.customer_id,
    m.booked_at,
    m.order_amount,
    m.active_versions,
    m.reference_status,
    m.selected_version_id,
    m.selected_segment,
    COALESCE(p.payment_count,0)
      AS payment_count,
    COALESCE(p.payment_total,0::NUMERIC)
      AS payment_total
FROM dqj_customer_match_status AS m
LEFT JOIN dqj_payment_totals AS p
  ON p.order_id=m.order_id;

SELECT
    COUNT(*) AS output_rows,
    COUNT(DISTINCT order_id) AS distinct_orders,
    SUM(order_amount) AS order_amount_unmultiplied,
    SUM(payment_count) AS payment_rows_reconciled,
    SUM(payment_total) AS payment_amount_reconciled
FROM dqj_protected_orders;
~~~

Expected:

~~~text
output_rows=9
distinct_orders=9
order_amount_unmultiplied=1220.00
payment_rows_reconciled=11
payment_amount_reconciled=1100.00
~~~

**This is a grain-preserving view, not a completely clean dataset.** The two ambiguities C03/C07 and the missing reference C05 remain labeled. The `payment_total=0` column produced by `COALESCE` is only meaningful when **the payments table is proven complete at the cutoff**; if the payment source is not yet FINAL, keep NULL/UNKNOWN and a coverage status rather than defaulting “no payment seen yet = 0 paid”.

### 10.4. Fixing Amount Multiplication Does Not Mean Fixing the Reference

An architecture may separate:
- **Order metrics** table always sourced from `dqj_orders` or `dqj_protected_orders` to preserve amounts.
- Separate **Reference quality state**: 5 unique, 2 ambiguous, 1 not found, 1 null key.
- **Payment metrics** from `dqj_payment_totals`, preserving payment grain.
- **Publication gating** authorized to block or isolate partitions depending on criticality and use case.

Using the 9-row output of the protected join alone to record a decision that **“all data errors are fixed”** is wrong. You must fix the root cause of C03/C07 or obtain a business-approved resolution, and review O1005/O1007 against the completeness/validity contract.

## 11. Step-by-Step Reconciliation: From 9 → 12 → 11 → 17 → 9

### 11.1. Creating a Stage Comparison Table

~~~sql
CREATE TEMP VIEW dqj_stage_comparison AS
SELECT
    1 AS stage_no,
    'BASE_ORDERS'::TEXT AS stage,
    COUNT(*) AS row_count,
    COUNT(DISTINCT order_id) AS distinct_order_ids,
    SUM(order_amount) AS amount
FROM dqj_orders
UNION ALL
SELECT
    2,'JOIN_CUSTOMER_RAW',
    COUNT(*),COUNT(DISTINCT order_id),
    SUM(order_amount)
FROM dqj_join_customers_raw
UNION ALL
SELECT
    3,'JOIN_CUSTOMER_ASOF',
    COUNT(*),COUNT(DISTINCT order_id),
    SUM(order_amount)
FROM dqj_join_customers_asof
UNION ALL
SELECT
    4,'JOIN_CUSTOMER_PLUS_PAYMENTS_RAW',
    COUNT(*),COUNT(DISTINCT order_id),
    SUM(order_amount)
FROM dqj_join_customers_payments_raw
UNION ALL
SELECT
    5,'PROTECTED_ONE_ROW_PER_ORDER',
    COUNT(*),COUNT(DISTINCT order_id),
    SUM(order_amount)
FROM dqj_protected_orders;

SELECT
    stage,
    row_count,
    distinct_order_ids,
    amount,
    row_count-FIRST_VALUE(row_count)
       OVER (ORDER BY stage_no) AS delta_rows_from_base,
    amount-FIRST_VALUE(amount)
       OVER (ORDER BY stage_no) AS delta_amount_from_base
FROM dqj_stage_comparison
ORDER BY stage_no;
~~~

Expected:

| Stage | Rows | Distinct orders | Sum(order_amount) | Excess amount vs base |
|---|---:|---:|---:|---:|
| BASE_ORDERS | 9 | 9 | 1,220 | 0 |
| JOIN_CUSTOMER_RAW | **12** | 9 | **1,660** | **+440** |
| JOIN_CUSTOMER_ASOF | **11** | 9 | **1,460** | **+240** |
| JOIN_CUSTOMER_PLUS_PAYMENTS_RAW | **17** | 9 | **2,240** | **+1,020** |
| PROTECTED_ONE_ROW_PER_ORDER | **9** | 9 | **1,220** | **0** |

Stage 3 and stage 4 are **two different join patterns starting from the source orders**, not a stage3→stage4 pipeline sequence. When drawing lineage, explicitly record that stage4 uses unscoped customer joins, rather than deriving from stage3 by adding payments.

### 11.2. Matching Stage Counts Are Not Enough

When an inner JOIN drops O1005 and another JOIN creates a duplicate copy of O1003, the total row count can still equal 9. Therefore, check **the key set and per-order multiplicity**, not just COUNT(*).

Define the invariant for order-level output:

\[
\forall o \in \mathrm{source},\
\mathrm{count}_{\mathrm{output}}(o)=1.
\]

And no keys outside the source:

\[
\forall x\in \mathrm{output},\
x.order\_id\in \mathrm{source}.
\]

### 11.3. Per-Key Reconciliation Between Base and Output

~~~sql
WITH expected AS (
  SELECT order_id,order_amount
  FROM dqj_orders
), actual AS (
  SELECT
      order_id,
      COUNT(*) AS actual_rows,
      SUM(order_amount) AS actual_amount
  FROM dqj_protected_orders
  GROUP BY order_id
)
SELECT
    e.order_id,
    e.order_amount AS source_amount,
    COALESCE(a.actual_rows,0) AS actual_rows,
    a.actual_amount
FROM expected AS e
LEFT JOIN actual AS a USING (order_id)
WHERE a.order_id IS NULL
   OR a.actual_rows<>1
   OR a.actual_amount IS DISTINCT FROM e.order_amount
ORDER BY e.order_id;
~~~

Expected **0 rows**. This reconciliation **does not by itself prove** that `selected_segment` is correct; a reference cardinality gate is also needed.

### 11.4. Checking Extra Keys from the Output

~~~sql
SELECT p.order_id
FROM dqj_protected_orders AS p
WHERE NOT EXISTS (
    SELECT 1
    FROM dqj_orders AS o
    WHERE o.order_id=p.order_id
);
~~~

Expected **0 rows**. Do not use `NOT IN` carelessly when the subquery might contain NULL keys: SQL three-valued logic can yield unexpected results.

## 12. Fanout by Key: Finding the Root Source Instead of Looking Only at Totals

### 12.1. Predicting Multiplicity When JOINs Are Independent

~~~sql
WITH raw_customer AS (
  SELECT
      o.order_id,
      COUNT(d.customer_version_id) AS customer_matches
  FROM dqj_orders AS o
  LEFT JOIN dqj_customer_versions AS d
    ON d.customer_id=o.customer_id
  GROUP BY o.order_id
), payment_counts AS (
  SELECT
      o.order_id,
      COUNT(p.payment_id) AS payment_matches
  FROM dqj_orders AS o
  LEFT JOIN dqj_payments AS p
    ON p.order_id=o.order_id
  GROUP BY o.order_id
), predicted AS (
  SELECT
      c.order_id,
      c.customer_matches,
      p.payment_matches,
      GREATEST(1,c.customer_matches)
        *GREATEST(1,p.payment_matches)
          AS expected_left_join_rows
  FROM raw_customer AS c
  JOIN payment_counts AS p USING (order_id)
), actual AS (
  SELECT
      order_id,
      COUNT(*) AS actual_rows
  FROM dqj_join_customers_payments_raw
  GROUP BY order_id
)
SELECT
    p.*,
    a.actual_rows,
    p.expected_left_join_rows-a.actual_rows
       AS prediction_minus_actual
FROM predicted AS p
JOIN actual AS a USING (order_id)
ORDER BY order_id;
~~~

Expected `prediction_minus_actual=0` for all 9 orders. If a mismatch is detected in production, it may be caused by joins between child tables, conditions filtering out rows, filters, or source input changing between snapshots. **Do not apply the product formula** unconditionally to arbitrary SQL.

### 12.2. Measuring Fanout Factor and Distribution

\[
fanout\_factor =
\frac{N_{\mathrm{output}}}{N_{\mathrm{source}}},
\]

when the base population has at least one row. In the fixture:
- Customer raw: \(12/9\approx1.333\).
- Customer as-of: \(11/9\approx1.222\).
- Customer + payments: \(17/9\approx1.889\).
- Protected: \(9/9=1\).

The overall ratio is useful for alerting, yet **can hide skew**: O1003/O1008 are both multiplied by 4, while many orders stay at 1. Measure p50/p95/max per-key multiplicity, count of keys with m>1, and top offenders (limit sample size, do not surface raw PII on dashboards).

### 12.3. Counting by the Problematic Customer Key Itself

~~~sql
SELECT
    customer_id,
    COUNT(*) AS total_versions,
    COUNT(*) FILTER (
      WHERE valid_from<=TIMESTAMPTZ '2026-12-09 12:00:00+00'
        AND (
          valid_to IS NULL
          OR TIMESTAMPTZ '2026-12-09 12:00:00+00'<valid_to
        )
    ) AS active_asof_demo
FROM dqj_customer_versions
GROUP BY customer_id
HAVING COUNT(*)>1
ORDER BY customer_id;
~~~

Expected:
- C02 total 2, active 1 (no overlap at cutoff).
- C03 total 2, active 2 (overlap).
- C07 total 2, active 2 (overlap).

**Do not infer** from `COUNT(*)>1` across history that SCD2 is wrong: you must inspect the actual validity intervals.

## 13. Detecting SCD2 Overlaps and Unmatched Reference Keys

### 13.1. Query to Check Intersection of Two Effective Intervals

~~~sql
SELECT
    a.customer_id,
    a.customer_version_id AS version_a,
    b.customer_version_id AS version_b,
    GREATEST(a.valid_from,b.valid_from)
       AS overlap_start,
    LEAST(
        COALESCE(a.valid_to,'infinity'::TIMESTAMPTZ),
        COALESCE(b.valid_to,'infinity'::TIMESTAMPTZ)
    ) AS overlap_end
FROM dqj_customer_versions AS a
JOIN dqj_customer_versions AS b
  ON a.customer_id=b.customer_id
 AND a.customer_version_id<b.customer_version_id
WHERE a.valid_from<
      COALESCE(b.valid_to,'infinity'::TIMESTAMPTZ)
  AND b.valid_from<
      COALESCE(a.valid_to,'infinity'::TIMESTAMPTZ)
ORDER BY a.customer_id,version_a,version_b;
~~~

Expected two overlaps:
- C03 between DV04 and DV05 from **2026-11-01** to infinity.
- C07 between DV08 and DV09 from **2026-10-01** to infinity.

C02 has DV02 ending right when DV03 starts (half-open), **which is not an overlap**.

### 13.2. Why Not Fix Overlaps Using ROW_NUMBER?

If C03 has two concurrently effective versions, code like:

~~~sql
-- Do NOT treat this as fixing the source:
SELECT *
FROM (
  SELECT
      d.*,
      ROW_NUMBER() OVER (
        PARTITION BY customer_id
        ORDER BY valid_from DESC
      ) AS rn
  FROM dqj_customer_versions AS d
) AS x
WHERE rn=1;
~~~

produces a “selected” row based on the latest valid_from, yet provides **no evidence** that the newer record was business-approved; it may be a migration bug. It also loses history if implemented without as-of logic. You need the source owner/steward to confirm precedence, perform correction, and update constraints while preserving lineage/prior versions.

### 13.3. Checking C05 Missing Reference and C09 Orphan Dimension

~~~sql
-- Orders with nonnull customer_id but no matching
-- customer record in the reference catalog.
SELECT o.order_id,o.customer_id
FROM dqj_orders AS o
WHERE o.customer_id IS NOT NULL
  AND NOT EXISTS (
    SELECT 1
    FROM dqj_customer_versions AS d
    WHERE d.customer_id=o.customer_id
  );

-- Dimension customer IDs not used by orders.
SELECT DISTINCT d.customer_id
FROM dqj_customer_versions AS d
WHERE NOT EXISTS (
    SELECT 1
    FROM dqj_orders AS o
    WHERE o.customer_id=d.customer_id
)
ORDER BY d.customer_id;
~~~

Expected:
- Order missing reference: **O1005/C05**.
- Dimension orphan/unreferenced key: **C09**.

**C09 is not automatically bad data.** A dimension record can be valid even if no order has used it yet. A coverage/active-population contract is required before attaching an orphan rule.

### 13.4. Checking NULL Join Keys

~~~sql
SELECT
    COUNT(*) AS orders_with_null_customer_key
FROM dqj_orders
WHERE customer_id IS NULL;
~~~

Expected **1: O1007**. With ordinary `=`, NULL does not match NULL. Do not replace it with `COALESCE(customer_id,'UNKNOWN')` causing different records to match: if the reference side also uses 'UNKNOWN', that can create a spurious many-to-many join. Use `IS NOT DISTINCT FROM` only when semantics genuinely treat two NULLs as a matchable key (rare for business identities).

## 14. EXISTS/Semi-Join When You Only Need to Know Whether a Reference Exists

### 14.1. EXISTS Does Not Multiply Fact Rows

If the question is only “does the customer have a valid reference row at booked_at?”:

~~~sql
SELECT
    o.order_id,
    o.customer_id,
    EXISTS (
      SELECT 1
      FROM dqj_customer_versions AS d
      WHERE d.customer_id=o.customer_id
        AND o.booked_at>=d.valid_from
        AND (
           d.valid_to IS NULL
           OR o.booked_at<d.valid_to
        )
    ) AS has_customer_asof
FROM dqj_orders AS o
ORDER BY o.order_id;
~~~

The query returns exactly 9 rows because `EXISTS` only returns true/false per order. However, **EXISTS does not detect >1 matches**. It returns TRUE even for ambiguous C03/C07, so if the contract requires 0..1, a separate cardinality count is needed.

### 14.2. NOT EXISTS Finds Missing References at the Right Grain

~~~sql
SELECT
    o.order_id,o.customer_id
FROM dqj_orders AS o
WHERE o.customer_id IS NOT NULL
  AND NOT EXISTS (
    SELECT 1
    FROM dqj_customer_versions AS d
    WHERE d.customer_id=o.customer_id
      AND o.booked_at>=d.valid_from
      AND (
         d.valid_to IS NULL
         OR o.booked_at<d.valid_to
      )
)
ORDER BY o.order_id;
~~~

Expected **O1005**. O1007 with NULL is classified separately; that is a join-key validity/completeness requirement, not to be treated as “no reference” under the same path.

### 14.3. COUNT and EXISTS Solve Different Problems

| SQL idiom | Purpose | Verifies uniqueness? |
|---|---|---|
| `EXISTS (...)` | Check whether reference has at least one row | **No** |
| `NOT EXISTS (...)` | Detect nonnull key with no match | Uniqueness not required to find missing |
| `COUNT(*)` in correlated aggregate | Number of candidate reference rows | **Can** return 0/1/>1 |
| `LEFT JOIN...COUNT(d.pk)` | Match count while keeping fact | Yes if grouped at the right grain |
| `LEFT JOIN...COUNT(*)` | Row count after LEFT JOIN | **Does not** measure matches alone |
| `INNER JOIN` | Keep only matched combinations | Can drop base rows and multiply rows |
| `DISTINCT` | Remove identical rows in projection | Does not fix root cause of fanout |

## 15. SUM(DISTINCT amount) Is Not a Protection Against Row Multiplication

If two real orders have the same amount 100, then:

~~~sql
WITH orders_demo(order_id,amount) AS (
  VALUES
    ('A'::TEXT,100::NUMERIC),
    ('B'::TEXT,100::NUMERIC)
)
SELECT
    SUM(amount) AS correct_sum,
    SUM(DISTINCT amount) AS incorrect_dedup_sum
FROM orders_demo;
~~~

Expected `correct_sum=200`, `incorrect_dedup_sum=100`. In the main fixture, amounts are intentionally distinct to make fanout easy to see; **that does not make SUM(DISTINCT amount) a valid solution**.

Deduplication at the `order_id` grain can restore the right sum if the order source has an immutable amount, but **you must prove identity, version/revision authority, and no loss of child facts**. A more auditable approach is computing order totals from the source order grain or the protected one-row-per-order view.

## 16. Do Not Mask Bugs with GROUP BY at the Wrong Grain

Example:

~~~sql
-- This result is often misleading:
SELECT
    o.customer_id,
    SUM(o.order_amount) AS revenue
FROM dqj_orders AS o
LEFT JOIN dqj_customer_versions AS d
  ON d.customer_id=o.customer_id
GROUP BY o.customer_id;
~~~

For C02/C03/C07, order_amount is summed again for each version even though the grouped output has only one row/customer. A **small report row count** does not mean revenue is right.

Similarly, grouping by `segment` after a JOIN can place the same order into **two segments** when the dimension overlaps. When using segment as a reporting dimension:
- Group only **MATCHED_UNIQUE** with verified segments;
- record AMBIGUOUS/UNKNOWN separately;
- or HOLD publication until source correction;
- explicitly store excluded/held counts and amounts, never claiming subtotals equal the full population total.

## 17. Reconciliation Rules and Critical Data

### 17.1. Three Separate Gates

1. **Fact grain preservation:** are order count and amount preserved after processing?
2. **Reference cardinality:** does every order requiring a customer reference have exactly one effective version?
3. **Financial/payment reconciliation:** do payment facts match status, source coverage, currency, and business policy?

All three are independent controls. If gate1 PASSes while gate2 FAILs, **do not publish the segment breakdown as accurate**.

### 17.2. Clear Three-Metric Status Query

~~~sql
WITH base AS (
   SELECT COUNT(*) AS n,SUM(order_amount) AS amt
   FROM dqj_orders
), protected AS (
   SELECT COUNT(*) AS n,SUM(order_amount) AS amt
   FROM dqj_protected_orders
), reference AS (
   SELECT
       COUNT(*) FILTER (
         WHERE reference_status='MATCHED_UNIQUE'
       ) AS unique_matched,
       COUNT(*) FILTER (
         WHERE reference_status='AMBIGUOUS'
       ) AS ambiguous,
       COUNT(*) FILTER (
         WHERE reference_status='NO_REFERENCE'
       ) AS missing_reference,
       COUNT(*) FILTER (
         WHERE reference_status='NULL_KEY'
       ) AS null_key
   FROM dqj_protected_orders
)
SELECT
    CASE WHEN b.n=p.n AND b.amt=p.amt
      THEN 'PASS' ELSE 'FAIL' END AS fact_grain_check,
    CASE WHEN r.ambiguous=0
       AND r.missing_reference=0
       AND r.null_key=0
      THEN 'PASS' ELSE 'FAIL' END AS reference_quality_check,
    r.*
FROM base AS b
CROSS JOIN protected AS p
CROSS JOIN reference AS r;
~~~

Expected:
- `fact_grain_check=PASS`.
- `reference_quality_check=FAIL`.
- `unique_matched=5, ambiguous=2, missing_reference=1, null_key=1`.

A financial CDE publication may use a hard gate and block the entire output; an operational report may allow marking “under review” if a risk-acceptance policy with owner/TTL is in place, but **must not override the quality metric** to PASS.

### 17.3. Why Is COUNT(DISTINCT order_id) Not Enough for Gate 1?

In the raw double join:
- `COUNT(DISTINCT order_id)=9`, matching the source.
- `COUNT(*)=17`, differing from the source.
- `SUM(order_amount)=2240`, differing from 1220.

For gate1 to be reliable, compare:
- Source and output key sets;
- per-order multiplicity;
- additive measures;
- source snapshot/version;
- denominators after eligibility filtering.

A dataset with 9 rows/9 unique IDs **can still** have wrong amounts or wrong segments even when fanout is gone.

## 18. Data Quality Dimensions Impacted by JOINs

| DATA_QUALITY Dimension | Typical JOIN Issue | Evidence/Rule |
|---|---|---|
| **Completeness** | INNER JOIN drops orders without a reference; LEFT JOIN turned into inner by WHERE filter | Input vs output key coverage, missing IDs |
| **Validity** | NULL, malformed, wrong type/format join key; invalid SCD effective range | NULL rate, type/contract check |
| **Accuracy** | SUM order/payment inflated by row multiplication; wrong customer version chosen | Baseline monetary reconciliation and reference source |
| **Consistency** | Customer segment has two concurrent values; conflicting state/history | Active-version count, cross-source invariants |
| **Uniqueness** | One order_id appears multiple times at the output grain | Multiplicity per order >1 |
| **Timeliness** | JOIN waits on late reference, snapshot not FINAL, or wrong as-of clock | Event/ingest/availability lag, watermark/cutoff |

**Do not conflate:** duplicate order rows in the output do not prove the source order table has business-key duplicates; the cause may be the reference table, missing SQL predicates, or joining valid 1:N payments.

### 18.1. Manifest and Cutoff Are Part of the Problem

If `customer_versions` has only been partially received when the query runs, C05 may be temporarily unfound yet arrive after the watermark; distinguish:
- **Confirmed NOT_FOUND** after the source manifest is FINAL;
- **REFERENCE_UNAVAILABLE/NOT_FINAL** when source completeness is not yet established;
- **AMBIGUOUS** due to genuinely two active versions;
- **NULL_KEY** due to the fact source lacking customer ID per contract.

A dashboard should not label every LEFT JOIN NULL as “customer does not exist” when evidence is insufficient.

### 18.2. Reconciling Monetary Totals by Currency and Revision

In production, monetary totals require:
- Same currency/unit; do not arbitrarily SUM VND and USD;
- Same event/source/correction revision, avoiding duplicate event replay;
- Same transaction status and inclusion/exclusion rules;
- Synchronized as-of source/reference snapshots;
- Preventing ambiguous segments from double-counting revenue;
- Separating expected net sales, captured payments, refunds, and chargebacks;
- Using `NUMERIC/DECIMAL` or `BigDecimal`, never arbitrary floating-point equality checks.

## 19. Evidence Ledger and Handling JOIN Errors

### 19.1. Fields to Record Per Run

A fanout incident should record:

~~~yaml
incident_id: DQ-JOIN-ORDERS-20261209
dataset_id: orders_core
source_snapshot_id: synthetic-orders-v1
customer_snapshot_id: synthetic-customer-versions-v1
payment_snapshot_id: synthetic-payments-v1
rule_version: dq-join-v1
expected_output_grain: order_id
source_rows: 9
raw_customer_join_rows: 12
asof_customer_join_rows: 11
raw_double_join_rows: 17
protected_rows: 9
source_order_amount: "1220.00"
raw_customer_join_amount: "1660.00"
raw_double_join_amount: "2240.00"
protected_order_amount: "1220.00"
reference_status:
  matched_unique: 5
  ambiguous: 2
  no_reference: 1
  null_key: 1
affected_orders:
  - O1002
  - O1003
  - O1008
evidence:
  synthetic_data: true
  source_overlap_keys: [C03, C07]
  historical_but_not_active_duplicate: [C02]
publication_decision: REQUIRES_REFERENCE_REVIEW
~~~

This is a **synthetic template**. Do not use `affected_orders` from raw fanout to stand in for all affected keys of a reference-quality incident: O1005/O1007 have missing/null references yet do not produce fanout.

### 19.2. Recommended Reason Codes

- `JOIN_FANOUT_UNEXPECTED`: output multiplicity > expected max per grain.
- `JOIN_FANOUT_EXPECTED_DETAIL_GRAIN`: valid fanout that must be consumed at the proper grain.
- `REFERENCE_VERSION_OVERLAP`: >1 versions match as-of.
- `REFERENCE_NOT_FOUND_FINAL`: 0 matches after source FINAL.
- `JOIN_KEY_NULL`: fact key is NULL per contract.
- `JOIN_PREDICATE_INCOMPLETE`: missing key/temporal/source constraints.
- `MEASURE_DOUBLE_COUNT_RISK`: additive fact measure repeated across joins.
- `REFERENCE_PENDING`: insufficient evidence/cutoff not yet reached.
- `JOIN_EVALUATOR_ERROR`: SQL job timeout/OOM, do not infer source PASS.
- `JOIN_REPLAY_CONFLICT`: same event identity with different payload.

### 19.3. Separating SQL Bugs from Reference Errors

Not every join multiplication is caused by a “broken customer table”:
- O1002: **valid historical source**, query lacked as-of.
- O1003/O1008: **reference currently overlaps** (needs verification/correction).
- O1001: two real payments, **1:N expected**, but an order-level report summed incorrectly.
- O1005: missing reference for key C05, unrelated to multiplicity.
- O1007: NULL customer_id, requiring applicability and input validity checks.

Investigation must capture sufficient evidence to route to the right owner: SQL pipeline owner, customer source/steward, payment owner, or business approver.

## 20. Java 17: Independently Computing Multiplicity to Reconcile Against SQL

### 20.1. Purpose

The Java exercise uses the **exact same 9 orders, 11 customer versions, and 11 payments** taken from the PostgreSQL `INSERT` statements. A pure Java 17 program computes:

- Reference match counts per order on raw keys and as-of.
- Simulated LEFT JOIN output row counts for each join.
- Multiplied `order_amount` totals.
- Multiplied `paid_amount` total and true payment total.
- Reference statuses `MATCHED_UNIQUE/AMBIGUOUS/NO_REFERENCE/NULL_KEY`.
- Assertions: 9 → 12 → 11 → 17 → 9; 1220 → 1660/1460/2240/1220; payment 1100 vs 1540.
- Negative tests for DISTINCT amount, SCD2 overlap, legitimate 1:N payments, and NULL key.

The code does not connect to a database to avoid confusing **algorithmic verification on the fixture** with production system validation. The Java and SQL datasets share identical identities, timestamps, ordering, and amounts, without using floating-point for amounts.

### 20.2. Standalone Java 17 Code

~~~java
import java.math.BigDecimal;
import java.time.Instant;
import java.util.ArrayList;
import java.util.Comparator;
import java.util.HashMap;
import java.util.HashSet;
import java.util.List;
import java.util.Map;
import java.util.Set;

public final class JoinFanoutReconciliation {
    static final Instant AT =
        Instant.parse("2026-12-09T12:00:00Z");

    record Order(
        String id,String customerId,
        BigDecimal amount,Instant bookedAt
    ) {}

    record Version(
        String id,String customerId,
        Instant validFrom,Instant validTo,
        String segment,String source
    ) {
        boolean effectiveFor(Order o) {
            return customerId.equals(o.customerId())
                && !o.bookedAt().isBefore(validFrom)
                && (validTo==null
                    || o.bookedAt().isBefore(validTo));
        }
    }

    record Payment(
        String id,String orderId,BigDecimal paidAmount
    ) {}

    record Report(
        String orderId,
        String customerId,
        BigDecimal orderAmount,
        int rawMatches,
        int asOfMatches,
        int paymentCount,
        BigDecimal paymentTotal,
        String referenceStatus,
        String selectedSegment
    ) {
        int rawLeftRows() {
            return Math.max(1,rawMatches);
        }

        int asOfLeftRows() {
            return Math.max(1,asOfMatches);
        }

        int paymentLeftRows() {
            return Math.max(1,paymentCount);
        }

        int doubleJoinRows() {
            return rawLeftRows()*paymentLeftRows();
        }
    }

    static Instant u(String isoTime) {
        return isoTime==null
            ?null:Instant.parse(isoTime);
    }

    static BigDecimal amount(long value) {
        return BigDecimal.valueOf(value);
    }

    static void check(boolean pass,String reason) {
        if (!pass) throw new IllegalStateException(reason);
    }

    static void checkMoney(
        BigDecimal actual,long expected,String reason
    ) {
        check(actual.compareTo(amount(expected))==0,
            reason+": "+actual);
    }

    static List<Order> orders() {
        return List.of(
            new Order("O1001","C01",new BigDecimal("100"),AT),
            new Order("O1002","C02",new BigDecimal("200"),AT),
            new Order("O1003","C03",new BigDecimal("150"),AT),
            new Order("O1004","C04",new BigDecimal("300"),AT),
            new Order("O1005","C05",new BigDecimal("120"),AT),
            new Order("O1006","C06",new BigDecimal("80"),AT),
            new Order("O1007",null,new BigDecimal("70"),AT),
            new Order("O1008","C07",new BigDecimal("90"),AT),
            new Order("O1009","C08",new BigDecimal("110"),AT)
        );
    }

    static List<Version> versions() {
        return List.of(
            new Version("DV01","C01",u("2026-01-01T00:00:00Z"),null,"RETAIL","crm"),
            new Version("DV02","C02",u("2026-01-01T00:00:00Z"),u("2026-07-01T00:00:00Z"),"SMB","crm"),
            new Version("DV03","C02",u("2026-07-01T00:00:00Z"),null,"ENTERPRISE","crm"),
            new Version("DV04","C03",u("2026-01-01T00:00:00Z"),null,"RETAIL","crm"),
            new Version("DV05","C03",u("2026-11-01T00:00:00Z"),null,"VIP","migration"),
            new Version("DV06","C04",u("2026-01-01T00:00:00Z"),null,"RETAIL","crm"),
            new Version("DV07","C06",u("2026-01-01T00:00:00Z"),null,"RETAIL","crm"),
            new Version("DV08","C07",u("2026-01-01T00:00:00Z"),null,"RETAIL","crm"),
            new Version("DV09","C07",u("2026-10-01T00:00:00Z"),null,"LOYAL","migration"),
            new Version("DV10","C08",u("2026-01-01T00:00:00Z"),null,"SMB","crm"),
            new Version("DV11","C09",u("2026-01-01T00:00:00Z"),null,"ORPHAN","crm")
        );
    }

    static List<Payment> payments() {
        return List.of(
            new Payment("P01","O1001",new BigDecimal("20")),
            new Payment("P02","O1001",new BigDecimal("80")),
            new Payment("P03","O1002",new BigDecimal("200")),
            new Payment("P04","O1003",new BigDecimal("100")),
            new Payment("P05","O1003",new BigDecimal("50")),
            new Payment("P06","O1004",new BigDecimal("300")),
            new Payment("P07","O1006",new BigDecimal("80")),
            new Payment("P08","O1007",new BigDecimal("70")),
            new Payment("P09","O1008",new BigDecimal("40")),
            new Payment("P10","O1008",new BigDecimal("50")),
            new Payment("P11","O1009",new BigDecimal("110"))
        );
    }

    static List<Report> evaluate(
        List<Order> orders,
        List<Version> versions,
        List<Payment> payments
    ) {
        Set<String> uniqueOrderIds=new HashSet<>();
        Set<String> uniqueVersionIds=new HashSet<>();
        Set<String> uniquePaymentIds=new HashSet<>();

        for (Order o:orders) {
            check(uniqueOrderIds.add(o.id()),
                "Duplicate fact PK "+o.id());
            check(o.amount().signum()>=0,
                "Invalid monetary input "+o.id());
        }
        for (Version v:versions) {
            check(uniqueVersionIds.add(v.id()),
                "Duplicate version PK "+v.id());
            check(v.validTo()==null
                || v.validTo().isAfter(v.validFrom()),
                "Invalid SCD interval "+v.id());
        }
        for (Payment p:payments) {
            check(uniquePaymentIds.add(p.id()),
                "Duplicate payment PK "+p.id());
            check(uniqueOrderIds.contains(p.orderId()),
                "Orphan payment "+p.id());
        }

        List<Report> output=new ArrayList<>();
        for (Order o:orders) {
            List<Version> raw=new ArrayList<>();
            List<Version> asOf=new ArrayList<>();
            for (Version v:versions) {
                if (o.customerId()!=null
                    && v.customerId().equals(o.customerId())) {
                    raw.add(v);
                    if (v.effectiveFor(o)) asOf.add(v);
                }
            }

            int nPayments=0;
            BigDecimal totalPaid=BigDecimal.ZERO;
            for (Payment p:payments) {
                if (p.orderId().equals(o.id())) {
                    nPayments++;
                    totalPaid=totalPaid.add(
                        p.paidAmount());
                }
            }

            String status;
            if (o.customerId()==null) {
                status="NULL_KEY";
            } else if (asOf.isEmpty()) {
                status="NO_REFERENCE";
            } else if (asOf.size()==1) {
                status="MATCHED_UNIQUE";
            } else {
                status="AMBIGUOUS";
            }

            String segment=asOf.size()==1
                ?asOf.get(0).segment():null;

            output.add(new Report(
                o.id(),o.customerId(),o.amount(),
                raw.size(),asOf.size(),nPayments,
                totalPaid,status,segment));
        }
        return List.copyOf(output);
    }

    static BigDecimal sumOrders(
        List<Report> reports,
        java.util.function.ToIntFunction<Report> times
    ) {
        BigDecimal sum=BigDecimal.ZERO;
        for (Report r:reports) {
            sum=sum.add(r.orderAmount().multiply(
                amount(times.applyAsInt(r))));
        }
        return sum;
    }

    static BigDecimal sumPayments(
        List<Report> reports,
        java.util.function.ToIntFunction<Report> times
    ) {
        BigDecimal sum=BigDecimal.ZERO;
        for (Report r:reports) {
            sum=sum.add(r.paymentTotal().multiply(
                amount(times.applyAsInt(r))));
        }
        return sum;
    }

    static int countRows(
        List<Report> reports,
        java.util.function.ToIntFunction<Report> times
    ) {
        int n=0;
        for (Report r:reports) {
            n=Math.addExact(n,times.applyAsInt(r));
        }
        return n;
    }

    static Report get(
        List<Report> reports,String orderId
    ) {
        return reports.stream()
            .filter(r -> r.orderId().equals(orderId))
            .findFirst().orElseThrow();
    }

    static void golden(
        List<Order> orders,
        List<Version> versions,
        List<Payment> payments,
        List<Report> rows
    ) {
        check(orders.size()==9,"Need 9 orders");
        check(versions.size()==11,"Need 11 customer versions");
        check(payments.size()==11,"Need 11 payment records");
        check(rows.size()==9,"One report row per order");

        check(countRows(rows,r -> 1)==9,
            "Base rows");
        check(countRows(rows,Report::rawLeftRows)==12,
            "Customer raw join should produce 12");
        check(countRows(rows,Report::asOfLeftRows)==11,
            "Customer as-of should produce 11");
        check(countRows(rows,Report::paymentLeftRows)==12,
            "Payment alone LEFT join should produce 12");
        check(countRows(rows,Report::doubleJoinRows)==17,
            "Raw customer and payments produce 17");

        checkMoney(sumOrders(rows,r -> 1),1220,
            "Order source amount");
        checkMoney(sumOrders(rows,Report::rawLeftRows),
            1660,"Order duplicated by raw customer JOIN");
        checkMoney(sumOrders(rows,Report::asOfLeftRows),
            1460,"Order duplicated by overlapping as-of");
        checkMoney(sumOrders(rows,Report::paymentLeftRows),
            1560,"Order repeated by real payment 1:N");
        checkMoney(sumOrders(rows,Report::doubleJoinRows),
            2240,"Double JOIN amount fanout");

        checkMoney(sumPayments(rows,r -> 1),1100,
            "Payment source total");
        checkMoney(sumPayments(rows,Report::rawLeftRows),
            1540,"Payment duplicated by reference fanout");
        check(countRows(rows,Report::paymentCount)==11,
            "Unique source payment count");
        check(
            countRows(rows,r ->
                r.paymentCount()*r.rawLeftRows())==16,
            "Payment occurrences after double JOIN");

        Map<String,Integer> expectedAsOf=Map.of(
            "O1001",1,"O1002",1,"O1003",2,
            "O1004",1,"O1005",0,"O1006",1,
            "O1007",0,"O1008",2,"O1009",1);
        for (Report r:rows) {
            check(r.asOfMatches()==expectedAsOf.get(
                r.orderId()),"As-of count: "+r.orderId());
        }

        check(get(rows,"O1002").rawMatches()==2
              && get(rows,"O1002").asOfMatches()==1,
              "C02 historical versions not treated correctly");
        check(get(rows,"O1003").asOfMatches()==2
              && get(rows,"O1008").asOfMatches()==2,
              "C03/C07 active overlap lost");
        check(get(rows,"O1003").selectedSegment()==null
              && get(rows,"O1008").selectedSegment()==null,
              "Ambiguous reference must not get chosen segment");
        check(get(rows,"O1002").selectedSegment()
              .equals("ENTERPRISE"),
              "Correct time-scoped C02 segment");

        Map<String,Integer> byStatus=new HashMap<>();
        BigDecimal eligibleAmount=BigDecimal.ZERO;
        for (Report r:rows) {
            byStatus.merge(r.referenceStatus(),1,Integer::sum);
            if (r.referenceStatus().equals("MATCHED_UNIQUE")) {
                eligibleAmount=eligibleAmount.add(
                    r.orderAmount());
            }
        }
        check(byStatus.get("MATCHED_UNIQUE")==5
              && byStatus.get("AMBIGUOUS")==2
              && byStatus.get("NO_REFERENCE")==1
              && byStatus.get("NULL_KEY")==1,
              "Reference statuses mismatch");
        checkMoney(eligibleAmount,790,
            "Unique matched subtotal is not all revenue");

        // DISTINCT monetary value is not DISTINCT source identity.
        BigDecimal twoSameAmounts=amount(100).add(amount(100));
        Set<BigDecimal> onlyValues=Set.of(amount(100));
        BigDecimal wrongDistinctValueSum=
            onlyValues.stream().reduce(
                BigDecimal.ZERO,BigDecimal::add);
        checkMoney(twoSameAmounts,200,"Two real orders");
        checkMoney(wrongDistinctValueSum,100,
            "SUM DISTINCT removes a legitimate equal amount");

        // No version decision should be made on ambiguous keys.
        check(rows.stream().filter(
            r -> r.referenceStatus().equals("AMBIGUOUS")
        ).allMatch(r -> r.selectedSegment()==null),
            "Fail closed on ambiguous SCD2");
    }

    public static void main(String[] args) {
        List<Order> orders=orders();
        List<Version> versions=versions();
        List<Payment> payments=payments();
        List<Report> result=evaluate(
            orders,versions,payments);
        golden(orders,versions,payments,result);

        System.out.println(
            "base=9 raw_customer=12 asof_customer=11 "
            +"raw_customer_payment=17 protected=9");
        System.out.println(
            "order_amount: base=1220 raw=1660 "
            +"asof=1460 both=2240 protected=1220");
        System.out.println(
            "payment_amount: source=1100 "
            +"raw_join=1540");
        System.out.println(
            "reference: unique=5 ambiguous=2 "
            +"no_reference=1 null_key=1");
        System.out.println("Golden checks PASS");
    }
}
~~~

### 20.3. Expected output

~~~text
base=9 raw_customer=12 asof_customer=11 raw_customer_payment=17 protected=9
order_amount: base=1220 raw=1660 asof=1460 both=2240 protected=1220
payment_amount: source=1100 raw_join=1540
reference: unique=5 ambiguous=2 no_reference=1 null_key=1
Golden checks PASS
~~~

The results are **expected values from the fixture**; during content authoring, `javac`, PostgreSQL, and STEP 6 academic QA were not compiled/executed. This pedagogical Java audit only demonstrates cardinality reasoning on the sample dataset; production requires running real tests, reconciling snapshots/rules/sources/cutoffs, and verifying business policy.

### 20.4. Java and SQL Rules Must Share the Same Grain

Java uses:
- `customerId` and `bookedAt` to find **active SCD2 versions**.
- `paymentId` to preserve payment source uniqueness.
- `orderId` to group/reconcile facts.
- `BigDecimal` to sum amounts.
- `NULL_KEY` distinct from `NO_REFERENCE`.
- `AMBIGUOUS` without choosing a segment.

Do not use a `trim()`-normalized string as a JOIN key unless the contract allows normalization; do not assume different keys belong to the same customer merely because their display text looks similar. Business-key normalization is its own data-governance initiative with lineage and approval.

## 21. JOIN Performance and the Cost of Fanout Diagnostics

### 21.1. The SQL Optimizer Chooses a Plan by Statistics, Not Desired Grain

A multiplying JOIN can cause:
- Sort/hash aggregates to receive far more intermediate data than the desired 9-row output.
- TEMP files to grow, pushing up `work_mem` per operator/worker.
- Increased network transfer and Java object hydration.
- Higher query p95 latency, CPU usage, and downstream warehouse scans.
- Wrong aggregated summary tables, even though the planner executed completely valid syntax.

Valid 1:N data can also increase row counts; **performance metrics alone are insufficient to mark DQ FAIL** when the output grain changes per contract. Conversely, a JOIN with correct cardinality but a wrong filter can shrink rows and cause missing data.

### 21.2. Inspect EXPLAIN on the Fixture, Then Load-Test Representative Data

~~~sql
EXPLAIN (ANALYZE, BUFFERS, SETTINGS)
SELECT
    o.order_id,o.order_amount,
    d.customer_version_id,p.payment_id
FROM dqj_orders AS o
LEFT JOIN dqj_customer_versions AS d
  ON d.customer_id=o.customer_id
LEFT JOIN dqj_payments AS p
  ON p.order_id=o.order_id;
~~~

Monitor:
- **Estimated rows vs actual rows** at each JOIN node.
- Hash Join/Merge Join/Nested Loop and data shuffling.
- Sort methods, peak operator memory, hash buckets/batches.
- TEMP disk spill and buffer reads/writes.
- Join key statistics: NDV, null fraction, skew, histogram.
- `customer_id` and version intervals lacking an as-of uniqueness constraint.
- Active partitions, materialization, limit/pushdown semantics.
- Concurrent workers and memory budget, not just a single query running in isolation.

With the 9-order fixture, the planner may not spill at all. **Do not infer** from a small result that the production JOIN carries no memory or latency risk.

### 21.3. Indexes Speed Up Lookups, Not Broken Data

Illustrative example only:

~~~sql
CREATE INDEX dqj_customer_lookup_idx
  ON dqj_customer_versions(customer_id,valid_from);

CREATE INDEX dqj_payment_order_idx
  ON dqj_payments(order_id);
~~~

Indexes can reduce lookup/sort cost, but:
- A `customer_id` with two active versions still returns two rows.
- 1:N payments still have two legitimate rows.
- An index on `customer_id` alone does not prove “one current row/customer”.
- If SCD2 no-overlap is required, consider an exclusion constraint on the range and customer key along with transaction authorization. PostgreSQL requires properly governed extensions/DDL (for example, `btree_gist` for text equality with GiST).
- At large scale, pre-aggregating payments at the right grain can save much more than optimizing SELECT DISTINCT after a JOIN.

### 21.4. Avoid Diagnosing JOINs by Building a Huge Error Table in RAM

At scales of hundreds of millions of records:
- Use per-key/partition window aggregation with bounded chunks or a state store.
- Collect only **top-K samples** of high-fanout keys for investigation, with redaction.
- Numeric reconciliation must run over the entire eligible population, **not** just a sample.
- Persist the summary/evidence ledger alongside source snapshot/manifest/rule versions.
- If metric materialization hits a timeout/OOM, record **ERROR_EVALUATING** rather than defaulting to PASS.
- For extreme cardinality, use incremental aggregation, external sort/hash spill, or partitioned staging instead of holding all post-JOIN rows in application memory.

## 22. Monitoring Fanout Over Time and Defining Alerts

### 22.1. Recommended Metrics

| SLI | Grain/Definition | Usage |
|---|---|---|
| `join_input_rows` | Dataset/partition/window | Base denominator |
| `join_output_rows` | Dataset/query-version/window | Output size |
| `join_fanout_factor` | Output/input when input>0 | Alert on abnormal growth |
| `joined_distinct_fact_keys` | Fact business grain | Detect missing keys |
| `duplicated_fact_key_count` | Keys with multiplicity>1 | Protect one-row-per-order |
| `max_rows_per_fact_key` | Source/window | Skew/hot keys |
| `order_amount_delta` | Currency/cohort/window | Monetary reconciliation |
| `payment_amount_delta` | Payment source grain | Detect child fact multiplication |
| `asof_multi_match_count` | Orders with >1 active version | SCD overlap |
| `no_reference_count` | Nonnull customer_id with 0 match | Reference completeness |
| `null_join_key_count` | Orders with NULL customer_id | Validity/completeness |
| `reference_snapshot_final_coverage` | Evaluated/expected snapshots | UNKNOWN vs PASS |
| `join_evaluation_error_count` | Run/worker | DQ monitor failures |
| `spill_bytes, peak_work_mem` | Query/operator | Resource health |
| `join_rule_version` | Named policy/config | Reproducibility |

Do not attach `order_id, customer_id, raw payload` as metric labels at large scale: high-cardinality explosion and PII risk. Use bounded diagnostic samples with access-controlled source pointers.

### 22.2. Hard Gates and Alert Thresholds

**Illustrative** policy examples:
- For a table expected to be one-row-per-order, **any** multiplicity>1 is a FAIL rule for output grain.
- For a financial CDE, `SUM(order_amount)` after the protected join must **equal** the source amount on the same snapshot/currency/eligible scope.
- `asof_multi_match_count>0` disqualifies the segment breakdown from publication.
- Null customer IDs may fail if the field is required; if optional, apply a contract-aligned NOT_APPLICABLE rule.
- Join engine/manifest error → **UNKNOWN/ERROR_EVALUATING**, never treated as 0 fanout.

A fanout alert increasing 0→5% over a window can trigger investigation; however, never use a “5% acceptable row multiplication” threshold for a monetary hard gate when policy requires 0. Rule SLOs, hard gates, and business remediation must all be versioned.

### 22.3. Data Products Should Show Two States

A dashboard displays:
- **Fact rows preserved: PASS** (9 rows, amount 1,220).
- **Reference temporal cardinality: FAIL** (C03/C07 overlap).
- **Reference coverage: NEED_REVIEW** (C05 no ref, O1007 null key).
- **Payment grain reconciliation: PASS** (11 payment IDs, paid amount 1,100), provided the payments source is FINAL.
- **Publication: BLOCKED/UNDER_REVIEW** depending on contractual CDE policies.

Do not display “DQ 100% because protected join has exactly 9 rows” while other rules remain FAIL/UNKNOWN.

## 23. Investigation Runbook When a JOIN Unexpectedly Increases Row Count

### 23.1. Initial Symptoms

Common indicators include:
- Row count on a staging table grows much higher than the upstream source count.
- Total `order_amount`/quantity increases after JOIN while the number of distinct orders stays unchanged.
- Accuracy/reference metrics show mismatches or a single customer appears in multiple segments.
- JOIN query suddenly slows down, hash table/sort spill rises, memory pressure or DB temp files spike.
- Segment revenue report sums to **more than** total source revenue.
- A worker after retry/backfill yields different results from the initial run.

Do not lump everything under a single “duplicate data” label: identify the **grain** first, then locate the **first JOIN node** that introduces unauthorized multiplicity.

### 23.2. 15-Step Investigation Procedure

1. **Record** the incident/run ID, affected dataset/consumer, severity, and responsible owner.
2. **Pin the evidence**: source snapshot/cutoff, rule implementation version, query text/hash, plan, and execution time.
3. **Write down the grain contract:** is the source one row/order, detail, or revision? Is the output expected to be one row/order or per payment row?
4. **Capture the baseline:** `COUNT(*)`, `COUNT(DISTINCT fact_id)`, sum of additive measures **before JOIN**; check currency, eligibility, and NULLs.
5. **Measure every JOIN stage**, not just the pipeline end; which stage first changes multiplicity?
6. **Group per fact key** and detect missing/over-multiplied IDs; do not rely on overall ratios.
7. **Count right-side matches** using the full key, including tenant/source/validity interval.
8. **Separate expected 1:N** from unexpected fanout; payments may be valid whereas active customer versions must not exceed 1.
9. **Check SCD2 as-of and overlaps** at order event/booking time, not just the latest dimension row.
10. **Check null keys/unmatched rows** and whether `WHERE` filters turned a LEFT JOIN into row loss.
11. **Verify monetary conservation** for order amount from order grain and payment amount from payment grain.
12. **Build protected output** via child pre-aggregation, verified 0/1 reference cardinality, and explicit error statuses.
13. **Reconcile again** per-key, totals, SCD ambiguity, and publication rules; never pick an unapproved version automatically.
14. **Remediate** the join predicate, uniqueness constraint, source overlap, watermark/correction, and SQL code with change approval.
15. **Close** after rerunning on versioned source snapshots, verifying clean alerts, obtaining owner/steward confirmation, and issuing downstream restatements if erroneous data was previously published.

### 23.3. Who Owns Which Part?

| Symptom | Primary Remediation Owner | Collaborating Teams |
|---|---|---|
| JOIN missing as-of predicate | SQL/data pipeline owner | Data steward, QA |
| C03/C07 overlapping active versions | Customer source owner | Steward/CRM governance |
| SUM order_amount after joining payments | BI/analytics engineer | Finance data owner |
| C05 missing reference | Customer/source catalog owner | Order owner |
| O1007 customer_id NULL | Order producer owner | Business rule owner |
| C09 unreferenced dimension | Reference steward assessing applicability | Source/consumer |
| Snapshot/pipeline not yet FINAL | Platform/SRE + manifest owner | DQ evaluator |
| Fixing historical reports | Consumer/finance business owner | Steward, audit |

**C09 is not automatically an issue**: an unused reference key can be completely legitimate. A rule contract is required before opening an incident.

### 23.4. When Should Publication Be HELD?

A policy example:
- Order-level amount not conserved → **BLOCKED** for financial CDEs.
- Reference as-of has >1 active version → **HOLD** segment breakdown, regardless of whether the overall row count recovered.
- Reference catalog not yet FINAL → **UNKNOWN/HOLD** instead of marking confirmed NO_REFERENCE.
- Query evaluator fails/OOMs → **ERROR_EVALUATING**, never assume fanout=0.
- Consumer uses a detail table yet reports total order_amount → fix the metric grain; do not “clean out” valid payment rows just to make the output look neat.
- Missing customer key may be acceptable for certain use cases per policy, but must clearly separate NOT_APPLICABLE/FAIL and never masquerade as MATCHED_UNIQUE.

## 24. SQL Implementation Mistakes to Avoid

| Anti-pattern | Why It Is Wrong | Correct Approach |
|---|---|---|
| JOIN SCD2 customer only on customer_id | Historical versions create multiple matches | As-of half-open interval |
| As-of still yields 2 active rows and code picks latest | Hides source overlap/ambiguity | Cardinality=0/1/>1 + review |
| Join 1:N payments then SUM order_amount | Order amount gets multiplied | Pre-aggregate child by order_id |
| Join two children without pre-aggregation | m×n per order | Separate child summaries |
| Treat every output with more rows as bad data | Detail grain is valid | Define expected output grain |
| Treat COUNT(DISTINCT order_id) as sufficient | Misses 9 IDs spread across 17 rows | Per-key multiplicity and sums |
| Treat COUNT(*) after LEFT JOIN as match count | Unmatched rows are still counted | COUNT(non-null right PK) |
| Put reference-side as-of filter in WHERE | Turns LEFT into inner | Predicate in ON |
| SELECT DISTINCT * to “deduplicate” | Can retain multiple rows or lose detail | Fix JOIN/policy |
| SUM(DISTINCT order_amount) | Two orders with equal amounts get collapsed | SUM at order grain |
| Group by customer and think fanout disappeared | Amount was already multiplied before GROUP | Reconcile before GROUP |
| ROW_NUMBER=1 picks an arbitrary reference version | Loses conflict evidence | Fail closed on >1 valid row |
| MIN(segment) when count>1 | Picks smallest string without authority | NULL segment + AMBIGUOUS |
| COALESCE(NULL customer_id,'UNKNOWN') | Merges distinct unmatched business keys | Separate NULL rule |
| Use IS NOT DISTINCT FROM on unverified business key | NULL-NULL becomes a false match | Use only when contract permits |
| JOIN missing tenant_id/source_system | Cross-tenant fanout | Composite business identity |
| JOIN time by date only, dropping timezone | Shifts effective intervals | TIMESTAMPTZ + UTC/cutoff |
| Use `BETWEEN from AND to` for SCD2 | Both bounds closed, overlaps at version boundary | [from,to) |
| Treat valid_to NULL as an invalid version | Drops open-ended valid SCD rows | Proper open-ended interval |
| Create unique index on customer_id in SCD2 | Blocks valid historical versions | Temporal no-overlap constraint |
| Add indexes only to reduce fanout | Indexes speed queries, do not change cardinality | Data rules and JOIN predicates |
| Declare FK and assume one-to-one output | FK does not restrict 1:N child rows | Explicit uniqueness contract |
| Compare order/payment sums while ignoring transaction status | Valid partial/unpaid looks wrong | Separate payment business reconciliation |
| SUM USD and VND in the same metric | Breaks accuracy | Currency/unit cohorts |
| Source snapshot changes between baseline and JOIN | Compares two different populations | Same MVCC/cutoff/version |
| Run tests only on 9 happy-path rows | Fails to catch skew at scale | Negative tests + load |
| Use raw event ID as a metric label | High cardinality/PII leak | Low-cardinality aggregates |
| Silence fanout alarms by raising thresholds | Masks CDE issues | Versioned risk policy |
| Treat reference timeout as NOT_FOUND | Blames the data wrongly | NOT_FINAL/ERROR/UNKNOWN |
| Delete bad rows then report reconciliation PASS | Hides numerator and affected amount | Audited hold/quarantine |
| Use 5 unique-matched orders as total revenue | Omits 4 unresolved orders | State scope and excluded totals |
| Corrections overwrite raw/SCD history | Cannot reproduce historical decisions | Revisions, restatements, lineage |
| ALTER reference table without owner verification | Changes business truth without authority | Steward/source correction |
| Benchmark only elapsed time | Fanout can be fast yet wrong | Correctness + performance gates |

These anti-patterns all stem from **the data, the query, or the metric definition**; there is no single universal SQL “anti-multiplication” trick that fits every situation.

### 24.1. When customer_id Alone Is Not Sufficient Identity

A multi-tenant system may reuse the same `customer_id` across different tenants. The true key may be:

~~~sql
-- Illustrative pattern for a schema with tenant_id:
SELECT
    o.order_id,d.customer_version_id
FROM orders_with_tenant AS o
LEFT JOIN customer_versions_with_tenant AS d
  ON d.tenant_id=o.tenant_id
 AND d.customer_id=o.customer_id
 AND o.booked_at>=d.valid_from
 AND (
      d.valid_to IS NULL OR o.booked_at<d.valid_to
 );
~~~

This is a **model snippet** that does not run on the fixture `TEMP TABLE`s because the fixture intentionally omits tenant_id. Purpose: teach that functional dependency cannot be assumed from the column name `customer_id` alone; business identity is a contract that may include tenant, source, region, or namespace.

### 24.2. Temporal Check Without Doubly-Closed BETWEEN

~~~sql
-- Do not use when version B starts at the exact instant A ends:
-- o.booked_at BETWEEN d.valid_from AND d.valid_to

-- Use:
-- o.booked_at >= d.valid_from
-- AND (d.valid_to IS NULL OR o.booked_at < d.valid_to)
~~~

For C02: DV02 `valid_to=2026-07-01T00:00Z`, DV03 `valid_from=2026-07-01T00:00Z`. Right at the boundary, the half-open condition selects **DV03**, not both.

## 25. Practice Exercises with Solutions

### Exercise A — How many orders and what total amount are in the source?

The `dqj_orders` fixture has 9 rows with amounts 100, 200, 150, 300, 120, 80, 70, 90, 110.

**Solution:** There are **9 distinct order_id** values, totaling:
\(100+200+150+300+120+80+70+90+110=\mathbf{1,220}\) VND. The baseline must be measured from the fact table before any JOIN.

### Exercise B — How many reference rows does the raw customer JOIN match?

O1001..O1009 have raw match counts of 1, 2, 2, 1, 0, 1, 0, 2, 1 respectively.

**Solution:** **10 reference match rows**. Two orders with 0 matches still appear under LEFT JOIN; total rows = 10+2 = **12**.

### Exercise C — Row multiplication in the initial customer LEFT JOIN

Source has 9 rows; output has 12. How many are excess?

**Solution:** **3 rows**, corresponding to O1002, O1003, and O1008 each being duplicated once. Fanout factor = 12/9 ≈ **1.333**.

### Exercise D — Total amount after the raw customer JOIN

Extra amounts come from O1002=200, O1003=150, O1008=90.

**Solution:** Extra = **440**; joined sum = 1,220+440 = **1,660 VND**. This is grain-level double counting, not evidence that actual orders grew.

### Exercise E — Does DISTINCT order_id detect fanout?

The raw JOIN outputs 12 rows, yet each order_id is still present.

**Solution:** `COUNT(DISTINCT order_id)=9`, equal to the base. Checking only DISTINCT keys **misses multiplicity**. You need `COUNT(*)`, per-key row counts, and monetary deltas.

### Exercise F — Why is C02 not a source overlap?

C02 has DV02 ending on 07/01 and DV03 starting at exactly 07/01, with the order booked on 12/09.

**Solution:** Half-open intervals do not intersect. At booking time only **DV03/ENTERPRISE** is valid; the raw JOIN multiplied because it lacked an as-of predicate, **not** because C02's SCD2 data violated validity.

### Exercise G — How many active versions does C03 have?

DV04 starts 01/01 with no end; DV05 starts 11/01 with no end.

**Solution:** On 12/09 there are **2 active versions** (RETAIL and VIP); reference status is **AMBIGUOUS**, never arbitrarily pick `MAX(valid_from)`.

### Exercise H — How many active versions does C07 have?

Both DV08 and DV09 are effective in December.

**Solution:** There are **2 active versions**; O1008=AMBIGUOUS and segment must remain NULL/held until an evidence-backed resolution exists.

### Exercise I — Row count after the as-of JOIN

As-of matches sum to 9 rows, plus 2 unmatched orders kept in the LEFT JOIN.

**Solution:** Output **11 rows**, amount = 1,220+150+90 = **1,460 VND**, still an excess of 240 caused by C03/C07.

### Exercise J — Multiple child tables producing m×n

O1003 has 2 raw customer versions and 2 payments.

**Solution:** LEFT JOINing both yields **4 rows** for O1003; `order_amount=150` is summed as **600**, an excess of **450** for that single order alone relative to the source.

### Exercise K — Total rows after the double JOIN

Per-order multiplicities are 2, 2, 4, 1, 1, 1, 1, 4, 1.

**Solution:** Total **17 rows** across 9 orders; excess **8 rows** and fanout factor 17/9 ≈ **1.889**.

### Exercise L — Total order amount after the double JOIN

Source is 1,220; naive output is 2,240.

**Solution:** \(\Delta=\mathbf{+1,020}\) VND. Do not conclude revenue increased; this is repeated measurement caused by the JOIN.

### Exercise M — Payment source differs from order amount

The payment source has 11 payments totaling 1,100; order total is 1,220. Is this always an accuracy violation?

**Solution:** **No.** O1005 has no payment (120) yet, and business policy may allow unpaid orders. Concluding an accuracy issue requires a payment-status/currency/cutoff/reference contract, not merely comparing two totals.

### Exercise N — Total payment amount after the raw double JOIN

O1002, O1003, and O1008 each have 2 raw customer versions; the payment totals of those three orders are 200, 150, 90.

**Solution:** Extra = 200+150+90 = **440**. The payment sum is inflated from **1,100** to **1,540 VND**. Some payments are counted twice due to the customer dimension.

### Exercise O — Counting payment row occurrences

The source has 11 unique payment IDs. After the double JOIN, how many nonnull payment occurrences exist?

**Solution:** **16 occurrences**, still **11 distinct payment IDs**. `COUNT(payment_id)` must be compared against `COUNT(DISTINCT payment_id)` and the source grain.

### Exercise P — Does LEFT JOIN with WHERE preserve unmatched orders?

A query places `o.booked_at>=d.valid_from` in `WHERE` on a LEFT JOIN between orders and customer.

**Solution:** **No.** When unmatched `d.*` is NULL, the predicate evaluates to UNKNOWN and `WHERE` drops the rows, losing O1005/O1007. Right-side as-of conditions belong in `ON` if the contract preserves every order.

### Exercise Q — Is a NULL join key the same as NO_REFERENCE?

O1007 has a NULL customer_id and still has a payment of 70.

**Solution:** O1007's reference status is **NULL_KEY**, not treated the same as C05 (which has nonnull C05 yet no matching reference). Its payment remains valid at the payment grain per the fixture.

### Exercise R — C05 is nonnull but has no reference

O1005 has customer_id C05; the dimension does not contain C05.

**Solution:** **NO_REFERENCE** (if the dimension snapshot is FINAL). The LEFT JOIN still keeps O1005 with order_amount 120 without dropping the source record.

### Exercise S — Is C09 an error or not?

The customer dimension contains C09, yet no order uses C09.

**Solution:** C09 is an **unreferenced reference key**, not automatically an error. It depends on the dimension coverage contract; do not flag unused keys as invalid orphans unless the business requires every customer to have an order.

### Exercise T — Distribution of reference statuses

Across the 9 orders, active version counts are 1, 1, 2, 1, 0, 1, 0, 2, 1.

**Solution:** **5 MATCHED_UNIQUE, 2 AMBIGUOUS, 1 NO_REFERENCE, 1 NULL_KEY**. The intended usage must be defined before assigning publish PASS/FAIL.

### Exercise U — Monetary subtotal of the unique-matched subset

O1001, O1002, O1004, O1006, and O1009 are unique-matched.

**Solution:** 100+200+300+80+110 = **790 VND**. This is the **subtotal of the five orders** with clean references, not total revenue across all 9 orders.

### Exercise V — Monetary total lacking reference resolution

O1003 and O1008 are ambiguous, O1005 has no reference, and O1007 has a null key.

**Solution:** Ambiguous = 150+90 = **240**; no ref = **120**; null key = **70**. Total under-review = **430**, and 790+430 = 1,220. Do not record 430 as wrong source amounts; it represents **the value of facts with reference issues**.

### Exercise W — What does the protected join preserve?

Pre-aggregate payments by order_id; count customer matches using LATERAL, and grant status and segment only when there is exactly one match.

**Solution:** Output has **9 rows, 9 distinct IDs, order amount 1,220, payment rows 11, payment total 1,100**. However, C03/C07 remain AMBIGUOUS and must not be assigned a segment arbitrarily.

### Exercise X — Does EXISTS check uniqueness?

For C03, an as-of `EXISTS` subquery returns TRUE.

**Solution:** TRUE only proves **at least one** active version exists, not that **exactly one** exists. Use `COUNT(*)` to distinguish 0/1/>1 when the contract requires 0..1.

### Exercise Y — C02 touching at a time boundary

DV02 ends at the exact moment DV03 starts. Can you use `BETWEEN valid_from AND valid_to` closed on both ends?

**Solution:** **No**. BETWEEN is inclusive on both bounds and can select both DV02 and DV03 right at the transition instant. Use `valid_from<=booked_at AND booked_at<valid_to` (or valid_to IS NULL).

### Exercise Z — SUM(DISTINCT amount) drops real money

Two orders A and B both have amount 100.

**Solution:** Correct source sum = **200**, `SUM(DISTINCT amount)=100`. Amount value is not order identity; never use DISTINCT amount to fight row multiplication.

### Exercise AA — After an as-of customer join, does joining payments still need pre-aggregation?

If you join the as-of customer result directly to payments, O1003 and O1008 still have 2 active versions and 2 payments each; O1001 has 1 version and 2 payments.

**Solution:** Fanout still occurs: 16 rows and `SUM(order_amount)=2,040` in the output. The time predicate fixes C02 but **does not** fix the C03/C07 overlap or payment 1:N cardinality; you need protected as-of status plus payment pre-aggregation.

### Exercise AB — Two distinct gates

The protected output has 9 rows and amount 1,220; reference status has 2 ambiguous, 1 missing, and 1 null.

**Solution:** **Fact grain/amount preservation PASSes**, while **reference quality FAILs/NEED_REVIEW**. A publication decision for a segment/revenue breakdown must evaluate both, not just row count.

### Exercise AC — Dimension source snapshot not yet FINAL

C05 fails to match on a snapshot currently missing an ingested partition. May you officially record `REFERENCE_NOT_FOUND_FINAL`?

**Solution:** **Not yet.** Manifest/cutoff/reference evidence is required. When not FINAL, use REFERENCE_PENDING/UNKNOWN; do not turn a temporary reference gap into confirmed missing or quality PASS.

### Exercise AD — When can a fanout incident be closed?

The JOIN has been fixed to use pre-aggregation and as-of; 9 rows / 1,220 is right, yet C03/C07 still have two active versions.

**Solution:** You can only close **the SQL-grain part** of the bug; keep the reference overlap incident open until an authoritative resolution exists, save regression tests, and verify downstream restatements. Never close an entire data-quality incident just because one sum returned to the expected number.

## 26. Golden Tests G01–G50: From Blocking Row Multiplication to Verifying Valid References

### 26.1. Golden Result Matrix

| ID | Assertion | Expected |
|---|---|---|
| G01 | `dqj_orders` rows | **9** |
| G02 | Base distinct order_id | **9** |
| G03 | Base SUM(order_amount) | **1,220** |
| G04 | `dqj_customer_versions` rows | **11** |
| G05 | `dqj_payments` rows | **11** |
| G06 | Payment source total | **1,100** |
| G07 | Customer raw matched reference rows | **10** |
| G08 | Customer raw LEFT unmatched output rows | **2** |
| G09 | Customer raw LEFT output rows | **12** |
| G10 | Customer raw extra rows vs base | **3** |
| G11 | Customer raw SUM(order_amount) | **1,660** |
| G12 | Customer raw monetary delta | **+440** |
| G13 | Customer raw distinct order_id | **9**, does not detect fanout alone |
| G14 | Customer as-of matched reference rows | **9** |
| G15 | Customer as-of LEFT output rows | **11** |
| G16 | Customer as-of SUM(order_amount) | **1,460** |
| G17 | Customer as-of monetary delta | **+240** |
| G18 | C02 raw/as-of match counts | **2/1** |
| G19 | C03 as-of count | **2**, AMBIGUOUS |
| G20 | C07 as-of count | **2**, AMBIGUOUS |
| G21 | Raw customer + raw payments LEFT JOIN rows | **17** |
| G22 | Raw double JOIN extra rows | **8** |
| G23 | Raw double JOIN SUM(order_amount) | **2,240** |
| G24 | Raw double JOIN order monetary delta | **+1,020** |
| G25 | Raw double JOIN payment row occurrences | **16** |
| G26 | Raw double JOIN distinct payment IDs | **11** |
| G27 | Raw double JOIN SUM(paid_amount) | **1,540** |
| G28 | Raw double JOIN payment monetary delta | **+440** |
| G29 | Orders LEFT JOIN raw payments alone | **12 rows** |
| G30 | SUM(order_amount) in payment-only LEFT JOIN | **1,560** |
| G31 | Preaggregated payment rows/orders | **8 order groups** |
| G32 | Protected one-row-per-order result rows | **9** |
| G33 | Protected SUM(order_amount) | **1,220** |
| G34 | Protected SUM(payment_count) | **11** |
| G35 | Protected SUM(payment_total) | **1,100** |
| G36 | MATCHED_UNIQUE orders | **5** |
| G37 | AMBIGUOUS orders | **2** |
| G38 | NO_REFERENCE orders | **1** |
| G39 | NULL_KEY orders | **1** |
| G40 | MATCHED_UNIQUE order amount | **790** |
| G41 | AMBIGUOUS order amount | **240** |
| G42 | NO_REFERENCE order amount | **120** |
| G43 | NULL_KEY order amount | **70** |
| G44 | Unreferenced customer dimension key | **C09**, not automatically an error |
| G45 | Raw customer fanout order IDs | **O1002,O1003,O1008** |
| G46 | As-of ambiguous order IDs | **O1003,O1008** |
| G47 | C02 temporal interval overlap | **0**, two adjacent versions |
| G48 | Two distinct orders with same amount 100 | `SUM=200`, `SUM(DISTINCT)=100` |
| G49 | Protected facts vs reference gate | **PASS** fact, **FAIL** reference |
| G50 | SQL/Java fixture parity | **9 orders, 11 versions, 11 payments**, same amounts/times |

A golden test must not ask only for total row count; it must specify **grain, source snapshot, rule version, expected cardinality, money unit, and time interval**. Tests labeled “not automatically an error” (e.g., C09) are about **semantics**, not arithmetic.

### 26.2. SQL Test for 5 Stages, Returning 0 Rows on Match

~~~sql
WITH expected(
    stage,expected_rows,expected_keys,expected_amount
) AS (
  VALUES
    ('BASE_ORDERS'::TEXT,9,9,1220::NUMERIC),
    ('JOIN_CUSTOMER_RAW',12,9,1660::NUMERIC),
    ('JOIN_CUSTOMER_ASOF',11,9,1460::NUMERIC),
    ('JOIN_CUSTOMER_PLUS_PAYMENTS_RAW',
     17,9,2240::NUMERIC),
    ('PROTECTED_ONE_ROW_PER_ORDER',
     9,9,1220::NUMERIC)
)
SELECT
    e.stage,
    e.expected_rows,s.row_count AS actual_rows,
    e.expected_keys,s.distinct_order_ids,
    e.expected_amount,s.amount
FROM expected AS e
LEFT JOIN dqj_stage_comparison AS s
  ON s.stage=e.stage
WHERE s.stage IS NULL
   OR s.row_count IS DISTINCT FROM e.expected_rows
   OR s.distinct_order_ids
        IS DISTINCT FROM e.expected_keys
   OR s.amount IS DISTINCT FROM e.expected_amount
ORDER BY e.stage;
~~~

Expected **0 rows**. If it fails, do not “adjust the golden” to match the output: check the source fixture, JOIN predicates, grain, and cutoff.

### 26.3. SQL Test for Per-Order Reference Status

~~~sql
WITH expected(
    order_id,active_versions,reference_status
) AS (
 VALUES
    ('O1001'::TEXT,1,'MATCHED_UNIQUE'::TEXT),
    ('O1002',1,'MATCHED_UNIQUE'),
    ('O1003',2,'AMBIGUOUS'),
    ('O1004',1,'MATCHED_UNIQUE'),
    ('O1005',0,'NO_REFERENCE'),
    ('O1006',1,'MATCHED_UNIQUE'),
    ('O1007',0,'NULL_KEY'),
    ('O1008',2,'AMBIGUOUS'),
    ('O1009',1,'MATCHED_UNIQUE')
)
SELECT
    e.order_id,
    e.active_versions AS expected_matches,
    s.active_versions AS actual_matches,
    e.reference_status AS expected_status,
    s.reference_status AS actual_status
FROM expected AS e
LEFT JOIN dqj_customer_match_status AS s
  ON s.order_id=e.order_id
WHERE s.order_id IS NULL
   OR s.active_versions
       IS DISTINCT FROM e.active_versions
   OR s.reference_status
       IS DISTINCT FROM e.reference_status
ORDER BY e.order_id;
~~~

Expected **0 rows**. This test catches accidentally using an unscoped JOIN for C02 or picking one version of C03/C07 and labeling it MATCHED_UNIQUE.

### 26.4. SQL Test for No Output Fact-Key Multiplication

~~~sql
SELECT
    order_id,
    COUNT(*) AS rows_per_order
FROM dqj_protected_orders
GROUP BY order_id
HAVING COUNT(*)<>1;
~~~

Expected **0 rows**. Pair this with checks for no missing/extra keys and total money; a duplicate-free output **can still be missing orders**, so this query alone is not sufficient.

### 26.5. SQL Assertion for Totals and Balances

~~~sql
WITH b AS (
    SELECT
      COUNT(*) AS n,
      SUM(order_amount) AS amount
    FROM dqj_orders
), p AS (
    SELECT
      COUNT(*) AS n,
      SUM(order_amount) AS amount,
      SUM(payment_count) AS payment_count,
      SUM(payment_total) AS payment_total
    FROM dqj_protected_orders
), pay AS (
    SELECT
      COUNT(*) AS source_payment_rows,
      SUM(paid_amount) AS source_paid_amount
    FROM dqj_payments
)
SELECT
    b.n AS source_orders,
    p.n AS protected_orders,
    b.amount AS source_amount,
    p.amount AS protected_amount,
    pay.source_payment_rows,
    p.payment_count,
    pay.source_paid_amount,
    p.payment_total,
    (
       b.n=p.n AND b.amount=p.amount
       AND pay.source_payment_rows=p.payment_count
       AND pay.source_paid_amount=p.payment_total
    ) AS golden_fact_and_payment_pass
FROM b CROSS JOIN p CROSS JOIN pay;
~~~

Expected `golden_fact_and_payment_pass=TRUE`. This is a **grain/amount check** and does not permit ignoring the two AMBIGUOUS references.

### 26.6. Negative Tests to Add When Moving to Production

| Test Case | Expected |
|---|---|
| Customer version intervals touching at end/start | Not treated as overlap |
| Customer SCD2 intervals genuinely intersecting | AMBIGUOUS/fail gate |
| Valid_to NULL | Open-ended validity, not treated as invalid |
| JOIN missing tenant_id | Detect fanout or cross-tenant mismatch |
| Multiple source systems sharing the same customer_id | Join on proper composite identity |
| Order.customer_id NULL | NULL_KEY or NOT_APPLICABLE per policy, not a fake “unknown customer” |
| Nonnull fact key when reference is not yet FINAL | REFERENCE_PENDING, not NO_REFERENCE_FINAL |
| LEFT JOIN filter in WHERE | Detect dropped base keys |
| Two distinct orders with equal amounts | SUM(DISTINCT) must not compute total |
| Fact amount NULL if schema permits | Do not auto-COALESCE 0 before validity check |
| Source order ID duplicate | Separate source-level uniqueness incident |
| Payment duplicate event ID/replay | Idempotency conflict check |
| Partial/refund payment | Reconcile by business status/currency |
| Source revision/correction | Versioned restatement, no overwrite |
| Join outputs 9 rows due to 1 dropped + 1 duplicated | Per-key multiplicity gate FAIL |
| JOIN has right row count but selects wrong segment | Reference identity/accuracy gate FAIL |
| Permitted one-to-many detail grain | No false FAIL when contract is detail grain |
| JOIN condition with OR/wildcard | Duplicate-comparison risk checked |
| Query optimizer changes plan | Correctness invariant unchanged |
| Reference lookup timeout | ERROR_EVALUATING, not PASS |
| Monitoring window not yet FINAL | Do not assign ratio 0 |
| Many-to-many skew 10,000×10,000 | Memory/latency/volume guard |
| Mixed currencies without conversion policy | Monetary reconciliation BLOCK |
| Rule version changes between before/after | Non-comparable, re-evaluate |
| Dashboard runs on sampled errors | Do not extrapolate to full population |
| DISTINCT query hides original rows | Per-key golden + lineage prevent silent loss |

## 27. Acceptance Checklist

- [ ] Identified the base grain of each table: order, customer version, payment.
- [ ] Defined the expected output grain before writing the JOIN.
- [ ] Join keys have explicit namespace/tenant/source/case/trim semantics.
- [ ] Source business-identity PKs and technical/revision keys are distinguished.
- [ ] Source snapshot/cutoff/manifest/rule versions are captured to allow comparison.
- [ ] Recorded row count, distinct facts, NULL keys, and additive measures before the JOIN.
- [ ] Compared counts, multiplicity, measures, and missing keys after every JOIN stage.
- [ ] Did not use COUNT(DISTINCT fact_id) as the sole check.
- [ ] Did not use SELECT DISTINCT to “fix” fanout.
- [ ] Did not use SUM(DISTINCT measure) to guard against monetary multiplication.
- [ ] LEFT JOIN filters placed in ON preserve unmatched facts per contract.
- [ ] Temporal JOIN uses `[valid_from,valid_to)` and the correct fact event/booking time.
- [ ] SCD2 no-overlap is checked, including open-ended NULLs and timezone boundaries.
- [ ] When active reference count>1, retain AMBIGUOUS and do not select a segment.
- [ ] For 0 reference matches, distinguish NO_REFERENCE, NULL_KEY, and NOT_FINAL.
- [ ] Unused reference keys are not automatically marked invalid without a rule.
- [ ] 1:N payments are recognized as valid grain; real payments are not “deduped”.
- [ ] Child payments are pre-aggregated to order_id when the output is order-level.
- [ ] Money/currency/unit/payment state and refunds/corrections are handled properly.
- [ ] Source base amount is not read from the raw joined table to reconcile against itself.
- [ ] One-row-per-order output is verified per order, not just by total rows.
- [ ] Checked bi-directionally for no missing IDs and no extra IDs.
- [ ] Hard gate rules protect financial CDEs and segment breakdowns.
- [ ] Accuracy/reference snapshots have sufficient evidence or are recorded separately as UNKNOWN.
- [ ] Evidence ledger exists for every fanout offender, overlap interval, and source ref.
- [ ] Metrics/alerts have clear source, run, rule, and time grain.
- [ ] Monitoring cardinality avoids attaching raw customer/order IDs.
- [ ] SQL EXPLAIN/actual vs estimates are evaluated at representative volume.
- [ ] Temp disk spill, join skew, hash/sort memory, and query p95 are measured.
- [ ] Indexes can optimize performance but do not replace uniqueness/temporal semantics.
- [ ] Errors are not cleaned up via arbitrary ROW_NUMBER/RANK unless policy-approved.
- [ ] Incidents are routed to owners for pipeline, customer source, and BI/finance.
- [ ] Corrections/replays include revisions, idempotency, and restatements.
- [ ] Golden fixture has 9 orders, 11 customer versions, 11 payments.
- [ ] Golden raw JOIN has 12 rows, as-of JOIN has 11 rows, raw double JOIN has 17 rows.
- [ ] Golden order amounts are 1,220, 1,660, 1,460, 2,240; protected is 1,220.
- [ ] Golden payments source is 1,100, naive double JOIN is 1,540; protected is 1,100.
- [ ] Golden statuses are 5 unique, 2 ambiguous, 1 missing, 1 NULL.
- [ ] Golden tests G01–G50 and 30 exercises A–AD have consistent answers.
- [ ] PostgreSQL/Java code is only considered executed when real execution evidence exists.
- [ ] Do not mark overall quality PASS when protected fact grain PASSes while the reference gate FAILs.
- [ ] Owner and SLA are defined when the reference source is unresolved or the evaluator errors.

## 28. Key Takeaways

1. **A JOIN can be valid SQL yet have the wrong grain.** In the example, joining 9 orders with customer versions produces 12 rows; joining payments as well produces 17 rows because 1:N/temporal relationships were not properly managed.
2. **Before/after reconciliation must include keys, rows, and additive measures.** `COUNT(DISTINCT order_id)` stays 9 throughout, whereas `SUM(order_amount)` jumps 1,220→1,660→2,240 if computed on the multiplied output.
3. **SCD2 requires an appropriate point in time.** A half-open JOIN at `booked_at` eliminates the old C02 version, yet cannot automatically eliminate the C03/C07 overlap; the 11 as-of rows still contain 240 VND of duplication.
4. **Valid payments can have multiple rows per order.** To preserve order grain, aggregate payments by order_id before the JOIN; do not delete or apply SELECT DISTINCT to real payments.
5. **A reference with >1 as-of match is a condition requiring investigation.** The protected view returns 9 rows / 1,220 VND and flags AMBIGUOUS without arbitrarily choosing a segment. The 5 unique references cover only 790 VND.
6. **Null, missing, and unknown are distinct states.** C05 has no reference, O1007 has a NULL join key, and a reference source not yet FINAL in production needs an independent PENDING/UNKNOWN state.
7. **Check per key and per source snapshot.** Equal total row counts can hide one dropped key and another duplicated key; a matching monetary total does not by itself prove segments/references are right.
8. **Data quality is multi-dimensional.** Row multiplication directly impacts uniqueness and accuracy, while also touching completeness, validity, consistency, and timeliness under the contract.
9. **Correctness is a prerequisite for performance.** Indexes, EXPLAIN, and pre-aggregation make JOINs more efficient, yet must never use DISTINCT, silent filters, or revision overwrites to conceal source evidence.
10. The lesson “Comparing Data Before and After Joins to Detect Row Multiplication” turns suspected row-count growth into **rules with clear denominators, reproducible SQL, Java reconciliation, and accountable remediation workflows** in the DATA_QUALITY service.
