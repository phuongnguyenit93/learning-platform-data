# Building an Issue Register and Initial Assessment Plan

**Chapter:** Evaluation Context  
**Module:** `DATA_QUALITY`

An analytics team notices revenue reports fall below payment system figures; operations receives alerts about late order events; and customer support occasionally sees orders missing customer IDs. Treating each defect in isolation leaves teams unable to tell which issue hurts most, whether bugs share a root cause, or when data is trustworthy enough to use.

The starting point of **Data Quality** work is building an evidence-backed **data quality issue register** and an **initial assessment plan**. The register answers "what issues are suspected or known?"; the plan answers "what will we evaluate, against which rules, by which methods, who owns it, and when will results be ready?". Together, these two artifacts link business goals to data profiling, SQL/Java checks, anomaly detection, and pipeline quality controls.

## Learning Objectives

After this lesson, learners will be able to:

1. Collect and classify data quality issues across **completeness, validity, accuracy, consistency, uniqueness, and timeliness**; distinguish reports, signals, and confirmed issues.
2. Build an issue register with stable IDs, impact scope, evidence, priority, owner, and remediation path.
3. Convert each issue into testable hypotheses, rules, measurable metrics, and purpose-aligned thresholds.
4. Design a short-term initial assessment plan with data sources, denominators, methods, schedules, dependencies, deliverables, and completion criteria.
5. Practice profiling queries in SQL, express record-level rules in Java, and propose remediation and follow-up tracking after the initial run.

## 1. What Does an Initial Assessment Solve?

An initial assessment establishes a **baseline** of dataset quality within a concrete usage context. It helps teams:

- Align on the **business problem**: who uses the data, what decisions they make, and what happens when data is wrong.
- Confirm **measurement scope**: sources, tables, row grain, business keys, time windows, cutoff times, and exclusions.
- Catalog **signals and failure hypotheses**, paired with evidence confidence levels.
- Select **verifiable rules** rather than guessing from isolated anecdotes.
- Measure error rates and distributions, locate impacted segments, detect anomalies, and propose remediation priorities.
- Create a starting benchmark for future runs under preserved or explicitly versioned measurement definitions.

A result saying "99% of data passes" does not by itself certify a dataset. You must know **99% of which population, under which rules, which data went unchecked, and which decisions the remaining 1% affects**.

### Distinguishing Three States of a Finding

| State | Example | Appropriate Action |
| --- | --- | --- |
| **Report or signal** | Support reports "some customers cannot see their orders." | Log reporter, timestamp, entity, and sample cases; do not yet declare a data bug. |
| **Testable hypothesis** | "Update events lag past 5 minutes, so the UI lacks latest status." | Identify the two timestamps to compare, threshold, sources, and test query. |
| **Confirmed issue** | In the evaluated period, 320/20,000 events arrived past 5 minutes under the same definition. | Quantify impact, investigate root cause, assign owner, alert, and schedule fixes. |

Never log an unverified hypothesis as a "confirmed error" just because it sounds plausible. Likewise, never discard signals lacking full proof: log them in the register as **needs validation** so they are not lost.

## 2. Preparing Context and Input Evidence

Before assembling the register, hold a brief review with data consumers, business owners, data governance, and pipeline operators. Each group brings different evidence sources:

| Information Source | What It Surfaces | Further Checks Needed |
| --- | --- | --- |
| User feedback, support tickets | Impacted decisions or UI screens. | Does the case fall within scope, and does it recur? |
| Pipeline logs, batch failures, dead-letter queues | Rejected records, job failures, retries, latency. | Are all errors and dropped row counts logged? |
| Data profiling on source / target tables | `NULL`s, odd distributions, duplicate keys, out-of-domain values. | Are denominator, grain, keys, and filters correct? |
| Reconciliation with authoritative sources | Monetary deltas, order-count gaps, status mismatches. | Do both systems share matching cutoffs and business scopes? |
| Business rules, data contracts | Mandatory fields, domains, SLAs, state-transition rules. | Are rules still current, with approved exceptions and owners? |
| Historical metrics | Sudden shifts in error rates or distributions. | Did schema, measurement logic, delivery schedules, or business volume change? |

