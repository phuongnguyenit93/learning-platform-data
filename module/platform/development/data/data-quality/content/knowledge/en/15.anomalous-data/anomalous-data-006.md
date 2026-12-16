# Detecting Anomalies in Time Series

## Lesson Objectives

In the **Anomalous Data** chapter of the **DATA_QUALITY** module, not every data-type-valid value is normal over time. A day with 250 paid orders is completely valid when the field is a non-negative integer, yet it may be anomalous when prior days averaged around 100 orders. Conversely, a day with **no data row** is not equivalent to a day with **a row whose value is 0**.

Proper detection requires knowing **when events occurred, when the source ingested them, which periods ought to have data, historical variation, and evaluation time**. Using future data to build baselines for the past, or comparing Sundays to weekdays, leads algorithms to emit wrong signals.

This lesson operates within **DATA_QUALITY**: assessing quality across **completeness, validity, accuracy, consistency, uniqueness, and timeliness**, combining data profiling, rules and metrics, anomalous-data detection, defective-record handling, and pipeline monitoring with **SQL/PostgreSQL** and **Java 17**.

After this lesson, learners can:

1. Recognize **point anomalies, contextual anomalies, collective anomalies, level shifts, trend drifts**, and temporal structural anomalies.
2. Define **grain, event time, timezone, expected cadence, authoritative source, and finalization state** for a series.
3. Distinguish **missing buckets**, **observed zeros**, **late arrivals**, **duplicates**, and **out-of-order** updates.
4. Compare **hard thresholds, z-score, rolling median/MAD, IQR, seasonal baselines, and EWMA/CUSUM**.
5. Compute baselines strictly from the past, avoiding **look-ahead leakage**, and handle cold starts and `MAD=0`.
6. Reproduce an **18-day** example in PostgreSQL and Java 17 with explicit classifications.
7. Measure coverage, false alerts, timeliness, and manage reviews, backfills, and rule-version history.

> **Principle:** A statistically unusual score is a **signal requiring investigation**, not proof of wrong data. Separate **data defects**, **genuine business fluctuations**, and **insufficient evidence**.

## 1. Data Contract for Time Series

Not every dataset containing a timestamp column is ready for time-series analysis. Explicitly define the **data point**, **source scope**, and **expected time grid**.

Example tracking **daily PAID order counts**:

| Component | Question | Illustrative Contract |
|---|---|---|
| Subject | What is being counted? | Successfully paid orders |
| Grain | What does one point represent? | One business day × one channel |
| Event time | Which day does an order belong to? | Payment event date at source |
| Timezone | By which calendar? | Asia/Ho_Chi_Minh |
| Expected interval | How often must a point exist? | Daily per source calendar |
| Source of truth | Reconcile against what? | Payment ledger |
| Aggregation | What counting rule? | `COUNT DISTINCT order_id` |
| Data maturity | Is it finalized? | PROVISIONAL/FINAL |
| Scope | Which channels/sources? | Registry: WEB, APP, STORE |
| Rule version | Which formula/threshold? | DAILY_PAID_ROBUST_V1 |

If a new STORE channel is folded one day into an aggregate that previously held only WEB, counts can jump due to a **scope change**, not real demand growth.

### 1.1. Timestamps Are Not Interchangeable

- **`event_at`:** when the business event occurred; used for reporting by occurrence date.
- **`received_at`/`ingested_at`:** when data arrived at landing/broker; used to measure ingest lag.
- **`processed_at`:** when the pipeline finished processing; used to measure processing latency.
- **`evaluated_at`/`as_of`:** when the DQ evaluation ran.
- **`published_at`:** when data or results reached consumers.

An order paid at **23:58 on Nov 05** and ingested at **00:04 on Nov 06** belongs to Nov 05 by event time, yet Nov 06 by ingestion time. Grouping by the wrong timestamp creates an **artificial drop on the 5th** and an **artificial spike on the 6th**.

Both measurements are valid if given **explicit metric names and time semantics**. Never mix them into one series.

### 1.2. The Expected Set Must Be Independent of Received Tables

A source obligated to deliver **18 daily buckets** from Nov 01–18 must be evaluated against all **18 expected days**, even if the target table has 17 rows. Simply selecting dates from the target table erases missing days from both charts and denominators.

Expected schedules can come from:

- Business calendars, operating shifts, and holidays.
- A **source registry** of mandatory channels/stores/partitions.
- Manifests, source outboxes, and orchestration schedules.
- Hourly/daily/weekly reporting SLAs.

Do not automatically mark a holiday as missing if the source has no obligation to send data that day; conversely, if the contract requires explicit zero-value records on zero-order days, **an absent row is still missing data**.

### 1.3. Unfinalized Windows Should Not Be Compared to FINAL Days

| State | Meaning |
|---|---|
| **PENDING** | Time window/cutoff has not arrived |
| **PROVISIONAL** | Partial data available, late arrivals still coming |
| **READY** | Watermark/source manifest conditions satisfied |
| **FINAL** | Reconciled and published per policy |
| **MISSING_OVERDUE** | Past deadline for expected data without arrival |
| **REVISED** | Published outcome updated by correction/backfill |

Seeing 30 orders at 09:00 today cannot be compared to **100 orders for the entire prior day** to trigger a low-volume alert unless using a **same-time-of-day (09:00) baseline**. For near-real-time monitoring, compare cumulative intraday progress; for daily totals, score after cutoff and full source arrival.

Watermarks indicate event-time progress per policy, **without proving** the source sent all events. Independent source counts, manifests, or ledgers are required.

## 2. Types of Anomalies in Time Series

### 2.1. Sudden Point Spikes/Drops

~~~text
Day:       01  02  03  04  05  06  07  08
Orders:   100 102  99 101 103  98 102 250
                                      ^ spike
~~~

A **point anomaly** can stem from real business, duplicate retries, post-incident replays, JOIN multiplication, or scope changes. Detectors only emit flags requiring verification.

### 2.2. Contextual Anomalies

A Sunday with **35** orders may be completely normal in a B2B system (Sundays average 30–40), whereas **35** orders on a Monday may be abnormally low (Mondays average 100–110). Context includes:

- Hour of day, day of week, season, holidays.
- Channel, geography, product category, customer type.
- Campaigns, special events, approved closures.
- Source system, API version, and whether the source was active.

Never apply one global threshold across heterogeneous scale regimes.

### 2.3. Collective Anomalies

| Type | Signal | Example |
|---|---|---|
| **Sustained drop** | Multiple consecutive points below baseline | Five hours of missing transactions |
| **Level shift** | Persistent shift in average level | Around 100 jumps to around 130 |
| **Trend shift** | New upward/downward slope | Order counts accelerating unusually |
| **Variance change** | Wider fluctuations | Erratic traffic despite similar mean |
| **Seasonal change** | Cycle shape alters | Weekends suddenly look like weekdays |
| **Flatline** | Identical value repeats too long | Stale cache or genuinely constant process |

