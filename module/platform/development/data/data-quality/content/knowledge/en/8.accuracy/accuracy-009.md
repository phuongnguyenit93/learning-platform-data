# Distinguishing Anomalous Data from Truly Inaccurate Data

> **Chapter:** Accuracy  
> **Module:** DATA_QUALITY  
> **Objective:** Distinguish **anomalous data** (*anomaly/outlier*) from **truly inaccurate data**, determine when investigation is needed, and recognize when evidence suffices to conclude inaccuracy. Learners practice data profiling, context-aware anomaly detection, authoritative-source reconciliation, measuring false alarms/missed errors, and implementing remediation workflows with SQL/Java.

## 1. Why Isn't an "Unusual" Value Necessarily Wrong Data?

Suppose an online store normally sells orders around 100,000–500,000 VND. Today a **60,000,000 VND** order appears. An anomaly detection algorithm may flag it as **suspect** because the value lies far above the familiar distribution.

Yet there are at least three possibilities:

1. **Legitimate large order:** a corporate client bought in bulk and the transaction is verified.
2. **Truly inaccurate data:** the true value should be 600,000 VND, yet a unit converter or multiplier had a bug.
3. **Insufficient evidence:** the order is newly placed, reconciliation has not confirmed the transaction yet, and full documents are unavailable.

Conversely, an order of **199,000 VND** looks completely "normal" inside the distribution, yet the finalized document records **189,000 VND**. This is **truly inaccurate** despite zero statistical anomaly signal.

Therefore:

**Anomalous does not equal wrong; normal does not equal right.**

A sound DATA_QUALITY system does not stop at flagging odd values. It **separates prioritization signals for investigation** from **evidence-backed quality conclusions**, combining completeness, validity, accuracy, consistency, uniqueness, and timeliness checks.

## 2. Definitions and Relationship Between the Two Concepts

### 2.1. Anomalous Data (*Anomaly*)

An observation is called **anomalous** if it differs markedly from a **reference model, comparison peer group, or expected pattern**. Anomalies may be based on statistics, domain rules, machine learning models, temporal shifts, or cross-variable relationships.

Examples: total amount far exceeding peer-segment orders, a sudden spike in refunds, or an order arriving at midnight when that sales channel is normally inactive.

An anomaly label depends on **baseline, threshold, segment, and point in time**. It is a **verification prioritization signal**, not sufficient proof that the record is wrong.

### 2.2. Truly Inaccurate Data (*Inaccurate Data*)

Data is **inaccurate** when the recorded value **fails to reflect the true event, state, or quantity under the agreed definition**, proven by a sufficiently trustworthy authoritative source.

Example: an order row records payment amount 199,000 VND while the finalized transaction ledger confirms **189,000 VND** under **the same definition, unit, period, and scope**.

To conclude true inaccuracy, answer:

- **Which quantity** are we reconciling: list price, pre/post-tax, amount due, collected cash, or post-refund net?
- At **what point in time** was data finalized, and did discounts/refunds occur later?
- Which **authoritative source** is trustworthy and complete through the reconciliation cutoff?
- Do join keys, source, currency, and grain match?
- Does the discrepancy exceed the **approved business tolerance**?

Without this evidence, calling something "truly wrong" may be mere guesswork.

### 2.3. Four Fundamental Scenarios

| | **Actually Accurate** | **Actually Inaccurate** |
| --- | --- | --- |
| **Anomaly signal present** | **False error alarm:** legitimate large B2B order, real flash sale event. | **Both anomalous and wrong:** amount inflated 100× by unit bug. |
| **No anomaly signal** | **Normal and accurate:** typical order matching documents. | **Error missed by anomaly detector:** small amount discrepancy hidden inside normal distribution. |

Use this matrix only when **ground truth is already verified**. If evidence is insufficient to know right/wrong, never force data into either column; retain **`INSUFFICIENT_DATA`** or an incomplete-verification status.

### 2.4. Distinguishing from Validity and Consistency

| Check Type | Question | Example |
| --- | --- | --- |
| **Validity** | Does the value fall in an allowed domain/range/code? | `total_amount_minor = -100` violates non-negative order total rule. |
| **Anomaly detection** | Does the value differ sharply from distribution/context? | A 60-million order among typical 300-thousand orders. |
| **Accuracy** | Does the value match real-world evidence under identical semantics? | Finalized invoice shows 600 thousand; record shows 60 million. |
| **Consistency** | Do data across sources match one another? | Order status `PAID` while gateway status is `AUTHORIZED`. |

A **contradiction** between two systems proves a difference exists; determining **which side is wrong** requires extra information about authoritative source, watermark, and semantics. Never jump automatically from "two systems differ" to "system A is wrong."

## 3. Common Causes of Legitimate Anomalies (Not Errors)

| Cause | Signal Easily Misread | How to Verify |
| --- | --- | --- |
| **Different customer / segment** | Corporate orders are multiples larger than retail orders. | Compare within B2B peer segment, quantities, and contracts. |
| **Promotions or seasonality** | Transaction counts surge on launch days. | Cross-check campaign calendars and historical same-period data. |
| **Product / price changes** | New selling prices exceed past percentiles. | Inspect effective-dated price tables, documents, and change notices. |
| **Different measurement methods / units** | Amounts look huge when VND mixes with other currencies. | Standardize units and currencies before comparing; never convert without FX rate/date. |
| **Valid exception events** | Returns, ledger adjustments, negative amounts. | Check record type and business rules at the proper grain. |
| **Late-arriving / backfill sources** | Record spike in a single run hour. | Compare `occurred_at` vs. `ingested_at`, batch schedule, and watermark. |
| **Small / rare groups** | A customer code appears only a few times. | Check segment and denominator; avoid conclusions from tiny sets. |

An outlier can carry valuable business insight: an unusually large customer may represent a major partnership, and opening-day sales can genuinely surge. Blindly deleting or clipping outliers to "clean" data can **corrupt accurate data**.

## 4. Causes of Inaccurate Data That Are Not Statistically Prominent

