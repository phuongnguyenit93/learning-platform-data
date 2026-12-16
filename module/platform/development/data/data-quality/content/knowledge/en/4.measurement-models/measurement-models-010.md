# Evaluating Reliability, Coverage, and Cost of Measurements

> **Chapter:** Measurement Models  
> **Module:** DATA_QUALITY  
> **Objective:** Learn how to evaluate **whether a data quality measurement is trustworthy**, **whether enough of the target scope has been observed**, and **what the execution, maintenance, and defect costs are**. Learners practice building metrics, profiling data, setting thresholds, monitoring pipelines, and implementing controls in SQL/Java.

## 1. Is a Check Reporting "99% Pass" Enough to Trust?

Suppose a dashboard reports: "99% of orders passed the amount check." Before accepting the result, you need to know:

1. **Reliability:** Does the rule reflect the right business semantics? Did the checker execute successfully? Is reference data updated to the same timestamp? If re-run on the same snapshot and rule version, does it produce the exact same outcome?
2. **Coverage:** Is "99%" computed over all expected orders, over ingested orders, over a sample, or only over orders with non-null amounts? Did it skip an entire data source or peak hour?
3. **Cost:** To obtain that result, how much data had to be scanned, how long did it take, how many reconciliation system calls were consumed, how much effort went into triaging false alarms, and did it slow down the pipeline?

A check can be **accurate on what it inspected yet have low coverage**; have **100% coverage yet wrong definitions**; or be **reliable with high coverage yet too expensive to run on every event**. These three axes must be reported separately.

In the DATA_QUALITY module, the ultimate goal is evaluating data across **completeness, validity, accuracy, consistency, uniqueness, and timeliness**. Reliability, coverage, and cost are **properties of the measurement process across those dimensions**, not replacements for the six quality dimensions.

## 2. Three Axes for Evaluating a Measurement

| Axis | Question | Required Evidence | Common Pitfall |
| --- | --- | --- | --- |
| **Reliability** (*measurement trustworthiness*) | Was the result produced using the right definition, sufficient evidence, and a reproducible process? | Rule version, authoritative source, data timestamp, tests with known cases, execution history, rerun drift. | "SQL ran without errors" treated as "data is definitely right." |
| **Coverage** | How much of the **target scope needing evaluation** was actually evaluated? | Source expected total, received count, in-scope count, decided count, missing share, unarrived sources/partitions. | Using checked records as denominator and forgetting unarrived records. |
| **Cost** | How many resources and how much effort are needed to sustain measurements at the required cadence? | Bytes scanned, runtime, CPU/memory, queries/API calls, storage, operational effort, cost of missed defects. | Counting only compute bills while ignoring latency, false alarms, and escaped-defect impact. |

**No single composite score** faithfully reflects all three axes in every situation. If a scorecard is used, publish weights, minimum constraints, and decision rules. In particular, never let low cost compensate for a semantically wrong check or uninspected critical data streams.

## 3. Modeling a Measurement Result Before Evaluating It

Each measurement should include at minimum:

| Component | Meaning | Example |
| --- | --- | --- |
| `rule_id`, `rule_version` | Which rule, which definition? | `ORDER_AMOUNT_NON_NEGATIVE_V2` |
| `dataset`, `batch_id`, `source_system` | Data and check scope | `orders_snapshot`, batch 2026-12-10-10h |
| `grain`, `scope` | Counting unit and applicability filter | One row / latest order state; system A orders only |
| `evaluated_at`, `data_as_of` | Check execution time and inspected data timestamp | 10:15, snapshot as of 10:00 |
| `expected_count` | Expected orders/records from independent evidence | Source manifest or verified watermark |
| `observed_count` | Actually received count, including errored rows | 9,800 |
| `pass/fail/insufficient/not_applicable` | Classification for **one rule** | 9,000 / 100 / 500 / 200 |
| `execution_status` | Technical execution status of measurement | `SUCCEEDED`, `TIMED_OUT`, `SKIPPED` |
| `evidence_version`, `reason_code` | Basis for conclusion / missing basis | Manifest v3, `REFERENCE_NOT_READY` |
| `runtime_ms`, `bytes_scanned`, `api_calls` | Operational cost | Actual telemetry measured per run |

At the record level, a check can return `PASS`, `FAIL`, or `INSUFFICIENT_DATA`. Separate `NOT_APPLICABLE` for out-of-scope records, and store `execution_status` independently so timeouts are never labeled data failures. When a row violates multiple rules, store **multiple per-rule outcomes** rather than collapsing into a single label that loses detail.

### 3.1. Confirming What Is Being Measured

For example, `total_amount_minor` in an order snapshot table must be non-negative. An `amount >= 0` rule classifies:

- `PASS`: amount known, currency unit confirmed, value non-negative.
- `FAIL`: amount known and negative within a scope where negatives are forbidden.
- `INSUFFICIENT_DATA`: amount missing for **the non-negative comparison alone**.
- `NOT_APPLICABLE`: only when the rule has **explicit exclusion conditions**; never arbitrarily put 0-amount orders or refunds here.

