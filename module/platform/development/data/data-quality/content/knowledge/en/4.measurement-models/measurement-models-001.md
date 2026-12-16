# Designing Metrics from Business Goals and Quality Dimensions

A system can report "99% good data" and still fail to answer the essential question: **which data, good by what criteria, serving which business goal, and what impact does the remaining 1% cause?** In **DATA_QUALITY**, a measurement model must start from the decision or risk of the data consumer, then identify the **quality dimensions**, rules, eligible record populations, and verifiable measurement formulas.

This lesson in the **Measurement Models** chapter guides you in translating goals into a metric suite covering **completeness, validity, accuracy, consistency, uniqueness, and timeliness**. You will design metric definitions, practice with SQL and Java, handle cases that cannot be evaluated, interpret results, and establish pipeline monitoring mechanisms.

## 1. Learning Objectives

After this lesson, learners will be able to:

1. Move from a **data usage goal** to concrete risks, quality dimensions, and specific measurements.
2. Distinguish between a **business goal**, **validation rule**, **quality metric**, **alert threshold**, and **remediation action**.
3. Write a **metric contract** specifying the entity, numerator, denominator, unit, time window, evidence source, and handling of missing data.
4. Compute rates across the six quality dimensions without conflating denominators or equating "unverified" with "incorrect."
5. Build a combined example in PostgreSQL/Java, present segmented results, and identify risks in how measurements are designed.

## 2. Design from the Goal, Not from the Formula

Suppose an e-commerce platform wants to **reconcile paid orders within one hour of occurrence**. The operations team needs to know which orders have sufficient information for reconciliation, which orders require verification, and whether data arrives early enough to be processed within the shift.

Reasoning workflow:

~~~mermaid
flowchart TD
    A["Business goal: reconcile PAID orders on time"] --> B["Risks: missing orders, amount mismatch, wrong status, duplicates, late arrival"]
    B --> C["Quality dimensions and measurement questions"]
    C --> D["Validation rules + evidence sources"]
    D --> E["Eligible population, numerator, denominator, time"]
    E --> F["Metric + coverage + sample size"]
    F --> G["Thresholds, segmentation, alerts"]
    G --> H["Investigate, fix data, re-measure"]
~~~

Translation example:

| Goal / Risk | Quality Dimension | Measurement Question | Feasible Check |
|---|---|---|---|
| Unable to contact buyer to resolve an incident | **Completeness** | Does an order requiring reconciliation have a customer ID? | `customer_id` is not NULL/not blank |
| System ingests nonsensical amounts | **Validity** | Is the monetary value within the allowed domain? | `amount_vnd >= 0`, correct unit |
| Wrong payout due to recording incorrect actual paid amount | **Accuracy** | Does the recorded amount match an authoritative source document? | Compare against verified amount per transaction |
| Order reported as PAID while payment service reports FAILED | **Consistency** | Do both sources agree on status at the same point in time? | Compare statuses across two time-aligned sources |
| A single transaction is processed twice | **Uniqueness** | Are there multiple rows with the same order key within the defined scope? | Count frequency of `order_id` |
| Order misses the reconciliation cycle | **Timeliness** | Does ingestion latency meet the requirement? | `ingested_at - event_at <= 15 minutes` |

**One goal may require multiple dimensions; one dimension may require multiple metrics.** For example, completeness of `customer_id` does not prove that all orders were completely ingested. To measure the number of **lost orders**, you need an independent source indicating how many orders should exist, such as a transaction log with confirmed reliability.

## 3. Distinguishing Five Components of a Measurement Model

| Component | Answers the Question | Example |
|---|---|---|
| **Goal** | What must work well, and why? | Reconcile paid orders in a timely manner |
| **Rule** | What condition must a record/value satisfy? | `amount_vnd >= 0` |
| **Check result** | Did a specific record pass, fail, or remain inconclusive? | R3: `FAIL` due to negative amount |
| **Metric** | What is the overall state of a set of records? | 6/7 present amounts pass the rule, equal to 85.71% |
| **Threshold and action** | When to alert, and who resolves it? | Notify data owner if below target in any window with sufficient sample size |

Do not confuse a **business KPI** (such as the rate of successfully reconciled orders) with a **data-quality KPI** (such as the rate of orders with valid amounts). Good data quality supports business outcomes, but **does not guarantee** that all business outcomes will be good; business performance also depends on processes, partners, and other systems.

