# Writing Exploratory Reports and Prioritizing Issues for Verification

**Chapter:** Data Profiling  
**Module:** DATA_QUALITY

Data profiling reveals notable signals in data: frequently empty columns, sudden distribution shifts, repeated identifiers, long processing delays, or out-of-range amounts. However, **an unusual signal does not equal a confirmed data quality defect**. A good exploratory report helps readers understand **what was observed, on which dataset, how strong the evidence is, what the potential impact is, and what should be verified first**.

This lesson guides how to turn data profiling outputs into an exploratory report and a **prioritized verification backlog**. The running example uses order events, SQL, and Java, connecting to all six quality dimensions: **completeness, validity, accuracy, consistency, uniqueness, and timeliness**.

## Learning Objectives

After this lesson, learners will be able to:

1. Structure profiling results into an **exploratory report** specifying scope, inputs, methods, denominators, and measurement limits.
2. Present metrics on structure, missingness, distributions, outliers, keys, timing, and per-segment shifts without over-extrapolating.
3. Distinguish **observations**, **root-cause hypotheses**, **confirmed issues**, and **recommended actions**.
4. Prioritize verification by business impact, exposure, urgency, and evidence confidence.
5. Use SQL/Java to generate reproducible evidence, assign owners, and plan follow-up verification steps.

## 1. How Does an Exploratory Report Differ from Profiling Query Output?

A SQL result table gives counts, rates, or distributions. An **exploratory report** adds context so decision-makers know what those numbers mean and how to act.

| Component | Standalone profiling output | Actionable exploratory report |
| --- | --- | --- |
| Figures | "55 rows have duplicate IDs." | "Out of 10,000 ingestions, 55 rows are excess for valid event keys; compare payloads to separate retries from ID collisions." |
| Scope | Table name. | Source, time window, record types, grain, keys, filters, cutoff time, and unobserved portions. |
| Interpretation | "4.2% arrived late." | "420/9,960 records with usable timestamps arrived after 5 minutes; the 5-minute threshold is currently proposed and needs business sign-off." |
| Evidence | One result screenshot. | Queries, rule versions, run ID, redacted sample records, execution timestamp. |
| Decisions | None yet. | Verification backlog, priority, owners, confirmation criteria, and due dates. |

A report should concisely answer four questions:

- **What did we look at?** Dataset, scope, and intended use.
- **What did we see?** Metrics and signals, with denominators and formulas.
- **What do we still not know?** Business exceptions, reference-source quality, unobserved scope, plausible causes.
- **What must we verify first?** High-risk issues and concrete verification actions.

### An Exploratory Report Is Not a Data Quality Certification

A column with 100% non-null values can still hold wrong customer IDs; a schema-compliant row can record the wrong amount; a table without duplicate keys can still be missing thousands of unsent events. Therefore **never declare all six quality dimensions passed** from a handful of format or statistical checks.

## 2. Locking Scope and Measurement Definitions Before Writing

Suppose an e-commerce platform stores order events in **raw_order_events**. Sources may resend an event on retry; hence **each row in the raw table is one physical ingestion**, while a logical event is identified by **(tenant_id, source_system, event_id)** per source contract.

Example columns:

| Field | Meaning |
| --- | --- |
| **tenant_id**, **source_system** | Identity namespaces; the same event ID in another tenant or source may be a different event. |
| **event_id** | Source-issued ID identifying a logical event; blank IDs cannot be used for deduplication. |
| **order_id**, **customer_id** | Related entities; requiredness depends on event type and guest-checkout rules. |
| **event_type**, **status** | Business type and status; used for segmentation and exception rules. |
| **total_amount**, **currency** | Amount and currency; how refunds are represented must be confirmed. |
| **event_at** | Event occurrence timestamp declared by the source. |
| **ingested_at** | Timestamp assigned by the ingestion system. |

In this example, **ingested_at is non-NULL per the ingestion-layer contract**. If this guarantee is not enforced in practice, inspect logs or pre-filter raw landing tables; rows lacking ingestion timestamps can vanish from time-scoped queries.

**Illustrative scope:** all ingestions with **ingested_at from 2026-11-01 00:00 (UTC+07), inclusive, to before 2026-11-02 00:00 (UTC+07)**. This measures *daily received traffic*, not all business events *occurring that day*. Late events from the previous day still appear in this set.

