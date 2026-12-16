# Using Standardized Z-Scores and Median Absolute Deviation

## Lesson Objectives

After completing this lesson, learners can:

1. Distinguish **anomalous data (anomaly/outlier)** from **wrong data** and rule-defined quality defects.
2. Explain **standardized Z-score**, mean, sample standard deviation, **median**, and **Median Absolute Deviation (MAD)**.
3. Compute Z-score and **modified Z-score** step by step, distinguishing raw MAD from scaled MAD.
4. Understand why extreme points can inflate the mean and standard deviation, causing **masking** under classical Z-scores.
5. Design the right **observation unit, cohort, baseline, time window, cutoff**, and data-sufficiency criteria.
6. Explicitly handle **NULL, invalid values, duplicate windows, zero standard deviation, zero MAD, and overly small baselines**.
7. Practice **PostgreSQL** for profiling, computing `AVG`, `STDDEV_SAMP`, `percentile_cont`, MAD, and both Z-scores on a reproducible dataset.
8. Implement the calculations in **Java 17**, reconcile outputs against SQL, and classify results as `REVIEW`, `IN_RANGE`, or `UNKNOWN`.
9. Monitor, verify, and investigate alerts without auto-deleting or "fixing" extreme values without evidence.

## 1. Where Does Anomaly Detection Fit in DATA_QUALITY?

The goal of the **DATA_QUALITY** module is evaluating data across **completeness, validity, accuracy, consistency, uniqueness, and timeliness**, not merely checking data types. Some errors can be caught by hard rules, yet some points are **valid in type and domain** while still differing markedly from typical behavior.

For instance, a retail system counts successful transactions for one store in five-minute windows:

~~~text
100, 102, 98, 101, 99, 100, 103, 97, 104, 150
~~~

The first nine windows hover around 100. The last window has 150 transactions. The value 150 could be:

- **Genuine traffic** during a promotional campaign.
- Transaction events **resent** without deduplication.
- An aggregation step **double-counting**.
- A window with the wrong timezone or erroneous grouping.
- A recent change in the definition of `successful_transaction_count`.
- A genuine anomaly worth investigating, yet not a data quality defect.

Looking at the numbers alone cannot prove 150 is wrong. Outlier detection should emit an **auditable REVIEW signal**, followed by reconciling business evidence.

> **An anomaly score measures divergence from a reference group, not the probability that a record is wrong.** An unusual value can be right and valid; defective data repeated consistently can still appear statistically "normal".

### 1.1. Distinguishing Situations

| Situation | Example | Appropriate Check |
|---|---|---|
| Out-of-domain value | Transaction count `-4` | Validity: counts must be non-negative |
| Invalid format | String `NaN` in an integer field | Parse/format validation |
| Missing observation | An expected window has no data | Completeness and heartbeat/manifest |
| Duplicate observation | Two records share `source, window_start` | Uniqueness/idempotency |
| Univariate anomaly | Transaction count 150 instead of ~100 | Z-score, MAD, calibrated thresholds |
| Conditional anomaly | 150 normal during flash sale, strange at night | Context-aware baseline |
| Multivariate anomaly | Quantity, unit price, and total mismatch | Cross-field rules or multivariate models |
| Sustained anomaly | 20 consecutive windows all rise slightly | Trend/change-point/time-series checks |

In this lesson, the focus is **univariate outliers** using Z-score and MAD. These measures do not replace SQL reconciliation, key checks, total-amount verification, or source confirmation.

## 2. Specifying Grain and Comparison Groups Before Scoring

Accurate statistics computed over the **wrong dataset** still yield false alerts. Confirm the measurement contract before implementing.

**Illustrative contract example:**

~~~text
metric_name          = successful_transaction_count
source_system        = SHOP_A
grain                = one logical row per 5-minute event-time window
business_key         = (source_system, window_start)
unit                 = transactions / 5 minutes
valid_domain         = integer >= 0
time_reference       = UTC instant; business time derives explicitly
eligible_baseline    = finalized comparable windows
baseline_version     = recorded and reproducible
score_output         = statistical signal; not auto-correction
~~~

### 2.1. Questions to Answer

1. Does one row represent **one transaction**, **one window**, or **one day**? Never mix grains.
2. Does the metric count **distinct logical events** or message counts including retries?
3. A window may receive multiple updates; which one is **final**?
4. Do two sources share the same volume scale?
5. Are there differences by **hour, weekday, season, campaign, tenant, or source state**?
6. Does the baseline contain the observation under check, or **future** data?
7. Are there enough observations, and how many are unevaluated?
8. Do we need to detect points that are **too high**, **too low**, or both?
9. How does a `REVIEW` outcome affect alerting/publishing?

**Bad example:** pooling a store averaging 10 transactions and a store averaging 1,000 transactions into one baseline; normal scale differences between the two stores get flagged as outliers.

### 2.2. Do Not Feed Every Raw Value Into the Baseline

Exclude from statistical calculations until verified:

- `NULL` or blank: **MISSING**, not 0.
- `NaN`, arbitrary text: **INVALID_FORMAT**.
- Negative count: **INVALID_DOMAIN**.
- Two rows sharing the same business key: **DUPLICATE_WINDOW/CONFLICT**.
- Window whose end time or watermark has not passed: **PENDING**.
- Metric from an unconverted legacy definition: **INCOMPATIBLE_VERSION**.

Excluded rows must still appear in the **input quality report**. Never report a pipeline as 100% healthy just because all bad rows were dropped prior to Z-score calculation.

## 3. Classical Z-Score: Mean and Standard Deviation

### 3.1. Mean

For \(n\) comparable values \(x_1,\dots,x_n\):

\[
\bar{x}=\frac{\sum_{i=1}^{n}x_i}{n}.
\]

This is the sum-based center. Every value, including extreme ones, affects \(\bar{x}\).

### 3.2. Sample Standard Deviation

\[
s=\sqrt{\frac{1}{n-1}\sum_{i=1}^{n}(x_i-\bar{x})^2},
\qquad n\ge2.
\]

This lesson uses **sample standard deviation**, matching PostgreSQL's `STDDEV_SAMP`. If the data is treated as the entire population, `STDDEV_POP` uses denominator \(n\), not \(n-1\).

It is essential to **align the definition** across dashboards and Java. Two systems mixing sample and population SD will emit different scores.

### 3.3. Z-Score

\[
Z_i=\frac{x_i-\bar{x}}{s}, \qquad s>0.
\]

- \(Z_i=0\): equals the mean.
- \(Z_i>0\): above the mean.
- \(Z_i<0\): below the mean.
- Large \(|Z_i|\): far from the mean in standard-deviation units.

An illustrative rule flags \(\lvert Z_i\rvert>3\). This is **not** a universal threshold and does not turn Z-score into a probability of error. If data is not roughly normal, the common "three-sigma" interpretation may not hold.

### 3.4. Undividable Conditions

If \(n<2\), sample standard deviation is undefined. If all values are equal, \(s=0\), so the Z-score division by 0 is also undefined. **Do not auto-assign Z=0** to all points in this situation and call them normal.

## 4. Computing Z-Score by Hand on Ten Windows

Dataset:

~~~text
100, 102, 98, 101, 99, 100, 103, 97, 104, 150
~~~

Observation count \(n=10\); sum \(\sum x_i=1054\).

\[
\bar{x}=\frac{1054}{10}=105.4.
\]

Sum of squared deviations around the mean:

\[
\sum (x_i-105.4)^2=2252.4.
\]

Thus:

\[
s=\sqrt{\frac{2252.4}{9}}
\approx15.820.
\]

Score for 150:

\[
Z(150)=\frac{150-105.4}{15.820}
\approx2.819.
\]

Under \(|Z|>3\), **150 is not flagged**.

### 4.1. Masking Phenomenon