An independent **completeness** rule will mark `FAIL` if a mandatory amount is missing. Amount accuracy still requires **reconciling against a trustworthy source**, because a positive value may have a wrong discount. Separating rules is the first prerequisite for assessing reliability.

## 4. Reliability: How Trustworthy Is the Result?

Reliability is more than **check execution success rate**. Examine at least four facets:

1. **Semantic correctness:** does the rule reflect business regulations, grain, data types, units, versions, and valid exceptions?
2. **Implementation correctness:** are SQL/Java expressions, `NULL` handling, filters, rate calculations, and thresholds accurate?
3. **Evidence trustworthiness:** is source/reconciliation data complete, time-aligned, accessible, and confirmed as authoritative?
4. **Reproducibility and stability:** do the same inputs, rule version, and evaluation timestamp yield identical results? Are changes over time explained by data or policy changes?

### 4.1. Rule Correctness and Stability Are Not the Same

A rule `COUNT(*) WHERE email LIKE '%@%'` may always yield the same percentage on reruns, yet that check **does not prove the email can actually receive mail**. It is computationally deterministic, yet weak on real-world validity.

Likewise, checking `order_id` with `COUNT(DISTINCT order_id)` skips `NULL`s, making duplicate rates look cleaner. To trust the result, report missing-key rows, duplicate key groups, and full check scope separately.

### 4.2. Validating Against Labeled Ground Truth

When an independently business-verified dataset exists, measure the accuracy of the **defect detector**:

| | Actually Defective | Actually Clean |
| --- | ---: | ---: |
| Check **flags defect** | True Positive (`TP`) | False Positive (`FP`) |
| Check **does not flag** | False Negative (`FN`) | True Negative (`TN`) |

Commonly used metrics:

```text
precision   = TP / (TP + FP)      # Among alerts, how many are true defects?
recall      = TP / (TP + FN)      # Among true defects, how many were caught?
specificity = TN / (TN + FP)      # Among clean data, how much was rightly left alone?
```

**Example:** a reference dataset of 1,000 records contains 100 business-confirmed defective records and 900 clean records. The check flags 120 records: `TP=90`, `FP=30`, `FN=10`, `TN=870`.

| Metric | Value | Meaning |
| --- | ---: | --- |
| Precision | `90 / 120 = 75%` | Roughly three out of four alerts are true defects on this reference set. |
| Recall | `90 / 100 = 90%` | 10 real defects were still missed. |
| Specificity | `870 / 900 ≈ 96.67%` | Most clean data was not falsely flagged. |

These rates reflect **only the labeled set**. If you label only flagged rows, true recall cannot be computed because unseen defects among unflagged rows are unknown. If the reference set is unrepresentative across sources/tenants/peak days, do not mechanically extrapolate to the entire system.

**Important:** `precision` and `recall` measure detector capability against reference labels; they are **not** "percentage of quality data." A check with high precision can still miss many defects (low recall).

### 4.3. Verifying Reproducibility

A trustworthy measurement should pin down:

- **Snapshot or data version:** avoid comparing two runs after the source table mutated.
- **`rule_version` and threshold config:** never compare results of two different rule definitions directly.
- **Evaluation timestamp and watermark:** replace uncontrolled `NOW()` with an `evaluation_time` parameter persisted alongside `run_id` when computing timeliness.
- **Rounding and unit conversion logic:** currencies, timezones, and percentages must share uniform definitions.
- **Reconciliation source readiness:** if reference data is not fresh enough, hold `INSUFFICIENT_DATA` and record the reason.

Different results on the exact same snapshot and inputs point to non-determinism, mutating reference sources, unpinned updates, or implementation bugs. Conversely, a **reproducible** result alone does not guarantee right semantics.

### 4.4. Execution-Level Reliability

You can measure:

```text
execution_success_rate =
    successful_rule_runs / scheduled_rule_runs
```

For example, 990/1,000 successful runs = 99% **check availability** in the period. It does not prove 99% of data is valid. Track `TIMED_OUT`, `SKIPPED`, retry counts, and reference source availability separately. A rule that executes successfully yet uses wrong semantics still produces untrustworthy results.

## 5. Coverage: How Much of What Needed Checking Was Actually Measured?

**Coverage** must take its **denominator from the check target**, not merely from whatever happened to arrive. Separate these layers:

| Coverage Layer | Proper Denominator | Numerator | Question |
| --- | --- | --- | --- |
| **Arrival/ingestion coverage** | Expected records or keys from trusted source manifest | Actually received in scope, after key reconciliation | Did all data arrive? |
| **Rule applicability coverage** | Received records | Records with/awaiting scope determination | Which portion does the rule apply to? |
| **Decision coverage** | Candidate records `PASS + FAIL + INSUFFICIENT_DATA` | Decided records `PASS + FAIL` | How many potential candidates have sufficient evidence? |
| **Source/time coverage** | Expected sources, tenants, partitions, hours/batches | Sources/partitions/batches with data and checks run | Is an entire slice of data missing? |
| **Critical rule coverage** | Mandatory contract rule list | Rules executed with sufficient evidence | Were uniqueness, accuracy, or freshness forgotten? |

