# Determining Severity and Actions When Rules Fail

**Chapter:** Quality Rules  
**Module:** `DATA_QUALITY`

An order record missing a customer ID might only slow down customer support, whereas a payment record missing a transaction ID can cause misposting or duplicate monetary processing. Both records violate a data quality rule, yet **their impact and handling are not the same**. If a pipeline halts all data whenever a minor defect appears, services suffer unnecessary outages. If every defect is allowed through, bad data can propagate to reports, automated decisions, or payment systems.

In `DATA_QUALITY`, after defining rules across **completeness, validity, accuracy, consistency, uniqueness, and timeliness**, you must determine **violation severity** and the **action when a rule fails** (*failure action*). Doing so requires understanding intended use, business impact, blast radius, recoverability, how far input data can be trusted, and acceptable risk thresholds.

## Learning objectives

After this lesson, learners can:

1. Distinguish **severity**, **remediation priority**, **evaluation status (rule result)**, and **operational action**.
2. Assign severity based on impact on business decisions, blast radius, urgency, and ability to fix/recover.
3. Design action policies: logging, alerting, record quarantine, partial pipeline hold, blocking dataset publishing, or opening incidents.
4. Handle `PASS`, `FAIL`, `NOT_APPLICABLE`, `EXEMPTED`, `UNKNOWN_CONTEXT`, and **check execution errors** separately.
5. Write SQL/Java to attach violation codes, severities, and actions, and aggregate metrics by source and time.
6. Establish evidence, ownership, alert thresholds, recovery conditions, and control-effectiveness monitoring.

## 1. Severity must be determined before automated response

Consider three situations on the same sales system:

| Situation | What you need to know | Potentially suitable action |
| --- | --- | --- |
| Paid order is missing `payment_id`. | If posted to the ledger, reconciliation or duplicate processing risk arises. | **Quarantine record**, block entry into finalized ledger tables; alert payment team. |
| `customer_note` field has no value. | Is this an optional attribute? Which consumers depend on it? | If optional, **do not treat as an error**; if conditionally required, warn and backfill. |
| Anti-fraud event arrives past the committed SLA limit. | Has the transaction already occurred; can the system invoke fallback decisions? | Record **timeliness** violation, alert real-time stream, and handle via fallback design; replaying late events does not make old events on time. |

Inspecting `IS NULL`, `NOT IN`, or `COUNT(DISTINCT)` alone is insufficient to select an action. Rules must tie to **how data is consumed**, **consequences of misuse**, and **when a response is needed**.

### Four concepts not to conflate

| Concept | Question | Example |
| --- | --- | --- |
| **Rule result** | Did the record violate the defined condition? | `FAIL` due to missing order key. |
| **Severity** | If the violation affects intended use, how severe could the consequence be? | `CRITICAL` if missing key leaves payment uncontrolled. |
| **Priority** | What should be investigated/fixed first given current resources? | `P1` if the defect is actively impacting live transactions. |
| **Action** | What do the pipeline and operators do with the data/incident? | `QUARANTINE_RECORD` and notify owner. |

Severity and action are related yet **not a one-to-one mapping**. A critical defect may only require quarantining **a single record** rather than halting all clean data. Conversely, a minor per-row defect spiking across millions of rows may require holding **an entire data partition** from publishing.

## 2. Building a severity scale from business impact

There is no universal severity scale for all systems. The example below uses four levels; an organization must define and approve its own scale based on actual risk, intended use, and operational accountability.

| Illustrative level | Consequence definition | Data quality examples | Expected response |
| --- | --- | --- | --- |
| **CRITICAL** | Can cause wrong critical decisions or transactions; data cannot enter vital consumption points. | Unidentified payment key; monetary document linked to wrong transaction; consistency error risking double payout or double charge. | Quarantine/block at relevant boundary, notify responsible team, and run approved incident process. |
| **HIGH** | Materially degrades important reporting/operations, or breaches business SLAs. | Amount mismatches authoritative source; anti-fraud stream arrives beyond SLA limit. | High-priority alert, restrict related data consumption, and investigate within deadline. |
| **MEDIUM** | Degrades a recoverable feature or segment with no immediate material harm. | Missing segmentation field in internal report, limiting regional breakdown. | Log defect, alert on threshold, backfill, and track trends. |
| **LOW** | Minimal impact on primary use or non-critical attributes; fixed on schedule. | Display description fails capitalization convention, while contract permits continued use. | Monitor and fix on schedule; do not block valid records. |

**Note:** examples are illustrative only. A string format error can be `CRITICAL` if it is a transaction identifier; a tiny monetary discrepancy can be `CRITICAL` if it triggers an irreversible automated decision. Severity must rest on **usage context**, not merely field name or quality dimension.

### 2.1. Factors to weigh