Nor should every rule be treated as a single standalone headline metric: a customer record may have three required fields; you must decide whether to measure **cell completeness rate**, **rate of records with all fields complete**, or **rate of contactable customers**. These three quantities have different denominators and different meanings.

## 4. Metric Contract: Defining Enough for Two Teams to Compute the Same Result

Before implementing SQL or Java, create a **metric contract**. For the metric "Rate of PAID orders with a customer ID":

| Contract Component | Illustrative Definition |
|---|---|
| **metric_id / name** | `dq.paid_order.customer_id_completeness.v1` |
| **Business goal** | Have sufficient information to identify the customer during reconciliation |
| **Dimension** | Completeness |
| **Owner / consumer** | Data Operations team / Reconciliation team |
| **Entity / grain** | One **order event row** in the pipeline's ingested dataset |
| **Population / eligibility** | Rows with `order_status = 'PAID'`, `event_at` within the window, and visible before `evaluated_at` |
| **Rule / pass condition** | `customer_id IS NOT NULL` and `BTRIM(customer_id) <> ''` |
| **Numerator** | Number of eligible rows that **pass** the rule |
| **Denominator** | Total number of eligible rows required to have `customer_id` |
| **Unit** | Percentage, accompanied by **passed / eligible** counts |
| **Time context** | `event_at`; business date in `Asia/Ho_Chi_Minh`; window **[start, end)**; snapshot at `evaluated_at` |
| **Missing / unknown / N/A** | Missing `customer_id` is **FAIL**. Rows outside the eligible population are **NOT_APPLICABLE**, excluded from the rate |
| **Evidence & version** | Source version, rule version, `run_id`, cutoff timestamp |
| **Target / response** | Target agreed upon by data owner; investigate error segments and pipeline when threshold is breached |

Essential questions when writing a contract:

- **Unit of observation:** a cell, a physical row, a business entity, or a pair of records across two systems?
- **Eligible population:** all data or only paid orders? How are records with other statuses or records arriving after the cutoff handled?
- **Rules and evidence:** does it require format checks, domain range checks, or an independent verification source?
- **Result states:** when no reference exists, should it be UNKNOWN or FAIL? When the condition does not apply, should it be NOT_APPLICABLE?
- **Window and versioning:** will the same query produce the same result after a backfill or rule update?
- **Thresholds:** are alerts based on a rate, absolute error count, severity, or a combination? Is a minimum sample size required?

Contracts must be **versioned**. Whenever the denominator or check semantics change, release a new version and document historical comparability.

## 5. Formulas: Check Each Record Before Aggregating

For a pass-rate metric, let:

- \(N_\text{pass}\): number of measured units meeting the condition.
- \(N_\text{fail}\): number of measured units failing the condition.
- \(N_\text{unknown}\): number of units lacking sufficient evidence to conclude.
- \(N_\text{na}\): number of units to which the check does not apply.

A useful convention is:

\[
\text{Pass rate} =
\frac{N_\text{pass}}
{N_\text{pass}+N_\text{fail}}\times100\%
\]

\[
\text{Evaluation coverage} =
\frac{N_\text{pass}+N_\text{fail}}
{N_\text{pass}+N_\text{fail}+N_\text{unknown}}\times100\%
\]

**NOT_APPLICABLE** is excluded from both denominators above. If there are no applicable units (denominator = 0), record **N/A / insufficient data**, never default to 100% or 0%.

This convention does not mean every dimension uses the same denominator. For example:

- For **completeness** of a required field, a missing field is **FAIL**, so the denominator is typically all records required to have that field.
- For **validity** of a field, a record missing the field may be **UNKNOWN for the value check**; the missing error is measured separately by completeness. Some organizations additionally define a rate of "both present and valid" over total records, which must be named explicitly.
- For **accuracy**, if the authoritative source document is missing, correctness cannot be determined: assign **UNKNOWN** and report verification coverage.
- For **consistency**, if one of the two sources is not yet ready or is misaligned in time, specify clearly whether it counts as **FAIL** under a synchronization rule or **UNKNOWN** for the status comparison check.
- For **uniqueness**, do not treat "distinct keys / total rows" and "rate of rows belonging to keys that appear only once" as if they were the same measurement.
- For **timeliness**, missing timestamps or backward clocks require a dedicated error status; never automatically treat negative latency as meeting the SLA.

