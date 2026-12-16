# Resolving Conflicts Across Multiple Sources Describing the Same Entity

In **DATA_QUALITY**, the same entity can be described across transactional systems, CRM, ERP, data warehouses, and partner reports. These sources sometimes record **different values** for the exact same attribute: order O102 shows 200,000 VND in ERP yet only 180,000 VND in the settlement statement. This problem cannot be solved simply by picking the latest value, taking a majority vote, or picking the largest number.

This lesson in the **Accuracy** chapter guides you through verifying **whether sources actually refer to the same entity, same attribute, and same point in time**, identifying the authoritative source **per attribute**, handling conflicting evidence, and transparently reporting **inconclusive** cases. Learners practice conflict auditing, measuring accuracy and verification coverage, designing checks in **PostgreSQL/Java 17**, and organizing error-record handling and pipeline monitoring.

**Guiding principle:** *disagreement between sources is a signal to investigate; it does not automatically prove which source is accurate*. Even multiple sources agreeing on a value may simply be copying the same upstream bug.

## 1. Learning Objectives

After this lesson, learners can:

1. Distinguish **source disagreement**, **conflict among authoritative evidence**, and **truly inaccurate target data**.
2. Verify entity identity, attribute semantics, units, business status, and effective time before comparing.
3. Build a **conflict-resolution policy** per attribute, specifying precedence order and conditions for using evidence.
4. Determine when to score **PASS/FAIL** versus when to record **UNKNOWN/NEEDS_REVIEW**.
5. Compute **verification coverage**, **verified accuracy**, and source disagreement rate with explicit denominators.
6. Use PostgreSQL and Java 17 to detect conflicting values without **arbitrarily discarding evidence records**.
7. Retain provenance, versions, evaluation timestamps, and approvals when merging or correcting data.

## 2. Three Concepts That Must Never Be Conflated

| Concept | Question | Example | Accuracy Conclusion |
|---|---|---|---|
| **Source disagreement** | Do two sources show different values? | ERP records 200,000; settlement records 180,000 | Insufficient alone to know who is wrong |
| **Reference conflict** | Do multiple **qualifying authoritative evidence records** contradict each other? | Two settlement statements are both APPROVED, same transaction/time, yet show 400,000 and 450,000 | No unique trustworthy reference → typically **UNKNOWN** |
| **Verified mismatch** | Does target data differ from a **validly resolved** reference source? | ERP shows 200,000; accepted independent settlement document shows 180,000 | Accuracy **FAIL** per contract |

Meanwhile, **consistency** asks whether two systems agree; **accuracy** asks whether data reflects the reality to be described based on sufficiently trustworthy evidence. Two agreeing sources may simply inherit a shared faulty upstream.

Do not confuse this with **uniqueness**. Two duplicate `order_id` rows inside the same system may be a duplication bug; yet two systems holding records for the same order is normal when they serve different business functions. The issue is **whether attributes match the expected semantics**.

## 3. Verify "Same Entity" Before Reconciling

A syntactically valid JOIN does not guarantee joining the right entity. In a multi-source environment, you need an **entity resolution strategy**:

- **Identifier keys**: is `order_id` globally unique or unique only per `source_system`? Is `(tenant_id, order_id)` required?
- **Business relationships**: one order may have multiple payment attempts, multiple invoices, or multiple refunds; two differing `payment_id` records do not necessarily conflict.
- **Granularity (grain)**: does the source table describe **line items**, **whole orders**, **payment attempts**, or **settlements**?
- **Identity merging**: when a customer ID changes, use a versioned mapping table with evidence; never auto-merge based on similar names.
- **Key quality**: NULL keys, duplicates inside a source, changed namespaces, or missing join evidence → **ineligible for verification**.

For example, a subject has `customer_id = C01` in CRM and `member_id = M07` in the app. To compare addresses, you need a reliable C01 ↔ M07 mapping. Concluding "address conflict" before confirming the mapping can trigger **false FAILs** across two distinct people.

**Safety rule:** when matching is ambiguous, record `ENTITY_MATCH_UNCERTAIN` and require additional verification. Never treat fuzzy matching as ground truth without thresholds, validation methods, and approvals.

## 4. Same Attribute, Same Unit, and Same Business Semantics

Two values can be compared directly only when they describe **the exact same quantity**.

| Data A | Data B | True Conflict? |
|---|---|---|
| `order_total_vnd = 200000` before promotion | `settled_amount_vnd = 180000` after discount | **Not necessarily**; the two attributes mean different things |
| `weight_kg = 1.20` | `weight_g = 1200` | **No**, once normalized to the same unit and weighing time |
| `customer_address` before moving | `customer_address` after moving | **No**, if the two validity intervals differ |
| `payment_status = PENDING` at 10:00 | `payment_status = PAID` at 10:05 | **No**, if status transitioned validly over time |
| Two `settled_amount_vnd` for the same settlement, same timestamp, both approved yet different | — | **Candidate genuine conflict** |

Normalization must be documented explicitly in the data contract: **numeric type, unit, FX rate and rate timestamp, timezone, catalog version, NULL handling, resolution, and tolerance**. For settled amounts in integer VND, exact equality may be appropriate; for weights measured by two scales, an agreed tolerance is needed.

**Never silently transform data merely to force a match.** For instance, converting 1,200 kg to 1,200 g on suspicion of a unit bug can fabricate conclusions. Normalization must rest on metadata or approved, auditable conversion rules.

## 5. Two Time Axes in Conflict Handling

A system may learn about the same value at different times:

- **`event_at`**: when the business event occurred.
- **`valid_from`, `valid_to`**: interval during which the reference value is effective for the subject; use **`[start, end)`**.
- **`available_at`**: when evidence became observable in the checking pipeline.
- **`evaluated_at` (as-of)**: snapshot timestamp used to reach a conclusion.
- **`corrected_at`**: when evidence was corrected or reissued.

For example, one source updates an address on Dec 10 while another still holds the Dec 9 address. Both records can be right if they describe two different periods. Using **today's latest value** to check past orders can cause **false disagreements**.

