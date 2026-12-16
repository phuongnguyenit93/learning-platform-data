# Distinguishing Data Errors, Business Exceptions, and Undetermined Cases

> **Chapter:** Evaluation Context  
> **Module:** DATA_QUALITY  
> **Goal:** Evaluate data across completeness, validity, accuracy, consistency, uniqueness, and timeliness within **business context**. An unusual value is not enough to conclude an error; likewise, insufficient information does not mean data is valid.

## 1. Opening Scenario: One Symptom, Three Conclusions

Suppose a sales system transfers an orders table to an analytics warehouse. Profiling uncovers some records missing `customer_id`:

| Record | `customer_id` | `is_guest` | Accompanying Info | Assessment |
| --- | --- | --- | --- | --- |
| A101 | `NULL` | `false` | Registered user's order; rule mandates customer ID | **Data error** |
| A102 | `NULL` | `true` | Guest checkout without account; policy permits missing ID | **Valid business exception** to the general missing-customer check |
| A103 | `NULL` | `NULL` | Customer classification not yet received; still within allowed wait window | **Undetermined** |

A naive check like `customer_id IS NULL` detects the **symptom** without revealing its **nature**. Immediately rejecting all three records blocks a valid order. Ignoring all three lets mandatory missing data leak into reports.

DATA_QUALITY practitioners must know when to block, when to accept under business policy, and when to gather more evidence, reconcile, or re-check later.

## 2. Definitions and Boundaries of the Three Conclusions

### 2.1. Data Error (*Quality Violation*)

A case where **sufficient evidence exists** to conclude a record, dataset, or distribution violates an applicable requirement in the specific context. Requirements can stem from data contracts, approved business rules, trusted reconciliation sources, or operational SLAs.

Examples:

- Mandatory `order_id` is blank.
- `total_amount_minor = -5000` in an **order total** table whose domain permits only non-negative values.
- Two rows share `order_id` in a snapshot table grained at one row per order.
- A non-guest order lacks `customer_id` once customer-type information is confirmed.
- Pipeline fails to deliver a batch on time per SLA, even if field values inside the batch are accurate.

**Note:** You can prove a pipeline timeliness error **without yet proving** whether amounts or payment statuses in the records are wrong. Store the exact violation type without extrapolating to another error.

### 2.2. Valid Business Exception

A case where data **differs from standard conditions or triggers a broad rule**, yet the difference is **permitted by an effective business rule** backed by sufficient evidence that the rule applies.

Examples:

- **Guest checkout** orders lack `customer_id`, when that order type is allowed without an account.
- Order total equals 0 due to a confirmed 100%-off promotion; checking `total_amount_minor > 0` is overly strict.
- Refund adjustment entries carry negative amounts in a **signed transaction ledger**; constraints on "gross order total" cannot be blindly applied to "adjustment amount."
- A store closed on a scheduled holiday generates zero transactions, when operating calendars are incorporated into freshness rules.

To qualify as a valid exception, there generally must be **explicit applicability conditions, evidence sources, and a policy owner**. An extreme, rare, or "plausible-looking" value is **not automatically** a business exception. Nor should an "exception" tag exempt a record from all other quality checks.

### 2.3. Undetermined (*Insufficient Evidence*)

A case where, at evaluation time, **there is insufficient basis** to confirm either a violation or an allowed state. Conclusions must remain pending verification, recording why evidence is missing and when to re-evaluate.

Examples:

- `is_guest` has not yet been enriched from the customer service; whether missing `customer_id` is valid is unknown.
- The payment gateway has not synced transaction status up to the evaluation cutoff; `status = 'PAID'` cannot yet be proven wrong.
- Revenue figures differ from finance reports, yet the two systems have not aligned on tax inclusion, refund deductions, currency, and recognition timing.
- A batch shows a steep drop in row count, without operating calendars, source volumes, or closure events to explain it.

**Undetermined does not mean "no errors."** Nor does it equal `NULL`: a `NULL` field can be a definite error when mandatory; conversely, fully populated records remain unverified for accuracy if no reconciliation source exists.

### 2.4. Quick Comparison