**Low coverage can hide behind a high pass rate.** For instance, 98 out of 100 verified records are accurate, while 900 records lack a reference source: accuracy on verified data is **98%**, but verification coverage is only **10%**. You must not report "98% of all data is accurate."

## 6. Designing a Suite of Six Metrics for the Same Goal

For practice, suppose we evaluate **paid order rows** on 2026-12-09 in Vietnam time, ingested before the evaluation cutoff 2026-12-10 02:00 +07. This is **an illustrative metric suite**, not a universal definition for every ordering model.

| Dimension | Measured Unit | PASS Condition | Condition to Score PASS/FAIL | Cases That Cannot Be Scored |
|---|---|---|---|---|
| Completeness | PAID row | `customer_id` has an actual value | All PAID rows in scope | Not applicable to rows outside scope |
| Validity | PAID row with an amount | `amount_vnd >= 0` | `amount_vnd` is not NULL | NULL → UNKNOWN for validity and FAIL for amount completeness, if a required rule exists |
| Accuracy | PAID row with verified amount | Amount matches `verified_amount_vnd` | Both amounts present, trustworthy verification source, same effective time | Missing source or missing value → UNKNOWN |
| Consistency | PAID row with payment source in same snapshot | Order status matches `payment_status` per reconciliation rule | Both sources aligned and reference status present | Status not yet received from payment source → UNKNOWN |
| Uniqueness | PAID row with key | `order_id` appears exactly once in the eligible set | Key present and uniqueness scope defined | Missing key → UNKNOWN for duplicate counting, FAIL on separate required-key check |
| Timeliness | PAID row with two valid timestamps | `0 <= ingested_at - event_at <= 15 minutes` | Both timestamps present, ingestion time not before event time | Missing timestamp or inconsistent clocks → UNKNOWN, with separate timestamp error |

**Uniqueness scope:** in this exercise, `order_id` is checked **within the PAID rows of the selected window**. If the real requirement is that `order_id` be unique **across the entire system**, the query must expand its comparison scope to full history or use a global key registry. You cannot infer global key uniqueness from a single-day result.

**Reference point in time:** the `verified_amount_vnd` and `payment_status` columns are assumed to be aligned with the event's business timestamp. In production, you must specify the transaction version, effective date, synchronization lag, and authoritative source; never automatically compare historical events against today's "latest value."

### 6.1. Sample Dataset and Expected Results

Each row has a distinct ID R1–R8, representing a **physical** row in the pipeline. All event timestamps fall on **2026-12-09**; the "Delay" column is the number of minutes from `event_at` to `ingested_at`. All rows arrived before the evaluation cutoff.

| Row | order_id | customer_id | amount_vnd | verified_amount_vnd | order_status | payment_status | Delay (min) |
|---|---|---|---:|---:|---|---|---:|
| R1 | O1 | C1 | 100,000 | 100,000 | PAID | PAID | 2 |
| R2 | O2 | NULL | 200,000 | 200,000 | PAID | PAID | 3 |
| R3 | O3 | C3 | −50 | 50,000 | PAID | PAID | 2 |
| R4 | O4 | C4 | 40,000 | 40,000 | PAID | FAILED | 20 |
| R5 | O5 | C5 | 50,000 | NULL | PAID | NULL | 5 |
| R6 | O6 | C6 | 60,000 | 60,000 | PAID | PAID | 9 |
| R7 | O6 | C6 | 60,000 | 60,000 | PAID | PAID | 11 |
| R8 | O7 | C7 | 70,000 | 70,000 | CANCELLED | CANCELLED | 1 |

**R8 is outside the eligible set** because the metrics apply to PAID orders. The main set has 7 physical rows: R1–R7.

| Metric | Numerator | Denominator | Result | Reason for Failing / Not Scored |
|---|---:|---:|---:|---|
| Completeness `customer_id` | 6 | 7 | **85.71%** | R2 missing |
| Validity `amount_vnd` | 6 | 7 | **85.71%** | R3 negative |
| Accuracy `amount_vnd` | 5 | 6 | **83.33%** | R3 wrong amount; R5 lacks source document |
| Status Consistency | 5 | 6 | **83.33%** | R4 source mismatch; R5 lacks reference |
| Row Uniqueness by `order_id` | 5 | 7 | **71.43%** | Two rows R6/R7 share key O6 |
| Timeliness ingested within 15 min | 6 | 7 | **85.71%** | R4 delayed 20 minutes |