**Logical key:** (tenant_id, source_system, event_id). **Intended use:** near-real-time anomaly detection and order data support. The 5-minute latency threshold, VND/USD currency list, and thresholds in this lesson are **training assumptions** requiring business-owner confirmation before acting as pass/fail gates.

### Metadata Required at the Top of the Report

| Metadata field | Illustrative value |
| --- | --- |
| Dataset and data layer | raw_order_events, raw ingestion layer |
| Grain | One row per event ingestion attempt |
| Logical key to verify | tenant_id + source_system + event_id |
| Observation period | [2026-11-01 00:00, 2026-11-02 00:00), UTC+07, by ingested_at |
| Cutoff / source version | Snapshot at execution time; record run ID and query version |
| Target consumers | Fraud team, data operations, business analytics |
| Known exceptions | Refund events and guest checkouts may have distinct rules |
| Uncovered scope | Events never sent to ingestion; amount accuracy vs. general ledger |

When comparing two periods, keep **counting units, filters, cutoffs, keys, and rule versions** consistent or document changes explicitly. A metric "improving" after dropping a noisy source from the denominator does not prove the pipeline improved.

## 3. Observation Groups to Include in an Exploratory Report

Organize the report around data quality questions; a single metric can inform multiple dimensions without replacing targeted checks.

| Observation group | Measurements or signals | Related dimensions | Limitations to state |
| --- | --- | --- | --- |
| **Structure and field coverage** | Column count, data types, schema changes, NULL/empty rates. | Completeness, validity. | Present values are not guaranteed accurate. |
| **Value domains and distributions** | Top values, out-of-catalog values, min/max, percentiles, zeros/negatives. | Validity; accuracy hints. | Business exceptions may be valid; never auto-equate outliers with errors. |
| **Keys and duplicates** | Missing key components; excess receipts per event key; payload collisions. | Completeness, uniqueness, consistency. | Valid retries and ID collisions must be distinguished. |
| **Cross-column / cross-table relations** | Status incompatible with event type; missing parent order reference. | Consistency. | Requires state-transition rules and sync-lag context. |
| **Source reconciliation** | Monetary, status, event-count, or order-count discrepancies. | Accuracy, record completeness. | Requires authoritative source, matching scope and as-of. |
| **Timing and operations** | Missing/reversed timestamps; lag, p95/p99, hourly receipts. | Timeliness. | Ingestion lag may differ from consumer-readiness lag. |
| **Segmented shifts** | Defects by tenant, source, event type, region, hour. | All. | Normal business shifts can alter distributions. |

### 3.1. Separate Missing, Invalid, and Not-Applicable Values

Never merge **NULL**, empty strings, whitespace-only strings, **UNKNOWN** codes, and not-applicable fields into one category without stating the rule.

For example, **customer_id** may be required for logged-in orders yet optional for guest orders. Missingness across *all events* aids exploration; the **completeness rule violation rate** must be computed after filtering strictly to the required group.

Similarly, **total_amount < 0** is a signal to slice by **event_type**. If the source models refunds as negative numbers, counting `< 0` alone cannot establish a validity error.

### 3.2. Distinguish Skewed Distributions from Bad Data

If p99 amount triples or POS event volume plunges relative to prior days, that is an **investigation signal**. It could reflect mapping bugs, lost data, sales promotions, or seasonality.

Before adding such a finding to the report, state at minimum:

1. Comparison distribution or baseline: same hour, same weekday, same segment, same formula.
2. Denominator size, outliers, source/schema changes, and timestamp quality.
3. One or more hypotheses and **tests that distinguish them**.

Quantiles like p95/p99 complement averages for latency; **never infer SLA compliance from p95 alone**. For instance, "99% of events arrive within 5 minutes" must measure the actual fraction arriving within 5 minutes across a well-defined eligible set.

## 4. Numerical Example of an Exploratory Report

Suppose after validating query correctness, the team observes **10,000 ingestions** in the window. Figures below are **independent illustrative metrics**: one row can contribute to multiple rows in the table, so never sum violation counts to deduce total distinct defective rows.

