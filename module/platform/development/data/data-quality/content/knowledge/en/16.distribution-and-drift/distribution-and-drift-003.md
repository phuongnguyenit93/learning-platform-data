# Tracking Changes in Quantiles, Dispersion, and Value Frequencies

## Learning Objectives

After this lesson, learners will be able to:

1. Explain **data distribution**, **drift**, **quantiles/percentiles**, **dispersion**, and **value frequencies** in data quality monitoring.
2. Distinguish genuine distribution shifts, sampling variation, pipeline defects, missing records, schema changes, and metric semantics changes.
3. Compute and interpret **P10, P25, P50, P75, P90, P95, P99**, mean, sample standard deviation, **IQR**, and **MAD**; recognize cases where central tendency stays unchanged while the tail has shifted.
4. Compare category frequencies using **counts, shares, top-K, rare/new groups**, **Total Variation Distance (TVD)**, and **Population Stability Index (PSI)** under their applicability conditions.
5. Organize **baselines, current windows, grain, cohorts, event time, watermarks, snapshots, and versions** for reproducible drift evaluation.
6. Handle **NULLs, invalid formats, out-of-domain negative values, missing categories, multimodal distributions, small samples, zero baselines, and unseen categories**.
7. Write **PostgreSQL** queries to generate practice data, profile records, measure quantiles/dispersion, build category histograms, compute TVD, and verify row conservation.
8. Implement measurements in **Java 17**, verifying sample counts, quantile interpolation, dispersion, and category frequencies while avoiding over-claiming from small sets.
9. Build dashboards, SLIs/SLOs, alerts, and investigation workflows aligned with the six dimensions of the **DATA_QUALITY** module.

## 1. Why monitor *distributions*, not just row-by-row checks?

In the **Distribution and Drift** chapter of the **DATA_QUALITY** module, we care about whether data continues to behave as expected. A pipeline might still receive all records, with every row parsing cleanly and passing domain checks, yet:

- P95 latency spikes sharply while the median stays flat.
- One sales channel drops from 60% to 30% while another grows accordingly.
- Zero values become unusually common.
- Rare values or new categories appear after a release.
- Order-amount distributions shift from unimodal to bimodal due to duplicate joins or changed metric definitions.
- One source's customer cohort is lost, making every ratio over the remaining rows look normal.

**Distribution monitoring** answers the question: "Where does the new window's dataset differ from the reference set, by how much, and in what context?" It does not by itself answer "the root cause is a bug".

Consider an example of transaction processing latency in **milliseconds**:

~~~text
Reference period:
90, 92, 94, 96, 98, 100, 102, 104, 106, 108

Current period:
90, 92, 94, 96, 98, 100, 102, 104, 106, 200
~~~

Both sequences have a median of **99 ms**. However, the current sequence has one **200 ms** observation instead of 108 ms. Upper quantiles and standard deviation change significantly; monitoring P50 alone would miss this.

> **Drift is a signal of a distribution change, not automatically invalid data.** A flash sale, customer mix shift, or new channel launch can create legitimate drift. Parse errors, join fan-outs, missing partitions, or late-arriving data can also create false drift or mask real drift.

### 1.1. Connection to the six data quality dimensions

| DATA_QUALITY dimension | What drift can reflect | How to verify |
|---|---|---|
| **Completeness** | A category vanishes because the source stopped sending it | Manifests, expected keys, missing rates before and after |
| **Validity** | Rate of out-of-domain codes rises | Schema/domain profiling; never include invalid rows silently |
| **Accuracy** | Latency tail or total amount spikes due to duplicated events | Reconcile vouchers/invoices, event IDs, and aggregates |
| **Consistency** | The same channel name is represented differently | Contracts, reference versions, canonicalization |
| **Uniqueness** | A group swells due to replay or 1:N joins | Business keys, duplicate rates, grain |
| **Timeliness** | P95/P99 processing latency and late records rise | Event-to-publish delay, watermarks, cutoffs |

Drift metrics complement data controls; they do not replace **deterministic business checks** such as `net_amount = gross_amount - discount`.

## 2. Glossary: quantiles, dispersion, frequency, and drift

| Term | Interpretation | Caveat when using |
|---|---|---|
| **Distribution** | Spread of values of an attribute within a defined set | Depends on cohort, time, and row selection |
| **Reference/baseline** | Distribution chosen as the comparison standard | Not necessarily "absolutely right" |
| **Current window** | New dataset being evaluated | Must be mature and share the same definition |
| **Quantile** | Cutpoint dividing a distribution by cumulative share | Requires interpolation convention and NULL policy |
| **P50/median** | 50th percentile, ordered central value | Does not reflect tail behavior |
| **P95/P99** | Upper quantiles, sensitive to the right tail | Unstable on small samples |
| **IQR** | P75 − P25 | Can stay unchanged even as extreme tail grows |
| **Sample SD** | Sample standard deviation around the mean | Sensitive to extreme values and unit scaling |
| **MAD** | Median of absolute deviations around the median | Can be 0 when many values are tied |
| **Value frequency** | Number of times a value/category occurs | Counts must accompany denominators |
| **Relative frequency** | Category count divided by cohort total | Changes if coverage changes |
| **TVD** | Half the sum of absolute share differences across categories | Lies in [0,1], depends on category universe and sample |
| **PSI** | Sum of share differences times log ratios across two periods | Requires consistent bins and valid zero handling |
| **Covariate/data drift** | Input feature/variable distribution changes | Not synonymous with concept drift |
| **Concept drift** | Relationship between features and label/outcome changes | Cannot be verified from feature histograms alone |

### 2.1. Three types of change not to conflate

- **Input/data drift:** e.g., WEB channel share drops; feature distribution differs from before.
- **Target/label drift:** refund rate or target outcome shifts.
- **Concept drift:** same input features, yet their relationship to outcomes changes; requires labels, models, and dedicated verification.

This lesson focuses on **quantiles, dispersion, and frequencies** in received data. You cannot conclude a predictive model suffers from concept drift from TVD or P95 alone.

## 3. Measurement contract: lock grain, cohort, and denominator

Before computing numbers, write the contract:

~~~text
data_product: transaction_processing_monitor
source_system: SHOP_A
grain: one observation per finalized event-time 5-minute window
business_key: (source_system, window_start)
metric: processing_latency_ms
unit: milliseconds, non-negative integer
category: channel_code in {WEB, APP, POS}
reference_period: BASELINE / 2026-11-25
current_period: CURRENT / 2026-12-09
time_zone: UTC at storage; explicit business-zone conversion
eligible_subset: rows with valid latency AND valid channel
quantile_method: continuous linear interpolation, (n-1)*p
dispersion: STDDEV_SAMP; IQR=P75-P25; raw MAD
frequency_denominator: eligible rows in each period
publication: no auto-removal or auto-repair on drift alone
~~~

This is an **illustrative** contract. Real systems must attach `schema_version`, `metric_definition_version`, `rule_version`, `snapshot_id`, and an independent reference source.

### 3.1. Why is picking the right grain critical?

If each row represents a five-minute window, yet a new job switches to emitting one row **per transaction**, the latency distribution and channel frequencies no longer represent the same observation set.

If a window joins against multiple configuration records without preserving cardinality, each window can be multiplied 2–3x. Values stay valid, but histograms/shares become distorted.

**Preflight** should check uniqueness of `(source_system,window_start)` or the equivalent business key; if a window has multiple versions, resolve the final version by source sequence/version instead of hiding conflicts with `DISTINCT`.

### 3.2. Distinguishing *row-weighted* from *event-weighted*

In this example, each window contributes **one observation** to quantiles; each window's channel is also counted once. That is a **window-weighted distribution**.

If the goal is channel distribution **per transaction**, you must aggregate weighted by transaction counts or pull data at transaction grain. Counting a WEB window with 10,000 transactions equally with an APP window with 10 transactions does **not** describe transaction market share.

Never use a window-weighted metric to answer an event-weighted question without changing the measurement model.

### 3.3. Controlling time and cutoffs

- `event_time`: business timestamp of the observation.
- `ingested_at`: when the system received the record.
- `finalized_at`: when the window was closed with complete data.
- `baseline_cutoff`: only data known before this cutoff is used as a real-time reference.
- `evaluated_at` and `published_at`: evaluation and publication timestamps.

Explicitly document open windows, watermarks, and late-arrival policies. Comparing a **finalized** period against an **incomplete** period produces false drift.

## 4. Quantiles: measuring multiple regions of a distribution

### 4.1. Meaning of each quantile

For processing latency, commonly tracked quantiles are:

- **P10:** lower portion of the distribution; useful when monitoring abnormally fast/low groups.
- **P25:** lower quartile.
- **P50:** median.
- **P75:** upper quartile.
- **P90, P95, P99:** upper tail regions; used for latency SLOs and detecting tail regressions.
- **Min/Max:** extremes, highly sensitive to a single error.

A P95 of approximately 157.7 ms on a small sample **does not mean an actual observation equaled 157.7 ms**. It can result from **interpolation**.

### 4.2. Computation convention in this lesson

For \(n\) sorted values in ascending order \(x_{(1)},\ldots,x_{(n)}\), use linear interpolation like PostgreSQL's `percentile_cont`:

\[
h=(n-1)p,\qquad 0\le p\le1.
\]

Let \(j=\lfloor h\rfloor\), \(a=h-j\); using 0-based indexing:

\[
Q(p)=(1-a)x_{[j]}+a\,x_{[j+1]}.
\]

At boundary \(j=n-1\), take the last value. This convention must be **kept identical across SQL, Java, and dashboards**. `percentile_disc` or nearest-rank can return different values, especially for P95/P99 on small samples.

### 4.3. Hand calculation on the reference period

Sorted BASELINE set:

~~~text
90, 92, 94, 96, 98, 100, 102, 104, 106, 108
~~~

With \(n=10\):

- P10: \(h=0.9\) → \(90+0.9(92-90)=\mathbf{91.8}\).
- P25: \(h=2.25\) → \(94+0.25(96-94)=\mathbf{94.5}\).
- P50: \(h=4.5\) → \(98+0.5(100-98)=\mathbf{99}\).
- P75: \(h=6.75\) → \(102+0.75(104-102)=\mathbf{103.5}\).
- P90: \(h=8.1\) → \(106+0.1(108-106)=\mathbf{106.2}\).
- P95: \(h=8.55\) → \(106+0.55(108-106)=\mathbf{107.1}\).
- P99: \(h=8.91\) → \(106+0.91(108-106)=\mathbf{107.82}\).

