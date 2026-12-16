# Handling Seasonality, Trends, and Sparse Data Groups

**Chapter:** Anomalous Data  
**Module:** `DATA_QUALITY`

On Mondays, a store typically receives 100 orders; on Sundays, only about 30 orders. If an alert fires whenever order volume drops 40% below the weekly average, nearly every Sunday gets flagged as "anomalous". Yet if a **Monday has only 40 orders**, that may signal a real incident. Conversely, doubled order volume during a promotional event may be a **valid fluctuation** rather than duplicated records.

Another issue: a large customer segment has 20 errors out of 200 transactions (10%); a tiny segment has 1 error out of 2 transactions (50%). Looking at raw rates, the tiny segment appears more alarming, yet **two observations are insufficient** to infer a long-term defect rate. When a group emits zero events, we must distinguish **genuinely zero**, **no data received**, **ingestion deadline not yet reached**, and **group no longer active**.

Anomaly detection in `DATA_QUALITY` is not merely spotting big or small numbers. Learners must establish **expected patterns across time and groups**, measure deviations over comparable populations, quantify uncertainty, and **investigate root causes**. This lesson focuses on three challenges that commonly occur together: **seasonality, trends, and sparse/low-support groups**.

## Learning Objectives

After this lesson, learners can:

1. Distinguish **baseline level, seasonality, trend, structural shifts, special-event calendars**, and random variation.
2. Design **grain, business date, expected calendar, snapshot/as-of, and denominators** before setting thresholds.
3. Build baselines by **same day-of-week/hour/period**, apply median/MAD, and recognize each method's limits.
4. Keep **data under test out of baseline construction**, never turn missing days into 0, and never treat promotions/holidays as ordinary days.
5. Choose strategies for sparse groups: **withhold judgment, borrow strength safely from comparable parents, smooth rates**, or wait for more observations.
6. Write PostgreSQL to build expected calendars, profile missing data, classify seasonal anomalies, check trends, and measure exposure-aware defect rates.
7. Write Java 17+ to compute robust seasonal scores and smooth rates without equating anomaly scores with error probabilities.
8. Design metrics, alerts, false-alarm evaluations, drift monitoring, and investigation/quarantine/backfill workflows.

## 1. "Anomalous" Must Be Defined Contextually

### 1.1. Different Kinds of Change

| Phenomenon | Example | Certainly a Data Defect? | How to Verify |
| --- | --- | --- | --- |
| **Recurring seasonality** | Order counts drop every Sunday. | No. | Compare against **comparable Sundays**. |
| **Long-term trend** | Orders grow ~5% weekly due to business expansion. | No. | Forecast accounting for **trend**, rather than comparing permanently to month one. |
| **Holidays, Tet, promotions** | Sales spike during events. | Not necessarily. | Use a business calendar, segment **`SPECIAL_DAY`**. |
| **Isolated spike** | Format error rate jumps 8x on one day. | Suspect. | Check deployments, source, events, sample size. |
| **Level shift** | After an API change, NULL rate rises from 1% to 8% persistently. | Highly worth investigating. | Track change points, schema/pipeline. |
| **Missing data** | Due date passed with no POS records. | Possible source outage. | Reconcile manifests, heartbeats, expected cadence. |
| **Low-support group** | New store has 2 transactions, 1 error. | Insufficient evidence of long-term rate. | `LOW_SUPPORT` state, exposure, parent-level pooling. |
| **Replayed/duplicate data** | Broker replay doubles records. | Possible uniqueness defect. | Distinguish **physical receipts** from **logical events**. |

**An unusual value does not prove the value is wrong.** An anomaly score is a **triage signal for investigation**. A real transaction surge can reflect strong business; a format error spike after a code deploy can be a data defect.

### 1.2. Related Quality Dimensions

| `DATA_QUALITY` Dimension | What Anomaly Detection Must Disambiguate |
| --- | --- |
| **Completeness** | Are record counts low due to source loss, or did actual transactions fall? |
| **Validity** | Schema/enum/format error rate shifted—did a contract version change? |
| **Accuracy** | Syntactically valid values differ from authoritative reference sources? |
| **Consistency** | Two systems diverged post-deploy or simply because data arrived at different times? |
| **Uniqueness** | Did ingestion volume rise due to retries/replays or genuine logical events? |
| **Timeliness** | Are today's counts low due to incomplete batches, delayed watermarks, or real absence? |

A rule saying "today's COUNT is below average" does not tell you which dimension broke. Attach **metric definition, source, business date, measurement point, as-of, and evidence**.

## 2. Lock Grain, Denominators, and Expected Calendar Before Building Baselines

### 2.1. Every Metric Needs One Definition

| Metric | Grain | Numerator | Denominator/Exposure | Common Traps |
| --- | --- | --- | --- | --- |
| Daily orders | Tenant × source × region × **business day** | Logical orders, key-deduped. | Often no denominator; needs calendar/activity expectation. | Retries inflate counts if counting raw receipts. |
| Invalid record rate | Tenant × source × day × rule version | Inspected records **in violation**. | **Eligible inspected** records. | A 1/2 group compared straight against 100/1,000. |
| Duplicate rate | Tenant × source × day/ingest batch | Duplicate groups or surplus receipts (pick one). | Matching event groups/receipts. | Denominator grain mismatch. |
| p95 latency | Tenant × pipeline × window | Quantile of **valid** lags. | Comparable events, plus overdue backlog. | Measuring only ready events masks overdue ones. |
| Missing reference rate | Tenant × source × day × parent snapshot | Facts lacking parent per policy. | Facts requiring reference with full context. | Late-arriving parents change outcomes across as-of times. |

**You cannot detect anomalies cleanly on numbers lacking clear denominators.** Specifically, a 50% rate on 2 transactions is not equivalent to 50% on 20,000 transactions.

### 2.2. Which Timestamp Is Used?

| Timestamp | Purpose | Risk |
| --- | --- | --- |
| `event_at` | Assigns true event date per contract. | Source may attach wrong zone/clock; late arrivals. |
| `gateway_received_at` | Assigns ingestion window. | May count differently from business-day transactions. |
| `ready_at` | Measures when data became ready. | Unready data must not be treated as lag = 0. |
| `business_date` | Reporting date per tenant/store/zone. | Convert instants via the **approved business timezone**. |
| `as_of` | Snapshot cutoff and "is data complete yet?" boundary. | Using post-as-of data causes **future leakage**. |

In these examples, `business_date` is already standardized to the contracted **business date**. Do not compare UTC date strings with local dates; DST transition days can last **23 or 25 hours**. When comparing hourly counts, handle **non-existent or repeated local hours** so false alerts do not fire.

### 2.3. "No Row" Differs From "Value Equals 0"

| Source State | Row in Metric Table | Meaning and Action |
| --- | --- | --- |
| **COMPLETE, count = 0** | Reconciled record exists, manifest confirms period complete. | True 0; possibly anomalous if source was **expected active**. |
| **NO_ROW** | No metric row/manifest for that day. | Unknown value; **never** `COALESCE(NULL,0)`. |
| **PENDING** | Batch unfinalized or within grace period. | Do not conclude PASS/FAIL; track deadline. |
| **CHECK_ERROR** | Query, source, or snapshot failed. | Never turn check failures into 0 or PASS. |
| **NOT_EXPECTED** | Source on holiday, closed, or unscheduled period. | Do not emit "data loss" when source **was not obligated** to send. |
| **LATE_CORRECTION** | Past period numbers updated after close. | Keep old as-of result plus a new restatement/version. |

Distinguishing these states requires an **expected source schedule, completion/heartbeat state, source manifest, and cutoff time**. Counting solely over existing table rows will miss an **entirely vanished source**.

### 2.4. Comparison Windows Exclude the Point Under Check

For target date \(t\), baseline data must come from days **completed and recorded by as-of prior to** \(t\), or a frozen versioned baseline:

\[
\operatorname{Baseline}(t)
=f(y_{t-1},y_{t-2},\dots;\text{calendar},\text{snapshot})
\]

Never include \(y_t\) in the median/mean sample and then compare \(y_t\) against that very baseline; doing so dampens anomaly signals. When backtesting, simulate strictly **what was known at each as-of**, avoiding future corrections or event labels.

## 3. Seasonality: Compare Same Time Types Before Comparing Values

### 3.1. Common Seasonal Patterns in Data

- **Intraday:** POS peak hours, overnight job cycles, server batch schedules.
- **Weekly:** weekdays vs. weekends; varies by country/unit.
- **Monthly/quarterly:** accounting close, billing cycles.
- **Annual:** travel seasons, school breaks, holidays, and Tet.
- **Moving calendars:** Lunar New Year (Tet), floating event days, market-specific holidays.
- **By segment:** on the same Monday, mall stores and office-district stores follow different cycles.

A single fixed threshold for all days misfires on both regular days and special days.

### 3.2. Special Calendars Are Not Just a Boolean "Holiday"

A day may belong to:

~~~text
NORMAL_WORKDAY
WEEKEND
PUBLIC_HOLIDAY
TET_PERIOD
PROMOTION
PLANNED_SHUTDOWN
UNEXPECTED_OUTAGE
DATA_BACKFILL_WINDOW
~~~

These labels are **not necessarily mutually exclusive**. For instance, a promotion can fall on a weekend. Store **`calendar version`** and appropriate flags rather than relying solely on `is_holiday` when data depends on multiple day types.

Exclude promotion days from "normal day" baselines only when grounded in the business calendar; **never strip every unexplained spike** from baselines or evaluation sets, as that hides fraud or processing bugs.

### 3.3. Selecting Weekly Baselines: Numerical Example

A source's last six Mondays, **all COMPLETE with no special events**, had order counts:

| Weeks Before Target Date | Orders |
| --- | ---: |
| 6 weeks | 80 |
| 5 weeks | 90 |
| 4 weeks | 95 |
| 3 weeks | 100 |
| 2 weeks | 105 |
| 1 week | 110 |

Monday median:

\[
\operatorname{median}(80,90,95,100,105,110)
=\frac{95+100}{2}=97.5.
\]

If the target Monday has only **40 orders**, the signed deviation is \(40-97.5=-57.5\) orders. Do not compare against the **all-weekday** mean because weekdays and weekends have different base levels.

Suppose prior Tuesdays were 28, 29, 30, 30, 31, 32: median **30**. With a target value of **40** on Tuesday, that is an **increase** rather than a **drop**. The exact same number 40 carries opposite meaning under different seasonal baselines.

### 3.4. Seasonality of Counts vs. Rates Can Differ

Daily invalid record counts can climb simply because **total record volume rose**. To tell if format quality degraded, track:

\[
\operatorname{InvalidRate}_{g,t}
=\frac{\operatorname{InvalidCount}_{g,t}}
{\operatorname{InspectedCount}_{g,t}}
\quad\text{when denominator}>0.
\]

Monitor **volume** (count) and **rate** side by side; an `invalid_count` spike is not necessarily an `invalid_rate` spike. If denominator = 0 due to no records, the rate is **undefined**, not 0%.

## 4. Trend: Base Levels Can Shift Systematically

### 4.1. Conceptual Model

An observation can be viewed as:

\[
y_{g,t}
=\underbrace{\ell_{g,t}}_{\text{level}}
+\underbrace{s_{g,t}}_{\text{seasonality}}
+\underbrace{\beta_{g,t}}_{\text{trend}}
+\underbrace{\varepsilon_{g,t}}_{\text{noise/outlier}}.
\]

This is an explanatory **additive** model, not a universal assumption for every metric. For traffic whose variance scales proportionally with level, a multiplicative model or `log1p` transform may fit better **for non-negative values**, provided transformation and back-interpretation are documented.

For example, if Monday orders climb 100 → 110 → 120 → 130 → 140 → 150 over six weeks, that may be a steady upward trend. Next Monday is expected near **160**, not the historical average **125**. Alerting "160 is too high" just because it differs from 125 ignores trend.

### 4.2. Trend Estimation Must Not Swallow Real Incidents

If every day suddenly doubles due to a broker replay, an overly adaptive baseline can **learn that defect** as the "new normal". You need:

- **Approved/frozen baselines** while investigating a major shift.
- Tracking **change points** and persistent shifts.
- Cross-checking independent metrics: logical events, raw receipts, unique records, reconciliation sources.
- Distinguishing **business growth** from **schema/replay/backfill** using evidence.
- Versioning models/baselines, training windows, and excluded days.

### 4.3. Methods and Limitations

| Method | When Appropriate | Limitations |
| --- | --- | --- |
| Median of same-season periods | Simple baseline, resistant to a few outliers. | Does not model trend; needs enough cycles. |
| Rolling mean/std | Relatively stable data with few outliers. | Outliers easily pull both mean and standard deviation. |
| Rolling median/MAD | Wanting robustness against occasional strange values. | MAD can be 0; does not replace support checks. |
| Weekly trend regression | Near-linear growth/decline with enough periods. | OLS is sensitive to outliers, shifts, and special days. |
| Seasonal decomposition / ETS / STL | Many cycles, stable temporal structure. | New groups/missing points weaken models; must avoid leakage. |
| Forecast distribution / quantile | Need prediction intervals varying by group/exposure. | Must calibrate and backtest; out-of-interval is not automatically an error. |
| Hierarchical/partial pooling | Many sparse groups sharing a genuinely similar parent. | Mismatched parents mask outliers or introduce bias. |

Do not force every metric into one model. Daily defect rates over varying denominators should use models suited for **binomial/opportunities**; counts over exposure may need Poisson/negative binomial; p95 lags require distributional analysis rather than count-only methods.

## 5. Robust Baselines via Median and MAD

### 5.1. From Median to Robust Z-Score

Given \(n\) validated historical **same-day-type** periods \(x_1,\dots,x_n\), define:

\[
m=\operatorname{median}(x_1,\dots,x_n),
\]

\[
\mathrm{MAD}
=\operatorname{median}(|x_i-m|),
\]

\[
z_{\mathrm{robust}}
=\frac{y_t-m}{1.4826\times\mathrm{MAD}}
\quad\text{when MAD}>0.
\]

The factor **1.4826** scales MAD to an estimate compatible with standard deviation **when distributions are near-normal**. For small counts, skewed distributions, or zero-inflated data, this standardization **does not produce normal p-values**. A score `z_robust=3.5` does not mean "99.95% probability of error".

### 5.2. Hand Calculation for the Monday Example

History: 80, 90, 95, 100, 105, 110; median \(m=97.5\).

Absolute deviations:

~~~text
| 80 - 97.5 | = 17.5
| 90 - 97.5 | =  7.5
| 95 - 97.5 | =  2.5
|100 - 97.5 | =  2.5
|105 - 97.5 | =  7.5
|110 - 97.5 | = 12.5
~~~

Sorted: 2.5, 2.5, 7.5, 7.5, 12.5, 17.5 ⇒ **MAD = 7.5**.

If \(y_t=40\):

\[
z_{\mathrm{robust}}
=\frac{40-97.5}{1.4826\times7.5}
\approx-5.17.
\]

Under illustrative policy `|z| ≥ 3.5`, this is **`ANOMALY_CANDIDATE`**, not a verdict of defective data. Verify whether the target day had a campaign, holiday, closure, or incomplete ingestion.

### 5.3. Never Divide by Zero When MAD = 0

Suppose all 7 prior periods had **10 orders**:

~~~text
10, 10, 10, 10, 10, 10, 10
~~~

Median = 10 and MAD = 0. Target day has 11 orders—**different from the median**—yet z-score cannot produce infinity and flag a "critical anomaly".

Policy-backed options:

1. Return `ZERO_MAD_REVIEW` without computing z.
2. Apply a **scale floor** grounded in measurement properties (e.g., instrument resolution or minimum natural variation); document and calibrate explicitly.
3. Use an appropriate discrete/count model compared against a validated expected distribution.
4. For near-constant metrics with strict requirements, apply a **business rule** (e.g., duplicate record count must equal 0).

**Never write `NULLIF(MAD,0)` followed by `COALESCE(score,0)` and mark PASS**: that hides an unmeasurable state under this method.

### 5.4. Thresholds in This Lesson Are Examples Only

`n ≥ 6` same-type periods and `|z| ≥ 3.5` are **pedagogical thresholds** requiring calibration on real data. Across thousands of group-days, some outliers occur naturally; manage **false-alert budgets**, target sensitivity, downstream impact, and appropriate **multiple-testing** evaluation.

## 6. Sparse Groups: Do Not Force Certainty

### 6.1. Distinguish Two Meanings of "Sparse Data"

- **Few historical periods:** a new store has only 2 Mondays to build a weekly baseline.
- **Few observation opportunities:** 10 weeks exist, yet each week only has 1–2 inspected transactions (tiny defect-rate denominator).

These two problems require different handling. A rule `n ≥ 6 Mondays` may satisfy **period count** yet remain insufficient in **transaction count** for defect-rate estimation; conversely, 10,000 transactions in **one day** do not let you estimate weekly seasonality.

### 6.2. Illustrative Classification Rules

| Situation | Recommended Status | Action |
| --- | --- | --- |
| Only 1–2 same-season periods | `INSUFFICIENT_SEASONAL_HISTORY` | Do not compute group robust z; use parent monitoring if contract allows. |
| Sufficient periods yet many `NO_ROW` days | `INCOMPLETE_HISTORY` | Recover data/manifest first; do not treat missing days as 0. |
| 2 transactions, 1 invalid | `LOW_EXPOSURE` | Report 1/2; do not conclude an anomalous 50% long-term rate. |
| Zero transactions when store expected open | `NO_DATA/EXPECTED_ACTIVITY_MISSING` | Check source and heartbeat; possible severe outage. |
| Store closed per approved schedule | `NOT_EXPECTED` | Do not raise an outage alert. |
| Region with many comparable stores | `HIERARCHICAL_BASELINE` if evidenced | Controlled parent baseline, preserve borrowed-source flag. |
| Parent and child differ fundamentally (region/hour/campaign) | `NO_VALID_PARENT_BASELINE` | Never pool arbitrarily just to produce a score. |

