# Detecting Anomalies by Peer Group

A store has a **5% refund rate**. Is this anomalous data? Compared to every store on the platform, the answer might be "yes"; yet if the store sells items with a naturally high return rate, 5% is completely normal. Conversely, 5% can be concerning when stores in the **same category, region, size, and timeframe** typically hover around 2%.

This problem is called **peer-group anomaly detection** (*peer-group anomaly detection* or *contextual anomaly detection*). Instead of comparing an entity to the entire dataset, we compare it to **entities sufficiently similar across factors that influence the metric**. However, groups that are too small, groups chosen after looking at the results, unfinalized data, or grouping attributes unavailable prior to evaluation time can all produce wrong conclusions.

This lesson belongs to the **Anomalous Data** chapter of the **DATA_QUALITY** module. The module's goal is assessing data across **completeness, validity, accuracy, consistency, uniqueness, and timeliness**, rather than merely checking formats. Learners practice data profiling, defining rules/metrics, anomaly detection, quarantining defective records, and pipeline monitoring using SQL/Java. This lesson focuses on **defining peer groups, building baselines, computing anomaly scores, classifying reliability tiers, and checking impact before acting**.

> **Principle:** A point lying far from its peers is a **signal requiring investigation**, not automatic proof that the data source is wrong, the entity is fraudulent, or the record must be deleted. Conclusions depend on group definitions, data quality, sample size, timing, and intended use.

## 1. Learning Objectives

After this lesson, you can:

1. Distinguish **global anomalies**, **contextual/peer-group anomalies**, and **temporal anomalies**.
2. Choose **grain, metric, time window, and grouping attributes** grounded in business drivers.
3. Avoid pitfalls like **overly small groups, outcome leakage, heterogeneous groups, and mixing regular days with holidays**.
4. Compute median, MAD, robust z-score, and explain why results can be undefined.
5. Design baselines **exclusively from eligible historical data**, with a minimum independent entity count and reproducible metadata.
6. Write PostgreSQL SQL for profiling, building historical peer baselines, and producing review lists.
7. Use Java 17+ to compute robust scores and handle low denominators, missing baselines, and zero MAD.
8. Combine peer-group detection with **hard data-quality rules**, manifests, reconciliation, and incident handling.
9. Measure **alert rate, post-review precision, coverage, and drift** per group rather than treating every outlier as an error.
10. Solve exercises with store examples and explained calculations.

## 2. Three Anomaly Types Never to Equate

| Type | Question | Example |
|---|---|---|
| **Global** | Does this value differ from the entire dataset? | Daily revenue of 10 billion exceeds most stores. |
| **Contextual/peer** | Does this value differ from **comparable** entities? | A 5% refund rate is unusually high compared to stores in the same category, region, and size. |
| **Temporal** | Did the entity shift unusually relative to **its own history**? | A store usually refunds 1%, today it jumps to 4%. |

These three lenses complement each other. A store with 5% refunds may not be anomalous in category A, yet **anomalous against its own past**. A store with 10 billion revenue may be normal in the large-scale tier, yet stand out in the small-scale tier.

Counterexamples:

- Fashion stores and convenience stores have different baseline return rates. Mixing both can **over-flag the fashion group**.
- A major-city store and a newly opened rural store have different transaction volumes; comparing **absolute revenue** can be unfair.
- A platform-wide promotional event lifts revenue across most stores: **temporally anomalous** yet possibly **not peer-anomalous** if all peers rise together.
- A pipeline bug drops transactions across all stores from one source: comparing those affected stores internally may **reveal no outliers**. Source–target reconciliation and group-level monitoring are also needed.

**Peer-group detection does not replace hard rules.** If `orders_refunded > orders_completed`, the numbers already violate validity even if every peer in the group shares the same error. If orders were ingested twice, that is a uniqueness and reconciliation defect—never "legitimize" it just because the value falls within the peer range.

## 3. Starting With Grain and Quantities to Compare

Suppose each row represents **one store on one business day**:

```text
grain = (business_date, tenant_id, merchant_id)

orders_completed = count of orders completed on that day
orders_refunded  = count of orders within the completed set recorded as refunded
refund_rate_pct  = 100 × orders_refunded / orders_completed
```

The `refund_rate_pct` metric is meaningful only when the contract clarifies:

- **Denominator set:** completed orders of day D, not all placed orders.
- **Numerator set:** refunded orders belonging to that denominator set per cutoff policy; do not mix refunds of old orders into today's numerator without a matching rule.
- **Finalization point:** day D's rate stabilizes only when the source confirms all orders/refunds for the period have arrived, or watermark / allowed-lateness windows have closed.
- **Identity:** the same order must not be double-counted due to retries.
- **Units:** a value of 5 means **5%**, not 0.05 or 5 points on another scale.

If two sources use different numerators/denominators, a peer table with identical column names is still **ineligible for comparison**.

### 3.1. Comparing Rates Instead of Absolute Counts When Appropriate

Store X has 10 refunds out of 1,000 completed orders (**1%**). Store Y has 5 refunds out of 50 orders (**10%**). X has more refunds in **absolute count**, yet Y has a higher rate.

For different detection goals:

| Goal | Appropriate Metric | Additional Condition |
|---|---|---|
| Detect unusual refund rates | `refund_rate_pct` | Sufficient denominator, consistent numerator/denominator definitions |
| Quantify affected transaction volume | `orders_refunded` | Consider order scale and blast radius |
| Monitor revenue | `gross_sales_vnd` or standardized revenue | Currency unit, FX rate, accounting rules |
| Detect sudden revenue spikes/drops | % change vs. history or seasonal model | Needs entity history and promotional factors |
| Measure pipeline data loss | Source–target key/count discrepancies | Cannot be inferred from peer outliers alone |

**Do not optimize a single score.** An unusual rate over 2 orders versus the same rate over 20,000 orders carries vastly different uncertainty and business impact.

### 3.2. Missing Data Is Not Zero

- `orders_completed = NULL` → **unknown denominator**, do not coerce to 0.
- `orders_completed = 0` → ratio `0/0` is **undefined**, not 0%.
- `orders_refunded = NULL` → data may not be loaded yet; do not treat as zero refunds.
- `orders_refunded > orders_completed` → **invalid** under the example contract.
- `is_final = FALSE` → day may be partially ingested, not ready for the official baseline.

Invalid rows must pass through the **completeness/validity** gate before anomaly scores carry meaning.

## 4. Defining "Similarity" Using Grounded Attributes

In this example, we can define:

```text
peer_group =
    (tenant_id, category_code, region_code,
     size_band, day_of_week)
```

Where:

- `category_code`: product category with similar return behavior.
- `region_code`: region with similar shipping, service, or seasonal habits.
- `size_band`: size tier **determined from history prior to the evaluation period**.
- `day_of_week`: Monday–Sunday, as transaction levels may follow weekly cycles.
- `tenant_id`: authorized comparison/sharing boundary; by default do not use another tenant's data as peers without approval.

Attributes must be **known before observing the target metric**, have effective timestamps, and contain no leaked future data.

### 4.1. Criteria for Selecting Grouping Attributes

An attribute is suitable when it:

1. Has a credible business relationship to the distribution of the target metric.
2. Is available at evaluation time and stable within the period; not recomputed from current outcomes.
3. Is defined consistently and comparably across sources.
4. Does not shrink groups so much that baselines become unestimable.
5. Does not violate access control, purpose limitations, or expose sensitive data.
6. Explains why an entity belongs to a group and preserves **group-transition history**.

**Leakage example:** assigning `size_band` from **the exact day's revenue under check**, then detecting anomalies on that day's revenue. When revenue spikes unexpectedly, the store automatically shifts into the "large" tier and disappears from its old reference group. Determine size bands from **prior-period** revenue or scale, storing effective dates for auditing.

### 4.2. Problems With Overly Granular Grouping

Grouping by `category × region × size_band × weekday × channel × device × campaign` can produce thousands of groups with only 1–3 observations. Then:

- Medians and spreads become unstable.
- One unusual point can dictate the group's median itself.
- MAD can drop to 0 when data is rounded or has only a few values.
- Alert counts fluctuate wildly whenever an entity switches groups.
- The grouping rule itself can fabricate artificial differences.

The fix is not silently dropping attributes. You need a **group hierarchy** and controlled specificity fallbacks.

| Group Level | Condition | Illustrative Action |
|---|---|---|
| L1: category × region × size × weekday | ≥20 stores and stable history | Use the granular group's baseline |
| L2: category × region × size | L1 lacks samples, weekday differences verified minor | Use L2 baseline and record `fallback_level=L2` |
| L3: category × size | L2 lacks samples, comparability proven | Use L3 baseline or flag low confidence |
| No eligible group | Comparability cannot be established | `INSUFFICIENT_PEERS`; never auto-assume "normal" |

**Never expand across tenants**, mix promotional days with regular days, or drop dominant factors just to hit `N`. If using a hierarchy, measure distribution shifts and version `group_definition_version`; the hands-on SQL below **does not auto-fallback**, intentionally preserving missing-baseline states.

## 5. Intuitive Example: Same 5%, Two Different Conclusions

Suppose store M has **5 refunded orders out of 100 completed orders**, rate = **5%**.

| Peer Cohort | Median Refund Rate | MAD | 5% Relative to Group |
|---|---:|---:|---|
| Stores in category A, region X, medium size, same weekday | 2.0 pct pts | 0.4 pct pts | Far above center |
| Stores in category B, region X, medium size, same weekday | 6.0 pct pts | 1.0 pct pts | Near the group's normal level |

Using the robust z-score from the next section:

```text
Category A: robust_z = 0.67448975 × (5.0 - 2.0) / 0.4
                     ≈ +5.06 → needs review

Category B: robust_z = 0.67448975 × (5.0 - 6.0) / 1.0
                     ≈ -0.67 → does not exceed illustrative threshold
```

**The same numeric value yields different peer conclusions** because the underlying distributions differ. However, this **does not mean** store M gets to pick category B to dodge alerts; grouping must reflect the true category and finalized contract.

### 5.1. Group Mixing Effects (Simpson's Paradox and Mix Shift)

Suppose each category's refund rate stays constant, yet order share shifts heavily toward a category with a high return rate. The **platform-wide refund rate can rise** even though no category deteriorated. Looking only at the aggregate easily misdiagnoses the cause.

Conversely, a source outage dropping 20% of completed orders across an entire category **pushes the category's refund rate up across all peers**; compared to equally affected peers, no outlier appears. Hence, combine **per-group checks** with **source-coverage reconciliation** and monitor **group-level metric distributions over time**.

## 6. Building Baselines Without Future Data or Unfinalized Targets

### 6.1. Selecting the Observation Window

Illustrative contract for evaluating day D:

- Use only the **8 weeks prior to day D**: `[D-56 days, D)`.
- Use only the **same day of the week** as day D.
- Include only merchant-days with `is_final = TRUE`, valid group metadata, valid counts, and at least **30 completed orders**.
- Each store must have at least **4 valid historical days** across the 8 same-weekday slots.
- Compute **each store's historical median refund rate**.
- From those per-store medians, compute the **peer median and MAD across peer merchants** in each group.
- Require at least **20 peer merchants** to emit robust scores under the illustrative policy.
- Evaluate day D at a fixed `as_of`, excluding **day D** from the baseline.

Why take **one historical value per merchant**: a store with 8 days of data must not get twice the weight of a store with 4 valid days in the cross-merchant baseline. This is an illustrative design; if the target is **the distribution of all merchant-days**, daily observations may be used directly, provided repeated-merchant dependence is explicitly modeled.

### 6.2. Protecting Temporal Independence

If day D is compared against history **overwritten after `as_of`**, reproducing an old alert can yield different numbers. Production systems require **versioned immutable tables, snapshot IDs, CDC history, or time travel** to reconstruct the exact baseline seen at run time.

Filtering `refreshed_at <= as_of` **does not by itself make data immutable**: if old values were updated in place, current records lack prior values. Persist `baseline_snapshot_id` and reproducible inputs.

### 6.3. Holidays, Campaigns, and Seasonality

Matching the same weekday is a simple cyclical control that fails during:

- Public holidays, paydays, year-end periods.
- Sales campaigns, flash sales, travel seasons.
- Refund policy or shipping policy changes.
- Source outages or shutdowns across a merchant group.
- System-wide extraordinary events.

Dedicated groups by `holiday_type` or model covariates may be used, provided they are **defined in advance with sufficient comparable data**. A never-before-seen campaign cannot be assumed to fit an ordinary 8-week baseline.

## 7. Robust Statistics: Median, MAD, and Robust Z-Score

Given `n` baseline values of peer entities:

\[
x_1, x_2, \ldots, x_n
\]

Median:

\[
m=\operatorname{median}(x_1,\ldots,x_n)
\]

**Median Absolute Deviation (MAD)**:

\[
MAD=\operatorname{median}(|x_1-m|,\ldots,|x_n-m|)
\]

Commonly used robust standardized score:

\[
z_{\text{robust}}=\frac{0.67448975\,(x-m)}{MAD}
\]

The constant ≈ **0.67449** aligns the scale with classical z-scores when the underlying distribution is nearly normal. Do not assume refund-rate variables are **normally distributed**, or that a threshold of `3.5` corresponds to an exact normal p-value.

The illustrative example uses **`|z_robust| ≥ 3.5`** to **route for review**, not to auto-conclude defective data or fraud.

### 7.1. A Complete Worked Baseline

There are **21 peer stores**, each contributing its historical median refund rate:

```text
0.9, 1.1, 1.2, 1.4, 1.5, 1.6, 1.7,
1.8, 1.9, 1.9, 2.0, 2.1, 2.2, 2.3,
2.4, 2.4, 2.5, 2.6, 2.8, 2.9, 3.1 (%)
```

With 21 sorted values, the 11th value is **2.0%**, so `median = 2.0 percentage points`. Taking absolute deviations from 2.0 and sorting ascending, the 11th value is **0.4 percentage points**, so `MAD = 0.4 percentage points`.

For target store `x=5.0%`:

\[
z_{\text{robust}}
=0.67448975\times\frac{5.0-2.0}{0.4}
\approx 5.06
\]

Since `5.06 ≥ 3.5`, the outcome is **`REVIEW_HIGH`**. This is an outlier relative to the defined group and policy, **not conclusive proof of a data-entry error**.

### 7.2. Why Not Use Mean and Standard Deviation Alone?

A few very high points can pull **mean and standard deviation** upward, masking the signal themselves. Median/MAD resist individual outliers better, making them useful for initial profiling.

Yet MAD also has limits:

- **MAD = 0:** many tied values or discrete/rounded data; division by 0 is **undefined**.
- **Group too small:** median/MAD become unstable; never attach high confidence.
- **Bi-modal sub-distributions:** group mixes two dissimilar store types; a single median hides the gap.
- **Systemic failure:** if every peer shares the same defect, one store's score can stay small.
- **Rare rates:** many peers have 0 refunds so MAD=0, yet 1 refund in 1,000 orders is not necessarily dangerous.

When MAD=0, you may try **IQR, quantile envelopes, independent business thresholds, or suitable count/rate models**, **only if pre-approved and validated**. Without a reliable fallback, return **`DEGENERATE_BASELINE`** and require review—**never divide by an arbitrary epsilon and generate giant scores**.

### 7.3. Denominator Order Counts Create Uncertainty

Example:

| Store | Refunded / Completed | Rate |
|---|---|---:|
| A | 1 / 2 | 50% |
| B | 5 / 100 | 5% |
| C | 50 / 1,000 | 5% |

B and C have the same rate, yet C carries far stronger evidence of the true underlying rate. A has the highest rate, but its **denominator is only 2**. The lesson policy assigns A to **`LOW_EXPOSURE`** instead of scoring robust z and calling it an error. Separate business checks may still open if absolute values or validity raise concern.

For counts/rates, advanced methods can use **binomial/Beta-binomial** models, confidence intervals, hierarchical models, or appropriate tests. Probabilistic models must account for **overdispersion, transaction correlation, sampling risk, and between-merchant variation**. The threshold `orders_completed ≥ 30` is purely **illustrative**, and does not guarantee equal precision across rates.

## 8. PostgreSQL: Data Model and Input Guardrails

Examples use **PostgreSQL 15+**, with data already standardized and bucketed at the right grain. We store **refund rates as two counters**, avoiding premature rate rounding.

```sql
CREATE TABLE merchant_day_quality (
    business_date DATE NOT NULL,
    tenant_id TEXT NOT NULL,
    merchant_id TEXT NOT NULL,
    category_code TEXT NOT NULL,
    region_code TEXT NOT NULL,
    size_band TEXT NOT NULL,
    orders_completed INTEGER NOT NULL,
    orders_refunded INTEGER NOT NULL,
    gross_sales_vnd NUMERIC(20,2) NOT NULL,
    is_final BOOLEAN NOT NULL,
    refreshed_at TIMESTAMPTZ NOT NULL,
    PRIMARY KEY (business_date, tenant_id, merchant_id),
    CHECK (orders_completed >= 0),
    CHECK (orders_refunded >= 0
           AND orders_refunded <= orders_completed),
    CHECK (gross_sales_vnd >= 0),
    CHECK (BTRIM(tenant_id) <> ''),
    CHECK (BTRIM(merchant_id) <> ''),
    CHECK (BTRIM(category_code) <> ''),
    CHECK (BTRIM(region_code) <> ''),
    CHECK (BTRIM(size_band) <> '')
);
```

**Contract assumptions:**

1. One row aggregates **one merchant on one day**, not one order.
2. `orders_refunded` counts **refunded orders belonging to the same day's `orders_completed` set**. If a source reports refunds by accounting date for older orders, the metric design must change; the constraint above would no longer hold.
3. `category_code`, `region_code`, and `size_band` reflect **values effective prior to day D**; group changes require history/SCD.
4. `is_final` turns true only when the data window is closed; requires evidenced manifest/checkpoint, not just job completion time.
5. This table represents the **validated data layer**; missing/malformed source data must land in separate raw/quarantine storage rather than vanishing due to DDL rejections.

The `PRIMARY KEY` only prevents duplicate merchant-days in the accepted layer. It **does not guarantee** all source orders were counted, no retries inflated counts, or group metadata is error-free. Integrity checks and reconciliation remain mandatory.

## 9. SQL Profiling: Checking Cohorts and Denominators Before Scoring

### 9.1. Target-Day Status Summary

`$1` is the target date to check, `$2` is the fixed `as_of TIMESTAMPTZ` for the evaluation run.