Several defects rarely generate extreme values:

- **Small errors inside normal range:** miscalculating 5,000 VND on a 200,000 VND order.
- **Swapped values:** two customers with similar amounts assigned to each other by mistake.
- **Wrong reference key entered:** customer ID exists in the valid set yet points to the wrong person.
- **Stale historical state:** last week's `PAID` status retained—still a valid enum value.
- **Systematic formula bug:** every order drops a 10,000 VND shipping fee; distribution still looks plausible.
- **Polluted baseline distribution:** if a defect affects most baseline data, models treat the defect as "normal."
- **Wrong grain:** line-item total written into order total, still falling within plausible range.

Thus, anomaly detection algorithms **cannot replace reconciliation**, definition governance, key checks, or authoritative-source verification.

## 5. Classifying Results: Detection Signals Differ from Accuracy Conclusions

Store **two distinct outcome types** on the same subject:

| Attribute | Illustrative Code | Meaning |
| --- | --- | --- |
| `anomaly_signal` | `SUSPECT` | Anomalous per detector; needs verification. |
| `anomaly_signal` | `NOT_SUSPECT` | Detector **did not flag**; does not prove accurate. |
| `anomaly_signal` | `NOT_SCORED` | Insufficient baseline/input to compute signal. |
| `accuracy_outcome` | `PASS` | Sufficient evidence confirms value satisfies accuracy rule. |
| `accuracy_outcome` | `FAIL` | Sufficient evidence confirms disallowed discrepancy. |
| `accuracy_outcome` | `INSUFFICIENT_DATA` | Missing reference source, mismatched comparison timestamp, or insufficient evidence. |
| `accuracy_outcome` | `NOT_APPLICABLE` | Specific accuracy rule does not apply per locked policy. |
| `execution_status` | `SUCCEEDED`, `TIMED_OUT`, `SKIPPED` | Technical execution state; does not imply data right/wrong. |

For instance, an unusually large order can have `anomaly_signal = SUSPECT` yet `accuracy_outcome = PASS` once reconciled against documents. Conversely, a typical-value order can be `NOT_SUSPECT` yet `FAIL` when the amount mismatches.

### 5.1. Evidence-Based Decision Logic

```mermaid
flowchart TD
    A["Record and business context"] --> B["Profiling and anomaly detection"]
    B --> C{"Suspect signal?"}
    C -->|Yes| D["Route to priority verification queue"]
    C -->|No| E["No alert; still apply essential accuracy rules"]
    D --> F["Reconcile with authoritative source at same point in time"]
    E --> F
    F --> G{"Source and semantics provide enough evidence?"}
    G -->|No| H["INSUFFICIENT_DATA + reason + recheck"]
    G -->|Yes| I{"Deviation exceeds approved tolerance?"}
    I -->|Yes| J["FAIL: confirmed inaccurate data"]
    I -->|No| K["PASS: satisfies accuracy rule"]
```

**There is no branch "not anomalous → accurate."** If full reconciliation is too costly, define risk-based sampling/prioritization and disclose coverage explicitly. For critical data, never rely on an anomaly detector as the sole release gate.

### 5.2. Why Is `INSUFFICIENT_DATA` Crucial?

Suppose an order status is `PAID`, yet the payment gateway settlement event has not synced by evaluation time. Not finding the event at run time **does not automatically prove the order is wrong**.

- Rule for **payment status accuracy**: `INSUFFICIENT_DATA` if lacking a watermark confirming the source is complete.
- Rule for **payment source timeliness**: can independently `FAIL` once committed SLA passes.
- Once the gateway has complete data and the contractually required transaction is absent: you can conclude accuracy `FAIL`.

Never turn late-arriving data into false error alerts, nor fabricate dummy transactions so every rule passes.

## 6. Running Example: Orders and Amount Receivable

Assume a snapshot `orders_current` has **one row per order by `source_system + order_id`** for a finalized period:

| Column | Expected Type | Semantics |
| --- | --- | --- |
| `batch_id` | text | Batch ID under evaluation. |
| `source_system` | text | Order source. |
| `order_id` | text | Order ID in source. |
| `currency_code` | text | Currency unit; not assumed identical across orders. |
| `customer_segment` | text | E.g., `RETAIL`, `BUSINESS`. |
| `total_amount_minor` | bigint | **Finalized amount receivable** in minor units, not captured cash. |
| `accounting_date` | date | Accounting date/period for semantically aligned reconciliation. |
| `order_status` | text | Snapshot status. |

Independent reference source `reconciled_expected_amounts` provides **finalized amount receivable** under the same key, period, currency, and calculation policy. Comparing naively against **captured cash** when an order is partially paid or refunded generates FPs because the two quantities differ in meaning.

### 6.1. Illustrative Dataset

| Order | Segment | Observed Value (VND) | Reconciled Expected (VND) | Anomaly Signal | Accuracy Verdict |
| --- | --- | ---: | ---: | --- | --- |
| O101 | RETAIL | 290,000 | 290,000 | No | `PASS` |
| O102 | BUSINESS | 60,000,000 | 60,000,000 | Possible if mistakenly compared against retail | `PASS` |
| O103 | RETAIL | 199,000 | 189,000 | Likely not | `FAIL` |
| O104 | RETAIL | 35,000,000 | 350,000 | Yes | `FAIL` |
| O105 | RETAIL | 450,000 | No finalized document yet | Not necessarily | `INSUFFICIENT_DATA` |
| O106 | RETAIL | 0 | 0 | Possibly unusual historically | `PASS` if 0-dong orders are permitted |

These figures are **synthetic data for learning**, not market benchmarks. Anomaly thresholds do not establish record accuracy: compute statistics by order type, item category, source, and timestamp.

### 6.2. One Finding Can Span Multiple Quality Dimensions

Order O104 records 35,000,000 instead of 350,000:

