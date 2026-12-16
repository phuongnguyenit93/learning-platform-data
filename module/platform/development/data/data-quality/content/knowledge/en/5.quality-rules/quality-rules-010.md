# Evaluating False Positives and False Negatives in Quality Rules

> **Chapter:** Quality Rules  
> **Module:** DATA_QUALITY  
> **Goal:** Assess whether a defect-detection rule suffers from **false positives** or **false negatives**; establish ground-truth test sets, compute metrics, tune thresholds, and monitor rule quality using SQL/Java. Evaluation must sit within confirmed semantics, data scope, and timestamps.

## 1. An alert does not automatically equal a data defect

A sales system defines a rule: “If an order is `PAID` yet no `CAPTURED` transaction appears in the payment table, raise an alert.” The rule runs every 5 minutes and flags 300 suspicious orders.

Among those 300 orders:

- Some were genuinely marked `PAID` before money was captured.
- Some already captured payment, yet gateway data **arrived late**.
- Some used alternative payment methods without a `CAPTURED` row on the checked gateway.
- Some are awaiting documents or reconciliation feeds, making conclusions premature.

Blocking all flagged orders immediately rejects many valid orders (**false positives**). Loosening the rule until alerts vanish lets broken orders slip into reports (**false negatives**).

The core question is not just whether a rule flags anomalies, but **whether rule predictions match independently verified real-world truth**. This evaluates the quality of the **checker itself**, distinct from directly measuring defect rates in data.

## 2. Defining false positives, false negatives, and label conventions

To avoid sign confusion, this lesson adopts the convention:

- **Positive** = rule **flags that a record has an error**.
- **Negative** = rule **does not flag an error** after actually checking the record.
- **Ground truth** = independently confirmed error/valid status under **identical definition, scope, and timestamp**.

Then:

| Rule outcome | Actually **defective** | Actually **valid** |
| --- | --- | --- |
| **Flags error** (`FLAG`) | **TP – True Positive**: accurate detection | **FP – False Positive**: false alarm |
| **Does not flag** (`CLEAR`) | **FN – False Negative**: missed defect | **TN – True Negative**: accurate clearance |

**False Positive (FP)**: the rule declares data defective while reliable business evidence confirms it is valid. E.g., the gateway captured funds, yet the settlement feed hadn't synced when the rule ran.

**False Negative (FN)**: the rule declares data clean while independent checks confirm a violation. E.g., a `PAID` order lacks a capture transaction, yet the rule passed because it mistook `AUTHORIZED` for `CAPTURED`.

**True Positive (TP)** and **True Negative (TN)** represent predictions matching evidence. Count `TP/FP/FN/TN` only when **clear ground-truth labels exist**; when evidence is lacking, never force a record into those four cells.

### 2.1. Do not conflate runtime outcome states with the confusion matrix

In operations, a rule's runtime outcome can be:

| Runtime status | Meaning | Enter TP/FP/FN/TN immediately? |
| --- | --- | --- |
| `FLAG` | Rule flags suspected defect; ready for label comparison | **Yes**, if ground truth `ERROR` or `OK` exists. |
| `CLEAR` | Rule ran and found no defect | **Yes**, if ground truth `ERROR` or `OK` exists. |
| `INSUFFICIENT_DATA` | Insufficient data to determine applicability or outcome | **No**; report separately and re-evaluate later. |
| `NOT_APPLICABLE` | Record is outside rule scope per confirmed conditions | **No**; verify accuracy of exclusion rules separately. |
| `EXECUTION_ERROR` | Rule failed to run due to timeout, permission, or infra failure | **No**; this is an execution fault to report separately. |

`CLEAR` is **not** synonymous with `NOT_APPLICABLE`: `CLEAR` comes from a rule **that actually evaluated an in-scope subject**, whereas `NOT_APPLICABLE` means the rule had no mandate on that case.

Similarly, a `NULL` can be a definite `FAIL` for mandatory `order_id`, yet emit `INSUFFICIENT_DATA` for `amount >= 0` if amount is missing. Design rules independently and preserve separate reasons.

## 3. Computing metrics from the confusion matrix

Suppose a ground-truth validation set contains **2,000** in-scope orders, independently verified as 100 defective and 1,900 valid. The rule outputs:

