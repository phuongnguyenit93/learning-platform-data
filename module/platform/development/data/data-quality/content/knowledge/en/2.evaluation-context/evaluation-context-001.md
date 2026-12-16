# Identifying Data Consumers and Decisions to Support

## Learning Objectives

In Data Quality (DQ) assessment, the first question is not "is this column formatted correctly?" but **"who will use this data to decide what, when, and what are the consequences if the data is wrong?"**. A dataset can be syntactically valid and still not trustworthy enough for operations, analytics, or automation.

After this lesson, learners will be able to:

- Distinguish between **data producers**, **data owners**, **data consumers**, and **those accountable when quality falls short**.
- Describe a specific decision by decision maker, timing, action options, unit of analysis, and required data.
- Translate decision needs into **Critical to Quality (CTQ)** requirements, metrics, acceptance thresholds, and violation handling actions.
- Use SQL to profile data quality, understand profiling limitations, and know when reconciliation against a trusted source is required.
- Connect SQL/Java check rules to bad-record classification, pipeline monitoring, and notifying the right people.

> **Core Principle:** Data quality must be evaluated based on **fitness for purpose**. "Passing 99%" is meaningless without specifying 99% of which metric, within what scope, and whether the remaining 1% breaks a critical decision.

## 1. From Data to Business Decisions

Suppose a sales system records payment statuses. All values in the status column belong to the allowed set `PAID`, `PENDING`, `FAILED`. A format check report yields 100% valid. However, some orders are marked `PAID` without a transaction reference to verify with the payment gateway; some status events arrive 20 minutes late; and one order ID appears twice in the current status table.

Three consumers might evaluate the same dataset in three different ways:

| Consumer | Decision to Support | How Does Bad Data Cause Harm? | Prominent Requirements |
|---|---|---|---|
| Order operations staff | Should the order be moved to shipping immediately? | Shipping before payment is verified; duplicate order processing | **Accurate, unique, timely** at the individual order level |
| BI specialist | Did yesterday's successful payment rate increase or decrease? | Skewed denominator, duplicate events, incomplete report data | **Complete, consistent** over the reporting window; bounded latency |
| Reconciliation accountant | Does the recorded total match actual transactions? | Incorrect revenue, omitted or double-counted entries | **Accurate, consistent, unique** by transaction ID |

Therefore, one should not conclude that "order data meets quality standards" based solely on a single generic metric. Criteria must be tied to the **decision that needs to be protected**.

The dependency chain can be visualized as follows:

~~~mermaid
flowchart LR
    A["Source Systems<br/>Orders, Payments"] --> B["Pipeline & Data Warehouse"]
    B --> C["Data Products<br/>Tables, APIs, Dashboards"]
    C --> D["Human / System Consumers"]
    D --> E["Decisions"]
    E --> F["Actions & Outcomes"]
    Q["DQ Rules + Monitoring"] -. "Check, Alert" .-> B
    Q -. "Flag untrustworthy data" .-> C
~~~

**Traceability point:** starting from an action with data risk, identify the decision, data fields, transformations, and source systems that influence that decision.

## 2. Identifying the Right Consumers and Responsibilities

### 2.1. "Consumers" Include Both Humans and Automated Systems

People opening dashboards are not the only data consumers. A Java service reading a table to auto-approve orders, a machine learning system fetching features for scoring, or a partner-facing API are all data consumers in the business sense.

| Role | Typical Responsibilities / Questions |
|---|---|
| **Data consumer** (human/system user) | Which decision or action uses the data product? |
| **Business decision owner** | Who is accountable for business outcomes and confirms acceptable risk levels? |
| **Data owner** | Who approves data definitions, access policies, and remediation priorities? |
| **Data producer** | Which system or team generates and updates the source values? |
| **Data engineer / pipeline operator** | Who maintains processing flows, monitors latency, and fixes technical faults? |
| **Data steward / DQ owner** | Who manages metric definitions, rules, exceptions, and evaluation evidence? |

One person may hold multiple roles, but quality requirement documents must specify **named accountable contacts** rather than vaguely writing "the data team."

### 2.2. Finding Consumers Using Concrete Evidence

