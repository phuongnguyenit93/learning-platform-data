# Distinguishing Valid Business Shifts from Data Quality Incidents

> **Chapter:** Distribution and Drift  
> **Module:** DATA_QUALITY  
> **Objective:** Distinguish **distribution drift** from **data quality incidents**, recognize valid business changes driven by seasonality, campaigns, and customer mix, choose semantically aligned baselines, practice data profiling, PSI, cohort analysis, PostgreSQL SQL, and Java 17, and make evidence-backed monitoring decisions.

## 1. One changing chart, three very different stories

A sales system monitors the share of orders over **10 million VND**. Last week it was only 5%; this week it jumped to 18%. There are at least three completely different explanations:

1. **Valid business shift:** a B2B customer outreach campaign succeeded; larger orders grew, and events and contracts reconcile cleanly.
2. **Data quality incident:** a normalization job multiplied amounts by 100 or 1,000 due to minor-unit confusion, or converted USD to VND twice; the distribution shifted because of a transformation bug.
3. **Insufficient data to conclude:** the B2C source arrived late while B2B arrived early. While smaller orders are still missing, the share of large orders **in the received subset** jumps artificially.

An anomaly detector can rightly emit `distribution shifted` in all three cases. **Yet "different" does not equal "wrong", and is never enough to establish the root cause.**

| Observation | Plausible hypothesis | Evidence needed | Provisional conclusion |
| --- | --- | --- | --- |
| B2B orders jump right during launch | Real business growth | Campaign calendar, contracts, event IDs, complete sources | Possible legitimate drift. |
| Order values jump 100x after deploy | Scale/currency-unit bug | Raw amounts, conversion version, invoices | Suspected semantic/accuracy bug; reconcile. |
| B2C orders suddenly vanish | Missing partition/source | Manifest, watermark, expected keys, SLA | Cannot confirm business shift yet. |
| Delivery time drops sharply | Operational improvement | Actual tracking logs, timestamps, timezone | Could be valid or a timestamp bug. |
| One source emits more rows while order count stays flat | Multiple order states or JOIN fan-out | Grain, event IDs, keys, SQL joins | Could be valid or a duplication bug. |

**Running example:** in this lesson, distribution checks are designed to surface **signals requiring investigation**. Incident conclusions must rely on well-defined quality rules, explicit scopes, and independent evidence sources.

## 2. Distinguishing four types of change

### 2.1. Distribution drift

**Distribution drift** means the distribution of one or more attributes in `current` differs from `reference`, once population and metrics are properly defined. Examples:

- `channel=APP` share rises from 25% to 65%.
- Median order amount increases, or the `p99` tail shows many large values.
- A new product code appears; an old code nearly disappears.
- `NULL`, parse-error, or empty-string rates increase.
- Hourly order frequencies or per-device measurement distributions shift.

These shifts may be real, defective, or artifacts of **incomplete samples**.

### 2.2. Data-quality incident

A **data-quality incident** is a verifiable breach of a data contract or quality rule. Examples:

- A batch is missing past its publication deadline while the manifest confirms it should exist.
- Records miss mandatory keys, carry codes outside the approved domain, or hold invalid negative quantities for the transaction type.
- Duplicates on `event_id` when the contract permits only one logical event.
- Orphan child rows after the reference snapshot closed.
- Converted VND amounts fail recalculation under the approved FX rate/version.

An incident can **leave distribution charts visibly unchanged**: 100 orders could be assigned to the wrong customers while total revenue and histograms remain virtually identical.

### 2.3. Valid business change

A **valid business change** is a shift in business behavior/flows verified by appropriate evidence: market expansion, campaigns, new products, holidays, approved price list updates, channel-mix shifts, or merchant growth.

A release announcement **does not prove outputs are correct**. Verify that changes appear on the effective date, for the right customers/products, with source data and DQ rules still validated independently. A real campaign and an ETL bug **can happen at the same time**.

### 2.4. Drift in predictive models

In ML, `covariate drift` usually refers to changes in `P(X)`; `concept drift` is a change in `P(Y|X)`; `target/label drift` is a change in `P(Y)`. They relate to model performance, yet are **not automatically data quality defects**.

For example, transaction-value distributions stay nearly constant while fraud patterns change, causing concept drift. Conversely, an ETL unit bug multiplying `amount` by 1,000 is a semantic contract failure; do not dismiss it as `model drift` and simply retrain the baseline.

## 3. Align what you compare before comparing distributions

### 3.1. Proper grain, keys, and denominators

| Dataset | Proper grain | Trap causing false drift |
| --- | --- | --- |
| `order_events` | One event per `event_id`. | Multiple events for the same `order_id` counted as multiple orders. |
| `orders_current` | One row per `tenant + source + order_id`. | One-to-many JOIN with `order_lines` multiplies rows. |
| `payment_attempts` | One payment attempt with its own status. | Retries summed into revenue as successful transactions. |
| `measurements` | One reading/device/metric/event time. | Comparing °F against °C, or grams against kilograms. |
| `supplier_master` | One legal entity, branch, or account per contract. | Merging/deleting distinct valid accounts because names match. |

A rising row-count chart may reflect **more event deliveries**, not more logical transactions. For CDC streams, clarify whether `INSERT/UPDATE/DELETE` events are counted individually or collapsed into the latest snapshot before aggregating.

### 3.2. Identical metric semantics

Before comparing reference and current periods, verify:

- **Units and currency:** `G` differs from `KG`, `USD` differs from `VND`. Normalized fields must carry `normalization_version`/`rate_set_version`.
- **Gross/net/refund:** pre-tax gross cannot be compared against post-tax net; refunds must not be summed as sales.
- **Time:** `event_at` differs from `ingested_at`; dates follow the business calendar timezone, never `CURRENT_DATE` during backfills.
- **Enums/codes:** `APP` and `MOBILE_APP` may represent the same concept after mapping, or two distinct channels under a new contract.
- **Scope:** identical tenant, source, region, customer segment, order statuses, and filters.
- **Versions:** schemas, references, policies, cohorts, calendars, and binning rules must be traceable.

If metric definitions differ between periods, stop **interpreting drift as business change** until semantic mappings are verified.

### 3.3. Source completeness and finalized periods

Suppose:

```text
Finalized reference period: 8,000 B2C orders + 2,000 B2B orders
Currently loading period:   1,000 B2C orders + 2,000 B2B orders

B2B share in reference:        2,000 / 10,000 = 20%
B2B share in current observed: 2,000 / 3,000  ≈ 66.67%
```

If 7,000 B2C events have not arrived yet, the observed share **does not represent the current period**. Before explaining drift, inspect manifests/expected events by `tenant + source + segment + window`, ingestion readiness, and watermarks.

**A recent `MAX(updated_at)` does not prove completeness.** A late update from B2B does not prove B2C finished sending.

### 3.4. Immutable snapshots and comparison conditions

```text
reference_version   = orders-week-48-closed
current_version     = orders-week-49-closed
business_calendar   = business-calendar-v3
normalization       = money-v5
metric_grain        = one_confirmed_order
comparison_scope    = tenant/source/segment/period
```

If current is still ingesting, results can serve for **early monitoring** but must be labeled `PRELIMINARY` with a `recheck_at`, never recorded as a verified root-cause conclusion.

## 4. Which signals support business vs. defect hypotheses?

| Signal | Could be valid | Could be a DQ incident | Distinguishing evidence |
| --- | --- | --- | --- |
| Revenue up 40% | More orders from campaign. | Counting retry events, doubling FX rate. | Event IDs, raw amounts, FX policy, contracts. |
| `PREMIUM` share rises | New tier launched. | Mis-mapping `STANDARD` → `PREMIUM`. | Catalog/effective date and raw samples. |
| Median delivery time drops | Faster fulfillment process. | Timezone flip or swapped timestamps. | Shipping logs, business time semantics. |
| Region-code NULLs rise | New segment exempt from field. | Producer dropped a required column. | Applicability rules, schema contract. |
| New products appear | Valid catalog expansion. | Mis-parsing another column as product name. | Approved catalog, raw source samples. |
| Sensor temperatures rise | Real ambient temperature rose. | Faulty sensor or °F→°C mapping bug. | Calibration, peer sensors, unit lineage. |
| Orders shift WEB → APP | Channel strategy shift. | Wrong channel mapping / lost WEB source. | Campaign evidence, manifests, release logs. |
| Rows 3x, distinct orders flat | More line items per order. | One-to-many JOIN or CDC replay. | Grain, keys, join cardinality. |