To reproduce a check issued at **02:00 on Dec 10, 2026 (UTC+07)**, use only **evidence already present at or before that timestamp** and valid for the business time under evaluation. Evidence arriving at 03:00 must not retroactively alter a "02:00 as-of" conclusion without issuing a **RESTATED** version.

**Look-ahead trap:** when re-evaluating a historical snapshot against today's database, knowing a document will arrive at 03:00 is future knowledge. At 02:00, record **`NO_TRUSTED_REFERENCE_AS_OF`**, rather than inventing "late document exists" from data unknown at that time. When issuing a new evaluation at 03:00, append `LATE_EVIDENCE_DISCOVERED` to the processing history.

## 6. Choosing the Authoritative Source per Attribute

No single precedence order works for every data type. An **attribute authority matrix** might look like:

| Attribute | Preferred Source When Eligible | Supporting Sources | Conditions to Verify |
|---|---|---|---|
| **Settled amount** | Reconciled settlement system | ERP, sales app | Same transaction/unit, APPROVED, independent, right timestamp |
| **Current shipping status** | Authoritative shipment tracking system | CRM, buyer app | Recorded timestamp, sync lag, issuing source |
| **Order delivery address** | Confirmed address snapshot at order lock | Current CRM address book | Current address does not automatically replace order-time address |
| **Handover weight** | Calibrated and confirmed scale slip | Warehouse scale, shipping label | Same parcel/weighing, unit, tolerance |
| **Organization legal name** | Valid legal registry / jurisdictionally authoritative source | CRM, marketing lists | Validity period, entity type, change history |

Source evaluation criteria:

1. **Authority**: is the source designated accountable for **this attribute**?
2. **Independence / lineage**: does the source provide genuinely independent evidence, or merely copy target data?
3. **Approval / quality**: is the document approved, signed, calibrated, or properly controlled?
4. **Temporal alignment**: right effective time and right snapshot?
5. **Coverage**: how many records, customer segments, or transaction types does the source cover?
6. **Identity quality**: can it reliably join to the exact entity/event?
7. **Revocation / version**: was the document revoked, superseded, or contradicted by another version?

**Majority vote does not replace authority.** Two reports copying an amount from ERP do not form "two independent votes" to overrule a trustworthy settlement document. Conversely, if **the authoritative source itself** contains two conflicting APPROVED documents, never arbitrarily pick whichever is most convenient.

## 7. Common Conflict-Resolution Policies

| Policy | When Usable | Risks / Extra Conditions |
|---|---|---|
| **Attribute authority** | Data owner approved one semantically matching source | Authoritative source can still err or hold two conflicting documents |
| **Defined effective version** | Source tracks change history and clear supersession rules | Never pick "latest row" just because a timestamp is larger |
| **Independent cross-check / weighted consensus** | No single absolute truth; multiple controlled independent sources exist | Check source dependencies, bias, coverage, and trust calculation |
| **Quorum (sufficient agreeing sources)** | Contract permits voting across multiple independent sources | Three copies of one upstream do not equal three independent sources |
| **Conditional derivation rule** | Approved business formula, e.g., sum of line items minus discount | Record unit, applicability conditions, and formula version |
| **Manual review / exception** | Authoritative evidence conflicts or identity is ambiguous | Requires SLA, owner, and audit trail |
| **UNKNOWN / quarantine** | Cannot safely verify while decision carries high impact | Do not treat UNKNOWN as PASS or FAIL; consider holding sensitive operations |

**Never use `MAX`, `MIN`, `COALESCE`, or "last-write-wins" as a default accuracy resolver.** These can help in narrow, explicitly contracted scenarios, yet by themselves they have no idea which value is true.

### 7.1. Handling Two Conflicting Authoritative Documents

If a settlement source emits two APPROVED documents for the same `order_id`, same settlement, and same validity interval, yet with different amounts:

- Check whether the newer document **explicitly supersedes/amends** the older one; amendments must be confirmed by the authoritative party/source.
- If they coexist without a supersession link, flag **`REFERENCE_CONFLICT`**.
- Inspect payment attempt IDs and refund/adjustment states; they may actually describe **two distinct events**.
- Until resolved, score **UNKNOWN** for amount accuracy; never pick the document matching target data just to boost metrics.

This rule protects the system from a common mistake: **deciding the outcome first and cherry-picking matching evidence afterward**.

## 8. Running Example: Six Orders and Three Sources

Suppose we must verify `settled_amount_vnd` across **six PAID orders** recorded on Dec 9, 2026. The contract requires a **settled** amount in **VND**, reconciled against the approved, independent **SETTLEMENT** source. `evaluated_at` is **2026-12-10 02:00 +07**.

In this example, ERP and MERCHANT both **copy from a shared order service**, so they are useful for spotting disagreements yet **do not constitute two independent proofs** of the settled amount.

| Order | Value in Table Under Test | Evidence from SETTLEMENT | ERP / MERCHANT | Verdict |
|---|---:|---|---|---|
| **O101** | 100,000 | 100,000, APPROVED, visible before 02:00 | 100,000 / 100,000 | **PASS** |
| **O102** | 200,000 | 180,000, APPROVED, visible before 02:00 | 200,000 / 200,000 | **FAIL**; source disagreement exists |
| **O103** | 150,000 | No qualifying evidence | 150,000 / 150,000 | **UNKNOWN**; two copies do not create ground truth |
| **O104** | 400,000 | Two APPROVED documents: **400,000 and 450,000** both valid | 400,000 / — | **UNKNOWN**; conflict inside authoritative source |
| **O105** | 510,000 | 500,000 document only appears **at 03:00**, after as-of | 510,000 / — | **UNKNOWN** at 02:00 |
| **O106** | 600,000 | 600,000, APPROVED, visible before 02:00 | 600,000 / — | **PASS** |

**Crucial notes on denominators and classification:**