1. **Consequence of bad data:** could it cause financial loss, duplicate transactions, wrong executive decisions, or customer service failure?
2. **Consumption point:** is the record in staging, an analytics table, a published report, or real-time automated decision input?
3. **Blast radius:** one record, one tenant, one source, one hour, or all period data? What downstream dependencies exist?
4. **Detectability and recoverability:** are raw payloads, identifying keys, version history, and idempotent replay available?
5. **Time urgency:** are decisions immediate or is there a buffer window for reconciliation and remediation?
6. **Certainty of evidence:** is the violation condition confirmed or only an unverified anomaly signal?

You can assign a **default severity per rule**, then **escalate** based on business-confirmed context—such as settled transactions, VIP tenants, or anti-fraud events. Lowering severity requires rationale and approval authority; never downgrade automatically simply because total error rate is low.

### 2.2. Severity differs from priority

**Severity** describes the consequence if a violation occurs. **Priority** determines remediation order and SLA based on severity, affected volume/users, ongoing status, urgency, recoverability, and business commitments.

For example, 1 payment event with a key error may be `CRITICAL` yet **successfully quarantined** awaiting investigation; a source sending 300,000 records missing a grouping field may be `MEDIUM` per row yet require high remediation priority because it renders the entire weekly report unusable.

Never infer severity solely from “error count” or “error rate.” Priority is a scheduling aid; it does not replace consequence assessment.

## 3. Check outcomes and operational failures must be classified separately

A pipeline must not collapse every situation into a single Boolean column `passed`.

| Status | Meaning | Handling action |
| --- | --- | --- |
| `PASS` | Checked and satisfied rule. | Allow to proceed per policy; store outcome metrics. |
| `FAIL` | Checked, rule applies, and violated. | Attach policy severity and action; store evidence. |
| `NOT_APPLICABLE` | Rule does not apply to this context. | Record count, continue evaluating other rules; do not count as PASS. |
| `EXEMPTED` | Violated, yet covered by a justified, approved, scoped, active waiver. | Report separately, keep evidence/risk notes, monitor expiration, proceed only within approved limits. |
| `UNKNOWN_CONTEXT` | Insufficient trusted data to determine applicability or outcome. | Alert on context error, handle per consumption safety policy, potentially quarantine. |
| `CHECK_ERROR` | Check engine failed to run, query timed out, reference source temporarily unavailable, or infra error. | Open control incident, bounded retry or hold publishing; **never treat as PASS**. |

**Bad data** (`FAIL`) and **unable to check data** (`CHECK_ERROR`) are distinct issues. For example, if connecting to the ledger fails, you cannot declare payment amounts matched; assign an **unverified** status and a retry plan.

### Choosing behavior when checks fail to execute

- **Fail-closed at high-risk boundaries:** if amounts remain unreconciled, keep unverified data out of payout-decision tables. Keep events in staging while continuing validated records.
- **Controlled continuation for low-risk uses:** temporarily display figures flagged “unverified” if business agreed, time-bounded, and posing no irreversible decisions.
- **Never lose evidence:** log why the check failed to execute, timestamp, version, scope, record count, and retry state; never flip to `PASS` on timeout.

This policy should be agreed upon by the **Data Owner and consuming-service owners**, and versioned alongside the rule.

## 4. Decision table: choosing actions by violation type and control point

A system can combine multiple actions. The names below are design examples, not a mandatory standard.

| Action | Meaning and place applied | When suitable |
| --- | --- | --- |
| `LOG_ONLY` | Record violation and metrics without altering data flow. | Low-severity defects not impacting intended use; exploratory observation phase. |
| `WARN_CONTINUE` | Pass data with quality flags, alerts, and disclosed caveats. | Temporarily tolerable defects in non-critical tasks. |
| `QUARANTINE_RECORD` | Isolate defective record keeping raw payload and reason; let clean rows continue if independent. | Missing keys, invalid amounts, conflicts unfixable automatically. |
| `HOLD_PARTITION` | Pause consumption of a source/tenant/window/batch group. | Widespread defects in a partition or cross-row dependencies. |
| `BLOCK_PUBLISH` | Prevent publishing a dataset/version to downstream consumers. | Failed reconciliation or dataset requiring period-wide consistency. |
| `RETRY_CHECK` | Retry check due to transient failure, bounded and time-tracked. | Brief reconciliation API/DB disconnect; never for inherently invalid values. |
| `ALERT_INCIDENT` | Raise alert or incident to responsible owner. | High risk, large blast radius, missing data, or SLA breach. |
| `REPROCESS_AFTER_FIX` | Re-validate, backfill, or replay after root cause is fixed. | Source data fixable, with idempotency keys and matching source contract. |

Never treat `RETRY_CHECK` as a cure for bad data: retrying the same record with an empty `order_id` will not make the key materialize. Conversely, a timeout reading a reconciliation source can recover on retry. Distinguish **intrinsic record defects**, **transient system errors**, and **late-arriving events**.