**Running example:** an e-commerce platform ingests data from `WEB` and `POS`. Analytics uses `orders_current` for daily revenue reports; fraud prevention uses near-real-time `order_events`. The payment system stores entries in `payment_ledger`, serving as the comparison source for **actual collected funds**, while order status has its own authoritative source.

State explicit assumptions to prevent measurement confusion:

| Attribute | Example Scope |
| --- | --- |
| Entities | One order in snapshot `orders_current`; one logical event in `order_events`. |
| Snapshot key | `(tenant_id, source_system, order_id)`, per contract stating IDs are unique per tenant/source. |
| Event key | `(tenant_id, source_system, event_id)`. |
| Snapshot period | Orders placed on 2026-11-01 in UTC+07, data observed up to 06:00 on 2026-11-02. |
| Event-stream period | Events occurring in 15-minute windows; measured independently from revenue reporting. |
| Excluded records | Test transactions **only when backed by an approved ID list**; still log excluded counts separately. |
| Purpose | Reconcile revenue before cutoff and detect anomalous transactions within required latency. |

**Note:** a raw ingestion table may hold multiple versions or retry duplicates. If table grain is unknown, clarify it before checking uniqueness. Records missing `created_at` or IDs must never silently vanish via a `WHERE` clause.

## 3. Building the Data Quality Issue Register

### 3.1. What Fields Should Each Register Entry Contain?

A useful register is specific enough for someone else to **reproduce the check** and **decide next steps**, while keeping raw personal data out of shared summaries.

| Field | Purpose | Example |
| --- | --- | --- |
| `issue_id`, detected date | Stable ID linking tickets, measurements, and decisions. | `DQ-ORD-001`, `2026-11-02`. |
| Issue title, status | Short summary and confirmation level. | "Order events arriving late"; `NEEDS_VALIDATION`. |
| Source, entity, scope | Table, system, tenant, time range, grain. | `order_events`, `WEB` stream, logical events, 15 min. |
| Quality dimension | Failure type; may span multiple dimensions. | `Timeliness`; add `Completeness` if events are dropped entirely. |
| Evidence & hypothesis | Queries, logs, measurement window, counts; separated from assumptions. | p95 latency spiked; suspected retry backlog. |
| Proposed rule, metric & threshold | Pass condition, denominator, whether threshold is approved. | Share arriving within 5 min; 99% target, **pending approval**. |
| Business impact | Decisions, processes, and users affected. | Fraud alerts lose effectiveness when delayed. |
| Priority, confidence | Orders investigation work; do not confuse with row-level severity. | P1; preliminary evidence. |
| Owner, due date & next step | Who does what, needed evidence, re-evaluation date. | Data Engineering to inspect logs before cutoff. |
| Verification links | Query paths, outputs, dashboards, rule version codes. | `rule_id=TIM-ORDER-01`, `run_id=...`. |

Use statuses such as `NEW → VALIDATING → CONFIRMED → IN_REMEDIATION → MONITORING → CLOSED`; optionally add `NOT_REPRODUCED` or `ACCEPTED_RISK` when decided. **Closing an issue** requires rationale and post-fix measurement evidence, not merely deploying a code change.

### 3.2. Sample Issue Register for an Order System

The items below are **hypothetical training examples**; real counts, thresholds, and priorities must be confirmed on production data:

| ID | Signal / Issue to Assess | Dimension | Impact & Evidence to Gather | Initial Priority |
| --- | --- | --- | --- | --- |
| `DQ-ORD-001` | Some orders lack `customer_id`. | Completeness | Cannot link order to customer; count missing rows in scope by source and status. | P2 |
| `DQ-ORD-002` | Out-of-catalog `currency`; negative totals on regular sales. | Validity | Pricing or conversion bug; check currency catalog and refund transaction types. | P1 |
| `DQ-ORD-003` | Collected revenue in report differs from `payment_ledger`. | Accuracy | Risk of misstated revenue; reconcile per transaction and cutoff including partial captures/refunds. | P1 |
| `DQ-ORD-004` | Order marked `PAID` before payment confirmation exists. | Consistency | Wrong shipping dispatch; verify state rules and permitted sync lag. | P1 |
| `DQ-ORD-005` | Duplicate order keys in snapshot. | Uniqueness | Reports risk double-counting; check exact `(tenant_id, source_system, order_id)` key. | P1 |
| `DQ-ORD-006` | Events arrive past fraud-prevention latency limit. | Timeliness | Delayed anomaly detection; measure occurrence-to-availability latency. | P1 |
| `DQ-ORD-007` | Received order count is lower than source-published count. | Record completeness | Missing data even if remaining rows pass; need source manifest/counts. | P1 |

