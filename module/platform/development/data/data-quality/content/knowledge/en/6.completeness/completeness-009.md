# Assessing the Impact of Missing Data on Aggregations

## Objectives and Context

In the **Completeness** chapter of the **DATA_QUALITY** module, detecting a `NULL` column or a lost record is only step one. Data consumers also need to know **how missingness alters aggregate results and business decisions**.

A dashboard may execute cleanly and display 320 thousand VND in revenue while true source data holds 1,200 thousand VND for the same period in this lesson's example. The problem goes beyond `NULL` percentages: entire orders and an entire sales channel may be missing, distorting `SUM`, `AVG`, `COUNT`, conversion rates, and trends. Conversely, a missing field may not affect the metric under examination if that field falls outside its applicability condition.

This lesson sits within `DATA_QUALITY`: evaluating quality across **completeness, validity, accuracy, consistency, uniqueness, and timeliness**, with hands-on **data profiling, metrics and rules, SQL/Java, failed-record handling, and pipeline monitoring**. Here, the focus is turning missing-data findings into a **verifiable impact assessment** on aggregations.

After this lesson, learners can:

1. Distinguish the effects of **missing values**, **missing records**, and **missing scope** on calculations.
2. Predict the behavior of `COUNT`, `SUM`, `AVG`, `MIN`, `MAX`, `COUNT DISTINCT`, `GROUP BY`, and ratios when `NULL`s or dropped records occur.
3. Define **grain**, expected set, denominator, and closing window before quantifying impact.
4. Reconcile source and target in **PostgreSQL**, quantify variances, and break them down by channel.
5. Apply **sensitivity analysis / conditional value bounds** when missing values are unknown.
6. Use **Java 17** to profile missingness and flag untrustworthy aggregates.
7. Design alerting, quarantine, backfill, and **provisional / final** publication workflows.

> **Core question:** "How much data is missing?" must be followed by "**Which slice is missing, which calculation shifts, how large can the error be, and which decision is at risk?**"

## 1. Why Can't Quality Be Measured Solely on Received Rows?

Suppose a system pulls orders from WEB, APP, and STORE. Target receives WEB and part of APP; STORE delivers nothing. Every monetary amount on rows **that reached target** may be validly formatted, yet total aggregated revenue is understated because STORE's amounts are absent.

To see the risk, separate the layers:

| Control Layer | Question | What Can Be Masked |
|---|---|---|
| **Expected scope** | Which channels, dates, regions, or transaction types must appear? | STORE channel missing so `GROUP BY` omits STORE rows |
| **Expected records** | How many orders/events must be loaded? | Order A02 exists at source yet never reached warehouse |
| **Required values** | Among arrived records, are fields used in calculations populated? | Order W02 arrived at target yet `amount` is `NULL` |
| **Eligible set** | Which records enter the aggregation? | Revenue sums only `PAID` orders, not `PENDING` |
| **Value trustworthiness** | Do arrived values match source and currency rules? | Complete yet `amount` differs from actual payment |
| **Evaluation time** | Is absence true loss or late arrival? | Report finalized before watermark/grace period |

Three distinct issues can each reduce observed total revenue:

- **Missing value:** order arrived, yet amount was not supplied.
- **Missing record:** entire order is absent from target data.
- **Missing scope:** an expected group/channel was skipped, potentially spanning many records.

They require **separate metrics** because recovery differs: fix values from source, backfill missing records, or restore an un-ingested source/partition.

~~~mermaid
flowchart TD
    A["Scope contract<br/>date + channel + source"] --> B["Expected record list"]
    B --> C["Records received at target"]
    C --> D["Eligible values for aggregation"]
    D --> E["SUM, AVG, COUNT, ratios,<br/>breakdowns, and trends"]
    A -. "Missing scope" .-> X["Group fails to appear"]
    B -. "Missing records" .-> Y["Source key never arrives"]
    C -. "Missing values" .-> Z["Field is NULL/blank"]
    X --> F["Distorted result"]
    Y --> F
    Z --> F
    F --> G["Business decision at risk"]
~~~

## 2. Understanding How Aggregate Functions Handle `NULL`

In SQL, **`NULL` means no known value**, not automatically zero. Most standard aggregate functions ignore `NULL` arguments; `COUNT(*)` is the key exception.

| PostgreSQL Aggregate | When Attribute Value Is `NULL` | Interpretation Risk |
|---|---|---|
| **`COUNT(*)`** | Counts rows even when fields are `NULL` | Sees expected row count yet hides how many rows carry values |
| **`COUNT(amount)`** | Counts only non-`NULL` `amount` rows | Count may be lower than `COUNT(*)` |
| **`SUM(amount)`** | Sums non-`NULL` amounts; returns `NULL` if none are non-`NULL` | Total lacks missing contributions; group `NULL` may be coerced to display 0 |
| **`AVG(amount)`** | Divides sum of non-`NULL` amounts by **count of non-`NULL` amounts** | Denominator shrinks; average can shift **up or down** |
| **`MIN/MAX(amount)`** | Considers only non-`NULL` values | May miss true extremes |
| **`COUNT(DISTINCT x)`** | Counts distinct non-`NULL` values of `x` | Missing a group/category lowers distinct count |
| **`GROUP BY channel`** | Places `channel IS NULL` rows into one `NULL` group; never generates **completely absent** groups | STORE vanishes from result table |
| **Ratio A/B** | Depends on eligible sets and counts of both A and B | Missing records can skew numerator and denominator at different rates |

Two seemingly similar queries can behave very differently:

~~~sql
SELECT count(*) AS received_paid_rows,
       count(amount) AS paid_rows_with_amount,
       sum(amount) AS observed_paid_sum,
       avg(amount) AS observed_paid_avg
