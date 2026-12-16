# Choosing Absolute, Relative, and Dynamic Thresholds

In **DATA_QUALITY**, a metric becomes operationally useful only when rules answer: **what level warrants attention, what level triggers an alert, and when must the pipeline halt to prevent spreading defective data?** The same 1.2% error rate can be a critical risk for financial transactions yet ordinary fluctuation for a seasonal data source. Selecting a **threshold** must derive from business goals, the nature of the quality dimension, metric reliability, and dataset stability.

This lesson in the **Measurement Models** chapter distinguishes **absolute**, **relative**, and **dynamic** thresholds; it guides how to select, calculate, verify, and integrate them into quality monitoring across **completeness, validity, accuracy, consistency, uniqueness, and timeliness**. Learners will practice with violation rates, historical baselines, and PostgreSQL/Java 17 implementations.

## 1. Learning Objectives

After this lesson, learners will be able to:

1. Describe the characteristics, benefits, limitations, and use cases of the three threshold types.
2. Distinguish **metric value**, **threshold**, **violation direction**, **severity**, and **breach action**.
3. Compute absolute differences in **percentage points** and relative changes as **percentage change vs. baseline**, avoiding confusion between the two.
4. Establish dynamic thresholds from historical windows using **median and median absolute deviation (MAD)**, and recognize conditions where the model becomes unreliable.
5. Implement sample checks in **SQL and Java**, handling zero denominators, insufficient history, late arrivals, and rule versioning.
6. Design alert policies disciplined enough not to turn normal fluctuations into floods of false alarms.

## 2. First: Define the Metric and Violation Direction

Suppose the system evaluates validity of the **amount_vnd** column in paid orders. Rule: amount must not be negative. After evaluating each record, we have:

- **N**: count of eligible records scored as PASS or FAIL.
- **F**: count of records scoring FAIL under the defined rule.
- **U**: count of UNKNOWN records, e.g., accuracy cannot be scored because a reconciliation source is missing.
- **R = F / N**: *failure rate*, defined only when N > 0.
- **P = (N − F) / N**: *pass rate* when PASS/FAIL partition all of N.

R is a **lower-is-better** metric; P is **higher-is-better**. For "error rate greater than 1%," the alert condition is **R > 0.01**, not **R < 0.01**. For "completeness below 99%," the condition is **P < 0.99**.

A record missing a mandatory value may be **FAIL for completeness**, while simultaneously **UNKNOWN for validity on present values**. For accuracy or consistency, missing reference sources require a separate **evaluation coverage** metric. Never inflate pass rates by dropping UNKNOWN from the denominator without disclosing U.

| Threshold Component | Question to Answer | Example |
|---|---|---|
| **Metric** | Which quantity and unit are measured? | Rate of orders with negative amounts |
| **Population** | Which records are in scope? | PAID orders per business date |
| **Direction** | Is higher or lower worse? | Failure rate: higher is worse |
| **Operator** | Compare using >, >=, <, or <=? | Alert if R > 1% |
| **Threshold value** | What is the cutoff? | 0.01 (i.e., 1%) |
| **Time/window** | Which window, and is it finalized? | Local business date; FINAL results |
| **Minimum evidence** | Are sample size and evidence sufficient? | At least 100 evaluated rows |
| **Action** | What happens upon breach? | Alert data owner, quarantine bad records, or pause export |

An alert threshold is a **signal-handling rule**, not what makes a specific record invalid. A record with **amount_vnd = −50** violates the hard rule regardless of whether the overall error rate has reached the threshold.

## 3. Absolute Thresholds: A Predefined Fixed Cutoff

An **absolute threshold** compares an observed value against a **fixed number tied to a policy version**. That number can apply to individual record values, error counts, or a rate.

Examples:

- **Record-level rule:** amount_vnd >= 0. Any negative number is a violation, independent of history.
- **Count threshold:** alert when more than 10 orders have wrong amounts in a 1-hour window.
- **Rate threshold:** alert when the invalid-order rate is **greater than 1%** per day.
- **Timeliness threshold:** record ingestion latency must not exceed 15 minutes per SLA.

**Strengths:** intuitive, easy to verify, predictable; well suited to **business commitments, regulatory requirements, SLA contracts**, or invariant boundaries (e.g., non-negative quantities, globally unique keys).