Why does 150 feel "much higher than the group", yet Z is only 2.819?

- The first nine values have a mean of about **100.444**.
- Sample SD of just the first nine values is about **2.297**.
- Adding 150 pulls the mean up to **105.4** and sample SD up to **15.820**.

The extreme observation itself **pulls the mean and inflates the standard deviation**. The distance from 150 to the center gets divided by a heavily inflated denominator. This is a form of **masking**.

This does not mean the Z-score formula is wrong. The formula accurately describes **the ten-point set**, which already contains the suspect point. If the goal is outlier detection, a more robust baseline or an independent historical baseline may be needed.

## 5. Median and Median Absolute Deviation

### 5.1. Median

Sort the ten numbers in ascending order:

~~~text
97, 98, 99, 100, 100, 101, 102, 103, 104, 150
~~~

With an even number of observations, the median is the average of the two middle values:

\[
m=\frac{100+101}{2}=100.5.
\]

The median is not pulled upward proportionally by the magnitude of 150 like the mean is.

### 5.2. Raw MAD

Definition of **Median Absolute Deviation**:

\[
\operatorname{MAD}_{raw}
=\operatorname{median}\left(|x_i-m|\right).
\]

Compute each absolute deviation:

| \(x_i\) | \(|x_i-100.5|\) |
|---:|---:|
| 100 | 0.5 |
| 102 | 1.5 |
| 98 | 2.5 |
| 101 | 0.5 |
| 99 | 1.5 |
| 100 | 0.5 |
| 103 | 2.5 |
| 97 | 3.5 |
| 104 | 3.5 |
| 150 | 49.5 |

Sort the absolute deviations:

~~~text
0.5, 0.5, 0.5, 1.5, 1.5, 2.5, 2.5, 3.5, 3.5, 49.5
~~~

The median of the deviation sequence is:

\[
\operatorname{MAD}_{raw}=\frac{1.5+2.5}{2}
=\mathbf{2.0}.
\]

MAD stays low even with a point 49.5 away from the median because most observations cluster near the median.

### 5.3. "MAD" Can Refer to Two Different Quantities

Do not confuse:

- **Median Absolute Deviation:** median of absolute deviations around the median.
- **Mean Absolute Deviation:** mean of absolute deviations around a center.

This lesson exclusively uses **Median Absolute Deviation**. In metrics and code, name it `mad_raw` or `median_absolute_deviation` to eliminate ambiguity.

### 5.4. Scaled MAD for Normality

Some literature/software returns:

\[
\operatorname{MAD}_{scaled}
\approx1.4826\times\operatorname{MAD}_{raw}.
\]

The factor of approximately **1.4826** scales MAD to match the standard deviation asymptotically under an ideal normal distribution.

In the example:

\[
\operatorname{MAD}_{scaled}
\approx1.4826\times2.0=2.9652.
\]

This is **not** a transformation turning the data into a normal distribution. When using a library, verify whether its function returns raw MAD or scaled MAD.

## 6. Modified Z-Score Based on MAD

### 6.1. Formula With Raw MAD

\[
M_i=
\frac{0.6745(x_i-m)}
{\operatorname{MAD}_{raw}},
\qquad \operatorname{MAD}_{raw}>0.
\]

The factor 0.6745 is rounded from a scaling constant commonly used for normal distributions.

An equivalent approximation is:

\[
M_i\approx
\frac{x_i-m}{1.4826\times\operatorname{MAD}_{raw}}.
\]

**Never apply both constants together.** If a library already returns `MAD_scaled`, compute \((x_i-m)/\mathrm{MAD}_{scaled}\) without multiplying by 0.6745 again.

### 6.2. Calculation for 150

\[
M(150)=\frac{0.6745(150-100.5)}{2}
=\frac{0.6745\times49.5}{2}
\approx\mathbf{16.694}.
\]

With an illustrative threshold of \(|M|>3.5\), the point 150 is flagged **REVIEW**.

Calculation for 104:

\[
M(104)=\frac{0.6745(104-100.5)}{2}
\approx\mathbf{1.180}.
\]

The value 104 is not flagged under this threshold.

### 6.3. Comparing the Two Methods

| Aspect | Classical Z-Score | Modified Z-Score |
|---|---|---|
| Center | Mean 105.4 | Median 100.5 |
| Spread | Sample SD ≈15.820 | Raw MAD =2.0 |
| Value 150 | Z ≈2.819 | M ≈16.694 |
| Illustrative threshold | \(|Z|>3\) | \(|M|>3.5\) |
| Flags 150? | **No** | **Yes** |
| Sensitivity to one very large value | Mean/SD easily pulled | Median/MAD more robust in the example |

**More robust** does not mean **infallible**. MAD remains sensitive to heterogeneous comparison groups, multi-modal distributions, systematic shifts, and `MAD = 0`.

### 6.4. Do Not Interpret Scores as Error Probabilities

- \(|M|=16.694\) does **not** mean a 16.694% error probability.
- \(|Z|=2.819\) does **not** mean the record is 97.181% accurate.
- Both thresholds 3 and 3.5 are **heuristics** that must be backtested per metric, sample size, and alert tolerance.
- Across millions of checks, false alerts can be numerous even when data is normal.

## 7. Hands-On Dataset of 13 Raw Rows

Suppose a source `SHOP_A` sends successful transaction counts for each five-minute window on **2026-12-09**, in UTC.

| raw_id | UTC Time | count_raw | Input Data Outcome |
|---|---|---:|---|
| R01 | 09:00 | `100` | VALID |
| R02 | 09:05 | `102` | VALID |
| R03 | 09:10 | `98` | VALID |
| R04 | 09:15 | `101` | VALID |
| R05 | 09:20 | `99` | VALID |
| R06 | 09:25 | `100` | VALID |
| R07 | 09:30 | `103` | VALID |
| R08 | 09:35 | `97` | VALID |
| R09 | 09:40 | `104` | VALID |
| R10 | 09:45 | `150` | VALID, needs REVIEW per MAD |
| R11 | 09:50 | `NULL` | MISSING_VALUE |
| R12 | 09:55 | `NaN` | INVALID_FORMAT |
| R13 | 10:00 | `-4` | INVALID_NEGATIVE |

There are **13 raw rows**, but only **10 valid numeric values** used to illustrate Z-score and MAD.

### 7.1. Expected Calculation Results

| Indicator | Result |
|---|---:|
| Raw rows | 13 |
| Valid values | 10 |
| Missing values | 1 |
| Invalid format | 1 |
| Invalid negative | 1 |
| Mean of 10 values | 105.4 |
| Sample SD | ≈15.820 |
| Median | 100.5 |
| Raw MAD | 2.0 |
| R10 Z-score | ≈2.819 |
| R10 modified Z | ≈16.694 |
| Alerts with \(|Z|>3\) | 0 |
| Alerts with \(|M|>3.5\) | 1 |

**Note:** R10 is **VALID** with respect to the count domain, yet has `anomaly_decision=REVIEW`. R11–R13 have no scores because they fail input eligibility. Never turn `NULL` into 0 and treat it as a real observation.

### 7.2. Status Layers That Should Not Be Collapsed

~~~text
RAW VALIDITY:
    VALID, MISSING_VALUE, INVALID_FORMAT, INVALID_NEGATIVE

SCORE QUALITY:
    SCORED, INSUFFICIENT_SAMPLE,
    STDDEV_UNDEFINED_OR_ZERO, MAD_UNDEFINED_OR_ZERO

ANOMALY DECISION:
    REVIEW, IN_RANGE, UNKNOWN

INVESTIGATION:
    PENDING, EXPECTED_BUSINESS_SPIKE,
    CONFIRMED_DATA_ERROR, FALSE_ALARM
~~~

An unflagged point does not prove related business logic is accurate. Likewise, a `REVIEW` point is not yet a confirmed error.