FROM target_orders
WHERE payment_state = 'PAID';
~~~

This query uses the tables built in Section 4. If target has 3 `PAID` orders yet only 2 have `amount`, results are **3, 2, 320, 160** (monetary unit here is thousand VND). `AVG` uses denominator **2**, not 3 and not all expected `PAID` orders from source.

Common misconceptions:

1. **`SUM` ignoring `NULL` does not mean `NULL = 0`.** The unknown value could be 80, 800, or anything else.
2. **`COALESCE(amount, 0)`** replaces missingness with zero and injects a new assumption; valid only when business defines missing as 0.
3. **`COALESCE(SUM(amount), 0)`** renders a number yet hides the distinction between "truly zero revenue" and "no amounts received". Display data status alongside.
4. **`AVG` can bias upward or downward** depending on which values were lost; never assume "missing data always lowers the average".
5. **`GROUP BY` never synthesizes absent groups.** An expected-group catalog must be supplied independently to test scope coverage.

### 2.1. Which Metric Types Are Distorted by Missing Data?

| Metric Type | Example | Possible Direction of Bias |
|---|---|---|
| **Totals** | Total `PAID` revenue | Missing positive amounts understate observed total; with negative refunds, direction can vary |
| **Counts** | Orders, customers, events | Missing records lower counts; duplicates artificially inflate them |
| **Averages** | Average order value | Losing high-value orders lowers it; losing low-value orders raises it |
| **Ratios** | Share of `PAID`/total orders | Direction depends on which status group dropped and effects on numerator/denominator |
| **Extremes** | Largest/smallest transaction | Missing extreme transactions makes `MIN/MAX` unrepresentative |
| **Percentiles** | P50/P95 processing latency | If slowest events are lost, P95 looks artificially better |
| **Distinct counts** | Number of active channels/customers | Completely missing groups reduce distinct category counts |
| **Trends** | Today vs. yesterday revenue | Coverage differences across two days create fake rises or drops |

**Values on observed rows may still be accurate**, yet the aggregate does not represent the full business scope. Label clearly between "observed total from arrived rows" and "confirmed full-period total" whenever they differ.

## 3. Designing the Impact Assessment

Before quantifying loss or estimating bounds, document the aggregation contract.

| Component | Decision Needed | Example in Lesson |
|---|---|---|
| **Consumer / decision** | Who acts on the numbers? | Accounting closing daily revenue; operations tracking channels |
| **Grain** | What does one row represent? | One record per `order_id` in daily snapshot |
| **Time window** | Event date, ingestion date, or snapshot date? | Business date 2026-11-05 (`Asia/Ho_Chi_Minh`) |
| **Scope** | Which groups must be present? | WEB, APP, STORE |
| **Eligible set** | Which transactions enter revenue? | Only `payment_state = PAID` |
| **Value / unit** | Which field is summed and in what unit? | `amount`, in **thousand VND**, assumed single currency |
| **Expected source** | Who holds reliable records/values to reconcile? | Source order ledger and channel registry |
| **Completion** | When is the reporting period sealed? | After approved late-arrival grace window |
| **Missingness handling** | Publish, delay, or mark provisional? | Hold provisional version and alert when channels missing |

Each completeness metric needs its own denominator:

~~~text
Value completeness:
  D_value = arrived PAID orders required to carry amount
  P_value = orders in D_value with amount supplied
  Rate    = P_value / D_value

Paid-record coverage:
  D_record = expected PAID order keys at source
  P_record = source PAID keys found at target
  Rate     = P_record / D_record

Scope coverage:
  D_scope = channels/partitions required by contract
  P_scope = channels/partitions with confirmed complete delivery
  Rate    = P_scope / D_scope
~~~

For a rule "`PAID` must have `amount`", **`PENDING`** records are **`NOT_APPLICABLE`**. Records with `NULL` or unknown payment status belong to **`UNKNOWN_ELIGIBILITY`** for the `PAID` rule—never treat them as `PENDING`. When denominator is 0, return **`N/A`**, never default to 100%.

**Completeness rates are not revenue error rates.** Two `PAID` orders missing `amount` could carry very little or very large money. Quantifying financial impact requires **reconciled reference values**, **valid bound information**, or an **estimation model with explicitly disclosed assumptions**.

## 4. Running Example: Missing Data Distorts a Revenue Report

Suppose an authoritative order ledger records nine orders on **2026-11-05** across three channels. Here only `PAID` counts toward revenue; monetary amounts are in **thousand VND**. Source data here serves as **synthetic reference evidence** so learners can reconcile and verify calculations.

| Order | Channel | Status | Source Amount | At Target? | Target Amount |
|---|---|---|---:|---|---:|
| W01 | WEB | PAID | 120 | Yes | 120 |
| W02 | WEB | PAID | 80 | Yes | **NULL** |
| W03 | WEB | FAILED | 60 | Yes | 60 |
| A01 | APP | PAID | 200 | Yes | 200 |
| A02 | APP | PAID | 150 | **No** | — |
| A03 | APP | PENDING | 90 | Yes | 90 |
| S01 | STORE | PAID | 300 | **No** | — |
| S02 | STORE | PAID | 250 | **No** | — |
| S03 | STORE | PAID | 100 | **No** | — |

**Source:** 9 orders; 7 `PAID` orders; total `PAID` revenue **1,200 thousand VND**; mean revenue per `PAID` order **1,200/7 ≈ 171.43 thousand VND**.

**Target:** 5 orders; 3 `PAID` orders (W01, W02, A01), with W02 missing `amount`; sum of **known** `PAID` amounts is **120 + 200 = 320 thousand VND**. `AVG(amount)` at target sees only 2 values, returning **320/2 = 160 thousand VND**.