- **Validity:** if policy requires only non-negative amounts, 35 million still `PASS`es the non-negativity rule.
- **Anomaly:** likely `SUSPECT` because it diverges sharply from retail peers.
- **Accuracy:** `FAIL` if the reconciled document confirms 350,000 under the same semantics.
- **Consistency:** if line-item sum differs from order total, it may `FAIL` a consistency rule.

Each label must retain **`rule_id`, `rule_version`, scope, and evidence**; never use a single generic `is_valid` flag that conflates distinct causes.

## 7. Anomaly Detection Methods and Their Limits

### 7.1. Fixed Business Thresholds

For example, "no retail order may exceed the 20-million transaction limit under this channel contract." If that is an **approved constraint**, exceeding 20 million can be a **business rule violation**, not merely an anomaly.

Conversely, "values above 20 million are rare" produces only a **suspect signal**, insufficient to conclude bad data. The two statements must never be conflated.

### 7.2. Z-Score

For a confirmed appropriate comparison set:

```text
z_score = (value - mean_of_peer_group) / stddev_of_peer_group
```

Values with `|z_score| > 3` are sometimes used as a preliminary alert threshold. However:

- This is only an **illustrative threshold**, not proof of real-world inaccuracy.
- Order amounts are typically right-skewed, not necessarily near-normal.
- Extreme outliers distort both mean and standard deviation.
- If `stddev = 0`, z-score cannot be computed by this formula.
- Compare within homogeneous peer groups and account for seasonality, price shifts, and campaigns.

Never set z-score low just to "clear errors": thresholds heavily impact FP/FN tradeoffs.

### 7.3. IQR (Interquartile Range)

A simple option often more robust to outliers than mean/stddev:

```text
Q1 = percentile_25
Q3 = percentile_75
IQR = Q3 - Q1
lower_fence = Q1 - 1.5 * IQR
upper_fence = Q3 + 1.5 * IQR

anomaly_signal =
    SUSPECT if value < lower_fence or value > upper_fence
    NOT_SUSPECT if within bounds
```

The factor **1.5** is a statistical screening convention, **not** a right/wrong boundary. Heavy-tailed data or mixed segments can produce many legitimate alerts. For small samples or `IQR = 0`, explicitly record `NOT_SCORED` per detector policy or apply a calibrated alternative model.

### 7.4. Temporal and Relational Anomalies

- **Time series:** sudden hourly/daily surges in order counts or error rates; factor in schedules, seasonality, and marketing events.
- **Attribute combinations:** a `RETAIL` order buying 1 item at a historically high price, while an identical `BUSINESS` order is normal.
- **Cross-field relationships:** `quantity * unit_price_minor` differs from line total; check discounts, taxes, and rounding before calling it an error.
- **Multi-source data:** payment transactions appear in ledger yet orders are missing; check ingestion progress and keys.
- **Distribution shift (*drift*):** share of new codes or higher prices increases; this may signal a schema/business change rather than an error.

Complex methods like Isolation Forest or ML models face the exact same limitation: **an anomaly score reflects deviation from training data**, not the probability of "actual falsehood" unless calibrated against trustworthy labels.

## 8. Data Profiling and Baselines Must Fit the Context

Before running a detector, determine:

| Question | Decision Required |
| --- | --- |
| **What is one observation?** | Order snapshot, line item, payment event, or status transition? |
| **Which peer group?** | Same `source_system`, `currency_code`, `customer_segment`, product type, policy. |
| **Baseline window?** | Recent 30 days, same weekday, or seasonal window; avoid mixing across policy changes. |
| **Which records qualify for baseline?** | Parsed, free of type/unit bugs, no invalid duplicates; use finalized snapshots. |
| **Minimum sample size?** | How many independent observations are needed for stable quantiles/stddev? |
| **How are missing numbers handled?** | Count `NULL` separately; never fill 0 into mean calculations. |
| **Baseline timestamp and version?** | Store `baseline_version`, data cutoff, and rule version for reproducibility. |

Specifically, never build a baseline from the very batch you are checking for **batch-wide failures**. If a 100× amount bug hits most records in a batch, the batch distribution will "normalize" the outage. Combine stable historical baselines, independent rules, and reconciliation.

### 8.1. Profiling Orders by Group

Suppose `orders_current` is the snapshot table at the grain described above:

```sql
SELECT
    source_system,
    currency_code,
    customer_segment,
    COUNT(*) AS observed_rows,
    COUNT(*) FILTER (
        WHERE total_amount_minor IS NULL
    ) AS missing_amount_rows,
    MIN(total_amount_minor) AS min_amount_minor,
    MAX(total_amount_minor) AS max_amount_minor,
    AVG(total_amount_minor::numeric) AS avg_amount_minor,
    PERCENTILE_DISC(0.5) WITHIN GROUP (
        ORDER BY total_amount_minor
    ) AS median_amount_minor,
    COUNT(*) FILTER (
        WHERE total_amount_minor < 0
    ) AS negative_amount_rows
FROM orders_current
WHERE batch_id = :batch_id
GROUP BY source_system, currency_code, customer_segment;
```

This is **profiling**, not an accuracy verdict. `MIN/MAX/AVG` and percentiles skip `NULL`s during aggregation; still publish missing counts. `PERCENTILE_DISC` returns an actual observed value suitable for integer minor-unit money; use `NUMERIC` when performing fractional-multiplier bound math.

For groups with 1–2 records, median can be computed yet is too unstable for anomaly thresholds. Never lump VND with USD or B2B with retail and treat everything far from the mean as an error.

## 9. PostgreSQL SQL: Flagging Anomalies Separately from Accuracy Verdicts

Examples assume PostgreSQL and these tables:

- `orders_current(batch_id, source_system, order_id, currency_code, customer_segment, total_amount_minor, accounting_date, order_status)`: snapshot under test, at most one row per `(batch_id, source_system, order_id)`.
- `orders_baseline(source_system, currency_code, customer_segment, total_amount_minor, baseline_date, is_eligible)`: screened reference-period orders.
- `reconciled_expected_amounts(source_system, order_id, accounting_date, currency_code, expected_amount_minor, reconciliation_status)`: amount receivable under **identical semantics**, one row per key and period.
- `accuracy_run_context(run_id, source_system, accounting_date, reference_complete)`: reconciliation readiness status per source/period; one row per key tuple.