**`LOW_SUPPORT` does not mean ignoring every risk.** A transaction with a huge monetary error or sensitive data leak must trigger **absolute/high-severity rules**, even with a single observation.

### 6.3. Smoothing Rates With Prior Information

Suppose we measure a binary defect rate over \(n\) inspected transactions with \(k\) defects. Raw rate:

\[
\hat p=\frac{k}{n}\quad(n>0).
\]

With a Beta prior \(\operatorname{Beta}(\alpha,\beta)\), the posterior mean is:

\[
\hat p_{\mathrm{smoothed}}
=\frac{k+\alpha}{n+\alpha+\beta}.
\]

An **illustrative strong prior** example: 2% prior mean with \(\alpha=2,\beta=98\), equivalent to **100 pseudo-observations**:

| Group | Defects/Transactions | Raw Rate | Posterior Mean With Beta(2,98) |
| --- | ---: | ---: | ---: |
| Small group A | 1/2 | 50% | \((1+2)/(2+100)\approx2.94\%\) |
| Group B | 10/100 | 10% | \((10+2)/(100+100)=6.00\%\) |
| No transactions yet | 0/0 | **Undefined** | Posterior of 2% reflects **only the prior**, not an observed rate. |

**Do not copy 2% and 100 pseudo-observations blindly across sources.** Priors must be derived/approved from a **comparable** parent group in the matching period, defect definition, and policy, with calibration backtesting. Posterior mean stabilizes point estimates, **without replacing uncertainty** or threshold-breach probabilities.

### 6.4. Combining With Parent Groups by Support Level

A simple representation of **partial pooling** for group means:

\[
\tilde\mu_g
=w_g\bar x_g+(1-w_g)\mu_{\mathrm{parent}},
\qquad
w_g=\frac{n_g}{n_g+\kappa}.
\]

- \(n_g\): **comparable observation count** for the measure (not arbitrary raw row counts).
- \(\kappa>0\): **pooling strength** requiring calibration.
- \(\mu_{\mathrm{parent}}\): parent-group level filtered to the same seasonality/calendar/exposure.

Example with \(\mu_{\mathrm{parent}}=10\) orders/period and \(\kappa=4\):

| Group | Comparable Historical Periods | Group Mean | Weight \(w\) | Pooled Mean |
| --- | ---: | ---: | ---: | ---: |
| New store | 1 period with 12 orders | 12 | \(1/(1+4)=0.2\) | \(0.2×12+0.8×10=10.4\) |
| Established store | 12 periods, mean 12 | 12 | \(12/(12+4)=0.75\) | \(0.75×12+0.25×10=11.5\) |

This **illustrates damping low-sample volatility**, not a complete statistical test. If a new store is 1/10th the scale of parent stores, pooling **absolute order counts** directly is wrong: normalize by **exposure/scale/operating hours** or pick a genuinely comparable parent tier.

**Do not use posterior/pooled means to "prove" an alert is right**; evaluate uncertainty intervals, source state, and business impact.

### 6.5. Confidence Intervals and Extreme Cases

For binary rates, use **Wilson intervals** or calibrated beta-binomial models rather than simple normal approximations when \(n\) is small. A `1/2 = 50%` case has a very wide uncertainty interval; never compare it side-by-side against 10% from 100 transactions as equally precise estimates.

When \(n=0\), compute no data-based interval. If the source **was expected to have transactions** while \(n=0\), prioritize investigating **completeness/timeliness** instead of filing the group under "0% errors".

## 7. SQL Table Design

For clarity, use PostgreSQL with one table storing **one row per tenant × source × region × business date × snapshot**:

~~~sql
CREATE TABLE dq_daily_counts (
    tenant_id TEXT NOT NULL,
    source_system TEXT NOT NULL,
    source_region TEXT NOT NULL,
    business_date DATE NOT NULL,
    snapshot_id TEXT NOT NULL,
    received_count BIGINT,
    expected_count BIGINT,
    defect_count BIGINT,
    inspected_count BIGINT,
    period_state TEXT NOT NULL CHECK (
        period_state IN (
            'COMPLETE', 'PENDING', 'CHECK_ERROR', 'NOT_EXPECTED'
        )
    ),
    calendar_class TEXT NOT NULL CHECK (
        calendar_class IN (
            'NORMAL', 'HOLIDAY', 'PROMOTION', 'SHUTDOWN'
        )
    ),
    CONSTRAINT chk_dq_counts_nonnegative CHECK (
        (received_count IS NULL OR received_count >= 0)
        AND (expected_count IS NULL OR expected_count >= 0)
        AND (defect_count IS NULL OR defect_count >= 0)
        AND (inspected_count IS NULL OR inspected_count >= 0)
        AND (defect_count IS NULL OR inspected_count IS NULL
             OR defect_count <= inspected_count)
    ),
    PRIMARY KEY (
        tenant_id, source_system, source_region,
        business_date, snapshot_id
    )
);
~~~

**Assumptions that must hold:**

1. `received_count` measures **logical events** after retry/dedupe control; if counting physical receipts, use a distinct metric name.
2. `defect_count`/`inspected_count` share the **same grain and rule version**. Real systems add `rule_id/rule_version` when tracking multiple rules; this table assumes one defined defect type for the pipeline.
3. `business_date` is normalized via a grounded business timezone, never implicit session timezones.
4. `snapshot_id` ties to finalized data; newer snapshots may differ due to late events/backfills. Reports at old snapshots must remain reproducible.
5. `period_state='COMPLETE'` holds only when source/manifest confirms completion; NULL or missing rows **do not** default to 0.
6. `calendar_class` is simplified here. Production should use **versioned source/tenant calendars supporting overlapping labels** if needed.
7. Validate `expected_count` per contract; shutdown periods marked `NOT_EXPECTED` should not share ordinary baselines.

Never assume a daily table containing rows is complete; **reconcile against expected source registries**, manifests, heartbeats, and pipeline state.

## 8. PostgreSQL: Building an Expected Calendar Without Filling NULL With 0

The example covers the first 7 days of November 2026 across **two registry-approved groups**. In production, `expected_groups` must come from an **active source schedule**, never `DISTINCT` over received data (because a vanished source disappears).

~~~sql
WITH expected_groups AS (
    SELECT *
    FROM (VALUES
        ('A', 'APP', 'NORTH'),
        ('A', 'POS', 'SOUTH')
    ) AS g(tenant_id, source_system, source_region)
),
calendar AS (
    SELECT
        generate_series(
            DATE '2026-11-01',
            DATE '2026-11-07',
            INTERVAL '1 day'
        )::date AS business_date
),
expected_grid AS (
    SELECT g.*, c.business_date
    FROM expected_groups AS g
    CROSS JOIN calendar AS c
)
SELECT
    x.tenant_id,
    x.source_system,
    x.source_region,
    x.business_date,
    d.received_count,
    d.expected_count,
    CASE
        WHEN d.business_date IS NULL THEN 'NO_ROW'
        WHEN d.period_state = 'CHECK_ERROR' THEN 'CHECK_ERROR'
        WHEN d.period_state = 'PENDING' THEN 'PENDING'
        WHEN d.period_state = 'NOT_EXPECTED'
          OR d.calendar_class = 'SHUTDOWN'
            THEN 'NOT_EXPECTED'
        WHEN d.period_state = 'COMPLETE'
         AND d.received_count IS NULL
            THEN 'COMPLETE_BUT_COUNT_MISSING'
        WHEN d.period_state = 'COMPLETE'
         AND d.received_count = 0
            THEN 'CONFIRMED_ZERO'
        WHEN d.period_state = 'COMPLETE'
            THEN 'COMPLETE_WITH_DATA'
        ELSE 'CHECK_ERROR'
    END AS observation_state
FROM expected_grid AS x
LEFT JOIN dq_daily_counts AS d
  ON d.tenant_id = x.tenant_id
 AND d.source_system = x.source_system
 AND d.source_region = x.source_region
 AND d.business_date = x.business_date
 AND d.snapshot_id = 'DQ-SNAP-20261201'
ORDER BY x.source_system, x.source_region, x.business_date;
~~~

**How to read:**

- `NO_ROW` means **unobserved state**; check source and deadline to tell if overdue.
- `CONFIRMED_ZERO` is a **reconciled 0**, potentially a defect if the source was expected active.
- `NOT_EXPECTED` comes from approved schedules, never letting a silent outage pass as a "holiday".
- Never put `PENDING`, `CHECK_ERROR`, or `NO_ROW` into baselines as zeros.
- In multi-tenant scopes, include **every dimension of the group's identity** in JOIN predicates; never cross-match regions/sources.

## 9. PostgreSQL: Weekday Baselines Using Median/MAD

This query targets **2026-11-30**, drawing from **8 prior occurrences of the same weekday** per group; it accepts only `COMPLETE` history, excludes non-`NORMAL` days, and excludes unscheduled periods. Data is locked at snapshot `DQ-SNAP-20261201`.