### 4.4. Hand calculation on the current period

CURRENT set:

~~~text
90, 92, 94, 96, 98, 100, 102, 104, 106, 200
~~~

All first nine values remain unchanged. Therefore P10/P25/P50/P75 are **unchanged**.

- P90: \(106+0.1(200-106)=\mathbf{115.4}\).
- P95: \(106+0.55(200-106)=\mathbf{157.7}\).
- P99: \(106+0.91(200-106)=\mathbf{191.54}\).

Thus P50 stays **99 ms**, while P95 increases by **50.6 ms**, or about **47.25%** over the reference period.

**Correct conclusion:** the upper tail in the *illustrative sample* changed. **Unproven conclusion:** the whole system slowed down by 47.25%, because that is the P95 delta of n=10, not a shift in the center or proof of a source defect.

## 5. Dispersion: SD, IQR, and MAD provide different perspectives

### 5.1. Mean and sample standard deviation

For \(n\) observations:

\[
\bar{x}=\frac{\sum x_i}{n},\qquad
s=\sqrt{\frac{\sum(x_i-\bar{x})^2}{n-1}},\quad n\ge2.
\]

Example:

- BASELINE: mean = **99 ms**, sample SD ≈ **6.055 ms**.
- CURRENT: mean = **108.2 ms**, sample SD ≈ **32.666 ms**.

Sample standard deviation increases by roughly:

\[
\frac{32.666}{6.055}\approx5.395\text{x}.
\]

**Why?** The value 200 pulls both the mean and the sum of squared deviations. SD is useful for detecting overall variance changes, but reacts strongly to a single extreme point. Do not assume an SD increase means every window became noisier.

### 5.2. IQR (interquartile range)

\[
IQR=Q(0.75)-Q(0.25).
\]

In both periods:

\[
IQR=103.5-94.5=\mathbf{9\ ms}.
\]

IQR is **unchanged** because the middle 50% of data did not move, even though the right tail jumped from 108 to 200.

Concluding "IQR is stable so there is no drift" is wrong; you must monitor **multiple distributional characteristics**.

### 5.3. Median Absolute Deviation (MAD)

Both periods have median \(m=99\). Raw MAD:

\[
MAD_{raw}=\operatorname{median}(|x_i-m|)=\mathbf{5\ ms}
\]

for **both periods**. BASELINE deviations around 99 are:

~~~text
9, 7, 5, 3, 1, 1, 3, 5, 7, 9
~~~

CURRENT replaces the final deviation 9 with 101, yet the median of deviations remains 5.

In this lesson, MAD is the **raw median absolute deviation**, not multiplied by ~1.4826. Use explicit naming when implementing; do not confuse it with *mean absolute deviation*.

### 5.4. Reading all statistics together

| Statistic | BASELINE | CURRENT | Difference |
|---|---:|---:|---:|
| Eligible observations | 10 | 10 | 0 |
| Mean (ms) | 99.0 | 108.2 | +9.2 |
| Sample SD (ms) | 6.055 | 32.666 | +26.611 |
| P10 (ms) | 91.8 | 91.8 | 0 |
| P25 (ms) | 94.5 | 94.5 | 0 |
| P50 (ms) | 99.0 | 99.0 | 0 |
| P75 (ms) | 103.5 | 103.5 | 0 |
| P90 (ms) | 106.2 | 115.4 | +9.2 |
| P95 (ms) | 107.1 | 157.7 | +50.6 |
| P99 (ms) | 107.82 | 191.54 | +83.72 |
| IQR (ms) | 9.0 | 9.0 | 0 |
| MAD raw (ms) | 5.0 | 5.0 | 0 |

This is a classic pattern: **center and robust dispersion remain stable, while the upper tail shifted sharply**. Looking only at P50/IQR/MAD can miss tail issues; looking only at SD can overstate a change driven by few observations.

### 5.5. When baseline is 0 or median is near 0

Percentage change \((Q_{cur}-Q_{ref})/Q_{ref}\) is **undefined when \(Q_{ref}=0\)**. When the denominator is tiny, relative percentages can look huge even for negligible absolute differences.

Store **absolute differences in units**, relative ratios when the denominator is valid, and `UNDEFINED_BASELINE_ZERO` status otherwise. For low error rates or low latencies, tie thresholds to business meaning rather than percentages alone.

## 6. Value frequency: occurrence counts vs. shares

### 6.1. Example category histogram

Both periods have 10 eligible observations (one channel per row):

| Channel | BASELINE count | BASELINE share | CURRENT count | CURRENT share |
|---|---:|---:|---:|---:|
| WEB | 6 | 60% | 3 | 30% |
| APP | 3 | 30% | 4 | 40% |
| POS | 1 | 10% | 3 | 30% |
| **Total** | **10** | **100%** | **10** | **100%** |

WEB dropped **30 percentage points**, APP rose **10 points**, POS rose **20 points**. Having 10 rows in both periods makes comparison easy, but production datasets have differing `n`; use **shares** to compare distributions and **counts/coverage** to detect data loss.

### 6.2. Count, proportion, and denominator

For category \(c\):

\[
p_t(c)=\frac{n_t(c)}{N_t},\quad N_t>0.
\]

Here \(N_t\) is the **total contract-eligible records in period t**. If current has 100 WEB rows vs. baseline 60, yet current total volume is 10x larger, concluding "WEB share increased" would be completely wrong.

Publish:

- `category_count`: rows belonging to the category.
- `category_share`: share within the eligible set.
- `raw_missing_category_count`: raw rows missing category.
- `invalid_category_count`: values not in the approved catalog.
- `unknown_or_pending_count`: unverified rows, never treated as "no drift".

### 6.3. Numeric value and interval frequencies

Beyond channel, you can track **high-tail frequency**:

\[
\operatorname{HighLatencyRate}
=\frac{\#\{x>110\ \mathrm{ms}\}}{\#\{\text{eligible }x\}}.
\]

- BASELINE: 0/10 = **0%**.
- CURRENT: 1/10 = **10%** (the 200 value).

This is an illustrative **absolute threshold in units**, distinct from P95. You can split into fixed bins `<100`, `100–109`, `110–149`, `≥150` and compare histograms across periods.

If bin boundaries change each period, two histograms cannot be directly compared. Define **identical bins, canonicalization, and units**, and store their version.

### 6.4. Exact-value frequency requires caution

For continuous metrics with many distinct values, top-K exact values are unstable. Quantiles, fixed histograms, or density summaries are usually more informative.

For discrete data like `status_code`, `currency`, `channel_code`, and error codes, top-K and rare/new category rates can surface important changes.

## 7. Measuring frequency shifts with TVD and PSI

### 7.1. Total Variation Distance (TVD)

For two category distributions \(p(c)\), \(q(c)\) over the same category set \(C\):

\[
TVD(p,q)=\frac12\sum_{c\in C}|q(c)-p(c)|.
\]

For WEB, APP, POS:

\[
TVD=\frac12(|0.3-0.6|
+|0.4-0.3|
+|0.3-0.1|)
=\frac12(0.3+0.1+0.2)
=\mathbf{0.30}.
\]

TVD lies in **[0,1]**. A value of 0 means identical shares across the evaluated bins/categories; 1 means disjoint distributions. In this example, 0.30 represents a distribution gap shifting **30% of probability mass** across the defined category system.

**TVD=0.30 is not a 30% error probability**, nor a statistical significance test result. With 10 rows per period, sampling uncertainty is high.

### 7.2. Population Stability Index (PSI)

Another common metric for monitoring drift over **fixed bins**:

\[
PSI(p,q)=\sum_{c\in C}
(q_c-p_c)\ln\left(\frac{q_c}{p_c}\right).
\]

With all three channels having positive shares:

\[
PSI=
(0.3-0.6)\ln(0.3/0.6)
+(0.4-0.3)\ln(0.4/0.3)
+(0.3-0.1)\ln(0.3/0.1)
\approx\mathbf{0.4564}.
\]

PSI thresholds commonly cited online are only **context-dependent rules of thumb**, not universal statistical standards. This value on n=10/10 solely illustrates the formula.

### 7.3. When a category has zero share

If baseline lacks `NEW_CHANNEL` while current has it, \(\ln(q/p)\) is **undefined** at \(p=0\). Never replace 0 with an arbitrary epsilon and compare PSI against old thresholds.

Proper approaches:

1. Raise a dedicated `NEW_CATEGORY_DETECTED` flag.
2. If using PSI, define **smoothing** upfront with a consistent constant, category universe, policy, and version.
3. Store **raw counts** as well so you can tell whether a new category has 1 row or is widespread.
4. Bound top-K and `OTHER` grouping using a **fixed reference taxonomy**, rather than redefining OTHER every period.
5. Never delete a new category simply to prevent division by zero in the logarithm.

TVD can be computed even when one or more categories have 0 share, provided **both distributions have positive denominators** and share the same category universe. That is a practical advantage.

### 7.4. PSI and TVD do not replace coverage checks

If a source stops sending WEB records, APP/POS shares will rise. The distribution drifts, yet the cause may be **missing data** rather than changing customer behavior.

Therefore, TVD/PSI results must sit alongside **expected manifests**, completeness by category/source, and counts of invalid or late records.

## 8. End-to-end dataset: 24 raw rows, 20 eligible rows

We use source `SHOP_A`, metric latency in ms, and channel in `{WEB, APP, POS}`. BASELINE and CURRENT correspond to **2026-11-25** and **2026-12-09** (UTC), each row being a five-minute window.

### 8.1. Ten eligible observations per period

| raw_id | Period | latency_ms | channel |
|---|---|---:|---|
| B01 | BASELINE | 90 | WEB |
| B02 | BASELINE | 92 | WEB |
| B03 | BASELINE | 94 | WEB |
| B04 | BASELINE | 96 | WEB |
| B05 | BASELINE | 98 | WEB |
| B06 | BASELINE | 100 | WEB |
| B07 | BASELINE | 102 | APP |
| B08 | BASELINE | 104 | APP |
| B09 | BASELINE | 106 | APP |
| B10 | BASELINE | 108 | POS |
| C01 | CURRENT | 90 | WEB |
| C02 | CURRENT | 92 | WEB |
| C03 | CURRENT | 94 | WEB |
| C04 | CURRENT | 96 | APP |
| C05 | CURRENT | 98 | APP |
| C06 | CURRENT | 100 | APP |
| C07 | CURRENT | 102 | APP |
| C08 | CURRENT | 104 | POS |
| C09 | CURRENT | 106 | POS |
| C10 | CURRENT | 200 | POS |

### 8.2. Four ineligible raw rows

| raw_id | Period | latency_raw | channel_raw | Priority error code |
|---|---|---|---|---|
| B11 | BASELINE | NULL | WEB | `MISSING_LATENCY` |
| C11 | CURRENT | `"N/A"` | APP | `INVALID_LATENCY_FORMAT` |
| C12 | CURRENT | `"-5"` | POS | `INVALID_NEGATIVE_LATENCY` |
| C13 | CURRENT | `"110"` | NULL | `MISSING_CHANNEL` |

The illustrative contract requires **both valid latency and valid channel** to enter the **complete-case set used jointly for numeric and categorical metrics**. Thus B11 and C11–C13 remain in the audit table, **excluded** from the primary distribution calculation.

**Important limitation:** C13 has valid latency 110 ms but a missing channel. For **univariate** latency analysis, C13 could be included in the numeric sample under a different policy, changing current quantiles. This lesson locks the complete-case set so both methods use the same 10 rows; in production, measure **per-field coverage** and analyze *selection bias* instead of blindly dropping rows missing channel from latency metrics.

### 8.3. Row conservation and coverage

| Period | Raw rows | Eligible for both fields | Ineligible | Eligible/raw ratio |
|---|---:|---:|---:|---:|
| BASELINE | 11 | 10 | 1 | 90.91% |
| CURRENT | 13 | 10 | 3 | 76.92% |
| **Total** | **24** | **20** | **4** | **83.33%** |

\[
24=20+1+1+1+1.
\]

The four invalid rows have distinct reasons: 1 missing latency, 1 bad latency format, 1 negative latency, 1 missing channel.

**An independent quality signal:** complete-case coverage dropped in current vs. baseline. Even though both eligible sets have n=10, you must not conclude completeness is unchanged.

### 8.4. Why these two datasets are instructive

- One extreme point in current raises **P95, P99, and SD** noticeably while P50/IQR/MAD stay flat.
- Channel structure shifts from **WEB 60%/APP 30%/POS 10%** to **WEB 30%/APP 40%/POS 30%**.
- Raw/current has more errors, showing drift evaluation must pair with validity/completeness.
- One valid latency value is excluded from complete-case because channel is missing, reminding us **denominators are design decisions**.
- Sample size is tiny; used strictly to **illustrate calculations**, not to infer statistically significant drift or real defects.

## 9. PostgreSQL: creating tables and raw data

The example uses **PostgreSQL** temp tables so it runs in a single session. In production, raw records should be immutable with source offsets/batches, schema versions, and retention policies.

~~~sql
CREATE TEMP TABLE dq_drift_raw (
    raw_id TEXT PRIMARY KEY,
    period_name TEXT NOT NULL CHECK (
        period_name IN ('BASELINE', 'CURRENT')
    ),
    source_system TEXT NOT NULL,
    window_start TIMESTAMPTZ NOT NULL,
    latency_raw TEXT,
    channel_raw TEXT,
    UNIQUE (source_system, window_start)
);

INSERT INTO dq_drift_raw
  (raw_id, period_name, source_system, window_start,
   latency_raw, channel_raw)
VALUES
 ('B01','BASELINE','SHOP_A','2026-11-25 09:00+00','90','WEB'),
 ('B02','BASELINE','SHOP_A','2026-11-25 09:05+00','92','WEB'),
 ('B03','BASELINE','SHOP_A','2026-11-25 09:10+00','94','WEB'),
 ('B04','BASELINE','SHOP_A','2026-11-25 09:15+00','96','WEB'),
 ('B05','BASELINE','SHOP_A','2026-11-25 09:20+00','98','WEB'),
 ('B06','BASELINE','SHOP_A','2026-11-25 09:25+00','100','WEB'),
 ('B07','BASELINE','SHOP_A','2026-11-25 09:30+00','102','APP'),
 ('B08','BASELINE','SHOP_A','2026-11-25 09:35+00','104','APP'),
 ('B09','BASELINE','SHOP_A','2026-11-25 09:40+00','106','APP'),
 ('B10','BASELINE','SHOP_A','2026-11-25 09:45+00','108','POS'),
 ('B11','BASELINE','SHOP_A','2026-11-25 09:50+00',NULL,'WEB'),
 ('C01','CURRENT','SHOP_A','2026-12-09 09:00+00','90','WEB'),
 ('C02','CURRENT','SHOP_A','2026-12-09 09:05+00','92','WEB'),
 ('C03','CURRENT','SHOP_A','2026-12-09 09:10+00','94','WEB'),
 ('C04','CURRENT','SHOP_A','2026-12-09 09:15+00','96','APP'),
 ('C05','CURRENT','SHOP_A','2026-12-09 09:20+00','98','APP'),
 ('C06','CURRENT','SHOP_A','2026-12-09 09:25+00','100','APP'),
 ('C07','CURRENT','SHOP_A','2026-12-09 09:30+00','102','APP'),
 ('C08','CURRENT','SHOP_A','2026-12-09 09:35+00','104','POS'),
 ('C09','CURRENT','SHOP_A','2026-12-09 09:40+00','106','POS'),
 ('C10','CURRENT','SHOP_A','2026-12-09 09:45+00','200','POS'),
 ('C11','CURRENT','SHOP_A','2026-12-09 09:50+00','N/A','APP'),
 ('C12','CURRENT','SHOP_A','2026-12-09 09:55+00','-5','POS'),
 ('C13','CURRENT','SHOP_A','2026-12-09 10:00+00','110',NULL);
~~~

### 9.1. Raw data must not be lost when handling duplicates

The `UNIQUE(source_system, window_start)` constraint protects grain **in this snapshot**. In real ingestion, log all delivery attempts or keep an immutable raw log, then distinguish **identical retries, valid revisions, and conflicting payloads**. Never silently reject duplicate data and report the entire source as "problem-free".

### 9.2. Profiling raw inputs before type casting

~~~sql
SELECT
    period_name,
    COUNT(*) AS raw_rows,
    COUNT(*) FILTER (
        WHERE latency_raw IS NULL
           OR BTRIM(latency_raw) = ''
    ) AS raw_missing_latency,
    COUNT(*) FILTER (
        WHERE channel_raw IS NULL
           OR BTRIM(channel_raw) = ''
    ) AS raw_missing_channel,
    COUNT(*) FILTER (
        WHERE latency_raw IS NOT NULL
          AND BTRIM(latency_raw) = 'N/A'
    ) AS literal_na_latency
FROM dq_drift_raw
GROUP BY period_name
ORDER BY period_name;
~~~

BASELINE has `raw_missing_latency = 1`; CURRENT has `raw_missing_channel = 1` and `literal_na_latency = 1`. Negative numbers are classified separately in the domain step; never mix them with NULLs.

## 10. PostgreSQL: validate safely before computing distributions

### 10.1. Why validate before CAST?

Running `latency_raw::integer` over raw data fails on `"N/A"`. Using `COALESCE(latency_raw, '0')` creates fake 0 ms latencies. Taking absolute value of negative latencies turns a **domain error** into an ordinary-looking value.

The illustrative contract accepts **1–9 ASCII digits** for non-negative latency. `0` is valid; `-5` is invalid. The 9-digit limit is an illustrative parse guardrail ensuring numbers fit within `integer`.

### 10.2. Creating a validation result view

~~~sql
CREATE TEMP VIEW dq_drift_validated AS
WITH surface AS (
    SELECT
        raw_id,
        period_name,
        source_system,
        window_start,
        NULLIF(BTRIM(latency_raw), '') AS latency_text,
        UPPER(NULLIF(BTRIM(channel_raw), ''))
            AS channel_code
    FROM dq_drift_raw
),
shape_checks AS (
    SELECT
        s.*,
        COALESCE(
            latency_text ~ '^[0-9]{1,9}$',
            FALSE
        ) AS latency_shape_ok
    FROM surface AS s
)
SELECT
    raw_id,
    period_name,
    source_system,
    window_start,
    latency_text,
    channel_code,
    CASE
      WHEN latency_shape_ok THEN latency_text::integer
    END AS latency_ms,
    CASE
      WHEN latency_text IS NULL
        THEN 'MISSING_LATENCY'
      WHEN latency_text ~ '^-[0-9]+$'
        THEN 'INVALID_NEGATIVE_LATENCY'
      WHEN NOT latency_shape_ok
        THEN 'INVALID_LATENCY_FORMAT'
      WHEN channel_code IS NULL
        THEN 'MISSING_CHANNEL'
      WHEN channel_code NOT IN ('WEB','APP','POS')
        THEN 'INVALID_CHANNEL'
      ELSE 'ELIGIBLE'
    END AS validation_status
FROM shape_checks;
~~~

Characteristics:

- `latency_ms` is cast only when the regex matches.
- `channel_code` normalizes ASCII codes to uppercase per contract.
- A row missing channel but having valid latency (C13) still retains `latency_ms=110` for profiling, yet is not `ELIGIBLE` for the complete-case set.
- Raw data is never deleted and channels are never backfilled automatically.
- The view records the **first reason** per priority order; production can record **all per-rule violations** separately.

### 10.3. Row conservation by period

~~~sql
SELECT
    period_name,
    COUNT(*) AS raw_rows,
    COUNT(*) FILTER (
        WHERE validation_status = 'ELIGIBLE'
    ) AS eligible_rows,
    COUNT(*) FILTER (
        WHERE validation_status = 'MISSING_LATENCY'
    ) AS missing_latency_rows,
    COUNT(*) FILTER (
        WHERE validation_status = 'INVALID_LATENCY_FORMAT'
    ) AS invalid_format_rows,
    COUNT(*) FILTER (
        WHERE validation_status = 'INVALID_NEGATIVE_LATENCY'
    ) AS negative_latency_rows,
    COUNT(*) FILTER (
        WHERE validation_status = 'MISSING_CHANNEL'
    ) AS missing_channel_rows
FROM dq_drift_validated
GROUP BY period_name
ORDER BY period_name;
~~~

BASELINE: raw = **11**, eligible = **10**, missing_latency = **1**. CURRENT: raw = **13**, eligible = **10**, invalid_format = **1**, negative_latency = **1**, missing_channel = **1**.

Total check:

\[
N_{raw}=N_{eligible}+N_{missing}+N_{invalid}
\]

holds only when **each raw row has a single final status**. If failures are stored per rule, a row can be counted multiple times in rule-violation reports; use `COUNT(DISTINCT raw_id)` for failing rows.

### 10.4. Do not confuse 20 complete-case rows with 21 valid latencies

On a **per-field** basis, there are **21 valid latency rows** (10 BASELINE, 11 CURRENT) and **23 valid channel rows** (11 BASELINE, 12 CURRENT). Yet only **20 rows** have **both**.

**This denominator distinction matters.** A univariate latency metric can use 21 rows; this lesson intentionally uses the 20 complete-case rows so both analyses align. Dashboards should store all three denominators and investigate whether missingness depends on latency or channel.

## 11. PostgreSQL: quantiles, mean, SD, IQR, and MAD

### 11.1. Reusable numeric profiling view

~~~sql
CREATE TEMP VIEW dq_drift_numeric_profile AS
WITH eligible AS (
    SELECT
        period_name,
        source_system,
        latency_ms::double precision AS x
    FROM dq_drift_validated
    WHERE validation_status = 'ELIGIBLE'
),
percentiles AS (
    SELECT
        period_name,
        source_system,
        COUNT(*) AS n,
        AVG(x) AS mean_ms,
        STDDEV_SAMP(x) AS sample_sd_ms,
        percentile_cont(0.10) WITHIN GROUP (
            ORDER BY x
        ) AS p10,
        percentile_cont(0.25) WITHIN GROUP (
            ORDER BY x
        ) AS p25,
        percentile_cont(0.50) WITHIN GROUP (
            ORDER BY x
        ) AS p50,
        percentile_cont(0.75) WITHIN GROUP (
            ORDER BY x
        ) AS p75,
        percentile_cont(0.90) WITHIN GROUP (
            ORDER BY x
        ) AS p90,
        percentile_cont(0.95) WITHIN GROUP (
            ORDER BY x
        ) AS p95,
        percentile_cont(0.99) WITHIN GROUP (
            ORDER BY x
        ) AS p99
    FROM eligible
    GROUP BY period_name, source_system
),
deviations AS (
    SELECT
        e.period_name,
        e.source_system,
        ABS(e.x - p.p50) AS abs_deviation
    FROM eligible AS e
    JOIN percentiles AS p
      ON p.period_name = e.period_name
     AND p.source_system = e.source_system
),
mad_by_period AS (
    SELECT
        period_name,
        source_system,
        percentile_cont(0.50) WITHIN GROUP (
            ORDER BY abs_deviation
        ) AS mad_raw
    FROM deviations
    GROUP BY period_name, source_system
)
SELECT
    p.period_name,
    p.source_system,
    p.n,
    p.mean_ms,
    p.sample_sd_ms,
    p.p10, p.p25, p.p50, p.p75,
    p.p90, p.p95, p.p99,
    (p.p75 - p.p25) AS iqr,
    m.mad_raw
FROM percentiles AS p
JOIN mad_by_period AS m
  ON m.period_name = p.period_name
 AND m.source_system = p.source_system;
~~~

The first step computes `percentile_cont`; the next step computes absolute deviations and **takes the median a second time** for MAD. Do not confuse MAD with `AVG(ABS(x-AVG(x)))`.

### 11.2. Viewing results

~~~sql
SELECT
    period_name, n,
    ROUND(mean_ms::numeric, 3) AS mean_ms,
    ROUND(sample_sd_ms::numeric, 3) AS sample_sd_ms,
    ROUND(p10::numeric, 2) AS p10,
    ROUND(p50::numeric, 2) AS p50,
    ROUND(p90::numeric, 2) AS p90,
    ROUND(p95::numeric, 2) AS p95,
    ROUND(p99::numeric, 2) AS p99,
    ROUND(iqr::numeric, 2) AS iqr,
    ROUND(mad_raw::numeric, 2) AS mad_raw
FROM dq_drift_numeric_profile
ORDER BY period_name;
~~~

Results match the table in Section 5: BASELINE mean **99**, sample SD **6.055**, P95 **107.1**; CURRENT mean **108.2**, SD **32.666**, P95 **157.7**. Both have P50 **99**, IQR **9**, and MAD raw **5**.

### 11.3. Comparing deltas and guarding against zero baseline

~~~sql
SELECT
    c.source_system,
    b.n AS baseline_n,
    c.n AS current_n,
    ROUND((c.p50 - b.p50)::numeric, 2)
        AS p50_delta_ms,
    ROUND((c.p90 - b.p90)::numeric, 2)
        AS p90_delta_ms,
    ROUND((c.p95 - b.p95)::numeric, 2)
        AS p95_delta_ms,
    ROUND(
      (100.0 * (c.p95 - b.p95)
        / NULLIF(b.p95, 0))::numeric, 2
    ) AS p95_delta_pct,
    ROUND((c.sample_sd_ms - b.sample_sd_ms)::numeric, 3)
        AS sd_delta_ms,
    ROUND((c.iqr - b.iqr)::numeric, 2)
        AS iqr_delta_ms
FROM dq_drift_numeric_profile AS b
JOIN dq_drift_numeric_profile AS c
  ON c.source_system = b.source_system
WHERE b.period_name = 'BASELINE'
  AND c.period_name = 'CURRENT';
~~~

Expected result:

~~~text
baseline_n     = 10
current_n      = 10
p50_delta_ms   = 0.00
p90_delta_ms   = 9.20
p95_delta_ms   = 50.60
p95_delta_pct  = 47.25
sd_delta_ms    ≈ 26.611
iqr_delta_ms   = 0.00
~~~

When either period has zero eligible values, start from the expected period set, `LEFT JOIN`, and return `NO_EVALUABLE_DATA`. The `INNER JOIN` here only illustrates two periods that **both have** data; it is unsuitable for detecting a vanished period.

### 11.4. Quantile estimation needs a sample-size guardrail

P95 on **10** samples is heavily influenced by the largest value because the interpolation position lies between the 9th and 10th points. Production should:

- Set `minimum_sample_size` based on metric volatility and desired confidence.
- Track **uncertainty intervals** via bootstrap where appropriate, or backtest against history.
- Keep the percentile method identical across environments.
- Never equate a 50.6 ms shift on n=10 with a proven statistical regression.

## 12. PostgreSQL: histograms and category frequencies

### 12.1. Counting frequency and proportion per period

~~~sql
WITH eligible AS (
    SELECT period_name, channel_code
    FROM dq_drift_validated
    WHERE validation_status = 'ELIGIBLE'
),
period_totals AS (
    SELECT period_name, COUNT(*) AS total_rows
    FROM eligible
    GROUP BY period_name
),
categories(channel_code) AS (
    VALUES ('WEB'), ('APP'), ('POS')
),
periods(period_name) AS (
    VALUES ('BASELINE'), ('CURRENT')
),
observed AS (
    SELECT
        period_name, channel_code, COUNT(*) AS n
    FROM eligible
    GROUP BY period_name, channel_code
)
SELECT
    p.period_name,
    c.channel_code,
    COALESCE(o.n, 0) AS frequency,
    ROUND(
      (100.0 * COALESCE(o.n,0)
       / NULLIF(t.total_rows,0))::numeric, 2
    ) AS share_percent
FROM periods AS p
CROSS JOIN categories AS c
LEFT JOIN period_totals AS t
  ON t.period_name = p.period_name
LEFT JOIN observed AS o
  ON o.period_name = p.period_name
 AND o.channel_code = c.channel_code
ORDER BY p.period_name, c.channel_code;
~~~

Expected:

~~~text
BASELINE APP 3 30.00
BASELINE POS 1 10.00
BASELINE WEB 6 60.00
CURRENT  APP 4 40.00
CURRENT  POS 3 30.00
CURRENT  WEB 3 30.00
~~~

Because the query starts from **periods × canonical categories**, any category absent in one period still returns **0** when the period has a valid denominator, instead of vanishing from the dashboard.

### 12.2. Fixed numeric-bin histogram

~~~sql
WITH binned AS (
    SELECT
        period_name,
        CASE
          WHEN latency_ms < 100 THEN '01_UNDER_100'
          WHEN latency_ms < 110 THEN '02_100_TO_109'
          WHEN latency_ms < 150 THEN '03_110_TO_149'
          ELSE '04_150_OR_MORE'
        END AS latency_bin
    FROM dq_drift_validated
    WHERE validation_status = 'ELIGIBLE'
)
SELECT
    period_name,
    latency_bin,
    COUNT(*) AS observations
FROM binned
GROUP BY period_name, latency_bin
ORDER BY period_name, latency_bin;
~~~

Data:

| Bin | BASELINE | CURRENT |
|---|---:|---:|
| Under 100 ms | 5 | 5 |
| 100–109 ms | 5 | 4 |
| 110–149 ms | 0 | 0 |
| 150 ms or more | 0 | 1 |

The query above returns only bins with rows. If a chart must **show empty bins as well**, declare a fixed list of bins, `CROSS JOIN` with periods, and `LEFT JOIN` the counts.

### 12.3. Monitoring a unit-based business threshold

~~~sql
SELECT
    period_name,
    COUNT(*) AS n,
    COUNT(*) FILTER (
      WHERE latency_ms > 110
    ) AS above_110_ms,
    ROUND(
      100.0 * COUNT(*) FILTER (
        WHERE latency_ms > 110
      ) / NULLIF(COUNT(*),0), 2
    ) AS above_110_pct
FROM dq_drift_validated
WHERE validation_status = 'ELIGIBLE'
GROUP BY period_name
ORDER BY period_name;
~~~

BASELINE **0%**, CURRENT **10%**. This is the share of points exceeding the threshold, not the share of customers, because the lesson grain is a **window**.

## 13. PostgreSQL: TVD and PSI on sales channels

### 13.1. TVD handling single-period categories

~~~sql
WITH eligible AS (
    SELECT period_name, channel_code
    FROM dq_drift_validated
    WHERE validation_status = 'ELIGIBLE'
),
baseline_hist AS (
    SELECT channel_code, COUNT(*)::numeric AS n
    FROM eligible
    WHERE period_name = 'BASELINE'
    GROUP BY channel_code
),
current_hist AS (
    SELECT channel_code, COUNT(*)::numeric AS n
    FROM eligible
    WHERE period_name = 'CURRENT'
    GROUP BY channel_code
),
category_universe AS (
    SELECT channel_code FROM baseline_hist
    UNION
    SELECT channel_code FROM current_hist
),
totals AS (
    SELECT
      (SELECT COUNT(*)::numeric FROM eligible
       WHERE period_name = 'BASELINE') AS baseline_n,
      (SELECT COUNT(*)::numeric FROM eligible
       WHERE period_name = 'CURRENT') AS current_n
),
shares AS (
    SELECT
        u.channel_code,
        COALESCE(b.n,0) /
          NULLIF(t.baseline_n,0) AS p_baseline,
        COALESCE(c.n,0) /
          NULLIF(t.current_n,0) AS p_current
    FROM category_universe AS u
    LEFT JOIN baseline_hist AS b USING (channel_code)
    LEFT JOIN current_hist AS c USING (channel_code)
    CROSS JOIN totals AS t
)
SELECT
    ROUND(
      (0.5 * SUM(ABS(p_current - p_baseline)))::numeric,
      4
    ) AS tvd
FROM shares;
~~~

Expected **TVD = 0.3000**. The query takes the union of categories across both periods so new categories are not omitted. However, if a period has **0 ELIGIBLE rows**, return **UNKNOWN/NO_DATA**, never interpreting NULL as TVD=0.

Distinguish a **category newly appearing in the distribution yet already in the valid catalog** (e.g., POS was approved, just had 0 share in baseline) from an **unapproved category code**. The latter is caught by `INVALID_CHANNEL` during validation and must appear on a separate quality dashboard rather than silently entering the eligible set under the old taxonomy.

### 13.2. Computing PSI when all categories have positive share

Reusing CTE `shares` from Section 13.1, replace the final SELECT with:

~~~sql
SELECT
    CASE
      WHEN COUNT(*) FILTER (
        WHERE p_baseline IS NULL OR p_current IS NULL
           OR p_baseline <= 0 OR p_current <= 0
      ) > 0
        THEN NULL
      ELSE ROUND(
        SUM(
          (p_current - p_baseline)
            * LN(
                NULLIF(p_current, 0)
                / NULLIF(p_baseline, 0)
              )
        )::numeric, 4
      )
    END AS psi
FROM shares;
~~~

Across the lesson's three channels, every share is positive; the result is **PSI ≈0.4564**. This statement is a **replacement SELECT fragment** reusing the previously defined CTEs, not a standalone query.

For zero categories, the policy above intentionally returns **NULL** and requires versioned handling/smoothing. Never turn `COALESCE(PSI,NULL)` into 0 and claim no drift.

Placing `NULLIF` **inside the division and logarithm** is deliberate: PostgreSQL may evaluate aggregate arguments before selecting the outer `CASE` branch. Never rely solely on `WHEN` guards while leaving an unprotected `LN(0)` or division by zero inside `SUM`.

**Limitations:** PSI is sensitive to bin/smoothing choices, and TVD ignores the ordering of numeric bins. When measuring "how far the tail shifted in ms", measure quantile deltas or a unit-aware distance such as Wasserstein directly with validated methods.

## 14. Java 17: computing quantiles, dispersion, and category TVD

The Java example runs over the same 24 raw rows. It checks grain and input state, then applies **linear interpolation matching `percentile_cont`**, sample standard deviation matching `STDDEV_SAMP`, and histograms over the same complete-case set.

### 14.1. Complete program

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
import java.util.TreeMap;
import java.util.TreeSet;
import java.util.regex.Pattern;

public final class DistributionDriftMonitor {
    static final Pattern NONNEGATIVE =
        Pattern.compile("[0-9]{1,9}");
    static final List<String> PERIODS =
        List.of("BASELINE", "CURRENT");
    static final Set<String> CHANNELS =
        Set.of("WEB", "APP", "POS");

    record WindowKey(String source, Instant windowStart) {}

    record Raw(
        String rawId,
        String period,
        String source,
        Instant windowStart,
        String latencyRaw,
        String channelRaw
    ) {}

    record Evaluated(
        Raw raw,
        Integer latencyMs,
        String channelCode,
        String status
    ) {}

    record NumericProfile(
        int n,
        double mean,
        double sampleSd,
        double p10,
        double p25,
        double p50,
        double p75,
        double p90,
        double p95,
        double p99,
        double iqr,
        double madRaw
    ) {}

    static Instant time(String period, String hhmm) {
        String date = switch (period) {
            case "BASELINE" -> "2026-11-25";
            case "CURRENT" -> "2026-12-09";
            default -> throw new IllegalArgumentException(
                "Unsupported period: " + period);
        };
        return Instant.parse(date + "T" + hhmm + ":00Z");
    }

    static Raw row(
        String id, String period, String hhmm,
        String latency, String channel
    ) {
        return new Raw(
            id, period, "SHOP_A",
            time(period, hhmm), latency, channel
        );
    }

    // Equivalent to trimming only outer ASCII spaces in the
    // PostgreSQL exercise; not arbitrary Unicode changes.
    static String normalized(String raw) {
        if (raw == null) return null;
        int left = 0;
        int right = raw.length();
        while (left < right && raw.charAt(left) == ' ') {
            left++;
        }
        while (right > left && raw.charAt(right - 1) == ' ') {
            right--;
        }
        return left == right ? null
                             : raw.substring(left, right);
    }

    static Evaluated evaluate(Raw raw) {
        String latency = normalized(raw.latencyRaw());
        String channel = normalized(raw.channelRaw());
        if (channel != null) {
            channel = channel.toUpperCase(Locale.ROOT);
        }

        boolean latencyShapeOK = latency != null
            && NONNEGATIVE.matcher(latency).matches();
        Integer latencyMs = latencyShapeOK
            ? Integer.valueOf(latency) : null;

        String status;
        if (latency == null) {
            status = "MISSING_LATENCY";
        } else if (latency.matches("-[0-9]+")) {
            status = "INVALID_NEGATIVE_LATENCY";
        } else if (!latencyShapeOK) {
            status = "INVALID_LATENCY_FORMAT";
        } else if (channel == null) {
            status = "MISSING_CHANNEL";
        } else if (!CHANNELS.contains(channel)) {
            status = "INVALID_CHANNEL";
        } else {
            status = "ELIGIBLE";
        }
        return new Evaluated(
            raw, latencyMs, channel, status
        );
    }

    static double quantile(
        List<Double> values, double p
    ) {
        if (values.isEmpty() || p < 0 || p > 1) {
            return Double.NaN;
        }
        List<Double> sorted = new ArrayList<>(values);
        sorted.sort(Comparator.naturalOrder());
        double h = (sorted.size() - 1) * p;
        int lower = (int) Math.floor(h);
        int upper = Math.min(lower + 1, sorted.size() - 1);
        double fraction = h - lower;
        return sorted.get(lower)
            + fraction * (sorted.get(upper)
                        - sorted.get(lower));
    }

    static NumericProfile numericProfile(
        List<Evaluated> eligible
    ) {
        List<Double> x = eligible.stream()
            .map(v -> v.latencyMs().doubleValue())
            .toList();
        int n = x.size();
        if (n < 2) {
            throw new IllegalArgumentException(
                "Need >= 2 valid observations for sample SD");
        }

        double mean = x.stream()
            .mapToDouble(Double::doubleValue)
            .average().orElseThrow();
        double sumSquared = 0;
        for (double value : x) {
            double diff = value - mean;
            sumSquared += diff * diff;
        }
        double sampleSd = Math.sqrt(sumSquared / (n - 1));

        double median = quantile(x, 0.5);
        List<Double> deviations = new ArrayList<>();
        for (double value : x) {
            deviations.add(Math.abs(value - median));
        }
        double madRaw = quantile(deviations, 0.5);
        double p25 = quantile(x, 0.25);
        double p75 = quantile(x, 0.75);

        return new NumericProfile(
            n, mean, sampleSd,
            quantile(x,0.10), p25, median, p75,
            quantile(x,0.90), quantile(x,0.95),
            quantile(x,0.99), p75-p25, madRaw
        );
    }

    static Map<String, Integer> histogram(
        List<Evaluated> eligible
    ) {
        Map<String,Integer> result = new TreeMap<>();
        for (String channel : CHANNELS) {
            result.put(channel, 0);
        }
        for (Evaluated row : eligible) {
            result.merge(row.channelCode(), 1, Integer::sum);
        }
        return result;
    }

    static double tvd(
        Map<String,Integer> reference,
        Map<String,Integer> current
    ) {
        double nRef = reference.values().stream()
            .mapToInt(Integer::intValue).sum();
        double nCur = current.values().stream()
            .mapToInt(Integer::intValue).sum();
        if (nRef == 0 || nCur == 0) return Double.NaN;

        Set<String> all = new TreeSet<>();
        all.addAll(reference.keySet());
        all.addAll(current.keySet());

        double distance = 0;
        for (String category : all) {
            double p = reference.getOrDefault(category,0) / nRef;
            double q = current.getOrDefault(category,0) / nCur;
            distance += Math.abs(q - p);
        }
        return 0.5 * distance;
    }

    static double psiIfAllSharesPositive(
        Map<String,Integer> reference,
        Map<String,Integer> current
    ) {
        double nRef = reference.values().stream()
            .mapToInt(Integer::intValue).sum();
        double nCur = current.values().stream()
            .mapToInt(Integer::intValue).sum();
        if (nRef == 0 || nCur == 0) return Double.NaN;

        Set<String> all = new TreeSet<>();
        all.addAll(reference.keySet());
        all.addAll(current.keySet());
        double psi = 0;
        for (String category : all) {
            double p = reference.getOrDefault(category,0)/nRef;
            double q = current.getOrDefault(category,0)/nCur;
            if (!(p > 0) || !(q > 0)) {
                // New/disappeared category: smoothing policy required.
                return Double.NaN;
            }
            psi += (q-p) * Math.log(q/p);
        }
        return psi;
    }

    static List<Raw> example() {
        return List.of(
            row("B01","BASELINE","09:00","90","WEB"),
            row("B02","BASELINE","09:05","92","WEB"),
            row("B03","BASELINE","09:10","94","WEB"),
            row("B04","BASELINE","09:15","96","WEB"),
            row("B05","BASELINE","09:20","98","WEB"),
            row("B06","BASELINE","09:25","100","WEB"),
            row("B07","BASELINE","09:30","102","APP"),
            row("B08","BASELINE","09:35","104","APP"),
            row("B09","BASELINE","09:40","106","APP"),
            row("B10","BASELINE","09:45","108","POS"),
            row("B11","BASELINE","09:50",null,"WEB"),
            row("C01","CURRENT","09:00","90","WEB"),
            row("C02","CURRENT","09:05","92","WEB"),
            row("C03","CURRENT","09:10","94","WEB"),
            row("C04","CURRENT","09:15","96","APP"),
            row("C05","CURRENT","09:20","98","APP"),
            row("C06","CURRENT","09:25","100","APP"),
            row("C07","CURRENT","09:30","102","APP"),
            row("C08","CURRENT","09:35","104","POS"),
            row("C09","CURRENT","09:40","106","POS"),
            row("C10","CURRENT","09:45","200","POS"),
            row("C11","CURRENT","09:50","N/A","APP"),
            row("C12","CURRENT","09:55","-5","POS"),
            row("C13","CURRENT","10:00","110",null)
        );
    }

    public static void main(String[] args) {
        List<Raw> rows = example();
        Set<String> rawIds = new HashSet<>();
        Set<WindowKey> windowKeys = new HashSet<>();
        Map<String,List<Evaluated>> eligible =
            new HashMap<>();
        Map<String,Integer> statuses = new TreeMap<>();
        Map<String,Integer> rawByPeriod = new TreeMap<>();

        for (Raw raw : rows) {
            if (raw.rawId() == null
                || !rawIds.add(raw.rawId())) {
                throw new IllegalArgumentException(
                    "Missing or duplicate raw ID");
            }
            if (!windowKeys.add(new WindowKey(
                raw.source(), raw.windowStart()))) {
                throw new IllegalArgumentException(
                    "Duplicate business window");
            }

            rawByPeriod.merge(raw.period(), 1, Integer::sum);
            Evaluated e = evaluate(raw);
            statuses.merge(e.status(), 1, Integer::sum);
            if (e.status().equals("ELIGIBLE")) {
                eligible.computeIfAbsent(
                    raw.period(), ignored -> new ArrayList<>()
                ).add(e);
            } else {
                System.out.println(
                    raw.rawId() + " => " + e.status());
            }
        }

        System.out.println("raw=" + rows.size()
            + " statuses=" + statuses);
        Map<String,NumericProfile> profiles =
            new HashMap<>();
        Map<String,Map<String,Integer>> histograms =
            new HashMap<>();

        for (String period : PERIODS) {
            List<Evaluated> data =
                eligible.getOrDefault(period, List.of());
            if (data.size() < 10) {
                System.out.println(
                    period + " => INSUFFICIENT_SAMPLE");
                continue;
            }

            NumericProfile p = numericProfile(data);
            profiles.put(period, p);
            Map<String,Integer> h = histogram(data);
            histograms.put(period, h);

            System.out.printf(
                Locale.ROOT,
                "%s raw=%d eligible=%d mean=%.3f sd=%.3f"
                  + " p50=%.2f p90=%.2f p95=%.2f p99=%.2f"
                  + " iqr=%.2f mad_raw=%.2f%n",
                period, rawByPeriod.get(period), p.n(),
                p.mean(), p.sampleSd(), p.p50(), p.p90(),
                p.p95(), p.p99(), p.iqr(), p.madRaw()
            );
            System.out.println(
                period + " channel_counts=" + h);
        }

        if (profiles.size() == PERIODS.size()) {
            NumericProfile b = profiles.get("BASELINE");
            NumericProfile c = profiles.get("CURRENT");
            double p95Delta = c.p95() - b.p95();
            System.out.printf(
                Locale.ROOT,
                "p95_delta_ms=%.2f p50_delta_ms=%.2f%n",
                p95Delta, c.p50()-b.p50()
            );

            Map<String,Integer> h0 =
                histograms.get("BASELINE");
            Map<String,Integer> h1 =
                histograms.get("CURRENT");
            System.out.printf(
                Locale.ROOT, "tvd=%.4f psi=%.4f%n",
                tvd(h0,h1),
                psiIfAllSharesPositive(h0,h1)
            );
        }
    }
}
~~~

### 14.2. Main output

~~~text
B11 => MISSING_LATENCY
C11 => INVALID_LATENCY_FORMAT
C12 => INVALID_NEGATIVE_LATENCY
C13 => MISSING_CHANNEL

raw=24 statuses={ELIGIBLE=20, INVALID_LATENCY_FORMAT=1,
                INVALID_NEGATIVE_LATENCY=1,
                MISSING_CHANNEL=1, MISSING_LATENCY=1}

BASELINE raw=11 eligible=10 mean=99.000 sd=6.055
         p50=99.00 p90=106.20 p95=107.10 p99=107.82
         iqr=9.00 mad_raw=5.00
BASELINE channel_counts={APP=3, POS=1, WEB=6}

CURRENT raw=13 eligible=10 mean=108.200 sd=32.666
        p50=99.00 p90=115.40 p95=157.70 p99=191.54
        iqr=9.00 mad_raw=5.00
CURRENT channel_counts={APP=4, POS=3, WEB=3}

p95_delta_ms=50.60 p50_delta_ms=0.00
tvd=0.3000 psi=0.4564
~~~

Long output lines in the console may wrap differently from the block above; **values, counts, and statuses** are what must be verified.

### 14.3. Determinism between SQL and Java

Both examples use:

- The exact same 24 raw records and reason-code priority order.
- Leading/trailing ASCII space trimming and ASCII uppercase for channels.
- **Continuous linear interpolation** quantiles at position \((n-1)p\).
- `STDDEV_SAMP` with denominator \(n-1\).
- IQR = P75 − P25.
- Raw MAD around P50.
- Category denominator equal to `ELIGIBLE` row count per period.
- TVD equal to half the sum of absolute share differences across periods.
- PSI computed only when **every category in the union has positive share in both periods**.
- Both describe a cohort with n=10, yet **do not consider n=10 reliable enough for production**.

When adding decimal latencies, Unicode channels, multiple sources, different timezones, or approximate quantiles, update the specification and golden tests instead of assuming SQL and Java stay equivalent automatically.

### 14.4. Demo limitations

- One day per period, no seasonal matching.
- BASELINE and CURRENT periods chosen manually, without production watermarks.
- No independent raw manifest to detect **completely absent** windows.
- No accuracy check of latency metrics against source transaction logs.
- Complete-case subset may be biased if missing channels correlate with latency.
- Java holds data in RAM; large datasets require streaming/approximate statistics with documented error bounds and versions.
- Scores/deltas are not **statistical significance tests** and not evidence to modify data automatically.

## 15. Situations where drift results are misinterpreted

### 15.1. Too-small samples and unstable upper quantiles

P99 on n=10 is essentially an interpolation between the two largest points. Changing one point from 108 to 200 causes P99 to jump. That is **correct for the illustrative numbers**, yet does not stably represent the 99th percentile of the entire system.

Production needs to define:

- Minimum sample sizes for P90/P95/P99 per source characteristic.
- Uncertainty intervals or bootstrap validation where appropriate.
- False-positive backtesting across multiple comparable periods.
- Alerting `INSUFFICIENT_SAMPLE` when `n` is too low, never defaulting to `NO_DRIFT`.

### 15.2. Dropping missing/invalid causes selection bias

If rows with very high latency also frequently miss `channel`, complete-case filtering **drops the slowest group**, making P95 look artificially healthy. Therefore report:

- Latency valid-rate and channel valid-rate **per field**.
- Joint eligibility under complete-case.
- Missingness by source/segment/time.
- Separate distribution over latency-valid rows when the goal is latency drift.
- Differences between the two sets when volume allows.

In the example, C13 has latency 110 with NULL channel. Do not call C13 "bad latency"; it is simply **ineligible for the two-variable cohort**.

### 15.3. Seasonality and Simpson's paradox

Suppose every branch has stable latency, yet the current period collects more data from slower branches. Overall P95 rises due to **group composition** changing, not because individual branches slowed down.

Track concurrently:

- **Unconditional distribution:** distribution over the entire received set.
- **Stratified distribution:** by channel, branch, tenant, day/hour, and metric version.
- **Standardized/reweighted comparison:** when keeping group mix fixed; weights must be explicitly defined.

Do not conclude "the system slowed down" from the pooled distribution alone if composition shifted markedly.

### 15.4. Changing category normalization

If a source switches from `WEB` to `ONLINE` before the canonical catalog is updated, WEB share drops or a new category appears. This may be **schema/reference drift**, not user behavior change.

Record `mapping_version` and verify aliases. Never coerce unknown codes into WEB just to stabilize dashboards; that hides consistency and validity defects.

### 15.5. Mixing units

A newer producer version sends latency in **seconds** while an older version sends **milliseconds**. Values remain valid positive numbers; quantiles shift by ~1,000x. That is **semantic/unit drift**, not necessarily a performance regression.

Metric definitions, units, and parsers belong in the versioned contract. Values with wrong units should be tagged `INVALID_UNIT_VERSION` / quarantined until an approved conversion runs.

### 15.6. Late-arriving data

An unfinalized current window may lack high-latency transactions; P95 looks temporarily low and rises once data completes. Define:

- Cutoff, watermark, allowed lateness.
- `PROVISIONAL` vs. `FINAL` states.
- As-was-known results vs. restated/corrected results.
- Alert and correction propagation to downstream consumers.

Never compare a finalized baseline against a provisional current window as if both had equal observation completeness.

### 15.7. Zero inflation, MAD=0, and SD=0

If 80–95% of values are 0, median and MAD can both be 0; you cannot divide by MAD to compute a modified Z-score. Histograms/value frequencies and zero-rates become more informative than a single scalar score.

If SD=0, Z-scores are also undefined. Never add an arbitrary epsilon or flag every normal row; use domain/tolerance rules or an approved alternative model.

## 16. When are additional distribution metrics needed?

Quantiles, dispersion, and frequencies form the foundation; some problems require other tools:

| Method | Useful when | Does not solve by itself |
|---|---|---|
| **KS statistic** | Comparing two 1D numeric distributions via CDF | Seasonality, bias, dependency controls |
| **Wasserstein distance** | Needing unit-scaled shift along the value axis | Business defect thresholds |
| **Jensen–Shannon divergence** | Symmetrically comparing category/histogram distributions | Coverage and bin definitions |
| **Chi-square test** | Comparing category proportions when assumptions/scope hold | Low expected cell counts, independence |
| **PSI/TVD** | Tracking bin/category frequencies | Statistical significance or causality |
| **Change-point detection** | Sequential regime shifts in time series | Reliability depends on model and seasonality |
| **ADWIN/online drift detectors** | Streaming data needing shift detection | Determining whether a shift is valid or defective |
| **Multivariate monitoring** | Multiple attributes drifting jointly | Explainability, data requirements, and governance |

**Never switch measurement models just to turn a dashboard "green".** When using hypothesis tests, interpret p-values with respect to hypotheses, sample dependence, and multiple testing; a small p-value does not prove bad data.

For quality control, prioritize a **metric suite capable of explaining root cause and action**, rather than a single opaque drift score.

## 17. Dashboards, SLIs/SLOs, and publication gates

### 17.1. Metrics to monitor

| Metric | Grain/denominator | Meaning |
|---|---|---|
| `expected_windows` | Manifest/window calendar | How many windows are expected |
| `received_windows` | Unique received business windows | How many windows arrived |
| `raw_missing_latency_rate` | Raw rows | Missingness prior to transformation |
| `raw_missing_channel_rate` | Raw rows | Missing categories from source |
| `invalid_latency_count` | Raw rows | Format/domain errors |
| `joint_eligible_rate` | Raw rows | Share with both fields valid for joint comparison |
| `latency_valid_rate` | Raw rows | Share usable for univariate latency |
| `channel_valid_rate` | Raw rows | Share usable for channel distribution |
| `p50_latency_ms` | Cohort/version/window | Median latency |
| `p95_latency_ms` / `p99_latency_ms` | Cohort/version/window | Upper tail |
| `p95_delta_ms` | BASELINE vs CURRENT | Difference in units |
| `sample_sd_ms`, `iqr_ms`, `mad_raw_ms` | Cohort/window | Dispersion measures |
| `channel_share_by_value` | Channel × cohort | Frequencies/shares |
| `new_category_count` | Current categories vs reference | Categories unseen in baseline |
| `tvd_channel`, `psi_channel` | Two distributions with sufficient samples | Shift magnitude over taxonomy |
| `baseline_sample_count` | Baseline ID | Sample sufficiency |
| `drift_review_count` | Eligible rules | How many groups need investigation |
| `unscorable_cohort_count` | Expected groups | Cannot be scored due to missing data |
| `confirmed_issue_count` | Verified alerts | Measures actual defects |
| `drift_time_to_triage_p95` | Handled alerts | Detection/investigation timeliness |

Do not use individual `raw_id` or customer IDs as high-cardinality metric labels. Specific traces belong in an access-controlled exception store with appropriate retention.

### 17.2. Illustrative SLOs

Example policies pending data-owner approval:

- **100% of published windows** have metrics with valid units, non-negative values, valid business keys, and versions.
- **≥99.5% of mature expected windows** have final data on time; otherwise emit explicit status and alerts.
- **100% of drift-scored observations** carry baseline ID, n, cutoff, quantile method, metric version, and group key.
- **Never record drift as "0"** when a period lacks eligible data.
- **100% of HIGH alerts** have an owner and triage within SLA.
- **0 automatic deletions/replacements of outliers** based solely on quantiles or PSI without source evidence.

Thresholds are **illustrative**. P95 delta, TVD, or PSI thresholds require backtesting against volume, natural variability, seasonality, false-alert cost, and business impact.

### 17.3. Separating status layers

~~~text
DATA QUALITY:
  VALID / MISSING / INVALID / DUPLICATE / PENDING

DRIFT EVALUATION:
  SCORED / INSUFFICIENT_SAMPLE / NO_BASELINE /
  INCOMPATIBLE_SCHEMA / UNFINALIZED_WINDOW

DRIFT DECISION:
  REVIEW / IN_RANGE / UNKNOWN

INVESTIGATION:
  EXPECTED_BEHAVIOR_CHANGE / CONFIRMED_DATA_ERROR /
  SOURCE_OUTAGE / METRIC_DEFINITION_CHANGE / PENDING
~~~

An observation that is `VALID` while its cohort is `REVIEW` is not automatically defective. A cohort marked `UNKNOWN` due to a missing baseline must never be colored `IN_RANGE`.

### 17.4. Avoiding alert storms

When tracking P95, P99, SD, TVD, and PSI across thousands of cohorts, a single incident can trigger massive alert floods. You should:

- Group alerts by incident/source/metric/root cause.
- Alert separately on **data completeness** and **baseline health**.
- Prioritize by CDEs, impact magnitude, and affected entities.
- Apply cooldowns with policies that do not mask new shifts.
- Track false-positive rates and missed incidents from investigations.

## 18. Investigation workflow when distributions shift

Suppose current shows P95 up 50.6 ms and channel TVD = 0.30.

1. **Confirm scope:** same source, metric version, grain, unit, time window, and final status?
2. **Inspect raw counts:** BASELINE 11/10 eligible, CURRENT 13/10 eligible. Why did current have more invalid raw rows?
3. **Inspect manifests:** are entire windows missing, channels dropped, or partitions unloaded?
4. **Inspect schema/category mappings:** did WEB change alias to ONLINE? Were there new releases or defaults?
5. **Inspect pipeline:** retries, join fan-outs, duplicate windows, time parsing, timezones, filters, data contracts.
6. **Measure by cohort:** did P95 rise inside POS/APP, or only because channel shares changed?
7. **Reconcile real operations:** campaigns, transaction sources, system resources, batch processing, peak load.
8. **Classify root cause:** genuine business shift, upstream data error, incomplete ingestion, version mismatch, sample noise, or UNKNOWN.
9. **If an error is proven:** fix upstream/mapper, backfill idempotently, keep raw records and correction snapshots.
10. **Rerun distributions:** verify quantiles, dispersion, category histograms, coverage, and downstream KPIs.
11. **Store audit:** baseline ID, cutoff, sample counts, rule/metric versions, affected business windows, evidence, and decision.
12. **Monitor recurrence:** adjust metrics, runbooks, approved alert thresholds/segmentation, and regression tests.

### 18.1. Never alter distributions to look like the baseline

Wrong:

~~~sql
-- Illustrates what NOT to do prior to investigation.
-- Never use this to alter real data:
-- UPDATE dq_drift_raw
-- SET latency_raw = '108'
-- WHERE raw_id = 'C10';
~~~

The value 200 may be genuine latency. Changing it to 108 just to lower P95 breaks **accuracy** and destroys evidence. If source logs prove a unit multiplication or duplicate occurred, issue a reasoned correction event and reconcile downstream.

### 18.2. Sample exception record

~~~text
rule_id: DQ-DISTRIBUTION-DRIFT-003
rule_version: v1
metric: processing_latency_ms
unit: ms
grain: source_system x five_minute_window
source_system: SHOP_A
reference_snapshot: BASELINE_2026-11-25
current_snapshot: CURRENT_2026-12-09
eligibility_definition: VALID_LATENCY_AND_CHANNEL
baseline_eligible_n: 10
current_eligible_n: 10
baseline_p50_ms: 99
current_p50_ms: 99
baseline_p95_ms: 107.1
current_p95_ms: 157.7
p95_delta_ms: 50.6
baseline_sample_sd_ms: 6.055
current_sample_sd_ms: 32.666
baseline_mad_raw_ms: 5
current_mad_raw_ms: 5
category_tvd: 0.30
category_psi: 0.4564
current_raw_invalid_or_missing: 3
drift_decision: REVIEW_IF_APPROVED_RULE_MATCHES
investigation_status: PENDING
owner: Data Quality / Source Operations
~~~

These are **illustrative figures**, not a conclusion that source quality degraded due to a bug. REVIEW status requires matching approved alert conditions and sufficient sample counts.

## 19. Common mistakes

| Mistake | Consequence | Correct approach |
|---|---|---|
| Checking only mean | Misses tail regressions | P50/P90/P95/P99 and dispersion |
| Watching only P50 | Misses 200 in the tail | Monitor upper quantiles and tail frequencies |
| Watching only SD | A single extreme point causes overreaction | Combine SD with IQR/MAD and distribution views |
| Watching only IQR/MAD | Extreme tail can shift while IQR/MAD stay unchanged | Add P95/P99 and high-rate |
| Using counts instead of shares | Different volumes mislead | Count + denominator + share |
| Dropping categories absent from baseline | Drift disappears from tables | Category union and new-category alerts |
| Computing PSI with zero share and no policy | Meaningless logs / fake scores | UNKNOWN or versioned smoothing |
| Changing bins between periods | Histograms are no longer comparable | Fixed bins per contract |
| Mixing sources/units/versions | False drift | Cohorts with matching semantics |
| Using current data to train real-time baseline | Leakage and masking | Independent historical cutoffs |
| Comparing finalized baseline with provisional current | Incomplete current causes false drift | Watermarks and finality |
| Using complete-case without reporting missingness | Selection bias | Report per-field and joint coverage |
| Concluding "statistically significant" on n=10 | Insufficient evidence | Min n, CIs/backtests |
| Mixing `percentile_cont` and `percentile_disc` | Non-equivalent quantiles | Fix one method |
| Computing ratios when baseline=0 | Division by zero or huge fake percentages | Absolute delta + UNKNOWN |
| Joining category taxonomy 1:N | Multiplies frequencies and breaks sums | Check reference uniqueness |
| Treating TVD 0.3 as 30% bad data | Misinterprets the metric | TVD measures share divergence |
| Treating PSI 0.45 as 45% confidence | Misinterprets meaning and thresholds | Document formula and verify |
| Deleting outliers to shrink P95 | Loses real data | Audited investigation and correction |
| Collapsing `UNKNOWN` into no drift | Hides monitoring blind spots | Stage-specific statuses |
| Not saving baseline/rule versions | Cannot reproduce numbers | Snapshots, lineage, cutoffs |
| Not tracking correction propagation | Consumers keep using wrong KPIs | Timeliness SLOs and impact analysis |

## 20. Solved practice exercises

### Exercise A — Interpolated quantiles

Given the reference period:

~~~text
90,92,94,96,98,100,102,104,106,108
~~~

**Task:** compute P25, P50, P90, and P95 using the \((n-1)p\) rule.

**Solution:** P25 at position 2.25 → **94.5**; P50 at 4.5 → **99**; P90 at 8.1 → **106.2**; P95 at 8.55 → **107.1 ms**.

### Exercise B — Median stays fixed while P95 changes

Replace the last value 108 with 200.

**Task:** what are the new P50 and P95? What is the P95 delta in ms and %?

**Solution:** P50 remains **99**; new P95 is **157.7**. Delta = **50.6 ms**, relative = \(50.6/107.1\times100\%\approx\mathbf{47.25\%}\). This is a small-sample tail change, not proof of a source bug.

### Exercise C — IQR and raw MAD

For both sequences in the lesson, compute P25, P75, IQR, and MAD.

**Solution:** In both periods P25=**94.5**, P75=**103.5**, IQR=**9**. Median=**99**, MAD raw=**5** in both. The 200 point lies in the tail, leaving these robust statistics unchanged in the example.

### Exercise D — Frequencies and TVD

BASELINE: WEB=6, APP=3, POS=1; CURRENT: WEB=3, APP=4, POS=3; 10 eligible each period.

**Task:** compute category shares and TVD.

**Solution:** BASELINE (0.6, 0.3, 0.1), CURRENT (0.3, 0.4, 0.3). TVD = \((0.3+0.1+0.2)/2=\mathbf{0.30}\). This is not an error probability.

### Exercise E — PSI and unseen categories

Using the lesson's shares, compute PSI. What happens if CURRENT introduces a new category `KIOSK` absent from BASELINE?

**Solution:** PSI over WEB/APP/POS = **≈0.4564** via \(\sum(q-p)\ln(q/p)\). If a category has 0 share in baseline or current, the log can become undefined; emit a **new-category alert** and use pre-defined smoothing or return `UNKNOWN`. Never arbitrarily drop the new category from the denominator.

### Exercise F — Denominators and incomplete data

BASELINE raw has 11 rows, 10 eligible; CURRENT raw has 13 rows, 10 eligible. C13 has latency 110 ms but NULL channel.

**Task:** compute the joint eligible rate for both periods; explain why C13 must not be forced into the category set.

**Solution:** BASELINE \(10/11\approx\mathbf{90.91\%}\); CURRENT \(10/13\approx\mathbf{76.92\%}\). C13 lacks a channel, so **there is no reliable category code to assign**; never backfill WEB/APP/POS. However, C13 can participate in **univariate latency** under a separate policy; disclose denominators clearly.

### Exercise G — Entirely absent windows

A source has a finalized manifest of 100 windows, yet the raw table holds only 96 windows, all with non-NULL latency.

**Task:** can 100% completeness be reported? How do you detect the gap?

**Solution:** No. `COUNT(latency IS NULL)` on raw misses **4 completely absent windows**. You need an expected window calendar/manifest and `LEFT JOIN`; received coverage = **96/100 = 96%**, not 100%.

### Exercise H — Grain mismatch

A dashboard measures WEB share **by window**, where each window contributes 1. A user asks for WEB share **by transaction**, when transaction counts vary wildly across windows.

**Task:** explain why window-weighted results fail here.

**Solution:** Do not answer a transaction-weighted question with window-weighted figures. Count transactions at the proper grain or compute shares weighted by transaction count while verifying uniqueness and source counts.

### Exercise I — Valid drift

CURRENT has higher P95 latency and higher POS share due to an offline campaign. Transactions are verified non-duplicate, and processing times match source logs.

**Task:** should high observations be deleted or coerced to match the baseline?

**Solution:** **No.** Record `EXPECTED_BEHAVIOR_CHANGE` after investigation, keeping raw data and true metrics. If needed, add `campaign_context`/cohorts for future comparisons; never alter real data just to make dashboards "green".

### Exercise J — Wrong units

Reference latency is in ms; in CURRENT an SDK version sends seconds inside the integer field.

**Task:** identify the issue and required actions.

**Solution:** This is a **semantic/unit** change, not mere statistical drift. Detect the metric version, isolate contract-breaking rows, convert units only under an approved rule, issue a correction, and recompute distributions.

### Exercise K — Future baseline

A system flags drift at 09:45 using the 10:00–11:00 window to build its baseline.

**Solution:** This is **data leakage** if the decision is presented as real-time. Baselines must be finalized before the scoring cutoff and meet FINAL criteria. Retrospective analysis may use future data, but must be labeled `RESTATED/OFFLINE`.

### Exercise L — Zero drift or unscorable?

A cohort has zero eligible BASELINE rows; CURRENT has 1,000 rows. The dashboard displays `TVD=0`.

**Solution:** Wrong. With a zero baseline denominator, the reference distribution is **undefined**, so TVD/PSI or quantile deltas cannot be computed normally. Return `NO_BASELINE/UNKNOWN`, investigate the source/baseline version, and use an approved fallback policy.

## 21. Golden tests and operational checklist

### 21.1. Minimum regression suite

| Test | Scenario | Expected result |
|---|---|---|
| Even-n median | 10 reference values | P50=99 |
| Interpolated P95 | Last value 108 | P95=107.1 |
| P95 after tail change | Last value 200 | P95=157.7 |
| Robust IQR | Two periods differing in extreme | IQR=9 in both |
| Raw MAD | Both periods | MAD raw=5 |
| Sample SD | BASELINE and CURRENT | ≈6.055 and ≈32.666 |
| Category frequency | WEB baseline 6, current 3 | 60% → 30% |
| TVD | Three channels | 0.3000 |
| PSI | All three shares positive | ≈0.4564 |
| Missing latency | B11 NULL | MISSING_LATENCY, not cast |
| Invalid latency | C11 N/A, C12 -5 | INVALID_FORMAT and NEGATIVE |
| Missing channel | C13 latency 110, channel NULL | MISSING_CHANNEL, retain measured latency |
| Row conservation | 24 raw | 20 eligible + 4 ineligible |
| Duplicate key | Two rows for same source/window | Block or HOLD, never double-weight |
| New category | BASELINE lacks KIOSK | TVD still defined, PSI requires zero rule |
| Empty baseline | 0 reference rows | UNKNOWN, never default TVD=0 |
| Zero-spread | Many tied values | Never divide by MAD/SD=0 |
| Different unit | ms vs s | INCOMPATIBLE_METRIC_VERSION |
| Same data and versions | Rerun | Identical quantiles/frequencies/decisions |
| Late update | C10 corrected with evidence | Keep before/after snapshots and re-score |
| Invalid window | Unfinalized window | PENDING, never compare against FINAL |

### 21.2. Implementation checklist

- [ ] Define **metric contract**: name, unit, grain, source/tenant, event-time window, schema/metric version.
- [ ] Maintain an independent source of **expected records/windows** to detect completely missing records.
- [ ] Preflight checks missing, invalid, duplicate, finality, and reference mappings.
- [ ] Never fill NULLs with 0 or merge unknown categories into a real category.
- [ ] Define **eligible subsets and per-field denominators**, explicitly reporting complete-case bias.
- [ ] Baseline and current share identical **definitions, cohorts, and comparable time periods**.
- [ ] Lock **baseline cutoff and version**; never use future data in real-time checks.
- [ ] Use a consistent quantile method: clarify `percentile_cont` vs. nearest-rank.
- [ ] Measure **P10/P25/P50/P75/P90/P95/P99** where appropriate; not just mean/median.
- [ ] Measure **SD, IQR, MAD** properly; never confuse raw MAD with scaled MAD.
- [ ] For frequencies, store **count, share, category universe, new/rare/unknown**, and sample_count.
- [ ] Numeric histograms use **fixed bin edges** and matching units across periods.
- [ ] If using PSI, explicitly define zero-share handling, smoothing, and rule version.
- [ ] Never use TVD/PSI alone to claim errors or statistical significance.
- [ ] Enforce guardrails for sample size, quantile stability, and uncertainty, backtested on real data.
- [ ] Never turn `UNKNOWN/NO_BASELINE/INSUFFICIENT_SAMPLE` into "0 drift".
- [ ] Include **segment and composition drift** analysis to avoid Simpson's paradox.
- [ ] Track seasonality, campaign context, schema/version rollouts, and late arrivals.
- [ ] Retain raw/lineage, as-was-known snapshots, corrections/restatements, and audit trails.
- [ ] Alerts include owner, severity, time-to-triage, remediation, and false-alert metrics.
- [ ] Test SQL–Java parity using shared golden vectors and interpolation logic.
- [ ] Reconcile with the source of truth and monitor **completeness, validity, accuracy, consistency, uniqueness, and timeliness** concurrently.

## Key Takeaways

- **A single central statistic does not describe the whole distribution.** In our example, P50 stayed at 99 ms, while P95 rose from 107.1 to 157.7 ms.
- **SD, IQR, and MAD complement one another.** SD jumped from ~6.055 to 32.666 ms, while IQR stayed 9 ms and raw MAD stayed 5 ms; the tail drove the shift.
- **Frequencies require denominators.** WEB fell from 60% to 30%; TVD across the three channels = 0.30 and PSI ≈ 0.4564 only measure distributional divergence, not error rates.
- **Drift differs from data quality failure.** Missing/invalid/duplicate records must be checked independently; a spike or category mix shift can be completely valid.
- Reliable drift analysis requires **semantically matched baselines, explicit quantile methods, coverage checks, cutoffs/finality, versioning, reconciliation, investigation, and monitoring across all six DATA_QUALITY dimensions**.