| Measurement | Result | Meaning |
|---|---:|---|
| Full-period record coverage | 5/9 = **55.56%** | Missing 4 source orders |
| `PAID` order coverage | 3/7 = **42.86%** | Only 3/7 `PAID` orders reached target |
| `amount` completeness on arrived `PAID` | 2/3 = **66.67%** | One arrived order has `amount` NULL |
| Coverage of channels with data at target | 2/3 = **66.67%** | STORE completely absent |
| Observed target `PAID` total | **320** | Known contribution only |
| Source `PAID` total | **1,200** | Reference truth for this example |
| Variance vs. source | **880**, i.e., **73.33%** of source | From 1 `NULL` value and 4 unarrived `PAID` orders |
| Target `PAID` `AVG` | **160** | `AVG` divides only by 2 non-`NULL` values |
| Source `PAID` `AVG` | **171.43** | Mean across all 7 `PAID` orders |

Total variance **880** breaks down as: W02 missing value **80**, A02 missing record **150**, and entire STORE channel missing **300 + 250 + 100 = 650**. Thus:

~~~text
Impact from missing value on arrived record:           80
Impact from unarrived APP order:                      150
Impact from completely absent STORE channel:          650
                                                   ------
Total variance vs. reliable source:                   880
Observed contribution at target:                      320
True total in this example:                         1,200
~~~

**Interpretation warning:** All 880 variance can be attributed to missing data **in this example** because arrived values match source, grain is exact, and zero duplicates exist. In real projects, total variance can also arise from wrong values, currency conversion, mismatched time windows, refunds, JOIN fan-out, or calculation bugs. Rule out those causes before attributing everything to missingness.

### 4.1. Same Data, Yet Ratios Answer Different Questions

Share of `PAID` across all orders:

- At **source**: 7/9 = **77.78%**.
- At **target**: 3/5 = **60.00%**.

Target lost many `PAID` orders from STORE, pulling the `PAID` share down. Yet if missingness hit mostly `FAILED` orders, the `PAID` share at target would **rise**. There is no fixed bias direction for ratios whose numerator and denominator shift simultaneously.

Target `AVG` is **160**, below source's **171.43**, yet that is not a universal rule. If lost orders were low-value, observed `AVG` could sit **above** true `AVG`. Missingness often concentrates by channel, product, or customer segment—creating **selection bias**.

## 5. PostgreSQL Practice: Inspecting Each Impact Level

Examples below use PostgreSQL and **temporary tables**, requiring no write access to production tables. On real data, lock source, snapshot, cutoff, currency rules, and business keys before reconciling.

### 5.1. Create Synthetic Dataset

~~~sql
CREATE TEMP TABLE required_channels (
    channel text PRIMARY KEY
);
INSERT INTO required_channels VALUES
('WEB'), ('APP'), ('STORE');

CREATE TEMP TABLE source_orders (
    order_id       text PRIMARY KEY,
    channel        text NOT NULL,
    payment_state  text NOT NULL,
    amount         numeric(12, 2)
);

CREATE TEMP TABLE target_orders (
    order_id       text PRIMARY KEY,
    channel        text NOT NULL,
    payment_state  text NOT NULL,
    amount         numeric(12, 2)
);

INSERT INTO source_orders VALUES
('W01', 'WEB',   'PAID',    120),
('W02', 'WEB',   'PAID',     80),
('W03', 'WEB',   'FAILED',   60),
('A01', 'APP',   'PAID',    200),
('A02', 'APP',   'PAID',    150),
('A03', 'APP',   'PENDING',  90),
('S01', 'STORE', 'PAID',    300),
('S02', 'STORE', 'PAID',    250),
('S03', 'STORE', 'PAID',    100);

INSERT INTO target_orders VALUES
('W01', 'WEB', 'PAID',    120),
('W02', 'WEB', 'PAID',    NULL),
('W03', 'WEB', 'FAILED',   60),
('A01', 'APP', 'PAID',    200),
('A03', 'APP', 'PENDING',  90);
~~~

`amount` here is in **thousand VND**, not raw VND. In real systems, document column names and units in data contracts to prevent mixing currencies or scales.

### 5.2. Inspect `COUNT`, `SUM`, and `AVG` Before Fixing

~~~sql
SELECT
    'SOURCE' AS dataset,
    count(*) AS total_rows,
    count(*) FILTER (WHERE payment_state = 'PAID') AS paid_rows,
    count(amount) FILTER (
        WHERE payment_state = 'PAID'
    ) AS paid_rows_with_amount,
    sum(amount) FILTER (
        WHERE payment_state = 'PAID'
    ) AS observed_paid_sum,
    round(avg(amount) FILTER (
        WHERE payment_state = 'PAID'
    ), 2) AS observed_paid_avg
FROM source_orders

UNION ALL

SELECT
    'TARGET',
    count(*),
    count(*) FILTER (WHERE payment_state = 'PAID'),
    count(amount) FILTER (WHERE payment_state = 'PAID'),
    sum(amount) FILTER (WHERE payment_state = 'PAID'),
    round(avg(amount) FILTER (
        WHERE payment_state = 'PAID'
    ), 2)
FROM target_orders;
~~~

Expected output:

| Dataset | total_rows | paid_rows | paid_rows_with_amount | observed_paid_sum | observed_paid_avg |
|---|---:|---:|---:|---:|---:|
| SOURCE | 9 | 7 | 7 | 1200 | 171.43 |
| TARGET | 5 | 3 | 2 | 320 | 160.00 |

Looking solely at `TARGET`, an analyst cannot deduce the reference total **1200** or the four lost orders. The query executes without syntax errors yet returns an unrepresentative answer for the full period.