Checking individual points against fences can miss small shifts that **persist over multiple periods**.

### 2.4. Structural Anomalies, Not Just Arithmetic Outliers

| Case | Example | Classification |
|---|---|---|
| **MISSING_BUCKET** | No row for Nov 13 | Missing data needing reconciliation |
| **EXPLICIT_ZERO** | Nov 14 row present with `paid_orders=0` | Observed; may be `LOW_DROP` |
| **DUPLICATE_BUCKET** | Two rows sharing grain/version | Dedupe/revision audit |
| **LATE_ARRIVAL** | Nov 05 order arrives Nov 07 | Preserve event time, backfill/revision |
| **OUT_OF_ORDER** | Old update arrives after newer version | Compare versions and event time |
| **INVALID_TIMESTAMP** | Future date due to wrong timezone | Fail validity / investigate |
| **STALE_SOURCE** | Source stopped updating while old value still displays | Source heartbeat/freshness |
| **NEGATIVE_COUNT** | Order count = −5 | Fail domain validity |
| **REPLAY_SPIKE** | Same `order_id` counted twice | Uniqueness/idempotency |
| **SCOPE_DRIFT** | One channel disappears | Registry and metric version |

**0 does not mean NULL**, and **an outlier does not mean a proven data defect**.

## 3. Statistical Methods and Limitations

### 3.1. Hard Thresholds

Examples of data contract rules:

~~~text
paid_orders >= 0
0 <= error_rate <= 1
processed_at >= received_at
inventory_quantity >= 0 (if negatives prohibited)
~~~

Breaching approved rules is a **validity violation**; no statistical model is needed. The value 250 remains domain-valid, yet unusual relative to history.

### 3.2. Mean/Std-Based Z-Score

Given value \(x_t\), historical mean \(\mu\), and standard deviation \(\sigma\):

\[
z_t=\frac{x_t-\mu}{\sigma}
\]

An example threshold **|z| ≥ 3** flags points far from the baseline. However, mean/std are pulled by spikes, and seasonality/trend can invalidate assumptions. If \(\sigma=0\), emit a dedicated status rather than dividing by 0.

### 3.3. Robust Rolling Median/MAD

With history \(H_t\) **strictly consisting of days before t**:

\[
m_t=\operatorname{median}(H_t)
\]

\[
MAD_t=\operatorname{median}_{x\in H_t}(|x-m_t|)
\]

\[
r_t=\frac{x_t-m_t}{1.4826\,MAD_t}
\]

MAD is less sensitive to a few outliers than standard deviation. The factor **1.4826** scales MAD to estimate standard deviation under near-normality; it does not imply real counts are normal.

Illustrative policy:

~~~text
No observation on day t            -> MISSING_BUCKET
Fewer than 5 historical observations -> COLD_START
MAD = 0, x_t equals median           -> NORMAL_FLAT
MAD = 0, x_t differs from median     -> UNKNOWN_ZERO_MAD
robust_z >= +3.5                     -> HIGH_SPIKE
robust_z <= -3.5                     -> LOW_DROP
All other cases                      -> NORMAL
~~~

**`NORMAL_FLAT`** does not prove the source is healthy; check heartbeats/freshness too. **`UNKNOWN_ZERO_MAD`** prevents infinite scores or overconfident alerts.

### 3.4. IQR and Quantiles

With \(Q_1\), \(Q_3\), and \(IQR=Q_3-Q_1\), a common fence flags outside:

\[
[Q_1-1.5\,IQR,\quad Q_3+1.5\,IQR]
\]

IQR is more robust than mean/std in some series, yet requires enough history. With many ties or zeros, IQR/MAD can equal 0; an approved fallback is required.

### 3.5. Seasonality and Long-Term Shift Detection

| Approach | Suited For | Limitations |
|---|---|---|
| **Rolling median/MAD** | Point anomalies vs. recent history | Seasonality or sparse data causes false alerts |
| **Weekday/hour baseline** | Hourly/daily/weekly cycles | Needs multiple full cycles of history |
| **EWMA** | Gradual level shifts | Sensitive to smoothing parameter |
| **CUSUM** | Small sustained shifts | Requires defined baseline and threshold |
| **Change-point detector** | Finding level/trend/variance shifts | Real business shifts are not automatically errors |
| **STL residual** | Long series with trend and seasonality | Train/test must avoid future leakage |
| **Forecast residual** | Validated forecasting models | Needs uncertainty bounds and drift control |

No single detector fits every time series. Start with methods that are **simple, explainable, and reproducible**, then upgrade once incident labels exist.

## 4. Sample Dataset: 18 Days

### 4.1. General Rules

- **Grain:** one day × one single source set, without mixing scopes.
- **Expected set:** 18 days from 2026-11-01 to 2026-11-18; assumed FINAL.
- **Timezone:** Asia/Ho_Chi_Minh.
- **Unit:** non-negative integer PAID orders.
- **Detector:** DAILY_PAID_MAD_V1.
- **Baseline:** 7 **prior calendar days** before the target day, excluding the target day.
- **Missing:** kept as missing, never turned into 0 and excluded from baselines.
- **Min history:** 5 valid observations.
- **Thresholds:** robust z ≥ +3.5 is `HIGH_SPIKE`; ≤ −3.5 is `LOW_DROP`.

### 4.2. Data

| Date | paid_orders | Notes |
|---|---:|---|
| Nov 01 | 100 | Baseline |
| Nov 02 | 102 | Baseline |
| Nov 03 | 99 | Baseline |
| Nov 04 | 101 | Baseline |
| Nov 05 | 103 | Baseline |
| Nov 06 | 98 | Normal once five prior points exist |
| Nov 07 | 102 | Normal |
| Nov 08 | 100 | Normal |
| Nov 09 | 101 | Normal |
| Nov 10 | 99 | Normal |
| **Nov 11** | **250** | **Sudden spike** |
| Nov 12 | 104 | Normal |
| **Nov 13** | **—** | **No row** |
| **Nov 14** | **0** | **Row present with value 0** |
| Nov 15 | 103 | Normal |
| Nov 16 | 100 | Normal |
| Nov 17 | 102 | Normal |
| Nov 18 | 101 | Normal |

The sample series assumes no strong seasonality to illustrate the method. For series with genuinely lower weekends, use a seasonal baseline.

### 4.3. Hand Calculation for Nov 11

Using **Nov 04–10**:

~~~text
Values: 101, 103, 98, 102, 100, 101, 99
Sorted: 98, 99, 100, 101, 101, 102, 103
Median = 101