Start from the inventory of tables, APIs, reports, and scheduled jobs:

1. Inspect systems reading the data, active dashboards, job schedules, API flows, and downstream dependencies.
2. Review incident history: who was impacted, and which decisions had to be delayed or reversed?
3. Interview operations, analytics, accounting, control, and product owners; confirm informal or shadow usage as well.
4. Document the accountable owner and criticality of each use case. For unidentified consumers, mark **"to be verified"**; never assume data has no consumers by default.

Ask about **concrete actions**, rather than merely asking "what data do you need?". Guiding questions:

- In what situation do you have to make a decision? What is the deadline?
- What options are available: approve, reject, hold for review, or report with caveats?
- Does the decision apply to **each record**, each customer, each day, or an aggregated group?
- Which fields are mandatory? Which values must be reconciled against a source system?
- If one record is wrong, what is the impact and can it be reversed?
- How late can the data be at most? Must any segment be prioritized?
- When the data cannot be trusted, who has the authority to halt the process and invoke a fallback?
- Who signs off on the requirements, alert thresholds, and remediation SLAs?

For example, the statement "I need payment data in real time" is not clear enough. After interviewing, it can be refined to: "The shipping service must know the **verified status** of each order before dispatching; if a payment event is delayed by more than 5 minutes or lacks a transaction reference, hold the order for verification."

## 3. Describing the Decision Before Setting DQ Metrics

Every critical need should have a minimal **decision record** containing the following attributes:

| Attribute | Question to Answer | Example |
|---|---|---|
| Decision & decision owner | Who chooses what action? | Operations staff decide whether to allow shipping an order |
| Timing & frequency | When is the data needed? | Within 5 minutes of payment status change |
| Action options | Approve, hold, reject, manual review? | Release for shipping / hold order for verification |
| Unit of data (grain) | What does each row represent? | 1 row per **1 order** in the current status table |
| Essential data | Which fields, calculations, and sources? | Order ID, status, transaction ID, amount, updated timestamp |
| Cost of error | Which error direction is more dangerous? | Shipping when payment is not yet valid |
| Threshold & handling | At what error level must we block/alert? | Do not dispatch if the order cannot be verified |

**Grain is a prerequisite for defining uniqueness.** In a current-status table, an order ID may only be allowed to appear on one row. In an event-history table, having the same order ID appear multiple times is normal; the unique key may be `(order_id, event_id)`. Applying the rule "an order ID may appear only once" to a history table will generate false alerts.

To avoid overly broad assessments, tie each decision to a **specific data product** (table, view, Kafka topic, API, or dashboard version) and trace the path from source to consumption. Then you can ask: "If this rule fails, which decision is directly impacted?"

## 4. Translating Decisions into Measurable Quality Criteria

The six quality dimensions commonly used in the DATA_QUALITY module are **completeness, validity, accuracy, consistency, uniqueness, and timeliness**. Each dimension needs an operational definition, unit of measure, and verification evidence.

| Quality Dimension | Decision-Oriented Meaning | Example Rule / Measure |
|---|---|---|
| **Completeness** | Are required records and mandatory fields present to take action? | Share of orders with `customer_id`; comparing expected vs. actual event counts |
| **Validity** | Do values conform to types, value domains, and business rules? | Status belongs to allowed list; amount is non-negative |
| **Accuracy** | Does data reflect the true real-world state needed? | `PAID` status matches confirmation from a trusted payment gateway |
| **Consistency** | Do fields, tables, and systems share the same meaning without contradiction? | Order total matches sum of line items under agreed rounding rules |
| **Uniqueness** | Are business records unexpectedly duplicated? | No more than one row per `order_id` in the snapshot table |
| **Timeliness** | Does data arrive and become ready before the decision deadline? | Events ingested within 5 minutes; dashboard completed before 08:00 |

### 4.1. Every Metric Must State Its Denominator Clearly

Examples:

- **Field-level completeness:** records with the mandatory value / records within the applicable scope.
- **Validity:** records passing all corresponding rules / records required to be checked.
- **Accuracy:** items reconciling correctly with the verification source / total items reconciled, along with sample coverage rate.
- **Uniqueness:** business keys appearing exactly once / total observed business keys; one can also measure **excess rows from duplicates**. These two measures answer different questions.
- **Timeliness:** events with latency from 0 up to the allowed limit / total events evaluated within the observation window.