### 5.3. Find Absent Records and Missing Values

**Step A — Anti-join to find keys in source missing from target:**

~~~sql
SELECT s.order_id, s.channel, s.payment_state, s.amount AS source_amount
FROM source_orders AS s
LEFT JOIN target_orders AS t
       ON t.order_id = s.order_id
WHERE t.order_id IS NULL
ORDER BY s.channel, s.order_id;
~~~

Result: **A02, S01, S02, S03**. If `order_id` is unique only within a channel, join on composite key **`(channel, order_id)`**. If source and target differ in snapshot or date window, discrepancies may reflect timing skew rather than permanent loss.

**Step B — Find arrived rows missing required `amount`:**

~~~sql
SELECT t.order_id, t.channel, t.payment_state, t.amount
FROM target_orders AS t
WHERE t.payment_state = 'PAID'
  AND t.amount IS NULL;
~~~

Result: **W02**.

**Step C — Verify arrived values match source:**

~~~sql
SELECT
    s.order_id,
    s.amount AS source_amount,
    t.amount AS target_amount
FROM source_orders AS s
JOIN target_orders AS t
  ON t.order_id = s.order_id
WHERE s.payment_state = 'PAID'
  AND t.amount IS NOT NULL
  AND t.amount IS DISTINCT FROM s.amount;
~~~

Zero rows in this sample. This isolates total variance to **missing contributions**; in production data, value mismatches must be classified separately as accuracy/consistency defects.

### 5.4. Reconcile Impact by Channel

~~~sql
WITH paid_expected AS (
    SELECT
        s.order_id,
        s.channel,
        s.amount AS source_amount,
        t.order_id AS arrived_order_id,
        t.amount AS target_amount
    FROM source_orders AS s
    LEFT JOIN target_orders AS t
      ON t.order_id = s.order_id
    WHERE s.payment_state = 'PAID'
)
SELECT
    channel,
    count(*) AS expected_paid,
    count(arrived_order_id) AS arrived_paid,
    count(target_amount) AS known_paid_amounts,
    count(*) FILTER (
        WHERE arrived_order_id IS NULL
    ) AS missing_paid_orders,
    count(*) FILTER (
        WHERE arrived_order_id IS NOT NULL
          AND target_amount IS NULL
    ) AS missing_amount_on_arrived_order,
    sum(source_amount) AS reference_revenue,
    coalesce(sum(target_amount), 0) AS known_contribution,
    sum(source_amount) - coalesce(sum(target_amount), 0)
        AS difference_vs_reference
FROM paid_expected
GROUP BY channel
ORDER BY channel;
~~~

Expected output:

| Channel | Expected PAID | Arrived PAID | Known Amounts | Missing PAID Orders | Missing Amount on Arrived Order | Source Revenue | Known Contribution | Variance |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| APP | 2 | 1 | 1 | 1 | 0 | 350 | 200 | 150 |
| STORE | 3 | 0 | 0 | 3 | 0 | 650 | 0 | 650 |
| WEB | 2 | 2 | 1 | 0 | 1 | 200 | 120 | 80 |
| **Total** | **7** | **3** | **2** | **4** | **1** | **1200** | **320** | **880** |

In this table, **`known_contribution = 0`** for STORE only means *zero observed amounts were available to sum*, **not that STORE revenue was 0**. Display **`NO_OBSERVED_VALUES`** or **`MISSING_SCOPE`** beside the number. Without an accurate reference source, the variance column cannot be computed reliably as shown here.

Store both **counts** and **rates**. Monitoring only missing-amount percentage on arrived orders drops STORE from the denominator entirely—the very channel causing the largest gap.

### 5.5. Force Expected Groups to Appear in Results

A query grouping only on the target table omits STORE. To prevent a missing group from going unalerted, build an **expected-group scaffold** from the registry:

~~~sql
WITH paid_target AS (
    SELECT
        channel,
        count(*) AS paid_rows,
        count(amount) AS paid_rows_with_amount,
        sum(amount) AS observed_sum
    FROM target_orders
    WHERE payment_state = 'PAID'
    GROUP BY channel
)
SELECT
    c.channel,
    coalesce(p.paid_rows, 0) AS observed_paid_rows,
    coalesce(p.paid_rows_with_amount, 0) AS known_amount_rows,
    p.observed_sum,
    CASE
        WHEN p.channel IS NULL THEN 'NO_PAID_ROWS_OBSERVED_CHECK_SOURCE'
        WHEN p.paid_rows_with_amount = 0 THEN 'NO_AMOUNTS_AVAILABLE'
        WHEN p.paid_rows_with_amount < p.paid_rows
             THEN 'PARTIAL_VALUE_COMPLETENESS'
        ELSE 'AMOUNTS_PRESENT_VERIFY_RECORD_COVERAGE'
    END AS dq_state
FROM required_channels AS c
LEFT JOIN paid_target AS p USING (channel)
ORDER BY c.channel;
~~~

Here STORE appears with **`observed_sum = NULL`** and a state prompting source inspection. Having zero `PAID` orders in a group can be valid; confirming "missing scope" requires **source manifest, expected count, source watermark**, or operational registry. Never impose "every channel always has `PAID` orders" blindly across all industries.

### 5.6. Catching Skewed `PAID` Ratios From Denominator Shifts

~~~sql
SELECT
    'SOURCE' AS dataset,
    count(*) AS all_orders,
    count(*) FILTER (WHERE payment_state = 'PAID') AS paid_orders,
    round(
        100.0 * count(*) FILTER (WHERE payment_state = 'PAID')
        / nullif(count(*), 0), 2
    ) AS paid_pct
FROM source_orders

UNION ALL