For uniqueness in this example, **both R6 and R7 fail** because both belong to a key group with frequency 2. If the KPI instead measured "excess rows to remove during deduplication," the result would be **1 excess row** (7 rows − 6 distinct keys). **5/7** and **1 excess row** are two different measurements; choose based on the action you want to support.

**You cannot take a simple average of the six rates to conclude "overall data quality"**: the measurements have different denominators and different business impacts. A metric suite should display each dimension, verification coverage, and critical error counts.

## 7. PostgreSQL Practice: Score Each Row Then Compute Rates

The following example runs on PostgreSQL, builds the sample dataset, and returns 6 metrics with **passed/eligible pairs**. Timestamps use `timestamptz` with +07 offset and the query uses the **[start, end)** window.

~~~sql
WITH sample (
    row_id, order_id, customer_id, amount_vnd,
    verified_amount_vnd, order_status, payment_status,
    event_at, ingested_at
) AS (
    VALUES
        ('R1', 'O1', 'C1', 100000::numeric, 100000::numeric, 'PAID', 'PAID',
         TIMESTAMPTZ '2026-12-09 09:00+07', TIMESTAMPTZ '2026-12-09 09:02+07'),
        ('R2', 'O2', NULL::text, 200000, 200000, 'PAID', 'PAID',
         TIMESTAMPTZ '2026-12-09 09:05+07', TIMESTAMPTZ '2026-12-09 09:08+07'),
        ('R3', 'O3', 'C3', -50, 50000, 'PAID', 'PAID',
         TIMESTAMPTZ '2026-12-09 09:10+07', TIMESTAMPTZ '2026-12-09 09:12+07'),
        ('R4', 'O4', 'C4', 40000, 40000, 'PAID', 'FAILED',
         TIMESTAMPTZ '2026-12-09 09:15+07', TIMESTAMPTZ '2026-12-09 09:35+07'),
        ('R5', 'O5', 'C5', 50000, NULL::numeric, 'PAID', NULL::text,
         TIMESTAMPTZ '2026-12-09 09:20+07', TIMESTAMPTZ '2026-12-09 09:25+07'),
        ('R6', 'O6', 'C6', 60000, 60000, 'PAID', 'PAID',
         TIMESTAMPTZ '2026-12-09 09:30+07', TIMESTAMPTZ '2026-12-09 09:39+07'),
        ('R7', 'O6', 'C6', 60000, 60000, 'PAID', 'PAID',
         TIMESTAMPTZ '2026-12-09 09:30+07', TIMESTAMPTZ '2026-12-09 09:41+07'),
        ('R8', 'O7', 'C7', 70000, 70000, 'CANCELLED', 'CANCELLED',
         TIMESTAMPTZ '2026-12-09 09:45+07', TIMESTAMPTZ '2026-12-09 09:46+07')
),
eligible AS (
    SELECT *
    FROM sample
    WHERE order_status = 'PAID'
      AND event_at >= TIMESTAMPTZ '2026-12-09 00:00+07'
      AND event_at <  TIMESTAMPTZ '2026-12-10 00:00+07'
      AND ingested_at <= TIMESTAMPTZ '2026-12-10 02:00+07'
),
with_key_frequency AS (
    SELECT *,
        COUNT(*) OVER (PARTITION BY order_id) AS order_id_frequency
    FROM eligible
),
checks AS (
    SELECT
        NULLIF(BTRIM(customer_id), '') IS NOT NULL
            AS customer_present,

        CASE
            WHEN amount_vnd IS NULL THEN NULL
            ELSE amount_vnd >= 0
        END AS amount_valid,

        CASE
            WHEN amount_vnd IS NULL OR verified_amount_vnd IS NULL
                THEN NULL
            ELSE amount_vnd = verified_amount_vnd
        END AS amount_accurate,

        CASE
            WHEN payment_status IS NULL THEN NULL
            ELSE order_status = payment_status
        END AS status_consistent,

        CASE
            WHEN NULLIF(BTRIM(order_id), '') IS NULL THEN NULL
            ELSE order_id_frequency = 1
        END AS order_unique,

        CASE
            WHEN event_at IS NULL OR ingested_at IS NULL
                OR ingested_at < event_at THEN NULL
            ELSE ingested_at - event_at <= INTERVAL '15 minutes'
        END AS ingestion_timely
    FROM with_key_frequency
),
metrics AS (
    SELECT 'completeness.customer_id'::text AS metric,
        COUNT(*) FILTER (WHERE customer_present) AS passed,
        COUNT(*) AS eligible_count
    FROM checks

    UNION ALL
    SELECT 'validity.amount_vnd',
        COUNT(*) FILTER (WHERE amount_valid IS TRUE),
        COUNT(*) FILTER (WHERE amount_valid IS NOT NULL)
    FROM checks

    UNION ALL
    SELECT 'accuracy.amount_vnd',
        COUNT(*) FILTER (WHERE amount_accurate IS TRUE),
        COUNT(*) FILTER (WHERE amount_accurate IS NOT NULL)
    FROM checks

    UNION ALL
    SELECT 'consistency.status',
        COUNT(*) FILTER (WHERE status_consistent IS TRUE),
        COUNT(*) FILTER (WHERE status_consistent IS NOT NULL)
    FROM checks

    UNION ALL
    SELECT 'uniqueness.order_id',
        COUNT(*) FILTER (WHERE order_unique IS TRUE),
        COUNT(*) FILTER (WHERE order_unique IS NOT NULL)
    FROM checks

    UNION ALL
    SELECT 'timeliness.ingestion_15m',
        COUNT(*) FILTER (WHERE ingestion_timely IS TRUE),
        COUNT(*) FILTER (WHERE ingestion_timely IS NOT NULL)
    FROM checks
)
SELECT
    metric,
    passed,
    eligible_count,
    ROUND(
        100.0 * passed / NULLIF(eligible_count, 0),
        2
    ) AS pass_rate_pct