A **conditional completeness** rule is: "If `payment_status = PAID`, `payment_reference` must be present." The exact denominator is the **number of PAID records**, not all orders. A PENDING record without a payment reference is not an error.

**Accuracy cannot be inferred solely from data checking itself.** A non-empty transaction ID matching a pattern proves validity, not that the transaction exists or belongs to the right order. A high-trust reconciliation source, supporting documents, or independent sample checks are required. If no verification source exists yet, explicitly record **"accuracy cannot yet be measured directly"**—do not rename validity rate to accuracy rate.

### 4.2. Do Not Confuse Timeliness with Freshness

- **Record latency:** `ingested_at - event_at`. For example, 95% of events arrive within 5 minutes.
- **Data product freshness:** elapsed time from the most recent successful update to the time of use. Records might arrive quickly individually, yet the pipeline could stall for 2 hours and leave the dashboard stale.
- **Business timeliness:** whether the record is available **before the decision deadline**; a 10-minute delay may be acceptable for weekly analytics but not for minute-by-minute auto-approval.

Timestamps must share a consistent timezone and clock reference. An event timestamp occurring after the ingestion timestamp is usually a sign of clock skew or mapping bugs, not "arriving in less than 0 minutes."

### 4.3. Thresholds Are Business Decisions, Not Universal Constants

Choose thresholds based on harm when a decision goes wrong, frequency, reversibility, available time, and historical data. For example, a single payment record missing reconciliation may force **holding that specific order**, whereas a small error rate on a weekly trend report may only require a footnote. There is no rule saying all data must achieve the same 99% level.

Every metric should document at least: **name, applicability condition, numerator/denominator, segment, time window, threshold, severity, owner, and action on breach**. When computing a system-wide average, still inspect each region, source, customer group, or priority flow because an overall rate can mask localized failures.

## 5. Example: Quality Contract for Order Data

Assume a system has an **order_snapshot** table (one row per order), a payment update source, and a BI dashboard. The thresholds below **only illustrate** how business risk translates into controls; actual thresholds must be approved by the decision owner.

| ID | Protected Decision | CTQ Requirement & Measure | Illustrative Threshold | On Failure |
|---|---|---|---|---|
| DQ-01 | Allow shipping per order | For PAID orders, have a payment reference and be verified by the payment source | **100% for each order about to ship** | Hold failing orders, send for verification; do not infer paid status |
| DQ-02 | Allow shipping per order | No duplicate order IDs in snapshot after merge | **0 duplicate keys** in processing set | Quarantine conflicting rows; do not dispatch twice |
| DQ-03 | Allow shipping per order | Ingestion time for valid status events | **≤ 5 minutes** for orders pending processing | Re-check source before deciding; alert on latency |
| DQ-04 | Daily payment rate report | Share of records having mandatory fields per report structure | **≥ 99.5%** daily, by sales channel | Mark status "provisional / low confidence", fix/backfill, and recompute |
| DQ-05 | Accounting reconciliation | Totals and transactions match payment source by transaction key | **100% of discrepancies must be investigated** | Open discrepancy list; do not certify period-end figures |

Do not treat DQ-01 as an automated check that "if `payment_reference` exists, it was truly paid": the **verification against the payment source** is a separate constraint. When the reconciliation source is temporarily unavailable, the business decision must have an approved fallback, such as putting the order on hold instead of auto-releasing it for shipping.

### 5.1. Sample Requirement Record Stored Alongside Design Docs

~~~yaml
decision_id: SHIP_ORDER
consumer: "Shipping dispatch service and operations staff"
decision_owner: "Head of Operations"
decision: "Release order for shipping or hold for inspection"
data_product: "order_snapshot"
grain: "One row per order_id at current status"
required_by: "Before issuing shipping dispatch"
checks:
  - id: PAID_REFERENCE
    dimension: "completeness"
    applies_to: "payment_status = PAID"
    measure: "PAID with payment_reference / total PAID"
    threshold: "100% for orders released to ship"
    on_failure: "Quarantine failing order; require payment source verification"
  - id: SNAPSHOT_UNIQUE
    dimension: "uniqueness"
    applies_to: "All order_id values in snapshot"
    measure: "Count of order_id with count(*) > 1"
    threshold: "0"
    on_failure: "Block decision on conflicting order_ids"