## 8. PostgreSQL: Creating Raw Data

The example runs on PostgreSQL using a **temp table**. Raw values are stored as text so NULL, malformed text, and negative numbers remain visible prior to casting.

~~~sql
CREATE TEMP TABLE dq_anomaly_raw (
    raw_id TEXT PRIMARY KEY,
    source_system TEXT NOT NULL,
    window_start TIMESTAMPTZ NOT NULL,
    count_raw TEXT,
    UNIQUE (source_system, window_start)
);

INSERT INTO dq_anomaly_raw
  (raw_id, source_system, window_start, count_raw)
VALUES
 ('R01','SHOP_A','2026-12-09 09:00:00+00','100'),
 ('R02','SHOP_A','2026-12-09 09:05:00+00','102'),
 ('R03','SHOP_A','2026-12-09 09:10:00+00','98'),
 ('R04','SHOP_A','2026-12-09 09:15:00+00','101'),
 ('R05','SHOP_A','2026-12-09 09:20:00+00','99'),
 ('R06','SHOP_A','2026-12-09 09:25:00+00','100'),
 ('R07','SHOP_A','2026-12-09 09:30:00+00','103'),
 ('R08','SHOP_A','2026-12-09 09:35:00+00','97'),
 ('R09','SHOP_A','2026-12-09 09:40:00+00','104'),
 ('R10','SHOP_A','2026-12-09 09:45:00+00','150'),
 ('R11','SHOP_A','2026-12-09 09:50:00+00',NULL),
 ('R12','SHOP_A','2026-12-09 09:55:00+00','NaN'),
 ('R13','SHOP_A','2026-12-09 10:00:00+00','-4');
~~~

**Example assumption:** each `(source_system,window_start)` has only one logical record in the snapshot. The `UNIQUE` key prevents duplicates inside the temp table; production typically needs to store **every delivery attempt** in immutable raw storage, then detect duplicates in the evaluation layer rather than rejecting/dropping evidence.

### 8.1. Profiling Before Parsing

~~~sql
SELECT
    COUNT(*) AS raw_rows,
    COUNT(*) FILTER (
      WHERE count_raw IS NULL OR BTRIM(count_raw) = ''
    ) AS missing_or_blank,
    COUNT(*) FILTER (
      WHERE BTRIM(count_raw) ~ '^-[0-9]+$'
    ) AS negative_text,
    COUNT(*) FILTER (
      WHERE BTRIM(count_raw) = 'NaN'
    ) AS literal_nan
FROM dq_anomaly_raw;
~~~

Results: 13 raw, 1 missing, 1 negative text, 1 `NaN`. This is only **initial profiling**, not exhaustive validation of every invalid form in a real system.

### 8.2. Safe Parsing and Recording Reason Codes

The illustrative contract accepts **1–9 ASCII digits**, non-negative integers. A maximum length of 9 guarantees regex-matched strings fit inside PostgreSQL's `integer` range. Production may need `BIGINT`, business bounds, and dedicated config sources.

~~~sql
CREATE TEMP VIEW dq_anomaly_evaluated AS
WITH normalized AS (
    SELECT
        raw_id,
        source_system,
        window_start,
        NULLIF(BTRIM(count_raw), '') AS count_text
    FROM dq_anomaly_raw
),
checked AS (
    SELECT
        n.*,
        COALESCE(
            count_text ~ '^[0-9]{1,9}$',
            FALSE
        ) AS count_shape_ok
    FROM normalized AS n
)
SELECT
    raw_id,
    source_system,
    window_start,
    count_text,
    CASE
      WHEN count_text IS NULL THEN 'MISSING_VALUE'
      WHEN count_text ~ '^-[0-9]+$'
        THEN 'INVALID_NEGATIVE'
      WHEN NOT count_shape_ok THEN 'INVALID_FORMAT'
      ELSE 'VALID'
    END AS data_status,
    CASE
      WHEN count_shape_ok THEN count_text::integer
    END AS transaction_count
FROM checked;
~~~

**Why check shape before CAST?** On R12 `"NaN"`, direct `count_raw::integer` throws an error and aborts the query. On R13, the negative sign is outside the contract. Such values need dedicated control outcomes instead of entering the baseline.

### 8.3. Reconciling Counts by Error Type

~~~sql
SELECT
    COUNT(*) AS raw_rows,
    COUNT(*) FILTER (
      WHERE data_status = 'VALID'
    ) AS valid_rows,
    COUNT(*) FILTER (
      WHERE data_status = 'MISSING_VALUE'
    ) AS missing_rows,
    COUNT(*) FILTER (
      WHERE data_status = 'INVALID_FORMAT'
    ) AS invalid_format_rows,
    COUNT(*) FILTER (
      WHERE data_status = 'INVALID_NEGATIVE'
    ) AS invalid_negative_rows
FROM dq_anomaly_evaluated;
~~~

Results:

~~~text
raw_rows              = 13
valid_rows            = 10
missing_rows          = 1
invalid_format_rows   = 1
invalid_negative_rows = 1
~~~

\[
13=10+1+1+1.
\]

If a system only reports `valid_rows=10` without surfacing the three rejected rows, that is an **observability and denominator defect**.

### 8.4. Windows With No Records Sent at All

Suppose R11 were absent instead of R11 having `NULL`: checking `count_raw IS NULL` **cannot detect** that the 09:50 window disappeared completely. You need an **expected windows list** from an operational schedule/confirmed manifest, `LEFT JOIN`ed to the received set.

Do not assume a missing window equals **0 transactions** unless the source is contracted to emit zero-count events.

## 9. PostgreSQL: Mean, Sample SD, and Median Statistics

~~~sql
SELECT
    source_system,
    COUNT(*) AS n_valid,
    ROUND(AVG(transaction_count::numeric), 3)
        AS mean_value,
    ROUND(STDDEV_SAMP(transaction_count::numeric), 3)
        AS sample_stddev,
    ROUND((
      percentile_cont(0.5) WITHIN GROUP (
        ORDER BY transaction_count::double precision
      )
    )::numeric, 3) AS median_value,
    MIN(transaction_count) AS min_value,
    MAX(transaction_count) AS max_value
FROM dq_anomaly_evaluated
WHERE data_status = 'VALID'
GROUP BY source_system;
~~~

Expected:

~~~text
source_system = SHOP_A
n_valid       = 10
mean_value    = 105.400
sample_stddev = 15.820
median_value  = 100.500
min_value     = 97
max_value     = 150
~~~

**Why `percentile_cont`?** For an even count, it uses interpolation so the median of 10 points is the average of the 5th and 6th points. `percentile_disc` would return one observed point, diverging when n is even. The Java implementation in this lesson uses the exact same median definition.

## 10. PostgreSQL: Computing MAD in Two Median Steps

To obtain MAD, first compute the median count per source group; then take the median of **absolute deviations** around that median.

~~~sql
WITH valid AS (
    SELECT
        raw_id,
        source_system,
        transaction_count::double precision AS x
    FROM dq_anomaly_evaluated
    WHERE data_status = 'VALID'
),
medians AS (
    SELECT
        source_system,
        percentile_cont(0.5) WITHIN GROUP (
            ORDER BY x
        ) AS median_x
    FROM valid
    GROUP BY source_system
),
deviations AS (
    SELECT
        v.source_system,
        v.raw_id,
        v.x,
        m.median_x,
        ABS(v.x - m.median_x) AS abs_deviation
    FROM valid AS v
    JOIN medians AS m
      ON m.source_system = v.source_system
)
SELECT
    source_system,
    COUNT(*) AS n_valid,
    ROUND(MIN(median_x)::numeric, 3) AS median_x,
    ROUND((
      percentile_cont(0.5) WITHIN GROUP (
        ORDER BY abs_deviation
      )
    )::numeric, 3) AS mad_raw
