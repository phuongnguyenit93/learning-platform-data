# Translating Business Requirements into Verifiable Quality Criteria

In the **DATA_QUALITY** module, data quality is evaluated across **completeness, validity, accuracy, consistency, uniqueness, and timeliness**. These six dimensions are only useful when tied to a specific business decision: *which data must satisfy which condition, how is it measured, by when, and how are violations handled?*

This lesson belongs to the **Evaluation Context** chapter. Its focus is translating statements like "the report must be accurate and ready before the meeting" into a set of rules that business teams, data engineers, and automated checks can all verify together.

## 1. Learning Objectives

After this lesson, learners will be able to:

1. Distinguish between **business intent**, **data definitions**, **quality rules**, **metrics**, and **acceptance criteria**.
2. Define the record set, grain, authoritative data source, timezone, cutoff time, and exceptions before testing.
3. Write criteria specifying **numerator, denominator, threshold, time window, accountable owner, and violation action**.
4. Translate criteria into SQL queries, Java-layer checks, and release gates when pipelines publish data.
5. Distinguish **not yet evaluable** data from **passing** data, especially when reconciliation sources are absent or datasets are empty.

## 2. From Vague Statements to Verifiable Questions

A requirement is often expressed in business language:

> "Payment figures in tomorrow morning's report must be complete, accurate, non-duplicated, and ready before 08:00."

This statement is not yet sufficient to implement checks. Does "complete" mean all fields present or all transactions present? "Accurate" compared to which source? "Non-duplicated" by order or by payment attempt? 08:00 in which timezone? If there are no transactions, is an empty report considered valid?

Five layers of information must be separated:

| Layer | Question to Answer | Output |
| --- | --- | --- |
| **Business objective** | Who uses the data to make what decision? What consequences arise from discrepancies? | Purpose of use, risk level |
| **Semantic contract** | What does one row represent? Which date is used? What is included or excluded? | Scope, grain, field definitions |
| **Quality rule** | What condition must a record or dataset satisfy? | Executable true/false predicate |
| **Metric & threshold** | How are errors counted? How many errors are tolerated? When are checks run? | SQL/Java, metric, threshold, schedule |
| **Operational behavior** | Will violations block, alert, quarantine, or require exception approval? | Owner, severity, action, evidence |

For instance, "must be complete" can yield **two** different rules:

- **Attribute completeness:** 100% of recorded transactions have `payment_id`, `order_id`, `amount_vnd`, and `paid_at`.
- **Record-set completeness:** 100% of transactions in the closed reconciliation source appear in the reporting table.

Checking `NOT NULL` only proves the first rule for **rows that made it into the table**. It will not catch an entire batch of transactions dropped by the pipeline. That is why the evaluation context must be established before writing SQL.

## 3. Running Scenario: Payment Report

**Initial statement:** "The total successful payment value report for day D must be accurate, free of duplicate transactions, and published before 08:00 AM D+1."

### 3.1. Aligning Scope with the Business

Suppose after a clarification session, both sides agree on:

- **Metric:** total **value of successful captures** (gross successful captures), in VND; this is **not** accounting revenue. Refunds and adjustments are reported separately and are not silently subtracted from this metric.
- **Grain:** one row corresponds to **one successful capture**, identified by `payment_id`. If the payment gateway supports multiple partial captures, each capture needs its own identifier; `order_id` cannot serve as the unique key.
- **Business date:** local date in `Asia/Ho_Chi_Minh` of the successful payment timestamp `paid_at`. Day D spans **[00:00 D; 00:00 D+1)** in this timezone.
- **Output:** `mart.fact_payment_success`; example columns include `payment_id`, `order_id`, `source_event_id`, `amount_vnd` (integer VND), `currency`, `status`, `paid_at` (`timestamptz`), `business_date` (`date`), `ingested_at`.
- **Independent reconciliation source:** `finance.gateway_captures` contains successful captures from the payment gateway's reconciliation feed; `finance.gateway_daily_close` confirms that day D's reconciliation feed is closed. These tables are **illustrative**, not mandatory structures for every system.
- **Publication deadline:** on or before **08:00 D+1, Asia/Ho_Chi_Minh**, once day D's partition is reconciled. The publication timestamp is recorded in pipeline metadata; do not use `MAX(ingested_at)` as a substitute proof.
- **Consequences:** amount discrepancies, missing/extra transactions, or late publication impact operational financial reporting; the business marks this as a critical control.