Parameters `:batch_id`, `:run_id`, `:baseline_start`, `:baseline_end` are bound by the application/driver, not auto-generated by PostgreSQL. Do not create these tables merely for illustration unless your project already has a matching data model.

### 9.1. Computing IQR on a Historical Baseline Separated from the Checked Batch

```sql
WITH baseline_stats AS (
    SELECT
        source_system,
        currency_code,
        customer_segment,
        COUNT(*) AS baseline_n,
        PERCENTILE_DISC(0.25) WITHIN GROUP (
            ORDER BY total_amount_minor
        ) AS q1,
        PERCENTILE_DISC(0.75) WITHIN GROUP (
            ORDER BY total_amount_minor
        ) AS q3
    FROM orders_baseline
    WHERE is_eligible IS TRUE
      AND baseline_date >= :baseline_start
      AND baseline_date < :baseline_end
      AND total_amount_minor IS NOT NULL
    GROUP BY source_system, currency_code, customer_segment
),
scored AS (
    SELECT
        o.batch_id,
        o.source_system,
        o.order_id,
        o.currency_code,
        o.customer_segment,
        o.total_amount_minor,
        b.baseline_n,
        b.q1,
        b.q3,
        CASE
            WHEN o.total_amount_minor IS NULL
                THEN 'NOT_SCORED'
            WHEN b.baseline_n IS NULL OR b.baseline_n < 30
                THEN 'NOT_SCORED'
            WHEN b.q1 IS NULL OR b.q3 IS NULL OR b.q3 <= b.q1
                THEN 'NOT_SCORED'
            WHEN o.total_amount_minor::numeric
                     < b.q1::numeric
                       - 1.5 * (b.q3::numeric - b.q1::numeric)
              OR o.total_amount_minor::numeric
                     > b.q3::numeric
                       + 1.5 * (b.q3::numeric - b.q1::numeric)
                THEN 'SUSPECT'
            ELSE 'NOT_SUSPECT'
        END AS anomaly_signal
    FROM orders_current AS o
    LEFT JOIN baseline_stats AS b
      ON b.source_system = o.source_system
     AND b.currency_code = o.currency_code
     AND b.customer_segment = o.customer_segment
    WHERE o.batch_id = :batch_id
)
SELECT *
FROM scored
ORDER BY source_system, order_id;
```

**Explanation:**

- `baseline_n >= 30` and `IQR > 0` represent an **illustrative policy**, not a statistical guarantee; calibrate per group. Sets under 30 or with zero IQR get `NOT_SCORED` to avoid spurious scores.
- The baseline is separated from the current batch by table and date range; still check baseline completeness/accuracy so it is not polluted.
- `PERCENTILE_DISC` uses original values; compare lower/upper bounds in `numeric` to avoid rounding and multiplication overflow.
- `SUSPECT` **must not** be converted into accuracy `FAIL`. Nor should `NOT_SUSPECT` be converted into `PASS`.
- If `source_system`, `currency_code`, or `customer_segment` is missing, no matching peer group exists so result is `NOT_SCORED`; check context completeness/validity via an independent rule.

### 9.2. Confirming Amounts Against a Finalized Authoritative Source

Suppose `reconciled_expected_amounts` is genuinely a **verified** authoritative source for "amount receivable," matching accounting period and currency. Compare only when `accuracy_run_context.reference_complete IS TRUE` for that source and period:

```sql
SELECT
    o.source_system,
    o.order_id,
    o.accounting_date,
    o.currency_code,
    o.total_amount_minor,
    e.currency_code AS expected_currency_code,
    e.expected_amount_minor,
    CASE
        WHEN o.total_amount_minor IS NULL
          OR o.accounting_date IS NULL
          OR o.currency_code IS NULL
            THEN 'INSUFFICIENT_DATA'
        WHEN c.reference_complete IS DISTINCT FROM TRUE
            THEN 'INSUFFICIENT_DATA'
        WHEN e.reconciliation_status IS DISTINCT FROM 'FINAL'
          OR e.expected_amount_minor IS NULL
          OR e.currency_code IS NULL
            THEN 'INSUFFICIENT_DATA'
        WHEN o.currency_code <> e.currency_code
            THEN 'FAIL'
        WHEN o.total_amount_minor <> e.expected_amount_minor
            THEN 'FAIL'
        ELSE 'PASS'
    END AS accuracy_outcome,
    CASE
        WHEN c.reference_complete IS DISTINCT FROM TRUE
            THEN 'REFERENCE_NOT_READY'
        WHEN e.reconciliation_status IS DISTINCT FROM 'FINAL'
          OR e.expected_amount_minor IS NULL
            THEN 'REFERENCE_NOT_FINAL_OR_MISSING'
        WHEN o.currency_code IS NOT NULL
         AND e.currency_code IS NOT NULL
         AND o.currency_code <> e.currency_code
            THEN 'CURRENCY_MISMATCH'
        WHEN o.total_amount_minor IS NOT NULL
         AND e.expected_amount_minor IS NOT NULL
         AND o.total_amount_minor <> e.expected_amount_minor
            THEN 'AMOUNT_MISMATCH'
        ELSE 'CHECK_CONTEXT_OR_MATCH'
    END AS reason_code
FROM orders_current AS o
LEFT JOIN accuracy_run_context AS c
  ON c.run_id = :run_id
 AND c.source_system = o.source_system
 AND c.accounting_date = o.accounting_date
LEFT JOIN reconciled_expected_amounts AS e
  ON e.source_system = o.source_system
 AND e.order_id = o.order_id
 AND e.accounting_date = o.accounting_date
WHERE o.batch_id = :batch_id;
```

In a real system, derive `reason_code` using the **exact same `CASE` order as `accuracy_outcome`** so reasons never conflict. The example above is condensed for illustration; complete the branches for `AMOUNT_MISSING`, `ACCOUNTING_DATE_MISSING`, and `CURRENCY_MISSING` before using in production logs.