| Criterion | Data Error | Valid Business Exception | Undetermined |
| --- | --- | --- | --- |
| Current evidence | Sufficient to confirm **violation** | Sufficient to confirm **policy allows it** | Insufficient or conflicting |
| Relation to rule | Fails applicable requirement | Passes special conditional branch of requirement | Cannot yet decide which branch |
| Primary action | Quarantine, fix at source, reprocess, or block publish by impact | Allow forward and tag/record justification | Hold pending status, fetch reference source, schedule re-check |
| Who confirms | Rule owner, operator, source team as needed | Business / policy owner | Owner of missing source and DQ steward |
| Common mistake | Calling every anomaly an error | Using exceptions to waive real violations | Treating "not proven wrong" as "right" |

**Passing (`PASS`)** must also be separated. A standard record satisfying applicable rules is `PASS`. A record taking an **approved special policy branch** can be recorded as `BUSINESS_EXCEPTION` for auditability. Both may be accepted for a given use case, yet must be tracked separately to monitor quality and business trends.

## 3. Classification Depends on Evaluation Context

A reliable label cannot come from a single cell alone. Before writing SQL/Java, lock in the **context bundle**:

| Component | Mandatory Question | Example |
| --- | --- | --- |
| **Purpose of use** | Is data for real-time ops, reconciliation, or end-of-day reporting? | Provisional payment status may suffice for ops dashboards, not revenue booking. |
| **Grain & scope** | Is each row a snapshot, event, or adjustment? What is the uniqueness scope? | Repeated `order_id` in event logs can be valid; final snapshots need deeper checks. |
| **Semantic definition** | What do statuses, amounts, units, and timestamps mean? | Does `PAID` mean captured funds or merely authorized? |
| **Rules & versions** | Which policy applies on which date and to which segment? | Allow empty `customer_id` if `is_guest = true`. |
| **Evidence** | Which source confirms customer type, discounts, or payment transactions? | Customer table, ledger, gateway status at `as_of_at`. |
| **Time & lag** | Do events arrive late, and how often do reconciliation sources update? | Customer-type enrichment completes within 15 minutes of ingest. |
| **Missing-info policy** | How long to wait, who owns it, and when does it become an SLA breach? | Past 15 min without customer type: enrichment SLA error, customer type still unknown. |
| **Impact level** | Does variance hit one row or a whole batch, and affect published numbers? | Key errors in revenue facts may require blocking; odd distributions need investigation. |

For example, `-20,000` can be:

- An **error** in `orders.total_amount_minor` under a non-negative total constraint.
- **Semantically valid** in `refund_ledger.signed_adjustment_minor`.
- **Undetermined** if documentation lacks whether the column stores gross totals or adjustments.

Likewise, "zero orders in 30 minutes" is not automatically a timeliness bug: you need to know if the store is open or closed, whether traffic is expected, and pipeline schedules.

## 4. Evidence-Based Decision Workflow

An operationally usable triage flow separates **anomaly screening** from **violation confirmation**:

```mermaid
flowchart TD
    A["Detect Anomaly Signal or Rule Failure"] --> B["Lock Purpose, Grain, Rule & Version"]
    B --> C{"Confirmed Violation of Applicable Rule?"}
    C -->|Yes| D["DATA_ERROR: Log Violation Type & Evidence"]
    C -->|No| E{"Approved Allowing Policy & Evidence?"}
    E -->|Yes| F["BUSINESS_EXCEPTION: Log Condition & Basis"]
    E -->|No| G{"Enough Info to Confirm Normal Pass?"}
    G -->|Yes| H["PASS"]
    G -->|No| I["UNDETERMINED: Reason, Owner, Recheck Deadline"]
    I --> J["Receive More Data, Reconcile, or Expire Wait"]
    J --> B
```

These branches express **reasoning logic**, not a single `if` chain for every dataset. Specifically:

1. **Separate definite violations from awaiting-evidence states.** A blank mandatory `order_id` is immediately an error. A missing payment status from a syncing source may still be undetermined.
2. **Never grant exceptions by gut feel.** The exception branch holds only when policy permits it for that exact entity, time, and evidence, such as a trusted guest-checkout flag.
3. **Do not let one status mask multiple issues.** One record can simultaneously have a bad `order_id`, breach SLA, and await payment reconciliation. Production systems should store **per-rule findings**, then derive orchestration states.
4. **Expiring wait timers do not invent new facts.** Crossing 15 minutes proves **enrichment pipeline lag**; it does not prove the customer is registered. Keep SLA conclusions separate from customer-type conclusions.
5. **When two sources conflict,** establish precedence and trustworthiness before blaming one side. Two systems using different semantics cannot be reconciled directly.