SELECT
    'TARGET',
    count(*),
    count(*) FILTER (WHERE payment_state = 'PAID'),
    round(
        100.0 * count(*) FILTER (WHERE payment_state = 'PAID')
        / nullif(count(*), 0), 2
    )
FROM target_orders;
~~~

Result: SOURCE **77.78%**, TARGET **60.00%**. The rate shifted because **the numerator lost 4 `PAID` orders** while the total denominator lost 4 orders overall. If `payment_state` becomes `NULL` or mapping drifts, add validity/unknown-eligibility checks before interpreting.

### 5.7. Distinguishing "No Data" From "Sum Equals Zero"

~~~sql
SELECT
    channel,
    count(*) AS paid_count,
    count(amount) AS known_amount_count,
    sum(amount) AS known_sum,
    CASE
        WHEN count(*) = 0 THEN 'NO_ELIGIBLE_ROWS'
        WHEN count(amount) = 0 THEN 'ALL_AMOUNTS_MISSING'
        WHEN count(amount) < count(*) THEN 'SOME_AMOUNTS_MISSING'
        ELSE 'ALL_AMOUNTS_PRESENT'
    END AS value_status
FROM target_orders
WHERE payment_state = 'PAID'
GROUP BY channel;
~~~

Note: STORE does not appear because target has no `PAID` rows for STORE. To include STORE, `LEFT JOIN` against **`required_channels`** as in Section 5.5. When real data contains `PAID` orders worth **0**, `SUM = 0` carries a fundamentally different meaning from no orders or missing values.

## 6. Quantifying Impact When Missing Record Values Are Unknown

Not every project has a source ledger providing **complete reference amounts** as in our example. You may know from a manifest that **7 `PAID` orders must exist**, yet receive only 2 amounts. In that situation, there is no basis to guess missing values and report revenue as 320.

A practical approach is **sensitivity analysis** grounded in a **business-approved value domain**.

### 6.1. Conditional Value Bounds

Suppose:

- **7 `PAID` orders** must enter revenue.
- Only **2 amounts** are known, summing to **320**.
- **5 amounts remain unknown** (one `NULL` value and four unarrived records).
- Business confirms each `PAID` order amount lies in **[0, 500] thousand VND**.
- Known amounts are accurate without duplicates; no out-of-scope adjustments or refunds apply.

Then:

~~~text
Minimum total = 320 + 5 × 0   =   320 (thousand VND)
Maximum total = 320 + 5 × 500 = 2,820 (thousand VND)

Minimum mean across 7 orders = 320 / 7   ≈ 45.71
Maximum mean across 7 orders = 2820 / 7  ≈ 402.86
~~~

**These are assumption-based bounds, not forecasts.** If reality allows amounts above 500, negative values, refunds, or an untrusted source paid count, upper/lower bounds must be adjusted or declared indeterminable. On our synthetic source data, the true total **1,200** sits inside the interval.

SQL computing bounds from **expected `PAID` keys** and target amounts, intentionally avoiding source amounts:

~~~sql
WITH paid_expected AS (
    SELECT
        s.order_id,
        t.amount AS observed_amount
    FROM source_orders AS s
    LEFT JOIN target_orders AS t
      ON t.order_id = s.order_id
    WHERE s.payment_state = 'PAID'
),
summary AS (
    SELECT
        count(*) AS expected_paid,
        count(observed_amount) AS known_paid,
        coalesce(sum(observed_amount), 0) AS known_sum
    FROM paid_expected
)
SELECT
    expected_paid,
    known_paid,
    expected_paid - known_paid AS unknown_amount_count,
    known_sum,
    known_sum AS conditional_lower_total,
    known_sum + (expected_paid - known_paid) * 500
        AS conditional_upper_total,
    round(
        known_sum / nullif(expected_paid, 0), 2
    ) AS conditional_lower_avg,
    round(
        (known_sum + (expected_paid - known_paid) * 500)
        / nullif(expected_paid, 0), 2
    ) AS conditional_upper_avg
FROM summary;
~~~

Result: `expected_paid` **7**, `known_paid` **2**, `unknown_amount_count` **5**, total within **[320, 2820]** under stated assumptions. If `expected_paid = 0`, return **`N/A`**; a zero `known_sum` only reflects observed contribution, never proving true revenue is 0.

Without a reliable upper bound, **you cannot establish a finite upper limit** from just 2 observed values. Stating "currently unquantifiable" is a more valid conclusion than an ungrounded estimate.

### 6.2. Scenario Analysis Instead of a Single Number

To support decision makers, present explicit scenario assumptions:

| Scenario | Assumption for 5 Unknown Amounts | Illustrative Total |
|---|---|---:|
| **Floor** | Each amount = 0, if permitted by contract | 320 |
| **Mean of observed amounts** | Each amount ≈ 160 | 320 + 5×160 = **1120** |
| **Contract ceiling** | Each amount = 500 | 2820 |
| **Source-reconciled** | Amounts W02=80, A02=150, STORE=650 | **1200** |

The mean of 2 observed rows is **not** a reliable estimate for STORE: STORE has zero observed samples, and missingness correlates with channel. This table is a **sensitivity assessment**, not justification to impute missing data with the sample mean.

### 6.3. Missingness Mechanisms and Representativeness

Three standard statistical terms:

- **MCAR (Missing Completely At Random):** probability of missingness depends on neither observed nor unobserved data; a strong assumption rarely safe by default.
- **MAR (Missing At Random, conditional):** missingness is explained by **observed** variables once conditioned—for instance, one source having higher failure rates by channel.
- **MNAR (Missing Not At Random):** probability of missingness still depends on the missing value itself or unobserved factors, e.g., high-value transactions blocked in a dedicated workflow.