**Non-negotiable preconditions:**

1. Both context and reference tables must hold **one unique record per declared key**; `LEFT JOIN` will **multiply rows** if references duplicate. Check uniqueness and overlapping periods separately.
2. `reference_complete` must be verified via **manifest, watermark, or period-close procedures**, not inferred from "table currently has rows." Otherwise missing references can cause false `FAIL`s.
3. If `expected_amount_minor` includes refunds while `total_amount_minor` excludes refunds, the comparison mixes semantics. Never call that true inaccuracy.
4. The example uses **zero tolerance** because both quantities share the exact same integer unit and definition. For measurements with valid tolerance, use `ABS(o.total_amount_minor::numeric - e.expected_amount_minor::numeric) > :tolerance_minor` with an approved tolerance policy and `:tolerance_minor >= 0` validation.
5. A `NULL` value can simultaneously be a `FAIL` on a **mandatory completeness rule** and `INSUFFICIENT_DATA` on an **accuracy reconciliation rule**. Record both findings separately.

### 9.3. Joining Signals with Verdicts Without Substituting One for the Other

When storing `anomaly_signal` in `dq_anomaly_results` and `accuracy_outcome` in `dq_accuracy_results`, join by **`run_id + source_system + order_id + accounting_date`** (or corresponding surrogate key). Never call detector signals ground-truth labels.

Example matrix to monitor:

| `anomaly_signal` | `accuracy_outcome` | Investigation Meaning |
| --- | --- | --- |
| `SUSPECT` | `FAIL` | Confirmed real-world error caught by alert; prioritize remediation. |
| `SUSPECT` | `PASS` | False accuracy alarm on reconciled set, or legitimate anomaly. |
| `NOT_SUSPECT` | `FAIL` | Real-world error missed by detector. |
| `NOT_SUSPECT` | `PASS` | No alert and passed reconciliation rule. |
| `SUSPECT` | `INSUFFICIENT_DATA` | Needs more evidence; cannot yet label TP or FP. |
| `NOT_SCORED` | `FAIL` | Independent accuracy rule still catches error despite missing baseline. |

Only records with `accuracy_outcome IN ('PASS','FAIL')` where the detector returned `SUSPECT/NOT_SUSPECT` can enter the **confusion matrix** within that verification scope. Check reference quality and coverage before generalizing metrics.

### 9.4. Measuring Error Rates and Coverage

For **one accuracy rule**, let:

- `P`: count of `PASS`; `F`: count of `FAIL`; `U`: count of `INSUFFICIENT_DATA`.
- `A`: count of `NOT_APPLICABLE`, if the rule explicitly excludes rows.
- `T = P + F + U + A`: total classified records.
- `N = P + F + U`: candidate set; `D = P + F`: decided set.

```text
decision_coverage = D / N                        # when N > 0
confirmed_inaccuracy_share = F / N                # when N > 0
failure_share_among_decided = F / D                # when D > 0
lower_possible_failure_share = F / N
upper_possible_failure_share = (F + U) / N
```

The final two bounds are purely **conservative scenario boundaries** on observed candidates, not statistical confidence intervals; if some `U` rows are later proven out-of-scope, recompute the denominator. Never add `A` to `PASS`, and never convert `U` into `FAIL`.

**Source** coverage is a separate metric: it requires a manifest and expected keys. If a whole batch dropped before reaching `orders_current`, all ratios above remain blind to the absent orders.

## 10. Java 17: Separating the Detector and the Verifier

The code below illustrates two **independent** assessments. The detector uses calibrated peer-group IQR thresholds; the accuracy verifier uses a **finalized reconciliation source matching the same semantics and period**.