FROM deviations
GROUP BY source_system;
~~~

Expected:

~~~text
source_system = SHOP_A
n_valid = 10
median_x = 100.500
mad_raw = 2.000
~~~

Do not use the mean of absolute deviations in place of **median absolute deviation**, and do not multiply by 1.4826 automatically when **raw** MAD is requested.

### 10.1. Inspecting Individual Deviations

Reuse the three CTEs `valid`, `medians`, and `deviations` above, replacing the final SELECT:

~~~sql
SELECT
    raw_id,
    x,
    median_x,
    abs_deviation
FROM deviations
ORDER BY abs_deviation, raw_id;
~~~

R10 has `abs_deviation=49.5`; the rest are at most 3.5. This SQL illustrates that the MAD step **does not delete R10 from the set**, yet estimates spread robustly over that same set.

## 11. PostgreSQL: Z-Score and Modified Z-Score on the Same Set

### 11.1. Creating the Result View

This view is designed **for an educational example using an in-sample baseline**. Production requires an independent baseline locked before scoring time.

~~~sql
CREATE TEMP VIEW dq_anomaly_scores AS
WITH valid AS (
    SELECT
        raw_id,
        source_system,
        window_start,
        transaction_count,
        transaction_count::double precision AS x
    FROM dq_anomaly_evaluated
    WHERE data_status = 'VALID'
),
baseline AS (
    SELECT
        source_system,
        COUNT(*) AS sample_count,
        AVG(x) AS mean_x,
        STDDEV_SAMP(x) AS stddev_samp,
        percentile_cont(0.5) WITHIN GROUP (
            ORDER BY x
        ) AS median_x
    FROM valid
    GROUP BY source_system
),
per_row AS (
    SELECT
        v.*,
        b.sample_count,
        b.mean_x,
        b.stddev_samp,
        b.median_x,
        ABS(v.x - b.median_x) AS abs_dev
    FROM valid AS v
    JOIN baseline AS b USING (source_system)
),
mad_by_source AS (
    SELECT
        source_system,
        percentile_cont(0.5) WITHIN GROUP (
            ORDER BY abs_dev
        ) AS mad_raw
    FROM per_row
    GROUP BY source_system
),
scores AS (
    SELECT
        p.raw_id,
        p.source_system,
        p.window_start,
        p.transaction_count,
        p.sample_count,
        p.mean_x,
        p.stddev_samp,
        p.median_x,
        m.mad_raw,
        (p.x - p.mean_x) /
            NULLIF(p.stddev_samp, 0.0) AS classical_z,
        (0.6745 * (p.x - p.median_x)) /
            NULLIF(m.mad_raw, 0.0) AS modified_z,
        CASE
          WHEN p.sample_count < 10
            THEN 'INSUFFICIENT_SAMPLE'
          WHEN p.stddev_samp IS NULL
            OR p.stddev_samp = 0
            THEN 'STDDEV_UNDEFINED_OR_ZERO'
          WHEN m.mad_raw IS NULL
            OR m.mad_raw = 0
            THEN 'MAD_UNDEFINED_OR_ZERO'
          ELSE 'SCORED'
        END AS score_status
    FROM per_row AS p
    JOIN mad_by_source AS m USING (source_system)
)
SELECT
    raw_id,
    source_system,
    window_start,
    transaction_count,
    sample_count,
    mean_x,
    stddev_samp,
    median_x,
    mad_raw,
    classical_z,
    modified_z,
    score_status,
    CASE
      WHEN score_status <> 'SCORED' THEN 'UNKNOWN'
      WHEN ABS(classical_z) > 3.0 THEN 'REVIEW'
      ELSE 'IN_RANGE'
    END AS classical_z_decision,
    CASE
      WHEN score_status <> 'SCORED' THEN 'UNKNOWN'
      WHEN ABS(modified_z) > 3.5 THEN 'REVIEW'
      ELSE 'IN_RANGE'
    END AS modified_z_decision
FROM scores;
~~~

**Safety design here:**

- Only `VALID` data is used to compute mean, median, SD, and MAD.
- Baselines are computed per `source_system`, avoiding mixing differently scaled sources.
- `NULLIF(...,0)` prevents division by 0.
- `INSUFFICIENT_SAMPLE`, `STDDEV_UNDEFINED_OR_ZERO`, and `MAD_UNDEFINED_OR_ZERO` yield **UNKNOWN**, never silently returning `IN_RANGE`.
- `sample_count < 10` is an **illustrative guardrail**, not a guarantee that 10 observations suffice for production thresholds.
- Both scores and decisions are kept separate for comparison, without combining them via `OR` and hiding which method triggered the alert.

### 11.2. Checking R10

~~~sql
SELECT
    raw_id,
    transaction_count,
    ROUND(classical_z::numeric, 3) AS classical_z,
    ROUND(modified_z::numeric, 3) AS modified_z,
    classical_z_decision,
    modified_z_decision,
    score_status
FROM dq_anomaly_scores
WHERE raw_id = 'R10';
~~~

Approximate result:

~~~text
R10 | 150 | 2.819 | 16.694 | IN_RANGE | REVIEW | SCORED
~~~

Windows with counts from 97 to 104 have modified Z within approximately **−1.180 to +1.180**, so all are `IN_RANGE` at threshold 3.5.

### 11.3. Review Counts by Each Method

~~~sql
SELECT
    source_system,
    COUNT(*) AS scored_valid_windows,
    COUNT(*) FILTER (
      WHERE classical_z_decision = 'REVIEW'
    ) AS classical_z_reviews,
    COUNT(*) FILTER (
      WHERE modified_z_decision = 'REVIEW'
    ) AS modified_z_reviews,
    COUNT(*) FILTER (
      WHERE score_status <> 'SCORED'
    ) AS unscorable_valid_windows
FROM dq_anomaly_scores
GROUP BY source_system;
~~~

Results:

~~~text
source_system = SHOP_A
scored_valid_windows = 10
classical_z_reviews = 0
modified_z_reviews = 1
unscorable_valid_windows = 0
~~~

**Do not infer 0 errors in raw:** three invalid or missing raw rows were excluded from the score view yet still exist in `dq_anomaly_evaluated`.

### 11.4. Keeping Unscored Rows in One Report

~~~sql
SELECT
    r.raw_id,
    r.source_system,
    r.window_start,
    r.count_raw,
    e.data_status,
    s.score_status,
    s.classical_z,
    s.modified_z,
    s.modified_z_decision
FROM dq_anomaly_raw AS r
JOIN dq_anomaly_evaluated AS e
  ON e.raw_id = r.raw_id
LEFT JOIN dq_anomaly_scores AS s
  ON s.raw_id = r.raw_id
ORDER BY r.window_start;
~~~

For R11–R13, columns from `s` are NULL. This is **UNKNOWN/not scored**, never defaulted to normal. `LEFT JOIN` retains defective data in the summary output; `INNER JOIN` would only return scored rows.

## 12. Java 17: Calculation and Equivalence Verification

The Java 17 example below processes all **13 raw rows**, checks `(source,window_start)` grain, classifies missing/invalid rows, then computes mean, **sample SD**, median, raw MAD, and both scores.

The demo uses `double` for statistics because inputs are **validated integer counts**. If handling money, keep original values in exact types (`NUMERIC` or `BigDecimal`) before computing diagnostic scores.

### 12.1. Java 17 Program

~~~java
import java.time.Instant;
import java.util.ArrayList;
import java.util.Comparator;
import java.util.HashMap;
import java.util.HashSet;
import java.util.List;
import java.util.Locale;
import java.util.Map;
import java.util.Set;
import java.util.regex.Pattern;

public final class ZScoreAndMadDetector {
    static final Pattern COUNT_PATTERN =
        Pattern.compile("[0-9]{1,9}");
    static final int MIN_BASELINE = 10;
    static final double Z_THRESHOLD = 3.0;
    static final double MODIFIED_Z_THRESHOLD = 3.5;