## 5. Context-Aware Contract Example: Validating Customer ID

Suppose staging table `stg_orders` is a **current snapshot** of orders with fields:

| Field | Meaning & Rule in This Example |
| --- | --- |
| `order_id` | Order key, mandatory non-blank. |
| `customer_id` | Customer ID; may be absent for guest checkout orders. |
| `is_guest` | `true` = guest checkout; `false` = registered customer; `NULL` = classification not yet received. |
| `ingested_at` | Timezone-aware timestamp when pipeline received the order; mandatory and sane vs. system clock. |

**Illustrative policy:** Customer classification has up to **15 minutes** after `ingested_at` to determine `is_guest`. During this wait window, if both `customer_id` and `is_guest` are missing, the customer-ID conclusion is undetermined. Past this deadline, raise a **quality error for failing to enrich on time**; whether the customer holds an account remains unknown. The 15-minute limit and 2-minute clock skew tolerance are illustrative and must match real contracts.

Suppose evaluation occurs at 10:00:

| Record | `customer_id` | `is_guest` | `ingested_at` | Evaluation Conclusion |
| --- | --- | --- | --- | --- |
| A101 | Blank | `false` | 09:59 | **DATA_ERROR**: missing ID for registered customer. |
| A102 | Blank | `true` | 09:58 | **BUSINESS_EXCEPTION**: guest order exempt from ID requirement. |
| A103 | Blank | `NULL` | 09:57 | **UNDETERMINED**: still within enrichment window. |
| A104 | Blank | `NULL` | 09:30 | **DATA_ERROR**: enrichment SLA expired; customer type still unknown. |
| A105 | `C889` | `false` | 09:59 | **PASS** for customer-ID check. |
| A106 | Blank | `true` | `NULL` | **DATA_ERROR**: missing mandatory timestamp, even though missing customer ID is allowed. |

Check ordering matters. If mandatory `ingested_at` is null, the record must fail immediately, even if `is_guest = true` permits missing `customer_id`. For remediation, the system can store both findings under two distinct rules.

### 5.1. PostgreSQL: Context-Aware Classification

This is **one targeted check for customer ID and preconditions**, not a complete quality suite for all order columns. Syntax uses PostgreSQL; `ingested_at` is assumed `timestamptz`.

```sql
WITH classified AS (
    SELECT
        order_id,
        customer_id,
        is_guest,
        ingested_at,
        CASE
            WHEN order_id IS NULL OR BTRIM(order_id) = ''
                THEN 'DATA_ERROR'
            WHEN ingested_at IS NULL
              OR ingested_at > CURRENT_TIMESTAMP + INTERVAL '2 minutes'
                THEN 'DATA_ERROR'
            WHEN customer_id IS NOT NULL AND BTRIM(customer_id) <> ''
                THEN 'PASS'
            WHEN is_guest IS TRUE
                THEN 'BUSINESS_EXCEPTION'
            WHEN is_guest IS FALSE
                THEN 'DATA_ERROR'
            WHEN ingested_at > CURRENT_TIMESTAMP - INTERVAL '15 minutes'
                THEN 'UNDETERMINED'
            ELSE 'DATA_ERROR'
        END AS assessment,
        CASE
            WHEN order_id IS NULL OR BTRIM(order_id) = ''
                THEN 'ORDER_ID_REQUIRED'
            WHEN ingested_at IS NULL
              OR ingested_at > CURRENT_TIMESTAMP + INTERVAL '2 minutes'
                THEN 'INVALID_INGESTED_AT'
            WHEN customer_id IS NOT NULL AND BTRIM(customer_id) <> ''
                THEN 'CUSTOMER_ID_PRESENT'
            WHEN is_guest IS TRUE
                THEN 'GUEST_CUSTOMER_ALLOWED'
            WHEN is_guest IS FALSE
                THEN 'REGISTERED_CUSTOMER_ID_REQUIRED'
            WHEN ingested_at > CURRENT_TIMESTAMP - INTERVAL '15 minutes'
                THEN 'WAITING_FOR_CUSTOMER_CLASSIFICATION'
            ELSE 'CUSTOMER_CLASSIFICATION_SLA_EXPIRED'
        END AS reason_code
    FROM stg_orders
)
SELECT
    order_id, customer_id, is_guest, ingested_at,
    assessment, reason_code
FROM classified
ORDER BY order_id NULLS FIRST;
```