### 4.1. Reliable evidence

Strong evidence includes manifests/expected IDs; transaction vouchers/ledgers; canonical unit/FX catalogs and versions; approved promotion or release schedules; producer/CDC logs; raw-to-curated reconciliations; and independent operational data. **Never use a drift score as its own ground truth.**

### 4.2. Valid changes do not waive quality checks

Suppose prices legitimately increase by 20%, yet ETL applies that 20% **twice**. The pricing schedule explains part of the shift, yet final amounts are still wrong. Flag **both business change and DQ incident concurrently** instead of forcing a single label.

## 5. Choosing baselines and determining readiness

### 5.1. Baseline types

| Baseline | Strengths | Risks |
|---|---|---|
| **Fixed reference** | Reproducible; useful for regression checks. | Stale when business mix changes. |
| **Rolling window** | Reflects recent trends. | "Absorbs" prolonged bugs as normal. |
| **Seasonal** | Compares same weekday, season, or sale event. | Requires business calendar and deep history. |
| **Peer groups** | Compares similar stores/sources concurrently. | Peers may serve different markets or share the same bug. |
| **Policy expectation** | Compares against business-approved bounds/shares. | Can be overly rigid during valid shifts. |

You can maintain two baselines: fixed for long-term drift and seasonal/rolling for catching fresh regressions. **Never pick a baseline after inspecting current data just to make alerts vanish.**

### 5.2. Seasonality and calendars

Sale days, holidays, and weekends have different distributions from normal weekdays. To compare properly:

1. Use an approved `calendar_version` and timezone.
2. Match day of week, season, cycle, source, and business segment where appropriate.
3. Monitor sample sizes and dispersion; avoid lumping distinct special events together indiscriminately.
4. Distinguish business date from ingestion date.
5. Never use data **from the period under evaluation** to validate its own benchmark.

A holiday revenue spike is not automatically a bug; nor is it automatically clean if duplicates, wrong currency, or missing sources exist.

### 5.3. Process for updating baselines after a business shift

- Preserve the old reference version, effective dates, and computed drift results.
- Record `business_change_id`, owner, affected scope, and approval artifacts.
- Verify post-change data **contains no unresolved incidents**; never train baselines on defective data.
- Run shadow/canary checks to evaluate threshold impacts, false alerts, and missed incidents.
- Activate the new baseline only upon approval; support versioned rollback.
- Continue running hard DQ rules for completeness, validity, accuracy, consistency, and uniqueness.

### 5.4. Readiness is a precondition, not high row count

A baseline/reference is trustworthy when it has the right snapshot/period; all expected sources complete; consistent grain, units, currency, null policies, and code sets; sufficient sample size; error/quarantine contamination handled per policy; and clear version and owner.

If the baseline itself was buggy, current matching it yields low PSI and **masks an ongoing incident**.

## 6. Decomposing group shifts: avoiding Simpson's paradox

A dashboard reports average order value rose sharply:

| Period | B2C orders | B2C avg/order | B2B orders | B2B avg/order |
| --- | ---: | ---: | ---: | ---: |
| Before campaign | 8,000 | 200,000 VND | 2,000 | 4,000,000 VND |
| After campaign | 4,000 | 200,000 VND | 6,000 | 4,000,000 VND |

```text
Before = (8000*200000 + 2000*4000000) / 10000
       = 960,000 VND/order

After  = (4000*200000 + 6000*4000000) / 10000
       = 2,480,000 VND/order

Overall mean rose ~158.33%.
```

**Within-group means did not change.** The global jump came from B2B share rising from 20% to 60% (*composition/mix shift*), not from every customer placing costlier orders.

### 6.1. Formula separating mix and within-group effects

```text
overall_mean(t) = SUM over group g [
    group_share_g(t) * group_mean_g(t)
]

group_share_g(t) = group_count_g(t)/total_count(t)
```

Differences between two periods can come from:

1. **Composition shift:** group weights change.
2. **Within-group shift:** means/distributions inside groups change.
3. Both changing simultaneously.

A new group absent from reference **does not have a reference mean of 0**; it is `NEW_COHORT` requiring a dedicated comparison policy. Over-fragmenting cohorts causes low sample sizes and false negatives. Cohorts must reflect business logic rather than arbitrary slicing to "explain away" an alert.

### 6.2. Reading KPIs properly

If the table-wide distribution shifts while individual groups stay stable, inspect **mix shifts** and manifests. If every group jumps 1,000x together, inspect units/scale/schema. If one specific group diverges after deploy, inspect that group's mapping/source. Always report **absolute values, shares, group sizes, and completeness**.

## 7. Choosing drift metrics and knowing their limits

| Metric | Suitable data | Interpretation risk |
| --- | --- | --- |
| **Category share** | Source, channel, status, segment codes. | New/missing codes need dedicated bins; category mappings can change. |
| **Mean, median, p90, p99** | Normalized money, duration, quantities. | Mean is skewed by outliers; median can hide tail shifts. |
| **PSI (Population Stability Index)** | Distributions over fixed bins. | Sensitive to binning, sample size, and zero bins; does not measure DQ errors. |
| **Jensen–Shannon divergence** | Category distributions with shared support. | Scale depends on log base; does not explain root cause. |
| **Kolmogorov–Smirnov (KS)** | Numeric distributions / CDFs. | p-values require assumptions; ties and group differences need care. |
| **Wasserstein distance** | Numerics with meaningful interval scales. | Carries variable's units; incomparable across different units. |
| **Null/invalid/duplicate rate** | Schema and data-contract quality. | Separate DQ metrics; never merge into a generic drift score. |
| **Manifest/arrival coverage** | Expected event IDs/partitions/sources. | Statistics over received rows alone miss entirely absent sources. |

### 7.1. What is PSI?

Suppose two distributions are partitioned into identical fixed bins. For each bin `i`, `p_i` is the reference share and `q_i` is the current share.

\[
\mathrm{PSI}(p,q)=\sum_{i=1}^{k}(q_i-p_i)\ln\left(\frac{q_i}{p_i}\right)
\]

With three bins, `p=(0.50,0.30,0.20)` and `q=(0.30,0.40,0.30)`:

```text
PSI =
  (0.30 - 0.50) * ln(0.30 / 0.50)
+ (0.40 - 0.30) * ln(0.40 / 0.30)
+ (0.30 - 0.20) * ln(0.30 / 0.20)
≈ 0.1715
```

**This does not mean 17.15% of records are wrong.** PSI measures bin-share divergence and has no default translation to error rates. Cutoffs like 0.1/0.25 appear in some monitoring practices, yet are **not universal standards** for every dataset, sample size, or goal.

### 7.2. Zero bins and smoothing

If one period has zero records in a bin, its share is 0 and `ln(q/p)` is undefined. You can apply a **pseudocount** (e.g., adding 0.5 to every bin, then re-dividing by the adjusted total) or report appeared/disappeared categories separately. Choose the method upfront and record `metric_version`.

**Never** replace 0 with epsilon and forget to renormalize: `p_i` and `q_i` must be valid distributions summing to 1. Smoothing can also heavily skew PSI in tiny groups, so `minimum_n` and readiness still apply.

### 7.3. Fixed bin edges

If reference uses 20/60/20 quantile bins yet current **recomputes new quantiles and boundaries**, shares can look identical even after amounts rose 50%. Use **bin edges taken from reference/policy and hold them fixed for current**. When changing bin edges, increment `binning_version` and never compare PSIs across versions as the same metric.