| Observation | Count | Rate and denominator | Initial interpretation |
| --- | ---: | --- | --- |
| Missing at least one event-key component | 20 | 20/10,000 = **0.20%** | Cannot reliably identify logical event; check which component is missing. |
| Missing customer_id | 160 | 160/10,000 = **1.60%** | Completeness signal; valid guest checkouts not yet excluded. |
| Currency outside VND/USD or NULL | 70 | 70/10,000 = **0.70%** | Validity suspect; source currency catalog needs verification. |
| Excess rows for valid event keys | 55 | 55/10,000 = **0.55%** | Possibly retries; payload equality not yet verified. |
| Missing or reversed timestamps | 40 | 40/10,000 = **0.40%** | Cannot reliably evaluate latency for these 40 rows. |
| Arrived after 5 minutes on valid timestamps | 420 | 420/9,960 ≈ **4.22%** | Need to confirm actual SLA and measurement endpoint. |
| Negative total_amount | 35 | 35/10,000 = **0.35%** | Verify whether refunds or adjustments. |

Context explaining the table: **9,960** rows have valid ordered **event_at** and **ingested_at**; the other 40 are ineligible for lag calculation. The **55 excess rows** are counted after excluding rows missing key components from grouping; they are not 55 duplicate orders. These figures have not yet reconciled the source system, confirmed root causes, or accounted for expected source events that never arrived.

### 4.1. Sample Executive Summary

> Across 10,000 event ingestions, the highest-priority signal is **420/9,960 events arriving past the assumed 5-minute mark**, as this can impair real-time fraud decisions at transaction time. Second is **55 excess ingestions per event key**, since downstream pipelines may double-process without idempotency. Measurements remain preliminary: confirm SLAs, inspect retry logs, compare payloads, and reconcile against source-published event counts before establishing confirmed defect levels.

A strong executive summary highlights **meaning and verifiable actions**, while detailed sections retain denominators, queries, distributions, and caveats.

## 5. SQL Practice for Reproducible Evidence

Assume PostgreSQL has **raw_order_events** with columns:

~~~text
tenant_id       TEXT
source_system   TEXT
event_id        TEXT
order_id        TEXT
customer_id     TEXT
event_type      TEXT
status          TEXT
total_amount    NUMERIC(14,2)
currency        TEXT
event_at        TIMESTAMPTZ
ingested_at     TIMESTAMPTZ NOT NULL
~~~

### 5.1. Measuring Across All Ingestions in the Load Window

~~~sql
WITH scoped AS (
    SELECT *
    FROM raw_order_events
    WHERE ingested_at >= TIMESTAMPTZ '2026-11-01 00:00:00+07'
      AND ingested_at <  TIMESTAMPTZ '2026-11-02 00:00:00+07'
), profile AS (
    SELECT
        COUNT(*) AS received_rows,
        COUNT(*) FILTER (
            WHERE tenant_id IS NULL OR BTRIM(tenant_id) = ''
               OR source_system IS NULL OR BTRIM(source_system) = ''
               OR event_id IS NULL OR BTRIM(event_id) = ''
        ) AS missing_event_key_rows,
        COUNT(*) FILTER (
            WHERE customer_id IS NULL OR BTRIM(customer_id) = ''
        ) AS missing_customer_rows,
        COUNT(*) FILTER (
            WHERE currency IS NULL
               OR currency NOT IN ('VND', 'USD')
        ) AS unexpected_currency_rows,
        COUNT(*) FILTER (WHERE total_amount < 0)
            AS negative_amount_rows,
        COUNT(*) FILTER (
            WHERE event_at IS NULL OR ingested_at < event_at
        ) AS invalid_clock_rows,
        COUNT(*) FILTER (
            WHERE event_at IS NOT NULL AND ingested_at >= event_at
        ) AS valid_clock_rows,
        COUNT(*) FILTER (
            WHERE event_at IS NOT NULL
              AND ingested_at >= event_at
              AND ingested_at > event_at + INTERVAL '5 minutes'
        ) AS late_5min_rows
    FROM scoped
), repeats AS (
    SELECT COALESCE(SUM(copies - 1), 0) AS extra_event_copies
    FROM (
        SELECT COUNT(*) AS copies
        FROM scoped
        WHERE tenant_id IS NOT NULL AND BTRIM(tenant_id) <> ''
          AND source_system IS NOT NULL AND BTRIM(source_system) <> ''
          AND event_id IS NOT NULL AND BTRIM(event_id) <> ''
        GROUP BY tenant_id, source_system, event_id
        HAVING COUNT(*) > 1
    ) repeated_keys
)
SELECT
    p.received_rows,
    p.missing_event_key_rows,
    p.missing_customer_rows,
    p.unexpected_currency_rows,
    p.negative_amount_rows,
    p.invalid_clock_rows,
    p.valid_clock_rows,
    p.late_5min_rows,
    r.extra_event_copies,
    ROUND(100.0 * p.late_5min_rows
          / NULLIF(p.valid_clock_rows, 0), 2) AS late_5min_pct,
    ROUND(100.0 * r.extra_event_copies
          / NULLIF(p.received_rows, 0), 2) AS extra_event_copies_pct