FROM metrics
ORDER BY metric;
~~~

Expected output (sorted by metric name):

| metric | passed | eligible_count | pass_rate_pct |
|---|---:|---:|---:|
| `accuracy.amount_vnd` | 5 | 6 | 83.33 |
| `completeness.customer_id` | 6 | 7 | 85.71 |
| `consistency.status` | 5 | 6 | 83.33 |
| `timeliness.ingestion_15m` | 6 | 7 | 85.71 |
| `uniqueness.order_id` | 5 | 7 | 71.43 |
| `validity.amount_vnd` | 6 | 7 | 85.71 |

Design points to note:

1. **Filtering the eligible set before scoring** ensures all dimensions speak about the same business goal. Out-of-scope rows do not automatically become errors.
2. **`CASE ... THEN NULL`** keeps the insufficient-evidence group separate from FAIL. PostgreSQL `COUNT(*) FILTER (WHERE check IS NOT NULL)` counts both TRUE and FALSE, excluding only UNKNOWN.
3. **`COUNT(*) OVER (PARTITION BY order_id)`** determines key frequency **within the current set**. Duplicate keys among eligible rows cause multiple rows to fail uniqueness.
4. **`NULLIF(eligible_count, 0)`** prevents division by zero: when there are no eligible rows, the rate becomes NULL (N/A).
5. **Different denominator totals are intentional**: without a verification source, accuracy cannot be scored, whereas completeness can still be scored.
6. Failed rows and UNKNOWN counts should also be emitted to a detailed results table in the pipeline, not just kept as aggregated rates.

**Limitation of the example:** `eligible` uses `ingested_at` to determine rows visible at the data capture point. If the source table receives UPDATE/DELETE operations, filtering solely by `ingested_at` is not enough to reconstruct a past snapshot; you must use a change log, versioned table, or snapshot. The consistency rule must also compare both sources at **aligned timestamps** before asserting FAIL.

## 8. Java 17 Practice: Explicit Outcome Type and Shared Counter per Metric

When executing rules in Java, use an explicit status for each unit of observation. **Do not use `false` to simultaneously represent FAIL, UNKNOWN, and NOT_APPLICABLE.**

~~~java
import java.math.BigDecimal;
import java.time.Duration;
import java.time.Instant;
import java.util.Locale;
import java.util.OptionalDouble;

public final class QualityMetricExample {
    enum Outcome { PASS, FAIL, UNKNOWN, NOT_APPLICABLE }

    static final class Counter {
        long passed;
        long failed;
        long unknown;
        long notApplicable;