### 7.4. JSD and KS

With `m=(p+q)/2`, Jensen–Shannon divergence is:

\[
\operatorname{JSD}(p,q)=\frac{1}{2}D_{\mathrm{KL}}(p\|m)
+\frac{1}{2}D_{\mathrm{KL}}(q\|m)
\]

Under natural log, JSD lies in `[0,ln(2)]`. Under base-2 log, `[0,1]`. Zero-share terms are defined by limits. JSD is a distribution-difference signal, **not a data-defect probability**.

For two cumulative distribution functions (CDFs):

\[
D_{\mathrm{KS}}=\sup_x|F_{\mathrm{reference}}(x)-F_{\mathrm{current}}(x)|
\]

KS needs no bins, yet requires caution with p-values on discrete/tied data, sample-size sensitivity, and test assumptions. Use KS statistics to spot shifts, and rely on data/source evidence to diagnose bugs.

### 7.5. Sample size and business significance

A 12-order group can have high PSI from random noise. A million-order group can yield tiny p-values for operationally trivial shifts. Report concurrently:

- `n_reference`, `n_current`, and coverage.
- Absolute/percentage-point deltas, quantiles, and top contributing groups.
- Multi-period stability and thresholds within matching season/cohort.
- Minimum sample size, rare-bin counts, and estimation uncertainty.
- Impact on revenue, SLAs, or downstream consumers.

**Statistical significance does not equal business significance, and certainly does not equal a DQ incident.**

## 8. PostgreSQL: profiling with matching metrics and scope

Assume two **illustrative** training pipeline tables:

```text
dq_orders_closed(
  dataset_version text,
  tenant_id text,
  source_system text,
  order_id text,
  customer_segment text,
  channel_code text,
  order_status text,
  event_at timestamptz,
  amount_vnd_minor bigint,
  parse_status text,
  normalization_version text
)

dq_expected_sources(
  dataset_version text,
  tenant_id text,
  source_system text,
  expected_order_count bigint,
  expected_unique_key_count bigint,
  source_complete boolean,
  source_watermark timestamptz
)
```

**Mandatory assumptions:** `dq_orders_closed` has exactly one row per logical order keyed by `dataset_version + tenant_id + source_system + order_id`; `amount_vnd_minor` represents **integer VND** verified against policy and FX/unit rules. If actual inputs are event logs or CDC streams, resolve grain and idempotency first. `CONFIRMED` carries identical semantics across both periods.

### 8.1. Single-period profiling

```sql
SELECT
    tenant_id,
    source_system,
    customer_segment,
    COUNT(*) AS observed_orders,
    COUNT(*) FILTER (
        WHERE order_id IS NULL OR BTRIM(order_id) = ''
    ) AS missing_order_ids,
    COUNT(*) FILTER (
        WHERE parse_status IS DISTINCT FROM 'PARSED'
    ) AS parse_errors_or_unknown,
    COUNT(*) FILTER (
        WHERE amount_vnd_minor IS NULL
    ) AS missing_amounts,
    COUNT(*) FILTER (
        WHERE amount_vnd_minor < 0
    ) AS negative_amounts,
    MIN(amount_vnd_minor) AS min_known_amount,
    MAX(amount_vnd_minor) AS max_known_amount,
    ROUND(AVG(amount_vnd_minor::numeric), 2)
        AS mean_known_amount,
    PERCENTILE_CONT(0.5) WITHIN GROUP (
        ORDER BY amount_vnd_minor
    ) AS median_known_amount
FROM dq_orders_closed
WHERE dataset_version = :dataset_version
  AND order_status = 'CONFIRMED'
GROUP BY tenant_id, source_system, customer_segment
ORDER BY tenant_id, source_system, customer_segment;
```

Numeric aggregates ignore `NULL`, so missing values must be counted explicitly. `negative_amounts` is only a signal; it may be invalid if contracts forbid negatives, yet valid refunds should not be blindly flagged as errors. A completely absent source will not appear in these groups: manifests are required.

### 8.2. Detecting new or missing groups

```sql
WITH ref_groups AS (
    SELECT
        tenant_id, source_system, customer_segment,
        COUNT(*) AS n_reference
    FROM dq_orders_closed
    WHERE dataset_version = :reference_version
      AND order_status = 'CONFIRMED'
    GROUP BY tenant_id, source_system, customer_segment
),
cur_groups AS (
    SELECT
        tenant_id, source_system, customer_segment,
        COUNT(*) AS n_current
    FROM dq_orders_closed
    WHERE dataset_version = :current_version
      AND order_status = 'CONFIRMED'
    GROUP BY tenant_id, source_system, customer_segment
)
SELECT
    COALESCE(r.tenant_id, c.tenant_id) AS tenant_id,
    COALESCE(r.source_system, c.source_system) AS source_system,
    COALESCE(r.customer_segment, c.customer_segment)
        AS customer_segment,
    COALESCE(r.n_reference, 0) AS n_reference,
    COALESCE(c.n_current, 0) AS n_current,
    CASE
        WHEN r.tenant_id IS NULL THEN 'NEW_GROUP'
        WHEN c.tenant_id IS NULL THEN 'MISSING_GROUP'
        ELSE 'OBSERVED_BOTH'
    END AS group_state
FROM ref_groups AS r
FULL OUTER JOIN cur_groups AS c
  ON c.tenant_id = r.tenant_id
 AND c.source_system = r.source_system
 AND c.customer_segment IS NOT DISTINCT FROM r.customer_segment
ORDER BY tenant_id, source_system, customer_segment;
```

The query assumes `tenant_id` and `source_system` are non-`NULL`. If keys are nullable, new/missing detection must use a `row_present` marker or validate keys first. New groups can come from valid market launches; missing groups can come from out-of-stock products, planned shutdowns, or ingestion bugs.

### 8.3. Checking uniqueness at the right grain

```sql
SELECT
    tenant_id,
    source_system,
    order_id,
    COUNT(*) AS rows_per_order
FROM dq_orders_closed
WHERE dataset_version = :current_version
GROUP BY tenant_id, source_system, order_id
HAVING COUNT(*) > 1;
```

In a one-row-per-order table, these are duplicate candidates requiring analysis. In an **event log**, multiple valid events for one order are not duplicates: key on `event_id` and event type. A JOIN fan-out can also inflate row counts and cause false drift.

## 9. PostgreSQL: source completeness and timeliness

### 9.1. Do not infer expected from observed

```sql
WITH observed AS (
    SELECT
        dataset_version, tenant_id, source_system,
        COUNT(*) AS observed_rows,
        COUNT(DISTINCT order_id)
            AS observed_distinct_order_keys
    FROM dq_orders_closed
    WHERE dataset_version = :current_version
    GROUP BY dataset_version, tenant_id, source_system
)
SELECT
    m.tenant_id,
    m.source_system,
    m.expected_order_count,
    COALESCE(o.observed_rows, 0) AS observed_rows,
    m.expected_unique_key_count,
    COALESCE(o.observed_distinct_order_keys, 0)
        AS observed_distinct_order_keys,
    m.source_complete,
    m.source_watermark,
    CASE
        WHEN m.source_complete IS DISTINCT FROM TRUE
            THEN 'INSUFFICIENT_DATA'
        WHEN o.observed_rows IS NULL
            THEN 'FAIL'
        WHEN o.observed_rows <> m.expected_order_count
            THEN 'FAIL'
        WHEN o.observed_distinct_order_keys
             <> m.expected_unique_key_count
            THEN 'FAIL'
        ELSE 'PASS'
    END AS completeness_outcome
FROM dq_expected_sources AS m
LEFT JOIN observed AS o
  ON o.dataset_version = m.dataset_version
 AND o.tenant_id = m.tenant_id
 AND o.source_system = m.source_system
WHERE m.dataset_version = :current_version
ORDER BY m.tenant_id, m.source_system;
```