```sql
WITH scoped AS (
    SELECT
        tenant_id,
        category_code,
        region_code,
        size_band,
        merchant_id,
        orders_completed,
        orders_refunded,
        is_final,
        refreshed_at,
        CASE
            WHEN orders_completed > 0
            THEN 100.0 * orders_refunded / orders_completed
            ELSE NULL
        END AS refund_rate_pct
    FROM merchant_day_quality
    WHERE business_date = $1::DATE
      AND refreshed_at <= $2::TIMESTAMPTZ
)
SELECT
    tenant_id,
    category_code,
    region_code,
    size_band,
    COUNT(*) AS observed_merchants,
    COUNT(*) FILTER (
        WHERE is_final IS FALSE
    ) AS unfinished_merchants,
    COUNT(*) FILTER (
        WHERE orders_completed < 30
    ) AS low_exposure_merchants,
    COUNT(*) FILTER (
        WHERE is_final
          AND orders_completed >= 30
    ) AS score_eligible_merchants,
    SUM(orders_completed) AS total_completed_orders,
    SUM(orders_refunded) AS total_refunded_orders,
    ROUND(
        100.0 * SUM(orders_refunded)
        / NULLIF(SUM(orders_completed), 0), 4
    ) AS pooled_refund_rate_pct
FROM scoped
GROUP BY tenant_id, category_code, region_code, size_band
ORDER BY tenant_id, category_code, region_code, size_band;
```

**Two types of aggregation are not equivalent:**

- `AVG(merchant_refund_rate_pct)` gives **equal weight to every merchant**.
- `100 × SUM(orders_refunded) / SUM(orders_completed)` is an **order-weighted pooled rate**.

One giant merchant can dominate the pooled rate, whereas a per-merchant median describes the **typical merchant**. This lesson chooses the **peer median across merchants**, because the question is "is merchant M anomalous relative to comparable merchants?". Using pooled rates to assess **category-wide risk** is a different metric and must be declared explicitly.

### 9.2. An Empty Dataset Is a State Requiring Inspection

The query above **produces no rows** for a group/day lacking merchants. Reconcile against:

- Roster of **active merchants expected to have a snapshot**.
- Closed manifests and source-confirmed period transaction counts.
- `is_final` status, pipeline lag, watermarks, and quarantine.
- Counts of merchants changing category, region, or size band.

If a partition disappeared due to a pipeline failure, do not infer "0 outliers" from an empty SQL result. When expected inputs are missing, the status must be **`DATA_UNAVAILABLE` or `UNKNOWN`**, never `PASS`.

## 10. PostgreSQL SQL: Historical Peer Robust Baseline

The query below is a self-contained example for **one target date** and one `as_of` milestone. Values like **8 weeks, ≥4 historical periods, ≥20 peer merchants, ≥30 current orders, |z| ≥3.5** are all **illustrative policy parameters**; manage versions in real systems.

### 10.1. Computing Per-Merchant Medians, Then Group Medians

```sql
-- $1: target business_date
-- $2: as_of for the evaluation run (consistent across pipeline)
WITH historical_rows AS (
    SELECT
        tenant_id,
        merchant_id,
        category_code,
        region_code,
        size_band,
        business_date,
        (
            100.0 * orders_refunded
            / NULLIF(orders_completed, 0)
        )::DOUBLE PRECISION AS refund_rate_pct
    FROM merchant_day_quality
    WHERE business_date >= ($1::DATE - 56)
      AND business_date < $1::DATE
      AND EXTRACT(ISODOW FROM business_date)
          = EXTRACT(ISODOW FROM $1::DATE)
      AND is_final IS TRUE
      AND refreshed_at <= $2::TIMESTAMPTZ
      AND orders_completed >= 30
),
peer_history AS (
    SELECT
        tenant_id,
        category_code,
        region_code,
        size_band,
        merchant_id,
        COUNT(*) AS eligible_history_days,
        PERCENTILE_CONT(0.5) WITHIN GROUP (
            ORDER BY refund_rate_pct
        ) AS merchant_history_median_pct
    FROM historical_rows
    GROUP BY
        tenant_id, category_code, region_code,
        size_band, merchant_id
    HAVING COUNT(*) >= 4
),
centers AS (
    SELECT
        tenant_id,
        category_code,
        region_code,
        size_band,
        COUNT(*) AS peer_merchants,
        PERCENTILE_CONT(0.5) WITHIN GROUP (
            ORDER BY merchant_history_median_pct
        ) AS peer_median_pct
    FROM peer_history
    GROUP BY
        tenant_id, category_code, region_code, size_band
),
scales AS (
    SELECT
        c.tenant_id, c.category_code,
        c.region_code, c.size_band,
        c.peer_merchants,
        c.peer_median_pct,
        PERCENTILE_CONT(0.5) WITHIN GROUP (
            ORDER BY ABS(
                h.merchant_history_median_pct - c.peer_median_pct
            )
        ) AS peer_mad_pct
    FROM centers AS c
    JOIN peer_history AS h
      ON h.tenant_id = c.tenant_id
     AND h.category_code = c.category_code
     AND h.region_code = c.region_code
     AND h.size_band = c.size_band
    GROUP BY
        c.tenant_id, c.category_code,
        c.region_code, c.size_band,
        c.peer_merchants, c.peer_median_pct
),
target_rows AS (
    SELECT
        business_date,
        tenant_id,
        merchant_id,
        category_code,
        region_code,
        size_band,
        orders_completed,
        orders_refunded,
        is_final,
        (
            100.0 * orders_refunded
            / NULLIF(orders_completed, 0)
        )::DOUBLE PRECISION AS current_refund_pct
    FROM merchant_day_quality
    WHERE business_date = $1::DATE
      AND refreshed_at <= $2::TIMESTAMPTZ
),
scored AS (
    SELECT
        t.*,
        s.peer_merchants,
        s.peer_median_pct,
        s.peer_mad_pct,
        CASE
            WHEN t.is_final
             AND t.orders_completed >= 30
             AND s.peer_merchants >= 20
             AND s.peer_mad_pct > 0
            THEN
                0.67448975
                * (t.current_refund_pct - s.peer_median_pct)
                / s.peer_mad_pct
            ELSE NULL
        END AS robust_z
    FROM target_rows AS t
    LEFT JOIN scales AS s
      ON s.tenant_id = t.tenant_id
     AND s.category_code = t.category_code
     AND s.region_code = t.region_code
     AND s.size_band = t.size_band
)
SELECT
    business_date, tenant_id, merchant_id,
    category_code, region_code, size_band,
    orders_completed, orders_refunded,
    ROUND(current_refund_pct::NUMERIC, 4)
        AS current_refund_pct,
    peer_merchants,
    ROUND(peer_median_pct::NUMERIC, 4)
        AS peer_median_pct,
    ROUND(peer_mad_pct::NUMERIC, 4)
        AS peer_mad_pct,
    ROUND(robust_z::NUMERIC, 3) AS robust_z,
    CASE
        WHEN is_final IS FALSE
            THEN 'NOT_FINAL'
        WHEN orders_completed < 30
            THEN 'LOW_EXPOSURE'
        WHEN peer_merchants IS NULL OR peer_merchants < 20
            THEN 'INSUFFICIENT_PEERS'
        WHEN peer_mad_pct IS NULL OR peer_mad_pct = 0
            THEN 'DEGENERATE_BASELINE'
        WHEN robust_z >= 3.5
            THEN 'REVIEW_HIGH'
        WHEN robust_z <= -3.5
            THEN 'REVIEW_LOW'
        ELSE 'WITHIN_PEER_RANGE'
    END AS anomaly_status
FROM scored
ORDER BY
    tenant_id, category_code, region_code,
    size_band, merchant_id;
```