| | Actually defective | Actually valid | Total |
| --- | ---: | ---: | ---: |
| Rule flags `FLAG` | TP = 80 | FP = 90 | 170 |
| Rule clears `CLEAR` | FN = 20 | TN = 1,810 | 1,830 |
| **Total** | **100** | **1,900** | **2,000** |

Metrics:

| Metric | Formula | Result | Interpretation |
| --- | --- | ---: | --- |
| **Precision** | `TP / (TP + FP)` | `80/170 ≈ 47.06%` | Among alerts, how many are real defects? |
| **Recall / Sensitivity / TPR** | `TP / (TP + FN)` | `80/100 = 80%` | Among real defects, how many did the rule catch? |
| **False positive rate (FPR)** | `FP / (FP + TN)` | `90/1900 ≈ 4.74%` | Among valid records, how many were falsely flagged? |
| **False negative rate (FNR)** | `FN / (FN + TP)` | `20/100 = 20%` | Among real defects, how many slipped past? |
| **Specificity / TNR** | `TN / (TN + FP)` | `1810/1900 ≈ 95.26%` | Among valid records, how many were rightly cleared? |
| **Accuracy** | `(TP + TN) / (TP + FP + FN + TN)` | `1890/2000 = 94.5%` | Overall correct classification rate on labeled set. |
| **F1-score** | `2TP / (2TP + FP + FN)` | `160/270 ≈ 59.26%` | Harmonic mean of precision and recall. |

Any zero denominator must return **undefined** (`NULL` or equivalent), never hardcoded 0% or 100%. For example, with zero alerts raised, precision is `0/0`: you cannot claim all alerts were accurate.

### 3.1. Why 94.5% accuracy can still be inadequate

Only 5% of data is truly defective (`100/2000`). A dummy check that **always says “no error”** achieves `1900/2000 = 95%` accuracy—higher than 94.5%—yet has **0% recall** and misses all 100 defects.

Therefore, when true defects are rare, `accuracy` creates a false sense of security. For critical rules covering payments, revenue, order keys, or mandatory fields, prioritize **recall, FP volume, alert-handling cost, FN impact, and unevaluated rate**.

### 3.2. Do not confuse rule accuracy with data accuracy

`precision = 47.06%` **does not mean** 47.06% of orders are accurate or 52.94% are bad. It means **out of 170 alerts**, 80 were confirmed errors. The true defect rate in the **ground-truth set** is `100/2000 = 5%`. Generalizing error rates to the full population requires verifying sampling design and coverage.

All formulas also assume ground-truth labels are accurate and match the rule's exact definition; mislabeled or time-shifted truth data skews checker evaluation.

## 4. Building a trustworthy ground-truth set

This is often the hardest part. Without verified truth labels, claims about FP/FN are guesswork.

### 4.1. Lock down defect definitions before labeling

For payment rules, confirm:

1. Does `PAID` mean **funds actually captured** (*captured*) or merely authorized (*authorized*)?
2. Which payment methods must emit a `CAPTURED` event on the audited gateway? What about bank transfers, internal wallets, or COD?
3. At **what timestamp** are order records and reference transactions compared? Can refunds or post-capture cancellations occur?
4. Which reference system is authoritative? Has the watermark covered the target timestamp?
5. Can one order have multiple transactions/captures? Does the rule compare summed amounts or merely existence of a transaction?

An alert can be an FP **because the rule is flawed**, or because the ground-truth label is wrong. Both demand different fixes. Ground-truth datasets must record **evidence source, timestamp, labeling guidelines, and label owner**.

### 4.2. Sample both sides adequately

**Manually reviewing only flagged rows cannot measure FN**: `CLEAR` rows go uninspected, leaving missed defects invisible.

Labeling practices should:

- Sample both `FLAG` **and** `CLEAR`; span sources, tenants, periods, statuses, and risk tiers.
- Prefer **probability random sampling** when generalizing rates to the full population; for rare errors, stratified sampling/oversampling suspicious cohorts is valid provided sampling weights are stored for weighted metrics.
- Intentionally include edge cases: `NULL`, zero values, split payments, late arrivals, refunds, foreign currencies, and transitional states.
- Use dual independent reviewers with adjudication when needed; retain `UNRESOLVED` rather than forcing guesses into `ERROR` or `OK`.
- Hold out a validation set **untouched during threshold tuning** to verify changes without overfitting.