**Example contract:** expected counts are **exact for the same logical grain and dataset version**, not rough estimates. While a source is still loading, `source_complete=false`. For streams with retries/CDC, expected counts should rely on event IDs/offsets or dedicated reconciliations rather than arbitrary `COUNT(*)`.

**Limitation:** the query starts from `dq_expected_sources`; if a source's entire manifest is missing, the query cannot see that source. Production needs a **catalog of expected sources** and a separate manifest-completeness check. Missing a manifest is **lack of evidence**, not zero defects.

### 9.2. Why a fresh timestamp is not enough

A very recent `ingested_at` row from tenant T1 says nothing about how many events tenant T2 is still missing. You need watermarks/readiness and expected keys **per source + tenant + period**, compared against business-calendar deadlines. Past SLA, timeliness can `FAIL` even before drift over received records can be concluded.

## 10. PostgreSQL: PSI over six fixed bins

Comparison is scoped to **one specific cohort** via `:tenant_id`, `:source_system`, `:customer_segment`. Both sets contain `CONFIRMED` orders in standardized VND, matching grain, finalized snapshots, and valid manifests.

```text
MISSING   : amount IS NULL
NEGATIVE  : amount < 0
LOW       : [0, 100000)
MID       : [100000, 1000000)
HIGH      : [1000000, 10000000)
VERY_HIGH : [10000000, +infinity)
```

These bins are solely for learning SQL, **not a standard for all order types**. For other metrics, substitute a versioned binning policy.

### 10.1. Computing PSI with smoothing and sample thresholds

```sql
WITH periods AS (
    SELECT 'REFERENCE'::text AS period
    UNION ALL SELECT 'CURRENT'::text
),
all_bins AS (
    SELECT unnest(ARRAY[
        'MISSING', 'NEGATIVE', 'LOW',
        'MID', 'HIGH', 'VERY_HIGH'
    ]) AS bin_name
),
input_rows AS (
    SELECT
        'REFERENCE'::text AS period,
        amount_vnd_minor
    FROM dq_orders_closed
    WHERE dataset_version = :reference_version
      AND tenant_id = :tenant_id
      AND source_system = :source_system
      AND customer_segment IS NOT DISTINCT FROM :customer_segment
      AND order_status = 'CONFIRMED'

    UNION ALL

    SELECT
        'CURRENT'::text AS period,
        amount_vnd_minor
    FROM dq_orders_closed
    WHERE dataset_version = :current_version
      AND tenant_id = :tenant_id
      AND source_system = :source_system
      AND customer_segment IS NOT DISTINCT FROM :customer_segment
      AND order_status = 'CONFIRMED'
),
binned AS (
    SELECT
        period,
        CASE
            WHEN amount_vnd_minor IS NULL THEN 'MISSING'
            WHEN amount_vnd_minor < 0 THEN 'NEGATIVE'
            WHEN amount_vnd_minor < 100000 THEN 'LOW'
            WHEN amount_vnd_minor < 1000000 THEN 'MID'
            WHEN amount_vnd_minor < 10000000 THEN 'HIGH'
            ELSE 'VERY_HIGH'
        END AS bin_name
    FROM input_rows
),
counts AS (
    SELECT
        period, bin_name, COUNT(*)::numeric AS n
    FROM binned
    GROUP BY period, bin_name
),
complete_grid AS (
    SELECT
        p.period, b.bin_name,
        COALESCE(c.n, 0::numeric) AS n
    FROM periods AS p
    CROSS JOIN all_bins AS b
    LEFT JOIN counts AS c
      ON c.period = p.period
     AND c.bin_name = b.bin_name
),
totals AS (
    SELECT period, SUM(n) AS n_total
    FROM complete_grid
    GROUP BY period
),
smoothed AS (
    SELECT
        g.period,
        g.bin_name,
        t.n_total,
        (g.n + 0.5::numeric)
        / (t.n_total + 0.5::numeric * 6) AS share
    FROM complete_grid AS g
    JOIN totals AS t ON t.period = g.period
),
pairs AS (
    SELECT
        r.bin_name,
        r.n_total AS n_reference,
        c.n_total AS n_current,
        r.share AS p_reference,
        c.share AS p_current
    FROM smoothed AS r
    JOIN smoothed AS c ON c.bin_name = r.bin_name
    WHERE r.period = 'REFERENCE'
      AND c.period = 'CURRENT'
)
SELECT
    MAX(n_reference) AS n_reference,
    MAX(n_current) AS n_current,
    CASE
        WHEN MAX(n_reference) < :min_reference_n
          OR MAX(n_current) < :min_current_n
            THEN NULL
        ELSE SUM(
            (p_current - p_reference)
            * LN(p_current / p_reference)
        )
    END AS psi,
    CASE
        WHEN MAX(n_reference) < :min_reference_n
          OR MAX(n_current) < :min_current_n
            THEN 'INSUFFICIENT_DATA'
        ELSE 'COMPUTED'
    END AS computation_status
FROM pairs;
```

### 10.2. Reading results without over-interpreting

1. `:min_reference_n` and `:min_current_n` are set by policy. Neither 30 nor 100 fits every dataset.
2. Pseudocounts add **0.5 to every bin** and renormalize via `n_total+6*0.5`. Shares in each period sum to 1 with no `log(0)`.
3. An empty set would still produce numbers from smoothing, yet the `CASE` returns `INSUFFICIENT_DATA` on low sample counts.
4. `MISSING` and `NEGATIVE` remain in the denominator; check them separately with dedicated DQ rules.
5. The query **does not verify manifests, readiness, or semantic compatibility**; confirm those prerequisites before calling the score comparable drift.
6. Never treat PSI across different `binning_version`s as the same metric. If a new group has no history, report `NEW_COHORT`/UNKNOWN.
7. `customer_segment IS NOT DISTINCT FROM :customer_segment` can match a `NULL` segment; never assume missing segments are valid without a completeness rule.

### 10.3. Which bin contributed?

Reuse the CTEs from Section 10.1 and swap the final `SELECT`:

```sql
-- CTE 'pairs' is defined in section 10.1.
SELECT
    bin_name,
    p_reference,
    p_current,
    p_current - p_reference AS share_delta,
    (p_current - p_reference)
      * LN(p_current / p_reference) AS psi_contribution
FROM pairs
ORDER BY psi_contribution DESC, bin_name;
```

If `MISSING` drives most of the drift, inspect schema/completeness; if `VERY_HIGH` jumped alongside B2B share, stratify and compare per segment. Never auto-flag individual records in the high bin as `FAIL`.

## 11. Cross-checking multiple views of a drift event

### 11.1. Category drift: new or missing codes

For `channel_code`, store per-period category shares and raw source codes. Keep `NULL`, `UNKNOWN_CODE`, and `NEW_APPROVED_CODE` separate. A newly catalog-effective code may be valid; the same code appearing because a parser shifted columns is a bug to fix.

### 11.2. Quantiles and tail shifts

A report should include:

```text
count_reference, count_current
mean_ref, mean_current
p50_ref, p50_current, delta_p50
p90_ref, p90_current, delta_p90
p99_ref, p99_current, delta_p99
null_share_ref, null_share_current
category_share_delta_percentage_points
source_arrival_coverage
```

A jump in `p99` with flat `p50` may come from large enterprise orders or a unit conversion bug on a subset of records. Drill down raw-to-curated using source/event IDs rather than guessing from the mean.

### 11.3. One shift with multiple simultaneous causes

Suppose simultaneously:

- A new campaign pushes B2B from 20% to 50%.
- Reporting FX rates update per policy.
- B2C loses 10% of records to ingestion lag.

A large PSI mixes all three effects. Verify each source/cause, rerun once sources complete, and apply **both `VERIFIED_BUSINESS_CHANGE` and `VERIFIED_DQ_INCIDENT`** if needed—never pick one explanation and ignore the rest.

## 12. Evidence-backed root-cause investigation workflow