owner_of_remediation: "Order Data Operations Team"
escalation: "Alert on-call when errors affect shipping flow"
~~~

In a real implementation, add rule version, authoritative source system, check schedule, remediation SLA, and threshold approval evidence. The record above is a **content example**, not an auto-applied configuration for every pipeline.

## 6. Profiling Practice: Finding Error Signals with SQL

The SQL below uses **PostgreSQL** syntax and mock data. The table represents a snapshot, so a duplicate `order_id` is anomalous. The sample intentionally includes a missing payment reference, null customer, negative amount, and a late event.

~~~sql
CREATE TEMP TABLE order_snapshot (
    order_id           text,
    customer_id        text,
    payment_status     text,
    payment_reference  text,
    total_amount       numeric(12, 2),
    status_updated_at  timestamptz,
    ingested_at        timestamptz
);

INSERT INTO order_snapshot VALUES
('O-01', 'C-01', 'PAID',    'P-01', 120000, '2026-01-15 08:00+07', '2026-01-15 08:01+07'),
('O-02', 'C-02', 'PAID',    NULL,   250000, '2026-01-15 08:01+07', '2026-01-15 08:03+07'),
('O-02', 'C-02', 'PAID',    NULL,   250000, '2026-01-15 08:01+07', '2026-01-15 08:04+07'),
('O-03', NULL,   'PENDING', NULL,   90000, '2026-01-15 08:00+07', '2026-01-15 08:20+07'),
('O-04', 'C-04', 'PAID',    'P-04', -50000, '2026-01-15 08:10+07', '2026-01-15 08:11+07');
~~~

**Step A – Compute metrics using the proper scope and denominator:**

~~~sql
WITH profile AS (
    SELECT
        count(*) AS total_rows,
        count(*) FILTER (
            WHERE customer_id IS NOT NULL AND btrim(customer_id) <> ''
        ) AS rows_with_customer,
        count(*) FILTER (WHERE payment_status = 'PAID') AS paid_rows,
        count(*) FILTER (
            WHERE payment_status = 'PAID'
              AND payment_reference IS NOT NULL
              AND btrim(payment_reference) <> ''
        ) AS paid_with_reference,
        count(*) FILTER (
            WHERE payment_status IS NULL
               OR payment_status NOT IN ('PAID', 'PENDING', 'FAILED')
        ) AS invalid_payment_status,
        count(*) FILTER (
            WHERE total_amount IS NULL OR total_amount < 0
        ) AS invalid_amount,
        count(*) FILTER (
            WHERE status_updated_at IS NOT NULL
              AND ingested_at IS NOT NULL
              AND ingested_at >= status_updated_at
              AND ingested_at - status_updated_at <= interval '5 minutes'
        ) AS events_within_five_minutes
    FROM order_snapshot
)
SELECT
    total_rows,
    round(100.0 * rows_with_customer / nullif(total_rows, 0), 2)
        AS pct_customer_complete,
    round(100.0 * paid_with_reference / nullif(paid_rows, 0), 2)
        AS pct_paid_with_reference,
    invalid_payment_status,
    invalid_amount,
    round(100.0 * events_within_five_minutes / nullif(total_rows, 0), 2)
        AS pct_events_within_five_minutes
FROM profile;
~~~

Expected output from the **5 sample rows**: `customer_id` completeness = **80%**; PAID with reference = **50%** (2/4); invalid statuses = **0**; invalid amounts = **1**; events arriving within 5 minutes = **80%** (4/5). When the denominator is 0, division returns `NULL` rather than 100%; record a status of **no data available to evaluate**, rather than concluding the rule passed.

**Step B – Detect duplicate business keys:**

~~~sql
SELECT order_id, count(*) AS row_count
FROM order_snapshot
WHERE order_id IS NOT NULL
GROUP BY order_id
HAVING count(*) > 1
ORDER BY row_count DESC, order_id;
~~~