One issue can span multiple dimensions. For instance, `DQ-ORD-004` involves **consistency** and can also reflect **timeliness** if the target syncs slowly. Record a *primary measurement dimension* plus related dimensions, avoiding duplicate tickets for the same root cause unless needed.

### 3.3. Distinguishing Severity, Priority, and Confidence

- **Severity:** consequences if the defect occurs, e.g., a wrong `PAID` order triggering premature shipping.
- **Priority:** execution order based on impact, affected users/rows, frequency, detectability, and urgency.
- **Evidence confidence:** certainty of the finding, e.g., an unreproduced user report has lower confidence than full transaction reconciliation.

A consistent scoring sheet can **facilitate discussion**, e.g., business impact 1–5, frequency 1–5, and exposure 1–5. Illustrative `risk_score = impact × frequency × exposure` helps sort investigation queues, **not** serve as a quantitative probability or industry standard. Issues threatening transaction correctness, operational safety, or regulatory duties may be elevated by accountable owners even when frequency is low.

Where frequency is unmeasured, record `UNKNOWN` and assign evidence collection; never fill in `0` and accidentally push the issue to the bottom. Revisit initial priorities right after the first profiling run.

## 4. Turning Issues into Measurable Rules and Metrics

The register states *what to investigate*. The assessment plan must specify *how to prove it*. At minimum, each rule needs **target entity, pass condition, denominator, formula, evaluation window, threshold, approver, and breach action**.

| Rule ID | Check Definition | Expected Metric | Source / Basis |
| --- | --- | --- | --- |
| `COM-CUST-01` | Orders requiring customer contact have non-NULL/non-blank `customer_id`. | Passing orders / orders **in mandatory scope**. | Data contract and customer-support requirements. |
| `VAL-MONEY-01` | Supported currency; amount sign matches transaction type. | Valid rows / evaluated rows. | Currency catalog, sale/refund rules. |
| `ACC-PAY-01` | Reconciled collected amount matches authoritative transaction within tolerance. | Matched transactions / reconciliation-eligible transactions. | `payment_ledger`, capture/refund rules, cutoff time. |
| `CON-STATUS-01` | Order status aligns with payment status after allowed sync lag. | Consistent key groups / eligible key groups. | State-transition contract, business sources. |
| `UNI-ORDER-01` | One row per business key in finalized snapshot. | Excess duplicate rows / total snapshot rows in scope. | Snapshot grain and key definition. |
| `TIM-EVENT-01` | Events ready for fraud prevention within 5 minutes of occurrence. | SLA-compliant events / total eligible logical events. | Business-confirmed SLA. |
| `COM-DELIVERY-01` | Reconcile received event counts against source-published manifest/totals. | Received logical events / expected events. | Source manifest, matching filters and cutoff. |

**Example thresholds are assumptions.** If an SLA is unconfirmed, mark `PROPOSED` or `PENDING_APPROVAL`; never force one universal threshold across both daily revenue reports and real-time fraud streams.

### Denominator Conventions and Reading Numbers

Suppose a day has **20,000 orders in scope**, including **300 missing `customer_id`** and **40 excess rows after grouping by snapshot key**. Then:

```text
customer_id completeness rate = (20,000 - 300) / 20,000 × 100% = 98.5%
Excess duplicate row rate     = 40 / 20,000 × 100% = 0.2%
```

These two metrics do not tell you how many **distinct orders** are affected: one row could both lack a customer ID and appear in a duplicate group. Also, if guest orders are **allowed** to omit `customer_id`, adjust mandatory conditions and denominators before declaring errors.

`COM-DELIVERY-01` cannot be measured correctly by looking solely at ingested rows: you must know what the source **was expected** to send. Likewise, **accuracy** demands a trusted comparison source; checking `total_amount >= 0` tests **validity**, not correctness of the amount.

## 5. Building an Executable Initial Assessment Plan

A plan need not cover every table and every rule from day one. Prioritize **datasets serving critical decisions, carrying risk signals, or having clear comparison sources**. Split work into a short first assessment cycle with observable outputs and an expansion backlog.