### 12.1. Five ordered inspection layers

**Layer 1 — Source:** are expected sources, partitions, and event IDs complete, watermarks/offsets closed, and no retries/duplicate keys?

**Layer 2 — Contract:** did required fields, code sets, units/currency, temporal references, uniqueness, join cardinality, or schemas change?

**Layer 3 — Comparison:** do reference and current share grain, semantic versions, event-time windows, cohorts, and sufficient sample size?

**Layer 4 — Signal:** separate counts vs. shares, between-group vs. within-group, contributing groups/bins, seasonality, and onset timing.

**Layer 5 — Business evidence:** do campaigns/releases, source docs, ledgers, and price schedules match direction, scope, and timing? Are any DQ bugs occurring concurrently?

If an **evidenced hard-rule FAIL** is found, handle it immediately per policy without waiting for PSI to cross a threshold. If sources are incomplete, hold root-cause conclusions at `INSUFFICIENT_DATA` with an owner and `recheck_at`.

### 12.2. Hypothesis matrix

| Hypothesis | Signs | Verification | Action |
| --- | --- | --- | --- |
| H1: Genuine B2B growth | Sources complete, campaign active in period, new customers verified | Contracts/source events, counts/unique keys | Confirm valid shift once quality rules pass. |
| H2: Double conversion | Amounts jump by 100/1,000/25,000 post-deploy | Raw vs. normalized, FX/unit policy | Open incident and reprocess affected slice. |
| H3: B2C arriving late | B2C watermark behind period end | Manifest, expected IDs, SLA | Do not conclude business drift; check timeliness rule. |
| H4: Channel mix shift | Within-group stable, group weights changed | Cohort breakdown, channel mapping | Business shift if verified. |
| H5: JOIN fan-out | Total rows rise while distinct orders stay flat | PK/FK/join cardinality, fan-out ratio | Fix ETL and reconcile aggregates. |
| H6: Stale baseline | Fixed reference differs, seasonal/peer matches | Baseline/version and business calendar | Propose new baseline with approval. |
| H7: Field semantics changed | Amount switched from gross to net | Contract, producer changelog, source | Stop direct comparison; version the metric. |

### 12.3. Illustrative investigation sequence

Suppose `PSI(amount)=0.31` after period close:

1. Check manifests: if B2C is still 25% short, do not interpret as real demand shift yet.
2. Once sources complete, check currency/normalization versions and logical order counts by source.
3. Notice USD orders post-release have unusually high VND amounts; inspect raw amounts, rate versions, and formulas.
4. Reconciliation proves the job **multiplied the FX rate twice**. Rule `AMOUNT_CONVERSION_RECONCILIATION` evaluates to `FAIL`; that is the actual DQ incident proof.
5. Quarantine/recompute affected records, reconcile downstream, and **never use the buggy period as a new baseline**.

Conversely, if no transformation bug exists, B2B volume matches contracts/campaigns, sources are complete, and quality rules pass, verify this as a **valid business change**. Identical PSI values can lead to completely opposite actions.

## 13. Separating DQ outcomes from drift explanations

### 13.1. Two independent axes

**Per-rule DATA_QUALITY outcomes:**

- `PASS`: specific rule evaluated with sufficient data and satisfied.
- `FAIL`: evidence proves rule violation.
- `INSUFFICIENT_DATA`: missing source, context, snapshot, sample, or reliable reference.
- `NOT_APPLICABLE`: rule does not apply under verifiable conditions.

**Distribution explanation statuses:**

- `NO_MATERIAL_SHIFT`: no signal exceeding notable thresholds under current metric/policy.
- `SHIFT_UNEXPLAINED`: signal present, lacking evidence to determine cause.
- `VERIFIED_BUSINESS_CHANGE`: shift verified valid in scope and timing, with no related defects found in checked scope.
- `VERIFIED_DQ_INCIDENT`: an independent DQ rule confirmed a defect affecting the distribution.
- `MIXED_CAUSES`: both a valid shift and a verified defect occurred.
- `NOT_EVALUABLE`: cannot compare due to low sample, semantic mismatch, or unready source/reference.

`NO_MATERIAL_SHIFT` does not mean every record `PASS`es accuracy. `VERIFIED_BUSINESS_CHANGE` does not waive hard rules. If a drift job fails due to timeout, record `execution_status=FAILED` separately rather than marking data quality `FAIL` across the board.

### 13.2. Status matrix

| Situation | Drift classification | Specific DQ rule | Appropriate action |
| --- | --- | --- | --- |
| Verified B2B campaign; sources complete and related rules pass | `VERIFIED_BUSINESS_CHANGE` | `PASS` for rules actually evaluated | Explain, monitor, consider baseline review. |
| Verified wrong FX conversion | `VERIFIED_DQ_INCIDENT` | `FAIL` accuracy/semantics | Quarantine/reprocess affected outputs. |
| B2C source behind watermark | `NOT_EVALUABLE` or provisional signal | `INSUFFICIENT_DATA` for distribution, separate timeliness | Recheck, monitor SLA. |
| High PSI on 8 records, minN=50 | `NOT_EVALUABLE` | `INSUFFICIENT_DATA` | Do not conclude; gather more samples. |
| Low PSI, 200 duplicate event IDs | `NO_MATERIAL_SHIFT` on metric | `FAIL` uniqueness | Fix duplicates; low PSI grants no exemption. |
| Amount metric inapplicable to HEARTBEAT event | `NOT_EVALUABLE` | `NOT_APPLICABLE` on amount rule | Skip this metric, continue other rules. |

### 13.3. Scope of a conclusion

A conclusion on `amount_vnd` for `source=A, segment=B2B, week=W49` must never be extrapolated to:

- All customer segments or the entire company.
- Other fields like customer identity, shipping address, or payment accuracy.
- Stores lacking reference readiness.
- Prior/subsequent weeks with different policy/rate versions.

Store `rule_id`, `cohort_key`, `reference_version`, `current_version`, `evaluated_at`, `evidence_ref`, and owner to bound claims strictly to what was checked.

## 14. Java 17: evidence-based triage without turning PSI into a defect

The Java 17 code below illustrates **post-PSI decision logic**, not an automated root-cause discovery engine. It uses immutable types and separates rule outcomes, causes, and actions.