These choices must be **confirmed by the metric owner**. The 100% threshold and 08:00 deadline below are **scenario assumptions**, not universal defaults.

### 3.2. Questions to Ask Before Writing Rules

| Clarifying Question | Why It Determines Measurement |
| --- | --- |
| Does "successful payment" mean authorized, captured, or settled? | Avoids counting transactions that were only authorized but not captured. |
| Can one order have multiple payment captures? | Determines the duplicate-check key (`payment_id` vs. `capture_id`). |
| How are refunds, cancellations, and adjustments after day D presented? | Prevents historical reports from changing meaning when transaction states change. |
| Is day D based on event time or ingestion time? | Determines the time filter and how late-arriving transactions are caught. |
| Which reconciliation source is independent and when is it confirmed closed? | Avoids calling two tables generated from the same transform an "accuracy check." |
| If zero transactions occurred on day D, is an empty result valid? | Distinguishes **truly zero activity** from a **pipeline dropping data**. |
| What is acceptable: zero errors, an error rate, or a monetary tolerance? | Determines thresholds, severity levels, and exception approval authority. |

## 4. Formula for Turning Requirements into Criteria

A verifiable criterion should be described using this template:

> **On [dataset/time window]**, records at **[grain and filter conditions]** must satisfy **[rule]**. Measured by **[numerator/denominator or absolute variance]**, against **[reference source]**, accepted when **[threshold]**, evaluated at **[timing]**. On violation, **[owner]** executes **[action]** and records **[evidence]**.

Example converting one statement:

- **Requirement:** "No duplicate payments allowed."
- **Context:** `mart.fact_payment_success`, partition `business_date = D`, one row per `payment_id`.
- **Rule:** a non-`NULL` `payment_id` appears at most once.
- **Metric:** `duplicate_extra_rows = Σ(max(count_by_payment_id - 1, 0))`, counting only non-`NULL` IDs; blank/null IDs are caught by completeness rules.
- **Threshold:** `duplicate_extra_rows = 0`.
- **On violation:** `FAIL`, halt day D publication, route violating keys to the data operations team.
- **Evidence:** evaluation date, query and rule version, row count, list of duplicate `payment_id`s, pipeline run ID.

The essential point is that a rule must be **falsifiable by a concrete counterexample**. "Data should be better" is not verifiable; "excess duplicate `payment_id` count equals 0" is.

## 5. Criteria Matrix Across the Six Quality Dimensions

The table below is an **illustrative rule register** for day D's payment report. Business and engineering teams must approve the scope and thresholds before deploying to production.

| ID | Quality Dimension | Verifiable Condition & Measure | Acceptance Threshold | Handling |
| --- | --- | --- | --- | --- |
| **DQ-01** | Attribute completeness | Rows in day D missing at least one mandatory field: `payment_id`, `order_id`, `source_event_id`, `amount_vnd`, `paid_at`. | `missing_required_rows = 0` | Block publication; quarantine records and trace back to source. |
| **DQ-02** | Record-set completeness (*coverage*) | Match `payment_id` set from closed reconciliation source against target table; count both **missing** and **unexpected** IDs. | `missing_ids = 0` and `unexpected_ids = 0` | Block publication; inspect ingestion batches, filters, and late transactions. |
| **DQ-03** | Uniqueness | Total duplicate rows exceeding one record per non-`NULL` `payment_id`. | `duplicate_extra_rows = 0` | Block publication; verify idempotency keys and upsert logic. |
| **DQ-04** | Validity | Per row: `amount_vnd > 0`, `currency = 'VND'`, `status = 'SUCCESS'`, values conform to agreed data types. | `invalid_rows = 0` | Quarantine invalid rows; fix source or transformation logic. |
| **DQ-05** | Consistency | `business_date = (paid_at AT TIME ZONE 'Asia/Ho_Chi_Minh')::date`; the same date definition is used across source, mart, and report. | `wrong_business_day_rows = 0` | Block publication; fix timezone conversion or date assignment. |
| **DQ-06** | Accuracy | Compare amounts **per `payment_id`** against independent reconciliation source; total day D `amount_vnd` must match confirmed total. | `wrong_amount_ids = 0` and `abs(total_mart - total_source) = 0 VND` | Block publication; reconcile line by line, never round discrepancies away silently. |
| **DQ-07** | Timeliness | Partition D evaluated, reconciliation PASS, and publication logged before 08:00 D+1; source must confirm closure. | `published_at <= deadline` and all required control gates PASS. | If late: raise SLA incident; if source not yet closed: `NOT_EVALUABLE` and do not report "passed." |