Using `IS TRUE` and `IS FALSE` cleanly separates `NULL` in SQL three-valued logic. Writing `is_guest = false` in a `WHERE` clause drops `is_guest IS NULL` rows rather than treating them explicitly. Similarly, domain checks with `status NOT IN (...)` must handle `status IS NULL` explicitly, because `NULL NOT IN (...)` evaluates to `UNKNOWN`.

**Boundary convention:** At exact 15 minutes, the wait branch ends and the SLA error triggers. The 2-minute clock tolerance only guards against future timestamps; it does not prove `ingested_at` is accurate. In real pipelines, pin a fixed `evaluation_time` per `run_id` rather than rerunning against `CURRENT_TIMESTAMP` and getting non-reproducible outcomes.

### 5.2. Measuring Rates per Status

Suppose findings are persisted in `dq_order_assessment` with `run_id`, `order_id`, `rule_id`, `assessment`, `reason_code`, `evaluated_at`. Metrics for **one rule in one run**:

```sql
SELECT
    assessment,
    COUNT(*) AS record_count,
    ROUND(
        COUNT(*)::numeric / NULLIF(SUM(COUNT(*)) OVER (), 0),
        4
    ) AS share_of_evaluated_records
FROM dq_order_assessment
WHERE run_id = :run_id
  AND rule_id = 'CUSTOMER_ID_CONTEXT_V1'
GROUP BY assessment
ORDER BY assessment;
```

`:run_id` is a bind parameter supplied by the application or query runner, not a native PostgreSQL variable. If executing in raw PostgreSQL, substitute a properly escaped/parameterized `run_id`. Every rate must state its **denominator**: this is the share among records **evaluated by this rule**, not total records across the system. If only suspicious rows enter the classifier, the denominator is the suspicious subset and cannot support claims about "table-wide error rate."

Track `DATA_ERROR`, `BUSINESS_EXCEPTION`, `UNDETERMINED`, unevaluable rows missing inputs, and unreprocessed rows separately. Never merge `UNDETERMINED` into `PASS` to make dashboards look better.

### 5.3. Java 17: Equivalent Logic at Ingestion

```java
import java.time.Duration;
import java.time.Instant;

public final class CustomerContextEvaluator {
    private static final Duration ENRICHMENT_GRACE =
        Duration.ofMinutes(15);
    private static final Duration FUTURE_CLOCK_TOLERANCE =
        Duration.ofMinutes(2);

    public enum Assessment {
        PASS, DATA_ERROR, BUSINESS_EXCEPTION, UNDETERMINED
    }

    public record OrderRow(
        String orderId,
        String customerId,
        Boolean isGuest,
        Instant ingestedAt
    ) {}

    public record Decision(
        Assessment assessment,
        String reasonCode,
        Instant recheckAt
    ) {}

    public static Decision evaluate(OrderRow row, Instant now) {
        if (row.orderId() == null || row.orderId().isBlank()) {
            return new Decision(
                Assessment.DATA_ERROR, "ORDER_ID_REQUIRED", null
            );
        }
        if (row.ingestedAt() == null ||
            row.ingestedAt().isAfter(now.plus(FUTURE_CLOCK_TOLERANCE))) {
            return new Decision(
                Assessment.DATA_ERROR, "INVALID_INGESTED_AT", null
            );
        }
        if (row.customerId() != null && !row.customerId().isBlank()) {
            return new Decision(
                Assessment.PASS, "CUSTOMER_ID_PRESENT", null
            );
        }
        if (Boolean.TRUE.equals(row.isGuest())) {
            return new Decision(
                Assessment.BUSINESS_EXCEPTION, "GUEST_CUSTOMER_ALLOWED", null
            );
        }
        if (Boolean.FALSE.equals(row.isGuest())) {
            return new Decision(
                Assessment.DATA_ERROR, "REGISTERED_CUSTOMER_ID_REQUIRED", null
            );
        }

        Instant deadline = row.ingestedAt().plus(ENRICHMENT_GRACE);
        if (now.isBefore(deadline)) {
            return new Decision(
                Assessment.UNDETERMINED,
                "WAITING_FOR_CUSTOMER_CLASSIFICATION",
                deadline
            );
        }
        return new Decision(
            Assessment.DATA_ERROR, "CUSTOMER_CLASSIFICATION_SLA_EXPIRED", null
        );
    }
}
```