### 9.1. Verdict Rules

- Target missing/unfinalized → `NO_TARGET_OBSERVATION` or `TARGET_NOT_FINAL`.
- Target is HOLIDAY/PROMOTION → `SPECIAL_CALENDAR_REVIEW`, rather than blindly comparing to `NORMAL` baselines.
- Fewer than **6** valid historical periods → `INSUFFICIENT_SEASONAL_HISTORY`.
- MAD = 0 → `ZERO_MAD_REVIEW` (no division by 0).
- Otherwise, `|robust_z| ≥ 3.5` → `ANOMALY_CANDIDATE`; else `IN_RANGE`.

### 9.2. Detailed SQL

~~~sql
WITH target_groups AS (
    SELECT *
    FROM (VALUES
        ('A', 'APP', 'NORTH'),
        ('A', 'POS', 'SOUTH')
    ) AS g(tenant_id, source_system, source_region)
),
history AS (
    SELECT
        g.tenant_id, g.source_system, g.source_region,
        n.weeks_back,
        d.received_count::double precision AS y
    FROM target_groups AS g
    CROSS JOIN generate_series(1, 8) AS n(weeks_back)
    LEFT JOIN dq_daily_counts AS d
      ON d.tenant_id = g.tenant_id
     AND d.source_system = g.source_system
     AND d.source_region = g.source_region
     AND d.snapshot_id = 'DQ-SNAP-20261201'
     AND d.business_date =
         DATE '2026-11-30' - (n.weeks_back * 7)
     AND d.period_state = 'COMPLETE'
     AND d.calendar_class = 'NORMAL'
     AND d.received_count IS NOT NULL
     AND d.expected_count > 0
),
medians AS (
    SELECT
        tenant_id, source_system, source_region,
        COUNT(y) AS comparable_history_days,
        PERCENTILE_CONT(0.5) WITHIN GROUP (ORDER BY y)
            AS seasonal_median
    FROM history
    GROUP BY tenant_id, source_system, source_region
),
scales AS (
    SELECT
        m.tenant_id, m.source_system, m.source_region,
        m.comparable_history_days,
        m.seasonal_median,
        PERCENTILE_CONT(0.5) WITHIN GROUP (
            ORDER BY ABS(h.y - m.seasonal_median)
        ) AS seasonal_mad
    FROM medians AS m
    LEFT JOIN history AS h
      ON h.tenant_id = m.tenant_id
     AND h.source_system = m.source_system
     AND h.source_region = m.source_region
     AND h.y IS NOT NULL
    GROUP BY
        m.tenant_id, m.source_system, m.source_region,
        m.comparable_history_days, m.seasonal_median
),
target AS (
    SELECT
        g.tenant_id, g.source_system, g.source_region,
        d.business_date, d.period_state,
        d.calendar_class, d.received_count,
        d.expected_count
    FROM target_groups AS g
    LEFT JOIN dq_daily_counts AS d
      ON d.tenant_id = g.tenant_id
     AND d.source_system = g.source_system
     AND d.source_region = g.source_region
     AND d.business_date = DATE '2026-11-30'
     AND d.snapshot_id = 'DQ-SNAP-20261201'
)
SELECT
    t.tenant_id, t.source_system, t.source_region,
    t.received_count AS target_count,
    s.comparable_history_days,
    ROUND(s.seasonal_median::numeric, 2)
        AS seasonal_median,
    ROUND(s.seasonal_mad::numeric, 2)
        AS seasonal_mad,
    CASE
        WHEN t.business_date IS NULL
            THEN 'NO_TARGET_OBSERVATION'
        WHEN t.period_state <> 'COMPLETE'
          OR t.received_count IS NULL
            THEN 'TARGET_NOT_FINAL'
        WHEN t.calendar_class <> 'NORMAL'
          OR t.expected_count IS NULL
          OR t.expected_count = 0
            THEN 'SPECIAL_CALENDAR_REVIEW'
        WHEN s.comparable_history_days < 6
            THEN 'INSUFFICIENT_SEASONAL_HISTORY'
        WHEN s.seasonal_mad IS NULL OR s.seasonal_mad = 0
            THEN 'ZERO_MAD_REVIEW'
        WHEN ABS(
            (t.received_count - s.seasonal_median)
            / (1.4826 * s.seasonal_mad)
        ) >= 3.5
            THEN 'ANOMALY_CANDIDATE'
        ELSE 'IN_RANGE'
    END AS anomaly_state,
    CASE
        WHEN t.period_state = 'COMPLETE'
         AND t.calendar_class = 'NORMAL'
         AND t.expected_count > 0
         AND s.comparable_history_days >= 6
         AND s.seasonal_mad > 0
        THEN ROUND((
            (t.received_count - s.seasonal_median)
            / (1.4826 * s.seasonal_mad)
        )::numeric, 3)
        ELSE NULL
    END AS robust_z
FROM target AS t
JOIN scales AS s
  ON s.tenant_id = t.tenant_id
 AND s.source_system = t.source_system
 AND s.source_region = t.source_region
ORDER BY t.source_system, t.source_region;
~~~

**Technical details:**

1. `generate_series(1,8)` builds exactly **8 prior same-weekday slots** before the target, never injecting the target into history.
2. `LEFT JOIN` retains groups lacking history; `COUNT(y)` counts only days meeting eligibility criteria, ignoring NULLs from missing records.
3. `PERCENTILE_CONT(0.5)` computes the median; MAD uses **absolute deviations around the median**, not `AVG(ABS(y-mean))`.
4. `target` preserves `NULL` if no metric row exists; outcomes **never** default to zero.
5. `expected_count > 0` assumes a **daily order-count metric with expected activity**. If a source has a delivery schedule without forecasting counts beforehand, use a suitable **manifest/active flag** instead of forcing `expected_count > 0`.
6. When the target's `calendar_class` is a special day, the query **skips `NORMAL`-baseline scoring**. Use a separate holiday/promotion baseline with sufficient history, or manual review.
7. `3.5` and `6 periods` are **illustrative parameters**; version them in policy and calibrate to the use case.
8. `snapshot_id` must stay fixed during backtesting; re-running on a newer snapshot that silently incorporates future corrections alters past results.

### 9.3. When MAD Equals 0, SQL Must Not Emit a False PASS

The `CASE` returns `ZERO_MAD_REVIEW` and `robust_z=NULL`. Never rewrite it as:

~~~sql
-- ANTI-PATTERN: masks an uncomputable score.
COALESCE(
    (target_count - baseline_median)
    / NULLIF(1.4826 * baseline_mad, 0),
    0
)
~~~

The fabricated 0 in the anti-pattern tells dashboards "not anomalous" even though the formula is **undefined**.

## 10. PostgreSQL: Detecting Trends Without Losing Evidence

Suppose Monday order counts climb steadily over six weeks. One way to inspect trend is estimating the slope of order counts against **week index**, after **filtering `COMPLETE` periods and `NORMAL` days**, over the pre-target window:

~~~sql
WITH weeks AS (
    SELECT
        n.weeks_back,
        (9 - n.weeks_back)::double precision AS week_index,
        d.received_count::double precision AS y
    FROM generate_series(1, 8) AS n(weeks_back)
    LEFT JOIN dq_daily_counts AS d
      ON d.tenant_id = 'A'
     AND d.source_system = 'APP'
     AND d.source_region = 'NORTH'
     AND d.snapshot_id = 'DQ-SNAP-20261201'
     AND d.business_date =
         DATE '2026-11-30' - (n.weeks_back * 7)
     AND d.period_state = 'COMPLETE'
     AND d.calendar_class = 'NORMAL'
     AND d.expected_count > 0
),
fit AS (
    SELECT
        COUNT(y) AS n,
        REGR_SLOPE(y, week_index) AS slope_per_week,
        REGR_INTERCEPT(y, week_index) AS intercept
    FROM weeks
)
SELECT
    n,
    ROUND(slope_per_week::numeric, 2) AS slope_per_week,
    CASE
        WHEN n >= 6 AND slope_per_week IS NOT NULL
        THEN ROUND(
            (intercept + slope_per_week * 9)::numeric, 2
        )
        ELSE NULL
    END AS predicted_next_monday,
    CASE
        WHEN n < 6 THEN 'INSUFFICIENT_TREND_HISTORY'
        WHEN slope_per_week IS NULL THEN 'TREND_UNDEFINED'
        ELSE 'TREND_ESTIMATE_AVAILABLE'
    END AS trend_state
FROM fit;
~~~

**Explanation:**

- `week_index` increases chronologically: earliest week is 1, most recent is 8, target is 9.
- `REGR_SLOPE/REGR_INTERCEPT` performs **OLS** linear regression, which is not robust. One big outlier can pull the forecast.
- You need a **residual distribution / forecast interval** to declare anomalies, rather than just a predicted mean and an arbitrary cutoff.
- For percentage growth, non-linear structures, or changing cycles, consider alternative backtested models.
- If a week has `NO_ROW`, the query does not treat it as 0; period count drops and may yield `INSUFFICIENT_TREND_HISTORY`.
- If the target is a promotional day, a `NORMAL`-day trend cannot tell you "what it ought to be".