The result shows `O-02` with two rows. In a snapshot, that is a uniqueness error; if the data comes from an **event log**, the check key must be changed to `event_id` or the event identifier combination. SQL only surfaces anomalous candidates; never arbitrarily delete a record before understanding the root cause and survivorship rules.

**Step C – Tie results back to the right decisions:** order O-02 must be held due to missing reference and duplication; order O-03 has a null customer and a late event, requiring determination of whether it belongs to the shipping flow or only affects reporting; order O-04 has a negative amount, requiring verification of whether it is an error or a purposefully modeled refund transaction. Not every negative amount is wrong in every table: rules must rest on the data product definition.

When profiling real data, filter by the exact time window, order group, snapshot version, and data source. Count totals before and after pipeline stages to catch dropped records: queries run solely on rows that reached the target **cannot detect** events that were never ingested.

## 7. Checking in Java and Routing Bad Records into Handling Flows

SQL is generally suited for measuring quality over a dataset. Java is useful for checking immediately upon event ingestion or right before making a decision. The following Java 17 example classifies errors on **a single record**:

~~~java
import java.math.BigDecimal;
import java.time.Duration;
import java.time.Instant;
import java.util.ArrayList;
import java.util.List;

public final class OrderQualityCheck {
    public record OrderRow(
            String orderId,
            String paymentStatus,
            String paymentReference,
            BigDecimal totalAmount,
            Instant statusUpdatedAt,
            Instant ingestedAt) {}

    public static List<String> validate(OrderRow row) {
        List<String> issues = new ArrayList<>();

        if (row.orderId() == null || row.orderId().isBlank()) {
            issues.add("MISSING_ORDER_ID");
        }
        if (row.paymentStatus() == null ||
                !List.of("PAID", "PENDING", "FAILED").contains(row.paymentStatus())) {
            issues.add("INVALID_PAYMENT_STATUS");
        }
        if ("PAID".equals(row.paymentStatus()) &&
                (row.paymentReference() == null || row.paymentReference().isBlank())) {
            issues.add("PAID_WITHOUT_REFERENCE");
        }
        if (row.totalAmount() == null ||
                row.totalAmount().compareTo(BigDecimal.ZERO) < 0) {
            issues.add("INVALID_AMOUNT_FOR_ORDER_SNAPSHOT");
        }
        if (row.statusUpdatedAt() == null || row.ingestedAt() == null ||
                row.ingestedAt().isBefore(row.statusUpdatedAt()) ||
                Duration.between(row.statusUpdatedAt(), row.ingestedAt())
                        .compareTo(Duration.ofMinutes(5)) > 0) {
            issues.add("INVALID_OR_LATE_EVENT_TIME");
        }

        return issues;
    }
}
~~~

This snippet only detects errors **checkable on a single record**. Checking uniqueness requires dataset state or key/idempotency constraints; checking PAID accuracy requires reconciliation against the payment gateway or a trusted source. Never use `validate(row).isEmpty()` as the sole proof that an order is eligible to ship.

Suggested pipeline implementation:

1. **Ingest records** and attach metadata: source, ingestion time, schema version, event ID.
2. **Evaluate rules** per use case; return **stable error codes** (e.g., `PAID_WITHOUT_REFERENCE`), not just free-form messages.
3. **Classify severity of impact:** decision errors requiring order verification must be held; minor dashboard errors may be logged as warnings if allowed by the decision owner.
4. **Quarantine** unsafe records, storing the reason and sufficient information for controlled reprocessing under access controls; avoid logging sensitive customer details.
5. **Monitor and remediate:** notify accountable owners, run controlled replays after source data is fixed, and ensure reprocessing is idempotent without triggering duplicate actions.
6. **Record evidence:** count of quarantined records, time to detect, time to remediate, and number of affected decisions.

Do not auto-"fix" amounts, fabricate fake transaction IDs, or delete duplicates just to make DQ metrics look prettier. Remediation requires a reference source, survivorship rules, audit logs, and traceability.

## 8. Monitoring by Decision Impact

A useful DQ dashboard goes beyond overall percentages. At minimum it should display: **metric and denominator**, time window, segment, trend/baseline, threshold, number of affected decisions, owner, and remediation status.