**Limitations:** fixed cutoffs can be overly sensitive or overly lax when volume, distributions, or source behavior shift. For instance, **10 errors in 100 rows = 10%**, while **10 errors in 1,000,000 rows = 0.001%**. Two periods with identical error counts can have vastly different error rates.

If using **absolute error counts**, pair them with error rates and volume; if using **rates**, still keep a **critical-risk guardrail** by count or defect type. For a duplicate transaction causing double payment, do not wait for the duplicate rate to exceed a percentage threshold before acting.

## 4. Relative Thresholds: Comparing Against a Reference Point

A **relative threshold** evaluates **change relative to a reference point**: the previous period, a historical average, a control group, or an equivalent dataset.

Suppose yesterday's error rate was **0.3%**, and today's is **1.2%**.

**Absolute difference in percentage points**:

\[
\Delta_{pp} = (1.2\% - 0.3\%) = 0.9 \text{ percentage points}
\]

**Relative increase compared to the baseline**:

\[
\Delta_{rel} = \frac{1.2\%-0.3\%}{0.3\%}\times100\% = 300\%
\]

**Change factor**:

\[
\text{Factor} = \frac{1.2\%}{0.3\%} = 4
\]

The three figures—**0.9 percentage points**, **300%**, and **4× higher**—express three different views of the same change. State the exact meaning clearly in dashboards and alerts.

Illustrative relative policy:

> Alert if **current failure rate > 1.5 × previous period's failure rate** and both periods have sufficient denominator size.

In the example, 1.2% > 1.5 × 0.3% = 0.45%, so it alerts. This threshold is sensitive to sudden jumps even when both levels sit well below a high absolute limit.

### 4.1. Strengths and Limitations

Relative thresholds are helpful when **systems have different baselines**. For example, source A runs stably at 0.1% errors while source B runs at 0.6%; a shared 1% cutoff would miss a fivefold spike in A.

However, when the reference is near **0**, relative percentage increases become huge or undefined. If yesterday had **0 errors**, division by zero must not report "infinite % increase" and trigger automated severity decisions. You can:

1. Use **absolute difference** (percentage points) paired with a minimum error-rate floor.
2. Require a **minimum error count** or minimum sample-size condition.
3. Switch to dynamic thresholds with a model suited to rare probabilities.
4. Emit **BASELINE_UNAVAILABLE** if the prior period had no eligible records.

Also distinguish "vs. yesterday" from "vs. same weekday last week": those two baselines can yield different decisions if traffic has **seasonality** or special business calendars.

## 5. Dynamic Thresholds: Adapting from Historical Data

A **dynamic threshold** adapts to a metric's **historical baseline distribution**, instead of fixing one number for all times. Options include mean and standard deviation, median and MAD, historical quantiles, EWMA, or controlled change-point detection models.

Example for a lower-is-better **failure rate**:

\[
T_{\mathrm{upper}} = \mathrm{median}(R_{\mathrm{history}})
  + k \times 1.4826 \times \mathrm{MAD}(R_{\mathrm{history}})
\]

Where:

\[
\mathrm{MAD} = \mathrm{median}(
  |R_i - \mathrm{median}(R_{\mathrm{history}})|
)
\]

- **R_i** is the failure rate of a historical period that is **FINAL** and comparable.
- **k** is a sensitivity multiplier chosen by the responsible team; e.g., **k = 3**.
- **1.4826** is the constant commonly used to relate MAD to the standard deviation of a normal distribution under suitable assumptions. It is **not** a universal false-alarm probability guarantee for arbitrary distributions.
- **Alert** when current R > T_upper and conditions on sample size, coverage, and baseline stability are met.

Median and MAD are less distorted by a few anomalous periods than **mean ± k × standard deviation**. Still, this formula **does not automatically fit every rate**: when many periods have 0% errors, MAD can equal 0. For rare-defect datasets, binomial models, p-charts, confidence intervals, or business-defined floor thresholds may be needed.

### 5.1. Do Not Let the Threshold Learn from the Day Being Tested

Suppose we evaluate **2026-12-09** against a baseline of **2026-12-02–08**. When computing T_upper for Dec 09, exclude **Dec 09 itself** from the baseline. Including an anomalous day in its own baseline pulls the threshold up and suppresses the alert.

