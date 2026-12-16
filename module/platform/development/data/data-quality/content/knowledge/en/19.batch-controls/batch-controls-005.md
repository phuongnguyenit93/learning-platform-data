# Tracking Data Loss or Multiplication During Joins and Aggregations

## Learning Objectives

In the **Batch Controls** chapter of the **DATA_QUALITY** module, a pipeline may load the exact expected row count with valid data types on every column, yet the results after **JOIN** and **GROUP BY** are still wrong. One record disappears because no dimension matches, while another record gets multiplied due to a duplicate reference key. The two phenomena can **offset each other's row counts**; a naive check asserting "row count before JOIN equals row count after JOIN" will report PASS even though the output is wrong.

This lesson ties directly to the six dimensions of DATA_QUALITY—**completeness, validity, accuracy, consistency, uniqueness, and timeliness**: practicing data profiling, setting rules and metrics, detecting anomalies, storing error records, monitoring pipelines, and enforcing controls with **SQL/PostgreSQL and Java 17**.

After completing this lesson, learners will be able to:

1. Determine the grain and **1:1, N:1, 1:N, N:N** cardinality relationships before joining.
2. Identify **lost records** caused by INNER JOIN, WHERE filters after LEFT JOIN, key/type mismatches, and missing dimension rows.
3. Identify **fanout/row multiplication** caused by duplicate dimension keys, joining multiple detail tables, or SCD2 errors.
4. Distinguish a **valid 1:N relationship at line grain** from wrongly summing an order-level measure after a JOIN.
5. Verify **ID coverage, unmatched counts, multi-match counts, excess rows, amount delta, line reconciliation, and manifest** with explicit denominators.
6. Explain the **8 orders** example where an INNER JOIN yields **8 rows** because one order is lost while another order is multiplied.
7. Implement checks in **PostgreSQL** and **Java 17** with PASS/FAIL/UNKNOWN verdicts and a batch release gate.
8. Outline remediation for orphans, duplicates, late dimensions, quarantine, idempotent replay, and audit.
9. Avoid mask-over fixes such as **DISTINCT ON, SUM(DISTINCT amount)**, or arbitrarily picking MAX when business keys conflict.

> **Core principle:** **Post-JOIN row count equaling pre-JOIN row count does not prove data conservation.** You must reconcile **source identities, per-key match counts, measure totals, and the expected population** before publishing.

## 1. Lock In Grain and Cardinality Before Joining

**Grain** is the unit that a single row represents. It dictates whether a JOIN is allowed to produce additional rows and which measures can be summed directly.

| Table | Grain | Expected Key | Measure |
|---|---|---|---|
| **orders** | One order | order_id | order_total |
| **customer_dim_current** | One current customer | customer_id | Customer attributes |
| **order_lines** | One line item of an order | (order_id, line_no) | line_amount |
| **daily_channel_summary** | Business date × channel | (business_date, channel) | order_count, sales_amount |
| **customer_dim_scd2** | One version of customer attributes | (customer_id, valid_from, version) | Time-effective attributes |

When joining orders to customer_dim_current, each order is expected to have **exactly one customer row** under the data contract. The relationship from fact to dimension is **N:1**.

When joining orders to order_lines, a single order matching **multiple lines** is valid if the output table is at **line grain**. However, directly summing `orders.order_total` across the multi-row result multiplies the revenue. The JOIN itself may be relationally valid while the **aggregation is semantically wrong**.

### 1.1. Count Matches per Source Key

For each order o, let m(o) denote the number of matching dimension records:

\[
m(o)=\#\{d \mid d.customer\_id=o.customer\_id\}
\]

- **m=0:** unmatched; an INNER JOIN will drop this order.
- **m=1:** valid cardinality under the N:1 contract.
- **m>1:** multiple matches; order-level data is at risk of multiplication.
- **UNKNOWN:** reference/source is not yet FINAL; there is not enough evidence to conclude m=0 is a permanent error.

Do not label every m>1 an error: for **order_lines**, multiple matches reflect a valid detail relationship. You must consider the **expected output grain** and the additivity of each measure.

### 1.2. Identity Conservation and Amount Conservation Are Separate Checks

\[
\{\text{source order IDs}\}\overset{?}{=}
\{\text{distinct output order IDs}\}
\]

\[
\sum_{\text{source order grain}} order\_total
\overset{?}{=}
\sum_{\text{output order grain}} order\_total
\]

The same row count can hide different IDs; the same set of IDs can still contain duplicate IDs that break SUM. You must check **ID set, multiplicity, and amount**, on the same snapshot/timezone/currency/metric version.

### 1.3. Sufficient Conditions for a Trustworthy JOIN

- Have a **source population** defined independently of the output table.
- Specify **required vs optional dimensions** and the possibility of late-arriving references.
- Verify **business key uniqueness at the applicable effective timestamp**.
- Do not take DISTINCT shortcuts to mask row fanout or silently drop figures.
- Reconcile **count, distinct IDs, unmatched IDs, duplicate matches, and sums**.
- Enforce a **batch-level gate** at the end so consumers never see unvalidated data.

## 2. How Data Gets Lost

### 2.1. INNER JOIN Drops Unmatched Records

For example, order O104 for customer C04 has amount 80 USD, but the dimension does not yet contain C04:

~~~text
orders: O104 (customer C04, amount 80)
    INNER JOIN customer_dim(C04)
    -> 0 result rows
~~~

If the report must include all orders, this is **record loss**. Causes can include unsynced source references, incorrect ID mapping, a missing dimension row, or effective-date skew.

### 2.2. LEFT JOIN Followed by Filtering in WHERE

~~~sql
-- Reference pattern; tables in the SQL examples below
-- do not share the same table name or is_active column.
SELECT o.order_id, d.customer_name
FROM orders AS o
LEFT JOIN customer_dim AS d
  ON d.customer_id = o.customer_id
WHERE d.is_active = true;
~~~

Unmatched rows have `d.is_active = NULL`, so WHERE filters them out. This predicate turns the LEFT JOIN into a filter that drops unmatched rows.

If you want to **preserve orders even when no active dimension exists**, move the filter into ON:

~~~sql
SELECT o.order_id, d.customer_name
FROM orders AS o
LEFT JOIN customer_dim AS d
  ON d.customer_id = o.customer_id
 AND d.is_active = true;
~~~

Moving the filter only **preserves fact rows**; it does not automatically fix missing dimensions and does not guarantee dimension uniqueness.

### 2.3. Mismatched Keys and Timestamps

- `customer_id` `"0007"` differs from `"7"`; never strip leading zeros if they carry business meaning.
- Fact is keyed by event time, while dimension uses current state instead of the **version at `event_at`**.
- Timestamps use different timezones; orders near midnight can JOIN against the wrong version.
- A NULL join key does not equal NULL under standard SQL equality; never map all NULLs onto a single dummy customer.
- Customer references arrive after orders; wait for watermark/manifest before classifying persistent orphans.
- Joining on name/email causes ambiguity; use a versioned, normalized stable business key.

**If reference data is incomplete, return UNKNOWN_REFERENCE_LAG** and block publication per policy; never silently exclude unmatched rows from the denominator.

## 3. How Data Gets Multiplied

### 3.1. Duplicate Customer Business Keys

~~~text
orders: O103 -> C03 -> order_total=150

customer_dim:
  dim_row_id 3: C03, customer_name=An-A
  dim_row_id 4: C03, customer_name=An-B

JOIN:
  O103 x row 3 = 150
  O103 x row 4 = 150

=> 2 rows; naive SUM(order_total)=300
~~~

If each customer must have exactly one current record, these two rows violate uniqueness. Never use MIN/MAX/FIRST to pick one record without a version or source authority confirming which record wins.

### 3.2. Valid 1:N Join Combined with Wrong-Grain SUM

Order O107 has three order_lines, each 100 USD, and `order_total` 300 USD:

~~~text
orders: O107 total=300
lines: (O107,1)=100, (O107,2)=100, (O107,3)=100

orders JOIN lines:
  row 1 order_total=300 line_amount=100
  row 2 order_total=300 line_amount=100
  row 3 order_total=300 line_amount=100
~~~

**SUM(line_amount)=300** is correct at line grain. **SUM(order_total)=900** is wrong if the goal is the order total.

### 3.3. Joining Multiple 1:N Tables Creates a Multiplicative Product

An order has three line items and two promotions. Joining both onto orders without an allocation rule can produce **3 × 2 = 6 rows** for a single order. Directly summing `order_total` or `line_amount` inflates totals.

When allocating revenue by promotion/category, you must apply approved **allocation weights**; SQL cannot arbitrarily assign the full amount to every row.

### 3.4. SCD Type 2: Multiple Versions Are Not Automatically Duplicates

One customer can have multiple attribute versions over time. Joining solely on `customer_id` causes a historical order to match multiple versions.

Reference logic pattern (not runnable against the simplified temporary tables later in this chapter):

~~~sql
SELECT o.order_id, d.customer_tier
FROM orders AS o
LEFT JOIN customer_dim_scd2 AS d
  ON d.customer_id = o.customer_id
 AND o.event_at >= d.valid_from
 AND (
       d.valid_to IS NULL
       OR o.event_at < d.valid_to
     );
~~~

Use the validity interval **[valid_from, valid_to)** and verify each order matches **at most one version**. Overlapping intervals still cause fanout; gaps cause unmatched rows. **`is_current=true`** cannot replace a temporal JOIN in historical reporting.


## 4. Metrics to Control Record Loss and Multiplication

Defined over a **finalized batch**:

- **N_source:** number of unique source order IDs eligible under the metric contract.
- **m(o):** number of dimension rows matching order o at effective time.
- **N_matched:** number of orders with m(o) ≥ 1.
- **N_unmatched:** number of orders with m(o) = 0.
- **N_multi:** number of orders with m(o) > 1.
- **E_fanout:** total matches exceeding one per order.
- **R_inner:** total rows after INNER JOIN.
- **R_left:** total rows after LEFT JOIN.
- **A_source:** SUM(order_total) at true order grain.
- **A_inner/A_left:** SUM(order_total) over rows of each JOIN before fanout removal.

Invariants:

\[
N_{\mathrm{source}}=N_{\mathrm{matched}}+N_{\mathrm{unmatched}}
\]

\[
E_{\mathrm{fanout}}=\sum_o\max(m(o)-1,0)
\]

\[
R_{\mathrm{inner}}=N_{\mathrm{source}}-
N_{\mathrm{unmatched}}+E_{\mathrm{fanout}}
\]

\[
R_{\mathrm{left}}=N_{\mathrm{source}}+E_{\mathrm{fanout}}
\]

Therefore, **R_inner = N_source is not enough to prove PASS**: when one order is dropped and another order is multiplied by exactly one extra row, the two errors cancel out.

| Metric | Formula | Question Answered |
|---|---|---|
| **KEY_MATCH_COVERAGE** | N_matched / N_source | How many orders have a customer dimension |
| **UNMATCHED_ORDER_RATE** | N_unmatched / N_source | Rate of orders lost under INNER |
| **MULTI_MATCH_ORDER_RATE** | N_multi / N_source | Rate of orders with multiple matches |
| **FANOUT_EXCESS_ROWS** | E_fanout | How many excess matches occurred |
| **INNER_ROW_DELTA** | R_inner − N_source | Total row signal, can be falsely 0 |
| **INNER_ORDER_ID_COVERAGE** | COUNT DISTINCT output IDs / N_source | Were source identities lost? |
| **LEFT_ROW_EXPANSION** | R_left / N_source | How many rows LEFT JOIN produces |
| **INNER_AMOUNT_DELTA** | A_inner − A_source | How far SUM(order_total) is off |
| **LEFT_AMOUNT_DELTA** | A_left − A_source | Whether SUM after LEFT is inflated |
| **LINE_TOTAL_RECONCILIATION** | SUM(line_amount) − A_source | Whether line data balances with source orders |
| **NAIVE_ORDER_TOTAL_OVERCOUNT** | SUM(order_total after line JOIN) − A_source | Magnitude of wrong-grain measure inflation |
| **SOURCE_MANIFEST_COVERAGE** | Observed source IDs / manifest expected IDs | Has full input arrived |
| **UNKNOWN_REFERENCE_RATE** | Unverified source IDs / expected IDs | Avoid treating late references as permanent errors |

**Store numerator, denominator, and status alongside every ratio.** If N_source = 0, never divide by zero and never default the ratio to 100%; it may be a legitimately empty set or a missing batch per manifest.

### 4.1. Per-ID Inventory Matters More Than a Single Total

Each order should carry a diagnostic trace:

~~~text
source_batch_id / source_snapshot_id / order_id
customer_id / fact_event_time / source_amount
expected_customer_matches / actual_customer_matches
inner_join_occurrences / left_join_occurrences
line_count / line_amount_sum / order_vs_lines_delta
reason_codes / severity / evaluated_at / rule_version
~~~

Storing only R_inner without storing which **order_id was lost** or which **order_id was multiplied** makes root-cause analysis and controlled replay very difficult later.

### 4.2. PASS/FAIL/UNKNOWN Classification

- **PASS_JOIN_CARDINALITY:** source is FINAL and every order has exactly one customer match.
- **FAIL_UNMATCHED_CUSTOMER:** verified required customer has no corresponding dimension row.
- **FAIL_MULTIPLE_CUSTOMER_ROWS:** an order matches multiple current dimension rows, violating the contract.
- **FAIL_ORDER_TOTAL_RECONCILIATION:** order-level total suffers loss or multiplication vs source.
- **FAIL_LINE_TOTAL_RECONCILIATION:** line details are missing, duplicated, or fail to balance.
- **UNKNOWN_REFERENCE_LAG:** dimension is not yet FINAL and may arrive late.
- **UNKNOWN_SOURCE_POPULATION:** manifest/partitions are incomplete, so N_source is unknown.
- **BLOCKED_BATCH:** one or more required conditions failed; do not publish.

An order can have **multiple reason codes**. You can pick one primary reason for alerting, but you must retain all errors in the audit log.

## 5. Running Example: Eight Orders, One Lost and One Multiplied

### 5.1. Source Fact Reconciled Against Manifest

Batch **B-20261120-01** contains eight PAID orders in USD. The contract stipulates **order_id is a unique key**, each order has exactly one customer_id, and the independent source total has been confirmed:

| order_id | customer_id | order_total (USD) |
|---|---|---:|
| O101 | C01 | 100 |
| O102 | C02 | 200 |
| **O103** | **C03** | **150** |
| **O104** | **C04** | **80** |
| O105 | C05 | 120 |
| O106 | C06 | 50 |
| O107 | C07 | 300 |
| O108 | C08 | 40 |
| **Total** | | **1,040** |

\[
A_{\mathrm{source}}=
100+200+150+80+120+50+300+40
=\mathbf{1{,}040\ USD}
\]

**`customer_id` is not a unique key on orders**: one customer can place multiple orders. Placing a PRIMARY KEY on `customer_id` in the fact table would drop valid orders.

### 5.2. Dimension With One Extra Key and One Missing Key

| dim_row_id | customer_id | customer_name | Status |
|---:|---|---|---|
| 1 | C01 | Lan | Single match |
| 2 | C02 | Minh | Single match |
| **3** | **C03** | **An-A** | **Duplicate business key** |
| **4** | **C03** | **An-B** | **Duplicate business key** |
| 5 | C05 | Hoa | Single match |
| 6 | C06 | Binh | Single match |
| 7 | C07 | Quan | Single match |
| 8 | C08 | Vy | Single match |

**C04 is absent.** C03 has two versions both marked as current, with no authoritative source confirming the valid row. Because the contract requires **one active customer row**, C03 has **two matches violating the contract**.

The dimension table has **8 rows but only 7 distinct customer IDs**; inspecting a single row count is insufficient to verify uniqueness or referential coverage.

### 5.3. INNER JOIN Result: Eight Rows, Wrong IDs and Wrong Amount

| Order | m(o) | INNER output rows | SUM(order_total) after JOIN |
|---|---:|---:|---:|
| O101 | 1 | 1 | 100 |
| O102 | 1 | 1 | 200 |
| **O103** | **2** | **2** | **300** instead of 150 |
| **O104** | **0** | **0** | **0** instead of 80 |
| O105 | 1 | 1 | 120 |
| O106 | 1 | 1 | 50 |
| O107 | 1 | 1 | 300 |
| O108 | 1 | 1 | 40 |
| **Total** | | **8** | **1,110** |

~~~text
Source order rows           8
INNER JOIN rows             8  <-- COUNT(*) looks unchanged
Distinct inner order_ids    7  <-- O104 dropped
Unmatched source orders     1
Multi-matched source orders 1  <-- O103 multiplied
Fanout excess               1

Source amount               1040 USD
SUM after INNER JOIN        1110 USD
Delta                       +70 USD
~~~

\[
A_{\mathrm{inner}}=
A_{\mathrm{source}}-\underbrace{80}_{O104\ \mathrm{lost}}
+\underbrace{150}_{O103\ \mathrm{multiplied}}
=\mathbf{1{,}110}
\]

\[
\Delta_{\mathrm{inner}}=1{,}110-1{,}040=\mathbf{+70\ USD}
\]

**Post-INNER row count equals source because one drop and one multiplication offset each other.** That does not prevent the SUM error.

### 5.4. LEFT JOIN Preserves All IDs but Still Creates Fanout

LEFT JOIN outputs O104 with NULL dimension columns and still outputs O103 as two rows.

~~~text
LEFT JOIN output rows        = 9
Distinct output order_ids    = 8
Unmatched O104               = 1
Fanout extra O103            = 1
SUM(order_total) after LEFT  = 1190 USD
Source SUM                   = 1040 USD
Inflation                    = +150 USD
~~~

\[
A_{\mathrm{left}}=A_{\mathrm{source}}+150=\mathbf{1{,}190\ USD}
\]

Switching from INNER to LEFT only **prevents dropping `order_id`**; it neither fixes duplicate customer rows nor guarantees an accurate `SUM(order_total)`.

### 5.5. Accurate Ratios Against the Source Population

~~~text
Matched unique source IDs      7/8 = 87.50%
Unmatched source IDs           1/8 = 12.50%
Multi-matched source IDs       1/8 = 12.50%
Fanout excess rows             1
INNER row ratio                8/8 = 1.000
LEFT row ratio                 9/8 = 1.125
~~~

**INNER row ratio = 1.000 is not a PASS signal** when source ID coverage is only 87.50%.

### 5.6. Order Lines: 12 Valid Rows Added, Do Not Multiply `order_total`

| order_id | line_amount values | Line count | SUM(line_amount) | order_total |
|---|---|---:|---:|---:|
| O101 | 60, 40 | 2 | 100 | 100 |
| O102 | 200 | 1 | 200 | 200 |
| O103 | 70, 80 | 2 | 150 | 150 |
| O104 | 80 | 1 | 80 | 80 |
| O105 | 120 | 1 | 120 | 120 |
| O106 | 50 | 1 | 50 | 50 |
| O107 | 100, 100, 100 | 3 | 300 | 300 |
| O108 | 40 | 1 | 40 | 40 |
| **Total** | | **12** | **1,040** | **1,040** |

This is a **valid 1:N JOIN** when producing a line-level table. The sum **`line_amount = 1,040 USD`** is accurate.

If you JOIN orders → lines and compute **`SUM(o.order_total)`**, you get:

~~~text
O101: 2 x 100 = 200
O102: 1 x 200 = 200
O103: 2 x 150 = 300
O104: 1 x  80 =  80
O105: 1 x 120 = 120
O106: 1 x  50 =  50
O107: 3 x 300 = 900
O108: 1 x  40 =  40
-------------------
SUM(order_total after line JOIN) = 1890 USD
SUM(order_total at source grain)  = 1040 USD
Overcount                        = +850 USD
~~~

**`SUM(DISTINCT order_total)` is not a fix.** If two distinct orders both have a total of 100 USD, `SUM(DISTINCT)` counts 100 only once, undercounting revenue. You must **aggregate at order grain before joining** or sum **`line_amount`** at the proper grain.

### 5.7. Batch-Level Gates for the Example