FROM profile p
CROSS JOIN repeats r;
~~~

**How to interpret:**

- **received_rows** is physical ingestion count, including retries. This denominator differs from **logical events** after key verification and deduplication.
- **missing_event_key_rows** counts rows missing any component of the three-part key; use `received_rows` as the denominator and do not call it a "lost events" rate.
- **extra_event_copies** is excess receipts after keeping one per valid event key. These are **duplicate candidates**, because identical IDs with different payloads signal an ID collision needing investigation.
- **invalid_clock_rows** counts missing `event_at` or `event_at` after `ingested_at`; check clock skew, source time, and data bugs. **valid_clock_rows** is the latency denominator, excluding the 40 bad-timestamp rows in our example.
- **late_5min_pct** is the share arriving **past the assumed 5-minute threshold** within measurable rows; exactly 5 minutes passes. It does not prove an actual SLA breach until fraud-engine readiness boundaries are finalized.
- When zero rows qualify, `NULL` from **NULLIF** means **not computable**; never replace with 0% or 100% silently.
- This single-table query cannot assess monetary **accuracy** or record **completeness** for events that never arrived; reconcile against authoritative sources and delivery manifests.

### 5.2. Segmenting to Find Where Errors Concentrate

System-wide averages can hide one failing source or hour. Report by source, tenant, event type, or ingestion hour to see **blast radius** and when anomalies started.

~~~sql
WITH scoped AS (
    SELECT *
    FROM raw_order_events
    WHERE ingested_at >= TIMESTAMPTZ '2026-11-01 00:00:00+07'
      AND ingested_at <  TIMESTAMPTZ '2026-11-02 00:00:00+07'
)
SELECT
    source_system,
    DATE_TRUNC('hour',
        ingested_at AT TIME ZONE 'Asia/Ho_Chi_Minh'
    ) AS ingest_hour_vn,
    COUNT(*) AS received_rows,
    COUNT(*) FILTER (
        WHERE event_at IS NULL OR ingested_at < event_at
    ) AS invalid_clock_rows,
    COUNT(*) FILTER (
        WHERE event_at IS NOT NULL AND ingested_at >= event_at
    ) AS valid_clock_rows,
    COUNT(*) FILTER (
        WHERE event_at IS NOT NULL AND ingested_at >= event_at
          AND ingested_at > event_at + INTERVAL '5 minutes'
    ) AS late_5min_rows,
    ROUND(
        (
            PERCENTILE_CONT(0.95) WITHIN GROUP (
                ORDER BY EXTRACT(EPOCH FROM (
                    ingested_at - event_at
                ))::double precision
            ) FILTER (
                WHERE event_at IS NOT NULL AND ingested_at >= event_at
            )
        )::numeric, 1
    ) AS lag_p95_seconds
FROM scoped
GROUP BY source_system,
         DATE_TRUNC('hour',
             ingested_at AT TIME ZONE 'Asia/Ho_Chi_Minh'
         )
ORDER BY ingest_hour_vn, source_system;
~~~

**Reading note:** a source with very few rows can show huge defect percentages from small-sample noise. Inspect both **counts** and **rates**, not percentages alone. Measure p95 over valid-timestamp rows; 95% fall at or below the quantile under the chosen estimator. For hourly windows with very few events, p95 is too unstable to declare quality degradation automatically.

If a latency spike concentrates in 09:00–10:00 on POS, record that as a **scoped observation**, then inspect batch schedules, queue lag, retries, network events, or app deployments in that hour. Never infer root cause from a chart alone.

### 5.3. Detecting Identical IDs with Conflicting Payloads