Absolute deviations:
0, 2, 3, 1, 1, 0, 2
Sorted: 0, 0, 1, 1, 2, 2, 3
MAD = 1

robust_z = (250 - 101) / (1.4826 × 1)
         ≈ +100.50

Label = HIGH_SPIKE
~~~

The spike is huge yet still requires verifying whether it was a real **campaign**, **retry/replay**, JOIN duplication, or wrongly merged source.

### 4.4. Hand Calculation for Nov 14

Using **Nov 07–13**, where Nov 13 is missing:

~~~text
Observations: 102, 100, 101, 99, 250, 104
Count = 6

Sorted: 99, 100, 101, 102, 104, 250
Median = (101+102)/2 = 101.5

Absolute deviations:
0.5, 1.5, 0.5, 2.5, 148.5, 2.5
Sorted: 0.5, 0.5, 1.5, 2.5, 2.5, 148.5
MAD = (1.5+2.5)/2 = 2

robust_z = (0 - 101.5)/(1.4826 × 2)
         ≈ -34.23

Label = LOW_DROP
~~~

Nov 14 has an observed 0 so it gets scored; Nov 13 has **no observation**, so it can only emit `MISSING_BUCKET`.

### 4.5. Expected Results

| Status | Days | Interpretation |
|---|---:|---|
| **COLD_START** | **5** | Nov 01–05 lack sufficient baseline |
| **NORMAL** | **10** | Has baseline and stays within thresholds |
| **HIGH_SPIKE** | **1** | Nov 11 |
| **LOW_DROP** | **1** | Nov 14 |
| **MISSING_BUCKET** | **1** | Nov 13 |
| **UNKNOWN_ZERO_MAD** | **0** | Did not occur |
| **Total** | **18** | Matches expected days |

~~~text
Expected days         = 18
Observed days         = 17
Missing days          = 1
Observation coverage  = 17/18 ≈ 94.44%

COLD_START            = 5
Scored days           = 12
NORMAL scored         = 10
Statistically flagged = 2
Flag rate on scored   = 2/12 ≈ 16.67%
~~~

**The 16.67% flag rate is not the confirmed data-defect rate.** Spikes/drops must be reconciled against sources and business context.

## 5. PostgreSQL Practice: Generating the Date Spine and Computing MAD

The SQL below targets **PostgreSQL**, using **temp tables** to avoid modifying production data. The dataset is assumed aggregated by event time, `order_id`-deduplicated, scope-consistent, and FINAL. Real systems must verify those assumptions before scoring.

### 5.1. Loading the 17 Observed Days

~~~sql
CREATE TEMP TABLE daily_paid_raw (
    event_day   date PRIMARY KEY,
    paid_orders integer NOT NULL CHECK (paid_orders >= 0)
);

INSERT INTO daily_paid_raw (event_day, paid_orders) VALUES
(DATE '2026-11-01', 100),
(DATE '2026-11-02', 102),
(DATE '2026-11-03',  99),
(DATE '2026-11-04', 101),
(DATE '2026-11-05', 103),
(DATE '2026-11-06',  98),
(DATE '2026-11-07', 102),
(DATE '2026-11-08', 100),
(DATE '2026-11-09', 101),
(DATE '2026-11-10',  99),
(DATE '2026-11-11', 250),
(DATE '2026-11-12', 104),
-- Omit Nov 13 row.
(DATE '2026-11-14',   0),
(DATE '2026-11-15', 103),
(DATE '2026-11-16', 100),
(DATE '2026-11-17', 102),
(DATE '2026-11-18', 101);
~~~

In the example, **`PRIMARY KEY(event_day)`** prevents duplicate rows per day because the table holds **finalized aggregates**. In staging tables with multiple sources/versions, never blindly pick the latest or `MAX` and discard others without checking revision validity.

### 5.2. Generating the 18 Expected Days

~~~sql
CREATE TEMP VIEW daily_expected_grid AS
SELECT
    gs::date AS event_day,
    r.paid_orders,
    (r.event_day IS NOT NULL) AS has_observation
FROM generate_series(
    TIMESTAMP '2026-11-01 00:00:00',
    TIMESTAMP '2026-11-18 00:00:00',
    INTERVAL '1 day'
) AS t(gs)
LEFT JOIN daily_paid_raw AS r
  ON r.event_day = gs::date;
~~~

**`generate_series`** builds the calendar date spine over the agreed range, rather than representing raw event timestamps. In production, use source calendars/registries instead of assuming every day expects data.

~~~sql
SELECT
    count(*) AS expected_days,
    count(*) FILTER (WHERE has_observation)
        AS observed_days,
    count(*) FILTER (WHERE NOT has_observation)
        AS missing_days,
    count(*) FILTER (
        WHERE has_observation AND paid_orders = 0
    ) AS explicitly_zero_days
FROM daily_expected_grid;
~~~

Results:

~~~text
expected_days        = 18
observed_days        = 17
missing_days         = 1
explicitly_zero_days = 1
~~~

**Nov 13** is NULL due to an absent row; **Nov 14** is zero as confirmed in raw. Never apply **`COALESCE(paid_orders, 0)`** during grid generation: that erases the distinction between missing and zero, corrupting both completeness and `LOW_DROP` detection.

### 5.3. Full-Period Profiling to Understand the Data

~~~sql
SELECT
    count(*) AS observed_rows,
    min(paid_orders) AS min_count,
    max(paid_orders) AS max_count,
    avg(paid_orders)::numeric(12, 2) AS mean_count,
    percentile_cont(0.5)
        WITHIN GROUP (ORDER BY paid_orders)
        AS median_count
FROM daily_paid_raw;
~~~

The period-wide mean is pulled by **250** and **0**. This profiling query helps describe a finalized dataset, yet **must never use the full month as a baseline to simulate an online detector on Nov 11**, because it contains future values.

### 5.4. Computing Rolling Median/MAD Strictly From the Past

Use **`LATERAL`** so each day `g` pulls observations `h` from the **seven calendar days preceding g**, excluding `g` itself and future days.