**Meaning of each CTE layer:**

1. `historical_rows` accepts only **days prior to D**, same day of the week, finalized snapshots, sufficient orders, and already present at `as_of`.
2. `peer_history` extracts **one historical median per merchant**; drops merchants with fewer than 4 valid periods.
3. `centers` computes the median across per-merchant representative values, along with the **independent merchant count**.
4. `scales` computes the MAD of merchant medians around the group median.
5. `target_rows` retains unfinalized or low-volume merchants to **report their status**, rather than silently dropping them.
6. `scored` computes z only when all data gates pass; otherwise `robust_z = NULL` with explicit reason.
7. The final step classifies **for review**, without deleting records.

### 10.2. Assumptions to Document in Reports

- `size_band` and grouping attributes must hold **values effective prior to prediction time**, not segments derived from day D. For historical tables with metadata changes, **join dimensions by effective date** or use versioned snapshots.
- Each merchant has at least four valid historical days, though day counts may vary. Per-merchant medians mitigate **bias from merchants with more records**, without solving all data dependencies.
- `PERCENTILE_CONT` interpolates medians when counts are even, returning `DOUBLE PRECISION`; robust scores use floats for **statistical analysis**, never for monetary settlement.
- Groups with `peer_mad_pct = 0` return a dedicated status. **Never replace 0 with 0.0001** without an explicit policy.
- Historical tables must have **reproducible versions**. Filtering `refreshed_at <= as_of` alone cannot rescue history overwritten in place.
- An 8-week window does not automatically handle holidays, special events, drift, or changing merchant scale. When data becomes non-comparable, route to `REVIEW_BASELINE` per policy rather than trusting a seemingly exact z.
- The query does not catch merchants **expected to have rows that disappeared entirely**; an active-merchant roster and manifest are needed to measure data coverage.

### 10.3. Limitation When Baseline Does Not Exclude the Target Merchant From Peers

The example excludes **day D's value** of the target merchant, avoiding direct leakage. Yet **merchant M's history prior to D** can still enter the peer set and slightly nudge the group's median/MAD. When groups have few peers or you strictly need **"M compared against other merchants"**, build a **leave-one-merchant-out** baseline per target:

```text
peers_for_M =
    all eligible merchants in the cohort, excluding merchant_id = M
```

Then recompute peer count after removing M, and z may shift too. Do not subtract 1 from `peer_merchants` while keeping the old median/MAD and calling it leave-one-out: you must **recompute the distribution**. For sufficiently large groups, a shared defined baseline may be acceptable, provided the choice is recorded in `rule_version`.

## 11. Statistical Calculations Must Connect to Evidence and Rules

### 11.1. Do Not Automatically Turn Outliers Into Defective Data

A store with a high refund rate might stem from:

- A genuine delivery issue.
- Physically defective merchandise.
- A new return policy.
- Wrong denominator or missing completed orders in the pipeline.
- Duplicate ingestion of refund events.
- Duplicate store keys or wrong merchant mapping.
- Fraud, which can only be concluded from independent business checks and other evidence.

Hence, `REVIEW_HIGH` says **"rate is unusually high relative to peers"**, not `INVALID_DATA` or `FRAUD_CONFIRMED`. Blocking transactions or restricting accounts requires an independent policy and investigation proportionate to the impact.

### 11.2. Groups Assumed Homogeneous That Actually Have Multiple Regimes

If a category has two distinct service types (instant delivery vs. pre-order), refund rates may be **bi-modal**. A single median/MAD describes neither well.

Signs to inspect:

- Histograms/quantiles per group.
- Distributions by sales channel, service type, and time.
- Share of metric values piling up at 0% or 100%.
- Natural clusters lacking business explanation.
- Merchants switching groups or missing metadata.

Additional segmentation or hierarchical models can be considered, provided **incremental lift over old groups** is measured and tiny overfit cohorts are avoided.

### 11.3. Many Checks Generate Many Alerts

Checking **10,000 merchants × 5 metrics** daily means **50,000 comparisons**. Even with a small false-alert rate, total alert volume can be huge. Beyond robust z-scores, you need:

- Deduplicating alerts for the same merchant and root cause.
- Severity based on deviation, exposure, business value, and persistence over time.
- Monitoring **post-review precision** and triage team capacity.
- When using **p-values** from probabilistic models, consider appropriate false discovery rate controls; **robust z-scores are not p-values by themselves**.
- Throttling or ranking alerts when volume exceeds capacity, without silently dropping critical hard-rule alerts.

**Do not set a threshold of 3.5 for every metric and every cohort without validation.** It is an illustrative starting point, not a universal quality SLA.

## 12. Java 17+: Computing Robust Baselines and Classifying States

The Java snippet below takes **pre-verified historical medians per peer merchant** belonging to the same cohort, version, and timestamp. The logic does not load history or enforce data permissions itself; those preconditions are checked in ingestion/feature preparation.

Rates here are **percentage points as `double`** for statistics (e.g. `5.0` means 5%), not types for storing money. For transaction amounts, always use `BigDecimal` or exact decimal types.