Use only **FINAL** periods with the same metric version, unit, and filtering rules, with sufficient sample sizes and free from schema or policy breaks. For backfills, record which baseline version was active when the alert fired.

### 5.2. Seasonality and Structural Changes

If pipelines see heavy weekend load, compute baselines from **matching days of the week** or matching load tiers instead of pooling all days under one threshold. When a service deploys a new version that shifts data distributions, **re-initializing the baseline** with data-owner approval may be warranted.

Dynamic thresholds risk **normalizing poor quality** if history contains persistent defects. A system consistently running at 4% invalid records will not trigger a dynamic anomaly, even while violating a **1% business goal**. Therefore, dynamic thresholds should usually **complement**, not replace, hard limits.

## 6. Comparison to Guide Selection

| Criterion | Absolute | Relative | Dynamic |
|---|---|---|---|
| Comparison baseline | Fixed number from policy | Specific reference period or group | Historical distribution per chosen method |
| Best suited for | Business limits, SLAs, critical errors | Catching step-changes vs. baseline | Monitoring context- and season-aware shifts |
| Explainability to operators | Very intuitive | Must state reference and calculation | Must explain baseline, method, and version |
| When history is insufficient | Still usable | Missing reference period → cannot evaluate | Insufficient history → cannot compute |
| Main risks | Cutoff out of sync with load or new context | Division by zero, sensitive to noisy reference | Polluted baseline, threshold drift, sudden spikes |
| Example | R > 1% | R > 1.5 × R_yesterday | R > 7-day_median + 3 × 1.4826 × 7-day_MAD |

**No single threshold type is best in all situations.** A sound approach is usually a combination: **absolute thresholds** to protect mandatory requirements, **relative thresholds** to detect sudden jumps, and **dynamic thresholds** to spot deviations against controlled historical trends.

## 7. Numerical Walkthrough: Same Metric, Three Thresholds

Consider **invalid rows per 1,000 evaluated rows**:

\[
\text{failures per 1,000} = 1,000 \times \frac{F}{N}
\]

One row is one unit of observation scored **PASS/FAIL**. UNKNOWN is reported separately and excluded from N. The past seven days are **FINAL** data, sharing the same definition and rules, each with 1,000 eligible rows:

| Date (Dec 2026) | Evaluated Rows N | Failed Rows F | Failures per 1,000 Rows |
|---|---:|---:|---:|
| Dec 02 | 1,000 | 2 | 2 |
| Dec 03 | 1,000 | 4 | 4 |
| Dec 04 | 1,000 | 3 | 3 |
| Dec 05 | 1,000 | 5 | 5 |
| Dec 06 | 1,000 | 4 | 4 |
| Dec 07 | 1,000 | 3 | 3 |
| Dec 08 | 1,000 | 3 | 3 |
| **Dec 09 (current)** | **2,000** | **24** | **12** |

Current day: **24 / 2,000 = 1.2%**, or **12 failures per 1,000 rows**.

### 7.1. Applying Absolute Thresholds

Suppose the data owner set two alert cutoffs:

- **Error count > 10** per day → **ALERT** since 24 > 10.
- **Error rate > 1%** → **ALERT** since 1.2% > 1%.

Note on the count threshold alone: today's volume of 2,000 rows is double each baseline day, so raw error counts cannot be compared directly without context. The volume-normalized 1.2% rate is better suited for comparison.

### 7.2. Applying a Relative Threshold

The previous day (Dec 08) had **3/1,000 = 0.3%**. The current day has **1.2%**:

- Increased by **0.9 percentage points**.
- Relative increase of **300%**.
- Equals **4×** the prior day's rate.

With an alert rule of current rate **> 1.5×** yesterday, the outcome is **ALERT**.

### 7.3. Applying a Dynamic Threshold

The seven sorted historical rates: **2, 3, 3, 3, 4, 4, 5** (per 1,000).

- **Median = 3** errors per 1,000.
- Absolute deviations from 3: **1, 1, 0, 2, 1, 0, 0**.
- Sorted deviations: **0, 0, 0, 1, 1, 1, 2**, so **MAD = 1**.
- With k = 3, upper threshold:

\[
T = 3 + 3\times1.4826\times1 = 7.4478
\]

The current day has **12 errors/1,000**, greater than **7.4478**, so **ALERT**.

| Mechanism | Illustrative Threshold | Current Value | Outcome |
|---|---|---|---|
| Absolute by count | F > 10 | F = 24 | ALERT |
| Absolute by rate | R > 1% | R = 1.2% | ALERT |
| Relative | R > 1.5 × 0.3% = 0.45% | R = 1.2% | ALERT |
| Dynamic via MAD | Errors/1,000 > 7.4478 | 12 | ALERT |

The thresholds here are **chosen to illustrate the calculations**. There is no basis to treat 1%, 1.5×, or k = 3 as universal safe defaults. For **higher-is-better** metrics like completeness, reverse the direction: evaluate drops relative to the reference or use a **lower threshold**.

## 8. PostgreSQL Practice: Evaluating All Three Thresholds Together

The PostgreSQL query below generates 8 days of data and computes:

- Error count and error rate for Dec 09, 2026.
- Absolute checks **F > 10** and **R > 1%**.
- Relative comparison against **Dec 08**.
- Median and MAD from **Dec 02–08**, then comparison against the dynamic threshold.

Baseline days are tagged **FINAL**. Expressing rates as **errors per 1,000 rows** keeps small rates readable. The dynamic check returns **UNKNOWN** if fewer than 7 periods exist, sample sizes are too small, or MAD equals 0; in that case operators apply the defined fallback rule.

~~~sql
WITH daily (
    business_date, evaluated_rows, failed_rows, unknown_rows, state
) AS (
    VALUES
        (DATE '2026-12-02', 1000, 2, 0, 'FINAL'),
        (DATE '2026-12-03', 1000, 4, 0, 'FINAL'),
        (DATE '2026-12-04', 1000, 3, 0, 'FINAL'),
        (DATE '2026-12-05', 1000, 5, 0, 'FINAL'),
        (DATE '2026-12-06', 1000, 4, 0, 'FINAL'),
        (DATE '2026-12-07', 1000, 3, 0, 'FINAL'),
        (DATE '2026-12-08', 1000, 3, 0, 'FINAL'),
        (DATE '2026-12-09', 2000, 24, 0, 'FINAL')
),
rates AS (
    SELECT
        business_date, evaluated_rows, failed_rows,
        unknown_rows, state,
        1000.0 * failed_rows / NULLIF(evaluated_rows, 0)
            AS failed_per_1000
    FROM daily
    WHERE evaluated_rows >= failed_rows
      AND failed_rows >= 0
),
baseline AS (
    SELECT *
    FROM rates
    WHERE business_date >= DATE '2026-12-02'
      AND business_date < DATE '2026-12-09'
      AND state = 'FINAL'
      AND evaluated_rows >= 100
),
baseline_center AS (
    SELECT
        COUNT(*) AS baseline_days,
        percentile_cont(0.5) WITHIN GROUP (
            ORDER BY failed_per_1000::double precision
        ) AS median_per_1000
    FROM baseline
),
baseline_mad AS (
    SELECT
        percentile_cont(0.5) WITHIN GROUP (
            ORDER BY ABS(
                b.failed_per_1000::double precision
                - c.median_per_1000
            )
        ) AS mad_per_1000
    FROM baseline AS b
    CROSS JOIN baseline_center AS c
),
current_day AS (
    SELECT * FROM rates
    WHERE business_date = DATE '2026-12-09'
),
previous_day AS (
    SELECT * FROM rates
    WHERE business_date = DATE '2026-12-08'
      AND state = 'FINAL'
),
evaluated AS (
    SELECT
        t.failed_rows,
        t.evaluated_rows,
        t.failed_per_1000 AS current_per_1000,
        p.failed_per_1000 AS previous_per_1000,
        c.baseline_days,
        c.median_per_1000,
        m.mad_per_1000,
        CASE
            WHEN c.baseline_days >= 7
             AND m.mad_per_1000 > 0
             AND t.evaluated_rows >= 100
            THEN c.median_per_1000
                 + 3.0 * 1.4826 * m.mad_per_1000
            ELSE NULL
        END AS dynamic_upper
    FROM current_day AS t
    CROSS JOIN previous_day AS p
    CROSS JOIN baseline_center AS c
    CROSS JOIN baseline_mad AS m
)
SELECT
    failed_rows, evaluated_rows,
    ROUND(current_per_1000::numeric, 2) AS current_per_1000,
    ROUND(previous_per_1000::numeric, 2) AS previous_per_1000,
    ROUND(median_per_1000::numeric, 2) AS baseline_median,
    ROUND(mad_per_1000::numeric, 2) AS baseline_mad,
    ROUND(dynamic_upper::numeric, 2) AS dynamic_upper,
    CASE WHEN failed_rows > 10
        THEN 'ALERT' ELSE 'OK' END AS count_alert,
    CASE WHEN current_per_1000 > 10
        THEN 'ALERT' ELSE 'OK' END AS fixed_rate_alert,
    CASE WHEN previous_per_1000 IS NULL
               OR previous_per_1000 <= 0
        THEN 'UNKNOWN'
        WHEN current_per_1000 > 1.5 * previous_per_1000
        THEN 'ALERT' ELSE 'OK' END AS relative_alert,
    CASE WHEN dynamic_upper IS NULL
        THEN 'UNKNOWN'
        WHEN current_per_1000 > dynamic_upper
        THEN 'ALERT' ELSE 'OK' END AS dynamic_alert