- **Applicable orders:** 6.
- **PASS:** 2 (O101, O106).
- **FAIL:** 1 (O102).
- **UNKNOWN:** 3 (O103, O104, O105).
- **Verifiable orders:** 2 + 1 = **3**.
- **Verified accuracy:** 2/3 = **66.67%**.
- **Verification coverage:** 3/6 = **50%**.
- **Disagreement between target record and visible sources, or among sources:** 2/6 = **33.33%** (O102, O104).
- **Unresolved conflict within reference source:** 1/6 = **16.67%** (O104).

Never conflate **33.33% source disagreement** with **33.33% bad data**: O104 lacks sufficient basis to judge right/wrong. Meanwhile, **66.67%** is accuracy **only among the three verifiable orders**, not proven accuracy across all six orders.

For O105, the document appearing at 03:00 must not directly mutate the 02:00 conclusion. You can issue a new **RESTATED** result with the updated `evaluated_at` and evidence version, then compare the two publications.

## 9. Designing an Explainable Reconciliation Algorithm

A processing flow can be split into seven steps:

~~~mermaid
flowchart TD
    A["Target record + observations from multiple sources"] --> B["Verify identity, grain, attribute, and unit"]
    B --> C{"Same entity and timestamp?"}
    C -- "No / ambiguous" --> U["UNKNOWN + reason_code"]
    C -- "Yes" --> D["Filter evidence visible at evaluated_at"]
    D --> E["Evaluate approval, lineage, authority, and validity"]
    E --> F{"Distinct values from qualifying authoritative source"}
    F -- "0" --> U
    F -- "Greater than 1" --> R["REFERENCE_CONFLICT + REVIEW"]
    F -- "Exactly 1" --> G["Compare against target value per locked policy"]
    G --> H["PASS or FAIL"]
    R --> I["Store result and alert"]
    U --> I
    H --> I
    I --> J["Accuracy, coverage, disagreement, and remediation"]
~~~

**Separate two result layers:**

1. **Reference-resolution result**: `TRUSTED_UNIQUE`, `NO_TRUSTED_REFERENCE`, `REFERENCE_CONFLICT`, `ENTITY_UNCERTAIN`, etc.
2. **Accuracy outcome**: `PASS`, `FAIL`, or `UNKNOWN` (plus `NOT_APPLICABLE` for out-of-scope records).

This ensures a **resolved source disagreement** is never mislabeled UNKNOWN, and an **unresolved evidence conflict** never triggers a false FAIL against target data.

Depending on sensitivity, rules can **quarantine** UNKNOWN records or publish data tagged as unverified; this action must be approved by the business owner, and UNKNOWN must never be equated with bad data.

## 10. PostgreSQL Practice: Finding Disagreements and Scoring Accuracy

The PostgreSQL query below uses self-contained sample data. Key conditions:

- Target is PAID orders on **Dec 9, 2026** Vietnam time.
- Use only evidence with `available_at <= evaluated_at` for conclusions **as of 02:00 on Dec 10**.
- Qualifying reference evidence must come from `SETTLEMENT`, be `APPROVED`, independent from target, and effective when the event occurred.
- If **multiple distinct authoritative values** exist, score `REFERENCE_CONFLICT` instead of picking one via `MIN` or `MAX`.
- Source disagreement is a **secondary signal**, triggered when target differs from a visible source or visible sources disagree; it is not an automatic FAIL.