Contract:

- Manifest locks **8 source order IDs** and **1,040 USD** from the authoritative source.
- Each order has **exactly one customer dimension match** (mandatory N:1).
- No orphan `order_lines`, and line sums match `order_total`.
- Final report is at **order grain**, with no lost IDs or multiplied amounts.
- Any unresolved unmatched/duplicate dimension → **do not publish batch**.

~~~text
SOURCE_MANIFEST                 PASS (8 orders, 1040 USD)
CUSTOMER_MATCH                 FAIL (O104 m=0)
CUSTOMER_CARDINALITY           FAIL (O103 m=2)
ORDER_LINES_RECONCILIATION     PASS (12 lines, 1040 USD)
INNER_ORDER_TOTAL_CHECK        FAIL (+70 USD)
LEFT_ORDER_TOTAL_CHECK         FAIL (+150 USD)
NAIVE_LINE_JOIN_TOTAL_CHECK    FAIL (+850 USD)

FINAL_BATCH_VERDICT            FAIL_CUSTOMER_CARDINALITY
PUBLICATION                    BLOCKED
~~~

Keep the failing JOIN output in **diagnostic staging** to investigate the root cause; do not publish it as an official reporting source.


## 6. PostgreSQL: Checking Fanout and Reconciling per Key

The queries below use **PostgreSQL** and **temporary tables/views**, executed sequentially in the same session. The dataset intentionally includes duplicate C03 in the dimension and missing C04. Do not modify production data.

### 6.1. Create Fact, Dimension, Order Lines, and Manifest

~~~sql
CREATE TEMP TABLE dq_orders (
    batch_id text NOT NULL,
    order_id text NOT NULL,
    customer_id text NOT NULL,
    order_total numeric(12,2) NOT NULL CHECK (order_total >= 0),
    PRIMARY KEY (batch_id, order_id)
);

INSERT INTO dq_orders VALUES
('B-20261120-01', 'O101', 'C01', 100.00),
('B-20261120-01', 'O102', 'C02', 200.00),
('B-20261120-01', 'O103', 'C03', 150.00),
('B-20261120-01', 'O104', 'C04',  80.00),
('B-20261120-01', 'O105', 'C05', 120.00),
('B-20261120-01', 'O106', 'C06',  50.00),
('B-20261120-01', 'O107', 'C07', 300.00),
('B-20261120-01', 'O108', 'C08',  40.00);

CREATE TEMP TABLE dq_customer_dim_current (
    dim_row_id integer PRIMARY KEY,
    customer_id text NOT NULL,
    customer_name text NOT NULL
);

INSERT INTO dq_customer_dim_current VALUES
(1, 'C01', 'Lan'),
(2, 'C02', 'Minh'),
(3, 'C03', 'An-A'),
(4, 'C03', 'An-B'),
(5, 'C05', 'Hoa'),
(6, 'C06', 'Binh'),
(7, 'C07', 'Quan'),
(8, 'C08', 'Vy');

CREATE TEMP TABLE dq_order_lines (
    batch_id text NOT NULL,
    order_id text NOT NULL,
    line_no integer NOT NULL,
    line_amount numeric(12,2) NOT NULL CHECK (line_amount >= 0),
    PRIMARY KEY (batch_id, order_id, line_no)
);

INSERT INTO dq_order_lines VALUES
('B-20261120-01', 'O101', 1,  60.00),
('B-20261120-01', 'O101', 2,  40.00),
('B-20261120-01', 'O102', 1, 200.00),
('B-20261120-01', 'O103', 1,  70.00),
('B-20261120-01', 'O103', 2,  80.00),
('B-20261120-01', 'O104', 1,  80.00),
('B-20261120-01', 'O105', 1, 120.00),
('B-20261120-01', 'O106', 1,  50.00),
('B-20261120-01', 'O107', 1, 100.00),
('B-20261120-01', 'O107', 2, 100.00),
('B-20261120-01', 'O107', 3, 100.00),
('B-20261120-01', 'O108', 1,  40.00);

-- In practice, the manifest must be provided independently by the source.
CREATE TEMP TABLE dq_batch_manifest (
    batch_id text PRIMARY KEY,
    expected_orders integer NOT NULL CHECK (expected_orders >= 0),
    expected_amount numeric(14,2) NOT NULL,
    expected_lines integer NOT NULL CHECK (expected_lines >= 0),
    is_final boolean NOT NULL,
    reference_final boolean NOT NULL
);

INSERT INTO dq_batch_manifest VALUES
('B-20261120-01', 8, 1040.00, 12, true, true);
~~~

**Key note:** The PRIMARY KEY on the fact table illustrates normalized grain; raw staging upstream must still check for duplicate source `order_id` values and record reject reasons. The dimension table intentionally omits **`UNIQUE(customer_id)`** to reproduce the fanout scenario.

**Manifest note:** The figures 8 orders, 1,040 USD, and 12 lines are assumed to come from an independently reconciled source. Selecting `COUNT` from the destination table itself as the expected population will fail to detect data loss that occurred before the JOIN step.

### 6.2. Profiling Each Source Before Joining

~~~sql
SELECT
    batch_id,
    count(*) AS source_order_rows,
    count(DISTINCT order_id) AS distinct_source_orders,
    sum(order_total) AS source_amount
FROM dq_orders
GROUP BY batch_id;

SELECT
    count(*) AS dimension_rows,
    count(DISTINCT customer_id) AS dimension_distinct_ids
FROM dq_customer_dim_current;

SELECT customer_id, count(*) AS dimension_key_rows
FROM dq_customer_dim_current
GROUP BY customer_id
HAVING count(*) <> 1
ORDER BY customer_id;
~~~

Expected:

~~~text
Source: 8 rows / 8 distinct IDs / 1040.00 USD
Dimension: 8 rows / 7 distinct customer IDs
Duplicate key: C03 has 2 rows
~~~

Inspecting the dimension table alone cannot detect that C04 is missing, because C04 is **absent from the dimension**. You must evaluate **every key referenced by the fact table**.

### 6.3. Count Matches per Source Order

~~~sql
CREATE TEMP VIEW dq_customer_matches AS
SELECT
    o.batch_id,
    o.order_id,
    o.customer_id,
    o.order_total,
    count(d.dim_row_id)::integer AS match_count
FROM dq_orders AS o
LEFT JOIN dq_customer_dim_current AS d
  ON d.customer_id = o.customer_id
GROUP BY
    o.batch_id, o.order_id,
    o.customer_id, o.order_total;
~~~

**Why `COUNT(d.dim_row_id)` instead of `COUNT(*)`?** In a LEFT JOIN, an order without a dimension match still produces one row with NULLs in `d` columns. `COUNT(*)` would return **1**, hiding the error. `COUNT(d.dim_row_id)` accurately returns **0**.

~~~sql
SELECT
    order_id,
    customer_id,
    order_total,
    match_count,
    CASE
        WHEN match_count = 0
            THEN 'FAIL_UNMATCHED_CUSTOMER'
        WHEN match_count > 1
            THEN 'FAIL_MULTIPLE_CUSTOMER_ROWS'
        ELSE 'PASS_CARDINALITY'
    END AS cardinality_verdict
FROM dq_customer_matches
ORDER BY order_id;
~~~

Result:

~~~text
O103 -> C03 -> m=2 -> FAIL_MULTIPLE_CUSTOMER_ROWS
O104 -> C04 -> m=0 -> FAIL_UNMATCHED_CUSTOMER
Other orders -> m=1 -> PASS_CARDINALITY
~~~

In this fixture, the reference is already FINAL. When references can arrive late, m=0 must be tagged **UNKNOWN_REFERENCE_LAG** until conditions allow a final verdict.

### 6.4. Measure Coverage, Fanout, and Predicted Row Counts

~~~sql
SELECT
    batch_id,
    count(*) AS source_order_ids,
    count(*) FILTER (
        WHERE match_count >= 1
    ) AS matched_order_ids,
    count(*) FILTER (
        WHERE match_count = 0
    ) AS unmatched_order_ids,
    count(*) FILTER (
        WHERE match_count > 1
    ) AS multi_matched_order_ids,
    sum(
        greatest(match_count - 1, 0)
    ) AS fanout_excess_rows,
    sum(match_count) AS expected_inner_rows,
    sum(greatest(1, match_count)) AS expected_left_rows,
    round(
        100.0 * count(*) FILTER (
            WHERE match_count >= 1
        ) / nullif(count(*), 0), 2
    ) AS matched_key_coverage_pct
FROM dq_customer_matches
GROUP BY batch_id;
~~~

Expected:

~~~text
source_order_ids        = 8
matched_order_ids       = 7
unmatched_order_ids     = 1
multi_matched_order_ids = 1
fanout_excess_rows      = 1
expected_inner_rows     = 8
expected_left_rows      = 9
matched_key_coverage_pct= 87.50
~~~

`expected_inner_rows` is the row count calculated from match counts, **not the source manifest count**.

### 6.5. Reconcile INNER JOIN and LEFT JOIN

~~~sql
CREATE TEMP VIEW dq_inner_customer_join AS
SELECT
    o.batch_id,
    o.order_id,
    o.customer_id,
    o.order_total,
    d.dim_row_id,
    d.customer_name
FROM dq_orders AS o
JOIN dq_customer_dim_current AS d
  ON d.customer_id = o.customer_id;

CREATE TEMP VIEW dq_left_customer_join AS
SELECT
    o.batch_id,
    o.order_id,
    o.customer_id,
    o.order_total,
    d.dim_row_id,
    d.customer_name
FROM dq_orders AS o
LEFT JOIN dq_customer_dim_current AS d
  ON d.customer_id = o.customer_id;
~~~

~~~sql
SELECT
    'SOURCE' AS stage,
    count(*) AS row_count,
    count(DISTINCT order_id) AS distinct_orders,
    sum(order_total) AS total_amount
FROM dq_orders
UNION ALL
SELECT 'INNER_JOIN',
       count(*),
       count(DISTINCT order_id),
       sum(order_total)
FROM dq_inner_customer_join
UNION ALL
SELECT 'LEFT_JOIN',
       count(*),
       count(DISTINCT order_id),
       sum(order_total)