When a persistent structural shift occurs, **evaluate change points** and investigate business/system events before letting models adapt to the new level. Never let models retrain right after data was duplicated by a replay.

## 11. PostgreSQL: Defect Rates in Low-Exposure Groups

### 11.1. Counting Numerators, Denominators, and Ineligible Groups

~~~sql
SELECT
    tenant_id, source_system, source_region,
    business_date,
    defect_count,
    inspected_count,
    CASE
        WHEN period_state <> 'COMPLETE'
            THEN 'PERIOD_NOT_FINAL'
        WHEN inspected_count IS NULL
          OR defect_count IS NULL
            THEN 'MISSING_EXPOSURE_OR_DEFECT'
        WHEN inspected_count = 0
            THEN 'ZERO_EXPOSURE'
        WHEN inspected_count < 30
            THEN 'LOW_EXPOSURE'
        ELSE 'RATE_COMPARABLE'
    END AS rate_support_state,
    CASE
        WHEN period_state = 'COMPLETE'
         AND inspected_count > 0
         AND defect_count IS NOT NULL
        THEN ROUND(
            100.0 * defect_count / inspected_count, 2
        )
        ELSE NULL
    END AS observed_defect_rate_pct
FROM dq_daily_counts
WHERE snapshot_id = 'DQ-SNAP-20261201'
  AND business_date = DATE '2026-11-30'
ORDER BY tenant_id, source_system, source_region;
~~~

**Denominator 30 is only an illustrative policy.** Choose thresholds from expected variance, risk level, false-alert rate, and metric type. `LOW_EXPOSURE` groups still display **numerator, denominator, and observed rate**, yet **cannot automatically support a verdict like "50% defects is a reliable anomaly"**.

**Crucial:** `inspected_count=0` returns `observed_defect_rate_pct=NULL`. No defect rate can be measured with zero inspection opportunities; if the source owed data and 0 arrived, route to completeness/timeliness rules.

### 11.2. Smoothing With a Versioned Prior

Illustrative Beta(2,98) prior for a **binary defect rate**, computing posterior mean only when at least one transaction was inspected:

~~~sql
SELECT
    tenant_id, source_system, source_region,
    defect_count, inspected_count,
    CASE
        WHEN period_state = 'COMPLETE'
         AND inspected_count > 0
         AND defect_count IS NOT NULL
        THEN ROUND(
            100.0 * defect_count / inspected_count, 2
        )
        ELSE NULL
    END AS raw_defect_rate_pct,
    CASE
        WHEN inspected_count > 0
         AND defect_count IS NOT NULL
         AND period_state = 'COMPLETE'
        THEN ROUND(
            100.0 * (defect_count + 2.0)
            / (inspected_count + 100.0), 2
        )
        ELSE NULL
    END AS smoothed_posterior_mean_pct,
    CASE
        WHEN period_state <> 'COMPLETE'
            THEN 'PERIOD_NOT_FINAL'
        WHEN inspected_count IS NULL OR defect_count IS NULL
            THEN 'MISSING_EXPOSURE_OR_DEFECT'
        WHEN inspected_count = 0 THEN 'NO_OBSERVED_RATE'
        WHEN inspected_count < 30 THEN 'LOW_EXPOSURE'
        ELSE 'EXPOSURE_SUFFICIENT_FOR_POLICY_REVIEW'
    END AS support_state
FROM dq_daily_counts
WHERE snapshot_id = 'DQ-SNAP-20261201'
  AND business_date = DATE '2026-11-30';
~~~

**Limitation:** this is a **pedagogical posterior mean with a fixed prior**, not the probability an incident occurred. Never apply Beta(2,98) to other businesses/contexts without calibration; overdispersed count data may need different models. Never substitute posterior mean for the **observed** rate or mark PASS simply because shrinkage pulled the rate down.

### 11.3. Hierarchical Support Strategy

When an individual group lacks history:

1. Verify **semantic comparability** of the parent group: same source type, region, day type, metric, and period.
2. Compute the parent baseline **excluding the target point itself**; ideally prevent the tested group's volume from dominating the parent.
3. Choose an explainable pooling method, recording `baseline_level='REGION'`, `group_support`, `parent_support`, and policy version.
4. If the parent group lacks samples or differs in purpose, return `NO_VALID_PARENT_BASELINE`.
5. Monitor **systematic bias** between the child group and parent; if persistently different, switch to a dedicated group baseline once data suffices.

Never take **absolute average counts** of large stores and apply them to small stores without normalizing for **exposure/scale/operating hours**.

## 12. Java 17+: Seasonal Detector Avoiding Zero-Division and Missing-as-Zero

The Java example uses the last eight weeks on the **same weekday**, requiring at least six `COMPLETE` and `NORMAL` historical periods. Other states are preserved distinctly; the algorithm never auto-labels an unusual number as a confirmed data error.

~~~java
import java.time.LocalDate;
import java.util.ArrayList;
import java.util.Arrays;
import java.util.HashSet;
import java.util.List;
import java.util.Set;

enum SeasonalState {
    ANOMALY_CANDIDATE,
    IN_RANGE,
    TARGET_NOT_FINAL,
    SPECIAL_CALENDAR_REVIEW,
    INSUFFICIENT_SEASONAL_HISTORY,
    ZERO_MAD_REVIEW
}

record DailyObservation(
        LocalDate businessDate,
        Long observedCount,
        boolean complete,
        boolean normalCalendar) {}

record SeasonalDecision(
        SeasonalState state,
        int comparableHistoryDays,
        Double baselineMedian,
        Double mad,
        Double robustZ,
        String reasonCode) {}

final class RobustSeasonalDetector {
    private static final int LOOKBACK_WEEKS = 8;
    private static final int MIN_HISTORY_DAYS = 6;
    private static final double Z_THRESHOLD = 3.5;
    private static final double MAD_SCALE = 1.4826;

    private static double median(double[] input) {
        if (input.length == 0) {
            throw new IllegalArgumentException("Empty sample");
        }
        double[] v = input.clone();
        Arrays.sort(v);
        int middle = v.length / 2;
        return v.length % 2 == 1
                ? v[middle]
                : (v[middle - 1] + v[middle]) / 2.0;
    }

    static SeasonalDecision evaluate(
            DailyObservation target,
            List<DailyObservation> historical) {
        if (target == null || target.businessDate() == null
                || historical == null) {
            throw new IllegalArgumentException(
                    "Target date and history are required");
        }
        if (target.observedCount() != null
                && target.observedCount() < 0) {
            throw new IllegalArgumentException("Negative count");
        }

        if (!target.complete()
                || target.observedCount() == null) {
            return new SeasonalDecision(
                    SeasonalState.TARGET_NOT_FINAL, 0,
                    null, null, null, "TARGET_NOT_COMPLETE");
        }
        if (!target.normalCalendar()) {
            return new SeasonalDecision(
                    SeasonalState.SPECIAL_CALENDAR_REVIEW, 0,
                    null, null, null, "SPECIAL_DAY_NEEDS_OWN_BASELINE");
        }

        LocalDate t = target.businessDate();
        Set<LocalDate> seenDays = new HashSet<>();
        List<Double> values = new ArrayList<>();

        for (DailyObservation p : historical) {
            if (p == null || p.businessDate() == null) {
                continue;
            }
            // Same weekday, strictly weeks BEFORE target.
            if (!p.businessDate().isBefore(t)
                    || p.businessDate().isBefore(
                            t.minusWeeks(LOOKBACK_WEEKS))
                    || p.businessDate().getDayOfWeek()
                        != t.getDayOfWeek()) {
                continue;
            }
            if (!seenDays.add(p.businessDate())) {
                throw new IllegalArgumentException(
                        "Duplicate historical day in snapshot");
            }
            if (!p.complete() || !p.normalCalendar()
                    || p.observedCount() == null) {
                // Do not turn missing data into 0.
                continue;
            }
            if (p.observedCount() < 0) {
                throw new IllegalArgumentException(
                        "Negative historical count");
            }
            values.add(p.observedCount().doubleValue());
        }

        int n = values.size();
        if (n < MIN_HISTORY_DAYS) {
            return new SeasonalDecision(
                    SeasonalState.INSUFFICIENT_SEASONAL_HISTORY,
                    n, null, null, null, "NEEDS_MORE_SAME_WEEKDAY_DAYS");
        }

        double[] x = values.stream()
                .mapToDouble(Double::doubleValue).toArray();
        double center = median(x);
        double[] deviations = Arrays.stream(x)
                .map(v -> Math.abs(v - center)).toArray();
        double mad = median(deviations);

        if (mad == 0.0) {
            return new SeasonalDecision(
                    SeasonalState.ZERO_MAD_REVIEW,
                    n, center, mad, null,
                    "NO_VARIATION_TO_ESTIMATE_ROBUST_SCALE");
        }

        double z = (target.observedCount() - center)
                / (MAD_SCALE * mad);
        SeasonalState state = Math.abs(z) >= Z_THRESHOLD
                ? SeasonalState.ANOMALY_CANDIDATE
                : SeasonalState.IN_RANGE;
        return new SeasonalDecision(
                state, n, center, mad, z,
                state == SeasonalState.ANOMALY_CANDIDATE
                    ? "SCORE_EXCEEDS_REVIEW_THRESHOLD"
                    : "SCORE_WITHIN_POLICY_THRESHOLD");
    }
}
~~~