Numerator and denominator units must match. Do not divide "received rows" by "expected orders" if an order has multiple line items. Also avoid counting duplicate rows as "fully arrived" while other keys are missing; reconcile by **unique source keys** or ID lists whenever possible.

### 5.1. The P/F/U/A Model

Consider the outcomes of **one rule over a received record set**, letting:

- `P`: `PASS` count; `F`: `FAIL` count.
- `U`: `INSUFFICIENT_DATA` count.
- `A`: `NOT_APPLICABLE` count, definitely out of scope.
- `T = P + F + U + A`: total classified records.
- `N = P + F + U`: **candidate** group for the rule.
- `D = P + F`: **decided** group (pass or fail).

When `N > 0`:

```text
decision_coverage = D / N
unresolved_rate   = U / N
confirmed_fail_rate_on_candidates = F / N
fail_rate_among_decided            = F / D   # Only when D > 0
```

**Never fold `U` into `PASS`, nor add `A` to `N`'s denominator.** `N = 0` requires a distinct status: either all records are non-applicable, or zero records exist to check. If all input data is empty, inspect manifests and source expectations; rates cannot default to 0% or 100%.

### 5.2. Complete Calculation Example

Suppose upstream announces 10,000 orders in a batch. The pipeline receives 9,800 orders and evaluates **a conditional rule**:

| Measurement Item | Count |
| --- | ---: |
| Expected orders from source manifest | 10,000 |
| Received orders, assuming no duplicate keys | 9,800 |
| `NOT_APPLICABLE` | 200 |
| `PASS` | 9,000 |
| `FAIL` | 100 |
| `INSUFFICIENT_DATA` | 500 |

From this:

```text
arrival_coverage  = 9,800 / 10,000 = 98.00%
candidate_rows    = 9,000 + 100 + 500 = 9,600
decided_rows      = 9,000 + 100 = 9,100
decision_coverage = 9,100 / 9,600 ≈ 94.79%
confirmed_fail_rate_on_candidates = 100 / 9,600 ≈ 1.04%
fail_rate_among_decided = 100 / 9,100 ≈ 1.10%
```

Every number above describes **only the 9,800 received orders**. The 200 unarrived orders **have not been evaluated**, so error rates in the 9,800 orders cannot assert quality across all 10,000 orders. Discrepancies between expected and received counts may stem from under-delivery, duplicate keys, scope changes, or bad manifests; reconcile them.

If every `U` ultimately resolves to `PASS`, candidate failure rate is `F/N`. If every `U` resolves to `FAIL`, maximum failure rate on this denominator is `(F+U)/N`. In the example:

```text
lower_failure_bound = 100 / 9,600 = 1.04%
upper_failure_bound = 600 / 9,600 = 6.25%
```

These are **conservative scenario bounds**, not statistical confidence intervals. If cases later prove `NOT_APPLICABLE`, update the denominator and republish. Both bounds still **exclude the 200 unarrived orders**, which cannot be assumed `PASS`.

### 5.3. Broad Reach Does Not Guarantee Meaningful Coverage

A check suite scanning a 100-million-row table has **high technical coverage**, yet if it only checks types and `NOT NULL`, it misses **semantic, accuracy, and consistency** risks. Build a **coverage matrix by quality dimension and priority**:

| Quality Dimension | Rule Example | Required Evidence | Gap When Checking Format Only |
| --- | --- | --- | --- |
| Completeness | Keys, expected order count | Manifest, mandatory-field policy | Misses entire unarrived batches. |
| Validity | Status domain, non-negative amount | Value domain definitions | Properly formatted values can still be wrong. |
| Accuracy | Reconcile money/weight to authoritative source | Source docs, matching unit and accounting period | No proof values match reality. |
| Consistency | Order status vs. payment status | Watermark and business mapping | False mismatches during late source arrivals. |
| Uniqueness | Business key by grain | Key scope, full snapshot | New surrogate keys fail to catch duplicate business records. |
| Timeliness | Update latency and batch freshness | Source schedule, SLA, timestamps | Stale data still has valid types. |

## 6. Measurement Cost: Account for Both Execution Cost and Defect Cost

Distinguish **direct** and **indirect** costs:

| Category | Components | How to Estimate |
| --- | --- | --- |
| **Compute & I/O** | CPU, RAM, bytes scanned, shuffle, sort, network | Job logs, query profiles, per-run telemetry |
| **Latency** | Check runtime, waiting for reconciliation sources, publication delay | P50/P95/P99 check duration, pipeline SLA impact |
| **Storage & transfer** | Per-rule results, errored records, snapshots, logs, data movement | GB-days, stored rows, retention policies |
| **Reference access** | API calls, ledger scans, cross-system queries | Call counts, quotas, rate limits, integration cost |
| **Engineering & ops** | Rule design, ground-truth labeling, triage, and remediation | Dev/ops/audit hours per period |
| **False positives** | Blocking/quarantining valid records, unnecessary ticket triage | False alerts × handling cost or lost opportunity |
| **False negatives** | Escaped defects hitting reports, payouts, or decisions | Probability, blast radius, recovery cost |