FROM dq_left_customer_join;
~~~

| Stage | row_count | distinct_orders | total_amount |
|---|---:|---:|---:|
| **SOURCE** | **8** | **8** | **1,040** |
| **INNER_JOIN** | **8** | **7** | **1,110** |
| **LEFT_JOIN** | **9** | **8** | **1,190** |

**Comparing only `COUNT(*)` between SOURCE and INNER_JOIN yields a false PASS.** `COUNT DISTINCT order_id` in the joined output measures ID coverage, but it does not prove that SUM and fanout are under control.

### 6.6. Pinpoint Exact Lost and Multiplied Records

~~~sql
-- ID present in source but missing in INNER: O104.
SELECT o.order_id, o.customer_id, o.order_total
FROM dq_orders AS o
WHERE NOT EXISTS (
    SELECT 1
    FROM dq_inner_customer_join AS j
    WHERE j.batch_id = o.batch_id
      AND j.order_id = o.order_id
);

-- ID appearing more than once after INNER: O103.
SELECT
    batch_id,
    order_id,
    count(*) AS joined_occurrences
FROM dq_inner_customer_join
GROUP BY batch_id, order_id
HAVING count(*) > 1;

-- LEFT JOIN row with NULL dimension: O104.
SELECT order_id, customer_id, order_total
FROM dq_left_customer_join
WHERE dim_row_id IS NULL;
~~~

Recording **`order_id`, `batch_id`, source snapshot, reason code, and `match_count`** in the DQ report enables targeted remediation. A financial batch with mandatory invariants must still be BLOCKED even if only a few orders have issues.


### 6.7. 1:N JOIN With Lines: Distinguishing Valid Grain from Wrong Measure

~~~sql
SELECT
    o.batch_id,
    count(*) AS joined_line_rows,
    sum(l.line_amount) AS sum_line_amount,
    sum(o.order_total) AS naive_sum_order_total
FROM dq_orders AS o
JOIN dq_order_lines AS l
  ON l.batch_id = o.batch_id
 AND l.order_id = o.order_id
GROUP BY o.batch_id;
~~~

Expected:

~~~text
joined_line_rows     = 12
sum_line_amount      = 1040.00
naive_sum_order_total= 1890.00
~~~

**Twelve post-JOIN rows are not inherently wrong**: those are twelve valid `order_lines`. The mistake is summing **`order_total`**, whose grain is one order, over a result set whose grain has become **one row per order line**.

### 6.8. Aggregate Lines Back to Order Grain

~~~sql
CREATE TEMP VIEW dq_order_line_audit AS
WITH lines_per_order AS (
    SELECT
        batch_id,
        order_id,
        count(*) AS line_count,
        sum(line_amount) AS line_amount_total
    FROM dq_order_lines
    GROUP BY batch_id, order_id
)
SELECT
    o.batch_id,
    o.order_id,
    o.order_total,
    coalesce(l.line_count, 0) AS line_count,
    l.line_amount_total,
    CASE
        WHEN l.order_id IS NULL
            THEN 'FAIL_MISSING_LINES'
        WHEN l.line_amount_total <> o.order_total
            THEN 'FAIL_LINE_SUM'
        ELSE 'PASS_LINE_RECONCILIATION'
    END AS line_verdict
FROM dq_orders AS o
LEFT JOIN lines_per_order AS l
  ON l.batch_id = o.batch_id
 AND l.order_id = o.order_id;
~~~

~~~sql
SELECT
    batch_id,
    count(*) AS order_count,
    count(*) FILTER (
        WHERE line_verdict <> 'PASS_LINE_RECONCILIATION'
    ) AS invalid_line_orders,
    sum(order_total) AS source_total,
    sum(line_amount_total) AS line_total
FROM dq_order_line_audit
GROUP BY batch_id;
~~~

Expected:

~~~text
order_count        = 8
invalid_line_orders= 0
source_total       = 1040.00
line_total         = 1040.00
~~~

An order without lines returns **FAIL_MISSING_LINES** rather than coercing NULL to zero when the contract requires at least one line.

### 6.9. Detect Orphan Lines

The previous view starts from `orders`, so an `order_line` referencing a nonexistent order **could be omitted from the view**. You must check from the lines side as well:

~~~sql
SELECT
    l.batch_id,
    l.order_id,
    count(*) AS orphan_line_rows
FROM dq_order_lines AS l
LEFT JOIN dq_orders AS o
  ON o.batch_id = l.batch_id
 AND o.order_id = l.order_id
WHERE o.order_id IS NULL
GROUP BY l.batch_id, l.order_id;
~~~

Expected: **0 rows**. Never filter out orphans and check only surviving lines after a JOIN, as doing so hides completeness/uniqueness errors.

### 6.10. Safe Pre-Aggregation Pattern and a DISTINCT Trap

~~~sql
WITH line_totals AS (
    SELECT
        batch_id,
        order_id,
        sum(line_amount) AS line_total
    FROM dq_order_lines
    GROUP BY batch_id, order_id
)
SELECT
    o.order_id,
    o.order_total,
    l.line_total
FROM dq_orders AS o
LEFT JOIN line_totals AS l
  ON l.batch_id = o.batch_id
 AND l.order_id = o.order_id
ORDER BY o.order_id;
~~~

`line_totals` has at most **one row per order**, so the JOIN does not multiply source amounts. You still must verify **`line_total = order_total`** per order; merely avoiding row multiplication does not prove the detail data is accurate.

To avoid multiplying rows during dimension lookup, a transform that picks only **confirmed unique customer keys** is:

~~~sql
WITH unique_customers AS (
    SELECT
        customer_id,
        min(customer_name) AS customer_name
    FROM dq_customer_dim_current
    GROUP BY customer_id
    HAVING count(*) = 1
)
SELECT
    o.order_id,
    o.order_total,
    d.customer_name
FROM dq_orders AS o
LEFT JOIN unique_customers AS d
  ON d.customer_id = o.customer_id
ORDER BY o.order_id;
~~~

Here MIN does not pick between the two C03 rows because only groups with **`COUNT(*) = 1`** are kept. Both C03 and C04 still lack a valid dimension. The output preserves **8 orders and 1,040 USD**, yet **the batch remains BLOCKED**; this is only a **diagnostic candidate**, not a resolved data defect.

**Never use `SUM(DISTINCT order_total)`** to patch fanout. If two different orders share `amount = 100 USD`, `SUM(DISTINCT amount)` adds 100 instead of 200. A transaction's identity is **`order_id`**, not its dollar amount.

### 6.11. Batch Gate: Checking Source, Lines, Dimension, and Join Together

A JOIN result must not be published just because one metric looks reasonable. The independent manifest supplies expectations, while the **quality gate** consolidates all metrics into one consistent decision.

~~~sql
CREATE TEMP VIEW dq_batch_gate AS
WITH source_summary AS (
    SELECT
        batch_id,
        count(*) AS source_orders,
        sum(order_total) AS source_amount
    FROM dq_orders
    GROUP BY batch_id
),
match_summary AS (
    SELECT
        batch_id,
        count(*) FILTER (
            WHERE match_count = 0
        ) AS unmatched_orders,
        count(*) FILTER (
            WHERE match_count > 1
        ) AS multi_match_orders,
        sum(
            greatest(match_count - 1, 0)
        ) AS fanout_excess
    FROM dq_customer_matches
    GROUP BY batch_id
),
inner_summary AS (
    SELECT
        batch_id,
        count(*) AS inner_rows,
        count(DISTINCT order_id) AS inner_distinct_orders,
        sum(order_total) AS inner_amount
    FROM dq_inner_customer_join
    GROUP BY batch_id
),
left_summary AS (
    SELECT
        batch_id,
        count(*) AS left_rows,
        count(DISTINCT order_id) AS left_distinct_orders,
        sum(order_total) AS left_amount
    FROM dq_left_customer_join
    GROUP BY batch_id
),
lines_summary AS (
    SELECT
        batch_id,
        count(*) AS line_rows,
        sum(line_amount) AS line_amount
    FROM dq_order_lines
    GROUP BY batch_id
),
line_issues AS (
    SELECT
        batch_id,
        count(*) FILTER (
            WHERE line_verdict <> 'PASS_LINE_RECONCILIATION'
        ) AS invalid_line_orders
    FROM dq_order_line_audit
    GROUP BY batch_id
),
orphan_lines AS (
    SELECT
        l.batch_id,
        count(*) AS orphan_line_rows
    FROM dq_order_lines AS l
    LEFT JOIN dq_orders AS o
      ON o.batch_id = l.batch_id
     AND o.order_id = l.order_id
    WHERE o.order_id IS NULL
    GROUP BY l.batch_id
)
SELECT
    m.batch_id,
    m.expected_orders,
    coalesce(s.source_orders, 0) AS source_orders,
    m.expected_amount,
    coalesce(s.source_amount, 0) AS source_amount,
    m.expected_lines,
    coalesce(li.line_rows, 0) AS line_rows,
    coalesce(li.line_amount, 0) AS line_amount,
    coalesce(mm.unmatched_orders, 0) AS unmatched_orders,
    coalesce(mm.multi_match_orders, 0) AS multi_match_orders,
    coalesce(mm.fanout_excess, 0) AS fanout_excess,
    coalesce(i.inner_rows, 0) AS inner_rows,
    coalesce(i.inner_distinct_orders, 0) AS inner_distinct_orders,
    coalesce(i.inner_amount, 0) AS inner_amount,
    coalesce(l.left_rows, 0) AS left_rows,
    coalesce(l.left_distinct_orders, 0) AS left_distinct_orders,
    coalesce(l.left_amount, 0) AS left_amount,
    CASE
        WHEN m.is_final IS NOT TRUE
          OR m.reference_final IS NOT TRUE
            THEN 'UNKNOWN_NOT_FINAL'
        WHEN coalesce(s.source_orders, 0) <> m.expected_orders
          OR coalesce(s.source_amount, 0) <> m.expected_amount
            THEN 'FAIL_SOURCE_MANIFEST'
        WHEN coalesce(li.line_rows, 0) <> m.expected_lines
          OR coalesce(li.line_amount, 0) <> m.expected_amount
          OR coalesce(v.invalid_line_orders, 0) > 0
          OR coalesce(ol.orphan_line_rows, 0) > 0
            THEN 'FAIL_LINE_RECONCILIATION'
        WHEN coalesce(mm.unmatched_orders, 0) > 0
          OR coalesce(mm.multi_match_orders, 0) > 0
            THEN 'FAIL_CUSTOMER_CARDINALITY'
        WHEN coalesce(i.inner_rows, 0) <> m.expected_orders
          OR coalesce(i.inner_distinct_orders, 0) <> m.expected_orders
          OR coalesce(i.inner_amount, 0) <> m.expected_amount
            THEN 'FAIL_JOIN_RECONCILIATION'
        ELSE 'PASS_RELEASE'
    END AS batch_verdict