**Scope and limitations:**

- `target` and history must share the **same tenant × source × region × metric**, snapshot, and rule version. Those fields are omitted from `DailyObservation` for brevity, so the integration layer must enforce them. Mixing groups without recording pooling levels makes outputs untrustworthy.
- Selects only days on the **same weekday and prior to target**, up to 8 weeks. Never includes target or future data.
- `observedCount=null` is not 0. An explicit count of 0 confirmed `COMPLETE` by the source can be a valid 0.
- `HOLIDAY/PROMOTION` days do not use `NORMAL` baselines; the detector returns a special-day review status.
- `ZERO_MAD_REVIEW` never emits `z=0` or infinity; handle via business rules or alternative models.
- This detector works on **counts**; for defect rates, use numerators/denominators and proper uncertainty rather than taking a median of percentages where a 1-transaction day carries the same weight as a 1,000-transaction day.
- Before confirming alerts, check completeness, timeliness, duplicates, and business calendars. Java only emits a **candidate**.
- `double` suffices to illustrate ordinary counts; for large numbers exceeding exact float representation, verify bounds and numeric types.

### 12.1. Java Invocation Example

~~~java
import java.time.LocalDate;
import java.util.List;

DailyObservation target = new DailyObservation(
        LocalDate.of(2026, 11, 30), 40L, true, true);

List<DailyObservation> mondays = List.of(
        new DailyObservation(
                LocalDate.of(2026, 10, 19), 80L, true, true),
        new DailyObservation(
                LocalDate.of(2026, 10, 26), 90L, true, true),
        new DailyObservation(
                LocalDate.of(2026, 11, 2), 95L, true, true),
        new DailyObservation(
                LocalDate.of(2026, 11, 9), 100L, true, true),
        new DailyObservation(
                LocalDate.of(2026, 11, 16), 105L, true, true),
        new DailyObservation(
                LocalDate.of(2026, 11, 23), 110L, true, true)
);

SeasonalDecision decision =
        RobustSeasonalDetector.evaluate(target, mondays);

// decision.state() = ANOMALY_CANDIDATE
// decision.comparableHistoryDays() = 6
// decision.baselineMedian() = 97.5
// decision.mad() = 7.5
// decision.robustZ() approximately -5.17
~~~

The two omitted Mondays in the eight-week span had **no data**. Passing the six completed periods yields `n=6`, without padding two zeros into history.

## 13. Java 17+: Estimating Defect Rates With Sparse Observations

This second example separates **observed rate**, **smoothed posterior mean**, and **support-level state**.

~~~java
enum RateSupportState {
    ZERO_EXPOSURE,
    LOW_EXPOSURE,
    REVIEW_WITH_SUFFICIENT_EXPOSURE
}

record SmoothedRate(
        RateSupportState supportState,
        long defects,
        long inspected,
        Double observedRate,
        Double posteriorMean,
        double priorMean,
        double priorStrength) {}

final class SparseRateEstimator {
    static SmoothedRate estimate(
            long defects,
            long inspected,
            double priorMean,
            double priorStrength,
            long minExposureForReview) {

        if (inspected < 0 || defects < 0
                || defects > inspected
                || !Double.isFinite(priorMean)
                || priorMean < 0.0 || priorMean > 1.0
                || !Double.isFinite(priorStrength)
                || priorStrength <= 0.0
                || minExposureForReview < 1) {
            throw new IllegalArgumentException(
                    "Invalid counts or approved prior policy");
        }

        // Zero transactions: no observed defect rate.
        if (inspected == 0) {
            return new SmoothedRate(
                    RateSupportState.ZERO_EXPOSURE,
                    defects, inspected, null, null,
                    priorMean, priorStrength);
        }

        double raw = (double) defects / inspected;
        double posterior = (defects + priorMean * priorStrength)
                / (inspected + priorStrength);

        return new SmoothedRate(
                inspected < minExposureForReview
                    ? RateSupportState.LOW_EXPOSURE
                    : RateSupportState.REVIEW_WITH_SUFFICIENT_EXPOSURE,
                defects, inspected, raw, posterior,
                priorMean, priorStrength);
    }
}
~~~

Example:

~~~java
SmoothedRate tiny = SparseRateEstimator.estimate(
        1, 2, 0.02, 100.0, 30);
// tiny.observedRate() = 0.5 (50%)
// tiny.posteriorMean() ~ 0.02941 (2.94%)
// tiny.supportState() = LOW_EXPOSURE

SmoothedRate large = SparseRateEstimator.estimate(
        10, 100, 0.02, 100.0, 30);
// large.observedRate() = 0.1 (10%)
// large.posteriorMean() = 0.06 (6%)

SmoothedRate empty = SparseRateEstimator.estimate(
        0, 0, 0.02, 100.0, 30);
// empty.observedRate() = null, posteriorMean() = null
// empty.supportState() = ZERO_EXPOSURE
~~~

**Caution:**

- `priorMean=0.02`, `priorStrength=100`, and `minExposure=30` are **examples**, not universal constants. They require an owner, source, period, and rule version.
- A posterior mean of **2.94%** does not mean the group observed **2.94% defects**; the actual observation remains **1 out of 2**.
- This model does not compute intervals or SLA-breach probabilities. Calibration is required before triggering **auto-actions**.
- If a source lacks expected data, `ZERO_EXPOSURE` may indicate a source outage rather than "high quality".

## 14. Decision Workflow: From Deviation to Incident

~~~mermaid
flowchart TD
    A[Lock metric, grain, business date, snapshot/as-of] --> B[Reconcile expected calendar and completeness]
    B --> C{Period data ready?}
    C -->|NO_ROW / CHECK_ERROR| D[UNKNOWN / DATA_GAP: investigate source]
    C -->|PENDING| E[Wait for deadline; do not assign PASS]
    C -->|NOT_EXPECTED| F[Mark scheduled closure per contract]
    C -->|COMPLETE| G[Check calendar, trend, exposure]
    G --> H{Special day?}
    H -->|Yes| I[Dedicated baseline / business review]
    H -->|No| J[Select same-season history prior to target]
    J --> K{Sufficient periods & denominator?}
    K -->|No| L[LOW_SUPPORT: valid parent or inconclusive]
    K -->|Yes| M[Robust score / forecast interval]
    M --> N{Exceeds calibrated threshold?}
    N -->|No| O[IN_RANGE + continue monitoring]
    N -->|Yes| P[ANOMALY_CANDIDATE; do not auto-conclude defect]
    P --> Q[Check duplicates, deploys, holidays, source lag]
    Q --> R{DQ defect evidence?}
    R -->|Yes| S[INCIDENT: quarantine, fix source, backfill]
    R -->|Unclear| T[HUMAN_REVIEW / increase observation]
    S --> U[Before/after reconciliation, store run & rule version]
    T --> U
    L --> U
    D --> U
~~~

**Keep states distinct:**

| `detection_state` | What You May Do | What You Must Not Do |
| --- | --- | --- |
| `IN_RANGE` | Continue monitoring; persist baseline/score. | Do not claim data passed every quality dimension. |
| `ANOMALY_CANDIDATE` | Investigate business/system, prioritize by impact. | Do not auto-delete/alter records due to high scores. |
| `CONFIRMED_DQ_INCIDENT` | Quarantine/fix source/reprocess per approval. | Do not erase historical evidence. |
| `INSUFFICIENT_SEASONAL_HISTORY` | Use valid parent if sufficient, or gather more data. | Do not compute z-scores on 1–2 periods and assert certainty. |
| `LOW_EXPOSURE` | Report numerator/denominator and uncertainty. | Do not treat 1/2 as a confirmed long-term rate. |
| `ZERO_MAD_REVIEW` | Use absolute rules or alternative models. | Do not `COALESCE(z,0)` to report normal. |
| `SPECIAL_CALENDAR_REVIEW` | Compare to matching day type / business review. | Do not force holidays against ordinary weekday baselines. |
| `NO_ROW/PENDING/CHECK_ERROR` | Investigate completeness/timeliness or wait for SLA. | Do not assign 0, PASS, or FAIL prematurely. |

## 15. Evaluating Detectors and Preventing Alert Storms

### 15.1. Separate Detection Quality From Data Quality

A day flagged by a detector can be:

- **True positive for a DQ incident:** pipeline doubled records via replay, NULL fields spiked after schema change.
- **False positive:** legitimate holiday, promotion driving higher order counts.
- **False negative:** source silently dropped 5% over weeks; adaptive model absorbed it without alerting.
- **Unverifiable:** missing manifest, sparse history, or non-reproducible as-of.

**Incident labels** require authoritative sources, audits, or approved investigations—never treat the anomaly score itself as ground truth.