FROM evaluated;
~~~

Expected output:

| failed_rows | evaluated_rows | current_per_1000 | previous_per_1000 | baseline_median | baseline_mad | dynamic_upper | count_alert | fixed_rate_alert | relative_alert | dynamic_alert |
|---:|---:|---:|---:|---:|---:|---:|---|---|---|---|
| 24 | 2,000 | 12.00 | 3.00 | 3.00 | 1.00 | 7.45 | ALERT | ALERT | ALERT | ALERT |

**Clarifications needed for real production data:**

1. **evaluated_rows** is the count of records with PASS/FAIL outcomes. **unknown_rows** must also be shown on dashboards so low coverage is not hidden; never treat UNKNOWN as "no errors."
2. Windows are determined by **event time, timezone, cutoff, and source version** before producing daily summary tables. In the sample query, those figures are already aggregated.
3. **The baseline excludes the current day**, taking only **FINAL** results with sufficient rows and matching definitions. If comparing to the previous day when that day is missing, `CROSS JOIN` returns no rows; in production use `LEFT JOIN` and **UNKNOWN** status.
4. When **MAD = 0**, the rule returns UNKNOWN to prevent collapsing the anomaly threshold to 0 or hugging the baseline too tightly. Use a fallback absolute threshold, binomial model, or manual investigation per process.
5. **>** vs. **>=**: a rate equal to the threshold in this example does **not** alert. Keep comparison operators consistent across SQL, Java, and dashboards.
6. If a period has tiny volume or surging UNKNOWN counts, **a low error rate does not mean good quality**; evidence may simply be insufficient.

For datasets receiving updates or deletes, snapshots/CDC or versioned tables are required to reproduce the baseline as of alert time. The SQL above illustrates an immutable daily-aggregated dataset.

## 9. Java 17 Practice: Same Data and Alert Decisions

Java can express all three models cleanly. The following example stores daily records, computes median/MAD on sorted values, and emits a dynamic decision only when **7 FINAL periods** exist, each with at least **100 records**, and MAD > 0.

~~~java
import java.time.LocalDate;
import java.util.List;
import java.util.Locale;
import java.util.Arrays;

public final class ThresholdExample {

    record DailyMetric(
        LocalDate day, int evaluated, int failed, boolean isFinal
    ) {
        double failuresPer1000() {
            if (evaluated <= 0 || failed < 0 || failed > evaluated) {
                throw new IllegalArgumentException("Invalid counts");
            }
            return 1000.0 * failed / evaluated;
        }
    }

    static double median(double[] data) {
        if (data.length == 0) {
            throw new IllegalArgumentException("Empty baseline");
        }
        double[] copy = Arrays.copyOf(data, data.length);
        Arrays.sort(copy);
        int n = copy.length;
        return (n % 2 == 1)
            ? copy[n / 2]
            : (copy[n / 2 - 1] + copy[n / 2]) / 2.0;
    }