**Sampling bias note:** deliberately picking 100 flagged and 100 cleared rows produces a `TP/(TP+FP)` on those 200 rows that **does not reflect system-wide precision**, because sampling altered the `FLAG` proportion. When selection probabilities are known, use weighted counts with appropriate error bounds; otherwise report metrics strictly as sample-scoped.

### 4.3. Insufficient evidence: never force into the four cells

Records must stay out of the **verified confusion-matrix denominator** when:

- Reconciliation feeds are still arriving or watermarks have not reached the cutoff.
- It is uncertain whether a semantic change had taken effect.
- The record falls outside rule scope yet exclusion conditions remain unverified.
- Ground-truth sources conflict without final adjudication.
- The check timed out or failed to run.

However, **never drop these from reporting**: track `UNRESOLVED` counts, labeling coverage, `INSUFFICIENT_DATA`, unexecuted rules, wait age, and reprocessing rates. High precision on 5% labeled data proves nothing about the remaining 95%.

## 5. False positives and false negatives across the six quality dimensions

| Dimension | FP example (false alarm) | FN example (missed defect) | Verification criteria |
| --- | --- | --- | --- |
| **Completeness** | Flagging missing `customer_id` on valid guest orders. | Missing an entire unarrived batch because only `NULL`s on received rows were checked. | Grain, mandatory conditions, manifest, and source row/key counts. |
| **Validity** | Rejecting 0-amount orders despite valid 100% promos. | Checking numeric type only while ignoring forbidden negative values. | Units, value domains, and active exceptions. |
| **Accuracy** | Alerting revenue mismatch by comparing pre-tax vs. post-tax amounts. | Missing discount miscalculation because final value remained positive. | Business formula, currency, matching period, and authoritative documents. |
| **Consistency** | Flagging payment-status mismatch before second source syncs. | Treating `AUTHORIZED` as `CAPTURED`, missing true conflict. | Timestamps, watermarks, canonical state mappings. |
| **Uniqueness** | Flagging valid duplicate `order_id`s in a multi-event **event log**. | Missing **cross-batch** duplicates by grouping only per batch. | Grain, business keys, source/tenant scope, and versions. |
| **Timeliness** | Alerting lateness on a holiday when the source has no scheduled publish. | Missing stalled ingestion because empty-set `MAX(ingested_at)` went unhandled. | Source schedule, SLA, watermark, timezone, and live activity. |

This shows FP/FN stem from **overly broad/narrow rules, missing semantics, wrong scope, wrong timing, or flawed measurement design**. Never jump straight to patching SQL predicates without understanding the root cause category.

## 6. Designing rules to cut false alarms while catching real defects

### 6.1. Separating applicability, prerequisites, pass condition, and consequences

Example rule: “Gateway-A `PAID` orders must have a `CAPTURED` transaction.”

| Component | Example specification |
| --- | --- |
| **Scope** | `payment_method = 'GATEWAY_A'`, orders at reconciliation stage. |
| **Prerequisites** | Transaction ID and order ID known; Gateway-A feed synced up to reconciliation time. |
| **Pass condition** | Confirmed capture evidence per agreed definition, not merely `AUTHORIZED`. |
| **Valid exclusions** | Non-Gateway-A payment methods: `NOT_APPLICABLE`; or separately verified zero-value policy. |
| **Insufficient evidence** | Watermark behind or reference unavailable: `INSUFFICIENT_DATA`. |
| **Violation** | Prerequisites met yet no capture evidence exists: `FLAG`. |

A naive rule like “`PAID` with no `CAPTURED` in the latest table is defective” spawns heavy FP by ignoring timing, payment method, and business specs. Yet exempting **all** transitional orders risks increasing FN. Use **verified, time-bounded conditions backed by monitoring metrics**.

### 6.2. Thresholds are a trade-off decision

For volume-anomaly checks, rules may trigger when `abs(z_score) > threshold` or a ratio exceeds a calibrated limit. Lowering thresholds typically raises **recall** and alert counts while increasing **FP**; raising thresholds lowers FP while increasing **FN** risk. Measure this trade-off on **verified labeled sets** rather than assuming linearity or parity across sources.