### 15.2. Metrics for Monitoring the Detector

| Metric | Numerator/Denominator or Unit | Meaning |
| --- | --- | --- |
| `candidate_alert_count` | Flagged group-periods. | Alerts generated. |
| `confirmed_incident_count` | Alerts confirmed as DQ incidents. | Operational effectiveness. |
| `alert_precision` | Confirmed DQ alerts / **adjudicated** alerts. | Do not count unreviewed alerts as wholly false; report backlog separately. |
| `incident_recall` | Flagged incidents / all verified incidents in evaluation set. | Needs labels for **unflagged** periods too. |
| `false_alert_rate` | False alerts over evaluable period-contexts. | Controls alert fatigue. |
| `baseline_coverage` | Group-periods with valid baseline / expected group-periods. | Surfaces sparse groups excluded from scoring. |
| `low_support_count` | Group-periods constrained by history/exposure. | Prevents hiding low coverage. |
| `missing_expected_period_count` | Expected days with `NO_ROW`. | Source may be completely down. |
| `calendar_override_count` | Versioned special-event periods. | Catches abuse of holiday tags. |
| `drift_alarm_count` | Sources/groups with sustained level shifts. | Tracks model/data contract shifts. |
| `incident_time_to_detect` | From incident start to alert creation. | Detection timeliness. |
| `review_backlog_age` | Age of unresolved alerts. | Prevents `LOW_SUPPORT/REVIEW` from piling up forever. |

When running a detector across **thousands of groups × multiple metrics**, a single fixed threshold can trigger hundreds of false alarms. Consider:

1. **Tiering severity by business impact** (e.g., sensitive identity errors may require immediate action).
2. Calibrated **distribution- and group-specific** thresholds; track a false-alert budget.
3. Requiring **persistence** (e.g., multiple consecutive periods) for low-risk cases, without delaying high-impact defects.
4. Multiple-testing/FDR control where statistically appropriate; never call robust z a p-value without calibration.
5. **Alerting on baseline shifts** and unscorable groups, not just anomaly counts.

### 15.3. Time-Respecting Backtesting

To evaluate a model on history:

- For each target date, use only data/event calendars **known prior to that day's as-of**.
- Never use corrections ingested weeks later without marking restatement.
- Never drop hard/missing-data days to artificially inflate precision.
- Split **chronologically**, never randomly shuffling past and future days when learning trend baselines.
- Test **holidays, Lunar New Year, promo weeks, DST transitions** on multi-region sources.
- Include incident ground truth **outside days the detector flagged** to measure recall.
- Report performance by **source/tenant/scale**; a model performing well on big groups may fail on sparse ones.

### 15.4. Model Drift Differs From Data Drift

| Type | Example | Investigation Direction |
| --- | --- | --- |
| **Data distribution drift** | Shopping hours shift to evening due to user behavior. | Controlled baseline update if genuine shift. |
| **Concept/relationship change** | Defect rate varies by batch size due to new pipeline. | Revisit features, rules, and thresholds. |
| **Schema/contract drift** | Source renames status `SUCCESS` to `DONE`; validity rules fail. | Fix contract/mapping, not merely widening thresholds. |
| **Observation drift** | Late data grows; days are only 80% complete when detector runs. | Fix completeness/watermarks prior to anomaly scoring. |
| **Seasonality shift** | Holidays shift, lunar calendar moves. | Update calendar version and backtest. |
| **Adversarial/duplicate contamination** | Replays inflate baseline counts after repeated backfills. | Enforce uniqueness; keep pre-incident baselines. |

Never assume every drift is an incident, nor "legitimize" drift just by auto-retraining. Require business evidence, owners, and validation on an independent window.

## 16. Operating SQL/Java in a Real Pipeline

### 16.1. At Ingestion

1. Preserve **raw event ID, tenant/source, `event_at`, `gateway_received_at`, batch/run ID**.
2. Parse timestamps in the right timezone; derive **`business_date`** per contract.
3. Enforce **uniqueness** of logical events while logging raw receipts/replays separately.
4. Measure **completeness, schema validity, referential integrity, and readiness SLAs** on base data.
5. Never emit `COMPLETE` metrics while batches remain open or manifests unclosed.

### 16.2. At Metric Aggregation

1. Select versioned **metric definitions and grain**.
2. Aggregate **numerators + denominators**, not rates alone; store `eligible/inspected_count`.
3. Generate **expected calendars** from registries, not merely days with data.
4. Close snapshots/as-of, recording `calendar_version`, `metric_version`, and per-period states.
5. Check upstream count discrepancies, missing periods, and source outages.

### 16.3. At Detection

1. Confirm target eligibility and separate special days.
2. Select **matching seasonal history**, strictly prior to target, `COMPLETE` periods only.
3. Use **trend/forecast** models when level shifts have evidence.
4. Check **period counts, exposure, and robust scale**; emit ineligible statuses rather than fake scores.
5. For sparse groups, consider appropriate **parent levels** or posteriors/intervals, logging model support.
6. Emit **`ANOMALY_CANDIDATE`**, then inspect sources, deployments, promo calendars, and duplicates.

### 16.4. At Incident Handling

1. **Scope:** tenant/source/region, timeframe, metric, severity, and downstream impact.
2. **Preserve evidence:** raw/manifest, baseline samples, scores, calendar state, data snapshot, model version.
3. **Reconcile causes:** real missing records, late pipelines, schema shifts, retries/replays, source outages, business events.
4. **Conditional quarantine:** quarantine records/flows strictly per approved rules; never delete valid data just because it fluctuated.
5. **Fix at source and idempotent backfill:** enforce logical keys, as-of states, late arrivals, and zero duplication.
6. **Re-evaluate and restate:** write results to a new snapshot without silently altering finalized history.
7. **Measure effectiveness:** false alerts, incident recall, coverage, recovery time, and remaining defective records.

## 17. Boundary Test Suite

| Case | Scenario | Expected Result |
| --- | --- | --- |
| T01 | Monday 40 orders, same-weekday median 97.5, MAD 7.5, 6 periods | Robust z ≈ **−5.17**, `ANOMALY_CANDIDATE` at 3.5 threshold. |
| T02 | Tuesday 40 orders, Tuesday median 30, MAD 1 | **High positive** score—opposite meaning from Monday 40; investigate spike. |
| T03 | 7 historical periods all equal 10 | `ZERO_MAD_REVIEW`, no division by 0. |
| T04 | Exactly 5 COMPLETE periods when policy requires ≥6 | `INSUFFICIENT_SEASONAL_HISTORY`. |
| T05 | One historical day has no row | Not treated as 0; valid period count drops. |
| T06 | Target day is `PENDING` | `TARGET_NOT_FINAL`; do not alert drop while batch is open. |
| T07 | Target day `COMPLETE`, count 0, source expected active | Potentially major incident; included in count evaluation. |
| T08 | Target day is `PROMOTION` | `SPECIAL_CALENDAR_REVIEW` or dedicated promotion baseline. |
| T09 | Lunar New Year shifts dates annually | Use versioned calendar; never compare fixed Gregorian dates blindly. |
| T10 | Counts rise steadily by 10 orders/week | Evaluate trend rather than comparing solely to old mean. |
| T11 | Broker replay raises raw receipts while logical events stay flat | Alert uniqueness/replay, not genuine demand growth. |
| T12 | Group with 1 defect / 2 transactions | 50% observed, `LOW_EXPOSURE`; never infer long-term rate automatically. |
| T13 | Group with 0 defects / 0 transactions | Rate undefined, `ZERO_EXPOSURE`; check source expectations. |
| T14 | Beta(2,98) posterior with 1 defect / 2 | \((1+2)/(2+100)≈2.94\%\), **not** the observed rate. |
| T15 | Parent baseline from a source 100x larger without exposure normalization | `NO_VALID_PARENT_BASELINE` or scale-normalize prior to pooling. |
| T16 | Pooled mean: group 1 period mean 12, parent 10, κ=4 | 10.4; record pooling-support flag, not proof of true value. |
| T17 | Baseline computed including target | **Invalid** backtest/leakage; exclude target from training. |
| T18 | Baseline pulls corrections arriving after historical as-of | Non-reproducible; require exact snapshot/version. |
| T19 | Thousands of independent alerts when lowering thresholds | Track false-alert budget/multiple testing; do not equate every outlier with an incident. |
| T20 | Source vanishes with zero metric rows | Expected grid still shows `NO_ROW`; never turn lost source into "0 anomalies". |
| T21 | DST day shortened to 23 hours, hourly metric | Do not assume 24 identical slots; normalize time windows. |
| T22 | p95 latency computed only on ready events | Must also expose overdue backlog rather than a rosy p95. |
| T23 | High-severity error day with one observation | Absolute rules can still fire incidents; `LOW_SUPPORT` does not mask everything. |
| T24 | Metric count = 0 during `NOT_EXPECTED` planned shutdown | Do not emit outage alerts against operating schedule. |

## 18. Hands-On Exercises

### Scenario A: Weekday and MAD