To separate identical retries from ID reuse risks, count **business payload variants** per event key group:

~~~sql
WITH scoped AS (
    SELECT *
    FROM raw_order_events
    WHERE ingested_at >= TIMESTAMPTZ '2026-11-01 00:00:00+07'
      AND ingested_at <  TIMESTAMPTZ '2026-11-02 00:00:00+07'
)
SELECT
    tenant_id, source_system, event_id,
    COUNT(*) AS received_copies,
    COUNT(DISTINCT (
        order_id, customer_id, event_type,
        status, total_amount, currency, event_at
    )) AS payload_variants
FROM scoped
WHERE tenant_id IS NOT NULL AND BTRIM(tenant_id) <> ''
  AND source_system IS NOT NULL AND BTRIM(source_system) <> ''
  AND event_id IS NOT NULL AND BTRIM(event_id) <> ''
GROUP BY tenant_id, source_system, event_id
HAVING COUNT(*) > 1
ORDER BY payload_variants DESC, received_copies DESC;
~~~

Groups with **payload_variants = 1** are likely identical retries; **payload_variants > 1** indicates a conflict requiring source reconciliation. This query checks an illustrative field list; if real payloads carry more critical attributes, include them before concluding two messages are identical. **Never auto-delete conflicting groups just to lower duplicate rates.**

### 5.4. Adding Java Signal Tagging at Ingestion

SQL profiles datasets in bulk; Java can attach **signal codes** per event so operations can accumulate ongoing evidence. The **Java 17+** snippet below separates signals from confirmed rules:

~~~java
import java.math.BigDecimal;
import java.time.Duration;
import java.time.Instant;
import java.util.ArrayList;
import java.util.List;
import java.util.Set;

record ReceivedEvent(
        String eventId, String currency, BigDecimal totalAmount,
        Instant eventAt, Instant ingestedAt) {}

record Finding(String ruleId, String kind) {}

class ProfilingSignals {
    static List<Finding> inspect(ReceivedEvent e) {
        List<Finding> findings = new ArrayList<>();

        if (e.eventId() == null || e.eventId().isBlank()) {
            findings.add(new Finding(
                    "COM-EVENT-KEY-01", "MISSING_EVENT_ID"));
        }
        if (e.currency() == null
                || !Set.of("VND", "USD").contains(e.currency())) {
            findings.add(new Finding(
                    "PROFILE-CURRENCY-01", "UNEXPECTED_CURRENCY"));
        }
        if (e.totalAmount() != null
                && e.totalAmount().signum() < 0) {
            findings.add(new Finding(
                    "PROFILE-AMOUNT-01", "NEGATIVE_AMOUNT_CANDIDATE"));
        }
        if (e.eventAt() == null || e.ingestedAt() == null) {
            findings.add(new Finding(
                    "PROFILE-CLOCK-01", "MISSING_TIMESTAMP"));
        } else {
            Duration lag = Duration.between(e.eventAt(), e.ingestedAt());
            if (lag.isNegative()) {
                findings.add(new Finding(
                        "PROFILE-CLOCK-01", "REVERSED_TIMESTAMP"));
            } else if (lag.compareTo(Duration.ofMinutes(5)) > 0) {
                findings.add(new Finding(
                        "PROFILE-LAG-01", "LAG_OVER_PROPOSED_LIMIT"));
            }
        }
        return findings;
    }
}
~~~

These are **signals for aggregation and verification**, not a complete control engine: the method does not detect cross-row duplicates, check tenant/source key components, or know whether amounts are factually accurate. Production implementations should segment by `event_type`, enforce schema contracts, use approved thresholds and rule versions, and store error codes, sources, and protected record references.

## 6. Classifying Findings Before Prioritizing

Core principle: **never write speculation into the observed-results column**.

| Information type | Accurate phrasing | Avoid writing |
| --- | --- | --- |
| **Observed fact** | "In this window, 55 excess receipts occurred for valid event keys." | "55 transactions double-counted revenue." |
| **Hypothesis** | "Source may be retrying after timeouts." | "Timeouts caused this." |
| **Evidence limitation** | "Payloads not yet compared; source-published event count not yet reconciled." | "All duplicate events are identical." |
| **Next verification** | "Compare payloads per event ID and inspect retry logs by source/hour." | "Delete all duplicate event IDs." |
| **Confirmed issue** | "Reconciled with source: two distinct payloads share an event ID, violating the ID contract." | "Duplicate ID is a bug" before an identity contract exists. |