    public static void main(String[] args) {
        List<DailyMetric> history = List.of(
            new DailyMetric(LocalDate.of(2026, 12, 2), 1000, 2, true),
            new DailyMetric(LocalDate.of(2026, 12, 3), 1000, 4, true),
            new DailyMetric(LocalDate.of(2026, 12, 4), 1000, 3, true),
            new DailyMetric(LocalDate.of(2026, 12, 5), 1000, 5, true),
            new DailyMetric(LocalDate.of(2026, 12, 6), 1000, 4, true),
            new DailyMetric(LocalDate.of(2026, 12, 7), 1000, 3, true),
            new DailyMetric(LocalDate.of(2026, 12, 8), 1000, 3, true)
        );
        DailyMetric current = new DailyMetric(
            LocalDate.of(2026, 12, 9), 2000, 24, true);

        double currentRate = current.failuresPer1000();
        double previousRate = history.get(6).failuresPer1000();

        boolean countAlert = current.failed() > 10;
        boolean fixedRateAlert = currentRate > 10.0;
        boolean relativeAlert = previousRate > 0
            && currentRate > 1.5 * previousRate;

        double[] baseline = history.stream()
            .filter(DailyMetric::isFinal)
            .filter(d -> d.day().isBefore(current.day()))
            .filter(d -> d.evaluated() >= 100)
            .mapToDouble(DailyMetric::failuresPer1000)
            .toArray();

        // Convention: 7 consecutive preceding days are already placed
        // into history. Production must check calendar completeness.
        if (baseline.length < 7 || current.evaluated() < 100) {
            System.out.println("Dynamic threshold: UNKNOWN");
            return;
        }

        double center = median(baseline);
        double[] deviations = Arrays.stream(baseline)
            .map(rate -> Math.abs(rate - center))
            .toArray();
        double mad = median(deviations);

        if (mad == 0.0) {
            System.out.println("Dynamic threshold: UNKNOWN (MAD=0)");
            return;
        }

        double dynamicUpper = center + 3.0 * 1.4826 * mad;
        boolean dynamicAlert = currentRate > dynamicUpper;

        System.out.printf(Locale.ROOT,
            "current=%.2f previous=%.2f median=%.2f " +
            "MAD=%.2f dynamicUpper=%.2f%n",
            currentRate, previousRate, center, mad, dynamicUpper);
        System.out.printf(Locale.ROOT,
            "count=%s fixed=%s relative=%s dynamic=%s%n",
            countAlert, fixedRateAlert, relativeAlert, dynamicAlert);
    }
}
~~~

Expected output:

~~~text
current=12.00 previous=3.00 median=3.00 MAD=1.00 dynamicUpper=7.45
count=true fixed=true relative=true dynamic=true
~~~

In real systems, the daily record class should include **run_id, source_snapshot, metric_version, business_timezone, window_start/end, evaluated_at, status**, and PASS/FAIL/UNKNOWN counts—not just a double array. When matching by day of week, select baseline days using a business calendar rather than just grabbing the last seven records.

The SQL and Java code illustrate error rates large enough to be modeled with MAD. For rare defects and small samples, use dedicated count-rate statistics (such as binomial models) agreed upon by the data owner and analytics team, rather than blindly tweaking multiplier k.

## 10. Tailoring Thresholds by Quality Dimension

| Quality Dimension | Illustrative Metric | Appropriate Thresholds | Business Notes |
|---|---|---|---|
| **Completeness** | % rows with all required fields | Absolute **P >= target**; relative/dynamic to catch sudden drops | Never use zero-denominator metrics to claim pass |
| **Validity** | % values passing domain; critical error count | Absolute for invariants (non-negative money), dynamic for rate shifts | Keep missing and invalid errors separate |
| **Accuracy** | % records matching verified source documents | Risk-based absolute; pair with coverage; dynamic aids monitoring | UNKNOWN from missing reference never counts as PASS |
| **Consistency** | % status match across two systems | Threshold after convergence wait time; relative per source | Misaligned snapshots/reference times generate false alarms |
| **Uniqueness** | Duplicate key count; % rows in duplicate groups | Critical duplicate payment keys usually require absolute **0** | Global unique keys must be checked beyond a single-day window |
| **Timeliness** | % records meeting SLA; P95 latency | Absolute per SLA; dynamic helps spot operational shifts | Distinguish ingest lag from late events and post-cutoff arrivals |