FROM dq_batch_manifest AS m
LEFT JOIN source_summary AS s
  ON s.batch_id = m.batch_id
LEFT JOIN match_summary AS mm
  ON mm.batch_id = m.batch_id
LEFT JOIN inner_summary AS i
  ON i.batch_id = m.batch_id
LEFT JOIN left_summary AS l
  ON l.batch_id = m.batch_id
LEFT JOIN lines_summary AS li
  ON li.batch_id = m.batch_id
LEFT JOIN line_issues AS v
  ON v.batch_id = m.batch_id
LEFT JOIN orphan_lines AS ol
  ON ol.batch_id = m.batch_id;
~~~

~~~sql
SELECT
    batch_id,
    expected_orders,
    source_orders,
    expected_amount,
    source_amount,
    line_rows,
    line_amount,
    unmatched_orders,
    multi_match_orders,
    fanout_excess,
    inner_rows,
    inner_distinct_orders,
    inner_amount,
    left_rows,
    left_distinct_orders,
    left_amount,
    batch_verdict
FROM dq_batch_gate;
~~~

Expected:

~~~text
source_orders=8, source_amount=1040.00
line_rows=12, line_amount=1040.00
unmatched_orders=1, multi_match_orders=1, fanout_excess=1
inner_rows=8, inner_distinct_orders=7, inner_amount=1110.00
left_rows=9, left_distinct_orders=8, left_amount=1190.00

batch_verdict=FAIL_CUSTOMER_CARDINALITY
~~~

**Why gate order matters:** If source or manifest is incomplete, there is no basis to conclude the JOIN is sound. If line reconciliation fails, fix that first. If customer cardinality fails, stop publication even though the INNER row count happens to equal 8.

In real systems, store **all rule verdicts/reason codes** alongside the primary `batch_verdict` so secondary or tertiary errors are not masked. This fixture omits checksums, source partitions, and SCD2 effective joins; add those according to your specific data contract.

### 6.12. Publication Must Guard Against Check-Then-Modify Races

~~~sql
SELECT
    batch_id,
    batch_verdict,
    batch_verdict = 'PASS_RELEASE' AS publish_allowed
FROM dq_batch_gate;
~~~

Expected: **`publish_allowed=false`**. In production, promoting diagnostic/clean candidates into consumer tables must use a **transaction or atomic snapshot switch** with an idempotency key and explicit snapshot. If source data mutates after gate evaluation but before commit (**TOCTOU**), revalidate the snapshot or use appropriate transaction isolation rather than trusting a prior run's verdict.

**Never INSERT failing JOIN outputs directly into published reporting tables.**


## 7. Java 17: Reconciling the Same Source and Cardinality Policy

The Java 17 program below uses **`BigDecimal`** for money, a **`Map`** keyed by order, and a **`List`** for the customer dimension table so duplicate C03 records are not accidentally overwritten. The inspector tracks source total, match counts, INNER/LEFT row counts, and line details separately.

The goal of this example is to **compute metrics and emit a verdict**, not write real rows to consumer tables. Production publication requires transactions/snapshots and audited run versions.

### 7.1. Complete Java 17 Program

~~~java
import java.math.BigDecimal;
import java.util.ArrayList;
import java.util.HashMap;
import java.util.HashSet;
import java.util.List;
import java.util.Locale;
import java.util.Map;
import java.util.Set;

public final class JoinAggregationBatchInspector {
    record Key(String batchId, String orderId) {}
    record LineKey(Key orderKey, int lineNo) {}

    record Order(
        Key key,
        String customerId,
        BigDecimal orderTotal
    ) {}

    record Customer(
        int dimRowId,
        String customerId,
        String customerName
    ) {}

    record Line(
        Key orderKey,
        int lineNo,
        BigDecimal lineAmount
    ) {}

    record Manifest(
        String batchId,
        int expectedOrders,
        BigDecimal expectedAmount,
        int expectedLines,
        boolean isFinal,
        boolean referenceFinal
    ) {}

    enum BatchVerdict {
        PASS_RELEASE,
        UNKNOWN_NOT_FINAL,
        FAIL_SOURCE_MANIFEST,
        FAIL_LINE_RECONCILIATION,
        FAIL_CUSTOMER_CARDINALITY,
        FAIL_JOIN_RECONCILIATION
    }

    static BigDecimal money(String value) {
        return new BigDecimal(value);
    }

    static Key key(String batch, String order) {
        return new Key(batch, order);
    }

    static Order order(
            String batch, String id,
            String customer, String amount) {
        return new Order(
            key(batch, id), customer, money(amount));
    }

    static Line line(
            String batch, String id, int lineNo,
            String amount) {
        return new Line(
            key(batch, id), lineNo, money(amount));
    }

    static void assertInt(
            String label, int actual, int expected) {
        if (actual != expected) {
            throw new AssertionError(
                label + ": expected " + expected +
                ", got " + actual);
        }
    }

    static void assertMoney(
            String label, BigDecimal actual, String expected) {
        if (actual.compareTo(money(expected)) != 0) {
            throw new AssertionError(
                label + ": expected " + expected +
                ", got " + actual);
        }
    }