**Classification notes:**

- **Completeness differs from validity:** having an amount equal to 0 is still a validity error; missing the entire transaction is a coverage error.
- **Validity differs from accuracy:** `amount_vnd = 250000` can be valid in type and domain yet inaccurate if reconciliation shows 280000.
- **Consistency differs from accuracy:** two systems both recording 250000 can both be wrong; an adequately independent authoritative source is needed.
- **Uniqueness depends on grain:** duplicate `order_id` is not necessarily an error when an order is paid in multiple installments.
- **Timeliness is not just "rows exist":** a report can publish on time while missing transactions. Publication schedule checks must combine coverage and source closure confirmation.
- **Thresholds vary by impact:** monetary errors in critical operational reports may require **0 errors**; an optional analytics attribute may have its own threshold, such as a maximum 0.5% missing rate, if approved by the owner.

### 5.1. Unambiguous Metric Definitions

Let `N` be the number of observed rows in the partition; `E` be the expected transactions from the closed source; `M` be the number of source IDs present in the mart.

| Metric | Formula | Edge Cases Requiring Special Handling |
| --- | --- | --- |
| Mandatory-field completeness rate | `(N - missing_required_rows) / N × 100%` | If `N = 0`, do not treat as 100% pass; reconcile with source. |
| Coverage | `M / E × 100%` | If `E = 0`, verify source closure and confirm truly zero transactions occurred. |
| Excess duplicate rows | `Σ(max(count(payment_id) - 1, 0))` | Group only non-null IDs; handle `NULL` under DQ-01. |
| Total amount variance | `abs(sum(amount_vnd_mart) - sum(amount_vnd_source))` | Matching totals do not prove each transaction is right; must run DQ-02, DQ-03, DQ-06 by key. |
| Per-transaction ingestion latency | `ingested_at - paid_at` | Cross-system clocks and late arrivals must be aligned before setting SLAs. |

Measurements must use the **same time window and same transaction definition**. Do not compare day D's total gateway transactions against the mart's rows *ingested on day D*: those two sets differ whenever late-arriving records exist.

## 6. Writing Implementable Rule Specifications

A good specification is managed like a versioned contract. Example for DQ-05:

```yaml
rule_id: DQ-05
name: payment_business_date_matches_paid_at
owner: payment-reporting
dataset: mart.fact_payment_success
grain: one_row_per_successful_capture
scope: "business_date = :report_date"
timezone: Asia/Ho_Chi_Minh
predicate: "business_date = local_date(paid_at, timezone)"
numerator: number_of_rows_with_wrong_business_date
denominator: rows_observed_in_partition
acceptance: "numerator = 0"
severity: critical
evaluate_at: "before_publish(D+1 08:00 Asia/Ho_Chi_Minh)"
on_failure: "block_publish_and_open_incident"
evidence: "run_id, report_date, rule_version, count, sample_payment_ids"
```

This is an **expression template**, not a claim that a specific engine executes YAML with these exact keys. When turning it into real config, map it to the quality-gate tool used by the project.

**Boundary test cases** for DQ-05:

| `paid_at` (actual instant) | `business_date` | Expected |
| --- | --- | --- |
| `2026-12-09 23:59:59+07` | `2026-12-09` | PASS |
| `2026-12-10 00:00:00+07` | `2026-12-09` | FAIL; must be 2026-12-10 |
| `2026-12-09 17:00:00+00` | `2026-12-10` | PASS; same instant as 00:00 +07 on Dec 10 |
| `NULL` | `2026-12-09` | FAIL DQ-01 and DQ-05 |
| `2026-12-09 12:00:00+07` | `NULL` | FAIL DQ-05; check at ingestion layer since this row may fall outside partition D |

Boundary testing matters: a naive `DATE(paid_at)` transformation may use the SQL session timezone and yield a different date than the agreed business date.

## 7. SQL Implementation: Profiling First, Rules Second

Examples use **PostgreSQL** syntax; table and column names are illustrative. Before deploying to production, verify the exact schema, data types, and access permissions of your target system.

### 7.1. Profiling a Partition

The following query returns initial evidence for DQ-01, DQ-03, DQ-04, and DQ-05, instead of a bare, uninformative "pass/fail" label.