| Situation | Appropriate Monitoring Approach | Decision-Aligned Response |
|---|---|---|
| A PAID order lacks transaction confirmation | Per-order check prior to dispatch command | Hold that order, open verification request |
| Latency rises on one sales channel | SLA breach rate, p95 latency by channel over 15-minute windows | Alert operations; route affected flow to verification |
| Morning dashboard has not received all events | Source-to-target counts, last successful update time, daily coverage | Label figures as provisional; delay publishing final figures |
| Monetary reconciliation shows discrepancy | Discrepancy record count and total discrepancy value | Generate audit list and lock related period-close steps |

To detect anomalies, compare error rates or latency against baselines by **hour of day, day of week, source, and segment**. However, statistical thresholds do not replace business rules: a high-impact erroneous transaction may still require immediate handling even when the global error rate is low.

Avoid alert fatigue by choosing appropriate measurement windows, requiring sufficient sample size for rate alerts, and grouping errors with the same root cause. Conversely, do not let a minimum sample-size threshold ignore a severe incident on a single high-stakes order. In alert design, distinguish **high-criticality per-record alerts** from **aggregated trend alerts**.

### Minimal Incident Response Workflow

- **Detect:** which rule failed, where, since when, and how many records/decision units are involved?
- **Contain:** pause or isolate the **affected slice** under approved policy; preserve original evidence.
- **Notify:** contact the decision owner to confirm impact and the data custodian to fix the source.
- **Remediate:** reconcile, fix the source, safely backfill/replay, and re-verify both metrics and business decisions.
- **Close incident:** confirm outputs are corrected, dashboards/records recomputed if needed, and document root cause and preventive actions.

## 9. Case Study Exercise and Self-Check

**Scenario:** Use the 5 rows in `order_snapshot` from Section 6. The shipping team wants to dispatch all PAID orders at 08:25; the BI team wants to publish the payment rate report at 09:00.

**Tasks:**

1. Identify the two consumers and each side's decision; determine the appropriate grain for reporting and for dispatching.
2. Calculate `customer_id` completeness rate, PAID with reference rate, arrival within 5 minutes rate, and number of duplicate order keys.
3. Propose responses for O-02, O-03, and O-04. Explain why **accuracy** cannot be inferred from valid status checks.
4. State what questions must be asked of the business owner before finalizing acceptable error thresholds for the 09:00 report.

**Reference Answers:**

- The first consumer decides **per order** before shipping; the second consumer decides on **publishing aggregated metrics**. Both need clarity on the order scope, reporting period, and period-end status.
- Profiling results: **80%** customer completeness, **50%** PAID with reference, **80%** events within the 5-minute SLA; **1 duplicate key** (O-02, spanning 2 rows).
- O-02 must be blocked from shipping and verified; O-03 is late and missing customer, requiring checking whether it belongs to shipping or only impacts reporting; O-04's negative amount must be checked against business definitions and source before acceptance.
- Status belonging to an allowed set only proves **validity**, not that the bank/payment gateway captured funds. For reporting, ask about **acceptable lateness, allowable revenue/rate variance, provisional labeling, and restatement conditions**.

## 10. Checklist Before Declaring Data "Good Quality"

- [ ] Clearly identified **consumers**, decision owners, and actions to be taken.
- [ ] Stated **data product, grain, provenance, essential fields**, and when data is needed.
- [ ] Selected quality dimensions based on **decision risk**, not just a formatting checklist.
- [ ] Each rule has **numerator/denominator, applicability condition, threshold, segment, measurement window**, and verification method.
- [ ] Put an **independent reconciliation** mechanism in place when accuracy claims are needed.
- [ ] Assigned owners, bad-record handling, fallback when data is untrustworthy, and alerting channels.
- [ ] Confirmed thresholds with the business owner and tested with real data / sample incidents.

**Conclusion:** An effective DATA_QUALITY program starts with **consumers and the decisions to support**, then chooses metrics, writes SQL/Java checks, and designs monitoring. Only when we know which decision can go wrong because of data can we define "good quality" in a way that is measurable, verifiable, and accountable.