    public static void main(String[] args) {
        String batch = "B-20261120-01";

        Manifest manifest = new Manifest(
            batch, 8, money("1040.00"), 12, true, true);

        List<Order> orders = List.of(
            order(batch, "O101", "C01", "100.00"),
            order(batch, "O102", "C02", "200.00"),
            order(batch, "O103", "C03", "150.00"),
            order(batch, "O104", "C04", "80.00"),
            order(batch, "O105", "C05", "120.00"),
            order(batch, "O106", "C06", "50.00"),
            order(batch, "O107", "C07", "300.00"),
            order(batch, "O108", "C08", "40.00")
        );

        // Do not use Map<String, Customer> directly:
        // it would hide that C03 has two dimension rows.
        List<Customer> customers = List.of(
            new Customer(1, "C01", "Lan"),
            new Customer(2, "C02", "Minh"),
            new Customer(3, "C03", "An-A"),
            new Customer(4, "C03", "An-B"),
            new Customer(5, "C05", "Hoa"),
            new Customer(6, "C06", "Binh"),
            new Customer(7, "C07", "Quan"),
            new Customer(8, "C08", "Vy")
        );

        List<Line> lines = List.of(
            line(batch, "O101", 1, "60.00"),
            line(batch, "O101", 2, "40.00"),
            line(batch, "O102", 1, "200.00"),
            line(batch, "O103", 1, "70.00"),
            line(batch, "O103", 2, "80.00"),
            line(batch, "O104", 1, "80.00"),
            line(batch, "O105", 1, "120.00"),
            line(batch, "O106", 1, "50.00"),
            line(batch, "O107", 1, "100.00"),
            line(batch, "O107", 2, "100.00"),
            line(batch, "O107", 3, "100.00"),
            line(batch, "O108", 1, "40.00")
        );

        Map<Key, Order> sourceById = new HashMap<>();
        for (Order o : orders) {
            if (!o.key().batchId().equals(batch)
                    || o.orderTotal().signum() < 0
                    || sourceById.putIfAbsent(
                        o.key(), o) != null) {
                throw new IllegalArgumentException(
                    "Source key invalid or duplicate: " + o.key());
            }
        }

        Map<String, List<Customer>> customerRows =
            new HashMap<>();
        for (Customer c : customers) {
            customerRows
                .computeIfAbsent(
                    c.customerId(),
                    ignored -> new ArrayList<>())
                .add(c);
        }

        Map<Key, List<Line>> linesByOrder =
            new HashMap<>();
        Set<LineKey> lineKeys = new HashSet<>();
        BigDecimal allLineAmount = BigDecimal.ZERO;
        int orphanLineRows = 0;

        for (Line l : lines) {
            if (!l.orderKey().batchId().equals(batch)
                    || l.lineNo() < 1
                    || l.lineAmount().signum() < 0
                    || !lineKeys.add(
                        new LineKey(l.orderKey(), l.lineNo()))) {
                throw new IllegalArgumentException(
                    "Line key/value invalid or duplicate: " + l);
            }
            linesByOrder
                .computeIfAbsent(
                    l.orderKey(), ignored -> new ArrayList<>())
                .add(l);
            allLineAmount = allLineAmount.add(l.lineAmount());

            if (!sourceById.containsKey(l.orderKey())) {
                orphanLineRows++;
            }
        }

        int matchedOrders = 0;
        int unmatchedOrders = 0;
        int multiMatchOrders = 0;
        int fanoutExcess = 0;
        int innerRows = 0;
        int leftRows = 0;
        int invalidLineOrders = 0;

        BigDecimal sourceAmount = BigDecimal.ZERO;
        BigDecimal innerAmount = BigDecimal.ZERO;
        BigDecimal leftAmount = BigDecimal.ZERO;
        BigDecimal naiveLineJoinAmount = BigDecimal.ZERO;

        for (Order o : orders) {
            int matches = customerRows
                .getOrDefault(o.customerId(), List.of())
                .size();

            if (matches == 0) unmatchedOrders++;
            else matchedOrders++;
            if (matches > 1) multiMatchOrders++;

            fanoutExcess += Math.max(matches - 1, 0);
            innerRows += matches;
            leftRows += Math.max(1, matches);

            sourceAmount = sourceAmount.add(o.orderTotal());
            innerAmount = innerAmount.add(
                o.orderTotal().multiply(
                    BigDecimal.valueOf(matches)));
            leftAmount = leftAmount.add(
                o.orderTotal().multiply(
                    BigDecimal.valueOf(Math.max(1, matches))));

            List<Line> orderLines =
                linesByOrder.getOrDefault(o.key(), List.of());

            BigDecimal lineTotal = BigDecimal.ZERO;
            for (Line l : orderLines) {
                lineTotal = lineTotal.add(l.lineAmount());
            }
            if (orderLines.isEmpty()
                    || lineTotal.compareTo(o.orderTotal()) != 0) {
                invalidLineOrders++;
            }

            // Intentionally wrong: SUM(order_total) after 1:N join.
            naiveLineJoinAmount = naiveLineJoinAmount.add(
                o.orderTotal().multiply(
                    BigDecimal.valueOf(orderLines.size())));

            System.out.printf(
                Locale.ROOT,
                "%s customer=%s matches=%d lines=%d amount=%s%n",
                o.key().orderId(),
                o.customerId(),
                matches,
                orderLines.size(),
                o.orderTotal());
        }

        int sourceOrderRows = orders.size();
        int innerDistinctOrders = matchedOrders;
        int leftDistinctOrders = sourceOrderRows;

        BatchVerdict verdict;
        if (!manifest.isFinal() || !manifest.referenceFinal()) {
            verdict = BatchVerdict.UNKNOWN_NOT_FINAL;
        } else if (sourceOrderRows != manifest.expectedOrders()
                || sourceAmount.compareTo(
                    manifest.expectedAmount()) != 0) {
            verdict = BatchVerdict.FAIL_SOURCE_MANIFEST;
        } else if (lines.size() != manifest.expectedLines()
                || allLineAmount.compareTo(
                    manifest.expectedAmount()) != 0
                || invalidLineOrders > 0
                || orphanLineRows > 0) {
            verdict = BatchVerdict.FAIL_LINE_RECONCILIATION;
        } else if (unmatchedOrders > 0
                || multiMatchOrders > 0) {
            verdict = BatchVerdict.FAIL_CUSTOMER_CARDINALITY;
        } else if (innerRows != manifest.expectedOrders()
                || innerDistinctOrders != manifest.expectedOrders()
                || innerAmount.compareTo(
                    manifest.expectedAmount()) != 0) {
            verdict = BatchVerdict.FAIL_JOIN_RECONCILIATION;
        } else {
            verdict = BatchVerdict.PASS_RELEASE;
        }

        // Cross-check against SQL and manual calculation.
        assertInt("source rows", sourceOrderRows, 8);
        assertInt("matched orders", matchedOrders, 7);
        assertInt("unmatched orders", unmatchedOrders, 1);
        assertInt("multi-matched orders", multiMatchOrders, 1);
        assertInt("fanout excess", fanoutExcess, 1);
        assertInt("inner rows", innerRows, 8);
        assertInt("inner distinct orders", innerDistinctOrders, 7);
        assertInt("left rows", leftRows, 9);
        assertInt("left distinct orders", leftDistinctOrders, 8);
        assertInt("line rows", lines.size(), 12);
        assertInt("orphan line rows", orphanLineRows, 0);
        assertInt("invalid line orders", invalidLineOrders, 0);

        assertMoney("source amount", sourceAmount, "1040.00");
        assertMoney("inner amount", innerAmount, "1110.00");
        assertMoney("left amount", leftAmount, "1190.00");
        assertMoney("sum(line_amount)", allLineAmount, "1040.00");
        assertMoney(
            "naive line JOIN SUM(order_total)",
            naiveLineJoinAmount, "1890.00");

        if (verdict !=
                BatchVerdict.FAIL_CUSTOMER_CARDINALITY) {
            throw new AssertionError(
                "Expected hold gate, got " + verdict);
        }

        System.out.println("SOURCE=8 IDs, 1040.00 USD");
        System.out.println("INNER=8 rows, 7 IDs, 1110.00 USD");
        System.out.println("LEFT=9 rows, 8 IDs, 1190.00 USD");
        System.out.println("LINES=12 rows, 1040.00 USD");
        System.out.println(
            "NAIVE_ORDER_TOTAL_AFTER_LINE_JOIN=1890.00 USD");
        System.out.println("BATCH_VERDICT=" + verdict);
        System.out.println("PUBLISH_BLOCKED");
    }
}
~~~

### 7.2. Expected Final Output

~~~text
O101 customer=C01 matches=1 lines=2 amount=100.00
O102 customer=C02 matches=1 lines=1 amount=200.00
O103 customer=C03 matches=2 lines=2 amount=150.00
O104 customer=C04 matches=0 lines=1 amount=80.00
O105 customer=C05 matches=1 lines=1 amount=120.00
O106 customer=C06 matches=1 lines=1 amount=50.00
O107 customer=C07 matches=1 lines=3 amount=300.00
O108 customer=C08 matches=1 lines=1 amount=40.00

SOURCE=8 IDs, 1040.00 USD
INNER=8 rows, 7 IDs, 1110.00 USD
LEFT=9 rows, 8 IDs, 1190.00 USD
LINES=12 rows, 1040.00 USD
NAIVE_ORDER_TOTAL_AFTER_LINE_JOIN=1890.00 USD
BATCH_VERDICT=FAIL_CUSTOMER_CARDINALITY
PUBLISH_BLOCKED
~~~

### 7.3. Limitations of the Java Example

- It accepts orders that already have **unique source identities**. Production must catch duplicates starting in raw staging rather than only throwing an exception.
- The map holding the customer dimension must contain a **List per customer**, not a single `Customer`, because a single-value Map would overwrite evidence of duplicates.
- Money uses **`BigDecimal`**, never `double`, when reconciling USD.
- Counting per order does not replace checking **the source manifest and reference freshness**.
- The fixture covers one batch and one current dimension snapshot; production must group by **`batch_id`, event time, metric version, partition, and source**.
- If the customer reference is not yet FINAL, a missing match requires **UNKNOWN** status rather than defaulting to FAIL.
- If a customer has multiple valid SCD2 versions, you must resolve the **match by effective date** before counting cardinality.
- Valid line amounts do not prove business correctness of the items; line-level validity, accuracy, and currency still require checks.
- The program does not write published outputs; it only **simulates the gate**. Transactional/atomic publication must be implemented separately.
- Additional test cases needed: source duplicates, duplicate and missing customer dimension rows, missing lines, orphan lines, wrong line amounts, late references, non-FINAL batches, and inconsistent manifests.


## 8. Preventing Data Loss and Multiplication in Pipelines

### 8.1. Mandatory Checkpoints

~~~mermaid
flowchart TD
    A["Manifest + source snapshot"] --> B["Raw staging and source uniqueness"]
    B --> C["Verify expected source IDs + total amount"]
    C --> D["Check dimension cardinality and effective time"]
    D --> E{"Does every order have exactly one customer match?"}
    E -->|No| F["Diagnostic + hold affected IDs"]
    E -->|Yes| G["JOIN at approved grain"]
    G --> H["Reconcile source/output ID set and multiplicity"]
    H --> I["Pre-aggregate lines to exact order grain"]
    I --> J["Reconcile SUM, counts, and group totals"]
    J --> K{"Batch-level publication gate"}
    F --> K
    K -->|PASS| L["Atomic publication"]
    K -->|FAIL/UNKNOWN| M["BLOCKED + quarantine + replay"]
    M --> B
~~~

Store an inventory at every stage:

1. **Intake:** expected file/partition/source count from an independent manifest, checksums, schema version, and cutoff.
2. **Source grain:** unique `order_id` count, raw duplicate rate, PAID status, currency, and source amount.
3. **Before JOIN:** dimension uniqueness by grain and valid time, unmatched source IDs, and reference FINAL status.
4. **After JOIN:** row count, distinct source IDs, zero/multiple matches, fanout excess, and amount delta.
5. **Before aggregation:** identify which measures are additive at the output grain; pre-aggregate lines.
6. **After aggregation:** expected groups, partition totals, numerators/denominators, and business reconciliation.
7. **Publication:** batch gate, finalization, snapshot/rule version, and atomic commit.

**Do not check only the final report.** A wrong report can originate from missing source rows, duplicate dimension keys, post-JOIN filters, or wrong-grain SUMs; checkpoints pinpoint where the discrepancy occurred.

### 8.2. Per-Key Quarantine and Batch Hold

| Source ID | Error | Action in Staging | Impact |
|---|---|---|---|
| O103 / C03 | Two matching customer rows | Store both `dim_row_ids` and reason MULTI_MATCH | Batch is BLOCKED |
| O104 / C04 | Missing dimension | Store orphan, wait for source/registry per policy | Batch is BLOCKED |
| O101/O102/O105–O108 | Valid dimension match | Clean candidate | Not published while gate fails |
| 12 order lines | Valid and balanced | Available for diagnostics | Cannot repair broken dimension |

Two specific orders have defects, yet **the entire batch must be held** if the consumer requires fully reconciled data. If another consumer permits partial output, a **separate contract** must specify source coverage, PROVISIONAL status, sample size, and revision handling.

### 8.3. Deduplicate Only on Verified Identity and Version

C03 has two dimension rows:

- If they are two **identical replays** with the same source ID/version, an idempotent dedupe policy can apply.
- If they are two **conflicting records** sharing the same current business key, source authority/version must be verified.
- If they are two **SCD2 records with non-overlapping effective intervals**, both may be valid; JOIN by event time.
- If two intervals **overlap**, fix the effective-dating history rather than arbitrarily picking the newest row.
- If the reference is incomplete, m=0 is **UNKNOWN_REFERENCE_LAG** rather than concluding the customer ID is wrong.

DISTINCT ON, MIN, MAX, or picking the first row merely masks the root cause when no business evidence confirms the winning record.

### 8.4. Compute Measures at Their Native Grain Without Losing Evidence

~~~sql
-- Compute order-level revenue independently of customer dimension.
SELECT
    batch_id,
    count(*) AS order_count,
    sum(order_total) AS total_amount
FROM dq_orders
GROUP BY batch_id;
~~~