A metric can be expressed in either direction. For instance, low **completeness** needs a lower threshold on pass rate or an upper threshold on missing rate. Pick one consistent convention so dashboards do not read "above threshold" as bad for one metric and good for another.

## 11. Operational Policy: Evidence-Backed Alerts and Actions

When deploying thresholds into pipelines, design an **alert contract** containing:

| Field | Example / Purpose |
|---|---|
| **metric_id, rule_version** | Identifies the exact error-rate definition |
| **threshold_id, threshold_type, version** | Absolute/relative/dynamic and formula version |
| **direction / operator / value** | Upper bound, > operator, and cutoff value |
| **window_start/end, timezone, evaluated_at** | Which dataset was observed and when |
| **baseline_window, baseline_result_version** | Scope and snapshot used to compute historical threshold |
| **numerator, denominator, unknown_count** | Error count, eligible count, inconclusive count |
| **min_sample, min_coverage** | Conditions for trustworthy outcomes |
| **severity, owner, action** | Who is notified, resolves, or pauses the pipeline |
| **observed_value, threshold_value, outcome** | Measured value, cutoff, ALERT/OK/UNKNOWN |
| **reason_code, incident_id** | Breach reason and remediation trace |

A typical alert policy should separate:

1. **Hard-blocking checks:** violations of critical conditions (e.g., duplicate paid transaction keys) can block distribution of affected records.
2. **Trend alerts:** error rates breaching relative or dynamic baselines; open investigation tickets and inspect per-source breakdowns.
3. **Sufficient-evidence checks:** insufficient samples, missing history, missing reference, or PROVISIONAL period → mark UNKNOWN or provisional; never declare OK automatically.
4. **Noise reduction:** consider requiring 2–3 consecutive breaching windows, impact-based prioritization, *hysteresis* (separate trigger and clear thresholds), and cooldown periods. Configure these explicitly without masking critical risks.
5. **Response and improvement:** investigate source, remediate bad records, log root cause, update approved rules, and re-verify on finalized data.

*Hysteresis* example: trigger alert when error rate is **> 1.0%**, clear only after returning **< 0.8%** in eligible windows. The buffer prevents rapid flapping around 1%; this is an illustrative operational policy, not a universal standard.

### 11.1. Combining Multiple Thresholds Without Conflict

Different severity tiers can be applied:

- **CRITICAL:** invariant violation, such as a transaction key processed for payment twice.
- **HIGH:** error rate exceeds the data contract's absolute limit.
- **WARNING:** relative or dynamic shift even before crossing the absolute limit.
- **UNKNOWN:** insufficient coverage or history, requiring additional evidence gathering.

If multiple conditions trigger together, merge signals into **one incident with detailed reasons** rather than firing three identical alerts from three threshold types. Never let an unusually high dynamic threshold override a mandatory absolute limit.

## 12. When to Avoid Mechanical Dynamic Thresholds

**Polluted baseline:** if an incident persists for weeks, bad data becomes the "new normal" and the dynamic threshold drifts upward. Maintain a **hard limit** and tag confirmed incident periods for exclusion from baselines when policy permits.

**Tiny sample sizes:** 1 error in 10 rows is 10%, while 1 error in 100,000 rows is 0.001%; never compare trends while ignoring denominators. Enforce minimum sample sizes and statistical methods suited to count data.

**Zero baseline rates:** relative thresholds divide by zero, and MAD can be zero. Return UNKNOWN or apply a documented fallback rule—never report "infinite %" spike and trigger automated actions.

**Seasonality:** start-of-month reconciliation batches increase volume and defects; comparing against an arbitrary day causes false alarms. Compute baselines over **windows with comparable conditions**.

**Rule changes:** modifying the definition of "valid" or data normalization can swing error rates abruptly on identical raw data. Introduce a new metric version and fresh baseline, or a verified conversion.

**Late arrivals/backfills:** if reruns overwrite historical periods, yesterday's threshold is no longer reproducible. Store **source_snapshot_id**, FINAL state, and the **baseline_version** used for the alert.