~~~sql
CREATE TEMP VIEW daily_anomaly_scores AS
SELECT
    g.event_day,
    g.paid_orders,
    g.has_observation,
    b.n_history,
    b.median_history,
    m.mad_history,
    CASE
        WHEN g.paid_orders IS NOT NULL
         AND b.n_history >= 5
         AND m.mad_history > 0
        THEN round(
            (
                (g.paid_orders - b.median_history)
                / NULLIF(1.4826 * m.mad_history, 0)
            )::numeric,
            2
        )
        ELSE NULL
    END AS robust_z,
    CASE
        WHEN NOT g.has_observation
            THEN 'MISSING_BUCKET'
        WHEN b.n_history < 5
            THEN 'COLD_START'
        WHEN m.mad_history IS NULL
            THEN 'UNKNOWN_BASELINE'
        WHEN m.mad_history = 0
         AND g.paid_orders = b.median_history
            THEN 'NORMAL_FLAT'
        WHEN m.mad_history = 0
            THEN 'UNKNOWN_ZERO_MAD'
        WHEN (g.paid_orders - b.median_history)
            / NULLIF(1.4826 * m.mad_history, 0) >= 3.5
            THEN 'HIGH_SPIKE'
        WHEN (g.paid_orders - b.median_history)
            / NULLIF(1.4826 * m.mad_history, 0) <= -3.5
            THEN 'LOW_DROP'
        ELSE 'NORMAL'
    END AS anomaly_status
FROM daily_expected_grid AS g
LEFT JOIN LATERAL (
    SELECT
        count(*) AS n_history,
        percentile_cont(0.5)
          WITHIN GROUP (ORDER BY h.paid_orders)
          AS median_history
    FROM daily_expected_grid AS h
    WHERE h.event_day < g.event_day
      AND h.event_day >= g.event_day - 7
      AND h.paid_orders IS NOT NULL
) AS b ON TRUE
LEFT JOIN LATERAL (
    SELECT
        percentile_cont(0.5)
          WITHIN GROUP (
              ORDER BY abs(h.paid_orders - b.median_history)
          ) AS mad_history
    FROM daily_expected_grid AS h
    WHERE h.event_day < g.event_day
      AND h.event_day >= g.event_day - 7
      AND h.paid_orders IS NOT NULL
) AS m ON TRUE;
~~~

**Why two aggregate steps?** The historical median must be computed first; MAD is the median of **absolute deviations from that median**.

**Why seven calendar days instead of seven received rows?** When Nov 13 is missing, Nov 14's baseline range must remain **Nov 07–13**. Taking the latest seven rows would pull in an earlier day outside the window and alter measurement semantics.

**Why `NULLIF`?** When MAD=0, it prevents division by 0; the row routes to `NORMAL_FLAT`/`UNKNOWN_ZERO_MAD`.

### 5.5. Inspecting Per-Day Outcomes

~~~sql
SELECT
    event_day,
    paid_orders,
    n_history,
    round(median_history::numeric, 2) AS median_history,
    round(mad_history::numeric, 2) AS mad_history,
    robust_z,
    anomaly_status
FROM daily_anomaly_scores
ORDER BY event_day;
~~~

Notable rows:

| Date | Value | Historical n | Median | MAD | robust z | Label |
|---|---:|---:|---:|---:|---:|---|
| Nov 01 | 100 | 0 | NULL | NULL | NULL | COLD_START |
| Nov 05 | 103 | 4 | 100.5 | 1.0 | NULL | COLD_START |
| **Nov 11** | **250** | **7** | **101** | **1** | **+100.50** | **HIGH_SPIKE** |
| **Nov 13** | **NULL** | **7** | computable | computable | NULL | **MISSING_BUCKET** |
| **Nov 14** | **0** | **6** | **101.5** | **2** | **−34.23** | **LOW_DROP** |
| Nov 18 | 101 | 6 | 102.5 | 2 | approx. −0.51 | NORMAL |

A missing day may still have historical median/MAD computable from prior days, yet **lacks `x_t` to compute robust z**.

### 5.6. Aggregating Metrics With Exact Denominators

~~~sql
WITH metrics AS (
    SELECT
        count(*) AS expected_days,
        count(*) FILTER (
            WHERE has_observation
        ) AS observed_days,
        count(*) FILTER (
            WHERE anomaly_status = 'MISSING_BUCKET'
        ) AS missing_days,
        count(*) FILTER (
            WHERE anomaly_status = 'COLD_START'
        ) AS cold_start_days,
        count(*) FILTER (
            WHERE anomaly_status IN (
                'HIGH_SPIKE', 'LOW_DROP'
            )
        ) AS flagged_days,
        count(*) FILTER (
            WHERE anomaly_status IN (
                'NORMAL', 'NORMAL_FLAT',
                'HIGH_SPIKE', 'LOW_DROP'
            )
        ) AS scored_days,
        count(*) FILTER (
            WHERE anomaly_status IN (
                'UNKNOWN_BASELINE', 'UNKNOWN_ZERO_MAD'
            )
        ) AS other_unknown_days
    FROM daily_anomaly_scores
)
SELECT
    *,
    round(
        100.0 * observed_days / nullif(expected_days, 0), 2
    ) AS observation_coverage_pct,
    round(
        100.0 * flagged_days / nullif(scored_days, 0), 2
    ) AS flagged_rate_among_scored_pct
FROM metrics;
~~~

Expected results:

~~~text
expected_days                  = 18
observed_days                  = 17
missing_days                   = 1
cold_start_days                = 5
flagged_days                   = 2
scored_days                    = 12
other_unknown_days             = 0
observation_coverage_pct       = 94.44
flagged_rate_among_scored_pct  = 16.67
~~~

Display **scored days**, missing days, and cold-start days alongside rates. Dropping missing/cold-start days from every denominator silently makes metrics look better while hiding true coverage.

### 5.7. Checking Duplicates in Staging

The aggregate table has a daily PRIMARY KEY; raw or staging layers may hold multiple rows per grain/version. Sample check query:

~~~sql
-- Assumes an external staging table beyond this example:
-- raw_daily_stage(event_day, source_system,
--                 snapshot_version, paid_orders)
-- Do not run unless the corresponding staging table exists.
SELECT
    event_day, source_system, snapshot_version,
    count(*) AS rows_with_same_version
FROM raw_daily_stage
GROUP BY event_day, source_system, snapshot_version
HAVING count(*) > 1;
~~~

Multiple **valid revisions** of the same day are not necessarily duplicates; you need an effective-version selection policy, lineage, and audit. Never use `DISTINCT ON`, `MIN`, `MAX`, or `AVG` arbitrarily to "clean up" alerts.

### 5.8. Detecting Completely Absent Sources or Channels

With three channels WEB, APP, STORE, build **`expected_day × expected_channel`** from the registry and `LEFT JOIN` received figures. Simply grouping received rows would allow a **total STORE outage** to pass without emitting a single alert row.

In production, coverage metrics should take denominators from **source manifests**, not solely from target tables. Simultaneously respect scheduled exemptions so channels not obligated to send data do not trigger false FAILs.

## 6. Java 17 Practice: Computing the Same Measures

The Java program uses **`LocalDate`** for the business date axis and a **`Map`** holding observed days. It leaves Nov 13 out of the Map; a loop from day 01 to day 18 walks all 18 expected buckets.

### 6.1. Complete Code