| Illustrative config on same labeled set | TP | FP | FN | TN | Precision | Recall |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| More sensitive | 90 | 180 | 10 | 1,720 | 33.33% | 90% |
| Balanced | 80 | 90 | 20 | 1,810 | 47.06% | 80% |
| Stricter | 60 | 30 | 40 | 1,870 | 66.67% | 60% |

All three rows have 100 true errors and 1,900 clean records. These are **simulated figures** illustrating trade-offs, not universal benchmarks. Pick thresholds by criticality and triage capacity, not merely to maximize F1.

### 6.3. Costs of FP and FN

| Error type | Typical consequences | How to measure |
| --- | --- | --- |
| **FP** | Unnecessary manual triage, blocked good orders, delayed publishing, alert fatigue. | Triage minutes/false alarm, wrongly quarantined rows, pipeline halt hours. |
| **FN** | Wrong reports, misstated revenue, duplicate rows leaking through, unaddressed customer issues. | Post-audit escaped defects, impacted monetary value, dwell time, remediation cost. |

When reasonably quantifiable, expected cost can compare configurations:

```text
estimated_decision_cost =
    FP * cost_per_false_alarm
    + FN * cost_per_missed_error
    + execution_cost
    + labeling_and_maintenance_cost
```

For example, suppose triaging one FP takes 10 minutes, whereas an escaped payment defect takes 180 minutes on average. With the balanced config above: `90 × 10 + 20 × 180 = 4,500` estimated triage minutes (excluding compute and fixed costs). More sensitive: `180 × 10 + 10 × 180 = 3,600` minutes; stricter: `30 × 10 + 40 × 180 = 7,500` minutes. This illustrates **minute-based cost assumptions** only—it does not prove the most sensitive rule is always optimal.

Because financial/risk impacts vary wildly across defects, **severity-weighted prioritization** is often better than treating all FNs equally. Also cap triage load and release delays so an overly sensitive rule does not paralyze operations.

## 7. PostgreSQL SQL: comparing rule outputs against ground-truth labels

Assume two illustrative tables:

- `dq_predictions(run_id, rule_id, rule_version, record_key, outcome, evaluated_at)` with `outcome IN ('FLAG', 'CLEAR', 'INSUFFICIENT_DATA', 'NOT_APPLICABLE')`; **one row per `run_id + rule_id + rule_version + record_key`**.
- `dq_labels(label_set_id, record_key, truth, evidence_as_of)` with `truth IN ('ERROR', 'OK', 'UNRESOLVED')`; **one final label per `label_set_id + record_key`**.

In multi-source systems, `record_key` should include `source_system`, `tenant_id`, and identifier versions. This minimal example assumes keys are already unique within scope and labels match the exact semantics/timestamp of `run_id`.

### 7.1. Separating the four cells and uncomputable cases

```sql
WITH compared AS (
    SELECT
        p.record_key,
        p.outcome,
        l.truth
    FROM dq_predictions AS p
    LEFT JOIN dq_labels AS l
      ON l.record_key = p.record_key
     AND l.label_set_id = :label_set_id
    WHERE p.run_id = :run_id
      AND p.rule_id = :rule_id
      AND p.rule_version = :rule_version
),
counts AS (
    SELECT
        COUNT(*) AS total_predictions,
        COUNT(*) FILTER (
            WHERE outcome = 'FLAG' AND truth = 'ERROR'
        ) AS tp,
        COUNT(*) FILTER (
            WHERE outcome = 'FLAG' AND truth = 'OK'
        ) AS fp,
        COUNT(*) FILTER (
            WHERE outcome = 'CLEAR' AND truth = 'ERROR'
        ) AS fn,
        COUNT(*) FILTER (
            WHERE outcome = 'CLEAR' AND truth = 'OK'
        ) AS tn,
        COUNT(*) FILTER (
            WHERE outcome = 'INSUFFICIENT_DATA'
        ) AS insufficient_predictions,
        COUNT(*) FILTER (
            WHERE outcome = 'NOT_APPLICABLE'
        ) AS not_applicable_predictions,
        COUNT(*) FILTER (
            WHERE outcome IN ('FLAG', 'CLEAR')
              AND (truth IS NULL OR truth = 'UNRESOLVED')
        ) AS predictions_without_final_label
    FROM compared
)
SELECT
    *,
    tp + fp + fn + tn AS verified_comparisons,
    ROUND(tp::numeric / NULLIF(tp + fp, 0), 4) AS precision,
    ROUND(tp::numeric / NULLIF(tp + fn, 0), 4) AS recall,
    ROUND(fp::numeric / NULLIF(fp + tn, 0), 4) AS fpr,
    ROUND(fn::numeric / NULLIF(fn + tp, 0), 4) AS fnr,
    ROUND((tp + tn)::numeric /
          NULLIF(tp + fp + fn + tn, 0), 4) AS accuracy,
    ROUND(2.0 * tp / NULLIF(2 * tp + fp + fn, 0), 4) AS f1
FROM counts;
```