~~~sql
WITH params AS (
    SELECT
        TIMESTAMPTZ '2026-12-09 00:00:00+07' AS start_at,
        TIMESTAMPTZ '2026-12-10 00:00:00+07' AS end_at,
        TIMESTAMPTZ '2026-12-10 02:00:00+07' AS evaluated_at
),
target_orders (order_id, event_at, amount_vnd, status) AS (
    VALUES
        ('O101', TIMESTAMPTZ '2026-12-09 10:00+07', 100000::numeric, 'PAID'),
        ('O102', TIMESTAMPTZ '2026-12-09 10:00+07', 200000::numeric, 'PAID'),
        ('O103', TIMESTAMPTZ '2026-12-09 10:00+07', 150000::numeric, 'PAID'),
        ('O104', TIMESTAMPTZ '2026-12-09 10:00+07', 400000::numeric, 'PAID'),
        ('O105', TIMESTAMPTZ '2026-12-09 10:00+07', 510000::numeric, 'PAID'),
        ('O106', TIMESTAMPTZ '2026-12-09 10:00+07', 600000::numeric, 'PAID')
),
evidence (
    evidence_id, order_id, source_system, lineage_group,
    amount_vnd, approval_status, independent_from_target,
    valid_from, valid_to, available_at
) AS (
    VALUES
        ('S101', 'O101', 'SETTLEMENT', 'PAYMENT', 100000::numeric, 'APPROVED', TRUE,
         TIMESTAMPTZ '2026-12-09 00:00+07', TIMESTAMPTZ '2026-12-10 00:00+07',
         TIMESTAMPTZ '2026-12-10 01:00+07'),
        ('E101', 'O101', 'ERP', 'ORDER_COPY', 100000, 'APPROVED', FALSE,
         TIMESTAMPTZ '2026-12-09 00:00+07', TIMESTAMPTZ '2026-12-10 00:00+07',
         TIMESTAMPTZ '2026-12-10 01:00+07'),
        ('M101', 'O101', 'MERCHANT', 'ORDER_COPY', 100000, 'APPROVED', FALSE,
         TIMESTAMPTZ '2026-12-09 00:00+07', TIMESTAMPTZ '2026-12-10 00:00+07',
         TIMESTAMPTZ '2026-12-10 01:00+07'),

        ('S102', 'O102', 'SETTLEMENT', 'PAYMENT', 180000, 'APPROVED', TRUE,
         TIMESTAMPTZ '2026-12-09 00:00+07', TIMESTAMPTZ '2026-12-10 00:00+07',
         TIMESTAMPTZ '2026-12-10 01:00+07'),
        ('E102', 'O102', 'ERP', 'ORDER_COPY', 200000, 'APPROVED', FALSE,
         TIMESTAMPTZ '2026-12-09 00:00+07', TIMESTAMPTZ '2026-12-10 00:00+07',
         TIMESTAMPTZ '2026-12-10 01:00+07'),
        ('M102', 'O102', 'MERCHANT', 'ORDER_COPY', 200000, 'APPROVED', FALSE,
         TIMESTAMPTZ '2026-12-09 00:00+07', TIMESTAMPTZ '2026-12-10 00:00+07',
         TIMESTAMPTZ '2026-12-10 01:00+07'),

        ('E103', 'O103', 'ERP', 'ORDER_COPY', 150000, 'APPROVED', FALSE,
         TIMESTAMPTZ '2026-12-09 00:00+07', TIMESTAMPTZ '2026-12-10 00:00+07',
         TIMESTAMPTZ '2026-12-10 01:00+07'),
        ('M103', 'O103', 'MERCHANT', 'ORDER_COPY', 150000, 'APPROVED', FALSE,
         TIMESTAMPTZ '2026-12-09 00:00+07', TIMESTAMPTZ '2026-12-10 00:00+07',
         TIMESTAMPTZ '2026-12-10 01:00+07'),

        ('S104A', 'O104', 'SETTLEMENT', 'PAYMENT', 400000, 'APPROVED', TRUE,
         TIMESTAMPTZ '2026-12-09 00:00+07', TIMESTAMPTZ '2026-12-10 00:00+07',
         TIMESTAMPTZ '2026-12-10 01:00+07'),
        ('S104B', 'O104', 'SETTLEMENT', 'PAYMENT', 450000, 'APPROVED', TRUE,
         TIMESTAMPTZ '2026-12-09 00:00+07', TIMESTAMPTZ '2026-12-10 00:00+07',
         TIMESTAMPTZ '2026-12-10 01:00+07'),
        ('E104', 'O104', 'ERP', 'ORDER_COPY', 400000, 'APPROVED', FALSE,
         TIMESTAMPTZ '2026-12-09 00:00+07', TIMESTAMPTZ '2026-12-10 00:00+07',
         TIMESTAMPTZ '2026-12-10 01:00+07'),

        ('S105', 'O105', 'SETTLEMENT', 'PAYMENT', 500000, 'APPROVED', TRUE,
         TIMESTAMPTZ '2026-12-09 00:00+07', TIMESTAMPTZ '2026-12-10 00:00+07',
         TIMESTAMPTZ '2026-12-10 03:00+07'),
        ('E105', 'O105', 'ERP', 'ORDER_COPY', 510000, 'APPROVED', FALSE,
         TIMESTAMPTZ '2026-12-09 00:00+07', TIMESTAMPTZ '2026-12-10 00:00+07',
         TIMESTAMPTZ '2026-12-10 01:00+07'),

        ('S106', 'O106', 'SETTLEMENT', 'PAYMENT', 600000, 'APPROVED', TRUE,
         TIMESTAMPTZ '2026-12-09 00:00+07', TIMESTAMPTZ '2026-12-10 00:00+07',
         TIMESTAMPTZ '2026-12-10 01:00+07'),
        ('E106', 'O106', 'ERP', 'ORDER_COPY', 600000, 'APPROVED', FALSE,
         TIMESTAMPTZ '2026-12-09 00:00+07', TIMESTAMPTZ '2026-12-10 00:00+07',
         TIMESTAMPTZ '2026-12-10 01:00+07')
),
eligible AS (
    SELECT o.*
    FROM target_orders AS o CROSS JOIN params AS p
    WHERE o.status = 'PAID'
      AND o.event_at >= p.start_at
      AND o.event_at < p.end_at
),
reference_candidates AS (
    SELECT
        o.order_id, e.evidence_id, e.amount_vnd, e.available_at
    FROM eligible AS o
    JOIN evidence AS e ON e.order_id = o.order_id
    WHERE e.source_system = 'SETTLEMENT'
      AND e.approval_status = 'APPROVED'
      AND e.independent_from_target IS TRUE
      AND e.valid_from <= o.event_at
      AND (e.valid_to IS NULL OR o.event_at < e.valid_to)
),
reference_profile AS (
    SELECT
        o.order_id,
        COUNT(r.evidence_id) FILTER (
            WHERE r.available_at <= p.evaluated_at
              AND r.amount_vnd IS NOT NULL
        ) AS visible_reference_rows,
        COUNT(DISTINCT r.amount_vnd) FILTER (
            WHERE r.available_at <= p.evaluated_at
        ) AS distinct_reference_values,
        MIN(r.amount_vnd) FILTER (
            WHERE r.available_at <= p.evaluated_at
        ) AS single_value_candidate
    FROM eligible AS o
    CROSS JOIN params AS p
    LEFT JOIN reference_candidates AS r
      ON r.order_id = o.order_id
    GROUP BY o.order_id
),
visible_sources AS (
    SELECT
        o.order_id,
        COUNT(DISTINCT e.amount_vnd) AS distinct_visible_values,
        COALESCE(
            BOOL_OR(e.amount_vnd IS DISTINCT FROM o.amount_vnd)
                FILTER (WHERE e.evidence_id IS NOT NULL),
            FALSE
        ) AS differs_from_target
    FROM eligible AS o
    CROSS JOIN params AS p
    LEFT JOIN evidence AS e
      ON e.order_id = o.order_id
     AND e.approval_status = 'APPROVED'
     AND e.available_at <= p.evaluated_at
     AND e.valid_from <= o.event_at
     AND (e.valid_to IS NULL OR o.event_at < e.valid_to)
     AND e.amount_vnd IS NOT NULL
    GROUP BY o.order_id
),
classified AS (
    SELECT
        o.order_id, o.amount_vnd,
        CASE WHEN r.distinct_reference_values = 1
            THEN r.single_value_candidate ELSE NULL
        END AS verified_reference_vnd,
        (v.distinct_visible_values > 1 OR v.differs_from_target)
            AS source_disagreement,
        CASE
            WHEN o.amount_vnd IS NULL THEN 'UNKNOWN'
            WHEN r.distinct_reference_values > 1 THEN 'UNKNOWN'
            WHEN r.distinct_reference_values = 0 THEN 'UNKNOWN'
            WHEN o.amount_vnd = r.single_value_candidate
                THEN 'PASS'
            ELSE 'FAIL'
        END AS accuracy_outcome,
        CASE
            WHEN o.amount_vnd IS NULL THEN 'SOURCE_VALUE_MISSING'
            WHEN r.distinct_reference_values > 1 THEN 'REFERENCE_CONFLICT'
            WHEN r.distinct_reference_values = 0
                THEN 'NO_TRUSTED_REFERENCE_AS_OF'
            WHEN o.amount_vnd = r.single_value_candidate THEN 'MATCH'
            ELSE 'VALUE_MISMATCH'
        END AS reason_code
    FROM eligible AS o
    JOIN reference_profile AS r ON r.order_id = o.order_id
    JOIN visible_sources AS v ON v.order_id = o.order_id
)
SELECT
    order_id, amount_vnd, verified_reference_vnd,
    source_disagreement, accuracy_outcome, reason_code