Passing `now` explicitly makes unit tests deterministic. Production code should guard against `row == null`, synchronize clocks from a trusted source, record rule versions, and prevent uncontrolled state transitions across retries. This function checks **one context only**; it does not replace set-wide SQL reconciliation, uniqueness checks, or authoritative-source audits.

### 5.4. Why Must `UNDETERMINED` Be Re-Evaluated?

For A103, store `assessment = UNDETERMINED`, `reason_code = WAITING_FOR_CUSTOMER_CLASSIFICATION`, `recheck_at = ingested_at + 15 minutes`. When enrichment arrives:

- If `is_guest = true`, keeping `customer_id = NULL` becomes a valid business exception.
- If `is_guest = false` while `customer_id` stays blank, confirm a mandatory missing-data error.
- If `is_guest` is still missing after expiration, confirm an **enrichment SLA breach**, while **keeping customer type undetermined**.

A system using a single composite `assessment` may pick `DATA_ERROR` once the SLA breach is certain, yet needs a sub-finding for "is customer ID required?" so uncertainty is not lost. That is the difference between **orchestration status** and **per-rule conclusions**.

## 6. Expanding: Error, Exception, or Insufficient Evidence Across Quality Dimensions?

| Quality Dimension | Confirmed Error Example | Valid Exception Example | Undetermined Scenario |
| --- | --- | --- | --- |
| **Completeness** | Missing mandatory key in a finalized record. | Guest checkout order lacking account ID per policy. | Order customer type unknown while enrichment runs. |
| **Validity** | `status` outside agreed enum with no extension rule. | Zero value allowed by a 100%-discount campaign. | New status code encountered; unverified whether contract update or mapping bug. |
| **Accuracy** | Reconciled value differs from authoritative voucher with matching semantics/time. | Valid negative adjustment entry in a refund ledger. | Authoritative source absent or calculation formula unaligned. |
| **Consistency** | Two values conflict after ensuring matching version and point in time. | Transient status divergence within contract-allowed sync lag. | Missing `as_of` timestamps and per-source lag details. |
| **Uniqueness** | Two rows share a key in a fixed-grain snapshot. | Multiple events share `order_id` in an event log with distinct `event_id`s. | Unclear whether table is a snapshot, CDC log, or event log. |
| **Timeliness** | Batch arrives past SLA when schedule/trigger conditions are confirmed. | Source emits no file on an approved scheduled holiday. | Missing source watermark or production schedule to judge lag. |

Treat a "valid exception" as a **conditional policy branch** rather than "ignore all errors on this row." A guest order may legitimately lack `customer_id` yet still carry a wrong amount, missing key, or late timestamp.

### Payment Reconciliation Scenario

An order has `status = 'PAID'`, while the gateway table shows no `CAPTURED` event yet. Possibilities:

1. **Undetermined:** gateway data has sync lag, watermark has not reached the order update time, or the two sources are not at matching `as_of` times.
2. **Business exception:** an approved branch such as offline/non-gateway payment or zero-value transaction; requires matching payment-type flags and evidence.
3. **Error:** contract defines `PAID` as captured funds; reconciliation source is complete past the order timestamp, the transaction is not an exception, and capture evidence is still absent.

Comparing columns without checking **matching semantics, scope, point in time, and reference completeness** triggers false positives. Conversely, waiting on sources "indefinitely" creates false negatives and hides timeliness breaches.

## 7. From Anomaly Detection to Operational Conclusions

Different check layers serve different roles:

| Layer | What It Detects | Limitations |
| --- | --- | --- |
| **Data profiling** | Distributions, null rates, unusual values, duplicate keys, baseline shifts. | Anomalies alone do not prove errors. |
| **Rule / constraint checks** | Deterministic constraints: required keys, domains, cross-field links. | Rules missing business conditions trigger false positives. |
| **Independent reconciliation** | Comparison against vouchers, authoritative sources, transactions, and cutoffs. | Must establish which source is trusted and whether synced. |
| **Exception management** | Special policies, applicability scope, evidence, and expiration dates. | Without version governance, exceptions turn into arbitrary allowlists. |
| **Uncertainty tracking** | Missing-evidence cases, owners, deadlines, retry counts. | Without SLAs and re-checks, records stay stuck forever. |