```java
import java.util.Objects;

public final class DistributionDriftTriage {
    public enum QualityOutcome {
        PASS, FAIL, INSUFFICIENT_DATA, NOT_APPLICABLE
    }

    public enum DriftCause {
        NO_MATERIAL_SHIFT,
        VERIFIED_BUSINESS_CHANGE,
        VERIFIED_DQ_INCIDENT,
        SHIFT_UNEXPLAINED,
        NOT_EVALUABLE
    }

    public enum Action {
        MONITOR,
        ALERT_REVIEW,
        HOLD_AND_REPROCESS,
        REBASELINE_REVIEW
    }

    public record Policy(
        String policyVersion,
        double alertPsi,
        long minimumReferenceCount,
        long minimumCurrentCount,
        boolean approved
    ) {}

    public record Evidence(
        boolean sourceReady,
        boolean referenceReady,
        boolean metricSemanticsVerified,
        boolean snapshotScopeVerified,
        boolean qualityBreachVerified,
        boolean businessChangeVerified,
        boolean businessEvidenceCoversShift,
        boolean ruleApplicable
    ) {}

    public record Distribution(
        long nReference,
        long nCurrent,
        Double psi,
        String baselineVersion,
        String currentVersion
    ) {}

    public record Assessment(
        QualityOutcome outcomeForDriftExplanationRule,
        DriftCause cause,
        Action action,
        String reasonCode
    ) {}

    public static Assessment assess(
        Policy policy,
        Evidence evidence,
        Distribution distribution
    ) {
        Objects.requireNonNull(evidence, "evidence");
        Objects.requireNonNull(distribution, "distribution");

        if (!evidence.ruleApplicable()) {
            return new Assessment(
                QualityOutcome.NOT_APPLICABLE,
                DriftCause.NOT_EVALUABLE,
                Action.MONITOR,
                "METRIC_OUTSIDE_RULE_SCOPE");
        }

        // A verified breach is a DQ incident even if PSI is low.
        // Caller must verify breaches via independent rules/evidence.
        if (evidence.qualityBreachVerified()) {
            return new Assessment(
                QualityOutcome.FAIL,
                DriftCause.VERIFIED_DQ_INCIDENT,
                Action.HOLD_AND_REPROCESS,
                "VERIFIED_QUALITY_BREACH");
        }

        if (!validPolicy(policy)
                || !evidence.sourceReady()
                || !evidence.referenceReady()
                || !evidence.metricSemanticsVerified()
                || !evidence.snapshotScopeVerified()
                || distribution.nReference()
                    < policy.minimumReferenceCount()
                || distribution.nCurrent()
                    < policy.minimumCurrentCount()
                || distribution.psi() == null
                || !Double.isFinite(distribution.psi())
                || distribution.psi() < 0.0
                || blank(distribution.baselineVersion())
                || blank(distribution.currentVersion())) {
            return new Assessment(
                QualityOutcome.INSUFFICIENT_DATA,
                DriftCause.NOT_EVALUABLE,
                Action.ALERT_REVIEW,
                "COMPARISON_NOT_READY");
        }

        if (distribution.psi() < policy.alertPsi()) {
            return new Assessment(
                QualityOutcome.PASS,
                DriftCause.NO_MATERIAL_SHIFT,
                Action.MONITOR,
                "PSI_BELOW_ALERT_THRESHOLD");
        }

        if (evidence.businessChangeVerified()
                && evidence.businessEvidenceCoversShift()) {
            return new Assessment(
                QualityOutcome.PASS,
                DriftCause.VERIFIED_BUSINESS_CHANGE,
                Action.REBASELINE_REVIEW,
                "BUSINESS_CHANGE_EXPLAINS_SHIFT");
        }

        return new Assessment(
            QualityOutcome.INSUFFICIENT_DATA,
            DriftCause.SHIFT_UNEXPLAINED,
            Action.ALERT_REVIEW,
            "DRIFT_REQUIRES_INDEPENDENT_EVIDENCE");
    }

    private static boolean validPolicy(Policy p) {
        return p != null
            && p.approved()
            && !blank(p.policyVersion())
            && Double.isFinite(p.alertPsi())
            && p.alertPsi() >= 0.0
            && p.minimumReferenceCount() > 0
            && p.minimumCurrentCount() > 0;
    }

    private static boolean blank(String text) {
        return text == null || text.isBlank();
    }
}
```

### 14.1. Why `PASS` here does not mean all data is good

`outcomeForDriftExplanationRule` is solely the outcome **of the distribution-explanation rule**, not a rollup of completeness/accuracy/validity. When PSI is below threshold, `PASS` states **no material drift signal under the policy**; customer-identity bugs or duplicates can exist without raising PSI.

`qualityBreachVerified=true` must only be supplied **after another rule produced evidence**, never inferred from PSI. The example prioritizes breaches even when a business change coincides; production should also store `MIXED_CAUSES` and evidence references to capture multiple concurrent causes.

### 14.2. Limitations of the sample code

- `sourceReady/referenceReady` require manifests/watermarks verified over the exact same scope, not guessed booleans.
- `businessEvidenceCoversShift` requires matching campaigns/releases, effective dates, and groups—not an unrelated ticket.
- `policyVersion` and data versions must be persisted to a decision ledger; the code performs no I/O or transactions.
- `Double` suits the **statistical PSI index**, yet never use `double` for raw monetary amounts or FX conversions; use `BigDecimal/NUMERIC` for money.
- Here `HOLD_AND_REPROCESS` illustrates breach response; production requires gating per dataset/destination and evidence.
- No confidence intervals or actual data-drift calculation happen here; PSI computation must be tested separately for sample counts, smoothing, binning, and null policies.
- If `businessChangeVerified=true` while the data contract still fails, the breach branch executes first; business changes never excuse defects.

### 14.3. Essential test suite

| Input | Result |
| --- | --- |
| PSI 0.05, threshold 0.1; sources ready, no breach | `NO_MATERIAL_SHIFT` / MONITOR. |
| PSI 0.31, matching group campaign verified | `VERIFIED_BUSINESS_CHANGE` / REBASELINE_REVIEW. |
| PSI 0.31, no verified business evidence yet | `SHIFT_UNEXPLAINED` / ALERT_REVIEW. |
| PSI 0.01, evidenced unit mismatch | `VERIFIED_DQ_INCIDENT` / HOLD_AND_REPROCESS. |
| PSI 0.31, `sourceReady=false` | `NOT_EVALUABLE` / INSUFFICIENT_DATA. |
| PSI 0.31, 8 records, minN 50 | `NOT_EVALUABLE` / INSUFFICIENT_DATA. |
| Differing `normalization_version`, incomparable | `NOT_EVALUABLE` / INSUFFICIENT_DATA. |
| PSI `NaN`, `Infinity`, negative, or blank reference version | `NOT_EVALUABLE` / INSUFFICIENT_DATA. |
| Rule inapplicable to HEARTBEAT event | `NOT_APPLICABLE` for this rule; other rules still run. |

## 15. Evidence-driven response pipeline

```mermaid
flowchart TD
    A["Producer + business event + manifest"] --> B["Raw + source keys"]
    B --> C["Profile, normalize unit/currency, validate"]
    C --> D["Reference snapshots + watermark + expected groups"]
    D --> E{"Sources and metrics comparable?"}
    E -->|No| F["INSUFFICIENT_DATA + owner + recheck/SLA"]
    E -->|Yes| G["Stable cohorts + fixed baseline bins"]
    G --> H["PSI/quantiles + null/dup/arrival metrics"]
    H --> I{"Verified hard DQ breach?"}
    I -->|Yes| J["FAIL rule + quarantine/correct/reprocess"]
    I -->|No| K{"Material shift?"}
    K -->|No| L["MONITOR; quality checks keep running"]
    K -->|Yes| M["Drill-down cohort/mix/seasonality + source facts"]
    M --> N{"Evidence confirms root cause?"}
    N -->|Valid business change| O["Explain + review baseline"]
    N -->|DQ incident| J
    N -->|Insufficient| P["ALERT_REVIEW + recheck + risk gating"]
    F --> Q["Versioned evidence + decisions"]
    J --> Q
    L --> Q
    O --> Q
    P --> Q
```

### 15.1. Response tiers

| Situation | Decision |
| --- | --- |
| Low drift, complete data, no proven quality breaches | Monitor; never claim absolute record-level perfection. |
| High drift, verified valid change | Explain on dashboard; consider **approved** new baseline. |
| High drift, unfinalized source/reference | Record `INSUFFICIENT_DATA`; alert/recheck, track timeliness if past SLA. |
| High drift, suspected mapping bug not yet confirmed | Isolate/investigate; hold publish or warn per risk policy. |
| Proven hard-rule `FAIL` | Quarantine/correct/reprocess affected slice. |
| Stale baseline after valid change | Open rebaseline workflow; keep historical drift records. |
| Valid mix shift alongside missing source | Record multiple causes; fix source and recompute without masking the defect. |

**Blocking publication** must be governed by dataset and destination policies; high PSI alone is not sufficient authority to block all data. Financial reporting may fail closed per policy, whereas exploratory dashboards may attach `PROVISIONAL`; every choice needs an owner and evidence.

### 15.2. Reproducible evidence log