### 5.1. Mandatory Components of the Plan

| Component | Questions to Answer | Example Deliverable |
| --- | --- | --- |
| **Goal & decision** | Does output govern publication, alerts, or remediation priority? | Assess trustworthiness of daily revenue report. |
| **Datasets & scope** | Tables, sources, tenants, time windows, grain, keys, as-of, exclusions? | `orders_current`, Nov 01, UTC+07, three-column key. |
| **Priority issues / rules** | Which `issue_id`s map to which `rule_id`s? | `DQ-ORD-003/005/007` across three reconciliation checks. |
| **Denominators & metrics** | Counting rows or logical events? Units, thresholds, formulas, segments? | `matched_payments / eligible_payments`. |
| **Evidence sources** | Are logs, schemas, value catalogs, manifests, and read access available? | Read-only SQL, `payment_ledger`, pipeline logs. |
| **Responsibilities** | Who owns data, rules, pipelines, threshold sign-offs, and fixes? | Data Owner, Data Engineer, Analyst, business approver. |
| **Schedule & dependencies** | Which steps wait on grain confirmation or access grants? | Lock keys before measuring duplicates. |
| **Methods & tools** | Full profiling or sampling? SQL/Java, historical checks, dashboards? | SQL for baseline; Java for ingestion row checks. |
| **Completion criteria** | What evidence and decisions close the initial cycle? | Metrics with denominators, tickets, owners, and go-forward decisions. |

### 5.2. Illustrative 10-Business-Day Plan for Cycle One

Durations below are **sample estimates** that vary with data volume, access approvals, and source complexity:

| Phase | Core Activities & Ownership | Deliverables |
| --- | --- | --- |
| **Days 1–2: Lock context** | Data Owner + Analyst confirm purpose, scope, grain, keys, cutoffs, and business impact. | Evaluation brief, data contract/assumptions, source list and approvers. |
| **Days 3–4: Explore & profile** | Data Engineer + Analyst inspect schemas, NULL rates, distributions, duplicate keys, timestamps, per-source counts. | Baseline queries, denominators, daily/source results, and anomaly evidence. |
| **Days 5–6: Verify high-risk items** | Data Owner + source engineers reconcile transactions, statuses, and manifests; update issue states. | Register separating confirmed bugs from hypotheses; rules with thresholds or pending-approval flags. |
| **Days 7–8: Root cause & controls** | Pipeline engineers inspect retries, mappings, transformations; design alerts and quarantine zones. | Remediation plan and bad-record identification mechanism. |
| **Days 9–10: Review & decide** | Business owner reviews results, accepts/rejects risk, confirms priorities. | Cycle-one report, register with owners/ETAs, versioned baseline, next-cycle backlog. |

Tasks without mutual dependencies can run in parallel. However, duplicate-key metrics must **wait for confirmed grain and business keys**; accuracy metrics must **wait for alignment on authoritative sources and reconciliation rules**.

### 5.3. Cycle-One Completion Criteria

An assessment cycle is technically complete when:

1. Confirmed versions exist for **scope, grain, keys, time windows, as-of times, and purpose of use**.
2. Every reported metric includes **`rule_id`, denominator, pass/fail counts, window, data source, query/program, and threshold/approval status**.
3. Priority issues have **reproducible evidence**, impact scale, accountable owner, and next steps; items lacking evidence are explicitly noted.
4. A decision exists per critical dataset: **use as-is, use with warnings, restrict partially, or halt publication**, per business authority.
5. Mechanisms exist to monitor recurrence and compare baselines across periods **under identical definitions**.

Completing assessment **does not mean every bug is already fixed**. It establishes the quantified starting point and tracking controls to drive remediation.

## 6. SQL Practice for Generating Initial Evidence

Assume PostgreSQL with table `orders_current`:

```text
tenant_id TEXT
source_system TEXT
order_id TEXT
customer_id TEXT
total_amount NUMERIC(14,2)
currency TEXT
order_status TEXT
created_at TIMESTAMPTZ
ingested_at TIMESTAMPTZ
```

**Assume** each row **is supposed** to represent one order in the finalized snapshot, and `total_amount >= 0` applies to **regular sales orders**; if refunds exist, separate their scope or apply fitting rules. The query uses an illustrative time window and treats records ingested before cutoff as the observed population.