### 4.1. Principle of minimal blocking scope

If an independent record is defective, quarantining that row protects the target table while allowing clean data through. If a report requires **period-wide total amount accuracy**, missing even a fraction of data invalidates totals, requiring pausing **report publishing** even if valid rows still process into staging.

Three common control levels:

1. **Record level:** evaluate conditions, attach error codes, and quarantine individual rows.
2. **Group/batch level:** compute counts and error rates by source, tenant, and time window; decide whether to hold the group.
3. **Dataset/consumption level:** check volume reconciliation, consistency, completeness, and release criteria before pushing downstream.

High severity does not automatically mean **stop the entire pipeline**. Every action must specify the **impacted unit** and how unaffected data is protected.

### 4.2. Illustrative matrix across the six quality dimensions

| Dimension | Example rule failure | Impact to verify | Illustrative severity and action |
| --- | --- | --- | --- |
| **Completeness** | Payment record missing `order_id`. | Cannot link transaction, reconcile, or deduplicate. | `CRITICAL`; quarantine record and alert. |
| **Validity** | `currency` outside supported set for monetary math. | Risk of wrong FX conversion or calculation. | `HIGH`; quarantine affected data, verify catalog. |
| **Accuracy** | Collected amount mismatches authoritative ledger. | Revenue reports and financial decisions may be wrong. | `CRITICAL` or `HIGH` depending on consumer; block publishing affected scope, reconcile. |
| **Consistency** | Order is `PAID` while source payment confirms `FAILED` past sync window. | Wrong fulfillment or refund. | `HIGH`; hold state, investigate, reconcile with source. |
| **Uniqueness** | A single `payment_event_id` processed twice for ledger posting. | Risk of double charge or double accounting. | `CRITICAL`; block reprocessing and investigate idempotency. |
| **Timeliness** | Fraud event becomes available only after decision deadline. | Alert arrives too late to stop transaction. | `HIGH` or `CRITICAL` per consequence; alert ops, trigger fallback. |

**These levels are hypothetical examples.** Negative amounts can be completely valid for refunds; payment states may temporarily diverge within a sync window; a duplicate `event_id` does not necessarily cause duplicate posting if downstream is idempotent. Always confirm the data contract and business evidence before labeling defects.

## 5. Rule specifications must attach both severity and action

A rule registry or rule profile should include at minimum:

| Field | Example | Purpose |
| --- | --- | --- |
| `rule_id` / `version` | `KEY-PAY-001 / v1.0` | Identify logic and change history. |
| `dataset` / `grain` / `business_key` | `stg_payment_events`; one logical event; `(tenant_id, source_system, event_id)` | Measure the right unit; avoid counting retries as new transactions. |
| `purpose` / `downstream` | Reconcile payments prior to ledger posting. | Establish real risk if data is bad. |
| `applicability` / `condition` | Applies to payment events; `payment_id` required. | Define in-scope records and pass condition. |
| `default_severity` | `CRITICAL` | Impact level on rule failure. |
| `row_action` | `QUARANTINE_RECORD` | Handle violating records. |
| `aggregate_gate` | Block batch publishing until transactions are reconciled. | Protect integrity of the full dataset. |
| `threshold` / `window` | Approved error tolerance, per 15 minutes or day. | Tie outcomes to alerts/decisions; avoid arbitrary thresholds. |
| `owner` / `approver` | Data Engineering + Payment Owner. | Clear accountability for decisions and investigations. |
| `failure_evidence` / `retention` | `ingest_id`, timestamp, error code, safe raw reference. | Reproduce, reconcile, fix, and re-measure. |
| `recovery` / `expiry` | Replay after source fix, verify idempotency; resolution SLA. | Controlled defect remediation. |

### 5.1. Distinguishing per-record thresholds from aggregate blocking thresholds

**Record-level rule:** a payment event without an identifier is still `FAIL` even if it is the sole defective row out of 1 million events.

**Set-level rule:** a small error rate may be tolerated on an optional field, provided **denominator**, scope, risk segment, and window are agreed upon. For example, “max 1% missing secondary reference field” is meaningful only if consumers accept missingness there.

**All-or-nothing rule:** financial reports require total reconciliation, final states, and finalized daily source data. A batch with 99.9% valid rows is not publishable if the 0.1% failure carries material money or an entire source has not arrived.

Never use an **alert threshold** to flip individual rows from `FAIL` to `PASS`. Thresholds govern only when **group/dataset-level actions** trigger.

## 6. Running example: payment event stream

Suppose PostgreSQL has table `stg_payment_events` storing **physical ingestion receptions**:

~~~text
ingest_id BIGINT          -- technical ingestion key, non-NULL
tenant_id TEXT
source_system TEXT
event_id TEXT
order_id TEXT
event_type TEXT           -- PAYMENT_CAPTURED, REFUND, ...
paid_amount NUMERIC(14,2)
currency TEXT
event_at TIMESTAMPTZ
ingested_at TIMESTAMPTZ
~~~

In this lesson, we examine **2026-11-01 in UTC+07**, sliced by `ingested_at`. Assume `ingest_id` always exists to preserve lineage; if `ingested_at` is missing, log an error immediately at initial ingestion or in an external log source.

Trial specification:

| Rule | Applicability condition | Check | Default severity | Row action |
| --- | --- | --- | --- | --- |
| `KEY-EVENT-01` | All in-scope receptions. | `tenant_id`, `source_system`, `event_id` present. | `CRITICAL` when ledger posting needs idempotency. | `QUARANTINE_RECORD` |
| `VAL-CAPTURE-01` | `event_type = PAYMENT_CAPTURED`. | `paid_amount > 0` and `currency` in supported catalog. | `HIGH` | `QUARANTINE_RECORD` |
| `TIM-CAPTURE-01` | `event_type = PAYMENT_CAPTURED`, stream requires 2-minute handling. | `event_at` exists; `ingested_at >= event_at`; lag at most 2 minutes. | `HIGH` | `WARN_AND_ESCALATE`, plus usability review for stale data. |

**Business exception:** `REFUND` may represent negative amounts per contract, so **do not use `VAL-CAPTURE-01` to flag refunds as errors**. Define a dedicated refund rule rather than an arbitrary waiver. **Uniqueness check:** resent events must be checked on `(tenant_id, source_system, event_id)` and payload before concluding duplicate monetary processing; do not automatically count every repeated reception as a duplicate payment.

### 6.1. SQL attaching failing events to severity and action

The PostgreSQL query below outputs **only violations**; one reception can emit multiple rows if it violates multiple rules. It **does not** dispatch alerts or move data; downstream pipeline stages perform those steps upon reading the output.

~~~sql
WITH scoped AS (
    SELECT
        ingest_id,
        tenant_id, source_system, event_id, order_id,
        event_type, paid_amount, currency, event_at, ingested_at
    FROM stg_payment_events
    WHERE ingested_at >= TIMESTAMPTZ '2026-11-01 00:00:00+07'
      AND ingested_at <  TIMESTAMPTZ '2026-11-02 00:00:00+07'
), classified AS (
    SELECT
        *,
        (
            tenant_id IS NULL OR BTRIM(tenant_id) = ''
            OR source_system IS NULL OR BTRIM(source_system) = ''
            OR event_id IS NULL OR BTRIM(event_id) = ''
        ) AS bad_event_key,
        (
            event_type = 'PAYMENT_CAPTURED'
            AND (
                paid_amount IS NULL OR paid_amount <= 0
                OR currency IS NULL
                OR currency NOT IN ('VND', 'USD')
            )
        ) AS bad_capture_values,
        (
            event_type = 'PAYMENT_CAPTURED'
            AND (
                event_at IS NULL OR ingested_at < event_at
                OR ingested_at > event_at + INTERVAL '2 minutes'
            )
        ) AS bad_capture_timeliness
    FROM scoped
)
SELECT
    c.ingest_id, c.tenant_id, c.source_system, c.event_id,
    rules.rule_id,
    rules.severity,
    rules.suggested_action,
    'FAIL' AS result
FROM classified AS c
CROSS JOIN LATERAL (
    VALUES
        ('KEY-EVENT-01', 'CRITICAL', 'QUARANTINE_RECORD',
         c.bad_event_key),
        ('VAL-CAPTURE-01', 'HIGH', 'QUARANTINE_RECORD',
         c.bad_capture_values),
        ('TIM-CAPTURE-01', 'HIGH', 'WARN_AND_ESCALATE',
         c.bad_capture_timeliness)
) AS rules(rule_id, severity, suggested_action, violated)
WHERE rules.violated IS TRUE
ORDER BY c.ingest_id, rules.rule_id;
~~~

**Assumptions and limitations:**

- `bad_capture_values` and `bad_capture_timeliness` are meaningful only for `PAYMENT_CAPTURED`. If `event_type` is NULL or out of domain, use a **dedicated event-type validity rule**; unknown context must not be treated as PASS.
- The query scopes by `ingested_at`; receptions missing `ingested_at` **are outside this observed set**. Prior checks/source reconciliation are needed to avoid blind spots.
- The timing rule measures **ingestion lag**, not necessarily readiness for anti-fraud decisions. If an SLA requires `ready_at`, measure that exact column and define a policy for unready data.
- The query does not yet measure accuracy against the ledger, **idempotency**, or multi-row duplicates; add reconciliation and business-key checks in separate stages.
- Severity and action in `VALUES` are **learning configuration only**. Production systems should use a versioned, approved rule registry.