FROM classified
ORDER BY order_id;
~~~

Expected output:

| order_id | verified_reference_vnd | source_disagreement | accuracy_outcome | reason_code |
|---|---:|---|---|---|
| O101 | 100000 | false | PASS | MATCH |
| O102 | 180000 | true | FAIL | VALUE_MISMATCH |
| O103 | NULL | false | UNKNOWN | NO_TRUSTED_REFERENCE_AS_OF |
| O104 | NULL | true | UNKNOWN | REFERENCE_CONFLICT |
| O105 | NULL | false | UNKNOWN | NO_TRUSTED_REFERENCE_AS_OF |
| O106 | 600000 | false | PASS | MATCH |

**Why doesn't SQL pick a value with MIN on O104?** `MIN` is used **only after** verifying `COUNT(DISTINCT ...) = 1` to retrieve the unique value. When two distinct values exist, `verified_reference_vnd` returns **NULL**. Using `MIN` upfront would silently pick 400,000 and score O104 PASS, hiding conflicting evidence.

**SQL example limitations:** assumes `order_id` in the target table is unique and pertains to a single settlement. In production, prove that or extend the key to `transaction_id/payment_attempt_id`; check whether APPROVED documents have a **valid supersession relationship** before treating them as peers. Target data and evidence must be read from **reproducible snapshots**, rather than in-place mutable updates that alter historical results.

### 10.1. Computing Metrics with Explicit Denominators

Keep the CTEs up to `classified` above and replace the final SELECT with:

~~~sql
SELECT
    COUNT(*) AS applicable_orders,
    COUNT(*) FILTER (WHERE accuracy_outcome = 'PASS') AS passed,
    COUNT(*) FILTER (WHERE accuracy_outcome = 'FAIL') AS failed,
    COUNT(*) FILTER (WHERE accuracy_outcome = 'UNKNOWN') AS unknown,
    COUNT(*) FILTER (
        WHERE accuracy_outcome IN ('PASS', 'FAIL')
    ) AS verifiable,
    COUNT(*) FILTER (WHERE source_disagreement) AS disagreement_orders,
    COUNT(*) FILTER (
        WHERE reason_code = 'REFERENCE_CONFLICT'
    ) AS unresolved_reference_conflicts,
    ROUND(
        100.0 * COUNT(*) FILTER (
            WHERE accuracy_outcome = 'PASS'
        ) / NULLIF(
            COUNT(*) FILTER (
                WHERE accuracy_outcome IN ('PASS', 'FAIL')
            ), 0
        ), 2
    ) AS verified_accuracy_pct,
    ROUND(
        100.0 * COUNT(*) FILTER (
            WHERE accuracy_outcome IN ('PASS', 'FAIL')
        ) / NULLIF(COUNT(*), 0), 2
    ) AS verification_coverage_pct
FROM classified;
~~~

The sample data returns **6 applicable orders, 2 PASS, 1 FAIL, 3 UNKNOWN, 3 verifiable, 2 source disagreements, 1 unresolved reference conflict**; `verified_accuracy_pct = 66.67`, `verification_coverage_pct = 50.00`.

**Low coverage is a separate problem:** after adding evidence for O103/O105 and resolving O104, accuracy can change dramatically while **target data quality never changed**. Therefore dashboards must always show verifiable and UNKNOWN counts alongside the PASS rate.

## 11. Java 17 Practice: Avoid Overwriting Conflicting Evidence

A common Java mistake is building `Map<orderId, Evidence>` and letting later entries overwrite earlier ones. On O104, that silently discards one of the two differing APPROVED documents. Instead, retain a **list of evidence**, filter by as-of and validity interval, and count distinct values **before** picking a reference.

The Java 17 example below uses the exact same six orders and source data from Section 8:

~~~java
import java.math.BigDecimal;
import java.time.Instant;
import java.util.List;
import java.util.Locale;
import java.util.Set;
import java.util.stream.Collectors;

public final class MultiSourceAccuracy {
    enum Outcome { PASS, FAIL, UNKNOWN }

    record Order(
        String orderId, BigDecimal settledAmount, Instant eventAt
    ) {}

    record Evidence(
        String evidenceId, String orderId, String source,
        String lineageGroup, BigDecimal amount, boolean approved,
        boolean independentFromTarget,
        Instant validFrom, Instant validTo, Instant availableAt
    ) {}

    record Check(Outcome outcome, String reason, boolean disagreement) {}

    static final Instant START = Instant.parse("2026-12-08T17:00:00Z");
    // 2026-12-09 00:00 +07
    static final Instant END = Instant.parse("2026-12-09T17:00:00Z");
    // 2026-12-10 00:00 +07
    static final Instant AS_OF = Instant.parse("2026-12-09T19:00:00Z");
    // 2026-12-10 02:00 +07
    static final Instant SEEN = Instant.parse("2026-12-09T18:00:00Z");
    // 2026-12-10 01:00 +07
    static final Instant AFTER_AS_OF =
        Instant.parse("2026-12-09T20:00:00Z");
    // 2026-12-10 03:00 +07