        void add(Outcome result) {
            switch (result) {
                case PASS -> passed++;
                case FAIL -> failed++;
                case UNKNOWN -> unknown++;
                case NOT_APPLICABLE -> notApplicable++;
            }
        }

        long eligible() {
            return passed + failed;
        }

        OptionalDouble ratePct() {
            long count = eligible();
            return count == 0
                ? OptionalDouble.empty()
                : OptionalDouble.of(100.0 * passed / count);
        }

        OptionalDouble coveragePct() {
            long count = eligible() + unknown;
            return count == 0
                ? OptionalDouble.empty()
                : OptionalDouble.of(100.0 * eligible() / count);
        }
    }

    static Outcome completeness(String requiredValue) {
        boolean present = requiredValue != null
            && !requiredValue.isBlank();
        return present ? Outcome.PASS : Outcome.FAIL;
    }

    static Outcome amountValidity(BigDecimal amount) {
        if (amount == null) return Outcome.UNKNOWN;
        return amount.signum() >= 0 ? Outcome.PASS : Outcome.FAIL;
    }

    static Outcome amountAccuracy(
            BigDecimal value, BigDecimal verified) {
        if (value == null || verified == null) {
            return Outcome.UNKNOWN;
        }
        // compareTo compares numeric value regardless of scale (2.0 vs 2.00).
        return value.compareTo(verified) == 0
            ? Outcome.PASS : Outcome.FAIL;
    }

    static Outcome timeliness(
            Instant eventAt, Instant ingestedAt, Duration sla) {
        if (eventAt == null || ingestedAt == null
                || ingestedAt.isBefore(eventAt)) {
            return Outcome.UNKNOWN;
        }
        return Duration.between(eventAt, ingestedAt).compareTo(sla) <= 0
            ? Outcome.PASS : Outcome.FAIL;
    }

    static void printMetric(String name, Counter c) {
        String rate = c.ratePct().isPresent()
            ? String.format(Locale.ROOT, "%.2f%%",
                c.ratePct().getAsDouble())
            : "N/A";
        System.out.printf(Locale.ROOT,
            "%s: pass=%d eligible=%d unknown=%d na=%d rate=%s%n",
            name, c.passed, c.eligible(), c.unknown,
            c.notApplicable, rate);
    }

    public static void main(String[] args) {
        Counter completeCustomer = new Counter();
        Counter accurateAmount = new Counter();

        // Illustrates the 7 PAID rows from the example table above.
        String[] customerIds = {
            "C1", null, "C3", "C4", "C5", "C6", "C6"
        };
        String[] amounts = {
            "100000", "200000", "-50", "40000",
            "50000", "60000", "60000"
        };
        String[] verified = {
            "100000", "200000", "50000", "40000",
            null, "60000", "60000"
        };

        for (int i = 0; i < customerIds.length; i++) {
            completeCustomer.add(completeness(customerIds[i]));
            BigDecimal actual = new BigDecimal(amounts[i]);
            BigDecimal reference = verified[i] == null ? null
                : new BigDecimal(verified[i]);
            accurateAmount.add(amountAccuracy(actual, reference));
        }

        printMetric("completeness.customer_id", completeCustomer);
        printMetric("accuracy.amount_vnd", accurateAmount);
    }
}
~~~

Expected output:

~~~text
completeness.customer_id: pass=6 eligible=7 unknown=0 na=0 rate=85.71%
accuracy.amount_vnd: pass=5 eligible=6 unknown=1 na=0 rate=83.33%
~~~

In real applications, inputs should be read from events carrying **record identifier, timestamp, source, and rule version**. A scorer can store the `Outcome` for each `record_id + rule_id` pair, then aggregate per window or per segment. Uniqueness logic must be computed after grouping by key; consistency requires an aligned reference source. These sample Java methods illustrate **how to represent statuses and compute rates**, not a replacement for full cross-system reconciliation.

## 9. Setting Thresholds, Severity Levels, and Action Policies

A high pass rate is not necessarily safe if **a rare but severe error** can cause financial loss. Conversely, a 1-percentage-point fluctuation in a group of 5 records does not carry the same confidence as the same fluctuation in a group of 5 million records.

At least three tiers should be designed:

| Tier | Purpose | Example |
|---|---|---|
| **Rule failure** | Attach specific failure to a record | `amount_vnd < 0` → quarantine record for investigation |
| **Metric threshold** | Monitor rate or error count within a window | `amount_valid_rate < 99.9%` → alert when sample size is sufficient |
| **Critical invariant / guardrail** | Protect especially critical conditions | Any executed duplicate payment key transaction → flag as critical risk |