```yaml
run_id: "dq-20261210-1100"
dataset: "sales.orders"
metric_id: "CONFIRMED_ORDER_AMOUNT_VND"
cohort:
  tenant_id: "T1"
  source_system: "WEB_A"
  customer_segment: "B2B"
reference_version: "orders-week48-closed"
current_version: "orders-week49-closed"
normalization_version: "money-v5"
business_calendar_version: "calendar-v3"
binning_version: "order-amount-bins-v2"
baseline_version: "b2b-orders-v4"
policy_version: "drift-policy-v3"
reference_ready: true
source_manifest_verified: true
metric_semantics_verified: true
n_reference: 2500
n_current: 2700
psi: 0.31
drift_classification: "SHIFT_UNEXPLAINED"
outcome_for_drift_explanation: "INSUFFICIENT_DATA"
reason_code: "NEEDS_BUSINESS_AND_SOURCE_EVIDENCE"
evidence_refs: []
action: "ALERT_REVIEW"
owner: "sales-data-platform"
evaluated_at: "2026-12-10T11:00:00+07:00"
recheck_at: "2026-12-10T14:00:00+07:00"
execution_status: "SUCCEEDED"
```

**All timestamps and PSI values are synthetic examples.** A production log should point to actual manifests/versions, cohort keys, and properly access-controlled references. Never copy raw personal data into tickets unnecessarily.

### 15.3. Incident management

1. **Detect:** metric crosses threshold or hard rule fails.
2. **Triage:** verify source completeness/semantics before interpreting.
3. **Contain:** hold/warn downstream destinations if risk demands; never delete raw data.
4. **Diagnose:** compare cohorts for business change vs. DQ breach within identical scope and dates.
5. **Repair:** fix upstream/transform and replay idempotently by logical keys without duplicates.
6. **Reconcile:** verify row counts, metrics, downstream data versions, and published reports.
7. **Close:** store root cause, evidence, owner, timestamps, impact, and rule/baseline improvements.

If bad numbers were already published, **fixing staging is not enough**. Identify which reports/consumers used which version, publish corrections/restatements, track applied versions, and reconcile post-fix.

## 16. KPIs and evaluating monitoring quality

### 16.1. Dashboards must use proper denominators

| KPI | Denominator / unit | Meaning |
| --- | --- | --- |
| `arrival_coverage` | Received distinct logical event IDs / manifest expected IDs. | Catches lost sources, not just row errors. |
| `group_coverage` | Expected groups with complete snapshots / expected groups. | Prevents absent groups from vanishing off charts. |
| `scoring_coverage` | Eligible and scored cohorts / cohorts due for evaluation. | Avoids "0 alerts" caused by scorer failure. |
| `not_evaluable_cohorts` | Cohorts marked UNKNOWN due to low sample, source, or semantics. | Monitors blind spots. |
| `unexplained_shift_count` | Groups still awaiting root-cause determination. | Backlog by owner/SLA. |
| `verified_business_shifts` | Groups with valid-change evidence. | Identifies which baselines warrant review. |
| `verified_dq_incidents` | Confirmed incidents, deduplicated by incident ID. | Prevents counting one bug firing 10 alerts as 10 incidents. |
| `affected_record_count` | Logical records in incident scope. | Distinct from cohort count. |
| `null/invalid/duplicate_rate` | Rule-level denominator at proper grain. | DQ metrics independent of PSI. |
| `mean_time_to_explain` | Time from alert to evidence-backed classification. | Investigation efficiency. |
| `baseline_age` | Reference age/version per calendar. | Monitors stale baselines. |
| `consumer_reconciliation_coverage` | Consumers on corrected version / affected consumers. | Verifies clean incident closure. |

### 16.2. Example with 100 cohorts

There are **100 groups** due for evaluation today: **90** have complete sources, references, and samples; 10 do not. Among the 90 scored groups, **30** have drift signals. Within those 30:

- 12 are verified as valid business shifts.
- 5 are verified as DQ incidents.
- 13 lack sufficient evidence to classify yet.

```text
scoring_coverage = 90 / 100 = 90%
flagged_share_scored = 30 / 90 ≈ 33.33%
explanation_coverage_flagged = (12 + 5) / 30 ≈ 56.67%
unresolved_flagged = 13
not_evaluable = 10
```

Do **not** say 5/100 means "5% of records are wrong": that is 5 **cohorts with incidents**, which may span a handful of records or millions; unscored groups may also contain incidents.

### 16.3. Confusion matrix for the goal "detecting DQ incidents"

| | Confirmed DQ incident | No incident after independent check |
| --- | ---: | ---: |
| Drift detector alerted | TP | FP |
| Detector did not alert | FN | TN |

```text
precision = TP / (TP + FP)
recall = TP / (TP + FN)
FPR = FP / (FP + TN)
FNR = FN / (FN + TP)
```

Suppose an independent labeled set has 1,000 cohorts and 100 real incidents. The detector alerts on 140 cohorts, of which 70 have incidents:

```text
TP = 70; FP = 70; FN = 30; TN = 830
precision = 70/140 = 50%
recall = 70/100 = 70%
FPR = 70/900 ≈ 7.78%
FNR = 30/100 = 30%
```

Some **FPs for the DQ goal** are actually useful business shifts that can route to business-insights channels instead of being discarded. If the detector's goal is spotting **any distribution shift**, ground-truth labels must be defined accordingly.

You cannot measure FN if you **only review alerts**. Sample representatively from non-alerted and unscored groups as well; keep `UNRESOLVED` where truth is unknown rather than defaulting to TN. Labels can arrive late, so set review cutoffs and evaluate by cohort/time window.

## 17. Pitfalls to avoid

| Pitfall | Consequence | Prevention |
| --- | --- | --- |
| "High PSI means bad source data." | False alarms on campaigns/seasonality. | Independent rules and source truth. |
| "Low PSI proves all data is right." | Misses link/identity/accuracy bugs. | Check all DQ dimensions. |
| Comparing closed period against loading period | False drift from missing source data. | Manifests, watermarks, as-of readiness. |
| Counting delivery attempts as logical orders | Retries/CDC create fake growth. | Grain, event IDs, dedupe, idempotency. |
| Comparing USD against VND or g against kg | Unit mismatch mistaken for shift. | Versioned normalization policy. |
| Using ingest date for historical transactions | Wrong period and seasonality comparison. | Business event time/calendar. |
| Rebaselining immediately on a buggy batch | Bug gets "swallowed" as normal. | Update only on verified sources. |
| Re-binning current dynamically | PSI loses comparability. | Fixed bins from reference/version. |
| Filtering out all NULL/unknown first | Artificially clean metrics, lost DQ bugs. | Separate missing bin and completeness metrics. |
| Not segmenting cohorts | Mix shift mistaken for within-group price shift. | Cohort breakdowns, Simpson/mix analysis. |
| Over-fragmenting cohorts | Every group falls below minN, zero detections. | Justified cohort design and bounds. |
| Copying PSI thresholds from blogs | High FP/FN due to differing samples/cohorts. | Calibrate with independent labels and impact. |
| Missing source emits no alert | Pipeline looks falsely healthy. | Expected group coverage checks. |
| Announcement waives DQ checks | Bugs hide alongside real campaigns. | Reconcile each scope/window. |
| Using `MAX(timestamp)` as completeness proof | One fresh source masks another lagging source. | Watermarks per tenant/source/period. |
| Using unverified confidence as truth | Circular reasoning. | Independent review/verification, audit. |

## 18. Practice exercises with answers

### Exercise 1 — Three causes of rising B2B share

Prior B2B share was 20%, today's dashboard shows 65%; a new campaign launched and the B2C source is still missing.

**Answer:** Do not confirm `VERIFIED_BUSINESS_CHANGE` from the dashboard alone. Check manifests/expected keys and close timestamps by source/segment. Set `INSUFFICIENT_DATA` for root cause and track source SLAs. Once B2C completes, re-evaluate the shift; the campaign only explains the slice verified in matching scope and time.

### Exercise 2 — Mix shift and overall mean

```text
Before: 8000 B2C @ 200000 VND, 2000 B2B @ 4000000 VND
After:  4000 B2C @ 200000 VND, 6000 B2B @ 4000000 VND
```