A periodic planning model:

```text
total_measurement_cost =
    compute + storage + network + reference_access
    + engineering + operations
    + expected_false_alarm_cost
    + expected_missed_defect_cost
```

This is a **decision framework**, not a standard accounting formula. The two "expected" terms are risk estimates requiring documented assumptions, scope, and uncertainty; exact dollar figures cannot be assigned arbitrarily without data. Some systems also face security, compliance, and business risks that direct money does not fully capture.

### 6.1. Execution Frequency Shifts Costs

Suppose a full check scans `200 GB` per run and runs at varying cadences:

| Frequency | Runs / Day | Projected Scanned Volume / Day |
| --- | ---: | ---: |
| Once daily | 1 | 200 GB |
| Hourly | 24 | 4,800 GB |
| Every 15 minutes | 96 | 19,200 GB |

These figures assume each run rescans **all 200 GB**; scanned bytes do not equate linearly to monetary cost on every platform. Partition pruning, incremental processing, indexing, and caching can dramatically cut actual volume. Still, overly frequent full scans incur cost and pipeline slowdown that should be measured rather than assumed free.

### 6.2. Cost-Saving Strategies and Trade-Offs

| Strategy | Best Suited For | Risks to Control |
| --- | --- | --- |
| **Ingestion checks** in Java/schema | Per-row constraints: types, domains, mandatory fields | Misses total missing records, cross-batch duplicates, set reconciliation |
| **Incremental checks** by partition, watermark | New rows and recent changes | Requires policies for late arrivals, backfills, historical updates |
| **Unique constraints / upserts by business key** | Deduplication at target write | Write/index overhead; wrong keys or grain still cause defects |
| **Batch metric aggregation** | Completeness, error rates, distributions, freshness | Must retain denominators and unevaluated counts; bad aggregation masks risky segments |
| **Stratified sampling** | Labor-intensive accuracy audits, drift profiling | Cannot prove every key is unique or zero rare violations exist |
| **Scheduled full checks** | Critical keys, period-end settlement, regression verification | Resource intensive; schedule to avoid pipeline contention |
| **Risk-prioritized checking** | Fields impacting money, compliance, executive reports | Must disclose unchecked scope; avoid neglecting high-risk small segments |

Never cut costs by dropping errored data, skipping hard-to-reach sources, or counting unevaluated rows as passing. Good strategies state explicit **trade-offs**: shorter runtime vs. missed-defect risk, lower coverage, or detection delay.

## 7. Combining All Three Axes to Pick a Measurement Strategy

Suppose a team must verify three requirements:

| Requirement | Risk If Wrong | Reasonable Approach | Trade-Off |
| --- | --- | --- | --- |
| Unique order keys | Double-counted revenue or wrong overwrites | Full target check / unique index, also check replays and backfills | Higher state/index cost, lowers risk of missing critical defects |
| Order value vs. source doc | Revenue discrepancies | Exact reconciliation on high-impact set; designed sampling on remainder, expanding on anomalies | Full reconciliation can be costly; sampling does not prove every row accurate |
| Anomalous `quantity` distribution | Could be promotion or ingest bug | Per-batch profiling, seasonality-aware baseline checks, investigate alerts | Cheaper and earlier than manual audits, though carries false positives |

A **good-enough** choice for intended use must first satisfy **hard constraints**, such as:

- Primary-key rules must cover 100% of published snapshots.
- Financial reports must reconcile against agreed sources and accounting periods.
- Pipelines must finish checks within allowed release windows.
- `INSUFFICIENT_DATA` stays below agreed limits for critical rules.

Only then optimize cost among strategies satisfying those constraints. Avoid cramming all three axes into an unexplained "quality score."

### 7.1. Decision Example When Thresholds Are Inconclusive

Suppose the quality SLA requires **final candidate failure rate at most 2%** and **decision coverage at least 98%**. A batch has `P=970`, `F=8`, `U=22`.

```text
N = 970 + 8 + 22 = 1000
decision_coverage = (970 + 8) / 1000 = 97.8%
lower_failure_bound = 8 / 1000 = 0.8%
upper_failure_bound = (8 + 22) / 1000 = 3.0%
```

**Conclusion: `INSUFFICIENT_DATA` for the rate objective.** The lower bound does not prove a breach, the upper bound does not prove compliance, and coverage is below 98%. The right action is gathering evidence for the 22 cases, checking missing source groups, and re-evaluating before the release deadline.