This returns the exact **8 orders / 1,040 USD**, even while the dimension is broken. However, if a report groups by **customer segment**, do not assign O103 or O104 to a customer segment without evidence. Report **segment coverage, an UNKNOWN group, or hold** per the contract.

Similarly, pre-aggregating lines to one row per order only eliminates **fanout from joining lines**; you must still reconcile missing lines, orphan lines, currency, version, and line-total correctness.

## 9. Other Aggregation Traps

### 9.1. `COUNT(*)` Differs From `COUNT(column)` and `COUNT(DISTINCT key)`

| Count | Meaning | Trap |
|---|---|---|
| `COUNT(*)` | Counts all joined rows, including LEFT NULL-extended rows | Does not reveal how many dimension matches occurred |
| `COUNT(d.dim_row_id)` | Counts matched dimension rows | Suitable for computing m(o) |
| `COUNT(DISTINCT o.order_id)` | Counts source IDs in output | Does not by itself show how many times an ID was multiplied |
| `COUNT(DISTINCT d.customer_id)` | Counts customer IDs | Multiple orders can belong to one customer |

Use these counts **together**, never in isolation.

### 9.2. SUM, AVG, and Ratios Must Share the Same Grain

- `SUM(order_total)` must sum once per order.
- `SUM(line_amount)` is valid at line grain if lines were not multiplied by another JOIN.
- `AVG(order_total)` after a 1:N JOIN becomes a mean **weighted by line count** per order rather than the true per-order average.
- Averaging group averages does not yield the overall average when groups have different sizes; store **eligible SUM and COUNT**.
- A refund/return ratio requires the same population in numerator and denominator; duplicates on one side distort the ratio.
- `COUNT DISTINCT order_id` across partitions is not always additive if an ID can appear in multiple partitions.

The metric contract must declare whether each **measure is additive, semi-additive, or non-additive** along each dimension, along with allocation rules across multiple categories.

### 9.3. `GROUP BY` Shows Only Groups That Have Data

If a channel, customer tier, or day **disappears completely** after an INNER JOIN, `GROUP BY` returns only surviving groups. Missing groups cannot be detected without an **expected registry × period** universe.

Construct the expected universe independently, LEFT JOIN the aggregated result, and distinguish **NULL (no data yet)** from **observed zero**.

### 9.4. `WHERE`/`HAVING` Can Hide Orphans

Placing a filter on a dimension column in WHERE after a LEFT JOIN drops orphans before aggregation. HAVING only filters already-formed groups and never materializes absent groups.

Always include an **anti-join check for dropped source IDs**, expected group keys, and reason codes before applying business filters.

### 9.5. NULL Does Not Equal Zero

SUM ignores NULLs, `COUNT(column)` counts only non-NULLs, and `COUNT(*)` counts rows. If an order has no lines because data arrived late, a **NULL `line_total` does not equal a verified 0 USD**.

Never apply COALESCE prematurely to turn missing data into zero and treat the reconciliation as passing.

### 9.6. Matching SUMs Can Still Mask Errors

One dropped 100 USD order and another 100 USD order duplicated once produce **`amount delta = 0`**. The grand total looks right while the **ID set, per-customer breakdown, and lineage are all wrong**.

Therefore, you need **ID sets, per-key cardinality, measure sums, source coverage, reference maturity, and business invariants**. No single total proves every dimension of data quality.


## 10. Late Data, SCD2, and Replay

### 10.1. Temporary Unmatched Rows Are Not Permanent Errors

Order O104 may arrive before customer C04 reaches the dimension. If the contract permits a **15-minute sync lag**, early checks must record:

~~~text
order_id=O104
customer_id=C04
observed_matches=0
reference_maturity=PROVISIONAL
reference_watermark=...
as_of=...
verdict=UNKNOWN_REFERENCE_LAG
publication=HOLD
~~~

After the cutoff, if the reference source is FINAL and C04 is still absent, transition to **FAIL_UNMATCHED_CUSTOMER** per policy. When C04 arrives late, **re-evaluate the snapshot and create a run revision**; do not erase the audit trail showing data was insufficient earlier.

### 10.2. Verifying SCD Type 2 Validity

An SCD2 dimension can store multiple valid versions of the same customer. You must clearly define **[valid_from, valid_to)**:

- **Overlap:** two versions both effective at `event_at` → can multiply orders.
- **Gap:** no version effective at `event_at` → can drop orders.
- **Boundary:** consistently use start-inclusive, end-exclusive bounds.
- **Timezone:** compare timestamps with unified instant/timezone semantics.
- **Late correction:** a new snapshot does not automatically replace previously released verdicts.

Do not attach current attributes to historical facts if reporting requires customer state **at order placement time**.

### 10.3. Source Remediation and Audited Replay

Once the customer source confirms the valid version for C03 and adds C04:

1. Preserve the failed snapshot and incident ID.
2. Fix the source dimension/correction version with evidence; do not delete audit history.
3. Re-run matching to confirm **m(O103) = 1** and **m(O104) = 1**.
4. Recalculate SUM, count distinct, line reconciliation, and manifest gates.
5. Publish only if all mandatory checks pass.
6. Publish via a transaction/snapshot carrying an **idempotency key**.
7. If consumers already used incorrect numbers, issue a **revision** and notify impacted consumers.

Never patch a report from 1,110 down to 1,040 by merely subtracting 70 while per-customer figures remain broken.

### 10.4. Replay Can Create New Fanout

A retry re-inserting an already-published order can multiply rows. Require stable identity via **`source_system + batch_id + order_id + version`**, distinguish identical replays from genuine corrections, enforce unique constraints/upserts, use transactions or atomic snapshot switches, and record **`supersedes_run_id`**. Making a Java function "exactly-once" does not guarantee end-to-end exactly-once across queues, databases, and consumers.

## 11. Monitoring, Alerting, and Batch Control History

### 11.1. Cause-Based Alert Routing

| Signal | Illustrative Priority | Action / Owner |
|---|---|---|
| Manifest missing source/partition | HIGH/BLOCK | Ingestion reconciles manifest/cutoff |
| Unmatched keys spike after deploy | HIGH | Reference owner checks mapping/watermark |
| Multiple matches on required dimension | HIGH/BLOCK | Dimension owner checks uniqueness/SCD2 |
| INNER rows equal source but distinct IDs drop | CRITICAL | Platform investigates loss + fanout |
| Post-JOIN SUM differs from ledger | CRITICAL | Data owner checks cardinality/currency |
| Line total diverges from order total | HIGH/BLOCK | Line source owner checks missing/duplicate lines |
| Fanout excess increases | HIGH | Pipeline owner checks JOIN predicates |
| UNKNOWN reference exceeds SLA | HIGH | Registry owner checks freshness |
| Published batch requires restatement | AUDIT | Consumer and data owner receive correction |
| Quarantine backlog grows | MEDIUM/HIGH | DQ operations resolves incidents |

Priority depends on **consumer/business impact**. Financial data may require BLOCK on even the smallest discrepancy; best-effort telemetry may allow partial output with coverage metadata if permitted by contract.

### 11.2. Store Multiple Gate Verdicts Instead of a Single FAIL

~~~text
SOURCE_MANIFEST:
  PASS / FAIL / UNKNOWN_SOURCE

REFERENCE_MATURITY:
  FINAL / PROVISIONAL / UNKNOWN

CUSTOMER_CARDINALITY:
  PASS / FAIL_UNMATCHED / FAIL_MULTIPLE / UNKNOWN_LAG

LINE_RECONCILIATION:
  PASS / FAIL / UNKNOWN_NOT_COMPLETE

JOIN_ID_COVERAGE:
  distinct_output_ids / expected_source_ids

AGGREGATE_RECONCILIATION:
  source_amount / output_amount / delta

PUBLICATION:
  PASS_RELEASE / BLOCKED / PENDING
~~~

A batch can suffer from missing dimensions and row multiplication simultaneously. If you store only one primary batch verdict, operations still need accompanying **reason codes and affected IDs** to fix both defects.

### 11.3. History Needed to Reproduce a Run

~~~text
evaluation_run_id
batch_id / source_snapshot_id / dimension_snapshot_id
metric_id / metric_version / rule_version
event_time_zone / as_of / finalized_at
expected_orders / observed_source_orders
source_distinct_order_ids / source_total_amount
matched_order_ids / unmatched_order_ids
multi_matched_order_ids / fanout_excess_rows
inner_output_rows / inner_distinct_ids / inner_amount
left_output_rows / left_distinct_ids / left_amount
expected_line_rows / observed_line_rows / line_total
invalid_line_orders / orphan_line_rows
record_reason_codes / diagnostic pointers
gate_verdicts / primary_batch_verdict
publication_status / published_at
owner / incident_id / revision / supersedes_run_id
~~~

Storing only error rates without **numerators, denominators, source snapshots, grain, and rule versions** makes reproducing results difficult. Logs should hold secure pointers rather than unnecessary PII.

### 11.4. Release Rules

- Keep diagnostic JOINs and clean candidates in staging; do not publish prematurely.
- Evaluate gates on the **exact same snapshot** that will be published.
- Preserve FINAL/PROVISIONAL status and coverage in consumer metadata.
- Use atomic transactions or snapshot switches; never expose partial batches.
- Corrections/backfills create revisions without erasing history.
- Keep replays idempotent and verify both source and target.
- If the defect is in JOIN code, prepare a deployment rollback rather than only patching the dimension.

Fewer fanout alerts **do not prove** better data if source rows were dropped or unmatched groups were excluded from the denominator. Always monitor **completeness, validity, accuracy, consistency, uniqueness, and timeliness** independently.


## 12. Practice Exercises and Scenarios

### Exercise 1 — Lock In Grain Before JOIN

A report needs **one row per order** and `SUM(order_total)`. The `order_lines` source can have three lines per order. Can you JOIN directly and compute `SUM(order_total)`? Identify the grain and proper approach.

### Exercise 2 — Errors Offsetting in Row Count

The source has eight orders. O103 has two dimension matches, O104 has zero matches, and the remaining six orders each match once. Compute total rows after INNER JOIN, distinct source IDs after INNER JOIN, and the number of lost IDs.