```java
import java.util.ArrayList;
import java.util.HashSet;
import java.util.List;
import java.util.Set;

public final class PeerGroupAnomalyCheck {
    public enum State {
        INVALID_INPUT, NOT_FINAL, LOW_EXPOSURE,
        INSUFFICIENT_PEERS, INVALID_BASELINE,
        DEGENERATE_BASELINE,
        REVIEW_HIGH, REVIEW_LOW, WITHIN_PEER_RANGE
    }

    public record PeerHistory(
        String merchantId,
        double historicalMedianRefundPct,
        int validHistoricalDays
    ) {}

    public record Evaluation(
        State state,
        int peerCount,
        Double medianPct,
        Double madPct,
        Double robustZ
    ) {}

    private static double median(List<Double> values) {
        if (values.isEmpty())
            throw new IllegalArgumentException("Empty sample");
        double[] x = values.stream()
            .mapToDouble(Double::doubleValue)
            .sorted()
            .toArray();
        int n = x.length;
        return (n % 2 == 1)
            ? x[n / 2]
            : (x[n / 2 - 1] + x[n / 2]) / 2.0;
    }

    public static Evaluation evaluate(
            int completedOrders,
            int refundedOrders,
            boolean isFinal,
            List<PeerHistory> peerHistory) {

        if (completedOrders < 0 || refundedOrders < 0
                || refundedOrders > completedOrders
                || peerHistory == null) {
            return new Evaluation(
                State.INVALID_INPUT, 0, null, null, null
            );
        }
        if (!isFinal) {
            return new Evaluation(
                State.NOT_FINAL, 0, null, null, null
            );
        }
        if (completedOrders < 30) {
            return new Evaluation(
                State.LOW_EXPOSURE, 0, null, null, null
            );
        }

        Set<String> seen = new HashSet<>();
        List<Double> values = new ArrayList<>();

        for (PeerHistory peer : peerHistory) {
            if (peer == null || peer.merchantId() == null
                    || peer.merchantId().isBlank()) {
                return new Evaluation(
                    State.INVALID_BASELINE, 0, null, null, null
                );
            }
            // Each merchant must be represented exactly once.
            if (!seen.add(peer.merchantId())) {
                return new Evaluation(
                    State.INVALID_BASELINE, 0, null, null, null
                );
            }

            if (peer.validHistoricalDays() < 4)
                continue; // Insufficient history: exclude from baseline.

            double rate = peer.historicalMedianRefundPct();
            if (!Double.isFinite(rate) || rate < 0 || rate > 100) {
                return new Evaluation(
                    State.INVALID_BASELINE, 0, null, null, null
                );
            }
            values.add(rate);
        }

        if (values.size() < 20) {
            return new Evaluation(
                State.INSUFFICIENT_PEERS,
                values.size(), null, null, null
            );
        }

        double center = median(values);
        List<Double> deviations = new ArrayList<>();
        for (double v : values) {
            deviations.add(Math.abs(v - center));
        }
        double mad = median(deviations);

        // Tolerance in the example's percentage-point units.
        if (mad <= 1e-9) {
            return new Evaluation(
                State.DEGENERATE_BASELINE,
                values.size(), center, mad, null
            );
        }

        double currentPct =
            100.0 * refundedOrders / completedOrders;
        double z = 0.67448975 * (currentPct - center) / mad;

        State state = z >= 3.5
            ? State.REVIEW_HIGH
            : z <= -3.5
              ? State.REVIEW_LOW
              : State.WITHIN_PEER_RANGE;

        return new Evaluation(
            state, values.size(), center, mad, z
        );
    }

    public static void main(String[] args) {
        // 21 historical per-merchant medians in the same cohort.
        double[] rates = {
            0.9, 1.1, 1.2, 1.4, 1.5, 1.6, 1.7,
            1.8, 1.9, 1.9, 2.0, 2.1, 2.2, 2.3,
            2.4, 2.4, 2.5, 2.6, 2.8, 2.9, 3.1
        };

        List<PeerHistory> peers = new ArrayList<>();
        for (int i = 0; i < rates.length; i++) {
            peers.add(new PeerHistory(
                "M-" + (i + 1), rates[i], 5
            ));
        }

        Evaluation outcome = evaluate(
            100, 5, true, peers
        );

        System.out.println(outcome.state());
        // REVIEW_HIGH
        System.out.println(outcome.medianPct());
        // 2.0
        System.out.println(outcome.madPct());
        // Approximately 0.4 (percentage points; double has representation error)
        System.out.printf("%.2f%n", outcome.robustZ());
        // Roughly 5.06
    }
}
```

**Implementation notes:**

- `peerHistory` is built **from history prior to day D, same cohort, same schedule, and snapshot version**. The code does not automatically reject an out-of-group peer passed in; enforce that in the data layer.
- `validHistoricalDays ≥4` ensures each peer has minimal history; the code counts **distinct merchant IDs**, not repeated rows.
- If a merchant profile has two records sharing an ID, the code returns `INVALID_BASELINE`; never pick one arbitrarily as it may signal retries or key corruption.
- `LOW_EXPOSURE` and `INSUFFICIENT_PEERS` mean **statistically ineligible**, not that the merchant is "normal".
- When `MAD≈0`, return `DEGENERATE_BASELINE`; never divide by a tiny epsilon and emit unreliable alerts.
- Threshold `3.5` and minimums `20/30/4` are illustrative policies; production must read from an approved **`rule_version`**.
- Java outputs strictly a **review signal**, without deleting, suspending, or adjusting revenue.

## 13. Persisting Results, Metrics, and Quality Gates

An audit result table should include fields:

```text
run_id
business_date, as_of
tenant_id, merchant_id
category_code, region_code, size_band
peer_group_key, group_definition_version
baseline_snapshot_id, baseline_window_start/end
metric_id, metric_definition_version
orders_completed, orders_refunded, current_refund_pct
peer_merchant_count, peer_median_pct, peer_mad_pct
robust_z, threshold_version, anomaly_status
reason_codes, evidence_ref, reviewer_id
review_status, confirmed_issue_type, resolved_at
pipeline_version, source_manifest_id
```

Never place raw PII or high-cardinality transaction keys into **monitoring metric labels**; store evidence in access-controlled tables while dashboards aggregate at appropriate group levels.

### 13.1. Metrics to Distinguish Clearly

| Metric | Definition | Interpretation |
|---|---|---|
| `expected_merchants` | Merchants expected to have data per manifest/registry | Detects missing merchant rows |
| `observed_merchants` | Merchants actually present at `as_of` | Ingestion coverage |
| `finalized_merchants` | Merchants with finalized daily data | Scoring eligibility |
| `low_exposure_count` | Merchants below minimum scorable order count | Prevents fake normal classifications |
| `insufficient_peer_count` | Merchants in groups lacking baselines | Signals grouping issues |
| `degenerate_baseline_count` | Groups with zero/undefined MAD | Statistical limitation |
| `scored_merchants` | Merchants with valid robust z | Denominator for outlier rate |
| `review_high/low_count` | Points exceeding threshold, by direction | Investigation workload |
| `peer_outlier_rate` | Outliers / scored merchants | Not the defective-data rate |
| `confirmed_dq_issue_count` | Outliers adjudicated as data errors | Measures post-review alert precision |
| `confirmed_business_anomaly_count` | Outliers reflecting real business events | Data should not be removed |
| `false_alert_count` | Alerts verified as having no actionable issue | Threshold effectiveness |
| `median_review_age` | Time awaiting adjudication | Operational quality |
| `source_to_fact_key_mismatch` | Violated key/row-count invariants | Prevents pipeline-bug outliers |