If `F=25` with the same `N=1000`, the lower bound `2.5%` alone breaches the threshold: you can conclude `FAIL` without waiting to resolve the remaining unknown rows. If the upper bound is at most 2% **and** coverage meets 98% per policy, the rate objective may `PASS` even while a few `INSUFFICIENT_DATA` records remain; keep reporting them, and evaluate rules requiring 100% resolution separately.

## 8. PostgreSQL SQL: Computing Coverage Without Hiding Missing Data

Examples use two illustrative tables:

- `stg_orders(batch_id, order_id, is_guest, customer_id, total_amount_minor, ingested_at)`: received data, contractually one row per order in a batch.
- `dq_batch_manifest(batch_id, expected_rows)`: expected order count provided independently by the source; at most one manifest per batch. In real systems, verify manifest trustworthiness and matching grain/scope.

### 8.1. Computing Outcomes for a Conditional Rule

Rule `REGISTERED_CUSTOMER_ID`: registered orders must have a customer ID. Guest orders are not applicable; missing `is_guest` leaves scope undetermined.

```sql
WITH evaluated AS (
    SELECT
        batch_id,
        order_id,
        CASE
            WHEN is_guest IS TRUE THEN 'NOT_APPLICABLE'
            WHEN is_guest IS NULL THEN 'INSUFFICIENT_DATA'
            WHEN NULLIF(BTRIM(customer_id), '') IS NULL THEN 'FAIL'
            ELSE 'PASS'
        END AS outcome
    FROM stg_orders
    WHERE batch_id = :batch_id
)
SELECT
    order_id, outcome
FROM evaluated
ORDER BY order_id NULLS FIRST;
```

In a query tool supporting bind parameters, `:batch_id` is passed by the application. In plain PostgreSQL, bind via your driver or substitute an appropriate literal; it is **not** a built-in SQL variable.

**Note:** blank `order_id` is a `FAIL` on an **independent mandatory-key rule**. If `is_guest = true`, receiving `NOT_APPLICABLE` on the customer ID rule does not exempt the record from other rules.

### 8.2. Counting Four Statuses, Joining Manifest, and Returning Denominators

```sql
WITH evaluated AS (
    SELECT CASE
        WHEN is_guest IS TRUE THEN 'NOT_APPLICABLE'
        WHEN is_guest IS NULL THEN 'INSUFFICIENT_DATA'
        WHEN NULLIF(BTRIM(customer_id), '') IS NULL THEN 'FAIL'
        ELSE 'PASS'
    END AS outcome
    FROM stg_orders
    WHERE batch_id = :batch_id
),
counts AS (
    SELECT
        COUNT(*) AS observed_rows,
        COUNT(*) FILTER (WHERE outcome = 'PASS') AS pass_rows,
        COUNT(*) FILTER (WHERE outcome = 'FAIL') AS fail_rows,
        COUNT(*) FILTER (
            WHERE outcome = 'INSUFFICIENT_DATA'
        ) AS insufficient_rows,
        COUNT(*) FILTER (
            WHERE outcome = 'NOT_APPLICABLE'
        ) AS not_applicable_rows
    FROM evaluated
),
manifest AS (
    SELECT expected_rows
    FROM dq_batch_manifest
    WHERE batch_id = :batch_id
)
SELECT
    c.observed_rows,
    m.expected_rows,
    c.pass_rows, c.fail_rows, c.insufficient_rows,
    c.not_applicable_rows,
    c.pass_rows + c.fail_rows + c.insufficient_rows
        AS candidate_rows,
    ROUND(
        c.observed_rows::numeric / NULLIF(m.expected_rows, 0), 4
    ) AS raw_arrival_ratio,
    ROUND(
        (c.pass_rows + c.fail_rows)::numeric
        / NULLIF(
            c.pass_rows + c.fail_rows + c.insufficient_rows, 0
        ), 4
    ) AS decision_coverage,
    ROUND(
        c.fail_rows::numeric
        / NULLIF(
            c.pass_rows + c.fail_rows + c.insufficient_rows, 0
        ), 4
    ) AS confirmed_fail_rate_on_candidates,
    CASE
        WHEN m.expected_rows IS NULL THEN 'UNKNOWN_EXPECTED_VOLUME'
        WHEN m.expected_rows = 0 AND c.observed_rows = 0
            THEN 'EXPECTED_EMPTY_BATCH'
        WHEN m.expected_rows = 0 THEN 'UNEXPECTED_ROWS'
        WHEN c.observed_rows > m.expected_rows
            THEN 'MORE_ROWS_THAN_EXPECTED'
        WHEN c.observed_rows < m.expected_rows
            THEN 'MISSING_ROWS_TO_INVESTIGATE'
        ELSE 'COUNT_MATCHES_MANIFEST'
    END AS arrival_status
FROM counts AS c
LEFT JOIN manifest AS m ON TRUE;
```

Using aggregation ensures **one summary row is still returned when staging is empty**; however, if no manifest exists, `expected_rows` is `NULL` and full arrival cannot be concluded. If duplicate manifests exist for `batch_id`, the `JOIN` can multiply rows: enforce a unique constraint or validate the manifest source first.