~~~java
import java.time.LocalDate;
import java.util.ArrayList;
import java.util.Comparator;
import java.util.EnumMap;
import java.util.HashMap;
import java.util.List;
import java.util.Map;

public final class TimeSeriesAnomalyInspector {
    enum Status {
        MISSING_BUCKET,
        COLD_START,
        NORMAL,
        NORMAL_FLAT,
        HIGH_SPIKE,
        LOW_DROP,
        UNKNOWN_ZERO_MAD
    }

    record DayCount(LocalDate day, int paidOrders) {}

    record Assessment(
        LocalDate day,
        Integer observedValue,
        int nHistory,
        Double median,
        Double mad,
        Double robustZ,
        Status status
    ) {}

    static DayCount d(int day, int paid) {
        return new DayCount(LocalDate.of(2026, 11, day), paid);
    }

    static double median(List<Double> input) {
        if (input.isEmpty()) {
            throw new IllegalArgumentException("Empty baseline");
        }
        List<Double> sorted = new ArrayList<>(input);
        sorted.sort(Comparator.naturalOrder());
        int n = sorted.size();
        return n % 2 == 1
            ? sorted.get(n / 2)
            : (sorted.get(n / 2 - 1)
                + sorted.get(n / 2)) / 2.0;
    }

    static Assessment assess(
            LocalDate day,
            Map<LocalDate, Integer> observed) {
        List<Double> history = new ArrayList<>();

        // Seven CALENDAR DAYS prior to t: exclude t,
        // exclude future days, and never substitute 0 for NULL.
        for (int back = 7; back >= 1; back--) {
            Integer previous =
                observed.get(day.minusDays(back));
            if (previous != null) {
                history.add(previous.doubleValue());
            }
        }

        Integer current = observed.get(day);
        if (current == null) {
            return new Assessment(day, null, history.size(),
                null, null, null, Status.MISSING_BUCKET);
        }

        if (history.size() < 5) {
            return new Assessment(day, current, history.size(),
                null, null, null, Status.COLD_START);
        }

        double med = median(history);
        List<Double> deviations = new ArrayList<>();
        for (double past : history) {
            deviations.add(Math.abs(past - med));
        }
        double mad = median(deviations);

        if (mad == 0.0) {
            Status status = current.doubleValue() == med
                ? Status.NORMAL_FLAT
                : Status.UNKNOWN_ZERO_MAD;
            return new Assessment(day, current, history.size(),
                med, mad, null, status);
        }

        double z = (current - med) / (1.4826 * mad);
        Status status;
        if (z >= 3.5) {
            status = Status.HIGH_SPIKE;
        } else if (z <= -3.5) {
            status = Status.LOW_DROP;
        } else {
            status = Status.NORMAL;
        }

        return new Assessment(day, current, history.size(),
            med, mad, z, status);
    }

    public static void main(String[] args) {
        List<DayCount> raw = List.of(
            d( 1, 100), d( 2, 102), d( 3,  99),
            d( 4, 101), d( 5, 103), d( 6,  98),
            d( 7, 102), d( 8, 100), d( 9, 101),
            d(10,  99), d(11, 250), d(12, 104),
            // No row for Nov 13.
            d(14,   0), d(15, 103), d(16, 100),
            d(17, 102), d(18, 101)
        );

        Map<LocalDate, Integer> observed = new HashMap<>();
        for (DayCount record : raw) {
            if (record.paidOrders() < 0) {
                throw new IllegalArgumentException(
                    "Order count must not be negative");
            }
            if (observed.putIfAbsent(
                    record.day(), record.paidOrders()) != null) {
                throw new IllegalArgumentException(
                    "Duplicate bucket: " + record.day());
            }
        }

        Map<Status, Integer> counts =
            new EnumMap<>(Status.class);
        for (Status s : Status.values()) {
            counts.put(s, 0);
        }

        Map<LocalDate, Assessment> results = new HashMap<>();
        LocalDate first = LocalDate.of(2026, 11, 1);
        LocalDate last = LocalDate.of(2026, 11, 18);

        for (LocalDate day = first;
                !day.isAfter(last);
                day = day.plusDays(1)) {
            Assessment a = assess(day, observed);
            counts.merge(a.status(), 1, Integer::sum);
            results.put(day, a);

            System.out.printf(
                "%s value=%s n=%d status=%s z=%s%n",
                day,
                a.observedValue(),
                a.nHistory(),
                a.status(),
                a.robustZ()
            );
        }

        int normal = counts.get(Status.NORMAL)
                   + counts.get(Status.NORMAL_FLAT);
        int flagged = counts.get(Status.HIGH_SPIKE)
                    + counts.get(Status.LOW_DROP);

        if (results.size() != 18
                || observed.size() != 17
                || counts.get(Status.MISSING_BUCKET) != 1
                || counts.get(Status.COLD_START) != 5
                || counts.get(Status.HIGH_SPIKE) != 1
                || counts.get(Status.LOW_DROP) != 1
                || counts.get(Status.UNKNOWN_ZERO_MAD) != 0
                || normal != 10
                || flagged != 2
                || results.get(LocalDate.of(2026, 11, 11)).status()
                    != Status.HIGH_SPIKE
                || results.get(LocalDate.of(2026, 11, 13)).status()
                    != Status.MISSING_BUCKET
                || results.get(LocalDate.of(2026, 11, 14)).status()
                    != Status.LOW_DROP) {
            throw new AssertionError("Mismatched example counts");
        }

        System.out.println("Expected buckets=18");
        System.out.println("Observed buckets=" + observed.size());
        System.out.println("Missing buckets=1");
        System.out.println("Cold start=5");
        System.out.println("Normal=" + normal);
        System.out.println("Flagged=" + flagged);
        System.out.println("Scored=" + (normal + flagged));
    }
}
~~~

Expected summary output:

~~~text
Expected buckets=18
Observed buckets=17
Missing buckets=1
Cold start=5
Normal=10
Flagged=2
Scored=12
~~~

Highlighted daily output lines:

~~~text
2026-11-11 value=250 ... status=HIGH_SPIKE ...
2026-11-13 value=null ... status=MISSING_BUCKET ...
2026-11-14 value=0 ... status=LOW_DROP ...
~~~

### 6.2. Why SQL and Java Need a Shared Test Suite

- Both use **seven prior calendar days**, not seven latest observations.
- Both exclude missing buckets from baseline computation while **keeping missing buckets in the expected set**.
- Both require **at least five historical points**.
- Both use median, MAD, **1.4826**, and **±3.5** thresholds.
- SQL **`percentile_cont`** and Java use floating-point arithmetic; near thresholds, agree on rounding **only for display**, while decisions must use unrounded values.
- Both assume data is **FINAL** and reconciled. `PROVISIONAL` data requires policies to prevent false flags.