### What Should an Assessment Record Persist?

For tracking and traceability, each finding should capture at minimum:

```yaml
run_id: "dq-20261210-1000"
record_key: "A103"
rule_id: "CUSTOMER_ID_CONTEXT"
rule_version: "1"
assessment: "UNDETERMINED"
reason_code: "WAITING_FOR_CUSTOMER_CLASSIFICATION"
evidence:
  customer_id: null
  is_guest: null
  ingested_at: "2026-12-10T09:57:00+07:00"
evaluated_at: "2026-12-10T10:00:00+07:00"
recheck_at: "2026-12-10T10:12:00+07:00"
owner: "customer-data-pipeline"
```

This is an **illustrative schema** for assessment outcomes, not a mandatory standard format. In practice, add data/contract version, batch ID, checksums, links to source evidence, confidence, handling policy, exception approver, and resolution time. Avoid writing raw sensitive personal data directly to logs; store reference keys with proper access controls.

### Actions by Conclusion Type

**For `DATA_ERROR`:** specify violated rule, impact scale, and origin; depending on risk, block release, quarantine failing rows, fix at source, backfill, or run idempotent replays. Measure error rates before and after fixes and retain root-cause trails.

**For `BUSINESS_EXCEPTION`:** persist policy code, scope, effective interval, and evidence. Still run all independent rules; monitor exception counts to spot business shifts or exemption abuse.

**For `UNDETERMINED`:** identify missing data, owner, wait deadline, and investigation steps. Schedule re-checks tied to watermarks or new events, alert when past SLA, prevent infinite retries, and ensure public dashboards reflect the unresolved share.

Never replace `NULL` with `0`, force `is_guest = true`, or strip unusual records just to improve test pass rates. Such shortcuts corrupt business data and mask root causes.

## 8. Monitoring, Measuring, and Avoiding Misleading Quality Scores

Suppose a run evaluates 10,000 records for **one rule**, yielding:

| Status | Record Count | Share of 10,000 |
| --- | ---: | ---: |
| `PASS` | 9,400 | 94% |
| `BUSINESS_EXCEPTION` | 300 | 3% |
| `DATA_ERROR` | 100 | 1% |
| `UNDETERMINED` | 200 | 2% |

Never claim "99% of data passes" by adding 9,400 + 300 + 200: the 200 undetermined records might become errors once reconciled. If measuring confirmed violation rate, the metric is **1% of evaluated records**, disclosed alongside **2% undetermined**. If computing error rate over finalized decisions, the denominator is `9,400 + 300 + 100 = 9,800`, roughly **1.02%**, and you must state that 200 pending rows were excluded from the denominator.

A monitoring dashboard should display:

- **Counts and shares across all four statuses**, per rule, per source, per batch, with denominators.
- **Age of `UNDETERMINED` cases**, overdue counts, reclassification rates, and time to resolution.
- **Valid exception counts by policy type**; spot spikes to check business shifts or exemption misuse.
- **Error rates across all six quality dimensions**, critical key errors, reconciliation mismatches, latency, and whole-batch absences.
- **Rule versions, contracts, data cutoffs, and watermarks**, explaining metric shifts over time.

**Two distinct denominators:** **record-level** error rates and **rule-evaluation** failure rates differ. If one row breaks three rules, finding counts exceed failing record counts. For failing-record rates, count `DISTINCT record_key` over the closed set; to measure individual rule prevalence, divide rule failures by rule executions. For empty batches, represent a zero denominator as **undefined / no data**, and check batch completeness separately.

## 9. Common Mistakes