`raw_arrival_ratio > 1` **does not** mean coverage exceeds 100%; it signals more rows arrived than expected, possibly from duplicates or a wrong manifest. Reconcile source key sets. `COUNT(*)` cannot prove completeness if one key arrived twice while another key is missing.

### 8.3. Checking Keys and Insufficient-Evidence Portions

```sql
SELECT
    COUNT(*) AS received_rows,
    COUNT(*) FILTER (
        WHERE order_id IS NULL OR BTRIM(order_id) = ''
    ) AS missing_order_id_rows,
    COUNT(DISTINCT NULLIF(BTRIM(order_id), ''))
        AS known_distinct_orders,
    COUNT(*) FILTER (WHERE is_guest IS NULL)
        AS unknown_guest_classification_rows,
    COUNT(*) FILTER (WHERE total_amount_minor IS NULL)
        AS missing_amount_rows
FROM stg_orders
WHERE batch_id = :batch_id;
```

`COUNT(DISTINCT ...)` skips `NULL`; thus **distinct keys** and **missing keys** must appear side by side. To find true duplicates, `GROUP BY` key at the **confirmed grain**. If `stg_orders` is an event log containing multiple state changes per order, snapshot key rules do not apply to it.

### 8.4. Measuring Execution Cost

In PostgreSQL, **estimate the query plan** without running the query:

```sql
EXPLAIN
SELECT order_id, COUNT(*)
FROM stg_orders
WHERE batch_id = :batch_id
GROUP BY order_id
HAVING COUNT(*) > 1;
```

`EXPLAIN (ANALYZE, BUFFERS)` actually **executes** the query and collects timing/buffer stats; run it only when environment and load allow. Log application runtime, rows scanned, warehouse bytes, and dedicated telemetry to track cost per batch. Estimated plans do not replace actual runtime measurements; comparisons must hold data scope, indexes, configuration, and load steady.

## 9. Java 17: Modeling Measurements and Denominators

The snippet below summarizes outcomes **for one rule on one batch**. Never mix multiple rules into the same list and treat each entry as a distinct record.

```java
import java.util.List;
import java.util.Objects;

public final class MeasurementSummary {
    public enum Outcome {
        PASS, FAIL, INSUFFICIENT_DATA, NOT_APPLICABLE
    }

    public record Summary(
        long observedRows,
        Long expectedRows,
        long passRows,
        long failRows,
        long insufficientRows,
        long notApplicableRows,
        Double arrivalRatio,
        Double decisionCoverage,
        Double failLowerBound,
        Double failUpperBound
    ) {}

    public static Summary summarize(
        List<Outcome> outcomes, Long expectedRows
    ) {
        Objects.requireNonNull(outcomes, "outcomes");
        if (expectedRows != null && expectedRows < 0) {
            throw new IllegalArgumentException(
                "expectedRows must not be negative"
            );
        }

        long pass = 0, fail = 0, unknown = 0, excluded = 0;
        for (Outcome outcome : outcomes) {
            Objects.requireNonNull(outcome, "outcome");
            switch (outcome) {
                case PASS -> pass++;
                case FAIL -> fail++;
                case INSUFFICIENT_DATA -> unknown++;
                case NOT_APPLICABLE -> excluded++;
            }
        }
        long observed = outcomes.size();
        long candidates = pass + fail + unknown;
        long decided = pass + fail;

        Double arrival = ratio(observed, expectedRows);
        Double coverage = ratio(decided, candidates);
        Double lowerBound = ratio(fail, candidates);
        Double upperBound = ratio(fail + unknown, candidates);
        return new Summary(
            observed, expectedRows, pass, fail, unknown, excluded,
            arrival, coverage, lowerBound, upperBound
        );
    }

    private static Double ratio(long numerator, Long denominator) {
        if (denominator == null || denominator == 0L) return null;
        return (double) numerator / denominator;
    }
}
```

In production, persist `batch_id`, `rule_version`, `execution_status`, timestamp, and evidence source in **run metadata**. Java returns `null` for an **undefined** rate; never convert it to `0.0` to avoid misleading readers. When `arrivalRatio > 1`, check counts and duplicate keys rather than clamping to 100%.

This Java example **does not measure detector reliability** itself, detect missing off-batch data, or compute infrastructure costs. It models rule-level denominators accurately; the other axes require telemetry, source manifests, ground-truth labels, and operational policies.

## 10. Sampling: Know Uncertainty Before Cutting Costs

Sampling reduces costs of **expensive accuracy reconciliations** or distribution profiling, but distinguish:

- **100% inspection:** establishes exact error counts for the executed rules on the **entire finalized set**; can still have wrong semantics or miss sources outside the observed set.
- **Probability sampling:** estimates error rates of a defined population with sampling error; requires proper sampling design and source coverage.
- **Convenience sampling:** useful for spotting bugs, but **insufficient** for standard confidence intervals or representative generalization.