### 6.2. Aggregating failures by group and assessing batch hold criteria

Suppose the system stores every evaluation outcome in `dq_rule_results`:

~~~text
run_id TEXT
ingest_id BIGINT
source_system TEXT
rule_id TEXT
severity TEXT
result TEXT
action TEXT
assessed_at TIMESTAMPTZ
~~~

To determine **which source needs priority**, join failure results with input counts for the same period. The query below assumes failures were written to `dq_rule_results` for `run_id = 'dq-run-20261101'` with each `(run_id, ingest_id, rule_id)` occurring at most once:

~~~sql
WITH source_volume AS (
    SELECT
        COALESCE(NULLIF(BTRIM(source_system), ''),
                 '__UNKNOWN_SOURCE__') AS source_group,
        COUNT(*) AS input_rows
    FROM stg_payment_events
    WHERE ingested_at >= TIMESTAMPTZ '2026-11-01 00:00:00+07'
      AND ingested_at <  TIMESTAMPTZ '2026-11-02 00:00:00+07'
    GROUP BY COALESCE(NULLIF(BTRIM(source_system), ''),
                      '__UNKNOWN_SOURCE__')
), errors_by_source AS (
    SELECT
        COALESCE(NULLIF(BTRIM(source_system), ''),
                 '__UNKNOWN_SOURCE__') AS source_group,
        COUNT(DISTINCT ingest_id) AS affected_input_rows,
        COUNT(*) AS failed_checks,
        COUNT(*) FILTER (
            WHERE severity = 'CRITICAL'
        ) AS critical_checks
    FROM dq_rule_results
    WHERE run_id = 'dq-run-20261101'
      AND result = 'FAIL'
    GROUP BY COALESCE(NULLIF(BTRIM(source_system), ''),
                      '__UNKNOWN_SOURCE__')
)
SELECT
    v.source_group, v.input_rows,
    COALESCE(e.affected_input_rows, 0) AS affected_input_rows,
    COALESCE(e.failed_checks, 0) AS failed_checks,
    COALESCE(e.critical_checks, 0) AS critical_checks,
    ROUND(
        100.0 * COALESCE(e.affected_input_rows, 0)
        / NULLIF(v.input_rows, 0), 2
    ) AS affected_rows_pct
FROM source_volume AS v
LEFT JOIN errors_by_source AS e
    ON e.source_group = v.source_group
ORDER BY affected_rows_pct DESC, v.input_rows DESC;
~~~

**`failed_checks` differs from `affected_input_rows`:** one row can violate multiple rules. The denominator must be **the exact set evaluated in that run**; when exclusions, other batches, or check execution failures exist, never compute rates against a broader source table. `source_volume` works here only when input and run share the exact same scope. If analyzing by **logical event**, verify keys and deduplicate first, updating denominators accordingly.

Per-source rates surface localized defects. For example, a POS source with 20/100 defective records (20%) may warrant higher priority than a 0.5% system-wide rate, especially when serving live counter transactions. Looking solely at global averages can mask a small yet high-risk source.

## 7. Java: separating violation detection from routing decisions

Java can enforce quality rules **at ingestion time**. Design should separate:

- **Violation detection:** emits rule codes, severities, and traceable details.
- **Response policy:** decides where the record routes and whom to notify, based on simultaneous defects and usage context.

Java 17+ example:

~~~java
import java.math.BigDecimal;
import java.time.Duration;
import java.time.Instant;
import java.util.ArrayList;
import java.util.List;
import java.util.Set;

enum Severity { CRITICAL, HIGH, MEDIUM, LOW }
enum Route { ACCEPT, WARN_AND_ACCEPT, QUARANTINE }

record PaymentEvent(
        String eventId, String orderId, String eventType,
        BigDecimal paidAmount, String currency,
        Instant eventAt, Instant ingestedAt) {}

record Violation(String ruleId, Severity severity, String reason) {}
record Decision(Route route, List<Violation> violations) {}

final class PaymentQualityPolicy {
    private static boolean blank(String value) {
        return value == null || value.isBlank();
    }