Each **finding** in the report should include at least: issue ID, description, dataset, period, grain, key, rule/query, count, denominator, evidence confidence, potential impact, sample/trace links, open questions, and verification owner.

Be especially cautious on three dimensions:

- **Accuracy:** unusual amount distributions do not prove wrong amounts; reconcile with payment/ledger systems at matching transaction, refund state, and cutoff.
- **Consistency:** order status differing from payment status may reflect permitted sync lag; confirm defects only after checking state-transition rules and contract lag bounds.
- **Record completeness:** missing events cannot be determined solely by counting arrived records. Use source manifests, committed sequence ranges, or expected event inventories.

## 7. Risk-Based Prioritization of Verification Tasks

Never prioritize solely by **number of anomalous rows**. A rare bug that triggers double charges may outrank an optional column missing in thousands of rows. Rankings must be **explainable**; scores merely align work order.

### 7.1. Illustrative Scoring Framework

Score three criteria on a **1–5** scale:

| Criterion | Score 1 | Score 3 | Score 5 |
| --- | --- | --- | --- |
| **Business impact (I)** | Mostly affects secondary reports. | Disrupts operations or corrupts frequently used reports. | Can cause wrong transaction decisions, financial loss, or major incidents. |
| **Exposure (E)** | Very few entities or rarely used flows. | Many transactions in a major source/segment. | Widespread or impacts critical large-scale processes. |
| **Urgency (U)** | Can be checked in a planned sprint. | Must verify within days to prevent spreading impact. | Must verify immediately before imminent decisions or actions. |

Reference score: **Priority Score = I × E × U**. Illustrative internal tiers: **P1 for ≥60**, **P2 for 30–59**, **P3 for <30**. For severe safety, fraud, financial, or compliance risks, owners may **escalate to P0** regardless of score. This is an **exercise organization scheme**, not an international standard or quantitative probability model.

**Evidence confidence must be recorded separately**, e.g., low/medium/high. An unconfirmed hypothesis with massive impact still merits rapid investigation; low confidence does not mean low priority.

### 7.2. Prioritization Table from Our Example

| Rank | Finding to verify | I × E × U | Score / tier | Evidence strength | Next verification step |
| --- | --- | --- | --- | --- | --- |
| 1 | **420 events arriving after 5 minutes** out of 9,960 measurable rows. | 5 × 4 × 4 | **80 / P1** | High on counts; SLA unapproved. | Confirm data-readiness deadline, SLA, lag by source/hour, queue logs. |
| 2 | **55 excess ingestions** per event key. | 5 × 3 × 5 | **75 / P1** | High on counts; low on cause. | Compare payloads, check retry logs and downstream idempotency impact. |
| 3 | **20 rows missing event key**. | 5 × 2 × 4 | **40 / P2** | High on detection. | Identify missing component, origin source, reconciliation and quarantine options. |
| 4 | **70 rows with currency outside assumed catalog**. | 4 × 3 × 3 | **36 / P2** | Medium; domain not locked. | Verify currency catalogs per source and business transaction type. |
| 5 | **35 rows with negative total_amount**. | 4 × 2 × 3 | **24 / P3** | High on signal; low on confirmed defect. | Group by refund/adjustment, reconcile amount contract. |
| 6 | **160 rows missing customer_id**. | 3 × 3 × 2 | **18 / P3** | High on missingness; exceptions unclear. | Identify segments requiring customer ID, slice by `event_type`. |

The **I, E, U** ratings here are training assumptions for practicing prioritization, **not derived automatically from percentages**. Exposure also depends on consumers and blast radius. Once business owners confirm all 55 retries were handled idempotently without affecting final data, re-evaluate the impact score.

### 7.3. Turning Priorities into Concrete Verification Questions

Every priority item needs **exit criteria** and **next steps** rather than a vague "investigate root cause."