`:run_id`, `:rule_id`, `:rule_version`, and `:label_set_id` are **application bind parameters**, not built-in PostgreSQL variables. When running directly, use your client driver's parameter binding.

The query returns 0 counts when empty, and uses `NULLIF` so invalid denominators yield `NULL`. **Never** add `INSUFFICIENT_DATA`, `NOT_APPLICABLE`, or `UNRESOLVED` labels into TP/FP/FN/TN.

**Key limitation:** `LEFT JOIN` multiplies rows if `dq_labels` contains duplicate labels per `record_key` or `dq_predictions` has duplicate rows. Enforce uniqueness and adjudicate final labels before computing confusion matrices. The query also misses **records completely absent from `dq_predictions`**, so pair it with an independent execution-coverage check against the source manifest.

### 7.2. Separating coverage-loss failures

Before citing recall, confirm the rule ran across expected data:

```sql
SELECT
    p.run_id,
    p.rule_id,
    COUNT(*) AS prediction_rows,
    COUNT(DISTINCT p.record_key) AS distinct_record_keys,
    COUNT(*) FILTER (
        WHERE p.outcome = 'INSUFFICIENT_DATA'
    ) AS insufficient_rows
FROM dq_predictions AS p
WHERE p.run_id = :run_id
  AND p.rule_id = :rule_id
GROUP BY p.run_id, p.rule_id;
```

`COUNT(DISTINCT)` ignores `NULL`, so check blank/missing keys separately if `record_key` can be absent. Compare evaluated records against the **expected-population manifest** and source key list to find completely skipped records. A rule with 95% recall **on evaluated rows** can still have poor effective coverage if it ran on only 10% of source rows.

### 7.3. Investigating root causes by segment

If labels and predictions carry `source_system`, `payment_method`, and `event_date`, slice metrics along those dimensions; otherwise overall averages can hide one severely broken source.

Segment only where each bucket has an **interpretable denominator**; 1/1 accurate alert is not proof of 100% precision. Report raw TP/FP/FN/TN counts alongside rates and flag small sample sizes. When rules evolve, pin `rule_version` so multi-period comparisons do not mix versions.

## 8. Java 17: computing confusion matrices with insufficient-data handling

The Java snippet below summarizes **one rule on one validation set**, with `Prediction` as rule output and `Truth` as ground truth. A `null` truth means no final label yet.