### 6.1. Profiling Single-Table Measurable Defects

```sql
WITH scoped AS (
    SELECT *
    FROM orders_current
    WHERE created_at >= TIMESTAMPTZ '2026-11-01 00:00:00+07'
      AND created_at <  TIMESTAMPTZ '2026-11-02 00:00:00+07'
      AND ingested_at <= TIMESTAMPTZ '2026-11-02 06:00:00+07'
), counts AS (
    SELECT
        COUNT(*) AS total_rows,
        COUNT(*) FILTER (
            WHERE customer_id IS NULL OR BTRIM(customer_id) = ''
        ) AS missing_customer_rows,
        COUNT(*) FILTER (
            WHERE tenant_id IS NULL OR BTRIM(tenant_id) = ''
               OR source_system IS NULL OR BTRIM(source_system) = ''
               OR order_id IS NULL OR BTRIM(order_id) = ''
        ) AS missing_business_key_rows,
        COUNT(*) FILTER (
            WHERE total_amount IS NULL OR total_amount < 0
               OR currency IS NULL OR currency NOT IN ('VND', 'USD')
        ) AS invalid_money_rows,
        COUNT(*) FILTER (
            WHERE ingested_at < created_at
               OR ingested_at > created_at + INTERVAL '5 minutes'
        ) AS outside_five_minutes_rows
    FROM scoped
), duplicate_groups AS (
    SELECT COALESCE(SUM(row_count - 1), 0) AS extra_duplicate_rows
    FROM (
        SELECT COUNT(*) AS row_count
        FROM scoped
        WHERE tenant_id IS NOT NULL AND BTRIM(tenant_id) <> ''
          AND source_system IS NOT NULL AND BTRIM(source_system) <> ''
          AND order_id IS NOT NULL AND BTRIM(order_id) <> ''
        GROUP BY tenant_id, source_system, order_id
        HAVING COUNT(*) > 1
    ) duplicated_keys
)
SELECT
    c.total_rows,
    c.missing_customer_rows,
    c.missing_business_key_rows,
    c.invalid_money_rows,
    c.outside_five_minutes_rows,
    d.extra_duplicate_rows,
    ROUND(100.0 * (c.total_rows - c.missing_customer_rows)
          / NULLIF(c.total_rows, 0), 2) AS customer_completeness_pct,
    ROUND(100.0 * d.extra_duplicate_rows
          / NULLIF(c.total_rows, 0), 2) AS duplicate_extra_row_pct
FROM counts c
CROSS JOIN duplicate_groups d;
```

Reading results accurately:

- `missing_customer_rows` is an **attribute-missingness signal**; confirm which order types truly require `customer_id`.
- `invalid_money_rows` tests the **chosen validity rule set**, not monetary accuracy against payment sources.
- `extra_duplicate_rows` counts excess rows by the **assumed snapshot key**; never copy the same query blindly to event logs or versioned history tables.
- `outside_five_minutes_rows` measures snapshot ingestion lag under an illustrative threshold; it **does not replace** fraud-event SLAs when destinations and readiness times differ.
- Percentage results returning `NULL` when `total_rows = 0` mean **insufficient data to compute**, not 100% pass.

**Scope trap:** rows with `created_at IS NULL` or `ingested_at IS NULL` are filtered out by the time predicates. Run a **separate query on the unfiltered ingestion table** to count missing timestamps, invalid clocks, and post-cutoff arrivals. Results reflect only observed rows; if dropped records are suspected, reconcile against source systems or manifests.

### 6.2. Segmenting to Keep Overall Metrics from Hiding Anomalies

```sql
SELECT
    source_system,
    DATE(created_at AT TIME ZONE 'Asia/Ho_Chi_Minh') AS order_day,
    COUNT(*) AS total_rows,
    COUNT(*) FILTER (
        WHERE customer_id IS NULL OR BTRIM(customer_id) = ''
    ) AS missing_customer_rows,
    ROUND(100.0 * COUNT(*) FILTER (
        WHERE customer_id IS NULL OR BTRIM(customer_id) = ''
    ) / NULLIF(COUNT(*), 0), 2) AS missing_customer_pct
FROM orders_current
WHERE created_at >= TIMESTAMPTZ '2026-10-25 00:00:00+07'
  AND created_at <  TIMESTAMPTZ '2026-11-02 00:00:00+07'
GROUP BY source_system,
         DATE(created_at AT TIME ZONE 'Asia/Ho_Chi_Minh')
ORDER BY order_day, source_system;
```