Suppose 400 orders are independently randomly sampled from a clear population and 8 defective orders are verified. Observed error rate is `8 / 400 = 2%`. When binomial approximation assumptions hold, the **two-sided 95% Wilson interval** is roughly **1.0% to 3.9%**, wider than a single 2% point estimate. This interval expresses **sampling uncertainty**, not a 95% guarantee that every record was checked properly. If sampling is non-random, data has strong cluster correlation, or reference labels are wrong, that interpretation breaks down.

Never use a small sample to "prove":

- Zero duplicate keys exist across the full dataset.
- Zero critical amount-error records exist.
- All sources/tenants/peak hours have been checked.

To monitor sample coverage, report **% of population sampled**, rates by source, status, time interval, and risk group. Stratified sampling helps observe rare groups; when estimating population-wide rates, apply appropriate design weights.

## 11. Integrating into Pipelines and Monitoring

```mermaid
flowchart TD
    A["Manifest / source expectations"] --> B["Ingest and verify watermark"]
    B --> C["Profiling: rows, nulls, duplicates, distributions"]
    C --> D["Run SQL / Java rules with fixed version"]
    D --> E["Persist PASS / FAIL / INSUFFICIENT / N/A"]
    E --> F["Measure arrival, decision, rule coverage"]
    F --> G["Check reliability: authoritative source, labels, reproducibility"]
    G --> H["Measure runtime, bytes, API, triage cost"]
    H --> I{"Meets thresholds and budgets?"}
    I -->|Yes| J["Publish / monitor per policy"]
    I -->|No or insufficient| K["Investigate, wait for data, optimize, or quarantine"]
    K --> D
```

Persist one measurement record per `run_id + dataset_version + rule_id + rule_version` (and `scope` if needed). Illustrative summary record:

```yaml
run_id: "dq-20261210-1015"
dataset: "sales.orders_snapshot"
batch_id: "20261210-10"
rule_id: "REGISTERED_CUSTOMER_ID"
rule_version: "1.0"
evaluation_time: "2026-12-10T10:15:00+07:00"
execution_status: "SUCCEEDED"
expected_rows: 10000
observed_rows: 9800
pass_rows: 9000
fail_rows: 100
insufficient_rows: 500
not_applicable_rows: 200
decision_coverage: 0.9479167
arrival_coverage: 0.98
reason_code: "REFERENCE_CLASSIFICATION_PENDING"
reference_watermark: "2026-12-10T10:00:00+07:00"
measurement:
  runtime_ms: null       # Not yet measured; populate from actual telemetry
  bytes_scanned: null    # Not yet measured; never backfill with 0
  api_calls: null
owner: "data-quality-platform"
```

**Note:** this is an example schema, not a mandatory interchange standard. Unmeasured telemetry fields are recorded as `null` or left blank rather than 0 so readers do not assume the check consumes zero resources. Record units and telemetry sources for every cost metric.

### 11.1. What Should Dashboards Display?

| Area | Key Metrics | Example Threshold / Alert |
| --- | --- | --- |
| **Reliability** | Rule/authoritative source version, precision/recall on labeled sets, successful reconciliations, job errors, reproducibility rate | Alert on semantic change without rule update, or lagging reference watermark |
| **Coverage** | Expected vs. observed, row/key completeness, `PASS/FAIL/U/N/A`, per-source and per-time coverage | Alert on missing batch, coverage below requirement, or rising undetermined bucket |
| **Cost** | P95 runtime, bytes scanned, API calls, storage, triage hours, and release delay | Alert when per-run cost or check duration exceeds budget |
| **Impact** | Confirmed errors across six dimensions, affected orders/money, defect age, backfill ability | Escalate block/warning by risk, with accountable owner |

Thresholds should reflect criticality. A total-amount rule for financial reporting requires different reliability/coverage targets than a quantity-distribution check for early warnings. Specify **thresholds per contract version**, rather than copy-pasting example thresholds into every pipeline.

### 11.2. When Measurements Fail the Three Axes

- **Low reliability:** review business definitions, test edge cases, check against authoritative sources, fix mappings or logic; never "fix" data merely to make tests pass.
- **Low coverage:** trace missing batches/partitions, backward watermarks, permission errors, and filter conditions; re-evaluate once source is complete, never auto-pass unarrived slices.
- **Excessive cost:** optimize partitioning, incremental state, keep aggregated metrics, cut redundant reference calls, lower cadence on lower-risk rules; re-measure recall/coverage before accepting trade-offs.
- **Missing evidence or job failure:** record `INSUFFICIENT_DATA` on impacted checks alongside `execution_status`/reason; assign owner and re-evaluation time.

In every case, preserve **errored-record trails, denominators, and evaluation history**. Keeping only the best daily rate and deleting old defects makes investigation and reconciliation nearly impossible to reproduce.

## 12. Practice Exercises

### Exercise 1 — Compute Coverage and Identify Unknowns