    record WindowKey(String source, Instant start) {}
    record Raw(
        String id,
        String source,
        Instant windowStart,
        String countRaw
    ) {}
    record Parsed(Raw raw, Integer count, String status) {}
    record Stats(
        int n,
        double mean,
        double sampleStd,
        double median,
        double madRaw
    ) {}

    static Instant at(String clock) {
        return Instant.parse("2026-12-09T" + clock + "Z");
    }

    static Raw row(String id, String clock, String rawCount) {
        return new Raw(id, "SHOP_A", at(clock), rawCount);
    }

    // Equivalent to removing outer ASCII spaces in the SQL example.
    static String trimOuterSpaces(String input) {
        if (input == null) return null;
        int start = 0;
        int end = input.length();
        while (start < end && input.charAt(start) == ' ') {
            start++;
        }
        while (end > start && input.charAt(end - 1) == ' ') {
            end--;
        }
        return start == end ? null : input.substring(start, end);
    }

    static Parsed parse(Raw raw) {
        String text = trimOuterSpaces(raw.countRaw());
        if (text == null) {
            return new Parsed(raw, null, "MISSING_VALUE");
        }
        if (text.matches("-[0-9]+")) {
            return new Parsed(raw, null, "INVALID_NEGATIVE");
        }
        if (!COUNT_PATTERN.matcher(text).matches()) {
            return new Parsed(raw, null, "INVALID_FORMAT");
        }
        return new Parsed(
            raw, Integer.parseInt(text), "VALID"
        );
    }

    static double median(List<Double> items) {
        if (items.isEmpty()) return Double.NaN;
        List<Double> sorted = new ArrayList<>(items);
        sorted.sort(Comparator.naturalOrder());
        int n = sorted.size();
        if (n % 2 == 1) return sorted.get(n / 2);
        return (sorted.get(n / 2 - 1)
            + sorted.get(n / 2)) / 2.0;
    }

    static Stats calculate(List<Parsed> validRows) {
        List<Double> x = validRows.stream()
            .map(p -> p.count().doubleValue())
            .toList();
        int n = x.size();
        if (n < 2) {
            return new Stats(
                n, Double.NaN, Double.NaN,
                Double.NaN, Double.NaN
            );
        }

        double mean = x.stream()
            .mapToDouble(Double::doubleValue)
            .average()
            .orElse(Double.NaN);

        double sumSqDev = 0.0;
        for (double value : x) {
            double d = value - mean;
            sumSqDev += d * d;
        }
        double sd = Math.sqrt(sumSqDev / (n - 1));

        double med = median(x);
        List<Double> absolute = new ArrayList<>();
        for (double value : x) {
            absolute.add(Math.abs(value - med));
        }
        double mad = median(absolute);
        return new Stats(n, mean, sd, med, mad);
    }

    static void scoreSource(
        String source, List<Parsed> values
    ) {
        Stats s = calculate(values);
        System.out.printf(
            Locale.ROOT,
            "%s n=%d mean=%.3f sample_sd=%.3f"
                + " median=%.3f mad_raw=%.3f%n",
            source, s.n(), s.mean(),
            s.sampleStd(), s.median(), s.madRaw()
        );

        if (s.n() < MIN_BASELINE) {
            System.out.println(
                "UNKNOWN: INSUFFICIENT_SAMPLE"
            );
            return;
        }
        if (!(s.sampleStd() > 0)) {
            System.out.println(
                "UNKNOWN: STDDEV_UNDEFINED_OR_ZERO"
            );
            return;
        }
        if (!(s.madRaw() > 0)) {
            System.out.println(
                "UNKNOWN: MAD_UNDEFINED_OR_ZERO"
            );
            return;
        }

        values.stream()
            .sorted(Comparator.comparing(
                p -> p.raw().windowStart()
            ))
            .forEach(p -> {
                double value = p.count();
                double z =
                    (value - s.mean()) / s.sampleStd();
                double modified =
                    0.6745 * (value - s.median())
                        / s.madRaw();

                String zDecision =
                    Math.abs(z) > Z_THRESHOLD
                        ? "REVIEW" : "IN_RANGE";
                String madDecision =
                    Math.abs(modified) > MODIFIED_Z_THRESHOLD
                        ? "REVIEW" : "IN_RANGE";

                System.out.printf(
                    Locale.ROOT,
                    "%s count=%d z=%.3f modified_z=%.3f"
                        + " classical=%s mad=%s%n",
                    p.raw().id(), p.count(),
                    z, modified,
                    zDecision, madDecision
                );
            });
    }

    public static void main(String[] args) {
        List<Raw> input = List.of(
            row("R01","09:00:00","100"),
            row("R02","09:05:00","102"),
            row("R03","09:10:00","98"),
            row("R04","09:15:00","101"),
            row("R05","09:20:00","99"),
            row("R06","09:25:00","100"),
            row("R07","09:30:00","103"),
            row("R08","09:35:00","97"),
            row("R09","09:40:00","104"),
            row("R10","09:45:00","150"),
            row("R11","09:50:00",null),
            row("R12","09:55:00","NaN"),
            row("R13","10:00:00","-4")
        );

        Set<String> rawIds = new HashSet<>();
        Set<WindowKey> businessKeys = new HashSet<>();
        Map<String, Integer> statuses = new HashMap<>();
        Map<String, List<Parsed>> bySource = new HashMap<>();

        for (Raw raw : input) {
            if (raw.id() == null
                || !rawIds.add(raw.id())) {
                throw new IllegalArgumentException(
                    "Duplicate or missing raw ID"
                );
            }
            WindowKey key = new WindowKey(
                raw.source(), raw.windowStart());
            if (!businessKeys.add(key)) {
                throw new IllegalArgumentException(
                    "Duplicate metric window: " + key
                );
            }

            Parsed p = parse(raw);
            statuses.merge(p.status(), 1, Integer::sum);
            if (p.status().equals("VALID")) {
                bySource.computeIfAbsent(
                    raw.source(), k -> new ArrayList<>()
                ).add(p);
            } else {
                System.out.println(
                    raw.id() + " => " + p.status()
                );
            }
        }

        System.out.println(
            "raw=" + input.size()
                + " statuses=" + statuses
        );
        bySource.entrySet().stream()
            .sorted(Map.Entry.comparingByKey())
            .forEach(e ->
                scoreSource(e.getKey(), e.getValue())
            );
    }
}
~~~

### 12.2. Expected Output

~~~text
R11 => MISSING_VALUE
R12 => INVALID_FORMAT
R13 => INVALID_NEGATIVE
raw=13 statuses={VALID=10, MISSING_VALUE=1,
                 INVALID_FORMAT=1, INVALID_NEGATIVE=1}
SHOP_A n=10 mean=105.400 sample_sd=15.820
       median=100.500 mad_raw=2.000
...
R10 count=150 z=2.819 modified_z=16.694
    classical=IN_RANGE mad=REVIEW
~~~

`HashMap` iteration order when printed is not guaranteed; the counts and computed values must match.

### 12.3. What the Code Guarantees and Does Not Guarantee

- **Guaranteed:** checks unique raw IDs and business windows, classifies NULL/bad text/negative counts, computes only on VALID rows, uses the exact same formulas as PostgreSQL.
- **Guaranteed:** halts statistical classification when sample size is low or SD/MAD is 0; emits no fake scores.
- **Not included:** source manifest, window watermarks, campaign calendar, finalized historical baseline, late-event handling, multi-cohort comparisons.
- **Not included:** proof of whether R10 is right or wrong; that is an investigation decision.
- **Not included:** stream processing across millions of observations; production needs state/checkpoints, baseline versions, and memory controls.
- **Not included:** measurements for other industries/skewed metrics. Do not copy thresholds while ignoring metric definitions.