Missing `customer_id` rates can stay low for days and then jump sharply specifically in `POS`. That signals creating or updating an issue and inspecting app releases, schemas, mappings, or batches. **Statistical anomalies do not automatically prove data bugs**: the business may have just launched guest checkout. Combine quantitative trends with business changes and source reconciliation before assigning root cause.

This query illustrates grouping by event day; in production, include a uniform `as_of`, late-data policy, and tenant/source filters to compare periods fairly. Rates skew if days differ in ingestion completeness.

## 7. Illustrating Record-Level Rule Checks in Java

At ingestion, Java can attach **rule codes and evidence** per record to feed the issue register and dashboards. Example in Java 17+:

```java
import java.math.BigDecimal;
import java.time.Duration;
import java.time.Instant;
import java.util.ArrayList;
import java.util.List;

record OrderRow(String tenantId, String sourceSystem, String orderId,
                String customerId, BigDecimal totalAmount,
                Instant createdAt, Instant ingestedAt) {}

record Violation(String ruleId, String reason) {}

class OrderQualityCheck {
    static List<Violation> check(OrderRow row) {
        List<Violation> violations = new ArrayList<>();

        if (row.orderId() == null || row.orderId().isBlank()) {
            violations.add(new Violation(
                    "COM-ORDER-ID-01", "Missing order_id"));
        }
        if (row.totalAmount() == null || row.totalAmount().signum() < 0) {
            violations.add(new Violation(
                    "VAL-MONEY-01", "Invalid amount for a sale"));
        }
        if (row.createdAt() == null || row.ingestedAt() == null) {
            violations.add(new Violation(
                    "TIM-ORDER-INGEST-01", "Missing order or ingestion time"));
        } else {
            Duration lag = Duration.between(row.createdAt(), row.ingestedAt());
            if (lag.isNegative() || lag.compareTo(Duration.ofMinutes(5)) > 0) {
                violations.add(new Violation(
                        "TIM-ORDER-INGEST-01", "Outside 5-minute example SLA"));
            }
        }
        return violations;
    }
}
```

This example focuses on **expressing record-level violations**. `TIM-ORDER-INGEST-01` tracks order ingestion lag in this snippet, distinct from `TIM-EVENT-01` for fraud events in the planning section. Production code must expand to check all key components, conditional `customer_id` requirements by order type, currency, and transaction type. **Uniqueness** requires multi-row checks by business key; **accuracy** requires reconciling authoritative sources; **consistency** may require cross-table checks. Never conclude all six dimensions pass from `check()` alone.

Persist check outcomes with fields such as `run_id`, `rule_id`, rule version, safe reference key, timestamp, error code, source, quarantine status, and evidence pointer. If logging keys risks exposing sensitive info, mask or encrypt per internal policy.

## 8. Aggregating Results, Handling Errors, and Ongoing Monitoring

An assessment cycle should output **two linked artifacts**:

1. **Run-level metrics table:** one row per `(run_id, rule_id, scope, time_window)` holding observed count, pass count, fail count, rate, threshold, verdict, logic version, and cutoff time.
2. **Issue register:** one row per business-meaningful issue, linking multiple measurement runs, failing samples, and remediation decisions. One rule can spawn multiple issues across different sources; one issue can also be proven by multiple rules.

Implementation workflow diagram:

```mermaid
flowchart LR
    A[Reports / Logs / Anomaly Signals] --> B[Register Signals & Hypotheses]
    B --> C[Lock Scope, Grain, Keys & Rules]
    C --> D[SQL / Java Profiling & Reconciliation]
    D --> E{Evidence Sufficient to Confirm?}
    E -->|No| F[Gather Data, Investigate Source]
    F --> D
    E -->|Yes| G[Quantify Impact, Prioritize]
    G --> H[Remediate / Quarantine / Fix Source / Reload]
    H --> I[Re-Measure, Monitor & Decide Closure]
```

### Handling Bad Records and Root Causes