A batch has a manifest expecting 20,000 orders, but only 19,000 arrived. A rule yields `PASS = 17,500`, `FAIL = 200`, `INSUFFICIENT_DATA = 900`, `NOT_APPLICABLE = 400`.

**Tasks:** compute arrival coverage, candidate rows, decision coverage, confirmed failure rate, and upper failure bound of the candidate group. Can you declare "99% of all source data passes"?

**Answer:**

```text
arrival_coverage  = 19,000 / 20,000 = 95%
candidate_rows    = 17,500 + 200 + 900 = 18,600
decided_rows      = 17,500 + 200 = 17,700
decision_coverage = 17,700 / 18,600 ≈ 95.16%
confirmed_fail_rate_on_candidates = 200 / 18,600 ≈ 1.08%
upper_failure_bound = 1,100 / 18,600 ≈ 5.91%
```

You cannot conclude about all 20,000 orders: **1,000 orders have not arrived**, 900 received orders **lack sufficient evidence**, and 400 orders **are outside the rule's scope**. Report each bucket separately and verify manifests/keys to ensure the 19,000 count contains no duplicates.

### Exercise 2 — Evaluate Detector Reliability

A check has `TP=45`, `FP=15`, `FN=5`, `TN=435` on a labeled set.

**Tasks:** compute precision, recall, and specificity. Can these metrics prove that 90% of enterprise-wide data has high quality?

**Answer:** Precision `45/60=75%`; recall `45/50=90%`; specificity `435/450≈96.67%`. You cannot infer enterprise-wide data quality from these three metrics: they evaluate the **detector** on a reference set, whereas estimating population error rates requires proper sampling/labeling design and full source scope.

### Exercise 3 — Compare Costs of Two Strategies

Option A scans the entire `150 GB` table hourly. Option B runs incremental checks on `10 GB` hourly plus a full `150 GB` scan once daily.

**Tasks:** compute total projected scanned volume over 24 hours, assuming each scan reads the stated volume. Name two controls required before switching to B.

**Answer:** A: `150 × 24 = 3,600 GB/day`. B: `10 × 24 + 150 = 390 GB/day`. B saves `3,210 GB` in projected scan volume, yet must handle **late-arriving records/replays/backfills** and prove **cross-batch completeness/uniqueness** via the full check or properly scoped state/unique constraints. Actual dollar cost also depends on storage engine and workload.

### Exercise 4 — Write an Evaluable Quality Rule

Design a check verifying that `PAID` orders match `CAPTURED` status in the payment system:

1. Define order and payment record grain; handle orders not routed through this payment gateway.
2. Lock `as_of` timestamp, source watermark, and wait time before reconciliation.
3. Write `PASS/FAIL/INSUFFICIENT_DATA/NOT_APPLICABLE` classification with reason codes.
4. Show how to measure precision/recall from a verified event set without sampling only flagged rows.
5. Propose frequency, minimum coverage, API cost reduction tactics, and when to run full reconciliation.

**Grading guide:** a `PAID` status not yet showing `CAPTURED` **is not automatically `FAIL`** if the watermark has not caught up or payment used another valid flow. When semantics match, the reconciliation period aligns, the source is complete, and valid exceptions are excluded, confirmed discrepancies can be `FAIL`. Outcomes must persist conditions and supporting evidence.

### Exercise 5 — Pick the Right Conclusion

| Statement | True/False | Reason |
| --- | --- | --- |
| "A check running on 100% of rows is definitely trustworthy." | **False** | Technical coverage does not guarantee right semantics or authoritative sources. |
| "A check with 99% precision means 99% of data is error-free." | **False** | Precision measures alert accuracy, not passing data rate. |
| "Without a manifest or expected source count, arrival coverage can still be reported as 100%." | **False** | Lacks an independent denominator; insufficient data to evaluate arrival coverage. |
| "Sampling can be used to prioritize costly defect analyses." | **True** | Must state sampling method, error bounds, scope, and generalization limits. |
| "Check execution success rate is an operational reliability metric." | **True** | Must still be separated from data quality and rule correctness. |
| "Triage effort for false alarms and impact of missed defects belong in measurement cost." | **True** | These decision costs are significant and often exceed compute cost. |

## 13. Key Takeaways

- **Reliability** asks whether the measurement is **semantically correct, properly implemented, evidence-backed, and reproducible**. Precision/recall on labeled sets evaluate the detector, not the clean-data rate.
- **Coverage** asks **how much of the exact target population** was observed and concluded. Separately report expected, received, out-of-scope, insufficient-evidence, decided counts, and source/time gaps.
- **Cost** includes compute, latency, reconciliation, operations, false alarms, and missed defects. Optimization must stay grounded in business requirements and risk.
- A DATA_QUALITY measurement pipeline must combine **profiling, SQL/Java rules, authoritative sources, denominators, thresholds, error handling, and pipeline monitoring**. When evidence is lacking, report `INSUFFICIENT_DATA` and schedule re-evaluation.