The 18-day sample only proves rule parity, not high precision in real production. Also test constant series, multi-day gaps, consecutive spikes, revisions, seasonal data, and other timezones.

## 7. Seasonal Baselines and Long-Term Shift Detection

### 7.1. Why Not Use One Baseline for Every Day?

A B2B system might show:

~~~text
Mon–Fri:  around 95–115 orders
Saturday: around 30–45 orders
Sunday:   around 25–40 orders
~~~

A Sunday with 35 orders can be completely normal, even though it sits below the full-week median. Comparing all days identically produces **false `LOW_DROP`** alerts.

Solution:

1. Lock **event-date semantics** and timezone.
2. Build baselines by **weekday** or **hour-of-week** once sufficient cycles exist.
3. Use only **finalized history known at evaluation time**.
4. Flag holidays/campaigns per policy rather than silently deleting them.
5. Enforce **minimum observation counts** per contextual group; otherwise return `COLD_START`.

Reference SQL for a multi-week historical table (**not the 18-day temp table**):

~~~sql
-- Assumed table:
-- daily_series(event_day, value, final_state)
-- Needs multiple weeks of FINAL data.
SELECT
    cur.event_day,
    cur.value,
    (
        SELECT percentile_cont(0.5)
          WITHIN GROUP (ORDER BY hist.value)
        FROM daily_series AS hist
        WHERE hist.event_day < cur.event_day
          AND hist.event_day >= cur.event_day - 56
          AND extract(isodow FROM hist.event_day) =
              extract(isodow FROM cur.event_day)
          AND hist.final_state = 'FINAL'
          AND hist.value IS NOT NULL
    ) AS same_weekday_median
FROM daily_series AS cur;
~~~

With only two weeks of history, per-weekday baselines lack reliability. Rather than taking the median of one or two points and reporting high confidence, return **`COLD_START`**.

### 7.2. A Level Shift Can Be Absorbed by a Rolling Baseline

Suppose a series jumps from ~100 to ~130 continuously for two weeks. Rolling median may alert for the first few days, then **adapt to the new level** and go silent. If the goal is catching regime changes, add **CUSUM, EWMA, change-point detection**, or compare baselines across periods.

Verify whether the change came from **real business, added sources/channels, updated calculation logic, data contract changes, or a pipeline bug**.

### 7.3. One Faulty Point Can Affect Baselines for Days

A spike on Nov 11 enters the baselines for Nov 12–18. Rolling median moves less than mean, yet is not completely immune.

Once evidence confirms a defective point, if deciding to **exclude verified-bad points from baselines**, log:

- Verified defect evidence.
- Rule version, timestamp, and approver.
- Points re-evaluated due to the baseline change.
- Old snapshot and new results with revision links.

Do not strip all outliers just to make baselines look clean: genuine business shifts could be excluded and cause prolonged false alerts.

## 8. Evaluating Alert Quality From Verified Incidents

The **flagged rate** only tells you whether thresholds were breached. It **does not equal** the true data-defect rate. If revenue jumps due to a valid promotion, that point may be `HIGH_SPIKE` yet not a `DATA_DEFECT`.

To measure detector accuracy, you need an independently investigated set of **incident labels**:

| Truth per Incident Definition | Alert Fired | No Alert Fired |
|---|---|---|
| **Incident present** | **TP** – true alert | **FN** – missed incident |
| **No incident** | **FP** – false alert | **TN** – correctly silent |

Measures:

\[
\text{Alert precision}=\frac{TP}{TP+FP}
\]

\[
\text{Alert recall}=\frac{TP}{TP+FN}
\]

\[
F_1=\frac{2TP}{2TP+FP+FN}
\]

Suppose on **another test set** (not the 18-day series above): the detector emits six alerts, four are true incidents and two are false alerts; additionally it misses one incident.

~~~text
TP = 4
FP = 2
FN = 1

Alert precision = 4/6 ≈ 66.67%
Alert recall    = 4/5 = 80.00%
F1              = 8/(8+2+1) ≈ 72.73%
~~~

**Define what counts as an incident.** If DATA_QUALITY's mission is catching **wrong data**, a genuinely high-sales day is not an incident. If the goal instead is catching **all major operational shifts needing review**, that same day could be a helpful alert. Never alter label definitions after seeing results just to boost metrics.

### 8.1. Do Not Treat Unreviewed Points as Negative

In production, some points lack enough evidence for a verdict. They need **`UNKNOWN_GOLD/NEEDS_REVIEW`**, not TN or FP.

Labeling only flagged points makes it impossible to know **how many incidents were missed**. Sample **unflagged** points, new channels, seasonal series, and gap segments to measure recall.

Evaluation metadata should include **`gold_label_version, source evidence, reviewer, reviewed_at, effective_at`**, and correction history.

### 8.2. Thresholds by Business Impact

- Thresholds too low cause **alert fatigue**.
- Thresholds too high miss incidents.
- Use **WARNING/CRITICAL** tiers by deviation, absolute value, and affected source count.
- For sustained anomalies, try **2 of 3 periods** or change-point detectors.
- For negative counts, impossible timestamps, or severe duplicates, run **hard rules independent** of robust z.
- When coverage falls short or data is not FINAL, emit **missing-data/source-timeliness alerts**, rather than treating partial observations as complete.

Select thresholds on **validation data** and evaluate on **time-based holdouts**; never continuously tune on the test set and report it as future performance.

## 9. Root-Cause Classification and Anomaly Remediation

### 9.1. Post-Investigation Labels

| Verdict | Meaning | Action |
|---|---|---|
| **DATA_DEFECT_CONFIRMED** | Evidenced duplicate, missing source, parsing or summation bug | Fix, quarantine, backfill, and reconcile consumers |
| **REAL_BUSINESS_CHANGE** | Unusual value reflecting genuine activity | Accept; update baseline per policy |
| **BENIGN_SEASONALITY** | Valid seasonal pattern unmodeled by baseline | Create context-aware rule version |
| **PENDING_LATE_DATA** | Bucket unfinalized, late events still arriving | Defer final statistical conclusion |
| **UNKNOWN_REVIEW** | Insufficient evidence of right/wrong | Keep flag, assign owner |
| **INVALID_SOURCE_VALUE** | Out-of-domain value or impossible timestamp | Handle via dedicated validity checks |

Never replace 250 with median 101, and never overwrite 0 with 100. Fixing data requires **authoritative sources, provenance, and auditability**.

### 9.2. Tracing Spike/Drop Causes

A helpful checklist for Nov 11's 250 orders:

1. **`COUNT(*)` vs. `COUNT(DISTINCT order_id)`** to spot duplicate records.
2. Reconcile **PAID ledger** and status revisions.
3. Inspect **`event_at` vs. `ingested_at`** to identify bursty deliveries.
4. Check JOIN cardinality, SQL/schema changes, and pipeline versions.
5. Check source registry: did a channel appear or drop out?
6. Review campaign calendar, holidays, marketing, and genuine business drivers.
7. Check source offsets, retries, and backfills from prior days.
8. Inspect correlated series like gross revenue, refunds, and active users for consistent movement.

For Nov 14's zero, check whether the **source stayed healthy**, real transactions existed, the ledger had rows, the store/channel closed legitimately, or a job emitted defaults during upstream failure.

### 9.3. Auditable Handling Flow

~~~mermaid
flowchart TD
    A["Source manifest + expected calendar"] --> B["Reconcile FINAL state and coverage"]
    B --> C["Validity / completeness / uniqueness"]
    C --> D["Detector by metric + rule version"]
    D --> E{"NORMAL / FLAGGED / UNKNOWN?"}
    E -->|NORMAL| F["Publish with provenance"]
    E -->|FLAGGED| G["Alert + baseline + snapshot"]
    E -->|UNKNOWN| H["Investigate source or baseline"]
    G --> I["Reconcile ledger and evidence"]
    H --> I
    I --> J["Correction / quarantine / replay"]
    J --> K["Emit revision + recompute dependent series"]
    K --> D
~~~

Never delete flagged points from source tables and report the remainder as "100% clean". When a faulty point is corrected, retain **raw data, prior result, reason code, rule version, source correction, and new version**.

### 9.4. Safe Replay and Dependent Baselines

With a **7-prior-day** window, fixing day `t` can affect the **baselines of days `t+1` through `t+7`**. If a data product already published those days' metrics, determine whether **re-evaluation** is needed and preserve revisions.

- Store raw events by `event_id` and source state.
- Upsert aggregates by **`metric + grain + event_day + version`**, avoiding duplicate INSERTs on retry.
- Separate **business metrics** from **anomaly verdicts**.
- Never auto-strip all outliers from baselines: real fluctuations could be dropped.
- When excluding confirmed-bad points from baselines, log policy, evidence, effective dates, and versions.
- Notify consumers of material corrections.

### 9.5. Alert Routing

| Situation | Primary Owner | Investigation Focus |
|---|---|---|
| **MISSING_BUCKET** | Ingestion/platform | Source manifest, job, partition, heartbeat |
| **HIGH_SPIKE** | Data owner + DQ | Duplicates, campaigns, replay, ledger |
| **LOW_DROP** | Data owner + ingestion | Store closures, missing channel, freshness |
| **INVALID_TIMESTAMP** | Source owner | Timezone, parser, clock skew |
| **COLD_START/UNKNOWN_ZERO_MAD** | Metric owner | History, baseline, fallback thresholds |
| **LEVEL_SHIFT** | Business owner + platform | Deployments, scope, and genuine changes |
| **REVIEW_BACKLOG** | DQ operations | Triage SLAs, business impact |

An incident should record **metric, event_day, value, median, MAD, robust_z, n_history, expected/observed count, as_of, snapshot, owner, and verification outcome**. Avoid putting unnecessary personal data into logs.

## 10. Designing Metric Contracts and Evaluation History

### 10.1. Separating Metrics With Distinct Meanings

| Metric | Numerator/Denominator or Unit | Meaning |
|---|---|---|
| **OBSERVATION_COVERAGE** | Buckets with points / expected buckets | Temporal completeness |
| **COLD_START_RATE** | History-lacking buckets / expected buckets | Share not yet scorable |
| **SCORED_COVERAGE** | Buckets with valid baseline / expected buckets | Detector evaluability |
| **STATISTICAL_FLAG_RATE** | HIGH/LOW buckets / scored buckets | Threshold-breach rate |
| **CONFIRMED_DEFECT_RATE** | Verified errors / reviewed points | Real defect rate in reviewed set |
| **ALERT_PRECISION** | TP/(TP+FP) | Alert reliability |
| **ALERT_RECALL** | TP/(TP+FN) | Incident capture capability |
| **SOURCE_FRESHNESS** | Record/heartbeat age per source | Source update timeliness |
| **DETECTION_LATENCY** | Time from incident to alert | Detection speed |
| **REVISION_COUNT** | Revisions to published results | Metric stability |

If a denominator is 0, return **N/A**, never 100%. Never exclude missing sources from denominators to polish rates.

### 10.2. Minimum Evidence to Reproduce a Run

Store at minimum:

~~~text
evaluation_run_id
metric_id / metric_version
detector_id / detector_version / threshold
scope / grain / source_snapshot_id
window_start / window_end / timezone
as_of / finalized_at / watermark
raw_value / n_history / median / MAD / robust_z
anomaly_status / reason_code / severity
expected_count / observed_count / missing_count
gold_incident_verdict / reviewer / reviewed_at
publication_state / revision / supersedes_run_id
~~~

**PROVISIONAL** must display whenever late data can still arrive. **FINAL** must satisfy source reconciliation policies. If FINAL results are later amended, emit a **revision**, keep the prior version used for decisions, and link reasons.

### 10.3. Fair Period-to-Period Comparisons

Before concluding a system improved because alerts fell, check:

- Did coverage drop because a source stopped sending?
- Did `COLD_START/UNKNOWN` rise so the detector checked less data?
- Did **metric definition, scope, timezone, detector version, or threshold** change?
- Do both periods share the same FINAL/PROVISIONAL state?
- Were there seasonal/holiday shifts or newly added channels?
- Are review rates and incident-label reliability comparable?
- Did alert precision/recall and detection latency shift?

**Fewer flags do not automatically mean fewer errors.** A detector receiving incomplete data may emit zero flags.

## 11. Common Pitfalls

### 11.1. Look-Ahead Leakage

Computing a baseline from the **entire month** to evaluate Nov 11 leaks Nov 12–30 data that did not exist operationally at the time. Retrospective studies may use the whole month if explicitly disclosed, yet **online backtests** must rely strictly on data known **prior to evaluation time**.

Even old event dates can be backfilled weeks later. True historical reproduction requires **`recorded_at`/availability time or source snapshots at `as_of`**, not event dates alone.

### 11.2. Including `x_t` in `x_t`'s Own Baseline

A spike entering its own median/MAD pulls the baseline toward itself. This lesson uses a **trailing-exclusive window**: strictly days **before t**.

### 11.3. Pooling Heterogeneous Sources

One channel rising and another falling can cancel out in totals. Measure **per-channel/per-region** too, report source coverage, and version scopes. If one source vanishes completely, grouping solely on present rows will miss the failure.

### 11.4. Wrong Timezone or Bucket Boundaries