Store A has six `COMPLETE`, `NORMAL` Monday periods with logical order counts: **80, 90, 95, 100, 105, 110**. The target Monday has only **40 orders**.

**Tasks:**

1. Compute the historical median.
2. Compute the six absolute deviations and MAD.
3. Compute the robust z-score using factor 1.4826.
4. At threshold `|z| ≥ 3.5`, what is the initial state? Can we conclude the source is defective?
5. If the target date is a holiday/promotion, what must change?
6. If two of the six weeks were incomplete while policy requires 6 periods, can those two missing periods be replaced with 0?
7. If average order volume grows by 10 orders per week, is a median baseline still enough to forecast the target?

### Scenario B: Sparse Observations

All three groups below are `COMPLETE`:

| Group | Invalid | Inspected | Raw Rate |
| --- | ---: | ---: | ---: |
| A | 1 | 2 | 50% |
| B | 10 | 100 | 10% |
| C | 0 | 0 | Undefined |

Assume illustrative prior Beta(2,98) and a review-support threshold of **30 inspected**.

**Tasks:**

1. Classify support states for A, B, and C.
2. Compute posterior means for A and B.
3. For C, can we report "0% defects" or "2% observed defects"?
4. Why not apply one 15% raw-rate threshold across all groups and penalize A automatically?
5. Can a regional baseline apply to A if stores in the region differ 100x in scale?
6. If A has one transaction with a severe monetary error, should it be ignored due to `LOW_EXPOSURE`?
7. If source B resends all 100 records, specify the check needed to avoid counting 20 defects / 200 transactions **as new data**.

### Scenario C: Missing Days and Expected Calendar

A POS source must send one batch daily by **06:00 the next morning**. At a chosen `as_of`:

| Date | Metric Row | Period State | Received Count | Operating Schedule |
| --- | --- | --- | ---: | --- |
| Nov 01 | Yes | COMPLETE | 100 | NORMAL |
| Nov 02 | No | — | — | NORMAL, mandatory delivery |
| Nov 03 | Yes | PENDING | NULL | NORMAL |
| Nov 04 | Yes | COMPLETE | 0 | NORMAL, expected active |
| Nov 05 | Yes | NOT_EXPECTED | 0 | Approved SHUTDOWN |
| Nov 06 | Yes | CHECK_ERROR | NULL | NORMAL |

**Tasks:**

1. Why does Nov 02 differ from Nov 04?
2. Which day is a **confirmed 0**, and which is **unobserved**?
3. What facts determine whether Nov 03 is past its deadline?
4. Can all six days be used to compute a baseline mean as 100, 0, 0, 0, 0, 0?
5. If the source vanishes on Nov 02 with zero rows, will a direct `GROUP BY` on the metric table catch it?
6. If the source backfills Nov 02 next month, can the old snapshot's "on-time" SLA verdict be retroactively flipped to PASS?

### Scenario D: Production Detector Design

A platform measures schema invalid rate by **tenant × connector × day** across over 5,000 groups. Many new connectors have sparse data; this month has promotions boosting traffic while an API change increased invalid rates on some connectors.

**Tasks:**

1. Propose at least six metadata fields to reproduce an anomaly decision.
2. Distinguish solutions for **seasonality**, **trend**, **`LOW_EXPOSURE`**, **`NO_DATA`**, and **`CONTRACT_DRIFT`**.
3. Propose three metrics showing whether the detector is masking errors via small groups or over-alerting.
4. Explain how to select a parent baseline without imposing a large group's absolute counts on a small group.
5. Why must labeled samples include periods the detector did not flag?
6. Write the workflow before and after confirming an actual API schema change.

### Suggested Answers

**Scenario A**

1. Median = \((95+100)/2=\mathbf{97.5}\).
2. Deviations: **17.5, 7.5, 2.5, 2.5, 7.5, 12.5**; their median = **7.5**.
3. \(z=(40-97.5)/(1.4826×7.5)\approx\mathbf{-5.17}\).
4. **`ANOMALY_CANDIDATE`**, error unconfirmed; reconcile `COMPLETE` status, calendar, logical event count, source, and late data.
5. Use a **matching special-event baseline** with enough history or route to business review; never compare directly against `NORMAL`.
6. **No.** Only four valid periods remain → **`INSUFFICIENT_SEASONAL_HISTORY`** when policy requires six; NULL is not 0.
7. An upward trend causes a median baseline to lag; consider trend/seasonal forecast models and backtest before setting thresholds.

**Scenario B**

1. A is **`LOW_EXPOSURE`**; B has 100 opportunities, meeting the illustrative review tier; C is **`ZERO_EXPOSURE`**.
2. A: \((1+2)/(2+100)=\mathbf{2.94\%}\) (approx). B: \((10+2)/(100+100)=\mathbf{6\%}\).
3. **No.** With zero observations, defect rate is **undefined**; a 2% prior mean (if modeled) is not an observed rate.
4. 1/2 is highly volatile; expose uncertainty, transaction-count support, and impact-based thresholds. Severe defects still trigger absolute rules.
5. Do not pool raw counts across 100x scale differences; use **exposure-normalized rates**, comparable parents, and check calibration.
6. **No.** Critical value-defect rules may require immediate quarantine/escalation regardless of sample size.
7. Use logical event/idempotency keys, source/run IDs, compare received receipts to unique events, and check replays/duplicates; never treat resends as new transactions.

**Scenario C**

1. Nov 02 is **`NO_ROW`**: unknown whether data exists/arrived; Nov 04 is **`CONFIRMED_ZERO`** after a `COMPLETE` period, potentially an outage since activity was expected.
2. Nov 04 is confirmed 0; Nov 02 is unobserved; Nov 03/06 lack confirmed counts in their respective states; Nov 05 is `NOT_EXPECTED`, so 0 is not an outage.
3. Needs **timezone-aware `as_of`**, next-day deadline, and manifest status; if before 06:00 next day, still PENDING, otherwise evaluate per approved SLA.
4. **No.** Only Nov 01 and Nov 04 have `COMPLETE` counts on expected-active days. Coercing NULL, pending, and shutdowns to 0 corrupts the baseline.
5. **Not by grouping solely over present rows.** Use an `expected_grid` built from the registry of required dates/sources and `LEFT JOIN`.
6. **No.** Completeness can recover in a new snapshot, yet **on-timeness at the old `as_of`** cannot be turned into PASS retroactively; keep restatements.

**Scenario D**

1. Examples: `tenant/source/metric/rule_version`, `business_date`, `snapshot_id/as_of`, `calendar_version`, `baseline_window/support`, `baseline_level`, `model_version`, `observed/expected numerator-denominator`, `score/state`.
2. **Seasonality:** match same weekday/hour and holidays; **trend:** controlled forecast/drift checks; **`LOW_EXPOSURE`:** uncertainty/pooled models; **`NO_DATA`:** expected cadence/manifest; **`CONTRACT_DRIFT`:** inspect schema/rule mappings and reconcile deployments.
3. Examples: `baseline_coverage_pct`, `low_support_count`, `false_alert_rate`, `alert_precision`, `review_backlog_age`, and `missing_expected_period_count`.
4. Choose a parent with matching semantics and timeframe; compare **rates/exposure-normalized metrics** or models with scale offsets and log support; never apply a large parent's mean count to a tiny group.
5. To measure **incident recall / false negatives**, you must inspect unflagged periods too; labeling only alerts misses unflagged defects.
6. Before confirmation: keep `ANOMALY_CANDIDATE`, block auto-deletion, verify completeness/timeliness/calendar. After confirmation: open **`CONFIRMED_DQ_INCIDENT`**, fix contract or source, quarantine per policy, perform idempotent backfill, reconcile, and preserve versioned before/after outcomes.

## Key Takeaways

- **Strange values are not automatically defective data.** Seasonality, trends, holidays/Tet, and promotions create valid fluctuations; always check calendars and intended use.
- Lock **grain, event/business date, snapshot/as-of, expected cadence, and numerator/denominator** before measuring. **`NO_ROW`, `PENDING`, `CHECK_ERROR`, `NOT_EXPECTED`, and `COMPLETE_ZERO`** are distinct states.
- Seasonal baselines should use strictly **completed historical periods of the same day type prior to target**. Median/MAD provide robustness, yet **zero MAD or missing periods** must never emit fake zero scores.
- **Groups with few periods** differ from **groups with few observation opportunities**; a 1/2 rate must appear alongside support/uncertainty. Beta smoothing and partial pooling require validated priors/parents and must never substitute for observed defect counts.
- **Genuine trends** make fixed baselines stale; **defect-induced drift** can also be learned by overly fast adaptive models. Keep rule versions, backtest chronologically, and reconcile against business/system events.
- `ANOMALY_CANDIDATE` is strictly an **investigation signal**; confirmed incidents require evidence. Track false alerts, incident recall, baseline coverage, low support, and recoverability.
- SQL/Java in `DATA_QUALITY` must preserve **expected schedules, denominators, inspection states, provenance, and snapshots**, uniting **completeness, validity, accuracy, consistency, uniqueness, and timeliness** rather than "beautifying" numbers by dropping hard cases.