**Answer:** Mean before is 960,000 VND; mean after is 2,480,000 VND, up ~158.33%. **No within-group mean shift occurred**; the change comes from B2B mix weight. If sources are complete and the campaign is real, this can be a valid business change.

### Exercise 3 — Three-bin PSI

`p=(0.5,0.3,0.2)` and `q=(0.3,0.4,0.3)`:

```text
PSI =
 (0.3-0.5)*ln(0.3/0.5)
+(0.4-0.3)*ln(0.4/0.3)
+(0.3-0.2)*ln(0.3/0.2)
≈ 0.1715
```

**Question:** Are 17.15% of records defective? **No**, this is solely a bin-share divergence index.

### Exercise 4 — Bins and zero-bins

Reference has `LOW=70%`, `HIGH=30%`; current has `LOW=90%`, `HIGH=10%`. An engineer re-splits quantile bins separately each period to keep counts equal.

**Answer:** Invalid comparison because bin boundaries moved. Use a **fixed binning policy** from the reference. When a bin has zero share, apply a pseudocount + renormalization policy or track new/disappeared categories separately; always record version and minimum sample.

### Exercise 5 — Amounts jump 1,000x

After a release, median amount jumps 1,000x across all channels; order counts and sources are complete. Raw and curated fail reconciliation because the same FX pair was multiplied twice.

**Answer:** Source/FX lineage reconciliation confirms semantic/accuracy rule `FAIL`, concluding `VERIFIED_DQ_INCIDENT`. Quarantine/recompute affected slices; never label it business growth and never use the defective period as a new baseline.

### Exercise 6 — Planned closure vs. missing source

Store A has 0 orders on Sunday per its approved holiday calendar. Source B also has 0 orders, yet its manifest expects 5,000 and is past deadline.

**Answer:** A can be `NOT_APPLICABLE` for a "mandatory daily orders" rule per calendar. B is a completeness/timeliness incident confirmed by manifest evidence. Never apply a single "0 orders = error" threshold to every source.

### Exercise 7 — SQL drill-down

Perform:

1. Compare `COUNT(*)` and `COUNT(DISTINCT order_id)` by `version,tenant,source` to catch fan-outs.
2. Compute `channel_code` shares, separating `NULL` and unapproved codes.
3. Use `LEFT JOIN` from the manifest to spot expected sources with 0 rows; check manifest source coverage.
4. Compute p50/p90/p99 amounts under matching VND policy without mixing refunds and confirmed orders.
5. Check `normalization_version` of both periods before PSI.
6. Drill down `MISSING` and `VERY_HIGH` bins, linking raw-to-curated for verification.

**Hint:** use `FULL OUTER JOIN` for new/disappeared groups, handle nullable keys, and avoid `INNER JOIN` that drops missing groups from reports.

### Exercise 8 — Java triage

Using `DistributionDriftTriage`, policy `alertPsi=0.1`, `minimumReferenceCount=50`, `minimumCurrentCount=50`.

| Case | Result |
| --- | --- |
| PSI 0.05; sources ready, no breach | `NO_MATERIAL_SHIFT` / MONITOR. |
| PSI 0.31; campaign verified for period | `VERIFIED_BUSINESS_CHANGE` / REBASELINE_REVIEW. |
| PSI 0.31; no business evidence yet | `SHIFT_UNEXPLAINED` / ALERT_REVIEW. |
| PSI 0.01; unit mismatch evidenced | `VERIFIED_DQ_INCIDENT` / HOLD_AND_REPROCESS. |
| PSI 0.31; source behind watermark | `NOT_EVALUABLE` / INSUFFICIENT_DATA. |
| PSI 0.31; current has 8 records | `NOT_EVALUABLE` / INSUFFICIENT_DATA. |
| PSI `NaN`, `Infinity`, or negative | Cannot `PASS`. |
| Metric rule inapplicable to heartbeat events | `NOT_APPLICABLE`, other rules keep running. |

### Exercise 9 — Scoring coverage

100 cohorts need checking; 90 are ready to score, 30 show drift signals. Among the 30: 12 business shifts, 5 DQ incidents, 13 unclassified.

```text
scoring_coverage = 90/100 = 90%
flagged_share_scored = 30/90 ≈ 33.33%
explanation_coverage_flagged = (12+5)/30 ≈ 56.67%
not_evaluable = 10
unresolved_flagged = 13
```

Do **not** call 5/100 "5% defective data"; it is a cohort count, not a row error rate.

### Exercise 10 — Detector precision/recall

An independent labeled set has 1,000 cohorts and 100 DQ incidents. The detector flags 140 cohorts, containing 70 real incidents.

```text
TP=70, FP=70, FN=30, TN=830
precision=70/140=50%
recall=70/100=70%
FPR=70/900≈7.78%
FNR=30/100=30%
```

If you only review alerts, **FN cannot be measured reliably**. Sample non-alerted and unscored groups too; a valid business shift can be an FP for **DQ incident detection** while still providing valuable insights to business teams.

### Exercise 11 — Mixed causes

This period has a valid B2B campaign, incomplete B2C data, and an FX rate error on a subset of orders.

**Task:** draft an incident plan recording `business_change_id`, `DQ incident_id`, `source readiness`, `reference/currency version`, owner, SLA, record keys, and affected consumers.

**Suggested answer:** Keep three separate tracks: evidenced campaign, verified FX `FAIL`, and B2C `INSUFFICIENT_DATA`. Fix/reprocess bad records; complete missing sources; recompute drift. Once evidence is complete, classify `MIXED_CAUSES` and reconcile reports instead of forcing everything into one cause.

### Exercise 12 — True or false?

| Statement | Answer | Explanation |
| --- | --- | --- |
| "High PSI proves source values are wrong." | **False** | PSI only measures distribution divergence. |
| "Low PSI guarantees zero defects." | **False** | Defects may leave histograms unchanged. |
| "An approved campaign can explain valid drift." | **True, conditionally** | Must match group/period and pass independent DQ checks. |
| "Late sources can produce fake group shares." | **True** | Incomplete sample. |
| "PSI bins should be recomputed separately on current." | **False** | Breaks comparability. |
| "Overall mean can rise via mix shift even if group means stay flat." | **True** | Group weights shifted. |
| "0 alerts indicates high quality." | **False** | Scorer may not have run or sources may be missing. |
| "Manifests matter when checking drift." | **True** | They detect absent sources. |
| "A new category in the approved catalog can be valid." | **True** | Check effective date and business context. |
| "Wrong units can be fixed, replayed, and keep the old baseline." | **True** | Avoids learning standards from defective data. |
| "Drift is a per-record anomaly label." | **False** | Drift is typically a group/period-level metric. |
| "INSUFFICIENT_DATA can still accompany an ALERT." | **True** | Outcome and action are separate axes. |

## 19. Key Takeaways

- **Distribution drift answers "did the distribution change?", not "is the data wrong?".** Seasonality, campaigns, customer mix, or pricing can drive valid drift; real errors can exist even when PSI is near 0.
- Before computing, align **grain, business time, metrics, units/currency, semantic versions, cohorts, reference/current windows, bins, and source completeness**. Never compare a loading period against a closed period as equivalent populations.
- Combine **profiling, quantiles, PSI/JSD/KS, mix vs. within-group decomposition**, manifests/CDC, and raw-to-curated reconciliation to find true causes. Never copy universal cutoffs or update baselines silently to hide bugs.
- Separate **DQ `PASS/FAIL/INSUFFICIENT_DATA/NOT_APPLICABLE`** from **`VERIFIED_BUSINESS_CHANGE`, `SHIFT_UNEXPLAINED`, and `VERIFIED_DQ_INCIDENT`**, storing evidence, runs, policy/baseline versions, owners, timestamps, and scope.
- In DATA_QUALITY, combine PostgreSQL SQL, Java 17, evidence-backed rules, coverage checks, and pipeline monitoring to protect **completeness, validity, accuracy, consistency, uniqueness, and timeliness**, rather than conflating every shift with a quality incident.