You cannot confirm MCAR/MAR/MNAR from `COUNT` totals alone. Here, the entire STORE channel being absent evidences **channel-structured missingness**, making any assumption that missing amounts resemble the two observed orders especially weak.

For advanced estimation, consider stratification, inverse-probability weighting, imputation models, or multi-scenario bounds—each requiring checks on assumptions, uncertainty, and intended use. For financial or high-risk automated decisions, **recovering source data and reconciling** is far more trustworthy than interpolation.

## 7. Distortion From JOINs, Normalization, and Scope Selection

Missing data can interact with transformations to bias results in unexpected directions. Never assume totals only drop when records disappear.

### 7.1. `INNER JOIN` Can Drop Valid Records

If orders `JOIN` to a customer table via **`INNER JOIN`**, orders without a matching customer key vanish before revenue is summed. The query still runs cleanly, yet loses the revenue of dropped orders.

~~~sql
-- Pattern requiring caution (illustrative only):
SELECT sum(o.amount)
FROM orders AS o
JOIN customers AS c
  ON o.customer_id = c.customer_id
WHERE o.payment_state = 'PAID';
~~~

If the goal is revenue across **all `PAID` orders**, check whether joining the customer table is even needed. A diagnostic check compares **`order_id` lists and revenue totals before vs. after JOIN**, switching to `LEFT JOIN` when semantics permit. Do not alter JOIN type solely to keep rows if business rules intend to filter them; clarify scope first.

### 7.2. One-to-Many JOINs Can Multiply Totals

An order with 3 line items appears 3 times after joining to the line-item table. Summing **`order_total`** across those rows triples revenue. That is a **grain and duplication** bug, not recovery of missing data.

Fix: define clearly whether grain is order or line item, pre-aggregate at the proper grain, or sum additive line-level fields. **`SUM(DISTINCT order_total)`** is not a safe general fix: two distinct orders sharing the exact same total would collapse together.

### 7.3. Bad Normalization Masks or Invents Values

- `COALESCE(NULL, 0)` can falsely raise measured completeness if `NULL` checks run only post-transform.
- Parsers discarding unrecognized currency strings drop records silently from target.
- Falling back to an amount from another table may raise coverage, yet requires tracking source, timestamp, reliability, and mapping version.
- Replaying one record multiple times can inflate totals, making total reconciliation "match" by accident despite simultaneous missing and duplicated records.

Track **raw, parsed, quarantined, transformed, and published counts** alongside business keys to separate missingness from **validity, accuracy, consistency, and uniqueness**.

## 8. Impact Checking in Java 17

This Java example reconciles at the **`order_id`** grain for `PAID` orders. It sums only target revenue **backed by evidence**, counts absent orders and `NULL` amounts, and validates arrived amounts against the source.

~~~java
import java.math.BigDecimal;
import java.math.RoundingMode;
import java.util.Collection;
import java.util.HashMap;
import java.util.Map;
import java.util.Optional;

public final class AggregateCompletenessImpact {
    public record Order(
            String orderId,
            String channel,
            String paymentState,
            BigDecimal amount) {}

    public record Impact(
            long expectedPaid,
            long arrivedPaid,
            long knownPaidAmounts,
            long missingPaidOrders,
            long missingAmountsOnArrivedOrders,
            BigDecimal sourcePaidTotal,
            BigDecimal observedKnownContribution) {

        public Optional<BigDecimal> observedValueCompletenessPct() {
            return percent(knownPaidAmounts, arrivedPaid);
        }

        public Optional<BigDecimal> paidRecordCoveragePct() {
            return percent(arrivedPaid, expectedPaid);
        }

        public BigDecimal differenceAgainstSource() {
            return sourcePaidTotal.subtract(observedKnownContribution);
        }

        private static Optional<BigDecimal> percent(long part, long whole) {
            if (whole == 0) return Optional.empty();
            return Optional.of(BigDecimal.valueOf(part)
                .multiply(BigDecimal.valueOf(100))
                .divide(BigDecimal.valueOf(whole),
                        2, RoundingMode.HALF_UP));
        }
    }

    private static Map<String, Order> keyed(Collection<Order> orders) {
        Map<String, Order> result = new HashMap<>();
        for (Order order : orders) {
            if (order.orderId() == null || order.orderId().isBlank()
                    || result.putIfAbsent(order.orderId(), order) != null) {
                throw new IllegalArgumentException(
                    "Missing or duplicate order ID");
            }
        }
        return result;
    }

    public static Impact profile(
            Collection<Order> source, Collection<Order> target) {

        Map<String, Order> targetById = keyed(target);
        Map<String, Order> sourceById = keyed(source);
        long expectedPaid = 0, arrivedPaid = 0, known = 0;
        long missingOrders = 0, missingValues = 0;
        BigDecimal sourceTotal = BigDecimal.ZERO;
        BigDecimal observedKnown = BigDecimal.ZERO;

        for (Order src : sourceById.values()) {
            if (!"PAID".equals(src.paymentState())) continue;
            expectedPaid++;

            // In this example, source is reconciled with non-null amounts.
            if (src.amount() == null) {
                throw new IllegalStateException(
                    "Source amount not verified: " + src.orderId());
            }
            sourceTotal = sourceTotal.add(src.amount());

            Order dest = targetById.get(src.orderId());
            if (dest == null) {
                missingOrders++;
                continue;
            }
            arrivedPaid++;

            if (!"PAID".equals(dest.paymentState())) {
                throw new IllegalStateException(
                    "Payment state mismatch: " + src.orderId());
            }

            if (dest.amount() == null) {
                missingValues++;
                continue;
            }

            if (dest.amount().compareTo(src.amount()) != 0) {
                throw new IllegalStateException(
                    "Amount mismatch: " + src.orderId());
            }

            known++;
            observedKnown = observedKnown.add(dest.amount());
        }

        if (expectedPaid != arrivedPaid + missingOrders
                || arrivedPaid != known + missingValues) {
            throw new IllegalStateException("Invalid count partition");
        }

        return new Impact(expectedPaid, arrivedPaid, known,
                missingOrders, missingValues,
                sourceTotal, observedKnown);
    }
}
~~~