```java
import java.util.List;
import java.util.Objects;

public final class RuleErrorMetrics {
    public enum Prediction {
        FLAG, CLEAR, INSUFFICIENT_DATA, NOT_APPLICABLE
    }
    public enum Truth { ERROR, OK, UNRESOLVED }

    public record LabeledResult(
        String recordKey, Prediction prediction, Truth truth
    ) {}

    public record Metrics(
        long tp, long fp, long fn, long tn,
        long insufficient, long notApplicable, long unlabeled,
        Double precision, Double recall, Double fpr, Double fnr,
        Double accuracy, Double f1
    ) {}

    public static Metrics calculate(List<LabeledResult> results) {
        Objects.requireNonNull(results, "results");
        long tp = 0, fp = 0, fn = 0, tn = 0;
        long insufficient = 0, notApplicable = 0, unlabeled = 0;

        for (LabeledResult item : results) {
            Objects.requireNonNull(item, "result");
            Prediction prediction = Objects.requireNonNull(
                item.prediction(), "prediction"
            );
            if (prediction == Prediction.INSUFFICIENT_DATA) {
                insufficient++;
                continue;
            }
            if (prediction == Prediction.NOT_APPLICABLE) {
                notApplicable++;
                continue;
            }
            Truth truth = item.truth();
            if (truth == null || truth == Truth.UNRESOLVED) {
                unlabeled++;
                continue;
            }
            if (prediction == Prediction.FLAG && truth == Truth.ERROR) {
                tp++;
            } else if (prediction == Prediction.FLAG && truth == Truth.OK) {
                fp++;
            } else if (prediction == Prediction.CLEAR &&
                       truth == Truth.ERROR) {
                fn++;
            } else if (prediction == Prediction.CLEAR &&
                       truth == Truth.OK) {
                tn++;
            }
        }

        long verified = tp + fp + fn + tn;
        return new Metrics(
            tp, fp, fn, tn, insufficient, notApplicable, unlabeled,
            ratio(tp, tp + fp),
            ratio(tp, tp + fn),
            ratio(fp, fp + tn),
            ratio(fn, fn + tp),
            ratio(tp + tn, verified),
            ratio(2 * tp, 2 * tp + fp + fn)
        );
    }

    private static Double ratio(long numerator, long denominator) {
        if (denominator == 0L) return null;
        return (double) numerator / denominator;
    }
}
```

Limitations to address for production:

- **No duplicate-key guard** in this Java class: ensure each record/rule has one prediction and one final label beforehand, or aggregate via `Map` with explicit conflict rules.
- `INSUFFICIENT_DATA` and `NOT_APPLICABLE` are tallied **regardless of label presence**; thus `unlabeled` counts only `FLAG/CLEAR` items lacking a final label. Never interpret `unlabeled` as total missing labels across the entire pipeline.
- **Cannot measure defect rates on unchecked data** with this class alone. Add manifests, expected counts, prediction counts, and labeling coverage.
- `Double null` signifies an invalid denominator. When serializing to JSON or rendering dashboards, display “Insufficient data” instead of turning it into 0.
- Attach `rule_id`, `rule_version`, `dataset_version`, `as_of`, and `label_set_id` in run metadata for reproducibility.

### 8.1. Testing boundary cases

| Input | Assertion to check |
| --- | --- |
| `FLAG + ERROR` | `tp` increments by 1. |
| `FLAG + OK` | `fp` increments by 1. |
| `CLEAR + ERROR` | `fn` increments by 1. |
| `CLEAR + OK` | `tn` increments by 1. |
| `INSUFFICIENT_DATA + any truth` | `insufficient` increments; four cells unchanged. |
| `NOT_APPLICABLE` | `notApplicable` increments; check scope policy separately. |
| `CLEAR + UNRESOLVED` | `unlabeled` increments; never infer TN or FN. |
| Empty list | All counts 0; rates without denominators are `null`. |

If a rule alerts by **group** rather than record (e.g., a duplicate-key group), align the **evaluation unit** in ground truth: never divide alerted groups by ground-truth row counts.

## 9. Tracking FP/FN in pipelines

```mermaid
flowchart TD
    A["Lock rule, grain, scope, and version"] --> B["Evaluate input data"]
    B --> C["Store FLAG / CLEAR / INSUFFICIENT / N/A"]
    C --> D["Independent labeled ground-truth set"]
    D --> E["Join on matching key, time, and semantics"]
    E --> F["Count TP / FP / FN / TN and indeterminate groups"]
    F --> G["Compute precision, recall, FPR, FNR, coverage"]
    G --> H["Analyze FP/FN by root cause and impact"]
    H --> I["Tune rule / threshold, bump version"]
    I --> J["Re-evaluate on independent test set"]
    J --> K["Deploy, monitor, and maintain lineage"]
    K --> B
```

Each evaluation run should store:

| Field | Purpose |
| --- | --- |
| `run_id`, `rule_id`, `rule_version` | Exact traceability of evaluation run and config. |
| `source_system`, `dataset_version`, `grain`, `scope` | Keeps numerators/denominators aligned. |
| `evaluation_time`, `reference_watermark` | Verifies data and truth timestamps align. |
| `label_set_id`, `label_version`, `label_coverage` | Tracks truth origin, changes, and coverage. |
| `TP/FP/FN/TN`, `insufficient`, `not_applicable`, `unlabeled` | Reports raw counts before derived rates. |
| `execution_status`, `duration_ms`, `bytes_scanned` | Separates rule logic flaws from execution errors and cost. |
| `owner`, `reason_code`, `recheck_at` | Identifies assignee and review cadence. |

**Multi-source slicing:** track rates by source, tenant, segment, and time. If source mix in the labeled set shifts across two months, overall precision can move even while per-source rule quality stays constant; check segment weights and denominators before blaming the rule.

### 9.1. Handling FPs

When verifying a false alarm:

1. Align label and rule timestamps; verify the reference source wasn't merely stale.
2. Check **valid scope/exclusions**: guest orders, off-gateway payments, zero-amount orders, non-operating holidays, multi-version event logs.
3. Inspect type errors, `NULL`s, row-multiplying `JOIN`s, timezones, units, and rounding rules.
4. Update predicates or grace windows per business decision; version the rule and verify the edit does not raise FN.

Never mutate real data just to make alerts vanish. If an FP stems from bad labeling, fix the ground-truth process rather than adding bad waivers to a sound rule.

### 9.2. Handling FNs

When escaped defects surface in post-audits, reconciliations, or incidents:

1. Confirm it is a real defect **within the rule's scope and SLA**.
2. Check whether the rule ran on that record, or whether the record **was never ingested** and dropped before evaluation.
3. Trace the leak path: `NULL` dropped by `WHERE`, overly loose thresholds, missing status branches, flawed `JOIN`s, batch-only rules, or late/backfilled arrivals.
4. Add regression tests and re-measure **recall, precision, coverage, and detection lag** on an independent ground-truth set before releasing the new version.

**Source-level misses** (an entire missing batch) cannot be caught solely by FN over predicted records. Check completeness/freshness using manifests, expected key counts, watermarks, and run schedules.

## 10. Rule selection and release lifecycle

An operational workflow:

1. **Define defect and impact:** record business rules, grain, population, severity, units, timing, and owners.
2. **Profile:** inspect real data—distributions, missingness, uniqueness, known exceptions, latency, and tricky segments.
3. **Build initial rule:** implement executable SQL/Java; separate `FLAG`, `CLEAR`, `INSUFFICIENT_DATA`, `NOT_APPLICABLE`.
4. **Build ground truth:** label both flagged and cleared samples using trusted sources, matching timestamps, and documented sampling.
5. **Measure and analyze:** compute TP/FP/FN/TN, precision/recall/FPR/FNR, coverage, detection latency, and cost.
6. **Choose risk-based thresholds:** define minimum recall, acceptable false-alarm budget, triage cost, and release SLAs. Example thresholds in this lesson are not defaults.
7. **Validate versions on holdout data:** compare before/after, log change rationale, preserve edge-case and rare-source regressions.
8. **Monitor in production:** track alerts, post-audit escapes, pending rates, execution failures, drift, and source shifts; re-evaluate when data or semantics change.

For high-stakes rules—revenue recognition, payment-key uniqueness, major automated decisions—define **dedicated blocking/quarantine criteria**. A `WARNING` rule may alert and allow continuation, while a `CRITICAL` rule blocks publishing per policy. `FLAG` describes **rule behavior**; operational decisions depend on risk and evidence confidence.

## 11. Practice exercises

### Exercise 1 — Building a confusion matrix

Out of 500 confirmed ground-truth records, there are **40 true defects**. The rule catches 30 defects and falsely flags 25 valid records.

**Task:** Compute TP, FP, FN, TN, precision, recall, FPR, and accuracy.

**Answer:**

```text
TP = 30
FN = 40 - 30 = 10
FP = 25
TN = (500 - 40) - 25 = 435
precision = 30 / (30 + 25) ≈ 54.55%
recall = 30 / (30 + 10) = 75.00%
FPR = 25 / (25 + 435) ≈ 5.43%
accuracy = (30 + 435) / 500 = 93.00%
```

Follow-up: Is “93% accuracy” enough to declare the rule suitable for financial data controls? **Not sufficient**, because 10/40 true defects (25%) escaped, and FPs create triage work or block valid records.