    static BigDecimal money(String value) {
        return new BigDecimal(value);
    }

    static Evidence evidence(
            String id, String orderId, String source,
            String lineage, String value,
            boolean independent, Instant availableAt) {
        return new Evidence(
            id, orderId, source, lineage, money(value),
            true, independent, START, END, availableAt);
    }

    static boolean visibleFor(
            Evidence e, Order o, Instant asOf) {
        return e.orderId().equals(o.orderId())
            && e.approved()
            && e.amount() != null
            && e.availableAt() != null
            && !e.availableAt().isAfter(asOf)
            && !o.eventAt().isBefore(e.validFrom())
            && (e.validTo() == null
                || o.eventAt().isBefore(e.validTo()));
    }

    static Check verify(
            Order order, List<Evidence> allEvidence, Instant asOf) {
        List<Evidence> visible = allEvidence.stream()
            .filter(e -> visibleFor(e, order, asOf))
            .toList();

        // Same numeric value in BigDecimal can have different scales (1.0 / 1.00).
        Set<BigDecimal> allDistinct = visible.stream()
            .map(e -> e.amount().stripTrailingZeros())
            .collect(Collectors.toSet());

        // Also compare target value against sources, not only among sources.
        boolean disagreement = allDistinct.size() > 1
            || (order.settledAmount() != null
                && visible.stream().anyMatch(
                    e -> e.amount().compareTo(order.settledAmount()) != 0));

        Set<BigDecimal> trusted = visible.stream()
            .filter(e -> e.source().equals("SETTLEMENT"))
            .filter(Evidence::independentFromTarget)
            .map(e -> e.amount().stripTrailingZeros())
            .collect(Collectors.toSet());

        if (order.settledAmount() == null) {
            return new Check(
                Outcome.UNKNOWN, "SOURCE_VALUE_MISSING", disagreement);
        }
        if (trusted.size() > 1) {
            return new Check(
                Outcome.UNKNOWN, "REFERENCE_CONFLICT", disagreement);
        }
        if (trusted.isEmpty()) {
            return new Check(
                Outcome.UNKNOWN, "NO_TRUSTED_REFERENCE_AS_OF",
                disagreement);
        }

        BigDecimal reference = trusted.iterator().next();
        boolean match = order.settledAmount().compareTo(reference) == 0;
        return new Check(
            match ? Outcome.PASS : Outcome.FAIL,
            match ? "MATCH" : "VALUE_MISMATCH",
            disagreement);
    }

    public static void main(String[] args) {
        Instant event = Instant.parse("2026-12-09T03:00:00Z");
        // 2026-12-09 10:00 +07
        List<Order> orders = List.of(
            new Order("O101", money("100000"), event),
            new Order("O102", money("200000"), event),
            new Order("O103", money("150000"), event),
            new Order("O104", money("400000"), event),
            new Order("O105", money("510000"), event),
            new Order("O106", money("600000"), event)
        );

        List<Evidence> evidence = List.of(
            evidence("S101", "O101", "SETTLEMENT", "PAYMENT",
                "100000", true, SEEN),
            evidence("E101", "O101", "ERP", "ORDER_COPY",
                "100000", false, SEEN),
            evidence("M101", "O101", "MERCHANT", "ORDER_COPY",
                "100000", false, SEEN),

            evidence("S102", "O102", "SETTLEMENT", "PAYMENT",
                "180000", true, SEEN),
            evidence("E102", "O102", "ERP", "ORDER_COPY",
                "200000", false, SEEN),
            evidence("M102", "O102", "MERCHANT", "ORDER_COPY",
                "200000", false, SEEN),

            evidence("E103", "O103", "ERP", "ORDER_COPY",
                "150000", false, SEEN),
            evidence("M103", "O103", "MERCHANT", "ORDER_COPY",
                "150000", false, SEEN),

            evidence("S104A", "O104", "SETTLEMENT", "PAYMENT",
                "400000", true, SEEN),
            evidence("S104B", "O104", "SETTLEMENT", "PAYMENT",
                "450000", true, SEEN),
            evidence("E104", "O104", "ERP", "ORDER_COPY",
                "400000", false, SEEN),

            evidence("S105", "O105", "SETTLEMENT", "PAYMENT",
                "500000", true, AFTER_AS_OF),
            evidence("E105", "O105", "ERP", "ORDER_COPY",
                "510000", false, SEEN),

            evidence("S106", "O106", "SETTLEMENT", "PAYMENT",
                "600000", true, SEEN),
            evidence("E106", "O106", "ERP", "ORDER_COPY",
                "600000", false, SEEN)
        );

        long passed = 0, failed = 0, unknown = 0, disagreement = 0;
        for (Order order : orders) {
            Check check = verify(order, evidence, AS_OF);
            System.out.println(order.orderId() + " "
                + check.outcome() + " " + check.reason()
                + " disagreement=" + check.disagreement());
            if (check.disagreement()) disagreement++;
            switch (check.outcome()) {
                case PASS -> passed++;
                case FAIL -> failed++;
                case UNKNOWN -> unknown++;
            }
        }

        long verifiable = passed + failed;
        String accuracy = verifiable == 0 ? "N/A"
            : String.format(Locale.ROOT, "%.2f%%",
                100.0 * passed / verifiable);
        String coverage = orders.isEmpty() ? "N/A"
            : String.format(Locale.ROOT, "%.2f%%",
                100.0 * verifiable / orders.size());

        System.out.printf(Locale.ROOT,
            "pass=%d fail=%d unknown=%d disagreement=%d "
            + "verified_accuracy=%s coverage=%s%n",
            passed, failed, unknown, disagreement, accuracy, coverage);
    }
}
~~~

Expected summary output:

~~~text
O101 PASS MATCH disagreement=false
O102 FAIL VALUE_MISMATCH disagreement=true
O103 UNKNOWN NO_TRUSTED_REFERENCE_AS_OF disagreement=false
O104 UNKNOWN REFERENCE_CONFLICT disagreement=true
O105 UNKNOWN NO_TRUSTED_REFERENCE_AS_OF disagreement=false
O106 PASS MATCH disagreement=false
pass=2 fail=1 unknown=3 disagreement=2 verified_accuracy=66.67% coverage=50.00%
~~~