```java
import java.math.BigDecimal;
import java.time.LocalDate;
import java.util.Objects;

public final class OrderAccuracyAssessment {
    public enum AnomalySignal {
        SUSPECT, NOT_SUSPECT, NOT_SCORED
    }

    public enum AccuracyOutcome {
        PASS, FAIL, INSUFFICIENT_DATA
    }

    public record OrderRow(
        String sourceSystem,
        String orderId,
        String currencyCode,
        String customerSegment,
        LocalDate accountingDate,
        Long observedAmountMinor
    ) {}

    public record Baseline(
        String sourceSystem,
        String currencyCode,
        String customerSegment,
        long sampleCount,
        BigDecimal q1Minor,
        BigDecimal q3Minor
    ) {}

    public record FinalReference(
        String sourceSystem,
        String orderId,
        String currencyCode,
        LocalDate accountingDate,
        Long expectedAmountMinor,
        boolean finalized
    ) {}

    public record SignalResult(
        AnomalySignal signal, String reasonCode
    ) {}

    public record AccuracyResult(
        AccuracyOutcome outcome, String reasonCode
    ) {}

    public static SignalResult detectAnomaly(
        OrderRow order, Baseline baseline
    ) {
        Objects.requireNonNull(order, "order");
        if (order.observedAmountMinor() == null) {
            return new SignalResult(
                AnomalySignal.NOT_SCORED, "AMOUNT_MISSING");
        }
        if (baseline == null
                || baseline.sampleCount() < 30
                || baseline.q1Minor() == null
                || baseline.q3Minor() == null) {
            return new SignalResult(
                AnomalySignal.NOT_SCORED, "BASELINE_NOT_READY");
        }
        if (!Objects.equals(order.sourceSystem(), baseline.sourceSystem())
                || !Objects.equals(order.currencyCode(), baseline.currencyCode())
                || !Objects.equals(order.customerSegment(),
                                   baseline.customerSegment())) {
            return new SignalResult(
                AnomalySignal.NOT_SCORED, "BASELINE_SCOPE_MISMATCH");
        }

        BigDecimal iqr = baseline.q3Minor().subtract(baseline.q1Minor());
        if (iqr.signum() <= 0) {
            return new SignalResult(
                AnomalySignal.NOT_SCORED, "BASELINE_NO_SPREAD");
        }
        BigDecimal factor = new BigDecimal("1.5");
        BigDecimal low = baseline.q1Minor()
            .subtract(iqr.multiply(factor));
        BigDecimal high = baseline.q3Minor()
            .add(iqr.multiply(factor));
        BigDecimal amount =
            BigDecimal.valueOf(order.observedAmountMinor());

        if (amount.compareTo(low) < 0 || amount.compareTo(high) > 0) {
            return new SignalResult(
                AnomalySignal.SUSPECT, "OUTSIDE_IQR_FENCE");
        }
        return new SignalResult(
            AnomalySignal.NOT_SUSPECT, "WITHIN_IQR_FENCE");
    }

    public static AccuracyResult verifyAmount(
        OrderRow order,
        FinalReference reference,
        boolean referenceComplete
    ) {
        Objects.requireNonNull(order, "order");
        if (order.observedAmountMinor() == null
                || order.currencyCode() == null
                || order.accountingDate() == null
                || order.sourceSystem() == null
                || order.orderId() == null) {
            return new AccuracyResult(
                AccuracyOutcome.INSUFFICIENT_DATA,
                "OBSERVATION_OR_CONTEXT_MISSING");
        }
        if (!referenceComplete || reference == null
                || !reference.finalized()
                || reference.expectedAmountMinor() == null
                || reference.currencyCode() == null) {
            return new AccuracyResult(
                AccuracyOutcome.INSUFFICIENT_DATA,
                "REFERENCE_NOT_FINAL_OR_MISSING");
        }
        if (!Objects.equals(order.sourceSystem(), reference.sourceSystem())
                || !Objects.equals(order.orderId(), reference.orderId())
                || !Objects.equals(order.accountingDate(),
                                   reference.accountingDate())) {
            return new AccuracyResult(
                AccuracyOutcome.INSUFFICIENT_DATA,
                "REFERENCE_KEY_OR_PERIOD_MISMATCH");
        }
        if (!Objects.equals(order.currencyCode(), reference.currencyCode())) {
            return new AccuracyResult(
                AccuracyOutcome.FAIL, "CURRENCY_MISMATCH");
        }
        if (!Objects.equals(order.observedAmountMinor(),
                            reference.expectedAmountMinor())) {
            return new AccuracyResult(
                AccuracyOutcome.FAIL, "AMOUNT_DIFFERS_FROM_FINAL_REFERENCE");
        }
        return new AccuracyResult(
            AccuracyOutcome.PASS, "MATCHES_FINAL_REFERENCE");
    }
}
```

**Operational notes:**

- `referenceComplete` is not merely a caller-supplied boolean; it must derive from trustworthy manifests, watermarks, and period-close procedures. `FinalReference` must share the **exact same "amount receivable" definition** as `OrderRow`.
- Java checks **exact equality** on money in agreed integer minor units. If the business allows tolerance, design a non-negative `toleranceMinor` parameter and compare via `BigDecimal`, never discarding small discrepancies arbitrarily.
- If baseline and record differ in source, currency, or segment, detector returns `NOT_SCORED`; accuracy checks are not waived.
- `NOT_SUSPECT` does not prove amounts are accurate. Nor should `SUSPECT` automatically turn into `FAIL`.
- The snippet does not validate source/reference uniqueness, version validity, batch completeness, or reference freshness. Dedicated SQL rules and orchestration mechanisms are required.

### 10.1. Required Test Cases

| Scenario | `anomaly_signal` | `accuracy_outcome` |
| --- | --- | --- |
| Large order matches document; detector flags it | `SUSPECT` | `PASS` |
| Order 199,000 yet standard 189,000, inside IQR | `NOT_SUSPECT` | `FAIL` |
| Record 35 million, standard 350 thousand | `SUSPECT` (if outside IQR) | `FAIL` |
| Missing baseline yet matching finalized document | `NOT_SCORED` | `PASS` |
| Suspect signal, ledger unfinalized | `SUSPECT` | `INSUFFICIENT_DATA` |
| Observed amount `NULL` | `NOT_SCORED` | `INSUFFICIENT_DATA`; separate completeness rule may `FAIL` |
| Currency differs from confirmed authoritative source | Depends on detector | `FAIL` per contract |

## 11. Evaluating the Detector: False Alarms and Missed Errors

Once you have a set of records **independently verified** as accurate/inaccurate, treat `SUSPECT` as predicting "error present" to build a confusion matrix:

| Anomaly Prediction | Actually Wrong (`accuracy FAIL`) | Actually Right (`accuracy PASS`) |
| --- | ---: | ---: |
| `SUSPECT` | **TP**: correctly caught real error | **FP**: false alarm on valid/accurate record |
| `NOT_SUSPECT` | **FN**: missed real error | **TN**: correctly stayed quiet |

Example verified evaluation set of **1,000** orders: 40 truly wrong orders and 960 accurate orders. Detector flagged `SUSPECT` on 100 orders, comprising 30 real errors and 70 accurate orders:

```text
TP = 30
FP = 70
FN = 40 - 30 = 10
TN = 960 - 70 = 890

precision = TP / (TP + FP) = 30 / 100 = 30%
recall    = TP / (TP + FN) = 30 / 40 = 75%
FPR       = FP / (FP + TN) = 70 / 960 ≈ 7.29%
FNR       = FN / (FN + TP) = 10 / 40 = 25%
```

**Do not misread:** a detector precision of 30% **does not** say "only 30% of data is accurate." It means **30% of alerts in this evaluation set corresponded to verified defects**. Even a low-precision detector can be valuable as a triage filter if verification is cheap while missing a major financial error is very expensive.

### 11.1. Label Quality and Sampling Bias