- **Never delete silently:** log rule codes, source, and failing record references so issues stay reproducible. For critical errors, quarantine or block release per business owner policy.
- **Fix at the origin when possible:** format errors from mapping, dropped events from retries, and status conflicts from sync lag all need root-cause fixes rather than ad-hoc target-table patching.
- **Controlled reloads:** enforce idempotency by event key and check uniqueness by business key to avoid duplicating data during backfills.
- **Measure fix effectiveness:** compare before and after over matching scope (or disclose denominator changes); close an issue only once approved rules pass and recurrence monitoring is live.

### Signals to Monitor After Cycle One

Track attribute missingness rates, duplicate key rates, reconciliation mismatches, p95/p99 latency, quarantine volumes, retry counts, received counts vs. source manifests, and trends by source/tenant. Alerts can combine **approved absolute thresholds** with **anomalous shifts vs. baseline**; account for traffic changes and seasonality when interpreting.

An improving KPI alongside a sharp drop in evaluated volume can indicate a pipeline drop or misfilter. Therefore dashboards must show **denominators, rates, and failing row counts**, never a single composite score alone.

## 9. Case Study Exercise

A team begins assessing `orders_current` quality for revenue reporting. In the closed period there are **12,000 snapshot rows** in scope; profiling observes:

- **180 rows** lack `customer_id`, yet **40 rows** are guest-checkout orders permitted to omit customer ID.
- **36 excess rows** after grouping by the confirmed business key.
- **72 rows** have `total_amount < 0`; it is unknown yet whether these are errors or refund transactions mixed into the dataset.
- The source system declares **11,950 expected logical orders**, while the target holds **11,940 distinct valid order keys**; exact ID lists have not been reconciled, and scope/cutoff alignment remains to be confirmed.

**Questions**

1. How should the missing `customer_id` issue be logged in the issue register? Calculate the fail rate over the **mandatory customer-ID group**, assuming the 40 guest rows are distinct and no other exceptions exist.
2. Why are the 72 rows with `total_amount < 0` only a **signal** needing classification, rather than 72 confirmed errors?
3. Can you compute `11,950 - 11,940 = 10` and state exactly 10 orders were lost? What information is needed?
4. Pick two issues for early evaluation and write one plan line for each: **rule, source, owner, deliverable, completion condition**.
5. If after fixing bugs the duplicate rate drops to 0% while total snapshot rows drop to 5,000, what must the team check before closing the issue?

**Reference Answers**

1. Register `DQ-ORD-001` as `VALIDATING`, noting the scope requiring customer IDs. Eligible denominator is `12,000 - 40 = 11,960` rows; missing count in mandatory group is `180 - 40 = 140`, so **fail rate = 140 / 11,960 × 100% ≈ 1.17%**. If any of the 40 guest rows actually have `customer_id` or overlap other groups, recount under exact rules.
2. Negative amounts could be refunds or intentional source encodings; verify `transaction_type`, monetary contracts, and reconciliation samples before classifying validity/accuracy errors.
3. **No.** A count gap does not ensure both sets share matching IDs, cutoffs, and scopes; there could be both missing and extra records. Reconcile **key lists** or source manifests, verify the definition of "logical order," statuses, and late arrivals.
4. Example: `UNI-ORDER-01` owned by Data Engineer to check snapshot key duplication and deliver offending key groups; `ACC-PAY-01` owned by Analyst and payment owner to reconcile transactions at matching cutoff and deliver mismatched lists plus exclusion rules. All thresholds/match criteria must be business-approved.
5. Check **denominators, scopes, cutoff dates, filter predicates, quarantined data, uningested events, and source-declared counts**. A 0% duplicate rate does not mean the pipeline is healthy if most data was dropped.

## Key Takeaways

- An **issue register** turns scattered signals into a catalog with evidence, impact, owners, priorities, and statuses. An **initial assessment plan** defines how to verify those issues.
- Begin with **purpose of use**, then lock **scope, grain, business keys, cutoff times**, and fitting measurement rules.
- The six dimensions—**completeness, validity, accuracy, consistency, uniqueness, timeliness**—require distinct checks; several require source reconciliation rather than format checks alone.
- Separate **signals, hypotheses, and confirmed issues**; never fill in assumed numbers or thresholds as if approved.
- Assessment results are valuable when backed by **denominators, reproducible evidence, owners, handling decisions, and monitoring**, forming the foundation for SQL/Java profiling, bad-record handling, and pipeline quality control.