**Limitations of the sample Java code:** all illustrative evidence has `approved=true`; real applications must handle **REVOKED/PENDING**, versions, attributes, units, `payment_attempt_id`, identity quality, supersession rules, and validity limits. `independentFromTarget` is merely a flag **verified by a provenance process**, not an attribute to trust automatically if self-reported by a source.

In the example, filtering by as-of causes **O105 not to see the 03:00 document**. This is intentional; when re-run with a new as-of and aligned sources, results can change, requiring a republished result version. In production Java, optimize evidence lookup per `order_id` using an index/map to a **list** per key, ensuring **no documents sharing a key are lost**.

## 12. Separating Source Reconciliation from Data Error Handling

When conflicts arise, separate actions cleanly:

| Scenario | Accuracy Outcome | Appropriate Action |
|---|---|---|
| Target matches a unique verified reference | PASS | Save evidence, continue pipeline |
| Target differs from a unique verified reference | FAIL | Quarantine data for sensitive decisions; investigate mapping, units, transaction state |
| No qualifying reference exists | UNKNOWN | Track missing evidence, query source, wait for SLA or review |
| Multiple differing authoritative references | UNKNOWN + REFERENCE_CONFLICT | Open incident with reference owner; never pick arbitrarily |
| Source disagreement exists yet resolved by policy | PASS or FAIL depending on target value | Retain disagreement flag to investigate divergent source and fix faulty system |
| Sources agree only due to copying same upstream | UNKNOWN if no other standard | Verify lineage; never treat majority vote as independent proof |

**Never automatically overwrite source data with the "winning" value.** Keep two layers:

- **Raw/source layer**: original values and metadata for tracing and investigation.
- **Reconciled/canonical view**: values chosen under an approved rule, accompanied by `reference_id`, `resolution_policy_version`, status, and effective time.

Once an error is confirmed, follow a remediation workflow with **approver, idempotency key, version, and rollback**, especially for orders/money. Fixing a record merely to make dashboards look pretty can degrade actual system accuracy.

## 13. Measuring Source Quality and Conflict-Resolution Progress

Beyond **verified accuracy**, monitor dedicated metrics:

| Metric | Suggested Calculation | Watch Out For |
|---|---|---|
| **Source disagreement rate** | Subjects where target differs from a visible source or sources differ / subjects with at least one observed source beyond target | In the example, O102/O104 disagree; missing comparison sources must be handled separately |
| **Unresolved reference conflict count** | Subjects with multiple **qualifying authoritative evidence records** yet unresolved | Not equivalent to FAIL row count |
| **Verified accuracy** | PASS / (PASS + FAIL) | Only over subjects with acceptable evidence |
| **Verification coverage** | (PASS + FAIL) / (PASS + FAIL + UNKNOWN) | Low coverage cannot be extrapolated to full accuracy |
| **No-trusted-reference rate** | Subjects lacking qualifying evidence / subjects requiring evidence | Explicitly state as-of timestamp and document SLA |
| **Entity-resolution failure rate** | Subjects with uncertain matching / subjects attempted for reconciliation | Group by system, key version |
| **Time-to-resolution** | Time from finding logged to resolution finalized | Separate waiting on source, investigating, and fixed |

**Watch the denominator:** the example table reports **2/6 source disagreements** because all six orders had at least one external observed source at as-of. In a large system where only 20% of subjects have another source to compare, `disagreement_rate` on the multi-source subset must be shown alongside **source-comparison coverage**. Never use the whole population denominator to mask missing comparison sources.

Group by **source, attribute, entity status, customer type, time window, schema version, and reference source**. A source with sync lag can trigger a consistency spike before accuracy changes. Conversely, a shared upstream bug can keep consistency high while accuracy is low.

## 14. Governing Conflicts in a Versioned Pipeline

A `dq_conflict_finding` record can store:

| Field | Meaning |
|---|---|
| `finding_id, run_id, subject_key, attribute_name` | Disputed incident and attribute |
| `source_system, evidence_id, source_lineage_id` | Source, evidence, and dependency lineage |
| `raw_value_ref, normalized_value_ref, unit` | Raw/normalized value references and unit (avoid logging sensitive data) |
| `valid_from/to, available_at, evaluated_at` | Effective interval and observation time |
| `authority_policy_version, rule_version` | Source-selection policy and comparison rule |
| `reference_resolution_state, accuracy_outcome` | Separate reference conflict from PASS/FAIL |
| `reason_code, severity, owner, review_status` | Reason, impact, assignee |
| `chosen_reference_id, rationale, approved_by` | Final evidence and selection rationale if resolved |
| `data_snapshot_id, result_version, supersedes_result` | Historical reproducibility and republication |

Typical resolution workflow:

1. **Detect** multiple values for the same entity/attribute and effective time.
2. **Reconcile identity and units**; filter out false "conflicts" from grain or representation differences.
3. **Inspect provenance** and identify sources that are merely copies.
4. **Apply authority policy** and determine evidence eligible to serve as ground truth.
5. **Resolve or escalate to review** when authoritative evidence conflicts; assign clear SLAs and owners.
6. **Score target accuracy** if and only if a finalized reference exists.
7. **Record and publish results** with versions; alert or hold data based on risk level.
8. **Monitor post-fix**: track discrepancies, UNKNOWN rates, and recurring incidents.

For financial data, never auto-publish a disputed `canonical_amount` into payout systems. For less sensitive research/analytics data, values can be released with **unresolved flags and source descriptions**, provided consumers understand the limitations.

## 15. Common Pitfalls