Thresholds such as **99.9%**, **95%**, or minimum sample sizes are **methodological examples**; they are not default universal standards. Threshold decisions should be based on error cost, business tolerance, historical distribution, volatility, and remediation capacity.

To avoid alert fatigue:

1. Define metrics by **critical segments**: payment partner, country, source system, sales channel, peak hours.
2. Report **sample count**, **error count**, **rate**, and **reference source coverage** together.
3. Only compare windows with the **same methodology, finalization state, and rule version**, or explicitly annotate changes.
4. For small-sample groups, label them "low volume" and use absolute error counts or confidence intervals before treating fluctuations as significant.
5. Distinguish **PROVISIONAL** from **FINAL**; if late-arriving data alters history, publish a versioned **RESTATED** result.

**Example of prioritization:** a duplicate record that caused a second payment must be handled immediately, even if the overall uniqueness rate still meets the threshold. Meanwhile, a few records missing an optional email must not be given the same severity as an amount error.

## 10. When Do You Need Multiple Metrics for the Same Dimension?

Each dimension may need complementary metrics to measure its true nature:

| Dimension | Primary Metric | Complementary Metrics to Consider |
|---|---|---|
| **Completeness** | Rate of rows with required field present | Rate of records complete across **all** required fields; rate of expected events ingested (requires expected source) |
| **Validity** | Rate of values passing domain rules | Failure count per `rule_id`, rate of records passing all rules, cross-field violation count |
| **Accuracy** | Rate matching verified source | Verification **coverage**; absolute/mean measurement error if the problem allows |
| **Consistency** | Rate matching across two systems | Sync lag; count of records appearing on only one side; match rate after convergence wait time |
| **Uniqueness** | Rate of rows whose key appears exactly once | Duplicate key group count; excess row count; missing key rate; global duplicate count |
| **Timeliness** | Rate meeting ingestion latency SLA | P50/P95/P99 latency, time since last update, rate of records arriving after cutoff |

If data consumers need both **speed** and **correctness**, measure both data quality and pipeline performance. For example, rising P95 latency can be a timeliness incident even when every monetary amount is accurate.

For uniqueness in particular, you must specify the **business key, time scope, and duplicate level**. Replayed events in an event-streaming system may share the same key without representing two separate orders: idempotency rules and event-type identification are required before drawing conclusions.

## 11. Storing Result Structures for Traceability and Improvement

One storage approach separates two levels:

**Record / check level** (`dq_check_result`):

| Field | Meaning |
|---|---|
| `run_id, record_id, rule_id, rule_version` | When it ran, which record, which rule |
| `dimension, outcome, reason_code` | Dimension, PASS/FAIL/UNKNOWN/N/A, reason |
| `event_at, evaluated_at, reference_version` | Time context and evidence |
| `source_system, evidence_ref` | Origin and reference (no need to put full sensitive data into logs) |

**Metric / window level** (`dq_metric_result`):

| Field | Meaning |
|---|---|
| `metric_id, metric_version, owner` | Definition and accountable owner |
| `window_start, window_end, timezone, evaluated_at` | Measurement interval and timestamp |
| `passed, failed, unknown, not_applicable` | Counts to recompute rates |
| `pass_rate, coverage, total_rows` | Result and denominator |
| `group_key, status, result_version` | Segment, provisional/final/restated |
| `data_snapshot_id, rule_version` | Data and rule versions |

Recording `passed`, `failed`, and `unknown` prevents dashboards from showing only an unverifiable rate. When evidence sources are unavailable, display "insufficient data" instead of filling with zero and folding it into the pass rate.

When a pipeline detects anomalies, log **error codes and identifiers** for investigation; avoid putting personal data, financial details, or raw documents into logs. After remediation, re-run on a specific data version, compare against the prior version, and report the delta.

## 12. Common Design Mistakes