1. **Rigid rules missing conditions:** `customer_id IS NOT NULL` applied to guest orders too. Condition rules on customer type and confirmation sources.
2. **Turning statistical anomalies into errors:** tripled order volume does not prove fraud or collection bugs; check event calendars, authoritative sources, and campaigns.
3. **Turning errors into exceptions to silence alerts:** allowing negative amounts in order-total tables just because a few negative rows appeared. Verify column definitions, sources, and refund policies.
4. **Conflating `UNKNOWN` with `FALSE`:** SQL three-valued logic causes `NULL` in `WHERE` and `NOT IN` to be dropped silently unless handled explicitly.
5. **Ignoring time:** comparing statuses across systems with different watermarks and calling it a conflict; omitting deadlines leaves undetermined rows stuck forever.
6. **Single record-wide status:** exempting missing `customer_id` accidentally skips duplicate keys or wrong amounts; persist per-rule findings.
7. **Confusing process failure with business falsehood:** a slow confirmation source is a measurable SLA violation, not proof that a payment never occurred.
8. **Hiding the undetermined group:** reporting 0% errors when 40% of records lack a comparison source misrepresents data quality.

## 10. Practice Exercise: Classify and Explain

Suppose these policies are agreed:

- `orders_snapshot` has exactly one row per `order_id`; keys must be non-blank.
- Non-guest orders require `customer_id`; guest orders may omit it.
- `total_amount_minor` for **orders** is non-negative; zero-value orders are accepted only when a matching promo or business policy is confirmed.
- Reconciling `PAID` requires payment gateway data covering the same order timestamp and applying to that payment method.
- Customer classification has at most 15 minutes after ingest.

Classify each case, state needed evidence, and specify the next action:

| Case | Facts |
| --- | --- |
| 1 | `order_id` is blank; all other columns look valid. |
| 2 | `customer_id` is blank, `is_guest = true`; guest checkout rule is active. |
| 3 | `customer_id` is blank, `is_guest = null`; order ingested 5 minutes ago. |
| 4 | `customer_id` is blank, `is_guest = null`; order ingested 40 minutes ago with no enrichment update. |
| 5 | `total_amount_minor = -20000` in the order-total table; no convention allowing negatives. |
| 6 | `total_amount_minor = 0`, 100%-promo flag is currently being verified against the campaign system. |
| 7 | Order is `PAID`, yet the payment system watermark has not reached the order timestamp. |
| 8 | Order is `PAID`, payment source is complete with matching semantics and timestamp, confirming no funds captured; not a special payment type. |
| 9 | Two rows share the same `order_id` in snapshot; in an event log, that same ID can appear multiple times. |

### Reference Answers

| Case | Classification & Rationale |
| --- | --- |
| 1 | **DATA_ERROR:** mandatory key violation; quarantine / fix at source. |
| 2 | **BUSINESS_EXCEPTION** for the general missing-customer-ID rule; policy and guest evidence exist. |
| 3 | **UNDETERMINED:** missing customer classification, within grace window; schedule re-check at minute 15. |
| 4 | **DATA_ERROR on enrichment SLA**; customer type remains undetermined—keep both findings. |
| 5 | **DATA_ERROR:** negative value violates field constraint; do not auto-convert into a refund. |
| 6 | **UNDETERMINED** until campaign confirmation arrives; if valid promo then business exception, otherwise evaluate zero-value policy. |
| 7 | **UNDETERMINED on payment consistency**; cannot yet conclude missing capture—track watermark and reconciliation deadline. |
| 8 | **DATA_ERROR on status consistency/accuracy** per contract, assuming source completeness and exceptions were verified. |
| 9 | **DATA_ERROR on snapshot uniqueness**, though do not apply the same rule verbatim to event logs with a different grain. |

**Coding exercise:** Extending the Java/SQL above, add `rule_id` and `rule_version`, write at least three unit tests covering `is_guest = true/false/null`, one test right on the 15-minute boundary, and one test missing `ingested_at`. Next, show how to compute error rates without counting `UNDETERMINED` as `PASS`. Finally, test a record that has both a blank `order_id` and `is_guest = true` to verify whether your design stores **multiple independent findings**.

## 11. Key Takeaways

- **Data error:** sufficient evidence of **violating a requirement** in the target context.
- **Valid business exception:** **allowing policy and supporting evidence exist**, never an excuse to erase unrelated alerts.
- **Undetermined:** evidence is missing or conflicting; needs an **owner, wait deadline, and re-evaluation mechanism**.
- Reliable quality control combines **profiling, rules, semantics, reconciliation, SLAs, bad-record handling, and monitoring** across SQL/Java, reporting both what is known and what remains inconclusive.