| Mistake | Consequence | Fix |
|---|---|---|
| "Two sources differ, so one row is wrong" | Two sources may describe different times/definitions | Align entity, attribute, time, and unit |
| "Whichever source updated last is right" | Newer documents can arrive late or be edited wrongly | Use valid time, approval, and version |
| "Two agreeing sources beat one source" | Two sources may share a copy of one upstream | Check lineage and independence |
| "Pick MIN/MAX to eliminate conflicts" | Hides contradicting evidence, risks wrong money | Verify policy and supersession rules |
| "JOIN multiple documents then COUNT for order count" | Multiplies orders in denominator | Aggregate by subject key; enforce single resolved reference |
| "Missing evidence means data FAILs" | Inflates accuracy errors | Use UNKNOWN and track coverage |
| "Use 03:00 document to score as-of 02:00" | Look-ahead bias, breaks reproducibility | Preserve snapshot and issue RESTATED |
| "Authoritative sources conflict, so pick the one matching target" | Beautifies KPIs without resolving truth | Flag `REFERENCE_CONFLICT` + review |
| "Resolve conflict by overwriting source data" | Destroys provenance, complicates rollback | Preserve raw; use a versioned canonical view |
| "High verified accuracy means the system is accurate" | Lacks coverage, possible sampling bias | Report accuracy, coverage, sample size, and selection method |
| "One authoritative-source policy fits every attribute" | Status authority may lack authority over money | Attribute-level authority matrix |
| "Field matches format, so it is accurate" | Validity checks only domain/representation rules | Accuracy requires reference truth evidence |

## 16. Practice Exercise

A logistics system receives three parcel weight sources:

- **WMS**: weight stored by the warehouse.
- **CARRIER**: carrier's weight slip; usable as reference evidence only when **APPROVED**, calibrated, and from the same handover event.
- **REPORT**: an automated copy of WMS.

The contract allows a **0.05 kg** tolerance when comparing WMS against verified CARRIER; verification state is evaluated on the snapshot at **12:00 on Dec 10, 2026**.

| Parcel | WMS (kg) | CARRIER (kg) | REPORT (kg) | CARRIER Status / Notes |
|---|---:|---:|---:|---|
| S1 | 1.20 | 1.22 | 1.20 | APPROVED, calibrated, right handover |
| S2 | 2.00 | 2.10 | 2.00 | APPROVED, calibrated, right handover |
| S3 | 3.50 | — | 3.50 | No document |
| S4 | 4.00 | 4.00 and 4.30 | 4.00 | Two simultaneously valid APPROVED slips, no supersession link |
| S5 | 5.00 | 5.02 | 5.00 | APPROVED slip appearing only at **13:00** |
| S6 | 6.00 | 6.04 | 6.00 | Slip PENDING at 12:00 |

**Questions**

1. For parcels S1–S6, what is the outcome (PASS, FAIL, or UNKNOWN) at 12:00? State the reason.
2. On S2, WMS and REPORT both show 2.00; why can it still FAIL when CARRIER shows 2.10?
3. For S4, can you pick 4.00 because it agrees with WMS and REPORT? Why or why not?
4. Compute **verified accuracy** and **verification coverage** at 12:00.
5. Why must the CARRIER slip appearing at 13:00 not silently alter the 12:00 publication?
6. List at least **seven mandatory fields** in a reference source and conflict-resolution contract.
7. If WMS contains records for the same `shipment_id` across different handovers, what key must be added for accurate reconciliation?
8. Suggest a workflow when an APPROVED slip is revoked or officially superseded.

### Suggested Answers

1. **S1 PASS** since \(|1.20-1.22|=0.02\le0.05\). **S2 FAIL** since \(|2.00-2.10|=0.10>0.05\). **S3 UNKNOWN** due to no reference. **S4 UNKNOWN** due to conflicting authoritative documents. **S5 UNKNOWN** at 12:00 because the document was not yet visible. **S6 UNKNOWN** because the slip was PENDING.
2. REPORT is copied from WMS, so WMS and REPORT **do not constitute two independent observations**. Per contract, CARRIER is certified as the reference for handover weighing.
3. **No**: WMS/REPORT are two representations of the same upstream. Verify the two CARRIER slips, supersession history, or route to review; never pick by convenience.
4. There are **2 verifiable parcels** (1 PASS, 1 FAIL): **accuracy = 1/2 = 50%**, **coverage = 2/6 = 33.33%**.
5. Preserve the old snapshot and results. Upon receiving the new document, re-run at the new as-of, emit a **`result_version` / `RESTATED`**, and document the reason.
6. Examples: `subject_key`, `attribute_name`, `unit`, `evidence_id`, `source_system`, `lineage_id`, `approval_status`, `valid_from/to`, `available_at`, `independence`, `policy_version`, `approved_by`, `resolution_status`.
7. Add **`handover_id` / `weigh_event_id`** or a key identifying the exact handover/weighing event. `shipment_id` alone can mis-pair two legitimate weighing events.
8. Mark the document **`REVOKED`/`SUPERSEDED`** per policy, preserve history and validity, pick the approved replacement version if available, recompute affected records, and publish new results with review audit trail.

## 17. Key Takeaways

- **Source disagreement** does not automatically prove bad data; **conflicts among authoritative evidence** must be resolved before scoring accuracy.
- Always verify **same entity, same attribute, same unit, and same effective time** before concluding.
- Choose an authoritative source **per attribute and evidence condition**. Never use majority vote, latest update time, or MAX/MIN as a default answer.
- When trustworthy evidence is missing or conflicting, score **UNKNOWN**, record the reason and coverage; never fabricate PASS/FAIL.
- SQL/Java must retain **all evidence**, detect multiple differing reference values, and score against a **reproducible as-of snapshot**.
- For operational governance, store **lineage, `reference_id`, `rule_version`, `resolution_policy`, owner, review status, and result version**, while measuring accuracy, coverage, and source disagreement separately.

In **DATA_QUALITY**, sound conflict resolution does more than produce a "final" value; it produces **a well-founded decision** explaining which source is trustworthy, which values remain uncertain, who has authority to resolve, and when the conclusion applies. This approach supports accuracy assessment, consistency control, discrepancy detection, error-record handling, and pipeline monitoring grounded in evidence rather than guesswork.