    static Decision evaluate(PaymentEvent e) {
        List<Violation> errors = new ArrayList<>();
        if (e == null) {
            errors.add(new Violation(
                    "INPUT-STRUCTURE-01", Severity.CRITICAL,
                    "Missing event object"));
            return new Decision(Route.QUARANTINE, List.copyOf(errors));
        }

        if (blank(e.eventId()) || blank(e.orderId())) {
            errors.add(new Violation(
                    "KEY-PAY-01", Severity.CRITICAL,
                    "Missing event or order identifier"));
        }

        if (blank(e.eventType())
                || !Set.of("PAYMENT_CAPTURED", "REFUND")
                       .contains(e.eventType())) {
            errors.add(new Violation(
                    "VAL-EVENT-TYPE-01", Severity.HIGH,
                    "Unknown event type"));
        } else if ("PAYMENT_CAPTURED".equals(e.eventType())) {
            if (e.paidAmount() == null
                    || e.paidAmount().signum() <= 0
                    || e.currency() == null
                    || !Set.of("VND", "USD").contains(e.currency())) {
                errors.add(new Violation(
                        "VAL-CAPTURE-01", Severity.HIGH,
                        "Invalid captured amount or currency"));
            }
            if (e.eventAt() == null || e.ingestedAt() == null) {
                errors.add(new Violation(
                        "TIM-CAPTURE-01", Severity.HIGH,
                        "Missing timestamp"));
            } else {
                Duration lag = Duration.between(
                        e.eventAt(), e.ingestedAt());
                if (lag.isNegative()
                        || lag.compareTo(Duration.ofMinutes(2)) > 0) {
                    errors.add(new Violation(
                            "TIM-CAPTURE-01", Severity.HIGH,
                            "Unexpected or excessive ingestion delay"));
                }
            }
        }

        boolean needsQuarantine = errors.stream().anyMatch(v ->
                v.ruleId().startsWith("KEY-")
                || v.ruleId().startsWith("VAL-"));

        Route route = needsQuarantine ? Route.QUARANTINE
                : errors.isEmpty() ? Route.ACCEPT
                : Route.WARN_AND_ACCEPT;

        return new Decision(route, List.copyOf(errors));
    }
}
~~~

**How to read this:** a `PAYMENT_CAPTURED` event that both lacks `event_id` and arrives late produces **two violations**; routing is **QUARANTINE** because the key error prevents safe transaction identification. An event that is only late gets **WARN_AND_ACCEPT** in the example; downstream must still decide whether it qualifies for latency-sensitive features. `HIGH` severity does not always mandate quarantine; the action depends on consumer safeguards.

**Limitations of the sample code:** checks only a single record, without proving uniqueness, accuracy, or cross-source consistency. For `REFUND`, write a dedicated amount rule. Note that the Java example checks missing `order_id` whereas the SQL example checks `(tenant_id, source_system, event_id)`: **these are two different rules and control points**; when implementing the same `rule_id`, align exact predicates in the rule registry and shared test suite.

### Action-decision test cases

| Case | Violation | Example severity | Expected route |
| --- | --- | --- | --- |
| A | Valid payment event, valid timestamps. | None. | `ACCEPT` |
| B | Payment missing `order_id`. | `CRITICAL`. | `QUARANTINE` |
| C | Out-of-catalog currency on `PAYMENT_CAPTURED`. | `HIGH`. | `QUARANTINE` |
| D | Arrives over 2 minutes late only. | `HIGH`. | `WARN_AND_ACCEPT`, with alert and downstream restrictions. |
| E | Missing key and late arrival. | `CRITICAL` and `HIGH`. | `QUARANTINE`; preserve both violation codes. |
| F | Unknown `event_type`. | `HIGH`. | `QUARANTINE` until context is resolved. |

## 8. Policies for combining multiple errors, escalating severity, and blocking publish

One record can violate multiple rules simultaneously. Never take an **average severity** that dilutes a critical violation. A transparent approach:

1. **Persist all violations** with rule codes and evidence.
2. Select the **highest severity** for record routing, assuming a single approved scale.
3. Merge **required actions** per business constraints—quarantine record, alert, block publish, retry check—never allowing a lighter action to override a safer one.
4. Evaluate **set-level actions** from counts, rates, affected segments, completeness, reconciliation errors, and downstream dependencies.
5. Record both **automated decisions** and **manual overrides**, along with actors and change rationale.

### Example monitoring thresholds

Suppose within a 15-minute window there are **2,000 ingestion receptions**:

| Rule | Violating receptions | Share of receptions | Illustrative response |
| --- | ---: | ---: | --- |
| Missing payment event identifier | 6 | 0.30% | Quarantine **all 6**, alert immediately due to idempotency impact; do not wait for 1%. |
| Invalid amount/currency | 14 | 0.70% | Quarantine **14**, inspect originating source and breakdown by event type. |
| Ingestion lag exceeding 2 minutes | 230 | 11.50% | Alert real-time systems; assess impact on decisioning consumers. |

One row can belong to multiple error groups. Thus **6 + 14 + 230 = 250** is only the sum of **recorded violation occurrences** across three rules; **it does not prove 250 distinct rows were affected**.

Alert metrics must explicitly state the **evaluated denominator**, window, source, rule version, handling status, and quarantined count. Thresholds are **illustrative** and require Data Owner approval before production rollout.

### Source silence can also be an incident

A pipeline that stops receiving events can report `FAIL = 0%` simply because **zero records exist to check**. Also track:

- Event/reception counts per **expected source** and time window.
- Expected counts from manifests, sequences, or source systems.
- End-to-end latency, retry/dead-letter status, and pending record counts.
- `NO_DATA`, `CHECK_ERROR`, `UNKNOWN_CONTEXT`, exemption counts, and quarantined records.

Never automatically conclude **100% pass** when the denominator is 0, or treat a silent source as irrelevant when it is expected to emit events.

## 9. Recovery after violations: from quarantine to controlled replay

`QUARANTINE_RECORD` is only the first step of the remediation lifecycle. If failed records sit in quarantine forever, downstream quality may look spotless while **the dataset remains incomplete**.

~~~mermaid
flowchart TD
    A[Ingest data and preserve raw payload] --> B[Apply rules by intended use]
    B --> C{Outcome?}
    C -->|PASS| D[Proceed per policy]
    C -->|FAIL/UNKNOWN_CONTEXT| E[Assign severity and action]
    C -->|CHECK_ERROR| F[Bounded retry / keep unverified state]
    E --> G{Risk to serving data?}
    G -->|Yes| H[Quarantine / hold batch / block publish at proper scope]
    G -->|No| I[Emit warning and continue conditionally]
    F --> H
    H --> J[Investigate source + fix data/rules]
    I --> J
    J --> K[Idempotent replay, re-run checks]
    K --> L[Reconcile counts + prove recovery criteria]
    L --> M[Close issue and monitor recurrence]
    D --> N[Monitor ongoing metrics]
    M --> N
~~~

Key recovery steps:

1. **Preserve raw payload:** store immutable reference, source, physical key, timestamps, rule version, and error code; avoid overwriting originals in a way that breaks lineage.
2. **Classify root cause:** bad source data, wrong mapping/transform, dropped data, clock skew, retry bugs, or check execution errors.
3. **Fix at the right place:** prefer fixing at the source or transformation logic when possible; never backfill `0`, `UNKNOWN`, or delete rows to beautify rates.
4. **Replay idempotently:** use event keys and rule versions; verify backfills cannot cause duplicate processing, especially in payment flows.
5. **Reconcile completeness post-fix:** compare row counts and business totals against manifests, source snapshots, and dependent reports.
6. **Verify release criteria:** owner approves, rules re-run cleanly, critical defects are resolved; explicitly disclose any remaining limitations.

Historical lateness **cannot be erased from history** by replaying: an event that arrived late still breached SLA in the earlier window even once the data eventually lands. Track **completeness recovery** separately from **original timeliness outcomes**.

## 10. Monitoring, incident logging, and decision authority

A violation record should include at minimum:

~~~text
run_id               : dq-20261101-001
rule_id / version    : KEY-EVENT-01 / v1.0
dataset / scope      : stg_payment_events / 2026-11-01, UTC+07
source / ingest_id   : WEB / <safe internal reference>
result               : FAIL
severity             : CRITICAL
action               : QUARANTINE_RECORD
detected_at          : <timestamp>
evidence             : <raw reference and violated condition>
owner                : Data Engineering + Payment Owner
ticket / decision    : <incident ID / handling state>
reprocess_attempts   : 0
resolved_at          : <none>
~~~

With real data, never put sensitive attributes or full payment payloads in broad logs; store references with proper access controls.

| Role | Primary responsibilities |
| --- | --- |
| **Data Owner / business consumer** | Approves risk levels, critical consumption points, thresholds, waiver authority, and publish acceptance criteria. |
| **Data Engineering** | Implements rules, evidence logging, quarantine, retries, idempotency, and backfills. |
| **Service/Platform Operations** | Monitors pipeline health, coordinates incidents, alerts, and recovery capabilities. |
| **Data source / upstream owners** | Investigates bad values, fixes source data, confirms identifiers and delivery contracts. |
| **Report/downstream owners** | Confirms impact and verifies post-replay outputs; unblocks only when data is fit for purpose. |

Dashboards should show **FAIL rate by rule**, **distinct affected records**, **CRITICAL/HIGH counts**, `CHECK_ERROR` rate, `QUARANTINE` volume, backlog age, and post-backfill reconciliation. Always slice by **source, tenant, transaction type, version, and time**; a small segment can suffer severe defects even when aggregate rates look healthy.

## 11. Common pitfalls