| ID | What must be proven | Evidence to collect | Collaborators | Expected conclusion / output |
| --- | --- | --- | --- | --- |
| DQ-PRF-001 | Does lag > 5 min violate fraud-prevention goals? | Approved SLA, `event_at`, engine-readiness time, queue and source logs. | Fraud Owner + Data Engineer | Confirmed violations at the **right measurement point**; alerting/optimization plan. |
| DQ-PRF-002 | Are duplicate keys safe retries or payload conflicts? | Payloads per event ID, retry logs, downstream logs, idempotency enforcement. | Data Engineer + source team | Classified replay vs. conflict; impact count, blocking/quarantine points. |
| DQ-PRF-003 | How does missing event ID break traceability? | Redacted sample records, schema mapping, ID generation flow, failure logs. | Data Owner + Ingestion Engineer | Defined mandatory rule and upstream source fix. |
| DQ-PRF-004 | Which currencies are truly supported? | Source catalog, per-`event_type` rules, conversion rules, schema version. | Finance Owner + Data Analyst | Approved allowed-value list, confirmed defect rate. |

For confirmed defects, open remediation work and define **post-fix monitoring thresholds**. For refuted signals, document reasons and evidence and refine profiling rules to cut false positives—never erase them silently from history.

## 8. Structure of the Deliverable Report

A clear report can follow seven ordered sections:

1. **Executive summary:** key findings, risks, pending decisions, and top-priority actions.
2. **Scope and intended use:** dataset, source, grain, keys, period, cutoff, filters, exclusions.
3. **Methodology and coverage:** SQL/Java versions, full scan vs. sample, row counts, rules with and without authoritative verification.
4. **Metrics and segmentation tables:** counts, numerators/denominators, rates, quantiles, baselines, notable segments, trend charts where useful.
5. **Findings catalog:** evidence, hypotheses, limitations, impact, and verification state per issue.
6. **Priorities and verification plan:** prioritization scores or rules, owners, required evidence, deadlines, and exit criteria.
7. **Reproducibility appendix:** run ID, rule definitions, queries, document hash/version, redacted samples, reference sources.

### Reusable Single-Finding Template

~~~text
Issue ID:       DQ-PRF-002
Dataset:        raw_order_events
Grain:          One physical ingestion attempt
Scope:          ingested_at in [2026-11-01, 2026-11-02), UTC+07
Business key:   (tenant_id, source_system, event_id)
Rule/SQL:       PROFILE-EVENT-REPEAT-01 / query version 1
Observation:    55 excess receipts / 10,000 ingestions = 0.55%
Status:         NEEDS_VALIDATION
Hypothesis:     Retries after timeout; payloads not yet compared
Business risk:  Potential duplicate processing if downstream lacks idempotency
Evidence:       run_id, key groups, retry logs, redacted samples
Priority:       P1 (example), confidence: medium
Owner:          Data Engineering
Next action:    Compare payloads, check idempotency, verify impact
Exit criteria:  Classify replay vs. conflict groups; confirm conclusion and handling
~~~

If reports run periodically, also track **evaluated data volume**. For example, an error rate falling from 3% to 0.1% alongside a 90% traffic drop may mean data was dropped or filtered out rather than quality genuinely improving.

### Visual Presentation

For multi-dimensional data, reports can combine per-source rate tables, timelines, and lag distributions. Always show **period and denominator** beside visuals; explicitly note whether rows lacking valid timestamps were excluded from quantiles.

~~~mermaid
flowchart TD
    A[Lock purpose, scope, and grain] --> B[Profile and segment]
    B --> C[Summarize observations + denominators + evidence]
    C --> D[Separate signals from confirmed issues]
    D --> E[Assess impact, exposure, urgency]
    E --> F[Prioritized verification list]
    F --> G[Reconcile source, logs, and business rules]
    G --> H{Sufficient evidence?}
    H -->|Defect confirmed| I[Fix source / quarantine / alert / monitor]
    H -->|Valid exception| J[Update rules and record decision]
    H -->|Unclear| G
    I --> K[Re-measure under stable definitions]
    J --> K
~~~

## 9. Common Mistakes in Discovery and Prioritization