- If you verify only **flagged orders**, you can estimate precision within that subset yet **cannot know FN/recall** in the unflagged population.
- If you oversample `SUSPECT` rows relative to reality, rates on that purposive sample **do not automatically represent** the full population; apply selection probabilities and proper weights when generalizing.
- Records with accuracy `INSUFFICIENT_DATA` or detector `NOT_SCORED` **are excluded from TP/FP/FN/TN**, yet disclose their counts and waiting times separately.
- When tuning detector thresholds, validate on a dataset **separate from the threshold-tuning set** to avoid overfitting.
- Slice metrics by segment, source, currency, and impact tier so poor performance on high-risk slices is not hidden.

### 11.2. Investigation Cost vs. Missed Error Cost

A false alert consumes triage time and may wrongly quarantine valid data. A missed error can corrupt financial reports or operational decisions.

```text
estimated_cost =
    FP * cost_per_false_alarm
    + FN * cost_per_missed_error
    + execution_and_reconciliation_cost
```

This is a planning framework, not a universal exact formula across enterprises. Costs must reflect severity; one high-value FN may outweigh hundreds of small FPs. **The optimal goal** is neither "fewest alerts" nor "catch every odd point," but balancing coverage, trustworthiness, cost, and SLAs for the intended use.

## 12. Handling Findings and Pipeline Monitoring

An executable workflow:

1. **Ingest data:** save `raw_row_id`, keys, source, version, and ingest timestamp so unparseable rows are never dropped.
2. **Data profiling:** inspect `NULL`s, currencies, distributions, sample counts, freshness, and notable shifts by group.
3. **Run detector:** output `SUSPECT/NOT_SUSPECT/NOT_SCORED`, `score`, `threshold`, `baseline_version`.
4. **Apply independent business rules:** check `NOT NULL`, valid ranges, duplicate keys, cross-field constraints, and freshness; never wait for a detector before running critical rules.
5. **Verify accuracy:** reconcile against a sufficiently evidenced authoritative source at the same `grain`, unit, and period; return `PASS/FAIL/INSUFFICIENT_DATA`.
6. **Route actions:** confirmed `FAIL` triggers upstream fix/quarantine/replay; unconfirmed `SUSPECT` gets prioritized investigation; `INSUFFICIENT_DATA` gets an owner and `recheck_at`; `PASS` logs evidence.
7. **Measure effectiveness:** track TP/FP/FN/TN on labeled sets, unverified share, detection/repair time, source coverage, and cost.

### 12.1. Flow Diagram

```mermaid
flowchart LR
    A["Source + manifest + watermark"] --> B["Ingest and profiling"]
    B --> C["Grouped anomaly detector"]
    B --> D["Validity / completeness / uniqueness rules"]
    C --> E["Suspect signal"]
    D --> F["Evidenced violations"]
    E --> G["Reconcile authoritative source"]
    F --> G
    G --> H{"Accuracy verdict"}
    H -->|PASS| I["Record valid and save evidence"]
    H -->|FAIL| J["Quarantine / fix upstream / replay"]
    H -->|INSUFFICIENT| K["Wait for watermark / recheck / escalation"]
    I --> L["Metrics, false alerts, missed errors"]
    J --> L
    K --> L
```

### 12.2. Result Logs to Retain

An illustrative log entry:

```yaml
run_id: "dq-20261210-1015"
dataset: "sales.orders_current"
dataset_version: "snapshot-20261210-1000"
source_system: "WEB_A"
record_key: "O102"
currency_code: "VND"
rule_id: "ORDER_AMOUNT_ACCURACY"
rule_version: "1.0"
anomaly_signal: "SUSPECT"
detector_version: "IQR_V2"
baseline_version: "retail-202611"
accuracy_outcome: "INSUFFICIENT_DATA"
reason_code: "RECONCILIATION_NOT_FINAL"
reference_version: null
reference_watermark: "2026-12-10T09:45:00+07:00"
evaluated_at: "2026-12-10T10:15:00+07:00"
execution_status: "SUCCEEDED"
owner: "reconciliation-team"
recheck_at: "2026-12-10T10:45:00+07:00"
```

The example above carries **no `FAIL` label** because reconciliation is not yet final. `recheck_at` is an illustrative SLA timestamp, not a universal default.

For sensitive data, keep logs limited to necessary fields with proper access controls and retention limits. Never dump full documents/PII into detector logs when a trace key pointing to a controlled evidence store suffices.

### 12.3. Recommended KPIs

| KPI | Purpose | Denominator Caution |
| --- | --- | --- |
| Detector flagged rate | Monitor anomalies and drift by source | `SUSPECT / (SUSPECT + NOT_SUSPECT)`; report `NOT_SCORED` separately. |
| Accuracy rule decision coverage | Know how many candidates have evidence | `(P+F)/(P+F+U)`, excluding `NOT_APPLICABLE` from numerator. |
| Confirmed error rate | Measure accuracy violations per checked source | `F/(P+F+U)` or `F/(P+F)`; explicitly state which denominator is used. |
| Detector precision / recall | Measure false alarms and missed real errors | Only on fully labeled set at right grain; report size and coverage. |
| Error rate by monetary exposure | Prioritize fixes by business impact | Requires documents, units/currencies, and proper conversion policy. |
| Age of `INSUFFICIENT_DATA` | Track unfinalized reconciliations | Requires owner, SLA, and `recheck_at`. |
| Time to detect / remediate | Assess operational timeliness | Measure from meaningful event/ingest time, not just alert time. |
| Ingest coverage | Know if an entire batch dropped before checking | Source manifest, expected key list, and watermark. |

A drop in `SUSPECT` rate after raising thresholds may simply mean **fewer alerts**, not genuinely more accurate data. KPIs must include metrics on **post-check missed errors**.

## 13. Practice Exercises

### Exercise 1 — Distinguishing Anomalies from True Inaccuracy

Classify by **signal** and **evidence-backed verdict**:

| Scenario | Anomaly | Accuracy |
| --- | --- | --- |
| B2B order 60M, finalized document matches 60M | May be `SUSPECT` if detector wrongly uses retail baseline | `PASS` |
| Retail order 199K, finalized document 189K | Likely `NOT_SUSPECT` | `FAIL` |
| Huge order amount, no finalized document/reference yet | `SUSPECT` if exceeding threshold | `INSUFFICIENT_DATA` |
| Promotional order with amount 0, document matches | Possibly `SUSPECT` due to rarity | `PASS` on reconciliation rule; amount validity depends on policy |
| Refund adjustment `-500` under valid signed-value contract | May look odd if mixed with sales orders | Not wrong if grain and documents match |