Result on Section 4 dataset:

~~~text
expectedPaid                   = 7
arrivedPaid                    = 3
knownPaidAmounts               = 2
missingPaidOrders              = 4
missingAmountsOnArrivedOrders  = 1
sourcePaidTotal                = 1200
observedKnownContribution      = 320

paidRecordCoveragePct          = 42.86%
observedValueCompletenessPct   = 66.67%
differenceAgainstSource        = 880
~~~

The code intentionally **throws when an arrived value differs from the source**, because then the variance is no longer purely due to missing data. Production code should classify **`VALUE_MISMATCH`, `MISSING_RECORD`, `MISSING_AMOUNT`, `UNKNOWN_SOURCE`** separately, log error codes, and let unaffected segments proceed per policy. It must also filter on **date, channel, snapshot version**, check out-of-source keys, and align currency/units before running.

`BigDecimal` avoids binary floating-point rounding errors in monetary reconciliation. For very large record counts, run partitioned SQL or distributed processing instead of loading entire datasets into Java Maps.

## 9. When Can an Aggregation Be Published?

Output quality should match **the supported decision**. Never rely on a blanket "95% field completeness" to ship all reports.

| Situation | Illustrative Action | Reason |
|---|---|---|
| Accounting revenue report missing STORE | Keep **PROVISIONAL** or delay closing numbers; reconcile and backfill | Entire missing scope directly alters total revenue |
| Exploratory dashboard within late-arrival window | Can show **partial observed total** alongside coverage, watermark, and warning | Readers see clearly it is not final |
| Single `PAID` order missing `amount` in settlement/collection | Quarantine or hold **that order** per policy | One isolated bug can trigger a wrong financial action |
| Metric does not consume the missing field | Verify dependencies and proceed if truly unaffected | A missing auxiliary field need not break every aggregate |
| No reconciliation source for record counts | Do not claim 100% coverage; report **`UNKNOWN`** | Cannot prove all expected records arrived |
| Backfill adds data to an already published period | Recompute results, store correction version and reason | Ensure traceability to previously published numbers |

### 9.1. Policy by Severity and Variance

A rule specification should persist:

- **Metric name and version**: e.g., `PAID_REVENUE_COMPLETENESS v1`.
- **Target set and window**: `PAID` `order_id`, date 2026-11-05, all 3 channels.
- **Numerators/denominators**: record coverage, amount completeness, scope readiness.
- **Impact**: variance against source, % variance, bounds if values unknown; input reliability status.
- **Thresholds & actions**: alert, block report release, block only affected segment, hold transaction, or backfill.
- **Owner & deadline**: source team, data team, report owner, and recovery SLA.

For example, **one high-value transaction missing an amount** may outrank hundreds of low-value transactions. Conversely, a tiny recurring error across every period may signal a broken pipeline. Monitor **record counts, impacted value, segments, and trends**, not just a single percentage.

### 9.2. Figures Before Window Closure

Distinguish:

- **Event time:** when transaction occurred.
- **Ingestion time:** when system received it.
- **Evaluation time:** when check executed.
- **Watermark/cutoff:** boundary indicating when the period is deemed complete per policy.

If STORE data is arriving late inside its grace period, 320 is only a **provisional observed total**. Once data recovers, recompute the full period **idempotently**, saving the new result and revision history. Never substitute the backfill run date for the transaction's business date.

## 10. Monitoring and Anomaly Detection for Aggregations

A monitoring pipeline should track in parallel:

| Metric Group | Examples | How to Read |
|---|---|---|
| **Source → target** | Source keys, matched target keys, missing keys, out-of-source keys | Spot dropped or unexpectedly created records |
| **Required fields** | `NULL`/blank/sentinel in `PAID` group, quarantined rows | Spot missing values on arrived rows |
| **Scope** | Required channels/partitions with `COMPLETED` manifest; missing channels | Prevent STORE from silently vanishing from output |
| **Aggregations** | `SUM`/`AVG`/`COUNT` by channel, variance vs. source system | Show quantified impact |
| **Timeliness** | Watermark, freshness, late-arriving records | Avoid flagging missingness while period is still open |
| **Stability** | Variance vs. same hour/day last week, coverage by channel | Spot localized anomalies unmasked by global averages |

When computing baselines, do not merely compare today's total with yesterday's. Revenue fluctuates with seasonality, promotions, or demand shifts. Apply **quality preconditions first**: did the period receive all sources/channels, share the same metric definition, and align currency units? Only then interpret business movement.

~~~mermaid
flowchart TD
    A["Lock scope, period, and expected source set"] --> B["Profile NULLs + reconcile keys and manifests"]
    B --> C["Compute value, record, and scope coverage"]
    C --> D["Compute observed aggregates + source reconciliation"]
    D --> E{"Sufficient evidence to publish?"}
    E -->|Yes| F["Write FINAL and publish"]
    E -->|No| G["PROVISIONAL / block publication"]
    G --> H["Alert owner, quarantine, recover/backfill"]
    H --> I["Re-evaluate same period, store revision"]
    I --> E
~~~

### 10.1. Operational Mistakes to Avoid