| Mistake | Why it is dangerous | Fix |
| --- | --- | --- |
| Summing all rule-violation counts into "total errors." | One row can break multiple rules; logical keys and grains differ. | Report per-rule rates and compute distinct affected rows separately if needed. |
| Using received rows as denominator for "complete delivery." | Misses data that was never sent. | Reconcile against source manifests, ID/sequence ranges, or declared source counts. |
| Calling every negative number or outlier an error. | Refunds and real business shifts can be valid. | Segment by transaction type; verify with Data Owner. |
| Checking duplicates on `order_id` in every table. | One order can legitimately have multiple line items/events/versions. | Lock grain and keys separately for snapshots, events, and history. |
| Computing late rates over all rows when timestamps are missing. | Skewed metrics or hidden timestamp defects. | Report invalid timestamps separately; compute lag rate over measurable rows. |
| Showing only one system-wide average. | Small, high-risk sources get masked. | Slice by tenant, source, hour, and use case. |
| Equating confidence with risk. | High-impact issues with sparse evidence get pushed down. | Track confidence separately; prioritize verification by impact/urgency. |
| Treating illustrative thresholds as approved standards. | Misreports errors and creates alert noise. | Mark status as PROPOSED/APPROVED and record approver. |
| Auto-deleting "duplicate" rows before checking payloads. | May discard conflicting events and destroy evidence. | Keep raw data, classify replay vs. conflict, quarantine until resolved. |
| Reporting without owners or exit criteria. | Findings linger indefinitely with no closure criteria. | Assign owner, verification step, due date, and exit criteria. |

## 10. Practice Exercise

Another stream has **5,000 ingestions** in the period. Hypothetical profiling results:

- **12 rows** miss at least one event-key component.
- **45 excess ingestions** occur for valid event keys.
- **50 rows** have missing or reversed timestamps.
- Among **4,950 rows with valid timestamps**, **200 rows** arrive past the proposed 5-minute threshold.
- **25 rows** have negative amounts; all carry **event_type = REFUND**, though the amount representation contract is unverified.
- Users report orders appearing slowly on screen; it is unknown whether the UI reads the stream currently being profiled.

**Tasks:**

1. Compute missing event-key rate, excess receipt rate, and post-5-minute arrival rate using **appropriate denominators**.
2. Write two **objective observation** sentences and two **testable hypothesis** sentences without mixing them.
3. Explain why you cannot yet conclude that the 25 negative amounts are errors or that this stream caused the slow UI updates.
4. Pick two findings to verify first if the stream powers fraud alerts, stating impact, required evidence, owner, and exit criteria. You may use I × E × U, but explain your scores.
5. List three pieces of information required to move this report from "preliminary" to an acceptable quality verdict.

### Suggested Answers

1. Missing key = **12/5,000 = 0.24%**; excess receipts = **45/5,000 = 0.90%**; arrivals after 5 minutes on valid timestamps = **200/4,950 ≈ 4.04%**. Also report **50/5,000 = 1.00%** unusable timestamps so anomalies are not hidden.
2. Observations: "There are 45 excess ingestions for valid event keys," "200/4,950 measurable rows arrived after 5 minutes." Hypotheses: "The source may be retrying after timeouts," "Processing queues may be adding latency." Verify causes via logs and reconciliation.
3. Negatives may validly represent refunds; check the source contract and reconcile. The UI may read a different service, cache, or pipeline; trace the **data lineage** and timestamps before blaming this stream.
4. Prioritize **latency** and **duplicate events** if fraud detection relies on real-time freshness and logical once-only processing; suitable owners are Data Engineer / Fraud Owner. Exit criteria: confirm SLA/measurement point; prove whether replays are identical or conflicting; verify how the decision engine handles duplicates.
5. Examples: (i) approved SLA and business conditions; (ii) ID contract, refund rules, and reconciliation source; (iii) source manifest denominators, as-of time, pipeline logs, and reproducible queries/versions. Without sufficient evidence, retain **NEEDS_VALIDATION**.

## Key Takeaways

- Exploratory reports must turn profiling into **contextualized evidence, explicit limitations, and concrete actions**, not bare numbers.
- Publish **scope, grain, keys, numerators, denominators, period, method, and unobserved gaps** for every metric.
- Strictly separate **observations**, **hypotheses**, **confirmed issues**, and **decisions**; anomalies alone do not prove data is bad.
- Prioritize verification by **business impact, exposure, and urgency**; track evidence confidence separately.
- SQL supplies bulk and segmented figures; Java tags signals at ingestion; accuracy, record completeness, and consistency generally require **reference sources or business contracts**.
- A catalog with owners, evidence, rules, statuses, thresholds, and re-measurement plans enables pipeline monitoring, controlled error handling, and fit-for-purpose data quality improvement.