| Mistake | Consequence | Remedy |
|---|---|---|
| "Good data = passes regex" | Misses accuracy, uniqueness, and timeliness | Start from risks, map all relevant dimensions |
| Not specifying the sample population | Two teams calculate different rates | Clearly state grain, population, eligibility, and window |
| Counting NULL as FAIL for all checks | Accuracy/consistency skewed when evidence is missing | Classify as PASS/FAIL/UNKNOWN/NOT_APPLICABLE |
| Treating unknown as PASS | Artificially inflates pass rate | Separate pass rate from evaluation coverage |
| Measuring only rate, not error count | Hides impact of rare errors or small sample sizes | Always report numerator, denominator, and critical errors |
| Checking uniqueness only within one day | Duplicates across days can slip through | Use a global key scope when business requires it |
| Comparing statuses of two sources from different times | False alerts due to sync lag | Use reference effective time or aligned snapshots |
| Averaging rates across multiple groups | Skewed global rate when denominators differ | Compute from summed passed/eligible with the same definition |
| Combining six dimensions by simple average | A severe error is masked by high scores in others | Maintain per-dimension scorecards and critical guardrails |
| Fixing data without updating versions | Reports cannot be reproduced | Record results and sources by version |

**Example of the rate-averaging error:** group A has 9/10 passing records (90%), group B has 990/1,000 passing records (99%). The simple average of the two rates is **94.5%**, whereas the true combined rate is **999/1,010 ≈ 98.91%**. Aggregate **numerators and denominators** before dividing, provided the rule and applicability scope are identical.

## 13. Metric Design Exercise

A logistics company wants to use data to automatically allocate parcels and alert on late deliveries. The `shipments` table has `shipment_id`, `warehouse_id`, `weight_kg`, `carrier_weight_kg`, `planned_dispatch_at`, `actual_dispatch_at`, `ingested_at`, and `status`. Rules: parcels ready for dispatch must have a warehouse ID and positive weight; `shipment_id` is globally unique across the system; generated event data must reach the warehouse analytics store within 10 minutes.

Perform the following:

1. Write the **business goal** and select at least **four relevant quality dimensions**.
2. For **completeness** of `warehouse_id`, state the eligible population, PASS condition, numerator, and denominator.
3. For **validity** of `weight_kg`, distinguish NULL from negative/zero values; propose clear metrics.
4. For **accuracy** of `weight_kg` when `carrier_weight_kg` is reconciled, identify UNKNOWN cases. Should an exact match or an allowed tolerance be used?
5. For **uniqueness**, describe the scope that must be read to avoid missing cross-day duplicates.
6. For **timeliness**, choose the timestamp representing event occurrence; if the source does not store creation time and only has `actual_dispatch_at`, how must the SLA interpretation be constrained?
7. List at least **five metadata fields** so daily measurement results are reproducible.

### Suggested Solution

- **Goal:** allocate parcels accurately, never issue two dispatch orders for the same ID, and deliver data early enough for automated routing.
- **Completeness:** on records eligible as ready for dispatch, `warehouse_id` is non-NULL/non-blank; denominator is total records in the required population, including records missing the ID.
- **Validity:** `weight_kg > 0` on records that have a weight value; NULL is recorded as a completeness failure (if required), and **UNKNOWN** for the domain check.
- **Accuracy:** score only when trustworthy `carrier_weight_kg` exists at the same time/weighing method. **`ABS(weight_kg - carrier_weight_kg) <= tolerance`** may be used if business agrees on tolerance and measurement unit; missing reference weight is UNKNOWN.
- **Uniqueness:** look up `shipment_id` across the entire system or a unique key index table; checking a single-day window is insufficient.
- **Timeliness:** must specify which event must arrive within at most 10 minutes. If only actual dispatch time exists, it cannot be treated as record creation time in all cases; clarify the SLA or add the true event creation timestamp.
- **Metadata:** `metric_id`, `metric_version`, `window_start`, `window_end`, `timezone`, `evaluated_at`, `rule_version`, `source_snapshot_id`, `passed`, `failed`, `unknown`, `result_version`, and `owner`.

## 14. Key Takeaways

**A good measurement model connects goal → risk → quality dimension → rule → eligible data → measurement → remediation decision.** A rate is only valuable when readers know **what is being measured, on which population, when, against what evidence, and how inconclusive records are handled**.

In DATA_QUALITY, keep the six dimensions **completeness, validity, accuracy, consistency, uniqueness, and timeliness** separate, along with **numerator/denominator pairs**, UNKNOWN status, sample size, and time context. From there, data profiling helps discover issues, SQL/Java executes reproducible checks, and pipeline monitoring plus incident handling turn numbers into real data quality improvements.