```sql
WITH day_rows AS (
    SELECT *
    FROM mart.fact_payment_success
    WHERE business_date = DATE '2026-12-09'
),
profile AS (
    SELECT
        COUNT(*) AS total_rows,
        COUNT(*) FILTER (
            WHERE payment_id IS NULL
               OR order_id IS NULL
               OR source_event_id IS NULL
               OR amount_vnd IS NULL
               OR paid_at IS NULL
        ) AS missing_required_rows,
        COUNT(*) FILTER (
            WHERE amount_vnd IS NULL OR amount_vnd <= 0
               OR currency IS DISTINCT FROM 'VND'
               OR status IS DISTINCT FROM 'SUCCESS'
        ) AS invalid_rows,
        COUNT(*) FILTER (
            WHERE paid_at IS NULL
               OR (paid_at AT TIME ZONE 'Asia/Ho_Chi_Minh')::date
                    IS DISTINCT FROM business_date
        ) AS wrong_business_day_rows
    FROM day_rows
),
duplicates AS (
    SELECT COALESCE(SUM(c - 1), 0)::bigint AS duplicate_extra_rows
    FROM (
        SELECT payment_id, COUNT(*) AS c
        FROM day_rows
        WHERE payment_id IS NOT NULL
        GROUP BY payment_id
        HAVING COUNT(*) > 1
    ) AS repeated_ids
)
SELECT
    p.total_rows,
    p.missing_required_rows,
    p.invalid_rows,
    p.wrong_business_day_rows,
    d.duplicate_extra_rows,
    CASE
        WHEN p.total_rows = 0 THEN NULL
        ELSE ROUND(
            100.0 * (p.total_rows - p.missing_required_rows)
                  / p.total_rows,
            2
        )
    END AS required_fields_complete_pct
FROM profile AS p
CROSS JOIN duplicates AS d;
```

Interpretation:

- `total_rows = 0` yields `NULL` ("insufficient basis"), **not 100%**.
- `duplicate_extra_rows` only measures excess rows from duplicate keys; missing keys are reported separately.
- `invalid_rows` and `missing_required_rows` can overlap on the same row, so **do not sum the two metrics to infer total failing rows**.
- Filtering by `business_date = D` **cannot see** records loaded into the wrong date or missing `business_date`. Only DQ-02 reconciling against the source by actual event time uncovers this gap.
- Counting errors is not enough to pinpoint root cause: also profiling distributions by date, merchant, ingestion source, extreme values, `NULL` rates, and variance against the trailing 30 days helps distinguish transformation bugs from unusual business events.

### 7.2. Transaction-Level Reconciliation to Avoid False Matching Totals

Assume `finance.gateway_captures` is an **independent** source normalized to the one-capture grain. Ensure `payment_id` is unique on **both sides** before running this query; otherwise the join can multiply rows and mask errors.

```sql
WITH expected AS (
    SELECT payment_id, amount_vnd
    FROM finance.gateway_captures
    WHERE business_date = DATE '2026-12-09'
      AND status = 'SUCCESS'
),
observed AS (
    SELECT payment_id, amount_vnd
    FROM mart.fact_payment_success
    WHERE business_date = DATE '2026-12-09'
)
SELECT
    COALESCE(e.payment_id, o.payment_id) AS payment_id,
    e.amount_vnd AS source_amount_vnd,
    o.amount_vnd AS mart_amount_vnd,
    CASE
        WHEN e.payment_id IS NULL THEN 'UNEXPECTED_IN_MART'
        WHEN o.payment_id IS NULL THEN 'MISSING_FROM_MART'
        ELSE 'WRONG_AMOUNT'
    END AS issue
FROM expected AS e
FULL OUTER JOIN observed AS o
    ON e.payment_id = o.payment_id
WHERE e.payment_id IS NULL
   OR o.payment_id IS NULL
   OR e.amount_vnd IS DISTINCT FROM o.amount_vnd;
```

Expected result: **0 violating rows**, after `finance.gateway_daily_close` confirms day D is closed. If the source emits retried events, normalize and deduplicate by the agreed event/capture ID before reconciliation. Never silently drop "inconvenient" records from the mart and declare coverage met.

For example, two transactions misrecorded by `+10,000` and `-10,000` VND yield a net discrepancy of 0, yet **both are wrong**. Key-level comparison catches what aggregate total comparisons miss.

### 7.3. Timeliness Gate Requires Publication Evidence

To evaluate DQ-07, the system must persist `business_date`, `run_id`, `published_at`, and the status of each partition quality gate in metadata. A check like the following should run at or after the cutoff deadline:

```text
deadline(D) = 08:00 on D+1 in Asia/Ho_Chi_Minh

If the reconciliation source has not confirmed closure:
    NOT_EVALUABLE, do not declare PASS
If quality checks or ID-level reconciliation did not PASS:
    FAIL, block publication
If no publication record exists or published_at > deadline(D):
    FAIL, report SLA breach
Else:
    PASS
```

An unclosed source does not mean the data content is wrong; it means **confirmation evidence is not yet sufficient**. Separating out `NOT_EVALUABLE` prevents dashboards from silently turning green when the pipeline or reconciliation source encounters an outage.

## 8. Checking Early in Java and Limits of Row-Level Checks

SQL suits set-wide constraints like key duplication, coverage, and reconciliation. Java can check **single-record** conditions right after reading an event, before writing to the mart.

```java
import java.time.Instant;
import java.time.LocalDate;
import java.time.ZoneId;
import java.util.ArrayList;
import java.util.List;

record PaymentRow(
    String paymentId,
    String orderId,
    Long amountVnd,
    String currency,
    String status,
    Instant paidAt,
    LocalDate businessDate
) {}

final class PaymentQualityRules {
    private static final ZoneId BUSINESS_ZONE =
        ZoneId.of("Asia/Ho_Chi_Minh");

    static List<String> validate(PaymentRow row) {
        List<String> violations = new ArrayList<>();

        if (row.paymentId() == null || row.paymentId().isBlank()
                || row.orderId() == null || row.orderId().isBlank()
                || row.amountVnd() == null || row.paidAt() == null) {
            violations.add("DQ-01: missing required value");
        }

        if (row.amountVnd() == null || row.amountVnd() <= 0
                || !"VND".equals(row.currency())
                || !"SUCCESS".equals(row.status())) {
            violations.add("DQ-04: invalid payment fields");
        }

        if (row.paidAt() == null || row.businessDate() == null
                || !LocalDate.ofInstant(row.paidAt(), BUSINESS_ZONE)
                    .equals(row.businessDate())) {
            violations.add("DQ-05: inconsistent business date");
        }

        return List.copyOf(violations);
    }
}
```

This Java sample omits `source_event_id` to focus on check structure; in a real system, include all mandatory fields and corresponding DQ-01 rules per the signed schema. The output is **rule violation codes**, which can be attached to records in *quarantine*, rather than a contextless exception.

Notes:

- Row-level checks **cannot by themselves prove** uniqueness, coverage, cross-system reconciliation, or publication SLA. Those must be enforced at the dataset and pipeline-run level.
- Never auto-"fix" negative amounts to absolute values, replace `NULL` with 0, or alter dates just to pass checks; such actions mask real errors.
- If late-arriving data or historical backfills occur, clarify whether you are evaluating the quality of the **event**, the **snapshot at publication time**, or the **restated version**.

## 9. Deciding Thresholds, Exceptions, and Severity Levels

Set thresholds based on business consequences and control capability, not just current baseline numbers:

1. **Unacceptable errors:** wrong reconciled amount, dropped transactions, duplicate captures, key violations in reports requiring reconciliation. Here, the threshold is **0** and severity is **critical**.
2. **Tolerable discrepancies:** fields for marketing segmentation or optional descriptive data. An approved maximum `NULL` rate may be used, measured daily and by source.
3. **Trend alerts:** sudden spikes in `NULL` rate, p95 latency above baseline, unusual transaction amount distributions. These are **anomalies** needing investigation, not yet proof of bad data.
4. **Valid exceptions:** test transactions identified by standard keys/flags and excluded per the metric's definition; never add ad-hoc exceptions after seeing a rule FAIL.

To calibrate alert thresholds, profile 30–60 days of historical data segmented by merchant, transaction type, and day of week. However, **a high historical error rate does not automatically make a financial violation acceptable**. Proposals to change rules or thresholds require owner approval, rationale, effective date, and versioning.

A good criterion also needs an **investigation mechanism**: given a `run_id`, one must be able to trace the source table, partition, rule code, error count, access-controlled sample failing IDs, evaluation timestamp, and code version. When exposing metrics to broader teams, protect sensitive customer data in failure samples rather than dumping full customer records.

## 10. Integrating Rules into the Pipeline and Incident Handling

An operational flow can be organized as follows:

```mermaid
flowchart TD
    A["Events from Gateway"] --> B["Profiling & Row-Level Rules"]
    B --> C{"Record valid?"}
    C -- "No" --> Q["Quarantine + Rule Code + Trace Metadata"]
    C -- "Yes" --> D["Load Mart by Immutable Key"]
    D --> E["Check Duplicates, Coverage, Consistency"]
    E --> F["ID-Level Reconciliation vs. Closed Source"]
    F --> G{"All critical rules PASS?"}
    G -- "No / Not Evaluable" --> H["Block Publication + Alert Owner"]
    G -- "Yes" --> I["Record published_at & Publish Partition"]
    I --> J["Monitor SLA, Variance & Reloads"]
```

Distinguish four operational statuses:

| Status | Meaning | Action |
| --- | --- | --- |
| `PASS` | Measured completely, all mandatory conditions met. | Allow publication if still within deadline. |
| `WARN` | Trend-monitoring metric exceeds alert threshold without breaking mandatory gates. | Log and investigate by priority. |
| `FAIL` | Counterexample found or acceptance threshold breached. | Block publication, open incident, and remediate bad data. |
| `NOT_EVALUABLE` | Authoritative source missing, metadata missing, or insufficient denominator. | Hold partition in pending state and alert; never default to PASS. |

On FAIL, operations must classify the root cause: schema/parse error, retry duplicates, timezone conversion bug, misfiltered status, pagination drop, incomplete source, or reconciliation logic bug. Typical remediation is **fix source or transform, perform idempotent reload, re-evaluate under the right version, and publish only after PASS**. If reports were already affected, record the restated version and notify metric owners.

Long-term metrics to track include failing rows per rule, rates per source, blocked partitions, pipeline latency, late-arrival occurrences, time to remediate, and drift trends. This turns isolated format checks into observable quality governance.

## 11. Self-Assessment Exercise

**Prompt:** Customer support requires: "Every successful refund request must appear on the dashboard within 30 minutes, include the original transaction ID, and not be duplicated when webhooks are resent."

Specify at least three rules, stating grain, measurement, threshold, and violation response. Before writing, ask: "successful" according to which system; 30 minutes measured from which event; which date applies to reporting; and do resent webhooks share the same event ID?

**Reference Solution:**

| Rule | Scope & Measurement | Threshold / Handling |
| --- | --- | --- |
| `RF-01` — Completeness | For every successful `refund_id` from the closed source, there is exactly one dashboard row with non-empty `original_payment_id`. Measure source IDs missing in target and rows missing original ID. | Both equal 0; on FAIL, block or warn dashboard per owner decision. |
| `RF-02` — Uniqueness | Grain of one refund; count excess rows per `refund_id`, not webhook delivery attempts. | 0 duplicate rows; handle idempotently by refund key. |
| `RF-03` — Timeliness | For each `refund_id`, compute `first_visible_at - refund_succeeded_at`; also check coverage to avoid ignoring unshown refunds. | 100% of due transactions must appear within ≤ 30 minutes; breaches trigger SLA alerts and pipeline tracing. |

If real requirements allow a small percentage to appear late, the owner must specify the exact **percentage**, **evaluation window**, **valid exclusions**, and whether unshown transactions enter the denominator. Measuring p95 latency of **only already-displayed transactions** misses the worst case: transactions that never appear.

## 12. Checklist Before Signing Off Criteria with the Business

- [ ] Metrics tied to clear decisions and accountable owners.
- [ ] Defined grain, measurement population, filters, keys, timezone, window D, and cutoff time.
- [ ] Authoritative or sufficiently independent reconciliation source identified, with documented trustworthiness and closure timing.
- [ ] Covered all six quality dimensions **where business-relevant**, without conflating attribute completeness and record-set coverage.
- [ ] Every rule has ID, predicate, numerator/denominator or reconciliation method, threshold, severity, owner, and evaluation schedule.
- [ ] Included PASS/FAIL tests at date boundaries, `NULL`s, duplicates, empty datasets, late arrivals, and absent reconciliation sources.
- [ ] Defined `NOT_EVALUABLE` state, blocking/quarantine mechanism, error traceability, reload flow, and exception governance.
- [ ] Evaluation results tied to rule versions and pipeline run IDs for reproducibility.

**Key Takeaway:** A quality requirement becomes a verifiable criterion only when **measurement target + semantics + metric + source of truth + threshold + deadline + action** are locked down. SQL and Java enforce those conditions; alignment on business definitions determines whether they actually measure the right problem.