Grouping days in UTC and labeling them Vietnam dates misassigns transactions near midnight. DST regions have 23- or 25-hour local days; use **calendars + timezones**, never fixed-second day additions.

### 11.5. Multiple Testing and Alert Fatigue

Across hundreds of thousands of monitored series, false flags still arise even with strict thresholds. Use **incident dedup/grouping, severity tiers, appropriate false-discovery controls**, and impact prioritization. One source outage creating 20 consecutive drops needs **one incident** spanning 20 buckets, not 20 separate tickets.

## 12. Scenario Exercises

### Exercise 1 — Missing vs. Zero

Nov 13 has no row; Nov 14 has a row with value 0. Can `COALESCE(value,0)` be used to treat both as zero-sales days? Explain the consequences.

### Exercise 2 — Computing Robust Z for a Spike

History: **101, 103, 98, 102, 100, 101, 99**. Compute median, MAD, and robust z when current value is **250**. At threshold 3.5, what status is returned?

### Exercise 3 — Baseline With Missing History

Current day equals 0. Prior seven days: **102, 100, 101, 99, 250, 104, one missing day**. Compute `n_history`, median, MAD, robust z, and verdict.

### Exercise 4 — Cold Start and Zero MAD

Only three historical points exist when the rule requires five. What status is returned? If seven points all equal 100 and today is 120, how is `MAD=0` handled?

### Exercise 5 — Seasonality

A system sells ~100 orders on weekdays and ~35 on weekends. Sunday has 34 orders. Is it definitely `LOW_DROP`? Propose a baseline.

### Exercise 6 — Future Data

An analyst uses all of November to build a baseline and evaluates Nov 11. Why doesn't this reproduce an online detector? State the proper backtest method.

### Exercise 7 — Business Spike vs. Defect?

Nov 11 has 250 orders instead of ~100. List at least four pieces of evidence to decide whether to fix data or accept a genuine fluctuation.

### Exercise 8 — 18-Day Metrics

There are 18 expected buckets, 17 observed, 5 `COLD_START`, 10 `NORMAL`, 2 `FLAGGED`, 1 `MISSING`. Compute observation coverage and flag rate over scorable days. Can we claim 16.67% of data is defective?

### Exercise 9 — Computing Alert Accuracy

An incident label set has TP=4, FP=2, FN=1. Compute precision, recall, F1, and explain why these numbers cannot be inferred solely from detector flag counts.

### Exercise 10 — Level Shift

A series shifts from ~100 to ~130 over two weeks. Why can rolling median stop alerting? What additional detectors or evidence are needed?

### Exercise 11 — Designing Three Production Rules

Define **`MISSING_DAILY_BUCKET`**, **`DAILY_ROBUST_OUTLIER`**, and **`STALE_SOURCE`**: grain, expected set, cutoff, P/F/UNKNOWN, owner, severity, and backfill.

### Exercise 12 — Multi-Day Impact of a Correction

An event occurred on Nov 05 but arrived late, changing Nov 05's total. With a 7-day rolling baseline, which outcomes require re-inspection and what history must be retained?

### Answers and Hints

1. **No.** Nov 13 lacks observation evidence, whereas Nov 14 has an observed 0; `COALESCE` corrupts completeness and can fabricate `LOW_DROP`.
2. Median **101**, MAD **1**, robust z ≈ **+100.50** → **`HIGH_SPIKE`**; investigate before concluding error.
3. **6 observations**, median **101.5**, MAD **2**, robust z ≈ **−34.23** → **`LOW_DROP`**.
4. Three points → **`COLD_START`**. MAD=0 with x differing from median → **`UNKNOWN_ZERO_MAD`** or approved fallback; never divide by 0.
5. **No.** Compare against prior Sundays, considering holidays, active store flags, and source coverage.
6. That introduces **look-ahead leakage**; use rolling-origin evaluation with only data and revisions **known prior to t**.
7. Check **`COUNT DISTINCT order_id`**, source ledger, campaigns, `event_at`/`received_at`, replay/queues, JOIN cardinality, source registry, and deployments.
8. Coverage **17/18 ≈ 94.44%**, scored = **12**, flagged **2/12 ≈ 16.67%**. Flags are not confirmed defects.
9. Precision **4/6 ≈ 66.67%**, recall **4/5 = 80%**, F1 **8/11 ≈ 72.73%**; gold incident labels are needed for true TP/FP/FN.
10. Rolling baselines **adapt to the new level**. Use CUSUM/EWMA/change-point detection and check deploys/campaigns/scope.
11. MISSING relies on **calendar/manifest and cutoff**; OUTLIER runs on FINAL buckets with sufficient history; STALE checks **`last_received_at`/heartbeats**. Separate uncertain states and record rule versions.
12. Fixing Nov 05 can affect baselines for **Nov 06–12**, beyond Nov 05's own result. Emit **revisions** preserving prior runs/snapshots, reasons, and publish timestamps.

## 13. Pre-Release Detector Checklist

- [ ] Defined consumer, detection objective, and incident definition.
- [ ] Defined metric, grain, event time, timezone, source registry, and calendar.
- [ ] Distinguished missing, zero, late arrivals, duplicates, out-of-order, and provisional states.
- [ ] Executed validity/completeness/uniqueness rules prior to statistical detection.
- [ ] Baselines use strictly past data, excluding `x_t` and future data.
- [ ] Defined policies for minimum `n_history`, cold start, and MAD=0/IQR=0.
- [ ] Accounted for weekday, seasonality, holidays, trends, and level shifts as needed.
- [ ] Defined thresholds, HIGH/LOW directions, severity, and minimum effect size.
- [ ] Never auto-modify outliers solely due to a large robust z-score.
- [ ] Published expected/observed, P/F/UNKNOWN, and scored coverage.
- [ ] Tracked incident labels, precision/recall, and detection latency where evidence exists.
- [ ] Tested SQL/Java parity, rule versions, and time-boundary edge cases.
- [ ] Assigned owners, runbooks, alert grouping, quarantine, and idempotent replay.
- [ ] Preserved `as_of`, source snapshots, watermarks, FINAL/PROVISIONAL, and revisions.
- [ ] Planned dependent-baseline recomputation after corrections.
- [ ] Never treated a good detector as a substitute for completeness, validity, accuracy, consistency, uniqueness, and timeliness checks.

**Conclusion:** Time-series anomaly detection starts from **data-point semantics, time axes, expected sets, and finalization states**, not an isolated statistical formula. Combining rolling median/MAD or seasonal baselines with missing/zero/late/duplicate reconciliation, incident verification, SQL/Java testing, and versioned history enables **DATA_QUALITY** teams to catch issues early without mistaking valid business dynamics for errors or hiding unmonitored gaps.