**Condition:** compute `peer_outlier_rate` strictly over `scored_merchants`; never pad the denominator with baseline-lacking merchants to artificially deflate the outlier rate. When zero merchants are scored, the rate is **`NOT_MEASURED`**, not 0%.

### 13.2. SQL Aggregating Materialized Results

Suppose the results of Section 10's query were persisted in `dq_peer_anomaly_result` keyed by `(run_id,business_date,tenant_id,merchant_id)`, including `anomaly_status` and metadata. Reporting query:

```sql
SELECT
    tenant_id,
    category_code,
    region_code,
    size_band,
    COUNT(*) AS evaluated_merchants,
    COUNT(*) FILTER (
        WHERE anomaly_status = 'NOT_FINAL'
    ) AS not_final_rows,
    COUNT(*) FILTER (
        WHERE anomaly_status = 'LOW_EXPOSURE'
    ) AS low_exposure_rows,
    COUNT(*) FILTER (
        WHERE anomaly_status = 'INSUFFICIENT_PEERS'
    ) AS insufficient_peer_rows,
    COUNT(*) FILTER (
        WHERE anomaly_status = 'DEGENERATE_BASELINE'
    ) AS degenerate_rows,
    COUNT(*) FILTER (
        WHERE anomaly_status IN (
            'REVIEW_HIGH', 'REVIEW_LOW', 'WITHIN_PEER_RANGE'
        )
    ) AS scored_merchants,
    COUNT(*) FILTER (
        WHERE anomaly_status IN ('REVIEW_HIGH', 'REVIEW_LOW')
    ) AS peer_outliers
FROM dq_peer_anomaly_result
WHERE run_id = $1
GROUP BY tenant_id, category_code, region_code, size_band
ORDER BY tenant_id, category_code, region_code, size_band;
```

Compute `peer_outliers/scored_merchants` only after checking a non-zero denominator. Also persist **cohort count**, distribution shift, and group-switching merchant counts; a falling alert rate might stem from widened baselines or fewer merchants getting scored.

### 13.3. PASS, WARN, BLOCK, and UNKNOWN Decisions

| Situation | Illustrative Decision | Explanation |
|---|---|---|
| Valid, final, enough peers, within range | `PASS_PEER_CHECK` | Does not mean "every quality dimension passed". |
| `|z|≥3.5`, measurement evidenced | `WARN/REVIEW` | Merely differs from peers; requires verification. |
| Violates `orders_refunded>orders_completed` | **BLOCK** via hard validity | Do not wait for outlier scores. |
| Unfinalized snapshot, missing manifest | **UNKNOWN/NOT_FINAL** | Do not score as complete data. |
| Only 7 peer merchants | **INSUFFICIENT_PEERS** | Never lower the size bar silently just to "get a score". |
| MAD = 0 | **DEGENERATE_BASELINE** | Needs approved fallback or another method. |
| Reconciliation shows missing orders or duplicate transactions | **BLOCK** affected consumers per policy | Never let normal z mask source/target defects. |
| Outlier confirmed as real business event | `CONFIRMED_BUSINESS_ANOMALY` | Preserve data, handle operationally if needed, never delete numbers. |

**Never use one overall quality score to offset hard failures.** A good peer score cannot prove data is complete, accurate, or timely.

## 14. Peer-Group Outlier Investigation Runbook

1. **Confirm scope:** tenant, cohort, date, merchant, metric, baseline version, threshold, and `as_of`.
2. **Check input data quality:** nulls, duplicate keys, refunds outside completed orders, missing data from late ingestion, currency/unit conversions, wrong date/timezone.
3. **Reconcile source–target:** matching order IDs, refunds, totals; check closing window, manifest, and quarantine status.
4. **Verify peer group:** did the merchant belong to the exact category/region/band on day D? Did it switch categories, scale tiers, or have wrong metadata?
5. **Inspect baseline quality:** merchant count, historical day count, MAD, holidays, major events, batch-wide source defect, data edited after `as_of`.
6. **Analyze the anomaly:** absolute percentage-point delta, robust z, exposure, transaction counts, and alert persistence.
7. **Verify business evidence:** return-policy changes, defective batches, logistics, campaigns, or fraud only with evidence.
8. **Classify outcome:** `CONFIRMED_DQ_ERROR`, `CONFIRMED_BUSINESS_EVENT`, `FALSE_ALERT`, or `UNRESOLVED`.
9. **Auditable remediation:** fix source/schema/logic, idempotent replay, preserve raw, recompute baseline on the right snapshot, and reconcile consumers.
10. **Monitor recovery:** confirm alerts subside, track affected merchants, post-fix data quality, and group/threshold stability.

**Never overwrite an outlier with the peer median.** If a data defect is confirmed, obtain the true value from the authoritative source or a versioned correction workflow; substituting the median makes charts look neat while destroying accuracy and provenance.

### 14.1. Measure Group-Level Anomalies Too

A collection bug dropping 30% of completed orders for every merchant in category A can push `refund_rate_pct` up across the board. If the baseline updates from defective data and the entire group fails together, few merchants get flagged as outliers. Add:

- `group_total_completed_orders` vs. manifest/source.
- `group_refund_rate_change` vs. finalized group history.
- `group_active_merchant_coverage`.
- `group_latency/freshness` and per-connector error counts.
- `peer_baseline_drift`/shifts across weeks and policy/cycle boundaries.

**Group-wide** anomalies must be checked **across time or against authoritative sources**, as they cannot be inferred from individual merchants' peer scores.

## 15. Common Design Pitfalls