**Question:** Why shouldn't the last case immediately trigger the "order total non-negative" rule? **Because the record type/quantity differs**: signed adjustments and order totals follow different rules.

### Exercise 2 — Computing IQR and Signal Verdict

Suppose a same-segment, same-currency baseline has sufficient samples with `Q1 = 100,000`, `Q3 = 300,000` (minor unit VND).

```text
IQR = 300,000 - 100,000 = 200,000
lower_fence = 100,000 - 1.5 * 200,000 = -200,000
upper_fence = 300,000 + 1.5 * 200,000 = 600,000
```

**Task:** Evaluate values 150,000, 600,000, 650,000, and 60,000,000:

- 150,000 and 600,000: `NOT_SUSPECT` per illustrative fences (boundaries inclusive).
- 650,000 and 60,000,000: `SUSPECT`.

**Question:** Can you immediately assign accuracy `FAIL` to 650,000? **No.** Reconcile against actual facts; it could be a valid order.

### Exercise 3 — Rates and Denominators

A batch manifest expects **2,000** orders, of which **1,900** have arrived. The accuracy rule returns `PASS = 1,700`, `FAIL = 80`, `INSUFFICIENT_DATA = 100`, `NOT_APPLICABLE = 20`.

Compute arrival coverage, candidate rows, decision coverage, and confirmed failure share among candidates.

**Answer:**

```text
arrival_coverage = 1,900 / 2,000 = 95%
N = 1,700 + 80 + 100 = 1,880
D = 1,700 + 80 = 1,780
decision_coverage = 1,780 / 1,880 ≈ 94.68%
confirmed_failure_share = 80 / 1,880 ≈ 4.26%
upper_possible_failure_share = (80 + 100) / 1,880 ≈ 9.57%
```

You have no basis to state the accuracy error rate across all 2,000 orders solely from received records. Address the 100 unarrived orders and verify the 100 lacking reconciliation data.

### Exercise 4 — Detector Confusion Matrix

An evaluation set has 500 verified orders with **20 true errors**. The detector catches 15 true errors and falsely flags 35 accurate orders.

**Answer:**

```text
TP = 15
FN = 20 - 15 = 5
FP = 35
TN = (500 - 20) - 35 = 445
precision = 15 / (15 + 35) = 30%
recall = 15 / (15 + 5) = 75%
FPR = 35 / (35 + 445) ≈ 7.29%
FNR = 5 / (5 + 15) = 25%
```

If auditors verify only 50 **flagged** orders without inspecting unflagged ones, **true FN and recall cannot be computed**. Inspect unflagged orders via sampling or a complete verification source.

### Exercise 5 — Writing SQL and Java

1. Modify the IQR CTE in Section 9.1 to group additionally by `product_category` and require at least 50 baseline observations; return `NOT_SCORED` for under-sampled groups.
2. Check uniqueness of `(source_system, order_id, accounting_date)` in the reference table; emit uniqueness rule `FAIL` on duplicates, preventing `LEFT JOIN` from generating multiple accuracy rows.
3. Add `ABS(observed - expected) > tolerance` check in minor units, handling `bigint` safely by casting to `numeric`.
4. Write Java test cases for `SUSPECT + PASS`, `NOT_SUSPECT + FAIL`, `NOT_SCORED + PASS`, and missing reconciliation source.
5. Create a completely empty batch when the manifest expects 100 orders. Explain why neither "0 anomalous records" nor "0 inaccurate records" proves pipeline quality.
6. Persist `run_id`, `dataset_version`, `baseline_version`, `reference_version`, and `recheck_at`; verify whether classification is reproducible for the exact same snapshot.

### Exercise 6 — Evaluating Statements

| Statement | True/False | Explanation |
| --- | --- | --- |
| "Statistical anomalies are always bad data." | **False** | Could be legitimate large orders, campaigns, or genuinely rare events. |
| "Values inside normal range are always accurate." | **False** | True inaccuracies can be small and blend into the distribution. |
| "Reconciling two different systems suffices to know which system is wrong." | **False** | Requires an authoritative source, matching semantics/time, freshness, and event ordering. |
| "Detectors can be used to prioritize investigations." | **True** | Signals focus resources yet never replace documents. |
| "Baselines must account for segment, currency, and point in time." | **True** | Mixing groups inflates FP/FN. |
| "Without a reconciliation watermark, assign `FAIL` to every transaction missing in the ledger." | **False** | Source may simply be incomplete; use `INSUFFICIENT_DATA` and a separate SLA rule. |
| "An accuracy rule can `FAIL` even when the detector raises no suspect alert." | **True** | Labels from independent evidence confirm real-world defects. |
| "Fewer alerts prove data got better." | **False** | Could simply reflect threshold changes or reduced coverage. |

## 14. Key Takeaways

- **Anomaly** is a deviation signal relative to a baseline, whereas **inaccuracy** is a **proven** discrepancy against reality under identical semantics and timestamps. Never treat the two labels as identical.
- An odd value can be accurate; a normal-looking value can be wrong. Concluding accuracy requires an **authoritative source, exact keys, version, unit, period, and ready evidence**.
- Store `SUSPECT/NOT_SUSPECT/NOT_SCORED` separately from `PASS/FAIL/INSUFFICIENT_DATA`; never turn missing reference data into confirmed violations.
- Data profiling and detectors **prioritize verification**, whereas reconciliation and business rules establish conclusions. Monitor **precision/recall, FP/FN, coverage, denominators, costs, and SLAs**.
- DATA_QUALITY controls must combine **SQL/Java, context-aware rules, error-record handling, watermarks, safe replays, and pipeline monitoring**, checking all six quality dimensions rather than only shape or anomaly bounds.