## 13. MAD Equal to 0: A Special Case That Must Be Handled

Consider the sequence:

~~~text
10, 10, 10, 10, 10, 11
~~~

Median = 10. Absolute deviations:

~~~text
0, 0, 0, 0, 0, 1
~~~

Raw MAD = **0**, even though one point is 11.

Modified Z for 11 requires dividing by 0, so it is **undefined**. Setting `MAD=0.000001` without basis produces arbitrarily huge scores that do not reflect real dispersion.

### 13.1. Controlled Handling Options

1. Return `MAD_UNDEFINED_OR_ZERO` and do not auto-assert all points are IN_RANGE.
2. Inspect metric nature: **low-variance integers**, rounded measurements, high zero counts, or truly constant?
3. If a business rule applies, use a **tolerance** or a condition like "value deviated from expected constant".
4. Consider a larger historical baseline, IQR, or another **tested** method.
5. If IQR is also 0, a reasoned strategy is still required rather than inventing an arbitrary epsilon.
6. Report `MAD_ZERO` counts so loss of scoring capability is visible.

**Edge case:** identical values `10,10,10,10` produce sample SD=0 and MAD=0. Both classical Z and modified Z are undefined under division.

### 13.2. Small Samples

With n=2, 3, or 5, median/MAD estimates can be highly unstable. The guardrail `n>=10` in the code is only an **example minimum threshold**. In real runs, verify reliability by sample size, cohort partitioning, outlier frequency, and backtesting.

## 14. Skewed Distributions and Multi-Modal Data

### 14.1. Right-Skewed Distributions

Order amounts, response latencies, and many counts naturally have long right tails. Symmetric thresholds \(|M|>3.5\) around the median can flag too many **valid** large values.

Contract-dependent approaches:

- Score on `log1p(x)` if the metric is non-negative and the transform makes sense.
- **One-sided** thresholds when only spikes or only drops matter.
- Quantiles / historical percentiles per cohort.
- Appropriate models for counts, rates, or skewed distributions.
- Baselines by hour/day type, paired with a business calendar.

**Scale changes must be versioned.** Scores on a log scale are not equivalent to scores on raw numbers.

### 14.2. Multi-Modal Distributions

One store has:

- Normal weekday slots around 100.
- Flash sale slots around 300.

Pooling both regimes into one baseline can yield a median representing neither mode. MAD does not automatically recognize two legitimate clusters. Segment by `campaign_context` and window type, or model mixtures where appropriate.

### 14.3. Cross-Attribute Anomalies

Example:

~~~text
quantity=2, unit_price_vnd=50000, total_vnd=100000
quantity=2, unit_price_vnd=50000, total_vnd=900000
~~~

The rule `quantity * unit_price = total` catches the second case directly; single-field Z-scores can miss it. **Never use statistics as a substitute for deterministic business validation.**

## 15. Time-Accurate Baselines: Avoiding Leakage and Masking

### 15.1. In-Sample in the Lesson

Ten values were used **both to compute the baseline and to score themselves**. This is a retrospective calculation illustrating the formulas. It demonstrates masking, yet it is **not** the optimal real-time evaluation design.

### 15.2. Historical Baselines for Operations

~~~mermaid
flowchart LR
    A["Raw + manifest"] --> B["Validate/parse/dedup"]
    B --> C["Group by source, time, context"]
    C --> D["FINAL historical baseline"]
    D --> E["Versioned Mean/SD + Median/MAD"]
    E --> F["Score new window"]
    F --> G{"Computable score?"}
    G -->|No| H["UNKNOWN + reason"]
    G -->|Yes| I{"Exceeds threshold?"}
    I -->|Yes| J["REVIEW + investigation"]
    I -->|No| K["IN_RANGE"]
~~~

For a window scored at 09:45, the baseline must be locked from **data known prior to the scoring cutoff** if the system must decide immediately. Using 10:00–11:00 data in the baseline for 09:45 is **data leakage** in real-time evaluation.

For retrospective analysis, recomputation after new data arrives is valid if labeled **RESTATED/OFFLINE** while preserving the initial score.

### 15.3. Do Not Let Errors Absorb Into the Baseline

A prolonged defect wave can pull the new center and MAD to reflect the faulty state. If the baseline auto-updates every minute without policy controls:

- Initially many REVIEW alerts fire.
- Then the baseline shifts.
- Alerts vanish even though the source remains broken.

Manage baselines by version, cutoff, source, and data period; define rules for when to **freeze**, when to **retrain**, and when to exclude verified incidents from training data.

### 15.4. Segmentation and the Small-Sample Problem

Suggested baseline keys:

~~~text
source_system
metric_name
day_of_week
time_of_day_slot
campaign_context
metric_definition_version
~~~

Over-splitting leaves only 1–2 samples per group. In that case emit `INSUFFICIENT_SAMPLE` or use an approved fallback, rather than fabricating scores that look precise.

### 15.5. SQL Example Creating Local-Hour Cohorts

This snippet **only illustrates cohort keys**. One day of data in the lesson is insufficient to build real per-weekday/slot baselines.

~~~sql
SELECT
    source_system,
    EXTRACT(
        ISODOW FROM window_start AT TIME ZONE
        'Asia/Ho_Chi_Minh'
    )::integer AS business_weekday,
    EXTRACT(
        HOUR FROM window_start AT TIME ZONE
        'Asia/Ho_Chi_Minh'
    )::integer AS business_hour,
    COUNT(*) AS valid_observations
FROM dq_anomaly_evaluated
WHERE data_status = 'VALID'
GROUP BY source_system, business_weekday, business_hour
ORDER BY source_system, business_weekday, business_hour;
~~~

Production requires multiple complete weeks of history, excludes unfinalized windows, and uses the exact contracted timezone. Never take a UTC `window_start` and label that hour Vietnam business time.

## 16. Late Values, Data Corrections, and Score History

Suppose at 09:45 the source reported 150 transactions. One hour later, transaction ID reconciliation finds 47 retry events were double-counted; the true count is 103.

Retain:

~~~text
raw_snapshot:
  window_start=2026-12-09T09:45:00Z
  observed_count=150
  score_version=v1
  modified_z=16.694
  investigation=REVIEW

corrected_snapshot:
  corrected_count=103
  correction_reason=DUPLICATE_EVENTS_REMOVED
  correction_run_id=<approved-run-id>
  published_at=<new-time>
~~~

The placeholders in the example represent **metadata to populate in a real system**, not inferred values.

Without preserving the old snapshot, auditors cannot know why the system alerted prior to the fix. Distinguish:

- **Raw at cutoff:** what did the source report?
- **Corrected value:** after evidence, what is the true number?
- **As-was-known score:** how did the system evaluate it back then?
- **Restated score:** what is the outcome after corrected data?

Never auto-replace outliers with the median; modify only with **authoritative evidence and approval**.

## 17. Designing Anomaly Rules With Provenance

An illustrative configuration:

~~~yaml
rule_id: DQ-ANOMALY-COUNT-001
rule_version: v1
metric: successful_transaction_count
grain: [source_system, five_minute_window_start]
unit: transactions_per_5_minutes
input:
  type: nonnegative_integer
  only_final_windows: true
  business_window_must_be_unique: true
baseline:
  sources: approved_historical_final_windows
  dimensions: [source_system, comparable_time_slot]
  cutoff: before_scoring_window
  minimum_samples: 30
  versioned: true
score:
  z:
    center: sample_mean
    spread: sample_stddev
    abs_threshold: 3.0
  modified_z:
    center: median
    spread: mad_raw
    factor: 0.6745
    abs_threshold: 3.5