| Mistake | Consequence | Fix |
|---|---|---|
| Comparing every store to a platform-wide average | Alerts biased by category/scale | Use appropriate peer groups and check homogeneity |
| Grouping by today's revenue when measuring revenue anomalies | Leakage; anomalous entities jump cohorts | Derive bands from prior period and store effective windows |
| Computing z on groups with only 2–5 peers | Highly unstable center/scale | Minimum peer count, versioned fallback, or `UNKNOWN` |
| Treating `MAD=0` as a score of 0 | Hides inability to estimate scale | `DEGENERATE_BASELINE` and alternative methods |
| Including current day in its own baseline | Outliers shift center/scale | Frozen historical baseline, leave-one-out when needed |
| Treating rates over 2 orders and 2,000 orders equally | Vastly different uncertainty and impact | Minimum exposure; rate models using denominators |
| Including unfinalized merchant-days | Late pipelines trigger fake anomalies | Manifest/watermark/finalization gate |
| Pooling all weekdays and holidays | Confuses seasonality with defects | Group by time, holiday/event policy |
| Treating raw nulls as 0 | Generates fake rate points | Completeness gate, dedicated status |
| Equating outlier = wrong data/fraud | Wrongly deletes or blocks valid data | Human review, evidence, severity policy |
| Computing 50,000 scores without alert controls | Alert floods mask critical cases | Prioritization, dedup, PPV review, FDR where appropriate |
| Changing thresholds without versioning | Decisions become non-reproducible | Version baselines/rules/policies and audit |

## 16. Practice Exercises With Answers

### 16.1. Exercise A — Computing Robust Z in a Cohort

There are **21 peer stores** with historical median refund rates (%):

```text
0.9, 1.1, 1.2, 1.4, 1.5, 1.6, 1.7,
1.8, 1.9, 1.9, 2.0, 2.1, 2.2, 2.3,
2.4, 2.4, 2.5, 2.6, 2.8, 2.9, 3.1
```

Store M has **100 completed orders** and **5 refunded orders** on a finalized day; same category, region, size band, and weekday, with no missing keys.

**Tasks:**

1. Compute M's `refund_rate_pct`.
2. Compute median and MAD of the 21 peers.
3. Compute `z_robust` using factor 0.67448975.
4. Under `|z| ≥ 3.5`, what is the peer anomaly status?
5. Can M's row be deleted or M labeled fraudulent?
6. If M only had **2 completed orders** and **1 refunded order**, what status applies when policy requires at least 30 orders?

**Answers A:**

1. `100 × 5/100 = 5%`.
2. Median = **2.0 pct pts**, MAD = **0.4 pct pts**.
3. `0.67448975 × (5 - 2) / 0.4 ≈ 5.06`.
4. **`REVIEW_HIGH`**, signaling unusually high relative to peers.
5. **No.** Check source–target reconciliation, policy/campaign changes, grouping conditions, denominator shifts, and business evidence.
6. Since `2 < 30`, return **`LOW_EXPOSURE`** for peer robust scoring; other rules may still trigger if needed, yet never auto-call it normal or fraudulent.

### 16.2. Exercise B — Same Rate, Two Groups

M still has **5%**. Now suppose another merchant genuinely belongs to category B with baseline:

```text
median = 6.0%
MAD    = 1.0 percentage point
```

**Tasks:**

1. Compute robust z of 5% in category B.
2. Compared to category A's z in Exercise A, how does the conclusion differ?
3. Should M's category be changed from A to B to avoid alerts?
4. If category A has 8 eligible peers while B has 30 peers, should M use B's baseline merely to satisfy N?

**Answers B:**

1. `0.67448975 × (5 - 6) / 1 ≈ -0.6745`.
2. In category B, it does not breach the illustrative threshold; in category A, M is unusually high. **Context governs interpretation**.
3. **No.** Cohorts must come from valid business metadata, never chosen after seeing scores.
4. **No.** Return `INSUFFICIENT_PEERS` for group A or apply a **pre-approved fallback proven comparable**. Never assign M to the wrong category.

### 16.3. Exercise C — When Median/MAD Is Unusable

A group has 25 peer merchants, all with historical median refund rate **0%**. On day D, store N has **1 refund out of 1,000 completed orders** (=0.1%).

**Questions:**

1. What are the group's median and MAD?
2. Can we divide `0.67448975 × (0.1 - 0) / MAD`?
3. What action should be taken?
4. If 30% of merchants in the group suddenly experience high refund rates together, what cause might peer detection miss?

**Answers C:**

1. Median = **0**, MAD = **0**.
2. **No.** Division is undefined; emit `DEGENERATE_BASELINE`.
3. Inspect data, order counts, and refund definitions; consider rare-event models, business thresholds, confidence intervals, or versioned quantiles without arbitrary epsilons. One refund in 1,000 orders does not prove an error.
4. A **common shock** or source-wide defect; compare the **group over time**, manifests, and source–target reconciliation rather than peer scores alone.

### 16.4. Exercise D — Pipeline Design and Gate Decisions

Suppose day D's batch expects **500 merchants**, yet `merchant_day_quality` only has **480 merchants** at 08:00. Among those 480, **30 are not final**, **20 have fewer than 30 orders**, and **40 belong to groups with fewer than 20 peers**. Assume those three sets are **mutually exclusive**; the remaining 390 merchants are eligible for z scoring, yielding **12 `REVIEW_HIGH` alerts**.

**Tasks:**

1. Compute merchant coverage against the manifest.
2. Compute the scorable merchant count and outlier rate among scored merchants.
3. Can we state "only 12/500 merchants are anomalous" or "488 merchants are normal"?
4. Propose quality gates before publishing the fact table and how to handle the 12 alerts.

**Answers D:**

1. `480/500 = 96%` merchant coverage; **20 merchants missing**.
2. `480 - 30 - 20 - 40 = 390` scorable merchants; `12/390 ≈ 3.08%` peer outlier rate among scored merchants.
3. **No.** There are 20 missing, 30 unfinalized, 20 low-exposure, and 40 insufficient-peer merchants. None can be assumed normal or included in the peer-error denominator.
4. Check manifest/cutoff, `(D,tenant,merchant)` uniqueness, `refund≤completed` validity, source–fact reconciliation, and missing/final statuses. Route the 12 alerts to **REVIEW**, separate data defects from genuine business events, record run/baseline/rule versions, and never auto-delete rows or substitute medians.

## 17. Key Takeaways

**Peer-group anomaly detection** starts with **consistent grain and metrics**, then constructs **grounded cohorts, leakage-free historical baselines, sufficient sample sizes, and explainable robust scores**. A point diverging from the peer median is strictly a **review signal**, never proof of defective data. Whenever denominators are too small, snapshots are unfinalized, peers are scarce, or MAD equals 0, emit an **ineligible status** instead of faking valid scores. Finally, cross-check **peer anomalies against hard rules, source–target reconciliation, seasonality, shared shocks, and business evidence**, storing versions and audits to curb false alerts while catching group-wide failures. The goal is **accurately surfacing meaningful deviations in the right context**, not maximizing outlier counts.