### Exercise 2 — When `CLEAR` rows have no labels

A batch has 1,000 rows; the rule flags 100 rows, all manually reviewed yielding 70 true errors and 30 false alarms. The remaining 900 `CLEAR` rows are **unlabeled**.

**Question:** Can precision be computed? Can recall or FN be computed?

**Hint:** On the 100 labeled alerts, `precision = 70/100 = 70%`. **Recall cannot be computed yet** because true defects among the 900 `CLEAR` rows are unknown. Never claim `FN=0` or `recall=100%`; perform proper sampling or reconciliation on cleared rows.

### Exercise 3 — Thresholds and cost

Using the three configs from Section 6.2, assume FP triage costs 5 minutes and FN remediation costs 120 minutes, ignoring run costs:

| Config | FP | FN | Estimated cost |
| --- | ---: | ---: | ---: |
| More sensitive | 180 | 10 | `180×5 + 10×120 = 2,100` min |
| Balanced | 90 | 20 | `90×5 + 20×120 = 2,850` min |
| Stricter | 30 | 40 | `30×5 + 40×120 = 4,950` min |

**Question:** Should you always pick the most sensitive config? **Not automatically**: it still depends on hourly triage capacity, run cadence, label reliability, severity of individual FNs, and tolerable alert noise.

### Exercise 4 — Designing a context-aware rule

Task: write a rule checking `PAID` orders missing `CAPTURED`:

- Specify exact in-scope `payment_method` values, payment timestamps, and maximum acceptable delay.
- Define conditions for `FLAG`, `CLEAR`, `INSUFFICIENT_DATA`, and `NOT_APPLICABLE`.
- Create at least four test records: successful capture, truly uncaptured payment, captured yet late event, off-gateway method.
- Design ground-truth sampling across **both `FLAG` and `CLEAR`**, recording `label_set_id`.
- Propose daily/source/version metrics: `TP/FP/FN/TN`, precision, recall, coverage, unlabeled count, wait age, and blocked releases.

**Verification requirement:** When the watermark has not passed the `PAID` timestamp, missing `CAPTURED` must not become a definite `FLAG`. Once reference data is complete with matching semantics, confirmed discrepancies must be handled per policy.

### Exercise 5 — Spotting misconceptions

| Statement | True/False | Explanation |
| --- | --- | --- |
| “Zero alerts means the rule missed nothing.” | **False** | Must independently inspect `CLEAR` rows and unchecked data. |
| “90% precision means 90% of source data is clean.” | **False** | Precision measures **alert accuracy**, not overall data quality. |
| “`NULL` is always `INSUFFICIENT_DATA`.” | **False** | `NULL` in mandatory fields can be a definite `FAIL`. |
| “Labeling only flagged rows lets us measure recall.” | **False** | Misses FN in non-flagged rows. |
| “Ground truth must share semantics and timestamps.” | **True** | Mismatched periods or definitions create artificial FP/FN. |
| “Raising recall can increase false positives.” | **True, commonly** | Measure threshold/cost trade-offs on real data. |
| “A green job run proves the rule is trustworthy.” | **False** | Logic, scope, labels, and coverage may still be wrong. |

## 12. Key takeaways

- **False positives (FP)** flag valid data as broken; **false negatives (FN)** fail to flag actual defects. Confirm either only with reliable ground-truth evidence.
- **Precision** answers “are alerts accurate?”, **recall** answers “how many true defects were caught?”, and **FPR/FNR** measure false-alarm/miss risks over proper denominators. Overall `accuracy` can hide risk when errors are rare.
- Always track **rule coverage and labeling coverage**. `INSUFFICIENT_DATA`, `NOT_APPLICABLE`, unresolved labels, and job failures never belong in the confusion matrix.
- Cutting FP/FN requires understanding **semantics, grain, authoritative sources, timing, exceptions, thresholds, and impact costs**, then validating refinements on an independent ground-truth set.
- Reliable `DATA_QUALITY` systems unite **profiling, SQL/Java rules, reconciliation, six-dimension metrics, defect handling, and pipeline monitoring**. Every conclusion requires explicit scope, version, denominator, and evidence.