on_zero_spread: UNKNOWN_WITH_FALLBACK_POLICY
on_insufficient_data: UNKNOWN
on_score_exceed: REVIEW
on_invalid_value: DATA_QUALITY_FAIL
publication:
  no_automatic_delete_or_replace: true
audit:
  capture_baseline_id: true
  capture_input_snapshot: true
  capture_cutoff_and_versions: true
~~~

**This example uses `min_samples=30` as a design reference threshold**, distinct from `n=10` used for hand calculation. Do not treat 30 as sufficient in every case; choices must be backtested and approved by the data owner.

### 17.1. Keeping Outcomes Independent

| Field | Illustrative Value | Meaning |
|---|---|---|
| `data_quality_status` | VALID | Valid type/domain |
| `score_status` | SCORED | Both scores computable |
| `classical_z` | 2.819 | Mean/SD-based score |
| `modified_z` | 16.694 | Median/MAD-based score |
| `anomaly_decision` | REVIEW | Exceeded statistical threshold |
| `investigation_status` | PENDING | No business verdict yet |
| `confirmed_error` | UNKNOWN | Error not yet verified |
| `baseline_id` | cohort-v3 | Versioned reference set |
| `rule_version` | v1 | Persisted threshold/formula |

Do not reuse one `is_anomaly=false` for both `IN_RANGE` and `UNKNOWN`: an unscorable state does not mean scored and normal.

## 18. Metrics, SLOs, and Alerting

### 18.1. Recommended Metrics

| Metric | Denominator/Grain | Question |
|---|---|---|
| `expected_windows` | Source × event-time window | How many windows ought to exist? |
| `received_windows` | Received windows | How many arrived? |
| `missing_window_count` | Expected windows | Which windows lack data? |
| `invalid_count_value_rows` | Raw rows | How many values fail domain/format? |
| `duplicate_business_windows` | Window keys | Did retries multiply rows? |
| `scored_windows` | Valid windows with sufficient baseline | How many points were scored? |
| `unknown_score_windows` | Unscored windows | Did we lose observability? |
| `baseline_sample_count` | Baseline key | Does the cohort have enough samples? |
| `baseline_median`, `baseline_mad` | Baseline version | Did center/spread drift? |
| `modified_z_review_rate` | Scored windows | Share needing review per MAD |
| `confirmed_data_error_rate` | Classified alerts | Share that are genuine errors |
| `false_positive_alert_rate` | Classified alerts | Noise level of the rule |
| `time_to_triage_p95` | Handled alerts | Is investigation timely? |
| `correction_latency` | Confirmed corrections | Are defects fixed and republished fast? |

**Denominators must be transparent:**

- Validity rate over **raw rows**.
- Coverage over **expected windows**.
- Anomaly review rate over **scored windows**.
- Confirmed error rate over **investigated alerts**.

Do not multiply rates with different denominators into one composite score unless using a validated model.

### 18.2. Illustrative SLOs

An organization might require:

- **100% of published counts** must be non-negative, at the right grain, with no duplicate windows.
- **≥99.5% of sufficiently aged expected windows** have a final version on time.
- **100% of HIGH-severity alerts** have an owner and are triaged within approved operational windows.
- **100% of published scores** carry baseline ID, sample size, spread definition, metric/rule version, and cutoff.
- **0 extreme values** are auto-deleted/overwritten solely from a statistical score without evidence.

These are illustrative thresholds, not universal rules. Operational rules must specify applicable windows/sources, severity, grace periods, and approval authority.

### 18.3. Alert Precision

When reliable investigation labels exist:

\[
\operatorname{AlertPrecision}
=\frac{\text{alerts confirmed as target anomaly type}}
{\text{alerts investigated with a conclusion}}.
\]

Computing recall requires knowing **missed** anomalies too, which rarely have complete labels. Do not call `1 - false_positive_rate` recall.

Distinguish "confirmed real business anomaly" from "confirmed data error": different alert goals yield different precisions.

## 19. Runbook for Investigating a High Modified Z-Score Alert

Suppose R10 reports `modified_z≈16.694`:

1. **Verify metric:** successful transaction count in five minutes, right source, UTC, definition version, cutoff, and window key.
2. **Reconcile raw:** inspect transaction IDs, replay/retry, dedup, and source record count.
3. **Check completeness:** did other windows arrive properly, or is a source/manifest missing?
4. **Check validity:** did baseline values parse cleanly, with no negative counts or bad formats?
5. **Check grouping:** does the 09:45 window share context with the baseline, or was there a flash sale?
6. **Inspect baseline:** mean/SD, median/MAD, n, version, limits; was future data included?
7. **Inspect changes:** deployments, schemas, counting rules, consumer restarts, backfills, timezones, partitions.
8. **Classify outcome:** expected business spike, confirmed data error, baseline mismatch, or unresolved.
9. **Fix if evidenced:** upstream/idempotency, correction event, preserve history, reconcile post-fix KPIs.
10. **Review rules:** adjust segmentation/thresholds if false positives are high; never raise thresholds just to hide errors.
11. **Record audit:** owner, timestamp, affected windows, evidence, and before/after versions.

Exception record template:

~~~text
rule_id: DQ-ANOMALY-COUNT-001
rule_version: v1
source_system: SHOP_A
window_start: 2026-12-09T09:45:00Z
metric: successful_transaction_count
metric_value: 150
raw_id: R10
data_status: VALID
baseline_kind: IN_SAMPLE_TUTORIAL
sample_count: 10
mean: 105.4
sample_sd: 15.820
median: 100.5
mad_raw: 2.0
classical_z: 2.819
modified_z: 16.694
decision: REVIEW
investigation_result: PENDING
remediation: NONE
~~~

Do not store sensitive data or detailed user IDs in public metric labels; store raw evidence and traces in an access-controlled store.

## 20. Pitfalls to Avoid

| Mistake | Harm | Right Practice |
|---|---|---|
| Scoring NULL/NaN/negatives | Corrupted baseline or cast failure | Validate first, emit distinct reason codes |
| Filling NULL=0 | Creates or masks outliers | Verify zero with source and manifest |
| Keeping outliers in mean/SD unknowingly | Masking | Independent baseline or robust methods |
| Mixing `STDDEV_POP` and `STDDEV_SAMP` | Divergent scores | Version the formula |
| Confusing raw MAD with scaled MAD | Wrong scaling factor | Use only one scaling convention |
| Confusing median with mean absolute deviation | Measures different quantity | Document formula and name explicitly |
| Adding arbitrary epsilon when MAD=0 | Scores depend on fake constants | UNKNOWN / approved fallback |
| Marking IN_RANGE on tiny samples | Overconfident conclusions | Minimum n, check coverage |
| Pooling disparate sources/hours | False positives / negatives | Contextual cohorts |
| Using future data in real-time baselines | Leakage | Lock baseline cutoff |
| Continuously updating baseline during incidents | Defects absorbed as normal | Freeze, version, quarantine baseline |
| Treating scores as error probabilities | Misinterprets statistics | Backtest / labeled alerting |
| Auto-deleting 150 because of REVIEW | May delete real transactions | Investigate with evidence before fixing |
| Reporting review counts only for scored points | Missing/invalid disappear | Report raw, expected, scored, unknown |
| Ignoring duplicate windows | Aggregation may double-count | Unique grain and reconciliation |
| Ignoring seasonality | Flash sales flagged as "errors" | Calendar/context |
| One threshold for all metrics | Wrong variance and risk levels | Per-metric/cohort rules |
| Omitting baseline version/cutoff | Non-reproducible outcomes | Lineage and audit |
| Confusing statistical anomaly with DQ fail | Mishandles valid data | REVIEW differs from CONFIRMED_ERROR |
| Not verifying downstream corrections | KPI errors persist | Recompute and reconcile |

## 21. Practice Exercises With Solutions

### Exercise A — Computing Z-Score

Given `100,102,98,101,99,100,103,97,104,150`.