- Do not **auto-fill 0** into missing amounts just so `SUM` avoids returning `NULL`.
- Do not **filter `WHERE amount IS NOT NULL`** and report 100% completeness.
- Do not **count only the target table** to conclude zero orders were lost.
- Do not **average per-channel rates** when the goal is a rate across all orders; sum numerators and denominators of disjoint groups first.
- Do not **sum `SUM` after a one-to-many JOIN** without preserving grain.
- Do not treat **source `COUNT` = target `COUNT`** as proof keys match; reconcile key sets.
- Do not conclude **true revenue is zero** simply because an entire channel has zero received rows.
- Do not use imputation models to substitute for a mandatory reconciliation source on high-risk decisions.

## 11. Self-Practice Exercises

### Exercise 1 — Interpret SQL Outputs Correctly

A `PAID` orders table has 4 rows with amounts **100, 200, `NULL`, 500**. What does SQL return for `COUNT(*)`, `COUNT(amount)`, `SUM(amount)`, and `AVG(amount)`? If the true missing value is **400**, what is the complete `AVG` across all 4 orders?

### Exercise 2 — Three-Layer Missingness Reconciliation

Using the dataset in Section 4, compute **overall source record coverage**, **`PAID` order coverage**, **`amount` completeness on arrived `PAID` orders**, and **coverage of channels with data**. Classify W02, A02, and all of STORE.

### Exercise 3 — Direction of Mean Bias

There are 5 true `PAID` orders with amounts **10, 10, 10, 10, 100**. Only the four 10-amount orders arrive. What is target `AVG`? What is true `AVG`? How does this refute the claim "missing data always makes `AVG` lower"?

### Exercise 4 — Impact Interval

A period has 7 `PAID` orders; 2 known amounts are 120 and 200; 5 amounts are unknown. If the contract confirms every amount lies in **[0, 500]**, compute the conditional intervals for `SUM` and `AVG`. Without an upper bound, can you assert a finite maximum total?

### Exercise 5 — Evaluate a Dashboard

A dashboard runs only `GROUP BY` on `target_orders` and plots revenue by channel. STORE has zero data and vanishes from the chart. Design a check to catch this without falsely flagging every channel with 0 orders as an error.

### Exercise 6 — Propose a Recovery Workflow

A report was published as `FINAL`, and later 30% of the prior day's `PAID` orders are discovered un-ingested. Which data/reports do you act on, and what audit metadata do you persist?

### Suggested Answers

1. **`COUNT(*) = 4`**, **`COUNT(amount) = 3`**, **`SUM = 800`**, **`AVG ≈ 266.67`**. If the missing amount is 400, complete total is **1200** and 4-order `AVG` is **300**. SQL divided by the 3 present values, making observed `AVG` lower than true `AVG` here.
2. Overall records **5/9 = 55.56%**; `PAID` **3/7 = 42.86%**; `amount` **2/3 = 66.67%**; channels **2/3 = 66.67%**. W02 has a missing value, A02 is a missing record, and STORE lacks entire source/group scope at target.
3. Observed `AVG` is **10**, complete `AVG` is **(10+10+10+10+100)/5 = 28**. Losing the 100 order pulled `AVG` down. Conversely, losing the 10 orders while retaining 100 would push observed `AVG` above true `AVG`.
4. `SUM` **[320, 2820]**; 7-order `AVG` **[45.71, 402.86]** (thousand VND), conditioned on all amounts in `[0, 500]`. Without a reliable ceiling, no finite upper bound exists from observed data alone.
5. Maintain a source registry/manifest listing all expected channels, `LEFT JOIN` against per-channel aggregates, and display **`NO_DATA`/`NOT_READY`/`COMPLETE_ZERO`**. A channel confirmed `count=0` by the source can still be validly complete.
6. Log affected scope/period/metrics, notify consumers and owners, mark the prior publication superseded/restated, run idempotent recovery/backfill, recompute metrics, publish a new revision, and preserve before/after values, sources, watermarks, approvers, and root cause.

## 12. Checklist for Assessing Missing-Data Impact

- [ ] Defined **consumer, decision, grain, window, unit, calculation rules, and scope**.
- [ ] Secured reliable **source key list/manifest** and **expected group registry**.
- [ ] Measured **missing values, missing records, and missing scope** separately with explicit numerators/denominators.
- [ ] Distinguished **`NOT_APPLICABLE`, `UNKNOWN_ELIGIBILITY`, `NULL`, zero, and no data**.
- [ ] Verified `COUNT(*)`, `COUNT(column)`, `SUM`, `AVG`, `MIN`/`MAX`, and `GROUP BY` behavior under SQL `NULL` semantics.
- [ ] Assessed effects on **totals, averages, ratios, segments, and trends**, including denominator shifts.
- [ ] Checked for **JOINs dropping/multiplying rows, deduplication, replay, parser rejects, and quarantined records**.
- [ ] Separated **missing-data variance** from wrong values, wrong units, timing mismatches, and duplicate records.
- [ ] Where reference values are absent, documented **uncertainty and assumptions behind every bound or estimate**.
- [ ] Tracked **freshness, watermark, `PROVISIONAL`/`FINAL` states, and backfill readiness**.
- [ ] Established **alerting or report-blocking rules**, owners, and impact-based remediation paths.
- [ ] Persisted **metric history, calculations, timestamps, versions, and revision evidence**.

**Conclusion:** Missing data can understate totals, raise or lower averages, distort ratios in both numerator and denominator, and erase entire groups from aggregations. Measuring impact accurately requires defining expected entities, tracking known contributions, reconciling keys and scope, and stating the limits of every conclusion. Combining SQL/Java, quality rules, and pipeline monitoring elevates `DATA_QUALITY` from spotting `NULL`s to **protecting the trustworthiness of aggregations and business decisions**.