### Exercise 3 — Totals After INNER and LEFT

Source total = 1,040 USD. O103 is 150 USD and multiplied once; O104 is 80 USD and dropped in INNER. Compute `SUM(order_total)` after INNER, after LEFT, and both amount deltas.

### Exercise 4 — Coverage and Fanout

Out of eight source orders: one is unmatched and one is multi-matched with two matches. Compute **matched key coverage**, **unmatched key rate**, **multi-match key rate**, **fanout excess**, and **LEFT row expansion**.

### Exercise 5 — `COUNT(*)` in LEFT JOIN

An order has no matching customer dimension. What is `COUNT(*)` for that LEFT JOIN group? What is `COUNT(d.dim_row_id)`? Which function accurately measures dimension matches?

### Exercise 6 — Does `DISTINCT` Fix Amount Errors?

After joining a duplicate dimension, an engineer uses `SUM(DISTINCT order_total)` and sees a value close to source. Why is this not a valid fix? Give an example with two orders sharing the same amount.

### Exercise 7 — Aggregating `order_lines`

The dataset has 12 `order_lines` with `SUM(line_amount) = 1,040 USD` and source `SUM(order_total) = 1,040 USD`. After joining orders → lines, `SUM(o.order_total) = 1,890 USD`. Identify which SUMs are valid and the overcount.

### Exercise 8 — Switching from INNER to LEFT

Switching from INNER to LEFT preserves all order IDs. Is that sufficient to declare the batch PASS? What else must be checked?

### Exercise 9 — `WHERE` Clause Dropping Records

A query LEFT JOINs a dimension on `customer_id`, followed by `WHERE d.is_active = true`. If an order lacks a dimension row, what happens? How do you preserve orders while restricting to active dimension records?

### Exercise 10 — Joining Multiple 1:N Tables

An order has three lines and two promotions. Joining both on `order_id` can produce how many rows? Why can you not sum the full revenue per row? What rule is needed to allocate revenue across promotions?

### Exercise 11 — Temporal SCD2

Customer C03 has two dimension versions. An order has `event_at` falling right on a version transition timestamp. Which temporal condition avoids matching both? What verdict applies if two validity intervals genuinely overlap?

### Exercise 12 — Late-Arriving Reference

An order needs customer C04, but the customer source is not yet FINAL and is still within sync SLA. Should you assign `FAIL_UNMATCHED_CUSTOMER`, `UNKNOWN_REFERENCE_LAG`, or `PASS`? When can the verdict change?

### Exercise 13 — Manifest Reports Missing Source Data

The independent manifest expects eight orders, yet source staging received only seven; joining those seven orders matches all cleanly with no fanout. Can you publish because JOIN cardinality passed? Name the violated quality dimension.

### Exercise 14 — Balanced Amount Still Hides Loss/Multiplication

A source drops a 100 USD order after INNER JOIN while simultaneously duplicating another 100 USD order. Final SUM still equals source SUM. What evidence proves the result is still wrong?

### Exercise 15 — `SUM` and `AVG` Across Different Grains

Orders A and B have `order_total` 100 and 300 respectively. A has one line and B has three lines. What is the average `order_total` at **order grain**? What is the average taken after joining lines? Why do they differ?

### Exercise 16 — Safe Remediation and Release

Once the source confirms one valid C03 record at event time and adds C04, what must you do before publishing? List the required gates, snapshot, idempotency, and audit records.

### Exercise 17 — Runbook for Post-Deploy Fanout Spike

Last week `fanout_excess = 0`; immediately after changing JOIN logic, `fanout_excess` spikes across several batches while source `order_count` stays unchanged. Propose steps to isolate the cause, block release, roll back, and recompute.

### Exercise 18 — Metric Contract Proposal

Design the minimum fields for an **`ORDER_CUSTOMER_JOIN_DQ`** control: grain, numerator/denominator, expected population, window, source/reference snapshots, thresholds, P/F/UNKNOWN, owner, severity, and downstream remediation.

### Answers and Hints

1. **Do not sum `order_total` directly after a 1:N JOIN.** The measure is order-level, while the post-JOIN output is line-level. Keep one record per order or pre-aggregate lines to order grain first; use `SUM(line_amount)` at line grain and reconcile line totals.
2. INNER rows = **6×1+2+0 = 8**; distinct source IDs = **7**; lost **O104**. A row count of 8 **does not prove PASS**.
3. INNER = **1,040 − 80 + 150 = 1,110 USD** (delta **+70**). LEFT = **1,040 + 150 = 1,190 USD** (delta **+150**).
4. Matched coverage = **7/8 = 87.5%**; unmatched = **1/8 = 12.5%**; multi-match = **1/8 = 12.5%**; excess = **1 row**; LEFT expansion = **9/8 = 1.125**.
5. `COUNT(*)` = **1** due to the LEFT NULL-extended row; `COUNT(d.dim_row_id)` = **0**. You must count a non-null dimension column to measure matches.
6. **No.** `DISTINCT` on amount collapses different orders sharing the same value. Two 100 USD orders must contribute **200 USD**, whereas `SUM(DISTINCT amount)` only sums 100.
7. `SUM(line_amount) =` **1,040 USD** is valid at line grain; `SUM(source order_total) =` **1,040 USD** is valid at order grain; `SUM(o.order_total)` after line JOIN is **1,890 USD**, an overcount of **+850 USD**.
8. **Not sufficient.** LEFT preserves order IDs, yet O103 is still multiplied; check m(o), distinct IDs, fanout excess, SUM after LEFT, manifest/source completeness, and reference maturity.
9. `WHERE d.is_active = true` removes unmatched rows (NULL), causing loss. Move the predicate into **`ON`** to keep fact rows and flag unmatched ones; the JOIN predicate still requires uniqueness verification.
10. **3×2 = 6 rows**. Do not sum the full amount per row because it gets multiplied. You need a **business allocation policy** or separate grain-accurate metrics with allocation weights.
11. Join on `customer_id` and **`event_at >= valid_from AND event_at < valid_to`** in a consistent timezone. If overlapping versions produce two matches, emit **`FAIL_MULTIPLE_EFFECTIVE_VERSIONS`** or hold per policy.
12. **`UNKNOWN_REFERENCE_LAG`**, hold the row, and track watermark/SLA. Transition to FAIL only after the cutoff passes with complete reference verification and no match; assign PASS when exactly one valid match exists.
13. **No.** Source completeness **7/8** violates the manifest even though JOIN cardinality passes on the seven remaining rows; the batch needs hold/backfill and reconciliation.
14. SUM conservation is insufficient. The **distinct source ID set**, per-key match counts, unmatched IDs, and multi-matched IDs still expose the loss/multiplication along with per-customer/group errors.
15. At order grain: **(100 + 300)/2 = 200**. After line JOIN: **(100 + 300 + 300 + 300)/4 = 250**; the denominator became line count, weighting orders by their number of lines.
16. Keep the failed snapshot and source correction, verify m(o)=1 for every order, reconcile manifest, line totals, ID set, and SUM; run the gate on the same snapshot; publish atomically only on PASS; store rule version, idempotency key, and revision.
17. Check deploy history, ON predicates, source/reference snapshots, dimension uniqueness, SCD2 overlaps, and `match_count` distribution; mark violated batches **BLOCKED**; roll back JOIN code and run idempotent replay with a run revision, notifying consumers.
18. Include **`metric_id/version`, `grain=(batch_id,order_id)`, `expected_source_ids`, source/reference snapshots, `event_time/as_of`, matched/unmatched/multi-match numerators, denominator, fanout excess, source/output totals, rule threshold, gate verdict, owner, source SLA, and incident/replay metadata**.

## 13. Pre-Publication Batch Control Checklist

- [ ] Defined **source grain, output grain, and expected cardinality** for every JOIN.
- [ ] Obtained an **independent manifest** with full expected sources/partitions/dates.
- [ ] Captured **source order IDs** and total measures prior to transformations.
- [ ] Checked **duplicate source keys** before building the clean fact table.
- [ ] Verified dimension **business key uniqueness** at the proper effective time.
- [ ] Distinguished **truly missing unmatched rows** from **UNKNOWN due to late references**.
- [ ] Computed **m(o) for each source ID**, not merely total row counts.
- [ ] Persisted **unmatched IDs, multi-matched IDs, and fanout excess**.
- [ ] Verified **distinct source IDs after JOIN** are conserved.
- [ ] Reconciled **SUM(order_total)** before and after at **exact order grain**.
- [ ] Identified **valid 1:N JOINs** and avoided summing order-level measures at line grain.
- [ ] Checked **order_line totals, orphan lines, missing lines, and line PK**.
- [ ] Avoided using **DISTINCT ON, MAX/MIN, SUM(DISTINCT amount)** to mask conflicting data.
- [ ] Prevented **LEFT JOIN + WHERE on dimension** from accidentally dropping unmatched rows.
- [ ] Defined policy for **SCD2 overlap/gap, timezone, and business effective date**.
- [ ] Recorded **PASS/FAIL/UNKNOWN**, numerators/denominators, and source/reference maturity.
- [ ] Enforced a **batch gate** that refuses to publish clean candidates when the whole batch fails.
- [ ] Provided **diagnostic/quarantine storage, owner, SLA, idempotent replay, and audit revisions**.
- [ ] Stored **source snapshot, dimension snapshot, rule version, run ID, and publication state**.
- [ ] Cross-checked SQL and Java on **offsetting loss+fanout, 1:N, SCD2, and late data** fixtures.
- [ ] Evaluated **completeness, validity, accuracy, consistency, uniqueness, and timeliness** independently before declaring a batch clean.

**Conclusion:** Controlling data loss and multiplication in JOIN and GROUP BY requires **thinking in terms of grain, identity, and measure additivity**, not merely comparing pre- and post-JOIN `COUNT(*)`. One dropped record and one multiplied record can cancel out both row counts and total revenue. By auditing per-source-key matches, reconciling against manifests, measuring fanout, preserving measures at their native grain, and enforcing a **batch publication gate with SQL/Java, audit trails, and replay**, the **DATA_QUALITY** team catches genuine discrepancies before distorted figures reach business reports.