**Task:** compute n, sum, mean, sample SD, and Z of 150. Under \(|Z|>3\), is 150 flagged?

**Answer:** \(n=10\), sum **1054**, mean **105.4**, sum of squared deviations **2252.4**, sample SD \(\sqrt{2252.4/9}\approx15.820\). Z of 150 \(\approx2.819\). **Not** above 3.

### Exercise B — Computing Raw MAD

Sort the sequence ascending. Compute median, all sorted absolute deviations, and MAD.

**Answer:** Median \((100+101)/2=\mathbf{100.5}\). Sorted deviations: `0.5,0.5,0.5,1.5,1.5,2.5,2.5,3.5,3.5,49.5`. MAD \((1.5+2.5)/2=\mathbf{2.0}\).

### Exercise C — Modified Z

Compute modified Z for 150 and 104. Does threshold 3.5 flag them?

**Answer:** \(M(150)=0.6745(49.5)/2\approx\mathbf{16.694}\), **REVIEW**. \(M(104)=0.6745(3.5)/2\approx\mathbf{1.180}\), **IN_RANGE**.

### Exercise D — Denominators and Missing Data

There are 13 raw rows: 10 valid, 1 NULL, 1 NaN, 1 negative. One point in the 10 valid rows is REVIEW.

**Task:** compute valid rate over raw and REVIEW rate over scored points. Can the remaining 3 rows be called normal?

**Answer:** Valid = \(10/13\approx\mathbf{76.92\%}\). Review among scored = \(1/10=\mathbf{10\%}\). The remaining three rows are **MISSING/INVALID**, with no anomaly score; they are not `IN_RANGE`. Knowing whether a window never arrived requires an independent expected manifest.

### Exercise E — Zero MAD

Sequence `10,10,10,10,10,11`.

**Task:** compute median and MAD; explain why you should not use MAD + \(10^{-6}\) for scoring.

**Answer:** Median **10**, MAD **0**. Division is undefined; an arbitrary epsilon creates huge scores carrying no validated dispersion meaning. Return `MAD_UNDEFINED_OR_ZERO` and apply a policy-backed fallback, e.g., checking deviation from an expected stable value.

### Exercise F — Library Returns Scaled MAD

A library returns `MAD_scaled=2.9652` on a dataset whose raw MAD is 2.

**Task:** compute \((150-100.5)/2.9652\); should you also multiply by 0.6745?

**Answer:** \(\approx\mathbf{16.694}\), differing slightly in trailing digits from factor rounding. **Do not multiply by 0.6745 again** because MAD was already scaled by ~1.4826.

### Exercise G — Flash Sale Window

R10 count 150, modified Z 16.694; campaign logs confirm a legitimate flash sale, distinct transaction IDs, and matching payment totals.

**Question:** should 150 be replaced with the median 100.5?

**Answer:** **No.** Mark `EXPECTED_BUSINESS_SPIKE` with evidence; keep the true value. Consider adding `campaign_context` to future baselines rather than discarding valid data just to lower alerts.

### Exercise H — Two Sources With Different Scales

SHOP_A averages ~100 transactions/window, SHOP_B ~10. An engineer applies one shared median/MAD to both sources.

**Answer:** The mixed baseline represents neither source; it can cause false alerts or miss anomalies. Split cohorts at least by source and matching metric definition, then check sample sufficiency and stability.

### Exercise I — Using the Future to Predict the Past

The system must alert at 09:45, yet the baseline includes 10:00–11:00 data.

**Answer:** This is **data leakage** for real-time decisions. Only use historical data known and finalized before the cutoff to build baselines. Later evaluation is permitted if labeled `RESTATED/OFFLINE`, without pretending that information existed at 09:45.

### Exercise J — Sample SD Differs From Population SD

Given `10,20`.

**Task:** compute mean, sample SD, and population SD.

**Answer:** Mean **15**; sum of squared deviations **50**. Sample SD \(\sqrt{50/(2-1)}=\sqrt{50}\approx7.071\). Population SD \(\sqrt{50/2}=\mathbf{5}\). Two scores using different denominators will diverge; also, cohort n=2 is far too small for reliable alert inference.

### Exercise K — Zero Alerts Because Zero Scores

A dashboard reports "0% anomalous", yet all 1,000 windows are `UNKNOWN` due to missing baselines.

**Answer:** You must not conclude 0% anomalous. **Zero points were scored**, so the anomaly rate among scored points is **undefined**. Report `scored=0`, `unknown=1000`, reason for missing baseline, raise an observability alert, and deploy an approved fallback.

## 22. Pre-Production Checklist

- [ ] Metric has a confirmed **name, unit, grain, source key, timezone, window, and measurement definition**.
- [ ] Manifest/heartbeat or **expected windows** list exists to catch completely absent records.
- [ ] Raw data stays immutable with source reference, raw ID, snapshot, cutoff, schema version, and lineage.
- [ ] **NULL/blank/sentinel, invalid format, domain, duplicate business windows** are profiled prior to scoring.
- [ ] Only **valid values with matching definitions** enter baselines; missing is never turned into 0.
- [ ] Cohorts account for **source, hour, weekday, seasonality, campaign, and scale** appropriately; minimum sample size enforced.
- [ ] Real-time baselines use only data **known prior to the scoring cutoff**, with no future leakage.
- [ ] Mechanisms exist to freeze/version baselines during incidents or source metric definition changes.
- [ ] Formulas explicitly record `STDDEV_SAMP` vs. `STDDEV_POP`, median method, raw vs. scaled MAD.
- [ ] With raw MAD, use `0.6745(x-median)/MAD`; never apply the constant twice.
- [ ] When MAD=0, SD=0, n is small, or baseline is missing, return **UNKNOWN** or an approved fallback—no fake scores.
- [ ] Z/MAD thresholds are **backtested** on history and tuned by cost/risk.
- [ ] Scores are not confused with **error probabilities**, nor is REVIEW treated as invalid by default.
- [ ] Score records carry `baseline_id`, sample count, rule version, metric version, cutoff, and calculation method.
- [ ] Distinct states separate `VALID/INVALID`, `SCORED/UNKNOWN`, `REVIEW/IN_RANGE`, and `CONFIRMED_ERROR/EXPECTED_SPIKE`.
- [ ] A review workflow exists to reconcile source/transaction IDs, duplicates, campaigns, and job changes.
- [ ] Extreme values are never deleted or overwritten without evidence and approval.
- [ ] On corrections, retain both **as-was-known** and **restated** scores for auditing.
- [ ] Dashboards use exact denominators: **expected**, **received**, **valid**, **scored**, **reviewed**.
- [ ] SLOs/alerts cover missing windows, unscorable windows, baseline drift, and triage latency.
- [ ] SQL and Java have golden tests: even/odd n, sample SD, median, MAD, NULL, negatives, MAD=0, small n, thresholds.
- [ ] Simultaneously check and monitor **completeness, validity, accuracy, consistency, uniqueness, and timeliness**.

## Key Takeaways

- **Z-score** relies on mean and standard deviation; if outliers sit inside the baseline, mean/SD can get pulled, causing **masking**.
- **MAD** is the **median of absolute deviations from the median**. It is typically less moved by a single extreme point than standard deviation.
- **Modified Z-score** uses raw MAD: \(M=0.6745(x-\mathrm{median})/\mathrm{MAD}_{raw}\). In the illustrative sequence, 150 has Z ≈ **2.819** yet modified Z ≈ **16.694**.
- **MAD=0 must never be divided by or replaced with an arbitrary epsilon.** Emit an unscorable status and apply an explicit fallback.
- **An anomaly score is a reason to investigate, not a defective-data verdict.** Integrating into DATA_QUALITY requires context- and time-accurate baselines, preserved raw data, missing/invalid tracking, provenance, and control across all six quality dimensions.