| Pitfall | Consequence | Fix |
| --- | --- | --- |
| Halting the entire pipeline on every `FAIL`. | Broad outages over minor defects. | Define actions by **consumption point, severity, and record/group/dataset scope**. |
| Ignoring critical defects because rate is under 1%. | A single critical transaction can trigger a wrong decision. | Enforce business **zero tolerance** where needed; do not apply one threshold to every rule. |
| Treating query/timeout errors as PASS. | Unverified data enters critical systems. | Use explicit `CHECK_ERROR` with appropriate retry/blocking policies. |
| Summing violation counts across rules as error rows. | Rows failing multiple rules are double-counted. | Count `DISTINCT` by proper key and grain; report violation occurrences separately. |
| Counting `NOT_APPLICABLE` or `EXEMPTED` as PASS. | Artificially inflated quality metrics. | Report statuses separately and compute rates over clear denominators. |
| Deleting quarantined records and claiming zero errors. | Lost records, lost evidence, and broken completeness. | Preserve raw, manage quarantine, reconcile, and replay. |
| Retrying format errors or missing keys endlessly. | Wastes load and creates infinite failure loops. | Retry **transient errors**; fix permanent defects at source. |
| Dropping duplicate event IDs immediately. | Risks losing conflicting payloads or hiding duplicate payouts. | Check keys, payloads, idempotency, and downstream logs. |
| Reporting only system-wide error rates. | Severe localized defects stay hidden. | Break down by group and consumption point with separate counts, rates, and thresholds. |
| Marking backfilled late events as “on time.” | Corrupts historical SLA records. | Preserve original timestamps; track timeliness and completeness recovery separately. |

## 12. Practice exercise

A pipeline processes **2,000 payment events** in a finalized 15-minute window. Assume all checks apply accurately to scope, source, and keys. Profiling observes:

- **6 events** lack a payment identifier; the business owner confirms these must never enter ledger posting.
- **14 `PAYMENT_CAPTURED` events** have `paid_amount <= 0` or an unsupported currency.
- **230 events** arrive later than the **2-minute** real-time SLA limit.
- Among the 6 missing-key events, **4 events also arrived late**; overlap with other error groups is unknown.
- Source `POS` is critical and accounts for **100 events**, of which **40 arrived late**.
- A ledger reconciliation request **timed out**, leaving amount accuracy for that group unknown.

**Questions:**

1. Compute the missing-key rate, invalid-value rate, and late-arrival rate over the 2,000 events.
2. Can you claim there are \(6+14+230=250\) **distinct** defective events? Why or why not?
3. Propose **record-level** severities and actions for the three violations, noting points the business owner must confirm.
4. Compute POS's late-arrival rate. Why must it appear in group breakdowns even if the system-wide rate looks moderate?
5. Should the reconciliation timeout be `FAIL` or `CHECK_ERROR`? Can payment data be published as “reconciled”?
6. After successfully replaying the 230 late events, can the historical window's timeliness metric be updated to 100%?
7. Propose **unblocking and incident-closure criteria**, including re-validation evidence and owner sign-off.

### Suggested answers

1. Missing key: \(6/2,000=0{.}30\%\). Invalid value: \(14/2,000=0{.}70\%\). Late arrival: \(230/2,000=11{.}50\%\). These use **the same event denominator** under exercise assumptions; production systems must verify logical event counts and applicability.
2. **No.** At least four events appear in both missing-key and late groups. Overlap with value errors may also exist, so distinct defective events cannot be derived by summing violations.
3. Example: missing key `CRITICAL → QUARANTINE_RECORD`; invalid value `HIGH → QUARANTINE_RECORD`; late arrival `HIGH → ALERT_INCIDENT` and restrict real-time features. If ledger posting can safely process late data, action may be warn rather than quarantine; base this on actual risk.
4. POS late rate is \(40/100=40\%\), much higher than system-wide \(11{.}50\%\). POS needs independent monitoring because localized issues severely hit in-store transactions.
5. **CHECK_ERROR** because reconciliation did not finish. Do not claim “reconciled successfully”; perform bounded retry or keep data in an unverified state per risk policy.
6. **No.** Backfill improves **received-data completeness**, not whether events met the original deadline; preserve original timestamps and historical timeliness evaluations.
7. Confirm raw fixes, re-check all affected records, verify valid idempotency keys, reconcile counts and totals, publish with clear scope and as-of timestamp; obtain relevant business owner sign-off to unblock and continue monitoring recurrence.

## Key takeaways

- **Severity** describes consequence; **priority** describes handling order; **action** is the step taken on records, groups, or datasets. Never conflate the three.
- `FAIL`, `UNKNOWN_CONTEXT`, and `CHECK_ERROR` are distinct situations; **unable to verify** never means **passed**.
- Actions must reflect **intended use and risk**, ranging from logging/alerting to record quarantine, group hold, or blocking publish.
- Defective data must be **preserved, traced, fixed at source when possible, replayed idempotently, and reconciled**—never silently deleted to raise PASS rates.
- Report **numerators, denominators, distinct affected records, violation occurrences, severities, and source segments** so localized failures are never hidden.
- Strong `DATA_QUALITY` controls connect the six quality dimensions to **SQL/Java checks, alerts, operational accountability, pipeline monitoring, and trusted consumption criteria**.