**Mixing staging and production data:** staging distributions do not represent production. Scope populations to the exact target system, business line, and tenant.

**P95/P99 from few observations:** distribution tails are highly volatile. Report sample size, quantile algorithm, confidence intervals, or appropriate minimums; never halt a pipeline solely on a P99 computed from 10 rows.

## 13. Applied Exercise

A data governance team monitors **missing warehouse ID rate** in an inbound inventory stream; each day has roughly 1,000–3,000 finalized rows. Experimental policy:

- Absolute threshold: alert when **missing_rate > 2%**.
- Relative threshold: alert when **missing_rate > 2 × previous day's missing_rate**.
- Dynamic threshold: median plus **3 × 1.4826 × MAD** from the 7 immediately preceding FINAL days with the same definition.
- Fire rate alerts only if at least 100 rows are checked; if history is missing or baseline is undefined, record UNKNOWN for that comparison.

Sample figures: yesterday had **10 missing out of 1,000** (1%); today has **45 missing out of 1,500** (3%). The seven prior historical rates in % are **0.8; 1.0; 1.0; 1.2; 1.0; 1.4; 1.0**.

**Tasks**

1. Compute today's missing_rate and the **percentage-point** difference vs. yesterday.
2. Compute the **relative** increase and change factor.
3. Do both the absolute and relative thresholds trigger? Explain the operator.
4. Compute median, MAD, and the dynamic threshold for the seven historical days; is the dynamic threshold breached?
5. If yesterday had **0 evaluated rows**, what should the relative threshold report?
6. If more than half of historical days had 0% missing warehouse ID and MAD = 0, propose how to handle it.
7. Name at least **six metadata items** to store so that a month later you can reproduce why today's alert fired.

### Suggested Answers

1. **45/1,500 = 3%**; **2 percentage points** higher than 1%.
2. \((3\%-1\%)/1\% \times 100\%=200\%\): **200%** relative increase, i.e., **3×** yesterday's rate.
3. **Both trigger**: 3% > 2%, and 3% > 2 × 1% = 2%. If equal to 2%, under **>** it would not trigger.
4. Seven sorted rates: **0.8; 1.0; 1.0; 1.0; 1.0; 1.2; 1.4**, so **median = 1.0%**. Absolute deviations: **0.2; 0; 0; 0.2; 0; 0.4; 0**, sorted gives **MAD = 0**. Under this lesson's policy, the dynamic threshold is **not eligible to apply (UNKNOWN)** because MAD = 0; do **not** treat the median itself as the dynamic threshold and declare today in breach under this model.
5. Yesterday's denominator is 0 → yesterday's rate is **N/A**, so relative comparison is **UNKNOWN**. The absolute limit can still apply if today has sufficient samples.
6. Use business-driven hard limits, justified floor thresholds, expanded/stratified history, or switch to a verified count/binomial model. Never replace MAD = 0 with an arbitrary unapproved constant.
7. At least: **metric_id, metric_version, threshold_type, threshold_version, source_snapshot, window_start, window_end, evaluated_at, timezone, numerator, denominator, baseline_window, baseline_version, operator, observed_value, threshold_value, outcome, rule_version, owner**.

In question 4, MAD = 0 is intentionally included so learners practice **handling algorithmic edge cases**. A complete dynamic thresholding system must have an approved fallback policy or alternative verified method, rather than turning every non-zero deviation into an alert.

## 14. Key Takeaways

- **Absolute thresholds** guard fixed limits and hard invariants; **relative thresholds** catch shifts vs. a reference; **dynamic thresholds** identify deviations from historical distributions.
- **Percentage points** differ from **relative percentage change**. Always state denominator, unit, comparison direction, and operator.
- Never pick thresholds by gut feel or default dashboard constants. Tie cutoffs to **risk, SLAs, error costs, historical data, coverage, and sample size**.
- For **insufficient history, zero denominators, or lack of evidence**, return an inconclusive status or apply an explicit fallback policy.
- A strong DATA_QUALITY system combines **record-level validation rules**, **versioned monitoring thresholds**, **reproducible SQL/Java**, and **exception-handling workflows** to actually improve quality rather than merely emitting alerts.
